"""Tests for EOS v1.1.0 direct-to-live-swarm messaging (`board post --to-epic`),
offline fail-closed / `--allow-offline`, `--json` output, and the new
Direct-to-Live-Swarm Messaging & Proactive Multi-Swarm Program Orchestrator rules.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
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
    assert len(toc_anchors) >= 12
    heading_slugs = set()
    for line in handbook.splitlines():
        if line.startswith("## "):
            raw = line[3:].strip().lower()
            cleaned = "".join(ch for ch in raw if ch.isalnum() or ch in (" ", "-", "_"))
            heading_slugs.add(cleaned.replace(" ", "-"))
    for anchor in toc_anchors:
        assert anchor in heading_slugs, f"Missing handbook heading for TOC anchor #{anchor}"


def test_founder_directives_addendum_and_agent_permissions_doc() -> None:
    agent_rules = (ROOT / "instructions" / "EOS_AGENT_RULES.md").read_text(encoding="utf-8")
    agents_example = (ROOT / "instructions" / "AGENTS.example.md").read_text(encoding="utf-8")
    handbook = (ROOT / "docs" / "handbooks" / "LOCAL_METASWARM_HANDBOOK.md").read_text(encoding="utf-8")

    # Part A: All 4 founder directives present in EOS_AGENT_RULES.md, AGENTS.example.md, and LOCAL_METASWARM_HANDBOOK.md
    for doc_name, txt in (
        ("instructions/EOS_AGENT_RULES.md", agent_rules),
        ("instructions/AGENTS.example.md", agents_example),
        ("docs/handbooks/LOCAL_METASWARM_HANDBOOK.md", handbook),
    ):
        # 1. Uncommitted-Work Handoff (Producer Rule)
        assert "Uncommitted-Work Handoff" in txt, doc_name
        assert "ready-to-commit" in txt, doc_name
        assert "draft" in txt, doc_name
        assert "@program-lead" in txt, doc_name
        assert ".eos-board/" in txt, doc_name

        # 2. Dangling-Files Sweep (Consumer Rule)
        assert "Dangling-Files Sweep" in txt, doc_name
        assert "git status" in txt, doc_name
        assert "## Decisions for you" in txt, doc_name

        # 3. Orchestrator Announce-on-Join Rule (--role program-lead)
        assert "Announce-on-Join" in txt, doc_name
        assert "board post --from program-lead --role program-lead --to @all" in txt, doc_name
        assert "--priority high --kind directive" in txt, doc_name
        assert ".eos-board/presence.json" in txt, doc_name

        # 4. Explicit Optionality & 3-Step Mid-Run Routing Ladder
        assert "optional" in txt.lower(), doc_name
        assert "mid-run routing ladder" in txt.lower(), doc_name
        assert "board presence" in txt, doc_name
        assert "--to-epic" in txt, doc_name
        assert ">= 2" in txt, doc_name

    # Part B: docs/AGENT_PERMISSIONS.md structure, style, universality, tools, and CLI validity
    perm_path = ROOT / "docs" / "AGENT_PERMISSIONS.md"
    assert perm_path.is_file()
    perm = perm_path.read_text(encoding="utf-8")

    # Universal hygiene: no machine-local paths or internal epic IDs
    assert not re.search(r"(?:/Users/|/home/)", perm)
    assert "EPIC_016_I18" not in perm
    assert "IDE-07" not in perm

    # Required tools
    for tool_name in ("Antigravity", "Claude Code", "Codex CLI", "Cursor / Grok Build", "Windsurf"):
        assert tool_name in perm, f"Missing tool guide: {tool_name}"

    # Required Allow / Deny / Security items
    for needle in (
        "## Table of Contents",
        "## Battle-Tested Defensive Allow & Defensive Deny Starter Pack",
        "python eos/epic.py",
        "python3 eos/epic.py",
        "~/.eos/bin/eos",
        "<env>/bin/python eos/epic.py",
        "eos/epic.py board",
        "eos/epic.py status",
        "eos/epic.py claim",
        "eos/epic.py release",
        "git status",
        "git diff",
        "git log",
        "git show",
        "git branch",
        "git ls-files",
        "git rev-parse",
        "git fetch",
        "git pull",
        "git add",
        "git commit",
        "git tag",
        "git push",
        "pytest",
        "ruff",
        "mypy",
        "npm",
        "npx",
        "lake",
        "rm -r",
        "rm -rf",
        "curl | sh",
        "wget | sh",
        "git reset --hard",
        "git clean",
        "git checkout --",
        "git restore",
        "git rebase",
        "git branch -D",
        "git filter-repo",
        "git push --force",
        "git push -f",
        "git push --force-with-lease",
        "git push --delete",
        "git push origin --delete",
        "git push origin --force",
        "git push origin -f",
        "git push --mirror",
        "trust allow-unsandboxed",
        "--opt-out-sandbox",
        "--ack-host-risk",
        "--override-quota",
        "--allow-protected-paths",
        "--allow-high-risk",
        "--allow-unverified-repo",
        "team kick",
        "--skip-skeptic",
        "python3 - <<'PY'",
    ):
        assert needle in perm, f"AGENT_PERMISSIONS.md missing {needle!r}"

    # Validate .claude/settings.json fenced JSON block
    json_blocks = re.findall(r"```json\s*\n(.*?)\n```", perm, re.DOTALL)
    assert len(json_blocks) == 1
    claude_cfg = json.loads(json_blocks[0])
    assert "permissions" in claude_cfg
    assert "allow" in claude_cfg["permissions"]
    assert "deny" in claude_cfg["permissions"]

    # Validate TOC anchors, section Back to Top links, relative links, and fenced EOS CLI commands
    from test_readme_and_quickstart import _extract_headings, _extract_markdown_links

    headings = _extract_headings(perm)
    slug_set = {slug for _, _, slug, _ in headings}
    for _label, target in _extract_markdown_links(perm):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        if target.startswith("#"):
            assert target[1:] in slug_set, f"Broken AGENT_PERMISSIONS.md anchor {target}"
        else:
            rel_part = target.split("#", 1)[0]
            assert (perm_path.parent / rel_part).resolve().exists(), f"Missing link target: {target}"

    h2_headings = [(title, slug, idx) for lvl, title, slug, idx in headings if lvl == 2]
    toc_idx = next(idx for _t, slug, idx in h2_headings if slug == "table-of-contents")
    major_sections = [(title, slug, idx) for title, slug, idx in h2_headings if idx > toc_idx]
    lines = perm.splitlines()
    for pos, (title, _slug, start_idx) in enumerate(major_sections):
        end_idx = major_sections[pos + 1][2] if pos + 1 < len(major_sections) else len(lines)
        body_lines = [ln for ln in lines[start_idx:end_idx] if ln.strip() != "---"]
        last_non_empty = next((ln.strip() for ln in reversed(body_lines) if ln.strip()), "")
        assert last_non_empty == "[↑ Back to Top](#table-of-contents)", title

    parser = epic_mod.build_parser()
    in_fence = False
    for lineno, raw_line in enumerate(lines, 1):
        stripped = raw_line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence:
            continue
        m = re.match(r"^(?:python3?\s+(?:\S*/)?epic\.py|~/.eos/bin/eos)\s+(.*)$", stripped)
        if m:
            parser.parse_args(shlex.split(m.group(1)))


def test_claim_with_multiline_owns_paths_inserts_claim_epoch_after_list(tmp_path: Path) -> None:
    repo, epic_dir = _setup_repo(tmp_path, "multiline_owns")
    rc_new = epic_mod.main(
        [
            "new",
            "S1-01",
            "--epic",
            str(epic_dir),
            "--title",
            "Multiline owns_paths card",
            "--stage",
            "S1",
        ]
    )
    assert rc_new == 0

    card_path = epic_dir / "_eos" / "work" / "S1-01.md"
    raw = card_path.read_text(encoding="utf-8")
    # Replace inline owns_paths (if any) or insert multiline owns_paths before updated:/created:
    # and replace placeholders so strict validation also passes.
    raw = raw.replace("<What this chunk of work is. Cite the spec section; do not restate the design.>", "Verify multiline YAML owns_paths.")
    raw = raw.replace("<What 'done' means for this card, checkably.>", "claim_epoch is inserted after the multiline list.")
    raw = raw.replace("<Numbers, commits, paths, agent ids this work depends on or produced.>", "none")
    fm_lines = raw.splitlines()
    end_idx = fm_lines.index("---", 1)
    # Remove any inline owns_paths, started, claimed_at, claim_epoch lines to exercise fresh insertion after multiline owns_paths
    filtered = [
        ln
        for ln in fm_lines[:end_idx]
        if not re.match(r"^(?:owns_paths|started|claimed_at|claim_epoch)\s*:", ln)
    ]
    insert_at = next(
        (i + 1 for i, ln in enumerate(filtered) if ln.startswith("priority:")),
        len(filtered),
    )
    filtered[insert_at:insert_at] = [
        "owns_paths:",
        "  - src/alpha.py",
        "  - src/beta.py",
    ]
    updated_raw = "\n".join(filtered + fm_lines[end_idx:]) + "\n"
    card_path.write_text(updated_raw, encoding="utf-8")

    rc_claim = epic_mod.main(
        [
            "claim",
            "S1-01",
            "--agent",
            "worker-yaml",
            "--epic",
            str(epic_dir),
        ]
    )
    assert rc_claim == 0

    after_text = card_path.read_text(encoding="utf-8")
    after_lines = after_text.splitlines()
    owns_idx = after_lines.index("owns_paths:")
    assert after_lines[owns_idx + 1] == "  - src/alpha.py"
    assert after_lines[owns_idx + 2] == "  - src/beta.py"
    epoch_idx = next(i for i, ln in enumerate(after_lines) if ln.startswith("claim_epoch:"))
    assert epoch_idx > owns_idx + 2
    assert after_lines[epoch_idx] == "claim_epoch: 1"

    # Confirm valid YAML front matter & strict validation pass
    fm_end = after_lines.index("---", 1)
    parsed_fm = eos_config.yaml_safe_load("\n".join(after_lines[1:fm_end]))
    assert parsed_fm["owns_paths"] == ["src/alpha.py", "src/beta.py"]
    assert parsed_fm["claim_epoch"] == 1
    assert parsed_fm["agent"] == "worker-yaml"
    assert parsed_fm["status"] == "in_progress"

    assert epic_mod.main(["checkpoint", "--epic", str(epic_dir)]) == 0
    assert epic_mod.main(["validate", "--strict", "--epic", str(epic_dir)]) == 0


def test_board_watch_wake_on_message_preexisting_async_json_and_filtering(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, _ = _setup_repo(tmp_path, "wake_watch")
    assert eos_board.EXIT_NEW_BOARD_MESSAGE == 12
    assert epic_mod.EXIT_NEW_BOARD_MESSAGE == 12

    # 1. Pre-existing unread messages targeting @agent, @all, and @owner trigger exit 12 immediately;
    #    messages sent by --agent itself or targeting another agent are ignored.
    eos_board.post_message(
        repo,
        from_agent="program-lead",
        to="@owner",
        kind="note",
        message="Self-posted summary should be ignored",
    )
    eos_board.post_message(
        repo,
        from_agent="coord-1",
        to="@other-agent",
        kind="note",
        message="Unrelated peer message",
    )
    m_direct = eos_board.post_message(
        repo,
        from_agent="coord-1",
        to="@program-lead",
        kind="handoff",
        message="Wave 1 merged",
    )
    m_all = eos_board.post_message(
        repo,
        from_agent="coord-2",
        to="@all",
        kind="warning",
        message="Schema frozen",
    )
    m_owner = eos_board.post_message(
        repo,
        from_agent="coord-3",
        to="@owner",
        kind="escalation",
        message="Approve deploy window",
    )

    capsys.readouterr()
    rc_json = epic_mod.main(
        [
            "board",
            "watch",
            "--repo",
            str(repo),
            "--agent",
            "program-lead",
            "--wake-on-message",
            "--timeout",
            "2.0",
            "--interval",
            "0.05",
            "--json",
        ]
    )
    assert rc_json == 12
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "NEW_BOARD_MESSAGE"
    assert payload["exit_code"] == 12
    assert payload["agent"] == "program-lead"
    assert payload["count"] == 3
    assert [m["id"] for m in payload["messages"]] == [m_direct["id"], m_all["id"], m_owner["id"]]

    # Human-readable CLI output also formats concisely
    rc_txt = epic_mod.main(
        [
            "board",
            "watch",
            "--repo",
            str(repo),
            "--agent",
            "program-lead",
            "--wake-on-message",
            "--timeout",
            "0.2",
            "--interval",
            "0.05",
        ]
    )
    assert rc_txt == 12
    txt_out = capsys.readouterr().out
    assert "NEW_BOARD_MESSAGE (3 unread for program-lead):" in txt_out
    assert f"[{m_direct['id']} handoff] coord-1 -> @program-lead: Wave 1 merged" in txt_out
    assert f"[{m_owner['id']} escalation] coord-3 -> @owner: Approve deploy window" in txt_out

    # 2. After acking, self/other-target messages do NOT wake watch; times out cleanly with exit 0
    #    and os.stat() gating avoids re-reading messages.jsonl when unchanged.
    eos_board.ack_messages(repo, agent="program-lead")
    eos_board.post_message(
        repo,
        from_agent="program-lead",
        to="@all",
        kind="note",
        message="Self broadcast after ack",
    )
    eos_board.post_message(
        repo,
        from_agent="coord-1",
        to="@coord-2",
        kind="note",
        message="Peer-to-peer note",
    )

    read_calls = 0
    orig_read_msgs = eos_board._read_messages_readonly

    def _counting_read_msgs(path: Path) -> list[dict[str, object]]:
        nonlocal read_calls
        read_calls += 1
        return orig_read_msgs(path)

    monkeypatch.setattr(eos_board, "_read_messages_readonly", _counting_read_msgs)
    capsys.readouterr()
    rc_to = epic_mod.main(
        [
            "board",
            "watch",
            "--repo",
            str(repo),
            "--agent",
            "program-lead",
            "--wake-on-message",
            "--timeout",
            "0.22",
            "--interval",
            "0.04",
            "--json",
        ]
    )
    monkeypatch.undo()
    assert rc_to == 0
    assert read_calls == 1  # Initial read only; unchanged stat skips re-reads
    to_payload = json.loads(capsys.readouterr().out)
    assert to_payload["status"] == "TIMEOUT"
    assert to_payload["exit_code"] == 0
    assert to_payload["agent"] == "program-lead"
    assert to_payload["count"] == 0
    assert to_payload["messages"] == []

    # 3. Asynchronous arrival from a background thread wakes watch immediately with exit 12
    def _post_later() -> None:
        time.sleep(0.08)
        eos_board.post_message(
            repo,
            from_agent="owner",
            to="@program-lead",
            kind="directive",
            priority="high",
            message="Resume Wave 2 now",
        )

    t = threading.Thread(target=_post_later, daemon=True)
    t.start()
    capsys.readouterr()
    t0 = time.monotonic()
    rc_async = epic_mod.main(
        [
            "board",
            "watch",
            "--repo",
            str(repo),
            "--agent",
            "program-lead",
            "--wake-on-message",
            "--timeout",
            "3.0",
            "--interval",
            "0.04",
            "--json",
        ]
    )
    elapsed = time.monotonic() - t0
    t.join(timeout=2)
    assert rc_async == 12
    assert elapsed < 2.0
    async_payload = json.loads(capsys.readouterr().out)
    assert async_payload["count"] == 1
    assert async_payload["messages"][0]["message"] == "Resume Wave 2 now"


def test_board_watch_wake_on_message_missing_board_dir_until_created(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, _ = _setup_repo(tmp_path, "missing_board_wake")
    bdir = eos_board.board_dir(repo)
    assert not bdir.exists()

    # Short timeout with missing .eos-board/ exits 0 without creating .eos-board/
    rc_empty = epic_mod.main(
        [
            "board",
            "watch",
            "--repo",
            str(repo),
            "--agent",
            "program-lead",
            "--wake-on-message",
            "--timeout",
            "0.12",
            "--interval",
            "0.04",
        ]
    )
    assert rc_empty == 0
    assert "TIMEOUT (0 unread/events for program-lead)" in capsys.readouterr().out
    assert not bdir.exists()

    # Background creation of .eos-board/messages.jsonl wakes watcher immediately with exit 12
    def _create_board_and_post() -> None:
        time.sleep(0.08)
        eos_board.post_message(
            repo,
            from_agent="coord-1",
            to="@all",
            kind="handoff",
            message="Board initialized",
        )

    t = threading.Thread(target=_create_board_and_post, daemon=True)
    t.start()
    rc_wake = epic_mod.main(
        [
            "board",
            "watch",
            "--repo",
            str(repo),
            "--agent",
            "program-lead",
            "--wake-on-message",
            "--timeout",
            "3.0",
            "--interval",
            "0.04",
            "--json",
        ]
    )
    t.join(timeout=2)
    assert rc_wake == 12
    data = json.loads(capsys.readouterr().out)
    assert data["status"] == "NEW_BOARD_MESSAGE"
    assert data["count"] == 1
    assert data["messages"][0]["message"] == "Board initialized"


def test_board_watch_default_timeout_and_pause_transition(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, _ = _setup_repo(tmp_path, "default_timeout_check")
    captured_timeouts: list[float] = []

    def _fake_watch_board(*args: object, **kwargs: object) -> tuple[int, dict[str, object]]:
        captured_timeouts.append(float(kwargs["timeout_seconds"]))  # type: ignore[arg-type]
        return (0, {"status": "TIMEOUT", "event": "TIMEOUT", "exit_code": 0, "pause_epoch": 0})

    monkeypatch.setattr(eos_board, "watch_board", _fake_watch_board)
    assert epic_mod.main(["board", "watch", "--repo", str(repo), "--agent", "a1"]) == 0
    assert epic_mod.main(["board", "watch", "--repo", str(repo), "--agent", "a1", "--wake-on-message"]) == 0
    assert captured_timeouts == [30.0, 300.0]
    monkeypatch.undo()

    # Mid-watch pause transition (even with post_broadcast=False) wakes watcher cleanly
    def _pause_soon() -> None:
        time.sleep(0.06)
        eos_board.pause_board(repo, message="Emergency pause", by="owner", post_broadcast=False)

    t = threading.Thread(target=_pause_soon, daemon=True)
    t.start()
    rc_p, payload_p = eos_board.watch_board(
        repo,
        agent="program-lead",
        timeout_seconds=2.0,
        poll_interval=0.03,
        wake_on_message=True,
    )
    t.join(timeout=2)
    assert rc_p == 11
    assert payload_p["paused"] is True


def test_program_orchestrator_ux_rules_and_wake_on_message_docs() -> None:
    agent_rules = (ROOT / "instructions" / "EOS_AGENT_RULES.md").read_text(encoding="utf-8")
    handbook = (ROOT / "docs" / "handbooks" / "LOCAL_METASWARM_HANDBOOK.md").read_text(encoding="utf-8")

    example_txt = (ROOT / "instructions" / "AGENTS.example.md").read_text(encoding="utf-8")
    assert "Pre-Push & Pre-Release Last-Minute Directives Check" in agent_rules
    assert "Pre-Push Last-Minute Directives Check" in example_txt

    for doc_name, txt in (
        ("instructions/EOS_AGENT_RULES.md", agent_rules),
        ("docs/handbooks/LOCAL_METASWARM_HANDBOOK.md", handbook),
    ):
        # 1. Acknowledge-on-Pickup
        assert "Acknowledge-on-Pickup" in txt, doc_name
        assert "--kind answer --reply-to" in txt, doc_name

        # 2. Orchestrator First-Turn Dashboard Command
        assert "Orchestrator First-Turn Dashboard Command" in txt, doc_name
        assert "python3 eos/epic.py site serve --writable --port 8765" in txt, doc_name
        assert "~/.eos/bin/eos site serve --repos <repo1> <repo2> --writable-repos <repo1> <repo2> --port 8765" in txt, doc_name

        # 3. Bidirectional Chat <-> Dashboard Mirroring
        assert "Bidirectional Chat <-> Dashboard Mirroring" in txt, doc_name
        assert "Direct to You (@owner)" in txt, doc_name
        assert "User (via chat) -> @program-lead" in txt, doc_name

        # 4. Multi-User / Multi-Device Metaswarm 'State of Play' Rollups
        assert "State of Play" in txt, doc_name
        assert "Running State of Play" in txt, doc_name
        assert "zero-trust fencing" in txt.lower(), doc_name

        # 5. Reactive Zero-Token Wakeup (board watch --wake-on-message)
        assert "board watch --wake-on-message" in txt or "board watch --agent program-lead --wake-on-message" in txt, doc_name
        assert "NEW_BOARD_MESSAGE" in txt, doc_name
        assert "os.stat()" in txt, doc_name

    # Handbook stays free of internal epic IDs and local paths, and all fenced sh CLI commands parse cleanly
    assert "EPIC_016_I18" not in handbook
    assert not re.search(r"(?:/Users/|/home/)", handbook)
    from test_readme_and_quickstart import _extract_headings, _extract_markdown_links

    headings = _extract_headings(handbook)
    slug_set = {slug for _, _, slug, _ in headings}
    for _label, target in _extract_markdown_links(handbook):
        if target.startswith("#"):
            assert target[1:] in slug_set, f"Broken handbook anchor {target}"

    parser = epic_mod.build_parser()
    in_fence = False
    in_sh_fence = False
    buf = ""
    for lineno, raw_line in enumerate(handbook.splitlines(), 1):
        stripped = raw_line.strip()
        if stripped.startswith(("```", "~~~")):
            if not in_fence:
                in_fence = True
                lang = stripped[3:].strip().lower()
                in_sh_fence = lang in ("", "sh", "bash", "zsh")
            else:
                in_fence = False
                in_sh_fence = False
                buf = ""
            continue
        if not in_sh_fence or not stripped or stripped.startswith("#"):
            continue
        if stripped.endswith("\\"):
            buf += stripped[:-1] + " "
            continue
        cmd_line = (buf + stripped).strip()
        buf = ""
        m = re.match(r"^(?:python3?\s+(?:\S*/)?epic\.py|~/.eos/bin/eos)\s+(.*)$", cmd_line)
        if m:
            parser.parse_args(shlex.split(m.group(1)))


def test_solo_local_identity_and_presence_handle_alignment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import shutil

    repo, _ = _setup_repo(tmp_path, "solo_align")
    _git(repo, "config", "user.name", "Alice Dev")
    eos_board.clear_caches()

    # 1. Default solo fallback derives consistent handle from git/OS user
    ident_git = eos_board.load_local_identity(repo)
    assert ident_git["handle"] == "alice-dev"
    assert ident_git["source"] == "git_or_os_user"
    rec_git = eos_board.record_presence(repo, agent="agent-1", role="standalone")
    assert rec_git["user"] == "alice-dev"
    snap = eos_board.collect_board_snapshot(repo)
    assert snap["local_identity"]["handle"] == "alice-dev"
    assert [p["user"] for p in snap["presence"]] == ["alice-dev"]

    # 2. team.leader takes precedence over git/OS user in solo mode
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "team:\n  mode: solo\n  leader: lead-bob\n",
        encoding="utf-8",
    )
    eos_board.clear_caches()
    ident_leader = eos_board.load_local_identity(repo)
    assert ident_leader["handle"] == "lead-bob"
    assert ident_leader["source"] == "team.leader"
    rec_leader = eos_board.record_presence(repo, agent="agent-2", role="worker")
    assert rec_leader["user"] == "lead-bob"

    # 3. Explicit .eos-local/identity.json overrides team.leader and git/OS user
    local_dir = repo / ".eos-local"
    local_dir.mkdir(exist_ok=True)
    (local_dir / "identity.json").write_text(
        json.dumps({"uid": "u-alice", "handle": "alice", "display_name": "Alice", "role": "leader"}),
        encoding="utf-8",
    )
    eos_board.clear_caches()
    ident_local = eos_board.load_local_identity(repo)
    assert ident_local["handle"] == "alice"
    assert ident_local["source"] == ".eos-local/identity.json"
    rec_local = eos_board.record_presence(repo, agent="agent-3", role="coordinator")
    assert rec_local["user"] == "alice"

    # 4. Empty git/OS user falls back cleanly to "owner" for both local identity and presence
    repo_empty = tmp_path / "solo_empty_fallback"
    repo_empty.mkdir()
    _git(repo_empty, "init", "-b", "main")
    _git(repo_empty, "config", "user.email", "empty@example.com")
    _git(repo_empty, "config", "user.name", "Owner")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "install.py"), "--destination", str(repo_empty)],
        check=True,
        capture_output=True,
        text=True,
    )
    monkeypatch.setattr(eos_board, "_current_user", lambda _root: "unknown")
    eos_board.clear_caches()
    ident_owner = eos_board.load_local_identity(repo_empty)
    assert ident_owner["handle"] == "owner"
    rec_owner = eos_board.record_presence(repo_empty, agent="agent-4", role="standalone")
    assert rec_owner["user"] == "owner"
    assert shutil.which("node") is not None


def test_solo_team_members_dedup_and_popout_sync_and_i18n_parity() -> None:
    import shutil

    node_bin = shutil.which("node")
    assert node_bin is not None, "node is required to test app.js exports"

    assets = ROOT / "framework" / "site_assets"
    app_js = assets / "app.js"
    index_html = (assets / "index.html").read_text(encoding="utf-8")
    styles_css = (assets / "styles.css").read_text(encoding="utf-8")
    en_json_path = assets / "i18n" / "en.json"
    en_data = json.loads(en_json_path.read_text(encoding="utf-8"))

    # 1. en.json key sorting, required pop-out keys, zero missing keys across index.html + app.js
    en_keys = list(en_data.keys())
    assert en_keys == sorted(en_keys), "en.json keys must remain sorted"
    for required_key in (
        "tabs.pop_out",
        "tabs.pop_out_title",
        "popout.dock_back",
        "popout.dock_back_title",
        "popout.focus_window",
        "popout.focus_window_title",
        "popout.in_another_window",
        "popout.live_badge",
        "toast.popup_blocked",
    ):
        assert required_key in en_data and en_data[required_key].strip()

    app_src = app_js.read_text(encoding="utf-8")
    used_keys = set(re.findall(r'data-i18n(?:-title|-placeholder|-aria-label)?="([a-z0-9_.]+)"', index_html))
    used_keys.update(re.findall(r'\bt\(\s*"([a-z0-9_.]+)"', app_src))
    for k in re.findall(
        r'"((?:status|tabs|modules|popout|toast|board|trust|common|palette|portfolio|progress_map|audit|chat|dag|epics|export|graphs|inspector|kanban|kg|overview|settings|time|topbar)\.[a-z0-9_.]+)"',
        app_src,
    ):
        used_keys.add(k)
    missing = sorted(used_keys - set(en_keys))
    assert missing == [], f"Missing en.json keys: {missing}"
    orphans = sorted(set(en_keys) - used_keys - {"status.todo", "status.in_progress", "status.complete", "status.deferred"})
    assert orphans == [], f"Orphan en.json keys: {orphans}"

    # 2. Static HTML & RTL CSS markers for pop-out chrome and Gate G1 RTL fixes
    for marker in ('id="popoutTabBtn"', 'id="popoutHeaderBar"', 'id="dockBackBtn"', 'id="popoutActiveBanner"'):
        assert marker in index_html, f"Missing {marker} in index.html"
    for css_marker in (
        "body.eos-popout",
        ".tab-btn.is-popped-out",
        "[dir=\"rtl\"] .chronology-events",
        "[dir=\"rtl\"] .attention-item.is-unread",
        "[dir=\"rtl\"] .attention-item.is-escalation",
        "[dir=\"rtl\"] .popout-arrow-dock",
    ):
        assert css_marker in styles_css, f"Missing {css_marker} in styles.css"

    # 3. Node verification: solo Team Members dedup + Pop-Out URL/Sync API
    node_script = f"""
