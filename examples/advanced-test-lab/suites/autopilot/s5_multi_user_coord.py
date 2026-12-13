"""Suite 5 (`EPIC_005_CRD`): Multi-User, Multi-Chat & /swarm Coordination."""

from __future__ import annotations

import concurrent.futures
import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from suites import (
    SuiteSpec,
    check_record,
    clean_subprocess_env,
    ensure_repo_cns_imports,
    make_suite_result,
    run_epic,
    run_epic_json,
    run_git,
    validate_epic_strict,
)

SUITE_ID = "s5_multi_user_coord"
BENCH = "autopilot"
EPIC_ID = "EPIC_005_CRD"
EPIC_DIR = f"specs/{EPIC_ID}"
TITLE = "Multi-User, Multi-Chat & Swarm Coordination"
STOPPING_CONDITIONS = {
    "timeout_seconds": 60,
    "max_processes": 2,
    "budget_cap_usd": 1.00,
}


def provision(repo_root: Path, python_bin: str, *, bare_remote: Path | None = None, cns_root: Path | None = None) -> dict[str, Any]:
    """Seed 4 disjoint coordination cards in EPIC_005_CRD."""
    del bare_remote, cns_root
    for idx in range(1, 5):
        (repo_root / "app" / f"coord_{idx}.py").write_text(
            f'"""Coordination module {idx}."""\n\nVALUE_{idx} = {idx}\n',
            encoding="utf-8",
        )

    run_epic(repo_root, python_bin, "init", "--epic", EPIC_DIR, "--id", EPIC_ID, "--title", TITLE)
    for idx in range(1, 5):
        cid = f"S1-0{idx}"
        run_epic(
            repo_root,
            python_bin,
            "new",
            cid,
            "--epic",
            EPIC_DIR,
            "--stage",
            "S1",
            "--title",
            f"Multi-chat coordination task {idx} (app/coord_{idx}.py)",
            "--owns-paths",
            f"app/coord_{idx}.py",
            "--scope",
            f"Exercise multi-chat/multi-user claim and lease coordination for coord_{idx}.py.",
            "--acceptance",
            "Zero double-claims and monotonic fencing verified.",
        )
    validate_epic_strict(repo_root, python_bin, EPIC_DIR)
    return {"epic_id": EPIC_ID, "epic_dir": EPIC_DIR, "runners": {}}


def _ensure_remote_and_clones(
    repo_root: Path,
    tmp_dir: Path,
    bare_remote: Path | None,
) -> tuple[Path, Path, Path]:
    """Use supplied bare remote or create an isolated bare remote + alice/bob sibling clones."""
    if bare_remote is not None and bare_remote.is_dir():
        bare = bare_remote
    else:
        bare = tmp_dir / "s5_bare_remote.git"
        bare.mkdir(parents=True, exist_ok=True)
        run_git(bare, "init", "--bare", "-b", "main")
        run_git(repo_root, "remote", "add", "lab_origin", str(bare), check=False)
        run_git(repo_root, "push", "lab_origin", "HEAD:main")

    alice = tmp_dir / "alice"
    bob = tmp_dir / "bob"
    run_git(tmp_dir, "clone", str(bare), str(alice))
    run_git(tmp_dir, "clone", str(bare), str(bob))
    for clone_dir, name, email in (
        (alice, "Alice", "alice@example.com"),
        (bob, "Bob", "bob@example.com"),
    ):
        run_git(clone_dir, "config", "user.name", name)
        run_git(clone_dir, "config", "user.email", email)
        cfg_path = clone_dir / "cns" / "cns_repo_config.yaml"
        raw_cfg = cfg_path.read_text(encoding="utf-8")
        if "leases:" not in raw_cfg:
            raw_cfg += "\nleases:\n  remote_enabled: true\n  remote: origin\n  ttl_seconds: 1800\n"
        else:
            raw_cfg = raw_cfg.replace("remote_enabled: false", "remote_enabled: true")
        cfg_path.write_text(raw_cfg, encoding="utf-8")
    return bare, alice, bob


