"""Tests for EPIC_019_TRK S1-03: Transcript Retry-Loop Stall Detection (v1.3.0)."""

from __future__ import annotations

import itertools
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(tmp_path: Path, *, reclaim_yaml: str = "") -> tuple[Path, epic_mod.Epic]:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "owner@example.com")
    _git(repo, "config", "user.name", "Owner")
    (repo / ".gitignore").write_text(".eos-board/\n.eos-local/\n", encoding="utf-8")
    (repo / "eos").mkdir()
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    cfg_text = "worktree:\n  enabled: false\n" + reclaim_yaml
    (repo / "eos" / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_RLP"
    epic_mod.init_epic(ep_dir, "EPIC_001_RLP", "Retry Loop Epic", scope="Test retry-loop stall detection.")
    ep = epic_mod.load_epic(ep_dir)
    _git(repo, "add", ".gitignore", "eos", "specs", "src")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()


def test_load_reclaim_config_retry_loop_threshold() -> None:
    assert cns_config.load_reclaim_config(None)["retry_loop_threshold"] == 5
    assert cns_config.load_reclaim_config({})["retry_loop_threshold"] == 5
    assert cns_config.load_reclaim_config({"reclaim": {"retry_loop_threshold": 0}})["retry_loop_threshold"] == 0
    assert cns_config.load_reclaim_config({"reclaim": {"retry_loop_threshold": 3}})["retry_loop_threshold"] == 3
    assert cns_config.load_reclaim_config({"reclaim": {"retry_loop_threshold": "7"}})["retry_loop_threshold"] == 7
    assert cns_config.load_reclaim_config({"reclaim": {"retry_loop_threshold": -4}})["retry_loop_threshold"] == 0
    assert cns_config.load_reclaim_config({"reclaim": {"retry_loop_threshold": True}})["retry_loop_threshold"] == 5
    assert cns_config.load_reclaim_config({"reclaim": {"retry_loop_threshold": "bad"}})["retry_loop_threshold"] == 5


def test_evaluate_retry_loop_stall_gate_exhaustive_16_cases() -> None:
    observed: list[tuple[bool, bool, bool, bool, str]] = []
    for threshold_enabled, retry_loop_detected, is_dirty, dirty_blocks in itertools.product(
        [False, True], repeat=4
    ):
        verdict = epic_mod.evaluate_retry_loop_stall_gate(
            threshold_enabled, retry_loop_detected, is_dirty, dirty_blocks
        )
        if not threshold_enabled or not retry_loop_detected:
            expected = "no_retry_loop"
        elif is_dirty and dirty_blocks:
            expected = "stalled_retry_loop_block"
        else:
            expected = "stalled_retry_loop_todo"
        assert verdict == expected
        observed.append((threshold_enabled, retry_loop_detected, is_dirty, dirty_blocks, verdict))

    assert len(observed) == 16
    assert sum(1 for row in observed if row[4] == "no_retry_loop") == 12
    assert sum(1 for row in observed if row[4] == "stalled_retry_loop_block") == 1
    assert sum(1 for row in observed if row[4] == "stalled_retry_loop_todo") == 3


def test_local_transcript_path_resolution_and_validation(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert epic_mod._local_transcript_path(None) is None
    assert epic_mod._local_transcript_path("") is None
    assert epic_mod._local_transcript_path("../escape") is None
    assert epic_mod._local_transcript_path("bad/id") is None
    assert epic_mod._local_transcript_path("bad\\id") is None

    # Binary .pb alone is skipped
    pb_path = home / ".gemini" / "antigravity" / "conversations" / "sid-1.pb"
    pb_path.parent.mkdir(parents=True, exist_ok=True)
    pb_path.write_bytes(b"\x00\x01\x02protobuf")
    assert epic_mod._local_transcript_path("sid-1", "antigravity") is None

    # Antigravity transcript.jsonl + Claude Code + Codex: returns freshest JSONL/NDJSON
    agy_log = home / ".gemini" / "antigravity" / "brain" / "sid-1" / ".system_generated" / "logs" / "transcript.jsonl"
    agy_log.parent.mkdir(parents=True, exist_ok=True)
    agy_log.write_text('{"ok": true}\n', encoding="utf-8")

    claude_log = home / ".claude" / "projects" / "proj-a" / "sid-1.jsonl"
    claude_log.parent.mkdir(parents=True, exist_ok=True)
    claude_log.write_text('{"ok": true}\n', encoding="utf-8")

    codex_log = home / ".codex" / "sessions" / "sid-1.jsonl"
    codex_log.parent.mkdir(parents=True, exist_ok=True)
    codex_log.write_text('{"ok": true}\n', encoding="utf-8")

    now_ts = time.time()
    os.utime(agy_log, (now_ts - 30, now_ts - 30))
    os.utime(claude_log, (now_ts - 10, now_ts - 10))
    os.utime(codex_log, (now_ts - 2, now_ts - 2))

    assert epic_mod._local_transcript_path("sid-1", "codex") == codex_log
    assert epic_mod._local_transcript_path("sid-1", "claude") == claude_log

    os.utime(agy_log, (now_ts, now_ts))
    assert epic_mod._local_transcript_path("sid-1", "antigravity") == agy_log


def test_local_transcript_lookup_tolerates_permission_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    orig_is_dir = Path.is_dir

    def _raising_is_dir(self: Path) -> bool:
        if self.name in ("projects", "sessions"):
            raise PermissionError("sandbox denied")
        return orig_is_dir(self)

    monkeypatch.setattr(Path, "is_dir", _raising_is_dir)
    assert epic_mod._local_transcript_path("sid-perm", "") is None
    assert epic_mod._local_transcript_age_seconds("sid-perm", "") is None


def test_detect_separate_line_tool_use_and_result_retry_loop(tmp_path: Path) -> None:
    log_path = tmp_path / "claude_transcript.jsonl"
    lines: list[str] = []
    for idx in range(5):
        call_id = f"toolu_{idx:04d}"
        ts = f"2026-12-08T14:0{idx}:11.123Z"
        uuid = f"550e8400-e29b-41d4-a716-44665544000{idx}"
        lines.append(
            json.dumps({
                "type": "assistant",
                "timestamp": ts,
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": call_id,
                            "name": "Bash",
                            "input": {"command": "pytest tests/test_core.py"},
                        }
                    ],
                },
            })
        )
        lines.append(
            json.dumps({
                "type": "user",
                "timestamp": ts,
                "message": {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": call_id,
                            "is_error": True,
                            "content": f"{ts} req_id={uuid} pid={40000 + idx} 0x7fff000{idx} Command exited with code 1\nFAILED test_core.py",
                        }
                    ],
                },
            })
        )
        # Assistant prose between retries must NOT reset the failure streak
        lines.append(
            json.dumps({
                "type": "assistant",
                "message": {"role": "assistant", "content": [{"type": "text", "text": "Retrying..."}]},
            })
        )

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    res = epic_mod.detect_transcript_retry_loop(log_path, threshold=5)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 5
    assert res["threshold"] == 5
    assert res["tool"] == "Bash"
    assert "bash|pytest tests/test_core.py|" in res["signature"]
    assert "Command exited with code 1" in res["error_preview"]


