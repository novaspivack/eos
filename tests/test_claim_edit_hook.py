"""Regression tests for S1-06: coordination vs sandboxing docs, strict owns_paths check-pr, and claim edit git hook."""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_guard  # noqa: E402
import cns_privacy  # noqa: E402
import cns_proof  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(repo: Path, *args: str, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=merged_env,
        check=check,
    )


def _init_claim_repo(tmp_path: Path, name: str = "claim_hook_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".cns-local/\n.eos-local/\n.cns-board/\n.eos-board/\n__pycache__/\n", encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "allowed.py").write_text("X = 1\n", encoding="utf-8")
    (repo / "src" / "outside.py").write_text("Y = 1\n", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_CLM"
    epic_mod.init_epic(ep_dir, "EPIC_001_CLM", "Claim Scope Epic", light=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo, ep_dir


def test_docs_distinguish_coordination_locks_from_os_sandboxing() -> None:
    arch = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    sec = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "Git-native coordination locks vs. OS edit sandboxing" in arch
    assert "cns sandbox" in arch
    assert "install-claim-hook" in arch
    assert "Git-native coordination locks" in sec
    assert "OS-level edit sandboxing" in sec or "OS Edit & Network Sandboxing" in sec
    assert "install-claim-hook" in sec


def test_check_pr_strict_fails_on_out_of_owns_paths_edits(tmp_path: Path) -> None:
    repo, ep_dir = _init_claim_repo(tmp_path, "strict_owns")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-06",
        "Enforce owns_paths",
        "S1",
        status="todo",
        owns_paths=["src/allowed.py"],
        acceptance="- [x] Verified",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, "S1-06", agent="claude-dev")
    (repo / "src" / "allowed.py").write_text("X = 2\n", encoding="utf-8")
    (repo / "src" / "outside.py").write_text("Y = 2\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-06", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
    epic_mod.release_card(
        ep,
        "S1-06",
        status="done",
        agent="claude-dev",
        note="Done",
        skeptic_by="gemini-rev",
        auditor_model_family="gemini",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "feat: edit allowed and outside")

    # With strict_scope=True (or pr_proof.strict_scope: true), check-pr --strict FAILS (not warns)
    res = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-06"],
        base=base_sha,
        head="HEAD",
        strict=True,
        strict_scope=True,
    )
    assert res["passed"] is False
    assert res["exit_code"] == 1
    assert res["verdict"] == "fail_scope_creep"
    assert "src/outside.py" in res["blast_radius"]["unowned_non_protected"]

    # Protected path outside owns_paths fails check-pr --strict even without --strict-scope
    res_prot = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-06"],
        diff_paths=["src/allowed.py", ".github/workflows/ci.yml"],
        strict=True,
    )
    assert res_prot["passed"] is False
    assert res_prot["exit_code"] == 1
    assert res_prot["verdict"] == "fail_protected_scope_creep"


def test_install_claim_hook_dry_run_idempotence_force_and_privacy_coexistence(tmp_path: Path) -> None:
    repo, _ep_dir = _init_claim_repo(tmp_path, "hook_install")
    hooks_dir = repo / ".git" / "hooks"
    pre_commit = hooks_dir / "pre-commit"

    # dry_run does not write
    dry = cns_guard.install_claim_hook(repo, hook="pre-commit", dry_run=True)
    assert dry["ok"] is True
    assert dry["installed"][0]["action"] == "dry_run:created"
    assert not pre_commit.exists()

    # Coexists with privacy hook
    cns_privacy.install_privacy_hooks(repo, pre_commit=True, pre_push=False)
    app = cns_guard.install_claim_hook(repo, hook="pre-commit")
    assert app["installed"][0]["action"] == "appended"
    assert (pre_commit.stat().st_mode & stat.S_IXUSR) != 0
    txt = pre_commit.read_text(encoding="utf-8")
    assert cns_privacy.PRIVACY_HOOK_START in txt
    assert cns_guard.CLAIM_HOOK_START in txt

    # Idempotent second install -> unchanged
    idem = cns_guard.install_claim_hook(repo, hook="pre-commit")
    assert idem["installed"][0]["action"] == "unchanged"

    # Unmanaged custom pre-push hook refused without force=True, appended with force=True
    pre_push = hooks_dir / "pre-push"
    pre_push.write_text("#!/bin/sh\necho custom-hook\n", encoding="utf-8")
    with pytest.raises(cns_guard.GuardBlockedError):
        cns_guard.install_claim_hook(repo, hook="pre-push", force=False)
    forced = cns_guard.install_claim_hook(repo, hook="pre-push", force=True)
    assert forced["installed"][0]["action"] == "appended"
    assert "echo custom-hook" in pre_push.read_text(encoding="utf-8")
    assert cns_guard.CLAIM_HOOK_START in pre_push.read_text(encoding="utf-8")


def test_pre_commit_claim_hook_blocks_out_of_scope_and_stale_epoch_and_allows_in_scope(tmp_path: Path) -> None:
    repo, ep_dir = _init_claim_repo(tmp_path, "hook_pre_commit")
    cns_guard.install_claim_hook(repo, hook="pre-commit")

    # When no cards are active (in_progress), commits are not blocked
    (repo / "src" / "outside.py").write_text("Y = 10\n", encoding="utf-8")
    _git(repo, "add", "src/outside.py")
    ok_idle = _git(repo, "commit", "-qm", "idle commit", check=False)
    assert ok_idle.returncode == 0, ok_idle.stderr

    # Claim S1-06 with owns_paths=['src/allowed.py'] -> claim_epoch becomes 1
    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(
        ep,
        "S1-06",
        "Claimed scope card",
        "S1",
        status="todo",
        owns_paths=["src/allowed.py"],
    )
    epic_mod.claim_card(ep, "S1-06", agent="worker-a")
    claimed = epic_mod.parse_card(cpath)
    assert epic_mod.card_claim_epoch(claimed) == 1

    # 1. Staged file outside owns_paths -> REJECTED by pre-commit hook
    (repo / "src" / "outside.py").write_text("Y = 999\n", encoding="utf-8")
    _git(repo, "add", "src/outside.py")
    bad_scope = _git(
        repo,
        "commit",
        "-qm",
        "out of scope edit",
        env={"CNS_AGENT_ID": "worker-a", "CNS_CARD_ID": "S1-06", "CNS_CLAIM_EPOCH": "1"},
        check=False,
    )
    assert bad_scope.returncode != 0
    assert "outside active claim owns_paths" in bad_scope.stderr
    assert "src/outside.py" in bad_scope.stderr
    _git(repo, "reset", "HEAD", "src/outside.py")
    (repo / "src" / "outside.py").write_text("Y = 10\n", encoding="utf-8")

    # 2. Staged file inside owns_paths with matching claim_epoch -> ALLOWED
    (repo / "src" / "allowed.py").write_text("X = 2\n", encoding="utf-8")
    _git(repo, "add", "src/allowed.py")
    good_commit = _git(
        repo,
        "commit",
        "-qm",
        "in scope edit",
        env={"CNS_AGENT_ID": "worker-a", "CNS_CARD_ID": "S1-06", "CNS_CLAIM_EPOCH": "1"},
        check=False,
    )
    assert good_commit.returncode == 0, good_commit.stderr

    # 3. Stale claim_epoch (card reclaimed 1 -> 2 and re-claimed 2 -> 3 while worker commits with CNS_CLAIM_EPOCH=1) -> REJECTED
    epic_mod.reclaim_card(ep, "S1-06", by_handle="coordinator", reason="timeout", to_status="todo", force=True)
    epic_mod.claim_card(ep, "S1-06", agent="worker-b")
    assert epic_mod.card_claim_epoch(epic_mod.parse_card(cpath)) == 3

    (repo / "src" / "allowed.py").write_text("X = 3\n", encoding="utf-8")
    _git(repo, "add", "src/allowed.py")
    stale_commit = _git(
        repo,
        "commit",
        "-qm",
        "stale epoch commit",
        env={"CNS_AGENT_ID": "worker-b", "CNS_CARD_ID": "S1-06", "CNS_CLAIM_EPOCH": "1"},
        check=False,
    )
    assert stale_commit.returncode != 0
    assert "StaleClaimEpochError" in stale_commit.stderr
    assert "expected claim_epoch=1, actual claim_epoch=3" in stale_commit.stderr

    # Pure-Python check_staged_claim_scope parity check
    chk_bad = cns_guard.check_staged_claim_scope(
        repo,
        ["src/outside.py"],
        agent="worker-b",
        card_id="S1-06",
        expected_claim_epoch=3,
    )
    assert chk_bad["ok"] is False
    assert chk_bad["out_of_scope_paths"] == ["src/outside.py"]

    chk_stale = cns_guard.check_staged_claim_scope(
        repo,
        ["src/allowed.py"],
        agent="worker-b",
        card_id="S1-06",
        expected_claim_epoch=1,
    )
    assert chk_stale["ok"] is False
    assert chk_stale["stale_epoch_errors"]


def test_pre_push_claim_hook_blocks_out_of_scope_push(tmp_path: Path) -> None:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)

    repo, ep_dir = _init_claim_repo(tmp_path, "hook_pre_push")
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "-u", "origin", "main")

    cns_guard.install_claim_hook(repo, hook="pre-push")

    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-06", "Pre-push card", "S1", status="todo", owns_paths=["src/allowed.py"])
    epic_mod.claim_card(ep, "S1-06", agent="worker-a")

    (repo / "src" / "outside.py").write_text("Y = 42\n", encoding="utf-8")
    _git(repo, "add", "src/outside.py")
    _git(repo, "commit", "-qm", "out of scope commit before push")

    bad_push = _git(repo, "push", "origin", "main", check=False)
    assert bad_push.returncode != 0
    assert "outside active claim owns_paths" in bad_push.stderr
    assert "src/outside.py" in bad_push.stderr


