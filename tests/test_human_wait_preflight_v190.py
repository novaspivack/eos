"""Tests for EOS v1.9.0 Human-in-the-Loop Wait, Wall-Clock Pause, Reminder & Preflight (S3-02d)."""

from __future__ import annotations

import ast
import concurrent.futures
import itertools
import json
import os
import stat
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_human_wait as hw  # noqa: E402


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "eos").mkdir(parents=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        "repo_id: test-human-wait-repo\n", encoding="utf-8"
    )
    return repo


# ---------------------------------------------------------------------------
# 1. Exhaustive Pure Finite Gates (160 + 48 states)
# ---------------------------------------------------------------------------


def test_evaluate_human_wait_gate_exhaustive_160_states() -> None:
    observed_states = 0
    for action, valid_kind, waiting, is_human, reminded, elapsed in itertools.product(
        hw.VALID_HUMAN_WAIT_GATE_ACTIONS,
        (False, True),
        (False, True),
        (False, True),
        (False, True),
        (False, True),
    ):
        observed_states += 1
        dec = hw.evaluate_human_wait_gate(
            action,
            valid_kind,
            waiting,
            is_human,
            reminded,
            elapsed,
        )
        assert dec in hw.HUMAN_WAIT_GATE_DECISIONS

        if action == "enter_wait":
            expected = "allow_enter_human_wait" if valid_kind else "deny_invalid_awaiting_kind"
        elif action == "reclaim_check":
            expected = "exempt_from_stale_reclaim" if waiting else "normal_reclaim_eligible"
        elif action == "wall_budget_check":
            expected = "pause_wall_clock" if waiting else "count_wall_clock"
        elif action == "send_reminder":
            expected = "send_single_reminder" if (waiting and elapsed and not reminded) else "skip_reminder"
        else:
            assert action == "resume_wait"
            expected = (
                "allow_human_resume"
                if (waiting and is_human)
                else "deny_resume_requires_human_and_active_wait"
            )
        assert dec == expected

    assert observed_states == 160

    with pytest.raises(ValueError, match="Invalid human-wait gate action"):
        hw.evaluate_human_wait_gate("unknown_action", True, True, True, False, True)


def test_evaluate_capability_preflight_gate_exhaustive_48_states() -> None:
    observed_states = 0
    for env_kind, browser, keychain, login, gui in itertools.product(
        hw.VALID_EXECUTION_ENVS,
        (False, True),
        (False, True),
        (False, True),
        (False, True),
    ):
        observed_states += 1
        dec = hw.evaluate_capability_preflight_gate(env_kind, browser, keychain, login, gui)
        assert dec in hw.CAPABILITY_PREFLIGHT_GATE_DECISIONS

        needs_any_desktop = browser or keychain or login or gui
        if env_kind == "local_ide":
            assert dec == "allow_preflight"
        elif needs_any_desktop:
            assert dec == "fail_fast_missing_desktop_capability"
        else:
            assert dec == "allow_preflight"

    assert observed_states == 48

    with pytest.raises(ValueError, match="Invalid execution env_kind"):
        hw.evaluate_capability_preflight_gate("remote_unknown", False, False, False, False)


