"""S2-01 hardening: audit-public truncation fail-closed, shared secret redaction, ReDoS, trust, version ratchet.

Covers:
- ``audit-public --strict`` treats shallow clones, partial clones, failed ``rev-list`` enumeration and a
  capped commit log as ``P1`` blockers (``P2`` + loud warning + report banner with
  ``--allow-truncated-history``).
- Every secret scrubber (``cns_secret_patterns``, ``cns_diff``, ``cns_remote_transport``,
  ``cns_autopilot_kernel``) redacts every canonical ``SECRET_PATTERNS`` kind, including age identities,
  while public ``age1…`` / ``age1pq1…`` recipients stay intact.
- The ``AGE-PLUGIN`` identity regex is linear on adversarial input.
- ``ssh-keygen`` resolution returns the validated real target and contributor proof-of-possession never
  uses ambient ``PATH``.
- The hardcoded ``CNS_VERSION`` fallback ratchet covers tuple unpacking, env getters, ``globals()``,
  parameter defaults, ``framework/epic_plugins/`` and ``modules/``.

All secret-shaped values are assembled at runtime from fragments; none are real credentials.
"""

from __future__ import annotations

import base64
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants as invariants  # noqa: E402
import cns_autopilot_kernel  # noqa: E402
import cns_community  # noqa: E402
import cns_diff  # noqa: E402
import cns_publish_audit  # noqa: E402
import cns_remote_transport  # noqa: E402
import cns_secret_patterns  # noqa: E402
import cns_trust  # noqa: E402

_BECH = "QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L"
_bech_lower = _BECH.lower()

AGE_SECRET = "AGE-SECRET-" + "KEY-1" + _BECH + _BECH[:8]
AGE_PQ_SECRET = "AGE-SECRET-" + "KEY-PQ-1" + _BECH[::-1] + _BECH[:6]
AGE_PLUGIN = "AGE-" + "PLUGIN-YUBIKEY-1" + _BECH[:20]
AGE_PLUGIN_MULTI = "AGE-" + "PLUGIN-FIDO2-HMAC-1" + _BECH[4:24]
AGE_RECIPIENT = "age1" + _bech_lower + _bech_lower[:20]
AGE_PQ_RECIPIENT = "age1pq1" + _bech_lower[::-1] + _bech_lower[:12]


def _scrubbers():
    return {
        "cns_secret_patterns.redact_secrets": cns_secret_patterns.redact_secrets,
        "cns_diff.redact_diff_text": lambda t: cns_diff.redact_diff_text(t)[0],
        "cns_remote_transport.scrub_tokens": cns_remote_transport.scrub_tokens,
        "cns_autopilot_kernel.scrub_secrets": cns_autopilot_kernel.scrub_secrets,
    }


# ---------------------------------------------------------------------------
# 1. Shared secret redaction across every scrubber (P1-5)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("scrubber_name", sorted(_scrubbers()))
def test_every_scrubber_redacts_age_identities_but_keeps_recipients(scrubber_name: str) -> None:
    scrub = _scrubbers()[scrubber_name]
    text = (
        f"identity={AGE_SECRET}\npq: {AGE_PQ_SECRET}\nplugin {AGE_PLUGIN} and {AGE_PLUGIN_MULTI}\n"
        f"recipients: {AGE_RECIPIENT} {AGE_PQ_RECIPIENT}\n"
    )
    out = scrub(text)
    for secret in (AGE_SECRET, AGE_PQ_SECRET, AGE_PLUGIN, AGE_PLUGIN_MULTI):
        assert secret not in out, f"{scrubber_name} leaked {secret[:18]}…"
    assert AGE_RECIPIENT in out
    assert AGE_PQ_RECIPIENT in out


