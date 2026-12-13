"""Comprehensive tests for opt-in modules/autopilot/ (EOS v1.7.0 S1-05)."""

from __future__ import annotations

import json
import logging
import os
import signal
import stat
import subprocess
import sys
import time
import warnings
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
for _p in (str(REPO_ROOT), str(FRAMEWORK_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_rewind  # noqa: E402
import epic as epic_mod  # noqa: E402
from modules import autopilot as ap_pkg  # noqa: E402
from modules.autopilot import autopilot, hooks, runners, watchdog  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(tmp_path: Path, *, enable_autopilot: bool = True) -> tuple[Path, Path]:
    """Create an isolated temporary git repository with an EOS epic and ready cards."""
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "EOS Test")
    _git(repo, "config", "user.email", "eos-test@example.com")

    cns_dir = repo / "eos"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")

    modules_line = "modules: [autopilot]\n" if enable_autopilot else "modules: []\n"
    (cns_dir / "cns_repo_config.yaml").write_text(
        "repo_id: test-autopilot-repo\n"
        "brief:\n"
        "  footer_template: portable\n"
        f"{modules_line}",
        encoding="utf-8",
    )

    epic_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(epic_dir, "EPIC_001_TST", "Autopilot Test Epic", light=False, scope="Test scope.")
    epic = epic_mod.load_epic(epic_dir)
    epic_mod.new_card(
        epic,
        "S1-01",
        "First ready card",
        "S1",
        lane="core",
        owns_paths=["src/alpha.txt"],
        scope="Implement alpha.",
        acceptance="Alpha passes.",
    )
    epic_mod.new_card(
        epic,
        "S1-02",
        "Second ready card",
        "S1",
        lane="core",
        owns_paths=["src/beta.txt"],
        scope="Implement beta.",
        acceptance="Beta passes.",
    )

    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "alpha.txt").write_text("alpha-init\n", encoding="utf-8")
    (repo / "src" / "beta.txt").write_text("beta-init\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial test repo")
    return repo, epic_dir


def _write_local_runner(repo: Path, name: str, script_code: str, *, timeout_seconds: float = 15.0) -> Path:
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = local_dir / "autopilot_runners.json"
    existing: dict[str, Any] = {}
    if cfg_path.is_file():
        existing = json.loads(cfg_path.read_text(encoding="utf-8"))
    runners_map = dict(existing.get("runners") or {})
    runners_map[name] = {
        "command": [sys.executable, "-c", script_code],
        "prompt_mode": "stdin",
        "timeout_seconds": timeout_seconds,
        "description": f"Test runner {name}",
    }
    cfg_path.write_text(json.dumps({"runners": runners_map}, indent=2), encoding="utf-8")
    os.chmod(cfg_path, 0o600)
    return cfg_path


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def test_module_contract_and_dormant_when_disabled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    assert hooks.MODULE_NAME == "autopilot"
    assert callable(hooks.register_cli)
    assert callable(hooks.validate)
    assert callable(hooks.site_snapshot)
    assert hooks.module_metadata()["default_enabled"] is False
    assert hasattr(ap_pkg, "dispatch_epic")

    repo, epic_dir = _init_git_repo(tmp_path, enable_autopilot=False)
    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="basic",
        runner_name="dry-run",
    )
    assert res["module_enabled"] is False
    assert res["gate_allowed"] is False
    assert res["gate_reason"] == "deny_module_disabled"
    assert res["dispatched"] == []


