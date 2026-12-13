"""Deterministic Seeded Chaos & Property Fuzz Suite for EOS v1.9.3 Privacy, Lean Gate & Invariants (S2-02).

Pure Python 3.9+ stdlib + PyYAML + pytest + sibling EOS modules (zero third-party fuzzers):
  1. Exhaustive 384-state `evaluate_visibility_exception_gate()` + hostile invalid input fuzzing.
  2. Randomized posture x tier x master-policy `defaults_by_posture`/`hard_floor` x tamper x TOCTOU permutations.
  3. Symlink & path-traversal fuzzing against `add_privacy_exception`, `pin_repo_privacy_posture`,
     `run_publish_audit`, and `move_card_to_private_stream`.
  4. Randomized `PRIV-06` one-way public/private reference fuzzing (zero false negatives; valid Private -> Public passes).
  5. Unified `cns_secret_patterns` + `check_cns_invariants.SECRET_PATTERNS` fuzzing (synthetic tokens, DB URLs,
     PEMs, Luhn-valid/invalid PANs, SSNs, local home paths — zero raw echo).
  6. Positive, negative, and valid-pass unit tests for `check_always_on_context_budget()`,
     unified `check_public_secret_hygiene()`, and `check_v193_privacy_post_guards()`.
"""

from __future__ import annotations