def _secret_pattern_samples() -> dict[str, str]:
    a1 = "A1b2C3d4" * 3
    return {
        "OpenRouter API key": "sk-or-" + "v1-" + a1,
        "OpenAI/Anthropic API key": "sk-" + "proj-" + a1,
        "Groq API key": "gsk" + "_" + a1,
        "xAI API key": "xai" + "-" + a1,
        "GitHub personal access token": "ghp" + "_" + a1,
        "Google API key": "AIza" + a1,
        "AWS access key ID": "AKIA" + "ABCDEFGHIJKLMNOP",
        "Stripe API/webhook key": "sk" + "_live_" + a1,
        "Slack token": "xoxb" + "-" + "1234567890-abcdef",
        "Sentry auth token": "sntrys" + "_" + a1,
        "Linear API key": "lin" + "_api_" + a1,
        "Notion integration key": "ntn" + "_" + a1,
        "JWT token": "eyJ" + "a" * 12 + ".eyJ" + "b" * 12 + "." + "c" * 12,
        "Bearer token": "Bearer " + "Zx9Yw8Vu7Ts6Rq5Po4Nm3Lk2",
        "Private key PEM header": "-----BEGIN " + "PRIVATE KEY-----",
        "Database credential URL": "postgres://" + "svc:pw9Xq77Lm@db.internal.example/app",
        "age secret key": AGE_SECRET,
        "age plugin identity": AGE_PLUGIN,
    }


def test_secret_pattern_samples_cover_every_canonical_pattern() -> None:
    # Ratchet: adding a SECRET_PATTERNS entry requires a sample here, which every scrubber must redact.
    labels = {label for label, _ in cns_secret_patterns.SECRET_PATTERNS}
    samples = _secret_pattern_samples()
    assert labels == set(samples), f"missing samples: {sorted(labels - set(samples))}"
    for label, pat in cns_secret_patterns.SECRET_PATTERNS:
        assert pat.search(samples[label]), f"sample for {label!r} does not match its pattern"


@pytest.mark.parametrize("scrubber_name", sorted(_scrubbers()))
@pytest.mark.parametrize("label", sorted(_secret_pattern_samples()))
def test_every_scrubber_covers_every_secret_pattern(scrubber_name: str, label: str) -> None:
    sample = _secret_pattern_samples()[label]
    out = _scrubbers()[scrubber_name](f"context before {sample} context after")
    assert sample not in out, f"{scrubber_name} did not redact {label}"


def test_redact_secret_tokens_counts_and_custom_marker() -> None:
    text = f"a {AGE_SECRET} b {AGE_PLUGIN} c {AGE_RECIPIENT}"
    out, count = cns_secret_patterns.redact_secret_tokens(text, replacement="[X]")
    assert count == 2
    assert out == f"a [X] b [X] c {AGE_RECIPIENT}"
    assert cns_secret_patterns.redact_secret_tokens("") == ("", 0)
    assert cns_secret_patterns.redact_secret_tokens(None) == ("", 0)


def test_diff_redaction_counts_age_identity_and_keeps_clean_text_unchanged() -> None:
    clean = "+ recipient " + AGE_RECIPIENT + "\n- unchanged line\n"
    out, n = cns_diff.redact_diff_text(clean)
    assert (out, n) == (clean, 0)
    out, n = cns_diff.redact_diff_text("+ key " + AGE_SECRET + "\n")
    assert n == 1
    assert cns_diff.REDACTED_SECRET_MARKER in out


def test_bearer_prose_not_redacted_by_shared_pass() -> None:
    prose = "Bearer token-based auth is described in docs/auth.md."
    out, n = cns_secret_patterns.redact_secret_tokens(prose)
    assert n == 0 and out == prose


# ---------------------------------------------------------------------------
# 2. ReDoS-safe AGE-PLUGIN regex (P2-1)
# ---------------------------------------------------------------------------


