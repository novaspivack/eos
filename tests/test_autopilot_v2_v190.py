"""Tests for EOS v1.9.0 Hardened Autopilot v2 (card S2-03)."""

from __future__ import annotations

import ast
import concurrent.futures
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import epic as epic_mod  # noqa: E402
import cns_autopilot_kernel  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_mandates  # noqa: E402
import cns_remote_transport  # noqa: E402
from modules.autopilot import autopilot, hooks, runners, watchdog  # noqa: E402
from modules.github_bridge import bridge as github_bridge  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git_repo(
    tmp_path: Path,
    *,
    autopilot_v2_cfg: dict[str, Any] | None = None,
    extra_cards: int = 1,
    owns_paths: list[str] | None = None,
    use_src_subdir_owns: bool = False,
    push_policy: str = "no_push",
) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")

    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "alpha.py").write_text("def alpha() -> int:\n    return 1\n", encoding="utf-8")
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "tests" / "test_alpha.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")

    cns_dir = repo / "eos"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")
    ap_v2 = {
        "enabled": True,
        "max_workers": 2,
        "max_waves": 3,
        "self_heal_enabled": False,
        "auto_pr_enabled": False,
        "default_run_reservation_usd": 0.50,
        "max_runner_invocations_per_hour": 12,
        "max_runner_wall_minutes_per_hour": 90,
        "max_card_files": 25,
        "max_card_loc": 1500,
        "max_verifier_rounds": 2,
        "max_self_heal_retries": 2,
        "max_total_self_heal_retries_per_epic_24h": 10,
        **(autopilot_v2_cfg or {}),
    }
    import yaml

    rc_data: dict[str, Any] = {
        "repo_id": "test-autopilot-v2-repo",
        "brief": {"footer_template": "portable"},
        "modules": ["autopilot", "github_bridge"],
        "autopilot": {"enabled": True, "max_workers": 2},
        "autopilot_v2": ap_v2,
        "worktree": {"enabled": True, "isolation_mode": "sibling"},
    }
    if push_policy != "no_push":
        rc_data["push_policy"] = push_policy
    (cns_dir / "cns_repo_config.yaml").write_text(yaml.safe_dump(rc_data, sort_keys=False), encoding="utf-8")

    epic_dir = repo / "specs" / "EPIC_001_V2T"
    epic_mod.init_epic(epic_dir, "EPIC_001_V2T", "Hardened Autopilot V2 Test Epic", light=False, scope="Test scope.")
    epic = epic_mod.load_epic(epic_dir)
    for i in range(1, extra_cards + 1):
        cid = f"S1-0{i}"
        paths = [f"src/card_{i}.py"] if use_src_subdir_owns else (owns_paths if owns_paths is not None else ["src/"])
        (repo / "src" / f"card_{i}.py").write_text(f"# card {i}\n", encoding="utf-8")
        epic_mod.new_card(
            epic,
            cid,
            f"Card {i}",
            "S1",
            lane="core",
            owns_paths=paths,
            scope=f"Implement card {i}.",
            acceptance=f"Card {i} passes verification.",
        )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init repo")
    (repo / "src" / "alpha.py").write_text("def alpha() -> int:\n    return 1\n# v2\n", encoding="utf-8")
    _git(repo, "add", "src/alpha.py")
    _git(repo, "commit", "-m", "second baseline commit")
    return repo, epic_dir


def _write_local_runner(
    repo: Path,
    name: str,
    script_code: str,
    *,
    prompt_mode: str = "stdin",
    timeout_seconds: float = 15.0,
) -> Path:
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = local_dir / "autopilot_runners.json"
    existing: dict[str, Any] = {}
    if cfg_path.is_file():
        existing = json.loads(cfg_path.read_text(encoding="utf-8"))
    runners_map = dict(existing.get("runners") or {})
    runners_map[name] = {
        "command": [sys.executable, "-c", script_code],
        "prompt_mode": prompt_mode,
        "timeout_seconds": timeout_seconds,
        "description": f"Test runner {name}",
    }
    cfg_path.write_text(json.dumps({"runners": runners_map}, indent=2), encoding="utf-8")
    os.chmod(cfg_path, 0o600)
    return cfg_path