# ---------------------------------------------------------------------------
# 2. Enter / Resume Lifecycle, Owner Inbox & Webhook Payloads
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("awaiting_kind", hw.VALID_AWAITING_KINDS)
def test_request_and_human_resume_lifecycle(tmp_path: Path, awaiting_kind: str) -> None:
    repo = _make_repo(tmp_path)
    t0 = 1_765_000_000.0

    entered = hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind=awaiting_kind,
        reason="Approve macOS Keychain prompt for integration test",
        actor="worker-1",
        reminder_threshold_minutes=15,
        now_ts=t0,
    )
    assert entered["ok"] is True
    assert entered["gate_decision"] == "allow_enter_human_wait"
    assert entered["status"] == "waiting_for_human"
    assert entered["card_status"] == "blocked"
    assert entered["awaiting"] == "owner"
    assert entered["awaiting_kind"] == awaiting_kind
    assert entered["human_wait_paused"] is True
    assert entered["already_waiting"] is False
    assert entered["episode"] == 1

    # Card updates & inbox/webhook payloads
    assert entered["card_updates"]["status"] == "blocked"
    assert entered["card_updates"]["awaiting"] == "owner"
    assert entered["card_updates"]["awaiting_kind"] == awaiting_kind
    assert entered["card_updates"]["human_wait_paused"] is True
    assert "## OI-" in entered["owner_inbox_block"]
    assert f"**Awaiting Kind:** {awaiting_kind}" in entered["owner_inbox_block"]
    assert entered["webhook_event"] == "human_permission_required"
    wh = entered["webhook_payload"]
    assert wh["event"] == "human_permission_required"
    assert wh["repo_id"] == "test-human-wait-repo"
    assert wh["epic"] == "EPIC_030_V19"
    assert wh["card"] == "S3-02d"
    assert wh["metadata"]["human_wait_paused"] is True
    assert wh["metadata"]["awaiting_kind"] == awaiting_kind

    active = hw.list_active_human_waits(repo)
    assert len(active) == 1
    assert active[0]["card_id"] == "S3-02d"
    assert active[0]["awaiting_kind"] == awaiting_kind

    # Repeated request while active preserves started_at_ts and does not reset episode
    reentered = hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind=awaiting_kind,
        reason="Still waiting for human approval",
        actor="worker-1",
        now_ts=t0 + 120.0,
    )
    assert reentered["already_waiting"] is True
    assert reentered["started_at_ts"] == pytest.approx(t0)
    assert reentered["episode"] == 1

    # Human resumes after 12 minutes (720 seconds)
    resumed = hw.resume_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        actor="human",
        note="Granted keychain access",
        now_ts=t0 + 720.0,
    )
    assert resumed["ok"] is True
    assert resumed["gate_decision"] == "allow_human_resume"
    assert resumed["status"] == "resumed"
    assert resumed["card_status"] == "todo"
    assert resumed["human_wait_paused"] is False
    assert resumed["episode_paused_seconds"] == pytest.approx(720.0)
    assert resumed["paused_wall_seconds"] == pytest.approx(720.0)
    assert resumed["paused_wall_minutes"] == pytest.approx(12.0)
    assert resumed["card_updates"]["human_wait_paused"] is False
    assert resumed["card_updates"]["awaiting"] is None
    assert resumed["webhook_event"] == "resumed"
    assert hw.list_active_human_waits(repo) == []


def test_request_human_wait_rejects_invalid_inputs(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    with pytest.raises(hw.HumanWaitValidationError, match="Invalid awaiting_kind"):
        hw.request_human_wait(
            repo,
            "EPIC_030_V19",
            "S3-02d",
            awaiting_kind="invalid_kind",
            reason="Need help",
        )
    with pytest.raises(hw.HumanWaitValidationError, match="reason must not be empty"):
        hw.request_human_wait(
            repo,
            "EPIC_030_V19",
            "S3-02d",
            awaiting_kind="permission",
            reason="   \n  ",
        )
    with pytest.raises(hw.HumanWaitValidationError, match="non-empty string"):
        hw.request_human_wait(
            repo,
            "",
            "S3-02d",
            awaiting_kind="permission",
            reason="Need permission",
        )


@pytest.mark.parametrize("bad_actor", ["agent", "worker-1", "coordinator", "mcp", ""])
def test_resume_human_wait_refuses_non_human_actors(tmp_path: Path, bad_actor: str) -> None:
    repo = _make_repo(tmp_path)
    t0 = 1_765_000_000.0
    hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="login",
        reason="Sign into GitHub in desktop browser",
        now_ts=t0,
    )

    with pytest.raises(hw.HumanWaitPermissionError, match="Only a human owner"):
        hw.resume_human_wait(repo, "EPIC_030_V19", "S3-02d", actor=bad_actor, now_ts=t0 + 60.0)

    # Wait remains active and unresumed
    active = hw.list_active_human_waits(repo)
    assert len(active) == 1
    assert active[0]["active"] is True


