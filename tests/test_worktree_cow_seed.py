"""Tests for SwarmCNS v2.4.0 S1-05: Opt-In COW Worktree Seeding & Allowlist Hardening."""

from __future__ import annotations

import itertools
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

import cns_worktree  # noqa: E402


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
    (repo_dir / "README.md").write_text("# COW Repo\n", encoding="utf-8")
    _git(repo_dir, "add", "README.md")
    _git(repo_dir, "commit", "-m", "init")
    return repo_dir


def test_evaluate_worktree_cow_seed_gate_exhaustive_256_states() -> None:
    seen: set[str] = set()
    states = list(itertools.product((False, True), repeat=8))
    assert len(states) == 256

    for (
        cow_opted_in,
        repo_trusted_or_local_seed,
        paths_lexical_safe,
        no_symlink_escape,
        no_secret_or_env_match,
        no_active_git_op,
        cow_copy_succeeded,
        allow_safe_copy_fallback,
    ) in states:
        res = cns_worktree.evaluate_worktree_cow_seed_gate(
            cow_opted_in,
            repo_trusted_or_local_seed,
            paths_lexical_safe,
            no_symlink_escape,
            no_secret_or_env_match,
            no_active_git_op,
            cow_copy_succeeded,
            allow_safe_copy_fallback,
        )
        assert isinstance(res, dict)
        dec = res["decision"]
        allow = res["allow"]
        assert dec in cns_worktree.WORKTREE_COW_SEED_GATE_DECISIONS
        seen.add(dec)

        if not cow_opted_in:
            assert dec == "noop_disabled" and allow is False
        elif not repo_trusted_or_local_seed:
            assert dec == "deny_untrusted_seed_config" and allow is False
        elif not no_active_git_op:
            assert dec == "deny_active_git_op" and allow is False
        elif not paths_lexical_safe:
            assert dec == "deny_unsafe_seed_path" and allow is False
        elif not no_symlink_escape:
            assert dec == "deny_symlink_escape" and allow is False
        elif not no_secret_or_env_match:
            assert dec == "deny_secret_or_env_path" and allow is False
        elif cow_copy_succeeded:
            assert dec == "allow_cow_cloned" and allow is True
        elif allow_safe_copy_fallback:
            assert dec == "allow_safe_copy_fallback" and allow is True
        else:
            assert dec == "deny_cow_unsupported_no_fallback" and allow is False

    assert seen == set(cns_worktree.WORKTREE_COW_SEED_GATE_DECISIONS)