# ---------------------------------------------------------------------------
# 1. Landmine #1: Budget Reservation, Stampede & Non-USD Rate Caps
# ---------------------------------------------------------------------------


def test_budget_reservation_kills_zero_dollar_illusion_and_reconciles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path)

    # Even if runner reports $0.00 / missing telemetry, $0.50 floor is reserved before spawn
    # and reconciled into cns_device on exit!
    _write_local_runner(repo, "custom-local", "raise SystemExit(0)")

    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        budget_cap_usd=0.60,
        grace_seconds=0.25,
    )
    assert res["gate_allowed"] is True
    assert len(res["dispatched"]) == 1

    res_file = repo / ".eos-local" / "budget_reservations.json"
    assert res_file.is_file()
    assert (res_file.stat().st_mode & 0o777) == 0o600
    doc = json.loads(res_file.read_text(encoding="utf-8"))
    assert len(doc["reservations"]) == 1
    rec = next(iter(doc["reservations"].values()))
    assert rec["status"] == "reconciled"
    assert rec["reserved_usd"] == pytest.approx(0.50)
    assert rec["actual_usd"] == pytest.approx(0.50)

    # Next dispatch with cap=0.60 fails closed because $0.50 floor was reconciled into cns_device!
    summary_24h = cns_device.summarize_rolling_24h_usage(repo)
    assert summary_24h["cost_usd_24h"] >= 0.50

    res2 = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        budget_cap_usd=0.60,
        grace_seconds=0.25,
    )
    assert res2["gate_allowed"] is False
    assert "cap" in res2["gate_reason"] or "budget" in res2["gate_reason"]


def test_budget_reservation_blocks_concurrent_stampede(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, _epic_dir = _init_git_repo(tmp_path, extra_cards=4, use_src_subdir_owns=True)

    cands = [
        {"card_uid": f"EPIC_001_V2T/S1-0{i}", "epic_id": "EPIC_001_V2T", "card_id": f"S1-0{i}", "runner": "mock"}
        for i in range(1, 5)
    ]

    def _call(idx: int) -> dict[str, Any]:
        return cns_autopilot_kernel.reserve_dispatch_slots(
            repo,
            candidates=[cands[idx % len(cands)]],
            cap_usd=1.00,
            base_spent_usd=0.0,
            reservation_usd=0.50,
            max_invocations_per_hour=12,
            max_wall_minutes_per_hour=90,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_call, range(6)))

    allowed = [r for r in results if r["allowed"]]
    denied = [r for r in results if not r["allowed"]]
    assert len(allowed) == 2
    assert len(denied) == 4


def test_hourly_invocation_and_wall_minute_caps_with_monotonic_master_policy_clamp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    repo, _epic_dir = _init_git_repo(
        tmp_path,
        autopilot_v2_cfg={
            "max_runner_invocations_per_hour": 999,
            "max_runner_wall_minutes_per_hour": 999,
            "default_run_reservation_usd": 0.05,
        },
    )
    mp = {
        "autopilot_v2": {
            "max_runner_invocations_per_hour": 2,
            "max_runner_wall_minutes_per_hour": 3,
            "default_run_reservation_usd": 0.75,
        }
    }
    limits = cns_autopilot_kernel.resolve_effective_autopilot_limits(repo, master_policy=mp)
    assert limits["max_runner_invocations_per_hour"] == 2
    assert limits["max_runner_wall_minutes_per_hour"] == 3
    assert limits["default_run_reservation_usd"] == pytest.approx(0.75)

    r1 = cns_autopilot_kernel.reserve_dispatch_slots(
        repo,
        candidates=[{"card_uid": "E/S1-01", "epic_id": "E", "card_id": "S1-01", "runner": "mock"}],
        cap_usd=100.0,
        base_spent_usd=0.0,
        max_invocations_per_hour=limits["max_runner_invocations_per_hour"],
        max_wall_minutes_per_hour=limits["max_runner_wall_minutes_per_hour"],
    )
    assert r1["allowed"] is True
    cns_autopilot_kernel.reconcile_budget_reservation(
        repo,
        r1["reserved"][0]["reservation_id"],
        actual_cost_usd=0.75,
        wall_seconds=190.0,  # > 3 wall minutes!
        record_usage=False,
    )
    r2 = cns_autopilot_kernel.reserve_dispatch_slots(
        repo,
        candidates=[{"card_uid": "E/S1-02", "epic_id": "E", "card_id": "S1-02", "runner": "mock"}],
        cap_usd=100.0,
        base_spent_usd=0.0,
        max_invocations_per_hour=limits["max_runner_invocations_per_hour"],
        max_wall_minutes_per_hour=limits["max_runner_wall_minutes_per_hour"],
    )
    assert r2["allowed"] is False
    assert r2["reason"] == "max_runner_wall_minutes_per_hour_exceeded"


