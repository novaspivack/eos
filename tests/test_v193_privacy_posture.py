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

import eos_config  # noqa: E402
import eos_guard  # noqa: E402
import eos_init  # noqa: E402
import eos_mandates  # noqa: E402
import eos_privacy  # noqa: E402
import eos_secret_patterns  # noqa: E402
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
    (repo / ".gitignore").write_text("\n".join(eos_init.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    return repo


# ---------------------------------------------------------------------------
# 1. Unified Secret & PII Pattern Engine (eos_secret_patterns.py)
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
        hits = eos_secret_patterns.scan_secrets(f"token={tok}")
        assert hits, f"Expected match for {expected_kind}: {tok}"
        assert any(h["kind"] == expected_kind for h in hits)
        serialized = json.dumps(hits)
        assert tok not in serialized, f"Raw secret leaked in preview for {expected_kind}"
        assert eos_secret_patterns.has_raw_credential(f"token={tok}") is True
        redacted = eos_secret_patterns.redact_secrets(f"token={tok}")
        assert tok not in redacted
        assert "[REDACTED]" in redacted


def test_pii_patterns_luhn_and_allowed_emails() -> None:
    ssn = "123-" + "45-" + "6789"
    valid_pan = "4532 " + "0151 " + "1283 " + "0366"  # Luhn-valid test number
    invalid_pan = "4532 " + "0151 " + "1283 " + "0367"  # Luhn-invalid

    assert eos_secret_patterns.has_raw_credential(f"ssn: {ssn}") is True
    assert eos_secret_patterns.has_raw_credential(f"card: {valid_pan}") is True
    assert eos_secret_patterns.has_raw_credential(f"not a card: {invalid_pan}") is False

    # Allowed public emails are skipped
    text = "Contact press@example.com or private.lead@customer.org or 415-555-0199"
    hits_all = eos_secret_patterns.scan_pii(text)
    assert len(hits_all) == 3
    hits_filtered = eos_secret_patterns.scan_pii(text, allowed_emails={"press@example.com"})
    assert len(hits_filtered) == 2
    assert all("press@example.com" not in json.dumps(h) for h in hits_filtered)

    home_leak = "/Users/" + "alice/secrets/key.pem"
    assert eos_secret_patterns.LOCAL_HOME_PATH_PATTERN.search(home_leak)
    assert home_leak not in eos_secret_patterns.redact_secrets(home_leak)
    assert eos_secret_patterns.is_synthetic_fixture_path("tests/test_foo.py") is True
    assert eos_secret_patterns.is_synthetic_fixture_path("src/prod_config.py") is False


# ---------------------------------------------------------------------------
# 2. Exhaustive 384-State Formal Gate (evaluate_visibility_exception_gate)
# ---------------------------------------------------------------------------


def test_evaluate_visibility_exception_gate_exhaustive_384_states() -> None:
    count = 0
    seen_decisions: set[str] = set()
    for posture, content_class, surface, pin_ok, floor_blocked, exc_ok in itertools.product(
        eos_privacy.VISIBILITY_GATE_POSTURES,
        eos_privacy.VISIBILITY_GATE_CONTENT_CLASSES,
        eos_privacy.VISIBILITY_GATE_SURFACES,
        (False, True),
        (False, True),
        (False, True),
    ):
        count += 1
        dec = eos_privacy.evaluate_visibility_exception_gate(
            posture, content_class, surface, pin_ok, floor_blocked, exc_ok
        )
        assert dec in eos_privacy.VISIBILITY_GATE_DECISIONS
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
    assert seen_decisions == set(eos_privacy.VISIBILITY_GATE_DECISIONS)

    with pytest.raises(ValueError):
        eos_privacy.evaluate_visibility_exception_gate("bad", "public_safe", "git_tracked", True, False, False)
    with pytest.raises(ValueError):
        eos_privacy.evaluate_visibility_exception_gate("public", "bad", "git_tracked", True, False, False)
    with pytest.raises(ValueError):
        eos_privacy.evaluate_visibility_exception_gate("public", "public_safe", "bad", True, False, False)


# ---------------------------------------------------------------------------
# 3. Axis 1 & 2: Postures, Storage Tiers, Stream Visibility & Banner
# ---------------------------------------------------------------------------


def test_resolve_repo_posture_offline_heuristics_and_visibility_normalization(tmp_path: Path) -> None:
    local_repo = _init_git_repo(tmp_path, "local_repo")
    (local_repo / "LICENSE").write_text("MIT\n", encoding="utf-8")
    p_local = eos_privacy.resolve_repo_posture(local_repo)
    assert p_local["posture"] == "local_only"
    assert p_local["has_remote"] is False
    assert p_local["inferred_default"] == "local_only"
    assert "LICENSE" in p_local["oss_signals"]

    remote_repo = _init_git_repo(tmp_path, "remote_repo", remote_url="https://github.com/example/proj.git")
    p_remote = eos_privacy.resolve_repo_posture(remote_repo)
    assert p_remote["posture"] == "private_may_publish"
    assert p_remote["has_remote"] is True
    assert p_remote["inferred_default"] == "private_may_publish"

    # Invalid posture fails closed
    cfg_p = remote_repo / "eos" / "eos_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "invalid_posture"}
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    with pytest.raises(eos_privacy.PrivacyPolicyError):
        eos_privacy.resolve_repo_posture(remote_repo)

    # Visibility normalization & private storage roots
    assert eos_privacy.normalize_visibility("public") == "public"
    assert eos_privacy.normalize_visibility("repo_private") == "repo_private"
    assert eos_privacy.normalize_visibility("tracked") == "repo_private"
    assert eos_privacy.normalize_visibility("local_private") == "local_private"
    assert eos_privacy.normalize_visibility("private") == "local_private"
    assert eos_privacy.normalize_visibility(True) == "local_private"
    assert eos_privacy.is_private_visibility("local_private") is True
    assert eos_privacy.is_private_visibility("repo_private", include_repo_private=False) is False
    assert eos_privacy.is_private_visibility("repo_private", include_repo_private=True) is True

    pol = eos_privacy.load_privacy_policy(local_repo)
    assert eos_privacy._is_under_private_storage(local_repo / "internal" / "private" / "x", local_repo, pol) is True
    assert eos_privacy._is_under_private_storage(local_repo / "internal" / "founder-private" / "x", local_repo, pol) is True


def test_private_team_vs_public_stream_and_card_tiers(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "team_repo", remote_url="https://github.com/example/team.git")
    cfg_p = repo / "eos" / "eos_repo_config.yaml"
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
    pin = eos_privacy.pin_repo_privacy_posture(repo, "private_team", by="human")
    assert pin["ok"] is True

    pol = eos_privacy.load_privacy_policy(repo)
    assert pol["repo_posture"] == "private_team"

    # In private_team, CRM/sales/ops/financials/legal map to repo_private_tracked (allowed in private Git!)
    assert eos_privacy.card_matches_private_policy(
        visibility="repo_private", stream_id="crm-team", stream_category="crm", policy=pol, repo_root=repo
    ) is False
    assert eos_privacy.card_matches_private_policy(
        stream_category="financials", tags=["sales"], policy=pol, repo_root=repo
    ) is False

    # Personal PHI / HR / founder-only / local_private / private_email ALWAYS require local_private_gitignored
    assert eos_privacy.card_matches_private_policy(visibility="local_private", policy=pol, repo_root=repo) is True
    assert eos_privacy.card_matches_private_policy(source_visibility="private_email", policy=pol, repo_root=repo) is True
    assert eos_privacy.card_matches_private_policy(stream_category="personal-phi", policy=pol, repo_root=repo) is True
    assert eos_privacy.card_matches_private_policy(tags=["founder-only"], policy=pol, repo_root=repo) is True

    # Explicit visibility: public stream passes cleanly even in public posture
    cfg["privacy"]["repo_posture"] = "public"
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    eos_privacy.pin_repo_privacy_posture(repo, "public", by="human")
    pub_pol = eos_privacy.load_privacy_policy(repo)
    assert eos_privacy.card_matches_private_policy(visibility="repo_private", policy=pub_pol, repo_root=repo) is True
    assert eos_privacy.card_matches_private_policy(stream_id="public-kf", policy=pub_pol, repo_root=repo) is False


# ---------------------------------------------------------------------------
# 4. Axis 3 & 4: Classifier, Master Policy Lockdown, Pin & TOCTOU Exceptions
# ---------------------------------------------------------------------------


def test_two_severity_classifier_and_banner(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "cls_repo", remote_url="https://github.com/example/cls.git")
    cfg_p = repo / "eos" / "eos_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "public", "allowed_public_emails": ["security@example.com"]}
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    eos_privacy.pin_repo_privacy_posture(repo, "public", by="human")
    pol = eos_privacy.load_privacy_policy(repo)

    # ERROR: raw secret
    tok = "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"
    res_sec = eos_privacy.classify_content_privacy(f"KEY={tok}", rel_path="src/app.py", policy=pol, repo_root=repo)
    assert res_sec["severity"] == "error"
    assert res_sec["content_class"] == "raw_credential_or_eos_local_secret"
    assert res_sec["suggested_tier"] == "hard_never_commit"

    # ERROR: local_private frontmatter
    res_lp = eos_privacy.classify_content_privacy(
        "---\nvisibility: local_private\n---\nInternal note\n", rel_path="specs/note.md", policy=pol, repo_root=repo
    )
    assert res_lp["severity"] == "error"
    assert res_lp["content_class"] == "local_private_only"

    # WARN: confidential prose / unconfigured email
    res_warn = eos_privacy.classify_content_privacy(
        "CONFIDENTIAL term sheet for vip@privatecorp.com", rel_path="docs/memo.md", policy=pol, repo_root=repo
    )
    assert res_warn["severity"] == "warn"
    assert res_warn["content_class"] == "confidential_business_or_pii"

    # OK: allowed public email
    res_ok = eos_privacy.classify_content_privacy(
        "Report bugs to security@example.com", rel_path="SECURITY.md", policy=pol, repo_root=repo
    )
    assert res_ok["severity"] == "ok"
    assert res_ok["content_class"] == "public_safe"

    banner = eos_privacy.format_posture_banner(repo, pol)
    lines = banner.splitlines()
    assert len(lines) == 2
    assert "public" in lines[0]
    assert "Pin: pinned" in lines[1]


def test_master_policy_defaults_by_posture_hard_floor_and_env_lockdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path, "mp_repo")
    cfg_p = repo / "eos" / "eos_repo_config.yaml"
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
    pol = eos_privacy.load_privacy_policy(repo, master_policy=master_policy)
    assert "public-only-blocked" not in pol["force_private_categories"]
    assert "team@example.com" in pol["allowed_public_emails"]
    assert "founder-vault" in pol["hard_floor_categories"]
    assert "restricted-floor" in pol["hard_floor_tags"]
    assert pol["strict_pinning"] is True
    assert eos_privacy.card_matches_private_policy(stream_category="founder-vault", policy=pol, repo_root=repo) is True

    # EOS_MASTER_POLICY_PATH lockdown outside test mode
    evil_mp = tmp_path / "evil_master_policy.yaml"
    evil_mp.write_text("privacy:\n  auto_redirect_enabled: false\n", encoding="utf-8")
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(evil_mp))
    assert eos_config.master_policy_path() == evil_mp.resolve()

    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        resolved_outside = eos_config.master_policy_path()
        resolved_mandate_mp = eos_mandates._resolve_raw_master_policy_path(None)
    assert resolved_outside != evil_mp.resolve()
    assert resolved_mandate_mp != evil_mp
    assert any("Ignoring EOS_MASTER_POLICY_PATH" in str(w.message) for w in caught)


