"""Tests for Wave-2 transcript retry-loop parser parity and EPIC_026_AUT closeout (S1-06)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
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
    (repo / "eos" / "eos_repo_config.yaml").write_text("worktree:\n  enabled: false\n" + reclaim_yaml, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_W2T"
    epic_mod.init_epic(ep_dir, "EPIC_001_W2T", "Wave-2 Transcript Epic", scope="Test Wave-2 transcript parity.")
    ep = epic_mod.load_epic(ep_dir)
    _git(repo, "add", ".gitignore", "eos", "specs", "src")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def test_wave2_opencode_part_state_retry_loop_and_recovery(tmp_path: Path) -> None:
    log = tmp_path / "opencode.jsonl"
    lines: list[str] = []
    for i in range(4):
        lines.append(json.dumps({
            "type": "tool_use",
            "part": {
                "type": "tool",
                "callID": f"oc_{i}",
                "tool": "bash",
                "state": {
                    "status": "running",
                    "input": {"command": "pytest -q tests/test_core.py"},
                },
            },
        }))
        lines.append(json.dumps({
            "type": "tool_use",
            "part": {
                "type": "tool",
                "callID": f"oc_{i}",
                "tool": "bash",
                "state": {
                    "status": "error",
                    "input": {"command": "pytest -q tests/test_core.py"},
                    "error": f"2026-12-10T10:0{i}:00Z Command failed with exit code 1",
                    "metadata": {"exit": 1},
                },
            },
        }))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    res = epic_mod.detect_transcript_retry_loop(log, threshold=4)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 4
    assert res["tool"] == "bash"
    assert "bash|pytest -q tests/test_core.py|" in res["signature"]

    # Completed exit=0 resets streak to 0
    lines.append(json.dumps({
        "type": "tool_use",
        "part": {
            "type": "tool",
            "callID": "oc_ok",
            "tool": "edit",
            "state": {
                "status": "completed",
                "input": {"filePath": "src/app.py"},
                "output": "Updated",
                "metadata": {"exit": 0},
            },
        },
    }))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    res_ok = epic_mod.detect_transcript_retry_loop(log, threshold=4)
    assert res_ok["detected"] is False
    assert res_ok["consecutive_failures"] == 0


def test_wave2_openhands_action_observation_retry_loop(tmp_path: Path) -> None:
    log = tmp_path / "openhands.jsonl"
    lines: list[str] = []
    for i in range(4):
        act_id = 100 + i * 2
        lines.append(json.dumps({
            "id": act_id,
            "source": "agent",
            "action": "run",
            "args": {"command": "ruff check src/"},
        }))
        lines.append(json.dumps({
            "id": act_id + 1,
            "cause": act_id,
            "source": "environment",
            "observation": "run",
            "content": f"pid={9000 + i} F401 unused import",
            "extras": {"exit_code": 1, "command": "ruff check src/"},
        }))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    res = epic_mod.detect_transcript_retry_loop(log, threshold=4)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 4
    assert res["tool"] == "run"
    assert "run|ruff check src/|" in res["signature"]

    # Also test ObservationEvent dict shape with observation: "error"
    obs_err = tmp_path / "openhands_obs_err.jsonl"
    obs_lines = [
        json.dumps({
            "kind": "ObservationEvent",
            "tool_call_id": f"oh_{i}",
            "observation": {"kind": "CmdOutputObservation", "command": "make build", "exit_code": 2, "content": "build failed"},
        })
        for i in range(3)
    ]
    obs_err.write_text("\n".join(obs_lines) + "\n", encoding="utf-8")
    res_obs = epic_mod.detect_transcript_retry_loop(obs_err, threshold=3)
    assert res_obs["detected"] is True
    assert res_obs["consecutive_failures"] == 3
    assert "make build" in res_obs["signature"]


def test_wave2_cline_say_and_tool_result_retry_loop(tmp_path: Path) -> None:
    log = tmp_path / "cline.jsonl"
    lines: list[str] = []
    for i in range(4):
        lines.append(json.dumps({"type": "say", "say": "command", "text": "npm test", "ts": 1700000000 + i}))
        lines.append(json.dumps({
            "type": "say",
            "say": "command_output",
            "text": f"2026-12-10T11:0{i}:00Z Exited with code 1\nTest suite failed",
        }))
        # Cline assistant prose/reasoning must not reset streak
        lines.append(json.dumps({"type": "say", "say": "text", "text": "Trying again..."}))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    res = epic_mod.detect_transcript_retry_loop(log, threshold=4)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 4
    assert res["tool"] == "command"

    # Cline tool_call + tool_result with success: false
    log2 = tmp_path / "cline_tool.jsonl"
    lines2: list[str] = []
    for i in range(3):
        lines2.append(json.dumps({
            "type": "tool_call",
            "call_id": f"cl_{i}",
            "tool_name": "replace_in_file",
            "arguments": {"path": "src/app.py"},
        }))
        lines2.append(json.dumps({
            "type": "tool_result",
            "call_id": f"cl_{i}",
            "success": False,
            "error": "Search block not found",
        }))
    log2.write_text("\n".join(lines2) + "\n", encoding="utf-8")
    res2 = epic_mod.detect_transcript_retry_loop(log2, threshold=3)
    assert res2["detected"] is True
    assert res2["consecutive_failures"] == 3
    assert res2["tool"] == "replace_in_file"
    assert "replace_in_file|src/app.py|" in res2["signature"]


def test_wave2_roo_code_params_and_exit_code_retry_loop(tmp_path: Path) -> None:
    log = tmp_path / "roo.jsonl"
    lines: list[str] = []
    for i in range(3):
        lines.append(json.dumps({
            "type": "tool_call",
            "id": f"roo_{i}",
            "tool": "execute_command",
            "params": {"command": "cargo test"},
        }))
        lines.append(json.dumps({
            "type": "tool_result",
            "tool_use_id": f"roo_{i}",
            "result": {"exitCode": 101, "stderr": "error[E0425]: cannot find value"},
        }))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    res = epic_mod.detect_transcript_retry_loop(log, threshold=3)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 3
    assert res["tool"] == "execute_command"
    assert "execute_command|cargo test|" in res["signature"]


def test_wave2_goose_tool_request_response_and_bounded_tail(tmp_path: Path) -> None:
    log = tmp_path / "goose.jsonl"
    padding = json.dumps({
        "role": "user",
        "content": [{"type": "text", "text": "A" * 1024}],
    })
    lines: list[str] = [padding] * 80  # > 80 KiB to exercise 64 KiB tail seek
    for i in range(4):
        lines.append(json.dumps({
            "role": "assistant",
            "content": [{
                "type": "toolRequest",
                "id": f"gs_{i}",
                "toolCall": {
                    "status": "ok",
                    "value": {
                        "name": "developer__shell",
                        "arguments": {"command": "pytest tests/test_api.py"},
                    },
                },
            }],
        }))
        lines.append(json.dumps({
            "role": "user",
            "content": [{
                "type": "toolResponse",
                "id": f"gs_{i}",
                "toolResult": {
                    "status": "error",
                    "isError": True,
                    "error": "Command exited with code 1",
                    "value": [{"type": "text", "text": "AssertionError in test_api"}],
                },
            }],
        }))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    res = epic_mod.detect_transcript_retry_loop(log, threshold=4, max_tail_bytes=65536)
    assert res["detected"] is True
    assert res["consecutive_failures"] == 4
    assert res["tool"] == "developer__shell"
    assert "developer__shell|pytest tests/test_api.py|" in res["signature"]

    # Non-error Goose toolResponse must not false-positive even with exit-code text
    ok_log = tmp_path / "goose_ok.jsonl"
    ok_lines = [
        json.dumps({
            "role": "user",
            "content": [{
                "type": "toolResponse",
                "id": "gs_ok",
                "toolResult": {
                    "status": "success",
                    "value": {
                        "isError": False,
                        "content": [{"type": "text", "text": "Log says Command exited with code 1 yesterday"}],
                    },
                },
            }],
        })
    ]
    ok_log.write_text("\n".join(ok_lines) + "\n", encoding="utf-8")
    res_ok = epic_mod.detect_transcript_retry_loop(ok_log, threshold=1)
    assert res_ok["detected"] is False


def test_wave2_local_transcript_path_and_reclaim_integration(tmp_path: Path) -> None:
    home = tmp_path / "home"
    sid = "sess-wave2-42"

    expected = {
        "opencode": home / ".local" / "share" / "opencode" / "sessions" / f"{sid}.jsonl",
        "openhands": home / ".openhands" / "sessions" / f"{sid}.jsonl",
        "cline": home / ".cline" / "tasks" / sid / "api_conversation_history.jsonl",
        "roo": home / ".roo-code" / "tasks" / sid / "api_conversation_history.jsonl",
        "goose": home / ".config" / "goose" / "sessions" / f"{sid}.jsonl",
    }
    for tool_name, path in expected.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"ok": true}\n', encoding="utf-8")
        assert epic_mod._local_transcript_path(sid, tool_name) == path

    # End-to-end liveness + reclaim with OpenCode transcript
    repo, ep = _init_repo(tmp_path, reclaim_yaml="reclaim:\n  auto_reclaim_enabled: true\n  retry_loop_threshold: 3\n")
    epic_mod.new_card(ep, "S1-01", "OpenCode loop card", "S1")
    expected["opencode"].write_text(
        "\n".join(
            json.dumps({
                "type": "tool_use",
                "part": {
                    "type": "tool",
                    "callID": f"oc_e2e_{i}",
                    "tool": "bash",
                    "state": {
                        "status": "error",
                        "input": {"command": "pytest"},
                        "error": "exit_code=1",
                    },
                },
            })
            for i in range(3)
        ) + "\n",
        encoding="utf-8",
    )
    epic_mod.claim_card(
        ep,
        "S1-01",
        agent="oc-worker",
        owner_pid=os.getpid(),
        session_tool="opencode",
        session_id=sid,
    )
    liveness = epic_mod.assess_card_liveness(ep, epic_mod.parse_card(ep.work / "S1-01.md"), repo_root=repo)
    assert liveness["retry_loop_detected"] is True
    assert liveness["retry_loop_count"] == 3
    reclaimed = epic_mod.sweep_stale_claims(ep, repo_root=repo, dry_run=False)
    assert len(reclaimed) == 1
    assert reclaimed[0]["card_id"] == "S1-01"


def test_epic_026_aut_closed_complete_and_strict_valid() -> None:
    epic_026 = ROOT / "specs" / "EPIC_026_AUT"
    ep = epic_mod.load_epic(epic_026)
    epic_text = (ep.eos / "EPIC.md").read_text(encoding="utf-8")
    assert "\nstatus: complete\n" in epic_text
    cards, errs = epic_mod.load_cards(ep)
    assert errs == []
    open_cards = [cid for cid, c in cards.items() if c.status in ("todo", "in_progress", "blocked", "deferred")]
    assert open_cards == []
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "validate", "--epic", str(epic_026), "--strict"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_iter_transcript_records_bounds_deeply_nested_jsonl() -> None:
    nested: dict[str, object] = {"type": "tool_call", "tool": "bash", "command": "echo ok"}
    for _ in range(50):
        nested = {"payload": nested}
    recs = epic_mod._iter_transcript_records(nested)
    assert isinstance(recs, list) and len(recs) == 1