def test_runner_registry_credential_scrubbing_and_argv_rejection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    # Preserve PYTHONPATH when overriding HOME
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")

    reg = runners.load_runner_registry()
    for expected in ("dry-run", "mock", "claude-code", "codex", "antigravity", "opencode"):
        assert expected in reg

    with pytest.raises(runners.AutopilotRunnerValidationError):
        runners.resolve_runner("custom-local")

    # Forbidden argv checks
    bad_argvs = [
        ["git", "push", "origin", "main"],
        ["git", "-C", ".", "push", "--force"],
        ["python3", "-c", "import os; os.system('git push')"],
        ["claude", "--no-verify"],
        ["claude", "--dangerously-skip-permissions"],
        ["rm", "-rf", "/tmp/something"],
        ["git", "reset", "--hard", "HEAD"],
        ["git", "branch", "-D", "feat"],
        ["sh", "-c", "echo nope"],
        ["sudo", "echo", "nope"],
    ]
    for bad in bad_argvs:
        with pytest.raises(runners.AutopilotRunnerValidationError):
            runners.validate_runner_argv(bad)

    # Credential env scrubbing via a real child Python process
    dirty_base_env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(fake_home),
        "PYTHONPATH": os.environ["PYTHONPATH"],
        "GH_TOKEN": "ghp_secret12345678901234567890",
        "GITHUB_TOKEN": "github_pat_secret_1234567890",
        "SSH_AUTH_SOCK": "/tmp/fake-ssh.sock",
        "AWS_SECRET_ACCESS_KEY": "aws_secret_value",
        "OPENAI_API_KEY": "sk-proj-secretkey1234567890",
        "CUSTOM_SECRET": "must_strip",
        "SAFE_VAR": "keep_me",
    }
    child_env = runners.build_runner_env(
        allow_env=["SAFE_VAR", "GH_TOKEN", "OPENAI_API_KEY"],
        base_env=dirty_base_env,
        repo_root=tmp_path,
    )
    for forbidden in ("GH_TOKEN", "GITHUB_TOKEN", "SSH_AUTH_SOCK", "AWS_SECRET_ACCESS_KEY", "OPENAI_API_KEY", "CUSTOM_SECRET"):
        assert forbidden not in child_env
    assert child_env["SAFE_VAR"] == "keep_me"
    assert child_env["PYTHONPATH"] == os.environ["PYTHONPATH"]

    probe_code = "import json, os; print(json.dumps(sorted(os.environ.keys())))"
    wd = watchdog.run_with_watchdog(
        [sys.executable, "-c", probe_code],
        cwd=tmp_path,
        env=child_env,
        timeout_seconds=10.0,
    )
    assert wd["exit_code"] == 0
    seen_keys = set(json.loads(wd["stdout_tail"]))
    for forbidden in cns_autopilot_kernel.FORBIDDEN_CREDENTIAL_ENVS:
        assert forbidden not in seen_keys
    assert "SAFE_VAR" in seen_keys


def test_custom_local_runner_only_from_gitignored_locations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    global_eos = tmp_path / "global_eos"
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(global_eos))

    repo = tmp_path / "repo"
    repo.mkdir()
    # Tracked repo file must NEVER be loaded as custom runner
    (repo / "autopilot_runners.json").write_text(
        json.dumps({"runners": {"custom-local": {"command": [sys.executable, "-c", "print('bad')"]}}}),
        encoding="utf-8",
    )
    with pytest.raises(runners.AutopilotRunnerValidationError):
        runners.resolve_runner("custom-local", repo_root=repo)

    # Global gitignored ~/.eos/autopilot_profiles/ works
    prof_dir = global_eos / "autopilot_profiles"
    prof_dir.mkdir(parents=True)
    runners_json = prof_dir / "runners.json"
    runners_json.write_text(
        json.dumps({"runners": {"custom-local": {"command": [sys.executable, "-c", "print('global custom')"]}}}),
        encoding="utf-8",
    )
    spec = runners.resolve_runner("custom-local", repo_root=repo)
    assert spec.source == "global_profile"

    # Symlinked .eos-local runner file must be rejected fail-closed
    local_dir = repo / ".eos-local"
    local_dir.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    symlink_target = local_dir / "autopilot_runners.json"
    try:
        symlink_target.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks unavailable on this filesystem")
    with pytest.raises(runners.AutopilotRunnerValidationError):
        runners.load_runner_registry(repo_root=repo)