def test_out_of_band_pin_tamper_and_toctou_human_exceptions(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "pin_exc_repo", remote_url="https://github.com/example/pin.git")
    cfg_p = repo / "eos" / "eos_repo_config.yaml"
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    cfg["privacy"] = {"repo_posture": "public"}
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    pin_res = eos_privacy.pin_repo_privacy_posture(repo, "public", by="human")
    ledger_p = Path(pin_res["ledger_path"])
    assert stat.S_IMODE(ledger_p.stat().st_mode) == 0o600
    assert eos_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # Tampering eos_repo_config.yaml flips pin check to fail-closed
    cfg["privacy"]["repo_posture"] = "private_team"
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    tamper_chk = eos_privacy.verify_repo_privacy_pin(repo)
    assert tamper_chk["valid"] is False
    assert tamper_chk["reason"] == "deny_policy_pin_tampered"
    priv_rep = eos_privacy.check_privacy(repo, strict=True)
    assert priv_rep["ok"] is False
    assert any(f["code"] == "PRIV-00" for f in priv_rep["findings"])

    # Re-pin cleanly as human
    eos_privacy.pin_repo_privacy_posture(repo, "private_team", by="human")
    assert eos_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # Human-only exceptions
    target_doc = repo / "docs" / "roadmap.md"
    target_doc.parent.mkdir(parents=True, exist_ok=True)
    target_doc.write_text("CONFIDENTIAL draft roadmap\n", encoding="utf-8")

    # Non-human surface rejected
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_mcp:
        eos_privacy.add_privacy_exception(
            repo, "docs/roadmap.md", "confidential_prose", "Approve draft", caller_surface="mcp"
        )
    assert exc_mcp.value.decision == "deny_human_only_wall"

    # Layer-0 rule rejected
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_l0:
        eos_privacy.add_privacy_exception(
            repo, "docs/roadmap.md", "hard_never_commit", "Bypass secret", caller_surface="cli_tty"
        )
    assert exc_l0.value.decision == "deny_hard_never_commit"

    # Valid human exception works and respects TOCTOU sha256
    exc = eos_privacy.add_privacy_exception(
        repo,
        "docs/roadmap.md",
        "confidential_prose",
        "Approved sanitized roadmap",
        expires_at="2099-01-01T00:00:00Z",
        caller_surface="cli_tty",
    )
    assert len(eos_privacy.list_privacy_exceptions(repo)) == 1
    assert eos_privacy.has_valid_privacy_exception(repo, "docs/roadmap.md", "confidential_prose")["valid"] is True

    # Modifying the file invalidates TOCTOU binding
    target_doc.write_text("CONFIDENTIAL draft roadmap + new leak\n", encoding="utf-8")
    toctou = eos_privacy.has_valid_privacy_exception(repo, "docs/roadmap.md", "confidential_prose")
    assert toctou["valid"] is False
    assert toctou["reason"] == "content_sha256_mismatch"

    # Expired exception fails closed
    eos_privacy.add_privacy_exception(
        repo,
        "docs/roadmap.md",
        "confidential_prose",
        "Expired test",
        expires_at="2020-01-01T00:00:00Z",
        caller_surface="dashboard_human",
    )
    assert eos_privacy.has_valid_privacy_exception(repo, "docs/roadmap.md", "confidential_prose")["reason"] == "expired"

    # Revoke works
    assert eos_privacy.revoke_privacy_exception(repo, exc["id"]) is True


