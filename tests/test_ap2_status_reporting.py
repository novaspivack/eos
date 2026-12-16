"""Comprehensive tests for S2-01 Autopilot Periodic Status Reporting, Durable Record, CLI, MCP, and Webhooks."""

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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_mcp  # noqa: E402
import cns_webhooks  # noqa: E402
import epic as epic_mod  # noqa: E402
from modules.autopilot import autopilot, watchdog  # noqa: E402


def _init_git_repo(
    tmp_path: Path,
    *,
    name: str = "ap2_report_repo",
    repo_posture: str = "private_may_publish",
    reporting_cfg: dict[str, Any] | None = None,
    team_cfg: dict[str, Any] | None = None,
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)

    cns_dir = repo / "cns"
    cns_dir.mkdir(exist_ok=True)
    cfg: dict[str, Any] = {
        "modules": ["autopilot"],
        "privacy": {"repo_posture": repo_posture},
        "autopilot": {
            "enabled": True,
            "profile": "engineer",
            "max_workers": 2,
            "require_worktree_isolation": True,
            "reporting": reporting_cfg or {},
        },
    }
    if team_cfg is not None:
        cfg["team"] = team_cfg
    import yaml

    (cns_dir / "cns_repo_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.cns-site/\n", encoding="utf-8")
    (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")

    epic_dir = repo / "specs" / "EPIC_001_REP"
    epic_dir.mkdir(parents=True)
    epic_mod.init_epic(epic_dir, "EPIC_001_REP", "Status Reporting Test Epic", False, "Test scope")
    ep_loaded = epic_mod.load_epic(epic_dir)
    epic_mod.new_card(
        ep_loaded,
        "S1-01",
        "Sample task",
        "S1",
        lane="core",
        owns_paths=["app.py"],
        scope="Update app.py",
        acceptance="Passes test.",
    )

    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo, epic_dir


def _call_mcp_tool(server: cns_mcp.EosMcpServer, name: str, args: dict[str, Any], req_id: int = 1) -> tuple[bool, dict[str, Any]]:
    resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": args},
        }
    )
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res.get("isError", False)), payload


# ---------------------------------------------------------------------------
# 1. Config Validation & Monotonic master_policy.yaml Clamping
# ---------------------------------------------------------------------------


def test_autopilot_reporting_config_validation_and_defaults() -> None:
    def_multi = cns_config.load_autopilot_reporting_config({}, master_policy={})
    assert def_multi == {
        "on_blocker_or_question": True,
        "on_goal_complete": True,
        "on_task_complete": False,
        "schedule": "daily",
        "custom_minutes": None,
        "post_to_board": False,
        "render_tracked_status_md": False,
        "webhook_digest": False,
        "history_limit": 200,
    }

    def_once = cns_config.load_autopilot_reporting_config({}, master_policy={}, once=True)
    assert def_once["schedule"] == "off"

    # Explicit schedule overrides --once default
    exp_once = cns_config.load_autopilot_reporting_config(
        {"autopilot": {"reporting": {"schedule": "hourly"}}},
        master_policy={},
        once=True,
    )
    assert exp_once["schedule"] == "hourly"

    assert cns_config.validate_autopilot_reporting_config({}) == []
    assert cns_config.validate_autopilot_reporting_config(
        {
            "autopilot": {
                "reporting": {
                    "on_blocker_or_question": True,
                    "on_goal_complete": True,
                    "on_task_complete": True,
                    "schedule": "custom_minutes",
                    "custom_minutes": 15,
                    "post_to_board": False,
                    "render_tracked_status_md": True,
                    "webhook_digest": True,
                    "history_limit": 500,
                }
            }
        }
    ) == []

    # Invalid cases
    errs_missing_cm = cns_config.validate_autopilot_reporting_config(
        {"autopilot": {"reporting": {"schedule": "custom_minutes"}}}
    )
    assert any("custom_minutes" in e for e in errs_missing_cm)

    errs_bad = cns_config.validate_autopilot_config(
        {
            "autopilot": {
                "reporting": {
                    "on_blocker_or_question": "yes",
                    "schedule": "every_second",
                    "custom_minutes": 2,
                    "history_limit": 10,
                    "bogus_key": True,
                }
            }
        }
    )
    assert len(errs_bad) >= 5


