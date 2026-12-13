#!/usr/bin/env python3
"""Multi-process Metaswarm collision simulator & 50-epic scale benchmark for EOS.

Modes:
1. Multi-coordinator race simulation (default):
   ``python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json``
   Creates a bare Git remote + 2 cloned repositories in a temporary directory, spawns
   ``N`` real OS worker processes concurrently racing card claims/releases, ``owns_paths``
   reservations, Kanban ``reorder_cards`` CAS, Leader ``pause`` + ``checkin`` + ``resume``,
   rolling archive rollovers, and ``refs/eos/users/*`` Git syncs, then audits zero
   double-claims, zero cross-user shard corruption, zero resurrected archives, and clean
   convergence.

2. 50-epic / 1,500-card scale benchmark:
   ``python3 examples/collision-lab/metaswarm_sim.py --scale-bench --epics 50 --cards-per-epic 30 --json``
   Generates a synthetic 50-epic repository in a temporary directory and measures p50/p95
   latency for ``claim_card``, warm ``collect_repo_snapshot``, ``read_messages_with_meta``
   board polling, and ``search_messages`` across 20 archived chunks.

Uses only the Python 3.9+ standard library and PyYAML (plus repository ``framework/``).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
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
import cns_control  # noqa: E402
import cns_site  # noqa: E402
import epic  # noqa: E402
import streams  # noqa: E402
import yaml  # noqa: E402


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
    idx = min(len(ordered) - 1, max(0, int(pct * len(ordered) + 0.999999) - 1))
    return ordered[idx]


def _setup_multiuser_topology(
    tmp_root: Path,
    *,
    num_coordinators: int,
    num_cards: int,
) -> tuple[Path, Path, Path, list[dict[str, str]]]:
    """Create a bare remote + 2 cloned repos with multi_user config and shared cards."""
    bare = tmp_root / "remote.git"
    bare.mkdir(parents=True, exist_ok=True)
    _git(bare, "init", "--bare", "-b", "main")

    clone_a = tmp_root / "clone_a"
    _git(tmp_root, "clone", str(bare), str(clone_a))
    _git(clone_a, "config", "user.name", "Alice Leader")
    _git(clone_a, "config", "user.email", "alice@example.com")

    # Install EOS framework into clone_a (never mutating source repo)
    install_res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "install.py"), "--destination", str(clone_a)],
        cwd=str(clone_a),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if install_res.returncode != 0:
        raise RuntimeError(f"install.py failed: {install_res.stdout}\n{install_res.stderr}")

    coordinators: list[dict[str, str]] = []
    base_names = ["alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi"]
    for idx in range(num_coordinators):
        handle = base_names[idx] if idx < len(base_names) else f"coord{idx}"
        role = "leader" if idx == 0 else "member"
        clone_name = "clone_a" if idx % 2 == 0 else "clone_b"
        coordinators.append({
            "idx": str(idx),
            "handle": handle,
            "agent": f"{handle}-agent",
            "role": role,
            "email": f"{handle}@example.com",
            "clone": clone_name,
        })

    member_lines: list[str] = []
    for c in coordinators:
        member_lines.extend([
            f"    - uid: u-{c['handle']}",
            f"      handle: {c['handle']}",
            f"      role: {c['role']}",
            f"      git_emails: [{c['email']}]",
        ])

    cfg_text = "\n".join([
        "repo_id: metaswarm-sim",
        "approval_authority: Alice Leader",
        "epic_id:",
        "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$",
        "  allow_lowercase_folder: false",
        "  logical_id_map: {}",
        "push_policy: no_push",
        "strict_path_locks: false",
        "worktree:",
        "  enabled: false",
        "validate:",
        "  worktree_check: false",
        "  plugins: []",
        "render:",
        "  plugins: []",
        "brief:",
        "  footer_template: portable",
        "tool_path: cns/epic.py",
        "team:",
        "  mode: multi_user",
        "  leader: alice",
        "  messaging_policy: all_authorized",
        "  require_signed_board: false",
        "  members:",
        *member_lines,
        "streams:",
        "  - id: epics",
        "    title: Sim Epics",
        "    kind: epics_dir",
        "    path: specs",
        "    category: epics",
        "",
    ])
    (clone_a / "cns" / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    (clone_a / ".gitignore").write_text(
        ".cns-board/\n.cns-local/\n.cns-site/\n.cns-chat/\n**/.cns.lock\ncns/cns_local_streams.yaml\n.eos-board/\n.eos-local/\n.eos-site/\n.eos-chat/\n**/.eos.lock\neos/cns_local_streams.yaml\n",
        encoding="utf-8",
    )

    ep_dir = clone_a / "specs" / "EPIC_001_SIM"
    epic.init_epic(ep_dir, "EPIC_001_SIM", "Metaswarm Race Epic", light=False, scope="Concurrent race test.")
    ep = epic.load_epic(ep_dir)
    for i in range(1, num_cards + 1):
        cid = f"S1-{i:02d}"
        if i <= 4:
            owns = [f"app/shared_{i % 2}.py"]
        else:
            owns = [f"app/mod_{i}.py"]
        epic.new_card(
            ep,
            cid,
            f"Sim task {i}",
            "S1",
            scope=f"Execute simulated step {i}.",
            status="todo",
            owns_paths=owns,
        )
        epic.set_card_priority(ep, cid, i * 1000)
    epic.run_checkpoint(ep)

    _git(clone_a, "add", ".")
    _git(clone_a, "commit", "-m", "chore: seed metaswarm simulation repo")
    _git(clone_a, "push", "-u", "origin", "main")

    clone_b = tmp_root / "clone_b"
    _git(tmp_root, "clone", str(bare), str(clone_b))
    _git(clone_b, "config", "user.name", "Bob Member")
    _git(clone_b, "config", "user.email", "bob@example.com")

    return bare, clone_a, clone_b, coordinators


def _worker_entrypoint(args: argparse.Namespace) -> int:
    """Execute concurrent race rounds inside one OS worker process."""
    repo_dir = Path(args.repo).resolve()
    ep_dir = repo_dir / "specs" / "EPIC_001_SIM"
    rng = random.Random(args.seed)
    agent = args.agent
    user_handle = args.user
    mode = args.mode
    out_path = Path(args.out)

    # Isolate HOME per worker to prevent host settings bleed while keeping repo local
    worker_home = repo_dir / ".eos-local" / f"home_{agent}"
    worker_home.mkdir(parents=True, exist_ok=True)
    os.environ["HOME"] = str(worker_home)
    os.environ["CNS_AGENT"] = agent
    _reset_caches()

    # Wait on barrier file so all OS processes enter the race window simultaneously
    barrier = Path(args.barrier)
    deadline = time.monotonic() + 15.0
    while not barrier.exists() and time.monotonic() < deadline:
        time.sleep(0.01)

    ep = epic.load_epic(ep_dir)
    cards_map, _ = epic.load_cards(ep)
    card_ids = sorted(cards_map.keys())

    stats: dict[str, Any] = {
        "agent": agent,
        "handle": user_handle,
        "clone": repo_dir.name,
        "mode": mode,
        "events": [],
        "violations": [],
        "claim_wins": 0,
        "claim_refusals": 0,
        "reorders_ok": 0,
        "reorder_cas_conflicts": 0,
        "reservations_ok": 0,
        "reservation_conflicts": 0,
        "pause_claim_refusals": 0,
        "pause_checkins": 0,
        "posts_ok": 0,
    }

    if mode == "paused_probe":
        # Verify new claims and reservations fail while paused, and check-ins succeed
        target_cid = rng.choice(card_ids)
        try:
            epic.claim_card(
                ep,
                target_cid,
                agent=agent,
                note="Attempt claim while paused",
                accept_remote_card=True,
                ack_precedence="sim_pause_probe",
            )
            stats["violations"].append(f"{agent} claimed {target_cid} while paused!")
        except epic.CnsError as exc:
            if "PAUSED" in str(exc).upper():
                stats["pause_claim_refusals"] += 1
            else:
                stats["claim_refusals"] += 1

        try:
            cns_board.reserve_paths(
                repo_dir,
                paths=[f"app/pause_probe_{agent}.py"],
                agent=agent,
                user=user_handle,
                note="Attempt reserve while paused",
            )
            stats["violations"].append(f"{agent} reserved path while paused!")
        except cns_board.BoardPausedError:
            pass

        msg = cns_board.post_message(
            repo_dir,
            from_agent=agent,
            user=user_handle,
            to="@all",
            kind="checkin",
            message=f"{agent} paused cleanly and standing by",
            checkin_state="paused",
        )
        if msg.get("kind") == "checkin":
            stats["pause_checkins"] += 1
        out_path.write_text(json.dumps(stats), encoding="utf-8")
        return 0

    # Active concurrent race rounds
    for rnd in range(args.rounds):
        cid = rng.choice(card_ids)
        t_start = time.time()
        claimed = False
        held_epoch = 0
        try:
            epic.claim_card(
                ep,
                cid,
                agent=agent,
                note=f"Round {rnd} work",
                accept_remote_card=True,
                ack_precedence="sim_race",
            )
            claimed = True
            stats["claim_wins"] += 1
            fresh_cards, _ = epic.load_cards(ep)
            c_obj = fresh_cards[cid]
            held_holder = epic.claimed_by(c_obj)
            held_epoch = epic.card_claim_epoch(c_obj)
            if held_holder != agent:
                stats["violations"].append(
                    f"After claim_card succeeded on {cid}, holder is {held_holder!r} != {agent!r}"
                )
            stats["events"].append({
                "kind": "claim",
                "t": time.time(),
                "t0": t_start,
                "clone": repo_dir.name,
                "card_id": cid,
                "agent": agent,
                "epoch": held_epoch,
                "owns_paths": c_obj.lst("owns_paths"),
            })

            # Dynamic mid-flight owns_paths expansion on half the claims
            if rnd % 2 == 0:
                dyn_path = f"app/dyn_{rnd % 3}.py"
                try:
                    epic.claim_card(
                        ep,
                        cid,
                        agent=agent,
                        note=f"Expand scope {dyn_path}",
                        owns_paths=[dyn_path],
                        accept_remote_card=True,
                    )
                    fresh_cards2, _ = epic.load_cards(ep)
                    stats["events"].append({
                        "kind": "expand",
                        "t": time.time(),
                        "clone": repo_dir.name,
                        "card_id": cid,
                        "agent": agent,
                        "epoch": epic.card_claim_epoch(fresh_cards2[cid]),
                        "owns_paths": fresh_cards2[cid].lst("owns_paths"),
                    })
                except (epic.CardClaimedError, epic.CnsError):
                    pass
        except (epic.CardClaimedError, epic.QueuePrecedenceError, epic.StaleClaimEpochError, epic.CnsError):
            stats["claim_refusals"] += 1

        # Concurrent path reservation race
        res_path = f"app/res_{rnd % 2}.py"
        res_key = f"path:{res_path}"
        res_acquired = False
        try:
            cns_board.reserve_paths(
                repo_dir,
                paths=[res_path],
                agent=agent,
                user=user_handle,
                note=f"Reserve round {rnd}",
                ttl_seconds=60,
            )
            res_acquired = True
            stats["reservations_ok"] += 1
        except (cns_board.ReservationConflictError, cns_board.BoardPausedError):
            stats["reservation_conflicts"] += 1

        # Concurrent Kanban reorder CAS race
        try:
            cards_now, _ = epic.load_cards(ep)
            cur_rev = cns_control.compute_queue_rev_unlocked(ep, cards_now, repo_dir, epic_mod=epic)
            todo_ids = [c.id for c in sorted(cards_now.values(), key=cns_control.card_queue_sort_key) if c.status == "todo"]
            if len(todo_ids) >= 2:
                drag_id = todo_ids[-1]
                reordered = [drag_id, *todo_ids[:-1]]
                res_ro = cns_control.reorder_cards(
                    repo_dir,
                    "EPIC_001_SIM",
                    reordered,
                    dragged_card_id=drag_id,
                    expected_queue_rev=cur_rev,
                    epic_mod=epic,
                )
                for upd_c in res_ro.get("updated_cards", []):
                    if upd_c.get("claimed") or upd_c.get("status") == "in_progress":
                        stats["violations"].append(f"reorder_cards returned claimed card {upd_c.get('id')} in updated_cards!")
                if claimed and cid in res_ro.get("updated_ids", []):
                    stats["violations"].append(f"reorder_cards mutated card {cid} while held by {agent}!")
                stats["reorders_ok"] += 1
        except cns_control.ControlError as exc:
            if exc.code in ("queue_rev_conflict", "card_claimed_by_agent"):
                stats["reorder_cas_conflicts"] += 1
            else:
                stats["violations"].append(f"Unexpected ControlError in reorder_cards: {exc.code} {exc}")

        # Post a board message in user's shard
        try:
            cns_board.post_message(
                repo_dir,
                from_agent=agent,
                user=user_handle,
                to="@all",
                kind="note",
                epic="EPIC_001_SIM",
                card=cid if claimed else None,
                message=f"{agent} round {rnd} progress",
            )
            stats["posts_ok"] += 1
        except cns_board.BoardPausedError:
            pass

        if res_acquired:
            try:
                cns_board.unreserve(repo_dir, key=res_key, agent=agent)
            except ValueError:
                pass

        if claimed:
            t_rel = time.time()
            epic.release_card(
                ep,
                cid,
                status="todo",
                agent=agent,
                note=f"Release round {rnd}",
                expected_claim_epoch=held_epoch,
            )
            stats["events"].append({
                "kind": "release",
                "t": t_rel,
                "clone": repo_dir.name,
                "card_id": cid,
                "agent": agent,
                "epoch": held_epoch,
            })

    out_path.write_text(json.dumps(stats), encoding="utf-8")
    return 0


def _spawn_workers(
    coordinators: list[dict[str, str]],
    *,
    clone_a: Path,
    clone_b: Path,
    rounds: int,
    seed: int,
    mode: str,
    run_dir: Path,
) -> list[dict[str, Any]]:
    barrier = run_dir / f"barrier_{mode}.go"
    if barrier.exists():
        barrier.unlink()

    worker_env = dict(os.environ)
    extra_paths = [str(FRAMEWORK_DIR), str(Path(yaml.__file__).resolve().parent.parent)]
    if worker_env.get("PYTHONPATH"):
        extra_paths.append(worker_env["PYTHONPATH"])
    worker_env["PYTHONPATH"] = os.pathsep.join(extra_paths)

    procs: list[tuple[dict[str, str], subprocess.Popen[str], Path]] = []
    for i, coord in enumerate(coordinators):
        target_clone = clone_a if coord["clone"] == "clone_a" else clone_b
        out_path = run_dir / f"worker_{mode}_{i}.json"
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--_worker",
            "--repo", str(target_clone),
            "--agent", coord["agent"],
            "--user", coord["handle"],
            "--rounds", str(rounds),
            "--seed", str(seed + i * 101),
            "--mode", mode,
            "--barrier", str(barrier),
            "--out", str(out_path),
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=worker_env)
        procs.append((coord, proc, out_path))

    # Release barrier once all processes are launched
    time.sleep(0.05)
    barrier.write_text("go\n", encoding="utf-8")

    results: list[dict[str, Any]] = []
    for coord, proc, out_path in procs:
        stdout, stderr = proc.communicate(timeout=120)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Worker {coord['agent']} ({mode}) exited {proc.returncode}:\n{stdout}\n{stderr}"
            )
        results.append(json.loads(out_path.read_text(encoding="utf-8")))
    return results


def _audit_worker_claim_timeline(events: list[dict[str, Any]], violations: list[str]) -> None:
    """Verify no two agents held overlapping active claim intervals on the same clone+card."""
    active: dict[tuple[str, str], tuple[str, int]] = {}
    ordered = sorted(events, key=lambda e: (float(e.get("t", 0.0)), 0 if e["kind"] == "release" else 1))
    for ev in ordered:
        key = (str(ev["clone"]), str(ev["card_id"]))
        agent = str(ev["agent"])
        kind = str(ev["kind"])
        epoch = int(ev.get("epoch") or 0)
        if kind == "claim":
            if key in active:
                prev_agent, prev_epoch = active[key]
                if prev_agent != agent and prev_epoch == epoch:
                    violations.append(
                        f"Double-claim overlap on {key[0]}/{key[1]}: {prev_agent} and {agent} (epoch {epoch})"
                    )
            active[key] = (agent, epoch)
        elif kind == "release":
            cur = active.get(key)
            if cur and cur[0] == agent:
                active.pop(key, None)


def _audit_remote_user_shards(bare_remote: Path, handles: list[str], violations: list[str]) -> list[str]:
    """Inspect refs/eos/users/* blobs in the bare remote for zero cross-user shard corruption."""
    synced_refs: list[str] = []
    for handle in handles:
        ref = f"refs/eos/users/{handle}"
        rev = _git(bare_remote, "rev-parse", "--verify", ref, check=False)
        if rev.returncode != 0:
            violations.append(f"Expected remote ref {ref} missing after sync")
            continue
        synced_refs.append(ref)
        cat = _git(bare_remote, "show", f"{ref}:messages.jsonl", check=False)
        if cat.returncode != 0:
            continue
        for line in cat.stdout.splitlines():
            if not line.strip():
                continue
            msg = json.loads(line)
            from_user = str(msg.get("from_user") or "").strip().lower()
            if from_user and from_user != handle.lower():
                violations.append(
                    f"Cross-user shard corruption in {ref}: message {msg.get('id')} authored by {from_user!r}"
                )
    return synced_refs


def run_metaswarm_sim(*, coordinators_n: int = 6, rounds: int = 30, seed: int = 42) -> dict[str, Any]:
    """Run the full multi-process Metaswarm collision and sync simulation."""
    t_start = time.monotonic()
    violations: list[str] = []

    with tempfile.TemporaryDirectory(prefix="cns_metaswarm_sim_") as td:
        tmp_root = Path(td)
        old_home = os.environ.get("HOME")
        sim_home = tmp_root / "_sim_home"
        sim_home.mkdir(parents=True, exist_ok=True)
        os.environ["HOME"] = str(sim_home)
        try:
            _reset_caches()
            num_cards = max(16, coordinators_n * 3)
            bare, clone_a, clone_b, coordinators = _setup_multiuser_topology(
                tmp_root,
                num_coordinators=coordinators_n,
                num_cards=num_cards,
            )

            run_dir = tmp_root / "_sim_runs"
            run_dir.mkdir(parents=True, exist_ok=True)

            # 1. Concurrent N-process race wave across 2 clones
            race_results = _spawn_workers(
                coordinators,
                clone_a=clone_a,
                clone_b=clone_b,
                rounds=rounds,
                seed=seed,
                mode="race",
                run_dir=run_dir,
            )

            all_events: list[dict[str, Any]] = []
            for r in race_results:
                violations.extend(r.get("violations") or [])
                all_events.extend(r.get("events") or [])
            _audit_worker_claim_timeline(all_events, violations)

            # Sync all user shards from clone_a and clone_b to bare remote
            for c in coordinators:
                c_repo = clone_a if c["clone"] == "clone_a" else clone_b
                _reset_caches()
                cns_board.sync_git_ref(c_repo, user_handle=c["handle"], verify_signatures=False)

            # 2. Leader pause -> clone_b sync -> concurrent worker pause probes -> resume -> sync
            _reset_caches()
            cns_board.pause_board(clone_a, message="Metaswarm sim pause", by="alice")
            cns_board.sync_git_ref(clone_a, user_handle="alice", verify_signatures=False)
            _reset_caches()
            sync_b_paused = cns_board.sync_git_ref(clone_b, user_handle="bob", pull_only=True, verify_signatures=False)
            if not sync_b_paused.get("paused"):
                violations.append("clone_b did not observe paused=True after syncing refs/eos/control")

            pause_results = _spawn_workers(
                coordinators,
                clone_a=clone_a,
                clone_b=clone_b,
                rounds=1,
                seed=seed + 999,
                mode="paused_probe",
                run_dir=run_dir,
            )
            pause_refusals = sum(int(r.get("pause_claim_refusals") or 0) for r in pause_results)
            pause_checkins = sum(int(r.get("pause_checkins") or 0) for r in pause_results)
            for r in pause_results:
                violations.extend(r.get("violations") or [])
            if pause_refusals != coordinators_n:
                violations.append(f"Expected {coordinators_n} paused claim refusals, got {pause_refusals}")
            if pause_checkins != coordinators_n:
                violations.append(f"Expected {coordinators_n} paused check-ins, got {pause_checkins}")

            _reset_caches()
            cns_board.resume_board(clone_a, message="Metaswarm sim resume", by="alice")
            cns_board.sync_git_ref(clone_a, user_handle="alice", verify_signatures=False)
            _reset_caches()
            sync_b_resumed = cns_board.sync_git_ref(clone_b, user_handle="bob", pull_only=True, verify_signatures=False)
            if sync_b_resumed.get("paused"):
                violations.append("clone_b remained paused=True after Leader resume + sync")

            # 3. Rolling archive rollover + archive_watermark_ts non-resurrection check
            _reset_caches()
            for c in coordinators:
                c_repo = clone_a if c["clone"] == "clone_a" else clone_b
                _reset_caches()
                cns_board.sync_git_ref(c_repo, user_handle=c["handle"], verify_signatures=False)

            _reset_caches()
            pre_msgs = cns_board.read_messages(clone_a, limit=5000)
            pre_archive_ids = {str(m["id"]) for m in pre_msgs if m.get("id")}
            arc_res = cns_board.archive_board(clone_a, reason="Sim rolling rollover", archived_by="alice", force=True)
            wm = cns_board.get_archive_watermark(clone_a)
            if not wm:
                violations.append("archive_watermark_ts missing after archive_board")

            # Advance past the 1-second ISO-8601 archive_watermark_ts boundary before posting a post-archive message
            time.sleep(1.1)
            _reset_caches()
            post_arc_msg = cns_board.post_message(
                clone_b,
                from_agent="bob-agent",
                user="bob",
                to="@all",
                kind="note",
                message="Post-archive fresh convergence message",
            )
            cns_board.sync_git_ref(clone_b, user_handle="bob", verify_signatures=False)
            _reset_caches()
            cns_board.sync_git_ref(clone_a, user_handle="alice", verify_signatures=False)

            active_after_sync = cns_board.read_messages(clone_a, limit=5000)
            active_after_ids = {str(m["id"]) for m in active_after_sync if m.get("id")}
            resurrected = pre_archive_ids & active_after_ids
            if resurrected:
                violations.append(f"Archived messages resurrected after sync_git_ref: {sorted(resurrected)[:5]}")
            if str(post_arc_msg["id"]) not in active_after_ids:
                violations.append("Post-archive message from clone_b missing on clone_a after sync_git_ref")

            # 4. Audit bare remote per-user refs and final schema convergence
            synced_refs = _audit_remote_user_shards(bare, [c["handle"] for c in coordinators], violations)
            for label, clone_path in (("clone_a", clone_a), ("clone_b", clone_b)):
                ep = epic.load_epic(clone_path / "specs" / "EPIC_001_SIM")
                rep = epic.validate(ep)
                if rep.errors:
                    violations.append(f"{label} epic validation errors: {rep.errors}")
                cards_final, _ = epic.load_cards(ep)
                still_claimed = [cid for cid, c in cards_final.items() if epic.is_card_claimed(c)]
                if still_claimed:
                    violations.append(f"{label} has unreleased cards after convergence: {still_claimed}")

            claim_wins = sum(int(r.get("claim_wins") or 0) for r in race_results)
            claim_refusals = sum(int(r.get("claim_refusals") or 0) for r in race_results)
            reorders_ok = sum(int(r.get("reorders_ok") or 0) for r in race_results)
            reorder_cas_conflicts = sum(int(r.get("reorder_cas_conflicts") or 0) for r in race_results)
            reservations_ok = sum(int(r.get("reservations_ok") or 0) for r in race_results)
            reservation_conflicts = sum(int(r.get("reservation_conflicts") or 0) for r in race_results)
            posts_ok = sum(int(r.get("posts_ok") or 0) for r in race_results)

            return {
                "ok": len(violations) == 0,
                "mode": "metaswarm_sim",
                "coordinators": coordinators_n,
                "rounds": rounds,
                "clones": 2,
                "total_ops": claim_wins + claim_refusals + reorders_ok + reorder_cas_conflicts + reservations_ok + posts_ok,
                "claim_wins": claim_wins,
                "claim_refusals": claim_refusals,
                "reorders_ok": reorders_ok,
                "reorder_cas_conflicts": reorder_cas_conflicts,
                "reservations_ok": reservations_ok,
                "reservation_conflicts": reservation_conflicts,
                "posts_ok": posts_ok,
                "pause_claim_refusals": pause_refusals,
                "pause_checkins": pause_checkins,
                "archived_messages": int(arc_res.get("archived_messages") or 0),
                "archive_watermark_ts": wm,
                "synced_user_refs": synced_refs,
                "invariant_violations": violations,
                "elapsed_seconds": round(time.monotonic() - t_start, 3),
            }
        finally:
            if old_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = old_home
            _reset_caches()


def run_scale_bench(
    *,
    num_epics: int = 50,
    cards_per_epic: int = 30,
    num_archives: int = 20,
    claim_budget_ms: float = 100.0,
    snapshot_budget_ms: float = 100.0,
    poll_budget_ms: float = 15.0,
    search_budget_ms: float = 30.0,
) -> dict[str, Any]:
    """Generate a synthetic N-epic / M-card repo and measure p50/p95 operation latencies."""
    t_setup_start = time.perf_counter()
    violations: list[str] = []

    with tempfile.TemporaryDirectory(prefix="cns_scale_bench_") as td:
        tmp_root = Path(td)
        old_home = os.environ.get("HOME")
        bench_home = tmp_root / "_bench_home"
        bench_home.mkdir(parents=True, exist_ok=True)
        os.environ["HOME"] = str(bench_home)
        try:
            _reset_caches()
            repo = tmp_root / "repo"
            repo.mkdir(parents=True, exist_ok=True)
            (repo / ".git").mkdir()
            (repo / "cns").mkdir()
            (repo / "cns" / "cns_repo_config.yaml").write_text(
                "\n".join([
                    "repo_id: scale-bench",
                    "approval_authority: Bench",
                    "streams:",
                    "  - id: epics",
                    "    title: Scale Epics",
                    "    kind: epics_dir",
                    "    path: specs",
                    "    category: epics",
                    "",
                ]),
                encoding="utf-8",
            )

            epics_list: list[epic.Epic] = []
            for e in range(1, num_epics + 1):
                ep_dir = repo / "specs" / f"EPIC_{e:03d}_BND"
                epic.init_epic(ep_dir, f"EPIC_{e:03d}_BND", f"Bench Epic {e}", light=True)
                ep = epic.load_epic(ep_dir)
                for c in range(1, cards_per_epic + 1):
                    epic.new_card(
                        ep,
                        f"S1-{c:02d}",
                        f"Bench card {e}.{c}",
                        "S1",
                        scope=f"Synthetic scale card {e}.{c}",
                        status="todo",
                        owns_paths=[f"pkg/e{e}/c{c}.py"] if (c % 3 == 1) else None,
                    )
                epics_list.append(ep)
            setup_ms = (time.perf_counter() - t_setup_start) * 1000.0

            # 1. Claim latency across 20 claims
            claim_samples: list[float] = []
            for idx in range(20):
                ep = epics_list[idx % len(epics_list)]
                cid = f"S1-{(idx // len(epics_list)) + 1:02d}"
                s = time.perf_counter()
                epic.claim_card(ep, cid, agent=f"bench-{idx % 6}")
                claim_samples.append((time.perf_counter() - s) * 1000.0)

            # 2. Warm collect_repo_snapshot (raw) + in-memory JSON serialization (site cache equivalent)
            warm_snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
            snap_samples: list[float] = []
            for _ in range(10):
                s = time.perf_counter()
                warm_snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
                snap_samples.append((time.perf_counter() - s) * 1000.0)

            cached_snap_samples: list[float] = []
            for _ in range(10):
                s = time.perf_counter()
                _ = json.dumps(warm_snap, ensure_ascii=False).encode("utf-8")
                cached_snap_samples.append((time.perf_counter() - s) * 1000.0)

            # 3. Board poll & 20-archive search
            for a in range(num_archives):
                for m in range(10):
                    cns_board.post_message(
                        repo,
                        from_agent="alice",
                        to="@all",
                        kind="note",
                        message=f"archive chunk {a} msg {m} token_{a}",
                    )
                cns_board.archive_board(repo, reason=f"bench archive {a}", force=True)
            for m in range(10):
                cns_board.post_message(repo, from_agent="alice", to="@all", kind="note", message=f"active {m}")

            poll_samples: list[float] = []
            for _ in range(30):
                s = time.perf_counter()
                cns_board.read_messages_with_meta(repo, limit=20)
                poll_samples.append((time.perf_counter() - s) * 1000.0)

            search_samples: list[float] = []
            for a in range(max(1, num_archives)):
                s = time.perf_counter()
                hits = cns_board.search_messages(repo, f"token_{a}", include_archive=True, limit=10)
                search_samples.append((time.perf_counter() - s) * 1000.0)
                if not hits:
                    violations.append(f"search_messages missed token_{a}")

            metrics = {
                "claim_ms": {
                    "p50": round(statistics.median(claim_samples), 2),
                    "p95": round(_percentile(claim_samples, 0.95), 2),
                    "budget_p95": claim_budget_ms,
                },
                "warm_collect_repo_snapshot_ms": {
                    "p50": round(statistics.median(snap_samples), 2),
                    "p95": round(_percentile(snap_samples, 0.95), 2),
                    "budget_p95": snapshot_budget_ms,
                },
                "cached_snapshot_serialize_ms": {
                    "p50": round(statistics.median(cached_snap_samples), 2),
                    "p95": round(_percentile(cached_snap_samples, 0.95), 2),
                    "budget_p95": snapshot_budget_ms,
                },
                "board_poll_ms": {
                    "p50": round(statistics.median(poll_samples), 2),
                    "p95": round(_percentile(poll_samples, 0.95), 2),
                    "budget_p95": poll_budget_ms,
                },
                "search_messages_archives_ms": {
                    "p50": round(statistics.median(search_samples), 2),
                    "p95": round(_percentile(search_samples, 0.95), 2),
                    "budget_p95": search_budget_ms,
                },
            }

            if metrics["claim_ms"]["p95"] >= claim_budget_ms:
                violations.append(f"claim p95 {metrics['claim_ms']['p95']}ms >= {claim_budget_ms}ms")
            if metrics["warm_collect_repo_snapshot_ms"]["p95"] >= snapshot_budget_ms:
                violations.append(
                    f"warm collect_repo_snapshot p95 {metrics['warm_collect_repo_snapshot_ms']['p95']}ms >= {snapshot_budget_ms}ms"
                )
            if metrics["board_poll_ms"]["p95"] >= poll_budget_ms:
                violations.append(f"board poll p95 {metrics['board_poll_ms']['p95']}ms >= {poll_budget_ms}ms")
            if metrics["search_messages_archives_ms"]["p95"] >= search_budget_ms:
                violations.append(
                    f"search_messages({num_archives} archives) p95 {metrics['search_messages_archives_ms']['p95']}ms >= {search_budget_ms}ms"
                )

            return {
                "ok": len(violations) == 0,
                "mode": "scale_bench",
                "epics": num_epics,
                "cards_per_epic": cards_per_epic,
                "total_cards": num_epics * cards_per_epic,
                "archives": num_archives,
                "setup_ms": round(setup_ms, 1),
                "metrics": metrics,
                "invariant_violations": violations,
            }
        finally:
            if old_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = old_home
            _reset_caches()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Multi-process Metaswarm simulator and 50-epic scale benchmark.")
    parser.add_argument("--coordinators", type=int, default=6, help="Number of concurrent OS coordinator processes")
    parser.add_argument("--rounds", type=int, default=30, help="Race rounds per coordinator process")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic PRNG seed")
    parser.add_argument("--scale-bench", action="store_true", help="Run 50-epic / 1,500-card scale benchmark")
    parser.add_argument("--epics", type=int, default=50, help="Epic count for --scale-bench")
    parser.add_argument("--cards-per-epic", type=int, default=30, help="Cards per epic for --scale-bench")
    parser.add_argument(
        "--max-snapshot-ms",
        "--snapshot-budget-ms",
        dest="max_snapshot_ms",
        type=float,
        default=100.0,
        help="p95 budget for warm collect_repo_snapshot",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")

    # Internal worker subprocess flags
    parser.add_argument("--_worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--repo", default="", help=argparse.SUPPRESS)
    parser.add_argument("--agent", default="", help=argparse.SUPPRESS)
    parser.add_argument("--user", default="", help=argparse.SUPPRESS)
    parser.add_argument("--mode", default="race", help=argparse.SUPPRESS)
    parser.add_argument("--barrier", default="", help=argparse.SUPPRESS)
    parser.add_argument("--out", default="", help=argparse.SUPPRESS)

    args = parser.parse_args(argv)
    if args._worker:
        return _worker_entrypoint(args)

    if args.scale_bench:
        res = run_scale_bench(
            num_epics=args.epics,
            cards_per_epic=args.cards_per_epic,
            snapshot_budget_ms=args.max_snapshot_ms,
        )
    else:
        res = run_metaswarm_sim(
            coordinators_n=max(2, args.coordinators),
            rounds=max(1, args.rounds),
            seed=args.seed,
        )

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        if res["mode"] == "scale_bench":
            print(f"EOS Scale Bench ({res['epics']} epics x {res['cards_per_epic']} cards = {res['total_cards']} cards, {res['archives']} archives):")
            for k, v in res["metrics"].items():
                print(f"  {k}: p50={v['p50']}ms, p95={v['p95']}ms (budget < {v['budget_p95']}ms)")
        else:
            print(
                f"EOS Metaswarm Sim ({res['coordinators']} coordinators, {res['rounds']} rounds, "
                f"{res['clones']} clones, {res['elapsed_seconds']}s):"
            )
            print(
                f"  claims={res['claim_wins']} wins / {res['claim_refusals']} refusals | "
                f"reorders={res['reorders_ok']} ok / {res['reorder_cas_conflicts']} CAS conflicts | "
                f"pause={res['pause_claim_refusals']} refusals / {res['pause_checkins']} checkins | "
                f"refs={len(res['synced_user_refs'])}"
            )
        if res["invariant_violations"]:
            print("VIOLATIONS:", file=sys.stderr)
            for v in res["invariant_violations"]:
                print(f"  - {v}", file=sys.stderr)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