# ---------------------------------------------------------------------------
# 2. Landmine #2: 4-Phase Journal (No Exit-0 Phantom Wins) + Diff-Size Breaker
# ---------------------------------------------------------------------------


def test_exit_0_empty_diff_and_missing_receipt_refused_in_strict_v2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path)

    # 1. Exit 0 with zero diff must be refused & rewound!
    _write_local_runner(repo, "custom-local", "raise SystemExit(0)")
    res_empty = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        grace_seconds=0.25,
    )
    assert res_empty["ok"] is False
    assert res_empty["dispatched"][0]["phase"] == "REWOUND_TODO"
    assert res_empty["dispatched"][0]["reason"] == "empty_diff"

    # 2. Exit 0 with diff but NO verify_cmd / verify receipt must be refused!
    _write_local_runner(
        repo,
        "custom-local",
        "from pathlib import Path; Path('src/alpha.py').write_text('def alpha(): return 2\\n', encoding='utf-8')",
    )
    res_no_verify = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=None,
        grace_seconds=0.25,
    )
    assert res_no_verify["ok"] is False
    assert res_no_verify["dispatched"][0]["phase"] == "REWOUND_TODO"
    assert res_no_verify["dispatched"][0]["reason"] == "missing_or_stale_verify_receipt"

    # Kernel enforces transition invariant directly too:
    j_direct = cns_autopilot_kernel.create_journal_entry(
        repo,
        run_token="direct-tok",
        card_uid="EPIC_001_V2T/S1-01",
        epic_id="EPIC_001_V2T",
        card_id="S1-01",
        claim_epoch=1,
        agent="worker",
        session_id="direct-sess",
    )
    with pytest.raises(cns_autopilot_kernel.AutopilotPolicyError):
        cns_autopilot_kernel.transition_journal_phase(
            repo,
            j_direct["run_id"],
            "DONE",
            has_non_empty_diff=True,
            diff_within_cap=True,
            verify_receipt_fresh=False,
            cross_model_status="pass",
        )


def test_diff_size_breaker_holds_oversized_patch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path)

    oversized_script = (
        "from pathlib import Path; "
        "[Path(f'src/extra_{i}.py').write_text(f'x = {i}\\n', encoding='utf-8') for i in range(26)]"
    )
    _write_local_runner(repo, "custom-local", oversized_script)
    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        grace_seconds=0.25,
    )
    assert res["ok"] is False
    item = res["dispatched"][0]
    assert item["phase"] == "HELD"
    assert "diff_size_exceeded" in item["reason"]
    ep = epic_mod.load_epic(epic_dir)
    cards, _ = epic_mod.load_cards(ep)
    assert cards["S1-01"].status == "blocked"