def test_watchdog_normal_sigterm_and_sigkill_escalation(tmp_path: Path) -> None:
    # 1. Normal success + secret scrubbing in stdout_tail
    ok_res = watchdog.run_with_watchdog(
        [sys.executable, "-c", "print('ok sk-abcdefghijklmnop')"],
        cwd=tmp_path,
        timeout_seconds=10.0,
    )
    assert ok_res["exit_code"] == 0
    assert ok_res["halted"] is False
    assert ok_res["escalated_sigkill"] is False
    assert ok_res["pgid"] == ok_res["pid"]
    assert ok_res["pgid"] != os.getpgrp()
    assert "sk-abcdefghijklmnop" not in ok_res["stdout_tail"]
    assert "[REDACTED_KEY]" in ok_res["stdout_tail"]

    # 2. SIGTERM-handling halt with grandchild in same process group (no SIGKILL needed)
    child_pid_file = tmp_path / "pids.json"
    term_script = (
        "import json, os, signal, subprocess, sys, time; "
        "from pathlib import Path; "
        "grand = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
        f"Path({str(child_pid_file)!r}).write_text(json.dumps({{'pid': os.getpid(), 'grand': grand.pid}})); "
        "signal.signal(signal.SIGTERM, lambda s, f: (grand.terminate(), sys.exit(0))); "
        "time.sleep(30)"
    )
    t_start = time.monotonic()

    def _halt_when_pids_exist() -> str:
        if child_pid_file.is_file() and (time.monotonic() - t_start) > 0.08:
            return "kill_switch_active"
        return ""

    term_res = watchdog.run_with_watchdog(
        [sys.executable, "-c", term_script],
        cwd=tmp_path,
        timeout_seconds=10.0,
        grace_seconds=1.5,
        poll_halt_fn=_halt_when_pids_exist,
    )
    assert term_res["halted"] is True
    assert term_res["halt_reason"] == "kill_switch_active"
    assert term_res["escalated_sigkill"] is False
    pids = json.loads(child_pid_file.read_text(encoding="utf-8"))
    time.sleep(0.05)
    assert not _pid_alive(pids["pid"])
    assert not _pid_alive(pids["grand"])

    # 3. Stubborn SIGTERM-ignoring process -> SIGKILL escalation within grace_seconds=0.25
    stubborn_pid_file = tmp_path / "stubborn.pid"
    stubborn_script = (
        "import os, signal, time; "
        "from pathlib import Path; "
        "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
        f"Path({str(stubborn_pid_file)!r}).write_text(str(os.getpid())); "
        "time.sleep(30)"
    )
    t_stub = time.monotonic()

    def _halt_stubborn() -> str:
        if stubborn_pid_file.is_file() and (time.monotonic() - t_stub) > 0.05:
            return "board_paused"
        return ""

    kill_res = watchdog.run_with_watchdog(
        [sys.executable, "-c", stubborn_script],
        cwd=tmp_path,
        timeout_seconds=10.0,
        grace_seconds=0.25,
        poll_halt_fn=_halt_stubborn,
    )
    assert kill_res["halted"] is True
    assert kill_res["halt_reason"] == "board_paused"
    assert kill_res["escalated_sigkill"] is True
    assert kill_res["exit_code"] == -signal.SIGKILL
    assert kill_res["elapsed_ms"] < 2500
    stub_pid = int(stubborn_pid_file.read_text(encoding="utf-8"))
    assert not _pid_alive(stub_pid)

    # 4. Wall-clock timeout expiration
    to_res = watchdog.run_with_watchdog(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        cwd=tmp_path,
        timeout_seconds=0.15,
        grace_seconds=0.15,
    )
    assert to_res["halted"] is True
    assert to_res["halt_reason"] == "timeout"