def test_detect_single_line_codex_command_execution_retry_loop(tmp_path: Path) -> None:
    log_path = tmp_path / "codex_transcript.jsonl"
    events = [
        json.dumps({"type": "item.started", "item": {"type": "command_execution", "command": "make test", "status": "in_progress"}}),
    ]
    for idx in range(5):
        events.append(
            json.dumps({
                "type": "item.completed",
                "timestamp": f"2026-12-08T14:1{idx}:00Z",
                "item": {
                    "id": f"item_{idx}",
                    "type": "command_execution",
                    "command": "make test",
                    "status": "completed",
                    "exit_code": 2,
                    "aggregated_output": f"2026-12-08T14:1{idx}:00Z pid={12000 + idx} Traceback (most recent call last)\nAssertionError: mismatch",
                },
            })
        )
        # Interleaved in_progress start must not reset the streak
        events.append(
            json.dumps({"type": "item.started", "item": {"type": "command_execution", "command": "make test", "status": "in_progress"}})
        )

    log_path.write_text("\n".join(events) + "\n", encoding="utf-8")
    res = epic_mod.detect_transcript_retry_loop(log_path, threshold=5)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 5
    assert res["tool"] == "command"
    assert "make test" in res["signature"]


def test_interleaved_success_and_distinct_failures_reset_streak(tmp_path: Path) -> None:
    # 1. Interleaved success after 4 failures resets streak to 0, then 2 failures -> 2 (not 6)
    success_log = tmp_path / "recovered.jsonl"
    rows = []
    for i in range(4):
        rows.append(json.dumps({"tool": "run_command", "command": "pytest", "exit_code": 1, "error": "boom"}))
    rows.append(json.dumps({"tool": "read_file", "path": "src/app.py", "is_error": False, "exit_code": 0, "output": "Traceback (most recent call last) example fixture"}))
    for i in range(2):
        rows.append(json.dumps({"tool": "run_command", "command": "pytest", "exit_code": 1, "error": "boom"}))
    success_log.write_text("\n".join(rows) + "\n", encoding="utf-8")

    res_ok = epic_mod.detect_transcript_retry_loop(success_log, threshold=5)
    assert res_ok["detected"] is False
    assert res_ok["consecutive_failures"] == 2

    # 2. Trailing success drops streak to 0
    trailing_ok = tmp_path / "trailing_ok.jsonl"
    rows.append(json.dumps({"tool": "run_command", "command": "pytest", "status": "ok"}))
    trailing_ok.write_text("\n".join(rows) + "\n", encoding="utf-8")
    res_zero = epic_mod.detect_transcript_retry_loop(trailing_ok, threshold=5)
    assert res_zero["detected"] is False
    assert res_zero["consecutive_failures"] == 0
    assert res_zero["signature"] == ""

    # 3. Non-looping distinct failing calls reset streak to 1 each time without false-positive alternating detection
    distinct_log = tmp_path / "distinct_errors.jsonl"
    distinct_rows = []
    for i in range(6):
        target = f"tests/test_{i}.py"
        distinct_rows.append(json.dumps({"tool": "Bash", "command": f"pytest {target}", "status": "failed", "error": f"err_{i}"}))
    distinct_log.write_text("\n".join(distinct_rows) + "\n", encoding="utf-8")

    res_distinct = epic_mod.detect_transcript_retry_loop(distinct_log, threshold=5)
    assert res_distinct["detected"] is False
    assert res_distinct["consecutive_failures"] == 1
    assert res_distinct["pattern"] == ""
    assert res_distinct["repeating_signatures"] == []