def test_autopilot_reporting_monotonic_master_policy_clamping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_cfg = {
        "autopilot": {
            "reporting": {
                "on_blocker_or_question": False,
                "on_goal_complete": False,
                "on_task_complete": True,
                "schedule": "custom_minutes",
                "custom_minutes": 10,
                "post_to_board": True,
                "render_tracked_status_md": True,
                "webhook_digest": True,
                "history_limit": 1000,
            }
        }
    }
    strict_mp = {
        "autopilot": {
            "reporting": {
                "on_blocker_or_question": True,
                "on_goal_complete": True,
                "on_task_complete": False,
                "custom_minutes": 45,
                "post_to_board": False,
                "render_tracked_status_md": False,
                "webhook_digest": False,
                "history_limit": 300,
            }
        }
    }
    clamped = cns_config.load_autopilot_reporting_config(repo_cfg, master_policy=strict_mp)
    assert clamped["on_blocker_or_question"] is True
    assert clamped["on_goal_complete"] is True
    assert clamped["on_task_complete"] is False
    assert clamped["custom_minutes"] == 45
    assert clamped["post_to_board"] is False
    assert clamped["render_tracked_status_md"] is False
    assert clamped["webhook_digest"] is False
    assert clamped["history_limit"] == 300

    # Policy trying to loosen custom_minutes downward or enable render_tracked_status_md must NOT loosen
    loose_mp = {
        "autopilot": {
            "reporting": {
                "custom_minutes": 5,
                "render_tracked_status_md": True,
                "webhook_digest": True,
                "on_blocker_or_question": False,
            }
        }
    }
    strict_repo = {
        "autopilot": {
            "reporting": {
                "on_blocker_or_question": True,
                "schedule": "custom_minutes",
                "custom_minutes": 30,
                "render_tracked_status_md": False,
                "webhook_digest": False,
            }
        }
    }
    not_loosened = cns_config.load_autopilot_reporting_config(strict_repo, master_policy=loose_mp)
    assert not_loosened["custom_minutes"] == 30
    assert not_loosened["render_tracked_status_md"] is False
    assert not_loosened["webhook_digest"] is False
    assert not_loosened["on_blocker_or_question"] is True

    # Hourly clamped upward when policy_min_minutes > 60
    hourly_clamped = cns_config.load_autopilot_reporting_config(
        {"autopilot": {"reporting": {"schedule": "hourly"}}},
        master_policy={"autopilot": {"reporting": {"policy_min_minutes": 120}}},
    )
    assert hourly_clamped["schedule"] == "custom_minutes"
    assert hourly_clamped["custom_minutes"] == 120

    # Symlinked master_policy fails closed
    global_home = tmp_path / "global_cns"
    global_home.mkdir()
    outside = tmp_path / "outside.yaml"
    outside.write_text("autopilot: {}\n", encoding="utf-8")
    try:
        (global_home / "master_policy.yaml").symlink_to(outside)
    except OSError:
        pytest.skip("symlinks unavailable")
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(global_home))
    with pytest.raises(cns_config.SwarmCNSConfigError):
        cns_config.load_autopilot_reporting_config(repo_cfg)


# ---------------------------------------------------------------------------
# 2. Durable 0o600 JSONL + FIFO Eviction + Secret Scrubbing + Symlink / Lock Safety
# ---------------------------------------------------------------------------


