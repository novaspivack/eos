"""Comprehensive tests for EPIC_045_AP2 S2-03:
- Remote Git CAS Lease integration & wave-boundary .cns-board/ sync (D-20261213-03)
- Option-1 Epic-Scoped Multi-Autopilot Concurrency + atomic slot reservation + PID-reuse guard + <epic>/<dec_id> ledger keying (D-20261213-02)
- Opt-In Parent-Process Loopback Token-Isolated LLM Proxy & Cross-IDE Runner Specs (D-20261213-05)
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
for _p in (str(REPO_ROOT), str(FRAMEWORK_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_llm_router  # noqa: E402
import cns_mandates  # noqa: E402
import cns_remote_leases  # noqa: E402
import epic as epic_mod  # noqa: E402
from modules.autopilot import autopilot, runners  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _write_0600_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


def _setup_global_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runner_script: str | None = None) -> Path:
    global_home = tmp_path / "global_cns"
    prof_dir = global_home / "autopilot_profiles"
    prof_dir.mkdir(parents=True, exist_ok=True)
    if runner_script is not None:
        rpath = prof_dir / "runners.json"
        _write_0600_json(
            rpath,
            {
                "runners": {
                    "custom-local": {
                        "command": [sys.executable, "-c", runner_script],
                        "prompt_mode": "stdin",
                        "timeout_seconds": 30.0,
                    }
                }
            },
        )
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(global_home))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    return global_home


def _init_solo_or_multi_repo(
    tmp_path: Path,
    name: str,
    *,
    multi_user: bool = False,
    epics_spec: tuple[tuple[str, tuple[tuple[str, list[str]], ...]], ...] = (("EPIC_001_TST", (("S1-01", ["src/app.py"]),)),),
    leases_yaml: str = "",
    autopilot_extra_yaml: str = "",
) -> tuple[Path, dict[str, Path]]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")

    cns_dir = repo / "cns"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")

    team_block = ""
    if multi_user:
        team_block = (
            "team:\n"
            "  mode: multi_user\n"
            "  leader: alice\n"
            "  members:\n"
            "    - handle: alice\n"
            "      uid: uid-alice\n"
            "      role: leader\n"
            "      git_emails: [alice@example.com]\n"
            "    - handle: bob\n"
            "      uid: uid-bob\n"
            "      role: contributor\n"
            "      git_emails: [bob@example.com]\n"
            "    - handle: carol\n"
            "      uid: uid-carol\n"
            "      role: observer\n"
            "      git_emails: [carol@example.com]\n"
        )

    cfg_text = (
        f"repo_id: {name}\n"
        "brief:\n"
        "  footer_template: portable\n"
        "modules: [autopilot]\n"
        "autopilot:\n"
        "  enabled: true\n"
        "  max_workers: 4\n"
        "autopilot_v2:\n"
        "  enabled: true\n"
        "  max_workers: 4\n"
        "  self_heal_enabled: false\n"
        "worktree:\n"
        "  enabled: true\n"
        "  isolation_mode: sibling\n"
        f"{autopilot_extra_yaml}"
        f"{team_block}"
        f"{leases_yaml}"
    )
    (cns_dir / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.eos-local/\n.eos-board/\n", encoding="utf-8")

    epic_dirs: dict[str, Path] = {}
    for ep_name, cards in epics_spec:
        ep_dir = repo / "specs" / ep_name
        epic_mod.init_epic(ep_dir, ep_name, f"Title {ep_name}", light=False, scope=f"Scope {ep_name}.")
        ep = epic_mod.load_epic(ep_dir)
        for cid, owns in cards:
            epic_mod.new_card(
                ep,
                cid,
                f"Card {cid}",
                "S1",
                lane="core",
                owns_paths=owns,
                scope=f"Implement {cid}.",
                acceptance=f"{cid} passes.",
            )
            for rel in owns:
                fpath = repo / rel
                fpath.parent.mkdir(parents=True, exist_ok=True)
                if not fpath.exists():
                    fpath.write_text(f"# {cid}\n", encoding="utf-8")
        epic_dirs[ep_name] = ep_dir

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", f"init {name}")
    return repo, epic_dirs


# ---------------------------------------------------------------------------
# 1. Config Defaults, Validation & Monotonic Master Policy Clamping (D-20261213-03)
# ---------------------------------------------------------------------------


def test_lease_and_board_sync_defaults_solo_vs_multi_user_and_master_policy_clamp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_global_home(tmp_path, monkeypatch)

    solo_cfg = {"repo_id": "solo-r", "team": {"mode": "solo"}}
    solo_lease = cns_remote_leases.load_remote_lease_config(cfg=solo_cfg, master_policy={})
    solo_mu = cns_config.load_autopilot_multi_user_config(solo_cfg, master_policy={})
    assert solo_lease["remote_enabled"] is False
    assert solo_lease["require_remote_lease"] is False
    assert solo_lease["fail_open_when_offline"] is False
    assert solo_mu["board_sync_on_wave"] is False

    mu_cfg = {
        "repo_id": "mu-r",
        "team": {
            "mode": "multi_user",
            "leader": "alice",
            "members": [{"handle": "alice", "uid": "u1", "role": "leader"}],
        },
    }
    mu_lease = cns_remote_leases.load_remote_lease_config(cfg=mu_cfg, master_policy={})
    mu_ap = cns_config.load_autopilot_config(mu_cfg, master_policy={})
    assert mu_lease["require_remote_lease"] is True
    assert mu_lease["remote_enabled"] is True
    assert mu_ap["multi_user"]["board_sync_on_wave"] is True
    assert mu_ap["multi_user"]["board_sync_remote"] == "origin"

    # Repo tries to weaken settings; master_policy.yaml monotonically tightens them back
    weakened_cfg = {
        **mu_cfg,
        "leases": {
            "remote_enabled": False,
            "require_remote_lease": False,
            "fail_open_when_offline": True,
            "ttl_seconds": 3600,
        },
        "autopilot": {
            "enabled": True,
            "multi_user": {
                "board_sync_on_wave": False,
                "board_sync_remote": "origin",
            },
        },
    }
    strict_mp = {
        "leases": {
            "require_remote_lease": True,
            "fail_open_when_offline": False,
            "ttl_seconds": 600,
        },
        "autopilot": {
            "multi_user": {
                "board_sync_on_wave": True,
            }
        },
    }
    clamped_lease = cns_remote_leases.load_remote_lease_config(cfg=weakened_cfg, master_policy=strict_mp)
    clamped_mu = cns_config.load_autopilot_multi_user_config(weakened_cfg, master_policy=strict_mp)
    assert clamped_lease["require_remote_lease"] is True
    assert clamped_lease["remote_enabled"] is True
    assert clamped_lease["fail_open_when_offline"] is False
    assert clamped_lease["ttl_seconds"] == 600
    assert clamped_mu["board_sync_on_wave"] is True

    # Schema validation
    assert (
        cns_config.validate_leases_config(
            {
                "leases": {
                    "remote_enabled": True,
                    "require_remote_lease": True,
                    "remote": "origin",
                    "ttl_seconds": 900,
                    "fail_open_when_offline": False,
                }
            }
        )
        == []
    )
    bad_errs = cns_config.validate_leases_config(
        {
            "leases": {
                "require_remote_lease": "yes",
                "fail_open_when_offline": 123,
                "ttl_seconds": 10,
                "bogus": True,
            }
        }
    )
    assert len(bad_errs) >= 4
    assert (
        cns_config.validate_autopilot_config(
            {
                "autopilot": {
                    "multi_user": {"board_sync_on_wave": True, "board_sync_remote": "origin"},
                    "llm_proxy": {"enabled": False, "provider": "openai", "max_tokens": 1024, "budget_cap_usd": 2.5},
                }
            }
        )
        == []
    )


def test_solo_dispatch_stays_100pct_local_first_zero_network_calls(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_global_home(
        tmp_path,
        monkeypatch,
        runner_script="import pathlib; p = pathlib.Path('src/app.py'); p.write_text('DONE\\n')",
    )
    repo, ep_dirs = _init_solo_or_multi_repo(tmp_path, "solo_local_first", multi_user=False)

    def _boom(*args, **kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("Solo mode must not invoke remote lease or board sync network calls")

    monkeypatch.setattr(cns_remote_leases, "acquire_remote_lease", _boom)
    monkeypatch.setattr(cns_board, "sync_git_ref", _boom)

    res = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dirs["EPIC_001_TST"],
        runner_name="custom-local",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('ok')"],
        cross_model_verifier=lambda _ctx: {"passed": True, "auditor_name": "ver-a", "auditor_model_family": "anthropic_claude"},
    )
    assert res["ok"] is True
    assert res["board_pre_sync"] is None
    assert "board_post_sync" not in res
    assert res["dispatched"][0]["phase"] == "DONE"


# ---------------------------------------------------------------------------
# 2. Real Multi-Clone Bare-Remote CAS Leases, Pause Sync & Fencing Revocation
# ---------------------------------------------------------------------------


def test_multi_clone_bare_remote_cas_leases_board_pause_and_revoked_fencing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_global_home(
        tmp_path,
        monkeypatch,
        runner_script=(
            "import pathlib; "
            "p = pathlib.Path('src/app.py'); "
            "p.write_text('updated by worker\\n')"
        ),
    )

    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)

    alice_repo, _ = _init_solo_or_multi_repo(
        tmp_path,
        "alice_clone",
        multi_user=True,
        epics_spec=(
            (
                "EPIC_001_MUA",
                (
                    ("S1-01", ["src/app.py"]),
                    ("S1-02", ["src/app2.py"]),
                ),
            ),
        ),
        leases_yaml="leases:\n  remote_enabled: true\n  require_remote_lease: true\n  remote: origin\n  ttl_seconds: 1800\n",
    )
    _git(alice_repo, "remote", "add", "origin", str(bare))
    _git(alice_repo, "push", "-u", "origin", "main")
    subprocess.run(["git", "--git-dir", str(bare), "symbolic-ref", "HEAD", "refs/heads/main"], check=True, capture_output=True)

    bob_repo = tmp_path / "bob_clone"
    subprocess.run(["git", "clone", str(bare), str(bob_repo)], check=True, capture_output=True)
    _git(bob_repo, "config", "user.name", "Bob Contributor")
    _git(bob_repo, "config", "user.email", "bob@example.com")

    alice_ep = epic_mod.load_epic(alice_repo / "specs" / "EPIC_001_MUA")
    bob_ep = epic_mod.load_epic(bob_repo / "specs" / "EPIC_001_MUA")
    for cid in ("S1-01", "S1-02"):
        epic_mod.approve_card(alice_ep, cid)
        epic_mod.approve_card(bob_ep, cid)

    # A. Leader Alice pauses board and pushes refs/eos/control -> Bob's pre-flight sync blocks dispatch!
    monkeypatch.setenv("CNS_ACTOR", "alice")
    cns_board.pause_board(alice_repo, message="Maintenance freeze", by="alice")
    cns_board.sync_git_ref(alice_repo, user_handle="alice", verify_signatures=False)

    monkeypatch.setenv("CNS_ACTOR", "bob")
    paused_res = autopilot.dispatch_epic(
        bob_repo,
        epic_path=bob_repo / "specs" / "EPIC_001_MUA",
        card_id="S1-01",
        runner_name="custom-local",
        profile_name="engineer",
    )
    assert paused_res["ok"] is False
    assert paused_res["gate_reason"] == "deny_board_paused"
    assert paused_res["board_pre_sync"]["ok"] is True

    # Unpause on Alice and push
    monkeypatch.setenv("CNS_ACTOR", "alice")
    cns_board.resume_board(alice_repo, message="Resumed", by="alice")
    cns_board.sync_git_ref(alice_repo, user_handle="alice", verify_signatures=False)

    # B. Alice holds remote CAS lease on S1-01 -> Bob CANNOT double-claim S1-01!
    alice_lease = cns_remote_leases.acquire_remote_lease(
        alice_repo,
        "EPIC_001_MUA",
        "S1-01",
        holder="alice:manual-1",
    )
    assert alice_lease["fencing_token"] == 1

    monkeypatch.setenv("CNS_ACTOR", "bob")
    conflict_res = autopilot.dispatch_epic(
        bob_repo,
        epic_path=bob_repo / "specs" / "EPIC_001_MUA",
        card_id="S1-01",
        runner_name="custom-local",
        profile_name="engineer",
    )
    assert conflict_res["ok"] is False
    assert conflict_res["gate_reason"] == "remote_lease_conflict"
    assert any(ce.get("reason") == "remote_lease_conflict" for ce in conflict_res["claim_errors"])
    bob_cards_after, _ = epic_mod.load_cards(bob_ep)
    assert bob_cards_after["S1-01"].status == "todo"

    # Release Alice's lease so Bob can claim and complete S1-01 cleanly
    cns_remote_leases.release_remote_lease(
        alice_repo,
        "EPIC_001_MUA",
        "S1-01",
        holder="alice:manual-1",
        fencing_token=1,
    )

    # C. Bob dispatches S1-01 -> persists lease metadata in journal, completes, and releases remote lease
    ok_res = autopilot.dispatch_epic(
        bob_repo,
        epic_path=bob_repo / "specs" / "EPIC_001_MUA",
        card_id="S1-01",
        runner_name="custom-local",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('verified ok')"],
        cross_model_verifier=lambda _ctx: {"passed": True, "auditor_name": "ver-bob", "auditor_model_family": "google_gemini"},
    )
    assert ok_res["ok"] is True
    job_res = ok_res["dispatched"][0]
    assert job_res["phase"] == "DONE"
    assert job_res["fencing_token"] == 2
    assert str(job_res["lease_holder"]).startswith("bob:")
    j_doc = cns_autopilot_kernel.load_autopilot_journal(bob_repo)
    j_entry = j_doc["entries"][job_res["run_id"]]
    assert j_entry["lease_holder"] == job_res["lease_holder"]
    assert j_entry["fencing_token"] == 2
    assert j_entry["lease_ref"] == "refs/eos/leases/EPIC_001_MUA/S1-01"
    insp_done = cns_remote_leases.inspect_remote_lease(alice_repo, "EPIC_001_MUA", "S1-01")
    assert insp_done["status"] == "released"

    # D. open_guarded_autopilot_pr refuses stale/revoked fencing token before push/PR
    _git(bob_repo, "checkout", "-b", "eos/autopilot/S1-02")
    (bob_repo / "src" / "app2.py").write_text("pr candidate\n", encoding="utf-8")
    _git(bob_repo, "add", "src/app2.py")
    _git(bob_repo, "commit", "-m", "candidate S1-02 change")
    _git(bob_repo, "checkout", "main")
    s2_lease = cns_remote_leases.acquire_remote_lease(
        bob_repo,
        "EPIC_001_MUA",
        "S1-02",
        holder="bob:autopilot-worker-1",
    )
    cns_remote_leases.revoke_remote_lease(
        alice_repo,
        "EPIC_001_MUA",
        "S1-02",
        actor="alice",
        actor_kind="human",
        reason="Revoke zombie PR",
    )
    push_called = False

    def _forbid_push(*args, **kwargs):  # noqa: ANN002, ANN003
        nonlocal push_called
        push_called = True
        return {"ok": True}

    monkeypatch.setattr(autopilot.cns_remote_transport, "push_autopilot_branch", _forbid_push)
    bob_cards_now, _ = epic_mod.load_cards(bob_ep)
    with pytest.raises(cns_remote_leases.RemoteLeaseStateError):
        autopilot.open_guarded_autopilot_pr(
            bob_repo,
            card=bob_cards_now["S1-02"],
            epic_id="EPIC_001_MUA",
            owner_repo="org/repo",
            branch="eos/autopilot/S1-02",
            base_ref="main",
            verify_head_fresh=True,
            cross_model_verifier_pass=True,
            diff_stats={"files_changed": 1, "insertions": 1, "deletions": 0},
            auto_pr_enabled=True,
            master_policy={"push_policy": "pr_only", "autopilot_v2": {"enabled": True, "auto_pr_enabled": True}},
            repo_config={"autopilot_v2": {"enabled": True, "auto_pr_enabled": True}, "push_policy": "pr_only"},
            lease_holder="bob:autopilot-worker-1",
            fencing_token=s2_lease["fencing_token"],
        )
    assert push_called is False

    # E. Revoking fencing token mid-worker halts watchdog <= 5s, rewinds dirty worktree, resets card to todo!
    # Also ensure observer role (carol) never raises BoardPolicyError during wave boundary sync.
    slow_home = tmp_path / "slow_home"
    (slow_home / "autopilot_profiles").mkdir(parents=True, exist_ok=True)
    _write_0600_json(
        slow_home / "autopilot_profiles" / "runners.json",
        {
            "runners": {
                "slow-writer": {
                    "command": [
                        sys.executable,
                        "-c",
                        (
                            "import pathlib, time; "
                            "pathlib.Path('src/app2.py').write_text('zombie edit\\n'); "
                            "time.sleep(25)"
                        ),
                    ],
                    "prompt_mode": "stdin",
                    "timeout_seconds": 30.0,
                }
            }
        },
    )
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(slow_home))

    def _revoke_soon() -> None:
        # Wait until Bob's clone creates the active remote lease on bare remote, then Alice revokes it
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            cur = cns_remote_leases.inspect_remote_lease(alice_repo, "EPIC_001_MUA", "S1-02")
            if cur.get("active_and_unexpired"):
                cns_remote_leases.revoke_remote_lease(
                    alice_repo,
                    "EPIC_001_MUA",
                    "S1-02",
                    actor="alice",
                    actor_kind="human",
                    reason="Zombie abort test",
                )
                return
            time.sleep(0.1)

    rev_thread = threading.Thread(target=_revoke_soon, daemon=True)
    rev_thread.start()
    t_start = time.monotonic()
    revoked_res = autopilot.dispatch_epic(
        bob_repo,
        epic_path=bob_repo / "specs" / "EPIC_001_MUA",
        card_id="S1-02",
        runner_name="slow-writer",
        profile_name="engineer",
        timeout_seconds=25.0,
        grace_seconds=0.3,
        heartbeat_interval=0.2,
    )
    elapsed_s = time.monotonic() - t_start
    rev_thread.join(timeout=2.0)

    assert elapsed_s < 10.0
    assert revoked_res["ok"] is False
    w_res = revoked_res["dispatched"][0]
    assert w_res["phase"] == "REWOUND_TODO"
    assert w_res["reason"] == "remote_lease_lost"
    assert w_res["rewind"]["archived"] is True
    bob_cards_final, _ = epic_mod.load_cards(bob_ep)
    assert bob_cards_final["S1-02"].status == "todo"

    # Observer sync keeps pull_only=True cleanly without BoardPolicyError
    carol_repo = tmp_path / "carol_clone"
    subprocess.run(["git", "clone", str(bare), str(carol_repo)], check=True, capture_output=True)
    _git(carol_repo, "config", "user.name", "Carol Observer")
    _git(carol_repo, "config", "user.email", "carol@example.com")
    obs_sync = autopilot._sync_board_boundary(
        carol_repo,
        repo_config=cns_config.load_repo_config(repo_root=carol_repo),
        master_policy={},
        pull_only=False,
    )
    assert obs_sync is not None and obs_sync["pull_only"] is True
    assert obs_sync["ok"] is True


def test_remote_lease_offline_fail_closed_vs_warn_and_claim_rollback_compensation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_global_home(
        tmp_path,
        monkeypatch,
        runner_script="import pathlib; pathlib.Path('src/app.py').write_text('ok\\n')",
    )
    # 1. Offline remote with require_remote_lease=True -> fail closed
    mu_repo, mu_eps = _init_solo_or_multi_repo(
        tmp_path,
        "offline_req_repo",
        multi_user=True,
        leases_yaml="leases:\n  remote_enabled: true\n  require_remote_lease: true\n  remote: origin\n",
    )
    epic_mod.approve_card(epic_mod.load_epic(mu_eps["EPIC_001_TST"]), "S1-01")
    res_closed = autopilot.dispatch_epic(
        mu_repo,
        epic_path=mu_eps["EPIC_001_TST"],
        runner_name="custom-local",
        profile_name="engineer",
    )
    assert res_closed["ok"] is False
    assert res_closed["gate_reason"] == "deny_remote_lease_offline"

    # 2. Offline remote with remote_enabled=True, require_remote_lease=False -> warn & proceed local-only
    opt_repo, opt_eps = _init_solo_or_multi_repo(
        tmp_path,
        "offline_opt_repo",
        multi_user=False,
        leases_yaml="leases:\n  remote_enabled: true\n  require_remote_lease: false\n  remote: origin\n",
        epics_spec=(("EPIC_001_TST", (("S1-01", ["src/app.py"]), ("S1-02", ["src/app2.py"]))),),
    )
    with pytest.warns(UserWarning, match="proceeding local-only"):
        res_open = autopilot.dispatch_epic(
            opt_repo,
            epic_path=opt_eps["EPIC_001_TST"],
            card_id="S1-01",
            runner_name="custom-local",
            profile_name="engineer",
            strict_v2=True,
            verify_cmd=[sys.executable, "-c", "print('ok')"],
            cross_model_verifier=lambda _ctx: {"passed": True, "auditor_name": "ver-o", "auditor_model_family": "anthropic_claude"},
        )
    assert res_open["ok"] is True, json.dumps(
        {k: res_open.get(k) for k in ("ok", "gate_reason", "claim_errors", "dispatched")},
        default=str,
    )

    # 3. Compensation: if local claim_card raises after acquire_remote_lease, release_remote_lease is called
    bare = tmp_path / "comp_origin.git"
    subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
    _git(opt_repo, "remote", "add", "origin", str(bare))
    _git(opt_repo, "push", "-u", "origin", "main")

    def _fail_local_claim(*args, **kwargs):  # noqa: ANN002, ANN003
        raise RuntimeError("simulated local claim failure")

    monkeypatch.setattr(autopilot, "_claim_card_with_skipped_precedence", _fail_local_claim)
    res_comp = autopilot.dispatch_epic(
        opt_repo,
        epic_path=opt_eps["EPIC_001_TST"],
        card_id="S1-02",
        runner_name="custom-local",
        profile_name="engineer",
    )
    assert res_comp["ok"] is False
    assert res_comp["claim_errors"][0]["compensated"] is True
    insp_comp = cns_remote_leases.inspect_remote_lease(opt_repo, "EPIC_001_TST", "S1-02", remote_enabled=True)
    assert insp_comp["status"] == "released"


# ---------------------------------------------------------------------------
# 3. Option-1 Epic-Scoped Multi-Autopilot Concurrency & PID-Reuse & Decision Keying
# ---------------------------------------------------------------------------


def test_option1_epic_scoped_multi_autopilot_concurrency_slot_cap_and_pid_guard(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _setup_global_home(
        tmp_path,
        monkeypatch,
        runner_script=(
            "import pathlib, sys, time; "
            "prompt = sys.stdin.read(); "
            "time.sleep(0.05); "
            "[pathlib.Path(p).write_text('done\\n') for p in ('src/one_a.py', 'src/one_b.py', 'src/two_a.py', 'src/two_b.py') if p in prompt]"
        ),
    )
    repo, ep_dirs = _init_solo_or_multi_repo(
        tmp_path,
        "multi_ap_repo",
        multi_user=False,
        epics_spec=(
            ("EPIC_010_ONE", (("S1-01", ["src/one_a.py"]), ("S1-02", ["src/one_b.py"]))),
            ("EPIC_020_TWO", (("S1-01", ["src/two_a.py"]), ("S1-02", ["src/two_b.py"]))),
        ),
    )

    # A. Same-epic duplicate fails fast via flock; disjoint epics run in parallel!
    ok_lock, handle_a, lock_path_a = cns_autopilot_kernel.acquire_epic_autopilot_lock(
        repo, epic_id="EPIC_010_ONE"
    )
    assert ok_lock is True
    assert lock_path_a == repo / ".cns-local" / "locks" / "autopilot_EPIC_010_ONE.lock"
    _v_cmd = [sys.executable, "-c", "print('ok')"]
    _v_fn = lambda _ctx: {"passed": True, "auditor_name": "ver-m", "auditor_model_family": "anthropic_claude"}
    try:
        dup_res = autopilot.dispatch_epic(
            repo,
            epic_path=ep_dirs["EPIC_010_ONE"],
            runner_name="custom-local",
            profile_name="engineer",
        )
        assert dup_res["ok"] is False
        assert dup_res["gate_reason"] == "deny_autopilot_already_running"

        # Disjoint epic EPIC_020_TWO proceeds cleanly while EPIC_010_ONE lock is held!
        disjoint_res = autopilot.dispatch_epic(
            repo,
            epic_path=ep_dirs["EPIC_020_TWO"],
            card_id="S1-01",
            runner_name="custom-local",
            profile_name="engineer",
            strict_v2=True,
            verify_cmd=_v_cmd,
            cross_model_verifier=_v_fn,
        )
        assert disjoint_res["ok"] is True

        # --allow-shared-epic permits concurrent same-epic dispatch when opted in
        shared_res = autopilot.dispatch_epic(
            repo,
            epic_path=ep_dirs["EPIC_010_ONE"],
            card_id="S1-01",
            runner_name="custom-local",
            profile_name="engineer",
            allow_shared_epic=True,
            strict_v2=True,
            verify_cmd=_v_cmd,
            cross_model_verifier=_v_fn,
        )
        assert shared_res["ok"] is True
        assert shared_res["allow_shared_epic"] is True
    finally:
        cns_autopilot_kernel.release_epic_autopilot_lock(handle_a)

    # Unscoped repo lock path uses autopilot_repo.lock
    ok_repo, handle_repo, lock_path_repo = cns_autopilot_kernel.acquire_epic_autopilot_lock(repo, epic_id=None)
    assert ok_repo is True
    assert lock_path_repo == repo / ".cns-local" / "locks" / "autopilot_repo.lock"
    try:
        unscoped_dup = autopilot.dispatch_epic(repo, runner_name="custom-local", profile_name="engineer")
        assert unscoped_dup["ok"] is False
        assert unscoped_dup["gate_reason"] == "deny_autopilot_already_running"
    finally:
        cns_autopilot_kernel.release_epic_autopilot_lock(handle_repo)

    # B. Atomic worker slot reservation prevents TOCTOU over-subscription across concurrent threads
    cands = [
        {"card_uid": f"EPIC_010_ONE/S1-{i:02d}", "epic_id": "EPIC_010_ONE", "card_id": f"S1-{i:02d}", "runner": "mock"}
        for i in range(10, 16)
    ]

    def _race_reserve(idx: int) -> dict:
        return cns_autopilot_kernel.reserve_dispatch_slots(
            repo,
            candidates=[cands[idx]],
            cap_usd=100.0,
            base_spent_usd=0.0,
            reservation_usd=0.5,
            max_active_workers=2,
        )

    # First reconcile existing reservations cleanly so count starts at 0
    cur_res = cns_autopilot_kernel.load_budget_reservations(repo)
    for rid, ritem in cur_res["reservations"].items():
        if ritem.get("status") == "active":
            cns_autopilot_kernel.reconcile_budget_reservation(repo, rid, record_usage=False)

    with ThreadPoolExecutor(max_workers=6) as pool:
        race_results = list(pool.map(_race_reserve, range(len(cands))))
    allowed_races = [r for r in race_results if r["allowed"]]
    denied_races = [r for r in race_results if not r["allowed"]]
    assert len(allowed_races) == 2
    assert all(r["reason"] == "concurrency_cap" for r in denied_races)

    # Verify owner_pid_started_at is recorded and protects live process while catching PID reuse
    real_started = cns_autopilot_kernel.get_process_started_at(os.getpid())
    if real_started is not None:
        # Live PID with matching start time stays active
        res_summary = cns_autopilot_kernel.get_budget_reservation_summary(repo)
        assert res_summary["active_reservations"] == 2

        # Simulate PID reuse: live PID (os.getpid()) but mismatched owner_pid_started_at -> pruned!
        res_path = cns_autopilot_kernel.budget_reservations_path(repo)
        raw_res_doc = json.loads(res_path.read_text(encoding="utf-8"))
        for ritem in raw_res_doc["reservations"].values():
            if ritem.get("status") == "active":
                ritem["owner_pid_started_at"] = "stale-pid-reuse-1999"
        _write_0600_json(res_path, raw_res_doc)
        pruned_res = cns_autopilot_kernel.load_budget_reservations(repo)
        assert all(v["status"] != "active" for v in pruned_res["reservations"].values())

        # Same PID-reuse guard in autopilot_journal.json
        j_live = cns_autopilot_kernel.create_journal_entry(
            repo,
            run_token="tok-live",
            card_uid="EPIC_010_ONE/S1-02",
            epic_id="EPIC_010_ONE",
            card_id="S1-02",
            claim_epoch=1,
            agent="w-1",
            session_id="s-1",
            owner_pid=os.getpid(),
            owner_pid_started_at=real_started,
        )
        j_reused = cns_autopilot_kernel.create_journal_entry(
            repo,
            run_token="tok-reused",
            card_uid="EPIC_020_TWO/S1-02",
            epic_id="EPIC_020_TWO",
            card_id="S1-02",
            claim_epoch=1,
            agent="w-2",
            session_id="s-2",
            owner_pid=os.getpid(),
            owner_pid_started_at="stale-pid-reuse-1999",
        )
        rec_out = cns_autopilot_kernel.reconcile_autopilot_crash_journal(repo)
        rec_ids = {r["run_id"] for r in rec_out["recovered"]}
        assert j_reused["run_id"] in rec_ids
        assert j_live["run_id"] not in rec_ids


def test_decision_ledger_epic_dec_id_keying_and_legacy_compatibility(tmp_path: Path) -> None:
    repo, ep_dirs = _init_solo_or_multi_repo(
        tmp_path,
        "dec_keying_repo",
        epics_spec=(
            ("EPIC_001_AAA", (("S1-01", ["src/a1.py"]),)),
            ("EPIC_002_BBB", (("S1-01", ["src/b1.py"]),)),
        ),
    )

    # Seed a legacy bare-key decision directly on disk
    ledger_path = repo / ".cns-local" / "decision_ledger.json"
    _write_0600_json(
        ledger_path,
        {
            "schema_version": 1,
            "decisions": {
                "DEC-LEGACY": {
                    "id": "DEC-LEGACY",
                    "title": "Legacy bare decision",
                    "epic": "",
                    "status": "pending",
                    "blocked_cards": [],
                    "target_paths": [],
                    "depends_on_decision": [],
                    "dispute_stage": 4,
                }
            },
        },
    )
    assert cns_mandates.get_decision(repo, "DEC-LEGACY") is not None

    # Register DEC-001 in both EPIC_001_AAA and EPIC_002_BBB — neither overwrites the other!
    reg_a = cns_mandates.register_decision(
        repo,
        "DEC-001",
        title="Alpha decision",
        epic="EPIC_001_AAA",
        blocked_cards=["S1-01"],
        actor_type="human",
    )
    reg_b = cns_mandates.register_decision(
        repo,
        "DEC-001",
        title="Beta decision",
        epic="EPIC_002_BBB",
        blocked_cards=["S1-01"],
        actor_type="human",
    )
    assert reg_a["deduplicated"] is False
    assert reg_b["deduplicated"] is False

    raw_ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert "EPIC_001_AAA/DEC-001" in raw_ledger["decisions"]
    assert "EPIC_002_BBB/DEC-001" in raw_ledger["decisions"]
    assert "DEC-LEGACY" in raw_ledger["decisions"]

    # Resolve EPIC_001_AAA/DEC-001 -> EPIC_002_BBB/DEC-001 stays pending and continues blocking EPIC_002_BBB/S1-01
    cns_mandates.resolve_decision(
        repo,
        "DEC-001",
        epic="EPIC_001_AAA",
        resolution="Approved alpha",
        actor="owner",
        actor_type="human",
    )
    ep_a = epic_mod.load_epic(ep_dirs["EPIC_001_AAA"])
    ep_b = epic_mod.load_epic(ep_dirs["EPIC_002_BBB"])
    cards_a, _ = epic_mod.load_cards(ep_a)
    cards_b, _ = epic_mod.load_cards(ep_b)
    assert cns_mandates.resolve_blocking_decisions(repo, ep_a.root, cards_a["S1-01"], all_cards=cards_a) == []
    blockers_b = cns_mandates.resolve_blocking_decisions(repo, ep_b.root, cards_b["S1-01"], all_cards=cards_b)
    assert len(blockers_b) == 1
    assert blockers_b[0]["decision_id"] == "DEC-001"


# ---------------------------------------------------------------------------
# 4. LoopbackLlmProxy Token Isolation, Budget/Token Ceilings & Runner Specs
# ---------------------------------------------------------------------------


def test_loopback_llm_proxy_token_isolation_budget_cap_and_runner_specs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_requests: list[dict] = []

    class _MockUpstreamHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002, ANN002
            return

        def do_POST(self) -> None:  # noqa: N802
            cl = int(self.headers.get("Content-Length") or "0")
            raw_body = self.rfile.read(cl) if cl > 0 else b"{}"
            parsed_body = json.loads(raw_body.decode("utf-8"))
            captured_requests.append(
                {
                    "path": self.path,
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": parsed_body,
                }
            )
            resp = json.dumps(
                {
                    "id": "chatcmpl-mock",
                    "choices": [{"message": {"role": "assistant", "content": "ok"}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15, "cost_usd": 0.03},
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    upstream = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockUpstreamHandler)
    up_port = upstream.server_address[1]
    up_thread = threading.Thread(target=upstream.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    up_thread.start()

    try:
        # Real vendor keys present in parent environment MUST never leak into child env!
        monkeypatch.setenv("OPENAI_API_KEY", "sk-parent-real-openai-secret")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-parent-real-secret")
        loopback_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        # Unit test LoopbackLlmProxy directly
        with cns_llm_router.LoopbackLlmProxy(
            run_token="ephem-tok-123",
            upstream_base_url=f"http://127.0.0.1:{up_port}/v1",
            upstream_api_key_env="OPENAI_API_KEY",
            provider="openai",
            budget_cap_usd=0.05,
            max_tokens=256,
            allow_loopback_upstream=True,
            resolve_dns=False,
        ) as proxy:
            proxy_url = f"{proxy.base_url}/chat/completions"

            # 1. Missing/invalid token -> 401
            bad_req = urllib.request.Request(
                proxy_url,
                data=json.dumps({"model": "gpt-4.1-mini", "messages": [{"role": "user", "content": "hi"}]}).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": "Bearer wrong-token"},
                method="POST",
            )
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                loopback_opener.open(bad_req, timeout=5)
            assert exc_info.value.code == 401
            assert len(captured_requests) == 0

            # 2. Valid CNS_RUN_TOKEN -> forwards with real key injected in parent & max_tokens clamped to 256
            good_req = urllib.request.Request(
                proxy_url,
                data=json.dumps(
                    {
                        "model": "gpt-4.1-mini",
                        "max_tokens": 4096,
                        "messages": [{"role": "user", "content": "hi"}],
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": "Bearer ephem-tok-123"},
                method="POST",
            )
            with loopback_opener.open(good_req, timeout=5) as resp:
                assert resp.status == 200
            assert len(captured_requests) == 1
            assert captured_requests[0]["headers"]["authorization"] == "Bearer sk-parent-real-openai-secret"
            assert "x-cns-run-token" not in captured_requests[0]["headers"]
            assert captured_requests[0]["body"]["max_tokens"] == 256
            assert proxy.spent_usd == pytest.approx(0.03)

            # Second valid call pushes spent_usd to 0.06 >= budget_cap_usd (0.05), third call rejected (429)
            with loopback_opener.open(
                urllib.request.Request(
                    proxy_url,
                    data=json.dumps({"model": "gpt-4.1-mini", "messages": [{"role": "user", "content": "hi2"}]}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer ephem-tok-123"},
                    method="POST",
                ),
                timeout=5,
            ) as resp2:
                assert resp2.status == 200
            with pytest.raises(urllib.error.HTTPError) as cap_exc:
                loopback_opener.open(
                    urllib.request.Request(
                        proxy_url,
                        data=json.dumps({"model": "gpt-4.1-mini", "messages": [{"role": "user", "content": "hi3"}]}).encode("utf-8"),
                        headers={"Content-Type": "application/json", "Authorization": "Bearer ephem-tok-123"},
                        method="POST",
                    ),
                    timeout=5,
                )
            assert cap_exc.value.code == 429

        # Context exit cleanly shuts down loopback listener
        with pytest.raises(urllib.error.URLError):
            loopback_opener.open(proxy_url, timeout=1)

        # End-to-end dispatch_epic with llm_proxy_enabled=True: child sees proxy URL & CNS_RUN_TOKEN, ZERO vendor keys!
        child_script = (
            "import json, os, pathlib, urllib.request; "
            "assert 'OPENAI_API_KEY' not in os.environ; "
            "assert 'ANTHROPIC_API_KEY' not in os.environ; "
            "tok = os.environ['CNS_RUN_TOKEN']; "
            "base = os.environ['OPENAI_BASE_URL']; "
            "opener = urllib.request.build_opener(urllib.request.ProxyHandler({})); "
            "req = urllib.request.Request(base + '/chat/completions', "
            "data=json.dumps({'model': 'gpt-4.1-mini', 'messages': [{'role': 'user', 'content': 'ping'}]}).encode('utf-8'), "
            "headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok}, method='POST'); "
            "resp = json.loads(opener.open(req, timeout=5).read().decode('utf-8')); "
            "pathlib.Path('src/app.py').write_text(resp['choices'][0]['message']['content'] + '\\n')"
        )
        _setup_global_home(tmp_path, monkeypatch, runner_script=child_script)
        proxy_repo, proxy_eps = _init_solo_or_multi_repo(tmp_path, "proxy_dispatch_repo", multi_user=False)
        captured_requests.clear()

        d_res = autopilot.dispatch_epic(
            proxy_repo,
            epic_path=proxy_eps["EPIC_001_TST"],
            runner_name="custom-local",
            profile_name="engineer",
            strict_v2=True,
            verify_cmd=[sys.executable, "-c", "print('ok')"],
            cross_model_verifier=lambda _ctx: {"passed": True, "auditor_name": "ver-p", "auditor_model_family": "anthropic_claude"},
            llm_proxy_enabled=True,
            llm_proxy_config={
                "provider": "openai",
                "upstream_base_url": f"http://127.0.0.1:{up_port}/v1",
                "upstream_api_key_env": "OPENAI_API_KEY",
                "budget_cap_usd": 1.0,
                "max_tokens": 512,
                "allow_loopback_upstream": True,
                "resolve_dns": False,
            },
        )
        assert d_res["ok"] is True
        assert d_res["dispatched"][0]["llm_proxy"]["request_count"] == 1
        assert len(captured_requests) == 1
        assert captured_requests[0]["headers"]["authorization"] == "Bearer sk-parent-real-openai-secret"

        # Verify strictness of FORBIDDEN_CREDENTIAL_ENVS in build_runner_env even when allow_env asks for them
        with pytest.warns(UserWarning):
            scrubbed_env = runners.build_runner_env(
                allow_env=["OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GH_TOKEN"],
                base_env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "OPENAI_API_KEY": "sk-bad", "ANTHROPIC_API_KEY": "sk-bad2"},
                llm_proxy_env={"OPENAI_BASE_URL": "http://127.0.0.1:12345/v1", "OPENAI_API_KEY": "sk-sneaky"},
            )
        assert "OPENAI_API_KEY" not in scrubbed_env
        assert "ANTHROPIC_API_KEY" not in scrubbed_env
        assert scrubbed_env["OPENAI_BASE_URL"] == "http://127.0.0.1:12345/v1"
        assert scrubbed_env["CNS_RUN_TOKEN"]
    finally:
        upstream.shutdown()
        upstream.server_close()
        up_thread.join(timeout=3.0)

    # Cross-IDE runner specs (cursor-agent headless, opencode, ollama)
    ca_spec = runners.resolve_runner("cursor-agent")
    assert ca_spec.command[0] == "cursor-agent"
    assert "cursor" != ca_spec.command[0]
    assert runners.validate_runner_argv(ca_spec.command) == ca_spec.command

    oc_spec = runners.resolve_runner("opencode")
    assert oc_spec.command == ("opencode", "run")
    assert runners.validate_runner_argv(oc_spec.command) == oc_spec.command

    ol_spec = runners.resolve_runner("ollama")
    assert ol_spec.command == ("codex", "exec", "--oss", "--local-provider", "ollama", "-s", "workspace-write")
    assert runners.validate_runner_argv(ol_spec.command) == ol_spec.command


def test_multi_user_fail_open_when_offline_honored_and_monotonically_clamped(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """P2-2 regression: multi_user + fail_open_when_offline=true proceeds locally unless master_policy clamps it."""
    _setup_global_home(
        tmp_path,
        monkeypatch,
        runner_script="import pathlib; pathlib.Path('src/app.py').write_text('offline ok\\n')",
    )
    repo, eps = _init_solo_or_multi_repo(
        tmp_path,
        "offline_failopen_mu",
        multi_user=True,
        leases_yaml=(
            "leases:\n"
            "  remote_enabled: true\n"
            "  require_remote_lease: true\n"
            "  fail_open_when_offline: true\n"
            "  remote: origin\n"
        ),
        epics_spec=(("EPIC_001_TST", (("S1-01", ["src/app.py"]), ("S1-02", ["src/app2.py"]))),),
    )
    epic_mod.approve_card(epic_mod.load_epic(eps["EPIC_001_TST"]), "S1-01")
    epic_mod.approve_card(epic_mod.load_epic(eps["EPIC_001_TST"]), "S1-02")

    # 1. With no master_policy clamp, fail_open_when_offline=true warns and proceeds locally
    with pytest.warns(UserWarning, match="proceeding local-only"):
        res_open = autopilot.dispatch_epic(
            repo,
            epic_path=eps["EPIC_001_TST"],
            card_id="S1-01",
            runner_name="custom-local",
            profile_name="engineer",
            strict_v2=True,
            verify_cmd=[sys.executable, "-c", "print('ok')"],
            cross_model_verifier=lambda _ctx: {"passed": True, "auditor_name": "ver-fo", "auditor_model_family": "anthropic_claude"},
        )
    assert res_open["ok"] is True, json.dumps(
        {k: res_open.get(k) for k in ("ok", "gate_reason", "claim_errors", "dispatched")},
        default=str,
    )

    # 2. When master_policy clamps fail_open_when_offline: false, dispatch fails closed
    res_clamped = autopilot.dispatch_epic(
        repo,
        epic_path=eps["EPIC_001_TST"],
        card_id="S1-02",
        runner_name="custom-local",
        profile_name="engineer",
        master_policy={"leases": {"fail_open_when_offline": False}},
    )
    assert res_clamped["ok"] is False
    assert res_clamped["gate_reason"] == "deny_remote_lease_offline"
