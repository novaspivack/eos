"""Tests for EOS v1.1.0 direct-to-live-swarm messaging (`board post --to-epic`),
offline fail-closed / `--allow-offline`, `--json` output, and the new
Direct-to-Live-Swarm Messaging & Proactive Multi-Swarm Program Orchestrator rules.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_board  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _setup_repo(tmp_path: Path, name: str = "direct_msg_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev User")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "install.py"), "--destination", str(repo)],
        check=True,
        capture_output=True,
        text=True,
    )
    (repo / ".gitignore").write_text(".eos-site/\n.eos-chat/\n.eos-board/\n**/.eos.lock\n", encoding="utf-8")
    epic_dir = repo / "specs" / "EPIC_001_MSG"
    epic_py = str(repo / "eos" / "epic.py")
    subprocess.run(
        [sys.executable, epic_py, "init", "--epic", str(epic_dir), "--id", "EPIC_001_MSG", "--title", "Messaging Test"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo, epic_dir


def test_to_epic_single_active_agent_and_path_normalization(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo, _ = _setup_repo(tmp_path, "single_agent")
    # Record presence with a full path variant
    eos_board.record_presence(
        repo,
        agent="claude-api",
        role="standalone",
        epic="specs/INCOMPLETE/IN-PROCESS/EPIC_001_MSG/",
        card="S1-01",
    )

    rc = epic_mod.main(
        [
            "board",
            "post",
            "--repo",
            str(repo),
            "--from",
            "owner",
            "--sender-type",
            "human_owner",
            "--to-epic",
            "EPIC_001_MSG",
            "--kind",
            "directive",
            "--priority",
            "high",
            "--message",
            "Run rate-limit tests before merging.",
            "--json",
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["id"].startswith("MSG-")
    assert payload["to"] == "@claude-api"
    assert payload["epic"] == "EPIC_001_MSG"
    assert payload["resolved_recipients"] == ["claude-api"]
    assert payload["offline_fallback"] is False

    # Reverse path normalization: presence stores bare ID, --to-epic passes specs/EPIC_001_MSG/_eos
    eos_board.record_presence(repo, agent="codex-qa", role="standalone", epic="EPIC_002_UI")
    rc2 = epic_mod.main(
        [
            "board",
            "post",
            "--repo",
            str(repo),
            "--from",
            "owner",
            "--to-epic",
            "specs/EPIC_002_UI/_eos",
            "--kind",
            "handoff",
            "--message",
            "UI tests ready",
        ]
    )
    assert rc2 == 0
    out2 = capsys.readouterr().out
    assert "posted MSG-" in out2
    assert "owner -> @codex-qa" in out2
    assert "epic=EPIC_002_UI" in out2
    assert "@codex-qa" in out2


def test_to_epic_coordinator_preference_and_id_fallback(tmp_path: Path) -> None:
    repo, _ = _setup_repo(tmp_path, "coord_pref")
    eos_board.record_presence(repo, agent="worker-a", role="worker", epic="EPIC_001_MSG")
    eos_board.record_presence(repo, agent="ag-lead", role="coordinator", epic="specs/EPIC_001_MSG")
    eos_board.record_presence(repo, agent="worker-b", role="standalone", epic="EPIC_001_MSG")

    entry = eos_board.post_message(
        repo,
        from_agent="program-lead",
        to_epic="EPIC_001_MSG",
        kind="directive",
        priority="high",
        message="Hold deploy until gate check completes.",
    )
    assert entry["to"] == "@ag-lead"
    assert entry["epic"] == "EPIC_001_MSG"
    assert entry["resolved_recipients"] == ["ag-lead"]
    assert entry["offline_fallback"] is False

    # Agent ID containing "coordinator" also wins coordinator preference even if role is standalone
    eos_board.record_presence(repo, agent="solo-helper", role="standalone", epic="EPIC_003_API")
    eos_board.record_presence(repo, agent="api-coordinator", role="standalone", epic="EPIC_003_API")
    entry2 = eos_board.post_message(
        repo,
        from_agent="owner",
        to_epic="EPIC_003_API",
        message="Freeze OpenAPI schema",
    )
    assert entry2["to"] == "@api-coordinator"
    assert entry2["resolved_recipients"] == ["api-coordinator"]


def test_to_epic_multi_non_coordinator_agents_targets_all_with_epic(tmp_path: Path) -> None:
    repo, _ = _setup_repo(tmp_path, "multi_agents")
    eos_board.record_presence(repo, agent="claude-1", role="standalone", epic="EPIC_001_MSG")
    eos_board.record_presence(repo, agent="codex-1", role="worker", epic="specs/EPIC_001_MSG")
    # Unrelated epic agent must NOT be included
    eos_board.record_presence(repo, agent="other-epic-agent", role="coordinator", epic="EPIC_999_OTHER")

    entry = eos_board.post_message(
        repo,
        from_agent="owner",
        to_epic="EPIC_001_MSG",
        kind="directive",
        message="Sync before checkpoint",
    )
    assert entry["to"] == "@all"
    assert entry["epic"] == "EPIC_001_MSG"
    assert set(entry["resolved_recipients"]) == {"claude-1", "codex-1"}
    assert "other-epic-agent" not in entry["resolved_recipients"]
    assert entry["offline_fallback"] is False


def test_to_epic_excludes_sender_and_preserves_sender_presence_epic(tmp_path: Path) -> None:
    repo, _ = _setup_repo(tmp_path, "exclude_sender")
    eos_board.record_presence(repo, agent="coord-sender", role="coordinator", epic="EPIC_001_MSG")
    eos_board.record_presence(repo, agent="peer-helper", role="standalone", epic="EPIC_001_MSG")

    # Sender on EPIC_001_MSG is excluded, so recipient resolves to peer-helper
    entry = eos_board.post_message(
        repo,
        from_agent="coord-sender",
        to_epic="EPIC_001_MSG",
        message="Passing baton",
    )
    assert entry["to"] == "@peer-helper"
    assert entry["resolved_recipients"] == ["peer-helper"]

    # Sender on EPIC_002_SRC messaging --to-epic EPIC_001_MSG keeps its own EPIC_002_SRC presence
    eos_board.record_presence(repo, agent="program-lead", role="program-lead", epic="EPIC_002_SRC")
    eos_board.post_message(
        repo,
        from_agent="program-lead",
        to_epic="EPIC_001_MSG",
        message="Cross-epic check",
    )
    pres = {r["agent"]: r for r in eos_board.list_presence(repo)}
    assert pres["program-lead"]["epic"] == "EPIC_002_SRC"


def test_to_epic_ignores_released_offline_expired_and_fails_closed_unless_allow_offline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ = _setup_repo(tmp_path, "offline_fail_closed")
    eos_board.record_presence(repo, agent="done-agent", status="released", epic="EPIC_001_MSG")
    eos_board.record_presence(repo, agent="off-agent", status="offline", epic="EPIC_001_MSG")
    eos_board.record_presence(repo, agent="stale-agent", status="active", epic="EPIC_001_MSG")

    # Age stale-agent beyond TTL
    bdir = eos_board.board_dir(repo)
    pres_path = bdir / "presence.json"
    data = json.loads(pres_path.read_text(encoding="utf-8"))
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat().replace("+00:00", "Z")
    for rec in data["sessions"].values():
        if rec.get("agent") == "stale-agent":
            rec["last_seen"] = old_ts
    pres_path.write_text(json.dumps(data), encoding="utf-8")

    # Fail closed in Python API
    with pytest.raises(eos_board.NoActiveEpicSessionError) as exc_info:
        eos_board.post_message(
            repo,
            from_agent="owner",
            to_epic="EPIC_001_MSG",
            message="Are you still running?",
        )
    err_msg = str(exc_info.value)
    assert "inbox add" in err_msg
    assert "--allow-offline" in err_msg

    # Fail closed in CLI (non-zero exit code + actionable guidance)
    rc_fail = epic_mod.main(
        [
            "board",
            "post",
            "--repo",
            str(repo),
            "--from",
            "owner",
            "--to-epic",
            "EPIC_001_MSG",
            "--message",
            "Check in",
        ]
    )
    assert rc_fail == 1
    captured = capsys.readouterr()
    assert "No live session is active on epic EPIC_001_MSG" in captured.err
    assert "inbox add" in captured.err
    assert "--allow-offline" in captured.err

    # --allow-offline succeeds intentionally with to=@all and offline_fallback=True
    rc_ok = epic_mod.main(
        [
            "board",
            "post",
            "--repo",
            str(repo),
            "--from",
            "owner",
            "--to-epic",
            "EPIC_001_MSG",
            "--allow-offline",
            "--kind",
            "directive",
            "--message",
            "Queued for next session",
            "--json",
        ]
    )
    assert rc_ok == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["to"] == "@all"
    assert payload["epic"] == "EPIC_001_MSG"
    assert payload["resolved_recipients"] == []
    assert payload["offline_fallback"] is True

    # Paused session IS reachable by --to-epic so owner directives still route while paused
    eos_board.record_presence(repo, agent="paused-coord", status="paused", role="coordinator", epic="EPIC_001_MSG")
    paused_entry = eos_board.post_message(
        repo,
        from_agent="owner",
        sender_type="human_owner",
        to_epic="EPIC_001_MSG",
        kind="directive",
        message="Check in while paused",
    )
    assert paused_entry["to"] == "@paused-coord"
    assert paused_entry["resolved_recipients"] == ["paused-coord"]
    assert paused_entry["offline_fallback"] is False


def test_to_epic_rejects_conflicting_to_or_epic_flags(tmp_path: Path) -> None:
    repo, _ = _setup_repo(tmp_path, "conflicts")
    eos_board.record_presence(repo, agent="ag-1", epic="EPIC_001_MSG")

    rc1 = epic_mod.main(
        [
            "board",
            "post",
            "--repo",
            str(repo),
            "--from",
            "owner",
            "--to",
            "@ag-1",
            "--to-epic",
            "EPIC_001_MSG",
            "--message",
            "Conflicting targets",
        ]
    )
    assert rc1 == 1

    rc2 = epic_mod.main(
        [
            "board",
            "post",
            "--repo",
            str(repo),
            "--from",
            "owner",
            "--to-epic",
            "EPIC_001_MSG",
            "--epic",
            "EPIC_999_OTHER",
            "--message",
            "Conflicting epics",
        ]
    )
    assert rc2 == 1


def test_agent_rules_and_handbook_contain_direct_messaging_and_orchestrator_rules() -> None:
    agent_rules = (ROOT / "instructions" / "EOS_AGENT_RULES.md").read_text(encoding="utf-8")
    agents_example = (ROOT / "instructions" / "AGENTS.example.md").read_text(encoding="utf-8")
    handbook = (ROOT / "docs" / "handbooks" / "LOCAL_METASWARM_HANDBOOK.md").read_text(encoding="utf-8")

    for doc_name, txt in (
        ("instructions/EOS_AGENT_RULES.md", agent_rules),
        ("instructions/AGENTS.example.md", agents_example),
    ):
        # 1. Direct-to-Live-Swarm Messaging Rule
        assert "Message Live Swarms Directly (Never Ask Humans to Copy-Paste Into Running Chats)" in txt, doc_name
        assert "board presence" in txt, doc_name
        assert "--to-epic" in txt, doc_name
        assert "Once you approve, I will post this directly to the running" in txt, doc_name
        assert "board read" in txt, doc_name
        assert "OWNER PRIORITY DIRECTIVES" in txt, doc_name

        # 2. Proactive Multi-Swarm Program Orchestrator Offer (--role program-lead)
        assert "Proactive Multi-Swarm Program Orchestrator Offer (`--role program-lead`)" in txt, doc_name
        assert ">= 2" in txt, doc_name
        assert ".eos-board/presence.json" in txt, doc_name
        assert "## Decisions for you" in txt, doc_name
        assert "15–20 min" in txt, doc_name
        assert "ready-to-paste" in txt, doc_name
        assert "1 standalone swarm" in txt.lower(), doc_name

    # Handbook documents both features cleanly and stays free of internal epic IDs
    assert "--to-epic" in handbook
    assert "--allow-offline" in handbook
    assert "--role program-lead" in handbook
    assert "Program Orchestrator" in handbook
    assert "EPIC_016_I18" not in handbook
    assert "IDE-07" not in handbook

    # Verify handbook TOC anchors resolve to real headings
    toc_anchors = re.findall(r"^\d+\.\s+\[[^\]]+\]\(#([a-z0-9_-]+)\)", handbook, re.MULTILINE)
    assert len(toc_anchors) == 10
    heading_slugs = set()
    for line in handbook.splitlines():
        if line.startswith("## "):
            raw = line[3:].strip().lower()
            cleaned = "".join(ch for ch in raw if ch.isalnum() or ch in (" ", "-", "_"))
            heading_slugs.add(cleaned.replace(" ", "-"))
    for anchor in toc_anchors:
        assert anchor in heading_slugs, f"Missing handbook heading for TOC anchor #{anchor}"