const assert = require("assert");
const app = require({json.dumps(str(app_js))});

// Hostname normalization
assert.strictEqual(app.normalizeHostname("dev-laptop.local"), "dev-laptop");
assert.strictEqual(app.normalizeHostname("Dev-Laptop.LOCAL."), "dev-laptop");

// Solo dedup: placeholder owner @ dev-laptop.local + presence alice @ dev-laptop -> 1 card
const deduped = app.collectTeamMembers(
  {{
    team_config: {{ mode: "solo" }},
    device_profile: {{ hostname: "dev-laptop.local" }},
    presence: [
      {{ user: "alice", host: "dev-laptop", agent: "agent-1", is_active: true }},
      {{ user: "alice", host: "dev-laptop", agent: "agent-2", is_active: true }},
    ],
  }},
  {{ uid: "owner", handle: "owner", display_name: "Owner", role: "leader", source: "solo_fallback" }}
);
assert.strictEqual(deduped.length, 1, "Expected 1 merged solo human card");
assert.strictEqual(deduped[0].handle, "alice");
assert.strictEqual(deduped[0].role, "leader");
assert.strictEqual(deduped[0].is_self, true);
assert.strictEqual(deduped[0].online, true);
assert.deepStrictEqual(deduped[0].active_agents.slice().sort(), ["agent-1", "agent-2"]);

