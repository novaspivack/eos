"""Zero-Mock Stranger Real-CLI End-to-End Suite (Owner Guardrail #1).

Every EOS operation in this file runs exclusively via real ``subprocess.run``
invocations of ``framework/epic.py`` in fresh ``git init -b main`` repositories
with an isolated ``HOME``. Card YAML and ``_eos/`` state are never hand-edited
and internal Python state helpers are never imported or called.
"""

from __future__ import annotations

import json
import os
import site
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
EPIC_PY = REPO_ROOT / "framework" / "epic.py"


def _isolated_cli_env(fake_home: Path) -> dict[str, str]:
    """Build a clean subprocess environment with isolated HOME and preserved PYTHONPATH."""
    fake_home.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["HOME"] = str(fake_home)
    env["CNS_GLOBAL_HOME"] = str(fake_home / ".eos")
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for var in (
        "CNS_MASTER_POLICY_PATH",
        "CNS_TRUSTED_RUNTIME",
        "CNS_PACKAGE_INSTALL",
        "CNS_AGENT_ID",
        "CNS_AGENT",
        "CNS_SESSION_ID",
        "CNS_SESSION_TOOL",
        "CNS_CHAT_TITLE",
        "CNS_MODEL_FAMILY",
        "CNS_GLOBAL_SETTINGS_PATH",
    ):
        env.pop(var, None)

    py_entries: list[str] = []
    for entry in [str(REPO_ROOT / "framework"), *sys.path]:
        if entry and entry not in py_entries:
            py_entries.append(entry)
    try:
        user_site = site.getusersitepackages()
        if isinstance(user_site, str) and user_site and user_site not in py_entries:
            py_entries.append(user_site)
    except Exception:
        pass
    existing_pp = env.get("PYTHONPATH", "")
    if existing_pp:
        for entry in existing_pp.split(os.pathsep):
            if entry and entry not in py_entries:
                py_entries.append(entry)
    env["PYTHONPATH"] = os.pathsep.join(py_entries)
    return env