def test_full_4_phase_verified_and_cross_model_audited_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path)

    _write_local_runner(
        repo,
        "custom-local",
        "from pathlib import Path; Path('src/new_impl.py').write_text('VALUE = 42\\n', encoding='utf-8')",
    )

    cm_calls: list[dict[str, Any]] = []

    def _verifier(ctx: dict[str, Any]) -> dict[str, Any]:
        cm_calls.append(ctx)
        return {
            "passed": True,
            "reason": "cross_model_pass",
            "auditor_name": "gemini-verifier",
            "auditor_model_family": "gemini",
        }

    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('2 passed')"],
        cross_model_verifier=_verifier,
        grace_seconds=0.25,
    )
    assert res["ok"] is True
    assert len(cm_calls) == 1
    item = res["dispatched"][0]
    assert item["phase"] == "DONE"
    assert item["outcome"] == "win"
    assert item["verify_receipt"]["status"] == "PASS"

    ep = epic_mod.load_epic(epic_dir)
    cards, _ = epic_mod.load_cards(ep)
    assert cards["S1-01"].status == "done"

    j_path = repo / ".eos-local" / "autopilot_journal.json"
    assert (j_path.stat().st_mode & 0o777) == 0o600
    j_doc = json.loads(j_path.read_text(encoding="utf-8"))
    j_rec = j_doc["entries"][item["run_id"]]
    assert j_rec["phase"] == "DONE"
    assert j_rec["verify_receipt_fresh"] is True
    assert j_rec["cross_model_status"] == "pass"


def test_results_ledger_tombstones_on_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    repo, _epic_dir = _init_git_repo(tmp_path)
    ledger = cns_autopilot_kernel.ResultsLedger(repo)
    ledger.record_outcome("win", card_uid="EPIC_001_V2T/S1-01", card_id="S1-01", epic_id="EPIC_001_V2T", summary="win 1")
    ledger.record_outcome("win", card_uid="EPIC_001_V2T/S1-02", card_id="S1-02", epic_id="EPIC_001_V2T", summary="win 2")

    tomb = autopilot.tombstone_results_ledger(repo, ["S1-01"], decision_id="DEC-ROLLBACK-001", reason="regression")
    assert tomb["tombstoned_count"] == 1
    entries = ledger.list_entries()
    s1 = next(e for e in entries if e["card_id"] == "S1-01")
    s2 = next(e for e in entries if e["card_id"] == "S1-02")
    assert s1["status"] == "tombstoned_by_rollback"
    assert "tombstoned_by_rollback" in s1["tags"]
    assert s1["tombstoned_by_decision"] == "DEC-ROLLBACK-001"
    assert s2.get("status") != "tombstoned_by_rollback"

    mw = cns_autopilot_kernel.StartupContextMiddleware(repo)
    ctx = mw.build_context(
        active_card={"id": "S1-03", "uid": "EPIC_001_V2T/S1-03", "epic_id": "EPIC_001_V2T", "title": "Next", "status": "todo"},
        active_epic={"id": "EPIC_001_V2T", "title": "V2"},
        ledger=ledger,
    )
    assert "[TOMBSTONED_BY_ROLLBACK]" in ctx["rendered_prompt"]


# ---------------------------------------------------------------------------
# 3. Landmine #3: Crash Reconciler, clear_worktree=True, 0o600 & Symlinks
# ---------------------------------------------------------------------------


