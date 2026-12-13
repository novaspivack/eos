"""Opt-in Antigravity ``/swarm`` Wave Supervisor Bridge for ``modules/autopilot/``.

Pure Python 3.9+ stdlib + core ``framework/`` modules only.
100% ZERO-NETWORK inside ``modules/autopilot/``: all Antigravity loopback
``ConversationService`` probes/calls are delegated to ``framework/cns_control_loops.py``
(which routes strictly over loopback via ``cns_llm_router``) or an injected
callable adapter, with clean automatic fallback to ``ThreadPoolExecutor``.

Key invariants:
  - Registers Autopilot wave supervisor presence with ``role="autopilot"``,
    ``managed_by_autopilot=True``, ``supervisor_run_id=<run_id>``, and
    ``supervised_by_autopilot=True`` scoped strictly to the bounded wave's
    ready cards (capped by ``max_workers`` and budget reservations).
  - Enforces single-owner authority via ``cns_control_loops`` before launch:
    unsupervised manual ``/swarm`` sessions on the target epic ALWAYS block
    uncoordinated Autopilot, even when ``swarm_count == 1``.
  - Propagates kill-switch, board pause, and ``post_verify`` freeze
    (``queue_next_wave_hold``) within ``<= 5s``.
  - Falls back cleanly to native ``ThreadPoolExecutor`` whenever Antigravity
    ``ConversationService`` loopback is unavailable (e.g., headless CI / SSH).
"""

from __future__ import annotations

import concurrent.futures
import os
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "cns_control_loops.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_control_loops  # noqa: E402


DEFAULT_MAX_HALT_POLL_SECONDS = 0.25
MAX_ABORT_PROPAGATION_SECONDS = 4.5


@dataclass(frozen=True)
class SupervisedWaveConfig:
    """Configuration for a bounded Autopilot-supervised ``/swarm`` wave."""

    epic_id: str | None = None
    supervisor_run_id: str = field(default_factory=lambda: f"ap-swarm-{uuid.uuid4().hex[:12]}")
    supervisor_agent: str = "autopilot-swarm-supervisor"
    max_workers: int = 2
    poll_interval_seconds: float = DEFAULT_MAX_HALT_POLL_SECONDS
    abort_grace_seconds: float = MAX_ABORT_PROPAGATION_SECONDS
    ls_address: str | None = None
    csrf_token: str | None = None
    conversation_id: str | None = None


def _extract_job_card_id(job: Any) -> str:
    if isinstance(job, Mapping):
        card = job.get("card")
        if hasattr(card, "id"):
            return str(getattr(card, "id") or "").strip()
        return str(job.get("card_id") or job.get("id") or "").strip()
    if hasattr(job, "id"):
        return str(getattr(job, "id") or "").strip()
    return str(job or "").strip()


def _extract_job_epic_id(job: Any, default_epic: str | None) -> str | None:
    if isinstance(job, Mapping):
        ep = job.get("ep") or job.get("epic")
        if hasattr(ep, "name"):
            val = str(getattr(ep, "name") or "").strip()
            if val:
                return val
        val = str(job.get("epic_id") or "").strip()
        if val:
            return val
    return str(default_epic).strip() if default_epic else None


def _extract_job_owns_paths(job: Any) -> list[str]:
    if isinstance(job, Mapping):
        card = job.get("card")
        if hasattr(card, "lst"):
            try:
                return [str(p).strip() for p in card.lst("owns_paths") if str(p).strip()]
            except Exception:  # noqa: BLE001
                pass
        raw = job.get("owns_paths")
        if isinstance(raw, (list, tuple, set)):
            return [str(p).strip() for p in raw if str(p).strip()]
    return []


