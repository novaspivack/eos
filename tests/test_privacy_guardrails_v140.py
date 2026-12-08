"""Comprehensive tests for EOS v1.4.0 local-only stream & card privacy guardrails (S1-01)."""

from __future__ import annotations

import itertools
import json
import os
import site
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_doctor  # noqa: E402
import eos_mcp  # noqa: E402
import eos_privacy  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *( [orig_pp] if orig_pp else [] )])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _run_epic(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(repo / "eos" / "epic.py"), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )


def _init_repo(tmp_path: Path, name: str = "proj") -> Path:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    (repo / ".gitignore").write_text("\n".join(eos_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Initial EOS install")
    return repo


def _setup_private_stream(
    repo: Path,
    *,
    stream_id: str = "crm",
    category: str = "crm",
    epic_id: str = "EPIC_001_CRM",
    rel_epic_dir: str = ".eos-local/streams/crm/EPIC_001_CRM",
    local_streams_rel: str = ".eos-local/eos_local_streams.yaml",
    private_flag: bool = True,
) -> Path:
    ep_dir = repo / rel_epic_dir
    epic_mod.init_epic(ep_dir, epic_id, "Private CRM Stream", light=False, scope="Private contacts")
    cfg_path = repo / local_streams_rel
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    priv_line = "    private: true\n" if private_flag else "    private: false\n"
    cfg_path.write_text(
        "streams:\n"
        f"  - id: {stream_id}\n"
        f"    title: {stream_id.upper()}\n"
        "    kind: epic_stream\n"
        f"    category: {category}\n"
        f"    path: {rel_epic_dir}\n"
        f"{priv_line}",
        encoding="utf-8",
    )
    return ep_dir


# ---------------------------------------------------------------------------
# 1. Exhaustive 32-case truth table for evaluate_card_privacy_gate()
# ---------------------------------------------------------------------------


def test_evaluate_card_privacy_gate_exhaustive_32_cases() -> None:
    seen_cases = 0
    for matches_pol, is_priv_stream, is_ignored, staged_or_tracked, auto_redir in itertools.product(
        (False, True), repeat=5
    ):
        seen_cases += 1
        decision = eos_privacy.evaluate_card_privacy_gate(
            matches_pol,
            is_priv_stream,
            is_ignored,
            staged_or_tracked,
            auto_redir,
        )
        assert decision in eos_privacy.PRIVACY_GATE_DECISIONS

        if staged_or_tracked and (matches_pol or is_priv_stream):
            assert decision == "block_private_staged_or_tracked"
        elif matches_pol:
            if is_priv_stream:
                expected = "allow_private_gitignored" if is_ignored else "block_private_not_gitignored"
                assert decision == expected
            else:
                expected = "redirect_to_private_stream" if auto_redir else "block_private_in_tracked_path"
                assert decision == expected
        elif is_priv_stream:
            expected = "allow_private_gitignored" if is_ignored else "block_private_not_gitignored"
            assert decision == expected
        else:
            assert decision == "allow_tracked"

    assert seen_cases == 32


# ---------------------------------------------------------------------------
# 2. Policy loader & card_matches_private_policy()
# ---------------------------------------------------------------------------


def test_privacy_policy_loader_merges_shared_and_local_and_validates(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\nprivacy:\n"
        "  force_private_categories: [crm]\n"
        "  force_private_streams: ['crm-*']\n"
        "  force_private_tags: [pii, private]\n"
        "  private_storage_root: .eos-local/private\n"
        "  auto_redirect_enabled: false\n",
        encoding="utf-8",
    )
    local_pol = repo / ".eos-local" / "privacy_policy.yaml"
    local_pol.parent.mkdir(parents=True, exist_ok=True)
    local_pol.write_text(
        "force_private_tags:\n"
        "  - personal\n"
        "  - PII\n"
        "force_private_categories:\n"
        "  - advisory\n"
        "auto_redirect_enabled: true\n",
        encoding="utf-8",
    )

    pol = eos_privacy.load_privacy_policy(repo)
    assert pol["force_private_categories"] == ["crm", "advisory"]
    assert pol["force_private_streams"] == ["crm-*"]
    assert pol["force_private_tags"] == ["pii", "private", "personal"]
    assert pol["private_storage_root"] == ".eos-local/private"
    assert pol["auto_redirect_enabled"] is True

    assert eos_privacy.card_matches_private_policy(visibility="private", policy=pol) is True
    assert eos_privacy.card_matches_private_policy(stream_id="crm-vip", policy=pol) is True
    assert eos_privacy.card_matches_private_policy(stream_category="advisory", policy=pol) is True
    assert eos_privacy.card_matches_private_policy(tags=["Personal"], policy=pol) is True
    assert eos_privacy.card_matches_private_policy(
        visibility="tracked", stream_id="epics", stream_category="epics", tags=["feature"], policy=pol
    ) is False

    # Reject path traversal in private_storage_root
    local_pol.write_text("private_storage_root: ../../outside\n", encoding="utf-8")
    with pytest.raises(eos_privacy.PrivacyPolicyError):
        eos_privacy.load_privacy_policy(repo)


# ---------------------------------------------------------------------------
# 3. Write-time enforcement in epic.py new & MCP eos_new_card
# ---------------------------------------------------------------------------


def test_write_time_refusal_and_gitignored_allow_cli_and_mcp(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\nprivacy:\n"
        "  force_private_categories: [crm]\n"
        "  force_private_streams: ['crm-*']\n"
        "  force_private_tags: [pii, private, personal]\n",
        encoding="utf-8",
    )
    pub_epic = repo / "specs" / "EPIC_000_EOS"
    priv_epic = _setup_private_stream(repo, stream_id="crm-vip", category="crm")

    # A. CLI `epic.py new` refusals in tracked epic
    cases = [
        ("S1-90", ["--visibility", "private"]),
        ("S1-91", ["--tags", "pii"]),
        ("S1-92", ["--stream", "crm-vip"]),
    ]
    for cid, extra_flags in cases:
        proc = _run_epic(
            repo,
            "new",
            cid,
            "--epic",
            str(pub_epic),
            "--title",
            f"Private leak {cid}",
            "--stage",
            "S1",
            *extra_flags,
        )
        assert proc.returncode != 0, f"Expected refusal for {cid} {extra_flags}, got stdout={proc.stdout}"
        assert "Privacy" in proc.stderr or "privacy" in proc.stderr
        assert not (pub_epic / "_eos" / "work" / f"{cid}.md").exists()

    # B. force_private_categories refusal when creating in tracked CRM epic
    tracked_crm = repo / "specs" / "EPIC_002_CRM"
    epic_mod.init_epic(tracked_crm, "EPIC_002_CRM", "Tracked CRM", light=False, scope="Tracked CRM")
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_info:
        epic_mod.new_card(
            epic_mod.load_epic(tracked_crm),
            "CRM-01",
            "Contact in tracked dir",
            "CRM",
            scope="Leak",
        )
    assert exc_info.value.decision == "block_private_in_tracked_path"
    assert not (tracked_crm / "_eos" / "work" / "CRM-01.md").exists()

    # C. Unignored private: true stream refuses with block_private_not_gitignored
    unignored_priv = _setup_private_stream(
        repo,
        stream_id="secret-unignored",
        category="advisory",
        epic_id="EPIC_003_PRV",
        rel_epic_dir="specs/EPIC_003_PRV_UNIGNORED",
        local_streams_rel="eos/eos_local_streams.yaml",
    )
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_unig:
        epic_mod.new_card(
            epic_mod.load_epic(unignored_priv),
            "S1-01",
            "Secret in unignored stream",
            "S1",
            visibility="private",
            scope="Secret",
        )
    assert exc_unig.value.decision == "block_private_not_gitignored"

    # D. Clean allow inside verified gitignored private stream via CLI & MCP
    ok_cli = _run_epic(
        repo,
        "new",
        "CRM-01",
        "--epic",
        str(priv_epic),
        "--title",
        "Private contact via CLI",
        "--stage",
        "CRM",
        "--visibility",
        "private",
        "--tags",
        "pii",
    )
    assert ok_cli.returncode == 0, ok_cli.stderr
    assert (priv_epic / "_eos" / "work" / "CRM-01.md").is_file()

    # MCP eos_new_card refuses tracked private card & allows gitignored private stream
    srv = eos_mcp.EosMcpServer(repo, profile="cos", agent="cos-chief")
    r_block = srv.handle_message({
        "jsonrpc": "2.0",
        "id": 10,
        "method": "tools/call",
        "params": {
            "name": "eos_new_card",
            "arguments": {
                "epic": "EPIC_000_EOS",
                "card_id": "S1-95",
                "title": "MCP private leak",
                "stage": "S1",
                "visibility": "private",
            },
        },
    })
    assert r_block is not None and r_block["result"]["isError"] is True
    assert "PrivacyPolicyError" in r_block["result"]["content"][0]["text"]
    assert not (pub_epic / "_eos" / "work" / "S1-95.md").exists()

    r_tag_block = srv.handle_message({
        "jsonrpc": "2.0",
        "id": 11,
        "method": "tools/call",
        "params": {
            "name": "eos_new_card",
            "arguments": {
                "epic": "EPIC_000_EOS",
                "card_id": "S1-96",
                "title": "MCP PII tag leak",
                "stage": "S1",
                "tags": ["personal"],
            },
        },
    })
    assert r_tag_block is not None and r_tag_block["result"]["isError"] is True
    assert "PrivacyPolicyError" in r_tag_block["result"]["content"][0]["text"]

    r_allow = srv.handle_message({
        "jsonrpc": "2.0",
        "id": 12,
        "method": "tools/call",
        "params": {
            "name": "eos_new_card",
            "arguments": {
                "epic": str(priv_epic),
                "card_id": "CRM-02",
                "title": "MCP private contact",
                "stage": "CRM",
                "visibility": "private",
                "tags": ["pii"],
            },
        },
    })
    assert r_allow is not None and r_allow["result"]["isError"] is False, r_allow
    assert (priv_epic / "_eos" / "work" / "CRM-02.md").is_file()


def test_auto_redirect_to_verified_private_stream(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\nprivacy:\n"
        "  force_private_tags: [pii]\n"
        "  auto_redirect_enabled: true\n",
        encoding="utf-8",
    )
    priv_epic = _setup_private_stream(repo, stream_id="crm", category="crm")
    pub_epic = epic_mod.load_epic(repo / "specs" / "EPIC_000_EOS")

    written = epic_mod.new_card(
        pub_epic,
        "S1-88",
        "Auto-redirected private card",
        "S1",
        tags=["pii"],
        scope="Redirected safely",
    )
    assert written.resolve() == (priv_epic / "_eos" / "work" / "S1-88.md").resolve()
    assert not (pub_epic.work / "S1-88.md").exists()


# ---------------------------------------------------------------------------
# 4. check-privacy --strict & DOC-11 integration
# ---------------------------------------------------------------------------


def test_check_privacy_and_doctor_doc11_catch_unignored_staged_tracked_and_pass_clean(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    priv_epic = _setup_private_stream(repo, stream_id="crm", category="crm")
    epic_mod.new_card(
        epic_mod.load_epic(priv_epic),
        "CRM-01",
        "Clean private card",
        "CRM",
        visibility="private",
        scope="Safe inside .eos-local",
    )

    # Clean pass
    clean_rep = eos_privacy.check_privacy(repo, strict=True)
    assert clean_rep["ok"] is True, clean_rep["findings"]
    assert clean_rep["findings"] == []
    doc_clean = eos_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert not any(f["code"] == "DOC-11" for f in doc_clean["findings"])

    # Case 1: Unignored private stream
    unig_dir = _setup_private_stream(
        repo,
        stream_id="priv-unignored",
        category="advisory",
        epic_id="EPIC_004_PRV",
        rel_epic_dir="specs/EPIC_004_PRV_UNIGNORED",
        local_streams_rel="eos/eos_local_streams.yaml",
    )
    rep_unig = eos_privacy.check_privacy(repo, strict=True)
    assert rep_unig["ok"] is False
    assert any(f["code"] == "PRIV-01" and "specs/EPIC_004_PRV_UNIGNORED" in f["path"] for f in rep_unig["findings"])
    doc_unig = eos_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert doc_unig["ok"] is False
    assert any(f["code"] == "DOC-11" and "specs/EPIC_004_PRV_UNIGNORED" in f["path"] for f in doc_unig["findings"])

    # Clean up unignored stream for next case
    (repo / "eos" / "eos_local_streams.yaml").unlink()

    # Case 2: Staged private card (manually crafted & git add -f)
    staged_card = unig_dir / "_eos" / "work" / "S1-01.md"
    staged_card.write_text(
        "---\nid: S1-01\ntitle: Staged leak\nstage: S1\nlane: core\ngate: null\nstatus: todo\n"
        "visibility: private\nowner: null\ndepends_on: []\ndecisions: []\nspec: []\nevidence: []\n"
        "created: 2026-12-08\nupdated: 2026-12-08\n---\n\n## Scope\nLeak\n\n## Acceptance\nNo\n\n"
        "## Key facts\nNone\n\n## History\n- 2026-12-08 — created\n\n## Remaining\nFix\n",
        encoding="utf-8",
    )
    _git(repo, "add", "-f", str(staged_card.relative_to(repo)))

    rep_staged = eos_privacy.check_privacy(repo, strict=True)
    assert rep_staged["ok"] is False
    assert any(f["code"] == "PRIV-03" and "S1-01.md" in f["path"] for f in rep_staged["findings"])

    # CLI check-privacy --strict --json fails non-zero
    cli_fail = _run_epic(repo, "check-privacy", "--strict", "--json")
    assert cli_fail.returncode == 1
    assert json.loads(cli_fail.stdout)["ok"] is False

    # Case 3: Committed / tracked private card
    _git(repo, "commit", "-m", "Accidental private card commit")
    rep_tracked = eos_privacy.check_privacy(repo, strict=True)
    assert rep_tracked["ok"] is False
    assert any(f["code"] == "PRIV-04" and "S1-01.md" in f["path"] for f in rep_tracked["findings"])
    doc_tracked = eos_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert doc_tracked["ok"] is False
    assert any(f["code"] == "DOC-11" and "S1-01.md" in f["path"] for f in doc_tracked["findings"])


def test_check_privacy_handles_non_git_dir_cleanly(tmp_path: Path) -> None:
    plain_dir = tmp_path / "non_git_project"
    plain_dir.mkdir()
    rep = eos_privacy.check_privacy(plain_dir, strict=True)
    assert rep["is_git_repo"] is False
    assert rep["ok"] is True
    assert rep["findings"] == []


# ---------------------------------------------------------------------------
# 5. Non-destructive git hook installer + real git commit block
# ---------------------------------------------------------------------------


def test_install_privacy_hooks_preserves_existing_idempotent_and_blocks_git_commit(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    hooks_dir = repo / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    log_file = tmp_path / "custom_hook.log"
    pre_commit = hooks_dir / "pre-commit"
    pre_commit.write_text(f'#!/bin/sh\necho "custom-ran" >> "{log_file}"\n', encoding="utf-8")
    os.chmod(pre_commit, 0o755)

    # First install via CLI
    res1 = _run_epic(repo, "privacy", "install-hook", "--json")
    assert res1.returncode == 0, res1.stderr
    payload1 = json.loads(res1.stdout)
    assert payload1["ok"] is True
    by_hook = {it["hook"]: it for it in payload1["installed"]}
    assert by_hook["pre-commit"]["action"] == "appended"
    assert by_hook["pre-push"]["action"] == "created"

    pc_text = pre_commit.read_text(encoding="utf-8")
    assert 'echo "custom-ran"' in pc_text
    assert pc_text.count(eos_privacy.PRIVACY_HOOK_START) == 1
    assert pc_text.count(eos_privacy.PRIVACY_HOOK_END) == 1
    assert (pre_commit.stat().st_mode & 0o111) != 0
    assert ((hooks_dir / "pre-push").stat().st_mode & stat.S_IXUSR) != 0

    # Idempotent second run
    res2 = eos_privacy.install_privacy_hooks(repo, pre_commit=True, pre_push=True)
    assert all(it["action"] == "unchanged" for it in res2["installed"])

    # Clean normal commit succeeds and preserves custom hook execution
    (repo / "README_NORMAL.md").write_text("public note\n", encoding="utf-8")
    _git(repo, "add", "README_NORMAL.md")
    good_commit = _git(repo, "commit", "-m", "Allowed public commit", check=False)
    assert good_commit.returncode == 0, good_commit.stderr + good_commit.stdout
    assert "custom-ran" in log_file.read_text(encoding="utf-8")

    # Staging a private card causes real `git commit` to fail closed!
    leak_card = repo / "specs" / "EPIC_000_EOS" / "_eos" / "work" / "S1-77.md"
    leak_card.write_text(
        "---\nid: S1-77\ntitle: Hook test leak\nstage: S1\nlane: core\ngate: null\nstatus: todo\n"
        "visibility: private\nowner: null\ndepends_on: []\ndecisions: []\nspec: []\nevidence: []\n"
        "created: 2026-12-08\nupdated: 2026-12-08\n---\n\n## Scope\nSecret\n\n## Acceptance\nBlocked\n\n"
        "## Key facts\nNone\n\n## History\n- 2026-12-08 — created\n\n## Remaining\nNone\n",
        encoding="utf-8",
    )
    _git(repo, "add", str(leak_card.relative_to(repo)))
    blocked_commit = _git(repo, "commit", "-m", "Should be blocked by pre-commit", check=False)
    assert blocked_commit.returncode != 0
    assert "Privacy" in (blocked_commit.stderr + blocked_commit.stdout) or "PRIV-" in (
        blocked_commit.stderr + blocked_commit.stdout
    )


# ---------------------------------------------------------------------------
# 6. Safe physical move_card_to_private_stream()
# ---------------------------------------------------------------------------


def test_move_card_to_private_stream_happy_path_and_refusals(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    priv_epic = _setup_private_stream(repo, stream_id="crm", category="crm")

    pub_epic = epic_mod.load_epic(repo / "specs" / "EPIC_000_EOS")
    src_card = epic_mod.new_card(
        pub_epic,
        "S1-40",
        "Moveable confidential card",
        "S1",
        scope="Sensitive content to move.",
    )
    assert src_card.is_file()

    # Refusal: non-private stream
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\nstreams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epic_stream\n"
        "    path: specs/EPIC_000_EOS\n"
        "    private: false\n",
        encoding="utf-8",
    )
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_nonpriv:
        eos_privacy.move_card_to_private_stream(repo, card_path=src_card, target_stream_id="epics")
    assert exc_nonpriv.value.decision == "block_private_in_tracked_path"
    assert src_card.is_file()

    # Refusal: private stream that is NOT gitignored
    _setup_private_stream(
        repo,
        stream_id="unignored-priv",
        category="advisory",
        epic_id="EPIC_005_PRV",
        rel_epic_dir="specs/EPIC_005_PRV_UNIGNORED",
        local_streams_rel="eos/eos_local_streams.yaml",
    )
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_unig:
        eos_privacy.move_card_to_private_stream(repo, card_path=src_card, target_stream_id="unignored-priv")
    assert exc_unig.value.decision == "block_private_not_gitignored"
    assert src_card.is_file()

    # Happy path: move physically into verified gitignored private stream via CLI
    mv_proc = _run_epic(repo, "privacy", "move", str(src_card.relative_to(repo)), "--to-stream", "crm", "--json")
    assert mv_proc.returncode == 0, mv_proc.stderr
    mv_res = json.loads(mv_proc.stdout)
    assert mv_res["ok"] is True
    assert mv_res["stream_id"] == "crm"
    assert mv_res["verified_gitignored"] is True
    assert mv_res["old_path"] == "specs/EPIC_000_EOS/_eos/work/S1-40.md"
    assert mv_res["new_path"] == ".eos-local/streams/crm/EPIC_001_CRM/_eos/work/S1-40.md"
    assert not src_card.exists()

    dest_card = priv_epic / "_eos" / "work" / "S1-40.md"
    assert dest_card.is_file()
    moved_text = dest_card.read_text(encoding="utf-8")
    assert "visibility: private" in moved_text
    assert "stream: crm" in moved_text
    assert "Sensitive content to move." in moved_text

    # Refusal: in-place / same-directory move after already inside private stream
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_inplace:
        eos_privacy.move_card_to_private_stream(repo, card_path=dest_card, target_stream_id="crm")
    assert exc_inplace.value.decision == "block_private_in_tracked_path"


def test_install_privacy_hooks_works_in_linked_git_worktree(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, name="main_repo")
    wt_dir = tmp_path / "linked_wt"
    _git(repo, "worktree", "add", "-b", "wt-branch", str(wt_dir))

    res = eos_privacy.install_privacy_hooks(wt_dir, pre_commit=True, pre_push=False)
    assert res["ok"] is True
    assert Path(res["hooks_dir"]).resolve() == (repo / ".git" / "hooks").resolve()
    assert (repo / ".git" / "hooks" / "pre-commit").is_file()


def test_rewrite_card_visibility_and_stream_quotes_special_stream_ids() -> None:
    sample = "---\nid: S1-99\ntitle: Demo\nupdated: '2026-12-08'\n---\n\n# Body\n"
    rewritten = eos_privacy._rewrite_card_visibility_and_stream(sample, stream_id="crm: private #1")
    assert "visibility: private" in rewritten
    assert 'stream: "crm: private #1"' in rewritten