def test_resume_human_wait_rejects_non_waiting_card(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    with pytest.raises(hw.HumanWaitStateError, match="does not have an active human-wait"):
        hw.resume_human_wait(repo, "EPIC_030_V19", "S3-02d", actor="human")


# ---------------------------------------------------------------------------
# 3. Wall-Clock Pause Subtraction & False-Stall Reclaim Exemption
# ---------------------------------------------------------------------------


def test_wall_clock_pause_subtraction_across_active_and_resumed_waits(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    t0 = 1_765_000_000.0

    # Before any wait: no .eos-local created on read-only call
    assert hw.compute_effective_wall_minutes(
        repo, "EPIC_030_V19", "S3-02d", total_elapsed_seconds=300.0, now_ts=t0
    ) == pytest.approx(5.0)
    assert not (repo / ".cns-local").exists() and not (repo / ".eos-local").exists()

    # Card runs 120s, then waits on human from t0+120 to t0+1920 (30m wait)
    hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="external_access",
        reason="Grant Staging API token",
        now_ts=t0 + 120.0,
    )

    # While actively waiting at t0+1920 (total elapsed = 1920s = 32m):
    # Effective wall minutes MUST stay at 120s = 2.0m (NOT 32m!)
    eff_during_wait1 = hw.compute_effective_wall_minutes(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        total_elapsed_seconds=1920.0,
        now_ts=t0 + 1920.0,
    )
    assert eff_during_wait1 == pytest.approx(2.0)

    # Human resumes at t0+1920
    hw.resume_human_wait(repo, "EPIC_030_V19", "S3-02d", actor="owner", now_ts=t0 + 1920.0)

    # Agent works another 180s -> total elapsed = 2100s; paused = 1800s -> effective = 300s = 5.0m
    eff_after_resume1 = hw.compute_effective_wall_minutes(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        total_elapsed_seconds=2100.0,
        now_ts=t0 + 2100.0,
    )
    assert eff_after_resume1 == pytest.approx(5.0)

    # Second human-wait episode starts at t0+2100, still waiting at t0+2700 (10m active wait)
    hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="manual_action",
        reason="Confirm 2FA prompt",
        now_ts=t0 + 2100.0,
    )
    # Total elapsed = 2700s; completed paused = 1800s + active paused = 600s -> effective = 300s = 5.0m
    eff_during_wait2 = hw.compute_effective_wall_minutes(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        total_elapsed_seconds=2700.0,
        now_ts=t0 + 2700.0,
    )
    assert eff_during_wait2 == pytest.approx(5.0)

    # Resume episode 2 at t0+2700 -> total paused = 2400s (40m)
    resumed2 = hw.resume_human_wait(repo, "EPIC_030_V19", "S3-02d", actor="human", now_ts=t0 + 2700.0)
    assert resumed2["paused_wall_seconds"] == pytest.approx(2400.0)
    assert hw.compute_effective_wall_minutes(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        total_elapsed_seconds=3000.0,
        now_ts=t0 + 3000.0,
    ) == pytest.approx(10.0)


def test_reclaim_exemption_state_and_card_meta(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    t0 = 1_765_000_000.0

    assert hw.is_human_wait_exempt_from_reclaim(repo, "EPIC_030_V19", "S3-02d") is False
    assert (
        hw.is_human_wait_exempt_from_reclaim(
            repo,
            "EPIC_030_V19",
            "S3-02d",
            card_meta={"status": "in_progress", "awaiting": None},
        )
        is False
    )
    assert (
        hw.is_human_wait_exempt_from_reclaim(
            repo,
            "EPIC_030_V19",
            "S3-02d",
            card_meta={"status": "blocked", "awaiting": "owner", "awaiting_kind": "permission"},
        )
        is True
    )
    assert (
        hw.is_human_wait_exempt_from_reclaim(
            repo,
            "EPIC_030_V19",
            "S3-02d",
            card_meta={"human_wait_paused": True},
        )
        is True
    )

    hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="permission",
        reason="Need sudo/keychain unlock",
        now_ts=t0,
    )
    assert hw.is_human_wait_exempt_from_reclaim(repo, "EPIC_030_V19", "S3-02d") is True

    hw.resume_human_wait(repo, "EPIC_030_V19", "S3-02d", actor="human", now_ts=t0 + 300.0)
    assert hw.is_human_wait_exempt_from_reclaim(repo, "EPIC_030_V19", "S3-02d") is False


# ---------------------------------------------------------------------------
# 4. Strictly 1 Deduplicated $0 Reminder Nudge Across Repeated Ticks
# ---------------------------------------------------------------------------