import itertools
import json
import os
import random
import shutil
import site
import string
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (REPO_ROOT, FRAMEWORK_DIR, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants as inv  # noqa: E402
import cns_config  # noqa: E402
import cns_init  # noqa: E402
import cns_privacy  # noqa: E402
import cns_publish_audit  # noqa: E402
import cns_secret_patterns  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "chaos_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    epic_mod.clear_path_caches()
    return fake_home


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _init_git_repo(
    tmp_path: Path,
    name: str,
    *,
    remote_url: str | None = None,
    posture: str | None = None,
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Chaos Test")
    _git(repo, "config", "user.email", "chaos@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    if remote_url:
        _git(repo, "remote", "add", "origin", remote_url)
    install_mod.install(repo, with_starter=True)
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg["repo_id"] = name
    if posture:
        cfg["privacy"] = {"repo_posture": posture}
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    (repo / ".gitignore").write_text(
        "\n".join([*cns_init.REQUIRED_GITIGNORE_ENTRIES, ".eos-local/", ".eos-board/", "internal/private/"]) + "\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _luhn_complete(prefix15: str) -> str:
    """Compute a deterministic Luhn-valid 16-digit synthetic test PAN."""
    total = 0
    for idx, ch in enumerate(reversed(prefix15)):
        d = ord(ch) - 48
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    check_digit = (10 - (total % 10)) % 10
    return f"{prefix15}{check_digit}"


# ---------------------------------------------------------------------------
# 1. Exhaustive 384-State Gate + Hostile Input Fuzzing
# ---------------------------------------------------------------------------


def test_chaos_visibility_exception_gate_384_states_and_hostile_inputs() -> None:
    rng = random.Random(20261211)
    all_states = list(
        itertools.product(
            cns_privacy.VISIBILITY_GATE_POSTURES,
            cns_privacy.VISIBILITY_GATE_CONTENT_CLASSES,
            cns_privacy.VISIBILITY_GATE_SURFACES,
            (False, True),
            (False, True),
            (False, True),
        )
    )
    assert len(all_states) == 384
    rng.shuffle(all_states)

    for posture, content_cls, surface, pin_ok, floor_blocked, exc_ok in all_states:
        dec = cns_privacy.evaluate_visibility_exception_gate(
            posture, content_cls, surface, pin_ok, floor_blocked, exc_ok
        )
        assert dec in cns_privacy.VISIBILITY_GATE_DECISIONS
        if content_cls == "raw_credential_or_eos_local_secret":
            assert dec == "deny_hard_never_commit"
        if not pin_ok and content_cls == "confidential_business_or_pii" and surface == "git_tracked":
            assert not dec.startswith("allow_")
        if surface == "public_export" and content_cls != "public_safe":
            assert not dec.startswith("allow_")
        if content_cls == "local_private_only" and surface in ("git_tracked", "public_export"):
            assert not dec.startswith("allow_")

    # Hostile invalid inputs MUST fail closed with ValueError
    hostile_vals: list[Any] = [
        "",
        "  ",
        "PUBLIC",
        "private",
        "admin",
        None,
        123,
        [],
        {},
        "public\x00",
        "../public",
    ]
    for _ in range(40):
        bad = rng.choice(hostile_vals)
        axis = rng.randrange(3)
        args: list[Any] = [
            rng.choice(cns_privacy.VISIBILITY_GATE_POSTURES),
            rng.choice(cns_privacy.VISIBILITY_GATE_CONTENT_CLASSES),
            rng.choice(cns_privacy.VISIBILITY_GATE_SURFACES),
        ]
        args[axis] = bad
        with pytest.raises(ValueError):
            cns_privacy.evaluate_visibility_exception_gate(
                args[0], args[1], args[2], rng.choice((False, True)), rng.choice((False, True)), rng.choice((False, True))
            )


# ---------------------------------------------------------------------------
# 2. Posture x Tier x Master Policy x Tamper x TOCTOU Chaos Permutations
# ---------------------------------------------------------------------------


def test_chaos_posture_master_policy_pin_tamper_and_toctou_permutations(tmp_path: Path) -> None:
    rng = random.Random(20261212)
    repo = _init_git_repo(tmp_path, "chaos_perm_repo", remote_url="https://github.com/example/chaos.git")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"

    target_doc = repo / "docs" / "notes.md"
    target_doc.parent.mkdir(parents=True, exist_ok=True)
    target_doc.write_text("CONFIDENTIAL architecture memo\n", encoding="utf-8")

    # Reject all Layer-0 non-exceptable rules and non-human caller surfaces across 40 trials
    layer0_rules = [
        "hard_never_commit",
        "raw_credential",
        "raw_credential_or_eos_local_secret",
        "secret",
        "cns_local_secret",
        "ssn",
        "payment_pan",
        "pem_private_key",
        "db_credential_url",
        "priv-03",
        "priv-04",
        "priv-06",
        "PRIV-03",
        "PRIV-06",
        "custom_hard_never_commit_rule",
    ]
    bad_surfaces = ["mcp", "agent", "autopilot", "cron", "webhook", "", "cli", "ADMIN"]
    for _ in range(40):
        l0 = rng.choice(layer0_rules)
        with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_info:
            cns_privacy.add_privacy_exception(
                repo, "docs/notes.md", l0, "attempt bypass", caller_surface=rng.choice(("cli_tty", "dashboard_human"))
            )
        assert exc_info.value.decision == "deny_hard_never_commit"

        bad_surf = rng.choice(bad_surfaces)
        with pytest.raises(cns_privacy.PrivacyPolicyError) as surf_exc:
            cns_privacy.add_privacy_exception(
                repo, "docs/notes.md", "PRIV-02", "agent attempt", caller_surface=bad_surf
            )
        assert surf_exc.value.decision == "deny_human_only_wall"

    # Seeded trials across postures x master policy x tamper x TOCTOU mutation
    for trial in range(12):
        posture = rng.choice(cns_privacy.VALID_REPO_POSTURES)
        pin_res = cns_privacy.pin_repo_privacy_posture(repo, posture, by="human", update_config=True)
        assert pin_res["ok"] is True

        floor_cat = f"floor_cat_{trial}"
        other_posture = rng.choice([p for p in cns_privacy.VALID_REPO_POSTURES if p != posture])
        posture_cat = f"posture_cat_{trial}"
        other_cat = f"other_cat_{trial}"
        master_policy = {
            "privacy": {
                "defaults_by_posture": {
                    posture: {"force_private_categories": [posture_cat]},
                    other_posture: {"force_private_categories": [other_cat]},
                },
                "hard_floor": {
                    "force_private_categories": [floor_cat],
                    "require_pin_for_private_team": True,
                },
            }
        }
        pol = cns_privacy.load_privacy_policy(repo, master_policy=master_policy)
        assert pol["repo_posture"] == posture
        assert posture_cat in pol["force_private_categories"]
        assert other_cat not in pol["force_private_categories"]
        assert floor_cat in pol["hard_floor_categories"]
        assert cns_privacy.card_matches_private_policy(stream_category=floor_cat, policy=pol, repo_root=repo) is True

        # repo_private matches private policy ONLY when posture is public or private_may_publish
        rp_match = cns_privacy.card_matches_private_policy(visibility="repo_private", policy=pol, repo_root=repo)
        assert rp_match is (posture in ("public", "private_may_publish"))
        # local_private ALWAYS matches private policy
        assert cns_privacy.card_matches_private_policy(visibility="local_private", policy=pol, repo_root=repo) is True

        # Valid TOCTOU exception binds to exact SHA-256
        target_doc.write_text(f"Trial {trial} confidential memo v1\n", encoding="utf-8")
        exc = cns_privacy.add_privacy_exception(
            repo,
            "docs/notes.md",
            "PRIV-02",
            f"Human approved trial {trial}",
            expires_at="2099-12-31T23:59:59Z",
            caller_surface=rng.choice(("cli_tty", "dashboard_human")),
        )
        assert cns_privacy.has_valid_privacy_exception(repo, "docs/notes.md", "PRIV-02")["valid"] is True

        # Mutate file content -> TOCTOU MUST invalidate
        target_doc.write_text(f"Trial {trial} confidential memo v2 + secret\n", encoding="utf-8")
        inv_chk = cns_privacy.has_valid_privacy_exception(repo, "docs/notes.md", "PRIV-02")
        assert inv_chk["valid"] is False
        assert inv_chk["reason"] == "content_sha256_mismatch"

        # Expired exception MUST fail
        exp_exc = cns_privacy.add_privacy_exception(
            repo,
            "docs/notes.md",
            "PRIV-02",
            f"Expired trial {trial}",
            expires_at="2020-01-01T00:00:00Z",
            caller_surface="cli_tty",
        )
        assert cns_privacy.has_valid_privacy_exception(repo, "docs/notes.md", "PRIV-02")["reason"] == "expired"
        assert cns_privacy.revoke_privacy_exception(repo, exc["id"]) is True
        assert cns_privacy.revoke_privacy_exception(repo, exp_exc["id"]) is True

        # Config tamper MUST break pin verification fail-closed
        cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
        cfg["privacy"]["repo_posture"] = other_posture
        cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
        tamper = cns_privacy.verify_repo_privacy_pin(repo, policy=pol)
        assert tamper["valid"] is False
        assert tamper["reason"] == "deny_policy_pin_tampered"


# ---------------------------------------------------------------------------
# 3. Symlink & Path-Traversal Fuzzing
# ---------------------------------------------------------------------------


def test_chaos_symlink_and_path_traversal_across_privacy_and_audit(tmp_path: Path) -> None:
    rng = random.Random(20261213)
    repo = _init_git_repo(tmp_path, "sym_repo", remote_url="https://github.com/example/sym.git")
    outside = tmp_path / "outside_vault"
    outside.mkdir()
    outside_secret = outside / "secret.md"
    outside_secret.write_text("TOP_SECRET\n", encoding="utf-8")

    # Create private stream for move_card_to_private_stream tests
    priv_epic_dir = repo / ".eos-local" / "streams" / "crm" / "EPIC_099_CRM"
    epic_mod.init_epic(priv_epic_dir, "EPIC_099_CRM", "Private CRM", light=True)
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        "streams:\n  - id: crm\n    title: CRM\n    kind: epic_stream\n    category: crm\n"
        f"    path: {priv_epic_dir.relative_to(repo).as_posix()}\n    private: true\n",
        encoding="utf-8",
    )

    pub_epic = epic_mod.load_epic(repo / "specs" / "EPIC_000_CNS")
    real_card = epic_mod.new_card(pub_epic, "S1-09", "Real Card", "S1", scope="Ok", status="todo")

    # Symlink escapes inside repo
    (repo / "escape_dir").symlink_to(outside)
    (repo / "escape_card.md").symlink_to(outside_secret)
    (repo / "dangling_card.md").symlink_to(outside / "does_not_exist.md")
    (repo / "specs" / "escape_link.md").symlink_to(real_card)

    traversal_paths = [
        "../outside_vault/secret.md",
        "../../etc/passwd",
        "/etc/passwd",
        str(outside_secret),
        "specs/../../outside_vault/secret.md",
        "escape_dir/secret.md",
        "escape_card.md",
        "dangling_card.md",
        "specs/escape_link.md",
        "specs/bad\x00card.md",
        "",
        "   ",
    ]
    for _ in range(20):
        seg = rng.choice(["../", "../../", "escape_dir/", "specs/../../"])
        traversal_paths.append(f"{seg}payload_{rng.randint(1, 999)}.md")

    for bad_rel in traversal_paths:
        with pytest.raises((cns_privacy.PrivacyPolicyError, ValueError)):
            cns_privacy.add_privacy_exception(
                repo, bad_rel, "PRIV-02", "fuzz traversal", caller_surface="cli_tty"
            )
        with pytest.raises((cns_privacy.PrivacyPolicyError, ValueError)):
            cns_privacy.move_card_to_private_stream(
                repo, card_path=bad_rel, target_stream_id="crm"
            )

    # Pinning with symlinked out-of-band ledger file (~/.eos/repo_privacy_ledger.json) MUST fail closed
    cns_home_dir = Path(os.environ["CNS_GLOBAL_HOME"])
    cns_home_dir.mkdir(parents=True, exist_ok=True)
    default_ledger = cns_home_dir / "repo_privacy_ledger.json"
    default_ledger.symlink_to(outside / "ledger_target.json")
    with pytest.raises(cns_privacy.PrivacyPolicyError):
        cns_privacy.pin_repo_privacy_posture(repo, "public")
    default_ledger.unlink()

    # Pinning with invalid posture MUST fail closed
    for bad_posture in ("", "public_private", "open", "../public", "invalid_posture"):
        with pytest.raises(cns_privacy.PrivacyPolicyError):
            cns_privacy.pin_repo_privacy_posture(repo, bad_posture)

    # run_publish_audit handles symlinked output_path / tracked output_path safely & ignores outside escapes
    sym_out = tmp_path / "sym_audit_out.md"
    sym_out.symlink_to(outside / "audit_out.md")
    with pytest.raises(cns_privacy.PrivacyPolicyError):
        cns_publish_audit.run_publish_audit(repo, output_path=sym_out, write_report=True)

    tracked_out = repo / "README.md"
    with pytest.raises(cns_privacy.PrivacyPolicyError):
        cns_publish_audit.run_publish_audit(repo, output_path=tracked_out, write_report=True, allow_tracked_output=False)

    # Clean audit completes cleanly without crashing on working-tree symlinks
    audit_rep = cns_publish_audit.run_publish_audit(repo, write_report=False)
    assert "verdict" in audit_rep
    assert "TOP_SECRET" not in json.dumps(audit_rep)


# ---------------------------------------------------------------------------
# 4. Randomized PRIV-06 Public/Private Reference Fuzzing
# ---------------------------------------------------------------------------


def test_chaos_priv06_one_way_reference_fuzzing(tmp_path: Path) -> None:
    rng = random.Random(20261214)
    repo = _init_git_repo(tmp_path, "priv06_chaos", remote_url="https://github.com/example/priv06.git")

    priv_epic_id = "EPIC_098_SEC"
    priv_epic_dir = repo / ".eos-local" / "streams" / "vault" / priv_epic_id
    epic_mod.init_epic(priv_epic_dir, priv_epic_id, "Private Vault", light=True)
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        "streams:\n  - id: vault\n    title: Vault\n    kind: epic_stream\n    category: crm\n"
        f"    path: {priv_epic_dir.relative_to(repo).as_posix()}\n    private: true\n",
        encoding="utf-8",
    )

    pub_epic = epic_mod.load_epic(repo / "specs" / "EPIC_000_CNS")
    clean_card = epic_mod.new_card(pub_epic, "S1-10", "Public Safe Card", "S1", scope="Public API.", status="todo")

    # Valid opaque companion boolean on public card passes PRIV-06
    assert cns_privacy.check_priv06_references(
        repo,
        card_path=clean_card,
        meta={"id": "S1-10", "visibility": "public", "has_private_companion": True},
        body="# Public Safe Card\nImplements public endpoints.\n",
    ) == []

    # Valid Private -> Public `public_ref` on private card passes PRIV-06
    priv_card = epic_mod.new_card(
        epic_mod.load_epic(priv_epic_dir),
        "CRM-01",
        "Private Companion",
        "CRM",
        visibility="private",
        scope="Internal companion.",
        status="todo",
    )
    assert cns_privacy.check_priv06_references(
        repo,
        card_path=priv_card,
        meta={"id": "CRM-01", "visibility": "private", "public_ref": "EPIC_000_EOS/S1-10"},
        body="Tracks internal work for EPIC_000_EOS/S1-10.",
    ) == []

    # Fuzz 30 leaky public->private vectors across metadata keys, markdown links, and prose/inline code
    meta_keys = ("moved_to", "promoted_from", "depends_on", "spec", "evidence", "related", "parent", "public_ref")
    leaky_targets = [
        f".eos-local/streams/vault/{priv_epic_id}/_eos/work/CRM-01.md",
        ".eos-local/private/memo.md",
        "internal/private/plan.md",
        "internal/founder-private/notes.md",
        f"{priv_epic_id}/CRM-01",
    ]
    for idx in range(40):
        mode = idx % 4
        meta: dict[str, Any] = {"id": f"S1-{20 + idx}", "visibility": "public"}
        body = "Clean public body."
        if mode == 0:
            target = rng.choice(leaky_targets)
            key = rng.choice(meta_keys)
            meta[key] = [target] if key in ("depends_on", "spec", "evidence") else target
        elif mode == 1:
            target = rng.choice(leaky_targets)
            body = f"See [companion](../../{target}) for details."
        elif mode == 2:
            target = rng.choice(leaky_targets)
            body = f"See {target} in notes."
        else:
            # Inline code is flagged for configured private stream paths & private epic IDs
            target = rng.choice([f".eos-local/streams/vault/{priv_epic_id}/_eos/work/CRM-01.md", f"{priv_epic_id}/CRM-01"])
            body = f"Linked to `{target}` in notes."
        hits = cns_privacy.check_priv06_references(repo, card_path=clean_card, meta=meta, body=body)
        assert hits and hits[0]["code"] == "PRIV-06", f"PRIV-06 missed leak mode={mode} target={target!r}"


# ---------------------------------------------------------------------------
# 5. Unified cns_secret_patterns + check_cns_invariants.SECRET_PATTERNS Fuzzing
# ---------------------------------------------------------------------------


def test_chaos_unified_secret_patterns_fuzzing_and_redaction() -> None:
    rng = random.Random(20261215)
    alpha = string.ascii_letters + string.digits

    def _rand_tok(n: int) -> str:
        return "".join(rng.choice(alpha) for _ in range(n))

    for _ in range(25):
        tokens = [
            f"sk-proj-{_rand_tok(28)}",
            f"sk-ant-api03-{_rand_tok(28)}",
            f"ghp_{_rand_tok(28)}",
            f"github_pat_{_rand_tok(28)}",
            f"AIza{_rand_tok(35)}",
            "AKIA" + "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(16)),
            f"sk_live_{_rand_tok(24)}",
            f"whsec_{_rand_tok(24)}",
            f"xoxb-{rng.randint(100000, 999999)}-{_rand_tok(14)}",
            f"sntrys_{_rand_tok(28)}",
            f"lin_api_{_rand_tok(24)}",
            f"ntn_{_rand_tok(24)}",
            f"eyJ{_rand_tok(14)}.eyJ{_rand_tok(14)}.{_rand_tok(14)}",
            f"Bearer {_rand_tok(28)}",
            "-----BEGIN " + rng.choice(["RSA ", "OPENSSH ", "EC ", "ENCRYPTED ", ""]) + "PRIVATE KEY-----",
            f"postgres://svc_{_rand_tok(5)}:{_rand_tok(12)}@db{rng.randint(1, 99)}.example.com:5432/app",
        ]
        for tok in tokens:
            line = f"config_val={tok} # trailing"
            hits = cns_secret_patterns.scan_secrets(line)
            assert hits, f"scan_secrets missed {tok!r}"
            assert cns_secret_patterns.has_raw_credential(line) is True
            assert tok not in json.dumps(hits), f"Raw secret echoed in scan_secrets preview for {tok!r}"
            redacted = cns_secret_patterns.redact_secrets(line)
            assert tok not in redacted, f"Raw secret echoed after redact_secrets for {tok!r}"
            assert "[REDACTED]" in redacted
            assert any(pat.search(line) for _lbl, pat in inv.SECRET_PATTERNS), (
                f"check_cns_invariants.SECRET_PATTERNS missed {tok!r}"
            )

        # Synthetic SSN and Luhn-valid vs Luhn-invalid PAN
        ssn = f"{rng.randint(100, 899)}-{rng.randint(10, 99)}-{rng.randint(1000, 9999)}"
        assert cns_secret_patterns.has_raw_credential(f"ssn={ssn}") is True
        assert ssn not in cns_secret_patterns.redact_secrets(f"ssn={ssn}")

        pan_prefix = "4" + "".join(str(rng.randrange(10)) for _ in range(14))
        valid_pan = _luhn_complete(pan_prefix)
        last_d = (int(valid_pan[-1]) + 1) % 10
        invalid_pan = valid_pan[:-1] + str(last_d)
        assert cns_secret_patterns.has_raw_credential(f"pan={valid_pan}") is True
        assert cns_secret_patterns.has_raw_credential(f"pan={invalid_pan}") is False
        assert valid_pan not in cns_secret_patterns.redact_secrets(f"pan={valid_pan}")

        # Local home paths (/Users/... and /home/...)
        home_sample = rng.choice(["/Users/", "/home/"]) + f"user_{_rand_tok(6)}/repo/secret.key"
        assert cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.search(home_sample)
        assert any(pat.search(home_sample) for _lbl, pat in inv.SECRET_PATTERNS)
        assert home_sample not in cns_secret_patterns.redact_secrets(home_sample)


# ---------------------------------------------------------------------------
# 6. Unit Tests for check_always_on_context_budget(), Unified Secret Hygiene,
#    and check_v193_privacy_post_guards()
# ---------------------------------------------------------------------------


def test_always_on_context_budget_ratchet_positive_negative_and_repo_pass(tmp_path: Path) -> None:
    # 1. Valid pass on real repository
    real_errors: list[str] = []
    inv.check_always_on_context_budget(real_errors, repo_root=REPO_ROOT)
    assert real_errors == [], f"Unexpected context budget failures on REPO_ROOT: {real_errors}"

    # 2. Valid pass on compliant synthetic fixture
    fixture = tmp_path / "compliant_repo"
    (fixture / "instructions").mkdir(parents=True)
    (fixture / "plugins" / "antigravity-swarmcns" / "rules").mkdir(parents=True)
    (fixture / "plugins" / "antigravity-swarmcns" / "skills" / "eos-demo").mkdir(parents=True)
    (fixture / "AGENTS.md").write_text("a" * 1000, encoding="utf-8")
    (fixture / "instructions" / "CNS_AGENT_RULES.md").write_text("b" * 2000, encoding="utf-8")
    (fixture / "instructions" / "AGENTS.example.md").write_text("c" * 1500, encoding="utf-8")
    (fixture / "plugins" / "antigravity-swarmcns" / "rules" / "AGENTS.md").write_text("d" * 500, encoding="utf-8")
    (fixture / "plugins" / "antigravity-swarmcns" / "skills" / "eos-demo" / "SKILL.md").write_text(
        "---\nname: eos-demo\ndescription: Short pointer.\n---\n\nBody.\n", encoding="utf-8"
    )
    ok_errors: list[str] = []
    inv.check_always_on_context_budget(ok_errors, repo_root=fixture)
    assert ok_errors == []

    # 3. Negative: exceeding each byte ceiling fails with explicit error
    for rel, limit in inv.ALWAYS_ON_CONTEXT_BYTE_CEILINGS:
        bad_root = tmp_path / f"over_{Path(rel).name}_{limit}"
        shutil.copytree(fixture, bad_root)
        (bad_root / rel).write_bytes(b"x" * (limit + 1))
        errs: list[str] = []
        inv.check_always_on_context_budget(errs, repo_root=bad_root)
        assert len(errs) == 1 and rel in errs[0] and "context budget" in errs[0].lower()

    # 4. Negative: missing YAML frontmatter & individual SKILL.md frontmatter > 450 chars
    bad_fm_root = tmp_path / "bad_fm"
    shutil.copytree(fixture, bad_fm_root)
    (bad_fm_root / "plugins" / "antigravity-swarmcns" / "skills" / "eos-demo" / "SKILL.md").write_text(
        "# No frontmatter\n", encoding="utf-8"
    )
    fm_errs: list[str] = []
    inv.check_always_on_context_budget(fm_errs, repo_root=bad_fm_root)
    assert len(fm_errs) == 1 and "missing valid YAML frontmatter" in fm_errs[0]

    over_skill_root = tmp_path / "over_skill"
    shutil.copytree(fixture, over_skill_root)
    long_desc = "x" * 440
    (over_skill_root / "plugins" / "antigravity-swarmcns" / "skills" / "eos-demo" / "SKILL.md").write_text(
        f"---\nname: eos-demo\ndescription: {long_desc}\n---\n", encoding="utf-8"
    )
    skill_errs: list[str] = []
    inv.check_always_on_context_budget(skill_errs, repo_root=over_skill_root)
    assert len(skill_errs) == 1 and "450 char ceiling" in skill_errs[0]

    # 5. Negative: total skill frontmatter > 5,000 chars across multiple <= 450-char skills
    over_total_root = tmp_path / "over_total"
    shutil.copytree(fixture, over_total_root)
    skills_base = over_total_root / "plugins" / "antigravity-swarmcns" / "skills"
    for i in range(13):
        sdir = skills_base / f"eos-extra-{i:02d}"
        sdir.mkdir(parents=True, exist_ok=True)
        (sdir / "SKILL.md").write_text(
            f"---\nname: eos-extra-{i:02d}\ndescription: {'y' * 380}\n---\n",
            encoding="utf-8",
        )
    tot_errs: list[str] = []
    inv.check_always_on_context_budget(tot_errs, repo_root=over_total_root)
    assert any("total plugin skill YAML frontmatter" in e and "5,000 char ceiling" in e for e in tot_errs)


def test_unified_secret_hygiene_and_v193_post_guards_ratchets(tmp_path: Path) -> None:
    # 1. check_public_secret_hygiene passes on real REPO_ROOT and catches new canonical tokens on fixture
    repo_sec_errs: list[str] = []
    inv.check_public_secret_hygiene(repo_sec_errs, repo_root=REPO_ROOT)
    assert repo_sec_errs == []

    sec_fixture = tmp_path / "sec_repo"
    (sec_fixture / "docs").mkdir(parents=True)
    # Benign doc placeholders are allowed
    (sec_fixture / "docs" / "guide.md").write_text(
        "Example DB: `postgres://user:pass@host/db` and bearer token/rate-limit/audit.\n",
        encoding="utf-8",
    )
    ok_errs: list[str] = []
    inv.check_public_secret_hygiene(ok_errs, repo_root=sec_fixture)
    assert ok_errs == []

    # Real/synthetic canonical token families MUST be caught
    (sec_fixture / "docs" / "leaks.md").write_text(
        "\n".join(
            [
                "a=" + "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12",
                "b=" + "sk-ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12",
                "c=" + "sntrys_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456",
                "d=" + "lin_api_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456",
                "e=" + "ntn_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456",
                "f=" + "whsec_" + "AbCdEfGhIjKlMnOpQrStUvWxYz1234",
                "g=" + "postgres://" + "produser:RealSecretPass99@db.prod.example.com:5432/app",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    leak_errs: list[str] = []
    inv.check_public_secret_hygiene(leak_errs, repo_root=sec_fixture)
    assert len(leak_errs) == 7

    # 2. check_v193_privacy_post_guards passes on real REPO_ROOT and catches missing guards
    post_errs: list[str] = []
    inv.check_v193_privacy_post_guards(post_errs, repo_root=REPO_ROOT)
    assert post_errs == []

    bad_site_root = tmp_path / "bad_site_repo"
    (bad_site_root / "framework").mkdir(parents=True)
    (bad_site_root / "framework" / "cns_site.py").write_text(
        "class Handler:\n"
        "    def _handle_post(self):\n"
        "        if not self._check_host():\n"
        "            return\n"
        "        if route_path == '/api/privacy/posture':\n"
        "            return\n",
        encoding="utf-8",
    )
    bad_post_errs: list[str] = []
    inv.check_v193_privacy_post_guards(bad_post_errs, repo_root=bad_site_root)
    assert any("missing _check_csrf()" in e for e in bad_post_errs)
    assert any("missing ctx.writable guard" in e for e in bad_post_errs)
    assert any("missing POST route '/api/privacy/exception'" in e for e in bad_post_errs)
    assert any("missing POST route '/api/privacy/exception-revoke'" in e for e in bad_post_errs)