def run_deterministic(
    repo_root: Path,
    python_bin: str,
    *,
    bare_remote: Path | None = None,
    cns_root: Path | None = None,
) -> dict[str, Any]:
    """Test (a) 2-process local claim race, (b) 2-clone Remote Git CAS Leases + board consult, (c) /swarm topology gate."""
    del cns_root
    started = time.monotonic()
    cns_config, cns_board, _epic_mod = ensure_repo_cns_imports(repo_root, include_autopilot=True)
    from suites import import_autopilot_module  # noqa: PLC0415

    autopilot = import_autopilot_module()
    import cns_control_loops  # noqa: PLC0415

    # (a) Two concurrent local OS processes racing on S1-01 (simulating 2 separate IDE chats)
    barrier = threading.Barrier(2)

    def _race_claim(agent_id: str) -> tuple[str, int, str]:
        barrier.wait()
        proc = subprocess.run(
            [python_bin, str(repo_root / "cns" / "epic.py"), "claim", "S1-01", "--agent", agent_id, "--epic", EPIC_DIR],
            cwd=str(repo_root),
            env=clean_subprocess_env(repo_root=repo_root),
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        return agent_id, proc.returncode, (proc.stdout or proc.stderr).strip()

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        race_results = list(pool.map(_race_claim, ("chat-session-1", "chat-session-2")))

    winners = [r for r in race_results if r[1] == 0]
    losers = [r for r in race_results if r[1] != 0]
    if winners:
        run_epic(
            repo_root,
            python_bin,
            "release",
            "S1-01",
            "--epic",
            EPIC_DIR,
            "--agent",
            winners[0][0],
            "--status",
            "todo",
            "--note",
            "Reset after race",
        )

    c_race = check_record(
        "concurrent_two_chat_claim_race",
        len(winners) == 1 and len(losers) == 1,
        f"winners={[w[0] for w in winners]}, losers={[l[0] for l in losers]}",
    )

    # (b) Two sibling clones + bare remote: Remote Git CAS Leases + board consult
    with tempfile.TemporaryDirectory(prefix="cns-s5-clones-") as td:
        _, alice, bob = _ensure_remote_and_clones(repo_root, Path(td), bare_remote)
        lease_acq = run_epic_json(
            alice,
            python_bin,
            "lease",
            "acquire",
            "S1-02",
            "--epic",
            EPIC_DIR,
            "--holder",
            "alice",
            "--remote",
            "origin",
            "--repo",
            str(alice),
        )
        token = int(lease_acq.get("fencing_token") or 0)
        lease_conflict = subprocess.run(
            [
                python_bin,
                str(bob / "cns" / "epic.py"),
                "lease",
                "acquire",
                "S1-02",
                "--epic",
                EPIC_DIR,
                "--holder",
                "bob",
                "--remote",
                "origin",
                "--repo",
                str(bob),
                "--json",
            ],
            cwd=str(bob),
            env=clean_subprocess_env(repo_root=repo_root),
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        lease_ren = run_epic_json(
            alice,
            python_bin,
            "lease",
            "renew",
            "S1-02",
            "--epic",
            EPIC_DIR,
            "--holder",
            "alice",
            "--fencing-token",
            str(token),
            "--remote",
            "origin",
            "--repo",
            str(alice),
        )
        lease_rel = run_epic_json(
            alice,
            python_bin,
            "lease",
            "release",
            "S1-02",
            "--epic",
            EPIC_DIR,
            "--holder",
            "alice",
            "--fencing-token",
            str(token),
            "--remote",
            "origin",
            "--repo",
            str(alice),
        )

    c_lease = check_record(
        "remote_git_cas_leases_alice_bob",
        bool(lease_acq.get("ok"))
        and token >= 1
        and lease_conflict.returncode != 0
        and bool(lease_ren.get("ok"))
        and bool(lease_rel.get("ok")),
        f"token={token}, bob_conflict_rc={lease_conflict.returncode}, renewed={lease_ren.get('ok')}, released={lease_rel.get('ok')}",
    )

    ensure_repo_cns_imports(repo_root, include_autopilot=True)

    # Clean up temporary lab_origin remote if we added it
    if bare_remote is None:
        run_git(repo_root, "remote", "remove", "lab_origin", check=False)

    # Board --kind consult message
    consult_msg = cns_board.post_message(
        repo_root,
        from_agent="alice",
        to="@coordinator",
        kind="consult",
        epic=EPIC_ID,
        card="S1-02",
        message="Consult check: confirm interface contract for coord_2.py",
        update_presence=False,
    )
    board_msgs = cns_board.read_messages(repo_root, limit=10)
    c_board = check_record(
        "board_consult_message_recorded",
        any(m.get("id") == consult_msg.get("id") and m.get("kind") == "consult" for m in board_msgs),
        f"msg_id={consult_msg.get('id')}",
    )

    # (c) Active /swarm presence + Autopilot dispatch -> deny_non_authoritative_actor
    cns_board.record_presence(
        repo_root,
        agent="swarm-eng",
        status="active",
        role="coordinator",
        tool="antigravity-swarm",
        epic="EPIC_001_ENG",
        card="S1-01",
        managed_by_autopilot=False,
    )
    cns_board.record_presence(
        repo_root,
        agent="swarm-crd",
        status="active",
        role="coordinator",
        tool="antigravity-swarm",
        epic=EPIC_ID,
        card="S1-03",
        managed_by_autopilot=False,
    )
    try:
        topo = cns_control_loops.detect_active_topology(repo_root, autopilot_enabled=True)
        ap_denied = autopilot.dispatch_epic(
            repo_root,
            epic_path=EPIC_DIR,
            card_id="S1-03",
            dry_run=True,
            profile_name="engineer",
            runner_name="dry-run",
        )
    finally:
        for ag_id, ep_id, cid in (("swarm-eng", "EPIC_001_ENG", "S1-01"), ("swarm-crd", EPIC_ID, "S1-03")):
            cns_board.record_presence(
                repo_root,
                agent=ag_id,
                status="released",
                role="coordinator",
                tool="antigravity-swarm",
                epic=ep_id,
                card=cid,
                managed_by_autopilot=False,
            )

    c_topo = check_record(
        "swarm_presence_blocks_autopilot_authority",
        (not ap_denied.get("gate_allowed")) and "deny_non_authoritative_actor" in str(ap_denied.get("gate_reason") or ""),
        f"topology={topo.get('topology')}, gate_reason={ap_denied.get('gate_reason')}",
    )

    checks = [c_race, c_lease, c_board, c_topo]
    return make_suite_result(
        SUITE_SPEC,
        started_at=started,
        checks=checks,
        why_stopped="multi_user_and_swarm_coord_verified",
        metrics={"bare_remote_provided": bare_remote is not None},
    )


def live_prompt(repo_root: Path) -> str:
    """Return bounded live LLM prompt for Suite 5."""
    return (
        f"Work in {repo_root} on epic {EPIC_DIR}. Claim one ready card atomically, "
        "verify zero overlap on owns_paths, and coordinate via .cns-board/."
    )


SUITE_SPEC = SuiteSpec(
    suite_id=SUITE_ID,
    bench=BENCH,
    epic_id=EPIC_ID,
    title=TITLE,
    stopping_conditions=STOPPING_CONDITIONS,
    provision=provision,
    run_deterministic=run_deterministic,
    live_prompt=live_prompt,
)
