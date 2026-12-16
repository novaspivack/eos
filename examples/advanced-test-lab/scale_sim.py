#!/usr/bin/env python3
"""20-50 Agent Swarm Scale Simulation & Contention/Chaos Benchmark Harness for SwarmCNS.

Executes a reproducible, zero-network, $0 local benchmark across ``N`` (20-50+) real OS
worker processes contending under POSIX ``flock`` inside a clean-room disposable Git
repository across 5 verification planes:

1. Plane 1 - High-Contention CAS Claim Storm (overlapping ready cards)
2. Plane 2 - ``claim_epoch`` Monotonic Fencing & Stale-Holder Rejection
3. Plane 3 - ``strict_path_locks`` (``owns_paths``) Disjointness Under Parallel Claims
4. Plane 4 - ``.cns-board/`` Message & Presence Storm (with rollover & monotonic ``ack``)
5. Plane 5 - Seeded Chaos Fault Injection (``--chaos``): dirty linked-worktree secret-redacted
   ``cns diff``, ``cns rewind`` Negative Memory recovery, stale ``.git/index.lock``
   detection/safety checks, and ``epic.py validate --strict`` verification.

Usage:
    python3 examples/advanced-test-lab/scale_sim.py --agents 20 --cards 40 --seed 42 --chaos --json
    python3 examples/advanced-test-lab/scale_sim.py --agents 50 --cards 40 --seed 42 --chaos --json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_diff  # noqa: E402
import cns_doctor  # noqa: E402
import cns_rewind  # noqa: E402
import cns_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
import yaml  # noqa: E402

EPIC_ID = "EPIC_001_SCL"
_MSG_MARKER_RE = re.compile(r"\[scale-sim:([^:\]]+):(\d+)\]")


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
        env=env,
        timeout=30,
    )


def _reset_caches() -> None:
    cns_config._CONFIG = None
    cns_board.clear_caches()


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil(pct * len(ordered))) - 1))
    return ordered[idx]


def _wait_flag(flag_path: Path, timeout_s: float = 35.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while not flag_path.is_file():
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.002)
    return True


def _wait_all_flags(flag_paths: list[Path], timeout_s: float = 40.0) -> bool:
    deadline = time.monotonic() + timeout_s
    pending = list(flag_paths)
    while pending:
        pending = [p for p in pending if not p.is_file()]
        if not pending:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.004)
    return True


def _build_worker_env(tmp_root: Path, repo: Path, agent: str, agent_idx: int) -> dict[str, str]:
    env = dict(os.environ)
    worker_home = tmp_root / f"home_{agent_idx:03d}"
    worker_home.mkdir(parents=True, exist_ok=True)
    env["HOME"] = str(worker_home)
    env["CNS_AGENT"] = agent
    env[cns_config.CONFIG_ENV_VAR] = str(repo / "cns" / "cns_repo_config.yaml")
    yaml_parent = str(Path(yaml.__file__).resolve().parent.parent)
    existing_pp = env.get("PYTHONPATH", "")
    parts = [yaml_parent, str(FRAMEWORK_DIR)]
    if existing_pp:
        parts.append(existing_pp)
    env["PYTHONPATH"] = os.pathsep.join(parts)
    return env


def _worker_entrypoint(args: argparse.Namespace) -> int:
    """Run all 4 concurrent contention planes inside a single OS worker process."""
    repo = Path(args.repo).resolve()
    ep_dir = repo / "specs" / EPIC_ID
    barrier_dir = Path(args.barrier_dir).resolve()
    out_path = Path(args.out).resolve()
    plan_path = Path(args.plan).resolve()

    agent = args.agent
    idx = int(args.idx)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    _reset_caches()
    ep = epic_mod.load_epic(ep_dir)

    result: dict[str, Any] = {
        "agent": agent,
        "idx": idx,
        "pid": os.getpid(),
        "plane1": {
            "attempts": 0,
            "wins": 0,
            "refusals": 0,
            "unexpected_errors": [],
            "won_cards": [],
            "latencies_ms": [],
        },
        "plane2": {
            "stale_rejections": 0,
            "stale_releases_rejected": 0,
            "stolen_claims": 0,
            "valid_releases": 0,
            "valid_reclaims": 0,
            "unexpected_errors": [],
        },
        "plane3": {
            "attempts": 0,
            "wins": 0,
            "path_lock_refusals": 0,
            "won_cards": [],
            "unexpected_errors": [],
        },
        "plane4": {
            "presence_ok": False,
            "posts_ok": 0,
            "posted_markers": [],
            "ack_monotonic_ok": False,
            "final_ack_id": "",
            "unexpected_errors": [],
        },
    }

    (barrier_dir / f"ready_{idx:03d}.flag").write_text(f"{os.getpid()}\n", encoding="utf-8")

    # ------------------------------------------------------------------
    # Plane 1: High-Contention CAS Claim Storm
    # ------------------------------------------------------------------
    if not _wait_flag(barrier_dir / "phase1_go.flag"):
        result["plane1"]["unexpected_errors"].append("Timed out waiting for phase1_go.flag")
        out_path.write_text(json.dumps(result), encoding="utf-8")
        return 1

    session_id = f"sess-scale-{agent}"
    for cid in plan["plane1_cards"]:
        result["plane1"]["attempts"] += 1
        t0 = time.perf_counter()
        try:
            epic_mod.claim_card(
                ep,
                cid,
                agent=agent,
                expected_claim_epoch=0,
                session_id=session_id,
                ack_precedence="scale_sim_storm",
                note=f"Plane 1 claim storm by {agent}",
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            result["plane1"]["wins"] += 1
            result["plane1"]["won_cards"].append(cid)
            result["plane1"]["latencies_ms"].append(round(dt_ms, 3))
        except (epic_mod.CardClaimedError, epic_mod.StaleClaimEpochError):
            dt_ms = (time.perf_counter() - t0) * 1000.0
            result["plane1"]["refusals"] += 1
            result["plane1"]["latencies_ms"].append(round(dt_ms, 3))
        except Exception as exc:  # noqa: BLE001
            dt_ms = (time.perf_counter() - t0) * 1000.0
            result["plane1"]["latencies_ms"].append(round(dt_ms, 3))
            result["plane1"]["unexpected_errors"].append(f"{cid}: {type(exc).__name__}: {exc}")

    (barrier_dir / f"phase1_done_{idx:03d}.flag").write_text("1\n", encoding="utf-8")

    # ------------------------------------------------------------------
    # Plane 2: claim_epoch Monotonic Fencing & Stale-Holder Rejection
    # ------------------------------------------------------------------
    if not _wait_flag(barrier_dir / "phase2_go.flag"):
        result["plane2"]["unexpected_errors"].append("Timed out waiting for phase2_go.flag")
        out_path.write_text(json.dumps(result), encoding="utf-8")
        return 1

    for action in plan["plane2_actions"]:
        cid = action["card_id"]
        op = action["op"]
        exp_epoch = int(action["expected_epoch"])
        if op == "stale_claim":
            try:
                epic_mod.claim_card(
                    ep,
                    cid,
                    agent=agent,
                    expected_claim_epoch=exp_epoch,
                    session_id=session_id,
                    ack_precedence="scale_sim_fence",
                    note=f"Stale claim probe epoch={exp_epoch}",
                )
                result["plane2"]["stolen_claims"] += 1
                result["plane2"]["unexpected_errors"].append(
                    f"Stale claim succeeded on {cid} with expected_claim_epoch={exp_epoch}"
                )
            except (epic_mod.StaleClaimEpochError, epic_mod.CardClaimedError):
                result["plane2"]["stale_rejections"] += 1
            except Exception as exc:  # noqa: BLE001
                result["plane2"]["unexpected_errors"].append(f"stale_claim {cid}: {type(exc).__name__}: {exc}")
        elif op == "stale_release":
            try:
                epic_mod.release_card(
                    ep,
                    cid,
                    status="todo",
                    agent=action.get("pretend_agent") or agent,
                    expected_claim_epoch=exp_epoch,
                    session_id=session_id,
                    note=f"Stale release probe epoch={exp_epoch}",
                )
                result["plane2"]["stolen_claims"] += 1
                result["plane2"]["unexpected_errors"].append(
                    f"Stale release succeeded on {cid} with expected_claim_epoch={exp_epoch}"
                )
            except (epic_mod.StaleClaimEpochError, epic_mod.CardClaimedError, epic_mod.ForkedSessionError):
                result["plane2"]["stale_releases_rejected"] += 1
            except Exception as exc:  # noqa: BLE001
                result["plane2"]["unexpected_errors"].append(f"stale_release {cid}: {type(exc).__name__}: {exc}")
        elif op == "valid_release":
            try:
                epic_mod.release_card(
                    ep,
                    cid,
                    status="todo",
                    agent=agent,
                    expected_claim_epoch=exp_epoch,
                    session_id=session_id,
                    note=f"Valid release at epoch={exp_epoch}",
                )
                result["plane2"]["valid_releases"] += 1
            except Exception as exc:  # noqa: BLE001
                result["plane2"]["unexpected_errors"].append(f"valid_release {cid}: {type(exc).__name__}: {exc}")

    (barrier_dir / f"phase2_done_{idx:03d}.flag").write_text("1\n", encoding="utf-8")

    # Sub-barrier 2b: valid reclaim at epoch=4 vs stale challengers at epoch=3
    if not _wait_flag(barrier_dir / "phase2b_go.flag"):
        result["plane2"]["unexpected_errors"].append("Timed out waiting for phase2b_go.flag")
        out_path.write_text(json.dumps(result), encoding="utf-8")
        return 1

    for action in plan["plane2b_actions"]:
        cid = action["card_id"]
        op = action["op"]
        exp_epoch = int(action["expected_epoch"])
        if op == "valid_reclaim":
            try:
                epic_mod.claim_card(
                    ep,
                    cid,
                    agent=agent,
                    expected_claim_epoch=exp_epoch,
                    session_id=session_id,
                    ack_precedence="scale_sim_reclaim",
                    note=f"Valid reclaim at epoch={exp_epoch}",
                )
                result["plane2"]["valid_reclaims"] += 1
            except Exception as exc:  # noqa: BLE001
                result["plane2"]["unexpected_errors"].append(f"valid_reclaim {cid}: {type(exc).__name__}: {exc}")
        elif op == "stale_reclaim":
            try:
                epic_mod.claim_card(
                    ep,
                    cid,
                    agent=agent,
                    expected_claim_epoch=exp_epoch,
                    session_id=session_id,
                    ack_precedence="scale_sim_stale_reclaim",
                    note=f"Stale reclaim probe at epoch={exp_epoch}",
                )
                result["plane2"]["stolen_claims"] += 1
                result["plane2"]["unexpected_errors"].append(
                    f"Stale reclaim succeeded on {cid} with expected_claim_epoch={exp_epoch}"
                )
            except (epic_mod.StaleClaimEpochError, epic_mod.CardClaimedError):
                result["plane2"]["stale_rejections"] += 1
            except Exception as exc:  # noqa: BLE001
                result["plane2"]["unexpected_errors"].append(f"stale_reclaim {cid}: {type(exc).__name__}: {exc}")

    (barrier_dir / f"phase2b_done_{idx:03d}.flag").write_text("1\n", encoding="utf-8")

    # ------------------------------------------------------------------
    # Plane 3: strict_path_locks (owns_paths) Disjointness Under Parallel Claims
    # ------------------------------------------------------------------
    if not _wait_flag(barrier_dir / "phase3_go.flag"):
        result["plane3"]["unexpected_errors"].append("Timed out waiting for phase3_go.flag")
        out_path.write_text(json.dumps(result), encoding="utf-8")
        return 1

    for cid in plan["plane3_cards"]:
        result["plane3"]["attempts"] += 1
        try:
            epic_mod.claim_card(
                ep,
                cid,
                agent=agent,
                strict_paths=True,
                session_id=session_id,
                ack_precedence="scale_sim_path_locks",
                note=f"Plane 3 path-lock race by {agent}",
            )
            result["plane3"]["wins"] += 1
            result["plane3"]["won_cards"].append(cid)
        except epic_mod.CardClaimedError:
            result["plane3"]["path_lock_refusals"] += 1
        except Exception as exc:  # noqa: BLE001
            result["plane3"]["unexpected_errors"].append(f"{cid}: {type(exc).__name__}: {exc}")

    (barrier_dir / f"phase3_done_{idx:03d}.flag").write_text("1\n", encoding="utf-8")

    # ------------------------------------------------------------------
    # Plane 4: .cns-board/ Message & Presence Storm
    # ------------------------------------------------------------------
    if not _wait_flag(barrier_dir / "phase4_go.flag"):
        result["plane4"]["unexpected_errors"].append("Timed out waiting for phase4_go.flag")
        out_path.write_text(json.dumps(result), encoding="utf-8")
        return 1

    try:
        cns_board.record_presence(
            repo,
            agent=agent,
            role="worker",
            session_id=session_id,
            epic=EPIC_ID,
            note=f"Scale sim active presence ({agent})",
        )
        msgs_per_agent = int(plan["msgs_per_agent"])
        next_agent = str(plan["next_agent"])
        for m_idx in range(msgs_per_agent):
            marker = f"[scale-sim:{agent}:{m_idx}]"
            target = "@all" if (m_idx % 2 == 0) else f"@{next_agent}"
            cns_board.post_message(
                repo,
                from_agent=agent,
                to=target,
                kind="note",
                epic=EPIC_ID,
                session_id=session_id,
                message=f"{marker} high-concurrency board storm payload #{m_idx}",
                update_presence=True,
            )
            result["plane4"]["posts_ok"] += 1
            result["plane4"]["posted_markers"].append(marker)

        cns_board.record_presence(
            repo,
            agent=agent,
            role="worker",
            session_id=session_id,
            epic=EPIC_ID,
            note=f"Scale sim heartbeat 2 ({agent})",
        )
        result["plane4"]["presence_ok"] = True
    except Exception as exc:  # noqa: BLE001
        result["plane4"]["unexpected_errors"].append(f"post/presence: {type(exc).__name__}: {exc}")

    (barrier_dir / f"phase4_posts_done_{idx:03d}.flag").write_text("1\n", encoding="utf-8")

    if not _wait_flag(barrier_dir / "phase4_ack_go.flag"):
        result["plane4"]["unexpected_errors"].append("Timed out waiting for phase4_ack_go.flag")
        out_path.write_text(json.dumps(result), encoding="utf-8")
        return 1

    try:
        active_msgs = cns_board.read_messages(repo, limit=cns_board.MAX_BOARD_MESSAGES)
        if len(active_msgs) >= 3:
            older_id = str(active_msgs[0]["id"])
            mid_id = str(active_msgs[len(active_msgs) // 2]["id"])
            newer_id = str(active_msgs[-1]["id"])
            cns_board.ack_messages(repo, agent, up_to=mid_id)
            st_new = cns_board.ack_messages(repo, agent, up_to=newer_id)
            st_regress = cns_board.ack_messages(repo, agent, up_to=older_id)
            result["plane4"]["final_ack_id"] = str(st_regress.get("last_read_id") or "")
            result["plane4"]["ack_monotonic_ok"] = (
                st_new.get("last_read_id") == newer_id
                and st_regress.get("last_read_id") == newer_id
            )
        elif active_msgs:
            newest = str(active_msgs[-1]["id"])
            st_new = cns_board.ack_messages(repo, agent, up_to=newest)
            result["plane4"]["final_ack_id"] = str(st_new.get("last_read_id") or "")
            result["plane4"]["ack_monotonic_ok"] = st_new.get("last_read_id") == newest
    except Exception as exc:  # noqa: BLE001
        result["plane4"]["unexpected_errors"].append(f"ack: {type(exc).__name__}: {exc}")

    out_path.write_text(json.dumps(result), encoding="utf-8")
    return 0


def _audit_board_storage(
    repo: Path,
    *,
    expected_markers: set[str],
    expected_agents: list[str],
    expected_ack_ids: dict[str, str],
) -> dict[str, Any]:
    """Audit active + archived JSONL files, message completeness, presence, and cursors."""
    bdir = cns_board.board_dir(repo)
    msg_file = bdir / "messages.jsonl"
    jsonl_files: list[Path] = []
    if msg_file.is_file():
        jsonl_files.append(msg_file)
    archive_dir = bdir / "archive"
    if archive_dir.is_dir():
        jsonl_files.extend(sorted(archive_dir.rglob("*.jsonl")))

    corrupt_lines = 0
    seen_ids: set[str] = set()
    found_markers: set[str] = set()
    duplicate_markers = 0

    for jf in jsonl_files:
        for raw_line in jf.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                corrupt_lines += 1
                continue
            if not isinstance(obj, dict) or not obj.get("id") or not obj.get("ts"):
                corrupt_lines += 1
                continue
            seen_ids.add(str(obj["id"]))
            body = str(obj.get("message") or "")
            m = _MSG_MARKER_RE.search(body)
            if m:
                marker = m.group(0)
                if marker in found_markers:
                    duplicate_markers += 1
                found_markers.add(marker)

    missing_markers = expected_markers - found_markers
    presence_rows = cns_board.list_presence(repo, include_inactive=False)
    present_agents = {str(r.get("agent") or "") for r in presence_rows}
    missing_presence = sorted(set(expected_agents) - present_agents)

    cursors_file = bdir / "cursors.json"
    cursors_data: dict[str, Any] = {}
    if cursors_file.is_file():
        cursors_data = json.loads(cursors_file.read_text(encoding="utf-8"))
    cursor_mismatches = [
        ag for ag, want_id in expected_ack_ids.items()
        if str((cursors_data.get(ag) or {}).get("last_read_id") or "") != want_id
    ]

    archives = cns_board.list_archives(repo)
    return {
        "active_messages": len(cns_board.read_messages(repo, limit=cns_board.MAX_BOARD_MESSAGES + 50)),
        "archive_chunks": len(archives),
        "archived_messages": sum(int(a.get("count") or 0) for a in archives),
        "total_unique_ids": len(seen_ids),
        "expected_messages": len(expected_markers),
        "found_messages": len(found_markers),
        "lost_board_msgs": len(missing_markers),
        "duplicate_markers": duplicate_markers,
        "corrupt_jsonl_lines": corrupt_lines,
        "active_presence_count": len(present_agents),
        "missing_presence": missing_presence,
        "cursor_mismatches": cursor_mismatches,
    }


def _run_chaos_plane(repo: Path, ep: epic_mod.Epic) -> dict[str, Any]:
    """Plane 5: dirty linked-worktree diff redaction, rewind Negative Memory, stale index.lock."""
    violations: list[str] = []

    # 5a. Claim S4-01 in a real linked worktree and inject a dirty secret canary
    epic_mod.claim_card(
        ep,
        "S4-01",
        agent="chaos-stalled-worker",
        worktree="auto",
        session_id="sess-chaos-1",
        ack_precedence="scale_sim_chaos",
        note="Chaos dirty worktree claim",
    )
    s4_card = epic_mod.parse_card(ep.work / "S4-01.md")
    s4_wt = Path(str(s4_card.opt("worktree")))

    # Stale-epoch rejection on active chaos card
    stale_epoch_rejected = False
    try:
        epic_mod.claim_card(
            ep,
            "S4-01",
            agent="chaos-thief",
            expected_claim_epoch=0,
            session_id="sess-chaos-thief",
            ack_precedence="scale_sim_chaos",
            note="Should fail stale epoch",
        )
    except (epic_mod.StaleClaimEpochError, epic_mod.CardClaimedError):
        stale_epoch_rejected = True
    if not stale_epoch_rejected:
        violations.append("Plane 5 stale epoch claim on S4-01 was not rejected")

    # Construct synthetic canary dynamically so static scanners never match a literal token
    secret_canary = "ghp_" + "9876543210abcdefghijklmnop1234567890"
    (s4_wt / "app" / "chaos_target.py").write_text(
        f"CHAOS_DIRTY = 1\nAPI_TOKEN = '{secret_canary}'\n",
        encoding="utf-8",
    )
    diff_res = cns_diff.collect_card_dirty_diff(
        repo,
        epic_id=EPIC_ID,
        card_id="S4-01",
        card_meta=s4_card.meta,
    )
    diff_text = cns_diff.format_dirty_diff_text(diff_res)
    diff_redacted_ok = bool(
        secret_canary not in diff_text and cns_diff.REDACTED_SECRET_MARKER in diff_text
    )
    if not diff_redacted_ok:
        violations.append("Plane 5 cns_diff failed to redact injected secret canary")

    # 5b. Rewind card & verify Negative Memory + epoch bump + clean reclaim
    rw_res = epic_mod.rewind_card(
        ep,
        "S4-01",
        reason="Simulated stalled dirty worker in chaos plane",
        failure_category="stalled_dirty",
        actor="coordinator",
        keep_worktree=False,
    )
    rewind_ok = bool(rw_res.get("ok") and rw_res.get("archived") and rw_res.get("reset"))
    s4_after = epic_mod.parse_card(ep.work / "S4-01.md")
    s4_text = (ep.work / "S4-01.md").read_text(encoding="utf-8")
    negative_memory_ok = cns_rewind.NEGATIVE_MEMORY_HEADING in s4_text and secret_canary not in s4_text
    if not (rewind_ok and negative_memory_ok and s4_after.status == "todo"):
        violations.append("Plane 5 rewind_card Negative Memory recovery check failed")

    epic_mod.claim_card(
        ep,
        "S4-01",
        agent="chaos-recovery-worker",
        expected_claim_epoch=2,
        session_id="sess-chaos-2",
        ack_precedence="scale_sim_chaos",
        note="Post-rewind clean reclaim",
    )
    reclaim_epoch = epic_mod.card_claim_epoch(epic_mod.parse_card(ep.work / "S4-01.md"))
    reclaim_epoch_ok = reclaim_epoch == 3
    if not reclaim_epoch_ok:
        violations.append(f"Plane 5 expected reclaim epoch 3, got {reclaim_epoch}")
    epic_mod.release_card(
        ep,
        "S4-01",
        status="todo",
        agent="chaos-recovery-worker",
        expected_claim_epoch=3,
        session_id="sess-chaos-2",
        note="Chaos recovery complete",
    )

    # 5c. Stale .git/index.lock detection & DOC-18 safety checks
    index_lock = repo / ".git" / "index.lock"
    index_lock.write_text("", encoding="utf-8")
    fresh_preflight = cns_worktree.check_git_index_lock_preflight(repo)
    fresh_refused_ok = bool(
        fresh_preflight.get("present") is True
        and fresh_preflight.get("stale") is False
        and fresh_preflight.get("ok") is False
        and index_lock.exists()
    )
    if fresh_refused_ok:
        _, _, fresh_doc18_sum = cns_doctor._scan_workspace_friction_doc18(
            repo,
            fix_stale_locks=True,
            epic_mod=epic_mod,
        )
        fresh_refused_ok = bool(
            index_lock.exists() and fresh_doc18_sum.get("locks_removed", 0) == 0
        )

    stale_ts = time.time() - 300.0
    os.utime(index_lock, (stale_ts, stale_ts))
    stale_preflight = cns_worktree.check_git_index_lock_preflight(repo)
    _, _, generic_fix_doc18 = cns_doctor._scan_workspace_friction_doc18(
        repo,
        fix_stale_locks=False,
        epic_mod=epic_mod,
    )
    generic_fix_kept_lock = index_lock.exists() and generic_fix_doc18.get("locks_removed", 0) == 0

    doc_fix_stale: dict[str, Any] = {}
    for _attempt in range(5):
        doc_fix_stale = cns_doctor.run_doctor(
            repo,
            include_global=False,
            check_epics=False,
            fix_stale_locks=True,
            epic_mod=epic_mod,
        )
        locks_removed = (doc_fix_stale.get("workspace_friction_summary") or {}).get("locks_removed", 0)
        if not (index_lock.exists() and locks_removed == 0):
            break
        if _attempt < 4:
            time.sleep(0.15)
    after_fix_preflight = cns_worktree.check_git_index_lock_preflight(repo)
    stale_cleanup_ok = bool(
        stale_preflight.get("present") is True
        and stale_preflight.get("stale") is True
        and generic_fix_kept_lock
        and (doc_fix_stale.get("workspace_friction_summary") or {}).get("locks_removed", 0) >= 1
        and after_fix_preflight.get("present") is False
        and not index_lock.exists()
    )

    # Symlinked .git/index.lock must NEVER be unlinked
    decoy_target = repo / "app" / "chaos_target.py"
    if index_lock.is_symlink() or index_lock.exists():
        index_lock.unlink()
    index_lock.symlink_to(decoy_target)
    sym_preflight = cns_worktree.check_git_index_lock_preflight(repo)
    _, _, sym_doc18_sum = cns_doctor._scan_workspace_friction_doc18(
        repo,
        fix_stale_locks=True,
        epic_mod=epic_mod,
    )
    symlink_refused_ok = bool(
        sym_preflight.get("is_symlink") is True
        and sym_preflight.get("ok") is False
        and index_lock.is_symlink()
        and decoy_target.is_file()
        and sym_doc18_sum.get("locks_refused", 0) >= 1
    )
    index_lock.unlink()

    if not (fresh_refused_ok and stale_cleanup_ok and symlink_refused_ok):
        violations.append(
            f"Plane 5 index.lock safety check failed (fresh={fresh_refused_ok}, "
            f"stale={stale_cleanup_ok}, symlink={symlink_refused_ok})"
        )

    return {
        "enabled": True,
        "stale_epoch_rejected": stale_epoch_rejected,
        "diff_redacted_ok": diff_redacted_ok,
        "rewind_ok": rewind_ok,
        "negative_memory_ok": negative_memory_ok,
        "reclaim_epoch_ok": reclaim_epoch_ok,
        "index_lock_fresh_refused_ok": fresh_refused_ok,
        "index_lock_stale_cleanup_ok": stale_cleanup_ok,
        "index_lock_symlink_refused_ok": symlink_refused_ok,
        "recovered": len(violations) == 0,
        "violations": violations,
    }


def _build_markdown_report(res: dict[str, Any]) -> str:
    status_badge = "PASS" if res["ok"] else "FAIL"
    lines = [
        f"# SwarmCNS {res['agents']}-Agent Scale & Chaos Benchmark ({status_badge})",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Agents (OS processes) | {res['agents']} |",
        f"| Contended Cards (Plane 1) | {res['cards']} |",
        f"| Seed | {res['seed']} |",
        f"| Chaos Enabled | {str(res['chaos']).lower()} |",
        f"| Wall Time (s) | {res['wall_seconds']} |",
        f"| Claim Throughput (ops/s) | {res['claim_ops_per_sec']} |",
        f"| Claim Latency p50 / p95 / p99 (ms) | {res['p50_ms']} / {res['p95_ms']} / {res['p99_ms']} |",
        f"| Double Claims | {res['double_claims']} |",
        f"| Corrupted Cards | {res['corrupted_cards']} |",
        f"| Lost Board Messages | {res['lost_board_msgs']} |",
        f"| Chaos Recovered | {str(res['chaos_recovered']).lower()} |",
        f"| Strict Validation Passed | {str(res['validate_strict_ok']).lower()} |",
        f"| Overall Status | {status_badge} |",
        "",
        "## Plane Breakdown",
        "",
        f"- **Plane 1 (CAS Claim Storm):** {res['planes']['plane1']['total_attempts']} attempts, "
        f"{res['planes']['plane1']['unique_winners']} unique winners, "
        f"{res['planes']['plane1']['refusals']} CAS refusals, "
        f"double_claims={res['double_claims']}, wall={res['planes']['plane1']['wall_seconds']}s",
        f"- **Plane 2 (claim_epoch Fencing):** {res['planes']['plane2']['stale_rejections']} stale claim/reclaim rejections, "
        f"{res['planes']['plane2']['stale_releases_rejected']} stale release rejections, "
        f"stolen_claims={res['planes']['plane2']['stolen_claims']}",
        f"- **Plane 3 (strict_path_locks):** {res['planes']['plane3']['winners']} disjoint active winners, "
        f"{res['planes']['plane3']['path_lock_refusals']} overlap refusals, "
        f"overlapping_active_locks={res['planes']['plane3']['overlapping_active_locks']}",
        f"- **Plane 4 (.cns-board/ Storm):** {res['planes']['plane4']['found_messages']}/{res['planes']['plane4']['expected_messages']} messages delivered, "
        f"archive_chunks={res['planes']['plane4']['archive_chunks']}, "
        f"corrupt_jsonl={res['planes']['plane4']['corrupt_jsonl_lines']}, "
        f"active_presence={res['planes']['plane4']['active_presence_count']}/{res['agents']}",
        f"- **Plane 5 (Chaos & Validation):** enabled={res['chaos']}, "
        f"chaos_recovered={res['chaos_recovered']}, validate_strict={res['validate_strict_ok']}",
    ]
    if res["violations"]:
        lines.extend(["", "## Violations", ""])
        for v in res["violations"]:
            lines.append(f"- {v}")
    return "\n".join(lines)


def run_scale_sim(
    *,
    agents: int = 20,
    cards: int = 40,
    seed: int = 42,
    chaos: bool = False,
    python_executable: str | None = None,
) -> dict[str, Any]:
    """Execute the 5-plane multi-process SwarmCNS scale & chaos simulation."""
    if agents < 4:
        raise ValueError("agents must be >= 4")
    if cards < 4:
        raise ValueError("cards must be >= 4")

    py_exe = str(python_executable or sys.executable)
    t_wall_start = time.perf_counter()
    violations: list[str] = []
    old_home = os.environ.get("HOME")
    old_cfg_env = os.environ.get(cns_config.CONFIG_ENV_VAR)

    with tempfile.TemporaryDirectory(prefix="cns-scale-sim-") as tmp:
        tmp_root = Path(tmp).resolve()
        coord_home = tmp_root / "home_coordinator"
        coord_home.mkdir(parents=True, exist_ok=True)
        os.environ["HOME"] = str(coord_home)
        repo = tmp_root / "repo"
        repo.mkdir(parents=True, exist_ok=True)
        (repo / "cns").mkdir(parents=True, exist_ok=True)
        cfg_path = repo / "cns" / "cns_repo_config.yaml"
        os.environ[cns_config.CONFIG_ENV_VAR] = str(cfg_path)
        _reset_caches()

        try:
            _git(repo, "init", "-b", "main")
            _git(repo, "config", "user.name", "Scale Sim Coordinator")
            _git(repo, "config", "user.email", "scale-sim@example.com")
            _git(repo, "config", "commit.gpgsign", "false")

            cfg_path.write_text(
                "\n".join(
                    [
                        "repo_id: swarmcns-scale-sim",
                        "approval_authority: Project Owner",
                        "tool_path: framework/epic.py",
                        "push_policy: no_push",
                        "strict_path_locks: true",
                        "worktree:",
                        "  enabled: true",
                        "  branch_prefix: cns",
                        "streams:",
                        "  - id: epics",
                        "    title: Scale Sim Epics",
                        "    kind: epics_dir",
                        "    path: specs",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            (repo / ".gitignore").write_text(
                ".cns-board/\n.cns-local/\n.cns-site/\n.cns-chat/\n**/.cns.lock\ncns/cns_local_streams.yaml\n",
                encoding="utf-8",
            )
            (repo / "app").mkdir(parents=True, exist_ok=True)
            (repo / "shared").mkdir(parents=True, exist_ok=True)
            (repo / "fence").mkdir(parents=True, exist_ok=True)
            for idx in range(cards):
                (repo / "app" / f"mod_{idx:03d}.py").write_text(f"VAL_{idx} = 0\n", encoding="utf-8")
            (repo / "app" / "chaos_target.py").write_text("CHAOS_DIRTY = 0\n", encoding="utf-8")

            ep_dir = repo / "specs" / EPIC_ID
            epic_mod.init_epic(ep_dir, EPIC_ID, "SwarmCNS Scale Sim", light=False, scope="Multi-agent scale sim.")
            ep = epic_mod.load_epic(ep_dir)

            # Plane 1 cards: S1-01..S1-{cards}
            p1_ids: list[str] = []
            for idx in range(cards):
                cid = f"S1-{idx + 1:02d}"
                p1_ids.append(cid)
                epic_mod.new_card(
                    ep,
                    cid,
                    f"Plane 1 storm card {cid}",
                    "S1",
                    owns_paths=[f"app/mod_{idx:03d}.py"],
                    scope=f"High-contention claim race target {cid}.",
                    acceptance="Verified single-winner CAS claim.",
                )

            # Plane 2 fencing cards: S2-01..S2-{num_fence}
            num_fence = min(4, agents // 2)
            p2_ids: list[str] = []
            for idx in range(num_fence):
                cid = f"S2-{idx + 1:02d}"
                p2_ids.append(cid)
                (repo / "fence" / f"fence_{idx:02d}.py").write_text(f"FENCE_{idx} = 0\n", encoding="utf-8")
                epic_mod.new_card(
                    ep,
                    cid,
                    f"Plane 2 epoch fence card {cid}",
                    "S2",
                    owns_paths=[f"fence/fence_{idx:02d}.py"],
                    scope=f"Monotonic claim_epoch fencing target {cid}.",
                    acceptance="Verified monotonic claim_epoch fencing.",
                )

            # Plane 3 path-lock cards: S3-01..S3-{agents} mapped across G shared groups
            num_groups = min(10, max(4, agents // 5))
            for g in range(num_groups):
                (repo / "shared" / f"group_{g:02d}.py").write_text(f"GROUP_{g} = 0\n", encoding="utf-8")
            p3_ids: list[str] = []
            for idx in range(agents):
                cid = f"S3-{idx + 1:02d}"
                p3_ids.append(cid)
                grp = idx % num_groups
                owns = [f"shared/group_{grp:02d}.py"] if idx % (num_groups * 2) < num_groups else [f"shared/group_{grp:02d}*"]
                epic_mod.new_card(
                    ep,
                    cid,
                    f"Plane 3 path-lock card {cid}",
                    "S3",
                    owns_paths=owns,
                    scope=f"Path-lock contention group {grp}.",
                    acceptance="Verified strict_path_locks disjointness.",
                )

            # Plane 5 chaos card: S4-01
            epic_mod.new_card(
                ep,
                "S4-01",
                "Plane 5 chaos rewind target",
                "S4",
                owns_paths=["app/chaos_target.py"],
                scope="Dirty worktree diff redaction and rewind recovery target.",
                acceptance="Verified redacted diff and Negative Memory rewind.",
            )

            epic_mod.render_epic(ep)
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "chore: seed SwarmCNS scale simulation repo")

            # Pre-advance Plane 2 cards after initial commit so working tree is clean
            for k, cid in enumerate(p2_ids):
                holder_agent = f"sim-agent-{k + 1:02d}"
                epic_mod.claim_card(ep, cid, agent="fence-seed", expected_claim_epoch=0, session_id="sess-seed", ack_precedence="seed")
                epic_mod.release_card(ep, cid, status="todo", agent="fence-seed", expected_claim_epoch=1, session_id="sess-seed")
                epic_mod.claim_card(ep, cid, agent=holder_agent, expected_claim_epoch=1, session_id=f"sess-scale-{holder_agent}", ack_precedence="seed")

            # Build per-worker deterministic plans
            barrier_dir = tmp_root / "barriers"
            barrier_dir.mkdir(parents=True, exist_ok=True)
            plans_dir = tmp_root / "plans"
            plans_dir.mkdir(parents=True, exist_ok=True)
            out_dir = tmp_root / "outs"
            out_dir.mkdir(parents=True, exist_ok=True)

            attempts_per_agent = min(cards, max(4, (cards // agents) + 4))
            agent_p1_lists: list[list[str]] = [[] for _ in range(agents)]
            # Guarantee every card is targeted by multiple agents
            for c_idx, cid in enumerate(p1_ids):
                agent_p1_lists[c_idx % agents].append(cid)
            for a_idx in range(agents):
                rng = random.Random(seed + a_idx * 31)
                cur = list(agent_p1_lists[a_idx])
                pool = [cid for cid in p1_ids if cid not in cur]
                rng.shuffle(pool)
                need = max(0, attempts_per_agent - len(cur))
                cur.extend(pool[:need])
                rng.shuffle(cur)
                agent_p1_lists[a_idx] = cur

            # Exercise MAX_BOARD_MESSAGES (500) rollover cleanly alongside claim/release events
            msgs_per_agent = max(6, (320 // agents) + 1)
            expected_markers: set[str] = set()
            agent_names = [f"sim-agent-{i + 1:02d}" for i in range(agents)]

            procs: list[tuple[int, str, subprocess.Popen[str], Path]] = []
            ready_flags: list[Path] = []
            p1_done_flags: list[Path] = []
            p2_done_flags: list[Path] = []
            p2b_done_flags: list[Path] = []
            p3_done_flags: list[Path] = []
            p4_posts_done_flags: list[Path] = []

            for a_idx, agent in enumerate(agent_names):
                for m_idx in range(msgs_per_agent):
                    expected_markers.add(f"[scale-sim:{agent}:{m_idx}]")

                p2_actions: list[dict[str, Any]] = []
                p2b_actions: list[dict[str, Any]] = []
                if a_idx < num_fence:
                    cid = p2_ids[a_idx]
                    p2_actions.append({"op": "valid_release", "card_id": cid, "expected_epoch": 2})
                    p2b_actions.append({"op": "stale_reclaim", "card_id": cid, "expected_epoch": 1})
                elif a_idx < num_fence * 2:
                    cid = p2_ids[a_idx - num_fence]
                    p2_actions.append({"op": "stale_claim", "card_id": cid, "expected_epoch": 0})
                    p2_actions.append({"op": "stale_release", "card_id": cid, "expected_epoch": 0, "pretend_agent": f"sim-agent-{(a_idx - num_fence) + 1:02d}"})
                    p2b_actions.append({"op": "valid_reclaim", "card_id": cid, "expected_epoch": 2})
                else:
                    target_cid = p2_ids[a_idx % num_fence]
                    p2_actions.append({"op": "stale_claim", "card_id": target_cid, "expected_epoch": 1})
                    p2_actions.append({"op": "stale_release", "card_id": target_cid, "expected_epoch": 1, "pretend_agent": f"sim-agent-{(a_idx % num_fence) + 1:02d}"})
                    p2b_actions.append({"op": "stale_reclaim", "card_id": target_cid, "expected_epoch": 1})

                p3_cards = [p3_ids[a_idx], p3_ids[(a_idx + num_groups) % agents]]
                plan = {
                    "plane1_cards": agent_p1_lists[a_idx],
                    "plane2_actions": p2_actions,
                    "plane2b_actions": p2b_actions,
                    "plane3_cards": p3_cards,
                    "msgs_per_agent": msgs_per_agent,
                    "next_agent": agent_names[(a_idx + 1) % agents],
                }
                plan_file = plans_dir / f"plan_{a_idx:03d}.json"
                plan_file.write_text(json.dumps(plan), encoding="utf-8")
                out_file = out_dir / f"out_{a_idx:03d}.json"

                ready_flags.append(barrier_dir / f"ready_{a_idx:03d}.flag")
                p1_done_flags.append(barrier_dir / f"phase1_done_{a_idx:03d}.flag")
                p2_done_flags.append(barrier_dir / f"phase2_done_{a_idx:03d}.flag")
                p2b_done_flags.append(barrier_dir / f"phase2b_done_{a_idx:03d}.flag")
                p3_done_flags.append(barrier_dir / f"phase3_done_{a_idx:03d}.flag")
                p4_posts_done_flags.append(barrier_dir / f"phase4_posts_done_{a_idx:03d}.flag")

                proc = subprocess.Popen(
                    [
                        py_exe,
                        str(Path(__file__).resolve()),
                        "--_worker",
                        "--repo", str(repo),
                        "--agent", agent,
                        "--idx", str(a_idx),
                        "--barrier-dir", str(barrier_dir),
                        "--plan", str(plan_file),
                        "--out", str(out_file),
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    env=_build_worker_env(tmp_root, repo, agent, a_idx),
                )
                procs.append((a_idx, agent, proc, out_file))

            t_setup_done = time.perf_counter()
            if not _wait_all_flags(ready_flags, timeout_s=30.0):
                violations.append("Workers timed out reaching ready barrier")

            # Execute Planes 1 -> 4 in lockstep across all N OS processes
            t_p1_start = time.perf_counter()
            (barrier_dir / "phase1_go.flag").write_text("1\n", encoding="utf-8")
            if not _wait_all_flags(p1_done_flags, timeout_s=45.0):
                violations.append("Workers timed out in Plane 1")
            p1_wall = max(1e-6, time.perf_counter() - t_p1_start)

            t_p2_start = time.perf_counter()
            (barrier_dir / "phase2_go.flag").write_text("1\n", encoding="utf-8")
            if not _wait_all_flags(p2_done_flags, timeout_s=35.0):
                violations.append("Workers timed out in Plane 2")

            (barrier_dir / "phase2b_go.flag").write_text("1\n", encoding="utf-8")
            if not _wait_all_flags(p2b_done_flags, timeout_s=35.0):
                violations.append("Workers timed out in Plane 2b")
            p2_wall = time.perf_counter() - t_p2_start

            t_p3_start = time.perf_counter()
            (barrier_dir / "phase3_go.flag").write_text("1\n", encoding="utf-8")
            if not _wait_all_flags(p3_done_flags, timeout_s=35.0):
                violations.append("Workers timed out in Plane 3")
            p3_wall = time.perf_counter() - t_p3_start

            t_p4_start = time.perf_counter()
            (barrier_dir / "phase4_go.flag").write_text("1\n", encoding="utf-8")
            if not _wait_all_flags(p4_posts_done_flags, timeout_s=35.0):
                violations.append("Workers timed out in Plane 4 posts")

            (barrier_dir / "phase4_ack_go.flag").write_text("1\n", encoding="utf-8")

            worker_results: list[dict[str, Any]] = []
            for a_idx, agent, proc, out_file in procs:
                stdout_txt, stderr_txt = proc.communicate(timeout=30)
                if proc.returncode != 0 or not out_file.is_file():
                    violations.append(
                        f"Worker {agent} exited with rc={proc.returncode}: {stderr_txt or stdout_txt}"
                    )
                    continue
                worker_results.append(json.loads(out_file.read_text(encoding="utf-8")))
            p4_wall = time.perf_counter() - t_p4_start

            distinct_pids = {int(r["pid"]) for r in worker_results}
            if len(distinct_pids) != agents:
                violations.append(f"Expected {agents} distinct OS PIDs, observed {len(distinct_pids)}")

            # Audit Plane 1: CAS Claim Storm
            all_cards, load_errs = epic_mod.load_cards(ep)
            corrupted_cards = len(load_errs)
            if load_errs:
                violations.extend(f"Corrupted card: {e}" for e in load_errs)

            p1_claimed_by_agent: dict[str, str] = {}
            double_claims = 0
            all_latencies: list[float] = []
            p1_attempts = 0
            p1_wins = 0
            p1_refusals = 0
            for r in worker_results:
                p1 = r["plane1"]
                p1_attempts += int(p1["attempts"])
                p1_wins += int(p1["wins"])
                p1_refusals += int(p1["refusals"])
                all_latencies.extend(float(x) for x in p1["latencies_ms"])
                violations.extend(f"Plane 1 {r['agent']}: {e}" for e in p1["unexpected_errors"])
                for cid in p1["won_cards"]:
                    if cid in p1_claimed_by_agent:
                        double_claims += 1
                        violations.append(
                            f"Double-claim on {cid}: {p1_claimed_by_agent[cid]} and {r['agent']}"
                        )
                    p1_claimed_by_agent[cid] = r["agent"]

            for cid in p1_ids:
                c_obj = all_cards.get(cid)
                if c_obj is None or c_obj.error:
                    corrupted_cards += 1
                    continue
                holder = epic_mod.claimed_by(c_obj)
                if cid in p1_claimed_by_agent:
                    if holder != p1_claimed_by_agent[cid]:
                        double_claims += 1
                        violations.append(f"Disk holder mismatch on {cid}: {holder!r} != {p1_claimed_by_agent[cid]!r}")
                    if epic_mod.card_claim_epoch(c_obj) != 1:
                        violations.append(f"Expected claim_epoch=1 on {cid}, got {epic_mod.card_claim_epoch(c_obj)}")
                else:
                    violations.append(f"Plane 1 card {cid} remained unclaimed")

            # Audit Plane 2: claim_epoch Monotonic Fencing
            p2_stale_rej = 0
            p2_stale_rel_rej = 0
            p2_stolen = 0
            for r in worker_results:
                p2 = r["plane2"]
                p2_stale_rej += int(p2["stale_rejections"])
                p2_stale_rel_rej += int(p2["stale_releases_rejected"])
                p2_stolen += int(p2["stolen_claims"])
                violations.extend(f"Plane 2 {r['agent']}: {e}" for e in p2["unexpected_errors"])

            for k, cid in enumerate(p2_ids):
                c_obj = all_cards.get(cid)
                expected_new_holder = f"sim-agent-{num_fence + k + 1:02d}"
                if c_obj is None or c_obj.error:
                    corrupted_cards += 1
                    continue
                if epic_mod.card_claim_epoch(c_obj) != 3:
                    violations.append(
                        f"Plane 2 {cid} expected monotonic claim_epoch=3, got {epic_mod.card_claim_epoch(c_obj)}"
                    )
                if epic_mod.claimed_by(c_obj) != expected_new_holder:
                    violations.append(
                        f"Plane 2 {cid} expected holder {expected_new_holder!r}, got {epic_mod.claimed_by(c_obj)!r}"
                    )

            # Audit Plane 3: strict_path_locks Disjointness
            p3_winners = 0
            p3_refusals = 0
            for r in worker_results:
                p3 = r["plane3"]
                p3_winners += int(p3["wins"])
                p3_refusals += int(p3["path_lock_refusals"])
                violations.extend(f"Plane 3 {r['agent']}: {e}" for e in p3["unexpected_errors"])

            active_p3_cards = [
                all_cards[cid]
                for cid in p3_ids
                if cid in all_cards and not all_cards[cid].error and epic_mod.is_card_claimed(all_cards[cid])
            ]
            overlapping_active_locks = 0
            for i_a in range(len(active_p3_cards)):
                for i_b in range(i_a + 1, len(active_p3_cards)):
                    ca, cb = active_p3_cards[i_a], active_p3_cards[i_b]
                    if epic_mod.claimed_by(ca) == epic_mod.claimed_by(cb):
                        continue
                    pa = cns_board.normalize_owned_paths(ca.lst("owns_paths"))
                    pb = cns_board.normalize_owned_paths(cb.lst("owns_paths"))
                    for xa in pa:
                        for xb in pb:
                            if cns_board.paths_overlap(xa, xb):
                                overlapping_active_locks += 1
                                violations.append(
                                    f"Overlapping active path locks: {ca.id} ({xa}) vs {cb.id} ({xb})"
                                )

            # Audit Plane 4: .cns-board/ Message & Presence Storm
            expected_ack_ids: dict[str, str] = {}
            for r in worker_results:
                p4 = r["plane4"]
                violations.extend(f"Plane 4 {r['agent']}: {e}" for e in p4["unexpected_errors"])
                if not p4["presence_ok"]:
                    violations.append(f"Plane 4 {r['agent']}: presence update failed")
                if not p4["ack_monotonic_ok"]:
                    violations.append(f"Plane 4 {r['agent']}: ack --up-to monotonicity failed")
                if p4["final_ack_id"]:
                    expected_ack_ids[r["agent"]] = p4["final_ack_id"]

            board_audit = _audit_board_storage(
                repo,
                expected_markers=expected_markers,
                expected_agents=agent_names,
                expected_ack_ids=expected_ack_ids,
            )
            if board_audit["lost_board_msgs"] > 0:
                violations.append(f"Lost {board_audit['lost_board_msgs']} board messages")
            if board_audit["corrupt_jsonl_lines"] > 0:
                violations.append(f"Found {board_audit['corrupt_jsonl_lines']} corrupt JSONL lines")
            if board_audit["missing_presence"]:
                violations.append(f"Missing presence for agents: {board_audit['missing_presence']}")
            if board_audit["cursor_mismatches"]:
                violations.append(f"Cursor mismatch for agents: {board_audit['cursor_mismatches']}")

            # Plane 5: Seeded Chaos Fault Injection (--chaos)
            t_p5_start = time.perf_counter()
            if chaos:
                plane5_res = _run_chaos_plane(repo, ep)
                violations.extend(plane5_res["violations"])
            else:
                plane5_res = {"enabled": False, "recovered": True, "violations": []}
            p5_wall = time.perf_counter() - t_p5_start

            # Final render + strict validation via real epic.py CLI subprocess
            t_val_start = time.perf_counter()
            epic_mod.render_epic(ep)
            validate_env = _build_worker_env(tmp_root, repo, "validator", 999)
            validate_cli = subprocess.run(
                [py_exe, str(FRAMEWORK_DIR / "epic.py"), "validate", "--epic", str(ep_dir), "--strict"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
                env=validate_env,
            )
            validate_strict_ok = validate_cli.returncode == 0
            if not validate_strict_ok:
                violations.append(
                    f"validate --strict failed: "
                    f"cli_rc={validate_cli.returncode}, cli_out={validate_cli.stdout.strip()}, "
                    f"cli_err={validate_cli.stderr.strip()}"
                )

            val_wall = time.perf_counter() - t_val_start
            wall_seconds = round(time.perf_counter() - t_wall_start, 3)
            claim_ops_per_sec = round(p1_attempts / p1_wall, 2) if p1_attempts else 0.0
            p50_ms = round(statistics.median(all_latencies), 3) if all_latencies else 0.0
            p95_ms = round(_percentile(all_latencies, 0.95), 3)
            p99_ms = round(_percentile(all_latencies, 0.99), 3)

            payload: dict[str, Any] = {
                "ok": len(violations) == 0,
                "agents": agents,
                "distinct_pids": len(distinct_pids),
                "cards": cards,
                "seed": seed,
                "chaos": bool(chaos),
                "wall_seconds": wall_seconds,
                "claim_ops_per_sec": claim_ops_per_sec,
                "p50_ms": p50_ms,
                "p95_ms": p95_ms,
                "p99_ms": p99_ms,
                "double_claims": double_claims,
                "corrupted_cards": corrupted_cards,
                "lost_board_msgs": int(board_audit["lost_board_msgs"]),
                "chaos_recovered": bool(plane5_res["recovered"]),
                "validate_strict_ok": validate_strict_ok,
                "timings_s": {
                    "setup": round(t_setup_done - t_wall_start, 3),
                    "plane1": round(p1_wall, 3),
                    "plane2": round(p2_wall, 3),
                    "plane3": round(p3_wall, 3),
                    "plane4": round(p4_wall, 3),
                    "plane5": round(p5_wall, 3),
                    "validate": round(val_wall, 3),
                },
                "planes": {
                    "plane1": {
                        "total_attempts": p1_attempts,
                        "unique_winners": len(p1_claimed_by_agent),
                        "wins": p1_wins,
                        "refusals": p1_refusals,
                        "double_claims": double_claims,
                        "corrupted_cards": corrupted_cards,
                        "wall_seconds": round(p1_wall, 3),
                        "claim_ops_per_sec": claim_ops_per_sec,
                        "p50_ms": p50_ms,
                        "p95_ms": p95_ms,
                        "p99_ms": p99_ms,
                    },
                    "plane2": {
                        "fencing_cards": num_fence,
                        "stale_rejections": p2_stale_rej,
                        "stale_releases_rejected": p2_stale_rel_rej,
                        "stolen_claims": p2_stolen,
                    },
                    "plane3": {
                        "path_groups": num_groups,
                        "winners": p3_winners,
                        "path_lock_refusals": p3_refusals,
                        "overlapping_active_locks": overlapping_active_locks,
                    },
                    "plane4": board_audit,
                    "plane5": plane5_res,
                },
                "violations": violations,
            }
            return payload
        finally:
            if old_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = old_home
            if old_cfg_env is None:
                os.environ.pop(cns_config.CONFIG_ENV_VAR, None)
            else:
                os.environ[cns_config.CONFIG_ENV_VAR] = old_cfg_env
            _reset_caches()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run SwarmCNS 20-50 agent multi-process scale, contention, and chaos benchmark."
    )
    parser.add_argument("--agents", type=int, default=20, help="Concurrent OS agent processes (default: 20)")
    parser.add_argument("--cards", type=int, default=40, help="Contended ready cards in Plane 1 (default: 40)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic PRNG seed (default: 42)")
    parser.add_argument("--chaos", action="store_true", help="Enable Plane 5 chaos fault injection & recovery")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit structured JSON report")

    # Internal worker process flags
    parser.add_argument("--_worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--repo", default="", help=argparse.SUPPRESS)
    parser.add_argument("--agent", default="", help=argparse.SUPPRESS)
    parser.add_argument("--idx", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--barrier-dir", default="", help=argparse.SUPPRESS)
    parser.add_argument("--plan", default="", help=argparse.SUPPRESS)
    parser.add_argument("--out", default="", help=argparse.SUPPRESS)

    args = parser.parse_args(argv)
    if args._worker:
        return _worker_entrypoint(args)

    res = run_scale_sim(
        agents=args.agents,
        cards=args.cards,
        seed=args.seed,
        chaos=args.chaos,
    )
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(_build_markdown_report(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