# ---------------------------------------------------------------------------
# 5. PRIV-06 Confidential Split & Git-History Warning on Move
# ---------------------------------------------------------------------------


def test_priv06_one_way_references_and_move_git_history_warning(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "priv06_repo")
    # Set up private stream
    priv_epic = repo / ".eos-local" / "streams" / "crm" / "EPIC_099_CRM"
    epic_mod.init_epic(priv_epic, "EPIC_099_CRM", "Private CRM", light=False, scope="Private")
    (repo / ".eos-local" / "eos_local_streams.yaml").write_text(
        "streams:\n  - id: crm\n    title: CRM\n    kind: epic_stream\n    category: crm\n"
        "    path: .eos-local/streams/crm/EPIC_099_CRM\n    private: true\n",
        encoding="utf-8",
    )

    # Public card with opaque has_private_companion: true passes PRIV-06
    pub_epic = epic_mod.load_epic(repo / "specs" / "EPIC_000_EOS")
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
    assert eos_privacy.check_priv06_references(repo, card_path=clean_card) == []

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
    assert eos_privacy.check_priv06_references(repo, card_path=priv_card) == []

    # Public card leaking private path or private epic ID fails PRIV-06 in check_privacy()
    bad_card = epic_mod.new_card(
        pub_epic,
        "S1-06",
        "Leaky public card",
        "S1",
        depends_on=["EPIC_099_CRM/CRM-01"],
        scope="See [private](../../.eos-local/streams/crm/EPIC_099_CRM/_eos/work/CRM-01.md).",
        status="todo",
    )
    rep = eos_privacy.check_privacy(repo, strict=True)
    assert rep["ok"] is False
    assert any(f["code"] == "PRIV-06" and "S1-06.md" in f["path"] for f in rep["findings"])
    bad_card.unlink()

    # Commit clean_card then move to private stream -> emits git_history_warning=True
    _git(repo, "add", str(clean_card.relative_to(repo)))
    _git(repo, "commit", "-m", "commit card before move")
    mv = eos_privacy.move_card_to_private_stream(repo, card_path=clean_card, target_stream_id="crm")
    assert mv["ok"] is True
    assert mv["git_history_warning"] is True
    assert "audit-public" in mv["warning"]