def test_malformed_truncated_tail_binary_and_disabled_threshold(tmp_path: Path) -> None:
    # Malformed lines + non-dict JSON + truncated partial first line beyond max_tail_bytes
    bad_log = tmp_path / "tail.jsonl"
    padding = json.dumps({"tool": "read_file", "path": "x.py", "status": "ok", "pad": "A" * 600})
    tail_lines = [
        "{not valid json",
        "42",
        '["list", "not", "dict"]',
        json.dumps({"type": "response_item", "payload": {"type": "function_call", "call_id": "c1", "name": "shell", "arguments": "{\"command\": \"ls missing\"}"}}),
        json.dumps({"type": "response_item", "payload": {"type": "function_call_output", "call_id": "c1", "output": "Command exited with code 2"}}),
        json.dumps({"type": "response_item", "payload": {"type": "function_call", "call_id": "c2", "name": "shell", "arguments": "{\"command\": \"ls missing\"}"}}),
        json.dumps({"type": "response_item", "payload": {"type": "function_call_output", "call_id": "c2", "output": "Command exited with code 2"}}),
        json.dumps({"type": "response_item", "payload": {"type": "function_call", "call_id": "c3", "name": "shell", "arguments": "{\"command\": \"ls missing\"}"}}),
        json.dumps({"type": "response_item", "payload": {"type": "function_call_output", "call_id": "c3", "output": "Command exited with code 2"}}),
    ]
    bad_log.write_text("\n".join([padding] * 6 + tail_lines) + "\n", encoding="utf-8")

    # Bounded tail read seeks past offset 0, drops partial line, detects 3-event loop
    res = epic_mod.detect_transcript_retry_loop(bad_log, threshold=3, max_tail_bytes=2048)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 3
    assert res["tool"] == "shell"

    # Threshold 0 disables detection
    res_off = epic_mod.detect_transcript_retry_loop(bad_log, threshold=0)
    assert res_off["detected"] is False
    assert res_off["consecutive_failures"] == 0

    # Binary .pb file fails safe
    pb_file = tmp_path / "conv.pb"
    pb_file.write_bytes(b"\x00\x01binary-proto")
    res_pb = epic_mod.detect_transcript_retry_loop(pb_file, threshold=1)
    assert res_pb["detected"] is False
    assert res_pb["consecutive_failures"] == 0


