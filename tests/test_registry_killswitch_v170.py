"""Comprehensive tests for S1-06: Agent Registry (presence.json), <=5s Global
Kill-Switch, and Canonical Budget-Band Telemetry Hooks (v1.7.0).
"""

from __future__ import annotations

import ast
import json
import os
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_autopilot_kernel as kernel  # noqa: E402
import eos_board  # noqa: E402
import eos_device  # noqa: E402
import eos_reflex  # noqa: E402


def _make_repo(tmp_path: Path, name: str = "repo", *, config_yaml: str = "") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    eos_dir = repo / "eos"
    eos_dir.mkdir(exist_ok=True)
    if config_yaml:
        (eos_dir / "eos_repo_config.yaml").write_text(config_yaml, encoding="utf-8")
    else:
        (eos_dir / "eos_repo_config.yaml").write_text("repo_id: test-killswitch\n", encoding="utf-8")
    return repo


def _write_epic(root: Path, rel_dir: str, epic_id: str, *, private: bool = False) -> Path:
    ep_dir = root / rel_dir
    (ep_dir / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    priv_line = "private: true\n" if private else ""
    (ep_dir / "_eos" / "EPIC.md").write_text(
        f"---\nid: {epic_id}\ntitle: {epic_id}\n{priv_line}---\n",
        encoding="utf-8",
    )
    return ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "todo",
    visibility: str = "public",
    tags: list[str] | None = None,
) -> Path:
    tag_lines = ""
    if tags:
        tag_lines = "tags:\n" + "".join(f"  - {t}\n" for t in tags)
    path = ep_dir / "_eos" / "work" / f"{card_id}.md"
    path.write_text(
        f"---\nid: {card_id}\ntitle: {card_id}\nstatus: {status}\nvisibility: {visibility}\n{tag_lines}---\n",
        encoding="utf-8",
    )
    return path