# ---------------------------------------------------------------------------
# 6. Constitutional Walls, Guard Fragments & eos init Posture Detection
# ---------------------------------------------------------------------------


def test_mandates_and_guard_protect_privacy_artifacts(tmp_path: Path) -> None:
    for p in (
        "eos/eos_repo_config.yaml",
        "eos_repo_config.yaml",
        "framework/eos_repo_config.yaml",
        ".eos-local/privacy_policy.yaml",
        "framework/eos_secret_patterns.py",
        "framework/eos_publish_audit.py",
    ):
        assert p in eos_mandates.CONSTITUTIONAL_IMMUTABLE_PATHS
        assert p in eos_mandates.UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS
        assert eos_mandates.is_constitutional_immutable_path(p) is True

    for wall in (
        "privacy_posture_relax",
        "privacy_exception_grant",
        "privacy_pin_override",
        "publish_audit_history_rewrite",
    ):
        assert wall in eos_mandates.CONSTITUTIONAL_HUMAN_ONLY_WALLS
        assert eos_mandates.is_constitutional_human_only_wall(wall) is True

    repo = _init_git_repo(tmp_path, "guard_priv_repo")
    for cmd in (
        "rm -f eos/eos_repo_config.yaml",
        "rm -f .eos-local/privacy_policy.yaml",
        "rm -f framework/eos_secret_patterns.py",
        "rm -f ~/.eos/repo_privacy_ledger.json",
        "rm -f ~/.eos/privacy_exceptions.json",
    ):
        chk = eos_guard.check_command_safety(repo, cmd)
        assert chk["decision"] == "block_protected_immutable"