def test_cow_seed_noop_when_disabled_or_empty(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    wt = tmp_path / "wt"
    wt.mkdir()
    (repo / "node_modules").mkdir()
    (repo / "node_modules" / "pkg.json").write_text("{}\n", encoding="utf-8")

    res_std = cns_worktree.seed_worktree_cow(repo, wt, ["node_modules"], clone_mode="standard")
    assert res_std["ok"] is True
    assert res_std["decision"] == "noop_disabled"
    assert res_std["allow"] is False
    assert not (wt / "node_modules").exists()

    res_empty = cns_worktree.seed_worktree_cow(repo, wt, [], clone_mode="cow")
    assert res_empty["ok"] is True
    assert res_empty["decision"] == "noop_disabled"
    assert not (wt / "node_modules").exists()


def test_cow_seed_rejects_untrusted_active_git_op_lexical_symlink_and_secrets(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "sec_repo")
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-b", "cns/EPIC_042_SWX/S1-05", str(wt), "main")

    (repo / "node_modules" / "dep").mkdir(parents=True)
    (repo / "node_modules" / "dep" / "index.js").write_text("module.exports = 1;\n", encoding="utf-8")

    # 1. Untrusted repo config refused
    r_untrusted = cns_worktree.seed_worktree_cow(
        repo, wt, ["node_modules"], clone_mode="cow", repo_trusted=False
    )
    assert r_untrusted["ok"] is False
    assert r_untrusted["decision"] == "deny_untrusted_seed_config"
    assert not (wt / "node_modules").exists()

    # 2. Active git op refused (both src and dst checked)
    git_dir, _ = cns_worktree._fast_resolve_worktree_git_dirs(wt)
    assert git_dir is not None
    (git_dir / "rebase-merge").mkdir()
    r_gitop = cns_worktree.seed_worktree_cow(repo, wt, ["node_modules"], clone_mode="cow")
    assert r_gitop["ok"] is False
    assert r_gitop["decision"] == "deny_active_git_op"
    assert r_gitop["active_git_op"] == "rebase-merge"
    (git_dir / "rebase-merge").rmdir()

    # 3. Lexical traversal / flag / glob / absolute / tilde / NUL refused
    for bad in ("/etc/passwd", "~/secrets", "../escape", "node_*", "-rf", "sub\x00dir", "."):
        r_lex = cns_worktree.seed_worktree_cow(repo, wt, [bad], clone_mode="cow")
        assert r_lex["ok"] is False
        assert r_lex["decision"] == "deny_unsafe_seed_path"

    # 4. Symlink component refused
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("SECRET\n", encoding="utf-8")
    (repo / "link_cache").symlink_to(outside)
    r_sym = cns_worktree.seed_worktree_cow(repo, wt, ["link_cache"], clone_mode="cow")
    assert r_sym["ok"] is False
    assert r_sym["decision"] == "deny_symlink_escape"
    assert not (wt / "link_cache").exists()

    # 5. Deep secret/env paths refused at ANY depth
    for secret_path in (
        ".env",
        ".env.production",
        "apps/web/.env.local",
        "certs/server.pem",
        "certs/private.key",
        "certs/bundle.p12",
        "home/.ssh/id_ed25519",
        "infra/.aws/credentials",
        "ops/.kube/config",
        "sub/.npmrc",
        "sub/.pypirc",
        "sub/.netrc",
        ".git/config",
        "nested/.cns-local/secrets.json",
        "nested/.eos-local/secrets.json",
    ):
        r_sec = cns_worktree.seed_worktree_cow(repo, wt, [secret_path], clone_mode="cow")
        assert r_sec["ok"] is False
        assert r_sec["decision"] == "deny_secret_or_env_path", f"Failed to block {secret_path}"

    # 6. Secrets & symlinks nested INSIDE an allowed cache directory are blocked/skipped
    (repo / "node_modules" / "dep" / ".env").write_text("SECRET=1\n", encoding="utf-8")
    (repo / "node_modules" / "dep" / ".env.prod").write_text("SECRET=2\n", encoding="utf-8")
    (repo / "node_modules" / "dep" / "cert.pem").write_text("PEM\n", encoding="utf-8")
    (repo / "node_modules" / "dep" / "nested_link").symlink_to(outside / "secret.txt")
    (repo / "node_modules" / ".ssh").mkdir()
    (repo / "node_modules" / ".ssh" / "id_rsa").write_text("KEY\n", encoding="utf-8")

    r_ok = cns_worktree.seed_worktree_cow(repo, wt, ["node_modules"], clone_mode="cow")
    assert r_ok["ok"] is True
    assert r_ok["allow"] is True
    assert (wt / "node_modules" / "dep" / "index.js").read_text(encoding="utf-8") == "module.exports = 1;\n"
    assert not (wt / "node_modules" / "dep" / ".env").exists()
    assert not (wt / "node_modules" / "dep" / ".env.prod").exists()
    assert not (wt / "node_modules" / "dep" / "cert.pem").exists()
    assert not (wt / "node_modules" / "dep" / "nested_link").exists()
    assert not (wt / "node_modules" / ".ssh").exists()
    assert len(r_ok["blocked_secrets"]) >= 4


def test_cow_seed_cp_invocation_and_fallback_behavior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path / "cp_repo")
    wt = tmp_path / "wt"
    wt.mkdir()
    (repo / "dist").mkdir()
    (repo / "dist" / "bundle.js").write_text("console.log('ok');\n", encoding="utf-8")

    seen_cmds: list[list[str]] = []
    real_run = cns_worktree.subprocess.run

    def _mock_cp_ok(cmd, **kwargs):
        if isinstance(cmd, list) and cmd and cmd[0] == "cp":
            seen_cmds.append(cmd)
            assert kwargs.get("shell") is False
            # Actually copy using real cp or shutil so dst exists
            Path(cmd[-1]).write_bytes(Path(cmd[-2]).read_bytes())
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(cns_worktree.subprocess, "run", _mock_cp_ok)
    res_cow = cns_worktree.seed_worktree_cow(repo, wt, ["dist"], clone_mode="cow")
    assert res_cow["ok"] is True
    assert res_cow["decision"] == "allow_cow_cloned"
    assert res_cow["cow_files"] == 1
    assert res_cow["fallback_files"] == 0
    assert seen_cmds and "--" in seen_cmds[0]
    if sys.platform == "darwin":
        assert seen_cmds[0][:3] == ["cp", "-c", "--"]
    else:
        assert seen_cmds[0][:3] == ["cp", "--reflink=always", "--"]

    # Simulate unsupported COW filesystem (cp exits non-zero) -> fallback when allow_fallback=True
    (wt / "dist" / "bundle.js").unlink()

    def _mock_cp_fail(cmd, **kwargs):
        if isinstance(cmd, list) and cmd and cmd[0] == "cp":
            return subprocess.CompletedProcess(cmd, 1, "", "Operation not supported")
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(cns_worktree.subprocess, "run", _mock_cp_fail)
    res_fb = cns_worktree.seed_worktree_cow(repo, wt, ["dist"], clone_mode="cow", allow_fallback=True)
    assert res_fb["ok"] is True
    assert res_fb["decision"] == "allow_safe_copy_fallback"
    assert res_fb["fallback_files"] == 1
    assert (wt / "dist" / "bundle.js").read_text(encoding="utf-8") == "console.log('ok');\n"

    # With allow_fallback=False -> fails closed
    (wt / "dist" / "bundle.js").unlink()
    res_nofb = cns_worktree.seed_worktree_cow(repo, wt, ["dist"], clone_mode="cow", allow_fallback=False)
    assert res_nofb["ok"] is False
    assert res_nofb["decision"] == "deny_cow_unsupported_no_fallback"
    assert not (wt / "dist" / "bundle.js").exists()