def test_durable_status_log_0600_fifo_eviction_secret_scrubbing_and_lock_safety(tmp_path: Path) -> None:
    repo, epic_dir = _init_git_repo(tmp_path)
    fake_secret = "sk-proj-" + ("a1b2c3d4" * 4)
    fake_home = "/Users/fakeoperator/secret/worktree"

    # Write 55 entries with history_limit=50 -> FIFO evicts oldest 5
    for idx in range(55):
        cns_autopilot_kernel.append_autopilot_status_entry(
            repo,
            {
                "ts_epoch": 1797177600.0 + idx,
                "trigger": "task_complete",
                "run_id": f"run-{idx}",
                "epic_id": "EPIC_001_REP",
                "state": "running",
                "escalation_tier": 0,
                "runner": "codex",
                "profile": "engineer",
                "why_stopped": {"code": "err", "summary": f"token {fake_secret} in {fake_home}"},
                "question_for_human": f"Check {fake_secret}?",
            },
            history_limit=50,
            epic_root=epic_dir,
        )

    log_path = cns_autopilot_kernel.autopilot_status_log_path(repo)
    md_path = cns_autopilot_kernel.autopilot_status_md_path(repo)
    assert log_path.is_file()
    assert md_path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(log_path.stat().st_mode) == 0o600
        assert stat.S_IMODE(md_path.stat().st_mode) == 0o600

    rows = cns_autopilot_kernel.load_autopilot_status_log(repo, newest_first=False)
    assert len(rows) == 50
    assert rows[0]["seq"] == 6
    assert rows[-1]["seq"] == 55

    raw_log = log_path.read_text(encoding="utf-8")
    raw_md = md_path.read_text(encoding="utf-8")
    assert fake_secret not in raw_log
    assert fake_secret not in raw_md
    assert "/Users/fakeoperator/" not in raw_log
    assert "/Users/fakeoperator/" not in raw_md
    assert "[HOME]/" in raw_log

    # Nested lock acquisition must fail loudly
    with pytest.raises(cns_autopilot_kernel.AutopilotLedgerError, match="Forbidden nested autopilot lock"):
        with cns_autopilot_kernel.autopilot_dispatch_lock(repo):
            with cns_autopilot_kernel.autopilot_status_lock(repo):
                pass

    # Symlinked status log must fail closed
    outside = tmp_path / "outside.jsonl"
    outside.write_text("{}\n", encoding="utf-8")
    log_path.unlink()
    try:
        log_path.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks unavailable")
    with pytest.raises(cns_autopilot_kernel.AutopilotKernelError, match="symlink"):
        cns_autopilot_kernel.load_autopilot_status_log(repo)


# ---------------------------------------------------------------------------
# 3. PRIV-06 Split & Zero OWNER_INBOX_LEAK
# ---------------------------------------------------------------------------


def test_tracked_status_md_priv06_and_zero_owner_inbox_leak(tmp_path: Path) -> None:
    repo, public_epic = _init_git_repo(
        tmp_path,
        name="priv06_repo",
        repo_posture="public",
        reporting_cfg={"render_tracked_status_md": True},
    )
    # Create a gitignored private stream epic
    priv_epic = repo / ".cns-local" / "private" / "EPIC_999_PRV"
    priv_epic.mkdir(parents=True)
    epic_mod.init_epic(priv_epic, "EPIC_999_PRV", "Secret Private Stream", False, "Confidential")

    # 1. Private epic in a public repo must NEVER emit tracked AUTOPILOT_STATUS.md
    cns_autopilot_kernel.append_autopilot_status_entry(
        repo,
        {
            "trigger": "blocker_or_question",
            "epic_id": "EPIC_999_PRV",
            "state": "stopped_breaker",
            "escalation_tier": 3,
            "why_stopped": {"code": "secret_fail", "summary": "Failed inside EPIC_999_PRV"},
            "what_succeeded": ["EPIC_999_PRV/S1-01"],
            "question_for_human": "Check EPIC_999_PRV?",
            "is_private": True,
        },
        render_tracked_status_md=True,
        epic_root=priv_epic,
    )
    assert not (priv_epic / "_cns" / "generated" / "AUTOPILOT_STATUS.md").exists()
    assert not (repo / "_cns" / "generated" / "AUTOPILOT_STATUS.md").exists()

    # 2. Public epic emits PRIV-06-filtered tracked AUTOPILOT_STATUS.md and strips OWNER_INBOX bodies
    cns_autopilot_kernel.append_autopilot_status_entry(
        repo,
        {
            "trigger": "blocker_or_question",
            "epic_id": "EPIC_001_REP",
            "state": "paused_awaiting_human",
            "escalation_tier": 2,
            "why_stopped": {
                "code": "awaiting_inbox",
                "summary": "Blocked by ## OI-20261213-160000-001\n- **message:** TOP SECRET FOUNDER DIRECTIVE and EPIC_999_PRV",
            },
            "what_succeeded": ["EPIC_001_REP/S1-01", "EPIC_999_PRV/S1-02"],
            "question_for_human": "Resolve OI-20261213-160000-001: confidential raw directive text",
            "is_private": False,
        },
        render_tracked_status_md=True,
        epic_root=public_epic,
    )
    tracked_md = public_epic / "_cns" / "generated" / "AUTOPILOT_STATUS.md"
    assert tracked_md.is_file()
    tracked_text = tracked_md.read_text(encoding="utf-8")
    assert "EPIC_001_REP/S1-01" in tracked_text
    assert "EPIC_999_PRV" not in tracked_text
    assert "TOP SECRET FOUNDER DIRECTIVE" not in tracked_text
    assert "confidential raw directive text" not in tracked_text
    assert "- **message:**" not in tracked_text.lower()
    assert "## OI-20261213-160000-001" not in tracked_text


