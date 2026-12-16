"""Comprehensive tests for S2-02 4-Tier Escalation Matrix, Stall Detector, Quarantine, Fuse, and Session Caps."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (str(ROOT), str(FRAMEWORK)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import epic as epic_mod  # noqa: E402
from modules.autopilot import autopilot, runners, watchdog  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(
    tmp_path: Path,
    *,
    name: str = "ap2_esc_repo",
    cards: list[dict[str, Any]] | None = None,
    autopilot_extra: dict[str, Any] | None = None,
) -> tuple[Path, Path]:
    import yaml

    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "CNS Test")
    _git(repo, "config", "user.email", "cns-test@example.com")

    cns_dir = repo / "cns"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")

    ap_cfg: dict[str, Any] = {
        "enabled": True,
        "profile": "engineer",
        "max_workers": 2,
        "require_worktree_isolation": True,
    }
    if autopilot_extra:
        ap_cfg.update(autopilot_extra)

    cfg: dict[str, Any] = {
        "repo_id": name,
        "brief": {"footer_template": "portable"},
        "modules": ["autopilot"],
        "autopilot": ap_cfg,
    }
    (cns_dir / "cns_repo_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.cns-site/\n", encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_ESC"
    epic_mod.init_epic(ep_dir, "EPIC_001_ESC", "Escalation Breakers Epic", light=False, scope="Test S2-02 breakers.")
    ep = epic_mod.load_epic(ep_dir)

    card_specs = cards or [
        {"id": "S1-01", "title": "First card", "owns": ["src/alpha.py"]},
        {"id": "S1-02", "title": "Second card", "owns": ["src/beta.py"]},
        {"id": "S1-03", "title": "Third card", "owns": ["src/gamma.py"]},
    ]
    (repo / "src").mkdir(parents=True, exist_ok=True)
    for spec in card_specs:
        cid = str(spec["id"])
        owns = list(spec.get("owns") or [])
        deps = list(spec.get("depends_on") or [])
        epic_mod.new_card(
            ep,
            cid,
            str(spec["title"]),
            "S1",
            lane="core",
            owns_paths=owns,
            depends_on=deps or None,
            scope=f"Implement {cid}.",
            acceptance=f"{cid} passes.",
        )
        for rel in owns:
            fp = repo / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            if not fp.exists():
                fp.write_text(f"# {cid}\nVAL = 1\n", encoding="utf-8")

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial repo")
    return repo, ep_dir


def _write_local_runner(
    repo: Path,
    name: str,
    script_code: str,
    *,
    timeout_seconds: float = 15.0,
    idle_timeout_seconds: float | None = None,
    repeat_output_threshold: int | None = None,
) -> None:
    local_dir = repo / ".cns-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = local_dir / "autopilot_runners.json"
    existing: dict[str, Any] = {}
    if cfg_path.is_file():
        existing = json.loads(cfg_path.read_text(encoding="utf-8"))
    runners_map = dict(existing.get("runners") or {})
    entry: dict[str, Any] = {
        "command": [sys.executable, "-c", script_code],
        "prompt_mode": "stdin",
        "timeout_seconds": timeout_seconds,
        "description": f"Test runner {name}",
    }
    if idle_timeout_seconds is not None:
        entry["idle_timeout_seconds"] = idle_timeout_seconds
    if repeat_output_threshold is not None:
        entry["repeat_output_threshold"] = repeat_output_threshold
    runners_map[name] = entry
    cfg_path.write_text(json.dumps({"runners": runners_map}, indent=2) + "\n", encoding="utf-8")
    os.chmod(cfg_path, 0o600)


# ---------------------------------------------------------------------------
# 1. Config Validation & Monotonic Master Policy Clamping
# ---------------------------------------------------------------------------


def test_stall_and_fuse_config_validation_and_monotonic_clamping() -> None:
    defaults = cns_config.load_autopilot_config({}, master_policy={})
    assert defaults["idle_timeout_seconds"] == 120.0
    assert defaults["repeat_output_threshold"] == 25
    assert defaults["repeat_output_window_seconds"] == 60.0
    assert defaults["max_consecutive_failures"] == 3
    assert defaults["runner_overrides"] == {}

    # Repo disabling (0) cannot bypass positive master_policy threshold
    repo_cfg = {
        "autopilot": {
            "idle_timeout_seconds": 0,
            "repeat_output_threshold": 0,
            "repeat_output_window_seconds": 120.0,
            "max_consecutive_failures": 10,
            "runner_overrides": {
                "codex": {"idle_timeout_seconds": 0, "repeat_output_threshold": 40},
            },
        }
    }
    strict_mp = {
        "autopilot": {
            "idle_timeout_seconds": 90.0,
            "repeat_output_threshold": 20,
            "repeat_output_window_seconds": 45.0,
            "max_consecutive_failures": 4,
            "runner_overrides": {
                "codex": {"idle_timeout_seconds": 60.0, "repeat_output_threshold": 15},
            },
        }
    }
    clamped = cns_config.load_autopilot_config(repo_cfg, master_policy=strict_mp)
    assert clamped["idle_timeout_seconds"] == 90.0
    assert clamped["repeat_output_threshold"] == 20
    assert clamped["repeat_output_window_seconds"] == 45.0
    assert clamped["max_consecutive_failures"] == 4
    assert clamped["runner_overrides"]["codex"]["idle_timeout_seconds"] == 60.0
    assert clamped["runner_overrides"]["codex"]["repeat_output_threshold"] == 15

    # Looser master_policy must never loosen tighter repo_cfg
    tight_repo = {
        "autopilot": {
            "idle_timeout_seconds": 30.0,
            "repeat_output_threshold": 10,
            "max_consecutive_failures": 2,
        }
    }
    loose_mp = {
        "autopilot": {
            "idle_timeout_seconds": 300.0,
            "repeat_output_threshold": 100,
            "max_consecutive_failures": 15,
        }
    }
    kept = cns_config.load_autopilot_config(tight_repo, master_policy=loose_mp)
    assert kept["idle_timeout_seconds"] == 30.0
    assert kept["repeat_output_threshold"] == 10
    assert kept["max_consecutive_failures"] == 2

    # Validation catches invalid bounds
    errs = cns_config.validate_autopilot_config(
        {
            "autopilot": {
                "idle_timeout_seconds": -5,
                "repeat_output_threshold": -1,
                "repeat_output_window_seconds": 0,
                "max_consecutive_failures": 25,
                "runner_overrides": {"codex": {"idle_timeout_seconds": True}},
            }
        }
    )
    assert len(errs) >= 5


# ---------------------------------------------------------------------------
# 2. Mid-Turn Idle-Stdout & Repetitive-Output Stall Detector
# ---------------------------------------------------------------------------


def test_watchdog_idle_stdout_stall_and_worktree_mtime_crosscheck(tmp_path: Path) -> None:
    work_dir = tmp_path / "wt"
    work_dir.mkdir(parents=True)

    # 1. Silent hung subprocess halts early with idle_stdout_stall (well before 10s wall timeout).
    res_idle = watchdog.run_with_watchdog(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        cwd=work_dir,
        timeout_seconds=10.0,
        grace_seconds=0.1,
        idle_timeout_seconds=1.2,
        repeat_output_threshold=0,
        poll_interval=0.05,
    )
    assert res_idle["halted"] is True
    assert res_idle["halt_reason"] == "idle_stdout_stall"
    assert res_idle["elapsed_ms"] < 5000

    # 2. Silent disk-active build (touches files inside work_dir every 0.2s without stdout)
    #    MUST NOT be false-killed by idle_timeout_seconds=1.2 even under Python 3.13 xdist load!
    disk_active_code = (
        "import pathlib, time; "
        "[ (pathlib.Path(f'artifact_{i}.tmp').write_text(str(i), encoding='utf-8'), time.sleep(0.2)) for i in range(6) ]"
    )
    res_active = watchdog.run_with_watchdog(
        [sys.executable, "-c", disk_active_code],
        cwd=work_dir,
        timeout_seconds=8.0,
        grace_seconds=0.1,
        idle_timeout_seconds=1.2,
        repeat_output_threshold=0,
        poll_interval=0.05,
    )
    assert res_active["halted"] is False
    assert res_active["exit_code"] == 0
    assert res_active["halt_reason"] == ""

    # 3. idle_timeout_seconds=0 disables idle detection cleanly.
    res_disabled = watchdog.run_with_watchdog(
        [sys.executable, "-c", "import time; time.sleep(0.45); print('done', flush=True)"],
        cwd=work_dir,
        timeout_seconds=5.0,
        grace_seconds=0.1,
        idle_timeout_seconds=0.0,
        repeat_output_threshold=0,
        poll_interval=0.02,
    )
    assert res_disabled["halted"] is False
    assert res_disabled["exit_code"] == 0


def test_watchdog_repetitive_output_spinner_loop_halted_early(tmp_path: Path) -> None:
    work_dir = tmp_path / "wt_rep"
    work_dir.mkdir(parents=True)

    spinner_code = (
        "import time; "
        "glyphs = ['⠋', '⠙', '⠹', '⠸']; "
        "[ (print(f'{glyphs[i % 4]} [2026-12-13T20:00:{i%60:02d}Z] Waiting for upstream lock...', flush=True), time.sleep(0.01)) for i in range(40) ]; "
        "time.sleep(10)"
    )
    res_rep = watchdog.run_with_watchdog(
        [sys.executable, "-c", spinner_code],
        cwd=work_dir,
        timeout_seconds=10.0,
        grace_seconds=0.1,
        idle_timeout_seconds=0.0,
        repeat_output_threshold=12,
        repeat_output_window_seconds=60.0,
        poll_interval=0.01,
    )
    assert res_rep["halted"] is True
    assert res_rep["halt_reason"] == "repetitive_output_loop"
    assert res_rep["elapsed_ms"] < 3000
    assert "waiting for upstream lock" in str(res_rep.get("repetitive_line_sample") or "")


# ---------------------------------------------------------------------------
# 3. Persistent Poison-Card Quarantine, Sibling Continuity & Unquarantine CLI
# ---------------------------------------------------------------------------


def test_persistent_poison_card_quarantine_backoff_sibling_continuity_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(
        tmp_path,
        name="quarantine_repo",
        cards=[
            {"id": "S1-01", "title": "Poison card", "owns": ["src/alpha.py"]},
            {"id": "S1-02", "title": "Healthy sibling", "owns": ["src/beta.py"]},
        ],
        autopilot_extra={"max_consecutive_failures": 5},
    )

    # S1-01 hangs silently (idle_stdout_stall -> failure), S1-02 succeeds cleanly.
    runner_code = (
        "import pathlib, sys, time; "
        "p = sys.stdin.read(); "
        "sec = p.split('Active Card', 1)[-1].split('## ', 1)[0]; "
        "time.sleep(5) if 'S1-01' in sec else pathlib.Path('src/beta.py').write_text('VAL = 2\\n', encoding='utf-8')"
    )
    _write_local_runner(
        repo,
        "stall-alpha",
        runner_code,
        timeout_seconds=10.0,
        idle_timeout_seconds=1.0,
        repeat_output_threshold=0,
    )

    # Invocation 1: S1-01 fails with idle_stdout_stall -> quarantined for 15m (900s).
    r1 = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        max_workers=1,
        runner_name="stall-alpha",
        profile_name="engineer",
        grace_seconds=0.1,
    )
    assert r1["ok"] is False
    assert r1["dispatched"][0]["card_id"] == "S1-01"
    assert r1["dispatched"][0]["reason"] == "idle_stdout_stall"
    q_path = cns_autopilot_kernel.card_quarantine_path(repo)
    assert q_path.is_file()
    assert stat.S_IMODE(q_path.stat().st_mode) == 0o600
    q_doc = cns_autopilot_kernel.load_card_quarantine(repo)
    q_entry = q_doc["cards"]["EPIC_001_ESC/S1-01"]
    assert q_entry["failure_count"] == 1
    assert q_entry["tier"] == "cooldown_15m"
    assert q_entry["quarantine_until_human"] is False

    # Invocation 2 (next cron tick while S1-01 in 15m cooldown):
    # S1-01 is auto-skipped in _select_ready_candidates() and healthy sibling S1-02 succeeds!
    r2 = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        max_workers=1,
        runner_name="stall-alpha",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('verify pass')"],
        cross_model_verifier=lambda _c: {"passed": True, "reason": "ok"},
        grace_seconds=0.1,
    )
    assert r2["ok"] is True
    assert [d["card_id"] for d in r2["dispatched"]] == ["S1-02"]
    assert r2["dispatched"][0]["phase"] == "DONE"

    # Explicit --card S1-01 during cooldown is allowed with clear diagnostic; failing again escalates 15m -> 60m -> quarantine_until_human
    r_bypass = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        card_id="S1-01",
        max_workers=1,
        runner_name="stall-alpha",
        profile_name="engineer",
        grace_seconds=0.1,
    )
    assert r_bypass["ok"] is False
    assert r_bypass["quarantine_diagnostics"][0]["status"] == "cooldown_bypassed_by_explicit_card"
    q_entry2 = cns_autopilot_kernel.load_card_quarantine(repo)["cards"]["EPIC_001_ESC/S1-01"]
    assert q_entry2["failure_count"] == 2
    assert q_entry2["tier"] == "cooldown_60m"
    assert q_entry2["quarantine_until_human"] is False

    # Simulate 60m+ cooldown expiring on cron tick (so 3600s cyclic window also expired) -> 3rd failure locks into quarantine_until_human!
    raw_q = json.loads(q_path.read_text(encoding="utf-8"))
    raw_q["cards"]["EPIC_001_ESC/S1-01"]["cooldown_until_ts"] = time.time() - 10.0
    q_path.write_text(json.dumps(raw_q, indent=2), encoding="utf-8")
    j_path = cns_autopilot_kernel.autopilot_journal_path(repo)
    if j_path.is_file():
        j_doc = json.loads(j_path.read_text(encoding="utf-8"))
        for je in (j_doc.get("entries") or {}).values():
            if isinstance(je, dict):
                je["created_at"] = "2026-01-01T00:00:00Z"
                je["updated_at"] = "2026-01-01T00:01:00Z"
        j_path.write_text(json.dumps(j_doc, indent=2), encoding="utf-8")

    r3 = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        max_workers=1,
        runner_name="stall-alpha",
        profile_name="engineer",
        grace_seconds=0.1,
    )
    assert r3["ok"] is False
    q_entry3 = cns_autopilot_kernel.load_card_quarantine(repo)["cards"]["EPIC_001_ESC/S1-01"]
    assert q_entry3["failure_count"] == 3
    assert q_entry3["tier"] == "quarantine_until_human"
    assert q_entry3["quarantine_until_human"] is True

    # Even with explicit --card S1-01, quarantine_until_human blocks with deny_card_quarantined
    r_blocked = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        card_id="S1-01",
        max_workers=1,
        runner_name="stall-alpha",
        profile_name="engineer",
        dry_run=True,
    )
    assert r_blocked["gate_allowed"] is False
    assert r_blocked["gate_reason"] == "deny_card_quarantined"

    # site_snapshot and cns autopilot status expose quarantined_cards and consecutive_failures
    snap = autopilot.site_snapshot(repo)
    assert "EPIC_001_ESC/S1-01" in snap["quarantined_cards"]
    assert snap["consecutive_failures"] == 2  # reset on S1-02 win, then 2 failures on S1-01
    assert snap["max_consecutive_failures"] == 5

    # Human CLI `cns autopilot unquarantine` clears quarantine and resets consecutive_failures=0
    rc = epic_mod.main(
        ["autopilot", "unquarantine", "S1-01", "--epic", "EPIC_001_ESC", "--repo", str(repo), "--json"]
    )
    assert rc == 0
    unq_out = json.loads(capsys.readouterr().out)
    assert unq_out["cleared"] == ["EPIC_001_ESC/S1-01"]
    assert unq_out["consecutive_failures"] == 0
    assert cns_autopilot_kernel.list_active_quarantined_cards(repo) == []

    # Verify auto-clear when card file content/mtime changes
    cns_autopilot_kernel.record_card_quarantine_failure(
        repo,
        epic_root=ep_dir,
        epic_id="EPIC_001_ESC",
        card_id="S1-01",
        reason="test_edit_clear",
    )
    assert len(cns_autopilot_kernel.list_active_quarantined_cards(repo)) == 1
    card_md = ep_dir / "_cns" / "work" / "S1-01.md"
    card_md.write_text(card_md.read_text(encoding="utf-8") + "\n<!-- human clarified -->\n", encoding="utf-8")
    is_q_after, _ = cns_autopilot_kernel.check_card_quarantine(
        repo, epic_root=ep_dir, epic_id="EPIC_001_ESC", card_id="S1-01"
    )
    assert is_q_after is False


# ---------------------------------------------------------------------------
# 4. Consecutive Failure Fuse, Tier 3 Hard Halt & 4-Part Stop-and-Ask Handoff
# ---------------------------------------------------------------------------


def test_consecutive_failure_fuse_tier3_halt_and_4part_handoff_all_surfaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(
        tmp_path,
        name="fuse_repo",
        cards=[
            {"id": "S1-01", "title": "Win card", "owns": ["src/alpha.py"]},
            {"id": "S1-02", "title": "Fail 1", "owns": ["src/beta.py"], "depends_on": ["S1-01"]},
            {"id": "S1-03", "title": "Fail 2", "owns": ["src/gamma.py"], "depends_on": ["S1-01"]},
            {"id": "S1-04", "title": "Fail 3", "owns": ["src/delta.py"], "depends_on": ["S1-01"]},
            {"id": "S1-05", "title": "Never reached", "owns": ["src/epsilon.py"], "depends_on": ["S1-04"]},
        ],
        autopilot_extra={"max_consecutive_failures": 3},
    )
    runner_code = (
        "import pathlib, sys; "
        "p = sys.stdin.read(); "
        "sec = p.split('Active Card', 1)[-1].split('## ', 1)[0]; "
        "pathlib.Path('src/alpha.py').write_text('WIN = 1\\n') if 'S1-01' in sec else sys.exit(2)"
    )
    _write_local_runner(repo, "fuse-runner", runner_code)

    mw = autopilot.dispatch_multi_wave(
        repo,
        epic_path=ep_dir,
        max_waves=6,
        max_workers=1,
        runner_name="fuse-runner",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('ok')"],
        cross_model_verifier=lambda _c: {"passed": True, "reason": "ok"},
        grace_seconds=0.1,
    )
    assert mw["tier3_halt_reason"] == "consecutive_epic_failures_exceeded"
    # Wave 1: S1-01 wins; Waves 2..4: S1-02, S1-03, S1-04 fail -> trips fuse at 3 -> S1-05 never dispatched!
    assert mw["waves_executed"] == 4
    assert mw["total_dispatched"] == 4

    fuse_path = cns_autopilot_kernel.autopilot_fuse_state_path(repo)
    assert fuse_path.is_file()
    assert stat.S_IMODE(fuse_path.stat().st_mode) == 0o600
    fuse = cns_autopilot_kernel.load_autopilot_fuse_state(repo)
    assert fuse["consecutive_failures"] == 3
    assert fuse["tripped"] is True

    # Verify 4-part Stop-and-Ask Handoff on ALL 4 surfaces:
    # 1. .cns-local/autopilot_status_log.jsonl
    rep = cns_autopilot_kernel.build_autopilot_status_report(repo, since="24h")
    assert rep["state"] == "stopped_breaker"
    assert rep["escalation_tier"] == 3
    assert rep["why_stopped"]["code"] == "consecutive_epic_failures_exceeded"
    assert "EPIC_001_ESC/S1-01" in rep["what_succeeded"]
    assert rep["question_for_human"]
    assert "cns autopilot unquarantine" in rep["resume_command"]

    # 2. .cns-local/AUTOPILOT_STATUS.md
    status_md = cns_autopilot_kernel.autopilot_status_md_path(repo).read_text(encoding="utf-8")
    assert "consecutive_epic_failures_exceeded" in status_md
    assert "EPIC_001_ESC/S1-01" in status_md
    assert "cns autopilot unquarantine" in status_md

    # 3. .cns-board/ escalation post
    board_msgs = cns_board.read_messages(repo, limit=20)
    assert any(
        m.get("kind") == "escalation" and "consecutive_epic_failures_exceeded" in str(m.get("message") or "")
        for m in board_msgs
    )

    # 4. _cns/OWNER_INBOX.md
    inbox_entries = epic_mod.load_owner_inbox(epic_mod.load_epic(ep_dir))
    assert any(
        e.get("kind") == "escalation"
        and "consecutive_epic_failures_exceeded" in str(e.get("message") or "")
        and "EPIC_001_ESC/S1-01" in str(e.get("message") or "")
        and "cns autopilot unquarantine" in str(e.get("message") or "")
        for e in inbox_entries
    )

    # Subsequent dispatch stays blocked until human clears fuse
    blocked_next = autopilot.dispatch_epic(repo, epic_path=ep_dir, dry_run=True)
    assert blocked_next["gate_allowed"] is False
    assert blocked_next["gate_reason"] == "deny_consecutive_epic_failures_exceeded"

    # kill-switch clear also resets consecutive failure fuse!
    rc_ks = epic_mod.main(["kill-switch", "clear", "--repo", str(repo), "--actor", "human", "--json"])
    assert rc_ks == 0
    assert cns_autopilot_kernel.load_autopilot_fuse_state(repo)["consecutive_failures"] == 0


def test_tier1_amber_downshift_and_tier3_emergency_pgid_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(
        tmp_path,
        name="tier1_tier3_repo",
        cards=[
            {"id": "S1-01", "title": "Amber card", "owns": ["src/alpha.py"]},
            {"id": "S1-02", "title": "Second card", "owns": ["src/beta.py"]},
        ],
    )
    # Seed spend into amber band (70% of $10 = $7.00) -> Tier 1 downshift max_workers=1
    cns_device.record_usage_event(repo, kind="llm_call", cost_usd=7.0)
    _write_local_runner(
        repo,
        "ok-amber",
        "import pathlib; pathlib.Path('src/alpha.py').write_text('A = 2\\n')",
    )
    res_amber = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        max_workers=2,
        budget_cap_usd=10.0,
        runner_name="ok-amber",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('ok')"],
        cross_model_verifier=lambda _c: {"passed": True, "reason": "ok"},
    )
    assert res_amber["ok"] is True
    assert res_amber["clamped_max_workers"] == 1
    assert res_amber["budget"]["spend_band"] == "amber"
    assert res_amber["dispatched"][0]["escalation_tier"] == 1

    # Spawn a detached managed worker process and confirm Tier 3 halt terminates its PGID!
    sleeper = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
    )
    try:
        sp_pgid = os.getpgid(sleeper.pid)
        cns_board.record_presence(
            repo,
            agent="autopilot-worker-orphan",
            status="active",
            role="worker",
            pid=sleeper.pid,
            pgid=sp_pgid,
            managed_by_autopilot=True,
        )
        halt_info = autopilot._emergency_halt_active_workers_and_rewind(repo, grace_seconds=0.2)
        assert sleeper.pid in halt_info["terminated_pids"]
        sleeper.wait(timeout=3.0)
    finally:
        if sleeper.poll() is None:
            sleeper.kill()
            sleeper.wait(timeout=2.0)


# ---------------------------------------------------------------------------
# 5. Session Caps & Real Runner Cost Parsing
# ---------------------------------------------------------------------------


def test_parse_runner_cost_usd_and_rejects_bogus_values() -> None:
    assert runners.parse_runner_cost_usd('{"total_cost_usd": 0.42}', "") == pytest.approx(0.42)
    assert runners.parse_runner_cost_usd("", '{"usage": {"cost_usd": 1.25}}') == pytest.approx(1.25)
    assert runners.parse_runner_cost_usd(
        '{"type": "step", "cost_usd": 0.1}\n{"type": "result", "total_cost_usd": 0.85}\n', ""
    ) == pytest.approx(0.85)
    assert runners.parse_runner_cost_usd("Done!\ncost_usd=0.33\n", "") == pytest.approx(0.33)
    assert runners.parse_runner_cost_usd("Total cost: $1.75\n", "") == pytest.approx(1.75)

    # Bogus / negative / NaN / Inf / huge values MUST be rejected
    assert runners.parse_runner_cost_usd('{"total_cost_usd": -5.0}', "") is None
    assert runners.parse_runner_cost_usd("cost_usd=-0.50", "") is None
    assert runners.parse_runner_cost_usd("cost_usd=NaN", "") is None
    assert runners.parse_runner_cost_usd("cost_usd=inf", "") is None
    assert runners.parse_runner_cost_usd("cost_usd=99999999.0", "") is None
    assert runners.parse_runner_cost_usd("normal log output without cost", "") is None


def test_session_caps_and_real_parsed_cost_wired_into_ledger_and_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(
        tmp_path,
        name="session_caps_repo",
        cards=[
            {"id": "S1-01", "title": "Card 1", "owns": ["src/alpha.py"]},
            {"id": "S1-02", "title": "Card 2", "owns": ["src/beta.py"]},
            {"id": "S1-03", "title": "Card 3", "owns": ["src/gamma.py"]},
        ],
    )

    runner_code = (
        "import json, pathlib, sys; "
        "p = sys.stdin.read(); "
        "sec = p.split('Active Card', 1)[-1].split('## ', 1)[0]; "
        "f = 'src/alpha.py' if 'S1-01' in sec else ('src/beta.py' if 'S1-02' in sec else 'src/gamma.py'); "
        "pathlib.Path(f).write_text('VAL = 2\\n', encoding='utf-8'); "
        "print(json.dumps({'type': 'result', 'total_cost_usd': 0.37}))"
    )
    _write_local_runner(repo, "cost-runner", runner_code)

    # 1. --max-cost-usd 0.35 allows Wave 1 ($0.37 parsed) then halts BEFORE Wave 2 reservation!
    mw_cost = autopilot.dispatch_multi_wave(
        repo,
        epic_path=ep_dir,
        max_waves=3,
        max_workers=1,
        max_cost_usd=0.35,
        runner_name="cost-runner",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('ok')"],
        cross_model_verifier=lambda _c: {"passed": True, "reason": "ok"},
    )
    assert mw_cost["waves_executed"] == 1
    assert mw_cost["total_dispatched"] == 1
    assert mw_cost["tier3_halt_reason"] == "session_max_cost_usd_reached"
    assert mw_cost["session"]["session_cost_usd"] == pytest.approx(0.37)

    # Verify real parsed cost fed ResultsLedger and budget_reservations (explicit, not 0.0 / 0.50 floor)
    ledger = cns_autopilot_kernel.ResultsLedger(repo)
    entries = ledger.list_entries()
    assert len(entries) == 1
    assert entries[0]["cost_usd"] == pytest.approx(0.37)
    res_doc = cns_autopilot_kernel.load_budget_reservations(repo)
    recs = list((res_doc.get("reservations") or {}).values())
    assert len(recs) == 1
    assert recs[0]["actual_usd"] == pytest.approx(0.37)

    rep_cost = cns_autopilot_kernel.build_autopilot_status_report(repo, since="24h")
    assert rep_cost["state"] == "paused_awaiting_human"
    assert rep_cost["why_stopped"]["code"] == "session_max_cost_usd_reached"
    assert "EPIC_001_ESC/S1-01" in rep_cost["what_succeeded"]
    assert rep_cost["resume_command"]

    # 2. --max-cards 1 via CLI `cns dispatch` dispatches only 1 remaining card (S1-02) and halts before S1-03!
    rc_cli = epic_mod.main(
        [
            "dispatch",
            "--repo",
            str(repo),
            "--epic",
            str(ep_dir),
            "--multi-wave",
            "--max-waves",
            "3",
            "--max-workers",
            "2",
            "--max-cards",
            "1",
            "--runner",
            "cost-runner",
            "--profile",
            "engineer",
            "--verify-cmd",
            f"{sys.executable} -c 'print(1)'",
            "--json",
        ]
    )
    cli_out = json.loads(capsys.readouterr().out)
    assert cli_out["total_dispatched"] == 1
    assert cli_out["tier3_halt_reason"] == "session_max_cards_reached"
    assert rc_cli in (0, 1)

    # 3. Direct --max-wall-minutes=0.0 cap check BEFORE slot reservation
    res_count_before = len((cns_autopilot_kernel.load_budget_reservations(repo).get("reservations") or {}))
    cap_wall = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        max_wall_minutes=0.0,
        runner_name="cost-runner",
        profile_name="engineer",
    )
    assert cap_wall["gate_allowed"] is False
    assert cap_wall["gate_reason"] == "deny_session_max_wall_minutes_reached"
    res_doc_after = cns_autopilot_kernel.load_budget_reservations(repo)
    assert len(res_doc_after.get("reservations") or {}) == res_count_before  # no new reservation created by cap_wall!