def test_single_deduplicated_reminder_across_repeated_ticks_and_episodes(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    t0 = 1_765_000_000.0

    # No active wait
    none_res = hw.evaluate_human_wait_reminder(repo, "EPIC_030_V19", "S3-02d", now_ts=t0)
    assert none_res["should_remind"] is False
    assert none_res["reason"] == "no_active_human_wait"
    assert none_res["zero_cost"] is True

    hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="login",
        reason="Sign in to Cloudflare dashboard",
        reminder_threshold_minutes=15,
        now_ts=t0,
    )

    # 14m59s -> threshold not elapsed
    early = hw.evaluate_human_wait_reminder(repo, "EPIC_030_V19", "S3-02d", now_ts=t0 + 899.0)
    assert early["should_remind"] is False
    assert early["gate_decision"] == "skip_reminder"
    assert early["reason"] == "threshold_not_elapsed"

    # Dry preview (record_sent=False) at 15m -> returns should_remind=True without latching
    preview = hw.evaluate_human_wait_reminder(
        repo, "EPIC_030_V19", "S3-02d", now_ts=t0 + 900.0, record_sent=False
    )
    assert preview["should_remind"] is True
    assert preview["recorded"] is False
    assert preview["zero_cost"] is True

    # Real tick at 15m -> fires strictly ONCE and records latch
    fired = hw.evaluate_human_wait_reminder(repo, "EPIC_030_V19", "S3-02d", now_ts=t0 + 900.0)
    assert fired["should_remind"] is True
    assert fired["recorded"] is True
    assert fired["gate_decision"] == "send_single_reminder"
    assert fired["zero_cost"] is True
    assert fired["dedup_key"] == "human_wait_reminder:EPIC_030_V19:S3-02d:ep1"
    assert "Cloudflare dashboard" in fired["message"]

    # Repeated ticks at 16m, 30m, 120m -> never fire a second reminder
    for offset in (960.0, 1800.0, 7200.0):
        again = hw.evaluate_human_wait_reminder(repo, "EPIC_030_V19", "S3-02d", now_ts=t0 + offset)
        assert again["should_remind"] is False
        assert again["gate_decision"] == "skip_reminder"
        assert again["reason"] == "reminder_already_sent"
        assert again["reminder_sent"] is True

    # Episode 2 gets its own single reminder latch
    hw.resume_human_wait(repo, "EPIC_030_V19", "S3-02d", actor="human", now_ts=t0 + 7300.0)
    hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="permission",
        reason="Second approval",
        reminder_threshold_minutes=10,
        now_ts=t0 + 7400.0,
    )
    ep2_fired = hw.evaluate_human_wait_reminder(repo, "EPIC_030_V19", "S3-02d", now_ts=t0 + 8000.0)
    assert ep2_fired["should_remind"] is True
    assert ep2_fired["dedup_key"] == "human_wait_reminder:EPIC_030_V19:S3-02d:ep2"
    ep2_again = hw.evaluate_human_wait_reminder(repo, "EPIC_030_V19", "S3-02d", now_ts=t0 + 8600.0)
    assert ep2_again["should_remind"] is False


def test_concurrent_reminder_evaluation_fires_strictly_once(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    t0 = 1_765_000_000.0
    hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="permission",
        reason="Concurrent reminder check",
        reminder_threshold_minutes=5,
        now_ts=t0,
    )

    def _tick(_idx: int) -> bool:
        res = hw.evaluate_human_wait_reminder(repo, "EPIC_030_V19", "S3-02d", now_ts=t0 + 600.0)
        return bool(res["should_remind"])

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_tick, range(12)))

    assert sum(1 for r in results if r) == 1


# ---------------------------------------------------------------------------
# 5. Desktop-vs-Cloud / Headless Capability Preflight
# ---------------------------------------------------------------------------


