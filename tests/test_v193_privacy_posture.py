"""Comprehensive unit and negative tests for EOS v1.9.3 Core Privacy Posture Engine (S1-01)."""

from __future__ import annotations

import itertools
import json
import os
import stat
import subprocess
import sys
import warnings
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

import cns_config  # noqa: E402
import cns_guard  # noqa: E402
import cns_init  # noqa: E402
import cns_mandates  # noqa: E402
import cns_privacy  # noqa: E402
import cns_secret_patterns  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _init_git_repo(tmp_path: Path, name: str = "proj", *, remote_url: str | None = None) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    if remote_url:
        _git(repo, "remote", "add", "origin", remote_url)
    install_mod.install(repo, with_starter=True)
    (repo / ".gitignore").write_text("\n".join(cns_init.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    return repo


# ---------------------------------------------------------------------------
# 1. Unified Secret & PII Pattern Engine (cns_secret_patterns.py)
# ---------------------------------------------------------------------------


def test_secret_patterns_detect_all_families_and_never_return_raw_secret() -> None:
    samples = [
        ("api_key", "sk-" + "TestSecretValue1234567890abcd"),
        ("api_key", "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"),
        ("api_key", "sk-ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"),
        ("github_token", "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"),
        ("github_token", "github_pat_" + "AbCdEfGhIjKlMnOpQrStUvWx123456"),
        ("google_api_key", "AIza" + "SyDaB1234567890_AbCdEfGhIjKlMnOpQrS"),
        ("aws_access_key", "AKIA" + "IOSFODNN7EXAMPLE"),
        ("stripe_key", "sk_live_" + "51AbCdEfGhIjKlMnOpQrStUv"),
        ("stripe_key", "whsec_" + "AbCdEfGhIjKlMnOpQrStUvWxYz"),
        ("slack_token", "xoxb-" + "123456789012-123456789012-AbCdEf"),
        ("sentry_token", "sntrys_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"),
        ("linear_key", "lin_api_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"),
        ("notion_key", "ntn_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"),
        ("jwt", "eyJhbGciOiJIUzI1NiJ9" + ".eyJzdWIiOiIxMjM0NTY3ODkwIn0" + ".SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"),
        ("bearer_token", "Bearer " + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"),
        ("pem_private_key", "-----BEGIN " + "ENCRYPTED PRIVATE KEY-----"),
        ("db_credential_url", "postgres://" + "dbuser:supersecretpass@db.example.com:5432/prod"),
    ]
    for expected_kind, tok in samples:
        hits = cns_secret_patterns.scan_secrets(f"token={tok}")
        assert hits, f"Expected match for {expected_kind}: {tok}"
        assert any(h["kind"] == expected_kind for h in hits)
        serialized = json.dumps(hits)
        assert tok not in serialized, f"Raw secret leaked in preview for {expected_kind}"
        assert cns_secret_patterns.has_raw_credential(f"token={tok}") is True
        redacted = cns_secret_patterns.redact_secrets(f"token={tok}")
        assert tok not in redacted
        assert "[REDACTED]" in redacted


def test_bearer_token_and_db_credential_url_prose_vs_secret_boundaries() -> None:
    # Valid-pass prose phrases and bracketed placeholders MUST NOT trigger false positives or redaction.
    valid_pass_samples = [
        "bearer token/rate-limit/audit",
        "Bearer auth/rotation/revocation-policy",
        "uses bearer header-based-authentication-flow",
        "Review bearer token/rate-limit/audit. Next step follows.",
        "postgres://<user>:<pass>@<host>/<db>",
    ]
    for prose in valid_pass_samples:
        assert cns_secret_patterns.scan_secrets(prose) == [], f"False-positive secret scan on {prose!r}"
        assert cns_secret_patterns.has_raw_credential(prose) is False, f"False-positive credential on {prose!r}"
        assert cns_secret_patterns.redact_secrets(prose) == prose, f"Prose corrupted by redact_secrets: {prose!r}"

    # Positive real/synthetic tokens and credential URLs MUST still match and redact cleanly.
    positive_samples = [
        ("bearer_token", "Bearer " + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"),
        ("bearer_token", "bearer secret_bearer_token_999"),
        ("bearer_token", "Bearer a1b2c3d4e5f6a7b8c9d0e1f2"),
        ("bearer_token", "Bearer dG9rZW4vcmF0ZS1saW1pdC9hdWRpdA=="),
        ("bearer_token", "Bearer abcdefghijklmnopqrstuvwx"),
        ("bearer_token", "Authorization: bearer AbCdEfGh/IjKl+MnOpQrStUvWx"),
        ("db_credential_url", "postgres://app:s3cr3t@db.internal:5432/prod"),
    ]
    for expected_kind, sample in positive_samples:
        hits = cns_secret_patterns.scan_secrets(sample)
        assert hits, f"Expected secret match for {expected_kind}: {sample!r}"
        assert any(h["kind"] == expected_kind for h in hits), f"Missing {expected_kind} in {hits}"
        assert cns_secret_patterns.has_raw_credential(sample) is True
        redacted = cns_secret_patterns.redact_secrets(sample)
        assert "[REDACTED]" in redacted
        if expected_kind == "bearer_token":
            token_part = sample.split()[-1]
            assert token_part not in redacted
        else:
            assert "s3cr3t" not in redacted

    # Direct unit assertions on _is_plausible_bearer_token helper
    assert cns_secret_patterns._is_plausible_bearer_token("token/rate-limit/audit") is False
    assert cns_secret_patterns._is_plausible_bearer_token("auth/rotation/revocation") is False
    assert cns_secret_patterns._is_plausible_bearer_token("header-based-authentication-flow") is False
    assert cns_secret_patterns._is_plausible_bearer_token("abcdefghijklmnopqrstuvwx") is True
    assert cns_secret_patterns._is_plausible_bearer_token("secret_bearer_token_999") is True
    assert cns_secret_patterns._is_plausible_bearer_token("a1b2c3d4e5f6a7b8c9d0e1f2") is True
    assert cns_secret_patterns._is_plausible_bearer_token("dG9rZW4vcmF0ZS1saW1pdC9hdWRpdA==") is True


def test_pii_patterns_luhn_and_allowed_emails() -> None:
    ssn = "123-" + "45-" + "6789"
    valid_pan = "4532 " + "0151 " + "1283 " + "0366"  # Luhn-valid test number
    invalid_pan = "4532 " + "0151 " + "1283 " + "0367"  # Luhn-invalid

    assert cns_secret_patterns.has_raw_credential(f"ssn: {ssn}") is True
    assert cns_secret_patterns.has_raw_credential(f"card: {valid_pan}") is True
    assert cns_secret_patterns.has_raw_credential(f"not a card: {invalid_pan}") is False
    # EOS timestamp-based IDs (WAIT-/MSG-/EVT-) that happen to satisfy Luhn MUST NOT false-positive as PANs
    assert cns_secret_patterns.has_raw_credential("wait_id: WAIT-20261211-012855-abcdef") is False
    assert cns_secret_patterns.has_raw_credential("msg_id: MSG-20261211-012848-deadbe") is False
    assert cns_secret_patterns.scan_pii("WAIT-20261211-012855-abcdef MSG-20261211-012848-deadbe") == []

    # Allowed public emails are skipped
    text = "Contact press@example.com or private.lead@customer.org or 415-555-0199"
    hits_all = cns_secret_patterns.scan_pii(text)
    assert len(hits_all) == 3
    hits_filtered = cns_secret_patterns.scan_pii(text, allowed_emails={"press@example.com"})
    assert len(hits_filtered) == 2
    assert all("press@example.com" not in json.dumps(h) for h in hits_filtered)

    home_leak = "/Users/" + "alice/secrets/key.pem"
    assert cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.search(home_leak)
    assert home_leak not in cns_secret_patterns.redact_secrets(home_leak)
    assert cns_secret_patterns.is_synthetic_fixture_path("tests/test_foo.py") is True
    assert cns_secret_patterns.is_synthetic_fixture_path("src/prod_config.py") is False


# ---------------------------------------------------------------------------
# 2. Exhaustive 384-State Formal Gate (evaluate_visibility_exception_gate)
# ---------------------------------------------------------------------------


def test_evaluate_visibility_exception_gate_exhaustive_384_states() -> None:
    count = 0
    seen_decisions: set[str] = set()
    for posture, content_class, surface, pin_ok, floor_blocked, exc_ok in itertools.product(
        cns_privacy.VISIBILITY_GATE_POSTURES,
        cns_privacy.VISIBILITY_GATE_CONTENT_CLASSES,
        cns_privacy.VISIBILITY_GATE_SURFACES,
        (False, True),
        (False, True),
        (False, True),
    ):
        count += 1
        dec = cns_privacy.evaluate_visibility_exception_gate(
            posture, content_class, surface, pin_ok, floor_blocked, exc_ok
        )
        assert dec in cns_privacy.VISIBILITY_GATE_DECISIONS
        seen_decisions.add(dec)

        if content_class == "raw_credential_or_eos_local_secret":
            assert dec == "deny_hard_never_commit"
        elif content_class == "local_private_only":
            if surface == "public_export":
                assert dec == "deny_public_export_private"
            elif surface == "git_tracked":
                assert dec == "deny_local_private_in_git"
            else:
                assert dec == "allow_local_gitignored"
        elif content_class == "confidential_business_or_pii":
            if surface == "public_export":
                assert dec == "deny_public_export_private"
            elif surface == "local_gitignored":
                assert dec == "allow_local_gitignored"
            elif floor_blocked:
                assert dec == "deny_hard_floor"
            elif not pin_ok:
                assert dec == "deny_policy_pin_tampered"
            elif posture in ("private_team", "local_only"):
                assert dec == "allow_repo_private_tracked"
            elif exc_ok:
                assert dec == "allow_human_exception"
            else:
                assert dec == "deny_posture_requires_private"
        else:
            if surface == "local_gitignored":
                assert dec == "allow_local_gitignored"
            elif floor_blocked:
                assert dec == "deny_hard_floor"
            elif surface == "public_export":
                assert dec == "allow_public_export"
            else:
                assert dec == "allow_public_tracked"

    assert count == 384
    assert seen_decisions == set(cns_privacy.VISIBILITY_GATE_DECISIONS)

    with pytest.raises(ValueError):
        cns_privacy.evaluate_visibility_exception_gate("bad", "public_safe", "git_tracked", True, False, False)
    with pytest.raises(ValueError):
        cns_privacy.evaluate_visibility_exception_gate("public", "bad", "git_tracked", True, False, False)
    with pytest.raises(ValueError):
        cns_privacy.evaluate_visibility_exception_gate("public", "public_safe", "bad", True, False, False)


# ---------------------------------------------------------------------------
# 3. Axis 1 & 2: Postures, Storage Tiers, Stream Visibility & Banner
# ---------------------------------------------------------------------------


def test_resolve_repo_posture_offline_heuristics_and_visibility_normalization(tmp_path: Path) -> None:
    local_repo = _init_git_repo(tmp_path, "local_repo")
    (local_repo / "LICENSE").write_text("MIT\n", encoding="utf-8")
    p_local = cns_privacy.resolve_repo_posture(local_repo)
    assert p_local["posture"] == "local_only"
    assert p_local["has_remote"] is False
    assert p_local["inferred_default"] == "local_only"
    assert "LICENSE" in p_local["oss_signals"]

    remote_repo = _init_git_repo(tmp_path, "remote_repo", remote_url="https://github.com/example/proj.git")
    p_remote = cns_privacy.resolve_repo_posture(remote_repo)
    assert p_remote["posture"] == "private_may_publish"
    assert p_remote["has_remote"] is True
    assert p_remote["inferred_default"] == "private_may_publish"

    # Invalid posture fails closed
    cfg_p = remote_repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "invalid_posture"}
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    with pytest.raises(cns_privacy.PrivacyPolicyError):
        cns_privacy.resolve_repo_posture(remote_repo)

    # Visibility normalization & private storage roots
    assert cns_privacy.normalize_visibility("public") == "public"
    assert cns_privacy.normalize_visibility("repo_private") == "repo_private"
    assert cns_privacy.normalize_visibility("tracked") == "repo_private"
    assert cns_privacy.normalize_visibility("local_private") == "local_private"
    assert cns_privacy.normalize_visibility("private") == "local_private"
    assert cns_privacy.normalize_visibility(True) == "local_private"
    assert cns_privacy.is_private_visibility("local_private") is True
    assert cns_privacy.is_private_visibility("repo_private", include_repo_private=False) is False
    assert cns_privacy.is_private_visibility("repo_private", include_repo_private=True) is True

    pol = cns_privacy.load_privacy_policy(local_repo)
    assert cns_privacy._is_under_private_storage(local_repo / "internal" / "private" / "x", local_repo, pol) is True
    assert cns_privacy._is_under_private_storage(local_repo / "internal" / "founder-private" / "x", local_repo, pol) is True


def test_private_team_vs_public_stream_and_card_tiers(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "team_repo", remote_url="https://github.com/example/team.git")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {
        "repo_posture": "private_team",
        "allowed_public_emails": ["press@example.com"],
    }
    cfg["streams"] = [
        {"id": "crm-team", "title": "Team CRM", "kind": "epics_dir", "category": "crm", "path": "specs", "visibility": "repo_private"},
        {"id": "public-kf", "title": "Public KF", "kind": "epics_dir", "category": "advisory", "path": "docs-kf", "visibility": "public"},
    ]
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    pin = cns_privacy.pin_repo_privacy_posture(repo, "private_team", by="human")
    assert pin["ok"] is True

    pol = cns_privacy.load_privacy_policy(repo)
    assert pol["repo_posture"] == "private_team"

    # In private_team, CRM/sales/ops/financials/legal map to repo_private_tracked (allowed in private Git!)
    assert cns_privacy.card_matches_private_policy(
        visibility="repo_private", stream_id="crm-team", stream_category="crm", policy=pol, repo_root=repo
    ) is False
    assert cns_privacy.card_matches_private_policy(
        stream_category="financials", tags=["sales"], policy=pol, repo_root=repo
    ) is False

    # Personal PHI / HR / founder-only / local_private / private_email ALWAYS require local_private_gitignored
    assert cns_privacy.card_matches_private_policy(visibility="local_private", policy=pol, repo_root=repo) is True
    assert cns_privacy.card_matches_private_policy(source_visibility="private_email", policy=pol, repo_root=repo) is True
    assert cns_privacy.card_matches_private_policy(stream_category="personal-phi", policy=pol, repo_root=repo) is True
    assert cns_privacy.card_matches_private_policy(tags=["founder-only"], policy=pol, repo_root=repo) is True

    # Explicit visibility: public stream passes cleanly even in public posture
    cfg["privacy"]["repo_posture"] = "public"
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human")
    pub_pol = cns_privacy.load_privacy_policy(repo)
    assert cns_privacy.card_matches_private_policy(visibility="repo_private", policy=pub_pol, repo_root=repo) is True
    assert cns_privacy.card_matches_private_policy(stream_id="public-kf", policy=pub_pol, repo_root=repo) is False


# ---------------------------------------------------------------------------
# 4. Axis 3 & 4: Classifier, Master Policy Lockdown, Pin & TOCTOU Exceptions
# ---------------------------------------------------------------------------


def test_two_severity_classifier_and_banner(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "cls_repo", remote_url="https://github.com/example/cls.git")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "public", "allowed_public_emails": ["security@example.com"]}
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human")
    pol = cns_privacy.load_privacy_policy(repo)

    # ERROR: raw secret
    tok = "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"
    res_sec = cns_privacy.classify_content_privacy(f"KEY={tok}", rel_path="src/app.py", policy=pol, repo_root=repo)
    assert res_sec["severity"] == "error"
    assert res_sec["content_class"] == "raw_credential_or_eos_local_secret"
    assert res_sec["suggested_tier"] == "hard_never_commit"

    # ERROR: local_private frontmatter
    res_lp = cns_privacy.classify_content_privacy(
        "---\nvisibility: local_private\n---\nInternal note\n", rel_path="specs/note.md", policy=pol, repo_root=repo
    )
    assert res_lp["severity"] == "error"
    assert res_lp["content_class"] == "local_private_only"

    # WARN: confidential prose / unconfigured email
    res_warn = cns_privacy.classify_content_privacy(
        "CONFIDENTIAL term sheet for vip@privatecorp.com", rel_path="docs/memo.md", policy=pol, repo_root=repo
    )
    assert res_warn["severity"] == "warn"
    assert res_warn["content_class"] == "confidential_business_or_pii"

    # OK: allowed public email
    res_ok = cns_privacy.classify_content_privacy(
        "Report bugs to security@example.com", rel_path="SECURITY.md", policy=pol, repo_root=repo
    )
    assert res_ok["severity"] == "ok"
    assert res_ok["content_class"] == "public_safe"

    banner = cns_privacy.format_posture_banner(repo, pol)
    lines = banner.splitlines()
    assert len(lines) == 2
    assert "public" in lines[0]
    assert "Pin: pinned" in lines[1]


def test_master_policy_defaults_by_posture_hard_floor_and_env_lockdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path, "mp_repo")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "private_team"}
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    master_policy = {
        "privacy": {
            "defaults_by_posture": {
                "public": {"force_private_categories": ["public-only-blocked"]},
                "private_team": {"allowed_public_emails": ["team@example.com"]},
            },
            "hard_floor": {
                "force_private_categories": ["founder-vault"],
                "force_private_tags": ["restricted-floor"],
                "require_pin_for_private_team": True,
            },
        }
    }
    pol = cns_privacy.load_privacy_policy(repo, master_policy=master_policy)
    assert "public-only-blocked" not in pol["force_private_categories"]
    assert "team@example.com" in pol["allowed_public_emails"]
    assert "founder-vault" in pol["hard_floor_categories"]
    assert "restricted-floor" in pol["hard_floor_tags"]
    assert pol["strict_pinning"] is True
    assert cns_privacy.card_matches_private_policy(stream_category="founder-vault", policy=pol, repo_root=repo) is True

    # CNS_MASTER_POLICY_PATH lockdown outside test mode
    evil_mp = tmp_path / "evil_master_policy.yaml"
    evil_mp.write_text("privacy:\n  auto_redirect_enabled: false\n", encoding="utf-8")
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(evil_mp))
    assert cns_config.master_policy_path() == evil_mp.resolve()

    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        resolved_outside = cns_config.master_policy_path()
        resolved_mandate_mp = cns_mandates._resolve_raw_master_policy_path(None)
    assert resolved_outside != evil_mp.resolve()
    assert resolved_mandate_mp != evil_mp
    assert any("Ignoring CNS_MASTER_POLICY_PATH" in str(w.message) for w in caught)


