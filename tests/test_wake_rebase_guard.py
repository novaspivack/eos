"""Tests for SwarmCNS v2.4.0 S1-02: Rebase/Merge-Aware Wake-on-Release Guard."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc


def _init_repo(repo_dir: Path) -> Path:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.name", "CNS Test")
    _git(repo_dir, "config", "user.email", "cns-test@example.com")
    (repo_dir / "README.md").write_text("# Wake Guard\n", encoding="utf-8")
    _git(repo_dir, "add", "README.md")
    _git(repo_dir, "commit", "-m", "init")
    return repo_dir


def test_detect_active_git_op_zero_subprocess_and_markers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path / "gitop_repo")
    wt = tmp_path / "wt_linked"
    _git(repo, "worktree", "add", "-b", "cns/EPIC_042_SWX/S1-02", str(wt), "main")

    # Zero subprocess calls allowed inside detect_active_git_op
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("subprocess.run forbidden")),
    )

    assert cns_board.detect_active_git_op(repo) is None
    assert cns_board.detect_active_git_op(wt) is None

    # Resolve linked worktree git_dir
    src = (FRAMEWORK / "cns_board.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "detect_active_git_op")
    for node in ast.walk(fn):
        if isinstance(node, ast.Name) and node.id == "subprocess":
            raise AssertionError("detect_active_git_op must not reference subprocess")

    git_dir = Path((wt / ".git").read_text(encoding="utf-8").split("gitdir:", 1)[1].strip())
    for marker in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "BISECT_LOG"):
        target = git_dir / marker
        if marker.startswith("rebase-"):
            target.mkdir(exist_ok=True)
        else:
            target.write_text("deadbeef\n", encoding="utf-8")
        assert cns_board.detect_active_git_op(wt) == marker
        if target.is_dir():
            target.rmdir()
        else:
            target.unlink()


def test_watch_board_defers_wake_during_active_git_op_without_advancing_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path / "wake_repo")
    wt = tmp_path / "wt_caller"
    _git(repo, "worktree", "add", "-b", "cns/EPIC_042_SWX/S1-02", str(wt), "main")
    git_dir = Path((wt / ".git").read_text(encoding="utf-8").split("gitdir:", 1)[1].strip())

    # Emit a release event at seq=1 while rebase-merge is active in caller worktree
    (git_dir / "rebase-merge").mkdir()
    cns_board.emit_card_event(
        repo,
        event="card_freed",
        epic="EPIC_042_SWX",
        card_id="S1-01",
        status="todo",
        source="release",
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("subprocess.run forbidden in watch_board")),
    )

    # 1. Active rebase-merge persists until timeout -> returns TIMEOUT (0) with active_git_op metadata
    rc_to, payload_to = cns_board.watch_board(
        repo,
        agent="worker-1",
        wake_on_release=True,
        card_id="S1-01",
        since_event_seq=0,
        worktree_path=wt,
        timeout_seconds=0.06,
        poll_interval=0.02,
    )
    assert rc_to == 0
    assert payload_to["status"] == "TIMEOUT"
    assert payload_to["active_git_op"] == "rebase-merge"
    assert payload_to["deferred_by_git_op"] is True

    # 2. ignore_git_op=True bypasses the guard and wakes immediately with exit 14
    rc_ign, payload_ign = cns_board.watch_board(
        repo,
        agent="worker-1",
        wake_on_release=True,
        card_id="S1-01",
        since_event_seq=0,
        worktree_path=wt,
        ignore_git_op=True,
        timeout_seconds=0.1,
        poll_interval=0.02,
    )
    assert rc_ign == cns_board.EXIT_CARD_RELEASED == 14
    assert payload_ign["card_id"] == "S1-01"

    # 3. Simulate rebase finishing mid-watch -> deferred release event MUST wake immediately (baseline NOT advanced)
    clock = {"t": 0.0}
    polls = {"n": 0}

    def fake_mono() -> float:
        return clock["t"]

    def fake_sleep(dt: float) -> None:
        clock["t"] += dt
        polls["n"] += 1
        if polls["n"] == 2 and (git_dir / "rebase-merge").exists():
            (git_dir / "rebase-merge").rmdir()

    monkeypatch.setattr(cns_board.time, "monotonic", fake_mono)
    monkeypatch.setattr(cns_board.time, "sleep", fake_sleep)

    rc_wake, payload_wake = cns_board.watch_board(
        repo,
        agent="worker-1",
        wake_on_release=True,
        card_id="S1-01",
        since_event_seq=0,
        worktree_path=wt,
        timeout_seconds=1.0,
        poll_interval=0.05,
    )
    assert rc_wake == cns_board.EXIT_CARD_RELEASED == 14
    assert payload_wake["status"] == "CARD_RELEASED"
    assert payload_wake["card_id"] == "S1-01"
    assert polls["n"] >= 2
