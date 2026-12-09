"""Tests for owns_paths overlap guards, primary-checkout worktree claim resolution,
release diff scope warnings, and the bundled examples/collision-lab generator.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_config  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo_with_epic(tmp_path: Path, name: str = "repo", *, strict_path_locks: bool = False) -> tuple[Path, Path]:
    repo = tmp_path / name
    (repo / "app").mkdir(parents=True)
    (repo / ".gitignore").write_text("__pycache__/\n*.pyc\n.eos-local/\n.eos-board/\n", encoding="utf-8")
    (repo / "app" / "scoring.py").write_text("def score(): return 1\n", encoding="utf-8")
    (repo / "app" / "stats.py").write_text("def stats(): return 2\n", encoding="utf-8")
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
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_text = cfg_path.read_text(encoding="utf-8")
    if strict_path_locks:
        cfg_text += "\nstrict_path_locks: true\n"
    cfg_path.write_text(cfg_text, encoding="utf-8")

    epic_dir = repo / "specs" / "EPIC_001_TST"
    subprocess.run(
        [sys.executable, str(repo / "eos" / "epic.py"), "init", "--epic", str(epic_dir), "--id", "EPIC_001_TST", "--title", "Collision Guard Test"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, str(repo / "eos" / "epic.py"), "new", "S1-01", "--epic", str(epic_dir), "--stage", "S1", "--title", "Card A", "--owns-paths", "app/scoring.py"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, str(repo / "eos" / "epic.py"), "new", "S1-02", "--epic", str(epic_dir), "--stage", "S1", "--title", "Card B", "--owns-paths", "app/scoring.py"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, str(repo / "eos" / "epic.py"), "new", "S1-03", "--epic", str(epic_dir), "--stage", "S1", "--title", "Card C", "--owns-paths", "app/stats.py"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo, epic_dir


def test_paths_overlap_edge_cases() -> None:
    assert epic_mod._paths_overlap("app/scoring.py", "./app/scoring.py")
    assert epic_mod._paths_overlap("app/", "app/scoring.py")
    assert epic_mod._paths_overlap("app/**", "app/sub/scoring.py")
    assert epic_mod._paths_overlap("app/*.py", "app/scoring.py")
    assert epic_mod._paths_overlap("app/*.py", "app/scoring.*")
    # Disjoint files and prefix-trap safety ("app" must NOT overlap "apple/foo.py")
    assert not epic_mod._paths_overlap("app/scoring.py", "app/stats.py")
    assert not epic_mod._paths_overlap("app", "apple/scoring.py")
    assert not epic_mod._paths_overlap("app/", "apple/scoring.py")
    assert not epic_mod._paths_overlap("tests/", "app/scoring.py")


def test_shared_tree_owns_paths_overlap_hard_refused_and_disjoint_allowed(tmp_path: Path) -> None:
    repo, epic_dir = _init_git_repo_with_epic(tmp_path, "shared")
    epic_py = str(repo / "eos" / "epic.py")

    r1 = subprocess.run([sys.executable, epic_py, "claim", "S1-01", "--agent", "claude-code-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert r1.returncode == 0, r1.stderr

    # Overlapping owns_paths on same shared working tree -> hard refusal
    r2 = subprocess.run([sys.executable, epic_py, "claim", "S1-02", "--agent", "codex-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert r2.returncode != 0
    assert "owns_paths overlaps active card S1-01" in (r2.stderr + r2.stdout)

    # Disjoint owns_paths on same shared working tree -> allowed cleanly
    r3 = subprocess.run([sys.executable, epic_py, "claim", "S1-03", "--agent", "antigravity-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert r3.returncode == 0, r3.stderr

    # Explicit --allow-overlap bypasses refusal when intentionally chosen
    r4 = subprocess.run([sys.executable, epic_py, "claim", "S1-02", "--agent", "codex-1", "--allow-overlap", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert r4.returncode == 0, r4.stderr


def test_separate_worktrees_warn_by_default_and_refuse_in_strict_mode(tmp_path: Path) -> None:
    repo, epic_dir = _init_git_repo_with_epic(tmp_path, "wt_default", strict_path_locks=False)
    epic_py = str(repo / "eos" / "epic.py")
    wt1 = tmp_path / "wt1"
    wt2 = tmp_path / "wt2"
    _git(repo, "worktree", "add", str(wt1), "-b", "feat/s1-01")
    _git(repo, "worktree", "add", str(wt2), "-b", "feat/s1-02")

    r1 = subprocess.run([sys.executable, epic_py, "claim", "S1-01", "--agent", "claude-code-1", "--worktree", str(wt1), "--branch", "feat/s1-01", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert r1.returncode == 0, r1.stderr

    # Default mode: separate worktrees allow overlapping owns_paths with a clear WARN
    r2 = subprocess.run([sys.executable, epic_py, "claim", "S1-02", "--agent", "codex-1", "--worktree", str(wt2), "--branch", "feat/s1-02", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    assert "WARN: S1-02 owns_paths overlaps active card S1-01" in r2.stderr

    # Strict mode repo: refuses overlapping owns_paths even across separate worktrees
    srepo, sepic = _init_git_repo_with_epic(tmp_path, "wt_strict", strict_path_locks=True)
    sepic_py = str(srepo / "eos" / "epic.py")
    swt1 = tmp_path / "swt1"
    swt2 = tmp_path / "swt2"
    _git(srepo, "worktree", "add", str(swt1), "-b", "feat/s1-01")
    _git(srepo, "worktree", "add", str(swt2), "-b", "feat/s1-02")
    assert subprocess.run([sys.executable, sepic_py, "claim", "S1-01", "--agent", "claude-code-1", "--worktree", str(swt1), "--branch", "feat/s1-01", "--epic", str(sepic)], cwd=srepo, capture_output=True, text=True).returncode == 0
    sr2 = subprocess.run([sys.executable, sepic_py, "claim", "S1-02", "--agent", "codex-1", "--worktree", str(swt2), "--branch", "feat/s1-02", "--epic", str(sepic)], cwd=srepo, capture_output=True, text=True)
    assert sr2.returncode != 0
    assert "strict_path_locks" in (sr2.stderr + sr2.stdout)


def test_claim_and_release_from_inside_linked_worktree_lock_primary_checkout(tmp_path: Path) -> None:
    repo, epic_dir = _init_git_repo_with_epic(tmp_path, "wt_shared_lock")
    wt1 = tmp_path / "wt_inner"
    _git(repo, "worktree", "add", str(wt1), "-b", "feat/inner")

    # Invoke claim FROM INSIDE the linked worktree using relative --epic specs/EPIC_001_TST
    r1 = subprocess.run(
        [sys.executable, str(wt1 / "eos" / "epic.py"), "claim", "S1-01", "--agent", "codex-wt", "--worktree", str(wt1), "--branch", "feat/inner", "--epic", "specs/EPIC_001_TST"],
        cwd=wt1,
        capture_output=True,
        text=True,
    )
    assert r1.returncode == 0, r1.stderr

    # Primary checkout's card MUST show codex-wt's claim, and a second agent on primary MUST be refused!
    primary_card = (epic_dir / "_eos" / "work" / "S1-01.md").read_text(encoding="utf-8")
    assert "agent: codex-wt" in primary_card
    r2 = subprocess.run(
        [sys.executable, str(repo / "eos" / "epic.py"), "claim", "S1-01", "--agent", "claude-main", "--epic", str(epic_dir)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert r2.returncode != 0
    assert "already claimed by codex-wt" in (r2.stderr + r2.stdout)

    # Releasing from inside the linked worktree releases the primary checkout's card
    r3 = subprocess.run(
        [sys.executable, str(wt1 / "eos" / "epic.py"), "release", "S1-01", "--agent", "codex-wt", "--status", "done", "--note", "Finished in worktree", "--epic", "specs/EPIC_001_TST"],
        cwd=wt1,
        capture_output=True,
        text=True,
    )
    assert r3.returncode == 0, r3.stderr
    assert "status: done" in (epic_dir / "_eos" / "work" / "S1-01.md").read_text(encoding="utf-8")


def test_release_warns_when_working_tree_modifies_another_active_cards_owns_paths(tmp_path: Path) -> None:
    repo, epic_dir = _init_git_repo_with_epic(tmp_path, "release_warn")
    epic_py = str(repo / "eos" / "epic.py")

    assert subprocess.run([sys.executable, epic_py, "claim", "S1-01", "--agent", "claude-code-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True).returncode == 0
    assert subprocess.run([sys.executable, epic_py, "claim", "S1-03", "--agent", "codex-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True).returncode == 0

    # Simulate modifying app/scoring.py (claimed by S1-01) before releasing S1-03
    (repo / "app" / "scoring.py").write_text("def score(): return 99\n", encoding="utf-8")
    rel = subprocess.run([sys.executable, epic_py, "release", "S1-03", "--agent", "codex-1", "--status", "done", "--note", "Done", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert rel.returncode == 0, rel.stderr
    assert "WARN: releasing S1-03" in rel.stderr
    assert "S1-01" in rel.stderr
    assert "app/scoring.py" in rel.stderr


def test_dynamic_midflight_path_expansion_blocks_second_agent_until_release(tmp_path: Path) -> None:
    repo, epic_dir = _init_git_repo_with_epic(tmp_path, "dynamic_expand")
    epic_py = str(repo / "eos" / "epic.py")

    # Both agents start on disjoint files (app/scoring.py vs app/stats.py)
    assert subprocess.run([sys.executable, epic_py, "claim", "S1-01", "--agent", "claude-code-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True).returncode == 0
    assert subprocess.run([sys.executable, epic_py, "claim", "S1-03", "--agent", "codex-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True).returncode == 0

    # Mid-flight, claude-code-1 discovers it also needs to touch app/shared.py and expands its claim atomically
    exp1 = subprocess.run([sys.executable, epic_py, "claim", "S1-01", "--agent", "claude-code-1", "--owns-paths", "app/shared.py", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert exp1.returncode == 0, exp1.stderr
    card_text = (epic_dir / "_eos" / "work" / "S1-01.md").read_text(encoding="utf-8")
    assert "app/scoring.py" in card_text and "app/shared.py" in card_text

    # codex-1 also discovers app/shared.py -> hard-refused until claude-code-1 releases S1-01!
    exp2 = subprocess.run([sys.executable, epic_py, "claim", "S1-03", "--agent", "codex-1", "--owns-paths", "app/shared.py", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert exp2.returncode != 0
    assert "app/shared.py" in (exp2.stderr + exp2.stdout)

    # Once claude-code-1 releases S1-01, codex-1 can claim app/shared.py cleanly
    assert subprocess.run([sys.executable, epic_py, "release", "S1-01", "--agent", "claude-code-1", "--status", "done", "--note", "Done", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True).returncode == 0
    exp3 = subprocess.run([sys.executable, epic_py, "claim", "S1-03", "--agent", "codex-1", "--owns-paths", "app/shared.py", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True)
    assert exp3.returncode == 0, exp3.stderr


def test_bundled_collision_lab_generator_and_race_harness(tmp_path: Path) -> None:
    lab_dir = tmp_path / "lab"
    gen = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "collision-lab" / "create_lab.py"), "--output", str(lab_dir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert gen.returncode == 0, gen.stdout + gen.stderr
    assert (lab_dir / "AGENTS.md").is_file()
    assert (lab_dir / "CLAUDE.md").is_file()
    assert (lab_dir / "scripts" / "stress_race.py").is_file()

    # Run the bundled lab's unit tests and automated 4-process race + owns_paths overlap harness
    pt = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=lab_dir, capture_output=True, text=True)
    assert pt.returncode == 0, pt.stdout + pt.stderr

    race = subprocess.run([sys.executable, str(lab_dir / "scripts" / "stress_race.py")], cwd=lab_dir, capture_output=True, text=True)
    assert race.returncode == 0, race.stdout + race.stderr
    assert "PASS:" in race.stdout