def _spawn_sleep_child(*, ignore_sigterm: bool = False) -> subprocess.Popen[str]:
    if ignore_sigterm:
        code = (
            "import signal, sys, time; "
            "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
            "sys.stdout.write('ready\\n'); sys.stdout.flush(); "
            "time.sleep(30)"
        )
    else:
        code = (
            "import sys, time; "
            "sys.stdout.write('ready\\n'); sys.stdout.flush(); "
            "time.sleep(30)"
        )
    proc = subprocess.Popen(
        [sys.executable, "-c", code],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    assert proc.stdout is not None
    ready = proc.stdout.readline().strip()
    assert ready == "ready"
    return proc


# ---------------------------------------------------------------------------
# 1. Static Hygiene & Lock Purity
# ---------------------------------------------------------------------------


def test_board_and_device_stdlib_purity_and_no_nested_locks() -> None:
    banned_roots = {
        "anthropic",
        "openai",
        "google",
        "litellm",
        "langchain",
        "requests",
        "httpx",
        "aiohttp",
        "modules",
        "pickle",
        "marshal",
    }
    for fname in ("eos_board.py", "eos_device.py"):
        fpath = FRAMEWORK / fname
        src = fpath.read_text(encoding="utf-8")
        assert "from __future__ import annotations" in src
        tree = ast.parse(src, str(fpath))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in banned_roots
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in banned_roots
            elif isinstance(node, ast.Name):
                assert node.id != "epic_lock", f"epic_lock referenced in {fname}:{node.lineno}"
            elif isinstance(node, ast.Attribute):
                assert node.attr != "epic_lock", f"epic_lock referenced in {fname}:{node.lineno}"


# ---------------------------------------------------------------------------
# 2. Additive Local Agent Registry (presence.json)
# ---------------------------------------------------------------------------


def test_additive_agent_registry_fields_preserve_backward_compat_and_heartbeats(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "reg_repo")

    # Legacy caller without additive fields still works cleanly
    legacy = eos_board.record_presence(
        repo,
        agent="legacy-coord",
        role="coordinator",
        epic="EPIC_001_PUB",
        card="S1-01",
    )
    assert legacy["agent"] == "legacy-coord"
    assert legacy["managed_by_autopilot"] is False
    assert legacy["pid"] is None
    assert legacy["pgid"] is None

    # Autopilot worker registers full additive registry metadata
    rec = eos_board.record_presence(
        repo,
        agent="auto-worker-1",
        role="worker",
        tool="codex",
        session_id="sess-auto-1",
        epic="EPIC_028_V17",
        card="S1-06",
        owns_paths=["framework/eos_board.py"],
        worktree="/tmp/wt-auto-1",
        branch="feat/s1-06",
        pid=43210,
        pgid=43210,
        profile="engineer",
        runner="codex-cli",
        budget_band="amber",
        managed_by_autopilot=True,
        kill_switch_ack="none",
    )
    assert rec["pid"] == 43210
    assert rec["pgid"] == 43210
    assert rec["profile"] == "engineer"
    assert rec["runner"] == "codex-cli"
    assert rec["worktree"] == "/tmp/wt-auto-1"
    assert rec["budget_band"] == "amber"
    assert rec["managed_by_autopilot"] is True
    assert rec["kill_switch_ack"] == "none"

    # Subsequent heartbeat / post_message without additive kwargs must preserve them
    eos_board.post_message(
        repo,
        from_agent="auto-worker-1",
        session_id="sess-auto-1",
        to="@coordinator",
        kind="note",
        message="Heartbeat progress update",
        epic="EPIC_028_V17",
        card="S1-06",
    )
    eos_board.record_presence(
        repo,
        agent="auto-worker-1",
        session_id="sess-auto-1",
        note="Updated note",
        kill_switch_ack="2026-12-09T16:25:00Z",
    )

    reg = {r["agent"]: r for r in eos_board.list_agent_registry(repo)}
    worker = reg["auto-worker-1"]
    assert worker["pid"] == 43210
    assert worker["pgid"] == 43210
    assert worker["profile"] == "engineer"
    assert worker["runner"] == "codex-cli"
    assert worker["budget_band"] == "amber"
    assert worker["managed_by_autopilot"] is True
    assert worker["kill_switch_ack"] == "2026-12-09T16:25:00Z"
    assert reg["legacy-coord"]["managed_by_autopilot"] is False

    # Validation checks
    with pytest.raises(ValueError, match="pid"):
        eos_board.record_presence(repo, agent="bad", pid=0)
    with pytest.raises(ValueError, match="pgid"):
        eos_board.record_presence(repo, agent="bad", pgid=-1)
    with pytest.raises(ValueError, match="budget_band"):
        eos_board.record_presence(repo, agent="bad", budget_band="purple")
    with pytest.raises(ValueError, match="managed_by_autopilot"):
        eos_board.record_presence(repo, agent="bad", managed_by_autopilot="true")  # type: ignore[arg-type]


def test_presence_and_agent_registry_exclude_private_filtering(tmp_path: Path) -> None:
    repo = _make_repo(
        tmp_path,
        "priv_repo",
        config_yaml="repo_id: priv-test\nprivacy:\n  force_private_tags:\n    - secret-tag\n",
    )
    pub_ep = _write_epic(repo, "specs/EPIC_001_PUB", "EPIC_001_PUB")
    _write_card(pub_ep, "S1-01", status="todo")
    _write_card(pub_ep, "S1-02", status="todo", visibility="private")
    _write_card(pub_ep, "S1-03", status="todo", tags=["secret-tag"])
    priv_ep = _write_epic(repo, ".eos-local/private/EPIC_099_PRIV", "EPIC_099_PRIV", private=True)
    _write_card(priv_ep, "P1-01", status="todo")

    eos_board.record_presence(
        repo,
        agent="pub-worker",
        epic="EPIC_001_PUB",
        card="S1-01",
        owns_paths=["framework/pub.py"],
        profile="basic",
        runner="local",
        managed_by_autopilot=True,
    )
    eos_board.record_presence(
        repo,
        agent="priv-epic-worker",
        epic="EPIC_099_PRIV",
        card="P1-01",
        owns_paths=[".eos-local/private/EPIC_099_PRIV/secret.py"],
        managed_by_autopilot=True,
    )
    eos_board.record_presence(
        repo,
        agent="priv-card-worker",
        epic="EPIC_001_PUB",
        card="S1-02",
        owns_paths=["framework/hidden.py"],
        managed_by_autopilot=True,
    )
    eos_board.record_presence(
        repo,
        agent="priv-tag-worker",
        epic="EPIC_001_PUB",
        card="S1-03",
        owns_paths=["framework/tagged.py"],
        managed_by_autopilot=True,
    )

    all_reg = eos_board.list_agent_registry(repo, exclude_private=False)
    assert {r["agent"] for r in all_reg} == {
        "pub-worker",
        "priv-epic-worker",
        "priv-card-worker",
        "priv-tag-worker",
    }

    pub_pres = eos_board.list_presence(repo, exclude_private=True)
    pub_reg = eos_board.list_agent_registry(repo, exclude_private=True)
    assert [r["agent"] for r in pub_pres] == ["pub-worker"]
    assert [r["agent"] for r in pub_reg] == ["pub-worker"]

    dumped = json.dumps(pub_reg)
    assert "EPIC_099_PRIV" not in dumped
    assert "P1-01" not in dumped
    assert "S1-02" not in dumped
    assert "S1-03" not in dumped


# ---------------------------------------------------------------------------
# 3. Global <=5s Kill-Switch (0o600, Board Pause, PGID SIGTERM/SIGKILL, Safety)
# ---------------------------------------------------------------------------


def test_kill_switch_missing_corrupt_symlink_fail_closed(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "ks_safety")

    # Missing kill_switch.json -> safe inactive
    ks0 = eos_board.get_kill_switch_state(repo)
    assert ks0["active"] is False
    assert ks0["exists"] is False
    assert ks0["corrupted"] is False
    assert eos_board.kill_switch_path(repo) == repo.resolve() / ".eos-local" / "kill_switch.json"

    # Corrupt JSON -> fail-closed active
    ks_path = eos_board.kill_switch_path(repo)
    ks_path.parent.mkdir(parents=True, exist_ok=True)
    ks_path.write_text("{corrupt-json", encoding="utf-8")
    ks_corrupt = eos_board.get_kill_switch_state(repo)
    assert ks_corrupt["active"] is True
    assert ks_corrupt["corrupted"] is True

    # Symlinked kill_switch.json -> fail-closed on read & refused on write
    ks_path.unlink()
    outside = tmp_path / "outside.json"
    outside.write_text('{"active": false}', encoding="utf-8")
    ks_path.symlink_to(outside)
    ks_sym = eos_board.get_kill_switch_state(repo)
    assert ks_sym["active"] is True
    assert ks_sym["corrupted"] is True
    assert ks_sym["is_symlink"] is True

    with pytest.raises(eos_board.BoardPolicyError, match="symlink"):
        eos_board.trigger_kill_switch(repo, actor="owner", reason="test")
    with pytest.raises(eos_board.BoardPolicyError, match="symlink"):
        eos_board.clear_kill_switch(repo, actor="owner", reason="test")


def test_trigger_kill_switch_terminates_managed_pgids_escalates_sigkill_and_spares_unmanaged_self(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path, "ks_procs")
    normal_child = _spawn_sleep_child(ignore_sigterm=False)
    stubborn_child = _spawn_sleep_child(ignore_sigterm=True)
    unmanaged_child = _spawn_sleep_child(ignore_sigterm=False)

    try:
        normal_pgid = os.getpgid(normal_child.pid)
        stubborn_pgid = os.getpgid(stubborn_child.pid)
        unmanaged_pgid = os.getpgid(unmanaged_child.pid)

        eos_board.record_presence(
            repo,
            agent="managed-normal",
            role="worker",
            pid=normal_child.pid,
            pgid=normal_pgid,
            profile="basic",
            runner="local",
            managed_by_autopilot=True,
        )
        eos_board.record_presence(
            repo,
            agent="managed-stubborn",
            role="worker",
            pid=stubborn_child.pid,
            pgid=stubborn_pgid,
            profile="engineer",
            runner="local",
            managed_by_autopilot=True,
        )
        # Unmanaged child must NEVER be killed
        eos_board.record_presence(
            repo,
            agent="unmanaged-peer",
            role="standalone",
            pid=unmanaged_child.pid,
            pgid=unmanaged_pgid,
            managed_by_autopilot=False,
        )
        # Protected PID 1 / self / parent / self-PGID entries must NEVER be signaled even if managed=True
        eos_board.record_presence(
            repo,
            agent="bad-pid1",
            pid=1,
            pgid=1,
            managed_by_autopilot=True,
        )
        eos_board.record_presence(
            repo,
            agent="bad-self",
            pid=os.getpid(),
            pgid=os.getpgrp(),
            managed_by_autopilot=True,
        )
        eos_board.record_presence(
            repo,
            agent="bad-parent",
            pid=os.getppid(),
            pgid=99999991,
            managed_by_autopilot=True,
        )

        t0 = time.monotonic()
        res = eos_board.trigger_kill_switch(
            repo,
            actor="owner",
            reason="Runaway budget halt",
            grace_seconds=0.3,
            terminate_processes=True,
        )
        wall_elapsed = time.monotonic() - t0

        assert res["active"] is True
        assert res["board_paused"] is True
        assert res["actor"] == "owner"
        assert res["reason"] == "Runaway budget halt"
        assert res["elapsed_ms"] < 5000.0
        assert wall_elapsed < 5.0

        # File exists with 0o600 permissions
        ks_file = eos_board.kill_switch_path(repo)
        assert ks_file.is_file()
        if os.name != "nt":
            assert stat.S_IMODE(ks_file.stat().st_mode) == 0o600

        # Board paused cleanly without nested locks
        ctrl = eos_board.get_control_state(repo)
        assert ctrl["paused"] is True
        assert "Runaway budget halt" in ctrl["reason"]

        # Normal child obeyed SIGTERM; stubborn child escalated to SIGKILL
        term_agents = {item["agent"] for item in res["terminated"]}
        kill_agents = {item["agent"] for item in res["escalated_sigkill"]}
        skip_agents = {item["agent"] for item in res["skipped_unmanaged"]}

        assert term_agents == {"managed-normal"}
        assert kill_agents == {"managed-stubborn"}
        assert {"unmanaged-peer", "bad-pid1", "bad-self", "bad-parent"} <= skip_agents

        assert normal_child.wait(timeout=2) == -signal.SIGTERM
        assert stubborn_child.wait(timeout=2) == -signal.SIGKILL
        # Unmanaged child is completely untouched!
        assert unmanaged_child.poll() is None

        # Reflex tree sees active kill-switch on disk and fails closed
        reflex_res = eos_reflex.evaluate_reflexes(
            repo,
            dry_run=True,
            event_overrides=[{"event_id": "e1", "event_type": "verify_failed"}],
        )
        assert reflex_res["kill_switch_active"] is True
        assert reflex_res["wake_recommendations"] == []

        # Clear kill-switch atomically with audit trail
        cleared = eos_board.clear_kill_switch(repo, actor="owner", reason="Verified safe")
        assert cleared["active"] is False
        assert cleared["cleared_by"] == "owner"
        assert cleared["clear_reason"] == "Verified safe"
        if os.name != "nt":
            assert stat.S_IMODE(ks_file.stat().st_mode) == 0o600
        assert eos_board.get_kill_switch_state(repo)["active"] is False
    finally:
        for proc in (normal_child, stubborn_child, unmanaged_child):
            if proc.poll() is None:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except OSError:
                    proc.kill()
                proc.wait(timeout=2)


def test_trigger_kill_switch_terminate_processes_false(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "ks_noterm")
    child = _spawn_sleep_child(ignore_sigterm=False)
    try:
        eos_board.record_presence(
            repo,
            agent="managed-paused-only",
            pid=child.pid,
            pgid=os.getpgid(child.pid),
            managed_by_autopilot=True,
        )
        res = eos_board.trigger_kill_switch(
            repo,
            actor="owner",
            reason="Soft halt",
            terminate_processes=False,
        )
        assert res["active"] is True
        assert res["board_paused"] is True
        assert res["terminated"] == []
        assert res["escalated_sigkill"] == []
        assert child.poll() is None
    finally:
        if child.poll() is None:
            os.killpg(os.getpgid(child.pid), signal.SIGKILL)
            child.wait(timeout=2)


# ---------------------------------------------------------------------------
# 4. Canonical Budget-Band Telemetry Hook (eos_device.py)
# ---------------------------------------------------------------------------


def test_get_current_budget_band_all_thresholds_and_live_ledger(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))

    repo = _make_repo(tmp_path, "budget_repo")

    # Unlimited / no cap configured -> green / allow_full
    unlim = eos_device.get_current_budget_band(repo)
    assert unlim["cap_usd"] is None
    assert unlim["spent_usd"] == 0.0
    assert unlim["spend_band"] == "green"
    assert unlim["action"] == "allow_full"
    assert unlim["kill_switch_active"] is False
    assert unlim["hard_cap_breached"] is False

    # Explicit spent_usd across Green / Amber / Orange / Red bands
    green = eos_device.get_current_budget_band(repo, cap_usd=10.0, spent_usd=2.0)
    assert green["spend_band"] == "green"
    assert green["action"] == "allow_full"
    assert green["ratio"] == 0.2
    assert green["hard_cap_breached"] is False

    amber = eos_device.get_current_budget_band(repo, cap_usd=10.0, spent_usd=6.0)
    assert amber["spend_band"] == "amber"
    assert amber["action"] == "downshift_worker"
    assert amber["ratio"] == 0.6

    orange_new = eos_device.get_current_budget_band(repo, cap_usd=10.0, spent_usd=8.0, is_new_launch=True)
    assert orange_new["spend_band"] == "orange"
    assert orange_new["action"] == "freeze_new_launches"

    orange_cont = eos_device.get_current_budget_band(repo, cap_usd=10.0, spent_usd=8.0, is_new_launch=False)
    assert orange_cont["spend_band"] == "orange"
    assert orange_cont["action"] == "downshift_worker"

    red_warn = eos_device.get_current_budget_band(repo, cap_usd=10.0, spent_usd=9.5)
    assert red_warn["spend_band"] == "red"
    assert red_warn["action"] == "hard_halt"
    assert red_warn["reason"] == "spend_band_red"
    assert red_warn["hard_cap_breached"] is False

    red_hard = eos_device.get_current_budget_band(repo, cap_usd=10.0, spent_usd=10.5)
    assert red_hard["spend_band"] == "red"
    assert red_hard["action"] == "hard_halt"
    assert red_hard["reason"] == "hard_cap_breached"
    assert red_hard["hard_cap_breached"] is True

    # Live FinOps/device spend counter + .eos-local/device_profile.json cap_usd
    eos_device.save_local_device_overrides(repo, {"max_daily_cost_usd": 10.0})
    eos_device.record_usage_event(repo, kind="llm_call", card_uid="EPIC_028_V17/S1-06", cost_usd=6.5)
    live_amber = eos_device.get_current_budget_band(repo)
    assert live_amber["spent_usd"] == 6.5
    assert live_amber["cap_usd"] == 10.0
    assert live_amber["spend_band"] == "amber"
    assert live_amber["action"] == "downshift_worker"

    # Active kill-switch overrides even Green spend to hard_halt
    eos_board.trigger_kill_switch(repo, actor="owner", reason="Manual emergency halt", terminate_processes=False)
    halted = eos_device.get_current_budget_band(repo, cap_usd=10.0, spent_usd=1.0)
    assert halted["kill_switch_active"] is True
    assert halted["spend_band"] == "green"
    assert halted["action"] == "hard_halt"
    assert halted["reason"] == "kill_switch_active"

    # Matches kernel classify_spend_band + evaluate_budget_pacing_gate directly
    assert kernel.classify_spend_band(6.5, 10.0) == live_amber["spend_band"]
    assert kernel.evaluate_budget_pacing_gate(
        spend_band="green",
        is_new_launch=True,
        is_kill_switch_active=True,
        hard_cap_breached=False,
    ) == (halted["action"], halted["reason"])

    # Master policy daily_cap_usd monotonically tightens local device_profile max_daily_cost_usd
    eos_board.clear_kill_switch(repo, actor="owner", reason="reset")
    mp_path = fake_home / ".eos" / "master_policy.yaml"
    mp_path.parent.mkdir(parents=True, exist_ok=True)
    mp_path.write_text("autopilot:\n  daily_cap_usd: 8.0\n", encoding="utf-8")
    tight = eos_device.get_current_budget_band(repo)
    assert tight["cap_usd"] == 8.0
    assert tight["spend_band"] == "orange"
    assert tight["action"] == "freeze_new_launches"

    # Symlinked master_policy.yaml fails closed to red / hard_halt
    outside_mp = tmp_path / "outside_mp.yaml"
    outside_mp.write_text("autopilot:\n  daily_cap_usd: 9999.0\n", encoding="utf-8")
    mp_path.unlink()
    mp_path.symlink_to(outside_mp)
    fail_mp = eos_device.get_current_budget_band(repo)
    assert fail_mp["spend_band"] == "red"
    assert fail_mp["action"] == "hard_halt"
    assert fail_mp["hard_cap_breached"] is True