def test_capability_preflight_desktop_vs_cloud_and_headless() -> None:
    desktop_card = {
        "id": "C-LOGIN",
        "requires_capabilities": ["desktop_browser", "local_keychain"],
    }
    plain_card = {"id": "C-PURE", "requires_capabilities": []}
    non_desktop_card = {"id": "C-NET", "requires_capabilities": ["posix_shell", "python3"]}

    # local_ide allows everything
    local_res = hw.check_card_capability_preflight(desktop_card, env_kind="local_ide")
    assert local_res["ok"] is True
    assert local_res["allowed"] is True
    assert local_res["gate_decision"] == "allow_preflight"
    assert local_res["missing_capabilities"] == []

    # cloud_vm & headless_ci fail fast on desktop-only capabilities
    for env_kind in ("cloud_vm", "headless_ci"):
        blocked = hw.check_card_capability_preflight(desktop_card, env_kind=env_kind)
        assert blocked["ok"] is False
        assert blocked["allowed"] is False
        assert blocked["gate_decision"] == "fail_fast_missing_desktop_capability"
        assert blocked["missing_capabilities"] == ["desktop_browser", "local_keychain"]
        assert blocked["recommended_awaiting_kind"] == "login"

        # Non-desktop / empty capabilities pass cleanly in cloud_vm & headless_ci
        assert hw.check_card_capability_preflight(plain_card, env_kind=env_kind)["allowed"] is True
        assert hw.check_card_capability_preflight(non_desktop_card, env_kind=env_kind)["allowed"] is True
        assert hw.check_card_capability_preflight(None, env_kind=env_kind)["allowed"] is True

    # Each individual desktop capability triggers fail-fast in headless_ci
    for cap in sorted(hw.DESKTOP_ONLY_CAPABILITIES):
        res = hw.check_card_capability_preflight({"requires_capabilities": [cap]}, env_kind="headless_ci")
        assert res["allowed"] is False
        assert res["missing_capabilities"] == [cap]


# ---------------------------------------------------------------------------
# 6. 0o600 Atomic State Persistence, Symlink Safety & Offline Hygiene
# ---------------------------------------------------------------------------


def test_atomic_0o600_state_persistence_and_symlink_fail_closed(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    t0 = 1_765_000_000.0
    res = hw.request_human_wait(
        repo,
        "EPIC_030_V19",
        "S3-02d",
        awaiting_kind="permission",
        reason="Check file mode",
        now_ts=t0,
    )
    state_path = Path(res["state_path"])
    assert state_path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(state_path.stat().st_mode) == 0o600
        assert stat.S_IMODE((repo / ".cns-local").stat().st_mode) == 0o700

    parsed = json.loads(state_path.read_text(encoding="utf-8"))
    assert parsed["schema_version"] == hw.SCHEMA_VERSION
    assert "EPIC_030_V19::S3-02d" in parsed["records"]

    # Corrupt JSON fails loudly
    state_path.write_text("{corrupt json", encoding="utf-8")
    with pytest.raises(hw.HumanWaitStateError, match="Corrupt JSON"):
        hw.list_active_human_waits(repo)

    # Symlinked state file fails closed
    decoy = tmp_path / "decoy.json"
    decoy.write_text("{}", encoding="utf-8")
    state_path.unlink()
    state_path.symlink_to(decoy)
    with pytest.raises(hw.HumanWaitStateError, match="Refusing symlinked"):
        hw.list_active_human_waits(repo)
    with pytest.raises(hw.HumanWaitStateError, match="Refusing symlinked"):
        hw.request_human_wait(
            repo,
            "EPIC_030_V19",
            "S3-02d",
            awaiting_kind="permission",
            reason="Should refuse symlink",
        )

    # Symlinked .eos-local directory fails closed
    repo2 = tmp_path / "repo2"
    repo2.mkdir()
    real_local = tmp_path / "real_local"
    real_local.mkdir()
    (repo2 / ".eos-local").symlink_to(real_local)
    with pytest.raises(hw.HumanWaitStateError, match="Refusing symlinked .eos-local"):
        hw.request_human_wait(
            repo2,
            "EPIC_030_V19",
            "S3-02d",
            awaiting_kind="login",
            reason="Should refuse symlinked dir",
        )


def test_module_is_100_percent_offline_and_zero_module_imports() -> None:
    src = (FRAMEWORK_DIR / "cns_human_wait.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    banned = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "requests", "httpx", "modules"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top not in banned, f"Forbidden import {alias.name!r}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top not in banned, f"Forbidden from-import {node.module!r}"