def test_budget_pacing_and_profile_clamping(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    repo, epic_dir = _init_git_repo(tmp_path, enable_autopilot=True)

    # Green (<60%): engineer keeps max_workers=2
    green = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
        max_workers=2,
        budget_cap_usd=10.0,
        spent_usd=2.0,
    )
    assert green["budget"]["spend_band"] == "green"
    assert green["budget"]["action"] == "allow_full"
    assert green["clamped_max_workers"] == 2
    assert green["gate_allowed"] is True

    # Amber (60-80%): downshift_worker clamps max_workers -> 1
    amber = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
        max_workers=2,
        budget_cap_usd=10.0,
        spent_usd=6.5,
    )
    assert amber["budget"]["spend_band"] == "amber"
    assert amber["budget"]["action"] == "downshift_worker"
    assert amber["clamped_max_workers"] == 1
    assert amber["gate_allowed"] is True

    # Orange (80-95%): freeze_new_launches blocks dispatch
    orange = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
        max_workers=2,
        budget_cap_usd=10.0,
        spent_usd=8.5,
    )
    assert orange["budget"]["spend_band"] == "orange"
    assert orange["budget"]["action"] == "freeze_new_launches"
    assert orange["gate_allowed"] is False
    assert orange["gate_reason"] == "deny_budget_blocked"

    # Red (>=95%): hard_halt blocks dispatch
    red = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
        max_workers=2,
        budget_cap_usd=10.0,
        spent_usd=9.8,
    )
    assert red["budget"]["spend_band"] == "red"
    assert red["budget"]["action"] == "hard_halt"
    assert red["gate_allowed"] is False
    assert red["gate_reason"] == "deny_budget_blocked"

    # Basic profile clamps max_workers to 1 and denies live invoke_local_runner
    basic_dry = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="basic",
        runner_name="dry-run",
        max_workers=4,
    )
    assert basic_dry["clamped_max_workers"] == 1
    assert basic_dry["gate_allowed"] is True

    basic_live = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        profile_name="basic",
        runner_name="mock",
        max_workers=4,
    )
    assert basic_live["gate_allowed"] is False
    assert basic_live["gate_reason"] == "deny_profile_disallows_card"

    # master_policy monotonic clamp overrides engineer max_workers 2 -> 1
    mp_clamped = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
        max_workers=2,
        master_policy={"autopilot": {"max_workers": 1, "daily_cap_usd": 5.0}},
        budget_cap_usd=50.0,
        spent_usd=1.0,
    )
    assert mp_clamped["clamped_max_workers"] == 1
    assert mp_clamped["budget"]["cap_usd"] == 5.0

    # Missing worktree isolation when mutating -> deny_missing_worktree_isolation
    no_wt = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="mock",
        use_worktree=False,
    )
    assert no_wt["gate_allowed"] is False
    assert no_wt["gate_reason"] == "deny_missing_worktree_isolation"


def test_dispatch_win_loss_rewind_and_results_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path, enable_autopilot=True)

    # 1. Failing runner writes dirty file in isolated worktree and exits 2 -> archive-before-reset + loss
    fail_script = (
        "from pathlib import Path; "
        "Path('src/alpha.txt').write_text('dirty-change\\n', encoding='utf-8'); "
        "Path('untracked_dirty.txt').write_text('dirty-untracked\\n', encoding='utf-8'); "
        "raise SystemExit(2)"
    )
    _write_local_runner(repo, "custom-local", fail_script)

    loss_res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        once=True,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        max_workers=1,
        grace_seconds=0.25,
    )
    assert loss_res["ok"] is False
    assert len(loss_res["dispatched"]) == 1
    loss_item = loss_res["dispatched"][0]
    assert loss_item["outcome"] == "loss"
    assert loss_item["rewind"]["archived"] is True
    assert loss_item["rewind"]["reset"] is True
    wt_path = Path(loss_item["worktree"])
    assert wt_path != repo
    # Dirty work was reset cleanly in worktree, but preserved in .eos-local/attempts/!
    assert (wt_path / "src" / "alpha.txt").read_text(encoding="utf-8") == "alpha-init\n"
    assert not (wt_path / "untracked_dirty.txt").exists()
    attempts = cns_rewind.load_card_attempts(repo, "EPIC_001_TST", "S1-01", include_patch=True)
    assert len(attempts) == 1
    assert "untracked_dirty.txt" in attempts[0]["patch_text"]
    # Card released back to todo
    ep = epic_mod.load_epic(epic_dir)
    cards, _ = epic_mod.load_cards(ep)
    assert cards["S1-01"].status == "todo"
    assert epic_mod.claimed_by(cards["S1-01"]) is None

    # 2. Winning runner edits owned file in isolated worktree and exits 0 -> win recorded
    win_script = (
        "import os; from pathlib import Path; "
        "assert 'GH_TOKEN' not in os.environ; "
        "Path('src/beta.txt').write_text('beta-updated\\n', encoding='utf-8'); "
        "print('win ok')"
    )
    _write_local_runner(repo, "custom-local", win_script)
    win_res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        once=True,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-02",
        max_workers=1,
        grace_seconds=0.25,
    )
    assert win_res["ok"] is True
    win_item = win_res["dispatched"][0]
    assert win_item["outcome"] == "win"
    assert win_item["diffstat"]["files_changed"] >= 1
    # Primary checkout remained completely clean!
    assert (repo / "src" / "beta.txt").read_text(encoding="utf-8") == "beta-init\n"

    ledger = cns_autopilot_kernel.ResultsLedger(repo)
    summary = ledger.summarize()
    assert summary["total_wins"] == 1
    assert summary["total_losses"] == 1
    assert stat.S_IMODE(ledger.path.stat().st_mode) == 0o600