def test_age_plugin_regex_is_linear_on_repeated_prefix() -> None:
    hostile = "AGE-PLUGIN-" * (100 * 1024 // len("AGE-PLUGIN-") + 1)
    assert len(hostile) >= 100 * 1024
    pat = dict((label, p) for label, p in cns_secret_patterns.SECRET_PATTERNS)["age plugin identity"]
    start = time.perf_counter()
    assert pat.search(hostile) is None
    cns_secret_patterns.scan_secrets(hostile)
    cns_secret_patterns.redact_secrets(hostile)
    elapsed = time.perf_counter() - start
    assert elapsed < 0.2, f"AGE-PLUGIN scan took {elapsed:.3f}s on 100 KB adversarial input"


def test_age_plugin_regex_hostile_tail_with_long_name_segments() -> None:
    hostile = "AGE-PLUGIN-" + ("A" * 60 + "-") * 4000
    start = time.perf_counter()
    cns_secret_patterns.scan_secrets(hostile)
    assert time.perf_counter() - start < 0.2


@pytest.mark.parametrize(
    "identity",
    [
        AGE_PLUGIN,
        AGE_PLUGIN_MULTI,
        "AGE-" + "PLUGIN-SE-1" + _BECH[:12],
        "AGE-" + "PLUGIN-TPM.V2-1" + _BECH[:30],
        "AGE-" + "PLUGIN-A-B-C-D-1" + _BECH[:10],
    ],
)
def test_age_plugin_identities_still_detected(identity: str) -> None:
    kinds = {h["kind"] for h in cns_secret_patterns.scan_secrets(f"x {identity} y")}
    assert "age_plugin_identity" in kinds


@pytest.mark.parametrize(
    "benign",
    [
        "AGE-PLUGIN-YUBIKEY",  # no -1<data>
        "AGE-PLUGIN--1" + _BECH[:12],  # empty name
        "age-plugin-yubikey-1" + _bech_lower[:12],  # lower-case plugin binary name
        AGE_RECIPIENT,
    ],
)
def test_age_plugin_regex_negative_cases(benign: str) -> None:
    kinds = {h["kind"] for h in cns_secret_patterns.scan_secrets(benign)}
    assert "age_plugin_identity" not in kinds


# ---------------------------------------------------------------------------
# 3. audit-public truncation / shallow / partial clone fail-closed (P1-2 + P2-11)
# ---------------------------------------------------------------------------


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=check)


def _source_repo_with_historical_secret(tmp_path: Path) -> Path:
    src = tmp_path / "src_repo"
    src.mkdir()
    _git(src, "init", "-b", "main")
    _git(src, "config", "user.name", "Maintainer")
    _git(src, "config", "user.email", "maintainer@users.noreply.github.com")
    _git(src, "config", "commit.gpgsign", "false")
    _git(src, "config", "uploadpack.allowFilter", "true")
    _git(src, "config", "uploadpack.allowAnySHA1InWant", "true")
    token = "ghp" + "_" + "Q7w8E9r0T1y2U3i4O5p6A7s8D9f0"
    (src / "settings.txt").write_text(f"token={token}\n", encoding="utf-8")
    _git(src, "add", "settings.txt")
    _git(src, "commit", "-m", "add settings")
    (src / "settings.txt").unlink()
    _git(src, "add", "-A")
    _git(src, "commit", "-m", "remove settings")
    (src / "README.md").write_text("# Project\n\nPublic readme.\n", encoding="utf-8")
    _git(src, "add", "README.md")
    _git(src, "commit", "-m", "add readme")
    return src


def _clone(src: Path, dest: Path, *extra: str) -> Path:
    subprocess.run(
        ["git", "clone", "-q", *extra, src.resolve().as_uri(), str(dest)],
        capture_output=True,
        text=True,
        check=True,
    )
    return dest


def _codes(report: dict, sev: str) -> set[str]:
    return {f["code"] for f in report["findings"][sev]}