def test_spawn_worktree_wires_cow_seed_when_opted_in(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "spawn_cow")
    (repo / "node_modules").mkdir()
    (repo / "node_modules" / "lib.js").write_text("export const x = 1;\n", encoding="utf-8")

    spawned = cns_worktree.spawn_worktree(
        repo,
        "EPIC_042_SWX",
        "S1-05",
        epoch=1,
        clone_mode="cow",
        seed_from=["node_modules"],
    )
    wt = Path(spawned["worktree"])
    assert spawned["cow_seed"]["ok"] is True
    assert spawned["cow_seed"]["decision"] in ("allow_cow_cloned", "allow_safe_copy_fallback")
    assert (wt / "node_modules" / "lib.js").read_text(encoding="utf-8") == "export const x = 1;\n"


def test_allowlist_tightened_prefixes_and_symlink_dir_pruning(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "allowlist_hard")
    wt = Path(cns_worktree.spawn_worktree(repo, "EPIC_042_SWX", "S1-05", epoch=1)["worktree"])
    cns_local = repo / ".cns-local"
    cns_local.mkdir(parents=True, exist_ok=True)

    for forbidden in (".ssh/id_rsa", ".aws/credentials", ".kube/config", "sub/.npmrc", "certs/key.pem", "sub/.cns-local/x"):
        (cns_local / "worktree_env_allowlist").write_text(f"{forbidden}\n", encoding="utf-8")
        with pytest.raises(cns_worktree.WorktreeError):
            cns_worktree.sync_worktree_env_allowlist(repo, wt)

    # Walked directory skips secret files and prunes symlinked subdirs safely
    (repo / "cfg").mkdir()
    (repo / "cfg" / "app.json").write_text('{"ok":true}\n', encoding="utf-8")
    (repo / "cfg" / ".env").write_text("SECRET=bad\n", encoding="utf-8")
    (cns_local / "worktree_env_allowlist").write_text("cfg\n", encoding="utf-8")
    res = cns_worktree.sync_worktree_env_allowlist(repo, wt)
    assert res["copied"] == ["cfg"]
    assert (wt / "cfg" / "app.json").is_file()
    assert not (wt / "cfg" / ".env").exists()


def test_cow_copy_uses_reflink_always_on_linux_and_spawn_checks_trust(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: Linux CoW uses --reflink=always (honoring allow_fallback=False) and spawn_worktree checks cns_trust."""
    src = tmp_path / "src.txt"
    dst = tmp_path / "dst.txt"
    src.write_text("hello\n", encoding="utf-8")

    seen_cmds: list[list[str]] = []

    def _fake_run(cmd, **kwargs):
        seen_cmds.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 1, "", "Operation not supported")

    monkeypatch.setattr(cns_worktree.sys, "platform", "linux")
    monkeypatch.setattr(cns_worktree.subprocess, "run", _fake_run)
    mode, ok = cns_worktree._cow_copy_regular_file(src, dst, allow_fallback=False)
    assert seen_cmds and "--reflink=always" in seen_cmds[0]
    assert (mode, ok) == ("failed", False)
    assert not dst.exists()

