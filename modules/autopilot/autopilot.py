"""Opt-in local Autopilot supervisor (``eos dispatch``) for ``modules/autopilot/``.

Pure Python 3.9+ stdlib (+ optional PyYAML). ZERO LLM SDKs, ZERO network calls,
ZERO ``shell=True``, ZERO dynamic ``importlib``, ZERO edits to ``framework/``,
and ZERO nested ``epic_lock`` + ``board_lock`` acquisitions.

Integrates Layer-1 safety primitives from ``framework/cns_autopilot_kernel.py``:
  - ``evaluate_autopilot_dispatch_gate()``
  - ``evaluate_autopilot_capability_gate()`` / ``check_capability()``
  - ``evaluate_budget_pacing_gate()`` & ``classify_spend_band()``
  - ``MiddlewareChain`` with non-removable Layer-1 pre/post bookends
  - ``StartupContextMiddleware`` with bounded ``<untrusted_*>``-fenced memory
  - Symmetric positive/negative ``ResultsLedger`` (``.eos-local/results_ledger.json``, ``0o600``)
  - Isolated sibling worktrees (``cns_worktree``) and archive-before-reset
    rewind hook (``cns_rewind``) on runner failure, timeout, or kill-switch halt.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import hashlib
import json
import math
import os
import secrets
import shlex
import signal
import subprocess
import sys
import time
import uuid
import warnings
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "epic.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import cns_autopilot_kernel  # noqa: E402
import cns_blueprints  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control_loops  # noqa: E402
import cns_device  # noqa: E402
import cns_followon  # noqa: E402
import cns_llm_router  # noqa: E402
import cns_mandates  # noqa: E402
import cns_privacy  # noqa: E402
import cns_proof  # noqa: E402
import cns_reflex  # noqa: E402
import cns_remote_leases  # noqa: E402
import cns_remote_transport  # noqa: E402
import cns_rewind  # noqa: E402
import cns_security  # noqa: E402
import cns_v19_gates  # noqa: E402
import cns_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402

try:
    from . import runners, swarm_bridge, watchdog  # noqa: E402
except ImportError:
    import runners  # type: ignore[no-redef]
    import swarm_bridge  # type: ignore[no-redef]
    import watchdog  # type: ignore[no-redef]


MODULE_NAME = "autopilot"
EXTRA_STAGES: tuple[str, ...] = ()
CARD_SCHEMA: dict[str, str] = {}

DEFAULT_BUDGET_CAP_USD = 20.0
DEFAULT_RUNNER_TIMEOUT_SECONDS = 300.0
DEFAULT_WATCHDOG_GRACE_SECONDS = watchdog.DEFAULT_GRACE_SECONDS
DEFAULT_HEARTBEAT_SECONDS = watchdog.DEFAULT_HEARTBEAT_SECONDS
DEFAULT_RUN_RESERVATION_USD = cns_autopilot_kernel.DEFAULT_RUN_RESERVATION_USD
DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR = cns_autopilot_kernel.DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR
DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR = cns_autopilot_kernel.DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR
DEFAULT_MAX_AUTO_PROMOTED_FOLLOWONS_PER_WAVE = 3
KILL_SWITCH_REL_PATH = ".eos-local/kill_switch.json"


class AutopilotDispatchError(RuntimeError):
    """Raised on fatal Autopilot configuration or dispatch boundary failures."""


def module_metadata() -> dict[str, Any]:
    """Return metadata describing the optional ``autopilot`` module."""
    return {
        "name": MODULE_NAME,
        "version": "1.7.0",
        "default_enabled": False,
        "cli_commands": ["dispatch"],
        "extra_stages": list(EXTRA_STAGES),
        "card_schema": dict(CARD_SCHEMA),
    }


def _resolve_repo_root(repo_root: Path | str | None, epic_path: Path | str | None = None) -> Path:
    if repo_root is not None:
        return cns_worktree.resolve_primary_repo_root(Path(repo_root).expanduser().resolve())
    if epic_path is not None:
        ep = epic_mod.load_epic(epic_path)
        return cns_worktree.resolve_primary_repo_root(ep.repo_root or ep.root)
    return cns_worktree.resolve_primary_repo_root(Path.cwd())


def _is_module_enabled(
    repo_root: Path,
    *,
    repo_config: dict[str, Any] | None = None,
    override: bool | None = None,
    master_policy: dict[str, Any] | None = None,
) -> bool:
    if override is not None:
        return bool(override)
    cfg = repo_config if repo_config is not None else cns_config.load_repo_config(repo_root=repo_root)
    if not isinstance(cfg, dict):
        return False
    try:
        ap_cfg = cns_config.load_autopilot_config(cfg, master_policy=master_policy)
        return bool(ap_cfg.get("enabled", False))
    except cns_config.SwarmCNSConfigError:
        return False


def load_autopilot_followons_config(
    repo_config: dict[str, Any] | None = None,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load opt-in ``autopilot.followons`` settings (default ``enabled: False``) with monotonic clamping."""
    rc = repo_config if isinstance(repo_config, dict) else {}
    ap = rc.get("autopilot") if isinstance(rc.get("autopilot"), dict) else {}
    fo = ap.get("followons") if isinstance(ap.get("followons"), dict) else {}

    mp = cns_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)
    mp_ap = cns_autopilot_kernel._extract_master_autopilot_section(mp)
    mp_fo = mp_ap.get("followons") if isinstance(mp_ap.get("followons"), dict) else {}
    mp_top_fo = mp.get("followons") if isinstance(mp.get("followons"), dict) else {}

    enabled = bool(fo.get("enabled", False))
    policy_allows_tier2 = bool(fo.get("policy_allows_tier2", True))
    raw_cap = fo.get("max_auto_promoted_per_wave", DEFAULT_MAX_AUTO_PROMOTED_FOLLOWONS_PER_WAVE)
    if isinstance(raw_cap, bool) or not isinstance(raw_cap, int) or raw_cap < 0:
        max_auto = DEFAULT_MAX_AUTO_PROMOTED_FOLLOWONS_PER_WAVE
    else:
        max_auto = min(20, raw_cap)

    for mp_src in (mp_ap, mp):
        if mp_src.get("enabled") is False:
            enabled = False
    for mp_fo_src in (mp_fo, mp_top_fo):
        if mp_fo_src.get("enabled") is False:
            enabled = False
        if mp_fo_src.get("policy_allows_tier2") is False:
            policy_allows_tier2 = False
        mp_cap = mp_fo_src.get("max_auto_promoted_per_wave")
        if not isinstance(mp_cap, bool) and isinstance(mp_cap, int) and mp_cap >= 0:
            max_auto = min(max_auto, mp_cap)

    return {
        "enabled": enabled,
        "policy_allows_tier2": policy_allows_tier2,
        "max_auto_promoted_per_wave": max_auto,
    }


def consume_autopilot_followons(
    repo_root: Path | str,
    *,
    epic_path: Path | str | None = None,
    target_epic_name: str | None = None,
    dry_run: bool = False,
    exclude_private: bool = False,
    module_enabled: bool | None = None,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
    budget_state: dict[str, Any] | None = None,
    topo_info: dict[str, Any] | None = None,
    active_swarms: Sequence[str | Mapping[str, Any]] | None = None,
    stream_owns_paths: Sequence[str] = (),
    worktree_diff_paths: Sequence[str] = (),
) -> dict[str, Any]:
    """Opt-in policy-bounded Autopilot follow-on consumer gated by ``cns_control_loops``."""
    primary_root = _resolve_repo_root(repo_root, epic_path)
    eff_rc = repo_config if repo_config is not None else cns_config.load_repo_config(repo_root=primary_root)
    eff_mp = cns_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)
    mod_enabled = _is_module_enabled(
        primary_root,
        repo_config=eff_rc,
        override=module_enabled,
        master_policy=eff_mp,
    )
    fo_cfg = load_autopilot_followons_config(eff_rc, master_policy=eff_mp)
    if not fo_cfg["enabled"]:
        return {
            "enabled": False,
            "module_enabled": mod_enabled,
            "authority_allowed": False,
            "authority_decision": "followons_disabled",
            "promoted_count": 0,
            "promoted": [],
            "escalated_count": 0,
            "escalated": [],
            "held": [],
            "deferred_cap": [],
            "errors": [],
        }

    eff_target_epic = target_epic_name
    if not eff_target_epic and epic_path is not None:
        eff_target_epic = cns_control_loops._normalize_epic_token(epic_path)

    eff_topo = (
        topo_info
        if isinstance(topo_info, dict)
        else cns_control_loops.detect_active_topology(
            primary_root,
            active_swarms=active_swarms,
            autopilot_enabled=mod_enabled,
            target_epic=eff_target_epic,
        )
    )
    topology = str(eff_topo.get("topology") or "autopilot_reflex")
    target_has_active_swarm, autopilot_supervises_target = cns_control_loops.resolve_target_swarm_supervision(
        eff_topo,
        target_epic=eff_target_epic,
        autopilot_enabled=mod_enabled,
    )
    target_swarm_post_verify = False
    if eff_target_epic:
        te_cf = eff_target_epic.casefold()
        target_swarm_post_verify = any(
            str(sw.get("epic") or "").casefold() == te_cf and bool(sw.get("post_verify"))
            for sw in (eff_topo.get("active_swarms") or ())
        ) or cns_control_loops._check_epic_post_verify_on_disk(primary_root, eff_target_epic)

    authority_decision = cns_control_loops.evaluate_control_loop_authority_gate(
        topology=topology,
        actor="autopilot",
        item_quarantined=False,
        target_swarm_post_verify=target_swarm_post_verify,
        cyclic_loop_detected=False,
        watcher_active=True,
        target_has_active_swarm=target_has_active_swarm,
        autopilot_supervises_target=autopilot_supervises_target,
    )
    if authority_decision != "allow_dispatch":
        return {
            "enabled": True,
            "module_enabled": mod_enabled,
            "authority_allowed": False,
            "authority_decision": authority_decision,
            "topology": topology,
            "target_has_active_swarm": target_has_active_swarm,
            "autopilot_supervises_target": autopilot_supervises_target,
            "promoted_count": 0,
            "promoted": [],
            "escalated_count": 0,
            "escalated": [],
            "held": [],
            "deferred_cap": [],
            "errors": [],
        }

    ks_active = is_kill_switch_active(primary_root)
    paused = is_board_paused(primary_root)
    frozen = cns_mandates.is_autopilot_frozen(primary_root)
    eff_budget = (
        budget_state
        if isinstance(budget_state, dict)
        else evaluate_budget_state(
            primary_root,
            master_policy=eff_mp,
            repo_config=eff_rc,
            is_new_launch=True,
            kill_switch_active=ks_active,
        )
    )
    triage_res = cns_followon.triage_open_followons_for_autopilot(
        primary_root,
        autopilot_enabled=mod_enabled,
        kill_switch_active=(ks_active or paused or frozen),
        policy_allows_tier2=fo_cfg["policy_allows_tier2"],
        budget_ok=bool(eff_budget.get("allows_launch", True)),
        max_auto_promoted=fo_cfg["max_auto_promoted_per_wave"],
        exclude_private=exclude_private,
        epic=epic_path,
        stream_owns_paths=stream_owns_paths,
        worktree_diff_paths=worktree_diff_paths,
        dry_run=dry_run,
    )
    return {
        "enabled": True,
        "module_enabled": mod_enabled,
        "authority_allowed": True,
        "authority_decision": authority_decision,
        "topology": topology,
        "target_has_active_swarm": target_has_active_swarm,
        "autopilot_supervises_target": autopilot_supervises_target,
        "max_auto_promoted_per_wave": fo_cfg["max_auto_promoted_per_wave"],
        **triage_res,
    }