def register_supervised_swarm_presence(
    repo_root: Path | str,
    *,
    supervisor_agent: str,
    supervisor_run_id: str,
    epic_id: str | None = None,
    wave_card_ids: Sequence[str] = (),
    owns_paths: Sequence[str] = (),
    max_workers: int = 1,
    status: str = "active",
    phase: str | None = None,
    role_override: str = "autopilot",
    session_id_override: str | None = None,
) -> dict[str, Any]:
    """Register or release Autopilot-supervised ``/swarm`` presence in ``.cns-board/presence.json``."""
    root = cns_board.resolve_primary_repo_root(Path(repo_root).expanduser().resolve())
    clean_run_id = str(supervisor_run_id or "").strip()
    if not clean_run_id:
        raise ValueError("supervisor_run_id is required")
    cards_clean = [str(c).strip() for c in wave_card_ids if str(c).strip()]
    card_tag = cards_clean[0] if len(cards_clean) == 1 else (",".join(cards_clean[:4]) or None)
    clean_owns = [str(p).strip() for p in owns_paths if str(p).strip()]
    note_str = (
        f"supervised_by_autopilot=True supervisor_run_id={clean_run_id} "
        f"max_workers={max(1, int(max_workers))}"
    )
    eff_sid = str(session_id_override or "").strip() or clean_run_id
    initial_role = "worker" if role_override == "worker" else "coordinator"

    rec = cns_board.record_presence(
        root,
        agent=supervisor_agent,
        status=status,
        role=initial_role,
        tool="antigravity-swarm",
        session_id=eff_sid,
        epic=epic_id,
        card=card_tag,
        owns_paths=clean_owns if status == "active" else None,
        pid=os.getpid(),
        managed_by_autopilot=True,
        phase=phase,
        note=note_str,
    )

    # Atomically stamp role, supervisor_run_id, supervised_by_autopilot, and wave metadata under board_lock.
    with cns_board.board_lock(root) as bdir:
        sessions = cns_board._load_presence_unlocked(bdir)
        rec_key = str(rec.get("key") or "").strip()
        target_rec = sessions.get(rec_key) if rec_key else None
        if target_rec is None:
            for cand in sessions.values():
                if (
                    str(cand.get("agent") or "") == supervisor_agent
                    and str(cand.get("session_id") or "") == eff_sid
                ):
                    target_rec = cand
                    break
        if isinstance(target_rec, dict):
            target_rec["role"] = role_override
            target_rec["managed_by_autopilot"] = True
            target_rec["supervisor_run_id"] = clean_run_id
            target_rec["supervised_by_autopilot"] = True
            target_rec["wave_card_ids"] = list(cards_clean)
            target_rec["max_workers"] = max(1, int(max_workers))
            cns_board._save_presence_unlocked(bdir, sessions)
            rec = dict(target_rec)
    return rec


def poll_bridge_halt_reason(
    repo_root: Path | str,
    *,
    epic_id: str | None = None,
    poll_halt_fn: Callable[[], Any] | None = None,
) -> str | None:
    """Return a halt reason if kill-switch, board pause, or post-verify freeze is active."""
    root = Path(repo_root).expanduser().resolve()
    try:
        ks_state = cns_board.get_kill_switch_state(root)
        if isinstance(ks_state, Mapping) and bool(ks_state.get("active", False)):
            return "kill_switch_active"
    except Exception:  # noqa: BLE001
        return "kill_switch_check_failed"
    try:
        bdir = cns_board.board_dir(root)
        ctrl_path = cns_board._control_path(bdir)
        ctrl = cns_board._load_control_readonly(ctrl_path)
        if bool(ctrl.get("paused", False)):
            return "board_paused"
    except Exception:  # noqa: BLE001
        return "board_pause_check_failed"
    if epic_id:
        try:
            if cns_control_loops._check_epic_post_verify_on_disk(root, epic_id):
                return "queue_next_wave_hold"
        except Exception:  # noqa: BLE001
            return "queue_next_wave_hold"
        try:
            ep_cf = cns_control_loops._normalize_epic_token(epic_id).casefold()
            for row in cns_board.list_presence(root):
                if (
                    cns_control_loops._normalize_epic_token(row.get("epic")).casefold() == ep_cf
                    and cns_control_loops._is_entry_post_verify(row)
                ):
                    return "queue_next_wave_hold"
        except Exception:  # noqa: BLE001
            pass
    if poll_halt_fn is not None:
        try:
            ext = poll_halt_fn()
            if ext:
                return str(ext) if isinstance(ext, str) else "external_halt_requested"
        except Exception:  # noqa: BLE001
            return "external_halt_error"
    return None


