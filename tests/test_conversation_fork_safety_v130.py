"""Tests for EOS v1.3.0 Conversation Forking Safety (`S1-02`):

- Pure formalizable gate `evaluate_forked_session_gate` (all 64 truth-table combinations)
- `ForkedSessionError` (CLI exit code 2) on forked `claim` re-claim/expand & `release`
- Matching `session_id` & legacy missing-`session_id` backward compatibility
- Explicit `reclaim` recovery & `session_id` update
- `.eos-board/presence.json` multi-session recording & `board presence` surfacing
- Fork-aware operating rules & `check-rules --strict` parity
"""

from __future__ import annotations

import itertools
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

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_rules_lint  # noqa: E402
import epic as epic_mod  # noqa: E402

_SESSION_ENV_VARS = (
    "CNS_SESSION_ID",
    "ANTIGRAVITY_CONVERSATION_ID",
    "CLAUDE_SESSION_ID",
    "CLAUDE_CODE_SESSION_ID",
    "CODEX_SESSION_ID",
    "CODEX_THREAD_ID",
    "CURSOR_SESSION_ID",
    "CURSOR_TRACE_ID",
)


def _clean_env(monkeypatch: pytest.MonkeyPatch | None = None, **extra: str) -> dict[str, str]:
    if monkeypatch is not None:
        for k in _SESSION_ENV_VARS:
            monkeypatch.delenv(k, raising=False)
        for k, v in extra.items():
            monkeypatch.setenv(k, v)
    env = {k: v for k, v in os.environ.items() if k not in _SESSION_ENV_VARS}
    env.update(extra)
    return env


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo_with_epic(tmp_path: Path, name: str = "fork_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    (repo / "app").mkdir(parents=True)
    (repo / "app" / "core.py").write_text("def run(): return 1\n", encoding="utf-8")
    (repo / "app" / "extra.py").write_text("def extra(): return 2\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")

    install = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "install.py"), "--destination", str(repo)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert install.returncode == 0
    (repo / ".gitignore").write_text(".eos-site/\n.eos-chat/\n.eos-board/\n**/.eos.lock\n", encoding="utf-8")

    epic_dir = repo / "specs" / "EPIC_001_FRK"
    epic_py = str(repo / "cns" / "epic.py")
    subprocess.run(
        [sys.executable, epic_py, "init", "--epic", str(epic_dir), "--id", "EPIC_001_FRK", "--title", "Fork Safety"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, epic_py, "new", "S1-01", "--epic", str(epic_dir), "--stage", "S1", "--title", "Primary task", "--owns-paths", "app/core.py"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, epic_py, "new", "S1-02", "--epic", str(epic_dir), "--stage", "S1", "--title", "Secondary task", "--owns-paths", "app/extra.py"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo, epic_dir


def test_evaluate_forked_session_gate_exhaustive_truth_table() -> None:
    counts = {"deny_other_agent": 0, "deny_forked_session_collision": 0, "allow": 0}
    for (
        card_has_agent,
        agent_matches,
        card_has_session,
        caller_has_session,
        session_matches,
        explicit_reclaim,
    ) in itertools.product([False, True], repeat=6):
        verdict = epic_mod.evaluate_forked_session_gate(
            card_has_agent,
            agent_matches,
            card_has_session,
            caller_has_session,
            session_matches,
            explicit_reclaim,
        )
        assert verdict in counts
        counts[verdict] += 1

        if card_has_agent and not agent_matches:
            assert verdict == "deny_other_agent"
        elif (
            card_has_agent
            and agent_matches
            and card_has_session
            and caller_has_session
            and not session_matches
            and not explicit_reclaim
        ):
            assert verdict == "deny_forked_session_collision"
        else:
            assert verdict == "allow"

    assert sum(counts.values()) == 64
    assert counts["deny_other_agent"] == 16
    assert counts["deny_forked_session_collision"] == 1
    assert counts["allow"] == 47


def test_detect_session_context_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    assert epic_mod._detect_session_context() == ""

    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", "ag-parent-1111")
    assert epic_mod._detect_session_context() == "ag-parent-1111"

    monkeypatch.setenv("CNS_SESSION_ID", "eos-override-2222")
    assert epic_mod._detect_session_context() == "eos-override-2222"

    assert epic_mod._detect_session_context("  explicit-3333  ") == "explicit-3333"


def test_forked_session_collision_cli_exit_2_on_reclaim_and_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_env(monkeypatch)
    repo, epic_dir = _init_repo_with_epic(tmp_path, "cli_collision")
    epic_py = str(repo / "cns" / "epic.py")
    parent_env = _clean_env(ANTIGRAVITY_CONVERSATION_ID="conv-parent-aaa111")
    fork_env = _clean_env(ANTIGRAVITY_CONVERSATION_ID="conv-forked-bbb222")

    # 1. Parent session claims S1-01
    c1 = subprocess.run(
        [sys.executable, epic_py, "claim", "S1-01", "--agent", "antigravity-1", "--epic", str(epic_dir)],
        cwd=repo,
        env=parent_env,
        capture_output=True,
        text=True,
    )
    assert c1.returncode == 0, c1.stderr

    ep = epic_mod.load_epic(epic_dir)
    cards, _ = epic_mod.load_cards(ep)
    assert cards["S1-01"].opt("session_id") == "conv-parent-aaa111"
    assert cards["S1-01"].opt("claimed_session_id") == "conv-parent-aaa111"
    assert epic_mod.validate_card_schema(cards["S1-01"]) == []

    # 2. Forked session with SAME --agent tries to expand owns_paths / re-claim -> exit 2!
    c_fork = subprocess.run(
        [
            sys.executable,
            epic_py,
            "claim",
            "S1-01",
            "--agent",
            "antigravity-1",
            "--owns-paths",
            "app/extra.py",
            "--epic",
            str(epic_dir),
        ],
        cwd=repo,
        env=fork_env,
        capture_output=True,
        text=True,
    )
    assert c_fork.returncode == 2
    assert "Forked session collision" in c_fork.stderr
    assert "board presence" in c_fork.stderr
    assert "--agent" in c_fork.stderr
    assert "reclaim" in c_fork.stderr

    # 3. Forked session with SAME --agent tries to release parent's card -> exit 2!
    r_fork = subprocess.run(
        [
            sys.executable,
            epic_py,
            "release",
            "S1-01",
            "--agent",
            "antigravity-1",
            "--status",
            "done",
            "--epic",
            str(epic_dir),
        ],
        cwd=repo,
        env=fork_env,
        capture_output=True,
        text=True,
    )
    assert r_fork.returncode == 2
    assert "Forked session collision" in r_fork.stderr

    # 4. Different --agent still raises CardClaimedError (exit 1)
    c_other = subprocess.run(
        [sys.executable, epic_py, "claim", "S1-01", "--agent", "antigravity-fork-2", "--epic", str(epic_dir)],
        cwd=repo,
        env=fork_env,
        capture_output=True,
        text=True,
    )
    assert c_other.returncode == 1
    assert "already claimed by antigravity-1" in c_other.stderr

    # 5. Matching parent session succeeds on owns_paths expand AND release
    c_same = subprocess.run(
        [
            sys.executable,
            epic_py,
            "claim",
            "S1-01",
            "--agent",
            "antigravity-1",
            "--owns-paths",
            "app/extra.py",
            "--epic",
            str(epic_dir),
        ],
        cwd=repo,
        env=parent_env,
        capture_output=True,
        text=True,
    )
    assert c_same.returncode == 0, c_same.stderr

    r_same = subprocess.run(
        [
            sys.executable,
            epic_py,
            "release",
            "S1-01",
            "--agent",
            "antigravity-1",
            "--status",
            "done",
            "--note",
            "Parent finished",
            "--epic",
            str(epic_dir),
        ],
        cwd=repo,
        env=parent_env,
        capture_output=True,
        text=True,
    )
    assert r_same.returncode == 0, r_same.stderr

    cards_done, _ = epic_mod.load_cards(ep)
    assert cards_done["S1-01"].status == "done"
    assert cards_done["S1-01"].opt("agent") is None
    assert cards_done["S1-01"].opt("claimed_session_id") is None
    assert cards_done["S1-01"].opt("session_id") == "conv-parent-aaa111"
    assert epic_mod.validate_card_schema(cards_done["S1-01"]) == []


def test_python_api_session_id_override_and_legacy_compatibility(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_env(monkeypatch)
    repo, epic_dir = _init_repo_with_epic(tmp_path, "legacy_compat")
    ep = epic_mod.load_epic(epic_dir)

    # Case A: Parent claims with explicit session_id; forked session raises ForkedSessionError
    epic_mod.claim_card(ep, "S1-01", agent="codex-1", session_id="cx-parent-1")
    with pytest.raises(epic_mod.ForkedSessionError):
        epic_mod.claim_card(ep, "S1-01", agent="codex-1", session_id="cx-fork-2", owns_paths=["app/extra.py"])
    with pytest.raises(epic_mod.ForkedSessionError):
        epic_mod.release_card(ep, "S1-01", agent="codex-1", session_id="cx-fork-2", status="done")

    # Legacy caller WITHOUT session_id remains 100% backward-compatible on same agent
    epic_mod.claim_card(ep, "S1-01", agent="codex-1", owns_paths=["app/extra.py"])
    epic_mod.release_card(ep, "S1-01", agent="codex-1", status="todo", note="Back to todo")
    cards_todo, _ = epic_mod.load_cards(ep)
    assert cards_todo["S1-01"].opt("claimed_session_id") is None

    # Case B: Legacy claim WITHOUT session_id stays compatible even if subsequent caller has a session_id
    epic_mod.claim_card(ep, "S1-02", agent="legacy-agent")
    cards_leg, _ = epic_mod.load_cards(ep)
    assert cards_leg["S1-02"].opt("claimed_session_id") is None

    # Subsequent call with a session_id is allowed because card had no claimed_session_id
    epic_mod.claim_card(ep, "S1-02", agent="legacy-agent", session_id="sess-adopted-1", owns_paths=["app/core.py"])
    epic_mod.release_card(ep, "S1-02", agent="legacy-agent", session_id="sess-adopted-1", status="done")

    # Case C: Pre-v1.3.0 card with session_id set and NO claimed_session_id key still fences forks
    epic_mod.claim_card(ep, "S1-01", agent="legacy-key-agent")
    card_path = ep.work / "S1-01.md"
    raw_txt = card_path.read_text(encoding="utf-8")
    lines = [ln for ln in raw_txt.splitlines() if not ln.startswith("claimed_session_id:")]
    # Inject session_id without claimed_session_id
    out_lines: list[str] = []
    inserted = False
    for ln in lines:
        out_lines.append(ln)
        if ln.startswith("agent:") and not inserted:
            out_lines.append("session_id: legacy-sess-111")
            inserted = True
    card_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

    with pytest.raises(epic_mod.ForkedSessionError):
        epic_mod.release_card(ep, "S1-01", agent="legacy-key-agent", session_id="legacy-sess-222", status="done")


def test_explicit_reclaim_recovers_and_updates_session_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_env(monkeypatch)
    repo, epic_dir = _init_repo_with_epic(tmp_path, "reclaim_recovery")
    epic_py = str(repo / "cns" / "epic.py")
    ep = epic_mod.load_epic(epic_dir)

    # Parent claims S1-01 under parent session
    epic_mod.claim_card(ep, "S1-01", agent="claude-1", session_id="cc-parent-100")

    # Forked session hits collision on direct claim
    with pytest.raises(epic_mod.ForkedSessionError):
        epic_mod.claim_card(ep, "S1-01", agent="claude-1", session_id="cc-fork-200")

    # Explicit reclaim via CLI recovers cleanly and records new session_id
    rec = subprocess.run(
        [
            sys.executable,
            epic_py,
            "reclaim",
            "S1-01",
            "--by",
            "claude-1",
            "--reason",
            "Parent session crashed",
            "--force",
            "--to-status",
            "todo",
            "--session-id",
            "cc-fork-200",
            "--epic",
            str(epic_dir),
        ],
        cwd=repo,
        env=_clean_env(CLAUDE_SESSION_ID="cc-fork-200"),
        capture_output=True,
        text=True,
    )
    assert rec.returncode == 0, rec.stderr

    cards_after_rec, _ = epic_mod.load_cards(ep)
    assert cards_after_rec["S1-01"].status == "todo"
    assert cards_after_rec["S1-01"].opt("agent") is None
    assert cards_after_rec["S1-01"].opt("claimed_session_id") is None
    assert cards_after_rec["S1-01"].opt("session_id") == "cc-fork-200"
    assert epic_mod.card_claim_epoch(cards_after_rec["S1-01"]) == 2

    # Now forked session claims and releases cleanly under cc-fork-200
    epic_mod.claim_card(ep, "S1-01", agent="claude-1", session_id="cc-fork-200")
    cards_reclaimed, _ = epic_mod.load_cards(ep)
    assert cards_reclaimed["S1-01"].opt("claimed_session_id") == "cc-fork-200"
    epic_mod.release_card(ep, "S1-01", agent="claude-1", session_id="cc-fork-200", status="done")

    # Also verify explicit_reclaim=True on claim_card directly
    epic_mod.claim_card(ep, "S1-02", agent="codex-a", session_id="cx-parent-1")
    epic_mod.claim_card(ep, "S1-02", agent="codex-a", session_id="cx-fork-2", explicit_reclaim=True)
    cards_exp, _ = epic_mod.load_cards(ep)
    assert cards_exp["S1-02"].opt("claimed_session_id") == "cx-fork-2"
    # explicit_reclaim=True still refuses a different agent
    with pytest.raises(epic_mod.CardClaimedError):
        epic_mod.claim_card(ep, "S1-02", agent="codex-other", session_id="cx-fork-3", explicit_reclaim=True)


def test_board_presence_records_and_surfaces_distinct_forked_sessions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_env(monkeypatch)
    repo, epic_dir = _init_repo_with_epic(tmp_path, "presence_forks")
    epic_py = str(repo / "cns" / "epic.py")

    # Parent records presence via claim
    c1 = subprocess.run(
        [sys.executable, epic_py, "claim", "S1-01", "--agent", "antigravity-1", "--epic", str(epic_dir)],
        cwd=repo,
        env=_clean_env(ANTIGRAVITY_CONVERSATION_ID="conv-parent-1111"),
        capture_output=True,
        text=True,
    )
    assert c1.returncode == 0, c1.stderr

    # Forked session (even with same agent handle via heartbeat) does NOT clobber parent entry!
    hb = subprocess.run(
        [
            sys.executable,
            epic_py,
            "board",
            "heartbeat",
            "--agent",
            "antigravity-1",
            "--epic",
            "EPIC_001_FRK",
            "--note",
            "Forked inspection",
            "--session-id",
            "conv-fork-2222",
        ],
        cwd=repo,
        env=_clean_env(ANTIGRAVITY_CONVERSATION_ID="conv-fork-2222"),
        capture_output=True,
        text=True,
    )
    assert hb.returncode == 0, hb.stderr

    pres_file = cns_config.resolve_repo_state_dir(repo, ".cns-board") / "presence.json"
    raw_pres = json.loads(pres_file.read_text(encoding="utf-8"))
    sessions = raw_pres["sessions"]
    assert len(sessions) == 2
    recorded_sids = {rec.get("session_id") for rec in sessions.values()}
    assert recorded_sids == {"conv-parent-1111", "conv-fork-2222"}

    # CLI board presence surfaces both distinct sessions with sid tags
    pres_cli = subprocess.run(
        [sys.executable, epic_py, "board", "presence"],
        cwd=repo,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "sid:conv-parent-" in pres_cli.stdout
    assert "sid:conv-fork-22" in pres_cli.stdout

    # active_peer_summary treats two distinct session_ids on same agent as >= 2 active sessions
    summary = cns_board.active_peer_summary(repo, for_agent="antigravity-1")
    assert summary["should_surface"] is True
    banner = "\n".join(cns_board.format_peer_banner(summary))
    assert "ACTIVE CROSS-SESSION PRESENCE (2):" in banner
    assert "sid:conv-parent-" in banner
    assert "sid:conv-fork-22" in banner


def test_fork_aware_rules_text_and_check_rules_strict() -> None:
    doc_paths = [
        ROOT / "instructions" / "CNS_AGENT_RULES.md",
        ROOT / "instructions" / "AGENTS.example.md",
        ROOT / "plugins" / "antigravity-swarmcns" / "skills" / "cns-workflow" / "SKILL.md",
    ]
    for path in doc_paths:
        txt = path.read_text(encoding="utf-8")
        assert "Conversation Forking Discipline" in txt, path
        assert "Fork in Current Folder" in txt, path
        assert "Fork in New Git Worktree" in txt, path
        assert "board presence" in txt, path
        assert "git worktree list" in txt, path
        assert "ForkedSessionError" in txt, path
        assert "--agent" in txt, path
        assert "/swarm" in txt, path
        assert "DOC-08" in txt, path

    report = cns_rules_lint.lint_repo_rules(
        ROOT,
        extra_files=[str(p) for p in doc_paths],
    )
    assert report["ok"] is True, report
    assert report["strict_ok"] is True, report


def test_sessionless_claim_clears_stale_session_id_from_prior_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: a legacy sessionless claim on a previously session-claimed card must clear stale session_id."""
    _clean_env(monkeypatch)
    _repo, ep_dir = _init_repo_with_epic(tmp_path / "repo_stale_sid")
    ep = epic_mod.load_epic(ep_dir)

    # 1. Agent A claims with sess-OLD and releases back to todo (leaving session_id for historical lookup)
    epic_mod.claim_card(ep, "S1-01", agent="agent-A", session_id="sess-OLD")
    epic_mod.release_card(ep, "S1-01", agent="agent-A", status="todo", note="handoff", session_id="sess-OLD")

    # 2. Legacy Agent B claims WITHOUT a session_id — stale session_id must be cleared
    epic_mod.claim_card(ep, "S1-01", agent="agent-B")
    card = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    assert card.opt("claimed_session_id") is None
    assert card.opt("session_id") is None

    # 3. Agent B later re-claims / releases with sess-NEW — must NOT raise false ForkedSessionError
    epic_mod.claim_card(ep, "S1-01", agent="agent-B", owns_paths=["src/extra.py"], session_id="sess-NEW")
    epic_mod.release_card(ep, "S1-01", agent="agent-B", status="todo", note="clean release", session_id="sess-NEW")