def test_crash_journal_reconciler_recovers_orphaned_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path)

    ep = epic_mod.load_epic(epic_dir)
    epic_mod.claim_card(ep, "S1-01", agent="dead-worker", session_id="dead-sess", worktree="auto", owner_pid=99999999)
    cards, _ = epic_mod.load_cards(ep)
    c = cards["S1-01"]
    wt_path = epic_mod.card_worktree_path(ep, c.opt("worktree"))

    res_pack = cns_autopilot_kernel.reserve_dispatch_slots(
        repo,
        candidates=[{"card_uid": "EPIC_001_V2T/S1-01", "epic_id": "EPIC_001_V2T", "card_id": "S1-01", "runner": "mock"}],
        cap_usd=25.0,
        base_spent_usd=0.0,
    )
    rid = res_pack["reserved"][0]["reservation_id"]
    j_entry = cns_autopilot_kernel.create_journal_entry(
        repo,
        run_token="orphan-tok",
        card_uid="EPIC_001_V2T/S1-01",
        epic_id="EPIC_001_V2T",
        epic_root=str(epic_dir),
        card_id="S1-01",
        claim_epoch=epic_mod.card_claim_epoch(c),
        agent="dead-worker",
        session_id="dead-sess",
        worktree=str(wt_path),
        branch=c.opt("branch"),
        reservation_id=rid,
        owner_pid=99999999,
    )
    cns_autopilot_kernel.transition_journal_phase(repo, j_entry["run_id"], "RUNNING")

    rec = autopilot.reconcile_autopilot_crash_journal(repo)
    assert any(a["run_id"] == j_entry["run_id"] for a in rec["actions"])

    j_doc = cns_autopilot_kernel.load_autopilot_journal(repo)
    assert j_doc["entries"][j_entry["run_id"]]["phase"] == "REWOUND_TODO"

    cards_after, _ = epic_mod.load_cards(ep)
    assert cards_after["S1-01"].status == "todo"
    assert not cards_after["S1-01"].opt("worktree")

    b_doc = cns_autopilot_kernel.get_budget_reservation_summary(repo)
    assert b_doc["active_reserved_usd"] == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 4. Landmine #4: Fail-Closed _on_spawn, CNS_RUN_TOKEN, Live Freeze/Epoch Halt
# ---------------------------------------------------------------------------


def test_watchdog_fail_closed_on_spawn_sigkills_child_and_heartbeat_runs(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    child_script = "import time; time.sleep(30)"

    def _boom_on_spawn(_pid: int, _pgid: int) -> None:
        raise RuntimeError("journal_write_failed")

    res = watchdog.run_with_watchdog(
        [sys.executable, "-c", child_script],
        cwd=repo,
        timeout_seconds=10.0,
        grace_seconds=0.5,
        run_token="tok-failclosed-1",
        on_spawn=_boom_on_spawn,
    )
    assert res["halted"] is True
    assert str(res["halt_reason"]).startswith("on_spawn_failed:")
    assert res["quiet_check_ok"] is True


def test_runners_preserve_eos_run_token_while_scrubbing_secrets() -> None:
    env = runners.build_runner_env(
        base_env={
            "PATH": "/usr/bin:/bin",
            "GH_TOKEN": "ghp_super_secret",
            "OPENAI_API_KEY": "sk-secret",
            "MY_CUSTOM_TOKEN": "bad-token",
        },
        run_token="uuid-run-token-xyz",
    )
    assert env["CNS_RUN_TOKEN"] == "uuid-run-token-xyz"
    assert "GH_TOKEN" not in env
    assert "OPENAI_API_KEY" not in env
    assert "MY_CUSTOM_TOKEN" not in env


def test_watchdog_heartbeat_and_live_mandate_epoch_bump_halts_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path)

    _write_local_runner(repo, "custom-local", "import time; time.sleep(5)")

    def _bumper() -> None:
        time.sleep(0.8)
        cns_mandates.bump_mandate_epoch(repo, reason="test_live_bump", actor="test")

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        fut = pool.submit(_bumper)
        res = autopilot.dispatch_epic(
            repo,
            epic_path=epic_dir,
            profile_name="engineer",
            runner_name="custom-local",
            card_id="S1-01",
            timeout_seconds=10.0,
            grace_seconds=0.3,
            heartbeat_interval=0.1,
        )
        fut.result()

    assert res["ok"] is False
    item = res["dispatched"][0]
    assert item["watchdog"]["halted"] is True
    assert item["watchdog"]["halt_reason"] == "mandate_epoch_changed"


# ---------------------------------------------------------------------------
# 5. Landmine #5: 3A Self-Heal Oscillation, Monotonic Progress & 3-Wave Churn
# ---------------------------------------------------------------------------