def is_kill_switch_active(repo_root: Path | str) -> bool:
    """Check ``.eos-local/kill_switch.json`` (or S1-06 ``cns_board.get_kill_switch_state``), fail-closed."""
    root = Path(repo_root).expanduser().resolve()
    getter = getattr(cns_board, "get_kill_switch_state", None)
    if callable(getter):
        try:
            res = getter(root)
            if isinstance(res, dict) and bool(res.get("active", False)):
                return True
        except Exception:  # noqa: BLE001
            return True

    for cand_name in (".cns-local", ".eos-local"):
        cand_dir = root / cand_name
        if cand_dir.is_symlink():
            return True
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    ks_path = local_dir / "kill_switch.json"
    if ks_path.is_symlink():
        return True
    if not ks_path.exists():
        return False
    if not ks_path.is_file():
        return True
    try:
        if not ks_path.resolve().is_relative_to(root):
            return True
        loaded = json.loads(ks_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    if not isinstance(loaded, dict):
        return True
    return bool(loaded.get("active", False))


def is_board_paused(repo_root: Path | str) -> bool:
    """Read ``.eos-board/control.json`` lock-free; fail-closed on corruption."""
    root = Path(repo_root).expanduser().resolve()
    try:
        bdir = cns_board.board_dir(root)
        ctrl_path = cns_board._control_path(bdir)
        ctrl = cns_board._load_control_readonly(ctrl_path)
        return bool(ctrl.get("paused", False))
    except Exception:  # noqa: BLE001
        return True


def is_rollback_fence_active(
    repo_root: Path | str,
    *,
    card_id: str | None = None,
    epic_id: str | None = None,
    card_uid: str | None = None,
) -> bool:
    """Return True if ``.eos-local/rollback_fence.json`` is active for the target card/epic (or corrupt/symlinked)."""
    root = cns_worktree.resolve_primary_repo_root(Path(repo_root).expanduser().resolve())
    try:
        fence = cns_mandates._load_private_json_doc(root, cns_mandates._ROLLBACK_FENCE_REL, {"active": False})
    except Exception:  # noqa: BLE001
        return True
    if not isinstance(fence, dict):
        return True
    if not bool(fence.get("active", False)):
        return False

    clean_uid = str(card_uid or "").strip()
    clean_epic = str(epic_id or "").strip()
    clean_cid = str(card_id or "").strip()
    if "/" in clean_cid:
        left, right = clean_cid.split("/", 1)
        clean_uid = clean_uid or clean_cid
        clean_epic = clean_epic or left.strip()
        clean_cid = right.strip()
    if clean_uid and "/" in clean_uid:
        left, right = clean_uid.split("/", 1)
        clean_epic = clean_epic or left.strip()
        clean_cid = clean_cid or right.strip()
    if clean_epic and clean_cid and not clean_uid:
        clean_uid = f"{clean_epic}/{clean_cid}"

    fence_epic = str(fence.get("epic") or fence.get("epic_id") or "").strip()
    f_dec = str(fence.get("decision_id") or "").strip()
    if not fence_epic and f_dec:
        try:
            ledger = cns_mandates._load_private_json_doc(
                root,
                cns_mandates._DECISION_LEDGER_REL,
                {"schema_version": 1, "decisions": {}},
            )
            decs = ledger.get("decisions") if isinstance(ledger, dict) else {}
            if isinstance(decs, dict):
                f_key = cns_mandates._find_decision_key(decs, f_dec)
                if f_key and isinstance(decs.get(f_key), dict):
                    fence_epic = str(decs[f_key].get("epic") or "").strip()
        except Exception:  # noqa: BLE001
            return True

    f_refs = [
        str(c).strip()
        for c in (list(fence.get("affected_card_uids") or []) + list(fence.get("affected_cards") or []))
        if str(c).strip()
    ]
    if clean_cid or clean_uid:
        return cns_mandates._matches_card_scope(
            f_refs,
            entry_epic=fence_epic,
            card_id=clean_cid,
            epic_id=clean_epic,
            card_uid=clean_uid,
            empty_matches=True,
        )

    if not f_refs:
        if clean_epic and fence_epic:
            return fence_epic == clean_epic
        return True
    if clean_epic:
        qualified_refs = {r for r in f_refs if "/" in r}
        bare_refs = {r for r in f_refs if "/" not in r}
        if any(q.startswith(f"{clean_epic}/") for q in qualified_refs):
            return True
        if fence_epic:
            return fence_epic == clean_epic
        if qualified_refs and not bare_refs:
            return False
        return True
    return True


def _load_ap_v2_limits(
    repo_root: Path,
    *,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return cns_autopilot_kernel.resolve_effective_autopilot_limits(
        repo_root,
        master_policy=master_policy,
        repo_config=repo_config,
    )


def _extract_cap_from_mapping(mapping: Mapping[str, Any] | None) -> float | None:
    if not isinstance(mapping, Mapping):
        return None
    found_vals: list[float] = []
    for key in ("max_daily_cap_usd", "daily_cap_usd", "max_daily_cost_usd"):
        raw = mapping.get(key)
        if raw is not None and not isinstance(raw, bool):
            try:
                val = float(raw)
                if math.isfinite(val) and val > 0.0:
                    found_vals.append(val)
            except (TypeError, ValueError):
                pass
    return min(found_vals) if found_vals else None


def evaluate_budget_state(
    repo_root: Path | str,
    *,
    budget_cap_usd: float | None = None,
    spent_usd: float | None = None,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
    is_new_launch: bool = True,
    kill_switch_active: bool | None = None,
) -> dict[str, Any]:
    """Compute effective clamped budget cap, spend band, and pacing gate decision."""
    root = Path(repo_root).expanduser().resolve()
    rc = repo_config if repo_config is not None else cns_config.load_repo_config(repo_root=root)
    mp = cns_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)

    # Monotonic daily cap resolution (can only tighten).
    caps: list[float] = []
    if budget_cap_usd is not None and not isinstance(budget_cap_usd, bool):
        val = float(budget_cap_usd)
        if not math.isfinite(val) or val < 0.0:
            raise AutopilotDispatchError(f"Invalid budget_cap_usd: {budget_cap_usd!r}")
        caps.append(val)

    mp_ap = cns_autopilot_kernel._extract_master_autopilot_section(mp)
    limits = _load_ap_v2_limits(root, master_policy=mp, repo_config=rc)
    dev_quotas: dict[str, Any] | None = None
    try:
        dev_profile = cns_device.load_effective_device_profile(root)
        if isinstance(dev_profile, dict):
            dev_quotas = dev_profile.get("quotas") if isinstance(dev_profile.get("quotas"), dict) else dev_profile
    except Exception:  # noqa: BLE001
        dev_quotas = None

    gov_dials = (limits.get("governance") or {}).get("dials") if limits.get("governance_configured") else None
    for src in (
        rc.get("budget_pacing") if isinstance(rc, dict) else None,
        rc.get("autopilot") if isinstance(rc, dict) else None,
        rc.get("governance") if isinstance(rc, dict) else None,
        mp if isinstance(mp, dict) else None,
        mp_ap,
        mp_ap.get("budget_pacing") if isinstance(mp_ap, dict) else None,
        mp.get("budget_pacing") if isinstance(mp, dict) else None,
        mp.get("dials") if isinstance(mp, dict) else None,
        gov_dials if isinstance(gov_dials, dict) else None,
        dev_quotas,
    ):
        found = _extract_cap_from_mapping(src)
        if found is not None:
            caps.append(found)

    bp_clamped = cns_config.load_budget_pacing_config(rc, master_policy=mp)
    eff_cap = min(caps) if caps else DEFAULT_BUDGET_CAP_USD

    amber_pct = float(bp_clamped["amber_pct"])
    orange_pct = float(bp_clamped["orange_pct"])
    red_pct = float(bp_clamped["red_pct"])

    base_spent = 0.0
    if spent_usd is not None and not isinstance(spent_usd, bool):
        base_spent = float(spent_usd)
    else:
        device_hook = getattr(cns_device, "get_current_budget_band", None)
        used_hook = False
        if callable(device_hook):
            try:
                hook_res = device_hook(root, cap_usd=eff_cap)
                if isinstance(hook_res, dict) and "spent_usd" in hook_res:
                    base_spent = float(hook_res["spent_usd"])
                    used_hook = True
            except Exception:  # noqa: BLE001
                used_hook = False
        if not used_hook:
            try:
                summary = cns_device.summarize_rolling_24h_usage(root)
                base_spent = float(summary.get("cost_usd_24h") or 0.0)
            except Exception:  # noqa: BLE001
                base_spent = 0.0

    try:
        res_summary = cns_autopilot_kernel.get_budget_reservation_summary(root)
    except Exception:  # noqa: BLE001
        res_summary = {
            "active_reservations": 0,
            "active_reserved_usd": 0.0,
            "invocations_last_hour": 0,
            "wall_minutes_last_hour": 0.0,
            "cost_usd_last_hour": 0.0,
        }

    active_reserved = float(res_summary.get("active_reserved_usd") or 0.0)
    eff_spent = base_spent + active_reserved
    inv_1h = int(res_summary.get("invocations_last_hour") or 0)
    wall_min_1h = float(res_summary.get("wall_minutes_last_hour") or 0.0)
    cost_1h = float(res_summary.get("cost_usd_last_hour") or 0.0)
    max_inv_hr = int(limits["max_runner_invocations_per_hour"])
    max_wall_hr = int(limits["max_runner_wall_minutes_per_hour"])
    hourly_cap_usd = limits.get("spend_cap_hourly_usd")

    ks_active = is_kill_switch_active(root) if kill_switch_active is None else bool(kill_switch_active)
    hard_cap_breached = (eff_cap > 0.0 and eff_spent >= eff_cap) or (eff_cap <= 0.0 and eff_spent > 0.0)
    if hourly_cap_usd is not None and (cost_1h + active_reserved) >= float(hourly_cap_usd):
        hard_cap_breached = True
    spend_band = cns_autopilot_kernel.classify_spend_band(
        eff_spent,
        eff_cap,
        amber_pct=amber_pct,
        orange_pct=orange_pct,
        red_pct=red_pct,
    )
    action, reason = cns_autopilot_kernel.evaluate_budget_pacing_gate(
        spend_band=spend_band,
        is_new_launch=is_new_launch,
        is_kill_switch_active=ks_active,
        hard_cap_breached=hard_cap_breached,
    )
    allows_launch = action in ("allow_full", "downshift_worker")
    if is_new_launch and allows_launch:
        if inv_1h >= max_inv_hr:
            allows_launch = False
            action = "freeze_new_launches"
            reason = "max_runner_invocations_per_hour_exceeded"
        elif wall_min_1h >= float(max_wall_hr):
            allows_launch = False
            action = "freeze_new_launches"
            reason = "max_runner_wall_minutes_per_hour_exceeded"
    return {
        "spent_usd": round(eff_spent, 6),
        "base_spent_usd": round(base_spent, 6),
        "active_reserved_usd": round(active_reserved, 6),
        "cap_usd": round(eff_cap, 6),
        "hourly_cap_usd": round(float(hourly_cap_usd), 6) if hourly_cap_usd is not None else None,
        "spend_band": spend_band,
        "action": action,
        "reason": reason,
        "allows_launch": allows_launch,
        "downshift_worker": action == "downshift_worker",
        "hard_cap_breached": hard_cap_breached,
        "kill_switch_active": ks_active,
        "invocations_last_hour": inv_1h,
        "wall_minutes_last_hour": round(wall_min_1h, 4),
        "cost_usd_last_hour": round(cost_1h, 6),
        "max_runner_invocations_per_hour": max_inv_hr,
        "max_runner_wall_minutes_per_hour": max_wall_hr,
        "run_reservation_usd": float(limits["default_run_reservation_usd"]),
    }


def _discover_epics_in_repo(repo_root: Path) -> list[epic_mod.Epic]:
    found: list[epic_mod.Epic] = []
    seen: set[Path] = set()
    for base in (repo_root / "specs", repo_root / "internal" / "specs", repo_root / "internal" / "founder-private"):
        if not base.is_dir():
            continue
        for meta_name in ("_cns", "_eos"):
            for cand in sorted(base.rglob(meta_name)):
                if not cand.is_dir() or cand.is_symlink():
                    continue
                ep_root = cand.parent.resolve()
                if ep_root in seen:
                    continue
                seen.add(ep_root)
                try:
                    found.append(epic_mod.load_epic(ep_root))
                except Exception:  # noqa: BLE001
                    continue
    return found


def _resolve_target_epics(repo_root: Path, epic_arg: Path | str | None) -> list[epic_mod.Epic]:
    if epic_arg is None:
        return _discover_epics_in_repo(repo_root)
    raw_str = str(epic_arg).strip()
    cand_path = Path(raw_str).expanduser()
    if not cand_path.is_absolute():
        cand_path = repo_root / cand_path
    if (cand_path / "_cns").is_dir() or (cand_path / "_eos").is_dir() or (cand_path.name in ("_cns", "_eos") and cand_path.is_dir()):
        return [epic_mod.load_epic(cand_path)]
    matched = epic_mod.find_epic_folder(repo_root, raw_str)
    if matched is not None:
        return [epic_mod.load_epic(matched)]
    return [epic_mod.load_epic(epic_arg)]


def _is_card_cyclic_deadlocked(
    repo_root: Path,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
) -> bool:
    """Return True when ``ep/card`` has tripped the offline cyclic dispatch deadlock detector."""
    card_uid = f"{ep.name}/{card.id}"
    hist = cns_control_loops.collect_dispatch_cycle_history(
        repo_root,
        card_id=card.id,
        epic_id=ep.name,
        card_uid=card_uid,
    )
    return bool(
        cns_control_loops.detect_cyclic_dispatch_deadlock(
            hist,
            card_id=card.id,
            epic_id=ep.name,
            card_uid=card_uid,
        ).get("cyclic_loop_detected")
    )


def _claim_card_with_skipped_precedence(
    primary_root: Path,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    *,
    worker_agent: str,
    worker_session_id: str,
    note: str,
    has_git: bool,
    skipped_uids: set[str],
    repo_config: dict[str, Any],
) -> None:
    """Claim ``card``, bypassing queue precedence only when the blocking top card is deadlocked or claim-failed."""
    claim_kwargs: dict[str, Any] = {
        "agent": worker_agent,
        "session_id": worker_session_id,
        "note": note,
        "worktree": "auto" if has_git else None,
        "owns_paths": card.lst("owns_paths") or None,
        "owner_pid": os.getpid(),
        "autonomous": True,
    }
    try:
        epic_mod.claim_card(ep, card.id, **claim_kwargs)
    except epic_mod.QueuePrecedenceError as q_exc:
        if getattr(q_exc, "reason_code", "") != "higher_priority_ready":
            raise
        top_cid = str(getattr(q_exc, "top_card_id", "") or "").strip()
        if not top_cid:
            raise
        top_uid = f"{ep.name}/{top_cid}"
        top_skipped = top_uid in skipped_uids
        if not top_skipped:
            try:
                all_cards, _ = epic_mod.load_cards(ep)
                top_card = all_cards.get(top_cid)
                if top_card is not None and (
                    _is_card_cyclic_deadlocked(primary_root, ep, top_card)
                    or cns_autopilot_kernel.check_card_quarantine(
                        primary_root,
                        epic_root=ep.root,
                        epic_id=ep.name,
                        card_id=top_card.id,
                        card_meta=top_card.meta,
                    )[0]
                ):
                    top_skipped = True
            except Exception:  # noqa: BLE001
                top_skipped = False
        if not top_skipped:
            raise
        try:
            eff_inbox = epic_mod.load_effective_owner_inbox(ep, repo_root=primary_root, cfg=repo_config)
            if any(epic_mod._inbox_entry_blocks_claim(e, card.id) for e in eff_inbox):
                raise
        except Exception:
            raise q_exc
        epic_mod.claim_card(
            ep,
            card.id,
            ack_precedence=f"Autopilot skipped {top_cid} (cyclic deadlock or claim error)",
            **claim_kwargs,
        )


def _select_ready_candidates(
    epics: Sequence[epic_mod.Epic],
    *,
    max_count: int,
    card_filter: str | None = None,
    exclude_private: bool = False,
    repo_root: Path,
) -> list[tuple[epic_mod.Epic, epic_mod.Card, bool]]:
    policy = cns_privacy.load_privacy_policy(repo_root)
    selected: list[tuple[epic_mod.Epic, epic_mod.Card, bool]] = []
    claimed_paths: list[str] = []

    for ep in epics:
        is_priv_epic = cns_privacy.is_epic_in_private_stream(repo_root, ep.root)
        cards, _errs = epic_mod.load_cards(ep)
        for c in cards.values():
            if epic_mod.is_card_claimed(c):
                claimed_paths.extend(c.lst("owns_paths"))

        for card in epic_mod.ready_cards(cards, repo_root=repo_root):
            if card_filter and card.id != card_filter:
                continue
            if epic_mod.is_card_claimed(card):
                continue
            if bool(card.opt("awaiting")):
                continue
            try:
                dec_blockers = cns_mandates.resolve_blocking_decisions(
                    repo_root,
                    ep.root,
                    card,
                    all_cards=cards,
                )
            except Exception:  # noqa: BLE001
                dec_blockers = [{"decision_id": "DEC-ERROR", "reason": "decision check failed"}]
            if dec_blockers:
                continue
            q_allowed, _q_info = cns_autopilot_kernel.check_card_inbox_quarantine(
                card.meta,
                epic_root=ep.root,
                repo_root=repo_root,
            )
            if not q_allowed:
                continue
            is_priv_card = is_priv_epic or cns_privacy.card_matches_private_policy(
                card_meta=card.meta,
                policy=policy,
                repo_root=repo_root,
            )
            if exclude_private and is_priv_card:
                continue
            # Filter deadlocked and poison-quarantined cards per-candidate unless --card explicitly targets one.
            if not card_filter:
                if _is_card_cyclic_deadlocked(repo_root, ep, card):
                    continue
                is_pq, _pq_info = cns_autopilot_kernel.check_card_quarantine(
                    repo_root,
                    epic_root=ep.root,
                    epic_id=ep.name,
                    card_id=card.id,
                    card_meta=card.meta,
                )
                if is_pq:
                    continue

            owns = card.lst("owns_paths")
            if owns and claimed_paths and cns_board.find_path_overlaps(owns, claimed_paths):
                continue

            selected.append((ep, card, is_priv_card))
            claimed_paths.extend(owns)
            if len(selected) >= max_count:
                return selected

    return selected


def _build_runner_invocation(
    spec: runners.RunnerSpec,
    prompt_text: str,
    *,
    base_env: Mapping[str, str] | None,
    repo_root: Path,
    worktree_path: Path,
    run_token: str | None = None,
    extra_env: Mapping[str, str] | None = None,
    llm_proxy_env: Mapping[str, str] | None = None,
) -> tuple[tuple[str, ...], dict[str, str], str | None, tuple[int, ...]]:
    prefix_list = list(spec.command)
    stdin_text: str | None = None
    merged_extra_env: dict[str, str] = dict(extra_env or {})
    prompt_arg_indices: tuple[int, ...] = ()

    if spec.prompt_mode == "stdin":
        stdin_text = prompt_text
    elif spec.prompt_mode == "arg":
        if spec.prompt_flag:
            prefix_list.append(spec.prompt_flag)
        # Strictly validate command + prompt_flag before appending the prompt payload.
        runners.validate_runner_argv(prefix_list)
        prompt_idx = len(prefix_list)
        prefix_list.append(prompt_text)
        prompt_arg_indices = (prompt_idx,)
    elif spec.prompt_mode == "env":
        merged_extra_env["CNS_AUTOPILOT_PROMPT"] = prompt_text

    clean_argv = runners.validate_runner_argv(prefix_list, prompt_arg_indices=prompt_arg_indices)
    env = runners.build_runner_env(
        allow_env=spec.allow_env,
        extra_env=merged_extra_env,
        base_env=base_env,
        repo_root=repo_root,
        worktree_path=worktree_path,
        run_token=run_token,
        llm_proxy_env=llm_proxy_env,
    )
    return clean_argv, env, stdin_text, prompt_arg_indices


def archive_and_rewind_failed_run(
    primary_root: Path,
    worktree_path: Path,
    epic_id: str,
    card_id: str,
    claim_epoch: int,
    *,
    reason: str,
    failure_category: str = "verify_fail",
) -> dict[str, Any]:
    """Archive dirty work before resetting isolated worktree on runner failure/timeout/halt."""
    has_git = cns_worktree.resolve_git_common_dir(primary_root) is not None
    if has_git and worktree_path.is_dir():
        res = cns_rewind.rewind_worktree(
            primary_root,
            worktree_path,
            epic_id,
            card_id,
            claim_epoch,
            card_claimed=True,
            reason=reason,
            failure_category=failure_category,
            allow_primary_reset=False,
            keep_worktree=False,
        )
        if not res.get("archived") and worktree_path != primary_root:
            arch = cns_rewind.archive_failed_attempt(
                primary_root,
                worktree_path,
                epic_id,
                card_id,
                claim_epoch,
                reason=reason,
                failure_category=failure_category,
            )
            res = {**res, "archived": bool(arch.get("ok")), "archive": arch}
        return res

    # Non-git fallback: write an atomic 0o600 attempt receipt so zero failure context is lost.
    attempts_dir = cns_config.resolve_repo_state_dir(primary_root, ".cns-local", ".eos-local") / "attempts" / epic_id / card_id
    attempts_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = attempts_dir / f"epoch_{claim_epoch}.json"
    payload = {
        "version": 1,
        "epic_id": epic_id,
        "card_id": card_id,
        "claim_epoch": claim_epoch,
        "failure_category": failure_category,
        "reason": cns_autopilot_kernel.scrub_secrets(reason)[:280],
        "worktree": str(worktree_path),
        "archived_only": True,
    }
    cns_autopilot_kernel._atomic_write_json_0600(receipt_path, payload)
    return {
        "ok": True,
        "decision": "archive_only_non_git",
        "archived": True,
        "reset": False,
        "archive": {"ok": True, "json_path": str(receipt_path)},
        "reset_result": None,
    }


def _compute_count_diffstat(wt_path: Path, has_git: bool) -> dict[str, int]:
    if not has_git or not wt_path.is_dir():
        return {"files_changed": 0, "insertions": 0, "deletions": 0}
    raw = cns_rewind.compute_secret_safe_diffstat(wt_path, base_ref="HEAD")
    return {
        "files_changed": int(raw.get("files_changed") or 0),
        "insertions": int(raw.get("insertions") or 0),
        "deletions": int(raw.get("deletions") or 0),
    }


def _collect_worktree_diff_details(wt_path: Path, has_git: bool) -> dict[str, Any]:
    """Collect count diffstat, changed repo-relative paths, and raw diff text inside ``wt_path``."""
    diffstat = _compute_count_diffstat(wt_path, has_git)
    if not has_git or not wt_path.is_dir():
        return {"diffstat": diffstat, "changed_paths": [], "diff_text": ""}

    changed: list[str] = []
    seen: set[str] = set()
    for args in (
        ["-c", "core.quotepath=false", "diff", "--name-only", "-z", "HEAD"],
        ["-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard", "-z"],
    ):
        try:
            proc = subprocess.run(
                ["git", "-C", str(wt_path), *args],
                capture_output=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if proc.returncode != 0 or not proc.stdout:
            continue
        for raw_tok in proc.stdout.split(b"\x00"):
            if not raw_tok:
                continue
            rel = raw_tok.decode("utf-8", errors="replace").strip()
            while rel.startswith("./"):
                rel = rel[2:]
            if not rel or rel.startswith((".cns-local/", ".cns-board/", ".cns-site/", ".cns-chat/", ".eos-local/", ".eos-board/", ".eos-site/", ".eos-chat/")):
                continue
            if rel not in seen:
                seen.add(rel)
                changed.append(rel)

    diff_text = ""
    try:
        dproc = subprocess.run(
            ["git", "-C", str(wt_path), "-c", "core.quotepath=false", "diff", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if dproc.returncode == 0 and dproc.stdout:
            diff_text = dproc.stdout[:262_144]
    except (OSError, subprocess.SubprocessError):
        diff_text = ""

    return {
        "diffstat": diffstat,
        "changed_paths": changed,
        "diff_text": diff_text,
    }


def _current_git_head(wt_path: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(wt_path), "rev-parse", "--verify", "--quiet", "HEAD^{commit}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _check_existing_fresh_verify_receipt(
    primary_root: Path,
    worktree_path: Path,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    claim_epoch: int,
) -> dict[str, Any]:
    """Check whether ``card`` already carries a valid PASS verify receipt matching worktree HEAD."""
    wt_head = _current_git_head(worktree_path)
    if not wt_head:
        return {"fresh": False, "reason": "unable_to_resolve_git_head", "receipt_path": None}

    ev_refs = list(card.lst("evidence"))
    ev_hashes = dict(card.evidence_hashes)
    owns_paths = card.lst("owns_paths")
    cur_owned_sha = (
        cns_proof.compute_owned_files_sha256(worktree_path, owns_paths) or "sha256:empty"
        if owns_paths
        else None
    )

    for raw_ev in reversed(ev_refs):
        norm_ref = epic_mod.parse_evidence_ref(raw_ev) or raw_ev
        resolved_ev = epic_mod.resolve_evidence_path(ep, norm_ref, repo_root=primary_root)
        if resolved_ev is None:
            continue
        rec = cns_proof.parse_verify_receipt(
            resolved_ev,
            norm_ref,
            ev_hashes.get(norm_ref),
            expected_card_id=card.id,
            expected_epic_name=ep.name,
            repo_root=primary_root,
        )
        if not rec or not rec.get("valid"):
            continue
        if str(rec.get("git_head") or "").strip() != wt_head:
            continue
        rec_epoch = rec.get("claim_epoch")
        if rec_epoch is not None and int(rec_epoch) != int(claim_epoch):
            continue
        if cur_owned_sha and rec.get("owned_files_sha256"):
            if str(rec["owned_files_sha256"]).strip() != cur_owned_sha:
                continue
        return {"fresh": True, "reason": "existing_fresh_verify_receipt", "receipt_path": norm_ref, "receipt": rec}

    return {"fresh": False, "reason": "missing_or_stale_verify_receipt", "receipt_path": None}


def _run_local_verify_in_worktree(
    primary_root: Path,
    worktree_path: Path,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    verify_cmd: Sequence[str],
    *,
    agent_name: str,
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    """Execute ``verify_cmd`` inside ``worktree_path`` via ``epic.run_card_verification``."""
    clean_cmd = list(runners.validate_runner_argv(list(verify_cmd)))
    ep_wt = epic_mod.Epic(root=ep.root)
    ep_wt.__dict__["repo_root"] = worktree_path
    res = epic_mod.run_card_verification(
        ep_wt,
        card.id,
        clean_cmd,
        timeout=max(1, int(timeout_seconds)),
        agent=agent_name,
        holdout=True,
    )
    failure_text = ""
    if not res.get("ok"):
        rel_rec = str(res.get("receipt_path") or "").strip()
        if rel_rec:
            rec_file = epic_mod.resolve_evidence_path(ep, rel_rec, repo_root=primary_root)
            if rec_file is not None and rec_file.is_file():
                try:
                    failure_text = rec_file.read_text(encoding="utf-8", errors="replace")[-16384:]
                except OSError:
                    failure_text = ""
        if not failure_text:
            failure_text = str(res.get("parsed_test_summary") or f"verify exit_code={res.get('exit_code')}")
    return {**res, "failure_text": failure_text}


def reconcile_autopilot_crash_journal(repo_root: Path | str) -> dict[str, Any]:
    """Recover orphaned active journal entries, rewind dirty worktrees, and release cards cleanly."""
    root = _resolve_repo_root(repo_root)
    kernel_res = cns_autopilot_kernel.reconcile_autopilot_crash_journal(root)
    recovered_items = list(kernel_res.get("recovered") or [])
    if not recovered_items:
        return kernel_res

    ledger = cns_autopilot_kernel.ResultsLedger(root)
    has_git = cns_worktree.resolve_git_common_dir(root) is not None
    actions: list[dict[str, Any]] = []

    for rec in recovered_items:
        epic_id = str(rec.get("epic_id") or "").strip()
        card_id = str(rec.get("card_id") or "").strip()
        card_uid = str(rec.get("card_uid") or f"{epic_id}/{card_id}").strip()
        claim_epoch = int(rec.get("claim_epoch") or 1)
        wt_raw = str(rec.get("worktree") or "").strip()
        wt_path = Path(wt_raw) if wt_raw else root
        agent_name = str(rec.get("agent") or "").strip()
        sess_id = str(rec.get("session_id") or "").strip() or None

        rewind_res: dict[str, Any] | None = None
        if epic_id and card_id:
            try:
                rewind_res = archive_and_rewind_failed_run(
                    root,
                    wt_path if (wt_raw and wt_path.exists()) else root,
                    epic_id,
                    card_id,
                    claim_epoch,
                    reason="crash_orphan_reconciled",
                    failure_category="stalled_dirty",
                )
            except Exception:  # noqa: BLE001
                rewind_res = None

        ep_obj: epic_mod.Epic | None = None
        ep_root_raw = str(rec.get("epic_root") or "").strip()
        if ep_root_raw and ((Path(ep_root_raw) / "_cns").is_dir() or (Path(ep_root_raw) / "_eos").is_dir()):
            try:
                ep_obj = epic_mod.load_epic(ep_root_raw)
            except Exception:  # noqa: BLE001
                ep_obj = None
        if ep_obj is None and epic_id:
            matched_ep = epic_mod.find_epic_folder(root, epic_id)
            if matched_ep is not None:
                try:
                    ep_obj = epic_mod.load_epic(matched_ep)
                except Exception:  # noqa: BLE001
                    ep_obj = None

        released = False
        if ep_obj is not None and card_id:
            try:
                epic_mod.release_card(
                    ep_obj,
                    card_id,
                    status="todo",
                    agent=agent_name or None,
                    session_id=sess_id,
                    clear_worktree=True,
                    force=True,
                    expected_claim_epoch=claim_epoch,
                    note="Recovered orphaned autopilot crash journal entry; rewound",
                )
                released = True
            except Exception:  # noqa: BLE001
                released = False

        if agent_name:
            try:
                cns_board.record_presence(
                    root,
                    agent=agent_name,
                    status="released",
                    role="worker",
                    session_id=sess_id,
                    epic=epic_id,
                    card=card_id,
                    managed_by_autopilot=True,
                )
            except Exception:  # noqa: BLE001
                pass

        try:
            ledger.record_outcome(
                "loss",
                card_uid=card_uid,
                card_id=card_id,
                epic_id=epic_id,
                summary="Crash reconciler recovered orphaned autopilot run",
                reason="crash_orphan_reconciled",
                attempt_epoch=claim_epoch,
            )
        except Exception:  # noqa: BLE001
            pass

        actions.append(
            {
                "run_id": rec.get("run_id"),
                "card_uid": card_uid,
                "released": released,
                "rewind": rewind_res,
                "has_git": has_git,
            }
        )

    return {
        "ok": True,
        "recovered_count": len(recovered_items),
        "recovered": recovered_items,
        "actions": actions,
    }


def _check_diff_in_scope(
    changed_paths: Sequence[str],
    owns_paths: Sequence[str],
    *,
    repo_config: dict[str, Any],
    can_edit_code: bool = True,
    allowed_write_paths: Sequence[str] | None = None,
    repo_root: Path | str | None = None,
) -> tuple[bool, str]:
    for p in changed_paths:
        if cns_autopilot_kernel.path_touches_protected_or_holdout(p, repo_config=repo_config):
            return False, f"protected_or_holdout_path_modified:{p}"
    if not can_edit_code:
        if allowed_write_paths is None:
            for p in changed_paths:
                if not cns_security.is_doc_or_spec_path(p, repo_root=repo_root):
                    return False, f"readonly_persona_edited_code:{p}"
        else:
            norm_allowed = cns_board.normalize_owned_paths(list(allowed_write_paths))
            if not norm_allowed:
                for p in changed_paths:
                    return False, f"readonly_persona_edited_code:{p}"
            holdouts = cns_security.get_holdout_paths(repo_config)
            for p in changed_paths:
                if not cns_security.is_safe_non_code_path(
                    p,
                    allowed_write_paths=norm_allowed,
                    repo_root=repo_root,
                    holdout_paths=holdouts,
                ):
                    norm_p = p.replace("\\", "/").strip()
                    while norm_p.startswith("./"):
                        norm_p = norm_p[2:]
                    parts = [seg.lower() for seg in norm_p.split("/") if seg]
                    if "_cns" not in parts and "_eos" not in parts and cns_security.is_safe_non_code_path(
                        p,
                        allowed_write_paths=[p],
                        repo_root=repo_root,
                        holdout_paths=holdouts,
                    ):
                        return False, f"readonly_persona_out_of_write_scope:{p}"
                    return False, f"readonly_persona_edited_code:{p}"
    norm_owns = cns_board.normalize_owned_paths(list(owns_paths or []))
    if norm_owns:
        for p in changed_paths:
            if not cns_board.find_path_overlaps([p], norm_owns):
                return False, f"out_of_scope_diff:{p}"
    return True, ""


def _count_epic_cognitive_cards(ep: epic_mod.Epic) -> dict[str, int]:
    """Count distinct panel, breakthrough, and design-loop runs currently in ``ep``."""
    try:
        cards, _errs = epic_mod.load_cards(ep)
    except Exception:  # noqa: BLE001
        return {"panels": 0, "breakthroughs": 0, "designs": 0}
    return cns_config.count_cognitive_methodology_runs((cid, c.meta) for cid, c in cards.items())


def _build_active_epic_context(primary_root: Path, ep: epic_mod.Epic) -> dict[str, Any]:
    """Build ``active_epic`` context with real repo-relative ``path`` and live per-epic counts."""
    try:
        rel_ep_path = ep.root.resolve().relative_to(primary_root.resolve()).as_posix()
    except ValueError:
        rel_ep_path = str(ep.root)
    counts = _count_epic_cognitive_cards(ep)
    return {
        "id": ep.name,
        "title": ep.name,
        "path": rel_ep_path,
        "epic_dir": str(ep.root),
        "existing_panels_in_epic": counts["panels"],
        "existing_breakthroughs_in_epic": counts["breakthroughs"],
        "existing_designs_in_epic": counts["designs"],
    }


def _build_active_card_context(
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    *,
    is_private: bool,
    status_override: str,
    eff_persona: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build ``active_card`` context dictionary for ``StartupContextMiddleware``."""
    card_uid = f"{ep.name}/{card.id}"
    ctx: dict[str, Any] = {
        "id": card.id,
        "uid": card_uid,
        "epic_id": ep.name,
        "title": card.title,
        "status": status_override,
        "stage": card.stage,
        "lane": card.opt("lane") or "",
        "kind": card.opt("kind") or "",
        "ac_format": card.opt("ac_format") or "",
        "methodology": card.opt("methodology") or "",
        "spawned_cognitive_methodology": card.meta.get("spawned_cognitive_methodology") or "",
        "tags": card.lst("tags"),
        "scope": (card.body or "")[:300],
        "owns_paths": card.lst("owns_paths"),
        "depends_on": card.deps,
        "related": card.lst("related"),
        "is_private": is_private,
    }
    if eff_persona is not None:
        ctx["persona"] = str(eff_persona.get("slug") or "")
        ctx["persona_role"] = str(eff_persona.get("role") or "")
        ctx["persona_can_edit_code"] = bool(eff_persona.get("can_edit_code", True))
        if eff_persona.get("guidance"):
            ctx["persona_guidance"] = str(eff_persona["guidance"])
    return ctx


def _maybe_auto_spawn_cognitive_workflow(
    *,
    primary_root: Path,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    cog_trigger: Mapping[str, Any],
    budget_state: Mapping[str, Any],
    repo_config: dict[str, Any],
    master_policy: dict[str, Any],
    ledger: cns_autopilot_kernel.ResultsLedger,
    runner_name: str,
    profile_name: str,
    claim_epoch: int,
    is_private: bool,
    exclude_private: bool,
    dry_run: bool = False,
) -> dict[str, Any] | None:
    """Atomically apply a recommended cognitive methodology blueprint when all guards pass."""
    if dry_run:
        return None
    if not cog_trigger.get("should_auto_spawn"):
        return None
    bp_slug = str(cog_trigger.get("recommended_blueprint") or "").strip().lower()
    if not bp_slug:
        return None
    if exclude_private and is_private:
        return {"spawned": False, "blueprint": bp_slug, "reason": "private_card_excluded"}
    if str(budget_state.get("spend_band") or "").strip().lower() != "green":
        return {"spawned": False, "blueprint": bp_slug, "reason": "budget_not_green"}
    if bool(budget_state.get("kill_switch_active")) or bool(budget_state.get("hard_cap_breached")):
        return {"spawned": False, "blueprint": bp_slug, "reason": "budget_halted"}
    if is_kill_switch_active(primary_root) or is_board_paused(primary_root) or cns_mandates.is_autopilot_frozen(primary_root):
        return {"spawned": False, "blueprint": bp_slug, "reason": "control_plane_halted"}

    card_meth = str(card.opt("methodology") or "").strip().lower()
    card_meth_slug = card_meth.split(":", 1)[-1].strip() if ":" in card_meth else card_meth
    if card_meth_slug in cns_config.COGNITIVE_WORKFLOW_SLUGS or bool(card.meta.get("spawned_cognitive_methodology")):
        return {"spawned": False, "blueprint": bp_slug, "reason": "already_in_cognitive_workflow"}
    counts = _count_epic_cognitive_cards(ep)
    live_trig = cns_config.evaluate_cognitive_methodology_trigger(
        primary_root,
        card_meta=card.meta,
        budget_zone=str(budget_state.get("spend_band") or "red").strip().lower(),
        existing_panels_in_epic=counts["panels"],
        existing_breakthroughs_in_epic=counts["breakthroughs"],
        existing_designs_in_epic=counts["designs"],
        config=repo_config,
        master_policy=master_policy,
    )
    if not live_trig.get("should_auto_spawn") or str(live_trig.get("recommended_blueprint") or "").strip().lower() != bp_slug:
        return {
            "spawned": False,
            "blueprint": bp_slug,
            "reason": str(live_trig.get("blocked_reason") or "live_recheck_blocked"),
        }

    if bp_slug == "dialectical-panel":
        bp_vars = {"topic": card.title}
    elif bp_slug == "breakthrough-discovery":
        bp_vars = {"problem": card.title}
    elif bp_slug == "rigorous-design-loop":
        bp_vars = {"feature": card.title, "surface": card.title}
    else:
        bp_vars = {"topic": card.title}

    try:
        apply_res = cns_blueprints.apply_workflow(
            ep,
            bp_slug,
            epic_mod=epic_mod,
            variables=bp_vars,
            dry_run=False,
        )
    except Exception as exc:  # noqa: BLE001
        return {"spawned": False, "blueprint": bp_slug, "reason": f"apply_workflow_failed:{exc}"}

    created_ids = [str(cid) for cid in (apply_res.get("created_ids") or []) if str(cid).strip()]
    card_uid = f"{ep.name}/{card.id}"
    try:
        ledger.record_outcome(
            "win",
            card_uid=card_uid,
            card_id=card.id,
            epic_id=ep.name,
            summary=f"Auto-spawned {bp_slug}: {', '.join(created_ids) or 'none'}",
            reason="cognitive_auto_spawn",
            diffstat={"files_changed": 0, "insertions": 0, "deletions": 0},
            runner=runner_name,
            profile=profile_name,
            duration_seconds=0.0,
            cost_usd=0.0,
            attempt_epoch=claim_epoch,
            is_private=is_private,
            tags=["auto_spawn", f"blueprint:{bp_slug}"],
        )
    except Exception:  # noqa: BLE001
        pass
    return {
        "spawned": True,
        "blueprint": bp_slug,
        "created_ids": created_ids,
        "epic": ep.name,
    }


def _resolve_card_persona_and_route(
    primary_root: Path,
    card: epic_mod.Card,
    *,
    repo_config: Mapping[str, Any],
    is_quarantined: bool = False,
) -> tuple[bool, str, dict[str, Any] | None, dict[str, Any]]:
    """Resolve card ``persona`` against trusted repo config and bind its model router surface."""
    raw_persona = str(card.opt("persona") or "").strip()
    p_ok, persona_spec, p_err = cns_autopilot_kernel.resolve_persona_spec(raw_persona, repo_config)
    if not p_ok:
        return False, p_err or "deny_unknown_persona", None, {}
    surface = "headless_worker"
    if (
        persona_spec is not None
        and str(persona_spec.get("role") or "").strip().lower() in cns_autopilot_kernel.VERIFIER_PERSONA_ROLES
    ):
        surface = "cross_model_verifier"
    route = cns_autopilot_kernel.resolve_headless_worker_model_route(
        primary_root,
        card_meta=card.meta,
        is_quarantined=is_quarantined,
        surface=surface,
        persona=persona_spec,
    )
    if not route.get("ok", True):
        return False, str(route.get("gate_decision") or "deny_untrusted_card_override"), persona_spec, route
    return True, "", persona_spec, route


def _invoke_cross_model_verifier(
    verifier_fn: Callable[[dict[str, Any]], Any] | None,
    *,
    primary_root: Path,
    worktree_path: Path,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    diffstat: dict[str, int],
    verify_receipt: dict[str, Any] | None,
    round_num: int,
    writer_model_family: str = "",
) -> dict[str, Any]:
    if verifier_fn is None:
        return {
            "passed": False,
            "reason": "missing_cross_model_verifier",
            "auditor_model_family": "",
            "auditor_name": "",
            "feedback": "No cross-model verifier configured.",
        }
    raw_res = verifier_fn(
        {
            "repo_root": str(primary_root),
            "worktree_path": str(worktree_path),
            "epic_id": ep.name,
            "card_id": card.id,
            "diffstat": dict(diffstat),
            "verify_receipt": verify_receipt,
            "round": round_num,
            "writer_model_family": writer_model_family,
        }
    )
    if isinstance(raw_res, bool):
        return {
            "passed": raw_res,
            "reason": "cross_model_pass" if raw_res else "cross_model_verifier_failed",
            "auditor_model_family": "cross_model_verifier",
            "auditor_name": "cross-model-verifier",
            "feedback": "" if raw_res else "Cross-model verifier rejected changes.",
        }
    if not isinstance(raw_res, Mapping):
        return {
            "passed": False,
            "reason": "invalid_cross_model_verifier_response",
            "auditor_model_family": "",
            "auditor_name": "",
            "feedback": "Invalid verifier response type.",
        }
    verdict = str(raw_res.get("verdict") or raw_res.get("status") or "").strip().lower()
    auditor_fam = str(raw_res.get("auditor_model_family") or raw_res.get("model_family") or "").strip()
    auditor_name = str(raw_res.get("auditor") or raw_res.get("skeptic_by") or "cross-model-verifier").strip()
    feedback = str(raw_res.get("feedback") or raw_res.get("reason") or "").strip()

    explicit_fail = verdict in ("fail", "failed", "reject", "rejected", "deny", "hold") or (
        raw_res.get("passed") is False
    )
    explicit_pass = (not explicit_fail) and (
        verdict in ("pass", "passed", "approve", "approved")
        or bool(raw_res.get("ok", False))
        or bool(raw_res.get("passed", False))
    )
    if explicit_pass and writer_model_family and auditor_fam:
        if writer_model_family.strip().lower() == auditor_fam.strip().lower():
            return {
                "passed": False,
                "reason": "same_model_self_audit_denied",
                "auditor_model_family": auditor_fam,
                "auditor_name": auditor_name,
                "feedback": "Auditor model family must differ from writer model family.",
            }
    return {
        "passed": explicit_pass,
        "reason": "cross_model_pass" if explicit_pass else (feedback or "cross_model_verifier_failed"),
        "auditor_model_family": auditor_fam,
        "auditor_name": auditor_name,
        "feedback": feedback,
    }


def _fallback_build_autopilot_pr_payload(
    card: Any,
    branch: str,
    *,
    base_branch: str = "main",
    proof_summary: Any = "",
    diff_stats: Any = None,
    gate_kwargs: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    clean_branch = str(branch or "").strip()
    branch_ok = clean_branch.startswith(cns_remote_transport.AUTOPILOT_BRANCH_PREFIX)
    if gate_kwargs is not None:
        gk = dict(gate_kwargs)
        draft_ok = bool(gk.get("draft_only_no_automerge", True))
        if gk.get("draft") is False or gk.get("auto_merge") is True:
            draft_ok = False
        gate_dec = cns_v19_gates.evaluate_auto_pr_gate(
            opt_in_enabled=bool(gk.get("opt_in_enabled", False)),
            push_policy_allows=bool(gk.get("push_policy_allows", False)),
            autopilot_branch_prefix=branch_ok,
            verify_head_fresh=bool(gk.get("verify_head_fresh", False)),
            cross_model_verifier_pass=bool(gk.get("cross_model_verifier_pass", False)),
            rate_fuse_ok=bool(gk.get("rate_fuse_ok", True)),
            secrets_clean=bool(gk.get("secrets_clean", True)),
            draft_only_no_automerge=draft_ok,
        )
        if gate_dec != "allow_draft_pr":
            raise AutopilotDispatchError(f"Auto-PR payload refused ({gate_dec})")
    elif not branch_ok:
        raise AutopilotDispatchError(f"Invalid Auto-PR branch prefix: {clean_branch!r}")

    cid = str(card.get("id") if isinstance(card, Mapping) else getattr(card, "id", "") or "").strip() or "CARD"
    title_raw = str(card.get("title") if isinstance(card, Mapping) else getattr(card, "title", "") or "").strip() or cid
    pr_title = f"[EOS Autopilot Draft] {cid}: {cns_remote_transport.scrub_tokens(title_raw)}"[:240]
    summary_str = ""
    if isinstance(proof_summary, Mapping):
        summary_str = str(proof_summary.get("markdown") or proof_summary.get("summary") or "").strip()
    else:
        summary_str = str(proof_summary or "").strip()
    body = (
        f"<!-- eos-pr-summary -->\n### EOS Autopilot Draft PR (`{cid}`)\n\n"
        f"- **Branch:** `{clean_branch}` -> `{base_branch}`\n"
        f"- **Merge Policy:** Draft only (`draft: true`, `auto_merge: false`).\n\n"
        f"{cns_remote_transport.scrub_tokens(summary_str)}\n"
    )
    return {
        "title": pr_title,
        "body": body,
        "head": clean_branch,
        "base": base_branch,
        "draft": True,
        "auto_merge": False,
        "card_id": cid,
        "diff_stats": dict(diff_stats) if isinstance(diff_stats, Mapping) else diff_stats,
        "gate_decision": "allow_draft_pr",
    }


def _resolve_pr_payload_builder(
    pr_payload_builder: Callable[..., dict[str, Any]] | None,
) -> Callable[..., dict[str, Any]]:
    if callable(pr_payload_builder):
        return pr_payload_builder
    for mod_key in ("modules.github_bridge.bridge", "bridge"):
        mod_obj = sys.modules.get(mod_key)
        fn = getattr(mod_obj, "build_autopilot_pr_payload", None) if mod_obj is not None else None
        if callable(fn):
            return fn
    return _fallback_build_autopilot_pr_payload


def _sync_board_boundary(
    primary_root: Path,
    *,
    repo_config: Mapping[str, Any] | None,
    master_policy: Mapping[str, Any] | None,
    pull_only: bool = True,
) -> dict[str, Any] | None:
    """Sync ``.cns-board/`` across multi-user git refs strictly OUTSIDE all locks."""
    cfg = dict(repo_config) if isinstance(repo_config, Mapping) else {}
    if not cns_config.is_multi_user_mode(cfg):
        return None
    mp_dict = dict(master_policy) if isinstance(master_policy, Mapping) else None
    mu_cfg = cns_config.load_autopilot_multi_user_config(cfg, master_policy=mp_dict)
    if not mu_cfg.get("board_sync_on_wave", True):
        return None
    sync_remote = str(mu_cfg.get("board_sync_remote") or "origin")
    eff_pull_only = bool(pull_only)
    if not eff_pull_only:
        try:
            ident = cns_config.resolve_local_identity(primary_root, cfg)
            role = str(ident.get("role") or "unknown").strip().lower()
            if cns_config.ROLE_AUTHORITY_RANK.get(role, -1) < cns_config.ROLE_AUTHORITY_RANK.get("contributor", 1):
                eff_pull_only = True
        except Exception:  # noqa: BLE001
            eff_pull_only = True
    sync_fn = getattr(cns_board, "sync_board", None) or cns_board.sync_git_ref
    try:
        res = sync_fn(primary_root, remote=sync_remote, pull_only=eff_pull_only)
        return {"ok": True, "pull_only": eff_pull_only, "remote": sync_remote, "sync": res}
    except (RuntimeError, cns_board.BoardPolicyError, OSError, subprocess.SubprocessError) as exc:
        return {
            "ok": False,
            "pull_only": eff_pull_only,
            "remote": sync_remote,
            "error": cns_autopilot_kernel.scrub_secrets(str(exc))[:240],
        }


def open_guarded_autopilot_pr(
    repo_root: Path | str,
    *,
    card: Any,
    epic_id: str = "",
    owner_repo: str,
    branch: str,
    base_branch: str = "main",
    verify_head_fresh: bool = False,
    cross_model_verifier_pass: bool = False,
    proof_summary: Any = "",
    diff_stats: Mapping[str, Any] | None = None,
    decision_ids: Sequence[str] = (),
    auto_pr_enabled: bool | None = None,
    draft: bool = True,
    auto_merge: bool = False,
    base_ref: str = "HEAD~1",
    token_env: str = "GITHUB_TOKEN",
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    pr_payload_builder: Callable[..., dict[str, Any]] | None = None,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
    dry_run: bool = False,
    limits: Mapping[str, Any] | None = None,
    now_ts: float | None = None,
    raise_on_deny: bool = False,
    lease_holder: str | None = None,
    fencing_token: int | None = None,
    lease_remote: str | None = None,
    require_remote_lease: bool | None = None,
) -> dict[str, Any]:
    """Open an always-Draft Auto-PR strictly via ``evaluate_auto_pr_gate``, ``bridge.build_autopilot_pr_payload``, and ``cns_remote_transport``."""
    root = _resolve_repo_root(repo_root)
    eff_rc = repo_config if isinstance(repo_config, dict) else cns_config.load_repo_config(repo_root=root)
    eff_mp = cns_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)
    ap_limits = _load_ap_v2_limits(root, master_policy=eff_mp, repo_config=eff_rc)
    ap_v2 = ap_limits["autopilot_v2"]

    opt_in = bool(ap_v2.get("auto_pr_enabled", False)) if auto_pr_enabled is None else (
        bool(auto_pr_enabled) and bool(ap_v2.get("auto_pr_enabled", True))
    )
    try:
        cooloff = cns_mandates.get_cooloff_state(root)
        if cooloff.get("cooloff_active"):
            opt_in = False
    except Exception:  # noqa: BLE001
        opt_in = False

    if is_kill_switch_active(root) or cns_mandates.is_autopilot_frozen(root):
        opt_in = False

    gov_dials = (ap_limits.get("governance") or {}).get("dials") or {}
    if str(gov_dials.get("auto_pr") or "").strip().lower() == "off" and ap_limits.get("governance_configured"):
        opt_in = False

    raw_push_policy = str(
        eff_mp.get("push_policy")
        or (eff_rc.get("push_policy") if isinstance(eff_rc, dict) else None)
        or "no_push"
    ).strip().lower()
    push_policy_allows = bool(raw_push_policy) and raw_push_policy not in (
        "no_push",
        "deny",
        "disabled",
        "false",
        "0",
    )

    clean_branch = str(branch or "").strip()
    branch_ok = bool(
        clean_branch.startswith(cns_remote_transport.AUTOPILOT_BRANCH_PREFIX)
        and cns_remote_transport._SAFE_AUTOPILOT_BRANCH_RE.fullmatch(clean_branch)
        and ".." not in clean_branch
        and not clean_branch.endswith("/")
    )

    secrets_clean = True
    try:
        findings = cns_remote_transport._inspect_branch_diff_for_secrets(
            root,
            branch=clean_branch,
            base_ref=base_ref,
        )
        if findings:
            secrets_clean = False
    except Exception:  # noqa: BLE001
        secrets_clean = False

    rate_fuse_ok = True
    try:
        fuse_peek = cns_remote_transport.check_and_record_outbound_fuse(
            root,
            kind="pr",
            target_ref=f"{owner_repo}:{clean_branch}->{base_branch}",
            body=f"{clean_branch}->{base_branch}",
            now_ts=now_ts,
            limits=limits,
            dry_run=True,
            raise_on_deny=False,
        )
        rate_fuse_ok = bool(fuse_peek.get("allowed", False))
    except Exception:  # noqa: BLE001
        rate_fuse_ok = False

    draft_only_no_automerge = bool(draft is True and auto_merge is False)
    gate_decision = cns_v19_gates.evaluate_auto_pr_gate(
        opt_in_enabled=opt_in,
        push_policy_allows=push_policy_allows,
        autopilot_branch_prefix=branch_ok,
        verify_head_fresh=bool(verify_head_fresh),
        cross_model_verifier_pass=bool(cross_model_verifier_pass),
        rate_fuse_ok=rate_fuse_ok,
        secrets_clean=secrets_clean,
        draft_only_no_automerge=draft_only_no_automerge,
    )
    if gate_decision != "allow_draft_pr":
        if raise_on_deny:
            raise AutopilotDispatchError(f"Auto-PR refused ({gate_decision})")
        return {
            "ok": False,
            "gate_decision": gate_decision,
            "reason": gate_decision,
            "branch": clean_branch,
            "base_branch": base_branch,
        }

    builder = _resolve_pr_payload_builder(pr_payload_builder)
    pr_payload = builder(
        card,
        clean_branch,
        base_branch=base_branch,
        proof_summary=proof_summary,
        diff_stats=diff_stats,
        gate_kwargs={
            "opt_in_enabled": opt_in,
            "push_policy_allows": push_policy_allows,
            "verify_head_fresh": bool(verify_head_fresh),
            "cross_model_verifier_pass": bool(cross_model_verifier_pass),
            "rate_fuse_ok": rate_fuse_ok,
            "secrets_clean": secrets_clean,
            "draft_only_no_automerge": draft_only_no_automerge,
            "draft": True,
            "auto_merge": False,
        },
    )

    cid = str(pr_payload.get("card_id") or (getattr(card, "id", "") if not isinstance(card, Mapping) else card.get("id")) or "").strip()
    card_uid = f"{epic_id}/{cid}" if epic_id else cid

    if not dry_run:
        eff_lease_cfg = cns_remote_leases.load_remote_lease_config(root, cfg=eff_rc, master_policy=eff_mp)
        eff_req_lease = (
            bool(require_remote_lease)
            if require_remote_lease is not None
            else bool(eff_lease_cfg.get("require_remote_lease", False))
        )
        eff_lease_remote = lease_remote or str(eff_lease_cfg.get("remote") or "origin")
        if lease_holder and fencing_token is not None:
            cns_remote_leases.verify_fencing_token(
                root,
                epic_id,
                cid,
                holder=lease_holder,
                fencing_token=int(fencing_token),
                remote=eff_lease_remote,
                remote_enabled=True,
                raise_on_fail=True,
            )
        elif eff_req_lease:
            raise cns_remote_leases.RemoteLeaseStateError(
                f"Auto-PR requires an active remote lease & fencing token for {card_uid}",
                code="missing_remote_lease",
            )

    push_res = cns_remote_transport.push_autopilot_branch(
        root,
        branch=clean_branch,
        push_policy=raw_push_policy,
        auto_pr_enabled=opt_in,
        verify_passed=bool(verify_head_fresh),
        verifier_passed=bool(cross_model_verifier_pass),
        base_ref=base_ref,
        dry_run=dry_run,
        token_env=token_env,
        limits=limits,
        now_ts=now_ts,
    )

    pr_res = cns_remote_transport.open_autopilot_pr(
        root,
        owner_repo=owner_repo,
        branch=clean_branch,
        base_branch=base_branch,
        title=str(pr_payload["title"]),
        body=str(pr_payload["body"]),
        card_uid=card_uid,
        decision_ids=decision_ids,
        token_env=token_env,
        transport_fn=transport_fn,
        dry_run=dry_run,
        limits=limits,
        now_ts=now_ts,
    )

    recorded_pr: dict[str, Any] | None = None
    if not dry_run and pr_res.get("ok"):
        recorded_pr = cns_autopilot_kernel.record_autopilot_pr(
            root,
            {
                "card_uid": card_uid,
                "epic_id": epic_id,
                "card_id": cid,
                "owner_repo": owner_repo,
                "pr_number": pr_res.get("pr_number"),
                "url": pr_res.get("url"),
                "branch": clean_branch,
                "base_branch": base_branch,
                "status": "open",
                "decision_ids": list(decision_ids),
            },
        )

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "gate_decision": gate_decision,
        "draft": True,
        "auto_merge": False,
        "pr_number": pr_res.get("pr_number"),
        "url": pr_res.get("url"),
        "push": push_res,
        "pr": pr_res,
        "payload": pr_payload,
        "recorded_pr": recorded_pr,
    }


def tombstone_results_ledger(
    repo_root: Path | str,
    card_ids: Sequence[str],
    decision_id: str,
    *,
    reason: str = "",
    epic_id: str | None = None,
) -> dict[str, Any]:
    """Tombstone ``ResultsLedger`` entries affected by a causal decision rollback."""
    return cns_autopilot_kernel.tombstone_results_ledger(
        repo_root,
        card_ids,
        decision_id,
        reason=reason,
        epic_id=epic_id,
    )


def _is_external_or_systemic_halt_reason(reason: str) -> bool:
    clean = str(reason or "").strip()
    if clean in (
        "kill_switch_active",
        "board_paused",
        "autopilot_frozen",
        "mandate_epoch_changed",
        "mandate_epoch_error",
        "external_halt",
        "rollback_fence_active",
        "hard_cap_breached",
        "consecutive_epic_failures_exceeded",
        "session_max_cost_usd_reached",
        "session_max_cards_reached",
        "session_max_wall_minutes_reached",
        "remote_lease_lost",
    ):
        return True
    return clean.startswith("budget_") or clean.startswith("session_max_") or clean.startswith("remote_lease_lost:")


def _is_tier3_card_failure_reason(reason: str) -> bool:
    clean = str(reason or "").strip()
    if _is_external_or_systemic_halt_reason(clean):
        return True
    return clean.startswith("protected_or_holdout_path_modified:")


def _resolve_effective_stall_settings(
    *,
    runner_spec: runners.RunnerSpec,
    ap_limits: Mapping[str, Any],
    master_policy: Mapping[str, Any] | None = None,
    idle_timeout_override: float | None = None,
    repeat_threshold_override: int | None = None,
    repeat_window_override: float | None = None,
) -> tuple[float, int, float]:
    """Resolve effective ``(idle_timeout_seconds, repeat_output_threshold, repeat_output_window_seconds)``."""
    runner_overrides = ap_limits.get("runner_overrides") if isinstance(ap_limits.get("runner_overrides"), Mapping) else {}
    r_cfg = runner_overrides.get(runner_spec.name) if isinstance(runner_overrides, Mapping) else None

    idle_s = float(ap_limits.get("idle_timeout_seconds", watchdog.DEFAULT_IDLE_TIMEOUT_SECONDS))
    if runner_spec.idle_timeout_seconds is not None:
        idle_s = float(runner_spec.idle_timeout_seconds)
    if isinstance(r_cfg, Mapping) and r_cfg.get("idle_timeout_seconds") is not None:
        idle_s = float(r_cfg["idle_timeout_seconds"])
    if idle_timeout_override is not None and not isinstance(idle_timeout_override, bool):
        idle_s = max(0.0, float(idle_timeout_override))

    rep_thresh = int(ap_limits.get("repeat_output_threshold", watchdog.DEFAULT_REPEAT_OUTPUT_THRESHOLD))
    if runner_spec.repeat_output_threshold is not None:
        rep_thresh = int(runner_spec.repeat_output_threshold)
    if isinstance(r_cfg, Mapping) and r_cfg.get("repeat_output_threshold") is not None:
        rep_thresh = int(r_cfg["repeat_output_threshold"])
    if repeat_threshold_override is not None and not isinstance(repeat_threshold_override, bool):
        rep_thresh = max(0, int(repeat_threshold_override))

    rep_win = float(ap_limits.get("repeat_output_window_seconds", watchdog.DEFAULT_REPEAT_OUTPUT_WINDOW_SECONDS))
    if runner_spec.repeat_output_window_seconds is not None:
        rep_win = float(runner_spec.repeat_output_window_seconds)
    if isinstance(r_cfg, Mapping) and r_cfg.get("repeat_output_window_seconds") is not None:
        rep_win = float(r_cfg["repeat_output_window_seconds"])
    if repeat_window_override is not None and not isinstance(repeat_window_override, bool):
        rep_win = max(1.0, float(repeat_window_override))

    mp = master_policy if isinstance(master_policy, Mapping) else {}
    mp_ap = mp.get("autopilot") if isinstance(mp.get("autopilot"), Mapping) else {}
    mp_v2 = mp.get("autopilot_v2") if isinstance(mp.get("autopilot_v2"), Mapping) else {}
    for src in (mp_ap, mp_v2, mp):
        if "idle_timeout_seconds" in src and src.get("idle_timeout_seconds") is not None and not isinstance(src["idle_timeout_seconds"], bool):
            try:
                mp_idle = float(src["idle_timeout_seconds"])
                if math.isfinite(mp_idle) and mp_idle > 0.0:
                    idle_s = mp_idle if idle_s == 0.0 else min(idle_s, mp_idle)
            except (TypeError, ValueError):
                pass
        if "repeat_output_threshold" in src and src.get("repeat_output_threshold") is not None and not isinstance(src["repeat_output_threshold"], bool):
            try:
                mp_rep = int(src["repeat_output_threshold"])
                if mp_rep > 0:
                    rep_thresh = mp_rep if rep_thresh == 0 else min(rep_thresh, mp_rep)
            except (TypeError, ValueError):
                pass
        if "repeat_output_window_seconds" in src and src.get("repeat_output_window_seconds") is not None and not isinstance(src["repeat_output_window_seconds"], bool):
            try:
                mp_win = float(src["repeat_output_window_seconds"])
                if math.isfinite(mp_win) and mp_win > 0.0:
                    rep_win = min(rep_win, max(1.0, mp_win))
            except (TypeError, ValueError):
                pass
    return idle_s, rep_thresh, rep_win


def _emergency_halt_active_workers_and_rewind(
    primary_root: Path,
    *,
    grace_seconds: float = DEFAULT_WATCHDOG_GRACE_SECONDS,
) -> dict[str, Any]:
    """Terminate any active autopilot-managed worker PGIDs and reconcile/rewind dirty worktrees."""
    self_pid = os.getpid()
    self_pgid = os.getpgrp() if hasattr(os, "getpgrp") else -1
    targets: list[tuple[dict[str, Any], int, int]] = []
    try:
        active_recs = cns_board.list_presence(primary_root, include_inactive=False)
    except Exception:  # noqa: BLE001
        active_recs = []

    for rec in active_recs:
        if not isinstance(rec, Mapping) or not bool(rec.get("managed_by_autopilot", False)):
            continue
        pid_raw = rec.get("pid")
        pgid_raw = rec.get("pgid")
        try:
            pid = int(pid_raw) if pid_raw is not None else -1
        except (TypeError, ValueError):
            pid = -1
        try:
            pgid = int(pgid_raw) if pgid_raw is not None else pid
        except (TypeError, ValueError):
            pgid = pid
        if pid <= 1 or pid == self_pid or (self_pgid > 1 and pgid == self_pgid):
            continue
        targets.append((dict(rec), pid, pgid))

    terminated_pids: list[int] = []
    sigkilled_pids: list[int] = []
    for _rec, pid, pgid in targets:
        try:
            if hasattr(os, "killpg") and pgid > 1 and pgid != self_pgid:
                os.killpg(pgid, signal.SIGTERM)
            else:
                os.kill(pid, signal.SIGTERM)
            terminated_pids.append(pid)
        except OSError:
            pass

    if terminated_pids:
        eff_grace = max(0.05, min(float(grace_seconds), 5.0))
        deadline = time.monotonic() + eff_grace
        while time.monotonic() < deadline:
            still_alive = False
            for _rec, pid, _pgid in targets:
                try:
                    os.kill(pid, 0)
                    still_alive = True
                    break
                except OSError:
                    continue
            if not still_alive:
                break
            time.sleep(0.02)
        for _rec, pid, pgid in targets:
            try:
                os.kill(pid, 0)
            except OSError:
                continue
            try:
                if hasattr(os, "killpg") and pgid > 1 and pgid != self_pgid:
                    os.killpg(pgid, signal.SIGKILL)
                else:
                    os.kill(pid, signal.SIGKILL)
                sigkilled_pids.append(pid)
            except OSError:
                pass

    for rec, _pid, _pgid in targets:
        ag = str(rec.get("agent") or "").strip()
        if not ag:
            continue
        try:
            cns_board.record_presence(
                primary_root,
                agent=ag,
                status="released",
                role=str(rec.get("role") or "worker"),
                tool=str(rec.get("tool") or ""),
                session_id=rec.get("session_id"),
                epic=rec.get("epic"),
                card=rec.get("card"),
                worktree=rec.get("worktree"),
                branch=rec.get("branch"),
                profile=rec.get("profile"),
                runner=rec.get("runner"),
                managed_by_autopilot=True,
            )
        except Exception:  # noqa: BLE001
            pass

    reconcile_res: dict[str, Any] = {}
    try:
        reconcile_res = reconcile_autopilot_crash_journal(primary_root)
    except Exception:  # noqa: BLE001
        reconcile_res = {}

    return {
        "terminated_pids": terminated_pids,
        "sigkilled_pids": sigkilled_pids,
        "reconcile": reconcile_res,
    }


def _check_session_caps_exceeded(
    sess: Mapping[str, Any],
    *,
    max_cost_usd: float | None = None,
    max_cards: int | None = None,
    max_wall_minutes: float | None = None,
) -> tuple[str | None, str]:
    """Return ``(cap_code, summary)`` when a session cap is reached, else ``(None, '')``."""
    if max_cards is not None and int(sess.get("session_cards_dispatched") or 0) >= int(max_cards):
        return (
            "session_max_cards_reached",
            f"Session card cap reached ({int(sess.get('session_cards_dispatched') or 0)}/{int(max_cards)} cards).",
        )
    if max_cost_usd is not None and float(sess.get("session_cost_usd") or 0.0) >= float(max_cost_usd):
        return (
            "session_max_cost_usd_reached",
            f"Session USD cap reached (${float(sess.get('session_cost_usd') or 0.0):.2f} / ${float(max_cost_usd):.2f}).",
        )
    if max_wall_minutes is not None:
        elapsed_min = max(0.0, (time.monotonic() - float(sess.get("session_start_monotonic") or time.monotonic())) / 60.0)
        if elapsed_min >= float(max_wall_minutes):
            return (
                "session_max_wall_minutes_reached",
                f"Session wall-time cap reached ({elapsed_min:.2f}m / {float(max_wall_minutes):.2f}m).",
            )
    return None, ""


def _build_4part_stop_and_ask(
    *,
    stop_code: str,
    epic_id: str | None,
    runner_name: str,
    profile_name: str,
    what_succeeded: Sequence[str],
    blockers: Sequence[Mapping[str, Any]],
    fuse_state: Mapping[str, Any] | None = None,
    session_info: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct deterministic 4-part Stop-and-Ask Handoff fields."""
    clean_code = str(stop_code or "stopped").strip()
    resume_ep = f" --epic {epic_id}" if epic_id else ""
    base_dispatch = f"cns dispatch{resume_ep} --multi-wave --runner {runner_name} --profile {profile_name}"

    if clean_code in ("kill_switch_active", "deny_kill_switch_active", "deny_kill_switch"):
        summary = "Global Autopilot kill-switch is active."
        question = "Clear kill-switch and unpause board before resuming Autopilot?"
        resume_cmd = "cns kill-switch clear --unpause-board"
    elif clean_code in ("board_paused", "deny_board_paused"):
        summary = "Board is paused awaiting human resume."
        question = "Resume board when ready for Autopilot to continue?"
        resume_cmd = "cns board resume"
    elif clean_code in ("autopilot_frozen", "deny_autopilot_frozen"):
        summary = "Autopilot is frozen by governance mandate."
        question = "Unfreeze Autopilot when ready to resume?"
        resume_cmd = "cns autopilot unfreeze"
    elif clean_code in ("consecutive_epic_failures_exceeded", "deny_consecutive_epic_failures_exceeded"):
        consec = int((fuse_state or {}).get("consecutive_failures") or 0)
        max_consec = int((fuse_state or {}).get("max_consecutive_failures") or 3)
        summary = f"Consecutive epic-wide failure fuse tripped ({consec}/{max_consec} consecutive card failures)."
        question = "Inspect failing card logs/environment, fix root cause, and unquarantine cards before resuming?"
        resume_cmd = f"cns autopilot unquarantine --all{resume_ep}"
    elif clean_code in ("session_max_cost_usd_reached", "deny_session_max_cost_usd_reached"):
        sc = float((session_info or {}).get("session_cost_usd") or 0.0)
        mc = (session_info or {}).get("max_cost_usd")
        summary = f"Session cost cap reached (${sc:.2f} / ${float(mc):.2f})." if mc is not None else "Session cost cap reached."
        question = "Review session progress and authorize another dispatch wave if more work remains?"
        resume_cmd = base_dispatch
    elif clean_code in ("session_max_cards_reached", "deny_session_max_cards_reached"):
        done_c = int((session_info or {}).get("session_cards_dispatched") or 0)
        max_c = (session_info or {}).get("max_cards")
        summary = f"Session card cap reached ({done_c}/{max_c} cards dispatched)." if max_c is not None else "Session card cap reached."
        question = "Review dispatched cards and continue remaining waves when ready?"
        resume_cmd = base_dispatch
    elif clean_code in ("session_max_wall_minutes_reached", "deny_session_max_wall_minutes_reached"):
        summary = "Session wall-time cap reached."
        question = "Review progress and continue remaining waves when ready?"
        resume_cmd = base_dispatch
    elif clean_code in ("deny_card_quarantined", "card_quarantined"):
        first_uid = str(blockers[0].get("card_uid") or "") if blockers else ""
        first_cid = first_uid.split("/", 1)[-1] if "/" in first_uid else first_uid
        summary = f"Target card(s) quarantined awaiting human review ({first_uid or clean_code})."
        question = f"Inspect blocker and unquarantine `{first_uid or 'card'}` before resuming?"
        resume_cmd = f"cns autopilot unquarantine {first_cid or '--all'}{resume_ep}"
    else:
        summary = f"Autopilot stopped on {clean_code}."
        if blockers:
            b0 = blockers[0]
            question = f"Resolve {len(blockers)} blocker(s) ({b0.get('card_uid')}: {b0.get('reason')}) before resuming?"
        else:
            question = f"Resolve blocker `{clean_code}` before resuming Autopilot?"
        resume_cmd = base_dispatch

    return {
        "why_stopped": {
            "code": clean_code,
            "summary": cns_autopilot_kernel.scrub_secrets(summary),
        },
        "what_succeeded": [str(u).strip() for u in what_succeeded if str(u or "").strip()],
        "question_for_human": cns_autopilot_kernel.scrub_secrets(question),
        "resume_command": resume_cmd,
    }


def _emit_stop_and_ask_to_owner_inbox(
    primary_root: Path,
    *,
    epics: Sequence[epic_mod.Epic],
    epic_path: Path | str | None,
    entry: Mapping[str, Any],
    blockers: Sequence[Mapping[str, Any]],
    exclude_private: bool,
) -> dict[str, Any] | None:
    """Append structured 4-part Stop-and-Ask Handoff entry to ``_cns/OWNER_INBOX.md`` (outside other locks)."""
    if not epics:
        return None
    if exclude_private and bool(entry.get("is_private")):
        return None
    target_ep = epics[0]
    if len(epics) > 1 and epic_path is None and blockers:
        blk_uid = str(blockers[0].get("card_uid") or "")
        blk_ep = blk_uid.split("/", 1)[0].strip() if "/" in blk_uid else ""
        matched = next((e for e in epics if e.name == blk_ep), None)
        if matched is not None:
            target_ep = matched
    if exclude_private and cns_privacy.is_epic_in_private_stream(primary_root, target_ep.root):
        return None

    ws = entry.get("why_stopped") if isinstance(entry.get("why_stopped"), Mapping) else {}
    ws_code = str(ws.get("code") or "stopped").strip()
    ws_sum = str(ws.get("summary") or ws_code).strip()
    succeeded = [str(x).strip() for x in (entry.get("what_succeeded") or ()) if str(x or "").strip()]
    succeeded_str = ", ".join(succeeded[:10]) if succeeded else "none"
    q_human = str(entry.get("question_for_human") or f"Resolve {ws_code} before resuming.").strip()
    resume_cmd = str(entry.get("resume_command") or "cns dispatch --multi-wave").strip()

    first_blk_uid = str(blockers[0].get("card_uid") or "") if blockers else ""
    target_cid: str | None = None
    if int(entry.get("escalation_tier") or 0) == 2 and first_blk_uid:
        target_cid = first_blk_uid.split("/", 1)[-1] if "/" in first_blk_uid else first_blk_uid

    msg = cns_autopilot_kernel.scrub_secrets(
        f"[autopilot tier-{int(entry.get('escalation_tier') or 2)}] "
        f"why_stopped={ws_code}: {ws_sum} | "
        f"what_succeeded=[{succeeded_str}] | "
        f"question_for_human={q_human} | "
        f"resume_command=`{resume_cmd}`"
    )
    try:
        return epic_mod.append_owner_inbox(
            target_ep,
            message=msg,
            kind="escalation",
            card_id=target_cid,
            author="autopilot",
            shared=False,
        )
    except Exception:  # noqa: BLE001
        return None


def _execute_claimed_card_worker(
    *,
    primary_root: Path,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    claim_epoch: int,
    worktree_path: Path,
    branch_name: str | None,
    is_private: bool,
    has_git: bool,
    agent_name: str,
    runner_spec: runners.RunnerSpec,
    profile: cns_autopilot_kernel.CapabilityProfile,
    chain: cns_autopilot_kernel.MiddlewareChain,
    ctx_mw: cns_autopilot_kernel.StartupContextMiddleware,
    ledger: cns_autopilot_kernel.ResultsLedger,
    required_capability: str,
    budget_state: dict[str, Any],
    master_policy: dict[str, Any],
    repo_config: dict[str, Any],
    timeout_seconds: float,
    grace_seconds: float,
    poll_halt_fn: Callable[[], Any] | None,
    base_env: Mapping[str, str] | None,
    exclude_private: bool,
    session_id: str | None = None,
    run_id: str | None = None,
    run_token: str | None = None,
    reservation_id: str | None = None,
    ap_limits: dict[str, Any] | None = None,
    strict_v2: bool = False,
    verify_cmd: Sequence[str] | None = None,
    cross_model_verifier: Callable[[dict[str, Any]], Any] | None = None,
    self_heal_enabled: bool | None = None,
    auto_pr_enabled: bool = False,
    auto_pr_owner_repo: str | None = None,
    auto_pr_base_branch: str = "main",
    auto_pr_transport_fn: Callable[..., dict[str, Any]] | None = None,
    pr_payload_builder: Callable[..., dict[str, Any]] | None = None,
    wave_number: int = 1,
    heartbeat_interval: float = DEFAULT_HEARTBEAT_SECONDS,
    reported_cost_usd: float | None = None,
    expected_mandate_epoch: int | None = None,
    release_session_id: str | None = None,
    persona_spec: Mapping[str, Any] | None = None,
    model_route: Mapping[str, Any] | None = None,
    consult_before_reject: bool | None = None,
    consult_wait_seconds: float | None = None,
    max_consult_rounds: int | None = None,
    idle_timeout_seconds: float | None = None,
    repeat_output_threshold: int | None = None,
    repeat_output_window_seconds: float | None = None,
    lease_holder: str | None = None,
    fencing_token: int | None = None,
    lease_ref: str | None = None,
    lease_remote: str | None = None,
    lease_ttl_seconds: int | None = None,
    lease_require_remote: bool = False,
    llm_proxy_enabled: bool | None = None,
    llm_proxy_config: Mapping[str, Any] | None = None,
    _from_multi_wave: bool = False,
    _reporting_once: bool | None = None,
) -> dict[str, Any]:
    card_uid = f"{ep.name}/{card.id}"
    owns_paths = card.lst("owns_paths")
    worker_session_id = session_id or f"autopilot-{os.getpid()}-{ep.name}-{card.id}-e{claim_epoch}-{secrets.token_hex(3)}"
    eff_release_sid = str(release_session_id or card.opt("claimed_session_id") or card.opt("session_id") or worker_session_id).strip()
    eff_run_token = str(run_token or uuid.uuid4().hex).strip()
    eff_limits = ap_limits or _load_ap_v2_limits(primary_root, master_policy=master_policy, repo_config=repo_config)
    ap_v2_cfg = eff_limits["autopilot_v2"]
    eff_strict_v2 = bool(
        strict_v2
        or ap_v2_cfg.get("enabled", False)
        or verify_cmd is not None
        or cross_model_verifier is not None
    )
    eff_self_heal = (
        bool(ap_v2_cfg.get("self_heal_enabled", False))
        if self_heal_enabled is None
        else bool(self_heal_enabled)
    )
    max_card_files = int(eff_limits["max_card_files"])
    max_card_loc = int(eff_limits["max_card_loc"])
    max_verifier_rounds = int(eff_limits["max_verifier_rounds"])
    max_self_heal_retries = int(eff_limits["max_self_heal_retries"])
    max_epic_retries_24h = int(eff_limits["max_total_self_heal_retries_per_epic_24h"])
    eff_consult_before_reject = (
        bool(eff_limits.get("consult_before_reject", False))
        if consult_before_reject is None
        else bool(consult_before_reject)
    )
    if any(
        isinstance(src, Mapping) and src.get("consult_before_reject") is False
        for src in (
            master_policy,
            master_policy.get("autopilot") if isinstance(master_policy, Mapping) else None,
            master_policy.get("autopilot_v2") if isinstance(master_policy, Mapping) else None,
        )
    ):
        eff_consult_before_reject = False
    eff_consult_wait = max(
        0.0,
        min(
            cns_autopilot_kernel.MAX_CONSULT_WAIT_SECONDS,
            float(eff_limits.get("consult_wait_seconds", 0.0)),
            *(
                [float(consult_wait_seconds)]
                if consult_wait_seconds is not None and not isinstance(consult_wait_seconds, bool)
                else []
            ),
        ),
    )
    eff_max_consult = max(
        0,
        min(
            cns_autopilot_kernel.MAX_AUTOPILOT_CONSULT_ROUNDS,
            int(eff_limits.get("max_consult_rounds", cns_autopilot_kernel.DEFAULT_AUTOPILOT_MAX_CONSULT_ROUNDS)),
            *(
                [int(max_consult_rounds)]
                if max_consult_rounds is not None and not isinstance(max_consult_rounds, bool)
                else []
            ),
        ),
    )

    if expected_mandate_epoch is not None:
        initial_mandate_epoch = int(expected_mandate_epoch)
    else:
        try:
            initial_mandate_epoch = cns_mandates.get_mandate_epoch(primary_root)
        except Exception:  # noqa: BLE001
            initial_mandate_epoch = 1

    eff_run_id = str(run_id or "").strip()
    if not eff_run_id:
        j_entry = cns_autopilot_kernel.create_journal_entry(
            primary_root,
            run_token=eff_run_token,
            card_uid=card_uid,
            epic_id=ep.name,
            epic_root=str(ep.root),
            card_id=card.id,
            claim_epoch=claim_epoch,
            agent=agent_name,
            session_id=worker_session_id,
            worktree=str(worktree_path),
            branch=branch_name,
            reservation_id=str(reservation_id or ""),
            mandate_epoch=initial_mandate_epoch,
            owner_pid=os.getpid(),
            lease_holder=lease_holder,
            fencing_token=fencing_token,
            lease_ref=lease_ref,
        )
        eff_run_id = j_entry["run_id"]

    released_remote_lease = False

    def _best_effort_release_remote_lease() -> None:
        nonlocal released_remote_lease
        if released_remote_lease or not lease_holder or fencing_token is None:
            return
        released_remote_lease = True
        try:
            cns_remote_leases.release_remote_lease(
                primary_root,
                ep.name,
                card.id,
                holder=lease_holder,
                fencing_token=int(fencing_token),
                remote=lease_remote,
                remote_enabled=True,
            )
        except Exception:  # noqa: BLE001
            pass

    total_wall_seconds = 0.0
    final_outcome = "loss"
    parsed_cost_usd: float | None = None
    max_consecutive_failures = int(eff_limits.get("max_consecutive_failures") or cns_autopilot_kernel.DEFAULT_MAX_CONSECUTIVE_FAILURES)
    eff_idle_timeout, eff_repeat_threshold, eff_repeat_window = _resolve_effective_stall_settings(
        runner_spec=runner_spec,
        ap_limits=eff_limits,
        master_policy=master_policy,
        idle_timeout_override=idle_timeout_seconds,
        repeat_threshold_override=repeat_output_threshold,
        repeat_window_override=repeat_output_window_seconds,
    )

    def _effective_cost_for_ledger() -> float:
        if reported_cost_usd is not None and not isinstance(reported_cost_usd, bool) and math.isfinite(float(reported_cost_usd)) and float(reported_cost_usd) >= 0.0:
            return round(float(reported_cost_usd), 6)
        if parsed_cost_usd is not None and math.isfinite(parsed_cost_usd) and parsed_cost_usd >= 0.0:
            return round(float(parsed_cost_usd), 6)
        return 0.0

    def _effective_cost_for_session() -> float:
        actual = reported_cost_usd if reported_cost_usd is not None else parsed_cost_usd
        if actual is not None and not isinstance(actual, bool) and math.isfinite(float(actual)) and float(actual) > 0.0:
            return round(float(actual), 6)
        return float(eff_limits.get("default_run_reservation_usd") or DEFAULT_RUN_RESERVATION_USD)

    def _reconcile_on_exit(outcome_label: str) -> None:
        if not reservation_id:
            return
        actual_arg = reported_cost_usd if reported_cost_usd is not None else parsed_cost_usd
        try:
            cns_autopilot_kernel.reconcile_budget_reservation(
                primary_root,
                reservation_id,
                actual_cost_usd=actual_arg,
                wall_seconds=total_wall_seconds,
                runner=runner_spec.name,
                card_uid=card_uid,
                actor=agent_name,
                session_id=worker_session_id,
                claim_epoch=claim_epoch,
                attempt_outcome="completed" if outcome_label == "win" else "rework_verify_fail",
                record_usage=True,
            )
        except Exception:  # noqa: BLE001
            pass

    def _safe_transition(phase: str, **kw: Any) -> None:
        try:
            cns_autopilot_kernel.transition_journal_phase(primary_root, eff_run_id, phase, **kw)
        except cns_autopilot_kernel.AutopilotPolicyError:
            raise
        except Exception:  # noqa: BLE001
            pass

    eff_persona: dict[str, Any] | None = dict(persona_spec) if isinstance(persona_spec, Mapping) else None
    eff_route: dict[str, Any] | None = dict(model_route) if isinstance(model_route, Mapping) else None
    persona_route_err = ""
    if eff_persona is None and str(card.opt("persona") or "").strip():
        p_ok, resolved_p, p_err = cns_autopilot_kernel.resolve_persona_spec(card.opt("persona"), repo_config)
        if not p_ok:
            persona_route_err = p_err or "deny_unknown_persona"
        else:
            eff_persona = resolved_p
    if not persona_route_err and eff_route is None:
        q_ok_w, _ = cns_autopilot_kernel.check_card_inbox_quarantine(
            card.meta,
            epic_root=ep.root,
            repo_root=primary_root,
        )
        route_surface = (
            "cross_model_verifier"
            if eff_persona is not None
            and str(eff_persona.get("role") or "").strip().lower() in cns_autopilot_kernel.VERIFIER_PERSONA_ROLES
            else "headless_worker"
        )
        eff_route = cns_autopilot_kernel.resolve_headless_worker_model_route(
            primary_root,
            card_meta=card.meta,
            is_quarantined=not q_ok_w,
            surface=route_surface,
            persona=eff_persona,
        )
        if not eff_route.get("ok", True):
            persona_route_err = str(eff_route.get("gate_decision") or "deny_untrusted_card_override")

    if persona_route_err:
        rewind_res = archive_and_rewind_failed_run(
            primary_root,
            worktree_path,
            ep.name,
            card.id,
            claim_epoch,
            reason=persona_route_err,
            failure_category="manual_rewind",
        )
        epic_mod.release_card(
            ep,
            card.id,
            status="todo",
            agent=agent_name,
            session_id=eff_release_sid,
            clear_worktree=True,
            force=True,
            expected_claim_epoch=claim_epoch,
            note=f"Autopilot pre-launch denied ({persona_route_err}); rewound",
        )
        _safe_transition("REWOUND_TODO", reason=persona_route_err)
        ledger.record_outcome(
            "loss",
            card_uid=card_uid,
            card_id=card.id,
            epic_id=ep.name,
            summary=f"Pre-launch denied: {persona_route_err}",
            reason=persona_route_err,
            diffstat={"files_changed": 0, "insertions": 0, "deletions": 0},
            runner=runner_spec.name,
            profile=profile.name,
            duration_seconds=0.0,
            cost_usd=0.0,
            attempt_epoch=claim_epoch,
            is_private=is_private,
        )
        _reconcile_on_exit("loss")
        _best_effort_release_remote_lease()
        return {
            "card_uid": card_uid,
            "card_id": card.id,
            "epic_id": ep.name,
            "ok": False,
            "outcome": "loss",
            "phase": "REWOUND_TODO",
            "reason": persona_route_err,
            "worktree": str(worktree_path),
            "branch": branch_name,
            "run_id": eff_run_id,
            "run_token": eff_run_token,
            "rewind": rewind_res,
        }

    eff_profile = cns_autopilot_kernel.clamp_profile_for_persona(profile, persona=eff_persona)
    eff_route = eff_route or {}
    persona_slug = str(eff_persona.get("slug") or "") if eff_persona is not None else ""
    can_edit_code = bool(eff_persona.get("can_edit_code", True)) if eff_persona is not None else True
    allowed_write_paths = list(eff_persona.get("allowed_write_paths") or ()) if eff_persona is not None else []
    has_explicit_awp = bool(eff_persona.get("has_explicit_allowed_write_paths", False)) if eff_persona is not None else False
    model_profile_name = str(eff_route.get("selected_profile") or "local_default")
    model_provider = str(eff_route.get("provider") or "local")
    model_id = str(eff_route.get("model") or "eos-local")
    resolved_model_family = str(eff_route.get("model_family") or "unknown")
    extra_persona_model_env: dict[str, str] = {
        "CNS_PERSONA": persona_slug,
        "CNS_PERSONA_CAN_EDIT_CODE": "true" if can_edit_code else "false",
        "CNS_MODEL_PROFILE": model_profile_name,
        "CNS_MODEL_PROVIDER": model_provider,
        "CNS_MODEL_ID": model_id,
        "CNS_MODEL_FAMILY": resolved_model_family,
    }

    active_card_ctx = _build_active_card_context(
        ep,
        card,
        is_private=is_private,
        status_override="in_progress",
        eff_persona=eff_persona,
    )
    active_epic_ctx = _build_active_epic_context(primary_root, ep)

    startup_ctx = ctx_mw.build_context(
        active_card=active_card_ctx,
        active_epic=active_epic_ctx,
        ledger=ledger,
        exclude_private=exclude_private,
    )
    auto_spawn_info = _maybe_auto_spawn_cognitive_workflow(
        primary_root=primary_root,
        ep=ep,
        card=card,
        cog_trigger=startup_ctx.get("cognitive_methodology_trigger") or {},
        budget_state=budget_state,
        repo_config=repo_config,
        master_policy=master_policy,
        ledger=ledger,
        runner_name=runner_spec.name,
        profile_name=eff_profile.name,
        claim_epoch=claim_epoch,
        is_private=is_private,
        exclude_private=exclude_private,
        dry_run=False,
    )

    hook_ctx = {
        "spend_band": budget_state["spend_band"],
        "is_kill_switch_active": budget_state["kill_switch_active"],
        "hard_cap_breached": budget_state["hard_cap_breached"],
        "card_uid": card_uid,
        "target_paths": owns_paths,
        "capability": required_capability,
    }
    argv, child_env, stdin_text, prompt_arg_indices = _build_runner_invocation(
        runner_spec,
        startup_ctx["rendered_prompt"],
        base_env=base_env,
        repo_root=primary_root,
        worktree_path=worktree_path,
        run_token=eff_run_token,
        extra_env=extra_persona_model_env,
    )

    before_dec = chain.run_hook(
        "before_tool",
        payload={
            "capability": required_capability,
            "command": list(argv),
            "target_paths": owns_paths,
            "runner": runner_spec.name,
        },
        context={**hook_ctx, "is_new_launch": False, "prompt_arg_indices": prompt_arg_indices},
    )
    if not before_dec.allow:
        rewind_res = archive_and_rewind_failed_run(
            primary_root,
            worktree_path,
            ep.name,
            card.id,
            claim_epoch,
            reason=f"before_tool_denied:{before_dec.reason}",
            failure_category="manual_rewind",
        )
        epic_mod.release_card(
            ep,
            card.id,
            status="todo",
            agent=agent_name,
            session_id=eff_release_sid,
            clear_worktree=True,
            force=True,
            expected_claim_epoch=claim_epoch,
            note=f"Autopilot before_tool denied ({before_dec.reason}); rewound",
        )
        _safe_transition("REWOUND_TODO", reason=before_dec.reason)
        ledger.record_outcome(
            "loss",
            card_uid=card_uid,
            card_id=card.id,
            epic_id=ep.name,
            summary=f"before_tool denied: {before_dec.reason}",
            reason=before_dec.reason,
            diffstat={"files_changed": 0, "insertions": 0, "deletions": 0},
            runner=runner_spec.name,
            profile=eff_profile.name,
            duration_seconds=0.0,
            cost_usd=0.0,
            attempt_epoch=claim_epoch,
            is_private=is_private,
        )
        _reconcile_on_exit("loss")
        _best_effort_release_remote_lease()
        return {
            "card_uid": card_uid,
            "card_id": card.id,
            "epic_id": ep.name,
            "ok": False,
            "outcome": "loss",
            "phase": "REWOUND_TODO",
            "reason": before_dec.reason,
            "worktree": str(worktree_path),
            "branch": branch_name,
            "run_id": eff_run_id,
            "run_token": eff_run_token,
            "rewind": rewind_res,
        }

    lease_halt_state = {"reason": ""}
    eff_lease_ttl = int(lease_ttl_seconds or cns_remote_leases.DEFAULT_LEASE_TTL_SECONDS)
    lease_renew_interval = float(max(30, eff_lease_ttl // 3))
    last_lease_renew_m = time.monotonic()
    last_lease_verify_m = time.monotonic()

    def _combined_halt_poll() -> str:
        nonlocal last_lease_verify_m
        if lease_halt_state["reason"]:
            return lease_halt_state["reason"]
        if is_kill_switch_active(primary_root):
            return "kill_switch_active"
        if is_board_paused(primary_root):
            return "board_paused"
        if cns_mandates.is_autopilot_frozen(primary_root):
            return "autopilot_frozen"
        try:
            live_epoch = cns_mandates.get_mandate_epoch(primary_root)
        except Exception:  # noqa: BLE001
            return "mandate_epoch_error"
        if int(live_epoch) != int(initial_mandate_epoch):
            return "mandate_epoch_changed"
        if is_rollback_fence_active(primary_root, card_id=card.id, epic_id=ep.name, card_uid=card_uid):
            return "rollback_fence_active"
        if lease_holder and fencing_token is not None:
            now_v = time.monotonic()
            if (now_v - last_lease_verify_m) >= 3.0:
                last_lease_verify_m = now_v
                v_res = cns_remote_leases.verify_fencing_token(
                    primary_root,
                    ep.name,
                    card.id,
                    holder=lease_holder,
                    fencing_token=int(fencing_token),
                    remote=lease_remote,
                    remote_enabled=True,
                    raise_on_fail=False,
                )
                if not v_res.get("valid") and not v_res.get("offline"):
                    lease_halt_state["reason"] = "remote_lease_lost"
                    return "remote_lease_lost"
        live_budget = evaluate_budget_state(
            primary_root,
            budget_cap_usd=budget_state["cap_usd"],
            master_policy=master_policy,
            repo_config=repo_config,
            is_new_launch=False,
        )
        if live_budget["action"] == "hard_halt":
            reason = str(live_budget.get("reason") or "hard_halt")
            if reason == "kill_switch_active":
                return "kill_switch_active"
            return f"budget_{reason}"
        if poll_halt_fn is not None:
            ext = poll_halt_fn()
            if ext:
                return str(ext) if not isinstance(ext, bool) else "external_halt"
        return ""

    eff_timeout = min(float(timeout_seconds), float(runner_spec.timeout_seconds))
    retries_used = 0
    verifier_rounds = 0
    consult_rounds = 0
    consult_info: dict[str, Any] | None = None
    prior_signatures: list[str] = []
    prev_failed_tests: int | None = None
    prev_passed_tests: int | None = None
    extra_retry_prompt = ""
    wd_res: dict[str, Any] = {}
    diff_details: dict[str, Any] = {"diffstat": _compute_count_diffstat(worktree_path, has_git), "changed_paths": [], "diff_text": ""}
    diffstat = diff_details["diffstat"]

    raw_ap_cfg = repo_config.get("autopilot") if isinstance(repo_config, Mapping) and isinstance(repo_config.get("autopilot"), Mapping) else {}
    raw_proxy_cfg = dict(llm_proxy_config) if isinstance(llm_proxy_config, Mapping) else (
        dict(raw_ap_cfg.get("llm_proxy")) if isinstance(raw_ap_cfg.get("llm_proxy"), Mapping) else {}
    )
    eff_proxy_enabled = bool(llm_proxy_enabled) if llm_proxy_enabled is not None else bool(raw_proxy_cfg.get("enabled", False))
    active_proxy: cns_llm_router.LoopbackLlmProxy | None = None
    active_proxy_env: dict[str, str] | None = None

    _proxy_stack = contextlib.ExitStack()
    try:
        if eff_proxy_enabled:
            proxy_provider = str(
                raw_proxy_cfg.get("provider")
                or (model_provider if model_provider and model_provider != "local" else "openai")
            ).strip().lower()
            proxy_upstream_url = raw_proxy_cfg.get("upstream_base_url") or eff_route.get("base_url") or None
            proxy_key_env = raw_proxy_cfg.get("upstream_api_key_env")
            if proxy_key_env is None and eff_route.get("api_key_env"):
                proxy_key_env = str(eff_route.get("api_key_env"))
            proxy_cap = raw_proxy_cfg.get("budget_cap_usd")
            if proxy_cap is None:
                proxy_cap = budget_state.get("cap_usd")
            proxy_max_tok = raw_proxy_cfg.get("max_tokens")
            active_proxy = _proxy_stack.enter_context(
                cns_llm_router.LoopbackLlmProxy(
                    run_token=eff_run_token,
                    upstream_base_url=str(proxy_upstream_url) if proxy_upstream_url else None,
                    upstream_api_key_env=str(proxy_key_env) if proxy_key_env is not None else None,
                    upstream_api_key=raw_proxy_cfg.get("upstream_api_key"),
                    provider=proxy_provider,
                    budget_cap_usd=float(proxy_cap) if proxy_cap is not None else None,
                    max_tokens=int(proxy_max_tok) if proxy_max_tok is not None else cns_llm_router.DEFAULT_MAX_TOKENS_PER_CALL,
                    allow_loopback_upstream=bool(raw_proxy_cfg.get("allow_loopback_upstream", False)),
                    resolve_dns=bool(raw_proxy_cfg.get("resolve_dns", True)),
                )
            )
            active_proxy_env = active_proxy.child_env_overrides()

        while True:
            attempt_prompt = startup_ctx["rendered_prompt"]
            if extra_retry_prompt:
                attempt_prompt = attempt_prompt + "\n\n## Self-Heal Feedback\n" + extra_retry_prompt
            attempt_argv, attempt_env, attempt_stdin, attempt_prompt_idx = _build_runner_invocation(
                runner_spec,
                attempt_prompt,
                base_env=base_env,
                repo_root=primary_root,
                worktree_path=worktree_path,
                run_token=eff_run_token,
                extra_env=extra_persona_model_env,
                llm_proxy_env=active_proxy_env,
            )
            attempt_env["CNS_SELF_HEAL_ATTEMPT"] = str(retries_used)

            presence_registered = False
            spawned_pid = 0
            spawned_pgid = 0

            def _on_spawn(pid: int, pgid: int) -> None:
                nonlocal presence_registered, spawned_pid, spawned_pgid
                spawned_pid = pid
                spawned_pgid = pgid
                cns_board.record_presence(
                    primary_root,
                    agent=agent_name,
                    status="active",
                    role="worker",
                    tool=runner_spec.name,
                    session_id=worker_session_id,
                    epic=ep.name,
                    card=card.id,
                    owns_paths=owns_paths,
                    worktree=str(worktree_path),
                    branch=branch_name,
                    pid=pid,
                    pgid=pgid,
                    profile=eff_profile.name,
                    runner=runner_spec.name,
                    budget_band=budget_state["spend_band"],
                    managed_by_autopilot=True,
                )
                presence_registered = True
                cns_autopilot_kernel.transition_journal_phase(
                    primary_root,
                    eff_run_id,
                    "RUNNING",
                    child_pid=pid,
                    child_pgid=pgid,
                    retries_used=retries_used,
                    verifier_rounds=verifier_rounds,
                )

            def _heartbeat() -> None:
                nonlocal last_lease_renew_m
                if lease_holder and fencing_token is not None:
                    now_hb = time.monotonic()
                    if (now_hb - last_lease_renew_m) >= lease_renew_interval:
                        last_lease_renew_m = now_hb
                        try:
                            cns_remote_leases.renew_remote_lease(
                                primary_root,
                                ep.name,
                                card.id,
                                holder=lease_holder,
                                fencing_token=int(fencing_token),
                                ttl_seconds=eff_lease_ttl,
                                remote=lease_remote,
                                remote_enabled=True,
                            )
                        except (cns_remote_leases.LeaseConflictError, cns_remote_leases.RemoteLeaseStateError):
                            lease_halt_state["reason"] = "remote_lease_lost"
                        except cns_remote_leases.RemoteLeaseOfflineError:
                            pass
                if not presence_registered:
                    return
                cns_board.record_presence(
                    primary_root,
                    agent=agent_name,
                    status="active",
                    role="worker",
                    tool=runner_spec.name,
                    session_id=worker_session_id,
                    epic=ep.name,
                    card=card.id,
                    owns_paths=owns_paths,
                    worktree=str(worktree_path),
                    branch=branch_name,
                    pid=spawned_pid or None,
                    pgid=spawned_pgid or None,
                    profile=eff_profile.name,
                    runner=runner_spec.name,
                    budget_band=budget_state["spend_band"],
                    managed_by_autopilot=True,
                )

            def _emit_heartbeat_status_report() -> None:
                cns_autopilot_kernel.maybe_emit_scheduled_status_report(
                    primary_root,
                    now_ts=time.time(),
                    epic_id=ep.name,
                    epic_root=ep.root,
                    run_id=eff_run_id,
                    run_token=eff_run_token,
                    runner=runner_spec.name,
                    profile=eff_profile.name,
                    state="running",
                    escalation_tier=0,
                    progress={
                        "cards_in_progress": 1,
                        "waves_executed": int(wave_number),
                        "wave_current": int(wave_number),
                    },
                    budget=budget_state,
                    breakers={
                        "kill_switch_active": is_kill_switch_active(primary_root),
                        "board_paused": is_board_paused(primary_root),
                        "autopilot_frozen": cns_mandates.is_autopilot_frozen(primary_root),
                        "canary_active": cns_mandates.is_canary_active(primary_root),
                        "cooloff_active": bool(cns_mandates.get_cooloff_state(primary_root).get("cooloff_active")),
                    },
                    is_private=is_private,
                    once=False,
                    master_policy=master_policy,
                    repo_config=repo_config,
                )

            try:
                wd_res = watchdog.run_with_watchdog(
                    attempt_argv,
                    cwd=worktree_path,
                    env=attempt_env,
                    timeout_seconds=eff_timeout,
                    grace_seconds=grace_seconds,
                    poll_halt_fn=_combined_halt_poll,
                    stdin_text=attempt_stdin,
                    repo_root=primary_root,
                    on_spawn=_on_spawn,
                    prompt_arg_indices=attempt_prompt_idx,
                    heartbeat_fn=_heartbeat,
                    heartbeat_interval=heartbeat_interval,
                    status_report_fn=_emit_heartbeat_status_report,
                    run_token=eff_run_token,
                    idle_timeout_seconds=eff_idle_timeout,
                    repeat_output_threshold=eff_repeat_threshold,
                    repeat_output_window_seconds=eff_repeat_window,
                )
            finally:
                if presence_registered:
                    try:
                        cns_board.record_presence(
                            primary_root,
                            agent=agent_name,
                            status="released",
                            role="worker",
                            tool=runner_spec.name,
                            session_id=worker_session_id,
                            epic=ep.name,
                            card=card.id,
                            worktree=str(worktree_path),
                            branch=branch_name,
                            profile=eff_profile.name,
                            runner=runner_spec.name,
                            managed_by_autopilot=True,
                        )
                    except Exception:  # noqa: BLE001
                        pass

            total_wall_seconds = round(total_wall_seconds + float(wd_res["elapsed_ms"]) / 1000.0, 3)
            attempt_cost_usd = runners.parse_runner_cost_usd(
                wd_res.get("stdout_tail"),
                wd_res.get("stderr_tail"),
            )
            if attempt_cost_usd is not None:
                parsed_cost_usd = round((parsed_cost_usd or 0.0) + attempt_cost_usd, 6)
            diff_details = _collect_worktree_diff_details(worktree_path, has_git)
            diffstat = diff_details["diffstat"]

            if wd_res["exit_code"] != 0 or wd_res["halted"]:
                break

            def _refresh_hook_ctx() -> dict[str, Any]:
                live_ks = is_kill_switch_active(primary_root)
                live_budget = evaluate_budget_state(
                    primary_root,
                    budget_cap_usd=budget_state["cap_usd"],
                    master_policy=master_policy,
                    repo_config=repo_config,
                    is_new_launch=False,
                    kill_switch_active=live_ks,
                )
                return {
                    **hook_ctx,
                    "spend_band": live_budget["spend_band"],
                    "is_kill_switch_active": live_ks,
                    "hard_cap_breached": live_budget["hard_cap_breached"],
                    "is_new_launch": False,
                }

            after_dec = chain.run_hook(
                "after_tool",
                payload={"runner": runner_spec.name, "exit_code": 0, "diffstat": diffstat},
                context=_refresh_hook_ctx(),
            )
            if not after_dec.allow or after_dec.halt:
                hook_denied_reason = f"after_tool_denied:{after_dec.reason}"
                break

            finish_dec = chain.run_hook(
                "on_finish",
                payload={"outcome": "win", "card_uid": card_uid, "diffstat": diffstat},
                context=_refresh_hook_ctx(),
            )
            if not finish_dec.allow or finish_dec.halt:
                hook_denied_reason = f"on_finish_denied:{finish_dec.reason}"
                break

            files_changed = max(int(diffstat.get("files_changed") or 0), len(diff_details["changed_paths"]))
            total_loc = int(diffstat.get("insertions") or 0) + int(diffstat.get("deletions") or 0)
            has_non_empty_diff = files_changed > 0
            diff_within_cap = (files_changed <= max_card_files) and (total_loc <= max_card_loc)

            # Runner exit-0 ALWAYS advances first to VERIFYING_LOCAL (NEVER directly to DONE).
            _safe_transition(
                "VERIFYING_LOCAL",
                has_non_empty_diff=has_non_empty_diff,
                diff_within_cap=diff_within_cap,
                verify_receipt_fresh=False,
                cross_model_status="none",
            )

            # Enforce read-only persona diff containment even when strict_v2=False
            if not can_edit_code:
                if has_explicit_awp and not allowed_write_paths and diff_details["changed_paths"]:
                    hook_denied_reason = f"readonly_persona_out_of_write_scope:{diff_details['changed_paths'][0]}"
                    break
                ro_ok, ro_err = _check_diff_in_scope(
                    diff_details["changed_paths"],
                    owns_paths,
                    repo_config=repo_config,
                    can_edit_code=False,
                    allowed_write_paths=allowed_write_paths if has_explicit_awp else None,
                    repo_root=worktree_path,
                )
                if not ro_ok:
                    hook_denied_reason = ro_err
                    break

            if not eff_strict_v2:
                # Legacy v1.7.0 compatibility: keep card in_progress (never DONE without verification), record win.
                final_outcome = "win"
                win_cost = _effective_cost_for_ledger()
                cns_autopilot_kernel.record_autopilot_fuse_win(
                    primary_root,
                    card_uid=card_uid,
                    max_consecutive_failures=max_consecutive_failures,
                )
                cns_autopilot_kernel.clear_card_quarantine(
                    primary_root,
                    card_uid=card_uid,
                    reason="verified_win",
                    actor="autopilot",
                )
                ledger.record_outcome(
                    "win",
                    card_uid=card_uid,
                    card_id=card.id,
                    epic_id=ep.name,
                    summary=f"Runner {runner_spec.name} completed cleanly",
                    reason="runner_succeeded",
                    diffstat=diffstat,
                    runner=runner_spec.name,
                    profile=profile.name,
                    duration_seconds=total_wall_seconds,
                    cost_usd=win_cost,
                    attempt_epoch=claim_epoch,
                    is_private=is_private,
                )
                _best_effort_release_remote_lease()
                return {
                    "card_uid": card_uid,
                    "card_id": card.id,
                    "epic_id": ep.name,
                    "ok": True,
                    "outcome": "win",
                    "phase": "VERIFYING_LOCAL",
                    "reason": "runner_succeeded",
                    "escalation_tier": 1 if budget_state.get("spend_band") == "amber" else 0,
                    "parsed_cost_usd": parsed_cost_usd,
                    "cost_usd": win_cost,
                    "session_cost_usd": _effective_cost_for_session(),
                    "auto_spawned": auto_spawn_info,
                    "worktree": str(worktree_path),
                    "branch": branch_name,
                    "diffstat": diffstat,
                    "watchdog": wd_res,
                    "run_id": eff_run_id,
                    "run_token": eff_run_token,
                }

            # --- Hardened v2 VERIFYING_LOCAL gates ---
            if not has_non_empty_diff and can_edit_code:
                hook_denied_reason = "empty_diff"
                break

            if not can_edit_code and has_explicit_awp and not allowed_write_paths and diff_details["changed_paths"]:
                hook_denied_reason = f"readonly_persona_out_of_write_scope:{diff_details['changed_paths'][0]}"
                break

            scope_ok, scope_err = _check_diff_in_scope(
                diff_details["changed_paths"],
                owns_paths,
                repo_config=repo_config,
                can_edit_code=can_edit_code,
                allowed_write_paths=(allowed_write_paths if has_explicit_awp else None) if not can_edit_code else (),
                repo_root=worktree_path,
            )
            if not scope_ok:
                hook_denied_reason = scope_err
                break

            if not diff_within_cap:
                _safe_transition(
                    "HELD",
                    has_non_empty_diff=True,
                    diff_within_cap=False,
                    reason=f"diff_size_exceeded (files={files_changed}/{max_card_files}, loc={total_loc}/{max_card_loc})",
                )
                rewind_res = archive_and_rewind_failed_run(
                    primary_root,
                    worktree_path,
                    ep.name,
                    card.id,
                    claim_epoch,
                    reason="diff_size_exceeded",
                    failure_category="manual_rewind",
                )
                epic_mod.release_card(
                    ep,
                    card.id,
                    status="blocked",
                    agent=agent_name,
                    session_id=eff_release_sid,
                    clear_worktree=True,
                    force=True,
                    expected_claim_epoch=claim_epoch,
                    note=f"Autopilot diff-size breaker tripped (files={files_changed}, loc={total_loc}); held",
                )
                q_rec_diff = cns_autopilot_kernel.record_card_quarantine_failure(
                    primary_root,
                    epic_root=ep.root,
                    epic_id=ep.name,
                    card_id=card.id,
                    reason="diff_size_exceeded",
                    escalation_tier=2,
                    force_until_human=True,
                )
                fuse_diff = cns_autopilot_kernel.record_autopilot_fuse_failure(
                    primary_root,
                    card_uid=card_uid,
                    reason="diff_size_exceeded",
                    max_consecutive_failures=max_consecutive_failures,
                )
                loss_cost_diff = _effective_cost_for_ledger()
                ledger.record_outcome(
                    "loss",
                    card_uid=card_uid,
                    card_id=card.id,
                    epic_id=ep.name,
                    summary=f"Diff-size breaker exceeded: files={files_changed}, loc={total_loc}",
                    reason="diff_size_exceeded",
                    diffstat=diffstat,
                    runner=runner_spec.name,
                    profile=profile.name,
                    duration_seconds=total_wall_seconds,
                    cost_usd=loss_cost_diff,
                    attempt_epoch=claim_epoch,
                    is_private=is_private,
                )
                _best_effort_release_remote_lease()
                return {
                    "card_uid": card_uid,
                    "card_id": card.id,
                    "epic_id": ep.name,
                    "ok": False,
                    "outcome": "loss",
                    "phase": "HELD",
                    "reason": "diff_size_exceeded",
                    "escalation_tier": 3 if fuse_diff.get("tripped") else 2,
                    "quarantine": q_rec_diff,
                    "fuse": fuse_diff,
                    "parsed_cost_usd": parsed_cost_usd,
                    "cost_usd": loss_cost_diff,
                    "session_cost_usd": _effective_cost_for_session(),
                    "worktree": str(worktree_path),
                    "branch": branch_name,
                    "diffstat": diffstat,
                    "watchdog": wd_res,
                    "rewind": rewind_res,
                    "run_id": eff_run_id,
                    "run_token": eff_run_token,
                }

            verify_res: dict[str, Any]
            if verify_cmd is not None:
                verify_res = _run_local_verify_in_worktree(
                    primary_root,
                    worktree_path,
                    ep,
                    card,
                    verify_cmd,
                    agent_name=agent_name,
                    timeout_seconds=int(eff_timeout),
                )
                verify_fresh = bool(verify_res.get("ok"))
                verify_fail_reason = str(verify_res.get("failure_text") or "local_verify_failed")
            else:
                fresh_chk = _check_existing_fresh_verify_receipt(
                    primary_root,
                    worktree_path,
                    ep,
                    card,
                    claim_epoch,
                )
                verify_fresh = bool(fresh_chk.get("fresh"))
                verify_res = fresh_chk
                verify_fail_reason = str(fresh_chk.get("reason") or "missing_or_stale_verify_receipt")

            if not verify_fresh:
                if eff_self_heal and verify_cmd is not None:
                    passed_cnt, failed_cnt = cns_autopilot_kernel.parse_test_counts(verify_fail_reason)
                    sh_eval = cns_autopilot_kernel.evaluate_self_heal_candidate(
                        primary_root,
                        epic_id=ep.name,
                        card_id=card.id,
                        card_uid=card_uid,
                        retries_used=retries_used,
                        max_retries=max_self_heal_retries,
                        max_epic_retries_24h=max_epic_retries_24h,
                        failure_text=verify_fail_reason,
                        prior_signatures=prior_signatures,
                        prev_failed=prev_failed_tests,
                        new_failed=failed_cnt,
                        prev_passed=prev_passed_tests,
                        new_passed=passed_cnt,
                        diff_text=diff_details["diff_text"],
                        files_changed=files_changed,
                        total_loc=total_loc,
                        max_card_files=max_card_files,
                        max_card_loc=max_card_loc,
                        kill_switch_clear=not is_kill_switch_active(primary_root),
                        freeze_clear=not (
                            cns_mandates.is_autopilot_frozen(primary_root)
                            or is_rollback_fence_active(
                                primary_root,
                                card_id=card.id,
                                epic_id=ep.name,
                                card_uid=card_uid,
                            )
                        ),
                    )
                    if sh_eval["allow"]:
                        cns_autopilot_kernel.record_wave_history_event(
                            primary_root,
                            epic_id=ep.name,
                            card_id=card.id,
                            card_uid=card_uid,
                            wave=wave_number,
                            kind="self_heal_retry",
                            outcome="retry",
                            failure_signature=sh_eval["failure_signature"],
                            diff_hash=sh_eval["diff_hash"],
                            inverse_diff_hash=sh_eval["inverse_diff_hash"],
                            files=diff_details["changed_paths"],
                            failed_tests=failed_cnt,
                            passed_tests=passed_cnt,
                        )
                        prior_signatures.append(sh_eval["failure_signature"])
                        prev_failed_tests = failed_cnt
                        prev_passed_tests = passed_cnt
                        retries_used += 1
                        extra_retry_prompt = cns_autopilot_kernel.scrub_secrets(verify_fail_reason)[:1200]
                        continue
                    cns_autopilot_kernel.record_wave_history_event(
                        primary_root,
                        epic_id=ep.name,
                        card_id=card.id,
                        card_uid=card_uid,
                        wave=wave_number,
                        kind="wave_outcome",
                        outcome="loss",
                        failure_signature=sh_eval["failure_signature"],
                        diff_hash=sh_eval["diff_hash"],
                        inverse_diff_hash=sh_eval["inverse_diff_hash"],
                        files=diff_details["changed_paths"],
                        failed_tests=failed_cnt,
                        passed_tests=passed_cnt,
                    )
                    hook_denied_reason = f"self_heal_blocked:{sh_eval['gate_decision']}"
                    break

                hook_denied_reason = "missing_or_stale_verify_receipt" if verify_cmd is None else "local_verify_failed"
                break

            # --- Phase 4: CROSS_MODEL_AUDITING (max_verifier_rounds = 2) ---
            verifier_rounds += 1
            _safe_transition(
                "CROSS_MODEL_AUDITING",
                has_non_empty_diff=has_non_empty_diff,
                diff_within_cap=True,
                verify_receipt_fresh=True,
                verifier_rounds=verifier_rounds,
            )
            eff_writer_family = str(card.opt("writer_model_family") or "").strip()
            if not eff_writer_family and resolved_model_family and resolved_model_family != "unknown":
                eff_writer_family = resolved_model_family
            cm_res = _invoke_cross_model_verifier(
                cross_model_verifier,
                primary_root=primary_root,
                worktree_path=worktree_path,
                ep=ep,
                card=card,
                diffstat=diffstat,
                verify_receipt=verify_res,
                round_num=verifier_rounds,
                writer_model_family=eff_writer_family,
            )
            if not cm_res["passed"]:
                if eff_self_heal and retries_used < max_self_heal_retries and verifier_rounds < max_verifier_rounds:
                    cm_fb = cm_res.get("feedback") or cm_res.get("reason") or "cross_model_rejected"
                    sh_eval = cns_autopilot_kernel.evaluate_self_heal_candidate(
                        primary_root,
                        epic_id=ep.name,
                        card_id=card.id,
                        card_uid=card_uid,
                        retries_used=retries_used,
                        max_retries=max_self_heal_retries,
                        max_epic_retries_24h=max_epic_retries_24h,
                        failure_text=cm_fb,
                        prior_signatures=prior_signatures,
                        diff_text=diff_details["diff_text"],
                        files_changed=files_changed,
                        total_loc=total_loc,
                        max_card_files=max_card_files,
                        max_card_loc=max_card_loc,
                        kill_switch_clear=not is_kill_switch_active(primary_root),
                        freeze_clear=not (
                            cns_mandates.is_autopilot_frozen(primary_root)
                            or is_rollback_fence_active(
                                primary_root,
                                card_id=card.id,
                                epic_id=ep.name,
                                card_uid=card_uid,
                            )
                        ),
                    )
                    if sh_eval["allow"]:
                        cns_autopilot_kernel.record_wave_history_event(
                            primary_root,
                            epic_id=ep.name,
                            card_id=card.id,
                            card_uid=card_uid,
                            wave=wave_number,
                            kind="self_heal_retry",
                            outcome="retry",
                            failure_signature=sh_eval["failure_signature"],
                            diff_hash=sh_eval["diff_hash"],
                            inverse_diff_hash=sh_eval["inverse_diff_hash"],
                            files=diff_details["changed_paths"],
                        )
                        prior_signatures.append(sh_eval["failure_signature"])
                        retries_used += 1
                        extra_retry_prompt = cns_autopilot_kernel.scrub_secrets(cm_fb)[:1200]
                        continue

                if eff_consult_before_reject and consult_rounds < eff_max_consult:
                    if is_private:
                        priv_tok = hashlib.sha256(f"{ep.name}:{card.id}:{claim_epoch}".encode("utf-8")).hexdigest()[:12]
                        consult_thread_id = f"consult:private:{priv_tok}:e{claim_epoch}"
                        raw_consult_summary = (
                            f"[consult] [redacted_private_card] (epoch={claim_epoch}, round={consult_rounds + 1}/{eff_max_consult}) "
                            "verifier non-pass ([redacted_private_feedback])"
                        )
                        board_epic_arg = None
                        board_card_arg = None
                    else:
                        consult_thread_id = f"consult:{ep.name}:{card.id}:e{claim_epoch}"
                        raw_consult_summary = (
                            f"[consult] {card_uid} (epoch={claim_epoch}, round={consult_rounds + 1}/{eff_max_consult}) "
                            f"verifier non-pass ({cm_res['reason']}): {cm_res.get('feedback') or ''}"
                        )
                        board_epic_arg = ep.name
                        board_card_arg = card.id
                    consult_summary = cns_autopilot_kernel.scrub_secrets(raw_consult_summary).strip()[:1200]
                    consult_retrying = False
                    try:
                        posted_consult = cns_board.post_message(
                            primary_root,
                            from_agent=agent_name,
                            to="@coordinator",
                            kind="consult",
                            priority="normal",
                            thread_id=consult_thread_id,
                            epic=board_epic_arg,
                            card=board_card_arg,
                            message=consult_summary,
                            update_presence=False,
                            master_policy=master_policy,
                        )
                        consult_rounds += 1
                        _sync_board_boundary(
                            primary_root,
                            repo_config=repo_config,
                            master_policy=master_policy,
                            pull_only=False,
                        )
                        consult_info = {
                            "posted": True,
                            "thread_id": consult_thread_id,
                            "message_id": posted_consult["id"],
                            "rounds": consult_rounds,
                            "wait_seconds": eff_consult_wait,
                            "reply_received": False,
                            "halted_reason": "",
                        }
                        if eff_consult_wait > 0.0:
                            deadline = time.monotonic() + eff_consult_wait
                            last_consult_pull = time.monotonic()
                            while time.monotonic() < deadline:
                                halt_reason = _combined_halt_poll()
                                if halt_reason:
                                    consult_info["halted_reason"] = halt_reason
                                    break
                                if (time.monotonic() - last_consult_pull) >= 5.0:
                                    last_consult_pull = time.monotonic()
                                    _sync_board_boundary(
                                        primary_root,
                                        repo_config=repo_config,
                                        master_policy=master_policy,
                                        pull_only=True,
                                    )
                                board_msgs = cns_board.read_messages(primary_root, limit=100, fence=False)
                                reply_msg = next(
                                    (
                                        m
                                        for m in reversed(board_msgs)
                                        if str(m.get("thread_id") or "") == consult_thread_id
                                        and str(m.get("id") or "") != str(posted_consult["id"])
                                        and str(m.get("from_agent") or "").strip() != agent_name
                                        and str(m.get("trust_tier") or "").strip() in ("local_self", "verified_peer")
                                    ),
                                    None,
                                )
                                if reply_msg is not None:
                                    consult_info["reply_received"] = True
                                    consult_info["reply_id"] = reply_msg.get("id")
                                    consult_info["reply_from"] = reply_msg.get("from_agent")
                                    consult_info["reply_trust_tier"] = reply_msg.get("trust_tier")
                                    if verifier_rounds < max_verifier_rounds:
                                        reply_tier = str(reply_msg.get("trust_tier") or "verified_peer").strip()
                                        reply_author = str(reply_msg.get("from_agent") or "coordinator").strip()
                                        raw_reply = cns_autopilot_kernel.scrub_secrets(
                                            str(reply_msg.get("message") or "")
                                        ).strip()[:1200]
                                        fenced_reply = cns_security.fence_untrusted(
                                            raw_reply,
                                            kind="consult_reply",
                                            author=reply_author,
                                            trust_tier=reply_tier,
                                        )
                                        extra_retry_prompt = (
                                            f"Consult guidance ({reply_author}): {fenced_reply}"
                                        )
                                        consult_retrying = True
                                    break
                                rem = deadline - time.monotonic()
                                if rem <= 0.0:
                                    break
                                time.sleep(min(0.05, rem))
                    except (cns_board.BoardPolicyError, cns_board.BoardPausedError, ValueError) as exc:
                        consult_info = {
                            "posted": False,
                            "thread_id": consult_thread_id,
                            "rounds": consult_rounds,
                            "wait_seconds": eff_consult_wait,
                            "reply_received": False,
                            "error": str(exc),
                        }
                    if consult_retrying:
                        continue

                _safe_transition(
                    "HELD",
                    cross_model_status="fail",
                    verifier_rounds=verifier_rounds,
                    reason=cm_res["reason"],
                )
                rewind_res = archive_and_rewind_failed_run(
                    primary_root,
                    worktree_path,
                    ep.name,
                    card.id,
                    claim_epoch,
                    reason=cm_res["reason"],
                    failure_category="verify_fail",
                )
                epic_mod.release_card(
                    ep,
                    card.id,
                    status="blocked",
                    agent=agent_name,
                    session_id=eff_release_sid,
                    clear_worktree=True,
                    force=True,
                    expected_claim_epoch=claim_epoch,
                    note=f"Autopilot cross-model verifier held ({cm_res['reason']})",
                )
                q_rec_cm = cns_autopilot_kernel.record_card_quarantine_failure(
                    primary_root,
                    epic_root=ep.root,
                    epic_id=ep.name,
                    card_id=card.id,
                    reason=str(cm_res["reason"]),
                    escalation_tier=2,
                    force_until_human=True,
                )
                fuse_cm = cns_autopilot_kernel.record_autopilot_fuse_failure(
                    primary_root,
                    card_uid=card_uid,
                    reason=str(cm_res["reason"]),
                    max_consecutive_failures=max_consecutive_failures,
                )
                loss_cost_cm = _effective_cost_for_ledger()
                ledger.record_outcome(
                    "loss",
                    card_uid=card_uid,
                    card_id=card.id,
                    epic_id=ep.name,
                    summary=f"Cross-model verifier did not pass: {cm_res['reason']}",
                    reason=cm_res["reason"],
                    diffstat=diffstat,
                    runner=runner_spec.name,
                    profile=eff_profile.name,
                    duration_seconds=total_wall_seconds,
                    cost_usd=loss_cost_cm,
                    attempt_epoch=claim_epoch,
                    is_private=is_private,
                )
                _best_effort_release_remote_lease()
                return {
                    "card_uid": card_uid,
                    "card_id": card.id,
                    "epic_id": ep.name,
                    "ok": False,
                    "outcome": "loss",
                    "phase": "HELD",
                    "reason": cm_res["reason"],
                    "escalation_tier": 3 if fuse_cm.get("tripped") else 2,
                    "quarantine": q_rec_cm,
                    "fuse": fuse_cm,
                    "parsed_cost_usd": parsed_cost_usd,
                    "cost_usd": loss_cost_cm,
                    "session_cost_usd": _effective_cost_for_session(),
                    "persona": persona_slug or None,
                    "model_route": eff_route,
                    "consult": consult_info,
                    "auto_spawned": auto_spawn_info,
                    "worktree": str(worktree_path),
                    "branch": branch_name,
                    "diffstat": diffstat,
                    "watchdog": wd_res,
                    "rewind": rewind_res,
                    "run_id": eff_run_id,
                    "run_token": eff_run_token,
                }

            # Cross-model PASS -> DONE or PR_OPENED (read-only zero-diff audits never open code PRs)
            final_phase = "DONE"
            pr_result: dict[str, Any] | None = None
            try:
                if auto_pr_enabled and auto_pr_owner_repo and branch_name and has_non_empty_diff:
                    pr_result = open_guarded_autopilot_pr(
                        primary_root,
                        card=card,
                        epic_id=ep.name,
                        owner_repo=auto_pr_owner_repo,
                        branch=branch_name,
                        base_branch=auto_pr_base_branch,
                        verify_head_fresh=True,
                        cross_model_verifier_pass=True,
                        diff_stats=diffstat,
                        auto_pr_enabled=True,
                        transport_fn=auto_pr_transport_fn,
                        pr_payload_builder=pr_payload_builder,
                        master_policy=master_policy,
                        repo_config=repo_config,
                        dry_run=False,
                        lease_holder=lease_holder,
                        fencing_token=fencing_token,
                        lease_remote=lease_remote,
                        require_remote_lease=lease_require_remote,
                    )
                    if pr_result.get("ok"):
                        final_phase = "PR_OPENED"

                if lease_holder and fencing_token is not None:
                    cns_remote_leases.verify_fencing_token(
                        primary_root,
                        ep.name,
                        card.id,
                        holder=lease_holder,
                        fencing_token=int(fencing_token),
                        remote=lease_remote,
                        remote_enabled=True,
                        raise_on_fail=True,
                    )
                elif lease_require_remote:
                    raise cns_remote_leases.RemoteLeaseStateError(
                        f"Completing {card_uid} requires an active remote lease & fencing token",
                        code="missing_remote_lease",
                    )
            except cns_remote_leases.RemoteLeaseError as lease_exc:
                hook_denied_reason = f"remote_lease_lost:{lease_exc.code}"
                break

            _safe_transition(
                final_phase,
                has_non_empty_diff=has_non_empty_diff,
                readonly_audit_zero_diff=(not can_edit_code and not has_non_empty_diff),
                diff_within_cap=True,
                verify_receipt_fresh=True,
                cross_model_status="pass",
                verifier_rounds=verifier_rounds,
            )
            release_kwargs: dict[str, Any] = {
                "status": "done",
                "agent": agent_name,
                "session_id": eff_release_sid,
                "expected_claim_epoch": claim_epoch,
                "skeptic_by": cm_res.get("auditor_name") or "cross-model-verifier",
                "auditor_model_family": cm_res.get("auditor_model_family") or "cross_model_verifier",
                "skip_cross_model": False,
                "note": f"Autopilot v2 verified & cross-model audited PASS ({final_phase})",
            }
            if branch_name or worktree_path != primary_root:
                release_kwargs["accept_worktree"] = f"Autopilot v2 verified ({card_uid})"
            epic_mod.release_card(ep, card.id, **release_kwargs)
            _best_effort_release_remote_lease()
            cns_autopilot_kernel.record_wave_history_event(
                primary_root,
                epic_id=ep.name,
                card_id=card.id,
                card_uid=card_uid,
                wave=wave_number,
                kind="wave_outcome",
                outcome="win",
                files=diff_details["changed_paths"],
            )
            final_outcome = "win"
            win_v2_cost = _effective_cost_for_ledger()
            cns_autopilot_kernel.record_autopilot_fuse_win(
                primary_root,
                card_uid=card_uid,
                max_consecutive_failures=max_consecutive_failures,
            )
            cns_autopilot_kernel.clear_card_quarantine(
                primary_root,
                card_uid=card_uid,
                reason="verified_win",
                actor="autopilot",
            )
            ledger.record_outcome(
                "win",
                card_uid=card_uid,
                card_id=card.id,
                epic_id=ep.name,
                summary=f"Autopilot v2 verified & audited {runner_spec.name} ({final_phase})",
                reason="verified_and_audited",
                diffstat=diffstat,
                runner=runner_spec.name,
                profile=eff_profile.name,
                duration_seconds=total_wall_seconds,
                cost_usd=win_v2_cost,
                attempt_epoch=claim_epoch,
                is_private=is_private,
            )
            win_tier = 1 if (
                budget_state.get("spend_band") == "amber"
                or (eff_timeout > 0.0 and total_wall_seconds > (eff_timeout * 0.70))
            ) else 0
            return {
                "card_uid": card_uid,
                "card_id": card.id,
                "epic_id": ep.name,
                "ok": True,
                "outcome": "win",
                "phase": final_phase,
                "reason": "verified_and_audited",
                "escalation_tier": win_tier,
                "parsed_cost_usd": parsed_cost_usd,
                "cost_usd": win_v2_cost,
                "session_cost_usd": _effective_cost_for_session(),
                "persona": persona_slug or None,
                "model_route": eff_route,
                "consult": consult_info,
                "auto_spawned": auto_spawn_info,
                "worktree": str(worktree_path),
                "branch": branch_name,
                "diffstat": diffstat,
                "watchdog": wd_res,
                "verify_receipt": verify_res,
                "pr": pr_result,
                "run_id": eff_run_id,
                "run_token": eff_run_token,
                "lease_holder": lease_holder,
                "fencing_token": fencing_token,
                "lease_ref": lease_ref,
                "llm_proxy": active_proxy.stats() if active_proxy is not None else None,
            }

        # Failure, timeout, kill-switch/freeze/epoch halt, or verification refusal -> rewind & record loss.
        fail_reason = locals().get("hook_denied_reason") or wd_res.get("halt_reason") or f"runner_exit_{wd_res.get('exit_code', -1)}"
        fail_cat = "stalled_dirty" if (wd_res.get("halted") or locals().get("hook_denied_reason")) else "verify_fail"
        if not locals().get("hook_denied_reason"):
            chain.run_hook(
                "on_obstacle",
                payload={"reason": fail_reason, "exit_code": wd_res.get("exit_code", -1), "halted": bool(wd_res.get("halted"))},
                context={**hook_ctx, "is_new_launch": False},
            )
        rewind_res = archive_and_rewind_failed_run(
            primary_root,
            worktree_path,
            ep.name,
            card.id,
            claim_epoch,
            reason=fail_reason,
            failure_category=fail_cat,
        )
        epic_mod.release_card(
            ep,
            card.id,
            status="todo",
            agent=agent_name,
            session_id=eff_release_sid,
            clear_worktree=True,
            force=True,
            expected_claim_epoch=claim_epoch,
            note=f"Autopilot failed/halted ({fail_reason}); archived & rewound",
        )
        _safe_transition("REWOUND_TODO", reason=fail_reason)
        q_rec_fail: dict[str, Any] | None = None
        fuse_fail: dict[str, Any] | None = None
        is_tier3_reason = _is_tier3_card_failure_reason(fail_reason)
        if not _is_external_or_systemic_halt_reason(fail_reason):
            q_rec_fail = cns_autopilot_kernel.record_card_quarantine_failure(
                primary_root,
                epic_root=ep.root,
                epic_id=ep.name,
                card_id=card.id,
                reason=fail_reason,
                escalation_tier=3 if is_tier3_reason else 2,
                force_until_human=is_tier3_reason,
            )
            fuse_fail = cns_autopilot_kernel.record_autopilot_fuse_failure(
                primary_root,
                card_uid=card_uid,
                reason=fail_reason,
                max_consecutive_failures=max_consecutive_failures,
            )
        loss_cost_fail = _effective_cost_for_ledger()
        ledger.record_outcome(
            "loss",
            card_uid=card_uid,
            card_id=card.id,
            epic_id=ep.name,
            summary=f"Runner {runner_spec.name} failed/halted: {fail_reason}",
            reason=fail_reason,
            diffstat=diffstat,
            runner=runner_spec.name,
            profile=eff_profile.name,
            duration_seconds=total_wall_seconds,
            cost_usd=loss_cost_fail,
            attempt_epoch=claim_epoch,
            is_private=is_private,
        )
        _best_effort_release_remote_lease()
        fail_tier = 3 if (is_tier3_reason or bool((fuse_fail or {}).get("tripped"))) else 2
        return {
            "card_uid": card_uid,
            "card_id": card.id,
            "epic_id": ep.name,
            "ok": False,
            "outcome": "loss",
            "phase": "REWOUND_TODO",
            "reason": fail_reason,
            "escalation_tier": fail_tier,
            "quarantine": q_rec_fail,
            "fuse": fuse_fail,
            "parsed_cost_usd": parsed_cost_usd,
            "cost_usd": loss_cost_fail,
            "session_cost_usd": _effective_cost_for_session(),
            "worktree": str(worktree_path),
            "branch": branch_name,
            "diffstat": diffstat,
            "watchdog": wd_res,
            "rewind": rewind_res,
            "auto_spawned": auto_spawn_info,
            "run_id": eff_run_id,
            "run_token": eff_run_token,
            "lease_holder": lease_holder,
            "fencing_token": fencing_token,
            "lease_ref": lease_ref,
            "llm_proxy": active_proxy.stats() if active_proxy is not None else None,
        }
    finally:
        _proxy_stack.close()
        _best_effort_release_remote_lease()
        _reconcile_on_exit(final_outcome)


def _resolve_epic_lock_id(epics: Sequence[epic_mod.Epic], epic_path: Path | str | None) -> str | None:
    if epic_path is None:
        return None
    if len(epics) == 1:
        return epics[0].name
    raw = Path(str(epic_path)).expanduser()
    if raw.name in ("_cns", "_eos"):
        raw = raw.parent
    return cns_config.epic_display_name(raw).strip() or None


def dispatch_epic(
    repo_root: Path | str | None = None,
    *,
    epic_path: Path | str | None = None,
    dry_run: bool = False,
    once: bool = True,
    max_workers: int | None = None,
    profile_name: str = cns_autopilot_kernel.DEFAULT_CAPABILITY_PROFILE,
    runner_name: str = "dry-run",
    budget_cap_usd: float | None = None,
    spent_usd: float | None = None,
    card_id: str | None = None,
    timeout_seconds: float = DEFAULT_RUNNER_TIMEOUT_SECONDS,
    grace_seconds: float = DEFAULT_WATCHDOG_GRACE_SECONDS,
    exclude_private: bool = False,
    use_worktree: bool = True,
    module_enabled: bool | None = None,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
    poll_halt_fn: Callable[[], Any] | None = None,
    base_env: Mapping[str, str] | None = None,
    agent_prefix: str = "autopilot-worker",
    strict_v2: bool = False,
    verify_cmd: Sequence[str] | None = None,
    cross_model_verifier: Callable[[dict[str, Any]], Any] | None = None,
    self_heal_enabled: bool | None = None,
    auto_pr_enabled: bool | None = None,
    auto_pr_owner_repo: str | None = None,
    auto_pr_base_branch: str = "main",
    auto_pr_transport_fn: Callable[..., dict[str, Any]] | None = None,
    pr_payload_builder: Callable[..., dict[str, Any]] | None = None,
    wave_number: int = 1,
    heartbeat_interval: float = DEFAULT_HEARTBEAT_SECONDS,
    reported_cost_usd: float | None = None,
    skip_crash_reconcile: bool = False,
    consult_before_reject: bool | None = None,
    consult_wait_seconds: float | None = None,
    max_consult_rounds: int | None = None,
    idle_timeout_seconds: float | None = None,
    repeat_output_threshold: int | None = None,
    repeat_output_window_seconds: float | None = None,
    max_cost_usd: float | None = None,
    max_cards: int | None = None,
    max_wall_minutes: float | None = None,
    session_state: dict[str, Any] | None = None,
    allow_shared_epic: bool = False,
    llm_proxy_enabled: bool | None = None,
    llm_proxy_config: Mapping[str, Any] | None = None,
    use_antigravity_swarm: bool = False,
    swarm_bridge_adapter: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    _from_multi_wave: bool = False,
    _reporting_once: bool | None = None,
    _epic_lock_held: bool = False,
) -> dict[str, Any]:
    """Run one bounded Autopilot dispatch pass through Layer-1/v2 safety gates and local runners."""
    primary_root = _resolve_repo_root(repo_root, epic_path)
    eff_rc = repo_config if repo_config is not None else cns_config.load_repo_config(repo_root=primary_root)
    eff_mp = cns_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)
    epics = _resolve_target_epics(primary_root, epic_path)
    lock_epic_id = _resolve_epic_lock_id(epics, epic_path)
    epic_lock_handle: tuple[int, Path] | None = None
    if not dry_run and not allow_shared_epic and not _epic_lock_held:
        lock_ok, epic_lock_handle, epic_lock_path = cns_autopilot_kernel.acquire_epic_autopilot_lock(
            primary_root,
            epic_id=lock_epic_id,
        )
        if not lock_ok:
            return {
                "ok": False,
                "dry_run": False,
                "once": bool(once),
                "repo_root": str(primary_root),
                "epic_id": lock_epic_id,
                "gate_allowed": False,
                "gate_reason": "deny_autopilot_already_running",
                "lock_path": str(epic_lock_path),
                "allow_shared_epic": False,
                "dispatched": [],
                "claim_errors": [],
            }
    try:
        res = _dispatch_epic_impl(
            primary_root=primary_root,
            epics=epics,
            epic_path=epic_path,
            dry_run=dry_run,
            once=once,
            max_workers=max_workers,
            profile_name=profile_name,
            runner_name=runner_name,
            budget_cap_usd=budget_cap_usd,
            spent_usd=spent_usd,
            card_id=card_id,
            timeout_seconds=timeout_seconds,
            grace_seconds=grace_seconds,
            exclude_private=exclude_private,
            use_worktree=use_worktree,
            module_enabled=module_enabled,
            master_policy=eff_mp,
            repo_config=eff_rc,
            poll_halt_fn=poll_halt_fn,
            base_env=base_env,
            agent_prefix=agent_prefix,
            strict_v2=strict_v2,
            verify_cmd=verify_cmd,
            cross_model_verifier=cross_model_verifier,
            self_heal_enabled=self_heal_enabled,
            auto_pr_enabled=auto_pr_enabled,
            auto_pr_owner_repo=auto_pr_owner_repo,
            auto_pr_base_branch=auto_pr_base_branch,
            auto_pr_transport_fn=auto_pr_transport_fn,
            pr_payload_builder=pr_payload_builder,
            wave_number=wave_number,
            heartbeat_interval=heartbeat_interval,
            reported_cost_usd=reported_cost_usd,
            skip_crash_reconcile=skip_crash_reconcile,
            consult_before_reject=consult_before_reject,
            consult_wait_seconds=consult_wait_seconds,
            max_consult_rounds=max_consult_rounds,
            idle_timeout_seconds=idle_timeout_seconds,
            repeat_output_threshold=repeat_output_threshold,
            repeat_output_window_seconds=repeat_output_window_seconds,
            max_cost_usd=max_cost_usd,
            max_cards=max_cards,
            max_wall_minutes=max_wall_minutes,
            session_state=session_state,
            allow_shared_epic=allow_shared_epic,
            llm_proxy_enabled=llm_proxy_enabled,
            llm_proxy_config=llm_proxy_config,
            use_antigravity_swarm=use_antigravity_swarm,
            swarm_bridge_adapter=swarm_bridge_adapter,
            _from_multi_wave=_from_multi_wave,
            _reporting_once=_reporting_once,
        )
        if not dry_run and not _from_multi_wave:
            post_sync = _sync_board_boundary(
                primary_root,
                repo_config=eff_rc,
                master_policy=eff_mp,
                pull_only=False,
            )
            if post_sync is not None:
                res["board_post_sync"] = post_sync
    finally:
        cns_autopilot_kernel.release_epic_autopilot_lock(epic_lock_handle)
    if not dry_run and not _from_multi_wave:
        try:
            import cns_housekeep as _cns_hk  # noqa: PLC0415

            _cns_hk.maybe_run_trigger(
                primary_root,
                trigger="post_wave",
                apply=True,
                exclude_private=exclude_private,
            )
        except Exception as _hk_exc:  # noqa: BLE001
            res["housekeep_warning"] = str(_hk_exc)
    return res


def _dispatch_epic_impl(
    *,
    primary_root: Path,
    epics: list[epic_mod.Epic],
    epic_path: Path | str | None,
    dry_run: bool,
    once: bool,
    max_workers: int | None,
    profile_name: str,
    runner_name: str,
    budget_cap_usd: float | None,
    spent_usd: float | None,
    card_id: str | None,
    timeout_seconds: float,
    grace_seconds: float,
    exclude_private: bool,
    use_worktree: bool,
    module_enabled: bool | None,
    master_policy: dict[str, Any],
    repo_config: dict[str, Any],
    poll_halt_fn: Callable[[], Any] | None,
    base_env: Mapping[str, str] | None,
    agent_prefix: str,
    strict_v2: bool,
    verify_cmd: Sequence[str] | None,
    cross_model_verifier: Callable[[dict[str, Any]], Any] | None,
    self_heal_enabled: bool | None,
    auto_pr_enabled: bool | None,
    auto_pr_owner_repo: str | None,
    auto_pr_base_branch: str,
    auto_pr_transport_fn: Callable[..., dict[str, Any]] | None,
    pr_payload_builder: Callable[..., dict[str, Any]] | None,
    wave_number: int,
    heartbeat_interval: float,
    reported_cost_usd: float | None,
    skip_crash_reconcile: bool,
    consult_before_reject: bool | None,
    consult_wait_seconds: float | None,
    max_consult_rounds: int | None,
    idle_timeout_seconds: float | None,
    repeat_output_threshold: int | None,
    repeat_output_window_seconds: float | None,
    max_cost_usd: float | None,
    max_cards: int | None,
    max_wall_minutes: float | None,
    session_state: dict[str, Any] | None,
    allow_shared_epic: bool,
    llm_proxy_enabled: bool | None,
    llm_proxy_config: Mapping[str, Any] | None,
    use_antigravity_swarm: bool,
    swarm_bridge_adapter: Callable[[dict[str, Any]], dict[str, Any]] | None,
    _from_multi_wave: bool,
    _reporting_once: bool | None,
) -> dict[str, Any]:
    eff_rc = repo_config
    eff_mp = master_policy
    ap_limits = _load_ap_v2_limits(primary_root, master_policy=eff_mp, repo_config=eff_rc)
    ap_v2_cfg = ap_limits["autopilot_v2"]
    max_consecutive_failures = int(ap_limits.get("max_consecutive_failures") or cns_autopilot_kernel.DEFAULT_MAX_CONSECUTIVE_FAILURES)

    if max_cost_usd is not None:
        if isinstance(max_cost_usd, bool) or not math.isfinite(float(max_cost_usd)) or float(max_cost_usd) < 0.0:
            raise AutopilotDispatchError(f"Invalid max_cost_usd: {max_cost_usd!r}")
    if max_cards is not None:
        if isinstance(max_cards, bool) or not isinstance(max_cards, int) or max_cards < 0:
            raise AutopilotDispatchError(f"Invalid max_cards: {max_cards!r}")
    if max_wall_minutes is not None:
        if isinstance(max_wall_minutes, bool) or not math.isfinite(float(max_wall_minutes)) or float(max_wall_minutes) < 0.0:
            raise AutopilotDispatchError(f"Invalid max_wall_minutes: {max_wall_minutes!r}")

    sess: dict[str, Any] = (
        session_state
        if isinstance(session_state, dict)
        else {
            "session_cost_usd": 0.0,
            "session_cards_dispatched": 0,
            "session_start_monotonic": time.monotonic(),
        }
    )
    sess.setdefault("session_cost_usd", 0.0)
    sess.setdefault("session_cards_dispatched", 0)
    sess.setdefault("session_start_monotonic", time.monotonic())

    reconcile_summary: dict[str, Any] | None = None
    if not dry_run and not skip_crash_reconcile:
        reconcile_summary = reconcile_autopilot_crash_journal(primary_root)

    mod_enabled = _is_module_enabled(
        primary_root,
        repo_config=eff_rc,
        override=module_enabled,
        master_policy=eff_mp,
    )
    profile = cns_autopilot_kernel.load_capability_profile(
        profile_name,
        repo_root=primary_root,
        master_policy=eff_mp,
        repo_config=eff_rc,
        strict_permissions=False,
    )
    eff_use_swarm_bridge = bool(use_antigravity_swarm) or str(runner_name or "").strip().lower() == "antigravity-swarm"
    resolved_runner_name = (
        ("dry-run" if dry_run else "antigravity")
        if str(runner_name or "").strip().lower() == "antigravity-swarm"
        else runner_name
    )
    runner_spec = runners.resolve_runner(resolved_runner_name, repo_root=primary_root)

    ks_active = is_kill_switch_active(primary_root)
    pre_sync: dict[str, Any] | None = None
    if not dry_run:
        pre_sync = _sync_board_boundary(
            primary_root,
            repo_config=eff_rc,
            master_policy=eff_mp,
            pull_only=True,
        )
    paused = is_board_paused(primary_root)
    frozen = cns_mandates.is_autopilot_frozen(primary_root)
    canary_active = cns_mandates.is_canary_active(primary_root)
    cooloff_state = cns_mandates.get_cooloff_state(primary_root)
    eff_auto_pr = (
        bool(ap_v2_cfg.get("auto_pr_enabled", False))
        if auto_pr_enabled is None
        else bool(auto_pr_enabled)
    )
    if bool(cooloff_state.get("cooloff_active")) and str(cooloff_state.get("forced_auto_pr") or "") == "off":
        eff_auto_pr = False

    budget_state = evaluate_budget_state(
        primary_root,
        budget_cap_usd=budget_cap_usd,
        spent_usd=spent_usd,
        master_policy=eff_mp,
        repo_config=eff_rc,
        is_new_launch=True,
        kill_switch_active=ks_active,
    )

    requested_workers = profile.max_workers if max_workers is None else max(1, int(max_workers))
    clamped_workers = min(requested_workers, profile.max_workers)
    if budget_state["downshift_worker"] or canary_active:
        clamped_workers = min(clamped_workers, 1)

    has_git = cns_worktree.resolve_git_common_dir(primary_root) is not None
    requires_isolation = (not dry_run) or (clamped_workers > 1)
    worktree_isolated = bool(use_worktree and has_git) if requires_isolation else bool(use_worktree)

    active_presence = 0
    used_agent_names: set[str] = set()
    try:
        for rec in cns_board.list_presence(primary_root, include_inactive=False):
            if not isinstance(rec, dict):
                continue
            ag_name = str(rec.get("agent") or "").strip()
            if ag_name:
                used_agent_names.add(ag_name)
            if (
                bool(rec.get("managed_by_autopilot", False))
                and str(rec.get("role") or "").strip().lower() != "autopilot"
            ):
                active_presence += 1
    except Exception:  # noqa: BLE001
        active_presence = 0
        used_agent_names = set()
    try:
        res_summary = cns_autopilot_kernel.get_budget_reservation_summary(primary_root)
        active_reserved = int(res_summary.get("active_reservations") or 0)
    except Exception:  # noqa: BLE001
        active_reserved = 0
    active_managed = max(active_presence, active_reserved)
    available_slots = max(0, clamped_workers - active_managed)
    within_cap = active_managed < clamped_workers

    followon_triage = consume_autopilot_followons(
        primary_root,
        epic_path=epic_path,
        target_epic_name=epics[0].name if len(epics) == 1 else None,
        dry_run=dry_run,
        exclude_private=exclude_private,
        module_enabled=mod_enabled,
        master_policy=eff_mp,
        repo_config=eff_rc,
        budget_state=budget_state,
    )
    if (
        not dry_run
        and epic_path is None
        and int(followon_triage.get("promoted_count") or 0) > 0
    ):
        epics = _resolve_target_epics(primary_root, epic_path)

    candidates = _select_ready_candidates(
        epics,
        max_count=max(1, available_slots),
        card_filter=card_id,
        exclude_private=exclude_private,
        repo_root=primary_root,
    ) if available_slots > 0 else []
    if candidates:
        fence_active = all(
            is_rollback_fence_active(
                primary_root,
                card_id=c.id,
                epic_id=ep.name,
                card_uid=f"{ep.name}/{c.id}",
            )
            for ep, c, _ in candidates
        )
    elif len(epics) == 1:
        fence_active = is_rollback_fence_active(
            primary_root,
            card_id=card_id,
            epic_id=epics[0].name,
        )
    else:
        fence_active = is_rollback_fence_active(primary_root, card_id=card_id)

    # Determine required capability for the requested runner / mode.
    is_dry_noop = bool(dry_run and runner_spec.name in ("dry-run", "mock"))
    required_cap = "read_repo" if is_dry_noop else "invoke_local_runner"

    # Evaluate dispatch gate (check first candidate or general preconditions if empty).
    has_candidate = len(candidates) > 0
    q_clear = True
    q_details: dict[str, Any] = {
        "is_triage_inbox": False,
        "auto_dispatch": True,
        "trust_tier": "local_self",
        "human_promoted": False,
    }
    first_persona_ok = True
    first_persona_err = ""
    first_persona: dict[str, Any] | None = None
    first_route: dict[str, Any] = {}
    eff_first_profile = profile

    deadlocked_candidate_found = False
    quarantined_candidate_found = False
    quarantined_target_blocked = False
    quarantine_diagnostics: list[dict[str, Any]] = []
    if has_candidate:
        first_ep, first_card, _first_priv = candidates[0]
        if card_id:
            for c_ep, c_card, _c_priv in candidates:
                is_q, q_info = cns_autopilot_kernel.check_card_quarantine(
                    primary_root,
                    epic_root=c_ep.root,
                    epic_id=c_ep.name,
                    card_id=c_card.id,
                    card_meta=c_card.meta,
                )
                if is_q and isinstance(q_info, Mapping):
                    diag = {
                        "card_uid": f"{c_ep.name}/{c_card.id}",
                        "tier": q_info.get("tier"),
                        "failure_count": q_info.get("failure_count"),
                        "quarantine_until_human": bool(q_info.get("quarantine_until_human", False)),
                        "cooldown_until_utc": q_info.get("cooldown_until_utc"),
                        "last_reason": q_info.get("last_reason"),
                        "status": (
                            "blocked_until_human_unquarantine"
                            if q_info.get("quarantine_until_human")
                            else "cooldown_bypassed_by_explicit_card"
                        ),
                    }
                    quarantine_diagnostics.append(diag)
                    if bool(q_info.get("quarantine_until_human", False)):
                        quarantined_target_blocked = True
        q_clear, q_details = cns_autopilot_kernel.check_card_inbox_quarantine(
            first_card.meta,
            epic_root=first_ep.root,
            repo_root=primary_root,
        )
        first_persona_ok, first_persona_err, first_persona, first_route = _resolve_card_persona_and_route(
            primary_root,
            first_card,
            repo_config=eff_rc,
            is_quarantined=not q_clear,
        )
        eff_first_profile = cns_autopilot_kernel.clamp_profile_for_persona(profile, persona=first_persona)
        cap_ok, cap_reason = cns_autopilot_kernel.check_capability(
            eff_first_profile,
            required_cap,
            target_paths=first_card.lst("owns_paths"),
            repo_config=eff_rc,
            master_policy=eff_mp,
        )
        if cap_ok and not dry_run and has_git:
            wt_cap_ok, wt_cap_reason = cns_autopilot_kernel.check_capability(
                eff_first_profile,
                "spawn_worktree",
                target_paths=first_card.lst("owns_paths"),
                repo_config=eff_rc,
                master_policy=eff_mp,
            )
            if not wt_cap_ok:
                cap_ok, cap_reason = wt_cap_ok, wt_cap_reason
    else:
        if card_id is not None or epic_path is not None:
            for q_ep in epics:
                try:
                    q_cards, _q_errs = epic_mod.load_cards(q_ep)
                except Exception:
                    continue
                for q_card in q_cards.values():
                    if card_id and q_card.id != card_id:
                        continue
                    if q_card.status != "todo":
                        continue
                    allowed_q, info_q = cns_autopilot_kernel.check_card_inbox_quarantine(
                        q_card.meta,
                        epic_root=q_ep.root,
                        repo_root=primary_root,
                    )
                    if not allowed_q:
                        q_clear = False
                        q_details = info_q
                        has_candidate = True
                        break
                if not q_clear:
                    break
            if q_clear and not card_id:
                for q_ep in epics:
                    try:
                        q_cards, _ = epic_mod.load_cards(q_ep)
                    except Exception:
                        continue
                    for q_card in epic_mod.ready_cards(q_cards, repo_root=primary_root):
                        if epic_mod.is_card_claimed(q_card) or bool(q_card.opt("awaiting")):
                            continue
                        try:
                            if cns_mandates.resolve_blocking_decisions(
                                primary_root,
                                q_ep.root,
                                q_card,
                                all_cards=q_cards,
                            ):
                                continue
                        except Exception:
                            continue
                        if _is_card_cyclic_deadlocked(primary_root, q_ep, q_card):
                            deadlocked_candidate_found = True
                            has_candidate = True
                            break
                        is_pq, _pq_info = cns_autopilot_kernel.check_card_quarantine(
                            primary_root,
                            epic_root=q_ep.root,
                            epic_id=q_ep.name,
                            card_id=q_card.id,
                            card_meta=q_card.meta,
                        )
                        if is_pq:
                            quarantined_candidate_found = True
                            has_candidate = True
                            break
                    if deadlocked_candidate_found or quarantined_candidate_found:
                        break
        cap_ok, cap_reason = cns_autopilot_kernel.check_capability(
            profile,
            required_cap,
            repo_config=eff_rc,
            master_policy=eff_mp,
        )

    target_epic_for_gate = (
        candidates[0][0].name
        if candidates
        else (epics[0].name if epics else None)
    )
    topo_info = cns_control_loops.detect_active_topology(
        primary_root,
        autopilot_enabled=mod_enabled,
        target_epic=target_epic_for_gate,
    )
    eff_topology = str(topo_info.get("topology") or "autopilot_reflex")
    target_has_active_swarm, autopilot_supervises_target = cns_control_loops.resolve_target_swarm_supervision(
        topo_info,
        target_epic=target_epic_for_gate,
        autopilot_enabled=mod_enabled,
    )
    target_cid_for_gate = candidates[0][1].id if candidates else card_id
    target_cuid_for_gate = (
        f"{target_epic_for_gate}/{target_cid_for_gate}"
        if target_epic_for_gate and target_cid_for_gate and "/" not in str(target_cid_for_gate)
        else target_cid_for_gate
    )
    target_swarm_post_verify = False
    if target_epic_for_gate:
        te_cf = target_epic_for_gate.casefold()
        target_swarm_post_verify = any(
            str(sw.get("epic") or "").casefold() == te_cf and bool(sw.get("post_verify"))
            for sw in (topo_info.get("active_swarms") or ())
        ) or cns_control_loops._check_epic_post_verify_on_disk(primary_root, target_epic_for_gate)
    cyclic_loop_detected = bool(deadlocked_candidate_found)
    if target_cid_for_gate and not cyclic_loop_detected:
        cycle_hist = cns_control_loops.collect_dispatch_cycle_history(
            primary_root,
            card_id=target_cid_for_gate,
            epic_id=target_epic_for_gate,
            card_uid=target_cuid_for_gate,
        )
        cyclic_loop_detected = bool(
            cns_control_loops.detect_cyclic_dispatch_deadlock(
                cycle_hist,
                card_id=target_cid_for_gate,
                epic_id=target_epic_for_gate,
                card_uid=target_cuid_for_gate,
            ).get("cyclic_loop_detected")
        )

    gate_allowed, gate_reason = cns_autopilot_kernel.evaluate_autopilot_dispatch_gate(
        module_enabled=mod_enabled,
        board_paused=paused,
        kill_switch_active=ks_active,
        budget_allows_launch=budget_state["allows_launch"],
        card_ready_unclaimed=has_candidate,
        worktree_isolated=worktree_isolated,
        within_concurrency_cap=within_cap,
        profile_allows_card=cap_ok,
        inbox_quarantine_clear=q_clear,
        is_triage_inbox=bool(q_details.get("is_triage_inbox", False)),
        card_auto_dispatch=bool(q_details.get("auto_dispatch", True)),
        trust_tier=str(q_details.get("trust_tier") or "local_self"),
        human_promoted=bool(q_details.get("human_promoted", False)),
        topology=eff_topology,
        actor="autopilot",
        target_swarm_post_verify=target_swarm_post_verify,
        cyclic_loop_detected=cyclic_loop_detected,
        watcher_active=True,
        target_has_active_swarm=target_has_active_swarm,
        autopilot_supervises_target=autopilot_supervises_target,
    )
    blocking_decisions: list[str] = []
    if gate_reason == "deny_card_not_ready_or_claimed" and card_id:
        for b_ep in epics:
            try:
                b_cards, _ = epic_mod.load_cards(b_ep)
            except Exception:
                continue
            target_b_card = b_cards.get(card_id)
            if target_b_card is not None:
                try:
                    blocking_decisions = cns_mandates.resolve_blocking_decisions(
                        primary_root,
                        b_ep.root,
                        target_b_card,
                        all_cards=b_cards,
                    )
                except Exception:
                    blocking_decisions = []
                if blocking_decisions:
                    gate_reason = "deny_blocking_decision"
                    break
                if bool(target_b_card.opt("awaiting")):
                    gate_reason = "deny_awaiting_human"
                    break
    fuse_state = cns_autopilot_kernel.load_autopilot_fuse_state(
        primary_root,
        max_consecutive_failures=max_consecutive_failures,
    )
    active_quarantined_rows = cns_autopilot_kernel.list_active_quarantined_cards(primary_root)
    active_quarantined_uids = [str(r.get("card_uid") or "") for r in active_quarantined_rows if r.get("card_uid")]

    if gate_allowed and not first_persona_ok:
        gate_allowed = False
        gate_reason = first_persona_err or "deny_unknown_persona"
    elif gate_allowed and frozen:
        gate_allowed = False
        gate_reason = "deny_autopilot_frozen"
    elif gate_allowed and fuse_state.get("tripped"):
        gate_allowed = False
        gate_reason = "deny_consecutive_epic_failures_exceeded"
    elif gate_allowed and fence_active:
        gate_allowed = False
        gate_reason = "deny_rollback_fence_active"
    elif gate_allowed and (quarantined_target_blocked or (not candidates and quarantined_candidate_found)):
        gate_allowed = False
        gate_reason = "deny_card_quarantined"

    sess_cap_code, sess_cap_msg = _check_session_caps_exceeded(
        sess,
        max_cost_usd=max_cost_usd,
        max_cards=max_cards,
        max_wall_minutes=max_wall_minutes,
    )
    if gate_allowed and sess_cap_code is not None:
        gate_allowed = False
        gate_reason = f"deny_{sess_cap_code}"

    chain = cns_autopilot_kernel.MiddlewareChain(
        primary_root,
        profile=eff_first_profile,
        master_policy=eff_mp,
        repo_config=eff_rc,
        base_env=base_env,
    )
    ctx_mw = cns_autopilot_kernel.StartupContextMiddleware(primary_root, exclude_private=exclude_private)
    ledger = cns_autopilot_kernel.ResultsLedger(primary_root)

    base_summary: dict[str, Any] = {
        "ok": False,
        "dry_run": bool(dry_run),
        "once": bool(once),
        "repo_root": str(primary_root),
        "module_enabled": mod_enabled,
        "profile": eff_first_profile.to_dict(),
        "runner": runner_spec.to_dict(),
        "requested_max_workers": requested_workers,
        "clamped_max_workers": clamped_workers,
        "budget": {
            **budget_state,
            "session_cost_usd": round(float(sess.get("session_cost_usd") or 0.0), 6),
            "session_cap_usd": round(float(max_cost_usd), 6) if max_cost_usd is not None else None,
        },
        "gate_allowed": gate_allowed,
        "gate_reason": gate_reason,
        "capability_reason": cap_reason,
        "worktree_isolated": worktree_isolated,
        "canary_active": canary_active,
        "cooloff_active": bool(cooloff_state.get("cooloff_active")),
        "autopilot_frozen": frozen,
        "rollback_fence_active": fence_active,
        "control_loop_topology": eff_topology,
        "target_has_active_swarm": target_has_active_swarm,
        "autopilot_supervises_target": autopilot_supervises_target,
        "target_swarm_post_verify": target_swarm_post_verify,
        "cyclic_loop_detected": cyclic_loop_detected,
        "blocking_decisions": blocking_decisions,
        "crash_reconcile": reconcile_summary,
        "allow_shared_epic": bool(allow_shared_epic),
        "board_pre_sync": pre_sync,
        "wave_number": int(wave_number),
        "candidate_cards": [f"{ep.name}/{c.id}" for ep, c, _ in candidates],
        "followons": followon_triage,
        "dispatched": [],
        "claim_errors": [],
        "quarantined_cards": active_quarantined_uids,
        "quarantine_diagnostics": quarantine_diagnostics,
        "fuse": fuse_state,
        "session": {
            "session_cost_usd": round(float(sess.get("session_cost_usd") or 0.0), 6),
            "session_cards_dispatched": int(sess.get("session_cards_dispatched") or 0),
            "session_wall_minutes": round(max(0.0, (time.monotonic() - float(sess.get("session_start_monotonic") or time.monotonic())) / 60.0), 4),
            "max_cost_usd": max_cost_usd,
            "max_cards": max_cards,
            "max_wall_minutes": max_wall_minutes,
            "cap_reached": sess_cap_code,
            "cap_summary": sess_cap_msg or None,
        },
    }

    if not gate_allowed:
        base_summary["ok"] = (gate_reason == "deny_card_not_ready_or_claimed" and not card_id)
        if not dry_run:
            if gate_reason in ("deny_consecutive_epic_failures_exceeded", "deny_kill_switch_active", "deny_autopilot_frozen"):
                _emergency_halt_active_workers_and_rewind(primary_root, grace_seconds=grace_seconds)
            _emit_dispatch_outcome_status_report(
                primary_root,
                epics=epics,
                epic_path=epic_path,
                repo_config=eff_rc,
                master_policy=eff_mp,
                summary=base_summary,
                runner_name=runner_spec.name,
                profile_name=eff_first_profile.name,
                once=(once if _reporting_once is None else _reporting_once),
                exclude_private=exclude_private,
                from_multi_wave=_from_multi_wave,
                tier3_halt_reason=(
                    "consecutive_epic_failures_exceeded"
                    if gate_reason == "deny_consecutive_epic_failures_exceeded"
                    else (sess_cap_code if sess_cap_code is not None else None)
                ),
            )
        return base_summary

    wakeup_dec = chain.run_hook(
        "on_wakeup",
        payload={"runner": runner_spec.name, "candidates": base_summary["candidate_cards"]},
        context={
            "spend_band": budget_state["spend_band"],
            "is_kill_switch_active": ks_active,
            "hard_cap_breached": budget_state["hard_cap_breached"],
            "is_new_launch": True,
        },
    )
    if not wakeup_dec.allow:
        base_summary["gate_allowed"] = False
        base_summary["gate_reason"] = wakeup_dec.reason
        if not dry_run:
            _emit_dispatch_outcome_status_report(
                primary_root,
                epics=epics,
                epic_path=epic_path,
                repo_config=eff_rc,
                master_policy=eff_mp,
                summary=base_summary,
                runner_name=runner_spec.name,
                profile_name=eff_first_profile.name,
                once=(once if _reporting_once is None else _reporting_once),
                exclude_private=exclude_private,
                from_multi_wave=_from_multi_wave,
            )
        return base_summary

    if dry_run:
        previews: list[dict[str, Any]] = []
        for ep, card, is_priv in candidates:
            card_uid = f"{ep.name}/{card.id}"
            p_ok_d, p_err_d, p_spec_d, route_d = _resolve_card_persona_and_route(
                primary_root,
                card,
                repo_config=eff_rc,
                is_quarantined=False,
            )
            if not p_ok_d:
                base_summary["gate_allowed"] = False
                base_summary["gate_reason"] = p_err_d
                return base_summary
            ac_dict = _build_active_card_context(
                ep,
                card,
                is_private=is_priv,
                status_override="todo",
                eff_persona=p_spec_d,
            )
            ae_dict = _build_active_epic_context(primary_root, ep)
            ctx_pkt = ctx_mw.build_context(
                active_card=ac_dict,
                active_epic=ae_dict,
                ledger=ledger,
                exclude_private=exclude_private,
            )
            previews.append(
                {
                    "card_uid": card_uid,
                    "card_id": card.id,
                    "epic_id": ep.name,
                    "is_private": is_priv,
                    "persona": p_spec_d["slug"] if p_spec_d else None,
                    "model_route": route_d,
                    "outcome": "dry_run_preview",
                    "startup_context_chars": ctx_pkt["char_count"],
                    "methodology_recommendations": list(ctx_pkt.get("methodology_recommendations") or [])[:3],
                    "cognitive_methodology_trigger": ctx_pkt.get("cognitive_methodology_trigger"),
                }
            )
        base_summary["ok"] = True
        base_summary["dispatched"] = previews
        return base_summary

    # Filter eligible candidates before reserving atomic budget slots under autopilot_dispatch_lock.
    eligible_candidates: list[tuple[epic_mod.Epic, epic_mod.Card, bool, dict[str, Any] | None, cns_autopilot_kernel.CapabilityProfile, dict[str, Any]]] = []
    first_reject_reason = ""
    for ep, card, is_priv in candidates[:available_slots]:
        if bool(card.opt("awaiting")):
            continue
        q_ok_loop, _q_info_loop = cns_autopilot_kernel.check_card_inbox_quarantine(
            card.meta,
            epic_root=ep.root,
            repo_root=primary_root,
        )
        if not q_ok_loop:
            continue
        p_ok_loop, p_err_loop, p_spec_loop, route_loop = _resolve_card_persona_and_route(
            primary_root,
            card,
            repo_config=eff_rc,
            is_quarantined=not q_ok_loop,
        )
        if not p_ok_loop:
            if not first_reject_reason:
                first_reject_reason = p_err_loop
            continue
        cand_profile = cns_autopilot_kernel.clamp_profile_for_persona(profile, persona=p_spec_loop)
        card_ok, _c_reason = cns_autopilot_kernel.check_capability(
            cand_profile,
            required_cap,
            target_paths=card.lst("owns_paths"),
            repo_config=eff_rc,
            master_policy=eff_mp,
        )
        if not card_ok:
            continue
        cand_uid = f"{ep.name}/{card.id}"
        if is_rollback_fence_active(primary_root, card_id=card.id, epic_id=ep.name, card_uid=cand_uid):
            continue
        if cns_control_loops._check_epic_post_verify_on_disk(primary_root, ep.name):
            continue
        cand_has_sw, cand_ap_sup = cns_control_loops.resolve_target_swarm_supervision(
            topo_info,
            target_epic=ep.name,
            autopilot_enabled=mod_enabled,
        )
        if (
            cns_control_loops.evaluate_control_loop_authority_gate(
                topology=eff_topology,
                actor="autopilot",
                item_quarantined=False,
                target_swarm_post_verify=False,
                cyclic_loop_detected=False,
                watcher_active=True,
                target_has_active_swarm=cand_has_sw,
                autopilot_supervises_target=cand_ap_sup,
            )
            != "allow_dispatch"
        ):
            continue
        cand_hist = cns_control_loops.collect_dispatch_cycle_history(
            primary_root,
            card_id=card.id,
            epic_id=ep.name,
            card_uid=cand_uid,
        )
        if cns_control_loops.detect_cyclic_dispatch_deadlock(
            cand_hist,
            card_id=card.id,
            epic_id=ep.name,
            card_uid=cand_uid,
        ).get("cyclic_loop_detected"):
            continue
        eligible_candidates.append((ep, card, is_priv, p_spec_loop, cand_profile, route_loop))

    if not eligible_candidates:
        base_summary["gate_allowed"] = False
        base_summary["gate_reason"] = first_reject_reason or "deny_no_eligible_candidates"
        if not dry_run:
            _emit_dispatch_outcome_status_report(
                primary_root,
                epics=epics,
                epic_path=epic_path,
                repo_config=eff_rc,
                master_policy=eff_mp,
                summary=base_summary,
                runner_name=runner_spec.name,
                profile_name=eff_first_profile.name,
                once=(once if _reporting_once is None else _reporting_once),
                exclude_private=exclude_private,
                from_multi_wave=_from_multi_wave,
            )
        return base_summary

    # Re-check session caps and clamp candidate count right BEFORE slot reservation.
    sess_cap_pre, sess_msg_pre = _check_session_caps_exceeded(
        sess,
        max_cost_usd=max_cost_usd,
        max_cards=max_cards,
        max_wall_minutes=max_wall_minutes,
    )
    if sess_cap_pre is not None:
        base_summary["gate_allowed"] = False
        base_summary["gate_reason"] = f"deny_{sess_cap_pre}"
        base_summary["session"]["cap_reached"] = sess_cap_pre
        base_summary["session"]["cap_summary"] = sess_msg_pre
        _emit_dispatch_outcome_status_report(
            primary_root,
            epics=epics,
            epic_path=epic_path,
            repo_config=eff_rc,
            master_policy=eff_mp,
            summary=base_summary,
            runner_name=runner_spec.name,
            profile_name=eff_first_profile.name,
            once=(once if _reporting_once is None else _reporting_once),
            exclude_private=exclude_private,
            from_multi_wave=_from_multi_wave,
            tier3_halt_reason=sess_cap_pre,
        )
        return base_summary

    if max_cards is not None:
        rem_cards = max(0, int(max_cards) - int(sess.get("session_cards_dispatched") or 0))
        eligible_candidates = eligible_candidates[:rem_cards]
    if max_cost_usd is not None and len(eligible_candidates) > 1:
        rem_usd = max(0.0, float(max_cost_usd) - float(sess.get("session_cost_usd") or 0.0))
        per_slot_usd = max(0.01, float(ap_limits["default_run_reservation_usd"]))
        max_affordable = max(1, int(rem_usd // per_slot_usd))
        eligible_candidates = eligible_candidates[:max_affordable]

    try:
        initial_mandate_epoch = cns_mandates.get_mandate_epoch(primary_root)
    except Exception:  # noqa: BLE001
        initial_mandate_epoch = 1

    cand_payloads: list[dict[str, Any]] = []
    pre_tokens: list[str] = []
    for ep, card, _is_priv, _p_spec, _c_prof, _c_route in eligible_candidates:
        rtok = uuid.uuid4().hex
        pre_tokens.append(rtok)
        cand_payloads.append(
            {
                "card_uid": f"{ep.name}/{card.id}",
                "epic_id": ep.name,
                "card_id": card.id,
                "runner": runner_spec.name,
                "run_token": rtok,
            }
        )

    res_pack = cns_autopilot_kernel.reserve_dispatch_slots(
        primary_root,
        candidates=cand_payloads,
        cap_usd=float(budget_state["cap_usd"]),
        base_spent_usd=float(budget_state["base_spent_usd"]),
        reservation_usd=ap_limits["default_run_reservation_usd"],
        max_invocations_per_hour=ap_limits["max_runner_invocations_per_hour"],
        max_wall_minutes_per_hour=ap_limits["max_runner_wall_minutes_per_hour"],
        hourly_cap_usd=budget_state["hourly_cap_usd"],
        max_active_workers=clamped_workers,
        dry_run=False,
    )
    reserved_slots = list(res_pack.get("reserved") or [])
    if not res_pack["allowed"] or not reserved_slots:
        base_summary["gate_allowed"] = False
        base_summary["gate_reason"] = f"deny_{res_pack['reason']}"
        base_summary["budget"] = evaluate_budget_state(
            primary_root,
            budget_cap_usd=budget_cap_usd,
            spent_usd=spent_usd,
            master_policy=eff_mp,
            repo_config=eff_rc,
            is_new_launch=True,
            kill_switch_active=ks_active,
        )
        if not dry_run:
            _emit_dispatch_outcome_status_report(
                primary_root,
                epics=epics,
                epic_path=epic_path,
                repo_config=eff_rc,
                master_policy=eff_mp,
                summary=base_summary,
                runner_name=runner_spec.name,
                profile_name=eff_first_profile.name,
                once=(once if _reporting_once is None else _reporting_once),
                exclude_private=exclude_private,
                from_multi_wave=_from_multi_wave,
            )
        return base_summary

    # Sequential claim & worktree spawn to eliminate epic_lock contention and cross-lock risk.
    try:
        for rec in cns_board.list_presence(primary_root, include_inactive=False):
            if isinstance(rec, dict):
                ag_name = str(rec.get("agent") or "").strip()
                if ag_name:
                    used_agent_names.add(ag_name)
    except Exception:  # noqa: BLE001
        pass

    lease_cfg = cns_remote_leases.load_remote_lease_config(
        primary_root,
        cfg=eff_rc,
        master_policy=eff_mp,
    )
    lease_enabled_eff = bool(lease_cfg.get("remote_enabled") or lease_cfg.get("require_remote_lease"))
    require_remote_lease = bool(lease_cfg.get("require_remote_lease", False))
    fail_closed_offline = bool(
        (require_remote_lease and not lease_cfg.get("fail_open_when_offline", False))
        or lease_cfg.get("fail_open_locked_false", False)
    )
    lease_remote = str(lease_cfg.get("remote") or "origin")
    lease_ttl = int(lease_cfg.get("ttl_seconds") or cns_remote_leases.DEFAULT_LEASE_TTL_SECONDS)
    if cns_config.is_multi_user_mode(eff_rc):
        try:
            _loc_ident = cns_config.resolve_local_identity(primary_root, eff_rc)
            _holder_base = str(_loc_ident.get("handle") or "").strip()
        except Exception:  # noqa: BLE001
            _holder_base = ""
        if not _holder_base:
            _holder_base = str(os.environ.get("USER") or "user").strip() or "user"
    else:
        _host = os.uname().nodename if hasattr(os, "uname") else "local"
        _holder_base = f"{_host}:{os.getpid()}"

    wave_supervisor_run_id = f"ap-swarm-{uuid.uuid4().hex[:12]}" if eff_use_swarm_bridge else None
    claim_errors: list[dict[str, Any]] = []
    skipped_claim_uids: set[str] = set()
    claimed_jobs: list[dict[str, Any]] = []
    claimed_candidate_count = 0
    offline_gate_denied = False
    for idx, (ep, card, is_priv, cand_persona, cand_profile, cand_route) in enumerate(eligible_candidates):
        if idx >= len(reserved_slots):
            break
        claimed_candidate_count = idx + 1
        res_obj = reserved_slots[idx]
        res_id = str(res_obj["reservation_id"])
        run_token = str(res_obj.get("run_token") or pre_tokens[idx])
        worker_prefix = str(cand_persona["slug"]) if cand_persona is not None else agent_prefix
        slot = 1
        while f"{worker_prefix}-{slot}" in used_agent_names:
            slot += 1
        worker_agent = f"{worker_prefix}-{slot}"
        used_agent_names.add(worker_agent)
        next_epoch = epic_mod.card_claim_epoch(card) + 1
        worker_session_id = f"autopilot-{os.getpid()}-{ep.name}-{card.id}-e{next_epoch}-{secrets.token_hex(3)}"
        card_uid = f"{ep.name}/{card.id}"

        # Phase 0: Acquire Remote Git CAS Lease BEFORE local claim_card (zero locks held).
        lease_holder: str | None = None
        fencing_token: int | None = None
        lease_ref: str | None = None
        if lease_enabled_eff:
            cand_holder = f"{_holder_base}:{worker_agent}"
            try:
                lease_res = cns_remote_leases.acquire_remote_lease(
                    primary_root,
                    ep.name,
                    card.id,
                    holder=cand_holder,
                    ttl_seconds=lease_ttl,
                    remote=lease_remote,
                    remote_enabled=True,
                )
                lease_holder = cand_holder
                fencing_token = int(lease_res["fencing_token"])
                lease_ref = str(lease_res["ref"])
            except cns_remote_leases.LeaseConflictError as exc:
                skipped_claim_uids.add(card_uid)
                claim_errors.append(
                    {
                        "card_uid": card_uid,
                        "card_id": card.id,
                        "epic_id": ep.name,
                        "stage": "remote_lease_acquire",
                        "reason": "remote_lease_conflict",
                        "error_type": type(exc).__name__,
                        "error": cns_autopilot_kernel.scrub_secrets(str(exc))[:240],
                    }
                )
                cns_autopilot_kernel.reconcile_budget_reservation(
                    primary_root,
                    res_id,
                    actual_cost_usd=0.0,
                    wall_seconds=0.0,
                    runner=runner_spec.name,
                    card_uid=card_uid,
                    actor=worker_agent,
                    session_id=worker_session_id,
                    attempt_outcome="remote_lease_conflict",
                    record_usage=False,
                )
                continue
            except cns_remote_leases.RemoteLeaseOfflineError as exc:
                if fail_closed_offline:
                    claim_errors.append(
                        {
                            "card_uid": card_uid,
                            "card_id": card.id,
                            "epic_id": ep.name,
                            "stage": "remote_lease_acquire",
                            "reason": "deny_remote_lease_offline",
                            "error_type": type(exc).__name__,
                            "error": cns_autopilot_kernel.scrub_secrets(str(exc))[:240],
                        }
                    )
                    cns_autopilot_kernel.reconcile_budget_reservation(
                        primary_root,
                        res_id,
                        actual_cost_usd=0.0,
                        wall_seconds=0.0,
                        runner=runner_spec.name,
                        card_uid=card_uid,
                        actor=worker_agent,
                        session_id=worker_session_id,
                        attempt_outcome="deny_remote_lease_offline",
                        record_usage=False,
                    )
                    offline_gate_denied = True
                    break
                warnings.warn(
                    f"[autopilot] Remote CAS lease offline for {card_uid}; proceeding local-only ({exc})",
                    UserWarning,
                    stacklevel=2,
                )

        def _compensate_remote_lease() -> None:
            if lease_holder and fencing_token is not None:
                try:
                    cns_remote_leases.release_remote_lease(
                        primary_root,
                        ep.name,
                        card.id,
                        holder=lease_holder,
                        fencing_token=int(fencing_token),
                        remote=lease_remote,
                        remote_enabled=True,
                    )
                except Exception:  # noqa: BLE001
                    pass

        # Phase 1: Claim card & spawn worktree; distinguish benign claim races from real errors.
        try:
            _claim_card_with_skipped_precedence(
                primary_root,
                ep,
                card,
                worker_agent=worker_agent,
                worker_session_id=worker_session_id,
                note=f"Autopilot dispatch ({cand_profile.name}/{runner_spec.name})",
                has_git=has_git,
                skipped_uids=skipped_claim_uids,
                repo_config=eff_rc,
            )
        except (
            epic_mod.CardClaimedError,
            epic_mod.StaleClaimEpochError,
            epic_mod.QueuePrecedenceError,
            epic_mod.ForkedSessionError,
        ):
            _compensate_remote_lease()
            cns_autopilot_kernel.reconcile_budget_reservation(
                primary_root,
                res_id,
                actual_cost_usd=0.0,
                wall_seconds=0.0,
                runner=runner_spec.name,
                card_uid=card_uid,
                actor=worker_agent,
                session_id=worker_session_id,
                attempt_outcome="released_claim_race",
                record_usage=False,
            )
            continue
        except Exception as exc:  # noqa: BLE001
            _compensate_remote_lease()
            skipped_claim_uids.add(card_uid)
            claim_errors.append(
                {
                    "card_uid": card_uid,
                    "card_id": card.id,
                    "epic_id": ep.name,
                    "stage": "claim_card",
                    "error_type": type(exc).__name__,
                    "error": cns_autopilot_kernel.scrub_secrets(str(exc))[:240],
                    "compensated": bool(lease_holder),
                }
            )
            cns_autopilot_kernel.reconcile_budget_reservation(
                primary_root,
                res_id,
                actual_cost_usd=0.0,
                wall_seconds=0.0,
                runner=runner_spec.name,
                card_uid=card_uid,
                actor=worker_agent,
                session_id=worker_session_id,
                attempt_outcome="claim_error",
                record_usage=False,
            )
            continue

        # Phase 2: Post-claim metadata reload & journal entry; compensate claim/worktree on any failure.
        claimed_card = None
        claim_epoch = next_epoch
        actual_claim_sid = worker_session_id
        wt_path = primary_root
        try:
            refreshed_cards, _ = epic_mod.load_cards(ep)
            claimed_card = refreshed_cards[card.id]
            claim_epoch = epic_mod.card_claim_epoch(claimed_card)
            actual_claim_sid = str(
                claimed_card.opt("claimed_session_id")
                or claimed_card.opt("session_id")
                or worker_session_id
            ).strip()
            wt_raw = claimed_card.opt("worktree")
            wt_path = epic_mod.card_worktree_path(ep, wt_raw) if wt_raw else primary_root
            j_entry = cns_autopilot_kernel.create_journal_entry(
                primary_root,
                run_token=run_token,
                card_uid=card_uid,
                epic_id=ep.name,
                epic_root=str(ep.root),
                card_id=card.id,
                claim_epoch=claim_epoch,
                agent=worker_agent,
                session_id=worker_session_id,
                worktree=str(wt_path),
                branch=claimed_card.opt("branch"),
                reservation_id=res_id,
                mandate_epoch=initial_mandate_epoch,
                owner_pid=os.getpid(),
                lease_holder=lease_holder,
                fencing_token=fencing_token,
                lease_ref=lease_ref,
            )
            if wave_supervisor_run_id is not None:
                swarm_bridge.register_supervised_swarm_presence(
                    primary_root,
                    supervisor_agent=worker_agent,
                    supervisor_run_id=wave_supervisor_run_id,
                    epic_id=ep.name,
                    wave_card_ids=(card.id,),
                    owns_paths=card.lst("owns_paths"),
                    max_workers=clamped_workers,
                    status="active",
                    role_override="worker",
                    session_id_override=worker_session_id,
                )
        except Exception as exc:  # noqa: BLE001
            _compensate_remote_lease()
            skipped_claim_uids.add(card_uid)
            comp_wt = wt_path
            comp_epoch = claim_epoch
            comp_sid = actual_claim_sid
            if claimed_card is None:
                try:
                    c_path = epic_mod._confined_card_path(ep, card.id, require_on_disk=True)
                    if c_path is not None:
                        c_parsed = epic_mod.parse_card(c_path)
                        if not c_parsed.error:
                            comp_epoch = epic_mod.card_claim_epoch(c_parsed)
                            comp_sid = str(
                                c_parsed.opt("claimed_session_id")
                                or c_parsed.opt("session_id")
                                or worker_session_id
                            ).strip()
                            raw_wt = c_parsed.opt("worktree")
                            if raw_wt:
                                comp_wt = epic_mod.card_worktree_path(ep, raw_wt)
                except Exception:  # noqa: BLE001
                    pass
            rewind_ok = False
            release_ok = False
            comp_err = ""
            try:
                rewind_res = archive_and_rewind_failed_run(
                    primary_root,
                    comp_wt,
                    ep.name,
                    card.id,
                    comp_epoch,
                    reason=f"post_claim_error:{type(exc).__name__}",
                    failure_category="stalled_dirty",
                )
                rewind_ok = bool(rewind_res.get("ok"))
            except Exception as rw_exc:  # noqa: BLE001
                comp_err = f"rewind:{type(rw_exc).__name__}:{rw_exc}"
            try:
                epic_mod.release_card(
                    ep,
                    card.id,
                    status="todo",
                    agent=worker_agent,
                    session_id=comp_sid,
                    clear_worktree=True,
                    force=True,
                    expected_claim_epoch=comp_epoch if claimed_card is not None else None,
                    note=f"Autopilot post-claim rollback ({type(exc).__name__})",
                )
                release_ok = True
            except Exception as rel_exc:  # noqa: BLE001
                rel_msg = f"release:{type(rel_exc).__name__}:{rel_exc}"
                comp_err = f"{comp_err}; {rel_msg}".strip("; ")
            claim_errors.append(
                {
                    "card_uid": card_uid,
                    "card_id": card.id,
                    "epic_id": ep.name,
                    "stage": "post_claim_journal",
                    "error_type": type(exc).__name__,
                    "error": cns_autopilot_kernel.scrub_secrets(str(exc))[:240],
                    "compensated": bool(release_ok),
                    "rewound": bool(rewind_ok),
                    **({"compensation_error": cns_autopilot_kernel.scrub_secrets(comp_err)[:240]} if comp_err else {}),
                }
            )
            cns_autopilot_kernel.reconcile_budget_reservation(
                primary_root,
                res_id,
                actual_cost_usd=0.0,
                wall_seconds=0.0,
                runner=runner_spec.name,
                card_uid=card_uid,
                actor=worker_agent,
                session_id=worker_session_id,
                attempt_outcome="post_claim_error",
                record_usage=False,
            )
            continue
        claimed_jobs.append(
            {
                "ep": ep,
                "card": claimed_card,
                "claim_epoch": claim_epoch,
                "worktree_path": wt_path,
                "branch_name": claimed_card.opt("branch"),
                "is_private": is_priv,
                "agent_name": worker_agent,
                "session_id": worker_session_id,
                "release_session_id": actual_claim_sid,
                "run_id": j_entry["run_id"],
                "run_token": run_token,
                "reservation_id": res_id,
                "persona_spec": cand_persona,
                "profile": cand_profile,
                "model_route": cand_route,
                "lease_holder": lease_holder,
                "fencing_token": fencing_token,
                "lease_ref": lease_ref,
                "lease_remote": lease_remote,
                "lease_ttl_seconds": lease_ttl,
                "lease_require_remote": fail_closed_offline,
            }
        )

    for unused_res in reserved_slots[claimed_candidate_count:]:
        cns_autopilot_kernel.reconcile_budget_reservation(
            primary_root,
            str(unused_res["reservation_id"]),
            actual_cost_usd=0.0,
            wall_seconds=0.0,
            runner=runner_spec.name,
            attempt_outcome="unused_slot",
            record_usage=False,
        )

    if offline_gate_denied and not claimed_jobs:
        base_summary["gate_allowed"] = False
        base_summary["gate_reason"] = "deny_remote_lease_offline"
        base_summary["claim_errors"] = claim_errors
        if not dry_run:
            _emit_dispatch_outcome_status_report(
                primary_root,
                epics=epics,
                epic_path=epic_path,
                repo_config=eff_rc,
                master_policy=eff_mp,
                summary=base_summary,
                runner_name=runner_spec.name,
                profile_name=eff_first_profile.name,
                once=(once if _reporting_once is None else _reporting_once),
                exclude_private=exclude_private,
                from_multi_wave=_from_multi_wave,
            )
        return base_summary

    worker_extra_kwargs: dict[str, Any] = {
        "ap_limits": ap_limits,
        "strict_v2": strict_v2,
        "verify_cmd": verify_cmd,
        "cross_model_verifier": cross_model_verifier,
        "self_heal_enabled": self_heal_enabled,
        "auto_pr_enabled": eff_auto_pr,
        "auto_pr_owner_repo": auto_pr_owner_repo,
        "auto_pr_base_branch": auto_pr_base_branch,
        "auto_pr_transport_fn": auto_pr_transport_fn,
        "pr_payload_builder": pr_payload_builder,
        "wave_number": int(wave_number),
        "heartbeat_interval": float(heartbeat_interval),
        "reported_cost_usd": reported_cost_usd,
        "expected_mandate_epoch": initial_mandate_epoch,
        "consult_before_reject": consult_before_reject,
        "consult_wait_seconds": consult_wait_seconds,
        "max_consult_rounds": max_consult_rounds,
        "idle_timeout_seconds": idle_timeout_seconds,
        "repeat_output_threshold": repeat_output_threshold,
        "repeat_output_window_seconds": repeat_output_window_seconds,
        "llm_proxy_enabled": llm_proxy_enabled,
        "llm_proxy_config": llm_proxy_config,
    }

    def _run_claimed_job(job: dict[str, Any]) -> dict[str, Any]:
        return _execute_claimed_card_worker(
            primary_root=primary_root,
            ep=job["ep"],
            card=job["card"],
            claim_epoch=job["claim_epoch"],
            worktree_path=job["worktree_path"],
            branch_name=job["branch_name"],
            is_private=job["is_private"],
            has_git=has_git,
            agent_name=job["agent_name"],
            runner_spec=runner_spec,
            profile=job["profile"],
            chain=chain,
            ctx_mw=ctx_mw,
            ledger=ledger,
            required_capability=required_cap,
            budget_state=budget_state,
            master_policy=eff_mp,
            repo_config=eff_rc,
            timeout_seconds=timeout_seconds,
            grace_seconds=grace_seconds,
            poll_halt_fn=poll_halt_fn,
            base_env=base_env,
            exclude_private=exclude_private,
            session_id=job["session_id"],
            release_session_id=job["release_session_id"],
            run_id=job["run_id"],
            run_token=job["run_token"],
            reservation_id=job["reservation_id"],
            persona_spec=job["persona_spec"],
            model_route=job["model_route"],
            lease_holder=job["lease_holder"],
            fencing_token=job["fencing_token"],
            lease_ref=job["lease_ref"],
            lease_remote=job["lease_remote"],
            lease_ttl_seconds=job["lease_ttl_seconds"],
            lease_require_remote=job["lease_require_remote"],
            **worker_extra_kwargs,
        )

    results: list[dict[str, Any]] = []
    if eff_use_swarm_bridge and claimed_jobs:
        bridge_res = swarm_bridge.run_supervised_swarm_wave(
            primary_root,
            claimed_jobs,
            worker_fn=_run_claimed_job,
            epic_id=target_epic_for_gate,
            supervisor_run_id=wave_supervisor_run_id,
            max_workers=clamped_workers,
            poll_halt_fn=poll_halt_fn,
            conversation_service_adapter=swarm_bridge_adapter,
            respect_budget_reservations=False,
        )
        results = list(bridge_res.get("results") or [])
        base_summary["swarm_bridge"] = {
            k: v for k, v in bridge_res.items() if k != "results"
        }
    elif len(claimed_jobs) == 1:
        results.append(_run_claimed_job(claimed_jobs[0]))
    elif len(claimed_jobs) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(claimed_jobs)) as pool:
            futs = [pool.submit(_run_claimed_job, job) for job in claimed_jobs]
            for fut in futs:
                results.append(fut.result())

    base_summary["claim_errors"] = claim_errors
    base_summary["dispatched"] = results
    base_summary["ok"] = bool(results) and all(bool(r.get("ok")) for r in results)
    if not results and any(ce.get("reason") == "remote_lease_conflict" for ce in claim_errors):
        base_summary["gate_reason"] = "remote_lease_conflict"

    sess["session_cards_dispatched"] = int(sess.get("session_cards_dispatched") or 0) + len(results)
    batch_session_cost = sum(float(r.get("session_cost_usd") or r.get("cost_usd") or 0.0) for r in results)
    sess["session_cost_usd"] = round(float(sess.get("session_cost_usd") or 0.0) + batch_session_cost, 6)
    base_summary["budget"]["session_cost_usd"] = sess["session_cost_usd"]
    base_summary["session"]["session_cost_usd"] = sess["session_cost_usd"]
    base_summary["session"]["session_cards_dispatched"] = sess["session_cards_dispatched"]
    base_summary["session"]["session_wall_minutes"] = round(
        max(0.0, (time.monotonic() - float(sess.get("session_start_monotonic") or time.monotonic())) / 60.0),
        4,
    )

    fuse_after = cns_autopilot_kernel.load_autopilot_fuse_state(
        primary_root,
        max_consecutive_failures=max_consecutive_failures,
    )
    q_after = cns_autopilot_kernel.list_active_quarantined_cards(primary_root)
    base_summary["fuse"] = fuse_after
    base_summary["quarantined_cards"] = [str(r.get("card_uid") or "") for r in q_after if r.get("card_uid")]

    if not dry_run:
        post_tier3_reason: str | None = None
        if fuse_after.get("tripped"):
            post_tier3_reason = "consecutive_epic_failures_exceeded"
        else:
            post_tier3_reason = _classify_wave_tier3_halt(primary_root, base_summary)
        if post_tier3_reason is not None and not _from_multi_wave:
            _emergency_halt_active_workers_and_rewind(primary_root, grace_seconds=grace_seconds)
            base_summary["tier3_halt_reason"] = post_tier3_reason
        elif post_tier3_reason is not None:
            base_summary["tier3_halt_reason"] = post_tier3_reason

        _emit_dispatch_outcome_status_report(
            primary_root,
            epics=epics,
            epic_path=epic_path,
            repo_config=eff_rc,
            master_policy=eff_mp,
            summary=base_summary,
            runner_name=runner_spec.name,
            profile_name=eff_first_profile.name,
            once=(once if _reporting_once is None else _reporting_once),
            exclude_private=exclude_private,
            from_multi_wave=_from_multi_wave,
            tier3_halt_reason=post_tier3_reason,
        )
    return base_summary


def _collect_epic_reporting_counts(
    primary_root: Path,
    epics: Sequence[epic_mod.Epic],
    *,
    exclude_private: bool = False,
) -> dict[str, Any]:
    done_count = 0
    in_progress_count = 0
    ready_count = 0
    todo_count = 0
    held_blocked_count = 0
    blockers: list[dict[str, Any]] = []
    for ep in epics:
        if exclude_private and cns_privacy.is_epic_in_private_stream(primary_root, ep.root):
            continue
        try:
            cards, _ = epic_mod.load_cards(ep)
        except Exception:  # noqa: BLE001
            continue
        ready_ids = {c.id for c in epic_mod.ready_cards(cards, repo_root=primary_root)}
        for card in cards.values():
            st = str(card.status or "").strip().lower()
            cuid = f"{ep.name}/{card.id}"
            if st == "done":
                done_count += 1
            elif st == "in_progress":
                in_progress_count += 1
            elif st in ("blocked", "waiting", "held"):
                held_blocked_count += 1
                blockers.append(
                    {
                        "card_uid": cuid,
                        "kind": st,
                        "decision_id": None,
                        "reason": str(card.opt("awaiting") or st),
                        "quarantine_until_human": False,
                    }
                )
            elif st == "todo":
                if bool(card.opt("awaiting")):
                    held_blocked_count += 1
                    blockers.append(
                        {
                            "card_uid": cuid,
                            "kind": "awaiting_human",
                            "decision_id": None,
                            "reason": f"awaiting:{card.opt('awaiting')}",
                            "quarantine_until_human": False,
                        }
                    )
                else:
                    try:
                        b_decs = cns_mandates.resolve_blocking_decisions(
                            primary_root, ep.root, card, all_cards=cards
                        )
                    except Exception:  # noqa: BLE001
                        b_decs = []
                    if b_decs:
                        held_blocked_count += 1
                        blockers.append(
                            {
                                "card_uid": cuid,
                                "kind": "blocking_decision",
                                "decision_id": str(b_decs[0]),
                                "reason": f"blocked by {b_decs[0]}",
                                "quarantine_until_human": False,
                            }
                        )
                    elif card.id in ready_ids and not epic_mod.is_card_claimed(card):
                        ready_count += 1
                    else:
                        todo_count += 1
    goal_complete = (
        len(epics) > 0
        and done_count > 0
        and ready_count == 0
        and todo_count == 0
        and in_progress_count == 0
        and held_blocked_count == 0
    )
    return {
        "done": done_count,
        "in_progress": in_progress_count,
        "ready": ready_count,
        "todo": todo_count,
        "held_blocked": held_blocked_count,
        "blockers": blockers,
        "goal_complete": goal_complete,
    }


def _post_status_digest_to_board_safe(
    primary_root: Path,
    entry: Mapping[str, Any],
    *,
    repo_config: Mapping[str, Any],
    exclude_private: bool = False,
) -> None:
    try:
        team_cfg = cns_config.load_team_config(dict(repo_config) if isinstance(repo_config, Mapping) else {})
        eff_excl = bool(exclude_private or team_cfg.get("mode") == "multi_user")
        md_summary = cns_autopilot_kernel.render_autopilot_status_markdown(
            entry,
            repo_root=primary_root,
            repo_name=primary_root.name,
            exclude_private=eff_excl,
        )
        msg_kind = (
            "escalation"
            if str(entry.get("state") or "") in ("stopped_breaker", "paused_awaiting_human")
            else "note"
        )
        cns_board.post_message(
            primary_root,
            from_agent="autopilot",
            message=md_summary,
            kind=msg_kind,
            epic=entry.get("epic_id") if not eff_excl else None,
            update_presence=False,
        )
    except Exception:  # noqa: BLE001
        pass


def _emit_dispatch_outcome_status_report(
    primary_root: Path,
    *,
    epics: Sequence[epic_mod.Epic],
    epic_path: Path | str | None,
    repo_config: dict[str, Any],
    master_policy: dict[str, Any],
    summary: Mapping[str, Any],
    runner_name: str,
    profile_name: str,
    once: bool,
    exclude_private: bool,
    from_multi_wave: bool,
    waves_executed: int | None = None,
    tier3_halt_reason: str | None = None,
) -> dict[str, Any] | None:
    rep_cfg = cns_config.load_autopilot_reporting_config(
        repo_config,
        master_policy=master_policy,
        once=once,
    )
    gate_reason = str(summary.get("gate_reason") or "")
    if gate_reason == "deny_module_disabled":
        return None

    results = [r for r in (summary.get("dispatched") or ()) if isinstance(r, Mapping)]
    claim_errors = [c for c in (summary.get("claim_errors") or ()) if isinstance(c, Mapping)]
    wins = [r for r in results if bool(r.get("ok"))]
    failures = [r for r in results if not bool(r.get("ok"))]
    counts = _collect_epic_reporting_counts(primary_root, epics, exclude_private=exclude_private)

    target_ep = epics[0] if len(epics) == 1 else None
    epic_id = target_ep.name if target_ep is not None else (str(epic_path) if epic_path else None)
    epic_root = target_ep.root if target_ep is not None else None
    is_priv = bool(
        target_ep is not None and cns_privacy.is_epic_in_private_stream(primary_root, target_ep.root)
    )
    resume_ep = f" --epic {epic_id}" if epic_id else ""
    resume_cmd = f"cns dispatch{resume_ep} --multi-wave --runner {runner_name} --profile {profile_name}"

    ap_limits_rep = _load_ap_v2_limits(primary_root, master_policy=master_policy, repo_config=repo_config)
    max_consec_rep = int(ap_limits_rep.get("max_consecutive_failures") or cns_autopilot_kernel.DEFAULT_MAX_CONSECUTIVE_FAILURES)
    fuse_live = cns_autopilot_kernel.load_autopilot_fuse_state(
        primary_root,
        max_consecutive_failures=max_consec_rep,
    )
    active_q_rows = cns_autopilot_kernel.list_active_quarantined_cards(primary_root)
    active_q_uids = [str(r.get("card_uid") or "") for r in active_q_rows if r.get("card_uid")]

    breakers_dict = {
        "kill_switch_active": is_kill_switch_active(primary_root),
        "board_paused": is_board_paused(primary_root),
        "autopilot_frozen": bool(summary.get("autopilot_frozen")),
        "canary_active": bool(summary.get("canary_active")),
        "cooloff_active": bool(summary.get("cooloff_active")),
        "consecutive_failures": int(fuse_live.get("consecutive_failures") or len(failures)),
        "max_consecutive_failures": max_consec_rep,
        "consecutive_fuse_tripped": bool(fuse_live.get("tripped")),
        "quarantined_cards": active_q_uids,
    }
    progress_dict = {
        "cards_completed_session": counts["done"],
        "cards_completed_since_last_report": len(wins),
        "cards_in_progress": counts["in_progress"],
        "cards_held_blocked": counts["held_blocked"],
        "cards_remaining_ready": counts["ready"],
        "waves_executed": int(waves_executed if waves_executed is not None else summary.get("wave_number") or 1),
        "wave_current": int(summary.get("wave_number") or 1),
    }
    budget_dict = dict(summary.get("budget") or {})
    what_succeeded = [str(w.get("card_uid") or "") for w in wins if w.get("card_uid")]
    if not what_succeeded:
        try:
            ledger_w = cns_autopilot_kernel.ResultsLedger(primary_root)
            for lw in ledger_w.list_entries(outcome="win", epic_id=epic_id, limit=10, exclude_private=exclude_private):
                wuid = str(lw.get("card_uid") or "").strip()
                if wuid and wuid not in what_succeeded:
                    what_succeeded.append(wuid)
        except Exception:  # noqa: BLE001
            pass

    amber_or_warn_tier1 = bool(
        str(budget_dict.get("spend_band") or "").strip().lower() == "amber"
        or any(int(w.get("escalation_tier") or 0) == 1 for w in wins)
    )
    win_tier = 1 if amber_or_warn_tier1 else 0

    emitted: dict[str, Any] | None = None
    if bool(rep_cfg.get("on_task_complete")) and wins and not from_multi_wave:
        for w in wins:
            emitted = cns_autopilot_kernel.append_autopilot_status_entry(
                primary_root,
                {
                    "trigger": "task_complete",
                    "run_id": str(w.get("run_id") or ""),
                    "epic_id": str(w.get("epic_id") or epic_id or ""),
                    "state": "completed" if counts["goal_complete"] else "running",
                    "escalation_tier": int(w.get("escalation_tier") or win_tier),
                    "runner": runner_name,
                    "profile": profile_name,
                    "progress": progress_dict,
                    "budget": budget_dict,
                    "breakers": breakers_dict,
                    "why_stopped": None,
                    "what_succeeded": [str(w.get("card_uid") or "")],
                    "blockers": counts["blockers"],
                    "question_for_human": None,
                    "resume_command": resume_cmd,
                    "is_private": is_priv,
                },
                history_limit=int(rep_cfg["history_limit"]),
                render_tracked_status_md=bool(rep_cfg["render_tracked_status_md"]),
                epic_root=epic_root,
            )
            if bool(rep_cfg.get("post_to_board")):
                _post_status_digest_to_board_safe(
                    primary_root, emitted, repo_config=repo_config, exclude_private=exclude_private
                )
    elif bool(rep_cfg.get("on_task_complete")) and wins and from_multi_wave:
        for w in wins:
            emitted = cns_autopilot_kernel.append_autopilot_status_entry(
                primary_root,
                {
                    "trigger": "task_complete",
                    "run_id": str(w.get("run_id") or ""),
                    "epic_id": str(w.get("epic_id") or epic_id or ""),
                    "state": "running",
                    "escalation_tier": int(w.get("escalation_tier") or win_tier),
                    "runner": runner_name,
                    "profile": profile_name,
                    "progress": progress_dict,
                    "budget": budget_dict,
                    "breakers": breakers_dict,
                    "why_stopped": None,
                    "what_succeeded": [str(w.get("card_uid") or "")],
                    "blockers": counts["blockers"],
                    "question_for_human": None,
                    "resume_command": resume_cmd,
                    "is_private": is_priv,
                },
                history_limit=int(rep_cfg["history_limit"]),
                render_tracked_status_md=bool(rep_cfg["render_tracked_status_md"]),
                epic_root=epic_root,
            )

    blocker_reasons = {
        "deny_kill_switch",
        "deny_kill_switch_active",
        "deny_board_paused",
        "deny_autopilot_frozen",
        "deny_budget_blocked",
        "deny_budget_red",
        "deny_budget_orange",
        "deny_budget_hard_cap",
        "deny_rollback_fence_active",
        "deny_quarantined",
        "deny_card_quarantined",
        "deny_inbox_quarantine",
        "deny_cyclic_deadlock",
        "deny_blocking_decision",
        "deny_awaiting_human",
        "deny_missing_worktree_isolation",
        "deny_profile_disallows_card",
        "deny_consecutive_epic_failures_exceeded",
        "deny_session_max_cost_usd_reached",
        "deny_session_max_cards_reached",
        "deny_session_max_wall_minutes_reached",
    }
    has_gate_blocker = (
        not bool(summary.get("gate_allowed", True))
        and (
            gate_reason in blocker_reasons
            or gate_reason.startswith("deny_budget")
            or gate_reason.startswith("deny_control_loop:")
            or gate_reason.startswith("deny_session_")
            or (gate_reason in ("deny_card_not_ready_or_claimed", "deny_no_eligible_candidates") and bool(counts["blockers"]))
        )
    )
    has_exec_blocker = bool(failures or claim_errors or tier3_halt_reason or fuse_live.get("tripped"))

    if (has_gate_blocker or has_exec_blocker) and bool(rep_cfg.get("on_blocker_or_question")):
        blockers_out: list[dict[str, Any]] = list(counts["blockers"])
        for f_res in failures:
            q_info_f = f_res.get("quarantine") if isinstance(f_res.get("quarantine"), Mapping) else {}
            blockers_out.append(
                {
                    "card_uid": str(f_res.get("card_uid") or ""),
                    "kind": str(f_res.get("outcome") or "failed"),
                    "decision_id": None,
                    "reason": str(f_res.get("reason") or "worker_failed"),
                    "quarantine_until_human": bool(q_info_f.get("quarantine_until_human", f_res.get("phase") == "HELD")),
                }
            )
        for c_err in claim_errors:
            blockers_out.append(
                {
                    "card_uid": str(c_err.get("card_uid") or ""),
                    "kind": "claim_error",
                    "decision_id": None,
                    "reason": str(c_err.get("error") or c_err.get("stage") or "claim_error"),
                    "quarantine_until_human": False,
                }
            )
        stop_code = tier3_halt_reason or (
            "consecutive_epic_failures_exceeded"
            if fuse_live.get("tripped")
            else (
                str(failures[0].get("reason") or "worker_failed")
                if failures
                else (gate_reason or "blocker")
            )
        )
        is_human_wait = (
            "paused" in stop_code
            or "decision" in stop_code
            or "awaiting" in stop_code
            or "quarantine" in stop_code
            or stop_code.startswith("session_max_")
            or stop_code.startswith("deny_session_max_")
        )
        state_val = "paused_awaiting_human" if is_human_wait else "stopped_breaker"
        tier_val = (
            3
            if (
                tier3_halt_reason
                or fuse_live.get("tripped")
                or breakers_dict["kill_switch_active"]
                or breakers_dict["autopilot_frozen"]
                or breakers_dict["board_paused"]
                or str(budget_dict.get("spend_band") or "") in ("red", "orange")
                or any(_is_tier3_card_failure_reason(str(f.get("reason") or "")) for f in failures)
                or gate_reason in (
                    "deny_kill_switch",
                    "deny_kill_switch_active",
                    "deny_board_paused",
                    "deny_autopilot_frozen",
                    "deny_rollback_fence_active",
                    "deny_consecutive_epic_failures_exceeded",
                    "deny_session_max_cost_usd_reached",
                    "deny_session_max_cards_reached",
                    "deny_session_max_wall_minutes_reached",
                )
                or gate_reason.startswith("deny_budget")
                or gate_reason.startswith("deny_session_")
            )
            else 2
        )
        handoff = _build_4part_stop_and_ask(
            stop_code=stop_code,
            epic_id=epic_id,
            runner_name=runner_name,
            profile_name=profile_name,
            what_succeeded=what_succeeded,
            blockers=blockers_out,
            fuse_state=fuse_live,
            session_info=summary.get("session") if isinstance(summary.get("session"), Mapping) else None,
        )
        emitted = cns_autopilot_kernel.append_autopilot_status_entry(
            primary_root,
            {
                "trigger": "blocker_or_question",
                "run_id": str((failures[0].get("run_id") if failures else "") or ""),
                "epic_id": epic_id,
                "state": state_val,
                "escalation_tier": tier_val,
                "runner": runner_name,
                "profile": profile_name,
                "progress": progress_dict,
                "budget": budget_dict,
                "breakers": breakers_dict,
                "why_stopped": handoff["why_stopped"],
                "what_succeeded": handoff["what_succeeded"],
                "blockers": blockers_out,
                "question_for_human": handoff["question_for_human"],
                "resume_command": handoff["resume_command"],
                "is_private": is_priv,
            },
            history_limit=int(rep_cfg["history_limit"]),
            render_tracked_status_md=bool(rep_cfg["render_tracked_status_md"]),
            epic_root=epic_root,
        )
        if tier_val == 3 or bool(rep_cfg.get("post_to_board")):
            _post_status_digest_to_board_safe(
                primary_root, emitted, repo_config=repo_config, exclude_private=exclude_private
            )
        has_quarantine_alert = any(
            bool((f.get("quarantine") or {}).get("quarantine_until_human")) or f.get("phase") == "HELD" or bool(f.get("quarantine"))
            for f in failures
        ) or gate_reason in ("deny_card_quarantined", "deny_quarantined", "deny_blocking_decision", "deny_awaiting_human")
        if tier_val == 3 or (tier_val == 2 and has_quarantine_alert):
            _emit_stop_and_ask_to_owner_inbox(
                primary_root,
                epics=epics,
                epic_path=epic_path,
                entry=emitted,
                blockers=blockers_out,
                exclude_private=exclude_private,
            )
        return emitted

    if not from_multi_wave:
        if counts["goal_complete"] and bool(rep_cfg.get("on_goal_complete")):
            emitted = cns_autopilot_kernel.append_autopilot_status_entry(
                primary_root,
                {
                    "trigger": "goal_complete",
                    "run_id": str((wins[0].get("run_id") if wins else "") or ""),
                    "epic_id": epic_id,
                    "state": "completed",
                    "escalation_tier": win_tier,
                    "runner": runner_name,
                    "profile": profile_name,
                    "progress": progress_dict,
                    "budget": budget_dict,
                    "breakers": breakers_dict,
                    "why_stopped": None,
                    "what_succeeded": what_succeeded,
                    "blockers": [],
                    "question_for_human": None,
                    "resume_command": resume_cmd,
                    "is_private": is_priv,
                },
                history_limit=int(rep_cfg["history_limit"]),
                render_tracked_status_md=bool(rep_cfg["render_tracked_status_md"]),
                epic_root=epic_root,
            )
            if bool(rep_cfg.get("post_to_board")):
                _post_status_digest_to_board_safe(
                    primary_root, emitted, repo_config=repo_config, exclude_private=exclude_private
                )
            return emitted

        sched_emitted = cns_autopilot_kernel.maybe_emit_scheduled_status_report(
            primary_root,
            now_ts=time.time(),
            epic_id=epic_id,
            epic_root=epic_root,
            run_id=str((wins[0].get("run_id") if wins else "") or ""),
            runner=runner_name,
            profile=profile_name,
            state="completed" if counts["goal_complete"] else "running",
            escalation_tier=win_tier,
            progress=progress_dict,
            budget=budget_dict,
            breakers=breakers_dict,
            what_succeeded=what_succeeded,
            blockers=counts["blockers"],
            resume_command=resume_cmd,
            is_private=is_priv,
            once=once,
            master_policy=master_policy,
            repo_config=repo_config,
        )
        if sched_emitted is not None and bool(rep_cfg.get("post_to_board")):
            _post_status_digest_to_board_safe(
                primary_root, sched_emitted, repo_config=repo_config, exclude_private=exclude_private
            )
        return sched_emitted

    return emitted


def _classify_wave_tier3_halt(
    primary_root: Path,
    wave_res: Mapping[str, Any],
    *,
    max_consecutive_failures: int | None = None,
) -> str | None:
    """Return a Tier 3 halt reason when a wave must abort all remaining waves; else None."""
    if cns_mandates.is_autopilot_frozen(primary_root):
        return "autopilot_frozen"
    if is_kill_switch_active(primary_root):
        return "kill_switch_active"
    if is_board_paused(primary_root):
        return "board_paused"
    if bool(wave_res.get("autopilot_frozen")):
        return "autopilot_frozen"
    if bool(wave_res.get("rollback_fence_active")):
        return "rollback_fence_active"
    try:
        fuse_st = cns_autopilot_kernel.load_autopilot_fuse_state(
            primary_root,
            max_consecutive_failures=max_consecutive_failures,
        )
        if bool(fuse_st.get("tripped")):
            return "consecutive_epic_failures_exceeded"
    except Exception:  # noqa: BLE001
        pass
    sess_cap = (wave_res.get("session") or {}).get("cap_reached") if isinstance(wave_res.get("session"), Mapping) else None
    if sess_cap:
        return str(sess_cap)
    wave_budget = wave_res.get("budget")
    if isinstance(wave_budget, Mapping):
        if bool(wave_budget.get("kill_switch_active")):
            return "kill_switch_active"
        if bool(wave_budget.get("hard_cap_breached")):
            return "hard_cap_breached"
        band = str(wave_budget.get("spend_band") or "").strip().lower()
        if band in ("red", "orange"):
            return f"budget_{band}"
    for res in wave_res.get("dispatched") or ():
        if not isinstance(res, Mapping) or bool(res.get("ok")):
            continue
        reason = str(res.get("reason") or "").strip()
        if _is_tier3_card_failure_reason(reason):
            return reason
    return None


def dispatch_multi_wave(
    repo_root: Path | str | None = None,
    *,
    epic_path: Path | str | None = None,
    max_waves: int | None = None,
    wave_start: int = 1,
    allow_arbiter_followon: bool = False,
    allow_shared_epic: bool = False,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
    **dispatch_kwargs: Any,
) -> dict[str, Any]:
    """Run bounded multi-wave Autopilot dispatch honoring Canary, Cooloff, Freeze, and Arbiter cascade limits."""
    primary_root = _resolve_repo_root(repo_root, epic_path)
    eff_rc = repo_config if repo_config is not None else cns_config.load_repo_config(repo_root=primary_root)
    eff_mp = cns_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)
    epics_mw = _resolve_target_epics(primary_root, epic_path)
    dry_run_mw = bool(dispatch_kwargs.get("dry_run", False))
    lock_epic_id = _resolve_epic_lock_id(epics_mw, epic_path)
    mw_lock_handle: tuple[int, Path] | None = None
    if not dry_run_mw and not allow_shared_epic:
        lock_ok, mw_lock_handle, lock_path = cns_autopilot_kernel.acquire_epic_autopilot_lock(
            primary_root,
            epic_id=lock_epic_id,
        )
        if not lock_ok:
            return {
                "ok": False,
                "repo_root": str(primary_root),
                "epic_id": lock_epic_id,
                "frozen": False,
                "gate_allowed": False,
                "gate_reason": "deny_autopilot_already_running",
                "lock_path": str(lock_path),
                "allow_shared_epic": False,
                "waves_executed": 0,
                "total_dispatched": 0,
                "waves": [],
            }
    try:
        mw_res = _dispatch_multi_wave_impl(
            primary_root=primary_root,
            epics_mw=epics_mw,
            epic_path=epic_path,
            max_waves=max_waves,
            wave_start=wave_start,
            allow_arbiter_followon=allow_arbiter_followon,
            allow_shared_epic=allow_shared_epic,
            master_policy=eff_mp,
            repo_config=eff_rc,
            **dispatch_kwargs,
        )
    finally:
        cns_autopilot_kernel.release_epic_autopilot_lock(mw_lock_handle)
    if not dry_run_mw:
        try:
            import cns_housekeep as _cns_hk  # noqa: PLC0415

            _cns_hk.maybe_run_trigger(
                primary_root,
                trigger="post_wave",
                apply=True,
                exclude_private=bool(dispatch_kwargs.get("exclude_private", False)),
            )
        except Exception as _hk_exc:  # noqa: BLE001
            mw_res["housekeep_warning"] = str(_hk_exc)
    return mw_res


def _dispatch_multi_wave_impl(
    *,
    primary_root: Path,
    epics_mw: list[epic_mod.Epic],
    epic_path: Path | str | None,
    max_waves: int | None,
    wave_start: int,
    allow_arbiter_followon: bool,
    allow_shared_epic: bool,
    master_policy: dict[str, Any],
    repo_config: dict[str, Any],
    **dispatch_kwargs: Any,
) -> dict[str, Any]:
    eff_rc = repo_config
    eff_mp = master_policy
    ap_limits = _load_ap_v2_limits(primary_root, master_policy=eff_mp, repo_config=eff_rc)
    ap_v2_cfg = ap_limits["autopilot_v2"]

    frozen = cns_mandates.is_autopilot_frozen(primary_root)
    canary_active = cns_mandates.is_canary_active(primary_root)
    cooloff_state = cns_mandates.get_cooloff_state(primary_root)
    gov = cns_mandates.load_effective_governance(primary_root, master_policy=eff_mp)

    requested_waves = int(max_waves if max_waves is not None else ap_v2_cfg.get("max_waves", 3) or 3)
    requested_waves = max(1, requested_waves)
    eff_waves = requested_waves
    cap_reasons: list[str] = []
    if canary_active:
        eff_waves = min(eff_waves, 1)
        cap_reasons.append("canary_wave1_limit")
    if bool(cooloff_state.get("cooloff_active")):
        forced_waves = int(cooloff_state.get("forced_max_waves") or 1)
        eff_waves = min(eff_waves, max(1, forced_waves))
        cap_reasons.append("rollback_cooloff_limit")
    if allow_arbiter_followon:
        arb_limit = int(gov.get("max_waves_after_arbiter", 1) or 1)
        eff_waves = min(eff_waves, max(1, arb_limit))
        cap_reasons.append("arbiter_cascade_limit")

    dry_run_mw = bool(dispatch_kwargs.get("dry_run", False))
    excl_priv_mw = bool(dispatch_kwargs.get("exclude_private", False))
    runner_mw = str(dispatch_kwargs.get("runner_name") or "dry-run")
    profile_mw = str(dispatch_kwargs.get("profile_name") or cns_autopilot_kernel.DEFAULT_CAPABILITY_PROFILE)
    rep_cfg_mw = cns_config.load_autopilot_reporting_config(
        eff_rc,
        master_policy=eff_mp,
        once=False,
    )

    if frozen:
        if not dry_run_mw and bool(rep_cfg_mw.get("on_blocker_or_question")):
            mw_counts_fr = _collect_epic_reporting_counts(primary_root, epics_mw, exclude_private=excl_priv_mw)
            target_ep_fr = epics_mw[0] if len(epics_mw) == 1 else None
            ep_id_fr = target_ep_fr.name if target_ep_fr is not None else (str(epic_path) if epic_path else None)
            ep_root_fr = target_ep_fr.root if target_ep_fr is not None else None
            is_priv_fr = bool(target_ep_fr is not None and cns_privacy.is_epic_in_private_stream(primary_root, target_ep_fr.root))
            resume_ep_fr = f" --epic {ep_id_fr}" if ep_id_fr else ""
            fr_ev = cns_autopilot_kernel.append_autopilot_status_entry(
                primary_root,
                {
                    "trigger": "blocker_or_question",
                    "epic_id": ep_id_fr,
                    "state": "stopped_breaker",
                    "escalation_tier": 3,
                    "runner": runner_mw,
                    "profile": profile_mw,
                    "progress": {
                        "cards_completed_session": mw_counts_fr["done"],
                        "cards_completed_since_last_report": 0,
                        "cards_in_progress": mw_counts_fr["in_progress"],
                        "cards_held_blocked": mw_counts_fr["held_blocked"],
                        "cards_remaining_ready": mw_counts_fr["ready"],
                        "waves_executed": 0,
                        "wave_current": 0,
                    },
                    "breakers": {"autopilot_frozen": True},
                    "why_stopped": {"code": "autopilot_frozen", "summary": "Autopilot is frozen by governance mandate."},
                    "blockers": mw_counts_fr["blockers"],
                    "question_for_human": "Unfreeze Autopilot (`cns autopilot unfreeze`) before resuming?",
                    "resume_command": f"cns dispatch{resume_ep_fr} --multi-wave --runner {runner_mw} --profile {profile_mw}",
                    "is_private": is_priv_fr,
                },
                history_limit=int(rep_cfg_mw["history_limit"]),
                render_tracked_status_md=bool(rep_cfg_mw["render_tracked_status_md"]),
                epic_root=ep_root_fr,
            )
            if bool(rep_cfg_mw.get("post_to_board")):
                _post_status_digest_to_board_safe(
                    primary_root, fr_ev, repo_config=eff_rc, exclude_private=excl_priv_mw
                )
        return {
            "ok": False,
            "repo_root": str(primary_root),
            "frozen": True,
            "canary_active": canary_active,
            "cooloff_active": bool(cooloff_state.get("cooloff_active")),
            "requested_max_waves": requested_waves,
            "effective_max_waves": 0,
            "cap_reasons": cap_reasons + ["autopilot_frozen"],
            "gate_reason": "deny_autopilot_frozen",
            "waves_executed": 0,
            "total_dispatched": 0,
            "waves": [],
        }

    waves: list[dict[str, Any]] = []
    total_dispatched = 0
    tier3_halt_reason: str | None = None
    mw_succeeded_uids: list[str] = []
    last_wave_res: dict[str, Any] | None = None
    max_consec_mw = int(ap_limits.get("max_consecutive_failures") or cns_autopilot_kernel.DEFAULT_MAX_CONSECUTIVE_FAILURES)

    max_cost_usd_mw = dispatch_kwargs.get("max_cost_usd")
    max_cards_mw = dispatch_kwargs.get("max_cards")
    max_wall_minutes_mw = dispatch_kwargs.get("max_wall_minutes")
    mw_session: dict[str, Any] = {
        "session_cost_usd": 0.0,
        "session_cards_dispatched": 0,
        "session_start_monotonic": time.monotonic(),
    }
    mw_dispatch_kwargs = dict(dispatch_kwargs)
    mw_dispatch_kwargs["session_state"] = mw_session

    for idx in range(eff_waves):
        if cns_mandates.is_autopilot_frozen(primary_root):
            tier3_halt_reason = "autopilot_frozen"
            break
        if is_kill_switch_active(primary_root):
            tier3_halt_reason = "kill_switch_active"
            break
        if is_board_paused(primary_root):
            tier3_halt_reason = "board_paused"
            break
        fuse_pre = cns_autopilot_kernel.load_autopilot_fuse_state(
            primary_root,
            max_consecutive_failures=max_consec_mw,
        )
        if fuse_pre.get("tripped"):
            tier3_halt_reason = "consecutive_epic_failures_exceeded"
            break
        sess_code, _sess_msg = _check_session_caps_exceeded(
            mw_session,
            max_cost_usd=max_cost_usd_mw,
            max_cards=max_cards_mw,
            max_wall_minutes=max_wall_minutes_mw,
        )
        if sess_code is not None:
            tier3_halt_reason = sess_code
            break

        wave_num = int(wave_start) + idx
        wave_res = dispatch_epic(
            primary_root,
            epic_path=epic_path,
            wave_number=wave_num,
            skip_crash_reconcile=(idx > 0),
            master_policy=eff_mp,
            repo_config=eff_rc,
            allow_shared_epic=allow_shared_epic,
            _from_multi_wave=True,
            _reporting_once=False,
            _epic_lock_held=True,
            **mw_dispatch_kwargs,
        )
        if not dry_run_mw:
            post_sync = _sync_board_boundary(
                primary_root,
                repo_config=eff_rc,
                master_policy=eff_mp,
                pull_only=False,
            )
            if post_sync is not None:
                wave_res["board_post_sync"] = post_sync
        last_wave_res = wave_res
        waves.append({"wave": wave_num, "result": wave_res})
        dispatched_cards = wave_res.get("dispatched") or []
        total_dispatched += len(dispatched_cards)
        for dc in dispatched_cards:
            if isinstance(dc, Mapping) and bool(dc.get("ok")) and dc.get("card_uid"):
                uid_s = str(dc["card_uid"])
                if uid_s not in mw_succeeded_uids:
                    mw_succeeded_uids.append(uid_s)
        if not dispatched_cards:
            sess_post = (wave_res.get("session") or {}).get("cap_reached") if isinstance(wave_res.get("session"), Mapping) else None
            if sess_post:
                tier3_halt_reason = str(sess_post)
            break
        # Isolate Tier 2 card-scoped failures so healthy waves continue unless a Tier 3 halt fires.
        tier3_halt_reason = _classify_wave_tier3_halt(
            primary_root,
            wave_res,
            max_consecutive_failures=max_consec_mw,
        )
        if tier3_halt_reason is not None:
            break
        sess_code_after, _sess_msg_after = _check_session_caps_exceeded(
            mw_session,
            max_cost_usd=max_cost_usd_mw,
            max_cards=max_cards_mw,
            max_wall_minutes=max_wall_minutes_mw,
        )
        if sess_code_after is not None and idx + 1 < eff_waves:
            # Check if more ready work actually remains before halting on session cap.
            rem_ready = _select_ready_candidates(
                epics_mw,
                max_count=1,
                card_filter=dispatch_kwargs.get("card_id"),
                exclude_private=excl_priv_mw,
                repo_root=primary_root,
            )
            if rem_ready:
                tier3_halt_reason = sess_code_after
                break
        if not dry_run_mw:
            wave_counts = _collect_epic_reporting_counts(primary_root, epics_mw, exclude_private=excl_priv_mw)
            sched_ev = cns_autopilot_kernel.maybe_emit_scheduled_status_report(
                primary_root,
                now_ts=time.time(),
                epic_id=epics_mw[0].name if len(epics_mw) == 1 else (str(epic_path) if epic_path else None),
                epic_root=epics_mw[0].root if len(epics_mw) == 1 else None,
                runner=runner_mw,
                profile=profile_mw,
                state="running",
                escalation_tier=0,
                progress={
                    "cards_completed_session": wave_counts["done"],
                    "cards_completed_since_last_report": len([c for c in dispatched_cards if isinstance(c, Mapping) and c.get("ok")]),
                    "cards_in_progress": wave_counts["in_progress"],
                    "cards_held_blocked": wave_counts["held_blocked"],
                    "cards_remaining_ready": wave_counts["ready"],
                    "waves_executed": len(waves),
                    "wave_current": wave_num,
                },
                budget=dict(wave_res.get("budget") or {}),
                what_succeeded=mw_succeeded_uids,
                blockers=wave_counts["blockers"],
                once=False,
                master_policy=eff_mp,
                repo_config=eff_rc,
            )
            if sched_ev is not None and bool(rep_cfg_mw.get("post_to_board")):
                _post_status_digest_to_board_safe(
                    primary_root, sched_ev, repo_config=eff_rc, exclude_private=excl_priv_mw
                )

    if not dry_run_mw:
        if tier3_halt_reason is not None:
            _emergency_halt_active_workers_and_rewind(
                primary_root,
                grace_seconds=float(dispatch_kwargs.get("grace_seconds", DEFAULT_WATCHDOG_GRACE_SECONDS)),
            )
        mw_counts = _collect_epic_reporting_counts(primary_root, epics_mw, exclude_private=excl_priv_mw)
        target_ep_mw = epics_mw[0] if len(epics_mw) == 1 else None
        ep_id_mw = target_ep_mw.name if target_ep_mw is not None else (str(epic_path) if epic_path else None)
        ep_root_mw = target_ep_mw.root if target_ep_mw is not None else None
        is_priv_mw = bool(target_ep_mw is not None and cns_privacy.is_epic_in_private_stream(primary_root, target_ep_mw.root))
        resume_ep_mw = f" --epic {ep_id_mw}" if ep_id_mw else ""
        resume_cmd_mw = f"cns dispatch{resume_ep_mw} --multi-wave --runner {runner_mw} --profile {profile_mw}"
        emitted_blocker_in_last_wave = bool(
            last_wave_res
            and (
                not last_wave_res.get("gate_allowed", True)
                or any(not bool(r.get("ok")) for r in (last_wave_res.get("dispatched") or ()) if isinstance(r, Mapping))
                or bool(last_wave_res.get("claim_errors"))
            )
        )
        if tier3_halt_reason is not None and bool(rep_cfg_mw.get("on_blocker_or_question")) and not emitted_blocker_in_last_wave:
            fuse_mw = cns_autopilot_kernel.load_autopilot_fuse_state(primary_root, max_consecutive_failures=max_consec_mw)
            q_mw = cns_autopilot_kernel.list_active_quarantined_cards(primary_root)
            handoff_mw = _build_4part_stop_and_ask(
                stop_code=tier3_halt_reason,
                epic_id=ep_id_mw,
                runner_name=runner_mw,
                profile_name=profile_mw,
                what_succeeded=mw_succeeded_uids,
                blockers=mw_counts["blockers"],
                fuse_state=fuse_mw,
                session_info={
                    "session_cost_usd": round(float(mw_session["session_cost_usd"]), 6),
                    "session_cards_dispatched": int(mw_session["session_cards_dispatched"]),
                    "max_cost_usd": max_cost_usd_mw,
                    "max_cards": max_cards_mw,
                    "max_wall_minutes": max_wall_minutes_mw,
                },
            )
            mw_is_paused = (
                tier3_halt_reason == "board_paused"
                or tier3_halt_reason.startswith("session_max_")
            )
            halt_ev = cns_autopilot_kernel.append_autopilot_status_entry(
                primary_root,
                {
                    "trigger": "blocker_or_question",
                    "epic_id": ep_id_mw,
                    "state": "paused_awaiting_human" if mw_is_paused else "stopped_breaker",
                    "escalation_tier": 3,
                    "runner": runner_mw,
                    "profile": profile_mw,
                    "progress": {
                        "cards_completed_session": mw_counts["done"],
                        "cards_completed_since_last_report": len(mw_succeeded_uids),
                        "cards_in_progress": mw_counts["in_progress"],
                        "cards_held_blocked": mw_counts["held_blocked"],
                        "cards_remaining_ready": mw_counts["ready"],
                        "waves_executed": len(waves),
                        "wave_current": int(wave_start) + max(0, len(waves) - 1),
                    },
                    "budget": {
                        **dict((last_wave_res or {}).get("budget") or {}),
                        "session_cost_usd": round(float(mw_session["session_cost_usd"]), 6),
                        "session_cap_usd": round(float(max_cost_usd_mw), 6) if max_cost_usd_mw is not None else None,
                    },
                    "breakers": {
                        "kill_switch_active": is_kill_switch_active(primary_root),
                        "board_paused": is_board_paused(primary_root),
                        "autopilot_frozen": cns_mandates.is_autopilot_frozen(primary_root),
                        "canary_active": canary_active,
                        "cooloff_active": bool(cooloff_state.get("cooloff_active")),
                        "consecutive_failures": int(fuse_mw.get("consecutive_failures") or 0),
                        "max_consecutive_failures": max_consec_mw,
                        "consecutive_fuse_tripped": bool(fuse_mw.get("tripped")),
                        "quarantined_cards": [str(r.get("card_uid") or "") for r in q_mw if r.get("card_uid")],
                    },
                    "why_stopped": handoff_mw["why_stopped"],
                    "what_succeeded": handoff_mw["what_succeeded"],
                    "blockers": mw_counts["blockers"],
                    "question_for_human": handoff_mw["question_for_human"],
                    "resume_command": handoff_mw["resume_command"],
                    "is_private": is_priv_mw,
                },
                history_limit=int(rep_cfg_mw["history_limit"]),
                render_tracked_status_md=bool(rep_cfg_mw["render_tracked_status_md"]),
                epic_root=ep_root_mw,
            )
            _post_status_digest_to_board_safe(
                primary_root, halt_ev, repo_config=eff_rc, exclude_private=excl_priv_mw
            )
            _emit_stop_and_ask_to_owner_inbox(
                primary_root,
                epics=epics_mw,
                epic_path=epic_path,
                entry=halt_ev,
                blockers=mw_counts["blockers"],
                exclude_private=excl_priv_mw,
            )
        elif mw_counts["goal_complete"] and bool(rep_cfg_mw.get("on_goal_complete")):
            goal_ev = cns_autopilot_kernel.append_autopilot_status_entry(
                primary_root,
                {
                    "trigger": "goal_complete",
                    "epic_id": ep_id_mw,
                    "state": "completed",
                    "escalation_tier": 0,
                    "runner": runner_mw,
                    "profile": profile_mw,
                    "progress": {
                        "cards_completed_session": mw_counts["done"],
                        "cards_completed_since_last_report": len(mw_succeeded_uids),
                        "cards_in_progress": mw_counts["in_progress"],
                        "cards_held_blocked": mw_counts["held_blocked"],
                        "cards_remaining_ready": mw_counts["ready"],
                        "waves_executed": len(waves),
                        "wave_current": int(wave_start) + max(0, len(waves) - 1),
                    },
                    "budget": dict((last_wave_res or {}).get("budget") or {}),
                    "why_stopped": None,
                    "what_succeeded": mw_succeeded_uids,
                    "blockers": [],
                    "question_for_human": None,
                    "resume_command": resume_cmd_mw,
                    "is_private": is_priv_mw,
                },
                history_limit=int(rep_cfg_mw["history_limit"]),
                render_tracked_status_md=bool(rep_cfg_mw["render_tracked_status_md"]),
                epic_root=ep_root_mw,
            )
            if bool(rep_cfg_mw.get("post_to_board")):
                _post_status_digest_to_board_safe(
                    primary_root, goal_ev, repo_config=eff_rc, exclude_private=excl_priv_mw
                )

    return {
        "ok": bool(waves) and all(bool(w["result"].get("ok")) for w in waves),
        "repo_root": str(primary_root),
        "frozen": False,
        "canary_active": canary_active,
        "cooloff_active": bool(cooloff_state.get("cooloff_active")),
        "requested_max_waves": requested_waves,
        "effective_max_waves": eff_waves,
        "cap_reasons": cap_reasons,
        "tier3_halt_reason": tier3_halt_reason,
        "gate_reason": waves[-1]["result"].get("gate_reason") if waves else "no_waves_executed",
        "waves_executed": len(waves),
        "total_dispatched": total_dispatched,
        "session": {
            "session_cost_usd": round(float(mw_session["session_cost_usd"]), 6),
            "session_cards_dispatched": int(mw_session["session_cards_dispatched"]),
            "session_wall_minutes": round(max(0.0, (time.monotonic() - float(mw_session["session_start_monotonic"])) / 60.0), 4),
            "max_cost_usd": max_cost_usd_mw,
            "max_cards": max_cards_mw,
            "max_wall_minutes": max_wall_minutes_mw,
        },
        "waves": waves,
    }


def dispatch_from_reflex(
    repo_root: Path | str | None = None,
    *,
    epic_path: Path | str | None = None,
    reflex_event: dict[str, Any] | None = None,
    event_overrides: list[dict[str, Any]] | None = None,
    budget_cap_usd: float | None = None,
    spent_usd: float | None = None,
    dry_run: bool = False,
    card_id: str | None = None,
    exclude_private: bool = False,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
    **dispatch_kwargs: Any,
) -> dict[str, Any]:
    """Bridge local ``$0`` reflex evaluation (``cns_reflex.evaluate_reflexes``) into guarded dispatch."""
    primary_root = _resolve_repo_root(repo_root, epic_path)
    eff_rc = repo_config if repo_config is not None else cns_config.load_repo_config(repo_root=primary_root)
    eff_mp = cns_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)

    ks_active = is_kill_switch_active(primary_root)
    pre_sync: dict[str, Any] | None = None
    if not dry_run:
        pre_sync = _sync_board_boundary(
            primary_root,
            repo_config=eff_rc,
            master_policy=eff_mp,
            pull_only=True,
        )
    paused = is_board_paused(primary_root)
    frozen = cns_mandates.is_autopilot_frozen(primary_root)
    eff_reflex_epic = ""
    eff_reflex_uid = None
    if isinstance(reflex_event, Mapping):
        eff_reflex_epic = str(reflex_event.get("epic_id") or reflex_event.get("epic") or "").strip()
        raw_ruid = str(reflex_event.get("card_uid") or "").strip()
        if raw_ruid:
            eff_reflex_uid = raw_ruid
    if not eff_reflex_epic and epic_path is not None and str(epic_path).strip():
        ep_p = Path(epic_path).expanduser()
        if ep_p.name in ("_cns", "_eos"):
            ep_p = ep_p.parent
        eff_reflex_epic = cns_config.epic_display_name(ep_p).strip()
    fence_active = is_rollback_fence_active(
        primary_root,
        card_id=card_id,
        epic_id=eff_reflex_epic or None,
        card_uid=eff_reflex_uid,
    )
    if frozen or ks_active or paused or fence_active:
        deny_reason = (
            "deny_autopilot_frozen"
            if frozen
            else (
                "deny_kill_switch"
                if ks_active
                else ("deny_board_paused" if paused else "deny_rollback_fence_active")
            )
        )
        return {
            "ok": False,
            "repo_root": str(primary_root),
            "gate_reason": deny_reason,
            "reflex_eval": None,
            "dispatch": None,
        }

    budget_state = evaluate_budget_state(
        primary_root,
        budget_cap_usd=budget_cap_usd,
        spent_usd=spent_usd,
        master_policy=eff_mp,
        repo_config=eff_rc,
        is_new_launch=True,
        kill_switch_active=ks_active,
    )
    overrides = list(event_overrides) if event_overrides is not None else ([reflex_event] if reflex_event is not None else None)
    reflex_res = cns_reflex.evaluate_reflexes(
        primary_root,
        epic_dir=epic_path,
        dry_run=bool(dry_run),
        exclude_private=exclude_private,
        budget_band=str(budget_state["spend_band"]),
        kill_switch_active=ks_active,
        board_paused=paused,
        event_overrides=overrides,
    )

    wake_records = list(reflex_res.get("wake_recommendations") or reflex_res.get("wake_records") or [])
    if overrides is not None and not wake_records and not card_id:
        return {
            "ok": False,
            "repo_root": str(primary_root),
            "gate_reason": "deny_reflex_no_wake",
            "reflex_eval": reflex_res,
            "dispatch": None,
        }

    target_card = card_id
    if not target_card and wake_records:
        first_cid = str(wake_records[0].get("card_id") or "").strip()
        if first_cid:
            target_card = first_cid

    dispatch_res = dispatch_epic(
        primary_root,
        epic_path=epic_path,
        dry_run=dry_run,
        budget_cap_usd=budget_cap_usd,
        spent_usd=spent_usd,
        card_id=target_card,
        exclude_private=exclude_private,
        master_policy=eff_mp,
        repo_config=eff_rc,
        **dispatch_kwargs,
    )
    return {
        "ok": bool(dispatch_res.get("ok")),
        "repo_root": str(primary_root),
        "gate_reason": dispatch_res.get("gate_reason"),
        "reflex_eval": reflex_res,
        "dispatch": dispatch_res,
    }


def validate(epic: Any, cards: dict[str, Any], rep: Any) -> None:
    """Validate optional ``autopilot:`` block in repo config when module is enabled."""
    repo_root = Path(epic.repo_root or epic.root).resolve()
    rc = cns_config.load_repo_config(repo_root=repo_root)
    ap_cfg = rc.get("autopilot") if isinstance(rc, dict) else None
    if ap_cfg is not None and not isinstance(ap_cfg, dict):
        rep.errors.append("autopilot: cns_repo_config.yaml 'autopilot' section must be a mapping")
        return
    if isinstance(ap_cfg, dict) and "max_workers" in ap_cfg and ap_cfg["max_workers"] is not None:
        mw = ap_cfg["max_workers"]
        if isinstance(mw, bool) or not isinstance(mw, int) or mw < 1:
            rep.errors.append("autopilot: autopilot.max_workers must be an integer >= 1")
    if isinstance(ap_cfg, dict) and "followons" in ap_cfg and ap_cfg["followons"] is not None:
        fo_cfg = ap_cfg["followons"]
        if not isinstance(fo_cfg, dict):
            rep.errors.append("autopilot: autopilot.followons must be a mapping")
        else:
            if "enabled" in fo_cfg and fo_cfg["enabled"] is not None and not isinstance(fo_cfg["enabled"], bool):
                rep.errors.append("autopilot: autopilot.followons.enabled must be a boolean")
            if "max_auto_promoted_per_wave" in fo_cfg and fo_cfg["max_auto_promoted_per_wave"] is not None:
                mfo = fo_cfg["max_auto_promoted_per_wave"]
                if isinstance(mfo, bool) or not isinstance(mfo, int) or mfo < 0:
                    rep.errors.append("autopilot: autopilot.followons.max_auto_promoted_per_wave must be an integer >= 0")


def _site_snapshot_reporting_summary(
    root: Path,
    *,
    repo_config: dict[str, Any],
    exclude_private: bool,
) -> dict[str, Any]:
    rep_cfg: dict[str, Any] = {}
    try:
        rep_cfg = cns_config.load_autopilot_reporting_config(repo_config)
        rep = cns_autopilot_kernel.build_autopilot_status_report(
            root,
            since="24h",
            history=5,
            include_markdown=False,
            exclude_private=exclude_private,
            repo_config=repo_config,
        )
    except (cns_autopilot_kernel.AutopilotKernelError, cns_config.SwarmCNSConfigError) as exc:
        return {
            "ok": False,
            "error": cns_autopilot_kernel.scrub_secrets(str(exc)),
            "exclude_private": exclude_private,
            "config": rep_cfg,
            "state": "stopped_breaker",
            "escalation_tier": 3,
            "history": [],
        }
    out = {
        "ok": True,
        "exclude_private": exclude_private,
        "config": rep_cfg,
        "state": rep["state"],
        "escalation_tier": rep["escalation_tier"],
        "summary_one_liner": rep["summary_one_liner"],
        "active_run": rep["active_run"],
        "progress_since_last_report": rep["progress_since_last_report"],
        "breakers": rep["breakers"],
        "blockers": rep["blockers"],
        "why_stopped": rep["why_stopped"],
        "what_succeeded": rep["what_succeeded"],
        "question_for_human": rep["question_for_human"],
        "resume_command": rep["resume_command"],
        "history": rep["history"],
        "latest": rep["history"][0] if rep["history"] else None,
        "status_md_path": "<local-only>" if exclude_private else rep["status_md_path"],
        "log_path": "<local-only>" if exclude_private else rep["log_path"],
    }
    if exclude_private:
        out["redacted"] = True
        if isinstance(out.get("latest"), dict) and isinstance(out["latest"].get("budget"), dict):
            out["latest"]["budget"]["spent_usd_24h"] = None
            out["latest"]["budget"]["session_cost_usd"] = None
            out["latest"]["budget"]["redacted"] = True
        for row in out.get("history") or ():
            if isinstance(row, dict) and isinstance(row.get("budget"), dict):
                row["budget"]["spent_usd_24h"] = None
                row["budget"]["session_cost_usd"] = None
                row["budget"]["redacted"] = True
    return out


def site_snapshot(repo_root: Any, *, exclude_private: bool = False) -> dict[str, Any]:
    """Return strictly JSON-primitive Dashboard projection under ``snapshot['modules']['autopilot']``."""
    root = Path(repo_root).expanduser().resolve()
    rc = cns_config.load_repo_config(repo_root=root)
    ks_active = is_kill_switch_active(root)
    rep_summary = _site_snapshot_reporting_summary(root, repo_config=rc, exclude_private=exclude_private)
    rep_brk = rep_summary.get("breakers") if isinstance(rep_summary.get("breakers"), Mapping) else {}
    q_cards_snap = list(rep_brk.get("quarantined_cards") or [])
    consec_snap = int(rep_brk.get("consecutive_failures") or 0)
    max_consec_snap = int(rep_brk.get("max_consecutive_failures") or cns_autopilot_kernel.DEFAULT_MAX_CONSECUTIVE_FAILURES)
    if exclude_private:
        return {
            "enabled": _is_module_enabled(root, repo_config=rc),
            "exclude_private": True,
            "kill_switch_active": ks_active,
            "board_paused": is_board_paused(root),
            "quarantined_cards": q_cards_snap,
            "consecutive_failures": consec_snap,
            "max_consecutive_failures": max_consec_snap,
            "budget": {
                "spent_usd": None,
                "cap_usd": None,
                "spend_band": "redacted",
                "action": "redacted",
                "reason": "exclude_private_redacted",
                "allows_launch": False,
                "downshift_worker": False,
                "hard_cap_breached": False,
                "kill_switch_active": ks_active,
                "redacted": True,
            },
            "results_ledger": {
                "total_wins": 0,
                "total_losses": 0,
                "total_outcomes": 0,
                "win_rate": 0.0,
                "retained_count": 0,
                "max_entries": 0,
                "exclude_private": True,
                "recent": [],
                "redacted": True,
            },
            "runners": sorted(runners.BUILTIN_RUNNER_NAMES),
            "reporting": rep_summary,
        }
    ledger = cns_autopilot_kernel.ResultsLedger(root)
    summary = ledger.summarize(exclude_private=True, limit=10)
    try:
        budget = evaluate_budget_state(root, repo_config=rc, is_new_launch=False, kill_switch_active=ks_active)
    except cns_autopilot_kernel.AutopilotPolicyError:
        budget = cns_device.get_current_budget_band(root, repo_config=rc, is_new_launch=False)
    try:
        runner_names = [r["name"] for r in runners.list_runners(root)]
    except (runners.AutopilotRunnerValidationError, cns_autopilot_kernel.AutopilotPolicyError):
        runner_names = sorted(runners.BUILTIN_RUNNER_NAMES)
    journal_data = cns_autopilot_kernel.load_autopilot_journal(root)
    active_runs = [
        run for run in (journal_data.get("entries") or {}).values()
        if isinstance(run, dict) and str(run.get("phase") or "") in cns_autopilot_kernel.JOURNAL_ACTIVE_PHASES
    ]
    return {
        "enabled": _is_module_enabled(root, repo_config=rc),
        "exclude_private": False,
        "kill_switch_active": ks_active,
        "board_paused": is_board_paused(root),
        "autopilot_frozen": cns_mandates.is_autopilot_frozen(root),
        "canary_active": cns_mandates.is_canary_active(root),
        "cooloff_active": bool(cns_mandates.get_cooloff_state(root).get("cooloff_active")),
        "quarantined_cards": q_cards_snap,
        "consecutive_failures": consec_snap,
        "max_consecutive_failures": max_consec_snap,
        "journal_active_count": len(active_runs),
        "budget": budget,
        "results_ledger": summary,
        "runners": runner_names,
        "reporting": rep_summary,
    }


def _handle_dispatch(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = _resolve_repo_root(getattr(args, "repo", None), getattr(args, "epic", None))
    verify_raw = getattr(args, "verify_cmd", None)
    verify_cmd = shlex.split(verify_raw) if verify_raw else None
    common_kwargs: dict[str, Any] = {
        "epic_path": getattr(args, "epic", None),
        "dry_run": bool(getattr(args, "dry_run", False)),
        "once": bool(getattr(args, "once", True)),
        "max_workers": getattr(args, "max_workers", None),
        "profile_name": str(getattr(args, "profile", cns_autopilot_kernel.DEFAULT_CAPABILITY_PROFILE)),
        "runner_name": str(getattr(args, "runner", "dry-run")),
        "budget_cap_usd": getattr(args, "budget_cap_usd", None),
        "spent_usd": getattr(args, "spent_usd", None),
        "card_id": getattr(args, "card", None),
        "timeout_seconds": float(getattr(args, "timeout", DEFAULT_RUNNER_TIMEOUT_SECONDS)),
        "grace_seconds": float(getattr(args, "grace_seconds", DEFAULT_WATCHDOG_GRACE_SECONDS)),
        "exclude_private": bool(getattr(args, "exclude_private", False)),
        "verify_cmd": verify_cmd,
        "auto_pr_enabled": True if getattr(args, "auto_pr", False) else None,
        "self_heal_enabled": True if getattr(args, "self_heal", False) else None,
        "max_cost_usd": getattr(args, "max_cost_usd", None),
        "max_cards": getattr(args, "max_cards", None),
        "max_wall_minutes": getattr(args, "max_wall_minutes", None),
        "allow_shared_epic": bool(getattr(args, "allow_shared_epic", False)),
        "llm_proxy_enabled": True if getattr(args, "llm_proxy", False) else None,
    }
    if getattr(args, "from_reflex", False):
        res = dispatch_from_reflex(repo_root, **common_kwargs)
    elif getattr(args, "multi_wave", False):
        res = dispatch_multi_wave(repo_root, max_waves=getattr(args, "max_waves", None), **common_kwargs)
    else:
        res = dispatch_epic(repo_root, **common_kwargs)

    if getattr(args, "as_json", False):
        print(json.dumps(res, indent=2))
    else:
        if getattr(args, "multi_wave", False):
            print(
                f"autopilot multi-wave (waves={res.get('waves_executed')}/{res.get('effective_max_waves')}, "
                f"gate={res.get('gate_reason')}): {res.get('total_dispatched')} card(s)"
            )
        elif getattr(args, "from_reflex", False):
            inner = res.get("dispatch") or {}
            print(f"autopilot from-reflex (gate={res.get('gate_reason')}): {len(inner.get('dispatched') or [])} card(s)")
        else:
            print(
                f"autopilot dispatch (gate={res['gate_reason']}, profile={res['profile']['name']}, "
                f"runner={res['runner']['name']}, workers={res['clamped_max_workers']}, "
                f"budget={res['budget']['spend_band']}/{res['budget']['action']}): "
                f"{len(res['dispatched'])} card(s)"
            )
            for item in res["dispatched"]:
                print(f"  - {item['card_uid']}: {item['outcome']} ({item.get('reason', 'dry_run')})")
    return 0 if res.get("ok") else 1


def register_cli(subparsers: Any, _common_parent: Any) -> None:
    """Register ``epic.py dispatch ...`` subcommand when ``autopilot`` module is enabled."""
    dp = subparsers.add_parser(
        "dispatch",
        help="run opt-in local Autopilot dispatch loop over ready cards in isolated worktrees",
    )
    dp.add_argument("--epic", type=Path, default=None, help="optional target epic folder or ID")
    dp.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
    dp.add_argument("--dry-run", dest="dry_run", action="store_true", help="evaluate gates and preview dispatch without mutating")
    dp.add_argument("--once", action="store_true", default=True, help="run a single bounded dispatch pass (default)")
    dp.add_argument("--multi-wave", dest="multi_wave", action="store_true", help="run bounded multi-wave DAG dispatch")
    dp.add_argument("--max-waves", dest="max_waves", type=int, default=None, help="requested multi-wave cap (clamped by Canary/Cooloff/Arbiter policy)")
    dp.add_argument("--from-reflex", dest="from_reflex", action="store_true", help="evaluate local $0 reflexes before dispatching")
    dp.add_argument("--max-workers", dest="max_workers", type=int, default=None, help="requested parallel worker cap (clamped by policy)")
    dp.add_argument("--profile", default=cns_autopilot_kernel.DEFAULT_CAPABILITY_PROFILE, help="capability profile (basic, engineer, or local custom)")
    dp.add_argument("--runner", default="dry-run", help="declarative runner name (dry-run, mock, claude-code, codex, antigravity, opencode, cursor-agent, ollama, custom-local)")
    dp.add_argument("--allow-shared-epic", dest="allow_shared_epic", action="store_true", help="opt-in to run multiple concurrent dispatchers on the same epic")
    dp.add_argument("--llm-proxy", dest="llm_proxy", action="store_true", help="enable opt-in parent-process loopback token-isolated LLM proxy")
    dp.add_argument("--budget-cap-usd", dest="budget_cap_usd", type=float, default=None, help="daily budget cap in USD (clamped by master_policy)")
    dp.add_argument("--max-cost-usd", dest="max_cost_usd", type=float, default=None, help="session-scoped maximum cost cap in USD")
    dp.add_argument("--max-cards", dest="max_cards", type=int, default=None, help="session-scoped maximum cards dispatched cap")
    dp.add_argument("--max-wall-minutes", dest="max_wall_minutes", type=float, default=None, help="session-scoped maximum wall-clock duration in minutes")
    dp.add_argument("--spent-usd", dest="spent_usd", type=float, default=None, help="optional explicit spend override in USD")
    dp.add_argument("--card", default=None, help="optional specific ready card ID to dispatch")
    dp.add_argument("--verify-cmd", dest="verify_cmd", default=None, help="optional local verification command to run inside card worktree")
    dp.add_argument("--self-heal", dest="self_heal", action="store_true", help="enable bounded 3A self-heal retries on verify failure")
    dp.add_argument("--auto-pr", dest="auto_pr", action="store_true", help="enable guarded 3D draft PR open after cross-model PASS")
    dp.add_argument("--timeout", type=float, default=DEFAULT_RUNNER_TIMEOUT_SECONDS, help="runner wall-clock timeout in seconds")
    dp.add_argument("--grace-seconds", dest="grace_seconds", type=float, default=DEFAULT_WATCHDOG_GRACE_SECONDS, help="SIGTERM->SIGKILL grace window (default 5.0s)")
    dp.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="exclude private streams and private ledger entries")
    dp.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    dp.set_defaults(_module_handler=_handle_dispatch)


__all__ = [
    "AutopilotDispatchError",
    "CARD_SCHEMA",
    "DEFAULT_BUDGET_CAP_USD",
    "DEFAULT_HEARTBEAT_SECONDS",
    "DEFAULT_RUNNER_TIMEOUT_SECONDS",
    "DEFAULT_WATCHDOG_GRACE_SECONDS",
    "EXTRA_STAGES",
    "MODULE_NAME",
    "archive_and_rewind_failed_run",
    "consume_autopilot_followons",
    "dispatch_epic",
    "dispatch_from_reflex",
    "dispatch_multi_wave",
    "evaluate_budget_state",
    "is_board_paused",
    "is_kill_switch_active",
    "is_rollback_fence_active",
    "load_autopilot_followons_config",
    "module_metadata",
    "open_guarded_autopilot_pr",
    "reconcile_autopilot_crash_journal",
    "register_cli",
    "site_snapshot",
    "tombstone_results_ledger",
    "validate",
]
