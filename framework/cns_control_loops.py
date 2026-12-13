"""End-to-End Control Loops, Single-Owner Actor Authority & Multi-Swarm Routing (SwarmCNS).

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config`` / ``epic``) + sibling core SwarmCNS
modules only. Zero direct network imports, zero ``eval``/``exec``, zero
``subprocess``, zero ``framework/ -> modules/`` imports, zero nested locks.

Provides:
  1. Pure finite deterministic authority gate ``evaluate_control_loop_authority_gate``
     (1,600 states: 5 topologies x 5 actors x 6 booleans, exported to Lean 4
     ``ControlLoopAuthorityGateMatrix.lean``):
       - Prevents CoS-vs-Autopilot-vs-Swarm-vs-Reflex double-dispatch wars via
         strict single-owner authority per ``(topology, target_has_active_swarm, autopilot_supervises_target)`` scope.
       - Blocks uncoordinated Autopilot dispatch into an unsupervised manual ``/swarm``
         even when ``swarm_count == 1`` (fixes the 1-swarm ``autopilot_reflex`` collision asymmetry).
       - Allows Autopilot-supervised ``/swarm`` waves (``managed_by_autopilot=True`` +
         valid ``supervisor_run_id``) and disjoint-epic dispatch alongside unrelated swarms.
       - Holds notices when ``watcher_active=False`` (``hold_for_human_triage``).
       - Keeps quarantined ``INB-*`` drops non-dispatchable by automated actors
         (``hold_quarantine_for_triage``).
       - Halts ``reflex -> autopilot -> fail -> rewind -> reflex`` deadlocks
         (``halt_cyclic_deadlock``).
       - Blocks unsafe late injection into post-verification swarms
         (``queue_next_wave_hold`` for non-human actors; explicit human override).
  2. Topology detection (``detect_active_topology``), single-owner event
     authority resolution (``resolve_single_owner_authority``), cyclic dispatch
     deadlock detection (``detect_cyclic_dispatch_deadlock``), multi-swarm
     intake/control event routing (``route_control_event``), and loopback
     Antigravity ``ConversationService`` bridge helpers (delegated via ``cns_llm_router``).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any, Iterable, Mapping, Sequence

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_orchestrator
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_orchestrator

try:
    import epic as epic_mod
except ImportError:  # pragma: no cover - package-relative fallback
    from . import epic as epic_mod


# ---------------------------------------------------------------------------
# Finite Gate Domains & Single-Owner Authority Constants
# ---------------------------------------------------------------------------

TOPOLOGIES: tuple[str, ...] = (
    "solo",
    "cos",
    "autopilot_reflex",
    "multi_swarm",
    "hybrid_cos_swarm",
)

CONTROL_ACTORS: tuple[str, ...] = (
    "human",
    "cos",
    "autopilot",
    "reflex",
    "swarm_coordinator",
)

AUTHORITY_DECISIONS: tuple[str, ...] = (
    "allow_dispatch",
    "allow_human_override",
    "deny_non_authoritative_actor",
    "hold_for_human_triage",
    "hold_quarantine_for_triage",
    "halt_cyclic_deadlock",
    "queue_next_wave_hold",
)

# Strict single automated dispatcher per topology (None for ``solo``).
# ``reflex`` is strictly $0 signal/classification only and never dispatches directly.
TOPOLOGY_PRIMARY_DISPATCHER: dict[str, str | None] = {
    "solo": None,
    "cos": "cos",
    "autopilot_reflex": "autopilot",
    "multi_swarm": "swarm_coordinator",
    "hybrid_cos_swarm": "cos",
}

_HUMAN_ONLY_EVENT_KINDS: frozenset[str] = frozenset(
    {
        "owner_inbox_item",
        "owner_decision_required",
        "decision_pending",
        "human_only_capability",
        "wake_on_ready",
        "inbox_new_drop",
        "email_intake_drop",
        "intake_drop",
        "github_issue_opened",
        "github_discussion_opened",
    }
)

_QUARANTINE_EVENT_KINDS: frozenset[str] = frozenset(
    {
        "inbox_new_drop",
        "email_intake_drop",
        "intake_drop",
    }
)

_DISPATCHABLE_EVENT_KINDS: frozenset[str] = frozenset(
    {
        "card_ready_unclaimed",
        "board_addressed_message",
        "verify_failed",
        "ci_failed",
        "rewind_requested",
        "cron_tick",
        "schedule_due",
        "decision_resolved",
        "promoted_intake_card",
        "route_to_swarm",
        "dispatch",
        "autopilot_dispatch",
        "reflex_wake",
    }
)

_POST_VERIFY_PHASES: frozenset[str] = frozenset(
    {
        "post_verify",
        "post_verify_freeze",
        "verify_freeze",
        "verifying",
        "verification",
        "release_freeze",
        "releasing",
        "verified",
    }
)

_CYCLE_REFLEX_TOKENS: frozenset[str] = frozenset(
    {
        "reflex",
        "reflex_wake",
        "wake_worker",
        "wake_addressed_agent",
        "wake_fixer_rewind",
        "wake_scheduled_card",
        "wake_unblocked_card",
        "cron_tick",
        "wake",
    }
)

_CYCLE_AUTOPILOT_TOKENS: frozenset[str] = frozenset(
    {
        "autopilot",
        "autopilot_dispatch",
        "dispatch",
        "dispatch_from_reflex",
        "launch",
        "launch_runner",
        "claim",
        "retry",
        "self_heal_retry",
    }
)

_CYCLE_FAIL_TOKENS: frozenset[str] = frozenset(
    {
        "fail",
        "failed",
        "verify_failed",
        "ci_failed",
        "test_failed",
        "gate_failed",
        "error",
        "aborted",
        "timed_out",
        "timeout",
        "crashed",
        "held",
    }
)

_CYCLE_REWIND_TOKENS: frozenset[str] = frozenset(
    {
        "rewind",
        "card_rewind",
        "reopen",
        "rollback",
        "rolled_back",
        "rewind_requested",
        "rewound_todo",
    }
)


# ---------------------------------------------------------------------------
# 1. Pure Finite Deterministic Gate (1,600 states -> ControlLoopAuthorityGateMatrix.lean)
# ---------------------------------------------------------------------------


def is_primary_dispatcher_for_scope(
    topology: str,
    actor: str,
    target_has_active_swarm: bool = False,
    autopilot_supervises_target: bool = False,
) -> bool:
    """Return True iff ``actor`` is the unique primary non-human dispatcher for this scope."""
    if topology not in TOPOLOGIES or actor not in CONTROL_ACTORS or actor == "human":
        return False
    if topology in ("cos", "hybrid_cos_swarm"):
        return actor == "cos"
    if topology == "autopilot_reflex":
        if bool(target_has_active_swarm) and not bool(autopilot_supervises_target):
            return actor == "swarm_coordinator"
        return actor == "autopilot"
    if topology == "multi_swarm":
        if bool(autopilot_supervises_target):
            return actor == "autopilot"
        return actor == "swarm_coordinator"
    return False


def evaluate_control_loop_authority_gate(
    topology: str,
    actor: str,
    item_quarantined: bool,
    target_swarm_post_verify: bool,
    cyclic_loop_detected: bool,
    watcher_active: bool,
    target_has_active_swarm: bool = False,
    autopilot_supervises_target: bool = False,
) -> str:
    """Evaluate the 1,600-state Control-Loop Authority & Routing gate.

    Finite domain: 5 topologies x 5 actors x 6 booleans = 1,600 states.
    100% pure, offline, side-effect-free, and fail-closed on unknown inputs.

    Invariants enforced (in strict precedence order):
      1. Unknown ``topology`` or ``actor`` -> ``deny_non_authoritative_actor``.
      2. ``cyclic_loop_detected=True`` -> ``halt_cyclic_deadlock`` unconditionally
         (circuit-breaks ``reflex -> autopilot -> fail -> rewind -> reflex``).
      3. ``item_quarantined=True`` -> non-human actors NEVER dispatch
         (``hold_quarantine_for_triage``); only ``human`` may triage/override
         (``allow_human_override``).
      4. ``actor="human"`` -> ``allow_human_override`` when
         ``target_swarm_post_verify=True``, else ``allow_dispatch``.
      5. Single-owner scope authority: only
         ``is_primary_dispatcher_for_scope(topology, actor, target_has_active_swarm, autopilot_supervises_target)``
         may dispatch among automated actors; all other non-human actors receive
         ``deny_non_authoritative_actor``. In particular, an unsupervised manual
         swarm (``target_has_active_swarm=True, autopilot_supervises_target=False``)
         ALWAYS blocks ``actor="autopilot"``, even in ``autopilot_reflex``.
      6. ``watcher_active=False`` -> ``hold_for_human_triage`` (prevents silent
         dropped notices when no watcher is active).
      7. ``target_swarm_post_verify=True`` -> ``queue_next_wave_hold`` for
         non-human actors (blocks unsafe late injection after verification).
      8. Otherwise -> ``allow_dispatch``.
    """
    if topology not in TOPOLOGIES or actor not in CONTROL_ACTORS:
        return "deny_non_authoritative_actor"

    if bool(cyclic_loop_detected):
        return "halt_cyclic_deadlock"

    if bool(item_quarantined):
        if actor == "human":
            return "allow_human_override"
        return "hold_quarantine_for_triage"

    if actor == "human":
        if bool(target_swarm_post_verify):
            return "allow_human_override"
        return "allow_dispatch"

    if not is_primary_dispatcher_for_scope(
        topology,
        actor,
        target_has_active_swarm=bool(target_has_active_swarm),
        autopilot_supervises_target=bool(autopilot_supervises_target),
    ):
        return "deny_non_authoritative_actor"

    if not bool(watcher_active):
        return "hold_for_human_triage"

    if bool(target_swarm_post_verify):
        return "queue_next_wave_hold"

    return "allow_dispatch"


# ---------------------------------------------------------------------------
# Normalization & Offline Repo Inspection Helpers
# ---------------------------------------------------------------------------


def _normalize_token(raw: Any) -> str:
    clean = re.sub(r"[\s\-/]+", "_", str(raw or "").strip().lower())
    return re.sub(r"_+", "_", clean).strip("_")


def _normalize_epic_token(epic: str | Path | None) -> str:
    raw = str(epic or "").strip().replace("\\", "/")
    if not raw:
        return ""
    raw = raw.rstrip("/")
    parts = [p for p in raw.split("/") if p and p != "."]
    if not parts:
        return ""
    if parts[-1] in ("_cns", "_eos") and len(parts) >= 2:
        return parts[-2]
    return parts[-1]


def _normalize_actor(actor: str | None) -> str:
    norm = _normalize_token(actor)
    aliases = {
        "owner": "human",
        "leader": "human",
        "human_owner": "human",
        "chief_of_staff": "cos",
        "orchestrator": "cos",
        "coordinator": "swarm_coordinator",
        "swarm": "swarm_coordinator",
    }
    return aliases.get(norm, norm)


def _is_entry_post_verify(entry: Mapping[str, Any]) -> bool:
    if bool(entry.get("post_verify")) or bool(entry.get("post_verify_freeze")) or bool(entry.get("verify_freeze")):
        return True
    for key in ("phase", "status", "stage_gate_state", "verification_state", "gate_state"):
        val = _normalize_token(entry.get(key))
        if val in _POST_VERIFY_PHASES:
            return True
    return False


def _has_valid_supervisor_run_id(raw: Any) -> str | None:
    """Return normalized non-empty ``supervisor_run_id`` or ``None`` if absent/invalid."""
    if raw is None or isinstance(raw, bool):
        return None
    val = str(raw).strip()
    if not val or val.lower() in ("none", "null", "false", "0"):
        return None
    return val


def _normalize_active_swarms(
    active_swarms: Iterable[str | Mapping[str, Any]],
) -> list[dict[str, Any]]:
    by_epic: dict[str, dict[str, Any]] = {}
    for item in active_swarms:
        if isinstance(item, Mapping):
            if item.get("active") is False or _normalize_token(item.get("status")) in ("released", "stopped", "inactive", "killed"):
                continue
            epic_id = _normalize_epic_token(item.get("epic") or item.get("epic_id") or item.get("id"))
            if not epic_id:
                continue
            post_verify = _is_entry_post_verify(item)
            agents_raw = item.get("agents")
            agents = [str(a).strip() for a in agents_raw] if isinstance(agents_raw, (list, tuple, set)) else []
            agent_single = str(item.get("agent") or "").strip()
            if agent_single and agent_single not in agents:
                agents.append(agent_single)
            managed = bool(item.get("managed_by_autopilot"))
            sup_run_id = _has_valid_supervisor_run_id(item.get("supervisor_run_id"))
            is_supervised = bool(managed and sup_run_id)
            key = epic_id.casefold()
            existing = by_epic.get(key)
            if existing is None:
                by_epic[key] = {
                    "epic": epic_id,
                    "post_verify": post_verify,
                    "agents": agents,
                    "managed_by_autopilot": is_supervised,
                    "supervisor_run_id": sup_run_id if is_supervised else None,
                    "supervised_by_autopilot": is_supervised,
                    "has_unsupervised_swarm": not is_supervised,
                }
            else:
                existing["post_verify"] = bool(existing["post_verify"] or post_verify)
                for ag in agents:
                    if ag not in existing["agents"]:
                        existing["agents"].append(ag)
                if not is_supervised:
                    existing["has_unsupervised_swarm"] = True
                    existing["supervised_by_autopilot"] = False
                    existing["managed_by_autopilot"] = False
                elif existing.get("supervisor_run_id") is None:
                    existing["supervisor_run_id"] = sup_run_id
        else:
            epic_id = _normalize_epic_token(str(item or ""))
            if not epic_id:
                continue
            key = epic_id.casefold()
            if key not in by_epic:
                by_epic[key] = {
                    "epic": epic_id,
                    "post_verify": False,
                    "agents": [],
                    "managed_by_autopilot": False,
                    "supervisor_run_id": None,
                    "supervised_by_autopilot": False,
                    "has_unsupervised_swarm": True,
                }
    return list(by_epic.values())


def _probe_presence_swarms_and_roles(
    root: Path,
    warnings: list[str],
) -> tuple[list[dict[str, Any]], bool, bool, bool]:
    """Read active sessions from ``.cns-board/presence.json`` offline without locks."""
    try:
        rows = cns_board.list_presence(root)
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"presence probe skipped: {exc}")
        return [], False, False, False

    swarm_items: list[dict[str, Any]] = []
    cos_seen = False
    autopilot_seen = False
    watcher_seen = False

    for rec in rows:
        role = _normalize_token(rec.get("role"))
        agent = _normalize_token(rec.get("agent"))
        managed = bool(rec.get("managed_by_autopilot"))
        sup_run_id = _has_valid_supervisor_run_id(rec.get("supervisor_run_id"))
        supervised_flag = bool(managed and sup_run_id)
        if role in ("cos", "chief_of_staff", "orchestrator", "program_lead") or agent in (
            "cos",
            "chief_of_staff",
            "program_lead",
        ):
            cos_seen = True
        if managed or role == "autopilot" or agent == "autopilot":
            autopilot_seen = True
        if role in ("watcher", "watch", "reflex_watcher") or "watch" in agent:
            watcher_seen = True

        epic_id = _normalize_epic_token(rec.get("epic"))
        if epic_id and role not in ("cos", "chief_of_staff", "orchestrator", "program_lead"):
            if role == "worker" and managed and not sup_run_id:
                # Non-swarm headless Autopilot worker; avoid misclassifying it as a competing manual /swarm.
                continue
            swarm_items.append(
                {
                    "epic": epic_id,
                    "post_verify": _is_entry_post_verify(rec),
                    "agent": str(rec.get("agent") or "").strip(),
                    "status": str(rec.get("status") or "active"),
                    "role": role or "standalone",
                    "managed_by_autopilot": supervised_flag,
                    "supervisor_run_id": sup_run_id,
                    "supervised_by_autopilot": supervised_flag,
                }
            )
    return _normalize_active_swarms(swarm_items), cos_seen, autopilot_seen, watcher_seen


def _probe_repo_control_flags(root: Path, warnings: list[str]) -> tuple[bool, bool, bool]:
    """Inspect repo-local orchestrator/autopilot/reflex markers offline (no network, no locks)."""
    cos_enabled = False
    ap_enabled = False
    rx_enabled = False

    try:
        pol = cns_orchestrator.effective_policy(root)
        if bool(pol.get("enabled")) and str(pol.get("leader_type") or "").strip().lower() == "agent":
            cos_enabled = True
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"orchestrator policy probe skipped: {exc}")

    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        if cand.is_symlink() or (cand.exists() and not cand.resolve().is_relative_to(root)):
            warnings.append(f"Refused symlinked or escaping {cand_name} directory")
            return cos_enabled, ap_enabled, rx_enabled
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    ap_state_file = local_dir / "autopilot_state.json"
    if ap_state_file.is_file() and not ap_state_file.is_symlink() and ap_state_file.resolve().is_relative_to(root):
        try:
            data = json.loads(ap_state_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("enabled") is True:
                ap_enabled = True
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"autopilot_state probe skipped: {exc}")

    rx_yaml = local_dir / "reflex.yaml"
    rx_state = local_dir / "reflex_state.json"
    if rx_yaml.is_file() and not rx_yaml.is_symlink() and rx_yaml.resolve().is_relative_to(root):
        rx_enabled = True
    elif rx_state.is_file() and not rx_state.is_symlink() and rx_state.resolve().is_relative_to(root):
        try:
            data = json.loads(rx_state.read_text(encoding="utf-8"))
            if isinstance(data, dict) and not bool(data.get("disabled", False)):
                rx_enabled = True
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"reflex_state probe skipped: {exc}")

    return cos_enabled, ap_enabled, rx_enabled


def _discover_epics_offline(root: Path) -> list[Any]:
    epics: list[Any] = []
    seen: set[Path] = set()
    if (root / "_cns" / "work").is_dir() or (root / "_eos" / "work").is_dir():
        try:
            root_ep = epic_mod.load_epic(root)
            seen.add(root_ep.root.resolve())
            epics.append(root_ep)
        except Exception:
            pass
    try:
        iter_epics = epic_mod._iter_repo_epics_for_board(root)
    except Exception:
        iter_epics = []
    for ep in iter_epics:
        resolved = ep.root.resolve()
        if resolved not in seen:
            seen.add(resolved)
            epics.append(ep)
    return epics


def _read_epic_frontmatter(ep: Any, root: Path, *, raise_on_error: bool = False) -> dict[str, Any]:
    if ep.root.is_symlink() or ep.eos.is_symlink():
        if raise_on_error:
            raise ControlLoopValidationError(f"Refusing symlinked epic directory: {ep.root}")
        return {}
    epic_md = ep.eos / "EPIC.md"
    if epic_md.is_symlink():
        if raise_on_error:
            raise ControlLoopValidationError(f"Refusing symlinked EPIC.md: {epic_md}")
        return {}
    if not epic_md.is_file():
        return {}
    try:
        if not epic_md.resolve().is_relative_to(root):
            if raise_on_error:
                raise ControlLoopValidationError(f"EPIC.md escapes repo root: {epic_md}")
            return {}
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(epic_md), flags)
        try:
            raw_bytes = os.read(fd, 1024 * 1024)
        finally:
            os.close(fd)
        raw = raw_bytes.decode("utf-8", errors="replace")
        if not raw.startswith("---"):
            if raise_on_error:
                raise ControlLoopValidationError(f"EPIC.md missing frontmatter: {epic_md}")
            return {}
        parts = raw.split("---", 2)
        if len(parts) < 3:
            if raise_on_error:
                raise ControlLoopValidationError(f"EPIC.md has malformed frontmatter: {epic_md}")
            return {}
        fm = cns_config.yaml_safe_load(parts[1])
        if fm is not None and not isinstance(fm, Mapping):
            if raise_on_error:
                raise ControlLoopValidationError(f"EPIC.md frontmatter is not a mapping: {epic_md}")
            return {}
        return dict(fm) if isinstance(fm, Mapping) else {}
    except Exception:
        if raise_on_error:
            raise
        return {}


def _read_safe_json_nofollow(path: Path, root: Path, *, max_bytes: int = 4 * 1024 * 1024) -> Any:
    if path.is_symlink() or not path.is_file():
        return None
    try:
        if not path.resolve().is_relative_to(root):
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(path), flags)
        try:
            raw = os.read(fd, max_bytes)
        finally:
            os.close(fd)
        text = raw.decode("utf-8", errors="replace").strip()
        return json.loads(text) if text else None
    except Exception:  # noqa: BLE001
        return None


def _check_epic_post_verify_on_disk(root: Path, epic_token: str) -> bool:
    if not epic_token:
        return False
    target_cf = epic_token.casefold()
    matched_ep: Any | None = None
    for ep in _discover_epics_offline(root):
        fm = _read_epic_frontmatter(ep, root)
        ep_id = _normalize_epic_token(fm.get("id") or ep.name)
        if ep.name.casefold() != target_cf and ep_id.casefold() != target_cf:
            continue
        matched_ep = ep
        if _is_entry_post_verify(fm):
            return True
        break

    board_dir = cns_config.resolve_repo_state_dir(root, ".cns-board", ".eos-board")
    if not board_dir.is_symlink() and board_dir.is_dir() and board_dir.resolve().is_relative_to(root):
        phases_doc = _read_safe_json_nofollow(board_dir / "epic_phases.json", root)
        if isinstance(phases_doc, Mapping):
            ep_map = phases_doc.get("epics") if isinstance(phases_doc.get("epics"), Mapping) else phases_doc
            if isinstance(ep_map, Mapping):
                for k, rec in ep_map.items():
                    if str(k).casefold() != target_cf or not isinstance(rec, Mapping):
                        continue
                    if not _is_entry_post_verify(rec):
                        continue
                    if bool(rec.get("auto_stamped")) and not bool(rec.get("explicit")) and matched_ep is not None:
                        known = {str(c).strip() for c in (rec.get("known_card_ids") or ()) if str(c).strip()}
                        if known and (matched_ep.work).is_dir():
                            try:
                                has_unseen_todo = False
                                for p in matched_ep.work.glob("*.md"):
                                    if p.stem not in known and not p.is_symlink():
                                        parsed = epic_mod.parse_card(p)
                                        if not parsed.error and parsed.status == "todo":
                                            has_unseen_todo = True
                                            break
                                if has_unseen_todo:
                                    continue
                            except Exception:
                                pass
                    return True

        sent_dir = board_dir / "sentinels"
        if not sent_dir.is_symlink() and sent_dir.is_dir() and sent_dir.resolve().is_relative_to(root):
            sent_file = sent_dir / f"{epic_token.strip().lower()}.json"
            sent_doc = _read_safe_json_nofollow(sent_file, root)
            if isinstance(sent_doc, Mapping) and _is_entry_post_verify(sent_doc):
                return True

    return False


def _check_card_quarantined_on_disk(root: Path, card_id: str | None) -> bool:
    cid = str(card_id or "").strip()
    if not cid:
        return False
    if "/" in cid or "\\" in cid or ".." in cid:
        return True
    try:
        epics = _discover_epics_offline(root)
    except Exception:
        return True
    for ep in epics:
        try:
            card_path = ep.work / f"{cid}.md"
            if not card_path.exists() and not card_path.is_symlink():
                continue
            if ep.root.is_symlink() or ep.eos.is_symlink() or ep.work.is_symlink():
                return True
            if card_path.is_symlink() or not card_path.is_file():
                return True
            if not card_path.resolve().is_relative_to(root):
                return True
            card = epic_mod.parse_card(card_path)
            if getattr(card, "error", None):
                return True
            if bool(card.meta.get("quarantine", False)):
                return True
            fm = _read_epic_frontmatter(ep, root, raise_on_error=True)
            ep_kind = _normalize_token(fm.get("kind"))
            if ep_kind == "triage_inbox" and not bool(card.meta.get("human_promoted", False)):
                return True
        except Exception:
            return True
    return False


def _parse_event_timestamp(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _classify_cycle_phase(ev: Mapping[str, Any]) -> str | None:
    for key in ("phase", "event_kind", "kind", "event_type", "action", "outcome", "status"):
        tok = _normalize_token(ev.get(key))
        if not tok:
            continue
        if tok in _CYCLE_REWIND_TOKENS:
            return "rewind"
        if tok in _CYCLE_FAIL_TOKENS:
            return "fail"
        if tok in _CYCLE_AUTOPILOT_TOKENS:
            return "autopilot"
        if tok in _CYCLE_REFLEX_TOKENS:
            return "reflex"
    return None


# ---------------------------------------------------------------------------
# 2. Control-Loop Authority & Multi-Swarm Router
# ---------------------------------------------------------------------------


def resolve_target_swarm_supervision(
    active_swarms_or_topo_info: Mapping[str, Any] | Iterable[Mapping[str, Any]],
    target_epic: str | Path | None = None,
    *,
    autopilot_enabled: bool = True,
) -> tuple[bool, bool]:
    """Compute ``(target_has_active_swarm, autopilot_supervises_target)`` for a target epic.

    - If ``target_epic`` has no active swarm entry, returns ``(False, bool(autopilot_enabled))``
      so disjoint uncontested epics can be dispatched by Autopilot even when other epics
      hold unrelated swarms.
    - If ``target_epic`` has an active swarm entry, returns ``(True, True)`` ONLY when every
      active swarm entry on that epic carries ``managed_by_autopilot=True`` with a valid
      ``supervisor_run_id``; otherwise returns ``(True, False)`` (unsupervised manual swarm
      blocks uncoordinated Autopilot).
    """
    if isinstance(active_swarms_or_topo_info, Mapping):
        raw_swarms = active_swarms_or_topo_info.get("active_swarms") or ()
        eff_ap = bool(active_swarms_or_topo_info.get("autopilot_enabled", autopilot_enabled))
    else:
        raw_swarms = active_swarms_or_topo_info
        eff_ap = bool(autopilot_enabled)
    swarms = [dict(s) for s in raw_swarms if isinstance(s, Mapping)]
    clean_target = _normalize_epic_token(target_epic)
    if clean_target:
        target_cf = clean_target.casefold()
        for sw in swarms:
            if str(sw.get("epic") or "").casefold() == target_cf:
                supervised = bool(sw.get("supervised_by_autopilot")) and not bool(
                    sw.get("has_unsupervised_swarm")
                )
                return True, supervised
        return False, eff_ap
    if not swarms:
        return False, eff_ap
    all_supervised = all(
        bool(sw.get("supervised_by_autopilot")) and not bool(sw.get("has_unsupervised_swarm"))
        for sw in swarms
    )
    return True, all_supervised


def detect_active_topology(
    repo_root: Path | str,
    *,
    active_swarms: Iterable[str | Mapping[str, Any]] | None = None,
    has_cos: bool = False,
    autopilot_enabled: bool = False,
    reflex_enabled: bool = False,
    target_epic: str | Path | None = None,
) -> dict[str, Any]:
    """Detect the active SwarmCNS control topology for ``repo_root``.

    Precedence across the 5 canonical topologies:
      1. ``hybrid_cos_swarm``: ``has_cos=True`` and at least 1 active swarm.
      2. ``cos``: ``has_cos=True`` and 0 active swarms.
      3. ``multi_swarm``: 2+ concurrent active swarms (without CoS).
      4. ``autopilot_reflex``: Autopilot and/or $0 Reflex active (without CoS and <2 swarms).
      5. ``solo``: Human-only default.
    """
    root = Path(repo_root).expanduser().resolve()
    warnings: list[str] = []

    if active_swarms is not None:
        swarms = _normalize_active_swarms(active_swarms)
        eff_cos = bool(has_cos)
        eff_autopilot = bool(autopilot_enabled)
        eff_reflex = bool(reflex_enabled)
        watcher_seen = False
    else:
        swarms, pres_cos, pres_ap, watcher_seen = _probe_presence_swarms_and_roles(root, warnings)
        repo_cos, repo_ap, repo_rx = _probe_repo_control_flags(root, warnings)
        eff_cos = bool(has_cos or pres_cos or repo_cos)
        eff_autopilot = bool(autopilot_enabled or pres_ap or repo_ap)
        eff_reflex = bool(reflex_enabled or repo_rx)

    active_epic_ids = [s["epic"] for s in swarms]
    swarm_count = len(active_epic_ids)

    if eff_cos and swarm_count >= 1:
        topology = "hybrid_cos_swarm"
    elif eff_cos:
        topology = "cos"
    elif swarm_count >= 2:
        topology = "multi_swarm"
    elif eff_autopilot or eff_reflex:
        topology = "autopilot_reflex"
    else:
        topology = "solo"

    target_has_active_swarm, autopilot_supervises_target = resolve_target_swarm_supervision(
        swarms,
        target_epic=target_epic,
        autopilot_enabled=eff_autopilot,
    )
    primary_owner = TOPOLOGY_PRIMARY_DISPATCHER.get(topology) or "human"
    if target_epic is not None:
        if topology == "autopilot_reflex" and target_has_active_swarm and not autopilot_supervises_target:
            primary_owner = "swarm_coordinator"
        elif topology == "multi_swarm" and autopilot_supervises_target:
            primary_owner = "autopilot"

    return {
        "repo_root": str(root),
        "topology": topology,
        "has_cos": eff_cos,
        "autopilot_enabled": eff_autopilot,
        "reflex_enabled": eff_reflex,
        "active_swarms": swarms,
        "active_epic_ids": active_epic_ids,
        "swarm_count": swarm_count,
        "target_has_active_swarm": target_has_active_swarm,
        "autopilot_supervises_target": autopilot_supervises_target,
        "primary_owner": primary_owner,
        "watcher_active_detected": watcher_seen,
        "warnings": warnings,
    }


def resolve_single_owner_authority(
    topology: str,
    event_kind: str,
) -> dict[str, Any]:
    """Return the exact single primary owner and escalation path for ``(topology, event_kind)``.

    Ensures zero CoS-vs-Autopilot-vs-Swarm-vs-Reflex double-dispatch wars:
    every ``(topology, event_kind)`` pair resolves to exactly ONE ``primary_owner``
    plus an explicit list of ``forbidden_competing_actors`` and a bounded
    ``escalation_path`` terminating at ``human``.
    """
    norm_event = _normalize_token(event_kind) or "unknown"
    if topology not in TOPOLOGIES:
        return {
            "topology": topology,
            "event_kind": norm_event,
            "primary_owner": "human",
            "secondary_signal_actor": None,
            "can_auto_dispatch": False,
            "escalation_path": ["human"],
            "forbidden_competing_actors": ["cos", "autopilot", "reflex", "swarm_coordinator"],
            "reason": f"Unknown topology {topology!r}; failed closed to human ownership.",
        }

    is_human_only_event = norm_event in _HUMAN_ONLY_EVENT_KINDS
    is_dispatchable = norm_event in _DISPATCHABLE_EVENT_KINDS
    primary_auto = TOPOLOGY_PRIMARY_DISPATCHER.get(topology)

    if is_human_only_event or primary_auto is None or not is_dispatchable:
        primary_owner = "human"
        can_auto_dispatch = False
        escalation_path = ["human"]
        secondary = "reflex" if (topology == "autopilot_reflex" and norm_event in _QUARANTINE_EVENT_KINDS) else None
        forbidden = [a for a in CONTROL_ACTORS if a != "human"]
        if primary_auto is None:
            reason = f"Solo topology reserves execution authority strictly for 'human' on {norm_event!r}."
        elif is_human_only_event:
            reason = f"Event {norm_event!r} requires human triage/adjudication and never auto-dispatches."
        else:
            reason = f"Event {norm_event!r} is non-dispatchable under automated authority; owned by 'human'."
    else:
        primary_owner = primary_auto
        can_auto_dispatch = True
        secondary = "reflex" if topology == "autopilot_reflex" else None
        forbidden = [a for a in CONTROL_ACTORS if a not in ("human", primary_owner)]
        if topology == "hybrid_cos_swarm":
            escalation_path = ["cos", "human"]
            reason = (
                f"Hybrid CoS+Swarm topology assigns single dispatch & routing authority to 'cos' "
                f"for {norm_event!r}; swarm_coordinator/autopilot/reflex cannot double-dispatch."
            )
        elif topology == "multi_swarm":
            escalation_path = ["swarm_coordinator", "human"]
            reason = (
                f"Multi-Swarm topology assigns single epic-scoped dispatch authority to "
                f"'swarm_coordinator' for {norm_event!r}."
            )
        elif topology == "autopilot_reflex":
            escalation_path = ["autopilot", "human"]
            reason = (
                f"Autopilot+Reflex topology assigns single dispatch authority to 'autopilot' "
                f"for {norm_event!r} ($0 'reflex' only classifies/signals)."
            )
        else:  # "cos"
            escalation_path = ["cos", "human"]
            reason = f"CoS topology assigns single dispatch authority to 'cos' for {norm_event!r}."

    return {
        "topology": topology,
        "event_kind": norm_event,
        "primary_owner": primary_owner,
        "secondary_signal_actor": secondary,
        "can_auto_dispatch": can_auto_dispatch,
        "escalation_path": escalation_path,
        "forbidden_competing_actors": forbidden,
        "reason": reason,
    }


def _extract_event_epic_and_card(ev: Mapping[str, Any]) -> tuple[str, str, str]:
    """Extract ``(epic_id, card_id, card_uid)`` from a dispatch/reflex/attempt event."""
    eid = str(ev.get("epic_id") or ev.get("epic") or "").strip()
    cid = str(ev.get("card_id") or ev.get("card") or "").strip()
    cuid = str(ev.get("card_uid") or "").strip()
    if cuid and "/" in cuid:
        left, right = cuid.split("/", 1)
        eid = eid or left.strip()
        cid = cid or right.strip()
    if cid and "/" in cid:
        left, right = cid.split("/", 1)
        eid = eid or left.strip()
        cid = right.strip()
    if not cid or not eid:
        for key in ("card_hop_key", "target_key", "chain_id"):
            raw = str(ev.get(key) or "").strip()
            if not raw:
                continue
            for pfx in ("card:", "wake_on:"):
                if raw.startswith(pfx):
                    raw = raw[len(pfx) :].strip()
            if raw.startswith(("board:", "budget:", "schedule:", "/")):
                continue
            if "/" in raw:
                left, right = raw.split("/", 1)
                left_s = left.strip()
                right_s = right.strip()
                if right_s:
                    eid = eid or left_s
                    cid = cid or right_s
                    break
    eff_uid = f"{eid}/{cid}" if (eid and cid) else ""
    return eid, cid, eff_uid


def _extract_event_card_id(ev: Mapping[str, Any]) -> str:
    _, cid, _ = _extract_event_epic_and_card(ev)
    return cid


def _normalize_card_target(
    card_id: str | None = None,
    epic_id: str | None = None,
    card_uid: str | None = None,
) -> tuple[str, str, str]:
    """Normalize ``(epic_id, card_id, card_uid)`` filter arguments."""
    target_uid = str(card_uid or "").strip()
    target_epic = str(epic_id or "").strip()
    target_card = str(card_id or "").strip()
    if "/" in target_card:
        left, right = target_card.split("/", 1)
        target_uid = target_uid or target_card
        target_epic = target_epic or left.strip()
        target_card = right.strip()
    if target_uid and "/" in target_uid:
        left, right = target_uid.split("/", 1)
        target_epic = target_epic or left.strip()
        target_card = target_card or right.strip()
    if target_epic and target_card and not target_uid:
        target_uid = f"{target_epic}/{target_card}"
    return target_epic, target_card, target_uid


def _event_matches_card_target(
    ev_epic: str,
    ev_card: str,
    *,
    target_epic: str,
    target_card: str,
) -> bool:
    """Match by ``(epic_id, card_id)``, falling back only when legacy records lack epic metadata."""
    if not ev_card:
        return False
    if target_card and ev_card != target_card:
        return False
    if target_epic and ev_epic and ev_epic != target_epic:
        return False
    return True


def collect_dispatch_cycle_history(
    repo_root: Path | str,
    *,
    card_id: str | None = None,
    epic_id: str | None = None,
    card_uid: str | None = None,
) -> list[dict[str, Any]]:
    """Collect offline dispatch/fail/rewind cycle history from reflex, autopilot journal, and rewind attempts."""
    root = Path(repo_root).expanduser().resolve()
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    if local_dir.is_symlink() or not local_dir.is_dir():
        return []
    try:
        if not local_dir.resolve().is_relative_to(root):
            return []
    except OSError:
        return []

    target_epic, target_card, _target_uid = _normalize_card_target(card_id, epic_id, card_uid)
    events: list[dict[str, Any]] = []

    rx_state = _read_safe_json_nofollow(local_dir / "reflex_state.json", root)
    if isinstance(rx_state, Mapping):
        for item in rx_state.get("dedup_history") or ():
            if not isinstance(item, Mapping):
                continue
            eid, cid, cuid = _extract_event_epic_and_card(item)
            if not _event_matches_card_target(eid, cid, target_epic=target_epic, target_card=target_card):
                continue
            ev = dict(item)
            ev["card_id"] = cid
            if eid:
                ev["epic_id"] = eid
            if cuid:
                ev["card_uid"] = cuid
            if not ev.get("phase"):
                ev["phase"] = "reflex"
            events.append(ev)

    journal_doc = _read_safe_json_nofollow(local_dir / "autopilot_journal.json", root)
    if isinstance(journal_doc, Mapping) and isinstance(journal_doc.get("entries"), Mapping):
        for entry in journal_doc["entries"].values():
            if not isinstance(entry, Mapping):
                continue
            eid, cid, cuid = _extract_event_epic_and_card(entry)
            if not _event_matches_card_target(eid, cid, target_epic=target_epic, target_card=target_card):
                continue
            created_at = entry.get("created_at") or entry.get("updated_at")
            events.append(
                {
                    "card_id": cid,
                    "epic_id": eid,
                    **({"card_uid": cuid} if cuid else {}),
                    "phase": "autopilot",
                    "timestamp": created_at,
                }
            )
            j_phase = str(entry.get("phase") or "").strip().upper()
            updated_at = entry.get("updated_at") or created_at
            is_fail_phase = j_phase in (
                "HELD",
                "REWOUND_TODO",
                "FAILED",
                "ABORTED",
                "TIMED_OUT",
                "CRASHED",
                "ERROR",
            )
            is_rewind_phase = j_phase in ("REWOUND_TODO", "ROLLED_BACK")
            if is_fail_phase or int(entry.get("retries_used") or 0) > 0:
                events.append(
                    {
                        "card_id": cid,
                        "epic_id": eid,
                        **({"card_uid": cuid} if cuid else {}),
                        "phase": "fail",
                        "timestamp": updated_at,
                    }
                )
            if is_rewind_phase:
                events.append(
                    {
                        "card_id": cid,
                        "epic_id": eid,
                        **({"card_uid": cuid} if cuid else {}),
                        "phase": "rewind",
                        "timestamp": updated_at,
                    }
                )

    attempts_root = local_dir / "attempts"
    if not attempts_root.is_symlink() and attempts_root.is_dir():
        try:
            if attempts_root.resolve().is_relative_to(root):
                for ep_dir in sorted(attempts_root.iterdir()):
                    if ep_dir.is_symlink() or not ep_dir.is_dir():
                        continue
                    for card_dir in sorted(ep_dir.iterdir()):
                        if card_dir.is_symlink() or not card_dir.is_dir():
                            continue
                        if target_card and card_dir.name != target_card:
                            continue
                        for jf in sorted(card_dir.glob("epoch_*.json")):
                            rec = _read_safe_json_nofollow(jf, root)
                            if not isinstance(rec, Mapping):
                                continue
                            rcid = str(rec.get("card_id") or card_dir.name).strip()
                            reid = str(rec.get("epic_id") or ep_dir.name).strip()
                            if not _event_matches_card_target(
                                reid,
                                rcid,
                                target_epic=target_epic,
                                target_card=target_card,
                            ):
                                continue
                            events.append(
                                {
                                    "card_id": rcid,
                                    "epic_id": reid,
                                    **({"card_uid": f"{reid}/{rcid}"} if reid and rcid else {}),
                                    "phase": "rewind",
                                    "timestamp": rec.get("archived_at") or rec.get("created_at") or jf.stat().st_mtime,
                                }
                            )
        except OSError:
            pass

    return events


def detect_cyclic_dispatch_deadlock(
    history_events: Iterable[Mapping[str, Any]],
    *,
    card_id: str | None,
    epic_id: str | None = None,
    card_uid: str | None = None,
    max_cycles: int = 2,
    window_seconds: int = 3600,
) -> dict[str, Any]:
    """Detect cyclic ``reflex -> autopilot -> fail -> rewind -> reflex`` deadlocks.

    Filters ``history_events`` to ``card_uid`` / ``(epic_id, card_id)`` (if given) within the rolling
    ``window_seconds`` window anchored at the newest timestamp in the filtered
    stream (deterministic without wall-clock dependence). Counts closed failure/rewind
    dispatch cycles and trips when ``cycle_count >= max(1, max_cycles)``.
    """
    target_epic, clean_card, target_uid = _normalize_card_target(card_id, epic_id, card_uid)
    eff_max_cycles = max(1, int(max_cycles)) if not isinstance(max_cycles, bool) else 2
    eff_window = max(1, int(window_seconds)) if not isinstance(window_seconds, bool) else 3600

    matched: list[tuple[int, float | None, Mapping[str, Any]]] = []
    for idx, ev in enumerate(history_events or ()):
        if not isinstance(ev, Mapping):
            continue
        ev_epic, ev_card, _ev_uid = _extract_event_epic_and_card(ev)
        if clean_card and ev_card and ev_card != clean_card:
            continue
        if clean_card and not ev_card:
            continue
        if target_epic and ev_epic and ev_epic != target_epic:
            continue
        ts = None
        for tkey in ("timestamp", "ts", "at", "created_at"):
            if tkey in ev:
                ts = _parse_event_timestamp(ev.get(tkey))
                if ts is not None:
                    break
        matched.append((idx, ts, ev))

    parsed_ts = [ts for _, ts, _ in matched if ts is not None]
    if parsed_ts:
        latest_ts = max(parsed_ts)
        cutoff = latest_ts - float(eff_window)
        windowed = [item for item in matched if item[1] is None or item[1] >= cutoff]
        windowed.sort(key=lambda item: (item[1] if item[1] is not None else latest_ts, item[0]))
    else:
        windowed = matched

    cycle_count = 0
    saw_entry = False
    saw_fail = False
    observed_phases: list[str] = []

    for _, _, ev in windowed:
        phase = _classify_cycle_phase(ev)
        if phase is None:
            continue
        observed_phases.append(phase)
        if phase in ("reflex", "autopilot"):
            if saw_entry and saw_fail:
                # Previous dispatch iteration failed without an explicit rewind before re-entry.
                cycle_count += 1
                saw_fail = False
            saw_entry = True
        elif phase == "fail":
            if saw_entry:
                saw_fail = True
        elif phase == "rewind":
            if saw_entry:
                cycle_count += 1
                saw_entry = False
                saw_fail = False

    if saw_entry and saw_fail:
        # Count consecutive trailing fail only if an earlier cycle already tripped or it's already >=2 phases
        # Wait: if `[reflex, autopilot, fail, rewind, reflex, autopilot, fail]` -> 1 rewind + 1 trailing fail = 2 cycles.
        if cycle_count >= 1:
            cycle_count += 1

    detected = cycle_count >= eff_max_cycles
    label = target_uid or clean_card or "<card>"
    if detected:
        reason = (
            f"Detected {cycle_count} cyclic dispatch/fail/rewind iteration(s) for "
            f"{label} within {eff_window}s (threshold={eff_max_cycles}); halting loop."
        )
    else:
        reason = (
            f"No cyclic deadlock ({cycle_count}/{eff_max_cycles} cycle(s) observed for "
            f"{label} within {eff_window}s)."
        )

    return {
        "cyclic_loop_detected": detected,
        "card_id": clean_card or None,
        "epic_id": target_epic or None,
        "card_uid": target_uid or None,
        "cycle_count": cycle_count,
        "max_cycles": eff_max_cycles,
        "window_seconds": eff_window,
        "events_in_window": len(windowed),
        "phases_observed": observed_phases,
        "reason": reason,
    }


def route_control_event(
    repo_root: Path | str,
    *,
    event_kind: str,
    actor: str,
    target_epic: str | None = None,
    card_id: str | None = None,
    item_quarantined: bool = False,
    target_swarm_post_verify: bool = False,
    active_swarms: Iterable[str | Mapping[str, Any]] | None = None,
    history_events: Iterable[Mapping[str, Any]] = (),
    has_cos: bool = False,
    autopilot_enabled: bool = False,
    reflex_enabled: bool = False,
    watcher_active: bool = True,
    explicit_human_override: bool | None = None,
) -> dict[str, Any]:
    """Plan and adjudicate a control-loop routing decision across topologies and swarms.

    Combines ``detect_active_topology``, ``resolve_single_owner_authority``,
    ``detect_cyclic_dispatch_deadlock``, and ``evaluate_control_loop_authority_gate``
    to return a single structured routing verdict with ``decision``, ``owner``,
    ``route_target`` (e.g. ``--to-epic <EPIC>`` or ``owner_inbox_hold``),
    ``reason``, and ``topology``.
    """
    root = Path(repo_root).expanduser().resolve()
    norm_event = _normalize_token(event_kind) or "unknown"
    norm_actor = _normalize_actor(actor)
    clean_target_epic = _normalize_epic_token(target_epic)

    topo_info = detect_active_topology(
        root,
        active_swarms=active_swarms,
        has_cos=has_cos,
        autopilot_enabled=autopilot_enabled,
        reflex_enabled=reflex_enabled,
        target_epic=clean_target_epic or None,
    )
    topology = str(topo_info["topology"])
    swarm_entries: list[dict[str, Any]] = list(topo_info["active_swarms"])
    active_epic_ids: list[str] = list(topo_info["active_epic_ids"])

    # Determine target swarm liveness, supervision status, and post-verify freeze status.
    target_swarm_active = False
    swarm_entry_post_verify = False
    matched_swarm_entry: dict[str, Any] | None = None
    if clean_target_epic:
        target_cf = clean_target_epic.casefold()
        for sw in swarm_entries:
            if str(sw.get("epic") or "").casefold() == target_cf:
                target_swarm_active = True
                matched_swarm_entry = sw
                if bool(sw.get("post_verify")):
                    swarm_entry_post_verify = True
                break
    if target_swarm_active and matched_swarm_entry is not None:
        eff_ap_supervises = bool(matched_swarm_entry.get("supervised_by_autopilot")) and not bool(
            matched_swarm_entry.get("has_unsupervised_swarm")
        )
    elif clean_target_epic:
        eff_ap_supervises = bool(norm_actor == "autopilot" and topo_info.get("autopilot_enabled"))
    else:
        eff_ap_supervises = bool(
            topo_info.get("autopilot_supervises_target")
            if swarm_entries
            else (norm_actor == "autopilot" and topo_info.get("autopilot_enabled"))
        )

    disk_post_verify = _check_epic_post_verify_on_disk(root, clean_target_epic) if clean_target_epic else False
    eff_post_verify = bool(target_swarm_post_verify or swarm_entry_post_verify or disk_post_verify)

    disk_quarantined = _check_card_quarantined_on_disk(root, card_id)
    eff_quarantined = bool(item_quarantined or (norm_event in _QUARANTINE_EVENT_KINDS) or disk_quarantined)

    cycle_info = detect_cyclic_dispatch_deadlock(
        history_events,
        card_id=card_id,
        epic_id=clean_target_epic or None,
    )
    cyclic_detected = bool(cycle_info["cyclic_loop_detected"])

    authority = resolve_single_owner_authority(topology, norm_event)

    gate_decision = evaluate_control_loop_authority_gate(
        topology=topology,
        actor=norm_actor,
        item_quarantined=eff_quarantined,
        target_swarm_post_verify=eff_post_verify,
        cyclic_loop_detected=cyclic_detected,
        watcher_active=bool(watcher_active),
        target_has_active_swarm=target_swarm_active,
        autopilot_supervises_target=eff_ap_supervises,
    )

    decision = gate_decision
    if norm_actor == "human" and explicit_human_override is False and (eff_quarantined or eff_post_verify):
        decision = "hold_quarantine_for_triage" if eff_quarantined else "queue_next_wave_hold"
    elif norm_actor != "human" and decision == "allow_dispatch" and not authority["can_auto_dispatch"]:
        decision = "hold_for_human_triage"

    # Resolve authoritative next-step owner and route_target.
    if decision == "halt_cyclic_deadlock":
        owner = "human"
        route_target = "owner_inbox_hold"
        reason = cycle_info["reason"]
    elif decision == "hold_quarantine_for_triage":
        owner = "human"
        route_target = "owner_inbox_hold"
        reason = (
            f"Quarantined item ({card_id or norm_event}) cannot be dispatched by {norm_actor!r}; "
            "held in #1 Inbox for human triage."
        )
    elif decision == "hold_for_human_triage":
        owner = "human"
        route_target = "owner_inbox_hold"
        if not bool(watcher_active):
            reason = (
                f"No active watcher running; holding {norm_event!r} in Owner Inbox "
                "so notices are not dropped silently."
            )
        else:
            reason = authority["reason"]
    elif decision == "queue_next_wave_hold":
        owner = str(authority["primary_owner"])
        route_target = f"queue_next_wave:{clean_target_epic}" if clean_target_epic else "queue_next_wave"
        reason = (
            f"Target swarm {clean_target_epic or '<swarm>'} is in post-verification freeze; "
            f"queued for next wave instead of unsafe late injection (non-human actor {norm_actor!r})."
        )
    elif decision == "deny_non_authoritative_actor":
        owner = str(authority["primary_owner"])
        if topology == "autopilot_reflex" and target_swarm_active and not eff_ap_supervises:
            owner = "swarm_coordinator"
        elif topology == "multi_swarm" and eff_ap_supervises:
            owner = "autopilot"
        route_target = "owner_inbox_hold" if owner == "human" else f"delegate_to:{owner}"
        reason = (
            f"Actor {norm_actor!r} lacks dispatch authority in topology {topology!r}; "
            f"single authoritative owner is {owner!r} (prevents double-dispatch war)."
        )
    else:
        # allow_dispatch or allow_human_override
        owner = norm_actor
        if clean_target_epic:
            if target_swarm_active:
                route_target = f"--to-epic {clean_target_epic}"
                reason = (
                    f"Authorized {norm_actor!r} routing {norm_event!r} into active pre-verify "
                    f"swarm via --to-epic {clean_target_epic}."
                )
            elif active_epic_ids and topology in ("multi_swarm", "hybrid_cos_swarm"):
                route_target = f"offline_epic_queue:{clean_target_epic}"
                reason = (
                    f"Target epic {clean_target_epic} has no active swarm session; "
                    "queued to epic intake instead of live --to-epic."
                )
            else:
                route_target = f"--to-epic {clean_target_epic}"
                reason = f"Authorized {norm_actor!r} targeting {clean_target_epic} via --to-epic {clean_target_epic}."
        elif topology == "hybrid_cos_swarm" and len(active_epic_ids) == 1:
            inferred_epic = active_epic_ids[0]
            route_target = f"--to-epic {inferred_epic}"
            clean_target_epic = inferred_epic
            target_swarm_active = True
            reason = f"Authorized {norm_actor!r} routing {norm_event!r} to sole active swarm --to-epic {inferred_epic}."
        elif topology == "autopilot_reflex":
            route_target = "local_autopilot_dispatch"
            reason = f"Authorized {norm_actor!r} executing local autopilot dispatch for {norm_event!r}."
        elif norm_actor == "human":
            route_target = "human_direct_dispatch"
            reason = f"Human sovereign dispatch authorized for {norm_event!r}."
        else:
            route_target = f"{norm_actor}_dispatch"
            reason = f"Authorized {norm_actor!r} dispatch for {norm_event!r} in topology {topology!r}."

        if decision == "allow_human_override":
            reason = f"Explicit human override authorized: {reason}"

    return {
        "decision": decision,
        "allowed": decision in ("allow_dispatch", "allow_human_override"),
        "owner": owner,
        "primary_authority": str(authority["primary_owner"]),
        "route_target": route_target,
        "target_epic": clean_target_epic or None,
        "target_swarm_active": target_swarm_active,
        "target_has_active_swarm": target_swarm_active,
        "autopilot_supervises_target": eff_ap_supervises,
        "target_swarm_post_verify": eff_post_verify,
        "item_quarantined": eff_quarantined,
        "cyclic_loop_detected": cyclic_detected,
        "cycle_count": int(cycle_info["cycle_count"]),
        "watcher_active": bool(watcher_active),
        "topology": topology,
        "actor": norm_actor,
        "event_kind": norm_event,
        "escalation_path": list(authority["escalation_path"]),
        "requires_explicit_override": decision == "allow_human_override",
        "reason": reason,
    }


# ---------------------------------------------------------------------------
# 3. Loopback Antigravity ConversationService Helpers (via cns_llm_router)
# ---------------------------------------------------------------------------

_CONVERSATION_METHOD_RE = re.compile(r"^[A-Za-z0-9_]+$")


def resolve_antigravity_ls_config(
    *,
    ls_address: str | None = None,
    csrf_token: str | None = None,
    conversation_id: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, str] | None:
    """Resolve and strictly loopback-validate Antigravity ConversationService credentials.

    Returns ``None`` if required credentials are absent or if ``ls_address`` is not
    strictly loopback (``127.0.0.1`` / ``localhost`` / ``::1``).
    """
    src_env = env if env is not None else os.environ
    raw_addr = str(ls_address if ls_address is not None else src_env.get("ANTIGRAVITY_LS_ADDRESS", "")).strip()
    raw_csrf = str(csrf_token if csrf_token is not None else src_env.get("ANTIGRAVITY_CSRF_TOKEN", "")).strip()
    raw_cid = str(
        conversation_id if conversation_id is not None else src_env.get("ANTIGRAVITY_CONVERSATION_ID", "")
    ).strip()
    if not raw_addr or not raw_csrf or not raw_cid:
        return None
    if "://" not in raw_addr:
        raw_url = f"http://{raw_addr}"
    else:
        raw_url = raw_addr
    try:
        import cns_llm_router
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_llm_router

    try:
        safe_base = cns_llm_router.validate_outbound_llm_url(
            raw_url,
            provider="openai_compat",
            allow_loopback_http=True,
            resolve_dns=False,
        )
    except cns_llm_router.LlmRouterError:
        return None
    # Verify host is strictly loopback (never remote HTTPS).
    host_part = safe_base.split("://", 1)[1].split("/", 1)[0]
    if host_part.startswith("["):
        host_only = host_part[1:].split("]", 1)[0].lower()
    else:
        host_only = host_part.split(":", 1)[0].lower()
    if host_only not in cns_llm_router.LOOPBACK_HOSTS:
        return None
    return {
        "base_url": safe_base.rstrip("/"),
        "csrf_token": raw_csrf,
        "conversation_id": raw_cid,
    }


def invoke_antigravity_conversation_service(
    method: str,
    payload: Mapping[str, Any],
    *,
    ls_address: str | None = None,
    csrf_token: str | None = None,
    conversation_id: str | None = None,
    env: Mapping[str, str] | None = None,
    timeout_seconds: int = 5,
) -> dict[str, Any]:
    """Invoke a loopback ``product.v1.ConversationService/<method>`` RPC via ``cns_llm_router``."""
    clean_method = str(method or "").strip()
    if not _CONVERSATION_METHOD_RE.fullmatch(clean_method):
        return {
            "ok": False,
            "data": None,
            "http_status": None,
            "error_code": "invalid_method",
            "error": f"Invalid ConversationService method: {method!r}",
        }
    cfg = resolve_antigravity_ls_config(
        ls_address=ls_address,
        csrf_token=csrf_token,
        conversation_id=conversation_id,
        env=env,
    )
    if cfg is None:
        return {
            "ok": False,
            "data": None,
            "http_status": None,
            "error_code": "antigravity_env_unavailable",
            "error": "Antigravity ConversationService loopback environment is unavailable or non-loopback.",
        }
    try:
        import cns_llm_router
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_llm_router

    endpoint = f"{cfg['base_url']}/product.v1.ConversationService/{clean_method}"
    req_payload = dict(payload)
    req_payload.setdefault("conversationId", cfg["conversation_id"])
    headers = {
        "Content-Type": "application/json",
        "Connect-Protocol-Version": "1",
        "x-antigravity-csrf-token": cfg["csrf_token"],
    }
    data, status, err_code, err_msg = cns_llm_router._send_http_json(
        endpoint,
        req_payload,
        headers,
        provider="openai_compat",
        timeout_seconds=max(5, int(timeout_seconds)),
        resolve_dns=False,
    )
    return {
        "ok": err_code == "" and status is not None and 200 <= int(status) < 300,
        "endpoint": endpoint,
        "conversation_id": cfg["conversation_id"],
        "data": data,
        "http_status": status,
        "error_code": err_code,
        "error": err_msg,
    }


def probe_antigravity_conversation_service(
    *,
    ls_address: str | None = None,
    csrf_token: str | None = None,
    conversation_id: str | None = None,
    env: Mapping[str, str] | None = None,
    timeout_seconds: int = 5,
) -> dict[str, Any]:
    """Probe whether the Antigravity loopback ``ConversationService`` is reachable."""
    cfg = resolve_antigravity_ls_config(
        ls_address=ls_address,
        csrf_token=csrf_token,
        conversation_id=conversation_id,
        env=env,
    )
    if cfg is None:
        return {
            "available": False,
            "reason": "antigravity_env_unavailable",
            "endpoint": None,
            "http_status": None,
        }
    res = invoke_antigravity_conversation_service(
        "GetConversation",
        {"conversationId": cfg["conversation_id"]},
        ls_address=ls_address,
        csrf_token=csrf_token,
        conversation_id=conversation_id,
        env=env,
        timeout_seconds=timeout_seconds,
    )
    http_st = res.get("http_status")
    err_code = str(res.get("error_code") or "")
    # Any HTTP response from the loopback ConversationService (200 or ConnectRPC 4xx) proves the listener is alive,
    # whereas transport_error / connection refused means ConversationService is unavailable.
    reachable = bool(res.get("ok")) or (http_st is not None and err_code != "transport_error")
    return {
        "available": reachable,
        "reason": "reachable" if reachable else (err_code or "conversation_service_unreachable"),
        "endpoint": res.get("endpoint"),
        "conversation_id": cfg["conversation_id"],
        "http_status": http_st,
        "error": res.get("error") or "",
    }


__all__ = [
    "AUTHORITY_DECISIONS",
    "CONTROL_ACTORS",
    "TOPOLOGIES",
    "TOPOLOGY_PRIMARY_DISPATCHER",
    "collect_dispatch_cycle_history",
    "detect_active_topology",
    "detect_cyclic_dispatch_deadlock",
    "evaluate_control_loop_authority_gate",
    "invoke_antigravity_conversation_service",
    "is_primary_dispatcher_for_scope",
    "probe_antigravity_conversation_service",
    "resolve_antigravity_ls_config",
    "resolve_single_owner_authority",
    "resolve_target_swarm_supervision",
    "route_control_event",
]
