"""Comprehensive tests for EOS v1.8.0 Doctor DOC-18 & O(1) index.lock preflight."""

from __future__ import annotations

import itertools
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_doctor  # noqa: E402
from eos_version import EOS_VERSION  # noqa: E402
import eos_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_clean_repo(tmp_path: Path, name: str = "doc18_repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    (repo / ".gitignore").write_text(
        "\n".join(eos_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )
    (repo / "AGENTS.md").write_text(
        f"# Project Rules\nRead eos/EOS_AGENT_RULES.md (EOS v{EOS_VERSION}).\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Clean EOS baseline")
    return repo


def _age_file(path: Path, seconds_ago: float) -> None:
    ts = time.time() - seconds_ago
    os.utime(path, (ts, ts))


# ---------------------------------------------------------------------------
# 1. Pure 64-State Gate Matrix
# ---------------------------------------------------------------------------


def test_evaluate_stale_lock_gate_all_64_states() -> None:
    seen_decisions: set[str] = set()
    states = list(itertools.product([False, True], repeat=6))
    assert len(states) == 64

    for explicit_fix, in_allowlist, no_sym_hard, age_ok, no_writer, inode_ok in states:
        dec = eos_doctor.evaluate_stale_lock_gate(
            explicit_fix,
            in_allowlist,
            no_sym_hard,
            age_ok,
            no_writer,
            inode_ok,
        )
        seen_decisions.add(dec)
        assert dec in eos_doctor.STALE_LOCK_GATE_DECISIONS

        if explicit_fix and in_allowlist and no_sym_hard and age_ok and no_writer and inode_ok:
            assert dec == "allow_unlink_stale_lock"
        elif not explicit_fix:
            assert dec == "deny_missing_explicit_fix_flag"
        elif not in_allowlist:
            assert dec == "deny_not_in_lock_allowlist"
        elif not no_sym_hard:
            assert dec == "deny_symlink_or_hardlink"
        elif not age_ok:
            assert dec == "deny_lock_too_fresh"
        elif not no_writer:
            assert dec == "deny_active_writer_or_probe_error"
        else:
            assert dec == "deny_inode_changed_toctou"

    assert seen_decisions == set(eos_doctor.STALE_LOCK_GATE_DECISIONS)


# ---------------------------------------------------------------------------
# 2. Clean Healthy Repos Stay Clean Under DOC-01..DOC-18
# ---------------------------------------------------------------------------


def test_doc18_healthy_repos_and_valid_worktree_stay_clean(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "clean_primary")
    rep = eos_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    assert rep["checks_executed"] == [f"DOC-{i:02d}" for i in range(1, 20)]
    assert rep["ok"] is True, rep["findings"]
    assert rep["clean"] is True, rep["findings"]
    assert [f for f in rep["findings"] if f["code"] == "DOC-18"] == []

    # With check_epics=False, DOC-18 is still executed
    rep_no_ep = eos_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert "DOC-18" in rep_no_ep["checks_executed"]
    assert [f for f in rep_no_ep["findings"] if f["code"] == "DOC-18"] == []

    # With a valid clean linked worktree, DOC-18 emits zero warnings
    wt = (tmp_path / "clean_primary-wt").resolve()
    _git(repo, "worktree", "add", str(wt), "-b", "feat/clean-wt")
    try:
        rep_wt = eos_doctor.run_doctor(repo, include_global=False, check_epics=False)
        assert [f for f in rep_wt["findings"] if f["code"] == "DOC-18"] == []
        rep_from_wt = eos_doctor.run_doctor(wt, include_global=False, check_epics=False)
        assert [f for f in rep_from_wt["findings"] if f["code"] == "DOC-18"] == []
    finally:
        _git(repo, "worktree", "remove", "--force", str(wt))

    # Active EOS repo itself stays clean under DOC-18
    rep_root = eos_doctor.run_doctor(ROOT, include_global=False, check_epics=False)
    assert "DOC-18" in rep_root["checks_executed"]
    assert [f for f in rep_root["findings"] if f["code"] == "DOC-18"] == []


# ---------------------------------------------------------------------------
# 3. Allowlist, Read-Only Scan, Generic fix=True Refusal, and --fix-stale-locks
# ---------------------------------------------------------------------------


def _isolate_ps_from_sibling_xdist_workers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep real ``lsof`` active while isolating ``ps`` from transient git commands in parallel pytest-xdist workers."""
    orig_run = eos_doctor.subprocess.run

    def _run_clean_ps(cmd: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "ps":
            return subprocess.CompletedProcess(cmd, returncode=0, stdout="", stderr="")
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(eos_doctor.subprocess, "run", _run_clean_ps)


def test_doc18_allowlist_and_explicit_fix_stale_locks_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_clean_repo(tmp_path, "locks_repo")
    wt = (tmp_path / "locks_repo-wt").resolve()
    _git(repo, "worktree", "add", str(wt), "-b", "feat/locks-wt")
    _isolate_ps_from_sibling_xdist_workers(monkeypatch)

    try:
        allowlisted_paths = [
            repo / ".git" / "index.lock",
            repo / ".git" / "HEAD.lock",
            repo / ".git" / "packed-refs.lock",
            repo / ".git" / "shallow.lock",
            repo / ".git" / "config.lock",
            repo / ".git" / "worktrees" / wt.name / "index.lock",
            repo / ".git" / "worktrees" / wt.name / "HEAD.lock",
            repo / ".git" / "refs" / "heads" / "main.lock",
            repo / ".git" / "refs" / "remotes" / "origin" / "topic" / "sub.lock",
        ]
        for lp in allowlisted_paths:
            lp.parent.mkdir(parents=True, exist_ok=True)
            lp.write_text("stale\n", encoding="utf-8")
            _age_file(lp, 300.0)

        # Non-allowlisted lockfile and fresh allowlisted lockfile must NEVER be touched
        non_allow = repo / ".git" / "objects" / "custom.lock"
        non_allow.parent.mkdir(parents=True, exist_ok=True)
        non_allow.write_text("do-not-delete\n", encoding="utf-8")
        _age_file(non_allow, 600.0)

        # Read-only scan detects all 9 allowlisted stale locks without removing any
        rep_ro = eos_doctor.run_doctor(repo, include_global=False, check_epics=False)
        doc18_stale = [
            f for f in rep_ro["findings"] if f["code"] == "DOC-18" and f["category"] == "stale_git_lock"
        ]
        assert len(doc18_stale) == len(allowlisted_paths)
        assert all(f["severity"] == "warning" for f in doc18_stale)
        assert all(lp.exists() for lp in allowlisted_paths)

        # Generic fix=True MUST NOT remove stale locks!
        rep_gen_fix = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, fix=True)
        doc18_after_gen = [
            f for f in rep_gen_fix["findings"] if f["code"] == "DOC-18" and f["category"] == "stale_git_lock"
        ]
        assert len(doc18_after_gen) == len(allowlisted_paths)
        assert all(lp.exists() for lp in allowlisted_paths)

        # Opt-in fix_stale_locks=True removes all 9 allowlisted stale locks and leaves non-allowlisted intact
        rep_fix = eos_doctor.run_doctor(
            repo,
            include_global=False,
            check_epics=False,
            fix_stale_locks=True,
        )
        assert [f for f in rep_fix["findings"] if f["code"] == "DOC-18"] == []
        assert rep_fix["workspace_friction_summary"]["locks_removed"] == len(allowlisted_paths)
        assert len(rep_fix["applied_fixes"]) == len(allowlisted_paths)
        assert all(not lp.exists() for lp in allowlisted_paths)
        assert non_allow.exists()
    finally:
        _git(repo, "worktree", "remove", "--force", str(wt))


def test_doc18_fresh_lock_never_deleted(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "fresh_lock")
    lock_p = repo / ".git" / "index.lock"
    lock_p.write_text("fresh\n", encoding="utf-8")
    _age_file(lock_p, 10.0)

    rep = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, fix_stale_locks=True)
    assert lock_p.exists()
    assert rep["workspace_friction_summary"]["locks_removed"] == 0
    assert rep["workspace_friction_summary"]["locks_refused"] >= 1


# ---------------------------------------------------------------------------
# 4. Stuck Mid-Op Markers (WARN ONLY — NEVER Auto-Deleted)
# ---------------------------------------------------------------------------


def test_doc18_stuck_mid_op_markers_warn_only_never_deleted(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "mid_op_repo")
    git_dir = repo / ".git"
    (git_dir / "MERGE_HEAD").write_text("0" * 40 + "\n", encoding="utf-8")
    (git_dir / "CHERRY_PICK_HEAD").write_text("0" * 40 + "\n", encoding="utf-8")
    (git_dir / "REBASE_HEAD").write_text("0" * 40 + "\n", encoding="utf-8")
    (git_dir / "rebase-merge").mkdir()
    (git_dir / "rebase-apply").mkdir()

    rep = eos_doctor.run_doctor(
        repo,
        include_global=False,
        check_epics=False,
        fix=True,
        fix_stale_locks=True,
    )
    mid_warns = [f for f in rep["findings"] if f["code"] == "DOC-18" and f["category"] == "stuck_git_mid_op"]
    assert len(mid_warns) == 5
    assert all(w["severity"] == "warning" and w["auto_fixable"] is False for w in mid_warns)
    assert rep["workspace_friction_summary"]["stuck_mid_ops"] == 5

    # Every marker MUST survive intact
    assert (git_dir / "MERGE_HEAD").is_file()
    assert (git_dir / "CHERRY_PICK_HEAD").is_file()
    assert (git_dir / "REBASE_HEAD").is_file()
    assert (git_dir / "rebase-merge").is_dir()
    assert (git_dir / "rebase-apply").is_dir()


# ---------------------------------------------------------------------------
# 5. Symlink, Hardlink, Live Writer, Probe Error & TOCTOU Refusals
# ---------------------------------------------------------------------------


def test_doc18_rejects_symlinks_and_hardlinks(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "sym_hard_repo")
    outside_a = tmp_path / "outside_secret_a.txt"
    outside_a.write_text("keep-me-a\n", encoding="utf-8")
    _age_file(outside_a, 300.0)

    # Symlinked index.lock
    idx_lock = repo / ".git" / "index.lock"
    os.symlink(outside_a, idx_lock)

    # Hardlinked HEAD.lock (st_nlink == 2)
    outside_b = tmp_path / "outside_secret_b.txt"
    outside_b.write_text("keep-me-b\n", encoding="utf-8")
    _age_file(outside_b, 300.0)
    head_lock = repo / ".git" / "HEAD.lock"
    os.link(outside_b, head_lock)

    # Symlinked directory under refs/
    ext_refs_dir = tmp_path / "ext_refs"
    ext_refs_dir.mkdir()
    ext_lock = ext_refs_dir / "main.lock"
    ext_lock.write_text("keep-me-c\n", encoding="utf-8")
    _age_file(ext_lock, 300.0)
    os.symlink(ext_refs_dir, repo / ".git" / "refs" / "evil_sym")

    rep = eos_doctor.run_doctor(
        repo,
        include_global=False,
        check_epics=False,
        fix_stale_locks=True,
    )
    unsafe = [f for f in rep["findings"] if f["code"] == "DOC-18" and f["category"] == "unsafe_git_lock"]
    assert len(unsafe) == 2
    assert idx_lock.is_symlink()
    assert head_lock.exists()
    assert outside_a.read_text(encoding="utf-8") == "keep-me-a\n"
    assert outside_b.read_text(encoding="utf-8") == "keep-me-b\n"
    assert ext_lock.exists()


def test_doc18_rejects_live_open_writer_and_clears_after_exit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_clean_repo(tmp_path, "live_writer_repo")
    lock_p = repo / ".git" / "index.lock"
    lock_p.write_text("held\n", encoding="utf-8")
    _age_file(lock_p, 300.0)
    _isolate_ps_from_sibling_xdist_workers(monkeypatch)

    # Hold lock_p open in a real background Python process
    holder = subprocess.Popen(
        [sys.executable, "-c", "import sys, time; f=open(sys.argv[1],'r+'); print('READY', flush=True); time.sleep(15)", str(lock_p)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder.stdout is not None
        ready = holder.stdout.readline().strip()
        assert ready == "READY"

        rep_held = eos_doctor.run_doctor(
            repo,
            include_global=False,
            check_epics=False,
            fix_stale_locks=True,
        )
        assert lock_p.exists()
        assert rep_held["workspace_friction_summary"]["locks_removed"] == 0
    finally:
        holder.terminate()
        holder.wait(timeout=5)

    # Once holder exits, fix_stale_locks=True cleans it up
    rep_after = eos_doctor.run_doctor(
        repo,
        include_global=False,
        check_epics=False,
        fix_stale_locks=True,
    )
    assert not lock_p.exists()
    assert rep_after["workspace_friction_summary"]["locks_removed"] == 1


def test_doc18_fails_closed_on_probe_errors_and_active_ps_writer(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_clean_repo(tmp_path, "probe_err_repo")
    lock_p = repo / ".git" / "index.lock"
    lock_p.write_text("stale\n", encoding="utf-8")
    _age_file(lock_p, 300.0)

    orig_run = subprocess.run

    def _lsof_error_run(cmd: Any, *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if isinstance(cmd, list) and cmd and cmd[0] == "lsof":
            return subprocess.CompletedProcess(cmd, returncode=2, stdout="", stderr="lsof failed")
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(eos_doctor.subprocess, "run", _lsof_error_run)
    rep_lsof_err = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, fix_stale_locks=True)
    assert lock_p.exists()
    unver = [f for f in rep_lsof_err["findings"] if f["code"] == "DOC-18" and f["category"] == "stale_git_lock_unverified"]
    assert len(unver) == 1
    assert unver[0]["details"]["gate_decision"] == "deny_active_writer_or_probe_error"

    def _ps_error_run(cmd: Any, *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if isinstance(cmd, list) and cmd and cmd[0] == "lsof":
            return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="")
        if isinstance(cmd, list) and cmd and cmd[0] == "ps":
            return subprocess.CompletedProcess(cmd, returncode=2, stdout="", stderr="ps error")
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(eos_doctor.subprocess, "run", _ps_error_run)
    rep_ps_err = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, fix_stale_locks=True)
    assert lock_p.exists()
    assert rep_ps_err["workspace_friction_summary"]["locks_removed"] == 0

    def _ps_active_git_run(cmd: Any, *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if isinstance(cmd, list) and cmd and cmd[0] == "lsof":
            return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="")
        if isinstance(cmd, list) and cmd and cmd[0] == "ps":
            return subprocess.CompletedProcess(cmd, returncode=0, stdout="42424 git git commit -m wip\n", stderr="")
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(eos_doctor.subprocess, "run", _ps_active_git_run)
    rep_ps_git = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, fix_stale_locks=True)
    assert lock_p.exists()
    assert rep_ps_git["workspace_friction_summary"]["locks_removed"] == 0


def test_doc18_toctou_inode_swap_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_clean_repo(tmp_path, "toctou_repo")
    lock_p = repo / ".git" / "index.lock"
    lock_p.write_text("original\n", encoding="utf-8")
    _age_file(lock_p, 300.0)

    calls = {"count": 0}

    def _swap_during_toctou(
        lp: Path,
        gd: Path,
        rr: Path,
        *,
        ignore_pids: frozenset[int] = frozenset(),
    ) -> tuple[bool, str]:
        calls["count"] += 1
        if calls["count"] == 1:
            # First probe returns clean; right before O_NOFOLLOW open, an attacker swaps lock_p!
            # Stub the active-writer probe cleanly so parallel pytest-xdist workers running git
            # commands in unrelated temp repos cannot race this TOCTOU inode-swap test.
            swapped = lp.with_name("index.lock.swapped")
            swapped.write_text("new-active-lock\n", encoding="utf-8")
            os.replace(swapped, lp)
            return True, "clean_probe_stub"
        return True, "clean_probe_stub"

    monkeypatch.setattr(eos_doctor, "_probe_no_active_git_writer_doc18", _swap_during_toctou)
    rep = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, fix_stale_locks=True)
    assert lock_p.exists()
    assert lock_p.read_text(encoding="utf-8") == "new-active-lock\n"
    assert rep["workspace_friction_summary"]["locks_removed"] == 0
    assert rep["workspace_friction_summary"]["locks_refused"] >= 1
    refused = [f for f in rep["findings"] if f["code"] == "DOC-18" and f["category"] == "stale_git_lock"]
    assert len(refused) == 1
    assert refused[0]["details"]["gate_decision"] == "deny_inode_changed_toctou"


# ---------------------------------------------------------------------------
# 6. Broken Linked-Worktree gitdir Back-Pointers & Dead Same-Host Claim PIDs
# ---------------------------------------------------------------------------


def test_doc18_broken_worktree_gitdir_and_dead_claim_pids(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "wt_pid_repo")
    wt1 = (tmp_path / "wt_pid_repo-wt1").resolve()
    wt2 = (tmp_path / "wt_pid_repo-wt2").resolve()
    _git(repo, "worktree", "add", str(wt1), "-b", "feat/wt1")
    _git(repo, "worktree", "add", str(wt2), "-b", "feat/wt2")

    # Break wt1 by removing its checkout directory manually; break wt2 by corrupting .git pointer
    import shutil

    shutil.rmtree(wt1)
    (wt2 / ".git").write_text("gitdir: /nonexistent/path/worktrees/wrong\n", encoding="utf-8")

    # Seed cards: dead same-host PID, live PID, dead remote-host PID
    ep = epic_mod.load_epic(repo / "specs" / "EPIC_000_EOS")
    epic_mod.new_card(ep, "S1-91", "Dead local pid card", "S1", status="todo")
    epic_mod.new_card(ep, "S1-92", "Live local pid card", "S1", status="todo")
    epic_mod.new_card(ep, "S1-93", "Remote host pid card", "S1", status="todo")
    epic_mod.claim_card(ep, "S1-91", agent="dead-local", owner_pid=999999, ack_precedence="test")
    epic_mod.claim_card(ep, "S1-92", agent="live-local", owner_pid=os.getpid(), ack_precedence="parallel")
    epic_mod.claim_card(ep, "S1-93", agent="remote-bot", owner_pid=999999, ack_precedence="parallel")
    eos_board.record_presence(repo, agent="remote-bot", status="active", host="remote-ci-node.invalid")

    rep_full = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, epic_mod=epic_mod)
    broken_wt = [f for f in rep_full["findings"] if f["code"] == "DOC-18" and f["category"] == "broken_worktree_gitdir"]
    dead_pids = [f for f in rep_full["findings"] if f["code"] == "DOC-18" and f["category"] == "dead_claim_pid"]
    assert len(broken_wt) == 2
    assert len(dead_pids) == 1
    assert dead_pids[0]["details"]["card_id"] == "S1-91"
    assert dead_pids[0]["details"]["owner_pid"] == 999999

    # Also verify lightweight fallback (epic_mod=None) catches dead same-host PID identically
    rep_light = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, epic_mod=None)
    dead_pids_light = [f for f in rep_light["findings"] if f["code"] == "DOC-18" and f["category"] == "dead_claim_pid"]
    assert len(dead_pids_light) == 1
    assert dead_pids_light[0]["details"]["card_id"] == "S1-91"

    # Cleanup git worktree admin state
    _git(repo, "worktree", "prune")


# ---------------------------------------------------------------------------
# 7. O(1) Preflight check_git_index_lock_preflight (Primary & Linked Worktree)
# ---------------------------------------------------------------------------


def test_worktree_index_lock_preflight_o1_primary_and_linked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_clean_repo(tmp_path, "preflight_repo")
    wt = (tmp_path / "preflight_repo-wt").resolve()
    _git(repo, "worktree", "add", str(wt), "-b", "feat/preflight")
    non_git = tmp_path / "plain_dir"
    non_git.mkdir()

    try:
        # Prove O(1) zero-subprocess execution
        def _forbid_subprocess(*args: Any, **kwargs: Any) -> Any:
            raise AssertionError("check_git_index_lock_preflight must not spawn subprocesses")

        monkeypatch.setattr(eos_worktree.subprocess, "run", _forbid_subprocess)

        # Non-git dir -> clean
        res_ng = eos_worktree.check_git_index_lock_preflight(non_git)
        assert res_ng["ok"] is True
        assert res_ng["present"] is False
        assert res_ng["is_git"] is False

        # Clean primary & linked worktree
        res_p0 = eos_worktree.check_git_index_lock_preflight(repo)
        assert res_p0["ok"] is True and res_p0["present"] is False and res_p0["is_git"] is True
        res_w0 = eos_worktree.check_git_index_lock_preflight(wt)
        assert res_w0["ok"] is True and res_w0["present"] is False and res_w0["is_git"] is True

        # Fresh lock in primary -> present=True, stale=False, never mutated
        p_lock = repo / ".git" / "index.lock"
        p_lock.write_text("active\n", encoding="utf-8")
        res_p_fresh = eos_worktree.check_git_index_lock_preflight(repo, stale_seconds=120.0)
        assert res_p_fresh["ok"] is False
        assert res_p_fresh["present"] is True
        assert res_p_fresh["stale"] is False
        assert res_p_fresh["warning"] is not None
        assert p_lock.exists()

        # Aged lock in primary -> stale=True, actionable --fix-stale-locks hint
        _age_file(p_lock, 240.0)
        res_p_stale = eos_worktree.check_git_index_lock_preflight(repo, stale_seconds=120.0)
        assert res_p_stale["ok"] is False
        assert res_p_stale["present"] is True
        assert res_p_stale["stale"] is True
        assert "--fix-stale-locks" in (res_p_stale["warning"] or "")
        assert p_lock.exists()

        # Aged lock in linked worktree admin dir -> detected via .git gitdir: file!
        wt_lock = repo / ".git" / "worktrees" / wt.name / "index.lock"
        wt_lock.write_text("wt-stale\n", encoding="utf-8")
        _age_file(wt_lock, 240.0)
        res_w_stale = eos_worktree.check_git_index_lock_preflight(wt, stale_seconds=120.0)
        assert res_w_stale["ok"] is False
        assert res_w_stale["present"] is True
        assert res_w_stale["stale"] is True
        assert Path(res_w_stale["lock_path"]).resolve() == wt_lock.resolve()
        assert wt_lock.exists()

        # Symlinked index.lock -> is_symlink=True, stale=False
        p_lock.unlink()
        target = tmp_path / "sym_target"
        target.write_text("x\n", encoding="utf-8")
        os.symlink(target, p_lock)
        res_sym = eos_worktree.check_git_index_lock_preflight(repo)
        assert res_sym["ok"] is False
        assert res_sym["present"] is True
        assert res_sym["is_symlink"] is True
        assert res_sym["stale"] is False
        assert "symlink" in (res_sym["warning"] or "").lower()
    finally:
        for cand in (repo / ".git" / "index.lock", repo / ".git" / "worktrees" / wt.name / "index.lock"):
            if cand.is_symlink() or cand.exists():
                cand.unlink()
        monkeypatch.undo()
        _git(repo, "worktree", "remove", "--force", str(wt))


def test_doc18_never_leaks_parent_git_repo_into_non_git_target(tmp_path: Path) -> None:
    parent_repo = _init_clean_repo(tmp_path, "parent_git_host")
    # Put a broken/stale index.lock in parent_repo/.git AND create a child dir WITHOUT .git
    host_lock = parent_repo / ".git" / "index.lock"
    host_lock.write_text("host-lock\n", encoding="utf-8")
    _age_file(host_lock, 300.0)
    try:
        non_git_target = parent_repo / "nested_non_git_target"
        non_git_target.mkdir(parents=True, exist_ok=True)
        install_mod.install(non_git_target, with_starter=True)
        (non_git_target / ".gitignore").write_text(
            "\n".join(eos_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
            encoding="utf-8",
        )
        (non_git_target / "AGENTS.md").write_text(
            f"# Project Rules\nRead eos/EOS_AGENT_RULES.md (EOS v{EOS_VERSION}).\n",
            encoding="utf-8",
        )
        rep = eos_doctor.run_doctor(non_git_target, include_global=False, check_epics=False)
        doc18 = [f for f in rep["findings"] if f["code"] == "DOC-18"]
        assert doc18 == [], f"Parent git host leaked into DOC-18: {doc18}"
    finally:
        if host_lock.exists():
            host_lock.unlink()


def test_doc19_zero_noise_and_governance_ledger_checks(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "doc19_repo")
    # 1. Unconfigured Non-Autopilot repo stays 100% silent under DOC-19
    rep_clean = eos_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    assert "DOC-19" in rep_clean["checks_executed"]
    assert [f for f in rep_clean["findings"] if f["code"] == "DOC-19"] == []

    # 2. Permissive .eos-local ledger permissions (0o644) -> DOC-19 error
    eos_local = repo / ".eos-local"
    eos_local.mkdir(parents=True, exist_ok=True)
    os.chmod(eos_local, 0o700)
    dec_ledger = eos_local / "decision_ledger.json"
    dec_ledger.write_text('{"schema_version": 1, "decisions": {}}\n', encoding="utf-8")
    os.chmod(dec_ledger, 0o644)

    # 3. Orphaned autopilot_journal.json crash entry with dead PID -> DOC-19 warning
    journal = eos_local / "autopilot_journal.json"
    journal.write_text(
        json.dumps(
            {
                "entries": {
                    "JRN-CRASH-1": {
                        "run_id": "JRN-CRASH-1",
                        "card_uid": "EPIC_001_TST/S1-01",
                        "phase": "RUNNING",
                        "owner_pid": 99999991,
                    }
                }
            }
        )
        + "\n",
        encoding="utf-8",
    )
    os.chmod(journal, 0o600)

    # 4. Invalid eos/mandates.yaml -> DOC-19 lint error
    (repo / "eos" / "mandates.yaml").write_text(
        "version: 1\nrules:\n  - id: bad-rule\n    verdict: allow\n    when:\n      field: arbitrary_code\n      op: eq\n      value: x\n",
        encoding="utf-8",
    )

    rep_bad = eos_doctor.run_doctor(repo, include_global=False, check_epics=False)
    doc19 = [f for f in rep_bad["findings"] if f["code"] == "DOC-19"]
    msgs = " | ".join(str(f.get("summary") or "") for f in doc19)
    assert any("decision_ledger.json" in str(f.get("summary") or "") and f["severity"] in ("warning", "error") for f in doc19), msgs
    assert any("orphaned" in str(f.get("summary") or "").lower() for f in doc19), msgs
    assert any("mandates.yaml" in str(f.get("summary") or "") or "arbitrary_code" in str(f.get("summary") or "") for f in doc19), msgs


def test_doc18_linux_proc_cwd_scoping_skips_unrelated_and_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DOC-18 scopes Linux ps_active_git_writer via /proc/<pid>/cwd while failing closed on overlap/errors/non-Linux."""
    repo = _init_clean_repo(tmp_path, "proc_scope_repo")
    sibling_prefix_repo = tmp_path / "proc_scope_repo2"
    sibling_prefix_repo.mkdir()
    sub_dir = repo / "nested" / "pkg"
    sub_dir.mkdir(parents=True)

    lock_p = repo / ".git" / "index.lock"
    orig_run = subprocess.run
    orig_readlink = os.readlink

    def _ps_active_git_run(cmd: Any, *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if isinstance(cmd, list) and cmd and cmd[0] == "lsof":
            return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="")
        if isinstance(cmd, list) and cmd and cmd[0] == "ps":
            return subprocess.CompletedProcess(cmd, returncode=0, stdout="42424 git git commit -m sibling\n", stderr="")
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(eos_doctor.subprocess, "run", _ps_active_git_run)

    # 1. Linux + unrelated sibling directory (including tricky shared-prefix sibling) -> skipped safely
    monkeypatch.setattr(eos_doctor.sys, "platform", "linux")
    monkeypatch.setattr(
        eos_doctor.os,
        "readlink",
        lambda p: str(sibling_prefix_repo) if p == "/proc/42424/cwd" else orig_readlink(p),
    )
    lock_p.write_text("stale\n", encoding="utf-8")
    _age_file(lock_p, 300.0)
    rep_unrelated = eos_doctor.run_doctor(repo, include_global=False, check_epics=False, fix_stale_locks=True)
    assert not lock_p.exists()
    assert rep_unrelated["workspace_friction_summary"]["locks_removed"] == 1

    # 2. Linux + same repo root, subdir, .git dir, or ancestor dir -> MUST fail closed (lock preserved)
    for overlapping_cwd in (repo, sub_dir, repo / ".git", repo.parent):
        lock_p.write_text("stale\n", encoding="utf-8")
        _age_file(lock_p, 300.0)
        monkeypatch.setattr(
            eos_doctor.os,
            "readlink",
            lambda p, target=str(overlapping_cwd): target if p == "/proc/42424/cwd" else orig_readlink(p),
        )
        ok, reason = eos_doctor._probe_no_active_git_writer_doc18(lock_p, repo / ".git", repo)
        assert ok is False, f"expected fail-closed for overlapping cwd {overlapping_cwd}"
        assert reason == "ps_active_git_writer:pid=42424"

    # 3. Linux + linked worktree whose common git_dir is <main>/.git: git writer in <main>/sub MUST fail closed
    main_repo = _init_clean_repo(tmp_path, "proc_main_repo")
    main_sub = main_repo / "sub"
    main_sub.mkdir()
    wt_dir = tmp_path / "proc_linked_wt"
    subprocess.run(
        ["git", "-C", str(main_repo), "worktree", "add", "-b", "wt-proc", str(wt_dir), "HEAD"],
        check=True,
        capture_output=True,
    )
    monkeypatch.setattr(
        eos_doctor.os,
        "readlink",
        lambda p: str(main_sub) if p == "/proc/42424/cwd" else orig_readlink(p),
    )
    ok_wt, reason_wt = eos_doctor._probe_no_active_git_writer_doc18(
        main_repo / ".git" / "packed-refs.lock",
        main_repo / ".git",
        wt_dir,
    )
    assert ok_wt is False
    assert reason_wt == "ps_active_git_writer:pid=42424"

    # 3b. Linux + probing from primary repo while active git writer runs in sibling linked worktree -> MUST fail closed
    wt_sub = wt_dir / "nested"
    wt_sub.mkdir()
    for active_wt_cwd in (wt_dir, wt_sub):
        monkeypatch.setattr(
            eos_doctor.os,
            "readlink",
            lambda p, target=str(active_wt_cwd): target if p == "/proc/42424/cwd" else orig_readlink(p),
        )
        ok_shared, reason_shared = eos_doctor._probe_no_active_git_writer_doc18(
            main_repo / ".git" / "packed-refs.lock",
            main_repo / ".git",
            main_repo,
        )
        assert ok_shared is False
        assert reason_shared == "ps_active_git_writer:pid=42424"

        ok_wt_idx, reason_wt_idx = eos_doctor._probe_no_active_git_writer_doc18(
            main_repo / ".git" / "worktrees" / "proc_linked_wt" / "index.lock",
            main_repo / ".git",
            main_repo,
        )
        assert ok_wt_idx is False
        assert reason_wt_idx == "ps_active_git_writer:pid=42424"

    # 3c. Unrelated sibling repo is still skipped even when main_repo has linked worktrees
    monkeypatch.setattr(
        eos_doctor.os,
        "readlink",
        lambda p: str(sibling_prefix_repo) if p == "/proc/42424/cwd" else orig_readlink(p),
    )
    ok_unrel_wt, _ = eos_doctor._probe_no_active_git_writer_doc18(
        main_repo / ".git" / "packed-refs.lock",
        main_repo / ".git",
        main_repo,
    )
    assert ok_unrel_wt is True

    # 3d. Corrupt/symlinked or NUL-byte worktrees/<name>/gitdir fails closed even for unrelated cwd
    bad_wt_admin = main_repo / ".git" / "worktrees" / "corrupt_wt"
    bad_wt_admin.mkdir()
    (bad_wt_admin / "gitdir").symlink_to(wt_dir / ".git")
    ok_corrupt, reason_corrupt = eos_doctor._probe_no_active_git_writer_doc18(
        main_repo / ".git" / "packed-refs.lock",
        main_repo / ".git",
        main_repo,
    )
    assert ok_corrupt is False
    assert reason_corrupt == "ps_active_git_writer:pid=42424"
    (bad_wt_admin / "gitdir").unlink()
    (bad_wt_admin / "gitdir").write_bytes(b"/tmp/evil\x00byte/.git\n")
    ok_nul, reason_nul = eos_doctor._probe_no_active_git_writer_doc18(
        main_repo / ".git" / "packed-refs.lock",
        main_repo / ".git",
        main_repo,
    )
    assert ok_nul is False
    assert reason_nul == "ps_active_git_writer:pid=42424"
    (bad_wt_admin / "gitdir").unlink()
    bad_wt_admin.rmdir()

    # 3e. Explicit `git -C <linked_wt> commit` is detected via linked-worktree target_tokens
    def _ps_explicit_c_wt_run(cmd: Any, *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if isinstance(cmd, list) and cmd and cmd[0] == "lsof":
            return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="")
        if isinstance(cmd, list) and cmd and cmd[0] == "ps":
            return subprocess.CompletedProcess(
                cmd, returncode=0, stdout=f"42424 git git -C {wt_dir} commit -m wt\n", stderr=""
            )
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(eos_doctor.subprocess, "run", _ps_explicit_c_wt_run)
    ok_exp_c, reason_exp_c = eos_doctor._probe_no_active_git_writer_doc18(
        main_repo / ".git" / "packed-refs.lock",
        main_repo / ".git",
        main_repo,
    )
    assert ok_exp_c is False
    assert reason_exp_c == "ps_active_git_repo_writer:pid=42424"
    monkeypatch.setattr(eos_doctor.subprocess, "run", _ps_active_git_run)

    # 4. Linux + unreadable /proc/<pid>/cwd (FileNotFoundError, PermissionError) or deleted cwd -> fail closed
    for bad_exc in (FileNotFoundError("gone"), PermissionError("hidepid")):
        def _raise_readlink(p: str, exc: BaseException = bad_exc) -> str:
            if p == "/proc/42424/cwd":
                raise exc
            return orig_readlink(p)

        monkeypatch.setattr(eos_doctor.os, "readlink", _raise_readlink)
        ok_err, reason_err = eos_doctor._probe_no_active_git_writer_doc18(lock_p, repo / ".git", repo)
        assert ok_err is False
        assert reason_err == "ps_active_git_writer:pid=42424"

    monkeypatch.setattr(
        eos_doctor.os,
        "readlink",
        lambda p: f"{sibling_prefix_repo} (deleted)" if p == "/proc/42424/cwd" else orig_readlink(p),
    )
    ok_del, reason_del = eos_doctor._probe_no_active_git_writer_doc18(lock_p, repo / ".git", repo)
    assert ok_del is False
    assert reason_del == "ps_active_git_writer:pid=42424"

    # 5. Non-Linux (macOS) -> ALWAYS fail closed even if readlink would return an unrelated path
    monkeypatch.setattr(eos_doctor.sys, "platform", "darwin")
    monkeypatch.setattr(
        eos_doctor.os,
        "readlink",
        lambda p: str(sibling_prefix_repo) if p == "/proc/42424/cwd" else orig_readlink(p),
    )
    ok_mac, reason_mac = eos_doctor._probe_no_active_git_writer_doc18(lock_p, repo / ".git", repo)
    assert ok_mac is False
    assert reason_mac == "ps_active_git_writer:pid=42424"