// Reverse solo dedup: ident alice + legacy owner presence on same normalized host -> 1 card
const dedupedRev = app.collectTeamMembers(
  {{
    team_config: {{ mode: "solo" }},
    device_profile: {{ hostname: "dev-laptop.local" }},
    presence: [
      {{ user: "owner", host: "dev-laptop", agent: "legacy-agent", is_active: true }},
      {{ user: "alice", host: "dev-laptop", agent: "new-agent", is_active: true }},
    ],
  }},
  {{ uid: "alice", handle: "alice", display_name: "Alice", role: "leader", source: ".eos-local/identity.json" }}
);
assert.strictEqual(dedupedRev.length, 1);
assert.strictEqual(dedupedRev[0].handle, "alice");
assert.deepStrictEqual(dedupedRev[0].active_agents.slice().sort(), ["legacy-agent", "new-agent"]);

// Multi-user mode never merges distinct handles
const multi = app.collectTeamMembers(
  {{
    team_config: {{
      mode: "multi_user",
      leader: "alice",
      members: [
        {{ uid: "u-alice", handle: "alice", role: "leader" }},
        {{ uid: "u-bob", handle: "bob", role: "member" }},
      ],
    }},
    device_profile: {{ hostname: "dev-laptop.local" }},
    presence: [{{ user: "bob", host: "dev-laptop", agent: "b1", is_active: true }}],
  }},
  {{ uid: "u-alice", handle: "alice", display_name: "Alice", role: "leader", source: ".eos-local/identity.json" }}
);
assert.strictEqual(multi.length, 2);