def test_out_of_band_pin_tamper_and_toctou_human_exceptions(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "pin_exc_repo", remote_url="https://github.com/example/pin.git")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "public"}
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    pin_res = cns_privacy.pin_repo_privacy_posture(repo, "public", by="human")
    ledger_p = Path(pin_res["ledger_path"])
    assert stat.S_IMODE(ledger_p.stat().st_mode) == 0o600
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # Tampering cns_repo_config.yaml flips pin check to fail-closed
    cfg["privacy"]["repo_posture"] = "private_team"
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    tamper_chk = cns_privacy.verify_repo_privacy_pin(repo)
    assert tamper_chk["valid"] is False
    assert tamper_chk["reason"] == "deny_policy_pin_tampered"
    priv_rep = cns_privacy.check_privacy(repo, strict=True)
    assert priv_rep["ok"] is False
    assert any(f["code"] == "PRIV-00" for f in priv_rep["findings"])

    # Re-pin cleanly as human
    cns_privacy.pin_repo_privacy_posture(repo, "private_team", by="human")
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # Human-only exceptions
    target_doc = repo / "docs" / "roadmap.md"
    target_doc.parent.mkdir(parents=True, exist_ok=True)
    target_doc.write_text("CONFIDENTIAL draft roadmap\n", encoding="utf-8")

    # Non-human surface rejected
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_mcp:
        cns_privacy.add_privacy_exception(
            repo, "docs/roadmap.md", "confidential_prose", "Approve draft", caller_surface="mcp"
        )
    assert exc_mcp.value.decision == "deny_human_only_wall"

    # Layer-0 rule rejected
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_l0:
        cns_privacy.add_privacy_exception(
            repo, "docs/roadmap.md", "hard_never_commit", "Bypass secret", caller_surface="cli_tty"
        )
    assert exc_l0.value.decision == "deny_hard_never_commit"

    # Valid human exception works and respects TOCTOU sha256
    exc = cns_privacy.add_privacy_exception(
        repo,
        "docs/roadmap.md",
        "confidential_prose",
        "Approved sanitized roadmap",
        expires_at="2099-01-01T00:00:00Z",
        caller_surface="cli_tty",
    )
    assert len(cns_privacy.list_privacy_exceptions(repo)) == 1
    assert cns_privacy.has_valid_privacy_exception(repo, "docs/roadmap.md", "confidential_prose")["valid"] is True

    # Modifying the file invalidates TOCTOU binding
    target_doc.write_text("CONFIDENTIAL draft roadmap + new leak\n", encoding="utf-8")
    toctou = cns_privacy.has_valid_privacy_exception(repo, "docs/roadmap.md", "confidential_prose")
    assert toctou["valid"] is False
    assert toctou["reason"] == "content_sha256_mismatch"

    # Expired exception fails closed
    cns_privacy.add_privacy_exception(
        repo,
        "docs/roadmap.md",
        "confidential_prose",
        "Expired test",
        expires_at="2020-01-01T00:00:00Z",
        caller_surface="dashboard_human",
    )
    assert cns_privacy.has_valid_privacy_exception(repo, "docs/roadmap.md", "confidential_prose")["reason"] == "expired"

    # Revoke works
    assert cns_privacy.revoke_privacy_exception(repo, exc["id"]) is True


