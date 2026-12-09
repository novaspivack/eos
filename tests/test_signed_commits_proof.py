"""Tests for opt-in PR signed-commit verification gate in `framework/eos_proof.py`."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (FRAMEWORK, ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_proof  # noqa: E402
import eos_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    name: str = "signed_repo",
    *,
    extra_config: str = "",
) -> tuple[Path, Path, str]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"])
    if extra_config:
        cfg_path = repo / "eos" / "eos_repo_config.yaml"
        cfg_path.write_text(cfg_path.read_text(encoding="utf-8") + "\n" + extra_config, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_SIG"
    epic_mod.init_epic(ep_dir, "EPIC_001_SIG", "Signed Commit Proof Epic", light=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v1'\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return repo, ep_dir, base_sha


def _make_done_verified_card(repo: Path, ep_dir: Path, tmp_path: Path, name: str) -> None:
    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(
        ep,
        "S1-01",
        "Signed commit test card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, "S1-01", agent="claude-coder")
    ok_script = tmp_path / f"ok_{name}.py"
    if not ok_script.exists():
        ok_script.write_text("print('ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, str(ok_script)], agent="claude-coder")
    epic_mod.set_status(ep, "S1-01", "done", "Verified", agent="claude-coder", skeptic_by="gemini-verifier")
    txt = cpath.read_text(encoding="utf-8")
    lines = txt.splitlines()
    _fm, _b, fm_end = epic_mod.split_front_matter(txt)
    epic_mod.set_front_matter(lines, fm_end, {"skeptic_by": "gemini-verifier"}, cpath.name)
    epic_mod.atomic_write_text(cpath, "\n".join(lines) + "\n", encoding="utf-8")


def test_default_require_signed_commits_false_zero_friction_and_no_git_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert eos_proof.load_pr_proof_config({})["require_signed_commits"] is False
    assert eos_proof.load_pr_proof_config(None)["require_signed_commits"] is False

    # Disabled helper must not invoke git at all.
    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("git should not be invoked when require_signed_commits=False")

    monkeypatch.setattr(eos_proof, "_run_git", _boom)
    disabled = eos_proof.check_pr_signed_commits(tmp_path, "main", "HEAD", require_signed_commits=False)
    assert disabled == {
        "enabled": False,
        "ok": True,
        "checked": 0,
        "failed": [],
        "summary": "disabled",
    }
    monkeypatch.undo()

    repo, ep_dir, base_sha = _init_repo(tmp_path, "default_off_repo")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2-unsigned'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "unsigned feature commit")

    _make_done_verified_card(repo, ep_dir, tmp_path, "default_off_repo")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "verify and mark S1-01 done")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res["require_signed_commits"] is False
    assert res["signed_commits"] == disabled
    assert res["verdict"] == "pass_verified"
    assert res["overall_status"] == "pass_verified"
    assert res["passed"] is True
    assert res["exit_code"] == 0
    assert "Signed Commits:" not in res["markdown"]


def test_policy_resolution_honors_pr_proof_and_security_require_signed_commits() -> None:
    assert eos_proof.load_pr_proof_config({"pr_proof": {"require_signed_commits": True}})["require_signed_commits"] is True
    assert eos_proof.load_pr_proof_config({"security": {"require_signed_commits": True}})["require_signed_commits"] is True
    assert (
        eos_proof.load_pr_proof_config(
            {"pr_proof": {"require_signed_commits": False}, "security": {"require_signed_commits": True}}
        )["require_signed_commits"]
        is True
    )
    assert (
        eos_proof.load_pr_proof_config(
            {"pr_proof": {"require_signed_commits": True}, "security": {"require_signed_commits": False}}
        )["require_signed_commits"]
        is True
    )
    assert (
        eos_proof.load_pr_proof_config(
            {"pr_proof": {"require_signed_commits": False}, "security": {"require_signed_commits": False}}
        )["require_signed_commits"]
        is False
    )


@pytest.mark.parametrize(
    "config_block",
    [
        "pr_proof:\n  require_signed_commits: true\n",
        "security:\n  require_signed_commits: true\n",
    ],
)
def test_config_require_signed_commits_fails_closed_on_unsigned_pr_commits(
    tmp_path: Path, config_block: str
) -> None:
    repo, ep_dir, base_sha = _init_repo(tmp_path, "cfg_fail_repo", extra_config=config_block)

    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "unsigned code commit")
    unsigned_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    _make_done_verified_card(repo, ep_dir, tmp_path, "cfg_fail_repo")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "unsigned receipt commit")
    receipt_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res["require_signed_commits"] is True
    assert res["verdict"] == "pass_verified"
    assert res["overall_status"] == "fail_unsigned_commits"
    assert res["passed"] is False
    assert res["exit_code"] == 1
    assert res["check_run"]["conclusion"] == "failure"
    assert res["signed_commits"]["enabled"] is True
    assert res["signed_commits"]["ok"] is False
    assert res["signed_commits"]["checked"] == 2
    failed_revs = {item["rev"] for item in res["signed_commits"]["failed"]}
    assert failed_revs == {unsigned_sha, receipt_sha}
    assert "Signed Commits:** FAIL (2 unsigned:" in res["markdown"]
    assert unsigned_sha in res["markdown"]
    assert any(unsigned_sha in r for r in res["remediation"])


def test_real_ssh_signed_commits_pass_and_mixed_commits_fail_listing_unsigned_sha(tmp_path: Path) -> None:
    ssh_keygen = shutil.which("ssh-keygen")
    if not ssh_keygen:
        pytest.skip("ssh-keygen not available")

    repo, ep_dir, base_sha = _init_repo(tmp_path, "ssh_signed_repo")
    key_path = tmp_path / "signing_key"
    subprocess.run(
        [ssh_keygen, "-t", "ed25519", "-N", "", "-f", str(key_path)],
        check=True,
        capture_output=True,
    )
    pub = (tmp_path / "signing_key.pub").read_text(encoding="utf-8").strip()
    allowed = tmp_path / "allowed_signers"
    allowed.write_text(f"tester@example.com {pub}\n", encoding="utf-8")
    _git(repo, "config", "gpg.format", "ssh")
    _git(repo, "config", "user.signingkey", str(key_path))
    _git(repo, "config", "gpg.ssh.allowedSignersFile", str(allowed))

    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2-signed'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-S", "-qm", "signed feature commit")
    signed_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    _make_done_verified_card(repo, ep_dir, tmp_path, "ssh_signed_repo")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-S", "-qm", "signed verify receipt commit")

    res_pass = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
        require_signed_commits=True,
    )
    assert res_pass["passed"] is True
    assert res_pass["exit_code"] == 0
    assert res_pass["overall_status"] == "pass_verified"
    assert res_pass["signed_commits"]["enabled"] is True
    assert res_pass["signed_commits"]["ok"] is True
    assert res_pass["signed_commits"]["checked"] == 2
    assert res_pass["signed_commits"]["failed"] == []
    assert "Signed Commits:** PASS" in res_pass["markdown"]
    assert res_pass["check_run"]["conclusion"] == "success"

    # Now append one unsigned commit after the signed commits -> mixed PR fails listing only unsigned SHA
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v3-unsigned'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "--no-gpg-sign", "-qm", "sneaky unsigned commit")
    unsigned_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    mixed_check = eos_proof.check_pr_signed_commits(repo, base_sha, "HEAD", require_signed_commits=True)
    assert mixed_check["enabled"] is True
    assert mixed_check["ok"] is False
    assert mixed_check["checked"] == 3
    assert [f["rev"] for f in mixed_check["failed"]] == [unsigned_sha]
    assert signed_sha not in [f["rev"] for f in mixed_check["failed"]]

    res_mixed = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
        require_signed_commits=True,
    )
    assert res_mixed["passed"] is False
    assert res_mixed["exit_code"] == 1
    assert [f["rev"] for f in res_mixed["signed_commits"]["failed"]] == [unsigned_sha]
    assert unsigned_sha in res_mixed["markdown"]
    assert signed_sha not in res_mixed["markdown"]


def test_mocked_gpg_valid_bad_mixed_and_invalid_ranges_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep_dir, base_sha = _init_repo(tmp_path, "mock_gpg_repo")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "commit 1")
    sha1 = _git(repo, "rev-parse", "HEAD").stdout.strip()

    _make_done_verified_card(repo, ep_dir, tmp_path, "mock_gpg_repo")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "commit 2")
    sha2 = _git(repo, "rev-parse", "HEAD").stdout.strip()

    def _mock_worktree_git(per_rev: dict[str, tuple[int, str, str]]):
        def _fake(cwd: Path | str, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            if args[:2] == ["verify-commit", "--raw"]:
                rev = args[2]
                rc, out, err = per_rev.get(rev, (1, "", "no signature"))
                return subprocess.CompletedProcess(["git", *args], returncode=rc, stdout=out, stderr=err)
            return subprocess.CompletedProcess(
                ["git", *args],
                returncode=0,
                stdout=str(repo / ".git") + "\n" + str(repo),
                stderr="",
            )
        return _fake

    good_gpg = "[GNUPG:] GOODSIG ABC12345 Alice <alice@example.com>\n[GNUPG:] VALIDSIG DEADBEEF\n"
    bad_gpg = "[GNUPG:] ERRSIG ABC12345 1 8 00 1700000000 9\n[GNUPG:] NO_PUBKEY ABC12345\n"

    # 1. All commits valid GPG -> PASS
    monkeypatch.setattr(
        eos_worktree,
        "_run_git",
        _mock_worktree_git({sha1: (0, "", good_gpg), sha2: (0, "", good_gpg)}),
    )
    res_ok = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
        require_signed_commits=True,
    )
    assert res_ok["passed"] is True
    assert res_ok["exit_code"] == 0
    assert res_ok["signed_commits"]["ok"] is True
    assert res_ok["signed_commits"]["checked"] == 2
    assert "Signed Commits:** PASS" in res_ok["markdown"]

    # 2. Mixed: sha2 valid, sha1 unknown key -> FAIL listing sha1 only
    monkeypatch.setattr(
        eos_worktree,
        "_run_git",
        _mock_worktree_git({sha1: (1, "", bad_gpg), sha2: (0, "", good_gpg)}),
    )
    res_bad = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=False,
        require_signed_commits=True,
    )
    assert res_bad["passed"] is False
    assert res_bad["exit_code"] == 1
    assert [f["rev"] for f in res_bad["signed_commits"]["failed"]] == [sha1]
    assert res_bad["signed_commits"]["failed"][0]["reason"] == "bad_or_untrusted_signature"
    assert sha1 in res_bad["markdown"]

    # 3. Empty base_ref falls back to [HEAD]
    res_no_base = eos_proof.check_pr_signed_commits(repo, None, "HEAD", require_signed_commits=True)
    assert res_no_base["enabled"] is True
    assert res_no_base["ok"] is True
    assert res_no_base["checked"] == 1

    # 4. Invalid / empty git ranges and non-git directories fail closed
    assert eos_proof.check_pr_signed_commits(repo, "nonexistent_ref_xyz", "HEAD", require_signed_commits=True)["ok"] is False
    assert eos_proof.check_pr_signed_commits(repo, "HEAD", "HEAD", require_signed_commits=True)["ok"] is False
    assert eos_proof.check_pr_signed_commits(repo, "--evil", "HEAD", require_signed_commits=True)["ok"] is False
    assert eos_proof.check_pr_signed_commits(tmp_path / "not_a_repo", "main", "HEAD", require_signed_commits=True)["ok"] is False
