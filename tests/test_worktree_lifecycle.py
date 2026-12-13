"""Comprehensive unit and integration tests for framework/cns_worktree.py (EPIC_024_WKT / S1-01)."""

from __future__ import annotations

import ast
import itertools
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_worktree  # noqa: E402


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} failed in {cwd} (rc={proc.returncode}): {proc.stderr or proc.stdout}"
        )
    return proc


def _init_repo(repo_dir: Path, *, default_branch: str = "main") -> Path:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", default_branch)
    _git(repo_dir, "config", "user.email", "eos-test@example.com")
    _git(repo_dir, "config", "user.name", "EOS Test")
    (repo_dir / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (repo_dir / "app.py").write_text("def hello():\n    return 'v1'\n", encoding="utf-8")
    _git(repo_dir, "add", "README.md", "app.py")
    _git(repo_dir, "commit", "-m", "initial commit")
    return repo_dir


def test_module_static_hygiene_zero_network_zero_shell_true() -> None:
    src_path = FRAMEWORK / "cns_worktree.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), str(src_path))
    banned_net = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "xmlrpc", "requests", "httpx", "aiohttp"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned_net
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned_net
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    raise AssertionError(f"shell=True forbidden at line {node.lineno}")


def test_evaluate_worktree_release_gate_all_32_states() -> None:
    seen_decisions: set[str] = set()
    states = list(itertools.product([False, True], repeat=5))
    assert len(states) == 32

    for configured, exists, dirty, merged, override in states:
        decision = cns_worktree.evaluate_worktree_release_gate(
            configured, exists, dirty, merged, override
        )
        assert decision in cns_worktree.WORKTREE_RELEASE_GATE_DECISIONS
        seen_decisions.add(decision)

        if not configured:
            assert decision == "allow_no_worktree"
        elif override:
            assert decision == "allow_accepted_override"
        elif not exists:
            assert decision == "block_missing_worktree"
        elif dirty:
            assert decision == "block_dirty_worktree"
        elif not merged:
            assert decision == "block_unmerged_worktree"
        else:
            assert decision == "allow_clean_merged"

        if dirty and not override and configured:
            assert decision != "allow_clean_merged"
        if not merged and not override and configured:
            assert decision != "allow_clean_merged"
        if not exists and not override and configured:
            assert decision != "allow_clean_merged"

    assert seen_decisions == set(cns_worktree.WORKTREE_RELEASE_GATE_DECISIONS)


def test_ide_worktree_discovery_and_boundary_validation(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "my-repo")
    sibling_wt = tmp_path / "my-repo-wt-S1-01-e1"
    ag_wt = tmp_path / ".gemini" / "antigravity" / "worktrees" / "conv-123" / "worker-1"
    claude_wt = tmp_path / ".claude" / "worktrees" / "agent-cc"
    cursor_wt = tmp_path / ".cursor" / "worktrees" / "agent-cur"
    devin_wt = tmp_path / ".devin" / "worktrees" / "agent-dev"
    spaced_wt = tmp_path / "wt with spaces"

    for p in (ag_wt.parent, claude_wt.parent, cursor_wt.parent, devin_wt.parent):
        p.mkdir(parents=True, exist_ok=True)

    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-01", str(sibling_wt), "main")
    _git(repo, "worktree", "add", "-b", "antigravity/feat-a", str(ag_wt), "main")
    _git(repo, "worktree", "add", "-b", "claude/feat-b", str(claude_wt), "main")
    _git(repo, "worktree", "add", "-b", "cursor/feat-c", str(cursor_wt), "main")
    _git(repo, "worktree", "add", "-b", "devin/feat-d", str(devin_wt), "main")
    _git(repo, "worktree", "add", "-b", "manual/feat-e", str(spaced_wt), "main")

    # Resolving primary root from deep inside a linked worktree collapses to primary checkout.
    ag_sub = ag_wt / "subdir"
    ag_sub.mkdir(parents=True, exist_ok=True)
    assert cns_worktree.resolve_primary_repo_root(ag_sub) == Path(os.path.realpath(repo))
    assert cns_worktree.resolve_primary_repo_root(sibling_wt) == Path(os.path.realpath(repo))

    # Discovery from inside a linked worktree returns all 7 worktrees with accurate providers & metadata.
    discovered = cns_worktree.discover_worktrees(ag_wt)
    by_path = {Path(w["path"]): w for w in discovered}
    assert len(discovered) == 7

    primary_rec = by_path[Path(os.path.realpath(repo))]
    assert primary_rec["is_primary"] is True
    assert primary_rec["is_linked"] is False
    assert primary_rec["git_entry_type"] == "dir"
    assert primary_rec["provider"] == "manual"

    expected_providers = {
        Path(os.path.realpath(sibling_wt)): "eos",
        Path(os.path.realpath(ag_wt)): "antigravity",
        Path(os.path.realpath(claude_wt)): "claude-code",
        Path(os.path.realpath(cursor_wt)): "cursor",
        Path(os.path.realpath(devin_wt)): "devin",
        Path(os.path.realpath(spaced_wt)): "manual",
    }
    for wt_real, expected_prov in expected_providers.items():
        rec = by_path[wt_real]
        assert rec["is_primary"] is False
        assert rec["is_linked"] is True
        assert rec["git_entry_type"] == "file"
        assert rec["shares_common_dir"] is True
        assert rec["provider"] == expected_prov

    # Auto-detect & auto-bind when invoked inside an IDE worktree (even from a subdirectory).
    assert cns_worktree.classify_worktree_provider("/tmp/custom-wt", "swarm-w1-worker-abc123") == "antigravity"
    detected = cns_worktree.detect_current_linked_worktree(ag_sub, primary_root=repo)
    assert detected is not None
    assert Path(detected["path"]) == Path(os.path.realpath(ag_wt))
    assert detected["provider"] == "antigravity"

    bound = cns_worktree.bind_current_worktree(ag_sub)
    assert bound is not None
    assert bound["worktree"] == str(Path(os.path.realpath(ag_wt)))
    assert bound["branch"] == "antigravity/feat-a"
    assert bound["provider"] == "antigravity"

    # Primary checkout should NOT auto-detect as a linked worktree.
    assert cns_worktree.detect_current_linked_worktree(repo) is None
    assert cns_worktree.bind_current_worktree(repo) is None

    # Validate boundary acceptance across linked worktrees (even when repo_root arg is another linked wt).
    for valid_wt in (sibling_wt, ag_wt, claude_wt, cursor_wt, spaced_wt):
        assert cns_worktree.validate_worktree_path(claude_wt, valid_wt) == Path(os.path.realpath(valid_wt))

    # Reject traversal, tilde, control chars, and unregistered external paths (including another git repo!).
    unregistered_dir = tmp_path / "unregistered"
    unregistered_dir.mkdir()
    foreign_repo = _init_repo(tmp_path / "foreign-repo")
    for bad_path in (
        "",
        "   ",
        "../my-repo-wt-S1-01-e1",
        "subdir/../../etc",
        "~/.gemini/antigravity/worktrees/x",
        f"{sibling_wt}\x00evil",
        f"{sibling_wt}\nevil",
        str(unregistered_dir),
        str(foreign_repo),
    ):
        with pytest.raises(cns_worktree.WorktreeError):
            cns_worktree.validate_worktree_path(repo, bad_path)


def test_detached_head_active_git_ops_and_split_brain_eos_diff(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    wt = tmp_path / "repo-wt-detached"
    _git(repo, "worktree", "add", "--detach", str(wt), "main")

    # Detached HEAD cleanly detected and ancestor-verified when clean.
    info = cns_worktree.bind_worktree(repo, wt)
    assert info["detached"] is True
    assert info["branch"] is None
    merged_clean = cns_worktree.verify_branch_merged(repo, wt, target_branch="main")
    assert merged_clean["merged"] is True
    assert merged_clean["method"] == "ancestor"

    # Add an unmerged commit on detached HEAD.
    (wt / "feature.txt").write_text("work\n", encoding="utf-8")
    _git(wt, "add", "feature.txt")
    _git(wt, "commit", "-m", "detached commit")
    unmerged = cns_worktree.verify_branch_merged(repo, wt, target_branch="main")
    assert unmerged["merged"] is False
    assert unmerged["method"] == "unmerged"
    assert unmerged["ahead_commits"] == 1

    # Split-brain _eos/ diff detection in linked worktree (vs. primary checkout).
    (wt / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (wt / "_eos" / "work" / "S1-01.md").write_text("split brain edit\n", encoding="utf-8")
    (repo / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (repo / "_eos" / "work" / "S1-01.md").write_text("primary edit\n", encoding="utf-8")

    wts = {Path(w["path"]): w for w in cns_worktree.discover_worktrees(repo)}
    linked_rec = wts[Path(os.path.realpath(wt))]
    primary_rec = wts[Path(os.path.realpath(repo))]
    assert linked_rec["split_brain_eos_diff"] is True
    assert "_eos/work/S1-01.md" in linked_rec["dirty_eos_files"]
    assert primary_rec["split_brain_eos_diff"] is False

    # Clean up dirty _eos before checking active Git op markers.
    shutil.rmtree(wt / "_eos")
    chk_unmerged = cns_worktree.check_worktree(repo, wt, target_branch="main")
    assert chk_unmerged["decision"] == "block_unmerged_worktree"

    # Simulate active Git operations (MERGE_HEAD, rebase-merge, CHERRY_PICK_HEAD, BISECT_LOG).
    git_dir = cns_worktree.resolve_git_dir(wt)
    assert git_dir is not None and git_dir != (repo / ".git")
    for marker in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "BISECT_LOG"):
        marker_path = git_dir / marker
        marker_path.write_text("deadbeef\n", encoding="utf-8")
        try:
            assert cns_worktree.detect_active_git_op(wt) == marker
            res = cns_worktree.verify_branch_merged(repo, wt, target_branch="main")
            assert res["merged"] is False
            assert res["method"] == "in_progress_git_op"
            assert res["active_git_op"] == marker
            chk = cns_worktree.check_worktree(repo, wt, target_branch="main")
            assert chk["decision"] == "block_dirty_worktree"
        finally:
            marker_path.unlink()

    rebase_dir = git_dir / "rebase-merge"
    rebase_dir.mkdir()
    try:
        assert cns_worktree.detect_active_git_op(wt) == "rebase-merge"
        chk = cns_worktree.check_worktree(repo, wt, target_branch="main")
        assert chk["decision"] == "block_dirty_worktree"
    finally:
        rebase_dir.rmdir()


def test_squash_merge_equivalence_and_lt_238_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path / "repo")
    wt_squash = tmp_path / "repo-wt-squash"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-01", str(wt_squash), "main")

    # Make 2 commits on the feature worktree.
    (wt_squash / "feat.py").write_text("x = 1\n", encoding="utf-8")
    _git(wt_squash, "add", "feat.py")
    _git(wt_squash, "commit", "-m", "feat part 1")
    (wt_squash / "feat.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    _git(wt_squash, "add", "feat.py")
    _git(wt_squash, "commit", "-m", "feat part 2")

    # Before squash-merge: must fail closed as unmerged (both paths).
    pre = cns_worktree.verify_branch_merged(repo, wt_squash, target_branch="main")
    assert pre["merged"] is False
    assert pre["method"] == "unmerged"
    pre_lt238 = cns_worktree.verify_branch_merged(
        repo, wt_squash, target_branch="main", _force_merge_tree_unsupported=True
    )
    assert pre_lt238["merged"] is False
    assert pre_lt238["method"] == "unmerged"

    # Squash-merge onto main (HEAD of wt_squash is NOT an ancestor of main).
    _git(repo, "merge", "--squash", "eos/EPIC_024_WKT/S1-01")
    _git(repo, "commit", "-m", "squash merge S1-01")

    # 1. Git >= 2.38 merge-tree --write-tree path.
    res_modern = cns_worktree.verify_branch_merged(repo, wt_squash, target_branch="main")
    assert res_modern["merged"] is True
    assert res_modern["method"] == "tree_equivalent"
    assert res_modern["equivalence_detail"] == "merge_tree_write_tree"

    # 2. Forced Git < 2.38 fallback path (patch-id / identical tree).
    res_lt238 = cns_worktree.verify_branch_merged(
        repo, wt_squash, target_branch="main", _force_merge_tree_unsupported=True
    )
    assert res_lt238["merged"] is True
    assert res_lt238["method"] == "tree_equivalent"

    # 3. Also test when main moves ahead on the SAME file after squash-merge (patch-id rescue).
    (repo / "feat.py").write_text("x = 1\ny = 2\nz = 3\n", encoding="utf-8")
    _git(repo, "add", "feat.py")
    _git(repo, "commit", "-m", "post-squash edit on main")

    res_post_edit = cns_worktree.verify_branch_merged(
        repo, wt_squash, target_branch="main", _force_merge_tree_unsupported=True
    )
    assert res_post_edit["merged"] is True
    assert res_post_edit["method"] == "tree_equivalent"
    assert res_post_edit["equivalence_detail"] == "squash_patch_id"

    # 4. Divergent unmerged branch with conflicting edit on main MUST still fail.
    wt_div = tmp_path / "repo-wt-divergent"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-02", str(wt_div), "main")
    (wt_div / "app.py").write_text("def hello():\n    return 'branch'\n", encoding="utf-8")
    _git(wt_div, "add", "app.py")
    _git(wt_div, "commit", "-m", "unmerged branch change")
    (repo / "app.py").write_text("def hello():\n    return 'main-conflict'\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "conflicting main change")

    div_res = cns_worktree.verify_branch_merged(repo, wt_div, target_branch="main")
    assert div_res["merged"] is False
    assert div_res["method"] == "unmerged"

    # 5. Automatic fallback when `git merge-tree --write-tree` returns exit 129 (old Git).
    orig_run_git = cns_worktree._run_git

    def _mock_old_git(cwd: Path | str, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if len(args) >= 2 and args[0] == "merge-tree" and args[1] == "--write-tree":
            return subprocess.CompletedProcess(
                ["git", *args], returncode=129, stdout="", stderr="usage: git merge-tree <base> <branch1> <branch2>"
            )
        return orig_run_git(cwd, args, **kwargs)

    monkeypatch.setattr(cns_worktree, "_run_git", _mock_old_git)
    res_auto_fallback = cns_worktree.verify_branch_merged(repo, wt_squash, target_branch="main")
    assert res_auto_fallback["merged"] is True
    assert res_auto_fallback["method"] == "tree_equivalent"


def test_spawn_worktree_and_allowlist_symlink_traversal_refusal(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "alpha-repo")
    cns_local = repo / ".eos-local"
    cns_local.mkdir(parents=True)
    (repo / ".env.local").write_text("LOCAL_FLAG=1\n", encoding="utf-8")
    (repo / "cfg").mkdir()
    (repo / "cfg" / "settings.json").write_text('{"mode":"dev"}\n', encoding="utf-8")
    (cns_local / "worktree_env_allowlist").write_text(
        "# Local bootstrap files\n.env.local\ncfg\nmissing_optional.txt\n",
        encoding="utf-8",
    )

    spawned = cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S1-01", epoch=1, base_ref="main")
    wt_path = Path(spawned["worktree"])
    assert wt_path.name == "alpha-repo-wt-EPIC_024_WKT-S1-01-e1"
    assert wt_path.parent == Path(os.path.realpath(tmp_path))
    assert spawned["branch"] == "eos/EPIC_024_WKT/S1-01"
    assert (wt_path / ".env.local").read_text(encoding="utf-8") == "LOCAL_FLAG=1\n"
    assert (wt_path / "cfg" / "settings.json").read_text(encoding="utf-8") == '{"mode":"dev"}\n'
    assert set(spawned["allowlist_sync"]["copied"]) == {".env.local", "cfg"}
    assert {"entry": "missing_optional.txt", "reason": "missing"} in spawned["allowlist_sync"]["skipped"]

    # Existing files in destination must NOT be overwritten.
    (wt_path / ".env.local").write_text("LOCAL_FLAG=custom\n", encoding="utf-8")
    resync = cns_worktree.sync_worktree_env_allowlist(repo, wt_path)
    assert (wt_path / ".env.local").read_text(encoding="utf-8") == "LOCAL_FLAG=custom\n"
    assert {"entry": ".env.local", "reason": "exists"} in resync["skipped"]

    # Outside secret target for symlink tests.
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("TOP_SECRET\n", encoding="utf-8")

    # Reject forbidden allowlist entries (traversal, tilde, absolute, NUL, internal prefixes).
    for bad_entry in (
        "../outside_secret.txt",
        "cfg/../../outside_secret.txt",
        "~/.ssh/id_ed25519",
        str(outside_secret),
        "/etc/passwd",
        ".git/hooks/post-checkout",
        "_eos/STATE.md",
        ".eos-board/presence.json",
        ".eos-local/usage_ledger.json",
        "bad\x00name",
    ):
        (cns_local / "worktree_env_allowlist").write_text(f"{bad_entry}\n", encoding="utf-8")
        with pytest.raises(cns_worktree.WorktreeError):
            cns_worktree.sync_worktree_env_allowlist(repo, wt_path)

    # Reject symlinked file directly listed in allowlist.
    (repo / "link_secret").symlink_to(outside_secret)
    (cns_local / "worktree_env_allowlist").write_text("link_secret\n", encoding="utf-8")
    with pytest.raises(cns_worktree.WorktreeError):
        cns_worktree.sync_worktree_env_allowlist(repo, wt_path)
    assert not (wt_path / "link_secret").exists()

    # Reject symlink planted inside an allowlisted directory.
    (repo / "cfg" / "nested_link").symlink_to(outside_secret)
    (cns_local / "worktree_env_allowlist").write_text("cfg\n", encoding="utf-8")
    with pytest.raises(cns_worktree.WorktreeError):
        cns_worktree.sync_worktree_env_allowlist(repo, wt_path)
    assert not (wt_path / "cfg" / "nested_link").exists()

    # Reject symlinked worktree_env_allowlist file itself.
    real_list = tmp_path / "external_allowlist"
    real_list.write_text(".env.local\n", encoding="utf-8")
    (cns_local / "worktree_env_allowlist").unlink()
    (cns_local / "worktree_env_allowlist").symlink_to(real_list)
    with pytest.raises(cns_worktree.WorktreeError):
        cns_worktree.sync_worktree_env_allowlist(repo, wt_path)


def test_gc_worktrees_non_destructive_dry_run_and_confirm(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "gc-repo")

    # 1. Clean merged worktree bound to closed card -> eligible for GC.
    wt_done = tmp_path / "gc-repo-wt-done"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-01", str(wt_done), "main")

    # 2. Clean merged worktree bound to in_progress card -> skipped.
    wt_active = tmp_path / "gc-repo-wt-active"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-02", str(wt_active), "main")

    # 3. Clean merged worktree locked -> skipped.
    wt_locked = tmp_path / "gc-repo-wt-locked"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-03", str(wt_locked), "main")
    _git(repo, "worktree", "lock", str(wt_locked))

    # 4. Dirty worktree -> skipped.
    wt_dirty = tmp_path / "gc-repo-wt-dirty"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-04", str(wt_dirty), "main")
    (wt_dirty / "scratch.txt").write_text("dirty\n", encoding="utf-8")

    # 5. Unmerged worktree -> skipped.
    wt_unmerged = tmp_path / "gc-repo-wt-unmerged"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-05", str(wt_unmerged), "main")
    (wt_unmerged / "wip.py").write_text("wip = True\n", encoding="utf-8")
    _git(wt_unmerged, "add", "wip.py")
    _git(wt_unmerged, "commit", "-m", "unmerged work")

    # 6. Unbound clean merged worktree with active presence -> skipped.
    wt_presence = tmp_path / "gc-repo-wt-presence"
    _git(repo, "worktree", "add", "-b", "manual/present", str(wt_presence), "main")

    card_statuses = {
        "S1-01": "done",
        "S1-02": "in_progress",
        "S1-03": "done",
        "S1-04": "done",
        "S1-05": "done",
    }

    # Dry run (default): removes nothing.
    dry = cns_worktree.gc_worktrees(
        repo,
        card_statuses=card_statuses,
        active_presence_worktrees={str(wt_presence)},
        target_branch="main",
    )
    assert dry["dry_run"] is True
    assert len(dry["eligible"]) == 1
    assert Path(dry["eligible"][0]["path"]) == Path(os.path.realpath(wt_done))
    assert dry["removed"] == []
    assert wt_done.is_dir()

    # Confirm run: removes ONLY wt_done; all others remain intact.
    confirmed = cns_worktree.gc_worktrees(
        repo,
        card_statuses=card_statuses,
        active_presence_worktrees={str(wt_presence)},
        target_branch="main",
        confirm=True,
    )
    assert confirmed["dry_run"] is False
    assert len(confirmed["removed"]) == 1
    assert Path(confirmed["removed"][0]["path"]) == Path(os.path.realpath(wt_done))
    assert not wt_done.exists()
    for preserved in (repo, wt_active, wt_locked, wt_dirty, wt_unmerged, wt_presence):
        assert preserved.is_dir()


def test_verify_commit_signature_and_commits_touching_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path / "sig-repo")
    (repo / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")
    _git(repo, "add", "DECISIONS.md")
    _git(repo, "commit", "-m", "add decisions")
    dec_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    (repo / "notes.txt").write_text("unrelated\n", encoding="utf-8")
    _git(repo, "add", "notes.txt")
    _git(repo, "commit", "-m", "add notes")
    notes_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # commits_touching_paths returns only commits touching DECISIONS.md.
    touched = cns_worktree.commits_touching_paths(repo, ["DECISIONS.md"])
    assert touched == [dec_sha]
    assert notes_sha not in touched

    with pytest.raises(cns_worktree.WorktreeError):
        cns_worktree.commits_touching_paths(repo, ["--evil-flag"])

    # Real unsigned commit fails closed.
    unsigned_res = cns_worktree.verify_commit_signature(repo, dec_sha)
    assert unsigned_res["signed"] is False
    assert unsigned_res["valid"] is False
    assert unsigned_res["reason"] == "no_signature"

    batch_unsigned = cns_worktree.verify_commits_signed(repo, [dec_sha, notes_sha])
    assert batch_unsigned["ok"] is False
    assert batch_unsigned["checked"] == 2
    assert len(batch_unsigned["failed"]) == 2

    # Real SSH-signed commit passes when ssh-keygen is installed.
    ssh_keygen = shutil.which("ssh-keygen")
    if ssh_keygen:
        key_path = tmp_path / "signing_key"
        subprocess.run(
            [ssh_keygen, "-t", "ed25519", "-N", "", "-f", str(key_path)],
            check=True,
            capture_output=True,
        )
        pub = (tmp_path / "signing_key.pub").read_text(encoding="utf-8").strip()
        allowed = tmp_path / "allowed_signers"
        allowed.write_text(f"eos-test@example.com {pub}\n", encoding="utf-8")
        _git(repo, "config", "gpg.format", "ssh")
        _git(repo, "config", "user.signingkey", str(key_path))
        _git(repo, "config", "gpg.ssh.allowedSignersFile", str(allowed))
        (repo / "DECISIONS.md").write_text("# Decisions\n\n- D-20261208-01\n", encoding="utf-8")
        _git(repo, "add", "DECISIONS.md")
        _git(repo, "commit", "-S", "-m", "signed decision commit")
        signed_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

        ssh_res = cns_worktree.verify_commit_signature(repo, signed_sha)
        assert ssh_res["signed"] is True
        assert ssh_res["valid"] is True
        assert ssh_res["format"] == "ssh"
        assert ssh_res["reason"] == "verified"

    # Mocked GPG valid, GPG bad, SSH valid, and silent-exit-0 fail-closed verification.
    def _mock_run_git_factory(stdout: str, stderr: str, rc: int):
        def _fake_run_git(cwd: Path | str, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            if args[:2] == ["verify-commit", "--raw"]:
                return subprocess.CompletedProcess(["git", *args], returncode=rc, stdout=stdout, stderr=stderr)
            return subprocess.CompletedProcess(["git", *args], returncode=0, stdout=str(repo / ".git") + "\n" + str(repo), stderr="")
        return _fake_run_git

    monkeypatch.setattr(
        cns_worktree,
        "_run_git",
        _mock_run_git_factory(
            "",
            "[GNUPG:] GOODSIG ABC12345 Test User <t@example.com>\n[GNUPG:] VALIDSIG DEADBEEF\n",
            0,
        ),
    )
    gpg_ok = cns_worktree.verify_commits_signed(repo, [dec_sha])
    assert gpg_ok["ok"] is True
    assert gpg_ok["results"][0]["format"] == "gpg"
    assert gpg_ok["results"][0]["valid"] is True

    monkeypatch.setattr(
        cns_worktree,
        "_run_git",
        _mock_run_git_factory(
            "",
            "[GNUPG:] ERRSIG ABC12345 1 8 00 1700000000 9\n[GNUPG:] NO_PUBKEY ABC12345\n",
            1,
        ),
    )
    gpg_bad = cns_worktree.verify_commit_signature(repo, dec_sha)
    assert gpg_bad["signed"] is True
    assert gpg_bad["valid"] is False
    assert gpg_bad["format"] == "gpg"
    assert gpg_bad["reason"] == "bad_or_untrusted_signature"

    monkeypatch.setattr(
        cns_worktree,
        "_run_git",
        _mock_run_git_factory("", "", 0),
    )
    silent_exit = cns_worktree.verify_commit_signature(repo, dec_sha)
    assert silent_exit["valid"] is False
    assert silent_exit["reason"] == "empty_verification_output"


def test_spawn_worktree_epoch_2_after_epoch_1_avoids_branch_collision(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "epoch-repo")

    sp1 = cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S1-05", epoch=1, base_ref="main")
    assert sp1["branch"] == "eos/EPIC_024_WKT/S1-05"
    assert Path(sp1["worktree"]).name == "epoch-repo-wt-EPIC_024_WKT-S1-05-e1"

    # Respawning for epoch=2 after rewind/reclaim must succeed without branch-already-exists failure
    sp2 = cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S1-05", epoch=2, base_ref="main")
    assert sp2["branch"] == "eos/EPIC_024_WKT/S1-05-e2"
    assert Path(sp2["worktree"]).name == "epoch-repo-wt-EPIC_024_WKT-S1-05-e2"
    assert Path(sp2["worktree"]).is_dir()

    # If base branch already exists even at epoch=1 (e.g. reused card directory removed but branch kept),
    # spawn_worktree appends -e1 instead of failing on branch collision.
    _git(repo, "worktree", "remove", "--force", sp1["worktree"])
    sp1_retry = cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S1-05", epoch=1, base_ref="main")
    assert sp1_retry["branch"] == "eos/EPIC_024_WKT/S1-05-e1"
    assert Path(sp1_retry["worktree"]).is_dir()

    _git(repo, "worktree", "remove", "--force", sp1_retry["worktree"])
    _git(repo, "worktree", "remove", "--force", sp2["worktree"])


def test_untracked_eos_pycache_ignored_while_real_dirty_files_still_block(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "non-python-repo")
    wt = tmp_path / "wt-clean"
    _git(repo, "worktree", "add", "-b", "feat/clean", str(wt), "main")

    # Running vendored eos/epic.py in a non-Python repo without __pycache__/ in .gitignore
    # emits untracked eos/__pycache__/*.pyc files; these must NOT trip dirty-worktree blocks.
    pycache = wt / "eos" / "__pycache__"
    pycache.mkdir(parents=True)
    (pycache / "epic.cpython-312.pyc").write_bytes(b"\x00pyc")
    nested_pycache = wt / "eos" / "modules" / "__pycache__"
    nested_pycache.mkdir(parents=True)
    (nested_pycache / "hooks.cpython-312.pyo").write_bytes(b"\x00pyo")

    chk = cns_worktree.check_worktree(repo, wt, target_branch="main")
    assert chk["is_dirty"] is False
    assert chk["merge_verified"] is True
    assert chk["decision"] == "allow_clean_merged"

    # Untracked user bytecode outside eos/ MUST still count as dirty (fail-closed).
    user_cache = wt / "src" / "__pycache__"
    user_cache.mkdir(parents=True)
    (user_cache / "app.cpython-312.pyc").write_bytes(b"\x00pyc")
    chk_user = cns_worktree.check_worktree(repo, wt, target_branch="main")
    assert chk_user["is_dirty"] is True
    assert chk_user["decision"] == "block_dirty_worktree"

    # Staged/tracked eos/__pycache__ file MUST also still count as dirty.
    (user_cache / "app.cpython-312.pyc").unlink()
    _git(wt, "add", "eos/__pycache__/epic.cpython-312.pyc")
    chk_staged = cns_worktree.check_worktree(repo, wt, target_branch="main")
    assert chk_staged["is_dirty"] is True
    assert chk_staged["decision"] == "block_dirty_worktree"
