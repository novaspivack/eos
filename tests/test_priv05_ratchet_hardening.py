"""Privacy ratchet hardening: fail-closed PRIV-05 parsing, blob/range Git hooks, strict audit truncation, age keys."""

from __future__ import annotations

import json
import os
import site
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_privacy  # noqa: E402
import cns_publish_audit  # noqa: E402
import cns_secret_patterns  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)
_BECH32_UPPER = "QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L"
_ZERO = "0" * 40


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str, check: bool = True, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
        input=input_text,
    )


def _run_epic(repo: Path, *args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(repo / "cns" / "epic.py"), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
        input=input_text,
    )


def _init_repo(tmp_path: Path, name: str = "proj") -> Path:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    (repo / ".gitignore").write_text("\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Initial install")
    return repo


def _init_plain_repo(tmp_path: Path, name: str = "plain") -> Path:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    (repo / "README.md").write_text("# plain\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "Initial")
    return repo


def _fake_token() -> str:
    # Assembled at runtime so no literal credential-shaped string lives in this file.
    return "gh" + "p_" + "A1b2C3d4E5" * 4


def _codes(report: dict, code: str) -> list[dict]:
    return [f for f in report["findings"] if f["code"] == code]


# ---------------------------------------------------------------------------
# 4. age secret-key / plugin-identity patterns
# ---------------------------------------------------------------------------


def _age_secret() -> str:
    return "AGE-SECRET-KEY-1" + _BECH32_UPPER * 2


def _age_pq_secret() -> str:
    return "AGE-SECRET-KEY-PQ-1" + _BECH32_UPPER * 4


def _age_plugin() -> str:
    return "AGE-PLUGIN-YUBIKEY-1" + _BECH32_UPPER


@pytest.mark.parametrize(
    ("builder", "kind"),
    [
        (_age_secret, "age_secret_key"),
        (_age_pq_secret, "age_secret_key"),
        (_age_plugin, "age_plugin_identity"),
    ],
)
def test_age_private_identities_are_detected_and_redacted(builder, kind: str) -> None:
    secret = builder()
    text = f"identity = {secret}\n"
    hits = cns_secret_patterns.scan_secrets(text)
    assert [h["kind"] for h in hits] == [kind]
    assert secret not in json.dumps(hits), "findings must only carry redacted previews"
    assert cns_secret_patterns.has_raw_credential(text)
    assert secret not in cns_secret_patterns.redact_secrets(text)


def test_age_public_recipients_never_false_positive() -> None:
    recipient = "age1" + "qpzry9x8gf2tvdw0s3jn54khce6mua7l" * 2
    pq_recipient = "age1pq1" + "qpzry9x8gf2tvdw0s3jn54khce6mua7l" * 4
    text = f"recipients:\n  - {recipient}\n  - {pq_recipient}\nAGE-SECRET-KEY mentioned in prose only\n"
    assert cns_secret_patterns.scan_secrets(text) == []
    assert not cns_secret_patterns.has_raw_credential(text)
    assert cns_secret_patterns.redact_secrets(text) == text


# ---------------------------------------------------------------------------
# 1. Fail-closed PRIV-05 parse errors
# ---------------------------------------------------------------------------


def _track(repo: Path, rel: str, content: str) -> None:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    _git(repo, "add", rel)


@pytest.mark.parametrize(
    ("rel", "content"),
    [
        ("config/bad.yaml", "key: [unclosed\nother: {\n"),
        ("config/bad.yml", "a: b\n\tc: d\n"),
        ("config/bad.json", '{"a": 1,}\n'),
    ],
)
def test_malformed_structured_files_fail_closed(tmp_path: Path, rel: str, content: str) -> None:
    repo = _init_repo(tmp_path)
    _track(repo, rel, content)

    warn = cns_privacy.check_privacy(repo, strict=False)
    hits = [f for f in _codes(warn, "PRIV-05") if f["path"] == rel]
    assert len(hits) == 1
    assert hits[0]["severity"] == "warning"
    assert "could not be parsed" in hits[0]["reason"]
    assert hits[0]["details"]["parse_error"]
    assert "unparseable_structured_file" in hits[0]["details"]["priv05_hits"]

    strict = cns_privacy.check_privacy(repo, strict=True)
    s_hits = [f for f in _codes(strict, "PRIV-05") if f["path"] == rel]
    assert len(s_hits) == 1 and s_hits[0]["severity"] == "error"
    assert strict["ok"] is False


def test_parse_failure_reason_never_echoes_file_content(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    secret = _fake_token()
    _track(repo, "config/leaky.yaml", f"token: {secret}\nbroken: [\n")
    report = cns_privacy.check_privacy(repo, strict=True)
    assert secret not in json.dumps(report["findings"])


def test_valid_structured_files_still_pass_priv05(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _track(repo, "config/ok.yaml", "name: demo\nitems:\n  - a\n  - b\n")
    _track(repo, "config/multi.yml", "kind: a\n---\nkind: b\n")
    _track(repo, "config/empty.yaml", "")
    _track(repo, "config/ok.json", json.dumps({"name": "demo", "list": [1, 2]}))
    _track(repo, "config/list.json", "[1, 2, 3]\n")
    report = cns_privacy.check_privacy(repo, strict=True)
    assert [f for f in _codes(report, "PRIV-05") if f["path"].startswith("config/")] == []


def test_valid_structured_private_department_still_flagged(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _track(repo, "config/dept.yaml", "private_department: true\n")
    _track(repo, "config/mail.json", json.dumps({"sender_email": "a@example.org"}))
    report = cns_privacy.check_privacy(repo, strict=False)
    flagged = {f["path"]: f for f in _codes(report, "PRIV-05")}
    assert flagged["config/dept.yaml"]["severity"] == "error"
    assert flagged["config/mail.json"]["severity"] == "error"
    assert "unparseable_structured_file" not in json.dumps(flagged["config/dept.yaml"])


# ---------------------------------------------------------------------------
# 2a. Staged index-blob scanning (pre-commit)
# ---------------------------------------------------------------------------


def test_staged_blob_scan_unit_catches_secret_hidden_by_clean_worktree(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _track(repo, "notes/leak.txt", f"token = {_fake_token()}\n")
    (repo / "notes" / "leak.txt").write_text("token = redacted\n", encoding="utf-8")

    assert not _codes(cns_privacy.check_privacy(repo, strict=True), "PRIV-08"), "worktree scan is blind to the staged blob"
    report = cns_privacy.check_privacy(repo, strict=True, staged_blobs=True)
    assert report["ok"] is False
    hits = _codes(report, "PRIV-08")
    assert len(hits) == 1 and hits[0]["path"] == "notes/leak.txt"
    assert hits[0]["details"]["source"] == "staged index"
    assert _fake_token() not in json.dumps(report["findings"])


def test_staged_blob_scan_clean_content_passes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _track(repo, "notes/ok.txt", "public note\n")
    _track(repo, "config/ok.yaml", "name: demo\n")
    report = cns_privacy.check_git_blobs(repo, staged=True, strict=True)
    assert report["ok"] is True, report["findings"]
    assert report["blobs_scanned"] >= 2


def test_staged_blob_scan_checks_priv05_marker_and_parse_errors(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _track(repo, "data/policy.yaml", "private_department: true\n")
    _track(repo, "data/broken.json", '{"a": ')
    _track(repo, "notes/card.md", "---\nid: X\nvisibility: local_private\n---\nbody\n")
    # Worktree is "cleaned" after staging.
    (repo / "data" / "policy.yaml").write_text("name: clean\n", encoding="utf-8")
    (repo / "data" / "broken.json").write_text("{}\n", encoding="utf-8")
    (repo / "notes" / "card.md").write_text("public\n", encoding="utf-8")

    report = cns_privacy.check_git_blobs(repo, staged=True, strict=True)
    by_path = {(f["code"], f["path"]) for f in report["findings"]}
    assert ("PRIV-05", "data/policy.yaml") in by_path
    assert ("PRIV-05", "data/broken.json") in by_path
    assert ("PRIV-02", "notes/card.md") in by_path
    assert report["ok"] is False


def test_staged_blob_scan_flags_priv06_reference_in_staged_card(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    card_rel = "specs/EPIC_000_CNS/_cns/work/S1-88.md"
    leaked = (
        "---\nid: S1-88\ntitle: Ref\nstage: S1\nstatus: todo\n---\n\n## Scope\n"
        "See .cns-local/private/notes.md for details\n"
    )
    _track(repo, card_rel, leaked)
    (repo / card_rel).write_text("---\nid: S1-88\ntitle: Ref\nstage: S1\nstatus: todo\n---\n\nclean\n", encoding="utf-8")
    report = cns_privacy.check_git_blobs(repo, staged=True, strict=True)
    assert any(f["code"] == "PRIV-06" and f["path"] == card_rel for f in report["findings"])


def test_staged_blob_scan_flags_private_state_paths(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    p = repo / "internal" / "private" / "plan.txt"
    p.parent.mkdir(parents=True)
    p.write_text("confidential\n", encoding="utf-8")
    _git(repo, "add", "-f", "internal/private/plan.txt")
    report = cns_privacy.check_git_blobs(repo, staged=True, strict=True)
    assert any(f["code"] == "PRIV-03" and f["path"] == "internal/private/plan.txt" for f in report["findings"])


def _install_hooks(repo: Path, *, pre_commit: bool, pre_push: bool) -> None:
    res = cns_privacy.install_privacy_hooks(repo, pre_commit=pre_commit, pre_push=pre_push)
    assert res["ok"] is True


def test_pre_commit_hook_blocks_partially_staged_secret_via_git_add_p(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    target = repo / "notes" / "partial.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    base = [f"line {i}" for i in range(1, 41)]
    target.write_text("\n".join(base) + "\n", encoding="utf-8")
    _git(repo, "add", "notes/partial.txt")
    _git(repo, "commit", "-m", "Add partial fixture")
    _install_hooks(repo, pre_commit=True, pre_push=False)

    edited = list(base)
    edited[0] = f"line 1 token={_fake_token()}"
    edited[39] = "line 40 clean edit"
    target.write_text("\n".join(edited) + "\n", encoding="utf-8")
    # Stage only the first hunk (the secret) interactively; skip the second hunk.
    staged = subprocess.run(
        ["git", "-C", str(repo), "add", "-p", "notes/partial.txt"],
        input="y\nn\n",
        capture_output=True,
        text=True,
        check=False,
    )
    assert staged.returncode == 0, staged.stderr
    assert _fake_token() in _git(repo, "show", ":notes/partial.txt").stdout
    # Worktree is now edited cleanly (secret removed) without restaging.
    edited[0] = "line 1"
    target.write_text("\n".join(edited) + "\n", encoding="utf-8")

    blocked = _git(repo, "commit", "-m", "should be blocked", check=False)
    assert blocked.returncode != 0
    out = blocked.stdout + blocked.stderr
    assert "PRIV-08" in out
    assert _fake_token() not in out


def test_pre_commit_hook_allows_clean_staged_content(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _install_hooks(repo, pre_commit=True, pre_push=False)
    _track(repo, "notes/clean.txt", "nothing sensitive here\n")
    _track(repo, "config/ok.yaml", "name: demo\n")
    ok = _git(repo, "commit", "-m", "clean", check=False)
    assert ok.returncode == 0, ok.stdout + ok.stderr


def test_hook_blocks_are_posix_sh_and_hook_specific(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _install_hooks(repo, pre_commit=True, pre_push=True)
    hooks = repo / ".git" / "hooks"
    pc = (hooks / "pre-commit").read_text(encoding="utf-8")
    pp = (hooks / "pre-push").read_text(encoding="utf-8")
    assert "--staged-blobs" in pc and "--pushed-refs-stdin" not in pc
    assert "--pushed-refs-stdin" in pp and "--staged-blobs" not in pp
    for name in ("pre-commit", "pre-push"):
        syntax = subprocess.run(["/bin/sh", "-n", str(hooks / name)], capture_output=True, text=True, check=False)
        assert syntax.returncode == 0, syntax.stderr
    assert "PRIV-01..PRIV-05" in pc and "PRIV-01..PRIV-05" in pp
    # Generic builder (no hook name) stays backwards compatible.
    generic = cns_privacy._build_hook_block(repo)
    assert "--staged-blobs" not in generic and "check-privacy" in generic


# ---------------------------------------------------------------------------
# 2b. Pushed ref-range scanning (pre-push)
# ---------------------------------------------------------------------------


def _repo_with_remote(tmp_path: Path) -> tuple[Path, Path]:
    repo = _init_repo(tmp_path)
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)], check=True, capture_output=True)
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "origin", "main")
    return repo, remote


def _ls_remote_head(remote: Path, ref: str = "refs/heads/main") -> str:
    out = subprocess.run(
        ["git", "-C", str(remote), "rev-parse", "--verify", "-q", ref],
        capture_output=True,
        text=True,
        check=False,
    )
    return out.stdout.strip()


def _commit_leak_then_remove(repo: Path) -> None:
    leak = repo / "notes" / "history_leak.txt"
    leak.parent.mkdir(parents=True, exist_ok=True)
    leak.write_text(f"token = {_fake_token()}\n", encoding="utf-8")
    _git(repo, "add", "notes/history_leak.txt")
    _git(repo, "commit", "-m", "add leak")
    _git(repo, "rm", "-q", "notes/history_leak.txt")
    _git(repo, "commit", "-m", "remove leak")


def test_pushed_range_scan_unit_catches_removed_secret(tmp_path: Path) -> None:
    repo, remote = _repo_with_remote(tmp_path)
    before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _commit_leak_then_remove(repo)
    after = _git(repo, "rev-parse", "HEAD").stdout.strip()
    upd = {"local_ref": "refs/heads/main", "local_sha": after, "remote_ref": "refs/heads/main", "remote_sha": before}

    report = cns_privacy.check_git_blobs(repo, pushed_refs=[upd], remote_name="origin", strict=True)
    assert report["ok"] is False
    hits = _codes(report, "PRIV-08")
    assert len(hits) == 1 and hits[0]["path"] == "notes/history_leak.txt"
    assert hits[0]["details"]["source"].startswith("pushed range")
    assert _fake_token() not in json.dumps(report["findings"])

    # The worktree/index scan alone cannot see it (leak already removed).
    assert not _codes(cns_privacy.check_privacy(repo, strict=True), "PRIV-08")


def test_pushed_range_scan_new_branch_all_zero_remote_sha(tmp_path: Path) -> None:
    repo, remote = _repo_with_remote(tmp_path)
    _git(repo, "checkout", "-b", "feature")
    _commit_leak_then_remove(repo)
    tip = _git(repo, "rev-parse", "HEAD").stdout.strip()
    upd = {"local_ref": "refs/heads/feature", "local_sha": tip, "remote_ref": "refs/heads/feature", "remote_sha": _ZERO}
    report = cns_privacy.check_git_blobs(repo, pushed_refs=[upd], remote_name="origin", strict=True)
    assert len(_codes(report, "PRIV-08")) == 1

    # A new branch with only already-published history scans nothing new and passes.
    main_tip = _git(repo, "rev-parse", "main").stdout.strip()
    clean = {"local_ref": "refs/heads/clean", "local_sha": main_tip, "remote_ref": "refs/heads/clean", "remote_sha": _ZERO}
    assert cns_privacy.check_git_blobs(repo, pushed_refs=[clean], remote_name="origin", strict=True)["ok"] is True

    # Deleting a ref pushes no objects.
    delete = {"local_ref": "(delete)", "local_sha": _ZERO, "remote_ref": "refs/heads/old", "remote_sha": main_tip}
    assert cns_privacy.check_git_blobs(repo, pushed_refs=[delete], remote_name="origin", strict=True)["ok"] is True


def test_pre_push_hook_blocks_range_with_earlier_leak_and_allows_clean(tmp_path: Path) -> None:
    repo, remote = _repo_with_remote(tmp_path)
    remote_before = _ls_remote_head(remote)
    _install_hooks(repo, pre_commit=False, pre_push=True)

    _commit_leak_then_remove(repo)
    blocked = _git(repo, "push", "origin", "main", check=False)
    assert blocked.returncode != 0
    assert "PRIV-08" in (blocked.stdout + blocked.stderr)
    assert _ls_remote_head(remote) == remote_before, "blocked push must not update the remote"

    # Rewrite local history to drop the leak, then a clean range pushes fine.
    _git(repo, "reset", "--hard", remote_before)
    (repo / "notes").mkdir(exist_ok=True)
    (repo / "notes" / "fine.txt").write_text("fine\n", encoding="utf-8")
    _git(repo, "add", "notes/fine.txt")
    _git(repo, "commit", "-m", "clean change")
    ok = _git(repo, "push", "origin", "main", check=False)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert _ls_remote_head(remote) != remote_before

    # New-branch push carrying the leak is blocked too.
    _git(repo, "checkout", "-b", "feature")
    _commit_leak_then_remove(repo)
    new_branch = _git(repo, "push", "origin", "feature", check=False)
    assert new_branch.returncode != 0
    assert _ls_remote_head(remote, "refs/heads/feature") == ""


def test_check_privacy_cli_pushed_refs_stdin_and_malformed_input(tmp_path: Path) -> None:
    repo, _remote = _repo_with_remote(tmp_path)
    before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _commit_leak_then_remove(repo)
    after = _git(repo, "rev-parse", "HEAD").stdout.strip()

    line = f"refs/heads/main {after} refs/heads/main {before}\n"
    bad = _run_epic(repo, "check-privacy", "--strict", "--pushed-refs-stdin", "--remote", "origin", "--json", input_text=line)
    assert bad.returncode == 1, bad.stderr
    assert any(f["code"] == "PRIV-08" for f in json.loads(bad.stdout)["findings"])

    clean_line = f"refs/heads/main {before} refs/heads/main {before}\n"
    good = _run_epic(repo, "check-privacy", "--strict", "--pushed-refs-stdin", "--remote", "origin", input_text=clean_line)
    assert good.returncode == 0, good.stdout + good.stderr

    garbled = _run_epic(repo, "check-privacy", "--strict", "--pushed-refs-stdin", input_text="not a ref update\n")
    assert garbled.returncode == 1
    assert "failing closed" in garbled.stderr


def test_unknown_remote_sha_falls_back_to_remote_exclusion(tmp_path: Path) -> None:
    repo, _remote = _repo_with_remote(tmp_path)
    _commit_leak_then_remove(repo)
    tip = _git(repo, "rev-parse", "HEAD").stdout.strip()
    unknown = "ab" * 20  # remote tip we do not have locally (e.g. force push over someone else's work)
    upd = {"local_ref": "refs/heads/main", "local_sha": tip, "remote_ref": "refs/heads/main", "remote_sha": unknown}
    report = cns_privacy.check_git_blobs(repo, pushed_refs=[upd], remote_name="origin", strict=True)
    assert len(_codes(report, "PRIV-08")) == 1


# ---------------------------------------------------------------------------
# 3. audit-public --strict fails closed on Plane-2 truncation
# ---------------------------------------------------------------------------


def _history_repo(tmp_path: Path) -> Path:
    repo = _init_plain_repo(tmp_path, "hist")
    for i in range(4):
        (repo / f"file{i}.txt").write_text(f"distinct content {i}\n" * (i + 1), encoding="utf-8")
        _git(repo, "add", f"file{i}.txt")
        _git(repo, "commit", "-m", f"c{i}")
    return repo


def _unscanned(report: dict, sev: str) -> list[dict]:
    return [f for f in report["findings"][sev] if f["code"] == "UNSCANNED_HISTORY_BLOBS"]


def test_audit_public_non_truncated_strict_passes_cleanly(tmp_path: Path) -> None:
    repo = _history_repo(tmp_path)
    report = cns_publish_audit.run_publish_audit(repo, strict=True, write_report=False)
    assert report["ok"] is True, report["findings"]
    assert _unscanned(report, "P1") == [] and _unscanned(report, "P2") == []
    assert report["warnings"] == []


@pytest.mark.parametrize("limit_kwargs", [{"max_blobs": 2}, {"max_bytes": 10}])
def test_audit_public_strict_truncation_is_p1_blocker(tmp_path: Path, limit_kwargs: dict) -> None:
    repo = _history_repo(tmp_path)
    report = cns_publish_audit.run_publish_audit(repo, strict=True, write_report=False, **limit_kwargs)
    assert report["ok"] is False
    assert len(_unscanned(report, "P1")) == 1
    assert _unscanned(report, "P2") == []
    assert report["verdict"] == "FAIL_P1_REMEDIATION_REQUIRED"
    assert "--allow-truncated-history" in _unscanned(report, "P1")[0]["remediation"]


def test_audit_public_non_strict_truncation_stays_p2(tmp_path: Path) -> None:
    repo = _history_repo(tmp_path)
    report = cns_publish_audit.run_publish_audit(repo, max_blobs=2, write_report=False)
    assert report["ok"] is True
    assert len(_unscanned(report, "P2")) == 1 and _unscanned(report, "P1") == []


def test_audit_public_allow_truncated_history_keeps_p2_with_loud_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    repo = _history_repo(tmp_path)
    with caplog.at_level("WARNING"):
        report = cns_publish_audit.run_publish_audit(
            repo, strict=True, allow_truncated_history=True, max_blobs=2, write_report=False
        )
    assert report["ok"] is True
    assert _unscanned(report, "P1") == [] and len(_unscanned(report, "P2")) == 1
    assert report["warnings"] and "--allow-truncated-history" in report["warnings"][0]
    assert "WARNING" in _unscanned(report, "P2")[0]["summary"]
    assert any("NOT content-scanned" in r.getMessage() for r in caplog.records)
    assert "--allow-truncated-history" in cns_publish_audit.format_publish_audit_report(report)


def test_audit_public_cli_strict_exit_codes_and_override_flag(tmp_path: Path) -> None:
    repo = _history_repo(tmp_path)
    env_args = [sys.executable, str(FRAMEWORK / "epic.py"), "audit-public", "--repo", str(repo)]
    out = tmp_path / "report.md"

    def _run(*extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [*env_args, "--output", str(out), *extra], capture_output=True, text=True, check=False, cwd=str(tmp_path)
        )

    failing = _run("--strict", "--max-blobs", "2")
    assert failing.returncode == 1, failing.stdout + failing.stderr

    allowed = _run("--strict", "--max-blobs", "2", "--allow-truncated-history")
    assert allowed.returncode == 0, allowed.stdout + allowed.stderr
    assert "WARNING" in allowed.stderr

    clean = _run("--strict")
    assert clean.returncode == 0, clean.stdout + clean.stderr
    assert "WARNING" not in clean.stderr

    non_strict = _run("--max-blobs", "2")
    assert non_strict.returncode == 0, non_strict.stdout + non_strict.stderr