def test_assess_card_liveness_overrides_live_pid_and_fresh_transcript(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep = _init_repo(tmp_path)
    epic_mod.new_card(ep, "S1-01", "Thrashing worker card", "S1")

    # Unclaimed card exposes zeroed retry_loop fields for schema stability
    unclaimed = epic_mod.assess_card_liveness(
        ep, epic_mod.parse_card(ep.work / "S1-01.md"), repo_root=repo
    )
    assert unclaimed["retry_loop_detected"] is False
    assert unclaimed["retry_loop_count"] == 0
    assert unclaimed["retry_loop_signature"] == ""
    assert unclaimed["retry_loop_threshold"] == 5

    sid = "conv-thrash-001"
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", sid)
    tx_log = (
        tmp_path
        / "home"
        / ".gemini"
        / "antigravity"
        / "brain"
        / sid
        / ".system_generated"
        / "logs"
        / "transcript.jsonl"
    )
    tx_log.parent.mkdir(parents=True, exist_ok=True)
    loop_lines = [
        json.dumps({
            "tool": "edit_file",
            "target": "src/app.py",
            "status": "error",
            "error": f"2026-12-08T14:30:0{i}Z Target string not found",
        })
        for i in range(5)
    ]
    tx_log.write_text("\n".join(loop_lines) + "\n", encoding="utf-8")

    # Live PID (current process) + 1s-fresh transcript mtime!
    epic_mod.claim_card(
        ep,
        "S1-01",
        agent="live-thrasher",
        owner_pid=os.getpid(),
        session_tool="antigravity",
        session_id=sid,
    )

    # Clean working tree -> stalled_clean, recommended_status == "todo"
    clean_info = epic_mod.assess_card_liveness(
        ep, epic_mod.parse_card(ep.work / "S1-01.md"), repo_root=repo
    )
    assert clean_info["pid_alive"] is True
    assert clean_info["transcript_age_seconds"] is not None and clean_info["transcript_age_seconds"] < 10.0
    assert clean_info["stalled"] is True
    assert clean_info["status"] == "stalled_clean"
    assert clean_info["recommended_status"] == "todo"
    assert clean_info["retry_loop_detected"] is True
    assert clean_info["retry_loop_count"] == 5
    assert clean_info["retry_loop_threshold"] == 5
    assert "retry loop detected: edit_file failed 5 consecutive times (threshold=5)" in clean_info["reason"]

    # Dirty working tree -> stalled_dirty, recommended_status == "blocked"
    (repo / "src" / "app.py").write_text("VALUE = 42\n", encoding="utf-8")
    dirty_info = epic_mod.assess_card_liveness(
        ep, epic_mod.parse_card(ep.work / "S1-01.md"), repo_root=repo
    )
    assert dirty_info["stalled"] is True
    assert dirty_info["status"] == "stalled_dirty"
    assert dirty_info["recommended_status"] == "blocked"
    assert "with dirty tree (1 file(s))" in dirty_info["reason"]

    # When reclaim.retry_loop_threshold == 0, live PID + fresh transcript remains healthy
    disabled_cfg = {"reclaim": {"retry_loop_threshold": 0}}
    disabled_info = epic_mod.assess_card_liveness(
        ep, epic_mod.parse_card(ep.work / "S1-01.md"), repo_root=repo, cfg=disabled_cfg
    )
    assert disabled_info["stalled"] is False
    assert disabled_info["status"] == "healthy"
    assert disabled_info["retry_loop_detected"] is False
    assert disabled_info["retry_loop_threshold"] == 0


def test_sweep_stale_claims_reclaims_live_thrashing_agent_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reclaim_yaml = (
        "reclaim:\n"
        "  auto_reclaim_enabled: true\n"
        "  retry_loop_threshold: 4\n"
    )
    repo, ep = _init_repo(tmp_path, reclaim_yaml=reclaim_yaml)
    epic_mod.new_card(ep, "S1-01", "Blocked downstream target", "S1", priority=2000)
    epic_mod.new_card(ep, "S1-02", "Waiting downstream", "S1", depends_on=["S1-01"])
    epic_mod.new_card(ep, "S1-03", "Existing top card", "S1", priority=1000)

    sid = "codex-thrash-999"
    monkeypatch.setenv("CODEX_SESSION_ID", sid)
    codex_log = tmp_path / "home" / ".codex" / "sessions" / f"{sid}.jsonl"
    codex_log.parent.mkdir(parents=True, exist_ok=True)
    codex_log.write_text(
        "\n".join(
            json.dumps({
                "type": "command_execution",
                "command": "pytest -q",
                "status": "failed",
                "exit_code": 1,
                "output": f"2026-12-08T14:32:0{i}Z Command exited with code 1",
            })
            for i in range(4)
        )
        + "\n",
        encoding="utf-8",
    )

    epic_mod.claim_card(
        ep,
        "S1-01",
        agent="thrash-bot",
        owner_pid=os.getpid(),
        session_tool="codex",
        session_id=sid,
        ack_precedence="run S1-01",
    )

    reclaimed = epic_mod.sweep_stale_claims(ep, repo_root=repo, dry_run=False)
    assert len(reclaimed) == 1
    assert reclaimed[0]["card_id"] == "S1-01"
    assert reclaimed[0]["new_status"] == "todo"
    assert reclaimed[0]["claim_epoch"] == 2
    assert "retry loop detected" in reclaimed[0]["reason"]

    card_after = epic_mod.parse_card(ep.work / "S1-01.md")
    assert card_after.status == "todo"
    assert card_after.opt("agent") is None
    assert epic_mod.card_priority(card_after) < 1000


def test_is_error_false_with_exit_code_text_does_not_false_positive(tmp_path: Path) -> None:
    """Regression: a successful tool_result (is_error: false) reading text mentioning exit code 1 must not trigger."""
    log = tmp_path / "read_log.jsonl"
    lines = []
    for i in range(6):
        lines.append(json.dumps({"type": "tool_use", "id": f"c{i}", "name": "read_file", "input": {"path": "verify.log"}}))
        lines.append(
            json.dumps({
                "type": "tool_result",
                "tool_use_id": f"c{i}",
                "is_error": False,
                "content": "Historical output: Command exited with code 1\nTraceback (most recent call last):",
            })
        )
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    res = epic_mod.detect_transcript_retry_loop(log, threshold=5)
    assert res["detected"] is False
    assert res["consecutive_failures"] == 0


def test_detect_alternating_ab_retry_loop_and_metadata(tmp_path: Path) -> None:
    """S1-02: Alternating A/B/A/B failure signatures trip retry-loop detector at threshold."""
    alt_log = tmp_path / "alternating_ab.jsonl"
    rows = []
    for i in range(5):
        target = f"tests/test_{i % 2}.py"
        rows.append(
            json.dumps({
                "tool": "Bash",
                "command": f"pytest {target}",
                "status": "failed",
                "error": f"AssertionError in suite_{i % 2}",
            })
        )
    alt_log.write_text("\n".join(rows) + "\n", encoding="utf-8")

    res = epic_mod.detect_transcript_retry_loop(alt_log, threshold=5)
    assert res["detected"] is True
    assert res["pattern"] == "alternating"
    assert res["consecutive_failures"] == 1
    assert res["window_failures"] == 5
    assert len(res["repeating_signatures"]) == 2
    assert any("tests/test_0.py" in s for s in res["repeating_signatures"])
    assert any("tests/test_1.py" in s for s in res["repeating_signatures"])

    # Consecutive loop exposes pattern="consecutive" and repeating_signatures=[sig]
    consec_log = tmp_path / "consecutive_a.jsonl"
    consec_log.write_text(
        "\n".join(
            json.dumps({"tool": "Bash", "command": "pytest tests/test_0.py", "status": "failed", "error": "boom"})
            for _ in range(5)
        )
        + "\n",
        encoding="utf-8",
    )
    res_c = epic_mod.detect_transcript_retry_loop(consec_log, threshold=5)
    assert res_c["detected"] is True
    assert res_c["pattern"] == "consecutive"
    assert len(res_c["repeating_signatures"]) == 1


def test_non_looping_distinct_errors_abcd_and_recovery_reset(tmp_path: Path) -> None:
    """S1-02: Distinct A/B/C/D errors never false-positive, and any is_error=False resets the sliding window."""
    # 1. Distinct errors A/B/C/D/E/F
    abcd_log = tmp_path / "abcd.jsonl"
    abcd_rows = [
        json.dumps({"tool": "Bash", "command": f"pytest tests/mod_{i}.py", "status": "failed", "error": f"err_{i}"})
        for i in range(6)
    ]
    abcd_log.write_text("\n".join(abcd_rows) + "\n", encoding="utf-8")
    res_abcd = epic_mod.detect_transcript_retry_loop(abcd_log, threshold=4)
    assert res_abcd["detected"] is False
    assert res_abcd["pattern"] == ""
    assert res_abcd["repeating_signatures"] == []

    # 2. Historical pair followed by 4 distinct errors at tail must NOT trigger active alternating loop
    moved_on_log = tmp_path / "moved_on.jsonl"
    moved_rows = [
        json.dumps({"tool": "Bash", "command": "pytest a.py", "status": "failed", "error": "err_a"}),
        json.dumps({"tool": "Bash", "command": "pytest a.py", "status": "failed", "error": "err_a"}),
        json.dumps({"tool": "Bash", "command": "pytest b.py", "status": "failed", "error": "err_b"}),
        json.dumps({"tool": "Bash", "command": "pytest b.py", "status": "failed", "error": "err_b"}),
        json.dumps({"tool": "Bash", "command": "pytest c.py", "status": "failed", "error": "err_c"}),
        json.dumps({"tool": "Bash", "command": "pytest d.py", "status": "failed", "error": "err_d"}),
        json.dumps({"tool": "Bash", "command": "pytest e.py", "status": "failed", "error": "err_e"}),
        json.dumps({"tool": "Bash", "command": "pytest f.py", "status": "failed", "error": "err_f"}),
    ]
    moved_on_log.write_text("\n".join(moved_rows) + "\n", encoding="utf-8")
    res_moved = epic_mod.detect_transcript_retry_loop(moved_on_log, threshold=4)
    assert res_moved["detected"] is False

    # 3. Genuine recovery (is_error=False) clears both streak and sliding failure window
    rec_log = tmp_path / "recovery_alt.jsonl"
    paired_rows: list[str] = []
    for i in range(4):
        cid = f"c{i}"
        paired_rows.append(json.dumps({"type": "tool_use", "id": cid, "name": "Bash", "input": {"command": f"pytest t{i % 2}.py"}}))
        paired_rows.append(json.dumps({"type": "tool_result", "tool_use_id": cid, "is_error": True, "content": f"fail_{i % 2}"}))
    # Successful call resets window!
    paired_rows.append(json.dumps({"type": "tool_use", "id": "ok1", "name": "Bash", "input": {"command": "pytest t0.py"}}))
    paired_rows.append(json.dumps({"type": "tool_result", "tool_use_id": "ok1", "is_error": False, "content": "passed"}))
    # Two more alternating failures after recovery -> below threshold=4
    for i in range(2):
        cid = f"after_{i}"
        paired_rows.append(json.dumps({"type": "tool_use", "id": cid, "name": "Bash", "input": {"command": f"pytest t{i % 2}.py"}}))
        paired_rows.append(json.dumps({"type": "tool_result", "tool_use_id": cid, "is_error": True, "content": f"fail_{i % 2}"}))
    rec_log.write_text("\n".join(paired_rows) + "\n", encoding="utf-8")
    res_rec = epic_mod.detect_transcript_retry_loop(rec_log, threshold=4)
    assert res_rec["detected"] is False
    assert res_rec["window_failures"] == 2
    assert res_rec["consecutive_failures"] == 1


def test_assess_card_liveness_detects_alternating_retry_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep = _init_repo(tmp_path, reclaim_yaml="reclaim:\n  retry_loop_threshold: 4\n")
    epic_mod.new_card(ep, "S1-09", "Alternating thrasher", "S1")
    sid = "conv-alt-thrash-001"
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", sid)
    tx_log = (
        tmp_path
        / "home"
        / ".gemini"
        / "antigravity"
        / "brain"
        / sid
        / ".system_generated"
        / "logs"
        / "transcript.jsonl"
    )
    tx_log.parent.mkdir(parents=True, exist_ok=True)
    tx_log.write_text(
        "\n".join(
            json.dumps({
                "tool": "edit_file",
                "target": f"src/mod_{i % 2}.py",
                "status": "error",
                "error": f"Target string not found in mod_{i % 2}",
            })
            for i in range(4)
        )
        + "\n",
        encoding="utf-8",
    )
    epic_mod.claim_card(
        ep,
        "S1-09",
        agent="alt-thrasher",
        owner_pid=os.getpid(),
        session_tool="antigravity",
        session_id=sid,
    )
    info = epic_mod.assess_card_liveness(ep, epic_mod.parse_card(ep.work / "S1-09.md"), repo_root=repo)
    assert info["stalled"] is True
    assert info["retry_loop_detected"] is True
    assert info["retry_loop_pattern"] == "alternating"
    assert len(info["retry_loop_repeating_signatures"]) == 2
    assert "alternating failures" in info["reason"]