def test_self_heal_oscillation_monotonic_ratchet_and_3wave_churn() -> None:
    t1 = "2026-12-09T10:11:12Z FAIL tests/test_foo.py:42 in /tmp/wt_abc/src/a.py"
    t2 = "2026-12-09T11:22:33Z FAIL tests/test_foo.py:99 in /var/folders/xx/tmp999/src/a.py"
    assert cns_autopilot_kernel._normalize_retry_loop_text(t1) == cns_autopilot_kernel._normalize_retry_loop_text(t2)

    parsed = cns_autopilot_kernel.parse_test_counts("10 passed, 2 failed in 0.4s")
    assert parsed == (10, 2)

    assert cns_autopilot_kernel.evaluate_monotonic_test_progress(
        prev_failed=3, new_failed=2, prev_passed=9, new_passed=10
    ) is True
    assert cns_autopilot_kernel.evaluate_monotonic_test_progress(
        prev_failed=2, new_failed=3, prev_passed=10, new_passed=10
    ) is False


def test_self_heal_3wave_churn_and_epic_24h_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    repo, _epic_dir = _init_git_repo(tmp_path)

    for wave in (1, 2, 3):
        cns_autopilot_kernel.record_wave_history_event(
            repo,
            epic_id="EPIC_001_V2T",
            card_id="S1-01",
            card_uid="EPIC_001_V2T/S1-01",
            wave=wave,
            kind="self_heal_retry",
            outcome="retry",
            files=["src/alpha.py"],
        )

    ev = cns_autopilot_kernel.evaluate_self_heal_candidate(
        repo,
        epic_id="EPIC_001_V2T",
        card_id="S1-01",
        card_uid="EPIC_001_V2T/S1-01",
        retries_used=1,
        max_retries=5,
        max_epic_retries_24h=10,
        failure_text="AssertionError line 12",
        prior_signatures=[],
        diff_text="diff --git a/src/alpha.py b/src/alpha.py\n+x = 1\n",
        files_changed=1,
        total_loc=1,
    )
    assert ev["allow"] is False
    assert ev["three_wave_churn"] is True
    assert ev["gate_decision"] == "deny_oscillation_repeat_signature"

    # Also test 24h epic cap (= 10)
    for idx in range(4, 11):
        cns_autopilot_kernel.record_wave_history_event(
            repo,
            epic_id="EPIC_001_V2T",
            card_id=f"S1-0{idx}",
            card_uid=f"EPIC_001_V2T/S1-0{idx}",
            wave=idx,
            kind="self_heal_retry",
            outcome="retry",
            files=[f"src/other_{idx}.py"],
        )
    ev_cap = cns_autopilot_kernel.evaluate_self_heal_candidate(
        repo,
        epic_id="EPIC_001_V2T",
        card_id="S1-99",
        card_uid="EPIC_001_V2T/S1-99",
        retries_used=0,
        max_retries=5,
        max_epic_retries_24h=10,
        failure_text="fresh fail",
        prior_signatures=[],
        diff_text="+fresh\n",
        files_changed=1,
        total_loc=1,
    )
    assert ev_cap["allow"] is False
    assert ev_cap["gate_decision"] == "deny_retry_budget_exhausted"


def test_self_heal_loop_inside_dispatch_recovers_on_retry_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path)

    # First attempt writes failing marker=1; self-heal prompt contains "Self-Heal Feedback",
    # so second attempt writes fixed marker=2 and verify_cmd passes!
    runner_script = (
        "import sys; from pathlib import Path; "
        "prompt = sys.stdin.read(); "
        "val = '2' if 'Self-Heal Feedback' in prompt else '1'; "
        "Path('src/heal_target.py').write_text(f'VAL = {val}\\n', encoding='utf-8')"
    )
    _write_local_runner(repo, "custom-local", runner_script)
    verify_script = (
        "import pathlib, sys; "
        "t = pathlib.Path('src/heal_target.py').read_text(); "
        "print('1 passed' if 'VAL = 2' in t else '0 passed, 1 failed'); "
        "sys.exit(0 if 'VAL = 2' in t else 1)"
    )

    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        self_heal_enabled=True,
        verify_cmd=[sys.executable, "-c", verify_script],
        cross_model_verifier=lambda _c: {"passed": True, "reason": "ok"},
        grace_seconds=0.25,
    )
    assert res["ok"] is True
    assert res["dispatched"][0]["phase"] == "DONE"
    wh = cns_config.resolve_repo_state_dir(repo, ".cns-local", ".eos-local") / "wave_history.json"
    assert (wh.stat().st_mode & 0o777) == 0o600