def test_legacy_presence_schema_and_released_worker_spared_by_kill_switch(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "legacy_repo")
    bdir = eos_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)
    now_iso = eos_board._utc_iso()
    legacy_payload = {
        "schema_version": 1,
        "updated_at": now_iso,
        "sessions": {
            "legacy@localhost": {
                "key": "legacy@localhost",
                "agent": "legacy",
                "role": "worker",
                "host": "localhost",
                "status": "active",
                "started_at": now_iso,
                "last_seen": now_iso,
            }
        },
    }
    (bdir / "presence.json").write_text(json.dumps(legacy_payload), encoding="utf-8")

    reg = eos_board.list_agent_registry(repo)
    assert len(reg) == 1
    assert reg[0]["agent"] == "legacy"
    assert reg[0]["pid"] is None
    assert reg[0]["pgid"] is None
    assert reg[0]["managed_by_autopilot"] is False

    # Released Autopilot child with stale PID must NOT be signaled by kill-switch
    child = _spawn_sleep_child(ignore_sigterm=False)
    try:
        eos_board.record_presence(
            repo,
            agent="released-worker",
            status="released",
            pid=child.pid,
            pgid=os.getpgid(child.pid),
            managed_by_autopilot=True,
        )
        res = eos_board.trigger_kill_switch(
            repo,
            actor="owner",
            reason="Check released ignored",
            grace_seconds=0.2,
            terminate_processes=True,
        )
        assert res["terminated"] == []
        assert res["escalated_sigkill"] == []
        assert child.poll() is None
    finally:
        if child.poll() is None:
            os.killpg(os.getpgid(child.pid), signal.SIGKILL)
            child.wait(timeout=2)
