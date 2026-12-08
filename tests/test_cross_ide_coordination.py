"""Tests for v0.4.1 atomic Cross-IDE Multi-Agent Coordination (epic.py claim / release under POSIX flock)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic


def _make_epic(tmp_path: Path) -> Path:
    ep_dir = tmp_path / "specs" / "EPIC_001_IDE"
    epic.init_epic(ep_dir, "EPIC_001_IDE", "Cross-IDE Coordination", light=False, scope="Multi-IDE CAS test.")
    ep = epic.load_epic(ep_dir)
    epic.new_card(ep, "S1-01", "Shared backend API", "S1", scope="API card.", status="todo")
    epic.new_card(ep, "S1-02", "Held card", "S1", scope="Held card.", status="todo")
    epic.set_card_hold(ep, "S1-02", True, reason="Waiting on review")
    epic.new_card(ep, "S1-03", "Already done card", "S1", scope="Done card.", status="done")
    epic.render_epic(ep)
    return ep_dir


def test_atomic_claim_and_release_guards(tmp_path):
    ep_dir = _make_epic(tmp_path)
    ep = epic.load_epic(ep_dir)

    # 1. Antigravity claims S1-01 cleanly
    epic.claim_card(
        ep,
        "S1-01",
        agent="antigravity-worker-1",
        session_tool="antigravity",
        session_id="ag-conv-1001",
        branch="feat/s1-01",
    )
    cards, _ = epic.load_cards(ep)
    assert cards["S1-01"].status == "in_progress"
    assert cards["S1-01"].opt("agent") == "antigravity-worker-1"
    assert cards["S1-01"].opt("session_tool") == "antigravity"
    assert cards["S1-01"].opt("branch") == "feat/s1-01"

    # 2. Claude Code trying to claim S1-01 MUST be refused with CardClaimedError
    with pytest.raises(epic.CardClaimedError, match="antigravity-worker-1"):
        epic.claim_card(ep, "S1-01", agent="claude-code-1", session_tool="claude-code")

    # 3. Held card and done card cannot be claimed
    with pytest.raises(epic.EosError, match="owner hold"):
        epic.claim_card(ep, "S1-02", agent="codex-1")
    with pytest.raises(epic.EosError, match="closed"):
        epic.claim_card(ep, "S1-03", agent="codex-1")

    # 4. Codex trying to release Antigravity's card with --agent ownership check MUST fail
    with pytest.raises(epic.CardClaimedError, match="antigravity-worker-1"):
        epic.release_card(ep, "S1-01", status="done", agent="codex-1", note="Wrong owner")

    # 5. Antigravity releases its own card cleanly -> status done & agent cleared
    epic.release_card(
        ep,
        "S1-01",
        status="done",
        agent="antigravity-worker-1",
        session_id="ag-conv-1001",
        note="Tests green",
    )
    cards, _ = epic.load_cards(ep)
    assert cards["S1-01"].status == "done"
    assert cards["S1-01"].opt("agent") is None
    assert epic.is_card_claimed(cards["S1-01"]) is False


def test_concurrent_multi_ide_subprocesses_strictly_one_winner(tmp_path):
    """Spawn 4 parallel CLI processes (Antigravity, Claude Code, Codex, Cursor) racing to claim S1-01."""
    ep_dir = _make_epic(tmp_path)
    epic_cli = str(FRAMEWORK / "epic.py")

    contenders = [
        ("antigravity-1", {"ANTIGRAVITY_CONVERSATION_ID": "ag-race-0001"}),
        ("claude-code-1", {"CLAUDE_SESSION_ID": "cc-race-0002"}),
        ("codex-1", {"CODEX_SESSION_ID": "cx-race-0003"}),
        ("cursor-1", {"CURSOR_SESSION_ID": "cu-race-0004"}),
    ]

    procs: list[tuple[str, subprocess.Popen]] = []
    for agent_name, extra_env in contenders:
        env = {k: v for k, v in os.environ.items() if k not in (
            "ANTIGRAVITY_CONVERSATION_ID", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID",
            "CODEX_SESSION_ID", "CODEX_THREAD_ID", "CURSOR_SESSION_ID", "CURSOR_TRACE_ID",
        )}
        env.update(extra_env)
        p = subprocess.Popen(
            [
                sys.executable,
                epic_cli,
                "claim",
                "S1-01",
                "--epic",
                str(ep_dir),
                "--agent",
                agent_name,
                "--note",
                f"Race claim by {agent_name}",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        procs.append((agent_name, p))

    winners: list[str] = []
    losers: list[tuple[str, str]] = []
    for agent_name, p in procs:
        out, err = p.communicate(timeout=20)
        if p.returncode == 0:
            winners.append(agent_name)
        else:
            losers.append((agent_name, err))

    assert len(winners) == 1, f"Expected strictly 1 winner in 4-IDE race, got {winners}"
    assert len(losers) == 3
    for _name, err in losers:
        assert "already claimed" in err

    # Verify card on disk cleanly matches the single winner and passes strict validation
    ep = epic.load_epic(ep_dir)
    cards, _ = epic.load_cards(ep)
    assert cards["S1-01"].opt("agent") == winners[0]
    assert cards["S1-01"].status == "in_progress"
    assert cards["S1-01"].opt("session_id")
