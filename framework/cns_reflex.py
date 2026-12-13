"""Zero-Token Local Reactive Reflex Tree & Watch-and-Act Engine for EOS (v1.9.0).

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config``) + sibling EOS modules
(zero LLM SDKs, zero network imports, zero ``shell=True``, zero ``eval``/``exec``,
zero ``framework/`` -> ``modules/`` imports, zero nested ``epic_lock`` /
``board_lock`` / ``mandate_lock`` / ``decision_ledger_lock``).

Extends ``v1.7.0``/``v1.8.0`` mechanical ``wake_on:`` triggers and inbox
quarantine with:
  - Partitioned ``card_hops`` namespace keyed canonically as
    ``card:<epic_id>/<card_id>`` (immune to bounded event-ring FIFO eviction).
  - Global rolling 60-second wakes-per-minute token bucket
    (``DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE = 5``, downward-only via
    ``cns_mandates.load_effective_governance()`` / ``master_policy.yaml``).
  - Watch-and-Act trigger kinds (``cron_tick`` via
    ``cns_triggers.evaluate_card_schedules()``, ``github_issue_opened``,
    ``github_discussion_opened``, ``email_intake_drop``, ``decision_pending``,
    ``decision_resolved``) wired to governance & pending ``DEC-*`` blocking.
"""

from __future__ import annotations

import contextlib
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import threading
import time
from typing import Any, Iterable, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_intake
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_intake

try:
    import cns_mandates
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_mandates

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security

try:
    import cns_triggers
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_triggers


REFLEX_SCHEMA_VERSION = 2

DEFAULT_MAX_REFLEX_HOPS = 3
MIN_REFLEX_HOPS = 1
MAX_REFLEX_HOPS_LIMIT = 20

DEFAULT_COOLDOWN_SECONDS = 60
MIN_COOLDOWN_SECONDS = 0
MAX_COOLDOWN_SECONDS_LIMIT = 86400

DEFAULT_SLOT_CAP = 4
MIN_SLOT_CAP = 1
MAX_SLOT_CAP_LIMIT = 64

DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE = 5
MIN_MAX_REFLEX_WAKES_PER_MINUTE = 1
MAX_WAKE_TIMESTAMPS = 256

DEFAULT_STALE_CLAIM_SECONDS = 1800
MAX_DEDUP_HISTORY = 256
MAX_HOP_ENTRIES = 512
MAX_COOLDOWN_ENTRIES = 512
MAX_PRIVATE_KEYS = 1024
MAX_LOCAL_RULES = 128

WATCH_ACT_TRIGGER_KINDS: tuple[str, ...] = (
    "cron_tick",
    "github_issue_opened",
    "github_discussion_opened",
    "email_intake_drop",
    "decision_pending",
    "decision_resolved",
)

REFLEX_STATE_REL_PATH = ".eos-local/reflex_state.json"
REFLEX_LOCK_REL_PATH = ".eos-local/reflex_state.lock"
LOCAL_REFLEX_CONFIG_REL_PATH = ".eos-local/reflex.yaml"
KILL_SWITCH_REL_PATH = ".eos-local/kill_switch.json"

REFLEX_DISPATCH_GATE_DECISIONS: tuple[str, ...] = (
    "allow_reflex_wake",
    "deny_kill_switch",
    "deny_board_paused",
    "deny_budget_band",
    "deny_untrusted_peer",
    "deny_hop_limit",
    "deny_cooldown",
    "deny_slot_cap",
    "deny_no_trigger",
)

REFLEX_WAKE_CLASSIFICATIONS: tuple[str, ...] = (
    "addressed",
    "failed",
    "approval",
    "local_noop",
)

LLM_WAKE_CLASSIFICATIONS: frozenset[str] = frozenset({
    "addressed",
    "failed",
    "approval",
})

ALLOWING_BUDGET_BANDS: frozenset[str] = frozenset({"green", "amber"})
ALL_BUDGET_BANDS: frozenset[str] = frozenset({"green", "amber", "orange", "red"})

TRUSTED_TIERS: frozenset[str] = frozenset({
    "trusted_owner",
    "local_self",
    "verified_peer",
    "owner",
    "trusted",
})

IMMUTABLE_NOOP_EVENT_TYPES: frozenset[str] = frozenset({
    "budget_orange",
    "budget_red",
})

ALLOWLISTED_INTEL_STREAMS: frozenset[str] = frozenset({
    "competitors",
    "watchlist",
})

FORBIDDEN_RULE_KEYS: frozenset[str] = frozenset({
    "command",
    "cmd",
    "shell",
    "exec",
    "eval",
    "script",
    "code",
    "python",
    "argv",
    "subprocess",
})

_SAFE_ID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}\Z")
_MENTION_RE = re.compile(r"@([A-Za-z0-9][A-Za-z0-9_.-]{0,63})")

_INPROC_STATE_LOCKS_GUARD = threading.Lock()
_INPROC_STATE_LOCKS: dict[str, threading.Lock] = {}


class ReflexError(RuntimeError):
    """Base error for EOS local reflex operations."""


class ReflexStateError(ReflexError):
    """Raised when ``.eos-local/reflex_state.json`` is unsafe, symlinked, or corrupt."""


DEFAULT_REFLEX_RULES: tuple[dict[str, Any], ...] = (
    {
        "id": "card_ready_unclaimed",
        "event_type": "card_ready_unclaimed",
        "classification": "addressed",
        "action": "wake_worker",
        "wake_target": "llm",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 100,
        "description": "Ready unclaimed card with satisfied dependencies.",
    },
    {
        "id": "board_addressed_message",
        "event_type": "board_addressed_message",
        "classification": "addressed",
        "action": "wake_addressed_agent",
        "wake_target": "llm",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 110,
        "description": "Direct @mention or actionable board message awaiting response.",
    },
    {
        "id": "verify_failed",
        "event_type": "verify_failed",
        "classification": "failed",
        "action": "wake_fixer_rewind",
        "wake_target": "llm",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 150,
        "description": "Verification failure routed to fixer or rewind workflow.",
    },
    {
        "id": "ci_failed",
        "event_type": "ci_failed",
        "classification": "failed",
        "action": "wake_fixer_rewind",
        "wake_target": "llm",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 150,
        "description": "CI failure routed to fixer or rewind workflow.",
    },
    {
        "id": "owner_decision_required",
        "event_type": "owner_decision_required",
        "classification": "approval",
        "action": "route_owner_inbox",
        "wake_target": "owner_inbox",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 200,
        "description": "Owner decision required; route to Owner Inbox without auto-executing.",
    },
    {
        "id": "human_only_capability",
        "event_type": "human_only_capability",
        "classification": "approval",
        "action": "route_owner_inbox",
        "wake_target": "owner_inbox",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 200,
        "description": "Human-only capability requested; route to Owner Inbox without auto-executing.",
    },
    {
        "id": "wake_on_ready",
        "event_type": "wake_on_ready",
        "classification": "approval",
        "action": "route_owner_inbox",
        "wake_target": "owner_inbox",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 180,
        "description": "Deferred wake_on: trigger condition met; surface for human confirmation.",
    },
    {
        "id": "budget_orange",
        "event_type": "budget_orange",
        "classification": "local_noop",
        "action": "deterministic_downshift_freeze",
        "wake_target": "none",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 300,
        "description": "Orange budget band: deterministic $0 downshift and launch freeze (zero LLM wake).",
    },
    {
        "id": "budget_red",
        "event_type": "budget_red",
        "classification": "local_noop",
        "action": "deterministic_hard_halt",
        "wake_target": "none",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 310,
        "description": "Red budget band: deterministic $0 hard halt (zero LLM wake).",
    },
    {
        "id": "stale_claim_timeout",
        "event_type": "stale_claim_timeout",
        "classification": "local_noop",
        "action": "deterministic_stale_warning",
        "wake_target": "none",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 90,
        "description": "Stale claim timeout: deterministic $0 reclaim/warning event (zero LLM wake).",
    },
    {
        "id": "board_noise",
        "event_type": "board_noise",
        "classification": "local_noop",
        "action": "suppress_noise",
        "wake_target": "none",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 10,
        "description": "Unaddressed board chatter or heartbeat suppressed at $0.",
    },
    {
        "id": "inbox_new_drop",
        "event_type": "inbox_new_drop",
        "classification": "local_noop",
        "action": "suggest_inbox_triage",
        "wake_target": "none",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 120,
        "description": "$0 suggest-only triage & dedup hint for quarantined INB-* drops (never auto-dispatches).",
    },
    {
        "id": "cron_tick",
        "event_type": "cron_tick",
        "classification": "addressed",
        "action": "wake_scheduled_card",
        "wake_target": "llm",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 130,
        "description": "Coalescing UTC schedule due tick for an eligible non-quarantined card.",
    },
    {
        "id": "github_issue_opened",
        "event_type": "github_issue_opened",
        "classification": "approval",
        "action": "triage_github_issue",
        "wake_target": "owner_inbox",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 170,
        "description": "New GitHub issue opened; surface to Owner Inbox without autonomous live reply.",
    },
    {
        "id": "github_discussion_opened",
        "event_type": "github_discussion_opened",
        "classification": "approval",
        "action": "triage_github_discussion",
        "wake_target": "owner_inbox",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 165,
        "description": "New GitHub discussion opened; surface to Owner Inbox without autonomous live reply.",
    },
    {
        "id": "email_intake_drop",
        "event_type": "email_intake_drop",
        "classification": "local_noop",
        "action": "suggest_inbox_triage",
        "wake_target": "none",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 120,
        "description": "$0 suggest-only triage for quarantined email intake drops (never auto-dispatches coding workers).",
    },
    {
        "id": "decision_pending",
        "event_type": "decision_pending",
        "classification": "approval",
        "action": "route_owner_inbox",
        "wake_target": "owner_inbox",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 210,
        "description": "Pending DEC-* decision awaiting human adjudication; route to Owner Inbox.",
    },
    {
        "id": "decision_resolved",
        "event_type": "decision_resolved",
        "classification": "addressed",
        "action": "wake_unblocked_card",
        "wake_target": "llm",
        "auto_execute": False,
        "enabled": True,
        "cooldown_scope": "target",
        "priority": 140,
        "description": "Resolved DEC-* decision unblocked card; verify no other pending DEC-* remains before waking.",
    },
)


def evaluate_reflex_dispatch_gate(
    board_paused: bool,
    kill_switch_active: bool,
    budget_band_allows: bool,
    cooldown_elapsed: bool,
    within_hop_limit: bool,
    trust_tier_trusted: bool,
    within_slot_cap: bool,
    trigger_matched: bool,
) -> tuple[bool, str]:
    """Pure finite decision gate for local reflex dispatch (Lean 4 decidable).

    Deterministic 256-state truth table (8 boolean inputs -> 9 exact codes).
    Fails closed in strict priority order:
      1. ``deny_kill_switch``
      2. ``deny_board_paused``
      3. ``deny_budget_band``
      4. ``deny_untrusted_peer``
      5. ``deny_hop_limit``
      6. ``deny_cooldown``
      7. ``deny_slot_cap``
      8. ``deny_no_trigger``
    Returns ``(True, "allow_reflex_wake")`` ONLY when all safety, budget,
    trust, hop, cooldown, slot, and trigger preconditions pass.
    """
    if bool(kill_switch_active):
        return (False, "deny_kill_switch")
    if bool(board_paused):
        return (False, "deny_board_paused")
    if not bool(budget_band_allows):
        return (False, "deny_budget_band")
    if not bool(trust_tier_trusted):
        return (False, "deny_untrusted_peer")
    if not bool(within_hop_limit):
        return (False, "deny_hop_limit")
    if not bool(cooldown_elapsed):
        return (False, "deny_cooldown")
    if not bool(within_slot_cap):
        return (False, "deny_slot_cap")
    if not bool(trigger_matched):
        return (False, "deny_no_trigger")
    return (True, "allow_reflex_wake")


def _utc_iso(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clamp_int(raw: Any, *, default: int, minimum: int, maximum: int) -> int:
    if isinstance(raw, bool):
        return default
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return default
    if val < minimum:
        return minimum
    if val > maximum:
        return maximum
    return val


def _is_trust_tier_trusted(trust_tier: Any) -> bool:
    norm = str(trust_tier or "").strip().lower()
    return norm in TRUSTED_TIERS


def _wake_target_for_classification(classification: str) -> str:
    if classification in ("addressed", "failed"):
        return "llm"
    if classification == "approval":
        return "owner_inbox"
    return "none"


def _resolve_repo_root(repo_root: Path | str) -> Path:
    return Path(repo_root).expanduser().resolve()


def _inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _INPROC_STATE_LOCKS_GUARD:
        lock = _INPROC_STATE_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INPROC_STATE_LOCKS[key] = lock
        return lock


def _assert_safe_local_path(root: Path, rel_path: str | Path, *, create_dir: bool = False) -> Path:
    """Verify every ancestor and leaf under ``root`` is symlink-free and inside ``root``."""
    parts = Path(rel_path).parts
    cur = root
    for idx, part in enumerate(parts):
        cur = cur / part
        is_leaf = idx == len(parts) - 1
        if os.path.islink(str(cur)) or cur.is_symlink():
            raise ReflexStateError(f"Refusing symlinked reflex path: {cur}")
        if not is_leaf:
            if cur.exists():
                if not cur.is_dir():
                    raise ReflexStateError(f"Expected directory for reflex path: {cur}")
                resolved = cur.resolve()
                if not resolved.is_relative_to(root):
                    raise ReflexStateError(f"Reflex directory escapes repo root: {resolved}")
            elif create_dir:
                cur.mkdir(parents=True, exist_ok=True)
                try:
                    os.chmod(cur, 0o700)
                except OSError:
                    pass
                resolved = cur.resolve()
                if not resolved.is_relative_to(root):
                    raise ReflexStateError(f"Reflex directory escapes repo root: {resolved}")
            else:
                return root / rel_path
    if cur.exists():
        resolved = cur.resolve()
        if not resolved.is_relative_to(root):
            raise ReflexStateError(f"Reflex path escapes repo root: {resolved}")
    return cur


def _ensure_safe_local_dir(root: Path, *, create: bool) -> Path:
    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        if os.path.islink(str(cand)) or cand.is_symlink():
            raise ReflexStateError(f"Refusing symlinked {cand_name} directory at {cand}")
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    if local_dir.exists():
        if not local_dir.is_dir():
            raise ReflexStateError(f"{local_dir.name} exists and is not a directory: {local_dir}")
        resolved = local_dir.resolve()
        if not resolved.is_relative_to(root):
            raise ReflexStateError(f"{local_dir.name} resolves outside repo root: {resolved}")
        return resolved
    if not create:
        return local_dir
    local_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(local_dir, 0o700)
    except OSError:
        pass
    resolved = local_dir.resolve()
    if not resolved.is_relative_to(root):
        raise ReflexStateError(f"{local_dir.name} resolves outside repo root: {resolved}")
    return resolved


def _validated_local_file(root: Path, rel_path: str, *, create_dir: bool = False) -> Path:
    local_dir = _ensure_safe_local_dir(root, create=create_dir)
    norm_rel = rel_path.replace("\\", "/").lstrip("/")
    for prefix in (".eos-local/", ".cns-local/"):
        if norm_rel.startswith(prefix):
            norm_rel = f"{local_dir.name}/{norm_rel[len(prefix):]}"
            break
    return _assert_safe_local_path(root, norm_rel, create_dir=create_dir)


@contextlib.contextmanager
def _reflex_state_lock(root: Path) -> Iterator[Path]:
    """Acquire dedicated ``.eos-local/reflex_state.lock`` (never nested with epic/board locks)."""
    local_dir = _ensure_safe_local_dir(root, create=True)
    lock_path = local_dir / "reflex_state.lock"
    if lock_path.is_symlink():
        raise ReflexStateError(f"Refusing symlinked reflex lock file: {lock_path}")
    inproc = _inproc_lock_for(lock_path)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_EX)
            yield lock_path
        finally:
            if fcntl is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            os.close(fd)


def _find_shared_repo_config_path(root: Path) -> Path | None:
    for rel in ("eos/cns_repo_config.yaml", "framework/cns_repo_config.yaml", "cns_repo_config.yaml"):
        cand = root / rel
        if cand.is_symlink() or cand.is_file():
            return cand
    return None


def _safe_load_yaml_dict(path: Path, *, label: str) -> tuple[dict[str, Any], list[str]]:
    if path.is_symlink():
        return {}, [f"Refused symlinked {label} at {path.name}"]
    if not path.is_file():
        return {}, []
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return {}, [f"Failed to read {label}: {exc}"]
    if not raw_text.strip():
        return {}, []
    try:
        loaded = cns_config.yaml_safe_load(raw_text)
    except Exception as exc:  # noqa: BLE001
        return {}, [f"Invalid YAML in {label}: {exc}"]
    if loaded is None:
        return {}, []
    if not isinstance(loaded, dict):
        return {}, [f"{label} must be a YAML mapping, got {type(loaded).__name__}"]
    return dict(loaded), []


def _sanitize_declarative_rule(
    raw_rule: Any,
    *,
    default_cooldown: int,
    default_max_hops: int,
    source: str,
    warnings: list[str],
) -> dict[str, Any] | None:
    if not isinstance(raw_rule, dict):
        warnings.append(f"Ignored non-mapping reflex rule in {source}")
        return None
    forbidden = sorted(k for k in raw_rule if str(k).strip().lower() in FORBIDDEN_RULE_KEYS)
    if forbidden:
        warnings.append(f"Rejected unsafe executable keys {forbidden} in {source} reflex rule")
        return None
    rule_id = str(raw_rule.get("id") or raw_rule.get("event_type") or "").strip()
    event_type = str(raw_rule.get("event_type") or rule_id).strip()
    if not rule_id or not _SAFE_ID_RE.fullmatch(rule_id):
        warnings.append(f"Ignored reflex rule with invalid id {rule_id!r} in {source}")
        return None
    if not event_type or not _SAFE_ID_RE.fullmatch(event_type):
        warnings.append(f"Ignored reflex rule with invalid event_type {event_type!r} in {source}")
        return None

    raw_cls = str(raw_rule.get("classification") or "").strip().lower()
    if raw_cls not in REFLEX_WAKE_CLASSIFICATIONS:
        warnings.append(
            f"Ignored reflex rule {rule_id!r} with invalid classification {raw_cls!r} in {source}"
        )
        return None
    if event_type in IMMUTABLE_NOOP_EVENT_TYPES and raw_cls != "local_noop":
        warnings.append(
            f"Refused elevating immutable safety event {event_type!r} from 'local_noop' in {source}"
        )
        raw_cls = "local_noop"

    raw_action = str(raw_rule.get("action") or f"reflex_{rule_id}").strip()
    clean_action = re.sub(r"[^A-Za-z0-9_.-]+", "_", raw_action)[:128].strip("_") or f"reflex_{rule_id}"
    desc = str(raw_rule.get("description") or "").strip()[:240]
    enabled = bool(raw_rule.get("enabled", True))
    cooldown_sec = _clamp_int(
        raw_rule.get("cooldown_seconds"),
        default=default_cooldown,
        minimum=MIN_COOLDOWN_SECONDS,
        maximum=MAX_COOLDOWN_SECONDS_LIMIT,
    )
    max_hops = _clamp_int(
        raw_rule.get("max_hops"),
        default=default_max_hops,
        minimum=MIN_REFLEX_HOPS,
        maximum=MAX_REFLEX_HOPS_LIMIT,
    )
    priority = _clamp_int(raw_rule.get("priority"), default=100, minimum=0, maximum=1000)
    scope = str(raw_rule.get("cooldown_scope") or "target").strip().lower()
    if scope not in ("rule", "target"):
        scope = "rule"

    return {
        "id": rule_id,
        "event_type": event_type,
        "classification": raw_cls,
        "action": clean_action,
        "wake_target": _wake_target_for_classification(raw_cls),
        "auto_execute": False,
        "enabled": enabled,
        "cooldown_seconds": cooldown_sec,
        "max_hops": max_hops,
        "cooldown_scope": scope,
        "priority": priority,
        "source": source,
        "description": desc,
    }


