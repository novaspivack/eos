"""Comprehensive unit tests for EPIC_024_WKT/S1-02: Time-Travel Pre-Claim Refs & eos_rewind engine."""

from __future__ import annotations

import ast
import itertools
import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_diff  # noqa: E402
import eos_proof  # noqa: E402
import eos_rewind  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    return fake_home


def _init_repo_with_worktree(tmp_path: Path, name: str = "rewind_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\ndef run():\n    return VALUE\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial commit")

    wt = tmp_path / f"{name}-wt-s1-02"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_024_WKT/S1-02", str(wt), "main")
    return repo, wt


def test_evaluate_rewind_gate_exhaustive_32_states() -> None:
    seen_decisions: set[str] = set()
    for card_claimed, in_boundary, ref_exists, has_dirty, archived_ok in itertools.product([False, True], repeat=5):
        decision = eos_rewind.evaluate_rewind_gate(
            card_claimed=card_claimed,
            worktree_in_boundary=in_boundary,
            ref_exists=ref_exists,
            has_dirty_work=has_dirty,
            dirty_archived_ok=archived_ok,
        )
        assert decision in eos_rewind.REWIND_GATE_DECISIONS
        seen_decisions.add(decision)

        if not card_claimed:
            assert decision == "deny_unclaimed_card"
        elif not in_boundary:
            assert decision == "deny_outside_worktree_boundary"
        elif not ref_exists:
            assert decision == "deny_missing_checkpoint_ref"
        elif has_dirty and not archived_ok:
            assert decision == "block_unarchived_dirty_work"
            assert decision not in ("allow_rewind_clean", "allow_rewind_archived")
        elif has_dirty and archived_ok:
            assert decision == "allow_rewind_archived"
        else:
            assert decision == "allow_rewind_clean"

    assert seen_decisions == set(eos_rewind.REWIND_GATE_DECISIONS)


def test_eos_rewind_module_static_hygiene() -> None:
    src_path = FRAMEWORK / "eos_rewind.py"
    source = src_path.read_text(encoding="utf-8")
    tree = ast.parse(source, str(src_path))
    banned_net = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "xmlrpc", "requests", "httpx", "aiohttp"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned_net
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned_net
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    raise AssertionError("shell=True is forbidden in eos_rewind.py")

        elif isinstance(node, ast.List):
            elts = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            assert "clean" not in elts, "git clean argument list is forbidden in eos_rewind.py"