class AntigravitySwarmBridge:
    """Opt-in Antigravity ``/swarm`` wave supervisor with clean ``ThreadPoolExecutor`` fallback."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        config: SupervisedWaveConfig | None = None,
        conversation_service_adapter: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self.repo_root = cns_board.resolve_primary_repo_root(Path(repo_root).expanduser().resolve())
        self.config = config or SupervisedWaveConfig()
        self.conversation_service_adapter = conversation_service_adapter
        self.env = env

    def probe_conversation_service(self) -> dict[str, Any]:
        """Probe Antigravity loopback ``ConversationService`` availability without importing network libs here."""
        if self.conversation_service_adapter is not None:
            try:
                probe_res = self.conversation_service_adapter(
                    {
                        "action": "probe",
                        "supervisor_run_id": self.config.supervisor_run_id,
                        "epic_id": self.config.epic_id,
                    }
                )
                if isinstance(probe_res, Mapping):
                    avail = bool(probe_res.get("available", probe_res.get("ok", True)))
                    return {
                        "available": avail,
                        "reason": str(probe_res.get("reason") or ("reachable" if avail else "adapter_unavailable")),
                        "source": "adapter",
                    }
            except Exception as exc:  # noqa: BLE001
                return {"available": False, "reason": f"adapter_probe_error:{type(exc).__name__}", "source": "adapter"}

        return cns_control_loops.probe_antigravity_conversation_service(
            ls_address=self.config.ls_address,
            csrf_token=self.config.csrf_token,
            conversation_id=self.config.conversation_id,
            env=self.env,
            timeout_seconds=5,
        )

    def _bound_wave_jobs(
        self,
        jobs: Sequence[Any],
        *,
        max_workers: int,
        respect_budget_reservations: bool,
    ) -> list[Any]:
        eff_max = max(1, int(max_workers))
        if respect_budget_reservations:
            try:
                res_sum = cns_autopilot_kernel.get_budget_reservation_summary(self.repo_root)
                active_res = int(res_sum.get("active_reservations") or 0)
                if active_res > 0 and active_res < eff_max:
                    eff_max = max(1, active_res)
            except Exception:  # noqa: BLE001
                pass
        return list(jobs)[:eff_max]

    def run_wave(
        self,
        jobs: Sequence[Any],
        *,
        worker_fn: Callable[[Any], dict[str, Any]],
        epic_id: str | None = None,
        max_workers: int | None = None,
        poll_halt_fn: Callable[[], Any] | None = None,
        on_abort: Callable[[str], None] | None = None,
        respect_budget_reservations: bool = False,
        watcher_active: bool = True,
    ) -> dict[str, Any]:
        """Execute a bounded supervised wave via Antigravity ``/swarm`` or ``ThreadPoolExecutor`` fallback."""
        eff_epic = str(epic_id or self.config.epic_id or "").strip() or None
        if not eff_epic and jobs:
            eff_epic = _extract_job_epic_id(jobs[0], None)
        eff_max_workers = max(1, int(max_workers if max_workers is not None else self.config.max_workers))
        eff_poll_s = max(0.02, min(1.0, float(self.config.poll_interval_seconds)))
        eff_grace_s = max(0.2, min(MAX_ABORT_PROPAGATION_SECONDS, float(self.config.abort_grace_seconds)))
        run_id = self.config.supervisor_run_id
        wave_jobs = self._bound_wave_jobs(
            jobs,
            max_workers=eff_max_workers,
            respect_budget_reservations=respect_budget_reservations,
        )
        wave_card_ids = [cid for cid in (_extract_job_card_id(j) for j in wave_jobs) if cid]
        wave_owns: list[str] = []
        for j in wave_jobs:
            for p in _extract_job_owns_paths(j):
                if p not in wave_owns:
                    wave_owns.append(p)

        # Pre-flight halt / freeze check BEFORE registering or launching.
        pre_halt = poll_bridge_halt_reason(self.repo_root, epic_id=eff_epic, poll_halt_fn=poll_halt_fn)
        if pre_halt is not None:
            return {
                "ok": False,
                "bridge_mode": "halted_before_launch",
                "supervisor_run_id": run_id,
                "managed_by_autopilot": True,
                "supervised_by_autopilot": True,
                "epic_id": eff_epic,
                "wave_card_ids": wave_card_ids,
                "aborted": True,
                "abort_reason": pre_halt,
                "abort_elapsed_ms": 0.0,
                "fallback_reason": None,
                "gate_decision": "queue_next_wave_hold" if pre_halt == "queue_next_wave_hold" else pre_halt,
                "results": [],
            }

        # Enforce 1,600-state control-loop authority gate BEFORE launching.
        topo_info = cns_control_loops.detect_active_topology(
            self.repo_root,
            autopilot_enabled=True,
            target_epic=eff_epic,
        )
        target_has_swarm, ap_supervises = cns_control_loops.resolve_target_swarm_supervision(
            topo_info,
            target_epic=eff_epic,
            autopilot_enabled=True,
        )
        target_post_verify = (
            cns_control_loops._check_epic_post_verify_on_disk(self.repo_root, eff_epic)
            if eff_epic
            else False
        )
        gate_dec = cns_control_loops.evaluate_control_loop_authority_gate(
            topology=str(topo_info.get("topology") or "autopilot_reflex"),
            actor="autopilot",
            item_quarantined=False,
            target_swarm_post_verify=bool(target_post_verify),
            cyclic_loop_detected=False,
            watcher_active=bool(watcher_active),
            target_has_active_swarm=bool(target_has_swarm),
            autopilot_supervises_target=bool(ap_supervises),
        )
        if gate_dec != "allow_dispatch":
            return {
                "ok": False,
                "bridge_mode": "authority_denied",
                "supervisor_run_id": run_id,
                "managed_by_autopilot": True,
                "supervised_by_autopilot": False,
                "epic_id": eff_epic,
                "wave_card_ids": wave_card_ids,
                "aborted": True,
                "abort_reason": f"deny_control_loop:{gate_dec}",
                "abort_elapsed_ms": 0.0,
                "fallback_reason": None,
                "gate_decision": gate_dec,
                "results": [],
            }

        if not wave_jobs:
            return {
                "ok": True,
                "bridge_mode": "noop_empty_wave",
                "supervisor_run_id": run_id,
                "managed_by_autopilot": True,
                "supervised_by_autopilot": True,
                "epic_id": eff_epic,
                "wave_card_ids": [],
                "aborted": False,
                "abort_reason": None,
                "abort_elapsed_ms": None,
                "fallback_reason": None,
                "gate_decision": gate_dec,
                "results": [],
            }

        presence_registered = False
        try:
            register_supervised_swarm_presence(
                self.repo_root,
                supervisor_agent=self.config.supervisor_agent,
                supervisor_run_id=run_id,
                epic_id=eff_epic,
                wave_card_ids=wave_card_ids,
                owns_paths=wave_owns,
                max_workers=eff_max_workers,
                status="active",
            )
            presence_registered = True

            probe = self.probe_conversation_service()
            if probe.get("available"):
                bridge_res = self._execute_via_antigravity_swarm(
                    wave_jobs=wave_jobs,
                    wave_card_ids=wave_card_ids,
                    wave_owns=wave_owns,
                    epic_id=eff_epic,
                    max_workers=eff_max_workers,
                    run_id=run_id,
                    poll_interval_s=eff_poll_s,
                    abort_grace_s=eff_grace_s,
                    poll_halt_fn=poll_halt_fn,
                    on_abort=on_abort,
                )
                if bridge_res is not None:
                    bridge_res.setdefault("gate_decision", gate_dec)
                    return bridge_res
                fallback_reason = "antigravity_swarm_dispatch_unavailable"
            else:
                fallback_reason = str(probe.get("reason") or "conversation_service_unavailable")

            fb_res = self._execute_via_threadpool_fallback(
                wave_jobs=wave_jobs,
                wave_card_ids=wave_card_ids,
                epic_id=eff_epic,
                max_workers=eff_max_workers,
                run_id=run_id,
                poll_interval_s=eff_poll_s,
                abort_grace_s=eff_grace_s,
                poll_halt_fn=poll_halt_fn,
                on_abort=on_abort,
                worker_fn=worker_fn,
                fallback_reason=fallback_reason,
            )
            fb_res.setdefault("gate_decision", gate_dec)
            return fb_res
        finally:
            if presence_registered:
                try:
                    register_supervised_swarm_presence(
                        self.repo_root,
                        supervisor_agent=self.config.supervisor_agent,
                        supervisor_run_id=run_id,
                        epic_id=eff_epic,
                        wave_card_ids=wave_card_ids,
                        owns_paths=[],
                        max_workers=eff_max_workers,
                        status="released",
                        phase="released",
                    )
                except Exception:  # noqa: BLE001
                    pass

    def _execute_via_antigravity_swarm(
        self,
        *,
        wave_jobs: Sequence[Any],
        wave_card_ids: Sequence[str],
        wave_owns: Sequence[str],
        epic_id: str | None,
        max_workers: int,
        run_id: str,
        poll_interval_s: float,
        abort_grace_s: float,
        poll_halt_fn: Callable[[], Any] | None,
        on_abort: Callable[[str], None] | None,
    ) -> dict[str, Any] | None:
        stop_event = threading.Event()
        request_payload = {
            "action": "start_wave",
            "epic_id": epic_id,
            "card_ids": list(wave_card_ids),
            "owns_paths": list(wave_owns),
            "max_workers": max_workers,
            "managed_by_autopilot": True,
            "supervised_by_autopilot": True,
            "supervisor_run_id": run_id,
            "stop_event": stop_event,
        }

        def _invoke_adapter() -> dict[str, Any]:
            if self.conversation_service_adapter is not None:
                res = self.conversation_service_adapter(request_payload)
                return dict(res) if isinstance(res, Mapping) else {"ok": False, "error": "invalid_adapter_response"}
            brief = (
                f"/swarm Autopilot-supervised wave {run_id} for {epic_id or 'repo'}: "
                f"cards={list(wave_card_ids)} max_workers={max_workers} "
                f"managed_by_autopilot=True supervised_by_autopilot=True supervisor_run_id={run_id}"
            )
            rpc_res = cns_control_loops.invoke_antigravity_conversation_service(
                "SendUserAction",
                {
                    "text": brief,
                    "metadata": {
                        "managed_by_autopilot": True,
                        "supervised_by_autopilot": True,
                        "supervisor_run_id": run_id,
                        "epic_id": epic_id,
                        "card_ids": list(wave_card_ids),
                        "max_workers": max_workers,
                    },
                },
                ls_address=self.config.ls_address,
                csrf_token=self.config.csrf_token,
                conversation_id=self.config.conversation_id,
                env=self.env,
                timeout_seconds=5,
            )
            if rpc_res.get("error_code") == "transport_error":
                return {"ok": False, "transport_unavailable": True, "error": rpc_res.get("error")}
            return {
                "ok": bool(rpc_res.get("ok")),
                "results": list((rpc_res.get("data") or {}).get("results") or []),
                "rpc": rpc_res,
            }

        abort_reason: str | None = None
        abort_elapsed_ms: float | None = None
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            fut = pool.submit(_invoke_adapter)
            while not fut.done():
                halt = poll_bridge_halt_reason(self.repo_root, epic_id=epic_id, poll_halt_fn=poll_halt_fn)
                if halt is not None:
                    halt_t0 = time.monotonic()
                    abort_reason = halt
                    stop_event.set()
                    if self.conversation_service_adapter is not None:
                        try:
                            self.conversation_service_adapter(
                                {
                                    "action": "abort_wave",
                                    "epic_id": epic_id,
                                    "supervisor_run_id": run_id,
                                    "reason": halt,
                                }
                            )
                        except Exception:  # noqa: BLE001
                            pass
                    if on_abort is not None:
                        try:
                            on_abort(halt)
                        except Exception:  # noqa: BLE001
                            pass
                    deadline = halt_t0 + abort_grace_s
                    while not fut.done() and time.monotonic() < deadline:
                        time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
                    abort_elapsed_ms = round((time.monotonic() - halt_t0) * 1000.0, 3)
                    break
                time.sleep(poll_interval_s)

            if abort_reason is not None:
                partial_results: list[dict[str, Any]] = []
                if fut.done() and not fut.cancelled():
                    try:
                        out = fut.result()
                        if isinstance(out, Mapping):
                            partial_results = list(out.get("results") or [])
                    except Exception:  # noqa: BLE001
                        pass
                return {
                    "ok": False,
                    "bridge_mode": "antigravity_swarm",
                    "supervisor_run_id": run_id,
                    "managed_by_autopilot": True,
                    "supervised_by_autopilot": True,
                    "epic_id": epic_id,
                    "wave_card_ids": list(wave_card_ids),
                    "aborted": True,
                    "abort_reason": abort_reason,
                    "abort_elapsed_ms": abort_elapsed_ms,
                    "fallback_reason": None,
                    "results": partial_results,
                }

            try:
                raw_res = fut.result()
            except Exception:  # noqa: BLE001
                return None
        finally:
            pool.shutdown(wait=(abort_reason is None), cancel_futures=(abort_reason is not None))

        if isinstance(raw_res, Mapping) and raw_res.get("transport_unavailable"):
            return None
        results = list(raw_res.get("results") or []) if isinstance(raw_res, Mapping) else []
        ok_flag = bool(raw_res.get("ok", True)) if isinstance(raw_res, Mapping) else False
        return {
            "ok": ok_flag,
            "bridge_mode": "antigravity_swarm",
            "supervisor_run_id": run_id,
            "managed_by_autopilot": True,
            "supervised_by_autopilot": True,
            "epic_id": epic_id,
            "wave_card_ids": list(wave_card_ids),
            "aborted": False,
            "abort_reason": None,
            "abort_elapsed_ms": None,
            "fallback_reason": None,
            "results": results,
        }

    def _execute_via_threadpool_fallback(
        self,
        *,
        wave_jobs: Sequence[Any],
        wave_card_ids: Sequence[str],
        epic_id: str | None,
        max_workers: int,
        run_id: str,
        poll_interval_s: float,
        abort_grace_s: float,
        poll_halt_fn: Callable[[], Any] | None,
        on_abort: Callable[[str], None] | None,
        worker_fn: Callable[[Any], dict[str, Any]],
        fallback_reason: str,
    ) -> dict[str, Any]:
        pool_workers = min(max_workers, max(1, len(wave_jobs)))
        results: list[dict[str, Any]] = []
        abort_reason: str | None = None
        abort_elapsed_ms: float | None = None

        pool = concurrent.futures.ThreadPoolExecutor(max_workers=pool_workers)
        try:
            futs = [pool.submit(worker_fn, job) for job in wave_jobs]
            pending = set(futs)
            while pending:
                halt = poll_bridge_halt_reason(self.repo_root, epic_id=epic_id, poll_halt_fn=poll_halt_fn)
                if halt is not None:
                    halt_t0 = time.monotonic()
                    abort_reason = halt
                    for pf in pending:
                        pf.cancel()
                    if on_abort is not None:
                        try:
                            on_abort(halt)
                        except Exception:  # noqa: BLE001
                            pass
                    deadline = halt_t0 + abort_grace_s
                    while pending and time.monotonic() < deadline:
                        done_now, pending = concurrent.futures.wait(
                            pending,
                            timeout=min(0.05, max(0.0, deadline - time.monotonic())),
                        )
                        for df in done_now:
                            if not df.cancelled():
                                try:
                                    res_item = df.result()
                                    if isinstance(res_item, dict):
                                        results.append(res_item)
                                except Exception:  # noqa: BLE001
                                    pass
                    abort_elapsed_ms = round((time.monotonic() - halt_t0) * 1000.0, 3)
                    break

                done_now, pending = concurrent.futures.wait(pending, timeout=poll_interval_s)
                for df in done_now:
                    res_item = df.result()
                    if isinstance(res_item, dict):
                        results.append(res_item)
        finally:
            pool.shutdown(wait=(abort_reason is None), cancel_futures=(abort_reason is not None))

        if abort_reason is not None:
            return {
                "ok": False,
                "bridge_mode": "fallback_threadpool",
                "supervisor_run_id": run_id,
                "managed_by_autopilot": True,
                "supervised_by_autopilot": True,
                "epic_id": epic_id,
                "wave_card_ids": list(wave_card_ids),
                "aborted": True,
                "abort_reason": abort_reason,
                "abort_elapsed_ms": abort_elapsed_ms,
                "fallback_reason": fallback_reason,
                "results": results,
            }

        return {
            "ok": bool(results) and all(bool(r.get("ok")) for r in results),
            "bridge_mode": "fallback_threadpool",
            "supervisor_run_id": run_id,
            "managed_by_autopilot": True,
            "supervised_by_autopilot": True,
            "epic_id": epic_id,
            "wave_card_ids": list(wave_card_ids),
            "aborted": False,
            "abort_reason": None,
            "abort_elapsed_ms": None,
            "fallback_reason": fallback_reason,
            "results": results,
        }


def run_supervised_swarm_wave(
    repo_root: Path | str,
    jobs: Sequence[Any],
    *,
    worker_fn: Callable[[Any], dict[str, Any]],
    epic_id: str | None = None,
    supervisor_run_id: str | None = None,
    supervisor_agent: str = "autopilot-swarm-supervisor",
    max_workers: int = 2,
    poll_interval_seconds: float = DEFAULT_MAX_HALT_POLL_SECONDS,
    abort_grace_seconds: float = MAX_ABORT_PROPAGATION_SECONDS,
    poll_halt_fn: Callable[[], Any] | None = None,
    on_abort: Callable[[str], None] | None = None,
    conversation_service_adapter: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    env: Mapping[str, str] | None = None,
    respect_budget_reservations: bool = False,
    watcher_active: bool = True,
) -> dict[str, Any]:
    """Run one bounded Autopilot-supervised Antigravity ``/swarm`` wave (with ``ThreadPoolExecutor`` fallback)."""
    cfg = SupervisedWaveConfig(
        epic_id=epic_id,
        supervisor_run_id=supervisor_run_id or f"ap-swarm-{uuid.uuid4().hex[:12]}",
        supervisor_agent=supervisor_agent,
        max_workers=max(1, int(max_workers)),
        poll_interval_seconds=poll_interval_seconds,
        abort_grace_seconds=abort_grace_seconds,
    )
    bridge = AntigravitySwarmBridge(
        repo_root,
        config=cfg,
        conversation_service_adapter=conversation_service_adapter,
        env=env,
    )
    return bridge.run_wave(
        jobs,
        worker_fn=worker_fn,
        epic_id=epic_id,
        max_workers=max_workers,
        poll_halt_fn=poll_halt_fn,
        on_abort=on_abort,
        respect_budget_reservations=respect_budget_reservations,
        watcher_active=watcher_active,
    )


__all__ = [
    "AntigravitySwarmBridge",
    "DEFAULT_MAX_HALT_POLL_SECONDS",
    "MAX_ABORT_PROPAGATION_SECONDS",
    "SupervisedWaveConfig",
    "poll_bridge_halt_reason",
    "register_supervised_swarm_presence",
    "run_supervised_swarm_wave",
]