# ---------------------------------------------------------------------------
# 6. Multi-Wave (Canary/Cooloff/Arbiter/Freeze), Reflex Bridge & Guarded Auto-PR
# ---------------------------------------------------------------------------


def test_multi_wave_canary_cooloff_freeze_and_arbiter_cascade_limits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path, extra_cards=3, use_src_subdir_owns=True)

    # Canary gate via private state file -> max_workers=1, max_waves=1
    canary_path = repo / ".eos-local" / "canary_state.json"
    canary_path.parent.mkdir(parents=True, exist_ok=True)
    canary_path.write_text(json.dumps({"schema_version": 1, "canary_active": True, "reason": "test"}), encoding="utf-8")
    os.chmod(canary_path, 0o600)

    mw_canary = autopilot.dispatch_multi_wave(
        repo,
        epic_path=epic_dir,
        max_waves=3,
        max_workers=3,
        dry_run=True,
        profile_name="engineer",
    )
    assert mw_canary["canary_active"] is True
    assert mw_canary["effective_max_waves"] == 1
    assert mw_canary["waves"][0]["result"]["clamped_max_workers"] == 1

    # Human unlocks Canary; test arbiter cascade limit -> max_waves=1
    cns_mandates.unlock_canary(repo, actor="human", reason="clear_for_test")
    mw_arb = autopilot.dispatch_multi_wave(
        repo,
        epic_path=epic_dir,
        max_waves=3,
        allow_arbiter_followon=True,
        dry_run=True,
        profile_name="engineer",
    )
    assert mw_arb["effective_max_waves"] == 1
    assert "arbiter_cascade_limit" in mw_arb["cap_reasons"]

    # Activate Cooloff via 2 consecutive rollbacks -> forced max_waves=1
    cns_mandates.record_cooloff_event(repo, kind="rollback", reason="rb1")
    cns_mandates.record_cooloff_event(repo, kind="rollback", reason="rb2")
    mw_cool = autopilot.dispatch_multi_wave(
        repo,
        epic_path=epic_dir,
        max_waves=3,
        dry_run=True,
        profile_name="engineer",
    )
    assert mw_cool["cooloff_active"] is True
    assert mw_cool["effective_max_waves"] == 1
    assert "rollback_cooloff_limit" in mw_cool["cap_reasons"]

    # Freeze autopilot -> fails closed on dispatch_epic, dispatch_multi_wave, and dispatch_from_reflex
    cns_mandates.freeze_autopilot(repo, reason="emergency", actor="test")
    assert autopilot.dispatch_epic(repo, epic_path=epic_dir, dry_run=True)["gate_reason"] == "deny_autopilot_frozen"
    assert autopilot.dispatch_multi_wave(repo, epic_path=epic_dir, dry_run=True)["gate_reason"] == "deny_autopilot_frozen"
    assert autopilot.dispatch_from_reflex(repo, epic_path=epic_dir, dry_run=True)["gate_reason"] == "deny_autopilot_frozen"


def test_reflex_bridge_and_hooks_reexports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    repo, epic_dir = _init_git_repo(tmp_path)

    res = hooks.dispatch_from_reflex(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        card_id="S1-01",
        profile_name="engineer",
    )
    assert res["ok"] is True
    assert res["dispatch"]["dispatched"][0]["card_id"] == "S1-01"