def test_pre_commit_claim_hook_blocks_git_rm_and_displaced_agent(tmp_path: Path) -> None:
    repo, ep_dir = _init_claim_repo(tmp_path, "hook_git_rm")
    cns_guard.install_claim_hook(repo, hook="pre-commit")

    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-06", "Deletion guard", "S1", status="todo", owns_paths=["src/allowed.py"])
    epic_mod.claim_card(ep, "S1-06", agent="worker-a")

    # Deleting an unowned tracked file via `git rm` must be blocked by pre-commit hook
    _git(repo, "rm", "src/outside.py")
    bad_rm = _git(repo, "commit", "-qm", "attempt unowned delete", check=False)
    assert bad_rm.returncode != 0
    assert "src/outside.py" in bad_rm.stderr

    # Restore deleted file and verify displaced CNS_AGENT_ID fails closed instead of borrowing worker-a's claim
    _git(repo, "reset", "--hard", "HEAD")
    (repo / "src" / "allowed.py").write_text("X = 99\n", encoding="utf-8")
    _git(repo, "add", "src/allowed.py")
    displaced = _git(
        repo,
        "commit",
        "-qm",
        "displaced agent attempt",
        check=False,
        env={"CNS_AGENT_ID": "worker-displaced"},
    )
    assert displaced.returncode != 0
    assert "worker-displaced" in displaced.stderr

    chk_disp = cns_guard.check_staged_claim_scope(repo, ["src/allowed.py"], agent="worker-displaced")
    assert chk_disp["ok"] is False
    assert chk_disp["stale_epoch_errors"]