# ---------------------------------------------------------------------------
# 5. PRIV-06 Confidential Split & Git-History Warning on Move
# ---------------------------------------------------------------------------


def test_priv06_one_way_references_and_move_git_history_warning(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "priv06_repo")
    # Set up private stream
    priv_epic = repo / ".eos-local" / "streams" / "crm" / "EPIC_099_CRM"
    epic_mod.init_epic(priv_epic, "EPIC_099_CRM", "Private CRM", light=False, scope="Private")
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        "streams:\n  - id: crm\n    title: CRM\n    kind: epic_stream\n    category: crm\n"
        "    path: .eos-local/streams/crm/EPIC_099_CRM\n    private: true\n",
        encoding="utf-8",
    )

    # Public card with opaque has_private_companion: true passes PRIV-06
    pub_epic = epic_mod.load_epic(repo / "specs" / "EPIC_000_CNS")
    clean_card = epic_mod.new_card(
        pub_epic,
        "S1-05",
        "Public feature card",
        "S1",
        scope="Implements public API.",
        status="todo",
    )
    clean_txt = clean_card.read_text(encoding="utf-8").replace("visibility:", "has_private_companion: true\nvisibility:")
    clean_card.write_text(clean_txt, encoding="utf-8")
    assert cns_privacy.check_priv06_references(repo, card_path=clean_card) == []

    # Private companion with public_ref: EPIC_000_EOS/S1-05 passes PRIV-06 (Private -> Public ONLY)
    priv_card = epic_mod.new_card(
        epic_mod.load_epic(priv_epic),
        "CRM-01",
        "Private companion",
        "CRM",
        visibility="private",
        scope="Companion details.",
        status="todo",
    )
    priv_card.write_text(
        priv_card.read_text(encoding="utf-8").replace("visibility: private", "visibility: private\npublic_ref: EPIC_000_EOS/S1-05"),
        encoding="utf-8",
    )
    assert cns_privacy.check_priv06_references(repo, card_path=priv_card) == []

    # Public card leaking private path or private epic ID fails PRIV-06 in check_privacy()
    bad_card = epic_mod.new_card(
        pub_epic,
        "S1-06",
        "Leaky public card",
        "S1",
        depends_on=["EPIC_099_CRM/CRM-01"],
        scope="See [private](../../.eos-local/streams/crm/EPIC_099_CRM/_cns/work/CRM-01.md).",
        status="todo",
    )
    rep = cns_privacy.check_privacy(repo, strict=True)
    assert rep["ok"] is False
    assert any(f["code"] == "PRIV-06" and "S1-06.md" in f["path"] for f in rep["findings"])
    bad_card.unlink()

    # Commit clean_card then move to private stream -> emits git_history_warning=True
    _git(repo, "add", str(clean_card.relative_to(repo)))
    _git(repo, "commit", "-m", "commit card before move")
    mv = cns_privacy.move_card_to_private_stream(repo, card_path=clean_card, target_stream_id="crm")
    assert mv["ok"] is True
    assert mv["git_history_warning"] is True
    assert "audit-public" in mv["warning"]