def _raw_master_policy_path() -> Path:
    override = (
        os.environ.get("CNS_MASTER_POLICY_PATH", "").strip()
        or os.environ.get("EOS_MASTER_POLICY_PATH", "").strip()
    )
    if override:
        return Path(override).expanduser()
    global_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    if global_home:
        return Path(global_home).expanduser() / "master_policy.yaml"
    cand_new = Path.home() / ".cns" / "master_policy.yaml"
    if cand_new.exists() or cand_new.is_symlink():
        return cand_new
    cand_old = Path.home() / ".eos" / "master_policy.yaml"
    if cand_old.exists() or cand_old.is_symlink():
        return cand_old
    return cand_new


def _load_master_policy_for_reflex() -> dict[str, Any]:
    raw_mp = _raw_master_policy_path()
    parent = raw_mp.parent
    if os.path.islink(str(raw_mp)) or raw_mp.is_symlink():
        raise ReflexError(f"Refusing symlinked master_policy.yaml: {raw_mp}")
    if parent.name in (".cns", ".cns-local", ".eos", ".eos-local") or (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    ):
        if os.path.islink(str(parent)) or parent.is_symlink():
            raise ReflexError(f"Refusing symlinked master_policy directory: {parent}")
    if not raw_mp.exists():
        return {}
    if not raw_mp.is_file():
        raise ReflexError(f"master_policy.yaml is not a regular file: {raw_mp}")
    try:
        raw_text = raw_mp.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReflexError(f"Failed to read master_policy.yaml ({raw_mp}): {exc}") from exc
    if not raw_text.strip():
        return {}
    try:
        loaded = cns_config.yaml_safe_load(raw_text)
    except Exception as exc:  # noqa: BLE001
        raise ReflexError(f"Invalid YAML in master_policy.yaml ({raw_mp}): {exc}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ReflexError(f"master_policy.yaml ({raw_mp}) must be a YAML mapping")
    return dict(loaded)


def _load_reflex_config(root: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    warnings: list[str] = []
    mp = _load_master_policy_for_reflex()
    mp_reflex_top = mp.get("reflex")
    if mp_reflex_top is not None and not isinstance(mp_reflex_top, dict):
        raise ReflexError("master_policy.yaml 'reflex' section must be a YAML mapping")
    mp_ap_top = mp.get("autopilot")
    if mp_ap_top is not None and not isinstance(mp_ap_top, dict):
        raise ReflexError("master_policy.yaml 'autopilot' section must be a YAML mapping")
    mp_ap_reflex = mp_ap_top.get("reflex") if isinstance(mp_ap_top, dict) else None
    if mp_ap_reflex is not None and not isinstance(mp_ap_reflex, dict):
        raise ReflexError("master_policy.yaml 'autopilot.reflex' section must be a YAML mapping")
    mp_rx_candidates = [src for src in (mp_reflex_top, mp_ap_reflex) if isinstance(src, dict)]

    shared_path = _find_shared_repo_config_path(root)
    shared_doc, shared_warns = (
        _safe_load_yaml_dict(shared_path, label=shared_path.name) if shared_path else ({}, [])
    )
    warnings.extend(shared_warns)

    shared_reflex = shared_doc.get("reflex")
    if shared_reflex is not None and not isinstance(shared_reflex, dict):
        warnings.append("Shared repo config 'reflex' section must be a mapping; ignoring")
        shared_reflex = {}
    shared_reflex = dict(shared_reflex or {})

    local_doc: dict[str, Any] = {}
    if (root / ".cns-local").is_symlink() or (root / ".eos-local").is_symlink():
        warnings.append("Refused symlinked local state directory when loading reflex config")
    else:
        local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
        local_path = local_dir / "reflex.yaml"
        if not local_path.exists():
            alt_dir = root / (".eos-local" if local_dir.name == ".cns-local" else ".cns-local")
            if (alt_dir / "reflex.yaml").exists():
                local_path = alt_dir / "reflex.yaml"
        local_doc, local_warns = _safe_load_yaml_dict(local_path, label=f"{local_path.parent.name}/reflex.yaml")
        warnings.extend(local_warns)

    local_nested = local_doc.get("reflex")
    if local_nested is not None and not isinstance(local_nested, dict):
        warnings.append("Local reflex.yaml 'reflex' section must be a mapping; ignoring")
        local_reflex: dict[str, Any] = {}
    elif isinstance(local_nested, dict) and len(local_doc) == 1:
        local_reflex = dict(local_nested)
    else:
        local_reflex = dict(local_doc)
        if isinstance(local_nested, dict):
            for k, v in local_nested.items():
                local_reflex.setdefault(k, v)

    merged: dict[str, Any] = {}
    explicit_wake_rate_configured = False
    for layer in (shared_reflex, local_reflex):
        for k in (
            "max_reflex_hops",
            "cooldown_seconds",
            "slot_cap",
            "stale_claim_seconds",
            "max_reflex_wakes_per_minute",
        ):
            if k in layer and layer[k] is not None:
                merged[k] = layer[k]
                if k == "max_reflex_wakes_per_minute":
                    explicit_wake_rate_configured = True

    max_reflex_hops = _clamp_int(
        merged.get("max_reflex_hops"),
        default=DEFAULT_MAX_REFLEX_HOPS,
        minimum=MIN_REFLEX_HOPS,
        maximum=MAX_REFLEX_HOPS_LIMIT,
    )
    cooldown_seconds = _clamp_int(
        merged.get("cooldown_seconds"),
        default=DEFAULT_COOLDOWN_SECONDS,
        minimum=MIN_COOLDOWN_SECONDS,
        maximum=MAX_COOLDOWN_SECONDS_LIMIT,
    )
    slot_cap = _clamp_int(
        merged.get("slot_cap"),
        default=DEFAULT_SLOT_CAP,
        minimum=MIN_SLOT_CAP,
        maximum=MAX_SLOT_CAP_LIMIT,
    )
    stale_claim_seconds = _clamp_int(
        merged.get("stale_claim_seconds"),
        default=DEFAULT_STALE_CLAIM_SECONDS,
        minimum=60,
        maximum=86400 * 7,
    )
    max_reflex_wakes_per_minute = _clamp_int(
        merged.get("max_reflex_wakes_per_minute"),
        default=DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE,
        minimum=MIN_MAX_REFLEX_WAKES_PER_MINUTE,
        maximum=DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE,
    )

    mp_max_hops_cap: int | None = None
    mp_min_cooldown_floor: int | None = None
    for mp_rx in mp_rx_candidates:
        if "max_reflex_hops" in mp_rx and mp_rx["max_reflex_hops"] is not None:
            mp_hops = _clamp_int(
                mp_rx["max_reflex_hops"],
                default=max_reflex_hops,
                minimum=MIN_REFLEX_HOPS,
                maximum=MAX_REFLEX_HOPS_LIMIT,
            )
            max_reflex_hops = min(max_reflex_hops, mp_hops)
            mp_max_hops_cap = mp_hops if mp_max_hops_cap is None else min(mp_max_hops_cap, mp_hops)
        if "cooldown_seconds" in mp_rx and mp_rx["cooldown_seconds"] is not None:
            mp_cd = _clamp_int(
                mp_rx["cooldown_seconds"],
                default=cooldown_seconds,
                minimum=MIN_COOLDOWN_SECONDS,
                maximum=MAX_COOLDOWN_SECONDS_LIMIT,
            )
            cooldown_seconds = max(cooldown_seconds, mp_cd)
            mp_min_cooldown_floor = mp_cd if mp_min_cooldown_floor is None else max(mp_min_cooldown_floor, mp_cd)
        if "slot_cap" in mp_rx and mp_rx["slot_cap"] is not None:
            mp_sc = _clamp_int(
                mp_rx["slot_cap"],
                default=slot_cap,
                minimum=MIN_SLOT_CAP,
                maximum=MAX_SLOT_CAP_LIMIT,
            )
            slot_cap = min(slot_cap, mp_sc)
        if "stale_claim_seconds" in mp_rx and mp_rx["stale_claim_seconds"] is not None:
            mp_stale = _clamp_int(
                mp_rx["stale_claim_seconds"],
                default=stale_claim_seconds,
                minimum=60,
                maximum=86400 * 7,
            )
            stale_claim_seconds = min(stale_claim_seconds, mp_stale)
        if "max_reflex_wakes_per_minute" in mp_rx and mp_rx["max_reflex_wakes_per_minute"] is not None:
            mp_wakes = _clamp_int(
                mp_rx["max_reflex_wakes_per_minute"],
                default=max_reflex_wakes_per_minute,
                minimum=MIN_MAX_REFLEX_WAKES_PER_MINUTE,
                maximum=DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE,
            )
            max_reflex_wakes_per_minute = min(max_reflex_wakes_per_minute, mp_wakes)
            explicit_wake_rate_configured = True

    for mp_extra in (mp.get("dials"), mp.get("autopilot_v2")):
        if isinstance(mp_extra, dict) and mp_extra.get("max_reflex_wakes_per_minute") is not None:
            mp_wakes = _clamp_int(
                mp_extra["max_reflex_wakes_per_minute"],
                default=max_reflex_wakes_per_minute,
                minimum=MIN_MAX_REFLEX_WAKES_PER_MINUTE,
                maximum=DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE,
            )
            max_reflex_wakes_per_minute = min(max_reflex_wakes_per_minute, mp_wakes)
            explicit_wake_rate_configured = True

    rules_by_id: dict[str, dict[str, Any]] = {}
    for base_rule in DEFAULT_REFLEX_RULES:
        copy_rule = dict(base_rule)
        copy_rule["cooldown_seconds"] = cooldown_seconds
        copy_rule["max_hops"] = max_reflex_hops
        copy_rule["source"] = "builtin"
        rules_by_id[copy_rule["id"]] = copy_rule

    for layer_src, layer_doc in (("repo_config", shared_reflex), ("local_config", local_reflex)):
        raw_rules = layer_doc.get("rules")
        if raw_rules is None:
            continue
        if not isinstance(raw_rules, list):
            warnings.append(f"Reflex rules in {layer_src} must be a list; ignoring")
            continue
        for raw_item in raw_rules[:MAX_LOCAL_RULES]:
            sanitized = _sanitize_declarative_rule(
                raw_item,
                default_cooldown=cooldown_seconds,
                default_max_hops=max_reflex_hops,
                source=layer_src,
                warnings=warnings,
            )
            if sanitized is not None:
                rules_by_id[sanitized["id"]] = sanitized

    # Enforce monotonic master_policy clamping on EVERY rule (including per-rule overrides).
    if mp_max_hops_cap is not None or mp_min_cooldown_floor is not None:
        for r in rules_by_id.values():
            if mp_max_hops_cap is not None:
                r["max_hops"] = min(int(r["max_hops"]), mp_max_hops_cap)
            if mp_min_cooldown_floor is not None:
                r["cooldown_seconds"] = max(int(r["cooldown_seconds"]), mp_min_cooldown_floor)

    auto_route_allowlisted_intel = False
    for layer in (shared_reflex, local_reflex):
        if isinstance(layer.get("auto_route_allowlisted_intel"), bool):
            auto_route_allowlisted_intel = bool(layer["auto_route_allowlisted_intel"])
    for mp_rx in mp_rx_candidates:
        if mp_rx.get("auto_route_allowlisted_intel") is False:
            auto_route_allowlisted_intel = False

    intel_allowlist: list[str] = []
    for layer in (shared_reflex, local_reflex):
        raw_al = layer.get("intel_sender_allowlist")
        if isinstance(raw_al, list):
            for item in raw_al:
                if isinstance(item, str):
                    clean_s = item.strip().lower()
                    if clean_s and clean_s not in intel_allowlist:
                        intel_allowlist.append(clean_s)

    ordered_rules = sorted(
        rules_by_id.values(),
        key=lambda r: (-int(r.get("priority", 100)), str(r.get("id", ""))),
    )
    cfg = {
        "max_reflex_hops": max_reflex_hops,
        "cooldown_seconds": cooldown_seconds,
        "slot_cap": slot_cap,
        "stale_claim_seconds": stale_claim_seconds,
        "max_reflex_wakes_per_minute": max_reflex_wakes_per_minute,
        "explicit_wake_rate_configured": explicit_wake_rate_configured,
        "auto_route_allowlisted_intel": auto_route_allowlisted_intel,
        "intel_sender_allowlist": intel_allowlist,
    }
    return cfg, ordered_rules, warnings


def list_reflex_rules(repo_root: Path | str) -> list[dict[str, Any]]:
    """Return active declarative `$0` reflex rules for ``repo_root``."""
    root = _resolve_repo_root(repo_root)
    _cfg, rules, _warnings = _load_reflex_config(root)
    return rules


def canonical_card_hop_key(epic_id: str | None = "", card_id: str | None = "") -> str:
    """Return canonical durable ``card_hops`` key ``card:<epic_id>/<card_id>``.

    When ``epic_id`` is omitted (or encoded inside ``card_id`` as
    ``<epic_id>/<card_id>`` or ``card:<epic_id>/<card_id>``), extracts both
    canonically; falls back to ``card:<card_id>`` when no epic ID is present, or
    ``""`` when neither identifies a card.
    """
    eid = str(epic_id or "").strip()
    cid = str(card_id or "").strip()

    for pfx in ("card:", "wake_on:"):
        if eid.startswith(pfx):
            eid = eid[len(pfx) :].strip()
        if cid.startswith(pfx):
            cid = cid[len(pfx) :].strip()

    if not eid and "/" in cid:
        left, right = cid.split("/", 1)
        eid = left.strip()
        cid = right.strip()
    elif not cid and "/" in eid:
        left, right = eid.split("/", 1)
        eid = left.strip()
        cid = right.strip()

    if not cid:
        return ""
    if eid:
        return f"card:{eid}/{cid}"
    return f"card:{cid}"


def _extract_event_card_hop_key(ev: dict[str, Any]) -> str:
    """Extract canonical ``card:<epic_id>/<card_id>`` key for card events, else ``""``."""
    eid = str(ev.get("epic_id") or ev.get("epic") or "").strip()
    cid = str(ev.get("card_id") or "").strip()
    if not cid:
        for cand in (ev.get("target_key"), ev.get("chain_id")):
            s = str(cand or "").strip()
            for pfx in ("card:", "wake_on:"):
                if s.startswith(pfx):
                    s = s[len(pfx) :]
            if "/" in s and not s.startswith(("board:", "budget:", "schedule:", "unmatched:", "/", "http:", "https:")):
                left, right = s.split("/", 1)
                if left.strip() and right.strip() and "/" not in right:
                    eid = eid or left.strip()
                    cid = right.strip()
                    break
    if not cid:
        return ""
    return canonical_card_hop_key(eid, cid)


def _legacy_hop_key_to_card_key(raw_key: str) -> str:
    """Convert a legacy ``hop_counts`` key into a canonical ``card_hops`` key if it names a card."""
    s = str(raw_key or "").strip()
    if not s or s.startswith(("board:", "budget:", "schedule:", "unmatched:", "/")):
        return ""
    if s.startswith("card:"):
        return canonical_card_hop_key("", s)
    if s.startswith("wake_on:"):
        rest = s[len("wake_on:") :].strip()
        if "/" in rest:
            return canonical_card_hop_key("", rest)
        return canonical_card_hop_key("", rest) if rest else ""
    if "/" in s:
        left, right = s.split("/", 1)
        if left.strip() and right.strip() and "/" not in right:
            return canonical_card_hop_key(left.strip(), right.strip())
    return ""


def _default_state() -> dict[str, Any]:
    return {
        "schema_version": REFLEX_SCHEMA_VERSION,
        "updated_at": 0.0,
        "updated_iso": "",
        "card_hops": {},
        "hop_counts": {},
        "last_fired_at": {},
        "dedup_history": [],
        "wake_timestamps": [],
        "private_keys": [],
        "counters": {
            "total_evaluations": 0,
            "total_allowed_wakes": 0,
            "total_suppressed": 0,
            "total_local_noops": 0,
            "total_dedup_hits": 0,
            "total_hop_blocks": 0,
            "total_cooldown_blocks": 0,
            "total_rate_limit_blocks": 0,
            "total_governance_blocks": 0,
            "total_decision_blocks": 0,
        },
    }


def _trim_dict_fifo(mapping: dict[str, Any], max_items: int) -> dict[str, Any]:
    if len(mapping) <= max_items:
        return mapping
    items = list(mapping.items())[-max_items:]
    return dict(items)


def _coerce_state(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ReflexStateError("reflex_state.json root must be a JSON object")
    state = _default_state()
    state["updated_at"] = float(raw.get("updated_at") or 0.0)
    state["updated_iso"] = str(raw.get("updated_iso") or "")

    all_hops: dict[str, int] = {}
    raw_hops = raw.get("hop_counts")
    if raw_hops is not None:
        if not isinstance(raw_hops, dict):
            raise ReflexStateError("reflex_state.json hop_counts must be a JSON object")
        for k, v in raw_hops.items():
            if isinstance(k, str) and k:
                all_hops[k] = max(0, int(v)) if not isinstance(v, bool) else 0
        state["hop_counts"] = _trim_dict_fifo(all_hops, MAX_HOP_ENTRIES)

    card_hops: dict[str, int] = {}
    raw_card_hops = raw.get("card_hops")
    if raw_card_hops is not None:
        if not isinstance(raw_card_hops, dict):
            raise ReflexStateError("reflex_state.json card_hops must be a JSON object")
        for k, v in raw_card_hops.items():
            if isinstance(k, str) and k:
                val = max(0, int(v)) if not isinstance(v, bool) else 0
                canon = canonical_card_hop_key("", k)
                if canon:
                    card_hops[canon] = max(card_hops.get(canon, 0), val)

    raw_hist = raw.get("dedup_history")
    if raw_hist is not None:
        if not isinstance(raw_hist, list):
            raise ReflexStateError("reflex_state.json dedup_history must be a JSON array")
        hist: list[dict[str, Any]] = []
        for entry in raw_hist[-MAX_DEDUP_HISTORY:]:
            if isinstance(entry, dict) and entry.get("fingerprint"):
                hist.append(dict(entry))
        state["dedup_history"] = hist

    # Legacy v1 migration: preserve all card hop counts from pre-trim hop_counts
    # (and dedup_history target mappings when card_hops was absent).
    raw_ver = raw.get("schema_version")
    legacy_mode = raw_card_hops is None or (
        isinstance(raw_ver, int) and not isinstance(raw_ver, bool) and raw_ver < REFLEX_SCHEMA_VERSION
    )
    if legacy_mode:
        for hk, hv in all_hops.items():
            canon = _legacy_hop_key_to_card_key(hk)
            if canon:
                card_hops[canon] = max(card_hops.get(canon, 0), hv)
        if raw_card_hops is None and isinstance(raw_hist, list):
            for entry in raw_hist:
                if not isinstance(entry, dict):
                    continue
                tk = str(entry.get("target_key") or "").strip()
                hk = str(entry.get("hop_key") or "").strip()
                canon = _legacy_hop_key_to_card_key(tk)
                if canon and hk in all_hops:
                    ehop = entry.get("hop_count")
                    ev_val = max(0, int(ehop)) if isinstance(ehop, int) and not isinstance(ehop, bool) else 0
                    card_hops[canon] = max(card_hops.get(canon, 0), all_hops[hk], ev_val)
    state["card_hops"] = card_hops

    raw_cd = raw.get("last_fired_at")
    if raw_cd is not None:
        if not isinstance(raw_cd, dict):
            raise ReflexStateError("reflex_state.json last_fired_at must be a JSON object")
        cds: dict[str, float] = {}
        for k, v in raw_cd.items():
            if isinstance(k, str) and k and not isinstance(v, bool):
                cds[k] = float(v)
        state["last_fired_at"] = _trim_dict_fifo(cds, MAX_COOLDOWN_ENTRIES)

    raw_wakes = raw.get("wake_timestamps")
    if raw_wakes is not None:
        if not isinstance(raw_wakes, list):
            raise ReflexStateError("reflex_state.json wake_timestamps must be a JSON array")
        wakes: list[float] = []
        for ts in raw_wakes[-MAX_WAKE_TIMESTAMPS:]:
            if not isinstance(ts, bool):
                wakes.append(float(ts))
        state["wake_timestamps"] = wakes

    raw_pk = raw.get("private_keys")
    if raw_pk is not None:
        if not isinstance(raw_pk, list):
            raise ReflexStateError("reflex_state.json private_keys must be a JSON array")
        pkeys: list[str] = []
        seen_pk: set[str] = set()
        for k in raw_pk[-MAX_PRIVATE_KEYS:]:
            if isinstance(k, str) and k and k not in seen_pk:
                seen_pk.add(k)
                pkeys.append(k)
        state["private_keys"] = pkeys

    raw_cnt = raw.get("counters")
    if isinstance(raw_cnt, dict):
        for k in state["counters"]:
            val = raw_cnt.get(k, 0)
            state["counters"][k] = max(0, int(val)) if not isinstance(val, bool) else 0

    return state


def _load_reflex_state_readonly(root: Path) -> tuple[dict[str, Any], bool, bool, bool]:
    """Read ``.eos-local/reflex_state.json`` safely without mutating disk.

    Returns ``(state, exists, corrupt, mode_ok)``.
    """
    try:
        state_path = _validated_local_file(root, REFLEX_STATE_REL_PATH, create_dir=False)
    except ReflexStateError:
        return _default_state(), True, True, False

    if not state_path.exists():
        return _default_state(), False, False, True

    if not state_path.is_file():
        return _default_state(), True, True, False

    mode_ok = True
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(state_path), flags)
    except OSError:
        return _default_state(), True, True, False

    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return _default_state(), True, True, False
        st_mode = stat.S_IMODE(st.st_mode)
        mode_ok = (st_mode & 0o077) == 0
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            fd = -1
            raw_text = fh.read()
        if not raw_text.strip():
            return _default_state(), True, True, mode_ok
        loaded = json.loads(raw_text)
        return _coerce_state(loaded), True, False, mode_ok
    except (OSError, ValueError, TypeError, ReflexStateError):
        return _default_state(), True, True, mode_ok
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass


def _save_reflex_state(root: Path, state: dict[str, Any]) -> Path:
    state_path = _validated_local_file(root, REFLEX_STATE_REL_PATH, create_dir=True)
    state["schema_version"] = REFLEX_SCHEMA_VERSION
    # Partitioned card_hops namespace is intentionally isolated from bounded event rings
    # so unrelated noise storms can NEVER evict active card hop counters.
    raw_card_hops = dict(state.get("card_hops") or {})
    clean_card_hops: dict[str, int] = {}
    for k, v in raw_card_hops.items():
        if isinstance(k, str) and k and not isinstance(v, bool):
            canon = canonical_card_hop_key("", k)
            if canon:
                clean_card_hops[canon] = max(clean_card_hops.get(canon, 0), max(0, int(v)))
    state["card_hops"] = clean_card_hops

    state["hop_counts"] = _trim_dict_fifo(dict(state.get("hop_counts") or {}), MAX_HOP_ENTRIES)
    state["last_fired_at"] = _trim_dict_fifo(dict(state.get("last_fired_at") or {}), MAX_COOLDOWN_ENTRIES)
    hist = list(state.get("dedup_history") or [])
    if len(hist) > MAX_DEDUP_HISTORY:
        hist = hist[-MAX_DEDUP_HISTORY:]
    state["dedup_history"] = hist
    wakes = [float(t) for t in (state.get("wake_timestamps") or []) if not isinstance(t, bool)]
    if len(wakes) > MAX_WAKE_TIMESTAMPS:
        wakes = wakes[-MAX_WAKE_TIMESTAMPS:]
    state["wake_timestamps"] = wakes
    pk = [str(k) for k in (state.get("private_keys") or []) if isinstance(k, str) and k]
    if len(pk) > MAX_PRIVATE_KEYS:
        pk = pk[-MAX_PRIVATE_KEYS:]
    state["private_keys"] = pk
    return atomic_write_json(state_path, state, mode=0o600)


def reset_reflex_state(repo_root: Path | str) -> dict[str, Any]:
    """Atomically reset ``.eos-local/reflex_state.json`` to a clean ``0o600`` state."""
    root = _resolve_repo_root(repo_root)
    with _reflex_state_lock(root):
        prev_state, existed, was_corrupt, _mode_ok = _load_reflex_state_readonly(root)
        fresh = _default_state()
        now_ts = time.time()
        fresh["updated_at"] = now_ts
        fresh["updated_iso"] = _utc_iso(now_ts)
        _save_reflex_state(root, fresh)
    return {
        "ok": True,
        "reset": True,
        "existed": existed,
        "was_corrupt": was_corrupt,
        "state_path": REFLEX_STATE_REL_PATH,
        "previous_counters": prev_state.get("counters", {}),
    }


def _is_kill_switch_active_on_disk(root: Path) -> bool:
    """Read ``.cns-local/kill_switch.json`` (or legacy ``.eos-local/kill_switch.json``) without mutating disk; fail-closed."""
    for dir_name in (".cns-local", ".eos-local"):
        local_dir = root / dir_name
        if local_dir.is_symlink():
            return True
        ks_path = local_dir / "kill_switch.json"
        if ks_path.is_symlink():
            return True
        if not ks_path.exists():
            continue
        if not ks_path.is_file():
            return True
        try:
            if not ks_path.resolve().is_relative_to(root):
                return True
            data = json.loads(ks_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return True
        if not isinstance(data, dict):
            return True
        if bool(data.get("active", False)):
            return True
    return False


def _is_board_paused_on_disk(root: Path) -> bool:
    """Read ``.eos-board/control.json`` lock-free; fail-closed on corruption."""
    try:
        bdir = cns_board.board_dir(root)
        ctrl_path = cns_board._control_path(bdir)
        ctrl = cns_board._load_control_readonly(ctrl_path)
        return bool(ctrl.get("paused", False))
    except Exception:  # noqa: BLE001
        return True


def _count_managed_autopilot_slots_on_disk(root: Path) -> int:
    """Count active Autopilot-managed slots from presence.json lock-free."""
    try:
        entries = cns_board.list_presence(root, include_inactive=False)
    except Exception:  # noqa: BLE001
        return 0
    count = 0
    for rec in entries:
        if isinstance(rec, dict) and bool(rec.get("managed_by_autopilot", False)):
            count += 1
    return count


def _is_event_private(
    event: dict[str, Any],
    *,
    root: Path,
    policy: dict[str, Any],
    private_epic_ids: set[str],
) -> bool:
    if bool(event.get("private", False)):
        return True
    if str(event.get("visibility") or "").strip().lower() == "private":
        return True
    epic_id = str(event.get("epic_id") or "").strip()
    if epic_id and epic_id in private_epic_ids:
        return True
    raw_ep_dir = event.get("epic_dir")
    if isinstance(raw_ep_dir, (str, Path)) and str(raw_ep_dir).strip():
        try:
            ep_p = Path(raw_ep_dir)
            if not ep_p.is_absolute():
                ep_p = root / ep_p
            if cns_privacy.is_epic_in_private_stream(root, ep_p):
                return True
        except Exception:  # noqa: BLE001
            return True
    raw_card_path = event.get("card_path")
    if isinstance(raw_card_path, (str, Path)) and str(raw_card_path).strip():
        try:
            cp = Path(raw_card_path)
            if not cp.is_absolute():
                cp = root / cp
            if cns_privacy._is_under_private_storage(cp, root, policy):
                return True
        except Exception:  # noqa: BLE001
            return True
    return cns_privacy.card_matches_private_policy(
        visibility=str(event.get("visibility") or "") or None,
        stream_id=str(event.get("stream") or "") or None,
        tags=event.get("tags") if isinstance(event.get("tags"), (list, tuple)) else None,
        card_meta=event,
        policy=policy,
        repo_root=root,
    )


def _parse_iso_timestamp(raw: Any) -> float | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


_KNOWN_VALID_TRUST_TIERS: frozenset[str] = TRUSTED_TIERS | frozenset({
    "untrusted_external",
    "unverified_peer",
})


def _has_untrusted_markup(meta: dict[str, Any], body_text: str = "") -> bool:
    if body_text and "<untrusted_" in body_text.lower():
        return True
    for k in ("_body", "body", "summary", "title", "scope", "message", "raw_message", "hold_reason"):
        v = meta.get(k)
        if isinstance(v, str) and "<untrusted_" in v.lower():
            return True
    return False


def _is_triage_or_intake_meta(meta: dict[str, Any], *, is_triage_inbox: bool = False) -> bool:
    cid = str(meta.get("id") or meta.get("card_id") or "").strip().upper()
    stage = str(meta.get("stage") or "").strip().upper()
    stream_kind = str(meta.get("kind") or meta.get("stream_kind") or "").strip().lower()
    stream_id = str(meta.get("stream_id") or meta.get("stream") or "").strip().lower()
    card_path = str(meta.get("_card_path") or meta.get("card_path") or "").replace("\\", "/").lower()
    return bool(
        is_triage_inbox
        or cid.startswith("INB-")
        or stage == "INB"
        or stream_kind == "triage_inbox"
        or stream_id == "inbox"
        or "/streams/inbox/" in card_path
        or "/inbox/_cns/" in card_path
        or "/inbox/_eos/" in card_path
        or meta.get("quarantine") is True
        or str(meta.get("event_type") or "").strip().lower() in ("inbox_new_drop", "email_intake_drop")
    )


def _resolve_card_trust_tier(
    meta: dict[str, Any],
    *,
    is_triage_inbox: bool = False,
    body_text: str = "",
) -> str:
    """Resolve card/event trust tier, failing closed to ``untrusted_external`` for intake drops.

    CRITICAL v1.8.0 fix: missing or unknown ``trust_tier`` on ANY ``INB-*``,
    ``triage_inbox``, ``source_channel``, or ``<untrusted_*>`` card MUST fail
    closed to ``"untrusted_external"``, NEVER ``"local_self"``.
    """
    raw = str(meta.get("trust_tier") or "").strip().lower()
    in_triage_or_inb = _is_triage_or_intake_meta(meta, is_triage_inbox=is_triage_inbox)
    has_source_channel = bool(str(meta.get("source_channel") or "").strip())
    has_untrusted = _has_untrusted_markup(meta, body_text=body_text)

    if in_triage_or_inb:
        if raw in ("untrusted_external", "unverified_peer"):
            return raw
        # Active INB-* / triage_inbox / quarantine:true drops ALWAYS fail closed to untrusted_external
        # unless explicitly promoted out of triage into a non-INB card with human_promoted=True.
        cid = str(meta.get("id") or meta.get("card_id") or "").strip().upper()
        if (
            raw in TRUSTED_TIERS
            and bool(meta.get("human_promoted", False))
            and not bool(is_triage_inbox)
            and not cid.startswith("INB-")
            and meta.get("quarantine") is not True
        ):
            return raw
        return "untrusted_external"

    if has_source_channel or has_untrusted:
        if not raw or raw not in _KNOWN_VALID_TRUST_TIERS:
            return "untrusted_external"
        return raw

    if not raw:
        return "local_self"
    if raw in _KNOWN_VALID_TRUST_TIERS:
        return raw
    return "untrusted_external"


def _is_epic_triage_inbox(ep_dir: Path, inbox_ep_dir: Path | None) -> bool:
    """Return True if ``ep_dir`` is the configured or declared ``triage_inbox`` epic."""
    try:
        ep_res = ep_dir.resolve()
    except OSError:
        return False
    if inbox_ep_dir is not None:
        try:
            if ep_res == inbox_ep_dir.resolve():
                return True
        except OSError:
            pass
    epic_md = cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md"
    if epic_md.is_file() and not epic_md.is_symlink():
        fm = cns_triggers._split_front_matter(epic_md)
        if str(fm.get("kind") or "").strip().lower() == "triage_inbox":
            return True
    return False


def _evaluate_card_quarantine_for_coding_worker(
    meta: dict[str, Any],
    *,
    is_triage_inbox: bool,
    trust_tier: str,
) -> str:
    """Evaluate ``cns_intake.evaluate_inbox_quarantine_gate`` for a coding worker."""
    norm_tier = trust_tier if trust_tier in cns_intake.VALID_INTAKE_TRUST_TIERS else (
        "local_self" if trust_tier in TRUSTED_TIERS else "untrusted_external"
    )
    auto_dispatch = False if is_triage_inbox else bool(meta.get("auto_dispatch", True))
    if meta.get("quarantine") is True or str(meta.get("id") or meta.get("card_id") or "").strip().upper().startswith("INB-"):
        auto_dispatch = False
    return cns_intake.evaluate_inbox_quarantine_gate(
        is_triage_inbox=bool(is_triage_inbox),
        auto_dispatch=auto_dispatch,
        trust_tier=norm_tier,
        human_promoted=bool(meta.get("human_promoted", False)),
        actor="coding_worker",
    )


def _tokenize_title_for_dedup(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if tok not in {"the", "and", "for", "with", "from"}}


def _suggest_stream_for_drop(
    *,
    explicit_suggested: str | None,
    title: str,
    tags: list[str],
    configured_streams: list[dict[str, Any]],
) -> str:
    """Deterministic $0 stream suggestion for a quarantined ``INB-*`` drop."""
    if explicit_suggested and str(explicit_suggested).strip():
        clean = re.sub(r"[^a-z0-9._-]", "", str(explicit_suggested).strip().lower())
        if clean and clean != "inbox":
            return clean

    stream_ids = {
        str(s.get("id") or "").strip().lower(): s
        for s in configured_streams
        if isinstance(s, dict) and s.get("id")
    }
    cats = {
        str(s.get("category") or "").strip().lower(): str(s.get("id") or "").strip().lower()
        for s in configured_streams
        if isinstance(s, dict) and s.get("category") and s.get("id")
    }

    haystack = " ".join([str(title or ""), *(str(t) for t in tags)]).lower()
    if any(kw in haystack for kw in ("competitor", "benchmark", "rival", "market", "pricing", "competing")):
        if "competitors" in stream_ids:
            return "competitors"
        if "competitors" in cats:
            return cats["competitors"]
        if "watchlist" in stream_ids:
            return "watchlist"
    if any(kw in haystack for kw in ("watchlist", "rfc", "standard", "protocol", "tool", "library", "framework", "cve", "advisory", "release")):
        if "watchlist" in stream_ids:
            return "watchlist"
        if "watchlist" in cats:
            return cats["watchlist"]
    if any(kw in haystack for kw in ("investor", "partner", "crm", "outreach", "intro", "customer")):
        if "crm" in stream_ids:
            return "crm"
    if any(kw in haystack for kw in ("idea", "proposal", "experiment", "feature", "brainstorm")):
        if "ideas" in stream_ids:
            return "ideas"
    if any(kw in haystack for kw in ("bug", "crash", "error", "incident", "security", "regression", "fix")):
        if "epics" in stream_ids:
            return "epics"
        return "epics"
    if "ideas" in stream_ids:
        return "ideas"
    return "watchlist" if "watchlist" in stream_ids else ""


def _compute_dedup_hints_for_drop(
    title: str,
    existing_titles: list[tuple[str, str]],
) -> list[dict[str, Any]]:
    """Deterministic $0 Jaccard/substring dedup hints against existing repo items."""
    clean_title = str(title or "").strip().lower()
    if not clean_title:
        return []
    q_tokens = _tokenize_title_for_dedup(clean_title)
    hints: list[dict[str, Any]] = []
    for uid, ex_title in existing_titles:
        ex_low = str(ex_title or "").strip().lower()
        if not ex_low:
            continue
        if clean_title == ex_low:
            sim = 1.0
        else:
            e_tokens = _tokenize_title_for_dedup(ex_low)
            if not q_tokens or not e_tokens:
                continue
            union = q_tokens | e_tokens
            inter = q_tokens & e_tokens
            sim = len(inter) / len(union) if union else 0.0
        if sim >= 0.45:
            hints.append({
                "uid": uid,
                "title": ex_title,
                "similarity": round(sim, 3),
            })
    hints.sort(key=lambda h: (-float(h["similarity"]), str(h["uid"])))
    return hints[:3]


def _is_non_code_allowlisted_intel_stream(stream_rec: dict[str, Any] | None) -> bool:
    """True ONLY when target stream is a non-code, ``auto_dispatch: false`` Competitors/Watchlist ledger."""
    if not isinstance(stream_rec, dict):
        return False
    sid = str(stream_rec.get("id") or "").strip().lower()
    cat = str(stream_rec.get("category") or "").strip().lower()
    kind = str(stream_rec.get("kind") or "").strip().lower()
    if sid == "inbox" or kind == "triage_inbox":
        return False
    if sid not in ALLOWLISTED_INTEL_STREAMS and cat not in ALLOWLISTED_INTEL_STREAMS:
        return False
    if stream_rec.get("auto_dispatch") is not False:
        return False
    if kind in ("epics_dir", "epics_list"):
        return False
    return True


def _sender_matches_allowlist(sender: str, allowlist: list[str]) -> bool:
    if not sender or not allowlist:
        return False
    return cns_intake._sender_is_allowlisted(sender, allowlist)


def compute_inbox_drop_suggestion(
    ev: dict[str, Any],
    *,
    configured_streams: list[dict[str, Any]],
    existing_titles: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Compute suggest-only $0 triage hint (`suggested_stream:` + dedup hints) without mutating streams."""
    card_id = str(ev.get("card_id") or ev.get("id") or "").strip()
    title = str(ev.get("title") or ev.get("summary") or card_id).strip()
    raw_tags = ev.get("tags")
    tags = [str(t) for t in raw_tags] if isinstance(raw_tags, list) else []
    suggested = _suggest_stream_for_drop(
        explicit_suggested=ev.get("suggested_stream"),
        title=title,
        tags=tags,
        configured_streams=configured_streams,
    )
    dedup_hints = _compute_dedup_hints_for_drop(title, existing_titles or [])
    quarantine_decision = cns_intake.evaluate_inbox_quarantine_gate(
        is_triage_inbox=True,
        auto_dispatch=False,
        trust_tier="untrusted_external",
        human_promoted=False,
        actor="coding_worker",
    )
    return {
        "card_id": card_id,
        "epic_id": str(ev.get("epic_id") or "").strip(),
        "suggested_stream": suggested,
        "suggested_stream_tag": f"suggested_stream:{suggested}" if suggested else "",
        "dedup_hints": dedup_hints,
        "quarantine_decision": quarantine_decision,
        "action_taken": "suggest_only",
        "auto_routed": False,
        "mutated_streams": False,
        "source_channel": str(ev.get("source_channel") or "").strip(),
        "sender": str(ev.get("sender") or "").strip(),
        "private": bool(ev.get("private", True)),
    }


def _collect_repo_events(
    root: Path,
    *,
    epic_dir: Path | str | None,
    exclude_private: bool,
    budget_band: str,
    stale_claim_seconds: int,
    now_ts: float,
    policy: dict[str, Any],
    configured_streams: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], set[str]]:
    events: list[dict[str, Any]] = []
    private_epic_ids: set[str] = set()

    epic_filter_str: str | None = None
    explicit_ep_res: Path | None = None
    if epic_dir is not None:
        cand = Path(epic_dir)
        if not cand.is_absolute():
            cand = root / cand
        if cand.is_symlink():
            raise ReflexError(f"Refusing symlinked epic_dir: {cand}")
        explicit_ep_res = cand.expanduser().resolve()
        if not explicit_ep_res.is_relative_to(root):
            raise ReflexError(f"epic_dir escapes repo root: {explicit_ep_res}")
        if explicit_ep_res.name in ("_cns", "_eos"):
            explicit_ep_res = explicit_ep_res.parent
        try:
            epic_filter_str = explicit_ep_res.relative_to(root).as_posix()
        except ValueError:
            epic_filter_str = explicit_ep_res.name

    all_epic_dirs = list(
        cns_triggers._discover_epic_dirs(
            root,
            configured_streams,
            policy,
            epic_filter=epic_filter_str,
        )
    )
    try:
        inbox_ep_dir: Path | None = cns_intake.resolve_triage_inbox_epic_dir(root)
    except Exception:
        inbox_ep_dir = None

    if inbox_ep_dir is not None and (cns_config.resolve_epic_meta_dir(inbox_ep_dir) / "EPIC.md").is_file() and not inbox_ep_dir.is_symlink():
        inbox_res = inbox_ep_dir.resolve()
        known_res = {p.resolve() for p in all_epic_dirs}
        matches_filter = True
        if explicit_ep_res is not None:
            matches_filter = inbox_res == explicit_ep_res
        elif epic_filter_str:
            try:
                rel_inb = inbox_res.relative_to(root).as_posix()
            except ValueError:
                rel_inb = inbox_res.name
            matches_filter = epic_filter_str in (rel_inb, inbox_res.name)
        if matches_filter and inbox_res not in known_res:
            all_epic_dirs.append(inbox_ep_dir)

    visible_epics: list[tuple[Path, str, list[dict[str, Any]], bool]] = []
    existing_non_inbox_titles: list[tuple[str, str]] = []
    for ep_dir in all_epic_dirs:
        eid = cns_triggers._epic_id_for_dir(ep_dir)
        ep_is_triage = _is_epic_triage_inbox(ep_dir, inbox_ep_dir)
        is_priv_ep = ep_is_triage or cns_privacy.is_epic_in_private_stream(root, ep_dir)
        if is_priv_ep:
            private_epic_ids.add(eid)
            private_epic_ids.add(ep_dir.name)
            if exclude_private:
                continue
        if explicit_ep_res is not None and ep_dir.resolve() != explicit_ep_res:
            continue
        cards = cns_triggers._read_epic_cards(ep_dir)
        visible_epics.append((ep_dir, eid, cards, ep_is_triage))
        if not ep_is_triage:
            for m in cards:
                mcid = str(m.get("id") or "").strip()
                mtitle = str(m.get("title") or "").strip()
                if mcid and mtitle:
                    existing_non_inbox_titles.append((f"{eid}/{mcid}", mtitle))

    for ep_dir, eid, cards, ep_is_triage in visible_epics:
        is_priv_ep = eid in private_epic_ids
        statuses: dict[str, str] = {}
        for meta in cards:
            cid = str(meta.get("id") or "").strip()
            if cid:
                statuses[cid] = str(meta.get("status") or "").strip().lower()

        for meta in cards:
            card_priv = is_priv_ep or cns_privacy.card_matches_private_policy(
                card_meta=meta,
                policy=policy,
                repo_root=root,
            )
            if exclude_private and card_priv:
                continue

            cid = str(meta.get("id") or "").strip()
            status = str(meta.get("status") or "").strip().lower()
            hold = meta.get("hold") is True
            agent = meta.get("agent")
            card_path_obj = meta.get("_card_path")
            try:
                rel_card_path = (
                    Path(card_path_obj).relative_to(root).as_posix()
                    if card_path_obj
                    else ""
                )
            except ValueError:
                rel_card_path = str(card_path_obj or "")

            card_trust_tier = _resolve_card_trust_tier(meta, is_triage_inbox=ep_is_triage)
            quarantine_gate = _evaluate_card_quarantine_for_coding_worker(
                meta,
                is_triage_inbox=ep_is_triage,
                trust_tier=card_trust_tier,
            )
            is_intake_drop = (
                ep_is_triage
                or cid.upper().startswith("INB-")
                or str(meta.get("stage") or "").strip().upper() == "INB"
                or meta.get("quarantine") is True
            )

            base_meta = {
                "epic_id": eid,
                "card_id": cid,
                "card_path": rel_card_path,
                "private": card_priv,
                "visibility": str(meta.get("visibility") or ""),
                "trust_tier": card_trust_tier,
                "is_triage_inbox": ep_is_triage,
                "quarantine": bool(meta.get("quarantine", ep_is_triage)),
                "auto_dispatch": False if ep_is_triage else bool(meta.get("auto_dispatch", True)),
                "human_promoted": bool(meta.get("human_promoted", False)),
                "quarantine_gate": quarantine_gate,
                "target_key": f"{eid}/{cid}" if cid else eid,
                "chain_id": f"{eid}/{cid}" if cid else eid,
                "dedup_key": f"{rel_card_path}:{status}:{meta.get('updated') or ''}:{meta.get('claim_epoch') or 0}",
            }

            if is_intake_drop:
                if status == "todo":
                    drop_title = str(meta.get("title") or cid).strip()
                    events.append({
                        **base_meta,
                        "event_type": "inbox_new_drop",
                        "title": drop_title,
                        "sender": str(meta.get("sender") or "").strip(),
                        "source_channel": str(meta.get("source_channel") or "").strip(),
                        "suggested_stream": meta.get("suggested_stream"),
                        "tags": list(meta.get("tags") or []) if isinstance(meta.get("tags"), list) else [],
                        "_existing_titles": existing_non_inbox_titles,
                        "summary": f"Quarantined inbox drop {eid}/{cid}: {drop_title[:80]}",
                    })
                continue

            if quarantine_gate != "allow_dispatch":
                # Quarantined / auto_dispatch:false / unpromoted untrusted_external cards
                # must NEVER trigger coding-worker wakeups, verify/ci fixers, or claims.
                continue

            verify_st = str(meta.get("verify_status") or "").strip().lower()
            ci_st = str(meta.get("ci_status") or "").strip().lower()
            if verify_st == "failed" or meta.get("last_verify_passed") is False:
                events.append({
                    **base_meta,
                    "event_type": "verify_failed",
                    "summary": f"Card {eid}/{cid} verification failed",
                })
            elif ci_st == "failed":
                events.append({
                    **base_meta,
                    "event_type": "ci_failed",
                    "summary": f"Card {eid}/{cid} CI check failed",
                })

            if (
                meta.get("owner_decision_required") is True
                or meta.get("approval_required") is True
                or meta.get("needs_owner") is True
            ):
                events.append({
                    **base_meta,
                    "event_type": "owner_decision_required",
                    "summary": f"Card {eid}/{cid} requires owner decision",
                })

            if meta.get("human_only_capability") is True:
                events.append({
                    **base_meta,
                    "event_type": "human_only_capability",
                    "summary": f"Card {eid}/{cid} requires human-only capability",
                })

            deps = meta.get("depends_on")
            deps_met = True
            if isinstance(deps, list):
                for dep in deps:
                    dep_id = str(dep or "").strip()
                    if dep_id and statuses.get(dep_id) != "done":
                        deps_met = False
                        break

            if status == "todo" and not agent and not hold and deps_met:
                events.append({
                    **base_meta,
                    "event_type": "card_ready_unclaimed",
                    "summary": f"Card {eid}/{cid} is ready and unclaimed",
                })

            if status == "in_progress":
                claimed_ts = _parse_iso_timestamp(meta.get("claimed_at"))
                if meta.get("stale_claim") is True or (
                    claimed_ts is not None and (now_ts - claimed_ts) >= float(stale_claim_seconds)
                ):
                    events.append({
                        **base_meta,
                        "event_type": "stale_claim_timeout",
                        "summary": f"Card {eid}/{cid} claim exceeded stale timeout",
                    })

    wake_scan = cns_triggers.scan_repo_wake_triggers(
        root,
        epic_filter=epic_filter_str,
        exclude_private=exclude_private,
    )
    for cand in wake_scan.get("woken_candidates") or []:
        eid = str(cand.get("epic_id") or "")
        cid = str(cand.get("card_id") or "")
        cand_path = str(cand.get("card_path") or "")
        cand_meta = {
            "id": cid,
            "card_path": cand_path,
            "trust_tier": cand.get("trust_tier"),
            "quarantine": cand.get("quarantine"),
            "auto_dispatch": cand.get("auto_dispatch", True),
            "human_promoted": cand.get("human_promoted", False),
            "source_channel": cand.get("source_channel"),
        }
        cand_in_inbox = _is_triage_or_intake_meta(cand_meta)
        cand_tier = _resolve_card_trust_tier(cand_meta, is_triage_inbox=cand_in_inbox)
        if _evaluate_card_quarantine_for_coding_worker(
            cand_meta,
            is_triage_inbox=cand_in_inbox,
            trust_tier=cand_tier,
        ) != "allow_dispatch":
            continue
        events.append({
            "event_type": "wake_on_ready",
            "epic_id": eid,
            "card_id": cid,
            "card_path": cand_path,
            "private": eid in private_epic_ids,
            "trust_tier": cand_tier,
            "target_key": f"{eid}/{cid}" if cid else eid,
            "chain_id": f"wake_on:{eid}/{cid}",
            "dedup_key": f"wake_on:{eid}/{cid}:{cand.get('summary') or ''}",
            "summary": str(cand.get("summary") or f"wake_on ready for {eid}/{cid}"),
        })

    # Scan board messages lock-free when present
    try:
        bdir = cns_board.board_dir(root)
        msg_path = cns_board._messages_path(bdir)
        messages = cns_board._read_messages_readonly(msg_path) if msg_path.is_file() else []
    except Exception:  # noqa: BLE001
        messages = []

    if messages:
        cfg_doc = cns_config.load_repo_config(repo_root=root)
        team_cfg = cns_config.load_team_config(cfg_doc) if cfg_doc else None
        local_user = (
            str(cns_config.resolve_local_identity(root, cfg_doc).get("handle") or "").strip()
            if cfg_doc
            else None
        )
        for msg in messages[-50:]:
            if not isinstance(msg, dict):
                continue
            msg_epic = str(msg.get("epic") or "").strip()
            msg_priv = bool(msg.get("private", False)) or (
                str(msg.get("visibility") or "").strip().lower() == "private"
            ) or (bool(msg_epic) and msg_epic in private_epic_ids)
            if exclude_private and msg_priv:
                continue
            if epic_filter_str and msg_epic and msg_epic not in (
                epic_filter_str,
                explicit_ep_res.name if explicit_ep_res else "",
            ):
                continue

            raw_body = str(msg.get("raw_message") if "raw_message" in msg else msg.get("message") or "")
            is_intake_notice = (
                msg.get("channel") == "inbox"
                or str(msg.get("from_agent") or "").strip().lower() == "cns-intake"
                or "<untrusted_intake_notice" in raw_body.lower()
            )
            author = str(msg.get("from_user") or msg.get("user") or msg.get("from_agent") or "").strip()
            if is_intake_notice:
                tier = "untrusted_external"
            elif team_cfg is not None and str(team_cfg.get("mode") or "solo").strip().lower() == "multi_user":
                tier = cns_security.compute_trust_tier(
                    author or None,
                    local_user or None,
                    team_cfg,
                    verified_sig=bool(msg.get("verified_sig", False)),
                )
            elif msg.get("trust_tier") in ("verified_peer", "unverified_peer", "untrusted_external"):
                tier = str(msg["trust_tier"])
            else:
                tier = "local_self"

            kind = str(msg.get("kind") or "note").strip().lower()
            to_field = str(msg.get("to") or "").strip()
            msg_id = str(msg.get("id") or "").strip()
            mentions = _MENTION_RE.findall(raw_body)
            is_addressed = (
                not is_intake_notice
                and kind != "consult"
                and (
                    kind in ("directive", "request", "handoff", "question")
                    or (to_field.startswith("@") and to_field.lower() not in ("@all", "@everyone"))
                    or any(m.lower() not in ("all", "everyone") for m in mentions)
                )
            )
            if is_intake_notice or kind == "consult":
                ev_type = "board_noise"
            elif kind == "escalation":
                ev_type = "owner_decision_required"
            elif is_addressed:
                ev_type = "board_addressed_message"
            else:
                ev_type = "board_noise"

            safe_summary = (
                cns_security.fence_untrusted(
                    raw_body[:160],
                    kind="peer_content",
                    author=author,
                    trust_tier=tier,
                )
                if tier != "local_self"
                else cns_security.sanitize_untrusted_text(raw_body[:160])
            )
            events.append({
                "event_id": msg_id,
                "event_type": ev_type,
                "epic_id": msg_epic,
                "private": msg_priv,
                "trust_tier": tier,
                "target_key": msg_id or to_field or "board",
                "chain_id": f"board:{msg_id or to_field or 'stream'}",
                "dedup_key": f"board:{msg_id}" if msg_id else "",
                "summary": safe_summary,
            })

    if budget_band == "orange":
        events.append({
            "event_type": "budget_orange",
            "trust_tier": "local_self",
            "target_key": "budget:orange",
            "chain_id": "budget:orange",
            "dedup_key": "budget:orange",
            "summary": "Budget band is orange; deterministic $0 downshift and launch freeze.",
        })
    elif budget_band == "red":
        events.append({
            "event_type": "budget_red",
            "trust_tier": "local_self",
            "target_key": "budget:red",
            "chain_id": "budget:red",
            "dedup_key": "budget:red",
            "summary": "Budget band is red; deterministic $0 hard halt.",
        })

    return events, private_epic_ids


def _card_to_dict(card: Any) -> dict[str, Any]:
    """Normalize a dict or Card-like object into a plain metadata dictionary."""
    if isinstance(card, dict):
        return dict(card)
    meta = getattr(card, "meta", None)
    out = dict(meta) if isinstance(meta, dict) else {}
    for attr, key in (
        ("id", "id"),
        ("status", "status"),
        ("deps", "depends_on"),
        ("title", "title"),
        ("stage", "stage"),
        ("hold", "hold"),
        ("agent", "agent"),
        ("path", "_card_path"),
    ):
        val = getattr(card, attr, None)
        if val is not None and key not in out:
            out[key] = val
    return out


def _collect_repo_cards_index(
    root: Path,
    *,
    epic_dir: Path | str | None,
    exclude_private: bool,
    policy: dict[str, Any],
    configured_streams: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], set[str]]:
    """Collect repo cards lock-free for cron scheduling and DEC-* blocker resolution."""
    cards_out: list[dict[str, Any]] = []
    cards_by_id: dict[str, dict[str, Any]] = {}
    private_epic_ids: set[str] = set()

    epic_filter_str: str | None = None
    explicit_ep_res: Path | None = None
    if epic_dir is not None:
        cand = Path(epic_dir)
        if not cand.is_absolute():
            cand = root / cand
        if cand.is_symlink():
            raise ReflexError(f"Refusing symlinked epic_dir: {cand}")
        explicit_ep_res = cand.expanduser().resolve()
        if not explicit_ep_res.is_relative_to(root):
            raise ReflexError(f"epic_dir escapes repo root: {explicit_ep_res}")
        if explicit_ep_res.name in ("_cns", "_eos"):
            explicit_ep_res = explicit_ep_res.parent
        try:
            epic_filter_str = explicit_ep_res.relative_to(root).as_posix()
        except ValueError:
            epic_filter_str = explicit_ep_res.name

    all_epic_dirs = list(
        cns_triggers._discover_epic_dirs(
            root,
            configured_streams,
            policy,
            epic_filter=epic_filter_str,
        )
    )
    try:
        inbox_ep_dir: Path | None = cns_intake.resolve_triage_inbox_epic_dir(root)
    except Exception:
        inbox_ep_dir = None

    if inbox_ep_dir is not None and (cns_config.resolve_epic_meta_dir(inbox_ep_dir) / "EPIC.md").is_file() and not inbox_ep_dir.is_symlink():
        inbox_res = inbox_ep_dir.resolve()
        known_res = {p.resolve() for p in all_epic_dirs}
        matches_filter = True
        if explicit_ep_res is not None:
            matches_filter = inbox_res == explicit_ep_res
        elif epic_filter_str:
            try:
                rel_inb = inbox_res.relative_to(root).as_posix()
            except ValueError:
                rel_inb = inbox_res.name
            matches_filter = epic_filter_str in (rel_inb, inbox_res.name)
        if matches_filter and inbox_res not in known_res:
            all_epic_dirs.append(inbox_ep_dir)

    for ep_dir in all_epic_dirs:
        eid = cns_triggers._epic_id_for_dir(ep_dir)
        ep_is_triage = _is_epic_triage_inbox(ep_dir, inbox_ep_dir)
        is_priv_ep = ep_is_triage or cns_privacy.is_epic_in_private_stream(root, ep_dir)
        if is_priv_ep:
            private_epic_ids.add(eid)
            private_epic_ids.add(ep_dir.name)
            if exclude_private:
                continue
        if explicit_ep_res is not None and ep_dir.resolve() != explicit_ep_res:
            continue
        for meta in cns_triggers._read_epic_cards(ep_dir):
            card_priv = is_priv_ep or cns_privacy.card_matches_private_policy(
                card_meta=meta,
                policy=policy,
                repo_root=root,
            )
            if exclude_private and card_priv:
                continue
            cdict = dict(meta)
            cdict.setdefault("epic_id", eid)
            cdict["private"] = card_priv
            cdict["_is_triage_inbox"] = ep_is_triage
            cdict["_epic_dir"] = str(ep_dir)
            cid = str(cdict.get("id") or "").strip()
            if card_priv and cid:
                private_epic_ids.add(f"{eid}/{cid}")
                private_epic_ids.add(f"{ep_dir.name}/{cid}")
                private_epic_ids.add(canonical_card_hop_key(eid, cid))
            cards_out.append(cdict)
            if cid:
                cards_by_id[f"{eid}/{cid}"] = cdict
                cards_by_id.setdefault(cid, cdict)
    return cards_out, cards_by_id, private_epic_ids


def _resolve_effective_max_wakes_per_minute(
    *,
    cfg: dict[str, Any],
    gov: dict[str, Any],
) -> int:
    """Resolve global wakes/min cap, overridable ONLY downward from 5."""
    cap = DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE
    candidates = [
        cfg.get("max_reflex_wakes_per_minute"),
        (gov.get("dials") or {}).get("max_reflex_wakes_per_minute"),
        (gov.get("autopilot_v2_config") or {}).get("max_reflex_wakes_per_minute"),
    ]
    for raw in candidates:
        if raw is not None and not isinstance(raw, bool):
            try:
                val = int(raw)
            except (TypeError, ValueError):
                continue
            if val >= MIN_MAX_REFLEX_WAKES_PER_MINUTE:
                cap = min(cap, val)
    return max(MIN_MAX_REFLEX_WAKES_PER_MINUTE, min(DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE, cap))


def _normalize_override_event(raw: Any, idx: int) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    ev = dict(raw)
    ev_type = str(
        ev.get("event_type") or ev.get("type") or ev.get("rule_id") or ev.get("kind") or ""
    ).strip()
    epic_id = str(ev.get("epic_id") or ev.get("epic") or "").strip()
    card_id = str(ev.get("card_id") or "").strip()
    if not card_id and isinstance(ev.get("id"), str):
        cand_id = str(ev.get("id") or "").strip()
        if cand_id.upper().startswith(("INB-", "DEC-")):
            card_id = cand_id
    fallback_target = (
        ev.get("decision_id")
        or ev.get("issue_id")
        or ev.get("issue_number")
        or ev.get("discussion_id")
        or ev.get("discussion_number")
    )
    target_key = str(
        ev.get("target_key")
        or ev.get("target")
        or (
            f"{epic_id}/{card_id}"
            if epic_id and card_id
            else card_id or epic_id or (str(fallback_target).strip() if fallback_target else "") or ev_type or f"event-{idx}"
        )
    ).strip()
    chain_id = str(ev.get("chain_id") or ev.get("hop_key") or target_key).strip()
    event_id = str(ev.get("event_id") or ev.get("id") or ev.get("message_id") or "").strip()
    trust_tier = _resolve_card_trust_tier(ev)
    summary = str(ev.get("summary") or ev.get("reason") or ev.get("message") or ev.get("title") or "").strip()

    raw_hop = ev.get("hop_count")
    if isinstance(raw_hop, bool) or raw_hop is None:
        hop_count = 0
        has_explicit_hop = False
    else:
        try:
            hop_count = max(0, int(raw_hop))
            has_explicit_hop = True
        except (TypeError, ValueError):
            hop_count = 0
            has_explicit_hop = False

    return {
        **ev,
        "event_type": ev_type,
        "event_id": event_id,
        "epic_id": epic_id,
        "card_id": card_id,
        "target_key": target_key,
        "chain_id": chain_id,
        "trust_tier": trust_tier,
        "hop_count": hop_count,
        "_has_explicit_hop": has_explicit_hop,
        "summary": summary,
    }


def _compute_event_fingerprint(ev: dict[str, Any], rule_id: str) -> str:
    payload: dict[str, Any] = {
        "rule_id": rule_id,
        "event_type": str(ev.get("event_type") or ""),
        "target_key": str(ev.get("target_key") or ""),
        "event_id": str(ev.get("event_id") or ""),
        "dedup_key": str(ev.get("dedup_key") or ""),
        "summary": str(ev.get("summary") or ""),
    }
    if ev.get("_has_explicit_hop"):
        payload["hop_count"] = int(ev.get("hop_count") or 0)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _prepare_governance_and_blockers(
    root: Path,
    *,
    raw_events: list[dict[str, Any]],
    rules_by_event: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    eff_now: float,
    all_cards_by_id: dict[str, dict[str, Any]],
    epic_dir: Path | str | None,
) -> tuple[dict[str, Any], int, dict[int, list[dict[str, Any]]], dict[int, str]]:
    """Pre-compute governance state, rate dial, DEC-* blockers, and mandate policy blocks lock-free."""
    gov = cns_mandates.load_effective_governance(root, now_ts=eff_now)
    max_wakes_per_min = _resolve_effective_max_wakes_per_minute(cfg=cfg, gov=gov)
    gov_frozen = bool(gov.get("autopilot_frozen", False))
    gov_fail_closed = bool(gov.get("fail_closed", False))
    gov_shadow = bool(gov.get("shadow_mode", False))
    gov_enforced = bool(gov.get("configured", False)) and str(gov.get("enforcement_mode") or "off") == "enforced"

    epic_root_path: Path | None = None
    if epic_dir is not None:
        epic_root_path = Path(epic_dir)
        if not epic_root_path.is_absolute():
            epic_root_path = root / epic_root_path

    # Build clean card map for transitive DEC-* dependency resolution
    clean_cards_map: dict[str, dict[str, Any]] = {}
    for k, v in all_cards_by_id.items():
        if "/" not in k and isinstance(v, dict):
            clean_cards_map[k] = v

    event_blockers: dict[int, list[dict[str, Any]]] = {}
    event_policy_blocks: dict[int, str] = {}

    for idx, ev in enumerate(raw_events):
        ev_type = str(ev.get("event_type") or "").strip()
        rule = rules_by_event.get(ev_type)
        rule_enabled = bool(rule is not None and rule.get("enabled", True))
        classification = str(rule["classification"]) if (rule_enabled and rule is not None) else "local_noop"
        if classification not in LLM_WAKE_CLASSIFICATIONS:
            continue

        eid = str(ev.get("epic_id") or "").strip()
        cid = str(ev.get("card_id") or "").strip()
        if not cid:
            cand_tk = str(ev.get("target_key") or "").strip()
            if "/" in cand_tk and not cand_tk.startswith(("board:", "budget:", "schedule:", "/")):
                left, right = cand_tk.split("/", 1)
                eid = eid or left.strip()
                cid = right.strip()

        # Human escalation events surface pending decisions to Owner Inbox rather than
        # dispatching a blocked coding worker, so pending DEC-* must not silence them.
        if cid and ev_type not in ("decision_pending", "owner_decision_required", "human_only_capability"):
            base_card = (
                all_cards_by_id.get(f"{eid}/{cid}")
                or all_cards_by_id.get(cid)
                or {}
            )
            card_obj = dict(base_card)
            card_obj["id"] = cid
            if eid:
                card_obj.setdefault("epic_id", eid)
            for field in ("depends_on", "depends_on_decision", "awaiting_decision", "owns_paths", "status"):
                if field in ev and ev[field] is not None:
                    card_obj[field] = ev[field]
            ev_ep_root = card_obj.get("_epic_dir") or epic_root_path
            blockers = cns_mandates.resolve_blocking_decisions(
                root,
                ev_ep_root,
                card_obj,
                all_cards=clean_cards_map,
            )
            if blockers:
                event_blockers[idx] = blockers

        if gov_enforced and not gov_shadow and not gov_frozen and not gov_fail_closed:
            pol_ctx = {
                "action": "reflex_wake",
                "actor": "reflex_engine",
                "actor_tier": "L1",
                "card_id": cid,
                "epic": eid,
                "visibility": "private" if ev.get("private") else "public",
                "trust_tier": _resolve_card_trust_tier(ev),
                "kind": ev_type,
                "autonomous": True,
            }
            pol_res = cns_mandates.evaluate_policy(root, pol_ctx, now_ts=eff_now)
            if pol_res.get("blocked"):
                event_policy_blocks[idx] = str(pol_res.get("gate_decision") or "deny_policy_rule")

    return gov, max_wakes_per_min, event_blockers, event_policy_blocks


def _evaluate_events_against_state(
    *,
    events: list[dict[str, Any]],
    rules_by_event: dict[str, dict[str, Any]],
    cfg: dict[str, Any],
    state: dict[str, Any],
    state_corrupt: bool,
    eff_now: float,
    eff_kill_switch: bool,
    eff_board_paused: bool,
    budget_band_allows: bool,
    global_trust_tier_trusted: bool,
    remaining_slots: int,
    mutate_state: bool,
    enforce_wake_rate_limit: bool = False,
    max_wakes_per_min: int = DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE,
    gov_frozen: bool = False,
    gov_fail_closed: bool = False,
    gov_shadow_mode: bool = False,
    event_blockers: dict[int, list[dict[str, Any]]] | None = None,
    event_policy_blocks: dict[int, str] | None = None,
    cyclic_halted_indices: dict[int, str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    evaluated_events: list[dict[str, Any]] = []
    wake_recommendations: list[dict[str, Any]] = []
    suppressed_events: list[dict[str, Any]] = []
    local_noops: list[dict[str, Any]] = []

    seen_fps: set[str] = {
        str(item.get("fingerprint"))
        for item in (state.get("dedup_history") or [])
        if isinstance(item, dict) and item.get("fingerprint")
    }
    card_hops: dict[str, int] = dict(state.get("card_hops") or {})
    hop_counts: dict[str, int] = dict(state.get("hop_counts") or {})
    last_fired_at: dict[str, float] = dict(state.get("last_fired_at") or {})
    dedup_history: list[dict[str, Any]] = list(state.get("dedup_history") or [])
    active_wakes: list[float] = [
        float(ts)
        for ts in (state.get("wake_timestamps") or [])
        if not isinstance(ts, bool) and (eff_now - float(ts)) < 60.0
    ]
    private_keys: list[str] = [str(k) for k in (state.get("private_keys") or []) if isinstance(k, str) and k]
    private_keys_set: set[str] = set(private_keys)
    counters: dict[str, int] = dict(state.get("counters") or _default_state()["counters"])
    initial_slots_left = max(0, int(remaining_slots))
    slots_left = initial_slots_left
    blockers_map = event_blockers or {}
    pol_blocks_map = event_policy_blocks or {}
    halted_map = cyclic_halted_indices or {}

    for idx, ev in enumerate(events):
        ev_type = str(ev.get("event_type") or "").strip()
        rule = rules_by_event.get(ev_type)
        rule_enabled = bool(rule is not None and rule.get("enabled", True))
        rule_id = str(rule["id"]) if rule is not None else f"unmatched:{ev_type or idx}"
        classification = (
            str(rule["classification"])
            if rule_enabled and rule is not None
            else "local_noop"
        )
        action = str(rule["action"]) if rule_enabled and rule is not None else "no_matching_rule"
        wake_target = _wake_target_for_classification(classification)
        is_wake_cls = classification in LLM_WAKE_CLASSIFICATIONS

        target_key = str(ev.get("target_key") or ev_type or f"event-{idx}")
        hop_key = str(ev.get("chain_id") or target_key)
        card_hop_key = _extract_event_card_hop_key(ev)
        cooldown_scope = str(rule.get("cooldown_scope") or "rule") if rule is not None else "rule"
        cooldown_key = f"{rule_id}::{target_key}" if cooldown_scope == "target" else rule_id
        rule_max_hops = int(rule.get("max_hops") or cfg["max_reflex_hops"]) if rule is not None else cfg["max_reflex_hops"]
        rule_cooldown = int(rule.get("cooldown_seconds") if rule is not None else cfg["cooldown_seconds"])

        fingerprint = _compute_event_fingerprint(ev, rule_id)
        dedup_hit = fingerprint in seen_fps

        persisted_card_hop = int(card_hops.get(card_hop_key, 0)) if card_hop_key else 0
        persisted_ring_hop = int(hop_counts.get(hop_key, 0))
        persisted_hop = max(persisted_card_hop, persisted_ring_hop)
        event_hop = int(ev.get("hop_count") or 0)
        effective_hop = max(persisted_hop, event_hop)
        within_hop_limit = (not state_corrupt) and (effective_hop < rule_max_hops)

        last_fired = last_fired_at.get(cooldown_key)
        if rule_cooldown <= 0 or last_fired is None:
            cooldown_elapsed = True
        elif eff_now < float(last_fired):
            cooldown_elapsed = False
        else:
            cooldown_elapsed = (eff_now - float(last_fired)) >= float(rule_cooldown)

        ev_trust_tier = _resolve_card_trust_tier(ev)
        ev_is_triage = _is_triage_or_intake_meta(ev)
        ev_quarantine_gate = _evaluate_card_quarantine_for_coding_worker(
            ev,
            is_triage_inbox=ev_is_triage,
            trust_tier=ev_trust_tier,
        )
        ev_trusted = (
            global_trust_tier_trusted
            and _is_trust_tier_trusted(ev_trust_tier)
            and (
                ev_type
                not in (
                    "card_ready_unclaimed",
                    "verify_failed",
                    "ci_failed",
                    "stale_claim_timeout",
                    "wake_on_ready",
                    "cron_tick",
                    "decision_resolved",
                )
                or ev_quarantine_gate == "allow_dispatch"
            )
        )
        trigger_matched = bool(rule_enabled and is_wake_cls and not dedup_hit)

        ev_within_slot_cap = (slots_left > 0) if wake_target == "llm" else (initial_slots_left > 0)
        gate_allowed, gate_reason = evaluate_reflex_dispatch_gate(
            board_paused=eff_board_paused,
            kill_switch_active=eff_kill_switch,
            budget_band_allows=budget_band_allows,
            cooldown_elapsed=cooldown_elapsed,
            within_hop_limit=within_hop_limit,
            trust_tier_trusted=ev_trusted,
            within_slot_cap=ev_within_slot_cap,
            trigger_matched=trigger_matched,
        )

        blocking_decs = blockers_map.get(idx) or []
        pol_block_reason = pol_blocks_map.get(idx, "")
        shadow_observed = False

        if is_wake_cls:
            if eff_kill_switch or eff_board_paused:
                pass  # preserve highest-priority kill_switch / board_paused denial
            elif gov_fail_closed:
                gate_allowed = False
                gate_reason = "deny_governance_fail_closed"
            elif gov_frozen:
                gate_allowed = False
                gate_reason = "deny_governance_freeze"
            elif gate_allowed and blocking_decs:
                gate_allowed = False
                gate_reason = "deny_blocked_by_pending_decision"
            elif not gate_allowed and blocking_decs and gate_reason in ("deny_cooldown", "deny_slot_cap"):
                gate_reason = "deny_blocked_by_pending_decision"
            elif gate_allowed and pol_block_reason:
                gate_allowed = False
                gate_reason = pol_block_reason
            elif gate_allowed and enforce_wake_rate_limit and len(active_wakes) >= max_wakes_per_min:
                gate_allowed = False
                gate_reason = "deny_rate_limit"
            elif gate_allowed and gov_shadow_mode:
                gate_allowed = False
                gate_reason = "shadow_observe_only"
                shadow_observed = True

        if is_wake_cls and idx in halted_map:
            gate_allowed = False
            gate_reason = "halt_cyclic_deadlock"

        should_wake = bool(gate_allowed and is_wake_cls)
        if should_wake:
            if wake_target == "llm":
                slots_left = max(0, slots_left - 1)
            active_wakes.append(eff_now)

        counters["total_evaluations"] = counters.get("total_evaluations", 0) + 1

        if not is_wake_cls:
            counters["total_local_noops"] = counters.get("total_local_noops", 0) + 1
        elif should_wake:
            counters["total_allowed_wakes"] = counters.get("total_allowed_wakes", 0) + 1
        else:
            counters["total_suppressed"] = counters.get("total_suppressed", 0) + 1
            if dedup_hit and gate_reason == "deny_no_trigger":
                counters["total_dedup_hits"] = counters.get("total_dedup_hits", 0) + 1
            if gate_reason == "deny_hop_limit":
                counters["total_hop_blocks"] = counters.get("total_hop_blocks", 0) + 1
            elif gate_reason == "deny_cooldown":
                counters["total_cooldown_blocks"] = counters.get("total_cooldown_blocks", 0) + 1
            elif gate_reason == "deny_rate_limit":
                counters["total_rate_limit_blocks"] = counters.get("total_rate_limit_blocks", 0) + 1
            elif gate_reason == "deny_blocked_by_pending_decision":
                counters["total_decision_blocks"] = counters.get("total_decision_blocks", 0) + 1
            elif gate_reason in ("deny_governance_freeze", "deny_governance_fail_closed") or pol_block_reason:
                counters["total_governance_blocks"] = counters.get("total_governance_blocks", 0) + 1

        if mutate_state and should_wake and not state_corrupt:
            if card_hop_key:
                card_hops[card_hop_key] = effective_hop + 1
            hop_counts.pop(hop_key, None)
            hop_counts[hop_key] = effective_hop + 1
            last_fired_at.pop(cooldown_key, None)
            last_fired_at[cooldown_key] = eff_now
            seen_fps.add(fingerprint)
            if bool(ev.get("private", False)):
                for pk_cand in (card_hop_key, hop_key, target_key, cooldown_key):
                    if pk_cand:
                        if pk_cand in private_keys_set:
                            private_keys.remove(pk_cand)
                        else:
                            private_keys_set.add(pk_cand)
                        private_keys.append(pk_cand)
                ev_id_str = str(ev.get("event_id") or "").strip()
                if ev_id_str:
                    for b_cand in (ev_id_str, f"board:{ev_id_str}"):
                        if b_cand in private_keys_set:
                            private_keys.remove(b_cand)
                        else:
                            private_keys_set.add(b_cand)
                        private_keys.append(b_cand)
            _ev_cid = str(ev.get("card_id") or "").strip()
            _ev_eid = str(ev.get("epic_id") or "").strip()
            if not _ev_cid and card_hop_key.startswith("card:") and "/" in card_hop_key:
                _left_ch, _right_ch = card_hop_key[len("card:") :].split("/", 1)
                _ev_eid = _ev_eid or _left_ch.strip()
                _ev_cid = _right_ch.strip()
            dedup_history.append({
                "fingerprint": fingerprint,
                "rule_id": rule_id,
                "event_type": ev_type,
                "classification": classification,
                "epic_id": _ev_eid,
                "card_id": _ev_cid,
                "phase": "reflex",
                "target_key": target_key,
                "hop_key": hop_key,
                "card_hop_key": card_hop_key,
                "hop_count": effective_hop + 1,
                "private": bool(ev.get("private", False)),
                "decision": gate_reason,
                "timestamp": eff_now,
                "timestamp_iso": _utc_iso(eff_now),
            })

        sup_reason = ""
        if not should_wake and is_wake_cls:
            if dedup_hit and gate_reason == "deny_no_trigger":
                sup_reason = "duplicate_event"
            elif gate_reason == "deny_rate_limit":
                sup_reason = "max_reflex_wakes_per_minute"
            elif gate_reason == "deny_governance_freeze":
                sup_reason = "governance_freeze"
            elif gate_reason == "deny_governance_fail_closed":
                sup_reason = "governance_fail_closed"
            elif gate_reason == "deny_blocked_by_pending_decision":
                sup_reason = "blocked_by_pending_decision"
            elif gate_reason == "shadow_observe_only":
                sup_reason = "shadow_mode"
            else:
                sup_reason = gate_reason

        record = {
            "_event_idx": idx,
            "event_type": ev_type,
            "event_id": str(ev.get("event_id") or ""),
            "rule_id": rule_id,
            "rule_matched": bool(rule_enabled),
            "classification": classification,
            "action": action,
            "wake_target": wake_target if should_wake else "none",
            "auto_execute": False,
            "should_wake": should_wake,
            "gate_allowed": gate_allowed,
            "gate_reason": gate_reason,
            "shadow_observed": shadow_observed,
            "deduplicated": dedup_hit,
            "suppressed_reason": sup_reason,
            "fingerprint": fingerprint,
            "epic_id": str(ev.get("epic_id") or ""),
            "card_id": str(ev.get("card_id") or ""),
            "target_key": target_key,
            "hop_key": hop_key,
            "card_hop_key": card_hop_key,
            "hop_count": effective_hop + (1 if (mutate_state and should_wake) else 0),
            "max_reflex_hops": rule_max_hops,
            "cooldown_seconds": rule_cooldown,
            "cooldown_elapsed": cooldown_elapsed,
            "trust_tier": ev_trust_tier,
            "blocking_decisions": [dict(b) for b in blocking_decs],
            "summary": str(ev.get("summary") or ""),
        }
        if idx in halted_map:
            record["reason"] = halted_map[idx]
        evaluated_events.append(record)
        if not is_wake_cls:
            local_noops.append(record)
        elif should_wake:
            wake_recommendations.append(record)
        else:
            suppressed_events.append(record)

    if mutate_state and not state_corrupt:
        state["updated_at"] = eff_now
        state["updated_iso"] = _utc_iso(eff_now)
        state["card_hops"] = card_hops
        state["hop_counts"] = _trim_dict_fifo(hop_counts, MAX_HOP_ENTRIES)
        state["last_fired_at"] = _trim_dict_fifo(last_fired_at, MAX_COOLDOWN_ENTRIES)
        state["dedup_history"] = dedup_history[-MAX_DEDUP_HISTORY:]
        state["wake_timestamps"] = active_wakes[-MAX_WAKE_TIMESTAMPS:]
        state["private_keys"] = private_keys[-MAX_PRIVATE_KEYS:]
        state["counters"] = counters
    elif not state_corrupt:
        # Expose rolling window snapshot in memory for caller diagnostics without mutating disk
        state["wake_timestamps"] = active_wakes[-MAX_WAKE_TIMESTAMPS:]

    return evaluated_events, wake_recommendations, suppressed_events, local_noops


def _process_inbox_suggestions(
    root: Path,
    *,
    raw_events: list[dict[str, Any]],
    cfg: dict[str, Any],
    configured_streams: list[dict[str, Any]],
    exclude_private: bool,
    dry_run: bool,
) -> list[dict[str, Any]]:
    inbox_suggestions: list[dict[str, Any]] = []
    inbox_drop_events = [
        ev
        for ev in raw_events
        if str(ev.get("event_type") or "") in ("inbox_new_drop", "email_intake_drop")
    ]
    for ev in inbox_drop_events:
        if exclude_private and bool(ev.get("private", True)):
            continue
        sug = compute_inbox_drop_suggestion(
            ev,
            configured_streams=configured_streams,
            existing_titles=ev.get("_existing_titles") if isinstance(ev.get("_existing_titles"), list) else None,
        )
        if not dry_run and cfg.get("auto_route_allowlisted_intel") is True:
            source_channel = str(ev.get("source_channel") or "").strip().lower()
            target_sid = str(sug.get("suggested_stream") or "").strip().lower()
            target_stream = next(
                (
                    s for s in configured_streams
                    if isinstance(s, dict)
                    and str(s.get("id") or "").strip().lower() == target_sid
                ),
                None,
            )
            if (
                source_channel in ("email_gmail", "email_cloudflare")
                and _is_non_code_allowlisted_intel_stream(target_stream)
            ):
                sender = str(ev.get("sender") or "").strip().lower()
                allowlist = list(cfg.get("intel_sender_allowlist") or [])
                if not allowlist:
                    try:
                        bridge_cfg = cns_intake.load_inbox_bridge_config(root, require_0600=True)
                        allowlist = list(bridge_cfg.get("sender_allowlist") or [])
                    except Exception:
                        allowlist = []
                if _sender_matches_allowlist(sender, allowlist) and sug["card_id"] and ev.get("card_path"):
                    target_sid_tok = str(target_stream.get("id") or target_sid)
                    try:
                        try:
                            import cns_control_loops as _eos_control_loops  # type: ignore[import-not-found]
                        except ImportError:
                            from . import cns_control_loops as _eos_control_loops  # type: ignore[no-redef]
                        topo_info = _eos_control_loops.detect_active_topology(root, reflex_enabled=True)
                        ctrl_res = _eos_control_loops.route_control_event(
                            root,
                            event_kind="route_to_swarm",
                            actor="autopilot",
                            target_epic=target_sid_tok,
                            card_id="",
                            item_quarantined=False,
                            reflex_enabled=True,
                            watcher_active=True,
                        )
                    except Exception as exc:  # noqa: BLE001
                        topo_info = {"topology": "solo", "has_cos": False}
                        ctrl_res = {
                            "allowed": False,
                            "decision": "deny_non_authoritative_actor",
                            "reason": str(exc),
                        }
                    if (
                        topo_info.get("topology") == "autopilot_reflex"
                        and not topo_info.get("has_cos")
                        and bool(ctrl_res.get("allowed"))
                    ):
                        try:
                            route_res = cns_intake.route_intake_card(
                                root,
                                card_id=sug["card_id"],
                                to_stream=target_sid_tok,
                                note="reflex auto_route_allowlisted_intel",
                                actor="human_triage",
                            )
                            sug["action_taken"] = "auto_routed_intel"
                            sug["auto_routed"] = True
                            sug["mutated_streams"] = True
                            sug["route_result"] = route_res
                            sug["control_loop_decision"] = ctrl_res.get("decision")
                        except Exception as exc:
                            sug["auto_route_error"] = str(exc)
                    else:
                        sug["action_taken"] = "suggest_only"
                        sug["auto_routed"] = False
                        sug["control_loop_decision"] = ctrl_res.get("decision")
                        sug["control_loop_reason"] = ctrl_res.get("reason")
        inbox_suggestions.append(sug)
    return inbox_suggestions


def _emit_shadow_observations(
    root: Path,
    *,
    evaluated: list[dict[str, Any]],
    eff_now: float,
    dry_run: bool,
) -> list[dict[str, Any]]:
    """Log shadow-mode reflex candidates via ``cns_mandates`` outside ``_reflex_state_lock``."""
    observations: list[dict[str, Any]] = []
    for rec in evaluated:
        if not rec.get("shadow_observed"):
            continue
        shadow_ctx = {
            "action": "reflex_wake",
            "actor": "reflex_engine",
            "actor_tier": "L1",
            "card_id": str(rec.get("card_id") or ""),
            "epic": str(rec.get("epic_id") or ""),
            "trust_tier": str(rec.get("trust_tier") or "local_self"),
            "kind": str(rec.get("event_type") or ""),
            "autonomous": True,
        }
        if not dry_run:
            obs = cns_mandates.evaluate_policy_shadow_readonly(root, shadow_ctx, now_ts=eff_now)
        else:
            pol = cns_mandates.evaluate_policy(root, shadow_ctx, now_ts=eff_now)
            obs = {**pol, "shadow_observed": True, "would_verdict": pol.get("verdict", "allow")}
        observations.append({
            "event_type": rec.get("event_type"),
            "card_id": rec.get("card_id"),
            "epic_id": rec.get("epic_id"),
            "action": rec.get("action"),
            "would_verdict": obs.get("would_verdict"),
            "would_gate_decision": obs.get("would_gate_decision"),
            "mandate_epoch": obs.get("mandate_epoch"),
            "shadow_observed": True,
        })
    return observations


def _redact_card_hops_for_private(
    root: Path,
    raw_card_hops: dict[str, int],
    *,
    exclude_private: bool,
    private_epic_ids: set[str] | None = None,
    state_private_keys: Iterable[str] = (),
) -> dict[str, int]:
    if not exclude_private:
        return dict(raw_card_hops)
    priv_ids: set[str] = set(private_epic_ids or ())
    for pk in state_private_keys:
        if isinstance(pk, str) and pk:
            priv_ids.add(pk)
    if private_epic_ids is None:
        policy = cns_privacy.load_privacy_policy(root)
        configured_streams = cns_privacy._load_all_configured_streams(root)
        for ep_d in cns_triggers._discover_epic_dirs(root, configured_streams, policy):
            if cns_privacy.is_epic_in_private_stream(root, ep_d):
                priv_ids.add(cns_triggers._epic_id_for_dir(ep_d))
                priv_ids.add(ep_d.name)
            else:
                eid_pub = cns_triggers._epic_id_for_dir(ep_d)
                for meta in cns_triggers._read_epic_cards(ep_d):
                    if cns_privacy.card_matches_private_policy(card_meta=meta, policy=policy, repo_root=root):
                        cid_priv = str(meta.get("id") or "").strip()
                        if cid_priv:
                            priv_ids.add(f"{eid_pub}/{cid_priv}")
                            priv_ids.add(f"{ep_d.name}/{cid_priv}")
    out: dict[str, int] = {}
    for k, v in raw_card_hops.items():
        if k in priv_ids:
            continue
        stripped = k[len("card:") :] if k.startswith("card:") else k
        if stripped in priv_ids or any(stripped == p or stripped.startswith(p + "/") for p in priv_ids if p):
            continue
        if ".cns-local" in k or ".eos-local" in k or "/private/" in k.lower():
            continue
        out[k] = v
    return out


def _collect_human_wait_reminders(
    root: Path,
    *,
    exclude_private: bool,
    private_epic_ids: set[str] | None,
    eff_now: float,
    dry_run: bool,
) -> list[dict[str, Any]]:
    """Collect single deduplicated $0 human-wait reminder nudges without nested locks."""
    try:
        try:
            import cns_human_wait as _eos_human_wait  # type: ignore[import-not-found]
        except ImportError:
            from . import cns_human_wait as _eos_human_wait  # type: ignore[no-redef]
        waits = _eos_human_wait.list_active_human_waits(root)
    except Exception:  # noqa: BLE001
        return []

    reminders: list[dict[str, Any]] = []
    priv_ids = private_epic_ids or set()
    for rec in waits:
        eid = str(rec.get("epic_id") or "").strip()
        cid = str(rec.get("card_id") or "").strip()
        if not eid or not cid:
            continue
        if exclude_private and eid in priv_ids:
            continue
        try:
            rem = _eos_human_wait.evaluate_human_wait_reminder(
                root,
                eid,
                cid,
                now_ts=eff_now,
                record_sent=not dry_run,
            )
            if rem.get("should_remind"):
                reminders.append(rem)
        except Exception:  # noqa: BLE001
            continue
    return reminders


def _apply_cyclic_deadlock_guard(
    wake_recs: list[dict[str, Any]],
    suppressed: list[dict[str, Any]],
    *,
    history_events: list[dict[str, Any]],
    repo_root: Path | None = None,
) -> list[dict[str, Any]]:
    """Consult ``cns_control_loops.detect_cyclic_dispatch_deadlock`` to halt cyclic wake loops."""
    if not wake_recs:
        return []
    try:
        try:
            import cns_control_loops as _eos_control_loops  # type: ignore[import-not-found]
        except ImportError:
            from . import cns_control_loops as _eos_control_loops  # type: ignore[no-redef]
    except Exception:  # noqa: BLE001
        return []

    combined_history: list[dict[str, Any]] = list(history_events or ())
    if repo_root is not None:
        try:
            disk_events = _eos_control_loops.collect_dispatch_cycle_history(repo_root)
            if disk_events:
                seen_sigs: set[tuple[str, str, str]] = {
                    (
                        str(e.get("card_id") or e.get("card") or ""),
                        str(e.get("phase") or e.get("event_type") or ""),
                        str(e.get("timestamp") or e.get("ts") or ""),
                    )
                    for e in combined_history
                    if isinstance(e, dict)
                }
                for de in disk_events:
                    sig = (
                        str(de.get("card_id") or ""),
                        str(de.get("phase") or ""),
                        str(de.get("timestamp") or ""),
                    )
                    if sig not in seen_sigs:
                        seen_sigs.add(sig)
                        combined_history.append(de)
        except Exception:  # noqa: BLE001
            pass

    if not combined_history:
        return []

    tripped: list[dict[str, Any]] = []
    kept: list[dict[str, Any]] = []
    for rec in wake_recs:
        cid = str(rec.get("card_id") or "").strip()
        if not cid:
            for k in ("card_hop_key", "target_key"):
                raw_k = str(rec.get(k) or "").strip()
                if raw_k.startswith("card:"):
                    raw_k = raw_k[len("card:") :].strip()
                if "/" in raw_k and not raw_k.startswith(("board:", "budget:", "schedule:", "/")):
                    cid = raw_k.rsplit("/", 1)[-1].strip()
                    if cid:
                        break
        if not cid:
            kept.append(rec)
            continue
        try:
            res = _eos_control_loops.detect_cyclic_dispatch_deadlock(combined_history, card_id=cid)
        except Exception:  # noqa: BLE001
            res = {"cyclic_loop_detected": False}
        if res.get("cyclic_loop_detected"):
            tripped.append(res)
            suppressed.append(
                {
                    **rec,
                    "should_wake": False,
                    "gate_allowed": False,
                    "suppressed": True,
                    "gate_reason": "halt_cyclic_deadlock",
                    "suppressed_reason": "halt_cyclic_deadlock",
                    "reason": str(res.get("reason") or "Cyclic dispatch deadlock halted"),
                }
            )
        else:
            kept.append(rec)
    wake_recs[:] = kept
    return tripped


def _detect_halted_cyclic_indices(
    *,
    root: Path,
    wake_recs: list[dict[str, Any]],
    pre_wake_recs: list[dict[str, Any]],
    suppressed: list[dict[str, Any]],
    orig_history: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[int, str]]:
    """Run ``_apply_cyclic_deadlock_guard`` and map halted candidate wakes to ``{event_idx: reason}``."""
    trial_suppressed = list(suppressed)
    cyclic_deadlocks = _apply_cyclic_deadlock_guard(
        wake_recs,
        trial_suppressed,
        history_events=orig_history + events,
        repo_root=root,
    )
    if not cyclic_deadlocks:
        return [], {}
    kept_ids = {rec.get("_event_idx") for rec in wake_recs}
    halted_indices: dict[int, str] = {}
    for rec in pre_wake_recs:
        eidx = rec.get("_event_idx")
        if isinstance(eidx, int) and eidx not in kept_ids:
            halted_indices[eidx] = "Cyclic dispatch deadlock halted"
    for sup_rec in trial_suppressed:
        eidx = sup_rec.get("_event_idx")
        if isinstance(eidx, int) and eidx in halted_indices and sup_rec.get("reason"):
            halted_indices[eidx] = str(sup_rec["reason"])
    return cyclic_deadlocks, halted_indices


def _strip_internal_event_indices(
    *collections: list[dict[str, Any]],
) -> None:
    for seq in collections:
        for rec in seq:
            rec.pop("_event_idx", None)


def _build_reflex_result(
    *,
    root: Path,
    dry_run: bool,
    exclude_private: bool,
    norm_band: str,
    budget_band_allows: bool,
    eff_kill_switch: bool,
    eff_board_paused: bool,
    eff_active_slots: int,
    cfg: dict[str, Any],
    within_slot_cap: bool,
    eff_trust_tier: str,
    global_trusted: bool,
    state_persisted: bool,
    state_corrupt: bool,
    state: dict[str, Any],
    eff_now: float,
    max_wakes_per_min: int,
    gov: dict[str, Any],
    evaluated: list[dict[str, Any]],
    wake_recs: list[dict[str, Any]],
    suppressed: list[dict[str, Any]],
    noops: list[dict[str, Any]],
    inbox_suggestions: list[dict[str, Any]],
    shadow_observations: list[dict[str, Any]],
    config_warnings: list[str],
    private_epic_ids: set[str] | None = None,
    schedule_result: dict[str, Any] | None = None,
    human_wait_reminders: list[dict[str, Any]] | None = None,
    cyclic_deadlocks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    active_wakes = [
        float(ts)
        for ts in (state.get("wake_timestamps") or [])
        if not isinstance(ts, bool) and (eff_now - float(ts)) < 60.0
    ]
    visible_card_hops = _redact_card_hops_for_private(
        root,
        dict(state.get("card_hops") or {}),
        exclude_private=exclude_private,
        private_epic_ids=private_epic_ids,
        state_private_keys=state.get("private_keys") or (),
    )
    summary = {
        "total_events": len(evaluated),
        "wake_count": len(wake_recs),
        "addressed_count": sum(1 for r in wake_recs if r["classification"] == "addressed"),
        "failed_count": sum(1 for r in wake_recs if r["classification"] == "failed"),
        "approval_count": sum(1 for r in wake_recs if r["classification"] == "approval"),
        "local_noop_count": len(noops),
        "suppressed_count": len(suppressed),
        "inbox_drop_count": len(inbox_suggestions),
        "dedup_suppressed_count": sum(1 for r in suppressed if r.get("deduplicated")),
        "hop_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_hop_limit"),
        "cooldown_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_cooldown"),
        "untrusted_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_untrusted_peer"),
        "budget_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_budget_band"),
        "kill_switch_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_kill_switch"),
        "board_paused_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_board_paused"),
        "slot_cap_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_slot_cap"),
        "rate_limited_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_rate_limit"),
        "decision_blocked_count": sum(1 for r in suppressed if r.get("gate_reason") == "deny_blocked_by_pending_decision"),
        "governance_blocked_count": sum(
            1
            for r in suppressed
            if str(r.get("gate_reason") or "") in ("deny_governance_freeze", "deny_governance_fail_closed", "deny_policy_rule", "block_hold_for_human", "block_require_cosign")
        ),
        "shadow_observed_count": len(shadow_observations),
        "human_wait_reminder_count": len(human_wait_reminders or ()),
        "cyclic_deadlock_count": len(cyclic_deadlocks or ()),
        "llm_tokens_used": 0,
    }

    res: dict[str, Any] = {
        "ok": not state_corrupt and not bool(gov.get("fail_closed", False)),
        "dry_run": bool(dry_run),
        "exclude_private": bool(exclude_private),
        "budget_band": norm_band or "unknown",
        "budget_band_allows": budget_band_allows,
        "kill_switch_active": eff_kill_switch,
        "board_paused": eff_board_paused,
        "active_slots": eff_active_slots,
        "slot_cap": cfg["slot_cap"],
        "within_slot_cap": within_slot_cap,
        "trust_tier": eff_trust_tier,
        "trust_tier_trusted": global_trusted,
        "max_reflex_hops": cfg["max_reflex_hops"],
        "cooldown_seconds": cfg["cooldown_seconds"],
        "max_reflex_wakes_per_minute": max_wakes_per_min,
        "wakes_in_last_minute": len(active_wakes),
        "remaining_wakes_in_minute": max(0, max_wakes_per_min - len(active_wakes)),
        "mandate_epoch": int(gov.get("mandate_epoch") or 1),
        "governance_frozen": bool(gov.get("autopilot_frozen", False)),
        "shadow_mode": bool(gov.get("shadow_mode", False)),
        "fail_closed": bool(gov.get("fail_closed", False)),
        "llm_tokens_used": 0,
        "state_path": REFLEX_STATE_REL_PATH,
        "state_persisted": state_persisted,
        "state_corrupt": state_corrupt,
        "card_hops": visible_card_hops,
        "events": evaluated,
        "wake_recommendations": wake_recs,
        "suppressed_events": suppressed,
        "local_noops": noops,
        "inbox_suggestions": inbox_suggestions,
        "shadow_observations": shadow_observations,
        "human_wait_reminders": list(human_wait_reminders or ()),
        "cyclic_deadlocks_detected": list(cyclic_deadlocks or ()),
        "summary": summary,
        "config_warnings": config_warnings,
    }
    if schedule_result is not None:
        res["schedule_result"] = schedule_result
    return res


def evaluate_reflexes(
    repo_root: Path | str,
    *,
    epic_dir: Path | str | None = None,
    dry_run: bool = True,
    exclude_private: bool = False,
    budget_band: str = "green",
    kill_switch_active: bool = False,
    board_paused: bool = False,
    active_slots: int = 0,
    trust_tier: str = "trusted_owner",
    event_overrides: list[dict[str, Any]] | None = None,
    now: float | None = None,
    enforce_wake_rate_limit: bool | None = None,
) -> dict[str, Any]:
    """Evaluate local ``$0`` reflexes against repo/board/card/budget events.

    Never makes LLM or network calls, never acquires nested ``epic_lock`` /
    ``board_lock`` / ``mandate_lock``, and never auto-executes human-only/owner
    approvals. When ``dry_run=True`` (default), performs read-only inspection
    without creating or mutating ``.eos-local/reflex_state.json``.
    """
    root = _resolve_repo_root(repo_root)
    eff_now = float(now) if now is not None else time.time()
    cfg, rules, config_warnings = _load_reflex_config(root)
    rules_by_event: dict[str, dict[str, Any]] = {}
    for r in rules:
        et = str(r.get("event_type") or "")
        if et and et not in rules_by_event:
            rules_by_event[et] = r

    norm_band = str(budget_band or "").strip().lower()
    budget_band_allows = norm_band in ALLOWING_BUDGET_BANDS
    eff_kill_switch = bool(kill_switch_active) or _is_kill_switch_active_on_disk(root)
    eff_board_paused = bool(board_paused) or _is_board_paused_on_disk(root)

    slot_arg = 0 if isinstance(active_slots, bool) else max(0, int(active_slots))
    eff_active_slots = max(slot_arg, _count_managed_autopilot_slots_on_disk(root))
    remaining_slots = max(0, cfg["slot_cap"] - eff_active_slots)
    within_slot_cap = remaining_slots > 0

    eff_trust_tier = str(trust_tier or "").strip() or "unverified_peer"
    global_trusted = _is_trust_tier_trusted(eff_trust_tier)

    policy = cns_privacy.load_privacy_policy(root)
    configured_streams = cns_privacy._load_all_configured_streams(root)
    _cards_list, all_cards_by_id, private_epic_ids = _collect_repo_cards_index(
        root,
        epic_dir=epic_dir,
        exclude_private=False,
        policy=policy,
        configured_streams=configured_streams,
    )

    if event_overrides is not None:
        raw_events: list[dict[str, Any]] = []
        for idx, item in enumerate(event_overrides):
            norm_ev = _normalize_override_event(item, idx)
            if norm_ev is None:
                continue
            ev_priv = _is_event_private(
                norm_ev,
                root=root,
                policy=policy,
                private_epic_ids=private_epic_ids,
            )
            norm_ev["private"] = ev_priv
            if exclude_private and ev_priv:
                continue
            raw_events.append(norm_ev)
    else:
        raw_events, scan_priv_ids = _collect_repo_events(
            root,
            epic_dir=epic_dir,
            exclude_private=exclude_private,
            budget_band=norm_band,
            stale_claim_seconds=cfg["stale_claim_seconds"],
            now_ts=eff_now,
            policy=policy,
            configured_streams=configured_streams,
        )
        private_epic_ids |= scan_priv_ids

    gov, max_wakes_per_min, event_blockers, event_policy_blocks = _prepare_governance_and_blockers(
        root,
        raw_events=raw_events,
        rules_by_event=rules_by_event,
        cfg=cfg,
        eff_now=eff_now,
        all_cards_by_id=all_cards_by_id,
        epic_dir=epic_dir,
    )
    gov_frozen = bool(gov.get("autopilot_frozen", False))
    gov_fail_closed = bool(gov.get("fail_closed", False))
    gov_shadow_mode = bool(gov.get("shadow_mode", False))
    if enforce_wake_rate_limit is None:
        eff_enforce_rate = bool(cfg.get("explicit_wake_rate_configured")) or bool(gov.get("configured"))
    else:
        eff_enforce_rate = bool(enforce_wake_rate_limit)

    state_corrupt = False
    state_persisted = False

    if dry_run:
        state, _exists, state_corrupt, _mode_ok = _load_reflex_state_readonly(root)
        orig_history = list(state.get("dedup_history") or [])
        evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
            events=raw_events,
            rules_by_event=rules_by_event,
            cfg=cfg,
            state=state,
            state_corrupt=state_corrupt,
            eff_now=eff_now,
            eff_kill_switch=eff_kill_switch,
            eff_board_paused=eff_board_paused,
            budget_band_allows=budget_band_allows,
            global_trust_tier_trusted=global_trusted,
            remaining_slots=remaining_slots,
            mutate_state=False,
            enforce_wake_rate_limit=eff_enforce_rate,
            max_wakes_per_min=max_wakes_per_min,
            gov_frozen=gov_frozen,
            gov_fail_closed=gov_fail_closed,
            gov_shadow_mode=gov_shadow_mode,
            event_blockers=event_blockers,
            event_policy_blocks=event_policy_blocks,
        )
        cyclic_deadlocks, halted_indices = _detect_halted_cyclic_indices(
            root=root,
            wake_recs=wake_recs,
            pre_wake_recs=list(wake_recs),
            suppressed=suppressed,
            orig_history=orig_history,
            events=raw_events,
        )
        if halted_indices:
            evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
                events=raw_events,
                rules_by_event=rules_by_event,
                cfg=cfg,
                state=state,
                state_corrupt=state_corrupt,
                eff_now=eff_now,
                eff_kill_switch=eff_kill_switch,
                eff_board_paused=eff_board_paused,
                budget_band_allows=budget_band_allows,
                global_trust_tier_trusted=global_trusted,
                remaining_slots=remaining_slots,
                mutate_state=False,
                enforce_wake_rate_limit=eff_enforce_rate,
                max_wakes_per_min=max_wakes_per_min,
                gov_frozen=gov_frozen,
                gov_fail_closed=gov_fail_closed,
                gov_shadow_mode=gov_shadow_mode,
                event_blockers=event_blockers,
                event_policy_blocks=event_policy_blocks,
                cyclic_halted_indices=halted_indices,
            )
        _strip_internal_event_indices(evaluated, wake_recs, suppressed, noops)
    else:
        with _reflex_state_lock(root):
            state, _exists, state_corrupt, _mode_ok = _load_reflex_state_readonly(root)
            orig_history = list(state.get("dedup_history") or [])
            trial_state = copy.deepcopy(state)
            evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
                events=raw_events,
                rules_by_event=rules_by_event,
                cfg=cfg,
                state=trial_state,
                state_corrupt=state_corrupt,
                eff_now=eff_now,
                eff_kill_switch=eff_kill_switch,
                eff_board_paused=eff_board_paused,
                budget_band_allows=budget_band_allows,
                global_trust_tier_trusted=global_trusted,
                remaining_slots=remaining_slots,
                mutate_state=not state_corrupt,
                enforce_wake_rate_limit=eff_enforce_rate,
                max_wakes_per_min=max_wakes_per_min,
                gov_frozen=gov_frozen,
                gov_fail_closed=gov_fail_closed,
                gov_shadow_mode=gov_shadow_mode,
                event_blockers=event_blockers,
                event_policy_blocks=event_policy_blocks,
            )
            cyclic_deadlocks, halted_indices = _detect_halted_cyclic_indices(
                root=root,
                wake_recs=wake_recs,
                pre_wake_recs=list(wake_recs),
                suppressed=suppressed,
                orig_history=orig_history,
                events=raw_events,
            )
            if halted_indices:
                evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
                    events=raw_events,
                    rules_by_event=rules_by_event,
                    cfg=cfg,
                    state=state,
                    state_corrupt=state_corrupt,
                    eff_now=eff_now,
                    eff_kill_switch=eff_kill_switch,
                    eff_board_paused=eff_board_paused,
                    budget_band_allows=budget_band_allows,
                    global_trust_tier_trusted=global_trusted,
                    remaining_slots=remaining_slots,
                    mutate_state=not state_corrupt,
                    enforce_wake_rate_limit=eff_enforce_rate,
                    max_wakes_per_min=max_wakes_per_min,
                    gov_frozen=gov_frozen,
                    gov_fail_closed=gov_fail_closed,
                    gov_shadow_mode=gov_shadow_mode,
                    event_blockers=event_blockers,
                    event_policy_blocks=event_policy_blocks,
                    cyclic_halted_indices=halted_indices,
                )
            else:
                state = trial_state
            _strip_internal_event_indices(evaluated, wake_recs, suppressed, noops)
            if not state_corrupt:
                _save_reflex_state(root, state)
                state_persisted = True

    shadow_observations = (
        _emit_shadow_observations(root, evaluated=evaluated, eff_now=eff_now, dry_run=dry_run)
        if gov_shadow_mode
        else []
    )
    inbox_suggestions = _process_inbox_suggestions(
        root,
        raw_events=raw_events,
        cfg=cfg,
        configured_streams=configured_streams,
        exclude_private=exclude_private,
        dry_run=dry_run,
    )
    human_wait_reminders = _collect_human_wait_reminders(
        root,
        exclude_private=exclude_private,
        private_epic_ids=private_epic_ids,
        eff_now=eff_now,
        dry_run=dry_run,
    )

    return _build_reflex_result(
        root=root,
        dry_run=dry_run,
        exclude_private=exclude_private,
        norm_band=norm_band,
        budget_band_allows=budget_band_allows,
        eff_kill_switch=eff_kill_switch,
        eff_board_paused=eff_board_paused,
        eff_active_slots=eff_active_slots,
        cfg=cfg,
        within_slot_cap=within_slot_cap,
        eff_trust_tier=eff_trust_tier,
        global_trusted=global_trusted,
        state_persisted=state_persisted,
        state_corrupt=state_corrupt,
        state=state,
        eff_now=eff_now,
        max_wakes_per_min=max_wakes_per_min,
        gov=gov,
        evaluated=evaluated,
        wake_recs=wake_recs,
        suppressed=suppressed,
        noops=noops,
        inbox_suggestions=inbox_suggestions,
        shadow_observations=shadow_observations,
        config_warnings=config_warnings,
        private_epic_ids=private_epic_ids,
        human_wait_reminders=human_wait_reminders,
        cyclic_deadlocks=cyclic_deadlocks,
    )


def reflex_tick(
    repo_root: Path | str,
    *,
    events: Iterable[dict[str, Any]] = (),
    cards: Iterable[dict[str, Any]] | None = None,
    now_utc: datetime | str | int | float | None = None,
    dry_run: bool = False,
    epic_dir: Path | str | None = None,
    exclude_private: bool = False,
    budget_band: str = "green",
    kill_switch_active: bool = False,
    board_paused: bool = False,
    active_slots: int = 0,
    trust_tier: str = "trusted_owner",
) -> dict[str, Any]:
    """Run one Watch-and-Act reflex tick (v1.9.0).

    Supports ``cron_tick`` (via ``cns_triggers.evaluate_card_schedules()``),
    ``github_issue_opened``, ``github_discussion_opened``, ``email_intake_drop``,
    ``decision_pending``, and ``decision_resolved`` alongside all v1.7/v1.8
    events. Always enforces:
      - Partitioned ``card_hops`` (``card:<epic_id>/<card_id>``).
      - Global rolling 60s wakes/min token bucket (default 5, downward-only
        via ``cns_mandates.load_effective_governance()`` / ``master_policy.yaml``).
      - Governance freeze / shadow_mode / fail_closed / mandate_epoch.
      - Pending ``DEC-*`` decision & inbox quarantine suppression.
    """
    root = _resolve_repo_root(repo_root)
    eff_now_dt = cns_triggers._coerce_utc_datetime(now_utc, default_now=True)
    eff_now = eff_now_dt.timestamp()

    cfg, rules, config_warnings = _load_reflex_config(root)
    rules_by_event: dict[str, dict[str, Any]] = {}
    for r in rules:
        et = str(r.get("event_type") or "")
        if et and et not in rules_by_event:
            rules_by_event[et] = r

    norm_band = str(budget_band or "").strip().lower()
    budget_band_allows = norm_band in ALLOWING_BUDGET_BANDS
    eff_kill_switch = bool(kill_switch_active) or _is_kill_switch_active_on_disk(root)
    eff_board_paused = bool(board_paused) or _is_board_paused_on_disk(root)

    slot_arg = 0 if isinstance(active_slots, bool) else max(0, int(active_slots))
    eff_active_slots = max(slot_arg, _count_managed_autopilot_slots_on_disk(root))
    remaining_slots = max(0, cfg["slot_cap"] - eff_active_slots)
    within_slot_cap = remaining_slots > 0

    eff_trust_tier = str(trust_tier or "").strip() or "unverified_peer"
    global_trusted = _is_trust_tier_trusted(eff_trust_tier)

    policy = cns_privacy.load_privacy_policy(root)
    configured_streams = cns_privacy._load_all_configured_streams(root)

    repo_cards, all_cards_by_id, private_epic_ids = _collect_repo_cards_index(
        root,
        epic_dir=epic_dir,
        exclude_private=False,
        policy=policy,
        configured_streams=configured_streams,
    )

    explicit_events_list = list(events)
    if cards is not None:
        cards_for_cron = [_card_to_dict(c) for c in cards]
        for cdict in cards_for_cron:
            cid = str(cdict.get("id") or cdict.get("card_id") or "").strip()
            eid = str(cdict.get("epic_id") or cdict.get("epic") or "").strip()
            if cid:
                if eid:
                    all_cards_by_id[f"{eid}/{cid}"] = cdict
                all_cards_by_id.setdefault(cid, cdict)
    else:
        cards_for_cron = repo_cards

    # Evaluate coalescing UTC card schedules OUTSIDE _reflex_state_lock.
    schedule_result: dict[str, Any] | None = None
    has_cron_pulse = any(
        isinstance(ev, dict) and str(ev.get("event_type") or "").strip() == "cron_tick"
        for ev in explicit_events_list
    )
    should_eval_cards_cron = (cards is not None) or (not explicit_events_list) or has_cron_pulse

    raw_events: list[dict[str, Any]] = []
    if should_eval_cards_cron and cards_for_cron:
        schedule_result = cns_triggers.evaluate_card_schedules(
            root,
            cards_for_cron,
            now_utc=eff_now_dt,
            record=not dry_run,
        )
        for due_item in schedule_result.get("due_schedules") or []:
            eid = str(due_item.get("epic_id") or "").strip()
            cid = str(due_item.get("card_id") or "").strip()
            sched_id = str(due_item.get("schedule_id") or "").strip()
            tick_iso = str(due_item.get("scheduled_tick_utc") or "")
            card_meta = (
                all_cards_by_id.get(f"{eid}/{cid}")
                or all_cards_by_id.get(cid)
                or {}
            )
            cron_ev: dict[str, Any] = {
                **card_meta,
                "event_type": "cron_tick",
                "event_id": f"cron:{sched_id}:{tick_iso}",
                "epic_id": eid,
                "card_id": cid,
                "card_path": str(due_item.get("card_path") or card_meta.get("_card_path") or ""),
                "schedule_id": sched_id,
                "scheduled_tick_utc": tick_iso,
                "coalesced": bool(due_item.get("coalesced", False)),
                "target_key": f"{eid}/{cid}" if eid and cid else (cid or sched_id),
                "chain_id": canonical_card_hop_key(eid, cid) or sched_id,
                "dedup_key": f"cron:{sched_id}:{tick_iso}",
                "summary": f"Coalesced cron_tick due for {sched_id} at {tick_iso}",
            }
            norm_cron = _normalize_override_event(cron_ev, len(raw_events))
            if norm_cron is not None:
                is_triage = bool(card_meta.get("_is_triage_inbox")) or _is_triage_or_intake_meta(norm_cron)
                norm_cron["trust_tier"] = _resolve_card_trust_tier(norm_cron, is_triage_inbox=is_triage)
                ev_priv = _is_event_private(
                    norm_cron,
                    root=root,
                    policy=policy,
                    private_epic_ids=private_epic_ids,
                )
                norm_cron["private"] = ev_priv
                if not (exclude_private and ev_priv):
                    raw_events.append(norm_cron)

    if explicit_events_list:
        for idx, item in enumerate(explicit_events_list):
            if not isinstance(item, dict):
                continue
            ev_type = str(
                item.get("event_type") or item.get("type") or item.get("rule_id") or item.get("kind") or ""
            ).strip()
            if ev_type == "cron_tick":
                if "schedule" in item and item.get("schedule") is not None:
                    inline_sched = cns_triggers.evaluate_card_schedules(
                        root,
                        [item],
                        now_utc=eff_now_dt,
                        record=not dry_run,
                    )
                    if schedule_result is None:
                        schedule_result = inline_sched
                    due_list = inline_sched.get("due_schedules") or []
                    if not due_list:
                        continue
                    due0 = due_list[0]
                    merged_cron = {
                        **item,
                        "event_id": str(item.get("event_id") or f"cron:{due0['schedule_id']}:{due0['scheduled_tick_utc']}"),
                        "scheduled_tick_utc": due0["scheduled_tick_utc"],
                        "coalesced": bool(due0.get("coalesced", False)),
                        "dedup_key": str(item.get("dedup_key") or f"cron:{due0['schedule_id']}:{due0['scheduled_tick_utc']}"),
                    }
                    norm_ev = _normalize_override_event(merged_cron, idx)
                elif not item.get("card_id") and not item.get("target_key") and not item.get("target"):
                    # Bare cron_tick pulse merely triggered scheduled card evaluation above
                    continue
                else:
                    norm_ev = _normalize_override_event(item, idx)
            else:
                norm_ev = _normalize_override_event(item, idx)

            if norm_ev is None:
                continue
            ev_priv = _is_event_private(
                norm_ev,
                root=root,
                policy=policy,
                private_epic_ids=private_epic_ids,
            )
            norm_ev["private"] = ev_priv
            if exclude_private and ev_priv:
                continue
            raw_events.append(norm_ev)
    elif cards is None:
        scanned_events, scan_priv_ids = _collect_repo_events(
            root,
            epic_dir=epic_dir,
            exclude_private=exclude_private,
            budget_band=norm_band,
            stale_claim_seconds=cfg["stale_claim_seconds"],
            now_ts=eff_now,
            policy=policy,
            configured_streams=configured_streams,
        )
        private_epic_ids |= scan_priv_ids
        raw_events.extend(scanned_events)

    gov, max_wakes_per_min, event_blockers, event_policy_blocks = _prepare_governance_and_blockers(
        root,
        raw_events=raw_events,
        rules_by_event=rules_by_event,
        cfg=cfg,
        eff_now=eff_now,
        all_cards_by_id=all_cards_by_id,
        epic_dir=epic_dir,
    )
    gov_frozen = bool(gov.get("autopilot_frozen", False))
    gov_fail_closed = bool(gov.get("fail_closed", False))
    gov_shadow_mode = bool(gov.get("shadow_mode", False))

    state_corrupt = False
    state_persisted = False

    if dry_run:
        state, _exists, state_corrupt, _mode_ok = _load_reflex_state_readonly(root)
        orig_history = list(state.get("dedup_history") or [])
        evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
            events=raw_events,
            rules_by_event=rules_by_event,
            cfg=cfg,
            state=state,
            state_corrupt=state_corrupt,
            eff_now=eff_now,
            eff_kill_switch=eff_kill_switch,
            eff_board_paused=eff_board_paused,
            budget_band_allows=budget_band_allows,
            global_trust_tier_trusted=global_trusted,
            remaining_slots=remaining_slots,
            mutate_state=False,
            enforce_wake_rate_limit=True,
            max_wakes_per_min=max_wakes_per_min,
            gov_frozen=gov_frozen,
            gov_fail_closed=gov_fail_closed,
            gov_shadow_mode=gov_shadow_mode,
            event_blockers=event_blockers,
            event_policy_blocks=event_policy_blocks,
        )
        cyclic_deadlocks, halted_indices = _detect_halted_cyclic_indices(
            root=root,
            wake_recs=wake_recs,
            pre_wake_recs=list(wake_recs),
            suppressed=suppressed,
            orig_history=orig_history,
            events=raw_events,
        )
        if halted_indices:
            evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
                events=raw_events,
                rules_by_event=rules_by_event,
                cfg=cfg,
                state=state,
                state_corrupt=state_corrupt,
                eff_now=eff_now,
                eff_kill_switch=eff_kill_switch,
                eff_board_paused=eff_board_paused,
                budget_band_allows=budget_band_allows,
                global_trust_tier_trusted=global_trusted,
                remaining_slots=remaining_slots,
                mutate_state=False,
                enforce_wake_rate_limit=True,
                max_wakes_per_min=max_wakes_per_min,
                gov_frozen=gov_frozen,
                gov_fail_closed=gov_fail_closed,
                gov_shadow_mode=gov_shadow_mode,
                event_blockers=event_blockers,
                event_policy_blocks=event_policy_blocks,
                cyclic_halted_indices=halted_indices,
            )
        _strip_internal_event_indices(evaluated, wake_recs, suppressed, noops)
    else:
        with _reflex_state_lock(root):
            state, _exists, state_corrupt, _mode_ok = _load_reflex_state_readonly(root)
            orig_history = list(state.get("dedup_history") or [])
            trial_state = copy.deepcopy(state)
            evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
                events=raw_events,
                rules_by_event=rules_by_event,
                cfg=cfg,
                state=trial_state,
                state_corrupt=state_corrupt,
                eff_now=eff_now,
                eff_kill_switch=eff_kill_switch,
                eff_board_paused=eff_board_paused,
                budget_band_allows=budget_band_allows,
                global_trust_tier_trusted=global_trusted,
                remaining_slots=remaining_slots,
                mutate_state=not state_corrupt,
                enforce_wake_rate_limit=True,
                max_wakes_per_min=max_wakes_per_min,
                gov_frozen=gov_frozen,
                gov_fail_closed=gov_fail_closed,
                gov_shadow_mode=gov_shadow_mode,
                event_blockers=event_blockers,
                event_policy_blocks=event_policy_blocks,
            )
            cyclic_deadlocks, halted_indices = _detect_halted_cyclic_indices(
                root=root,
                wake_recs=wake_recs,
                pre_wake_recs=list(wake_recs),
                suppressed=suppressed,
                orig_history=orig_history,
                events=raw_events,
            )
            if halted_indices:
                evaluated, wake_recs, suppressed, noops = _evaluate_events_against_state(
                    events=raw_events,
                    rules_by_event=rules_by_event,
                    cfg=cfg,
                    state=state,
                    state_corrupt=state_corrupt,
                    eff_now=eff_now,
                    eff_kill_switch=eff_kill_switch,
                    eff_board_paused=eff_board_paused,
                    budget_band_allows=budget_band_allows,
                    global_trust_tier_trusted=global_trusted,
                    remaining_slots=remaining_slots,
                    mutate_state=not state_corrupt,
                    enforce_wake_rate_limit=True,
                    max_wakes_per_min=max_wakes_per_min,
                    gov_frozen=gov_frozen,
                    gov_fail_closed=gov_fail_closed,
                    gov_shadow_mode=gov_shadow_mode,
                    event_blockers=event_blockers,
                    event_policy_blocks=event_policy_blocks,
                    cyclic_halted_indices=halted_indices,
                )
            else:
                state = trial_state
            _strip_internal_event_indices(evaluated, wake_recs, suppressed, noops)
            if not state_corrupt:
                _save_reflex_state(root, state)
                state_persisted = True

    shadow_observations = (
        _emit_shadow_observations(root, evaluated=evaluated, eff_now=eff_now, dry_run=dry_run)
        if gov_shadow_mode
        else []
    )
    inbox_suggestions = _process_inbox_suggestions(
        root,
        raw_events=raw_events,
        cfg=cfg,
        configured_streams=configured_streams,
        exclude_private=exclude_private,
        dry_run=dry_run,
    )
    human_wait_reminders = _collect_human_wait_reminders(
        root,
        exclude_private=exclude_private,
        private_epic_ids=private_epic_ids,
        eff_now=eff_now,
        dry_run=dry_run,
    )

    return _build_reflex_result(
        root=root,
        dry_run=dry_run,
        exclude_private=exclude_private,
        norm_band=norm_band,
        budget_band_allows=budget_band_allows,
        eff_kill_switch=eff_kill_switch,
        eff_board_paused=eff_board_paused,
        eff_active_slots=eff_active_slots,
        cfg=cfg,
        within_slot_cap=within_slot_cap,
        eff_trust_tier=eff_trust_tier,
        global_trusted=global_trusted,
        state_persisted=state_persisted,
        state_corrupt=state_corrupt,
        state=state,
        eff_now=eff_now,
        max_wakes_per_min=max_wakes_per_min,
        gov=gov,
        evaluated=evaluated,
        wake_recs=wake_recs,
        suppressed=suppressed,
        noops=noops,
        inbox_suggestions=inbox_suggestions,
        shadow_observations=shadow_observations,
        config_warnings=config_warnings,
        private_epic_ids=private_epic_ids,
        schedule_result=schedule_result,
        human_wait_reminders=human_wait_reminders,
        cyclic_deadlocks=cyclic_deadlocks,
    )


def get_reflex_status(
    repo_root: Path | str,
    *,
    exclude_private: bool = False,
) -> dict[str, Any]:
    """Return read-only `$0` reflex status, config bounds, and bounded state summary."""
    root = _resolve_repo_root(repo_root)
    cfg, rules, config_warnings = _load_reflex_config(root)
    state, exists, corrupt, mode_ok = _load_reflex_state_readonly(root)
    kill_switch_active = _is_kill_switch_active_on_disk(root)
    board_paused = _is_board_paused_on_disk(root)
    now_ts = time.time()
    gov = cns_mandates.load_effective_governance(root, now_ts=now_ts)
    max_wakes_per_min = _resolve_effective_max_wakes_per_minute(cfg=cfg, gov=gov)

    raw_hist = list(state.get("dedup_history") or [])
    raw_card_hops = dict(state.get("card_hops") or {})
    raw_hops = dict(state.get("hop_counts") or {})
    raw_cd = dict(state.get("last_fired_at") or {})
    raw_wakes = [
        float(ts)
        for ts in (state.get("wake_timestamps") or [])
        if not isinstance(ts, bool) and (now_ts - float(ts)) < 60.0
    ]
    if exclude_private:
        policy = cns_privacy.load_privacy_policy(root)
        configured_streams = cns_privacy._load_all_configured_streams(root)
        private_prefixes: set[str] = set()
        for ep_d in cns_triggers._discover_epic_dirs(root, configured_streams, policy):
            if cns_privacy.is_epic_in_private_stream(root, ep_d):
                private_prefixes.add(cns_triggers._epic_id_for_dir(ep_d))
                private_prefixes.add(ep_d.name)
                try:
                    private_prefixes.add(ep_d.resolve().relative_to(root).as_posix())
                except ValueError:
                    pass
            else:
                eid_pub = cns_triggers._epic_id_for_dir(ep_d)
                for meta in cns_triggers._read_epic_cards(ep_d):
                    if cns_privacy.card_matches_private_policy(
                        card_meta=meta, policy=policy, repo_root=root
                    ):
                        cid_priv = str(meta.get("id") or "").strip()
                        if cid_priv:
                            private_prefixes.add(f"{eid_pub}/{cid_priv}")
                            private_prefixes.add(f"{ep_d.name}/{cid_priv}")

        priv_keys_state: set[str] = {
            str(k) for k in (state.get("private_keys") or []) if isinstance(k, str) and k
        }
        try:
            bdir = cns_board.board_dir(root)
            msg_path = cns_board._messages_path(bdir)
            if msg_path.is_file():
                for msg in cns_board._read_messages_readonly(msg_path):
                    if not isinstance(msg, dict):
                        continue
                    m_ep = str(msg.get("epic") or "").strip()
                    m_priv = (
                        bool(msg.get("private", False))
                        or str(msg.get("visibility") or "").strip().lower() == "private"
                        or (bool(m_ep) and any(m_ep == p or m_ep.startswith(p + "/") for p in private_prefixes if p))
                    )
                    if m_priv:
                        mid = str(msg.get("id") or "").strip()
                        if mid:
                            priv_keys_state.add(mid)
                            priv_keys_state.add(f"board:{mid}")
        except Exception:  # noqa: BLE001
            pass

        def _strip_reflex_prefixes(val: str) -> str:
            cur = str(val or "").strip()
            changed = True
            while changed:
                changed = False
                for pfx in ("wake_on:", "board:", "card:"):
                    if cur.startswith(pfx):
                        cur = cur[len(pfx) :]
                        changed = True
            return cur

        def _is_priv_target(val: str) -> bool:
            if not val:
                return False
            if val in priv_keys_state:
                return True
            stripped = _strip_reflex_prefixes(val)
            if stripped in priv_keys_state:
                return True
            if ".cns-local" in val or ".eos-local" in val or "/private/" in val.lower():
                return True
            return any(stripped == p or stripped.startswith(p + "/") for p in private_prefixes if p)

        priv_hop_keys: set[str] = set(priv_keys_state)
        priv_targets: set[str] = set(priv_keys_state)
        visible_hist: list[dict[str, Any]] = []
        for entry in raw_hist:
            if not isinstance(entry, dict):
                continue
            tk = str(entry.get("target_key") or "")
            hk = str(entry.get("hop_key") or "")
            chk = str(entry.get("card_hop_key") or "")
            if bool(entry.get("private", False)) or _is_priv_target(tk) or _is_priv_target(hk) or _is_priv_target(chk):
                if hk:
                    priv_hop_keys.add(hk)
                if chk:
                    priv_hop_keys.add(chk)
                if tk:
                    priv_targets.add(tk)
                continue
            visible_hist.append(entry)
        visible_card_hops = {
            k: v
            for k, v in raw_card_hops.items()
            if k not in priv_hop_keys and not _is_priv_target(k)
        }
        visible_hops = {
            k: v
            for k, v in raw_hops.items()
            if k not in priv_hop_keys and not _is_priv_target(k)
        }
        visible_cd = {
            k: v
            for k, v in raw_cd.items()
            if k not in priv_keys_state
            and not _is_priv_target(k)
            and not ("::" in k and (k.split("::", 1)[1] in priv_targets or _is_priv_target(k.split("::", 1)[1])))
        }
    else:
        visible_hist = raw_hist
        visible_card_hops = raw_card_hops
        visible_hops = raw_hops
        visible_cd = raw_cd

    return {
        "ok": not corrupt,
        "exclude_private": bool(exclude_private),
        "schema_version": state.get("schema_version", REFLEX_SCHEMA_VERSION),
        "config": {
            **cfg,
            "max_reflex_wakes_per_minute": max_wakes_per_min,
            "rules_count": len(rules),
            "enabled_rules_count": sum(1 for r in rules if r.get("enabled", True)),
        },
        "kill_switch_active": kill_switch_active,
        "board_paused": board_paused,
        "governance": {
            "mandate_epoch": int(gov.get("mandate_epoch") or 1),
            "frozen": bool(gov.get("autopilot_frozen", False)),
            "shadow_mode": bool(gov.get("shadow_mode", False)),
            "fail_closed": bool(gov.get("fail_closed", False)),
            "enforcement_mode": str(gov.get("enforcement_mode") or "off"),
        },
        "state_exists": exists,
        "state_path": REFLEX_STATE_REL_PATH,
        "state_mode_ok": mode_ok,
        "state_corrupt": corrupt,
        "updated_at": state.get("updated_at", 0.0),
        "updated_iso": state.get("updated_iso", ""),
        "card_hops": visible_card_hops,
        "hop_counts": visible_hops,
        "last_fired_at": visible_cd,
        "wake_timestamps": raw_wakes,
        "wakes_in_last_minute": len(raw_wakes),
        "max_reflex_wakes_per_minute": max_wakes_per_min,
        "dedup_history_count": len(visible_hist),
        "recent_events": visible_hist[-20:],
        "counters": dict(state.get("counters") or {}),
        "rules": rules,
        "config_warnings": config_warnings,
    }


def evaluate_reflex_llm_hook(
    repo_root: Path | str,
    *,
    prompt: str = "",
    card_meta: Mapping[str, Any] | None = None,
    card_uid: str = "",
    is_quarantined: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Optional ``autopilot_reflex`` hook routed via ``cns_llm_router`` ($0 local default)."""
    try:
        import cns_llm_router as _eos_llm_router
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_llm_router as _eos_llm_router

    res = _eos_llm_router.route_llm_call(
        repo_root,
        surface="autopilot_reflex",
        system_prompt="Evaluate the EOS reflex trigger concisely without mutating policy or bypassing gates.",
        prompt=prompt or "Summarize current reflex wake state.",
        card_meta=card_meta,
        card_uid=card_uid,
        is_quarantined=is_quarantined,
        dry_run=dry_run,
        actor="eos-reflex",
        stage="autopilot_reflex",
    )
    return {
        "ok": res.ok,
        "status": res.status,
        "text": res.text,
        "provider": res.provider,
        "model": res.model,
        "gate_decision": res.gate_decision,
        "downgraded_to_zero_cost": res.downgraded_to_zero_cost,
        "cost_usd": res.cost_usd,
    }


__all__ = [
    "ALL_BUDGET_BANDS",
    "ALLOWING_BUDGET_BANDS",
    "ALLOWLISTED_INTEL_STREAMS",
    "DEFAULT_COOLDOWN_SECONDS",
    "DEFAULT_MAX_REFLEX_HOPS",
    "DEFAULT_MAX_REFLEX_WAKES_PER_MINUTE",
    "DEFAULT_REFLEX_RULES",
    "DEFAULT_SLOT_CAP",
    "DEFAULT_STALE_CLAIM_SECONDS",
    "FORBIDDEN_RULE_KEYS",
    "IMMUTABLE_NOOP_EVENT_TYPES",
    "KILL_SWITCH_REL_PATH",
    "LLM_WAKE_CLASSIFICATIONS",
    "LOCAL_REFLEX_CONFIG_REL_PATH",
    "MAX_COOLDOWN_ENTRIES",
    "MAX_COOLDOWN_SECONDS_LIMIT",
    "MAX_DEDUP_HISTORY",
    "MAX_HOP_ENTRIES",
    "MAX_LOCAL_RULES",
    "MAX_REFLEX_HOPS_LIMIT",
    "MAX_SLOT_CAP_LIMIT",
    "MAX_WAKE_TIMESTAMPS",
    "MIN_COOLDOWN_SECONDS",
    "MIN_MAX_REFLEX_WAKES_PER_MINUTE",
    "MIN_REFLEX_HOPS",
    "MIN_SLOT_CAP",
    "REFLEX_DISPATCH_GATE_DECISIONS",
    "REFLEX_LOCK_REL_PATH",
    "REFLEX_SCHEMA_VERSION",
    "REFLEX_STATE_REL_PATH",
    "REFLEX_WAKE_CLASSIFICATIONS",
    "ReflexError",
    "ReflexStateError",
    "TRUSTED_TIERS",
    "WATCH_ACT_TRIGGER_KINDS",
    "canonical_card_hop_key",
    "compute_inbox_drop_suggestion",
    "evaluate_reflex_dispatch_gate",
    "evaluate_reflex_llm_hook",
    "evaluate_reflexes",
    "get_reflex_status",
    "list_reflex_rules",
    "reflex_tick",
    "reset_reflex_state",
]