def test_full_clone_detects_historical_secret_and_is_not_flagged_shallow(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    full = _clone(src, tmp_path / "full")
    state = cns_publish_audit._detect_incomplete_clone(full)
    assert state["shallow"] is False and state["partial_clone"] is False
    report = cns_publish_audit.run_publish_audit(full, write_report=False, strict=True)
    assert "HISTORICAL_RAW_SECRET" in _codes(report, "P0")
    all_codes = _codes(report, "P0") | _codes(report, "P1") | _codes(report, "P2")
    assert not all_codes & {"SHALLOW_CLONE_HISTORY", "PARTIAL_CLONE_HISTORY", "HISTORY_ENUMERATION_FAILED"}
    assert report["ok"] is False


def test_shallow_clone_is_p1_blocker_under_strict(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    shallow = _clone(src, tmp_path / "shallow", "--depth", "1")
    assert cns_publish_audit._detect_incomplete_clone(shallow)["shallow"] is True
    report = cns_publish_audit.run_publish_audit(shallow, write_report=False, strict=True)
    # The removed secret lives beyond the shallow boundary, so the scan cannot see it ...
    assert "HISTORICAL_RAW_SECRET" not in _codes(report, "P0")
    # ... and the audit must therefore fail closed instead of passing.
    assert "SHALLOW_CLONE_HISTORY" in _codes(report, "P1")
    assert report["ok"] is False
    assert report["planes"]["plane2_git_history"]["shallow_clone"] is True
    assert report["warnings"] == []


def test_shallow_clone_is_p2_non_strict(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    shallow = _clone(src, tmp_path / "shallow", "--depth", "1")
    report = cns_publish_audit.run_publish_audit(shallow, write_report=False, strict=False)
    assert "SHALLOW_CLONE_HISTORY" in _codes(report, "P2")
    assert "SHALLOW_CLONE_HISTORY" not in _codes(report, "P1")


def test_shallow_clone_override_downgrades_to_p2_with_banner(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    shallow = _clone(src, tmp_path / "shallow", "--depth", "1")
    report = cns_publish_audit.run_publish_audit(
        shallow, write_report=False, strict=True, allow_truncated_history=True
    )
    assert "SHALLOW_CLONE_HISTORY" in _codes(report, "P2")
    assert "SHALLOW_CLONE_HISTORY" not in _codes(report, "P1")
    assert report["planes"]["plane2_git_history"]["truncation_overridden"] is True
    assert any("shallow clone" in w for w in report["warnings"])
    shallow_item = next(f for f in report["findings"]["P2"] if f["code"] == "SHALLOW_CLONE_HISTORY")
    assert "--allow-truncated-history" in shallow_item["summary"]

    md = cns_publish_audit._render_markdown_report({**report, "remediation_paths": report["remediation_paths"]})
    header = md.split("## P0", 1)[0]
    assert "`--allow-truncated-history` override in effect" in header
    assert "shallow clone" in header
    terminal = cns_publish_audit.format_publish_audit_report(report)
    assert "--allow-truncated-history in effect" in terminal


def test_markdown_header_has_no_override_banner_without_flag(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    full = _clone(src, tmp_path / "full")
    report = cns_publish_audit.run_publish_audit(full, write_report=False, strict=True)
    md = cns_publish_audit._render_markdown_report(report)
    assert "override in effect" not in md
    assert "`allow_truncated_history=False`" in md


def test_partial_clone_is_p1_blocker_under_strict(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    try:
        partial = _clone(src, tmp_path / "partial", "--filter=blob:none", "--no-checkout")
    except subprocess.CalledProcessError as exc:  # pragma: no cover - very old Git
        pytest.skip(f"git partial clone unsupported: {exc.stderr}")
    state = cns_publish_audit._detect_incomplete_clone(partial)
    if not state["partial_clone"]:  # pragma: no cover - server ignored filter
        pytest.skip("partial clone filter was not honored by this Git build")
    report = cns_publish_audit.run_publish_audit(partial, write_report=False, strict=True)
    assert "PARTIAL_CLONE_HISTORY" in _codes(report, "P1")
    assert report["ok"] is False
    relaxed = cns_publish_audit.run_publish_audit(
        partial, write_report=False, strict=True, allow_truncated_history=True
    )
    assert "PARTIAL_CLONE_HISTORY" in _codes(relaxed, "P2")
    assert any("partial clone" in w for w in relaxed["warnings"])


def _failing_revlist(real_run_git):
    def _fake(root, args, **kwargs):
        if args and args[0] == "rev-list":
            return subprocess.CompletedProcess(["git", *args], 128, b"", b"fatal: bad object deadbeef")
        return real_run_git(root, args, **kwargs)

    return _fake


def test_failed_revlist_is_reported_not_silently_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    monkeypatch.setattr(cns_publish_audit, "_run_git", _failing_revlist(cns_publish_audit._run_git))
    blobs, status = cns_publish_audit._collect_unique_git_blobs_with_status(src)
    assert blobs == []
    assert status["revlist_failed"] is True
    assert "bad object" in status["revlist_error"]

    strict = cns_publish_audit.run_publish_audit(src, write_report=False, strict=True)
    item = next(f for f in strict["findings"]["P1"] if f["code"] == "HISTORY_ENUMERATION_FAILED")
    assert "rev-list" in item["summary"]
    assert strict["ok"] is False
    assert strict["planes"]["plane2_git_history"]["history_enumeration_failed"] is True

    lenient = cns_publish_audit.run_publish_audit(src, write_report=False, strict=False)
    assert "HISTORY_ENUMERATION_FAILED" in _codes(lenient, "P2")

    overridden = cns_publish_audit.run_publish_audit(
        src, write_report=False, strict=True, allow_truncated_history=True
    )
    assert "HISTORY_ENUMERATION_FAILED" in _codes(overridden, "P2")
    assert any("enumeration failed" in w for w in overridden["warnings"])


def test_collect_unique_blobs_compat_wrapper_returns_list(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    blobs = cns_publish_audit._collect_unique_git_blobs(src)
    assert blobs and all(len(item) == 3 for item in blobs)


def _plane3(repo: Path, **kwargs):
    collector = cns_publish_audit._FindingCollector()
    result = cns_publish_audit._scan_plane3_git_metadata(
        repo,
        is_git=True,
        policy={"allowed_public_emails": []},
        configured_streams=[],
        collector=collector,
        max_commits=1,
        **kwargs,
    )
    return result, collector.findings


def test_commit_log_truncated_is_p1_under_strict(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    result, findings = _plane3(src, strict=True)
    assert result["commits_truncated"] is True
    assert "COMMIT_LOG_TRUNCATED" in {f["code"] for f in findings["P1"]}
    assert result["truncation_overridden"] is False


def test_commit_log_truncated_is_p2_non_strict_and_with_override(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    _result, findings = _plane3(src, strict=False)
    assert "COMMIT_LOG_TRUNCATED" in {f["code"] for f in findings["P2"]}
    result, findings = _plane3(src, strict=True, allow_truncated_history=True)
    item = next(f for f in findings["P2"] if f["code"] == "COMMIT_LOG_TRUNCATED")
    assert "--allow-truncated-history" in item["summary"]
    assert result["truncation_overridden"] is True
    assert "COMMIT_LOG_TRUNCATED" not in {f["code"] for f in findings["P1"]}


def test_commit_log_not_truncated_when_under_cap(tmp_path: Path) -> None:
    src = _source_repo_with_historical_secret(tmp_path)
    collector = cns_publish_audit._FindingCollector()
    result = cns_publish_audit._scan_plane3_git_metadata(
        src,
        is_git=True,
        policy={"allowed_public_emails": []},
        configured_streams=[],
        collector=collector,
        strict=True,
    )
    assert result["commits_truncated"] is False
    all_codes = {f["code"] for sev in ("P0", "P1", "P2") for f in collector.findings[sev]}
    assert "COMMIT_LOG_TRUNCATED" not in all_codes and "GIT_LOG_FAILED" not in all_codes


# ---------------------------------------------------------------------------
# 4. repo_scan_scope wrapping (P2-2)
# ---------------------------------------------------------------------------


def test_plane4_runs_inside_repo_scan_scope(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import cns_privacy

    seen: list[bool] = []
    real_impl = cns_publish_audit._scan_plane4_cross_boundary_impl

    def _spy(root, **kwargs):
        seen.append(cns_privacy._scan_cache() is not None)
        return real_impl(root, **kwargs)

    monkeypatch.setattr(cns_publish_audit, "_scan_plane4_cross_boundary_impl", _spy)
    src = _source_repo_with_historical_secret(tmp_path)
    cns_publish_audit.run_publish_audit(src, write_report=False)
    assert seen == [True]
    assert cns_privacy._scan_cache() is None


def test_security_priv06_line_scan_wrapped_in_scan_scope() -> None:
    text = (FRAMEWORK / "cns_security.py").read_text(encoding="utf-8")
    idx = text.index("with cns_privacy.repo_scan_scope():")
    window = text[idx : idx + 900]
    assert "check_priv06_references(rr_resolved, body=line)" in window
    assert "check_priv06_references(rr_resolved, body=whole_safe)" in window


# ---------------------------------------------------------------------------
# 5. Trusted ssh-keygen: real target, pkg label, community reuse (P2-5)
# ---------------------------------------------------------------------------


def _make_exe(path: Path, body: str = "exit 0", mode: int = 0o755) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(mode)
    return path


def test_resolver_returns_validated_real_target_not_symlink(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sys_root = (tmp_path / "sysroot").resolve()
    bin_dir = sys_root / "bin"
    bin_dir.mkdir(parents=True)
    real = _make_exe(sys_root / "libexec" / "ssh-keygen")
    (bin_dir / "ssh-keygen").symlink_to(real)
    for d in (sys_root, bin_dir, real.parent):
        d.chmod(0o755)
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_DIRS", (str(bin_dir),))
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_ROOTS", (str(sys_root),))
    got = cns_trust._resolve_trusted_ssh_keygen()
    assert got == str(real.resolve())
    assert not Path(got).is_symlink()


def test_manifest_sig_failure_message_uses_package_label() -> None:
    text = (FRAMEWORK / "cns_trust.py").read_text(encoding="utf-8")
    assert '"eos/CNS_MANIFEST.json.sig failed SSH' not in text
    assert "{pkg_label}/{MANIFEST_SIG_FILENAME} failed SSH cryptographic signature verification" in text


def _fake_ed25519_pub() -> str:
    key_type = b"ssh-ed25519"
    blob = len(key_type).to_bytes(4, "big") + key_type + (32).to_bytes(4, "big") + bytes(range(32))
    return "ssh-ed25519 " + base64.b64encode(blob).decode("ascii") + " test@example"


def test_community_pop_never_uses_ambient_path_ssh_keygen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ambient = tmp_path / "ambient"
    marker = tmp_path / "ambient_ran"
    _make_exe(ambient / "ssh-keygen", body=f'touch "{marker}"\nexit 0')
    monkeypatch.setenv("PATH", f"{ambient}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setattr(cns_community, "_inspect_sshsig_armored", lambda *a, **k: b"sig")

    def _untrusted(**_kwargs):
        raise cns_trust.UntrustedExecutableError("no trusted ssh-keygen (test)")

    monkeypatch.setattr(cns_trust, "_resolve_trusted_ssh_keygen", _untrusted)
    with pytest.raises(cns_community.CommunityAuthError, match="No trusted ssh-keygen"):
        cns_community.verify_ssh_proof_of_possession(
            "challenge", _fake_ed25519_pub(), "armored-sig", principal="octocat"
        )
    assert not marker.exists()


def test_community_pop_uses_trusted_resolver_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = tmp_path / "trusted_calls"
    trusted = _make_exe(tmp_path / "trusted" / "ssh-keygen", body=f'echo "$@" >> "{calls}"\nexit 0')
    monkeypatch.setattr(cns_community, "_inspect_sshsig_armored", lambda *a, **k: b"sig")
    monkeypatch.setattr(cns_trust, "_resolve_trusted_ssh_keygen", lambda **_k: str(trusted))
    result = cns_community.verify_ssh_proof_of_possession(
        "challenge", _fake_ed25519_pub(), "armored-sig", principal="octocat"
    )
    assert result["verified"] is True and result["method"] == "ssh-keygen"
    assert "-Y verify" in calls.read_text(encoding="utf-8")


def test_community_module_no_longer_calls_shutil_which_for_ssh_keygen() -> None:
    text = (FRAMEWORK / "cns_community.py").read_text(encoding="utf-8")
    assert 'shutil.which("ssh-keygen")' not in text
    assert "_resolve_trusted_ssh_keygen()" in text


# ---------------------------------------------------------------------------
# 6. Hardcoded CNS_VERSION fallback ratchet bypasses (P2-6)
# ---------------------------------------------------------------------------


def _scan(tmp_path: Path, files: dict[str, str]) -> list[str]:
    repo = tmp_path / "ratchet_repo"
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    (repo / "framework").mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    invariants.check_no_hardcoded_cns_version_fallbacks(errors, repo_root=repo)
    return errors


@pytest.mark.parametrize(
    "snippet",
    [
        'CNS_VERSION, SCHEMA = "2.5.0", 1\n',
        '(SCHEMA, (CNS_VERSION, X)) = (1, ("2.4.9", 2))\n',
        'CNS_VERSION, *rest = pick() or ("2.5.0", 1)\n',
        'CNS_VERSION = os.environ.get("CNS_VERSION", "2.5.0")\n',
        'v = os.environ.get("CNS_VERSION", "2.5.0")\n',
        'v = os.getenv("EOS_VERSION", "1.10.4")\n',
        'v = os.environ.get("CNS_VERSION", default="2.5.0")\n',
        'globals()["CNS_VERSION"] = "2.5.0"\n',
        'os.environ["CNS_VERSION"] = "2.5.0"\n',
        'def banner(CNS_VERSION="2.5.0"):\n    return CNS_VERSION\n',
        'def banner(*, _CNS_VERSION="2.5.0"):\n    return _CNS_VERSION\n',
    ],
)
def test_version_ratchet_catches_bypass_forms(tmp_path: Path, snippet: str) -> None:
    errors = _scan(tmp_path, {"framework/cns_sample.py": "import os\n" + snippet})
    assert errors, f"ratchet missed: {snippet!r}"
    assert all("Hardcoded version fallback violation" in e for e in errors)
    assert all("cns_sample.py" in e for e in errors)


@pytest.mark.parametrize(
    "rel",
    [
        "framework/epic_plugins/sample_plugin.py",
        "modules/ops/helper.py",
        "modules/lean/nested/deep.py",
    ],
)
def test_version_ratchet_scans_plugins_and_modules(tmp_path: Path, rel: str) -> None:
    errors = _scan(tmp_path, {rel: 'try:\n    from cns_version import CNS_VERSION\nexcept ImportError:\n    CNS_VERSION = "2.5.0"\n'})
    assert len(errors) == 1
    assert rel in errors[0]


@pytest.mark.parametrize(
    "snippet",
    [
        'CNS_VERSION, SCHEMA = SRC_VERSION, "1.0.0"\n',
        'v = os.environ.get("CNS_VERSION", "0.0.0-unknown")\n',
        'v = os.environ.get("OTHER_VERSION", "1.2.3")\n',
        'os.environ.pop("CNS_VERSION", None)\n',
        'def banner(schema="1.0.0", CNS_VERSION=None):\n    return schema\n',
        'cfg = {"schema": "1.0.0"}\n',
    ],
)
def test_version_ratchet_allows_benign_forms(tmp_path: Path, snippet: str) -> None:
    assert _scan(tmp_path, {"framework/cns_ok.py": "import os\n" + snippet}) == []


def test_version_ratchet_ignores_pycache_and_live_tree_is_clean(tmp_path: Path) -> None:
    errors = _scan(tmp_path, {"modules/ops/__pycache__/junk.py": 'CNS_VERSION = "2.5.0"\n'})
    assert errors == []
    live: list[str] = []
    invariants.check_no_hardcoded_cns_version_fallbacks(live)
    assert live == []


# ---------------------------------------------------------------------------
# v2.5.2 hygiene: newline-safe history enumeration, current brand in remediation, JS version fallback
# ---------------------------------------------------------------------------


def test_history_enumeration_is_newline_safe(tmp_path: Path) -> None:
    repo = tmp_path / "nl_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Maintainer")
    _git(repo, "config", "user.email", "maintainer@users.noreply.github.com")
    _git(repo, "config", "commit.gpgsign", "false")
    weird = repo / "docs" / "evil\nname.txt"
    weird.parent.mkdir(parents=True)
    weird.write_text("plain public text\n", encoding="utf-8")
    _git(repo, "add", "--", "docs/evil\nname.txt")
    _git(repo, "commit", "-m", "weird path")

    blobs, status = cns_publish_audit._collect_unique_git_blobs_with_status(repo)
    assert status["revlist_failed"] is False
    assert status["batch_check_failed_shas"] == 0, "continuation lines must not be misread as missing objects"
    assert any("docs/evil\nname.txt" in paths for _sha, paths, _size in blobs)

    report = cns_publish_audit.run_publish_audit(repo, write_report=False, strict=True)
    all_codes = _codes(report, "P0") | _codes(report, "P1") | _codes(report, "P2")
    assert not all_codes & {"HISTORY_ENUMERATION_FAILED", "HISTORY_BATCH_SCAN_FAILED", "UNSCANNED_HISTORY_BLOBS"}


def test_publish_audit_user_facing_text_uses_current_cli_brand() -> None:
    src = (FRAMEWORK / "cns_publish_audit.py").read_text(encoding="utf-8")
    for legacy in ("`eos audit-public", "`eos privacy", "`eos state`", '"eos --repo', "AUTO-EXECUTED BY EOS", "EOS evidence hash"):
        assert legacy not in src, legacy


def test_dashboard_js_has_no_hardcoded_semver_fallback() -> None:
    import re

    js = (FRAMEWORK / "site_assets" / "app.js").read_text(encoding="utf-8")
    stale = re.findall(r"\|\|\s*[\"']v?\d+\.\d+\.\d+[\"']", js)
    assert stale == [], f"hardcoded version fallbacks in app.js: {stale}"
    assert '"0.0.0-unknown"' in js


def test_local_home_path_pattern_exempts_shared_linuxbrew_prefix_only() -> None:
    pat = cns_secret_patterns.LOCAL_HOME_PATH_PATTERN
    assert pat.search("/home/linuxbrew/.linuxbrew/bin/ssh-keygen") is None
    assert pat.search("/home/alice/.ssh/id_ed25519")
    assert pat.search("/home/linuxbrewer/notes.txt")
    assert pat.search("/Users/bob/dev/repo")