// Pop-out URL construction & tab validation
app.setTestSnapshot({{
  meta: {{ repo_id: "demo-repo", repo_name: "Demo Repo", enabled_modules: ["lean", "experiments"] }},
  epics: [],
  items: [],
  decisions: [],
  board: {{ local_identity: {{ handle: "alice", role: "leader" }} }},
}});
const pop = app.__EOS_POPOUT_API__;
assert.strictEqual(pop.SYNC_CHANNEL_NAME, "eos-dashboard-sync");
assert.strictEqual(pop.resolvePopoutTabId("kanban"), "kanban");
assert.strictEqual(pop.resolvePopoutTabId("mod-lean"), "mod-lean");
assert.strictEqual(pop.resolvePopoutTabId("module:experiments"), "mod-experiments");
assert.strictEqual(pop.resolvePopoutTabId("mod-unknown"), null);
assert.strictEqual(pop.resolvePopoutTabId("javascript:alert(1)"), null);

// Single-repo omits repo query param
assert.strictEqual(
  pop.buildPopoutUrl("kanban", "http://127.0.0.1:8765/#overview"),
  "http://127.0.0.1:8765/?popout=kanban#kanban"
);
assert.strictEqual(
  pop.buildPopoutUrl("mod-lean", "http://127.0.0.1:8765/?repo=stale#overview"),
  "http://127.0.0.1:8765/?popout=mod-lean#mod-lean"
);