def test_guarded_auto_pr_delegates_through_bridge_and_remote_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    repo, epic_dir = _init_git_repo(
        tmp_path,
        autopilot_v2_cfg={"auto_pr_enabled": True},
        push_policy="pr_only",
    )
    _git(repo, "checkout", "-b", "eos/autopilot/S1-01")
    (repo / "src" / "alpha.py").write_text("def alpha() -> int:\n    return 99\n", encoding="utf-8")
    _git(repo, "add", "src/alpha.py")
    _git(repo, "commit", "-m", "autopilot branch change")

    ep = epic_mod.load_epic(epic_dir)
    cards, _ = epic_mod.load_cards(ep)
    card = cards["S1-01"]

    # Fail closed if cross_model_verifier_pass=False
    denied = autopilot.open_guarded_autopilot_pr(
        repo,
        card=card,
        epic_id=ep.name,
        owner_repo="swarmcns/swarmcns",
        branch="eos/autopilot/S1-01",
        verify_head_fresh=True,
        cross_model_verifier_pass=False,
        diff_stats={"files_changed": 1, "insertions": 10, "deletions": 0},
        auto_pr_enabled=True,
        pr_payload_builder=github_bridge.build_autopilot_pr_payload,
    )
    assert denied["ok"] is False
    assert denied["reason"] == "deny_cross_model_verifier_not_pass"

    calls: list[str] = []

    def _fake_push(repo_root: Path, branch: str, *, owner_repo: str = "", **kw: Any) -> dict[str, Any]:
        calls.append(f"push:{branch}:{owner_repo}")
        return {"ok": True, "branch": branch}

    def _fake_pr(repo_root: Path, *, owner_repo: str, branch: str, title: str, **kw: Any) -> dict[str, Any]:
        calls.append(f"pr:{branch}:{title}")
        return {"ok": True, "pr_number": 77, "url": "https://github.com/swarmcns/swarmcns/pull/77", "draft": True}

    monkeypatch.setattr(cns_remote_transport, "push_autopilot_branch", _fake_push)
    monkeypatch.setattr(cns_remote_transport, "open_autopilot_pr", _fake_pr)

    opened = autopilot.open_guarded_autopilot_pr(
        repo,
        card=card,
        epic_id=ep.name,
        owner_repo="swarmcns/swarmcns",
        branch="eos/autopilot/S1-01",
        verify_head_fresh=True,
        cross_model_verifier_pass=True,
        diff_stats={"files_changed": 1, "insertions": 10, "deletions": 0},
        auto_pr_enabled=True,
        pr_payload_builder=github_bridge.build_autopilot_pr_payload,
    )
    assert opened["ok"] is True
    assert opened["pr_number"] == 77
    assert len(calls) == 2

    prs_file = cns_config.resolve_repo_state_dir(repo, ".cns-local", ".eos-local") / "autopilot_prs.json"
    assert prs_file.is_file()
    assert (prs_file.stat().st_mode & 0o777) == 0o600
    prs_doc = json.loads(prs_file.read_text(encoding="utf-8"))
    assert prs_doc["prs"][0]["pr_number"] == 77


# ---------------------------------------------------------------------------
# 7. AST Invariants: ZERO git push & ZERO network imports
# ---------------------------------------------------------------------------


def test_ast_zero_git_push_and_zero_network_imports() -> None:
    forbidden_net = {"urllib", "http", "http.client", "socket", "smtplib", "ftplib", "requests", "httpx"}
    targets = [
        REPO_ROOT / "framework" / "cns_autopilot_kernel.py",
        *(REPO_ROOT / "modules" / "autopilot").glob("*.py"),
    ]
    for path in targets:
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert alias.name not in forbidden_net and top not in forbidden_net, f"{path}: {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = str(node.module or "")
                top = mod.split(".")[0]
                assert mod not in forbidden_net and top not in forbidden_net, f"{path}: {mod}"
            if path.parent.name == "autopilot" and isinstance(node, ast.List):
                elems = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                assert elems[:2] != ["git", "push"], f"{path}: forbidden direct git push call"