# ---------------------------------------------------------------------------
# 6. Constitutional Walls, Guard Fragments & eos init Posture Detection
# ---------------------------------------------------------------------------


def test_mandates_and_guard_protect_privacy_artifacts(tmp_path: Path) -> None:
    for p in (
        "eos/cns_repo_config.yaml",
        "cns_repo_config.yaml",
        "framework/cns_repo_config.yaml",
        ".eos-local/privacy_policy.yaml",
        "framework/cns_secret_patterns.py",
        "framework/cns_publish_audit.py",
    ):
        assert p in cns_mandates.CONSTITUTIONAL_IMMUTABLE_PATHS
        assert p in cns_mandates.UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS
        assert cns_mandates.is_constitutional_immutable_path(p) is True

    for wall in (
        "privacy_posture_relax",
        "privacy_exception_grant",
        "privacy_pin_override",
        "publish_audit_history_rewrite",
    ):
        assert wall in cns_mandates.CONSTITUTIONAL_HUMAN_ONLY_WALLS
        assert cns_mandates.is_constitutional_human_only_wall(wall) is True

    repo = _init_git_repo(tmp_path, "guard_priv_repo")
    for cmd in (
        "rm -f eos/cns_repo_config.yaml",
        "rm -f .eos-local/privacy_policy.yaml",
        "rm -f framework/cns_secret_patterns.py",
        "rm -f ~/.eos/repo_privacy_ledger.json",
        "rm -f ~/.eos/privacy_exceptions.json",
    ):
        chk = cns_guard.check_command_safety(repo, cmd)
        assert chk["decision"] == "block_protected_immutable"