def test_kill_switch_and_board_paused_gates_plus_cli_and_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path, enable_autopilot=True)

    # Active kill-switch mid-run halts runner cleanly within grace_seconds=0.25
    ks_file = repo / ".eos-local" / "kill_switch.json"
    ks_script = (
        "import json, signal, time; "
        "from pathlib import Path; "
        "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
        "Path('ks_dirty.txt').write_text('partial', encoding='utf-8'); "
        f"Path({str(ks_file)!r}).write_text(json.dumps({{'active': True, 'reason': 'emergency'}})); "
        "time.sleep(30)"
    )
    _write_local_runner(repo, "custom-local", ks_script)
    ks_res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        once=True,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        grace_seconds=0.25,
    )
    assert ks_res["ok"] is False
    item = ks_res["dispatched"][0]
    assert item["outcome"] == "loss"
    assert item["watchdog"]["halted"] is True
    assert item["watchdog"]["halt_reason"] == "kill_switch_active"
    assert item["watchdog"]["escalated_sigkill"] is True
    assert item["rewind"]["archived"] is True

    # Subsequent dispatch blocked by active kill-switch
    blocked_ks = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
    )
    assert blocked_ks["gate_allowed"] is False
    assert blocked_ks["gate_reason"] == "deny_kill_switch_active"

    # Clear kill-switch, pause board -> deny_board_paused
    ks_file.unlink()
    bdir = cns_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / "control.json").write_text(json.dumps({"paused": True}), encoding="utf-8")
    blocked_paused = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
    )
    assert blocked_paused["gate_allowed"] is False
    assert blocked_paused["gate_reason"] == "deny_board_paused"

    # Unpause board and test CLI parser + site_snapshot
    (bdir / "control.json").write_text(json.dumps({"paused": False}), encoding="utf-8")
    import argparse

    parser = argparse.ArgumentParser(prog="epic.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    hooks.register_cli(sub, common)
    parsed = parser.parse_args(
        [
            "dispatch",
            "--epic",
            str(epic_dir),
            "--repo",
            str(repo),
            "--dry-run",
            "--once",
            "--max-workers",
            "2",
            "--profile",
            "engineer",
            "--runner",
            "dry-run",
            "--budget-cap-usd",
            "15",
            "--json",
        ]
    )
    assert callable(parsed._module_handler)
    rc = parsed._module_handler(parsed, epic_mod)
    assert rc == 0

    snap = hooks.site_snapshot(repo)
    assert snap["enabled"] is True
    assert snap["results_ledger"]["total_losses"] >= 1
    assert "mock" in snap["runners"]
    json.dumps(snap)  # strictly JSON-primitive


def test_multi_worker_parallel_isolated_dispatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path, enable_autopilot=True)

    multi_script = (
        "import os; from pathlib import Path; "
        "Path('worker_marker.txt').write_text(os.getcwd(), encoding='utf-8'); "
        "print('parallel ok')"
    )
    _write_local_runner(repo, "custom-local", multi_script)

    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        once=True,
        profile_name="engineer",
        runner_name="custom-local",
        max_workers=2,
        grace_seconds=0.25,
    )
    assert res["ok"] is True
    assert res["clamped_max_workers"] == 2
    assert len(res["dispatched"]) == 2
    wt_paths = {item["worktree"] for item in res["dispatched"]}
    assert len(wt_paths) == 2
    for wt in wt_paths:
        assert Path(wt) != repo
        assert (Path(wt) / "worker_marker.txt").is_file()
    assert not (repo / "worker_marker.txt").exists()

    ledger = cns_autopilot_kernel.ResultsLedger(repo)
    assert ledger.summarize()["total_wins"] == 2