# ---------------------------------------------------------------------------
# 4. Deterministic $0 Triggers (Wave Boundaries + Watchdog Heartbeat + site_snapshot)
# ---------------------------------------------------------------------------


def test_deterministic_zero_token_triggers_wave_and_watchdog_and_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, epic_dir = _init_git_repo(
        tmp_path,
        name="triggers_repo",
        reporting_cfg={
            "on_blocker_or_question": True,
            "on_goal_complete": True,
            "on_task_complete": True,
            "schedule": "custom_minutes",
            "custom_minutes": 5,
            "post_to_board": True,
        },
    )

    # Create a local mock runner that marks card done? No, dry-run or custom-local!
    # First: blocker trigger via kill-switch active on dispatch_epic
    cns_board.trigger_kill_switch(repo, reason="manual_test_stop", actor="human", terminate_processes=False)
    ks_res = autopilot.dispatch_epic(repo, epic_path=epic_dir, dry_run=False, runner_name="dry-run")
    assert ks_res["ok"] is False
    rows = cns_autopilot_kernel.load_autopilot_status_log(repo)
    assert len(rows) == 1
    assert rows[0]["trigger"] == "blocker_or_question"
    assert rows[0]["state"] == "stopped_breaker"
    assert rows[0]["escalation_tier"] == 3
    assert rows[0]["why_stopped"]["code"] == "deny_kill_switch_active"
    # post_to_board mirrored the digest to .cns-board/
    board_msgs = cns_board.read_messages(repo, limit=10)
    assert any("stopped_breaker" in str(m.get("message") or "") for m in board_msgs)

    # Clear kill switch & resume board
    cns_board.clear_kill_switch(repo, actor="human", unpause_board=True)

    # Watchdog wall-clock interval check:
    # Seed a log entry 10 seconds ago -> interval 300s NOT elapsed -> watchdog must NOT emit
    cns_autopilot_kernel.append_autopilot_status_entry(
        repo,
        {
            "ts_epoch": time.time() - 10.0,
            "trigger": "task_complete",
            "epic_id": "EPIC_001_REP",
            "state": "running",
        },
    )
    count_before = len(cns_autopilot_kernel.load_autopilot_status_log(repo))
    hb_calls: list[int] = []
    watchdog.run_with_watchdog(
        [sys.executable, "-c", "import time; time.sleep(0.25)"],
        cwd=repo,
        timeout_seconds=5.0,
        repo_root=repo,
        heartbeat_fn=lambda: hb_calls.append(1),
        heartbeat_interval=0.08,
    )
    assert len(hb_calls) >= 1
    assert len(cns_autopilot_kernel.load_autopilot_status_log(repo)) == count_before

    # Now rewrite log entry timestamp to 400s ago -> interval 300s ELAPSED -> watchdog emits "scheduled"
    log_path = cns_autopilot_kernel.autopilot_status_log_path(repo)
    old_rows = cns_autopilot_kernel.load_autopilot_status_log(repo, newest_first=False)
    for r in old_rows:
        r["ts_epoch"] = time.time() - 400.0
    log_path.write_text("".join(json.dumps(r) + "\n" for r in old_rows), encoding="utf-8")

    watchdog.run_with_watchdog(
        [sys.executable, "-c", "import time; time.sleep(0.25)"],
        cwd=repo,
        timeout_seconds=5.0,
        repo_root=repo,
        heartbeat_fn=lambda: hb_calls.append(2),
        heartbeat_interval=0.08,
    )
    rows_after_wd = cns_autopilot_kernel.load_autopilot_status_log(repo)
    assert len(rows_after_wd) == count_before + 1
    assert rows_after_wd[0]["trigger"] == "scheduled"

    # Goal-complete trigger when all cards in epic are done
    ep_obj = epic_mod.load_epic(epic_dir)
    cns_board.release_lock_check = None  # no-op sanity
    card_file = epic_dir / "_cns" / "work" / "S1-01.md"
    card_file.write_text(card_file.read_text(encoding="utf-8").replace("status: todo", "status: done"), encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "mark done"], cwd=repo, check=True)

    mw_res = autopilot.dispatch_multi_wave(repo, epic_path=epic_dir, max_waves=1, dry_run=False, runner_name="dry-run")
    assert mw_res["waves_executed"] == 1
    rows_goal = cns_autopilot_kernel.load_autopilot_status_log(repo)
    assert rows_goal[0]["trigger"] == "goal_complete"
    assert rows_goal[0]["state"] == "completed"

    # site_snapshot exposes reporting summary cleanly (and redacts when exclude_private=True)
    snap_full = autopilot.site_snapshot(repo, exclude_private=False)
    assert snap_full["reporting"]["ok"] is True
    assert snap_full["reporting"]["state"] == "completed"
    assert snap_full["reporting"]["config"]["schedule"] == "custom_minutes"

    snap_priv = autopilot.site_snapshot(repo, exclude_private=True)
    assert snap_priv["reporting"]["exclude_private"] is True
    assert snap_priv["reporting"]["redacted"] is True
    assert snap_priv["reporting"]["status_md_path"] == "<local-only>"