// Cross-window sync lifecycle + loop safety + repo scoping
const selfBroadcast = pop.broadcastSyncEvent("popout-opened", {{ tabId: "kanban" }});
assert.strictEqual(pop.handleSyncMessage(selfBroadcast), false, "Must ignore own sender ID");
assert.strictEqual(pop.isTabPoppedOut("kanban"), false);

// Different repo ignored
assert.strictEqual(
  pop.handleSyncMessage({{ id: "ext:1", sender: "other-win", type: "popout-opened", repo: "other-repo", payload: {{ tabId: "kanban" }} }}),
  false
);
assert.strictEqual(pop.isTabPoppedOut("kanban"), false);

// Matching repo tracked, duplicate event ID ignored, dock-back clears
assert.strictEqual(
  pop.handleSyncMessage({{ id: "ext:2", sender: "other-win", type: "popout-opened", repo: "demo-repo", payload: {{ tabId: "kanban" }} }}),
  true
);
assert.strictEqual(pop.isTabPoppedOut("kanban"), true);
assert.deepStrictEqual(pop.getPoppedOutTabs(), ["kanban"]);
assert.strictEqual(
  pop.handleSyncMessage({{ id: "ext:2", sender: "other-win", type: "popout-opened", repo: "demo-repo", payload: {{ tabId: "kanban" }} }}),
  false,
  "Duplicate sync message id must be deduplicated"
);
assert.strictEqual(
  pop.handleSyncMessage({{ id: "ext:3", sender: "other-win", type: "dock-back", repo: "demo-repo", payload: {{ tabId: "kanban", focusTab: true }} }}),
  true
);
assert.strictEqual(pop.isTabPoppedOut("kanban"), false);
assert.deepStrictEqual(pop.getPoppedOutTabs(), []);

// Theme-change sync is safe in headless Node and does not throw
assert.strictEqual(
  pop.handleSyncMessage({{ id: "ext:4", sender: "other-win", type: "theme-change", repo: "other-repo", payload: {{ theme: "dark" }} }}),
  true
);
pop.closeSyncChannel();
"""
    proc = subprocess.run([node_bin, "-e", node_script], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
