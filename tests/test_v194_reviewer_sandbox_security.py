"""Regression tests for P0-1: Reviewer Sandbox env allowlist, Seatbelt secret-read denials, and OCI secret masking."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_sandbox  # noqa: E402


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "reviewer_repo"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 42\n", encoding="utf-8")
    return repo


def test_reviewer_sandbox_env_allowlist_strips_host_secrets_and_cleans_home(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _make_repo(tmp_path)

    secret_vars = {
        "AWS_ACCESS_KEY_ID": "AKIA_FAKE_TEST_1234",
        "AWS_SECRET_ACCESS_KEY": "aws-secret-value",
        "GITHUB_TOKEN": "ghp_fake_token_value",
        "OPENROUTER_API_KEY": "or-fake-key",
        "ANTHROPIC_API_KEY": "ant-fake-key",
        "OPENAI_API_KEY": "oai-fake-key",
        "GEMINI_API_KEY": "gem-fake-key",
        "CUSTOM_TOKEN": "custom-tok",
        "DB_SECRET": "db-sec",
        "SERVICE_KEY": "svc-key",
        "RANDOM_UNRELATED_VAR": "should-not-leak",
    }
    for k, v in secret_vars.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    monkeypatch.setenv("LC_ALL", "en_US.UTF-8")
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setenv("TMPDIR", str(tmp_path))

    # Dry-run exposes hardened allowlist env without host secrets
    dry = eos_sandbox.run_reviewer_sandbox(repo, ["git", "status"], backend="oci", dry_run=True)
    assert dry["dry_run"] is True
    assert dry["executed"] is False
    assert dry["returncode"] == 0
    dry_env = dry["env"]
    for forbidden_key in secret_vars:
        assert forbidden_key not in dry_env
    assert dry_env["HOME"] == "/tmp/eos-reviewer-home"
    assert dry_env["PYTHONNOUSERSITE"] == "1"
    assert dry_env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert dry_env["GIT_CONFIG_GLOBAL"] == "/dev/null"
    assert dry_env["LANG"] == "en_US.UTF-8"
    assert dry_env["LC_ALL"] == "en_US.UTF-8"
    assert dry_env["TERM"] == "xterm-256color"
    assert dry_env["TMPDIR"] == str(tmp_path)
    assert "PATH" in dry_env and dry_env["PATH"]

    # Live run creates isolated empty temp HOME, excludes host secrets, and cleans up temp HOME
    captured: dict[str, Any] = {}

    def _fake_run(argv: list[str], *, cwd: str, env: dict[str, str], check: bool) -> subprocess.CompletedProcess[str]:
        captured["argv"] = argv
        captured["cwd"] = cwd
        captured["env"] = dict(env)
        home_p = Path(env["HOME"])
        captured["home_existed_during_run"] = home_p.is_dir()
        captured["home_was_empty"] = list(home_p.iterdir()) == []
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(eos_sandbox.subprocess, "run", _fake_run)

    live = eos_sandbox.run_reviewer_sandbox(repo, ["pytest", "-q"], backend="macos", dry_run=False)
    assert live["dry_run"] is False
    assert live["executed"] is True
    assert live["ok"] is True
    assert live["returncode"] == 0
    assert captured["home_existed_during_run"] is True
    assert captured["home_was_empty"] is True

    live_home = Path(captured["env"]["HOME"])
    assert live_home.name.startswith("eos-reviewer-home-")
    assert not live_home.exists(), "Isolated reviewer HOME dir should be cleaned up after run"

    for forbidden_key in secret_vars:
        assert forbidden_key not in captured["env"]
    assert captured["env"]["PYTHONNOUSERSITE"] == "1"
    assert captured["env"]["GIT_CONFIG_NOSYSTEM"] == "1"
    assert captured["env"]["GIT_CONFIG_GLOBAL"] == "/dev/null"
    assert live["env"] == captured["env"]


def test_reviewer_macos_seatbelt_denies_user_and_repo_secret_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "user_home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))

    repo = _make_repo(tmp_path)
    (repo / ".eos-local").mkdir()
    (repo / ".env").write_text("SECRET=1\n", encoding="utf-8")

    # Static REVIEWER_MACOS_SEATBELT_PROFILE contains explicit deny file-read* rules
    static_prof = eos_sandbox.REVIEWER_MACOS_SEATBELT_PROFILE
    assert "(allow file-read*)" in static_prof
    assert "(deny file-read*" in static_prof
    for expected_pattern in (
        r"\.ssh",
        r"\.aws",
        r"\.gnupg",
        r"\.kube",
        r"\.eos",
        r"\.config/gh",
        r"\.netrc",
        r"\.git-credentials",
        r"\.eos-local",
        r"\.env",
    ):
        assert expected_pattern in static_prof

    mac = eos_sandbox.build_reviewer_sandbox_command(repo, ["pytest", "-q"], backend="macos")
    prof = mac["seatbelt_profile"]
    assert prof is not None
    assert "(allow file-read*)" in prof
    assert "(deny file-read*" in prof
    assert "(deny network*)" in prof
    assert "(deny file-write*)" in prof

    resolved_home = fake_home.resolve()
    resolved_repo = repo.resolve()
    for rel_dir in (".ssh", ".aws", ".gnupg", ".kube", ".eos", ".config/gh"):
        assert f'(subpath "{resolved_home / rel_dir}")' in prof
    for rel_file in (".netrc", ".git-credentials"):
        assert f'(literal "{resolved_home / rel_file}")' in prof
    assert f'(subpath "{resolved_repo / ".eos-local"}")' in prof
    assert f'(literal "{resolved_repo / ".env"}")' in prof

    # On macOS, verify Seatbelt profile compiles cleanly (only sandbox_apply may be blocked by outer sandbox)
    if sys.platform == "darwin":
        chk = subprocess.run(
            ["sandbox-exec", "-p", prof, "/usr/bin/true"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert "unbound variable" not in chk.stderr
        assert "syntax" not in chk.stderr.lower()
        assert chk.returncode != 65, f"Invalid SBPL syntax: {chk.stderr}"


def test_reviewer_oci_overlays_eos_local_and_masks_dotenv_files(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)

    # Without .eos-local or .env, no unnecessary overlays
    clean_oci = eos_sandbox.build_reviewer_sandbox_command(repo, ["pytest", "-q"], backend="oci")
    assert "--tmpfs" in clean_oci["argv"]
    assert "/workspace/.eos-local:ro,size=1m" not in clean_oci["argv"]
    assert not any("/workspace/.env" in a for a in clean_oci["argv"])

    # With .eos-local, .env, .env.local, and .env.dir directory
    (repo / ".eos-local").mkdir()
    (repo / ".eos-local" / "approvals.json").write_text('{"secret": true}\n', encoding="utf-8")
    (repo / ".env").write_text("OPENAI_API_KEY=sk-test\n", encoding="utf-8")
    (repo / ".env.local").write_text("GITHUB_TOKEN=ghp_test\n", encoding="utf-8")
    (repo / ".env.dir").mkdir()

    hardened_oci = eos_sandbox.build_reviewer_sandbox_command(repo, ["pytest", "-q"], backend="oci")
    argv = hardened_oci["argv"]
    assert "--read-only" in argv
    assert "--network=none" in argv
    assert "/workspace/.eos-local:ro,size=1m" in argv
    assert "type=bind,source=/dev/null,target=/workspace/.env,readonly" in argv
    assert "type=bind,source=/dev/null,target=/workspace/.env.local,readonly" in argv
    assert "/workspace/.env.dir:ro,size=1m" in argv

    # Safe non-secret env vars passed explicitly to container
    assert "HOME=/tmp/eos-reviewer-home" in argv
    assert "PYTHONNOUSERSITE=1" in argv
    assert "GIT_CONFIG_NOSYSTEM=1" in argv
    assert "GIT_CONFIG_GLOBAL=/dev/null" in argv