# ---------------------------------------------------------------------------
# 5. CLI (cns autopilot report), Webhook Bridge & Zero-Network AST Check
# ---------------------------------------------------------------------------


def test_cli_autopilot_report_and_webhook_digest_bridge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, epic_dir = _init_git_repo(
        tmp_path,
        name="cli_report_repo",
        reporting_cfg={"webhook_digest": True},
    )
    now = time.time()
    cns_autopilot_kernel.append_autopilot_status_entry(
        repo,
        {
            "ts_epoch": now - 7200.0,  # 2h ago
            "trigger": "task_complete",
            "epic_id": "EPIC_001_REP",
            "state": "running",
            "what_succeeded": ["EPIC_001_REP/S1-00"],
        },
    )
    cns_autopilot_kernel.append_autopilot_status_entry(
        repo,
        {
            "ts_epoch": now - 30.0,  # 30s ago
            "trigger": "blocker_or_question",
            "epic_id": "EPIC_001_REP",
            "state": "stopped_breaker",
            "escalation_tier": 3,
            "why_stopped": {"code": "consecutive_failures", "summary": "3 failures"},
            "what_succeeded": ["EPIC_001_REP/S1-01"],
            "question_for_human": "Fix dependency and resume?",
            "resume_command": "cns dispatch --epic EPIC_001_REP --multi-wave",
        },
    )

    assert "autopilot_status_digest" in cns_webhooks.SUPPORTED_EVENTS

    dispatched_webhooks: list[tuple[str, dict[str, Any]]] = []

    def _fake_dispatch_event(repo_root: Any, event: str, payload: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        dispatched_webhooks.append((event, dict(payload or kwargs.get("metadata") or {})))
        return {"ok": True, "enabled": True, "event": event, "dispatched": 1, "dry_run": False, "results": []}

    monkeypatch.setattr(cns_webhooks, "dispatch_event", _fake_dispatch_event)

    # --since 1h filters out the 2h-old entry, exit 0 even when stopped_breaker
    rc = epic_mod.main(
        [
            "autopilot",
            "report",
            "--repo",
            str(repo),
            "--since",
            "1h",
            "--history",
            "5",
            "--post-status-to-board",
            "--json",
        ]
    )
    assert rc == 0
    out_json = json.loads(capsys.readouterr().out)
    assert out_json["ok"] is True
    assert out_json["state"] == "stopped_breaker"
    assert out_json["escalation_tier"] == 3
    assert len(out_json["history"]) == 1
    assert out_json["history"][0]["trigger"] == "blocker_or_question"
    assert "board_post" in out_json
    assert len(dispatched_webhooks) == 1
    assert dispatched_webhooks[0][0] == "autopilot_status_digest"
    assert dispatched_webhooks[0][1]["exclude_private"] is True

    # Corrupted storage returns exit code 1
    log_path = cns_autopilot_kernel.autopilot_status_log_path(repo)
    log_path.write_text("{not-valid-json\n", encoding="utf-8")
    rc_bad = epic_mod.main(["autopilot", "report", "--repo", str(repo), "--json"])
    assert rc_bad == 1

    # Verify modules/autopilot/ maintains 100% zero-network AST boundary (no cns_webhooks/urllib/http/socket/requests)
    import ast

    banned = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "cns_webhooks"}
    for py_f in sorted((ROOT / "modules" / "autopilot").rglob("*.py")):
        tree = ast.parse(py_f.read_text(encoding="utf-8"), str(py_f))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in banned
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in banned