def _git(repo: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _eos(cwd: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(EPIC_PY), *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _init_fresh_git_repo(repo: Path, env: dict[str, str]) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    res = _git(repo, env, "init", "-b", "main")
    assert res.returncode == 0, res.stderr
    assert _git(repo, env, "config", "user.name", "Stranger Dev").returncode == 0
    assert _git(repo, env, "config", "user.email", "stranger@example.com").returncode == 0
    (repo / "README.md").write_text("# Stranger Sample\n\nMinimal project.\n", encoding="utf-8")
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "hello.py").write_text(
        'def greet() -> str:\n    return "initial"\n',
        encoding="utf-8",
    )


@pytest.mark.parametrize("with_master_policy", [False, True])
def test_stranger_one_commit_pr_proof_flow(tmp_path: Path, with_master_policy: bool) -> None:
    fake_home = tmp_path / ("home_policy" if with_master_policy else "home_clean")
    env = _isolated_cli_env(fake_home)
    if with_master_policy:
        cns_global = fake_home / ".eos"
        cns_global.mkdir(parents=True, exist_ok=True)
        (cns_global / "master_policy.yaml").write_text(
            "skeptic:\n  require_different_agent: true\n  require_different_model_family: false\n",
            encoding="utf-8",
        )

    repo = tmp_path / "stranger_repo"
    _init_fresh_git_repo(repo, env)

    init_res = _eos(repo, env, "init", "--repo", str(repo), "--yes", "--no-open")
    assert init_res.returncode == 0, init_res.stdout + init_res.stderr
    assert "README badge:" in init_res.stdout
    assert "[![Verified by SwarmCNS](" in init_res.stdout
    epic_dir = repo / "specs" / "EPIC_000_CNS"
    assert (epic_dir / "_cns" / "EPIC.md").is_file()

    assert _git(repo, env, "add", ".").returncode == 0
    commit_main = _git(repo, env, "commit", "-m", "chore: initial repo with EOS")
    assert commit_main.returncode == 0, commit_main.stderr

    assert _git(repo, env, "checkout", "-b", "feat/stranger-e2e").returncode == 0

    new_res = _eos(
        repo,
        env,
        "new",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--title",
        "Implement greeting",
        "--stage",
        "S1",
        "--owns-paths",
        "app/hello.py",
        "--scope",
        "Return hello world from greet()",
    )
    assert new_res.returncode == 0, new_res.stdout + new_res.stderr

    claim_res = _eos(
        repo,
        env,
        "claim",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-a",
        "--owns-paths",
        "app/hello.py",
    )
    assert claim_res.returncode == 0, claim_res.stdout + claim_res.stderr

    (repo / "app" / "hello.py").write_text(
        'def greet() -> str:\n    return "hello world"\n',
        encoding="utf-8",
    )

    verify_res = _eos(
        repo,
        env,
        "verify",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--",
        sys.executable,
        "-c",
        "import runpy; ns = runpy.run_path('app/hello.py'); assert ns['greet']() == 'hello world'",
    )
    assert verify_res.returncode == 0, verify_res.stdout + verify_res.stderr

    release_res = _eos(
        repo,
        env,
        "release",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-a",
        "--status",
        "done",
        "--skeptic-by",
        "auditor-b",
        "--note",
        "Verified",
    )
    assert release_res.returncode == 0, release_res.stdout + release_res.stderr

    ckpt_res = _eos(repo, env, "checkpoint", "--epic", str(epic_dir))
    assert ckpt_res.returncode == 0, ckpt_res.stdout + ckpt_res.stderr

    assert _git(repo, env, "add", ".").returncode == 0
    feat_commit = _git(repo, env, "commit", "-m", "feat: S1-03 greeting verified")
    assert feat_commit.returncode == 0, feat_commit.stderr

    check_res = _eos(
        repo,
        env,
        "check-pr",
        "--repo",
        str(repo),
        "--epic",
        str(epic_dir),
        "--cards",
        "S1-03",
        "--strict",
        "--base",
        "main",
        "--head",
        "HEAD",
        "--format",
        "json",
    )
    assert check_res.returncode == 0, check_res.stdout + check_res.stderr
    packet = json.loads(check_res.stdout)
    assert packet["passed"] is True, packet
    assert packet["verdict"] == "pass_verified", packet


def test_stranger_tamper_detection_fail_closed(tmp_path: Path) -> None:
    # (b1) Pre-commit post-verify tamper: edit app/hello.py AFTER verify and BEFORE commit -> check-pr MUST fail (exit 1)
    env_pre = _isolated_cli_env(tmp_path / "home_pre")
    repo_pre = tmp_path / "repo_pre_tamper"
    _init_fresh_git_repo(repo_pre, env_pre)

    assert _eos(repo_pre, env_pre, "init", "--repo", str(repo_pre), "--yes", "--no-open").returncode == 0
    epic_pre = repo_pre / "specs" / "EPIC_000_CNS"
    assert _git(repo_pre, env_pre, "add", ".").returncode == 0
    assert _git(repo_pre, env_pre, "commit", "-m", "chore: initial").returncode == 0
    assert _git(repo_pre, env_pre, "checkout", "-b", "feat/pre-tamper").returncode == 0

    assert _eos(
        repo_pre,
        env_pre,
        "new",
        "S1-03",
        "--epic",
        str(epic_pre),
        "--title",
        "Pre-commit tamper card",
        "--stage",
        "S1",
        "--owns-paths",
        "app/hello.py",
    ).returncode == 0
    assert _eos(
        repo_pre,
        env_pre,
        "claim",
        "S1-03",
        "--epic",
        str(epic_pre),
        "--agent",
        "worker-a",
        "--owns-paths",
        "app/hello.py",
    ).returncode == 0

    (repo_pre / "app" / "hello.py").write_text('def greet() -> str:\n    return "verified"\n', encoding="utf-8")
    assert _eos(
        repo_pre,
        env_pre,
        "verify",
        "S1-03",
        "--epic",
        str(epic_pre),
        "--",
        sys.executable,
        "-c",
        "import runpy; assert runpy.run_path('app/hello.py')['greet']() == 'verified'",
    ).returncode == 0

    # Tamper AFTER verify and BEFORE git commit
    (repo_pre / "app" / "hello.py").write_text('def greet() -> str:\n    return "tampered-pre-commit"\n', encoding="utf-8")
    assert _eos(
        repo_pre,
        env_pre,
        "release",
        "S1-03",
        "--epic",
        str(epic_pre),
        "--agent",
        "worker-a",
        "--status",
        "done",
        "--skeptic-by",
        "auditor-b",
        "--note",
        "Verified",
    ).returncode == 0
    assert _eos(repo_pre, env_pre, "checkpoint", "--epic", str(epic_pre)).returncode == 0
    assert _git(repo_pre, env_pre, "add", ".").returncode == 0
    assert _git(repo_pre, env_pre, "commit", "-m", "feat: commit tampered code").returncode == 0

    check_pre = _eos(
        repo_pre,
        env_pre,
        "check-pr",
        "--repo",
        str(repo_pre),
        "--epic",
        str(epic_pre),
        "--cards",
        "S1-03",
        "--strict",
        "--base",
        "main",
        "--head",
        "HEAD",
        "--format",
        "json",
    )
    assert check_pre.returncode == 1, check_pre.stdout + check_pre.stderr
    assert json.loads(check_pre.stdout)["passed"] is False

    # (b2) Post-commit tamper: edit app/hello.py in a second commit AFTER receipt commit -> check-pr MUST fail (exit 1)
    env_post = _isolated_cli_env(tmp_path / "home_post")
    repo_post = tmp_path / "repo_post_tamper"
    _init_fresh_git_repo(repo_post, env_post)

    assert _eos(repo_post, env_post, "init", "--repo", str(repo_post), "--yes", "--no-open").returncode == 0
    epic_post = repo_post / "specs" / "EPIC_000_CNS"
    assert _git(repo_post, env_post, "add", ".").returncode == 0
    assert _git(repo_post, env_post, "commit", "-m", "chore: initial").returncode == 0
    assert _git(repo_post, env_post, "checkout", "-b", "feat/post-tamper").returncode == 0

    assert _eos(
        repo_post,
        env_post,
        "new",
        "S1-03",
        "--epic",
        str(epic_post),
        "--title",
        "Post-commit tamper card",
        "--stage",
        "S1",
        "--owns-paths",
        "app/hello.py",
    ).returncode == 0
    assert _eos(
        repo_post,
        env_post,
        "claim",
        "S1-03",
        "--epic",
        str(epic_post),
        "--agent",
        "worker-a",
        "--owns-paths",
        "app/hello.py",
    ).returncode == 0

    (repo_post / "app" / "hello.py").write_text('def greet() -> str:\n    return "verified"\n', encoding="utf-8")
    assert _eos(
        repo_post,
        env_post,
        "verify",
        "S1-03",
        "--epic",
        str(epic_post),
        "--",
        sys.executable,
        "-c",
        "import runpy; assert runpy.run_path('app/hello.py')['greet']() == 'verified'",
    ).returncode == 0
    assert _eos(
        repo_post,
        env_post,
        "release",
        "S1-03",
        "--epic",
        str(epic_post),
        "--agent",
        "worker-a",
        "--status",
        "done",
        "--skeptic-by",
        "auditor-b",
        "--note",
        "Verified",
    ).returncode == 0
    assert _eos(repo_post, env_post, "checkpoint", "--epic", str(epic_post)).returncode == 0
    assert _git(repo_post, env_post, "add", ".").returncode == 0
    assert _git(repo_post, env_post, "commit", "-m", "feat: verified commit").returncode == 0

    # Second commit modifies owned file AFTER receipt commit
    (repo_post / "app" / "hello.py").write_text('def greet() -> str:\n    return "tampered-post-commit"\n', encoding="utf-8")
    assert _git(repo_post, env_post, "add", "app/hello.py").returncode == 0
    assert _git(repo_post, env_post, "commit", "-m", "chore: post-receipt tamper").returncode == 0

    check_post = _eos(
        repo_post,
        env_post,
        "check-pr",
        "--repo",
        str(repo_post),
        "--epic",
        str(epic_post),
        "--cards",
        "S1-03",
        "--strict",
        "--base",
        "main",
        "--head",
        "HEAD",
        "--format",
        "json",
    )
    assert check_post.returncode == 1, check_post.stdout + check_post.stderr
    assert json.loads(check_post.stdout)["passed"] is False


def test_stranger_v150_power_fleet_cli_loop(tmp_path: Path) -> None:
    fake_home = tmp_path / "home_fleet"
    env = _isolated_cli_env(fake_home)
    repo = tmp_path / "fleet_repo"
    _init_fresh_git_repo(repo, env)
    (repo / "app" / "exp.py").write_text("EXPERIMENT = 'baseline'\n", encoding="utf-8")

    init_res = _eos(repo, env, "init", "--repo", str(repo), "--yes", "--no-open")
    assert init_res.returncode == 0, init_res.stdout + init_res.stderr
    assert "README badge:" in init_res.stdout
    assert "[![Verified by SwarmCNS](" in init_res.stdout
    epic_dir = repo / "specs" / "EPIC_000_CNS"

    for cid, title, owns in (
        ("S1-03", "Worktree feature", "app/hello.py"),
        ("S1-04", "Rewind experiment", "app/exp.py"),
    ):
        r_new = _eos(
            repo,
            env,
            "new",
            cid,
            "--epic",
            str(epic_dir),
            "--title",
            title,
            "--stage",
            "S1",
            "--owns-paths",
            owns,
        )
        assert r_new.returncode == 0, r_new.stdout + r_new.stderr

    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "chore: init EOS and cards").returncode == 0

    # 1. Claim S1-03 and spawn linked worktree
    assert _eos(
        repo,
        env,
        "claim",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "wt-worker",
        "--owns-paths",
        "app/hello.py",
    ).returncode == 0

    spawn_res = _eos(
        repo,
        env,
        "worktree",
        "spawn",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--bind",
        "--json",
    )
    assert spawn_res.returncode == 0, spawn_res.stdout + spawn_res.stderr
    spawn_info: dict[str, Any] = json.loads(spawn_res.stdout)
    wt_path = Path(spawn_info["worktree"])
    wt_branch = str(spawn_info["branch"])
    assert wt_path.is_dir()

    wt_list_res = _eos(repo, env, "worktree", "list", "--repo", str(repo), "--json")
    assert wt_list_res.returncode == 0, wt_list_res.stdout + wt_list_res.stderr
    wt_list = json.loads(wt_list_res.stdout)
    assert any(Path(w["path"]).resolve() == wt_path.resolve() for w in wt_list["worktrees"])

    # 2. Edit and commit in linked worktree, verify, merge to main, release, and dry-run GC
    (wt_path / "app" / "hello.py").write_text(
        'def greet() -> str:\n    return "from worktree"\n',
        encoding="utf-8",
    )
    assert _git(wt_path, env, "add", "app/hello.py").returncode == 0
    assert _git(wt_path, env, "commit", "-m", "feat: S1-03 in worktree").returncode == 0

    ver_wt = _eos(
        wt_path,
        env,
        "verify",
        "S1-03",
        "--epic",
        "specs/EPIC_000_CNS",
        "--",
        sys.executable,
        "-c",
        "import runpy; assert runpy.run_path('app/hello.py')['greet']() == 'from worktree'",
    )
    assert ver_wt.returncode == 0, ver_wt.stdout + ver_wt.stderr

    merge_res = _git(repo, env, "merge", "--no-ff", wt_branch, "-m", "merge: S1-03 worktree")
    assert merge_res.returncode == 0, merge_res.stderr

    rel_wt = _eos(
        repo,
        env,
        "release",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "wt-worker",
        "--status",
        "done",
        "--skeptic-by",
        "auditor-b",
        "--note",
        "Merged from worktree",
    )
    assert rel_wt.returncode == 0, rel_wt.stdout + rel_wt.stderr

    gc_res = _eos(repo, env, "worktree", "gc", "--repo", str(repo), "--dry-run", "--json")
    assert gc_res.returncode == 0, gc_res.stdout + gc_res.stderr
    gc_data = json.loads(gc_res.stdout)
    assert "eligible" in gc_data or "candidates" in gc_data or isinstance(gc_data, dict)

    # 3. Claim S1-04 in a linked worktree, dirty it, and rewind
    assert _eos(
        repo,
        env,
        "claim",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--agent",
        "rw-worker",
        "--owns-paths",
        "app/exp.py",
    ).returncode == 0
    spawn2_res = _eos(
        repo,
        env,
        "worktree",
        "spawn",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--bind",
        "--json",
    )
    assert spawn2_res.returncode == 0, spawn2_res.stdout + spawn2_res.stderr
    wt2_path = Path(json.loads(spawn2_res.stdout)["worktree"])
    (wt2_path / "app" / "exp.py").write_text("EXPERIMENT = 'broken_dead_end'\n", encoding="utf-8")

    rw_res = _eos(
        repo,
        env,
        "rewind",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--reason",
        "dead end",
        "--json",
    )
    assert rw_res.returncode == 0, rw_res.stdout + rw_res.stderr
    rw_data = json.loads(rw_res.stdout)
    assert rw_data["card_id"] == "S1-04"
    assert "baseline" in (wt2_path / "app" / "exp.py").read_text(encoding="utf-8")

    # 4. Telemetry cockpit (`eos top --once --json`), FinOps (`usage record` & `leaderboard --share-card`), and Replay
    top_res = _eos(repo, env, "top", "--repo", str(repo), "--once", "--json")
    assert top_res.returncode == 0, top_res.stdout + top_res.stderr
    top_snap = json.loads(top_res.stdout)
    assert isinstance(top_snap, dict)

    rec_res = _eos(
        repo,
        env,
        "usage",
        "record",
        "--repo",
        str(repo),
        "--card",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--tool",
        "claude",
        "--model",
        "claude-sonnet-4-5",
        "--input-tokens",
        "1200",
        "--output-tokens",
        "400",
        "--outcome",
        "verified_done",
        "--json",
    )
    assert rec_res.returncode == 0, rec_res.stdout + rec_res.stderr

    lb_res = _eos(repo, env, "usage", "leaderboard", "--repo", str(repo), "--share-card")
    assert lb_res.returncode == 0, lb_res.stdout + lb_res.stderr
    assert lb_res.stdout.strip() != ""

    html_out = tmp_path / "artifacts" / "replay.html"
    svg_out = tmp_path / "artifacts" / "replay.svg"
    rpl_res = _eos(
        repo,
        env,
        "replay",
        "--repo",
        str(repo),
        "--out",
        str(html_out),
        "--svg-out",
        str(svg_out),
        "--json",
    )
    assert rpl_res.returncode == 0, rpl_res.stdout + rpl_res.stderr
    assert html_out.is_file() and html_out.stat().st_size > 100
    assert svg_out.is_file() and svg_out.stat().st_size > 100
    html_text = html_out.read_text(encoding="utf-8")
    svg_text = svg_out.read_text(encoding="utf-8")
    assert "<!doctype html>" in html_text.lower()
    assert "<svg" in svg_text and "</svg>" in svg_text