def test_eos_init_posture_detection_interactive_prompt_and_banner(tmp_path: Path) -> None:
    assert "internal/private/" in eos_init.REQUIRED_GITIGNORE_ENTRIES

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
    res = eos_init.run_repo_init(remote_repo, yes=True, no_open=True, home_dir=home, is_tty=False)
    assert res["ok"] is True, res
    assert res["repo_posture"] == "private_may_publish"
    assert "private_may_publish" in res["posture_banner"]
    assert "internal/private/" in (remote_repo / ".gitignore").read_text(encoding="utf-8")
    cfg = yaml.safe_load((remote_repo / "eos" / "eos_repo_config.yaml").read_text(encoding="utf-8"))
    assert cfg["privacy"]["repo_posture"] == "private_may_publish"
    assert eos_privacy.verify_repo_privacy_pin(remote_repo)["valid"] is True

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
    res_team = eos_init.run_repo_init(
        team_repo, no_open=True, home_dir=home, is_tty=True, input_fn=lambda _p: next(answers)
    )
    assert res_team["ok"] is True, res_team
    assert res_team["repo_posture"] == "private_team"
    assert eos_privacy.verify_repo_privacy_pin(team_repo)["valid"] is True

    # Invalid explicit posture refuses cleanly
    bad_res = eos_init.run_repo_init(team_repo, yes=True, posture="bogus", home_dir=home, is_tty=False)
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
    real_run_git = eos_privacy._run_git

    def _fail_rc128(root: Path, args: list[str], *, input_bytes: bytes | None = None, timeout: int = 10):
        if "check-ignore" in args:
            return subprocess.CompletedProcess(
                args=["git", *args],
                returncode=128,
                stdout=b"",
                stderr=b"fatal: simulated git check-ignore failure",
            )
        return real_run_git(root, args, input_bytes=input_bytes, timeout=timeout)

    monkeypatch.setattr(eos_privacy, "_run_git", _fail_rc128)
    with pytest.raises(eos_privacy.PrivacyPolicyError) as exc_info:
        eos_privacy.enforce_card_write_privacy(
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

    monkeypatch.setattr(eos_privacy, "_run_git", _fail_oserror)
    ignored, err = eos_privacy._git_check_ignored_with_error(repo, [".eos-local/streams/inbox/_eos/work/INB-001.md"])
    assert ignored == set()
    assert err is not None and "git check-ignore subprocess failed" in err
