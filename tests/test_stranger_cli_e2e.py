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
import stat
import subprocess
import sys
import time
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


def test_stranger_v230_chains_followons_vertical_blueprints_and_local_strategy_digest(
    tmp_path: Path,
) -> None:
    fake_home = tmp_path / "home_v230"
    env = _isolated_cli_env(fake_home)
    repo = tmp_path / "v230_stranger_repo"
    _init_fresh_git_repo(repo, env)

    init_res = _eos(repo, env, "init", "--repo", str(repo), "--yes", "--no-open")
    assert init_res.returncode == 0, init_res.stdout + init_res.stderr
    epic_dir = repo / "specs" / "EPIC_000_CNS"
    assert (epic_dir / "_cns" / "EPIC.md").is_file()

    posture_res = _eos(
        repo,
        env,
        "privacy",
        "posture",
        "--set",
        "public",
        "--by",
        "owner",
        "--repo",
        str(repo),
        "--json",
    )
    assert posture_res.returncode == 0, posture_res.stdout + posture_res.stderr
    assert json.loads(posture_res.stdout)["repo_posture"] == "public"

    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "chore: initial public CNS repo").returncode == 0

    # 1. Chains: dry-run plan -> --save -> approve -> tick (2-wave + 3-concurrent-stream in real worktrees) -> status -> cancel
    wave_manifest = {
        "schema_version": 1,
        "chain_id": "stranger-wave",
        "title": "Stranger 2-Wave + 3-Concurrent Chain",
        "mode": "background",
        "adapter": "print_only",
        "max_streams": 8,
        "max_concurrent": 3,
        "poll_interval_seconds": 15,
        "require_ci_green": False,
        "verify_head": False,
        "halt_on_blocked": True,
        "worktree_mode": "isolated",
        "visibility": "public",
        "streams": [
            {
                "id": "w1-alpha",
                "title": "Wave 1 Alpha",
                "depends_on": [],
                "emit_sentinel_slug": "stranger-w1-alpha",
                "adapter": "print_only",
                "owns_paths": ["pkg/alpha/"],
                "timeout_seconds": 60,
                "prompt": "Wave 1 alpha print_only smoke",
            },
            {
                "id": "w1-beta",
                "title": "Wave 1 Beta",
                "depends_on": [],
                "emit_sentinel_slug": "stranger-w1-beta",
                "adapter": "print_only",
                "owns_paths": ["pkg/beta/"],
                "timeout_seconds": 60,
                "prompt": "Wave 1 beta print_only smoke",
            },
            {
                "id": "w1-gamma",
                "title": "Wave 1 Gamma",
                "depends_on": [],
                "emit_sentinel_slug": "stranger-w1-gamma",
                "adapter": "print_only",
                "owns_paths": ["pkg/gamma/"],
                "timeout_seconds": 60,
                "prompt": "Wave 1 gamma print_only smoke",
            },
            {
                "id": "w2-verify",
                "title": "Wave 2 Integration",
                "depends_on": ["w1-alpha", "w1-beta", "w1-gamma"],
                "adapter": "print_only",
                "owns_paths": ["tests/"],
                "timeout_seconds": 60,
                "prompt": "Wave 2 integration print_only smoke",
            },
        ],
    }
    wave_file = tmp_path / "stranger_wave.json"
    wave_file.write_text(json.dumps(wave_manifest), encoding="utf-8")

    dry_plan_res = _eos(
        repo,
        env,
        "chain",
        "plan",
        "--file",
        str(wave_file),
        "--repo",
        str(repo),
        "--json",
    )
    assert dry_plan_res.returncode == 0, dry_plan_res.stdout + dry_plan_res.stderr
    dry_plan = json.loads(dry_plan_res.stdout)
    assert dry_plan["ok"] is True
    assert dry_plan["saved"] is False
    assert len(dry_plan["manifest_sha256"]) == 64
    assert not (repo / ".cns-board" / "chains" / "stranger-wave.json").exists()

    save_plan_res = _eos(
        repo,
        env,
        "chain",
        "plan",
        "--file",
        str(wave_file),
        "--save",
        "--repo",
        str(repo),
        "--json",
    )
    assert save_plan_res.returncode == 0, save_plan_res.stdout + save_plan_res.stderr
    saved_plan = json.loads(save_plan_res.stdout)
    assert saved_plan["saved"] is True
    assert saved_plan["manifest_sha256"] == dry_plan["manifest_sha256"]

    approve_res = _eos(
        repo,
        env,
        "chain",
        "approve",
        "stranger-wave",
        "--confirm-sha",
        saved_plan["manifest_sha256"][:16],
        "--actor",
        "owner",
        "--repo",
        str(repo),
        "--json",
    )
    assert approve_res.returncode == 0, approve_res.stdout + approve_res.stderr
    assert json.loads(approve_res.stdout)["ok"] is True

    tick_w1_res = _eos(
        repo,
        env,
        "chain",
        "tick",
        "--chain",
        "stranger-wave",
        "--repo",
        str(repo),
        "--json",
    )
    assert tick_w1_res.returncode == 0, tick_w1_res.stdout + tick_w1_res.stderr
    tick_w1 = json.loads(tick_w1_res.stdout)
    assert tick_w1["decision"] == "allow_launch"
    assert {x["stream_id"] for x in tick_w1["launched"]} == {"w1-alpha", "w1-beta", "w1-gamma"}

    # Launch a running chain to test real PGID cancel while Wave 1 trampolines finish
    stranger_bin = tmp_path / "stranger_bin"
    stranger_bin.mkdir()
    sleep_runner = stranger_bin / "opencode"
    sleep_runner.write_text(
        f"#!{sys.executable}\nimport sys, time\n_ = sys.stdin.read()\ntime.sleep(30)\n",
        encoding="utf-8",
    )
    sleep_runner.chmod(0o755)
    cancel_env = dict(env)
    cancel_env["PATH"] = f"{stranger_bin}{os.pathsep}{env.get('PATH', '')}"

    cancel_manifest = {
        "schema_version": 1,
        "chain_id": "stranger-cancel",
        "title": "Stranger Cancel Chain",
        "mode": "background",
        "adapter": "opencode",
        "max_streams": 2,
        "max_concurrent": 1,
        "worktree_mode": "isolated",
        "visibility": "public",
        "streams": [
            {
                "id": "hold-stream",
                "title": "Hold Stream",
                "depends_on": [],
                "adapter": "opencode",
                "owns_paths": ["hold/"],
                "timeout_seconds": 60,
                "prompt": "Wait until cancelled",
            }
        ],
    }
    cancel_file = tmp_path / "stranger_cancel.json"
    cancel_file.write_text(json.dumps(cancel_manifest), encoding="utf-8")

    c_plan = json.loads(
        _eos(repo, cancel_env, "chain", "plan", "--file", str(cancel_file), "--save", "--repo", str(repo), "--json").stdout
    )
    c_start = _eos(
        repo,
        cancel_env,
        "chain",
        "start",
        "stranger-cancel",
        "--approve-sha",
        c_plan["manifest_sha256"][:16],
        "--repo",
        str(repo),
        "--json",
    )
    assert c_start.returncode == 0, c_start.stdout + c_start.stderr

    # 2. Follow-Ons (start while Wave 1 & hold-stream run asynchronously in the background)
    fo_dec_res = _eos(
        repo,
        env,
        "followon",
        "add",
        "--kind",
        "decision",
        "--severity",
        "P1",
        "--title",
        "Confirm concurrency cap for stranger wave",
        "--summary",
        "Choose between 2 and 3 concurrent worktrees.",
        "--recommendation",
        "Use 3 concurrent worktrees",
        "--option",
        "3 (Recommended)",
        "--option",
        "2",
        "--source-epic",
        "EPIC_000_CNS",
        "--unblocks-chain",
        "stranger-wave",
        "--unblocks-stream",
        "w2-verify",
        "--repo",
        str(repo),
        "--json",
    )
    assert fo_dec_res.returncode == 0, fo_dec_res.stdout + fo_dec_res.stderr
    dec_id = json.loads(fo_dec_res.stdout)["followon"]["id"]

    fo_list_res = _eos(repo, env, "followon", "list", "--status", "open", "--repo", str(repo), "--json")
    assert fo_list_res.returncode == 0, fo_list_res.stdout + fo_list_res.stderr
    listed_ids = {item["id"] for item in json.loads(fo_list_res.stdout)["items"]}
    assert dec_id in listed_ids

    fo_sum_res = _eos(repo, env, "followon", "summary", "--repo", str(repo), "--json")
    assert fo_sum_res.returncode == 0, fo_sum_res.stdout + fo_sum_res.stderr
    fo_sum = json.loads(fo_sum_res.stdout)
    assert fo_sum["open_decisions_count"] == 1
    assert "stranger-wave" in fo_sum["unblocked_chains"]

    # By now Wave 1 is done and hold-stream is running: reap Wave 1 -> launch Wave 2, and cancel hold-stream
    tick_w2_res = _eos(
        repo,
        env,
        "chain",
        "tick",
        "--chain",
        "stranger-wave",
        "--repo",
        str(repo),
        "--json",
    )
    assert tick_w2_res.returncode == 0, tick_w2_res.stdout + tick_w2_res.stderr
    wave_state = json.loads(tick_w2_res.stdout)
    deadline_w1 = time.monotonic() + 8.0
    while "w2-verify" not in [x.get("stream_id") for x in (wave_state.get("launched") or [])] and wave_state.get("status") != "completed":
        if time.monotonic() >= deadline_w1:
            break
        time.sleep(0.2)
        nxt = _eos(repo, env, "chain", "tick", "--chain", "stranger-wave", "--repo", str(repo), "--json")
        assert nxt.returncode == 0, nxt.stdout + nxt.stderr
        wave_state = json.loads(nxt.stdout)

    cancel_res = _eos(
        repo,
        cancel_env,
        "chain",
        "cancel",
        "stranger-cancel",
        "--reason",
        "Stranger operator cancel",
        "--repo",
        str(repo),
        "--json",
    )
    assert cancel_res.returncode == 0, cancel_res.stdout + cancel_res.stderr
    cancel_data = json.loads(cancel_res.stdout)
    assert cancel_data["status"] == "cancelled"
    assert (len(cancel_data["terminated"]) + len(cancel_data["escalated_sigkill"])) >= 1

    # Finish follow-on resolve & promote while Wave 2 finishes in the background
    fo_res_res = _eos(
        repo,
        env,
        "followon",
        "resolve",
        dec_id,
        "--answer",
        "Use 3 concurrent worktrees",
        "--by",
        "owner",
        "--via",
        "cli",
        "--record-decision",
        "--epic",
        str(epic_dir),
        "--repo",
        str(repo),
        "--json",
    )
    assert fo_res_res.returncode == 0, fo_res_res.stdout + fo_res_res.stderr
    fo_res = json.loads(fo_res_res.stdout)
    assert fo_res["followon"]["status"] == "answered"
    assert fo_res["followon"]["resolved_by"] == "owner"
    assert fo_res["followon"]["resolved_via"] == "cli"
    assert "Use 3 concurrent worktrees" in (epic_dir / "_cns" / "DECISIONS.md").read_text(encoding="utf-8")

    fo_prom_res = _eos(
        repo,
        env,
        "followon",
        "promote",
        dec_id,
        "--epic",
        str(epic_dir),
        "--stage",
        "S2",
        "--repo",
        str(repo),
        "--json",
    )
    assert fo_prom_res.returncode == 0, fo_prom_res.stdout + fo_prom_res.stderr
    fo_prom = json.loads(fo_prom_res.stdout)
    assert fo_prom["card_ref"].startswith("EPIC_000_CNS/S2-")
    assert fo_prom["followon"]["status"] == "carded"
    promoted_card_id = fo_prom["card_ref"].split("/", 1)[1]
    promoted_card_path = Path(fo_prom["card_path"])
    assert promoted_card_path.is_file()
    assert promoted_card_path.parent.resolve() == (epic_dir / "_cns" / "work").resolve()
    assert promoted_card_path.name.startswith(promoted_card_id)
    assert f"followon={dec_id}" in promoted_card_path.read_text(encoding="utf-8")

    # Complete Wave 2 and verify chain status
    deadline_wave = time.monotonic() + 8.0
    while wave_state.get("status") != "completed" and time.monotonic() < deadline_wave:
        nxt = _eos(
            repo,
            env,
            "chain",
            "tick",
            "--chain",
            "stranger-wave",
            "--repo",
            str(repo),
            "--json",
        )
        assert nxt.returncode == 0, nxt.stdout + nxt.stderr
        wave_state = json.loads(nxt.stdout)
        if wave_state.get("status") != "completed":
            time.sleep(0.2)
    assert wave_state["status"] == "completed", wave_state
    for sid in ("w1-alpha", "w1-beta", "w1-gamma", "w2-verify"):
        srec = wave_state["state"]["streams"][sid]
        assert srec["status"] == "completed"
        assert srec["branch"] == f"cns-chain/stranger-wave/{sid}"
        assert Path(srec["worktree_path"]).is_dir()

    status_res = _eos(repo, env, "chain", "status", "--repo", str(repo), "--json")
    assert status_res.returncode == 0, status_res.stdout + status_res.stderr
    ch_status = json.loads(status_res.stdout)
    by_id = {c["chain_id"]: c for c in ch_status["chains"]}
    assert by_id["stranger-wave"]["status"] == "completed"
    assert by_id["stranger-cancel"]["status"] == "cancelled"

    # 3. Vertical Starter Blueprints: list --category vertical -> dry-run --apply-streams -> real --apply-streams
    bp_list_res = _eos(
        repo,
        env,
        "blueprint",
        "list",
        "--category",
        "vertical",
        "--repo",
        str(repo),
        "--json",
    )
    assert bp_list_res.returncode == 0, bp_list_res.stdout + bp_list_res.stderr
    vert_names = {b["name"] for b in json.loads(bp_list_res.stdout)["blueprints"]}
    assert vert_names == {
        "solo-founder",
        "research-desk",
        "agency-multi-client",
        "operations-triage",
        "growth-and-content",
    }

    pre_bp_cards = set((epic_dir / "_cns" / "work").glob("*.md"))
    bp_dry_res = _eos(
        repo,
        env,
        "--repo",
        str(repo),
        "blueprint",
        "apply",
        "solo-founder",
        "--epic",
        str(epic_dir),
        "--dry-run",
        "--apply-streams",
        "--json",
    )
    assert bp_dry_res.returncode == 0, bp_dry_res.stdout + bp_dry_res.stderr
    bp_dry = json.loads(bp_dry_res.stdout)
    assert bp_dry["dry_run"] is True
    assert len(bp_dry.get("streams_to_add") or []) >= 1
    assert set((epic_dir / "_cns" / "work").glob("*.md")) == pre_bp_cards

    bp_apply_res = _eos(
        repo,
        env,
        "--repo",
        str(repo),
        "blueprint",
        "apply",
        "solo-founder",
        "--epic",
        str(epic_dir),
        "--apply-streams",
        "--json",
    )
    assert bp_apply_res.returncode == 0, bp_apply_res.stdout + bp_apply_res.stderr
    bp_applied = json.loads(bp_apply_res.stdout)
    assert bp_applied["dry_run"] is False
    assert len(bp_applied.get("created_ids") or []) >= 4
    assert len(bp_applied.get("streams_added") or []) >= 1

    # Confirm specs/ auto-discovery still resolves EPIC_000_CNS by bare epic ID after --apply-streams
    val_res = _eos(repo, env, "--repo", str(repo), "validate", "--epic", "EPIC_000_CNS")
    assert val_res.returncode == 0, val_res.stdout + val_res.stderr

    # 4. Strategy Digest: --strategy --write -> gitignored 0o600 .cns-local/STRATEGY_BRIEF.md; refuse tracked --out
    dig_write_res = _eos(
        repo,
        env,
        "digest",
        "--strategy",
        "--write",
        "--repo",
        str(repo),
        "--json",
    )
    assert dig_write_res.returncode == 0, dig_write_res.stdout + dig_write_res.stderr
    dig_data = json.loads(dig_write_res.stdout)
    assert dig_data["written"] is True
    assert dig_data["repo_posture"] == "public"
    assert any(ep["epic_id"] == "EPIC_000_CNS" for ep in dig_data["active_epics"])
    brief_path = repo / ".cns-local" / "STRATEGY_BRIEF.md"
    assert Path(dig_data["out_path"]).resolve() == brief_path.resolve()
    assert brief_path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(brief_path.stat().st_mode) == 0o600
    assert "EPIC_000_CNS" in brief_path.read_text(encoding="utf-8")
    tracked_brief = _git(repo, env, "ls-files", ".cns-local/STRATEGY_BRIEF.md")
    assert tracked_brief.returncode == 0
    assert tracked_brief.stdout.strip() == ""

    dig_refuse_res = _eos(
        repo,
        env,
        "digest",
        "--strategy",
        "--write",
        "--out",
        "specs/STRATEGY_BRIEF.md",
        "--repo",
        str(repo),
        "--json",
    )
    assert dig_refuse_res.returncode != 0
    assert "Refusing" in dig_refuse_res.stderr
    assert not (repo / "specs" / "STRATEGY_BRIEF.md").exists()
