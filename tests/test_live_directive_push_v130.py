"""Regression and integration tests for Live Directive Push CLI, race-free ack --up-to, and Codex/skills.sh mirror."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_rules_lint  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# test\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _init_epic(repo: Path, epic_id: str = "EPIC_001_TST") -> Path:
    ep_dir = repo / "specs" / epic_id
    epic_mod.init_epic(ep_dir, epic_id, "Live Directive Test Epic", light=False, scope="Test live directives")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Task one",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Scope one",
        owns_paths=["src/one.py"],
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Task two",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Scope two",
        owns_paths=["src/two.py"],
    )
    epic_mod.render_epic(ep)
    return ep_dir


def _run_cli(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )


def test_ack_up_to_preserves_newer_message_and_rejects_unknown_id(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "repo_ack")
    m1 = cns_board.post_message(
        repo,
        from_agent="side-chat",
        to="@coordinator",
        kind="directive",
        priority="high",
        message="First directive",
    )
    m2 = cns_board.post_message(
        repo,
        from_agent="side-chat",
        to="@coordinator",
        kind="directive",
        priority="critical",
        message="Second directive arrived 1s later",
    )

    # Python API: ack strictly up to m1 using positional agent + up_to kwarg
    state = cns_board.ack_messages(repo, "coordinator", up_to=m1["id"])
    assert state["last_read_id"] == m1["id"]

    unread = cns_board.read_messages(repo, for_agent="coordinator", unread_only=True)
    assert [m["id"] for m in unread] == [m2["id"]]

    # Unknown message ID raises ValueError in Python API and exits non-zero on CLI
    with pytest.raises(ValueError, match="not found"):
        cns_board.ack_messages(repo, "coordinator", up_to="MSG-99999999-000000-deadbe")

    bad_cli = _run_cli(
        repo, "board", "ack", "--agent", "coordinator", "--up-to", "MSG-99999999-000000-deadbe", "--repo", str(repo)
    )
    assert bad_cli.returncode != 0
    assert "not found" in (bad_cli.stderr + bad_cli.stdout)

    # Advance via CLI up to m2, then confirm acking m1 does NOT move cursor backwards
    m3 = cns_board.post_message(
        repo,
        from_agent="side-chat",
        to="@coordinator",
        kind="directive",
        priority="high",
        message="Third directive",
    )
    ok_cli = _run_cli(repo, "board", "ack", "--agent", "coordinator", "--up-to", m2["id"], "--repo", str(repo))
    assert ok_cli.returncode == 0, ok_cli.stderr
    assert m2["id"] in ok_cli.stdout

    unread_after_m2 = cns_board.read_messages(repo, for_agent="coordinator", unread_only=True)
    assert [m["id"] for m in unread_after_m2] == [m3["id"]]

    no_rewind = cns_board.ack_messages(repo, "coordinator", up_to=m1["id"])
    assert no_rewind["last_read_id"] == m2["id"]
    unread_still_m3 = cns_board.read_messages(repo, for_agent="coordinator", unread_only=True)
    assert [m["id"] for m in unread_still_m3] == [m3["id"]]

    # Default up_to=None still acks up to latest (m3)
    latest = cns_board.ack_messages(repo, "coordinator")
    assert latest["last_read_id"] == m3["id"]
    assert cns_board.read_messages(repo, for_agent="coordinator", unread_only=True) == []


def test_unread_coordinator_directives_and_cli_banners_end_to_end(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "repo_banners")
    ep_dir = _init_epic(repo, "EPIC_001_TST")

    # Register an active non-coordinator session on EPIC_001_TST so --to-epic resolves to @antigravity-lead
    cns_board.record_presence(
        repo,
        agent="antigravity-lead",
        status="active",
        role="coordinator",
        epic="EPIC_001_TST",
    )

    # Normal-priority note must NOT appear in unread_coordinator_directives
    cns_board.post_message(
        repo,
        from_agent="peer",
        to="@coordinator",
        kind="note",
        priority="normal",
        message="Just an FYI note",
    )
    # Other-epic directive must NOT appear when querying EPIC_001_TST
    cns_board.post_message(
        repo,
        from_agent="peer",
        to="epic:EPIC_999_OTH",
        kind="directive",
        priority="high",
        epic="EPIC_999_OTH",
        message="Unrelated epic directive",
    )

    d1 = cns_board.post_message(
        repo,
        from_agent="side-chat",
        to="@coordinator",
        kind="directive",
        priority="high",
        message="Stop S1-02 and pivot",
    )
    d2 = cns_board.post_message(
        repo,
        from_agent="program-lead",
        to_epic="EPIC_001_TST",
        kind="directive",
        priority="critical",
        message="Run extra security test before release",
    )

    found = cns_board.unread_coordinator_directives(repo, epic_id="EPIC_001_TST")
    assert [d["id"] for d in found] == [d1["id"], d2["id"]]

    banner_lines = cns_board.format_unread_directive_banner(found)
    banner_txt = "\n".join(banner_lines)
    assert "⚠ UNREAD COORDINATOR/EPIC DIRECTIVES (2):" in banner_txt
    assert d1["id"] in banner_txt
    assert d2["id"] in banner_txt
    assert "HIGH" in banner_txt
    assert "CRITICAL" in banner_txt
    assert "side-chat" in banner_txt
    assert "program-lead" in banner_txt
    assert "Stop S1-02 and pivot" in banner_txt
    assert f"epic.py board ack --agent coordinator --up-to {d2['id']}" in banner_txt

    # 1. `claim` surfaces the banner
    res_claim = _run_cli(
        repo, "claim", "S1-01", "--agent", "worker-alpha", "--epic", str(ep_dir)
    )
    assert res_claim.returncode == 0, res_claim.stderr
    assert "⚠ UNREAD COORDINATOR/EPIC DIRECTIVES (2):" in res_claim.stdout
    assert d2["id"] in res_claim.stdout

    # 2. `verify` surfaces banner in human mode AND attaches unread_directives cleanly in --json mode
    res_verify_txt = _run_cli(
        repo, "verify", "S1-01", "--epic", str(ep_dir), "--", sys.executable, "-c", "print('ok')"
    )
    assert res_verify_txt.returncode == 0, res_verify_txt.stderr
    assert "⚠ UNREAD COORDINATOR/EPIC DIRECTIVES (2):" in res_verify_txt.stdout
    assert f"--up-to {d2['id']}" in res_verify_txt.stdout

    res_verify_json = _run_cli(
        repo, "verify", "S1-01", "--epic", str(ep_dir), "--json", "--", sys.executable, "-c", "print('ok')"
    )
    assert res_verify_json.returncode == 0, res_verify_json.stderr
    verify_payload = json.loads(res_verify_json.stdout)
    assert [m["id"] for m in verify_payload["unread_directives"]] == [d1["id"], d2["id"]]

    # 3. `release` surfaces the banner
    res_release = _run_cli(
        repo, "release", "S1-01", "--agent", "worker-alpha", "--status", "done", "--note", "Done", "--epic", str(ep_dir)
    )
    assert res_release.returncode == 0, res_release.stderr
    assert "⚠ UNREAD COORDINATOR/EPIC DIRECTIVES (2):" in res_release.stdout

    # 4. `checkpoint` surfaces the banner
    res_ckpt = _run_cli(repo, "checkpoint", "--epic", str(ep_dir))
    assert res_ckpt.returncode == 0, res_ckpt.stderr
    assert "⚠ UNREAD COORDINATOR/EPIC DIRECTIVES (2):" in res_ckpt.stdout

    # Acknowledge up to d2 -> banners disappear on claim/verify/release/checkpoint
    ack_res = _run_cli(
        repo, "board", "ack", "--agent", "coordinator", "--up-to", d2["id"], "--repo", str(repo)
    )
    assert ack_res.returncode == 0, ack_res.stderr
    assert cns_board.unread_coordinator_directives(repo, epic_id="EPIC_001_TST") == []

    res_claim2 = _run_cli(
        repo, "claim", "S1-02", "--agent", "worker-alpha", "--epic", str(ep_dir)
    )
    assert res_claim2.returncode == 0, res_claim2.stderr
    assert "UNREAD COORDINATOR/EPIC DIRECTIVES" not in res_claim2.stdout

    res_verify_json2 = _run_cli(
        repo, "verify", "S1-02", "--epic", str(ep_dir), "--json", "--", sys.executable, "-c", "print('ok2')"
    )
    assert res_verify_json2.returncode == 0, res_verify_json2.stderr
    verify_payload2 = json.loads(res_verify_json2.stdout)
    assert "unread_directives" not in verify_payload2


def test_board_watch_epic_wake_on_message(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "repo_watch_epic")
    msg = cns_board.post_message(
        repo,
        from_agent="program-lead",
        to="epic:EPIC_001_TST",
        kind="directive",
        priority="high",
        epic="EPIC_001_TST",
        message="Wake coordinator on epic target",
    )
    res = _run_cli(
        repo,
        "board",
        "watch",
        "--agent",
        "coordinator",
        "--epic",
        "EPIC_001_TST",
        "--wake-on-message",
        "--timeout",
        "0.2",
        "--interval",
        "0.05",
        "--json",
        "--repo",
        str(repo),
    )
    assert res.returncode == cns_board.EXIT_NEW_BOARD_MESSAGE, res.stderr
    payload = json.loads(res.stdout)
    assert payload["event"] == "NEW_BOARD_MESSAGE"
    assert any(m["id"] == msg["id"] for m in payload["messages"])


def test_codex_skills_sh_mirror_and_rule_lint_parity() -> None:
    plugin_skill = ROOT / "plugins" / "antigravity-swarmcns" / "skills" / "cns-workflow" / "SKILL.md"
    codex_skill = ROOT / ".agents" / "skills" / "cns-workflow" / "SKILL.md"
    plugin_rules = ROOT / "plugins" / "antigravity-swarmcns" / "rules" / "AGENTS.md"
    agent_rules = ROOT / "instructions" / "CNS_AGENT_RULES.md"

    assert plugin_skill.is_file()
    assert codex_skill.is_file()

    plugin_text = plugin_skill.read_text(encoding="utf-8")
    codex_text = codex_skill.read_text(encoding="utf-8")
    assert codex_text == plugin_text

    assert codex_text.startswith("---\n")
    fm_end = codex_text.find("\n---\n", 4)
    assert fm_end != -1
    fm = yaml.safe_load(codex_text[4:fm_end])
    assert fm["name"] == "cns-workflow"
    assert isinstance(fm["description"], str) and fm["description"].strip()

    for path in (plugin_skill, codex_skill, plugin_rules, agent_rules):
        txt = path.read_text(encoding="utf-8")
        assert "/Users/" not in txt, f"Machine-local path leaked in {path}"
        assert "PreInvocation" in txt
        assert "board ack --agent coordinator --up-to" in txt
        assert "board watch --agent coordinator --epic" in txt

    report = cns_rules_lint.lint_repo_rules(
        ROOT,
        extra_files=[str(plugin_rules), str(plugin_skill), str(codex_skill), str(agent_rules)],
    )
    assert report["ok"] is True, report
    assert report["strict_ok"] is True, report
    assert report["counts"]["errors"] == 0, report
    assert report["counts"]["warnings"] == 0, report