# ---------------------------------------------------------------------------
# 6. MCP Tool (cns_autopilot_report) Profiles, Contract, Privacy & Multi-User Fencing
# ---------------------------------------------------------------------------


def test_mcp_cns_autopilot_report_profiles_contract_privacy_and_fencing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, _ = _init_git_repo(tmp_path, name="mcp_report_repo")

    # Private epic + public epic entries
    priv_ep = repo / ".cns-local" / "private" / "EPIC_999_PRV"
    priv_ep.mkdir(parents=True)
    epic_mod.init_epic(priv_ep, "EPIC_999_PRV", "Private Epic", False, "Private")

    cns_autopilot_kernel.append_autopilot_status_entry(
        repo,
        {
            "trigger": "blocker_or_question",
            "epic_id": "EPIC_001_REP",
            "state": "stopped_breaker",
            "escalation_tier": 3,
            "runner": "peer-bot",
            "why_stopped": {"code": "breaker_x", "summary": "Failed in EPIC_001_REP"},
            "what_succeeded": ["EPIC_001_REP/S1-01"],
            "blockers": [{"card_uid": "EPIC_001_REP/S1-02", "kind": "quarantined_card", "reason": "repeat_sig"}],
            "question_for_human": "Unquarantine S1-02?",
            "resume_command": "cns dispatch --epic EPIC_001_REP --multi-wave",
            "is_private": False,
        },
    )
    cns_autopilot_kernel.append_autopilot_status_entry(
        repo,
        {
            "trigger": "task_complete",
            "epic_id": "EPIC_999_PRV",
            "state": "running",
            "what_succeeded": ["EPIC_999_PRV/S1-01"],
            "question_for_human": "Secret private question",
            "is_private": True,
        },
    )

    # Profile matrix checks
    assert "cns_autopilot_report" not in cns_mcp.CORE_PROFILE_TOOLS
    assert len(cns_mcp.CORE_PROFILE_TOOLS) == 20
    spec = cns_mcp.TOOL_REGISTRY["cns_autopilot_report"]
    assert spec.tier == "read"
    assert spec.effect_class == "read"
    assert spec.input_schema["additionalProperties"] is False

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")
    ro_names = {t["name"] for t in ro_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
    assert "cns_autopilot_report" in ro_names
    assert len(ro_names) == 43

    # readonly enforces exclude_private=True and filters private records + sanitizes local paths
    is_err, ro_out = _call_mcp_tool(ro_srv, "cns_autopilot_report", {"exclude_private": False})
    assert is_err is False
    expected_keys = {
        "ok",
        "profile",
        "exclude_private",
        "gate_verdict",
        "state",
        "escalation_tier",
        "summary_one_liner",
        "active_run",
        "progress_since_last_report",
        "budget",
        "breakers",
        "blockers",
        "why_stopped",
        "what_succeeded",
        "question_for_human",
        "resume_command",
        "history",
        "status_markdown",
        "status_md_path",
        "log_path",
    }
    assert expected_keys.issubset(set(ro_out.keys()))
    assert ro_out["exclude_private"] is True
    assert ro_out["status_md_path"] == "<local-only>"
    assert ro_out["log_path"] == "<local-only>"
    dumped = json.dumps(ro_out)
    assert "EPIC_999_PRV" not in dumped
    assert "Secret private question" not in dumped

    # additionalProperties: false rejects unknown args
    is_err_bad, _ = _call_mcp_tool(ro_srv, "cns_autopilot_report", {"bogus": 1})
    assert is_err_bad is True

    # owner_readonly with exclude_private=False sees full history
    oro_srv = cns_mcp.EosMcpServer(repo, profile="owner_readonly")
    is_err_oro, oro_out = _call_mcp_tool(oro_srv, "cns_autopilot_report", {"exclude_private": False})
    assert is_err_oro is False
    assert oro_out["exclude_private"] is False
    assert len(oro_out["history"]) == 2

    # multi_user mode forces exclude_private=True and fences peer content with <untrusted_peer_content>
    import yaml

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_data["team"] = {"mode": "multi_user", "members": [{"handle": "alice", "role": "owner"}]}
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    mu_srv = cns_mcp.EosMcpServer(repo, profile="cos")
    is_err_mu, mu_out = _call_mcp_tool(mu_srv, "cns_autopilot_report", {"exclude_private": False})
    assert is_err_mu is False
    assert mu_out["exclude_private"] is True
    assert mu_out["peer_cannot_authorize_execution"] is True
    assert "<untrusted_peer_content" in str(mu_out["question_for_human"])
    assert "<untrusted_peer_content" in str(mu_out["why_stopped"]["summary"])
    assert "<untrusted_peer_content" in str(mu_out["blockers"][0]["reason"])


def test_task_complete_trigger_dispatch_webhook_bridge_and_multi_user_board_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    global_home = tmp_path / "global_cns"
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(global_home))
    monkeypatch.setenv("PYTHONPATH", f"{ROOT}{os.pathsep}{FRAMEWORK}")

    repo, epic_dir = _init_git_repo(
        tmp_path,
        name="task_complete_repo",
        reporting_cfg={
            "on_task_complete": True,
            "on_goal_complete": True,
            "webhook_digest": True,
        },
    )

    # Custom local runner that cleanly exits 0 without touching protected paths
    prof_dir = global_home / "autopilot_profiles"
    prof_dir.mkdir(parents=True, exist_ok=True)
    runners_json = prof_dir / "runners.json"
    runners_json.write_text(
        json.dumps({"runners": {"custom-local": {"command": [sys.executable, "-c", "print('ok')"]}}}),
        encoding="utf-8",
    )
    os.chmod(runners_json, 0o600)

    dispatched_wh: list[tuple[str, dict[str, Any]]] = []

    def _fake_wh(repo_root: Any, event: str, payload: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        dispatched_wh.append((event, dict(payload or kwargs.get("metadata") or {})))
        return {"ok": True, "enabled": True, "event": event, "dispatched": 1, "dry_run": False, "results": []}

    monkeypatch.setattr(cns_webhooks, "dispatch_event", _fake_wh)

    # Run `cns dispatch` CLI wrapper -> triggers on_task_complete + webhook_digest in CLI layer
    rc = epic_mod.main(
        [
            "dispatch",
            "--repo",
            str(repo),
            "--epic",
            str(epic_dir),
            "--runner",
            "custom-local",
            "--profile",
            "engineer",
        ]
    )
    assert rc == 0
    rows = cns_autopilot_kernel.load_autopilot_status_log(repo)
    assert any(r["trigger"] == "task_complete" and "EPIC_001_REP/S1-01" in (r.get("what_succeeded") or []) for r in rows)
    assert len(dispatched_wh) == 1
    assert dispatched_wh[0][0] == "autopilot_status_digest"
    assert dispatched_wh[0][1]["exclude_private"] is True

    # multi_user --post-status-to-board without --exclude-private on private epic without local_self refuses (exit 1)
    priv_ep = repo / ".cns-local" / "private" / "EPIC_999_PRV"
    priv_ep.mkdir(parents=True)
    epic_mod.init_epic(priv_ep, "EPIC_999_PRV", "Private Stream", False, "Private")
    import yaml

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_data["team"] = {"mode": "multi_user", "members": [{"handle": "alice", "role": "owner"}]}
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    monkeypatch.delenv("CNS_ACTOR", raising=False)
    monkeypatch.delenv("USER", raising=False)

    rc_refuse = epic_mod.main(
        [
            "autopilot",
            "report",
            "--repo",
            str(repo),
            "--epic",
            "EPIC_999_PRV",
            "--post-status-to-board",
        ]
    )
    assert rc_refuse == 1