def test_cns_init_posture_detection_interactive_prompt_and_banner(tmp_path: Path) -> None:
    assert "internal/private/" in cns_init.REQUIRED_GITIGNORE_ENTRIES

    # Non-interactive remote repo -> defaults fail-closed to private_may_publish and pins out-of-band
    remote_repo = tmp_path / "init_remote"
    (remote_repo / "src").mkdir(parents=True)
    (remote_repo / "README.md").write_text("# Remote Repo\n", encoding="utf-8")
    _git(remote_repo, "init", "-b", "main")
    _git(remote_repo, "config", "user.name", "Test")
    _git(remote_repo, "config", "user.email", "test@example.com")
    _git(remote_repo, "remote", "add", "origin", "https://github.com/example/r.git")
    _git(remote_repo, "add", ".")
    _git(remote_repo, "commit", "-m", "init")

    home = tmp_path / "home"
    home.mkdir()
    res = cns_init.run_repo_init(remote_repo, yes=True, no_open=True, home_dir=home, is_tty=False)
    assert res["ok"] is True, res
    assert res["repo_posture"] == "private_may_publish"
    assert "private_may_publish" in res["posture_banner"]
    assert "internal/private/" in (remote_repo / ".gitignore").read_text(encoding="utf-8")
    cfg = yaml.safe_load((remote_repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert cfg["privacy"]["repo_posture"] == "private_may_publish"
    assert cns_privacy.verify_repo_privacy_pin(remote_repo)["valid"] is True

    # Interactive prompt selects private_team (choice 3)
    team_repo = tmp_path / "init_team"
    team_repo.mkdir()
    (team_repo / "README.md").write_text("# Team\n", encoding="utf-8")
    _git(team_repo, "init", "-b", "main")
    _git(team_repo, "config", "user.name", "Test")
    _git(team_repo, "config", "user.email", "test@example.com")
    _git(team_repo, "add", ".")
    _git(team_repo, "commit", "-m", "init")

    answers = iter(["n", "Y", "n", "3"])
    res_team = cns_init.run_repo_init(
        team_repo, no_open=True, home_dir=home, is_tty=True, input_fn=lambda _p: next(answers)
    )
    assert res_team["ok"] is True, res_team
    assert res_team["repo_posture"] == "private_team"
    assert cns_privacy.verify_repo_privacy_pin(team_repo)["valid"] is True

    # Invalid explicit posture refuses cleanly
    bad_res = cns_init.run_repo_init(team_repo, yes=True, posture="bogus", home_dir=home, is_tty=False)
    assert bad_res["ok"] is False
    assert bad_res["exit_code"] == 2


def test_git_check_ignore_subprocess_failure_fails_closed_with_diagnostic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BUG-01: git check-ignore subprocess failures must fail closed AND surface the real error."""
    repo = tmp_path / "git_err_repo"
    repo.mkdir()
    (repo / ".gitignore").write_text(".eos-local/\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    priv_ep = repo / ".eos-local" / "streams" / "inbox"
    (priv_ep / "_eos" / "work").mkdir(parents=True)
    (priv_ep / "_eos" / "EPIC.md").write_text("---\nid: INB\nvisibility: private\n---\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "init")

    # 1. Non-(0, 1) exit code (e.g. rc=128) fails closed with explicit stderr diagnostic
    real_run_git = cns_privacy._run_git

    def _fail_rc128(root: Path, args: list[str], *, input_bytes: bytes | None = None, timeout: int = 10):
        if "check-ignore" in args:
            return subprocess.CompletedProcess(
                args=["git", *args],
                returncode=128,
                stdout=b"",
                stderr=b"fatal: simulated git check-ignore failure",
            )
        return real_run_git(root, args, input_bytes=input_bytes, timeout=timeout)

    monkeypatch.setattr(cns_privacy, "_run_git", _fail_rc128)
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_info:
        cns_privacy.enforce_card_write_privacy(
            repo,
            epic_root=priv_ep,
            card_id="INB-001",
            visibility="private",
        )
    assert exc_info.value.decision == "block_private_not_gitignored"
    assert "git check-ignore exited with status 128" in str(exc_info.value)
    assert "simulated git check-ignore failure" in str(exc_info.value)
    assert "verified via git check-ignore" not in str(exc_info.value)
    assert "git_check_ignore_error" in exc_info.value.details

    # 2. OSError (missing git executable) fails closed with explicit diagnostic
    def _fail_oserror(root: Path, args: list[str], *, input_bytes: bytes | None = None, timeout: int = 10):
        if "check-ignore" in args:
            raise FileNotFoundError("git binary not found")
        return real_run_git(root, args, input_bytes=input_bytes, timeout=timeout)

    monkeypatch.setattr(cns_privacy, "_run_git", _fail_oserror)
    ignored, err = cns_privacy._git_check_ignored_with_error(repo, [".eos-local/streams/inbox/_eos/work/INB-001.md"])
    assert ignored == set()
    assert err is not None and "git check-ignore subprocess failed" in err


# ---------------------------------------------------------------------------
# 7. Gate 2 Verifier Regression Tests (P0 #1-#3, P1 #7/#9/#10/#13, P2 #14/#16)
# ---------------------------------------------------------------------------


def test_p0_1_public_stream_cannot_bypass_hard_floor_local_only_or_triage_inbox(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "p0_1_repo", remote_url="https://github.com/example/p0_1.git")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "private_team"}
    cfg["streams"] = [
        {"id": "vault-stream", "kind": "epics_dir", "category": "advisory", "path": "vault", "visibility": "public"},
        {"id": "phi-stream", "kind": "epics_dir", "category": "personal-phi", "path": "phi", "visibility": "public"},
        {"id": "fake-inbox", "kind": "triage_inbox", "category": "advisory", "path": "inb", "visibility": "public"},
        {"id": "floor-cat", "kind": "epics_dir", "category": "secret-board", "path": "fcat", "visibility": "public"},
        {"id": "real-public", "kind": "epics_dir", "category": "advisory", "path": "pub", "visibility": "public"},
    ]
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    master_policy = {
        "privacy": {
            "hard_floor": {
                "force_private_streams": ["vault-stream"],
                "force_private_categories": ["secret-board"],
            }
        }
    }
    pol = cns_privacy.load_privacy_policy(repo, master_policy=master_policy)

    assert cns_privacy.card_matches_private_policy(stream_id="vault-stream", policy=pol, repo_root=repo) is True
    assert cns_privacy.card_matches_private_policy(stream_id="phi-stream", policy=pol, repo_root=repo) is True
    assert cns_privacy.card_matches_private_policy(stream_id="fake-inbox", policy=pol, repo_root=repo) is True
    assert cns_privacy.card_matches_private_policy(stream_id="floor-cat", policy=pol, repo_root=repo) is True
    # Legitimate non-floor public stream still passes
    assert cns_privacy.card_matches_private_policy(stream_id="real-public", policy=pol, repo_root=repo) is False


def test_p0_2_enforce_card_write_privacy_fails_closed_on_tampered_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "p0_2_home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))

    repo = _init_git_repo(tmp_path, "p0_2_repo", remote_url="https://github.com/example/p0_2.git")
    ep_dir = repo / "specs" / "EPIC_000_CNS"

    # Unpinned repo without strict_pinning still permits tracked card writes
    ok_res = cns_privacy.enforce_card_write_privacy(repo, epic_root=ep_dir, card_id="S1-10")
    assert ok_res["decision"] == "allow_tracked"

    # Pin posture as public, then tamper cns_repo_config.yaml -> must fail closed!
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human", update_config=True)
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"]["repo_posture"] = "private_team"
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_info:
        cns_privacy.enforce_card_write_privacy(repo, epic_root=ep_dir, card_id="S1-11")
    assert exc_info.value.decision == "deny_policy_pin_tampered"


def test_p0_3_layer0_rules_raw_secret_files_and_priv02_exception_walls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "p0_3_home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))

    repo = _init_git_repo(tmp_path, "p0_3_repo", remote_url="https://github.com/example/p0_3.git")
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human", update_config=True)

    ep_dir = repo / "specs" / "EPIC_000_CNS"
    ep = epic_mod.load_epic(ep_dir)

    # 1. priv-08 and local_private_only are non-exceptable Layer-0 rules
    clean_doc = repo / "docs" / "clean.md"
    clean_doc.parent.mkdir(parents=True, exist_ok=True)
    clean_doc.write_text("# Clean\n", encoding="utf-8")
    for l0_rule in ("priv-08", "PRIV-08", "local_private_only"):
        with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_l0:
            cns_privacy.add_privacy_exception(repo, "docs/clean.md", l0_rule, "Attempt bypass", caller_surface="cli_tty")
        assert exc_l0.value.decision == "deny_hard_never_commit"

    # 2. Raw-secret file cannot receive an exception from ANY surface (CLI or Dashboard)
    secret_card = epic_mod.new_card(ep, "S1-90", "Secret Leak", "S1", scope="Ok")
    secret_tok = "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"
    secret_card.write_text(secret_card.read_text(encoding="utf-8") + f"\nTOKEN={secret_tok}\n", encoding="utf-8")
    for surf in ("cli_tty", "dashboard_human"):
        with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_sec:
            cns_privacy.add_privacy_exception(
                repo,
                secret_card.relative_to(repo).as_posix(),
                "PRIV-02",
                "Try bypass secret",
                caller_surface=surf,
            )
        assert exc_sec.value.decision == "deny_hard_never_commit"
    secret_card.unlink()

    # 3. Valid PRIV-02 exception works on repo_private card under valid pin
    rp_card = ep_dir / "_cns" / "work" / "S1-91.md"
    rp_card.write_text(
        "---\nid: S1-91\ntitle: Repo Private Card\nstage: S1\nstatus: todo\nvisibility: repo_private\n---\n\nTeam note\n",
        encoding="utf-8",
    )
    rp_rel = rp_card.relative_to(repo).as_posix()
    exc_rp = cns_privacy.add_privacy_exception(repo, rp_rel, "PRIV-02", "Approved", caller_surface="cli_tty")
    rep_ok = cns_privacy.check_privacy(repo, strict=True)
    assert not any(f["code"] == "PRIV-02" and f["path"] == rp_rel for f in rep_ok["findings"])

    # 4. PRIV-02 exception MUST NOT suppress visibility: private / local_private / private_email cards
    lp_card = ep_dir / "_cns" / "work" / "S1-92.md"
    lp_card.write_text(
        "---\nid: S1-92\ntitle: Local Private Card\nstage: S1\nstatus: todo\nvisibility: private\n---\n\nPrivate note\n",
        encoding="utf-8",
    )
    lp_rel = lp_card.relative_to(repo).as_posix()
    cns_privacy.add_privacy_exception(repo, lp_rel, "PRIV-02", "Try bypass local_private", caller_surface="cli_tty")
    email_card = ep_dir / "_cns" / "work" / "S1-93.md"
    email_card.write_text(
        "---\nid: S1-93\ntitle: Email Card\nstage: S1\nstatus: todo\nsource_visibility: private_email\n---\n\nEmail note\n",
        encoding="utf-8",
    )
    email_rel = email_card.relative_to(repo).as_posix()
    cns_privacy.add_privacy_exception(repo, email_rel, "PRIV-02", "Try bypass email", caller_surface="cli_tty")

    rep_lp = cns_privacy.check_privacy(repo, strict=True)
    assert any(f["code"] == "PRIV-02" and f["path"] == lp_rel for f in rep_lp["findings"])
    assert any(f["code"] == "PRIV-02" and f["path"] == email_rel for f in rep_lp["findings"])
    lp_card.unlink()
    email_card.unlink()

    # 5. Tampered pin invalidates PRIV-02 suppression even for repo_private card
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_p.write_text(cfg_p.read_text(encoding="utf-8").replace("repo_posture: public", "repo_posture: private_may_publish"), encoding="utf-8")
    rep_tamper = cns_privacy.check_privacy(repo, strict=True)
    assert any(f["code"] == "PRIV-00" for f in rep_tamper["findings"])
    assert any(f["code"] == "PRIV-02" and f["path"] == rp_rel for f in rep_tamper["findings"])
    cns_privacy.revoke_privacy_exception(repo, exc_rp["id"])


def test_p1_7_priv06_ignores_bare_inbox_and_inline_doc_examples_but_catches_real_leaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "p1_7_home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))

    repo = _init_git_repo(tmp_path, "p1_7_repo")
    # Configure public-repo default triage_inbox at internal/private/INBOX (bare name INBOX!)
    inb_dir = repo / "internal" / "private" / "INBOX"
    (inb_dir / "_eos" / "work").mkdir(parents=True)
    (inb_dir / "_eos" / "EPIC.md").write_text("---\nid: INB\nvisibility: private\n---\n", encoding="utf-8")
    (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        "streams:\n  - id: inbox\n    kind: triage_inbox\n    path: internal/private/INBOX\n    private: true\n",
        encoding="utf-8",
    )

    pub_ep = epic_mod.load_epic(repo / "specs" / "EPIC_000_CNS")
    doc_card = epic_mod.new_card(
        pub_ep,
        "S1-40",
        "Inbox Docs Spec",
        "S1",
        scope=(
            "The INBOX architecture uses `internal/private/INBOX/` or "
            "`internal/private/INBOX/_eos/work/` by default."
        ),
    )
    assert cns_privacy.check_priv06_references(repo, card_path=doc_card) == []

    # Real leak 1: inline code pointing to a specific card inside internal/private/INBOX
    specific_card = epic_mod.new_card(
        pub_ep,
        "S1-41",
        "Leaky Inline File Ref",
        "S1",
        scope="See `internal/private/INBOX/_eos/work/INB-20261211-001.md` for customer details.",
    )
    hits_inline = cns_privacy.check_priv06_references(repo, card_path=specific_card)
    assert hits_inline and hits_inline[0]["code"] == "PRIV-06"

    # Real leak 2: prose (outside backticks) referencing internal/private/INBOX
    prose_card = epic_mod.new_card(
        pub_ep,
        "S1-42",
        "Leaky Prose Ref",
        "S1",
        scope="See internal/private/INBOX/_eos/work/ for raw items.",
    )
    hits_prose = cns_privacy.check_priv06_references(repo, card_path=prose_card)
    assert hits_prose and hits_prose[0]["code"] == "PRIV-06"

    # Real leak 3: frontmatter moved_to / spec referencing internal/private/INBOX
    fm_card = epic_mod.new_card(
        pub_ep,
        "S1-43",
        "Leaky Metadata Ref",
        "S1",
        spec=["internal/private/INBOX/_eos/work/INB-001.md"],
        scope="Metadata edge.",
    )
    hits_fm = cns_privacy.check_priv06_references(repo, card_path=fm_card)
    assert hits_fm and hits_fm[0]["code"] == "PRIV-06"


def test_p1_9_is_epic_meta_private_local_private_and_safe_load(tmp_path: Path) -> None:
    ep_local_priv = tmp_path / "EPIC_001_LP"
    (ep_local_priv / "_eos").mkdir(parents=True)
    (ep_local_priv / "_eos" / "EPIC.md").write_text("---\nid: EPIC_001_LP\nvisibility: local_private\n---\n", encoding="utf-8")
    assert cns_privacy.is_epic_meta_private(ep_local_priv) is True

    ep_priv = tmp_path / "EPIC_002_PR"
    (ep_priv / "_eos").mkdir(parents=True)
    (ep_priv / "_eos" / "EPIC.md").write_text("---\nid: EPIC_002_PR\nvisibility: private\n---\n", encoding="utf-8")
    assert cns_privacy.is_epic_meta_private(ep_priv) is True

    ep_repo_priv = tmp_path / "EPIC_003_RP"
    (ep_repo_priv / "_eos").mkdir(parents=True)
    (ep_repo_priv / "_eos" / "EPIC.md").write_text("---\nid: EPIC_003_RP\nvisibility: repo_private\n---\n", encoding="utf-8")
    assert cns_privacy.is_epic_meta_private(ep_repo_priv) is False

    ep_pub = tmp_path / "EPIC_004_PB"
    (ep_pub / "_eos").mkdir(parents=True)
    (ep_pub / "_eos" / "EPIC.md").write_text("---\nid: EPIC_004_PB\nvisibility: public\n---\n", encoding="utf-8")
    assert cns_privacy.is_epic_meta_private(ep_pub) is False


def test_p1_10_verify_pin_enforces_strict_pinning_on_local_only_and_private_team_with_remote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "p1_10_home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))

    for posture in ("private_team", "local_only"):
        repo = _init_git_repo(tmp_path, f"repo_{posture}", remote_url="https://github.com/example/r.git")
        cfg_p = repo / "cns" / "cns_repo_config.yaml"
        cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
        cfg["privacy"] = {"repo_posture": posture, "strict_pinning": True}
        cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

        pol = cns_privacy.load_privacy_policy(repo)
        res = cns_privacy.verify_repo_privacy_pin(repo, pol)
        assert res["valid"] is False
        assert res["reason"] == "deny_policy_pin_tampered"
        assert res["unpinned_relaxed_remote"] is True

        # check_privacy remediation must reference `eos privacy posture --set` (never `eos privacy pin`)
        rep = cns_privacy.check_privacy(repo, strict=True)
        assert rep["ok"] is False
        assert all("privacy pin" not in str(f.get("remediation", "")) for f in rep["findings"])


def test_p2_14_eos_init_interactive_updates_config_and_banner_uses_ledger_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ensure CNS_GLOBAL_HOME is unset so home_dir drives ledger_override directly
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("CNS_HOME", raising=False)
    other_home = tmp_path / "other_env_home"
    other_home.mkdir()
    monkeypatch.setenv("HOME", str(other_home))

    repo = tmp_path / "interactive_reinit"
    repo.mkdir()
    (repo / "README.md").write_text("# App\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")

    custom_home = tmp_path / "custom_home"
    custom_home.mkdir()
    answers = iter(["n", "Y", "n", "3"])  # private_team
    res = cns_init.run_repo_init(
        repo,
        no_open=True,
        home_dir=custom_home,
        is_tty=True,
        input_fn=lambda _p: next(answers),
    )
    assert res["ok"] is True, res
    assert res["repo_posture"] == "private_team"
    assert "Pin: pinned" in res["posture_banner"]
    cfg = yaml.safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert cfg["privacy"]["repo_posture"] == "private_team"
    ledger_p = custom_home / ".cns" / "repo_privacy_ledger.json"
    assert ledger_p.is_file()
    assert cns_privacy.verify_repo_privacy_pin(repo, ledger_path=ledger_p)["valid"] is True


def test_p2_16_classify_content_privacy_covers_all_eos_local_paths() -> None:
    res_pol = cns_privacy.classify_content_privacy("repo_posture: local_only\n", rel_path=".eos-local/privacy_policy.yaml")
    assert res_pol["severity"] == "error"
    assert res_pol["content_class"] == "local_private_only"
    assert res_pol["suggested_tier"] == "local_private_gitignored"

    res_usage = cns_privacy.classify_content_privacy('{"cost": 0.0}\n', rel_path=".eos-local/usage_ledger.json")
    assert res_usage["severity"] == "error"
    assert res_usage["content_class"] == "local_private_only"

    res_tok = cns_privacy.classify_content_privacy('{"hashes": []}\n', rel_path=".eos-local/mcp_tokens.json")
    assert res_tok["severity"] == "error"
    assert res_tok["content_class"] == "raw_credential_or_eos_local_secret"
    assert res_tok["suggested_tier"] == "hard_never_commit"

    res_env = cns_privacy.classify_content_privacy("FOO=bar\n", rel_path=".env")
    assert res_env["severity"] == "error"
    assert res_env["content_class"] == "raw_credential_or_eos_local_secret"
    assert res_env["suggested_tier"] == "hard_never_commit"



def test_pin_blocks_visibility_false_and_private_stream_downgrade_vectors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Delta Verifier P0 regression: full stream hashing blocks visibility:false and private:true->false pin bypasses."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("CNS_HOME", str(home))

    # Vector A: boolean visibility: false bypass on forced-private category stream
    repo_a = tmp_path / "vec_a"
    (repo_a / "eos").mkdir(parents=True)
    (repo_a / "specs" / "legal" / "_eos" / "work").mkdir(parents=True)
    (repo_a / "specs" / "legal" / "_eos" / "EPIC.md").write_text("---\nid: EPIC_001_LEG\n---\n", encoding="utf-8")
    _git(repo_a, "init", "-b", "main")
    cfg_a = repo_a / "eos" / "cns_repo_config.yaml"
    cfg_a.write_text(
        "privacy:\n  repo_posture: public\n  force_private_categories: [legal]\n"
        "streams:\n  - id: legal-docs\n    path: specs/legal\n    category: legal\n",
        encoding="utf-8",
    )
    cns_privacy.pin_repo_privacy_posture(repo_a, "public", update_config=False)
    assert cns_privacy.verify_repo_privacy_pin(repo_a)["valid"] is True

    # Tamper: add `visibility: false` (normalizes to "public")
    cfg_a.write_text(
        "privacy:\n  repo_posture: public\n  force_private_categories: [legal]\n"
        "streams:\n  - id: legal-docs\n    path: specs/legal\n    category: legal\n    visibility: false\n",
        encoding="utf-8",
    )
    pin_a = cns_privacy.verify_repo_privacy_pin(repo_a)
    assert pin_a["valid"] is False
    assert pin_a["reason"] == "deny_policy_pin_tampered"
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_a:
        cns_privacy.enforce_card_write_privacy(repo_a, epic_root=repo_a / "specs" / "legal", card_id="LEG-01")
    assert exc_a.value.decision == "deny_policy_pin_tampered"

    # Vector B: flipping private: true -> private: false or stripping category
    repo_b = tmp_path / "vec_b"
    (repo_b / "eos").mkdir(parents=True)
    (repo_b / "specs" / "board" / "_eos" / "work").mkdir(parents=True)
    (repo_b / "specs" / "board" / "_eos" / "EPIC.md").write_text("---\nid: EPIC_001_BRD\n---\n", encoding="utf-8")
    _git(repo_b, "init", "-b", "main")
    cfg_b = repo_b / "eos" / "cns_repo_config.yaml"
    cfg_b.write_text(
        "privacy:\n  repo_posture: public\n"
        "streams:\n  - id: board-notes\n    path: specs/board\n    private: true\n",
        encoding="utf-8",
    )
    cns_privacy.pin_repo_privacy_posture(repo_b, "public", update_config=False)
    assert cns_privacy.verify_repo_privacy_pin(repo_b)["valid"] is True

    cfg_b.write_text(
        "privacy:\n  repo_posture: public\n"
        "streams:\n  - id: board-notes\n    path: specs/board\n    private: false\n",
        encoding="utf-8",
    )
    pin_b = cns_privacy.verify_repo_privacy_pin(repo_b)
    assert pin_b["valid"] is False
    assert pin_b["reason"] == "deny_policy_pin_tampered"
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_b:
        cns_privacy.enforce_card_write_privacy(repo_b, epic_root=repo_b / "specs" / "board", card_id="BRD-01")
    assert exc_b.value.decision == "deny_policy_pin_tampered"