def test_pre_claim_ref_sanitization_and_lifecycle(tmp_path: Path) -> None:
    repo, wt = _init_repo_with_worktree(tmp_path)
    base_sha = _git(wt, "rev-parse", "HEAD").stdout.strip()

    for bad in ("", "../escape", "a/b", "a\\b", "-flag", ".hidden", "trail.", "foo.lock", "bad@{1}", "x\x00y"):
        with pytest.raises(ValueError):
            eos_rewind.pre_claim_ref_name(bad, "S1-02", 1)
        with pytest.raises(ValueError):
            eos_rewind.pre_claim_ref_name("EPIC_024_WKT", bad, 1)

    with pytest.raises(ValueError):
        eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-02", -1)
    with pytest.raises(ValueError):
        eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-02", True)  # type: ignore[arg-type]

    # Pre-existing untracked files at claim time
    (wt / "pre_existing.txt").write_text("keep me\n", encoding="utf-8")
    (wt / "nested").mkdir(parents=True, exist_ok=True)
    (wt / "nested" / "keep.txt").write_text("nested keep\n", encoding="utf-8")

    stamp1 = eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", 1, worktree_path=wt)
    assert stamp1["ok"] is True
    assert stamp1["ref_name"] == "refs/eos/pre-claim/EPIC_024_WKT/S1-02/epoch_1"
    assert stamp1["target_sha"] == base_sha
    assert set(stamp1["untracked_files"]) == {"nested/keep.txt", "pre_existing.txt"}
    manifest_p = Path(stamp1["manifest_path"])
    assert manifest_p.is_file()
    assert stat.S_IMODE(manifest_p.stat().st_mode) == 0o600

    # Lightweight ref must NOT pollute git branch or git tag
    assert "pre-claim" not in _git(repo, "branch", "--all").stdout
    assert "pre-claim" not in _git(repo, "tag", "--list").stdout

    assert eos_rewind.resolve_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", epoch=1) == base_sha

    # Advance commit in worktree and stamp epoch 2 and epoch 10 (verify numeric ordering over lexicographic)
    (wt / "src" / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(wt, "add", "src/app.py")
    _git(wt, "commit", "-m", "second commit")
    sha2 = _git(wt, "rev-parse", "HEAD").stdout.strip()
    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", 2, worktree_path=wt)

    (wt / "src" / "app.py").write_text("VALUE = 10\n", encoding="utf-8")
    _git(wt, "add", "src/app.py")
    _git(wt, "commit", "-m", "tenth commit")
    sha10 = _git(wt, "rev-parse", "HEAD").stdout.strip()
    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", 10, worktree_path=wt)

    assert eos_rewind.resolve_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02") == sha10
    assert eos_rewind.resolve_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", epoch=2) == sha2

    deleted = eos_rewind.cleanup_pre_claim_refs(repo, "EPIC_024_WKT", "S1-02", keep_latest=1)
    assert deleted == 2
    assert eos_rewind.resolve_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", epoch=1) is None
    assert eos_rewind.resolve_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", epoch=2) is None
    assert eos_rewind.resolve_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", epoch=10) == sha10

    assert eos_rewind.cleanup_pre_claim_refs(repo, "EPIC_024_WKT", "S1-02", keep_latest=0) == 1
    assert eos_rewind.resolve_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02") is None


def test_archive_before_reset_and_safe_untracked_cleanup(tmp_path: Path) -> None:
    repo, wt = _init_repo_with_worktree(tmp_path)
    base_sha = _git(wt, "rev-parse", "HEAD").stdout.strip()

    # Pre-existing untracked file before claim
    (wt / "pre_existing.txt").write_text("must survive rewind\n", encoding="utf-8")
    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", 1, worktree_path=wt)

    # Make a post-claim commit + dirty tracked modification + post-claim untracked files + outside symlink
    (wt / "src" / "app.py").write_text("VALUE = 99\n", encoding="utf-8")
    _git(wt, "add", "src/app.py")
    _git(wt, "commit", "-m", "bad attempt commit")
    (wt / "src" / "app.py").write_text("VALUE = 100\n", encoding="utf-8")
    (wt / "post_claim.txt").write_text("should be removed safely\n", encoding="utf-8")
    (wt / "temp_dir").mkdir()
    (wt / "temp_dir" / "post_nested.txt").write_text("remove me too\n", encoding="utf-8")

    outside_target = tmp_path / "outside_victim.txt"
    outside_target.write_text("do not delete\n", encoding="utf-8")
    (wt / "escape_link").symlink_to(outside_target)

    res = eos_rewind.rewind_worktree(
        repo,
        wt,
        "EPIC_024_WKT",
        "S1-02",
        1,
        card_claimed=True,
        reason="Deadlock on retry",
        failure_category="retry_loop",
    )
    assert res["ok"] is True
    assert res["decision"] == "allow_rewind_archived"
    assert res["archived"] is True
    assert res["reset"] is True

    # Git HEAD & tracked file restored to pre-claim SHA
    assert _git(wt, "rev-parse", "HEAD").stdout.strip() == base_sha
    assert "VALUE = 1" in (wt / "src" / "app.py").read_text(encoding="utf-8")

    # Pre-existing untracked file survived; post-claim untracked files & empty parent dir cleaned
    assert (wt / "pre_existing.txt").read_text(encoding="utf-8") == "must survive rewind\n"
    assert not (wt / "post_claim.txt").exists()
    assert not (wt / "temp_dir").exists()
    assert outside_target.read_text(encoding="utf-8") == "do not delete\n"
    assert "escape_link" in res["reset_result"]["skipped_untracked"]

    # Archive permissions and load_card_attempts
    attempts = eos_rewind.load_card_attempts(repo, "EPIC_024_WKT", "S1-02", include_patch=True)
    assert len(attempts) == 1
    assert attempts[0]["claim_epoch"] == 1
    assert attempts[0]["failure_category"] == "retry_loop"
    assert "patch_text" in attempts[0]
    jp = Path(res["archive"]["json_path"])
    pp = Path(res["archive"]["patch_path"])
    assert stat.S_IMODE(jp.stat().st_mode) == 0o600
    assert stat.S_IMODE(pp.stat().st_mode) == 0o600


def test_missing_manifest_preserves_untracked_files(tmp_path: Path) -> None:
    repo, wt = _init_repo_with_worktree(tmp_path)
    base_sha = _git(wt, "rev-parse", "HEAD").stdout.strip()

    # Manually stamp git ref without creating pre_claim_untracked_e1.json (simulating legacy pre-v1.5.0 claim)
    ref_name = eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-02", 1)
    _git(repo, "update-ref", ref_name, base_sha)

    (wt / "legacy_untracked.txt").write_text("legacy work\n", encoding="utf-8")
    (wt / "src" / "app.py").write_text("VALUE = 42\n", encoding="utf-8")

    res = eos_rewind.rewind_worktree(
        repo,
        wt,
        "EPIC_024_WKT",
        "S1-02",
        1,
        card_claimed=True,
        reason="Legacy claim rewind",
    )
    assert res["ok"] is True
    assert res["reset_result"]["manifest_found"] is False
    assert "legacy_untracked.txt" in res["reset_result"]["preserved_untracked"]
    assert res["reset_result"]["removed_untracked"] == []
    assert (wt / "legacy_untracked.txt").read_text(encoding="utf-8") == "legacy work\n"
    assert "VALUE = 1" in (wt / "src" / "app.py").read_text(encoding="utf-8")


def test_archive_failure_blocks_reset_and_preserves_dirty_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, wt = _init_repo_with_worktree(tmp_path)
    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", 1, worktree_path=wt)

    (wt / "src" / "app.py").write_text("VALUE = 777  # unsaved work\n", encoding="utf-8")
    (wt / "new_work.txt").write_text("precious draft\n", encoding="utf-8")

    def _fail_write(*_args: Any, **_kwargs: Any) -> Path:
        raise PermissionError("simulated read-only .eos-local")

    monkeypatch.setattr(eos_rewind, "atomic_write_text", _fail_write)

    res = eos_rewind.rewind_worktree(
        repo,
        wt,
        "EPIC_024_WKT",
        "S1-02",
        1,
        card_claimed=True,
        reason="Should fail closed",
    )
    assert res["ok"] is False
    assert res["decision"] == "block_unarchived_dirty_work"
    assert res["archived"] is False
    assert res["reset"] is False
    assert "VALUE = 777" in (wt / "src" / "app.py").read_text(encoding="utf-8")
    assert (wt / "new_work.txt").read_text(encoding="utf-8") == "precious draft\n"

    # Direct reset_worktree_to_pre_claim also refuses primary reset and unarchived dirty reset
    direct_refusal = eos_rewind.reset_worktree_to_pre_claim(
        repo,
        wt,
        eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-02", 1),
        "EPIC_024_WKT",
        "S1-02",
        1,
        "allow_rewind_archived",
    )
    assert direct_refusal["ok"] is False
    assert direct_refusal["decision"] == "block_unarchived_dirty_work"

    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-03", 1, worktree_path=repo)
    primary_refusal = eos_rewind.reset_worktree_to_pre_claim(
        repo,
        repo,
        eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-03", 1),
        "EPIC_024_WKT",
        "S1-03",
        1,
        "allow_rewind_clean",
        allow_primary_reset=False,
    )
    assert primary_refusal["ok"] is False
    assert primary_refusal["decision"] == "deny_primary_checkout_reset"


def test_secret_redaction_and_host_path_stripping_in_patch_and_negative_memory(tmp_path: Path) -> None:
    repo, wt = _init_repo_with_worktree(tmp_path)
    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", 1, worktree_path=wt)

    fake_openai = "sk-" + "AbCdEf1234567890GhIjKlMn"
    fake_gh = "ghp_" + "1234567890abcdefABCDEF1234"
    fake_aws = "AKIA" + "IOSFODNN7EXAMPLE"
    fake_posix_home = "/" + "Users" + "/alice/secret-workspace/file.py"
    fake_linux_home = "/" + "home" + "/bob/project/run.sh"
    fake_win_home = "C:\\" + "Users" + "\\carol\\repo\\cfg.json"

    (wt / "src" / "app.py").write_text(
        f'KEY = "{fake_openai}"\n'
        f'GH = "{fake_gh}"\n'
        f'AWS = "{fake_aws}"\n'
        f'PATH_A = "{fake_posix_home}"\n'
        f'PATH_B = "{fake_linux_home}"\n'
        f'PATH_C = "{fake_win_home}"\n',
        encoding="utf-8",
    )
    (wt / ".env.production").write_text("DATABASE_URL=postgres://user:pass@host/db\n", encoding="utf-8")
    (wt / "secrets").mkdir(parents=True, exist_ok=True)
    (wt / "secrets" / "api_key.pem").write_text("SECRET_PEM_MATERIAL\n", encoding="utf-8")

    verify_log = wt / "verify-S1-02.log"
    verify_log.write_text(
        f"FAIL at {fake_posix_home}\nAuthorization: Bearer topsecretbearervalue12345\n",
        encoding="utf-8",
    )

    archive = eos_rewind.archive_failed_attempt(
        repo,
        wt,
        "EPIC_024_WKT",
        "S1-02",
        1,
        reason=f"Failed with {fake_openai} at {fake_posix_home} and {fake_linux_home} and {fake_win_home}",
        failure_category="verify_fail",
        verify_log_path=verify_log,
    )
    assert archive["ok"] is True

    patch_text = Path(archive["patch_path"]).read_text(encoding="utf-8")
    assert fake_openai not in patch_text
    assert fake_gh not in patch_text
    assert fake_aws not in patch_text
    assert "alice" not in patch_text
    assert "bob" not in patch_text
    assert "carol" not in patch_text
    assert "DATABASE_URL=postgres://" not in patch_text
    assert "SECRET_PEM_MATERIAL" not in patch_text
    assert eos_diff.SENSITIVE_FILE_MARKER in patch_text
    assert eos_diff.REDACTED_SECRET_MARKER in patch_text

    # Negative memory entry checks
    neg = archive["negative_memory_entry"]
    assert fake_openai not in neg
    assert "alice" not in neg
    assert "bob" not in neg
    assert "carol" not in neg
    assert ".env.production" not in neg
    assert "api_key.pem" not in neg

    # Format entry directly with 15 files, long reason, ANSI escapes, sensitive/abs paths
    many_files = [
        "/abs/path.py",
        "../escape.py",
        ".env.production",
        "secrets/token.key",
        *[f"src/mod_{i}.py" for i in range(12)],
    ]
    long_reason = "\x1b[31mError\x1b[0m\u202e " + ("x" * 350) + f" {fake_posix_home}"
    entry = eos_rewind.format_negative_memory_entry(
        epoch=3,
        branch="eos/EPIC_024_WKT/S1-02",
        base_ref="abcdef123456",
        files_touched=many_files,
        failure_category="retry_loop",
        reason=long_reason,
        diffstat_line="diffstat: 12 files changed, +10/-2",
    )
    assert "\x1b" not in entry
    assert "\u202e" not in entry
    assert ".env.production" not in entry
    assert "secrets/token.key" not in entry
    assert "/abs/path.py" not in entry
    assert "../escape.py" not in entry
    assert "files (10/12)" in entry
    assert "(+2 more)" in entry
    assert "alice" not in entry

    # Fail-closed check when public hygiene pattern (e.g. email PII) survives generic redaction
    pii_entry = eos_rewind.format_negative_memory_entry(
        epoch=4,
        branch="main",
        base_ref="abcdef123456",
        files_touched=["src/app.py"],
        failure_category="manual_rewind",
        reason="Leaked operator contact dev-ops@example.com in traceback",
    )
    assert "dev-ops@example.com" not in pii_entry
    assert "[REDACTED" in pii_entry


def test_upsert_negative_memory_idempotent_and_capped() -> None:
    card_md = (
        "---\nid: S1-02\n---\n\n# S1-02\n\n## Scope\n\nDo work.\n\n"
        "```markdown\n## Prior Attempt Summary (Do Not Repeat)\nfake inside fence\n```\n\n"
        "## History\n\n- 2026-12-08 — created.\n"
    )
    e1 = "- **Epoch 1** (`verify_fail`, branch `b`, base `111`): failed once | files: `a.py`"
    updated = eos_rewind.upsert_negative_memory_section(card_md, e1, max_entries=3)
    assert updated.index(eos_rewind.NEGATIVE_MEMORY_HEADING) < updated.index("## History")
    assert updated.index(eos_rewind.NEGATIVE_MEMORY_HEADING) > updated.index("```markdown")
    assert eos_rewind.upsert_negative_memory_section(updated, e1, max_entries=3) == updated

    for ep in range(2, 6):
        ei = f"- **Epoch {ep}** (`verify_fail`, branch `b`, base `111`): failed {ep} | files: `a.py`"
        updated = eos_rewind.upsert_negative_memory_section(updated, ei, max_entries=3)

    assert "Epoch 1" not in updated
    assert "Epoch 2" not in updated
    assert "Epoch 3" in updated
    assert "Epoch 4" in updated
    assert "Epoch 5" in updated


def test_private_card_isolation(tmp_path: Path) -> None:
    repo, wt = _init_repo_with_worktree(tmp_path)
    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-02", 1, worktree_path=wt)
    (wt / "src" / "app.py").write_text("VALUE = 5\n", encoding="utf-8")

    archive = eos_rewind.archive_failed_attempt(
        repo,
        wt,
        "EPIC_024_WKT",
        "S1-02",
        1,
        reason="Sensitive private attempt note",
    )
    assert archive["ok"] is True

    tracked_card_md = "---\nid: S1-02\nvisibility: private\n---\n\n# S1-02\n\n## History\n\n- created\n"
    out_md, wrote = eos_rewind.apply_negative_memory_to_card_text(
        tracked_card_md,
        {"id": "S1-02", "visibility": "private"},
        archive["negative_memory_entry"],
        repo_root=repo,
    )
    assert wrote is False
    assert out_md == tracked_card_md
    assert eos_rewind.NEGATIVE_MEMORY_HEADING not in out_md

    # Local attempts still retain the private Negative Memory for local `brief` / Dashboard
    attempts = eos_rewind.load_card_attempts(repo, "EPIC_024_WKT", "S1-02")
    assert len(attempts) == 1
    assert "Sensitive private attempt note" in attempts[0]["negative_memory_entry"]


def test_compute_secret_safe_diffstat_zero_filenames(tmp_path: Path) -> None:
    repo, wt = _init_repo_with_worktree(tmp_path)

    clean_ds = eos_rewind.compute_secret_safe_diffstat(wt)
    assert clean_ds == {
        "files_changed": 0,
        "insertions": 0,
        "deletions": 0,
        "untracked_files": 0,
        "one_line": "diffstat: 0 files changed, +0/-0",
    }

    (wt / "src" / "app.py").write_text("VALUE = 1\ndef run():\n    return VALUE\nNEW_LINE = 2\n", encoding="utf-8")
    (wt / ".env.production").write_text("SECRET_TOKEN=xyz\n", encoding="utf-8")
    (wt / "secrets").mkdir(parents=True, exist_ok=True)
    (wt / "secrets" / "api_key.pem").write_text("PEM\n", encoding="utf-8")

    ds = eos_rewind.compute_secret_safe_diffstat(wt)
    assert ds["files_changed"] == 3
    assert ds["insertions"] == 1
    assert ds["deletions"] == 0
    assert ds["untracked_files"] == 2
    assert ds["one_line"] == "diffstat: 3 files changed, +1/-0"

    serialized = json.dumps(ds)
    for forbidden in (".env", "api_key", "secrets", "app.py", "SECRET_TOKEN", "PEM"):
        assert forbidden not in serialized


def test_receipt_invalidation_and_rework_usage_ledger(tmp_path: Path) -> None:
    repo, _wt = _init_repo_with_worktree(tmp_path)
    receipt = repo / "specs" / "EPIC_024_WKT" / "evidence" / "verify-S1-02.log"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(
        "EOS Verification Receipt (v1.4.0)\n"
        "Card: S1-02\n"
        "Epic: EPIC_024_WKT\n"
        "Agent: worker-1\n"
        "Git HEAD: abcdef123456\n"
        "Command: pytest -q\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Finished (UTC): 2026-12-09T00:00:00Z\n"
        "Duration (s): 1.2\n\n"
        "--- STDOUT ---\nok\n",
        encoding="utf-8",
    )

    assert eos_rewind.invalidate_verify_receipt(receipt, epoch=1, primary_root=repo) is True
    updated_receipt = receipt.read_text(encoding="utf-8")
    assert "Status: INVALIDATED_BY_REWIND (epoch 1)" in updated_receipt
    assert "Rewound-At-Epoch: 1" in updated_receipt

    parsed = eos_proof.parse_verify_receipt(
        receipt,
        raw_ref="evidence/verify-S1-02.log",
        recorded_hash="sha256:" + ("0" * 64),
        expected_card_id="S1-02",
        expected_epic_name="EPIC_024_WKT",
        repo_root=repo,
    )
    assert parsed is not None
    assert parsed["valid"] is False

    fields = eos_rewind.invalidate_card_receipt_fields(new_epoch=2, rewound_at_epoch=1)
    assert fields["evidence_hashes"] is None
    assert fields["rewound_at_epoch"] == 1
    assert fields["claim_epoch"] == 2
    assert fields["agent"] is None

    ev = eos_rewind.record_rewind_usage_event(repo, epic_id="EPIC_024_WKT", card_id="S1-02", actor="w1-rewind")
    assert ev["kind"] == "rework_rewind"
    assert ev["card_uid"] == "EPIC_024_WKT/S1-02"
    ledger = eos_device.load_usage_ledger(repo)
    assert len(ledger["events"]) == 1
    assert ledger["events"][0]["kind"] == "rework_rewind"


def test_primary_subdirectory_refuses_reset_without_allow_primary_reset(tmp_path: Path) -> None:
    repo, _wt = _init_repo_with_worktree(tmp_path, name="subdir_guard_repo")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    eos_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S1-04", 1, worktree_path=repo)

    (repo / "src" / "app.py").write_text("VALUE = 999\n", encoding="utf-8")
    (repo / "post_claim_root.txt").write_text("untracked at root\n", encoding="utf-8")

    # Passing a subdirectory of primary checkout ("src" or repo / "src") MUST NOT bypass allow_primary_reset=False!
    for sub_arg in ("src", repo / "src"):
        refusal = eos_rewind.reset_worktree_to_pre_claim(
            repo,
            sub_arg,
            eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-04", 1),
            "EPIC_024_WKT",
            "S1-04",
            1,
            "allow_rewind_clean",
            allow_primary_reset=False,
        )
        assert refusal["ok"] is False
        assert refusal["reset"] is False
        assert refusal["decision"] == "deny_primary_checkout_reset"
        assert "VALUE = 999" in (repo / "src" / "app.py").read_text(encoding="utf-8")
        assert (repo / "post_claim_root.txt").exists()

    # With allow_primary_reset=True, passing a subdirectory still roots reset & untracked cleanup at wt_toplevel
    allowed = eos_rewind.reset_worktree_to_pre_claim(
        repo,
        "src",
        eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-04", 1),
        "EPIC_024_WKT",
        "S1-04",
        1,
        "allow_rewind_clean",
        allow_primary_reset=True,
    )
    # Dirty worktree without archive blocks clean rewind even when allow_primary_reset=True; archive first then reset
    assert allowed["ok"] is False
    assert allowed["decision"] == "block_unarchived_dirty_work"

    arch = eos_rewind.archive_failed_attempt(
        repo,
        repo,
        "EPIC_024_WKT",
        "S1-04",
        1,
        reason="Reset primary with explicit opt-in",
    )
    assert arch["ok"] is True
    allowed_arch = eos_rewind.reset_worktree_to_pre_claim(
        repo,
        "src",
        eos_rewind.pre_claim_ref_name("EPIC_024_WKT", "S1-04", 1),
        "EPIC_024_WKT",
        "S1-04",
        1,
        "allow_rewind_archived",
        allow_primary_reset=True,
    )
    assert allowed_arch["ok"] is True
    assert allowed_arch["reset"] is True
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == base_sha
    assert "VALUE = 1" in (repo / "src" / "app.py").read_text(encoding="utf-8")
    assert not (repo / "post_claim_root.txt").exists()