def test_combined_halt_poll_normalizes_mid_poll_kill_switch_race(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mid-poll kill-switch activation during evaluate_budget_state reports kill_switch_active."""
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")
    repo, epic_dir = _init_git_repo(tmp_path, enable_autopilot=True)

    _write_local_runner(repo, "custom-local", "import time; time.sleep(10)")

    # Simulate exact microsecond race: is_kill_switch_active returns False on the direct check
    # inside _combined_halt_poll, then True inside evaluate_budget_state on the same tick.
    orig_eval = autopilot.evaluate_budget_state
    calls = {"n": 0}

    def _racy_eval(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls["n"] += 1
        # First call is pre-dispatch check (is_new_launch=True); second call is mid-poll (is_new_launch=False).
        if kwargs.get("is_new_launch") is False:
            return orig_eval(*args, **{**kwargs, "kill_switch_active": True})
        return orig_eval(*args, **kwargs)

    monkeypatch.setattr(autopilot, "evaluate_budget_state", _racy_eval)
    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        once=True,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        grace_seconds=0.2,
    )
    assert res["ok"] is False
    item = res["dispatched"][0]
    assert item["watchdog"]["halted"] is True
    assert item["watchdog"]["halt_reason"] == "kill_switch_active"


def test_builtin_runner_noninteractive_flags_and_bypass_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))

    reg = runners.load_runner_registry()
    assert reg["codex"].command == ("codex", "exec", "-s", "workspace-write")
    assert reg["codex"].prompt_mode == "stdin"
    assert reg["claude-code"].command == ("claude", "--print", "--permission-mode", "acceptEdits")
    assert reg["claude-code"].prompt_mode == "stdin"

    assert runners.validate_runner_argv(reg["codex"].command) == ("codex", "exec", "-s", "workspace-write")
    assert runners.validate_runner_argv(reg["claude-code"].command) == (
        "claude",
        "--print",
        "--permission-mode",
        "acceptEdits",
    )

    assert "--dangerously-bypass-approvals-and-sandbox" in cns_autopilot_kernel.FORBIDDEN_HUMAN_ONLY_FLAGS
    assert "--dangerously-bypass-approvals-and-sandbox" in runners.FORBIDDEN_HUMAN_ONLY_FLAGS
    for bad_argv in (
        ["codex", "exec", "--dangerously-bypass-approvals-and-sandbox"],
        ["codex", "exec", "--dangerously-bypass-approvals-and-sandbox=true"],
    ):
        with pytest.raises(runners.AutopilotRunnerValidationError):
            runners.validate_runner_argv(bad_argv)


def test_minimal_safe_path_user_local_bin_and_agy_spawn_diagnostics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    assert str(Path.home() / ".local" / "bin") in runners._MINIMAL_SAFE_PATH.split(os.pathsep)
    for sys_dir in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"):
        assert sys_dir in runners._MINIMAL_SAFE_PATH.split(os.pathsep)

    fake_home = tmp_path / "user_home"
    user_bin = fake_home / ".local" / "bin"
    user_bin.mkdir(parents=True)
    cli_path = user_bin / "cns-user-probe"
    cli_path.write_text(f"#!{sys.executable}\nprint('user-bin-ok')\n", encoding="utf-8")
    os.chmod(cli_path, 0o755)

    fallback_env = runners.build_runner_env(base_env={"HOME": str(fake_home)})
    assert fallback_env["PATH"].split(os.pathsep)[0] == str(user_bin)
    proc = runners.launch_runner(["cns-user-probe"], cwd=tmp_path, env=fallback_env)
    out, _ = proc.communicate(timeout=5)
    assert proc.returncode == 0
    assert out.decode("utf-8").strip() == "user-bin-ok"

    # Missing antigravity `agy` binary emits structured spawn diagnostics without masking FileNotFoundError
    empty_bin = tmp_path / "empty_bin"
    empty_bin.mkdir()
    monkeypatch.setenv("PATH", str(empty_bin))
    with caplog.at_level(logging.WARNING, logger="modules.autopilot.runners"):
        with pytest.raises(runners.AutopilotRunnerNotFoundError) as exc_info:
            runners.launch_runner(["agy", "run"], cwd=tmp_path, env={"PATH": str(empty_bin)})
    exc = exc_info.value
    assert isinstance(exc, FileNotFoundError)
    assert isinstance(exc, runners.AutopilotRunnerError)
    msg = str(exc)
    assert "antigravity" in msg
    assert "agy" in msg
    assert str(empty_bin) in msg
    assert "runner_binary_not_found" in msg
    assert "runner_binary_not_found" in caplog.text


def test_build_runner_env_allow_env_forbidden_diagnostics_preserves_scrubbing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    diagnostics: list[dict[str, Any]] = []
    base = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path),
        "SAFE_VAR": "keep-value",
        "OPENAI_API_KEY": "sk-proj-secretkey1234567890",
        "GH_TOKEN": "ghp_secret12345678901234567890",
        "MY_CUSTOM_SECRET": "top-secret-val",
        "MY_CUSTOM_TOKEN": "tok-secret-val",
    }
    with caplog.at_level(logging.WARNING, logger="modules.autopilot.runners"):
        with pytest.warns(UserWarning) as caught:
            env = runners.build_runner_env(
                allow_env=["SAFE_VAR", "OPENAI_API_KEY", "MY_CUSTOM_SECRET", "MY_CUSTOM_TOKEN"],
                base_env=base,
                repo_root=tmp_path,
                diagnostics=diagnostics,
            )

    assert env["SAFE_VAR"] == "keep-value"
    for secret_key in ("OPENAI_API_KEY", "GH_TOKEN", "MY_CUSTOM_SECRET", "MY_CUSTOM_TOKEN"):
        assert secret_key not in env

    assert [d["key"] for d in diagnostics] == ["OPENAI_API_KEY", "MY_CUSTOM_SECRET", "MY_CUSTOM_TOKEN"]
    assert diagnostics[0]["rule"] == "FORBIDDEN_CREDENTIAL_ENVS"
    assert diagnostics[1]["rule"] == "_FORBIDDEN_ENV_SUFFIXES:_SECRET"
    assert diagnostics[2]["rule"] == "_FORBIDDEN_ENV_SUFFIXES:_TOKEN"
    warn_text = "\n".join(str(w.message) for w in caught)
    assert "allow_env_forbidden_keys_stripped" in warn_text
    assert "OPENAI_API_KEY" in warn_text
    assert "MY_CUSTOM_SECRET" in warn_text
    assert "MY_CUSTOM_TOKEN" in warn_text
    assert "sk-proj-secretkey1234567890" not in warn_text
    assert "top-secret-val" not in warn_text
    assert "tok-secret-val" not in warn_text
    assert "allow_env_forbidden_keys_stripped" in caplog.text

    # Custom runner config parsing also emits warning and scrubs forbidden allow_env keys
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo = tmp_path / "repo"
    cns_local = repo / ".cns-local"
    cns_local.mkdir(parents=True)
    cfg = cns_local / "autopilot_runners.json"
    cfg.write_text(
        json.dumps(
            {
                "runners": {
                    "custom-local": {
                        "command": [sys.executable, "-c", "print('ok')"],
                        "allow_env": ["SAFE_VAR", "CUSTOM_API_KEY"],
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    os.chmod(cfg, 0o600)
    with warnings.catch_warnings(record=True) as rec:
        warnings.simplefilter("always")
        spec = runners.resolve_runner("custom-local", repo_root=repo)
    assert spec.allow_env == ("SAFE_VAR",)
    assert any("CUSTOM_API_KEY" in str(w.message) and "_FORBIDDEN_ENV_SUFFIXES:_API_KEY" in str(w.message) for w in rec)
