"""Opt-in local Autopilot supervisor (``eos dispatch``) for ``modules/autopilot/``.

Pure Python 3.9+ stdlib (+ optional PyYAML). ZERO LLM SDKs, ZERO network calls,
ZERO ``shell=True``, ZERO dynamic ``importlib``, ZERO edits to ``framework/``,
and ZERO nested ``epic_lock`` + ``board_lock`` acquisitions.

Integrates Layer-1 safety primitives from ``framework/eos_autopilot_kernel.py``:
  - ``evaluate_autopilot_dispatch_gate()``
  - ``evaluate_autopilot_capability_gate()`` / ``check_capability()``
  - ``evaluate_budget_pacing_gate()`` & ``classify_spend_band()``
  - ``MiddlewareChain`` with non-removable Layer-1 pre/post bookends
  - ``StartupContextMiddleware`` with bounded ``<untrusted_*>``-fenced memory
  - Symmetric positive/negative ``ResultsLedger`` (``.eos-local/results_ledger.json``, ``0o600``)
  - Isolated sibling worktrees (``eos_worktree``) and archive-before-reset
    rewind hook (``eos_rewind``) on runner failure, timeout, or kill-switch halt.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
import secrets
import sys
import time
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

import eos_autopilot_kernel  # noqa: E402
import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_privacy  # noqa: E402
import eos_rewind  # noqa: E402
import eos_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402

try:
    from . import runners, watchdog  # noqa: E402
except ImportError:
    import runners  # type: ignore[no-redef]
    import watchdog  # type: ignore[no-redef]


MODULE_NAME = "autopilot"
EXTRA_STAGES: tuple[str, ...] = ()
CARD_SCHEMA: dict[str, str] = {}

DEFAULT_BUDGET_CAP_USD = 20.0
DEFAULT_RUNNER_TIMEOUT_SECONDS = 300.0
DEFAULT_WATCHDOG_GRACE_SECONDS = watchdog.DEFAULT_GRACE_SECONDS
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
        return eos_worktree.resolve_primary_repo_root(Path(repo_root).expanduser().resolve())
    if epic_path is not None:
        ep = epic_mod.load_epic(epic_path)
        return eos_worktree.resolve_primary_repo_root(ep.repo_root or ep.root)
    return eos_worktree.resolve_primary_repo_root(Path.cwd())


def _is_module_enabled(
    repo_root: Path,
    *,
    repo_config: dict[str, Any] | None = None,
    override: bool | None = None,
    master_policy: dict[str, Any] | None = None,
) -> bool:
    if override is not None:
        return bool(override)
    cfg = repo_config if repo_config is not None else eos_config.load_repo_config(repo_root=repo_root)
    if not isinstance(cfg, dict):
        return False
    try:
        ap_cfg = eos_config.load_autopilot_config(cfg, master_policy=master_policy)
        return bool(ap_cfg.get("enabled", False))
    except eos_config.EosConfigError:
        return False


def is_kill_switch_active(repo_root: Path | str) -> bool:
    """Check ``.eos-local/kill_switch.json`` (or S1-06 ``eos_board.get_kill_switch_state``), fail-closed."""
    root = Path(repo_root).expanduser().resolve()
    getter = getattr(eos_board, "get_kill_switch_state", None)
    if callable(getter):
        try:
            res = getter(root)
            if isinstance(res, dict) and bool(res.get("active", False)):
                return True
        except Exception:  # noqa: BLE001
            return True

    local_dir = root / ".eos-local"
    if local_dir.is_symlink():
        return True
    ks_path = root / KILL_SWITCH_REL_PATH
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
        bdir = eos_board.board_dir(root)
        ctrl_path = eos_board._control_path(bdir)
        ctrl = eos_board._load_control_readonly(ctrl_path)
        return bool(ctrl.get("paused", False))
    except Exception:  # noqa: BLE001
        return True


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
    rc = repo_config if repo_config is not None else eos_config.load_repo_config(repo_root=root)
    mp = eos_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)

    # Monotonic daily cap resolution (can only tighten).
    caps: list[float] = []
    if budget_cap_usd is not None and not isinstance(budget_cap_usd, bool):
        val = float(budget_cap_usd)
        if not math.isfinite(val) or val < 0.0:
            raise AutopilotDispatchError(f"Invalid budget_cap_usd: {budget_cap_usd!r}")
        caps.append(val)

    mp_ap = eos_autopilot_kernel._extract_master_autopilot_section(mp)
    dev_quotas: dict[str, Any] | None = None
    try:
        dev_profile = eos_device.load_effective_device_profile(root)
        if isinstance(dev_profile, dict):
            dev_quotas = dev_profile.get("quotas") if isinstance(dev_profile.get("quotas"), dict) else dev_profile
    except Exception:  # noqa: BLE001
        dev_quotas = None

    for src in (
        rc.get("budget_pacing") if isinstance(rc, dict) else None,
        rc.get("autopilot") if isinstance(rc, dict) else None,
        mp if isinstance(mp, dict) else None,
        mp_ap,
        mp_ap.get("budget_pacing") if isinstance(mp_ap, dict) else None,
        mp.get("budget_pacing") if isinstance(mp, dict) else None,
        dev_quotas,
    ):
        found = _extract_cap_from_mapping(src)
        if found is not None:
            caps.append(found)

    bp_clamped = eos_config.load_budget_pacing_config(rc, master_policy=mp)
    eff_cap = min(caps) if caps else DEFAULT_BUDGET_CAP_USD

    amber_pct = float(bp_clamped["amber_pct"])
    orange_pct = float(bp_clamped["orange_pct"])
    red_pct = float(bp_clamped["red_pct"])

    eff_spent = 0.0
    if spent_usd is not None and not isinstance(spent_usd, bool):
        eff_spent = float(spent_usd)
    else:
        device_hook = getattr(eos_device, "get_current_budget_band", None)
        used_hook = False
        if callable(device_hook):
            try:
                hook_res = device_hook(root, cap_usd=eff_cap)
                if isinstance(hook_res, dict) and "spent_usd" in hook_res:
                    eff_spent = float(hook_res["spent_usd"])
                    used_hook = True
            except Exception:  # noqa: BLE001
                used_hook = False
        if not used_hook:
            try:
                summary = eos_device.summarize_rolling_24h_usage(root)
                eff_spent = float(summary.get("cost_usd_24h") or 0.0)
            except Exception:  # noqa: BLE001
                eff_spent = 0.0

    ks_active = is_kill_switch_active(root) if kill_switch_active is None else bool(kill_switch_active)
    hard_cap_breached = (eff_cap > 0.0 and eff_spent >= eff_cap) or (eff_cap <= 0.0 and eff_spent > 0.0)
    spend_band = eos_autopilot_kernel.classify_spend_band(
        eff_spent,
        eff_cap,
        amber_pct=amber_pct,
        orange_pct=orange_pct,
        red_pct=red_pct,
    )
    action, reason = eos_autopilot_kernel.evaluate_budget_pacing_gate(
        spend_band=spend_band,
        is_new_launch=is_new_launch,
        is_kill_switch_active=ks_active,
        hard_cap_breached=hard_cap_breached,
    )
    allows_launch = action in ("allow_full", "downshift_worker")
    return {
        "spent_usd": round(eff_spent, 6),
        "cap_usd": round(eff_cap, 6),
        "spend_band": spend_band,
        "action": action,
        "reason": reason,
        "allows_launch": allows_launch,
        "downshift_worker": action == "downshift_worker",
        "hard_cap_breached": hard_cap_breached,
        "kill_switch_active": ks_active,
    }


def _discover_epics_in_repo(repo_root: Path) -> list[epic_mod.Epic]:
    found: list[epic_mod.Epic] = []
    seen: set[Path] = set()
    for base in (repo_root / "specs", repo_root / "internal" / "specs", repo_root / "internal" / "founder-private"):
        if not base.is_dir():
            continue
        for cand in sorted(base.rglob("_eos")):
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
    if (cand_path / "_eos").is_dir() or (cand_path.name == "_eos" and cand_path.is_dir()):
        return [epic_mod.load_epic(cand_path)]
    matched = epic_mod.find_epic_folder(repo_root, raw_str)
    if matched is not None:
        return [epic_mod.load_epic(matched)]
    return [epic_mod.load_epic(epic_arg)]


def _select_ready_candidates(
    epics: Sequence[epic_mod.Epic],
    *,
    max_count: int,
    card_filter: str | None = None,
    exclude_private: bool = False,
    repo_root: Path,
) -> list[tuple[epic_mod.Epic, epic_mod.Card, bool]]:
    policy = eos_privacy.load_privacy_policy(repo_root)
    selected: list[tuple[epic_mod.Epic, epic_mod.Card, bool]] = []
    claimed_paths: list[str] = []

    for ep in epics:
        is_priv_epic = eos_privacy.is_epic_in_private_stream(repo_root, ep.root)
        cards, _errs = epic_mod.load_cards(ep)
        for c in cards.values():
            if epic_mod.is_card_claimed(c):
                claimed_paths.extend(c.lst("owns_paths"))

        for card in epic_mod.ready_cards(cards, repo_root=repo_root):
            if card_filter and card.id != card_filter:
                continue
            if epic_mod.is_card_claimed(card):
                continue
            q_allowed, _q_info = eos_autopilot_kernel.check_card_inbox_quarantine(
                card.meta,
                epic_root=ep.root,
                repo_root=repo_root,
            )
            if not q_allowed:
                continue
            is_priv_card = is_priv_epic or eos_privacy.card_matches_private_policy(
                card_meta=card.meta,
                policy=policy,
                repo_root=repo_root,
            )
            if exclude_private and is_priv_card:
                continue

            owns = card.lst("owns_paths")
            if owns and claimed_paths and eos_board.find_path_overlaps(owns, claimed_paths):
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
) -> tuple[tuple[str, ...], dict[str, str], str | None, tuple[int, ...]]:
    prefix_list = list(spec.command)
    stdin_text: str | None = None
    extra_env: dict[str, str] = {}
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
        extra_env["EOS_AUTOPILOT_PROMPT"] = prompt_text

    clean_argv = runners.validate_runner_argv(prefix_list, prompt_arg_indices=prompt_arg_indices)
    env = runners.build_runner_env(
        allow_env=spec.allow_env,
        extra_env=extra_env,
        base_env=base_env,
        repo_root=repo_root,
        worktree_path=worktree_path,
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
    has_git = eos_worktree.resolve_git_common_dir(primary_root) is not None
    if has_git and worktree_path.is_dir():
        res = eos_rewind.rewind_worktree(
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
            arch = eos_rewind.archive_failed_attempt(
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
    attempts_dir = primary_root / ".eos-local" / "attempts" / epic_id / card_id
    attempts_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = attempts_dir / f"epoch_{claim_epoch}.json"
    payload = {
        "version": 1,
        "epic_id": epic_id,
        "card_id": card_id,
        "claim_epoch": claim_epoch,
        "failure_category": failure_category,
        "reason": eos_autopilot_kernel.scrub_secrets(reason)[:280],
        "worktree": str(worktree_path),
        "archived_only": True,
    }
    eos_autopilot_kernel._atomic_write_json_0600(receipt_path, payload)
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
    raw = eos_rewind.compute_secret_safe_diffstat(wt_path, base_ref="HEAD")
    return {
        "files_changed": int(raw.get("files_changed") or 0),
        "insertions": int(raw.get("insertions") or 0),
        "deletions": int(raw.get("deletions") or 0),
    }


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
    profile: eos_autopilot_kernel.CapabilityProfile,
    chain: eos_autopilot_kernel.MiddlewareChain,
    ctx_mw: eos_autopilot_kernel.StartupContextMiddleware,
    ledger: eos_autopilot_kernel.ResultsLedger,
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
) -> dict[str, Any]:
    card_uid = f"{ep.name}/{card.id}"
    owns_paths = card.lst("owns_paths")
    worker_session_id = session_id or f"autopilot-{os.getpid()}-{ep.name}-{card.id}-e{claim_epoch}-{secrets.token_hex(3)}"

    startup_ctx = ctx_mw.build_context(
        active_card={
            "id": card.id,
            "uid": card_uid,
            "epic_id": ep.name,
            "title": card.title,
            "status": "in_progress",
            "stage": card.stage,
            "lane": card.opt("lane") or "",
            "owns_paths": owns_paths,
            "depends_on": card.deps,
            "is_private": is_private,
        },
        active_epic={"id": ep.name, "title": ep.name},
        ledger=ledger,
        exclude_private=exclude_private,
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
            session_id=worker_session_id,
            force=True,
            expected_claim_epoch=claim_epoch,
            note=f"Autopilot before_tool denied ({before_dec.reason}); rewound",
        )
        ledger.record_outcome(
            "loss",
            card_uid=card_uid,
            card_id=card.id,
            epic_id=ep.name,
            summary=f"before_tool denied: {before_dec.reason}",
            reason=before_dec.reason,
            diffstat={"files_changed": 0, "insertions": 0, "deletions": 0},
            runner=runner_spec.name,
            profile=profile.name,
            duration_seconds=0.0,
            cost_usd=0.0,
            attempt_epoch=claim_epoch,
            is_private=is_private,
        )
        return {
            "card_uid": card_uid,
            "card_id": card.id,
            "epic_id": ep.name,
            "ok": False,
            "outcome": "loss",
            "reason": before_dec.reason,
            "worktree": str(worktree_path),
            "branch": branch_name,
            "rewind": rewind_res,
        }

    def _combined_halt_poll() -> str:
        if is_kill_switch_active(primary_root):
            return "kill_switch_active"
        if is_board_paused(primary_root):
            return "board_paused"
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
    presence_registered = False

    def _on_spawn(pid: int, pgid: int) -> None:
        nonlocal presence_registered
        eos_board.record_presence(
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
            profile=profile.name,
            runner=runner_spec.name,
            budget_band=budget_state["spend_band"],
            managed_by_autopilot=True,
        )
        presence_registered = True

    try:
        wd_res = watchdog.run_with_watchdog(
            argv,
            cwd=worktree_path,
            env=child_env,
            timeout_seconds=eff_timeout,
            grace_seconds=grace_seconds,
            poll_halt_fn=_combined_halt_poll,
            stdin_text=stdin_text,
            repo_root=primary_root,
            on_spawn=_on_spawn,
            prompt_arg_indices=prompt_arg_indices,
        )
    finally:
        if presence_registered:
            try:
                eos_board.record_presence(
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
                    profile=profile.name,
                    runner=runner_spec.name,
                    managed_by_autopilot=True,
                )
            except Exception:  # noqa: BLE001
                pass

    diffstat = _compute_count_diffstat(worktree_path, has_git)
    duration_s = round(float(wd_res["elapsed_ms"]) / 1000.0, 3)

    hook_denied_reason = ""
    if wd_res["exit_code"] == 0 and not wd_res["halted"]:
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
        else:
            finish_dec = chain.run_hook(
                "on_finish",
                payload={"outcome": "win", "card_uid": card_uid, "diffstat": diffstat},
                context=_refresh_hook_ctx(),
            )
            if not finish_dec.allow or finish_dec.halt:
                hook_denied_reason = f"on_finish_denied:{finish_dec.reason}"

        if not hook_denied_reason:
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
                duration_seconds=duration_s,
                cost_usd=0.0,
                attempt_epoch=claim_epoch,
                is_private=is_private,
            )
            return {
                "card_uid": card_uid,
                "card_id": card.id,
                "epic_id": ep.name,
                "ok": True,
                "outcome": "win",
                "reason": "runner_succeeded",
                "worktree": str(worktree_path),
                "branch": branch_name,
                "diffstat": diffstat,
                "watchdog": wd_res,
            }

    # Failure, timeout, kill-switch/board-paused halt, or post-hook denial -> archive-before-reset rewind & record loss.
    fail_reason = hook_denied_reason or wd_res["halt_reason"] or f"runner_exit_{wd_res['exit_code']}"
    fail_cat = "stalled_dirty" if (wd_res["halted"] or hook_denied_reason) else "verify_fail"
    if not hook_denied_reason:
        chain.run_hook(
            "on_obstacle",
            payload={"reason": fail_reason, "exit_code": wd_res["exit_code"], "halted": wd_res["halted"]},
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
        session_id=worker_session_id,
        force=True,
        expected_claim_epoch=claim_epoch,
        note=f"Autopilot failed/halted ({fail_reason}); archived & rewound",
    )
    ledger.record_outcome(
        "loss",
        card_uid=card_uid,
        card_id=card.id,
        epic_id=ep.name,
        summary=f"Runner {runner_spec.name} failed/halted: {fail_reason}",
        reason=fail_reason,
        diffstat=diffstat,
        runner=runner_spec.name,
        profile=profile.name,
        duration_seconds=duration_s,
        cost_usd=0.0,
        attempt_epoch=claim_epoch,
        is_private=is_private,
    )
    return {
        "card_uid": card_uid,
        "card_id": card.id,
        "epic_id": ep.name,
        "ok": False,
        "outcome": "loss",
        "reason": fail_reason,
        "worktree": str(worktree_path),
        "branch": branch_name,
        "diffstat": diffstat,
        "watchdog": wd_res,
        "rewind": rewind_res,
    }


def dispatch_epic(
    repo_root: Path | str | None = None,
    *,
    epic_path: Path | str | None = None,
    dry_run: bool = False,
    once: bool = True,
    max_workers: int | None = None,
    profile_name: str = eos_autopilot_kernel.DEFAULT_CAPABILITY_PROFILE,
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
) -> dict[str, Any]:
    """Run one bounded Autopilot dispatch pass through Layer-1 safety gates and local runners."""
    primary_root = _resolve_repo_root(repo_root, epic_path)
    eff_rc = repo_config if repo_config is not None else eos_config.load_repo_config(repo_root=primary_root)
    eff_mp = eos_autopilot_kernel._effective_master_policy_dict(master_policy=master_policy)

    mod_enabled = _is_module_enabled(
        primary_root,
        repo_config=eff_rc,
        override=module_enabled,
        master_policy=eff_mp,
    )
    profile = eos_autopilot_kernel.load_capability_profile(
        profile_name,
        repo_root=primary_root,
        master_policy=eff_mp,
        repo_config=eff_rc,
        strict_permissions=False,
    )
    runner_spec = runners.resolve_runner(runner_name, repo_root=primary_root)

    ks_active = is_kill_switch_active(primary_root)
    paused = is_board_paused(primary_root)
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
    if budget_state["downshift_worker"]:
        clamped_workers = min(clamped_workers, 1)

    has_git = eos_worktree.resolve_git_common_dir(primary_root) is not None
    requires_isolation = (not dry_run) or (clamped_workers > 1)
    worktree_isolated = bool(use_worktree and has_git) if requires_isolation else bool(use_worktree)

    active_managed = 0
    used_agent_names: set[str] = set()
    try:
        for rec in eos_board.list_presence(primary_root, include_inactive=False):
            if not isinstance(rec, dict):
                continue
            ag_name = str(rec.get("agent") or "").strip()
            if ag_name:
                used_agent_names.add(ag_name)
            if bool(rec.get("managed_by_autopilot", False)):
                active_managed += 1
    except Exception:  # noqa: BLE001
        active_managed = 0
        used_agent_names = set()
    available_slots = max(0, clamped_workers - active_managed)
    within_cap = active_managed < clamped_workers

    epics = _resolve_target_epics(primary_root, epic_path)
    candidates = _select_ready_candidates(
        epics,
        max_count=max(1, available_slots),
        card_filter=card_id,
        exclude_private=exclude_private,
        repo_root=primary_root,
    ) if available_slots > 0 else []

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
    if has_candidate:
        first_ep, first_card, _first_priv = candidates[0]
        q_clear, q_details = eos_autopilot_kernel.check_card_inbox_quarantine(
            first_card.meta,
            epic_root=first_ep.root,
            repo_root=primary_root,
        )
        cap_ok, cap_reason = eos_autopilot_kernel.check_capability(
            profile,
            required_cap,
            target_paths=first_card.lst("owns_paths"),
            repo_config=eff_rc,
            master_policy=eff_mp,
        )
        if cap_ok and not dry_run and has_git:
            wt_cap_ok, wt_cap_reason = eos_autopilot_kernel.check_capability(
                profile,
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
                    allowed_q, info_q = eos_autopilot_kernel.check_card_inbox_quarantine(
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
        cap_ok, cap_reason = eos_autopilot_kernel.check_capability(
            profile,
            required_cap,
            repo_config=eff_rc,
            master_policy=eff_mp,
        )

    gate_allowed, gate_reason = eos_autopilot_kernel.evaluate_autopilot_dispatch_gate(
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
    )

    chain = eos_autopilot_kernel.MiddlewareChain(
        primary_root,
        profile=profile,
        master_policy=eff_mp,
        repo_config=eff_rc,
        base_env=base_env,
    )
    ctx_mw = eos_autopilot_kernel.StartupContextMiddleware(primary_root, exclude_private=exclude_private)
    ledger = eos_autopilot_kernel.ResultsLedger(primary_root)

    base_summary: dict[str, Any] = {
        "ok": False,
        "dry_run": bool(dry_run),
        "once": bool(once),
        "repo_root": str(primary_root),
        "module_enabled": mod_enabled,
        "profile": profile.to_dict(),
        "runner": runner_spec.to_dict(),
        "requested_max_workers": requested_workers,
        "clamped_max_workers": clamped_workers,
        "budget": budget_state,
        "gate_allowed": gate_allowed,
        "gate_reason": gate_reason,
        "capability_reason": cap_reason,
        "worktree_isolated": worktree_isolated,
        "candidate_cards": [f"{ep.name}/{c.id}" for ep, c, _ in candidates],
        "dispatched": [],
    }

    if not gate_allowed:
        base_summary["ok"] = (gate_reason == "deny_card_not_ready_or_claimed" and not card_id)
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
        return base_summary

    if dry_run:
        previews: list[dict[str, Any]] = []
        for ep, card, is_priv in candidates:
            card_uid = f"{ep.name}/{card.id}"
            ctx_pkt = ctx_mw.build_context(
                active_card={"id": card.id, "uid": card_uid, "epic_id": ep.name, "title": card.title, "status": "todo"},
                active_epic={"id": ep.name, "title": ep.name},
                ledger=ledger,
                exclude_private=exclude_private,
            )
            previews.append(
                {
                    "card_uid": card_uid,
                    "card_id": card.id,
                    "epic_id": ep.name,
                    "is_private": is_priv,
                    "outcome": "dry_run_preview",
                    "startup_context_chars": ctx_pkt["char_count"],
                }
            )
        base_summary["ok"] = True
        base_summary["dispatched"] = previews
        return base_summary

    # Sequential claim & worktree spawn to eliminate epic_lock contention and cross-lock risk.
    try:
        for rec in eos_board.list_presence(primary_root, include_inactive=False):
            if isinstance(rec, dict):
                ag_name = str(rec.get("agent") or "").strip()
                if ag_name:
                    used_agent_names.add(ag_name)
    except Exception:  # noqa: BLE001
        pass

    claimed_jobs: list[dict[str, Any]] = []
    for ep, card, is_priv in candidates[:available_slots]:
        q_ok_loop, _q_info_loop = eos_autopilot_kernel.check_card_inbox_quarantine(
            card.meta,
            epic_root=ep.root,
            repo_root=primary_root,
        )
        if not q_ok_loop:
            continue
        card_ok, c_reason = eos_autopilot_kernel.check_capability(
            profile,
            required_cap,
            target_paths=card.lst("owns_paths"),
            repo_config=eff_rc,
            master_policy=eff_mp,
        )
        if not card_ok:
            continue
        slot = 1
        while f"{agent_prefix}-{slot}" in used_agent_names:
            slot += 1
        worker_agent = f"{agent_prefix}-{slot}"
        used_agent_names.add(worker_agent)
        next_epoch = epic_mod.card_claim_epoch(card) + 1
        worker_session_id = f"autopilot-{os.getpid()}-{ep.name}-{card.id}-e{next_epoch}-{secrets.token_hex(3)}"
        epic_mod.claim_card(
            ep,
            card.id,
            agent=worker_agent,
            session_id=worker_session_id,
            note=f"Autopilot dispatch ({profile.name}/{runner_spec.name})",
            worktree="auto" if has_git else None,
            owns_paths=card.lst("owns_paths") or None,
        )
        refreshed_cards, _ = epic_mod.load_cards(ep)
        claimed_card = refreshed_cards[card.id]
        claim_epoch = epic_mod.card_claim_epoch(claimed_card)
        wt_raw = claimed_card.opt("worktree")
        if wt_raw:
            wt_path = epic_mod.card_worktree_path(ep, wt_raw)
        else:
            wt_path = primary_root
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
            }
        )

    results: list[dict[str, Any]] = []
    if len(claimed_jobs) == 1:
        job = claimed_jobs[0]
        results.append(
            _execute_claimed_card_worker(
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
                profile=profile,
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
            )
        )
    elif len(claimed_jobs) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(claimed_jobs)) as pool:
            futs = [
                pool.submit(
                    _execute_claimed_card_worker,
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
                    profile=profile,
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
                )
                for job in claimed_jobs
            ]
            for fut in futs:
                results.append(fut.result())

    base_summary["dispatched"] = results
    base_summary["ok"] = bool(results) and all(bool(r.get("ok")) for r in results)
    return base_summary


def validate(epic: Any, cards: dict[str, Any], rep: Any) -> None:
    """Validate optional ``autopilot:`` block in repo config when module is enabled."""
    repo_root = Path(epic.repo_root or epic.root).resolve()
    rc = eos_config.load_repo_config(repo_root=repo_root)
    ap_cfg = rc.get("autopilot") if isinstance(rc, dict) else None
    if ap_cfg is not None and not isinstance(ap_cfg, dict):
        rep.errors.append("autopilot: eos_repo_config.yaml 'autopilot' section must be a mapping")
        return
    if isinstance(ap_cfg, dict) and "max_workers" in ap_cfg and ap_cfg["max_workers"] is not None:
        mw = ap_cfg["max_workers"]
        if isinstance(mw, bool) or not isinstance(mw, int) or mw < 1:
            rep.errors.append("autopilot: autopilot.max_workers must be an integer >= 1")


def site_snapshot(repo_root: Any, *, exclude_private: bool = False) -> dict[str, Any]:
    """Return strictly JSON-primitive Dashboard projection under ``snapshot['modules']['autopilot']``."""
    root = Path(repo_root).expanduser().resolve()
    rc = eos_config.load_repo_config(repo_root=root)
    ks_active = is_kill_switch_active(root)
    if exclude_private:
        return {
            "enabled": _is_module_enabled(root, repo_config=rc),
            "exclude_private": True,
            "kill_switch_active": ks_active,
            "board_paused": is_board_paused(root),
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
        }
    ledger = eos_autopilot_kernel.ResultsLedger(root)
    summary = ledger.summarize(exclude_private=True, limit=10)
    try:
        budget = evaluate_budget_state(root, repo_config=rc, is_new_launch=False, kill_switch_active=ks_active)
    except eos_autopilot_kernel.AutopilotPolicyError:
        budget = eos_device.get_current_budget_band(root, repo_config=rc, is_new_launch=False)
    try:
        runner_names = [r["name"] for r in runners.list_runners(root)]
    except (runners.AutopilotRunnerValidationError, eos_autopilot_kernel.AutopilotPolicyError):
        runner_names = sorted(runners.BUILTIN_RUNNER_NAMES)
    return {
        "enabled": _is_module_enabled(root, repo_config=rc),
        "exclude_private": False,
        "kill_switch_active": ks_active,
        "board_paused": is_board_paused(root),
        "budget": budget,
        "results_ledger": summary,
        "runners": runner_names,
    }


def _handle_dispatch(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = _resolve_repo_root(getattr(args, "repo", None), getattr(args, "epic", None))
    res = dispatch_epic(
        repo_root,
        epic_path=getattr(args, "epic", None),
        dry_run=bool(getattr(args, "dry_run", False)),
        once=bool(getattr(args, "once", True)),
        max_workers=getattr(args, "max_workers", None),
        profile_name=str(getattr(args, "profile", eos_autopilot_kernel.DEFAULT_CAPABILITY_PROFILE)),
        runner_name=str(getattr(args, "runner", "dry-run")),
        budget_cap_usd=getattr(args, "budget_cap_usd", None),
        spent_usd=getattr(args, "spent_usd", None),
        card_id=getattr(args, "card", None),
        timeout_seconds=float(getattr(args, "timeout", DEFAULT_RUNNER_TIMEOUT_SECONDS)),
        grace_seconds=float(getattr(args, "grace_seconds", DEFAULT_WATCHDOG_GRACE_SECONDS)),
        exclude_private=bool(getattr(args, "exclude_private", False)),
    )
    if getattr(args, "as_json", False):
        print(json.dumps(res, indent=2))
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
    dp.add_argument("--max-workers", dest="max_workers", type=int, default=None, help="requested parallel worker cap (clamped by policy)")
    dp.add_argument("--profile", default=eos_autopilot_kernel.DEFAULT_CAPABILITY_PROFILE, help="capability profile (basic, engineer, or local custom)")
    dp.add_argument("--runner", default="dry-run", help="declarative runner name (dry-run, mock, claude-code, codex, antigravity, opencode, custom-local)")
    dp.add_argument("--budget-cap-usd", dest="budget_cap_usd", type=float, default=None, help="daily budget cap in USD (clamped by master_policy)")
    dp.add_argument("--spent-usd", dest="spent_usd", type=float, default=None, help="optional explicit spend override in USD")
    dp.add_argument("--card", default=None, help="optional specific ready card ID to dispatch")
    dp.add_argument("--timeout", type=float, default=DEFAULT_RUNNER_TIMEOUT_SECONDS, help="runner wall-clock timeout in seconds")
    dp.add_argument("--grace-seconds", dest="grace_seconds", type=float, default=DEFAULT_WATCHDOG_GRACE_SECONDS, help="SIGTERM->SIGKILL grace window (default 5.0s)")
    dp.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="exclude private streams and private ledger entries")
    dp.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    dp.set_defaults(_module_handler=_handle_dispatch)


__all__ = [
    "AutopilotDispatchError",
    "CARD_SCHEMA",
    "DEFAULT_BUDGET_CAP_USD",
    "DEFAULT_RUNNER_TIMEOUT_SECONDS",
    "DEFAULT_WATCHDOG_GRACE_SECONDS",
    "EXTRA_STAGES",
    "MODULE_NAME",
    "archive_and_rewind_failed_run",
    "dispatch_epic",
    "evaluate_budget_state",
    "is_board_paused",
    "is_kill_switch_active",
    "module_metadata",
    "register_cli",
    "site_snapshot",
    "validate",
]
