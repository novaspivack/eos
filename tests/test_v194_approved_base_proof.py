"""Regression tests for P0-2: Approved-Base Policy Resolution Fail-Closed Enforcement."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_proof  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_config.clear_module_hook_cache()
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    epic_mod.clear_repo_config_cache()
    return fake_home


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(tmp_path: Path, name: str, *, config_patch: dict[str, Any] | None = None) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"], with_starter=False)

    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_data.setdefault("worktree", {})["enabled"] = False
    cfg_data.setdefault("validate", {})["worktree_check"] = False
    if config_patch:
        for k, v in config_patch.items():
            if isinstance(v, dict) and isinstance(cfg_data.get(k), dict):
                cfg_data[k].update(v)
            else:
                cfg_data[k] = v
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Approved Base Fail-Closed Test", light=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v1'\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial base commit")
    return repo, ep_dir


def _make_done_card(repo: Path, ep_dir: Path, card_id: str = "S1-01") -> None:
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        card_id,
        f"Task {card_id}",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified cleanly",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, card_id, agent="claude-coder")
    ok_script = repo.parent / f"ok_verify_{repo.name}.py"
    ok_script.write_text("print('verified ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, card_id, [sys.executable, str(ok_script)], agent="claude-coder")
    epic_mod.release_card(
        ep,
        card_id,
        status="done",
        agent="claude-coder",
        note="Completed cleanly",
        skeptic_by="gemini-verifier",
        auditor_model_family="gemini",
    )


def test_resolve_approved_base_commit_fails_closed_on_unresolvable_ref(tmp_path: Path) -> None:
    repo, _ = _init_repo(tmp_path, "resolve_fail_repo")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert eos_proof._resolve_approved_base_commit(repo, "main", "HEAD") == base_sha

    with pytest.raises(eos_proof.ProofDiffError) as exc_bad:
        eos_proof._resolve_approved_base_commit(repo, "origin/nonexistent-branch", "HEAD")
    assert exc_bad.value.code == "invalid_base_policy"

    non_git = tmp_path / "not_a_git_repo"
    non_git.mkdir()
    with pytest.raises(eos_proof.ProofDiffError) as exc_nogit:
        eos_proof._resolve_approved_base_commit(non_git, "main", "HEAD")
    assert exc_nogit.value.code == "invalid_base_policy"


def test_unresolvable_base_with_explicit_diff_paths_file_or_text_never_falls_back_to_working_tree(
    tmp_path: Path,
) -> None:
    repo, ep_dir = _init_repo(
        tmp_path,
        "fail_closed_base_repo",
        config_patch={
            "pr_proof": {
                "strict_scope": False,
                "require_cross_model": False,
                "require_verified": True,
            }
        },
    )
    _git(repo, "checkout", "-qb", "pr-feature")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    _make_done_card(repo, ep_dir, "S1-01")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "verified pr commit")

    diff_file = tmp_path / "changed.txt"
    diff_file.write_text("src/app.py\n", encoding="utf-8")

    # Control: valid base="main" passes with approved_base_monotonic
    res_valid = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res_valid["policy_source"] == "approved_base_monotonic"
    assert res_valid["passed"] is True
    assert res_valid["exit_code"] == 0

    # Unresolvable base with diff_paths, diff_file, and diff_text MUST all fail closed!
    for label, extra_kwargs in (
        ("diff_paths", {"diff_paths": ["src/app.py"]}),
        ("diff_file", {"diff_file": diff_file}),
        ("diff_text", {"diff_text": "src/app.py\n"}),
    ):
        res = eos_proof.run_pr_proof_check(
            repo,
            epic_path=ep_dir,
            card_ids=["S1-01"],
            base="origin/unfetched-or-missing",
            head="HEAD",
            strict=False,
            **extra_kwargs,
        )
        assert res["policy_source"] != "working_tree", f"{label}: fell back to working_tree!"
        assert res["policy_source"] == "invalid_base_policy", f"{label}: {res}"
        assert res["overall_status"] == "fail_invalid_base_policy", f"{label}: {res}"
        assert res["base_policy_error"], f"{label}: missing base_policy_error"
        assert res["passed"] is False, f"{label}: unexpectedly passed"
        assert res["exit_code"] == 1, f"{label}: expected exit_code=1"
