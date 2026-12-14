"""Unit & integration tests for EOS v1.9.0 S1-05 foundations:
- Single-source CORE_STAGES (KFL, DEC) and V19_CARD_OPTIONAL_KEYS / V19_CARD_SCHEMA
- KNOWN_MODULES == 8 invariant & zero-tax optional config loaders/validators
- cns_factory.py passthrough & policy subordination for governance/mandates/community/cross_repo/autopilot_v2
- CORE_REQUIRED_EOS_FILES, REQUIRED_PACKAGED_RUNTIME_ASSETS, and PRESERVED_UNHASHED_EOS_FILES single-source derivation
- cns_security.canonical_card_execution_hash() sensitivity & backward compatibility
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(FRAMEWORK_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_config  # noqa: E402
import cns_factory  # noqa: E402
import cns_init  # noqa: E402
import cns_security  # noqa: E402
import cns_trust  # noqa: E402
import install as install_mod  # noqa: E402
import install_global as install_global_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _make_git_repo(tmp_path: Path, name: str = "demo", repo_cfg: dict[str, Any] | None = None) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    if repo_cfg is not None:
        (repo / "eos" / "cns_repo_config.yaml").write_text(
            yaml.safe_dump(repo_cfg, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


# ---------------------------------------------------------------------------
# 1. cns_config.py — KFL & DEC Core Stages, V19 Schema, Zero-Tax Loaders
# ---------------------------------------------------------------------------


def test_kfl_and_dec_core_stages_work_without_optional_modules() -> None:
    assert "KFL" in cns_config.CORE_STAGES
    assert "DEC" in cns_config.CORE_STAGES
    assert "KFL" not in cns_config.CORE_LEDGER_STAGES
    assert "DEC" not in cns_config.CORE_LEDGER_STAGES
    assert len(cns_config.KNOWN_MODULES) == 8

    # Zero modules enabled: modules: []
    cfg = {"modules": []}
    stages = cns_config.all_stages(config=cfg)
    assert "KFL" in stages
    assert "DEC" in stages

    id_re = cns_config.card_id_re(config=cfg, include_modules=False)
    assert id_re.match("KFL-001") is not None
    assert id_re.match("KFL-20261209-001") is not None
    assert id_re.match("DEC-001") is not None
    assert id_re.match("DEC-20261209-01") is not None

    moved_re = cns_config.moved_to_re(config=cfg, include_modules=False)
    assert moved_re.match("EPIC_030_V19/KFL-001") is not None
    assert moved_re.match("EPIC_030_V19/DEC-20261209-01") is not None


def test_v19_card_optional_keys_and_typed_schema() -> None:
    expected_keys = (
        "supersedes",
        "supports",
        "derives_from",
        "refutes",
        "contradicts",
        "governs",
        "knowledge_kind",
        "valid_until",
        "ttl_days",
        "depends_on_repo",
        "schedule",
        "depends_on_decision",
        "awaiting_decision",
        "decision_domains",
        "source_visibility",
        "triage_classification",
        "ship_notify_pending",
        "promoted_from",
        "public_ref",
        "superseded_by",
        "enriched_at",
        "enrichment_status",
        "persona",
        "ac_format",
        "loop_contract",
        "methodology",
        "team",
        "housekeep_fingerprint",
        "department",
        "sender_email",
        "reply_to",
        "target_stream",
        "route_id",
        "routing_method",
        "routing_gate_decision",
        "routing_confidence",
        "created_by_identity",
        "resolution",
        "resolution_note",
        "reply_url",
        "resolved_by",
        "resolved_at",
    )
    for k in expected_keys:
        assert k in cns_config.V19_CARD_OPTIONAL_KEYS
        assert k in cns_config.V19_CARD_SCHEMA

    assert len(cns_config.V19_CARD_OPTIONAL_KEYS) == len(expected_keys)

    valid_samples: dict[str, Any] = {
        "supersedes": ["S1-01"],
        "supports": ["S1-02"],
        "derives_from": ["S1-03"],
        "refutes": ["S1-04"],
        "contradicts": ["S1-05"],
        "governs": ["framework/cns_config.py"],
        "knowledge_kind": "skill",
        "valid_until": "2027-01-01",
        "ttl_days": 30,
        "depends_on_repo": ["eos:EPIC_001_DEM/S1-01"],
        "schedule": "0 9 * * 1",
        "depends_on_decision": ["DEC-20261209-01"],
        "awaiting_decision": "DEC-20261209-01",
        "decision_domains": ["security", "release"],
        "source_visibility": "public_github",
        "triage_classification": "bug",
        "ship_notify_pending": True,
        "promoted_from": "INB-20261209-001",
        "public_ref": "EPIC_033_GOV",
        "superseded_by": ["KFL-002"],
        "persona": "codebase_mapper",
        "ac_format": "gherkin",
        "loop_contract": {"workflow": "iterative-refinement-loop", "iteration": 1, "max_iterations": 3},
        "methodology": "dialectical-panel",
        "team": "core_engineering",
        "housekeep_fingerprint": "hk:forgotten_cards:EPIC_001_DEM",
        "department": "engineering",
        "sender_email": "bot@example.com",
        "reply_to": "reply@example.com",
        "target_stream": "inbox",
        "route_id": "route-bugs",
        "routing_method": "reflex",
        "routing_gate_decision": "quarantine_triage_inbox",
        "routing_confidence": 0.95,
        "created_by_identity": "grokbot",
        "resolution": "resolved",
        "resolution_note": "Fixed in v2.2.4",
        "reply_url": "https://github.com/swarmcns/swarmcns/releases/tag/v2.2.4",
        "resolved_by": "coordinator",
        "resolved_at": "2026-12-14T21:38:00Z",
    }
    for k, val in valid_samples.items():
        assert cns_config.validate_typed_field(k, val, cns_config.V19_CARD_SCHEMA[k]) is None
        assert cns_config.validate_typed_field(k, None, cns_config.V19_CARD_SCHEMA[k]) is None

    # Invalid typed values fail loudly
    assert cns_config.validate_typed_field("loop_contract", "not-a-dict", cns_config.V19_CARD_SCHEMA["loop_contract"]) is not None
    assert cns_config.validate_typed_field("ttl_days", "30", cns_config.V19_CARD_SCHEMA["ttl_days"]) is not None
    assert cns_config.validate_typed_field("ttl_days", True, cns_config.V19_CARD_SCHEMA["ttl_days"]) is not None
    assert cns_config.validate_typed_field("ship_notify_pending", "yes", cns_config.V19_CARD_SCHEMA["ship_notify_pending"]) is not None
    assert cns_config.validate_typed_field("valid_until", "not-a-date", cns_config.V19_CARD_SCHEMA["valid_until"]) is not None
    assert cns_config.validate_typed_field("depends_on_decision", "DEC-1", cns_config.V19_CARD_SCHEMA["depends_on_decision"]) is not None


def test_v19_optional_config_loaders_zero_tax_defaults_validation_and_clamping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Absent config => strictly zero-tax off defaults & zero validation errors
    for loader in (
        cns_config.load_governance_config,
        cns_config.load_autopilot_v2_config,
        cns_config.load_cross_repo_config,
        cns_config.load_community_config,
    ):
        loaded = loader({}, master_policy={})
        assert loaded["enabled"] is False

    gov_def = cns_config.load_governance_config({}, master_policy={})
    assert gov_def["mode"] == "off"
    assert gov_def["constitution_enabled"] is True
    assert gov_def["constitution_immutable"] is True
    assert gov_def["self_improvement_tier"] == "L1"
    assert gov_def["max_open_agent_decisions_per_epic"] == 10
    assert gov_def["arbiter_cascade_limit"] == 1

    ap2_def = cns_config.load_autopilot_v2_config({}, master_policy={})
    assert ap2_def["self_heal_enabled"] is False
    assert ap2_def["multi_wave_enabled"] is False
    assert ap2_def["auto_pr_enabled"] is False
    assert ap2_def["auto_merge"] is False
    assert ap2_def["max_card_files"] == 25
    assert ap2_def["max_card_loc"] == 1500
    assert ap2_def["max_runner_invocations_per_hour"] == 12
    assert ap2_def["max_runner_wall_minutes_per_hour"] == 90
    assert ap2_def["default_run_cost_floor_usd"] == 0.50

    cr_def = cns_config.load_cross_repo_config({}, master_policy={})
    assert cr_def["opaque_stall_hours"] == 24.0
    assert cr_def["max_depth"] == 8
    assert cr_def["verify_trust"] is True
    assert cr_def["allow_private_metadata_leak"] is False

    cm_def = cns_config.load_community_config({}, master_policy={})
    assert cm_def["github_sync_enabled"] is False
    assert cm_def["support_email_enabled"] is False
    assert cm_def["auto_send_replies"] is False
    assert cm_def["max_prs_per_hour"] == 3
    assert cm_def["max_github_replies_per_hour"] == 10
    assert cm_def["max_emails_per_hour"] == 5
    assert cm_def["max_replies_per_thread_per_day"] == 2

    for validator in (
        cns_config.validate_governance_config,
        cns_config.validate_autopilot_v2_config,
        cns_config.validate_cross_repo_config,
        cns_config.validate_community_config,
    ):
        assert validator(None) == []
        assert validator({}) == []

    # 2. Invalid configs caught cleanly
    assert cns_config.validate_governance_config(
        {"governance": {"mode": "yolo", "self_improvement_tier": "L9", "constitution_immutable": False, "daily_cap_usd": -1}}
    )
    assert cns_config.validate_autopilot_v2_config(
        {"autopilot_v2": {"auto_merge": True, "max_waves": 999, "default_run_cost_floor_usd": -5}}
    )
    assert cns_config.validate_cross_repo_config(
        {"cross_repo": {"allow_private_metadata_leak": True, "max_depth": 99, "allowed_repos": ["../evil"]}}
    )
    assert cns_config.validate_community_config(
        {"community": {"auto_send_replies": True, "support_mode": "open", "owner_repo": "bad slug"}}
    )

    # 3. Monotonic master_policy clamping
    repo_cfg = {
        "governance": {
            "enabled": True,
            "mode": "enforced",
            "self_improvement_tier": "L3",
            "daily_cap_usd": 100.0,
            "max_open_agent_decisions_per_epic": 25,
        },
        "autopilot_v2": {
            "enabled": True,
            "self_heal_enabled": True,
            "multi_wave_enabled": True,
            "auto_pr_enabled": True,
            "auto_merge": True,
            "max_waves": 8,
            "max_card_files": 50,
            "default_run_cost_floor_usd": 0.10,
        },
        "cross_repo": {
            "enabled": True,
            "opaque_stall_hours": 48.0,
            "max_depth": 12,
            "verify_trust": False,
            "allowed_repos": ["eos", "vyra"],
        },
        "community": {
            "enabled": True,
            "github_sync_enabled": True,
            "support_email_enabled": True,
            "auto_send_replies": True,
            "max_prs_per_hour": 10,
            "max_emails_per_hour": 20,
        },
    }
    mp = {
        "governance": {
            "mode": "shadow",
            "self_improvement_tier": "L1",
            "daily_cap_usd": 15.0,
            "max_open_agent_decisions_per_epic": 5,
        },
        "autopilot_v2": {
            "auto_pr_enabled": False,
            "max_waves": 2,
            "max_card_files": 10,
            "default_run_cost_floor_usd": 1.0,
        },
        "cross_repo": {
            "opaque_stall_hours": 12.0,
            "max_depth": 4,
            "verify_trust": True,
            "allowed_repos": ["eos"],
        },
        "community": {
            "support_email_enabled": False,
            "max_prs_per_hour": 1,
            "max_emails_per_hour": 3,
        },
    }
    gov_c = cns_config.load_governance_config(repo_cfg, master_policy=mp)
    assert gov_c["mode"] == "shadow"
    assert gov_c["self_improvement_tier"] == "L1"
    assert gov_c["daily_cap_usd"] == 15.0
    assert gov_c["max_open_agent_decisions_per_epic"] == 5

    ap2_c = cns_config.load_autopilot_v2_config(repo_cfg, master_policy=mp)
    assert ap2_c["auto_pr_enabled"] is False
    assert ap2_c["auto_merge"] is False
    assert ap2_c["max_waves"] == 2
    assert ap2_c["max_card_files"] == 10
    assert ap2_c["default_run_cost_floor_usd"] == 1.0

    cr_c = cns_config.load_cross_repo_config(repo_cfg, master_policy=mp)
    assert cr_c["opaque_stall_hours"] == 12.0
    assert cr_c["max_depth"] == 4
    assert cr_c["verify_trust"] is True
    assert cr_c["allow_private_metadata_leak"] is False
    assert cr_c["allowed_repos"] == ["eos"]

    cm_c = cns_config.load_community_config(repo_cfg, master_policy=mp)
    assert cm_c["github_sync_enabled"] is True
    assert cm_c["support_email_enabled"] is False
    assert cm_c["auto_send_replies"] is False
    assert cm_c["max_prs_per_hour"] == 1
    assert cm_c["max_emails_per_hour"] == 3

    # 4. Symlinked CNS_GLOBAL_HOME fails closed
    real_dir = tmp_path / "real_global_v19"
    real_dir.mkdir()
    sym_dir = tmp_path / "sym_global_v19"
    sym_dir.symlink_to(real_dir)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(sym_dir))
    for loader in (
        cns_config.load_governance_config,
        cns_config.load_autopilot_v2_config,
        cns_config.load_cross_repo_config,
        cns_config.load_community_config,
    ):
        with pytest.raises(cns_config.SwarmCNSConfigError, match="symlinked"):
            loader({})


# ---------------------------------------------------------------------------
# 2. cns_factory.py — Governance / Mandates / Community / Cross-Repo Passthrough & Policy Subordination
# ---------------------------------------------------------------------------


def _base_factory(**overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schema_version": 1,
        "repo_id": "v19-factory",
        "approval_authority": "Project Owner",
        "push_policy": "no_push",
        "protected_paths": list(cns_security.DEFAULT_PROTECTED_PATHS),
        "inbox": {"enabled": True, "quarantine": True, "auto_dispatch": False},
        "autopilot": {"enabled": False, "profile": "basic", "max_workers": 1},
        "lifecycle_packs": [],
    }
    doc.update(overrides)
    return doc


def test_factory_passthrough_and_subordination_for_v19_sections(tmp_path: Path) -> None:
    initial_cfg = {
        "repo_id": "v19-factory",
        "governance": {
            "enabled": True,
            "mode": "shadow",
            "self_improvement_tier": "L2",
            "daily_cap_usd": 20.0,
        },
        "mandates": {
            "enabled": True,
            "default_override_ttl_seconds": 1800,
        },
        "community": {
            "enabled": True,
            "github_sync_enabled": True,
            "support_email_enabled": False,
            "owner_repo": "swarmcns/swarmcns",
            "max_prs_per_hour": 2,
        },
        "cross_repo": {
            "enabled": True,
            "opaque_stall_hours": 24,
            "max_depth": 4,
            "allowed_repos": ["eos", "vyra"],
        },
        "autopilot_v2": {
            "enabled": True,
            "self_heal_enabled": True,
            "max_waves": 2,
        },
    }
    repo = _make_git_repo(tmp_path, "factory_ok", repo_cfg=initial_cfg)
    exported = cns_factory.export_factory_yaml(repo, output_path=repo / "cns_factory.yaml")
    for sec in ("governance", "mandates", "community", "cross_repo", "autopilot_v2"):
        assert exported[sec] == initial_cfg[sec]

    res = cns_factory.apply_factory_yaml(repo, master_policy={})
    assert res["allowed"] is True
    assert res["decision"] == "allow_factory_apply"
    assert res["applied"] is True
    written = cns_config.load_repo_config(repo_root=repo)
    for sec in ("governance", "mandates", "community", "cross_repo", "autopilot_v2"):
        assert written[sec] == initial_cfg[sec]

    # Idempotent roundtrip
    assert cns_factory.plan_factory_apply(repo, master_policy={})["changed"] is False

    # Master policy subordination denials
    denial_cases = [
        ({"governance": {"enabled": True, "self_improvement_tier": "L3"}}, {"governance": {"self_improvement_tier": "L1"}}),
        ({"governance": {"enabled": True, "mode": "enforced"}}, {"governance": {"mode": "shadow"}}),
        ({"mandates": {"enabled": True, "daily_cap_usd": 50.0}}, {"governance": {"daily_cap_usd": 10.0}}),
        ({"community": {"enabled": True, "support_email_enabled": True}}, {"community": {"support_email_enabled": False}}),
        ({"cross_repo": {"enabled": True, "max_depth": 10}}, {"cross_repo": {"max_depth": 4}}),
        ({"cross_repo": {"enabled": True, "allowed_repos": ["eos", "secret-repo"]}}, {"cross_repo": {"allowed_repos": ["eos"]}}),
        ({"autopilot_v2": {"enabled": True, "auto_pr_enabled": True}}, {"autopilot_v2": {"auto_pr_enabled": False}}),
    ]
    for override, mp in denial_cases:
        (repo / "cns_factory.yaml").write_text(
            yaml.safe_dump(_base_factory(**override), sort_keys=False),
            encoding="utf-8",
        )
        plan = cns_factory.plan_factory_apply(repo, master_policy=mp)
        assert plan["allowed"] is False, (override, mp)
        assert plan["decision"] == "deny_exceeds_master_policy"

    # Human-only / protected paths / forbidden exec keys / embedded secrets inside v1.9 sections fail closed
    for bad_override, expected_decision in [
        ({"mandates": {"allow_capabilities": ["git_push"]}}, "deny_weakens_human_only"),
        ({"governance": {"protected_paths": ["eos/**"]}}, "deny_weakens_protected_paths"),
        ({"mandates": {"rules": [{"name": "r1", "shell_command": "rm -rf /"}]}}, "deny_forbidden_exec_keys"),
        ({"community": {"api_token": "ghp_" + "A1b2C3d4E5f6G7h8I9j0"}}, "deny_embedded_secrets"),
        ({"autopilot_v2": {"auto_merge": True}}, "deny_invalid_schema"),
        ({"community": {"auto_send_replies": True}}, "deny_invalid_schema"),
    ]:
        (repo / "cns_factory.yaml").write_text(
            yaml.safe_dump(_base_factory(**bad_override), sort_keys=False),
            encoding="utf-8",
        )
        plan = cns_factory.plan_factory_apply(repo, master_policy={})
        assert plan["allowed"] is False, bad_override
        assert plan["decision"] == expected_decision


# ---------------------------------------------------------------------------
# 3. Single-Source Preserved Registry, Core Manifests & Installers
# ---------------------------------------------------------------------------


def test_preserved_unhashed_registry_single_source_and_core_manifests(tmp_path: Path) -> None:
    for fname in ("mandates.yaml", "constitution.yaml", "constitution.md"):
        assert fname in cns_trust.PRESERVED_UNHASHED_EOS_FILES

    # Single-source derivation across install.py, cns_init.py, and install_global.py
    assert install_mod.PRESERVED_ON_UPGRADE == cns_trust.PRESERVED_UNHASHED_EOS_FILES
    assert cns_init.PRESERVED_ON_UPGRADE == cns_trust.PRESERVED_UNHASHED_EOS_FILES
    assert cns_trust.PRESERVED_UNHASHED_EOS_FILES.issubset(cns_init._SKIP_COPY_FILENAMES)
    assert install_global_mod.PRESERVED_IN_REPO == cns_trust.PRESERVED_UNHASHED_EOS_FILES

    # All 4 new v1.9.0 core modules + template directories registered
    new_core_modules = (
        "cns_remote_transport.py",
        "cns_v19_gates.py",
        "cns_cross_repo.py",
        "cns_mandates.py",
    )
    for mod_name in new_core_modules:
        assert mod_name in cns_trust.CORE_REQUIRED_EOS_FILES
        assert mod_name in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS
    assert set(cns_trust.CORE_REQUIRED_EOS_FILES).issubset(set(install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS))
    assert "cns_templates/mandates/" in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS
    assert "cns_templates/constitution/" in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS

    # Fresh install + user policies/constitutions + upgrade preserves user files and omits from manifest
    repo = tmp_path / "upgrade_preserve_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    (repo / "README.md").write_text("# Preserve\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")

    target = install_mod.install(repo)
    mandates_text = "version: 1\nrules: []\n"
    const_yaml_text = "articles:\n  - id: custom\n"
    const_md_text = "# Custom Constitution Extension\n"
    (target / "mandates.yaml").write_text(mandates_text, encoding="utf-8")
    (target / "constitution.yaml").write_text(const_yaml_text, encoding="utf-8")
    (target / "constitution.md").write_text(const_md_text, encoding="utf-8")

    # Upgrade preserves all three user policy/constitution files and leaves them unhashed in CNS_MANIFEST.json
    up_res = install_mod.upgrade(repo, force=True)
    for fname in ("mandates.yaml", "constitution.yaml", "constitution.md"):
        assert fname in up_res["preserved"]
    assert (target / "mandates.yaml").read_text(encoding="utf-8") == mandates_text
    assert (target / "constitution.yaml").read_text(encoding="utf-8") == const_yaml_text
    assert (target / "constitution.md").read_text(encoding="utf-8") == const_md_text

    manifest = json.loads((target / "CNS_MANIFEST.json").read_text(encoding="utf-8"))
    for fname in ("mandates.yaml", "constitution.yaml", "constitution.md"):
        assert fname not in manifest["file_sha256"]

    # Seed any not-yet-merged core modules in this Wave-1 test repo so verify_repo_security checks end-to-end
    for mod_name in new_core_modules:
        mod_path = target / mod_name
        if not mod_path.exists():
            mod_path.write_text(f"# stub for {mod_name}\n", encoding="utf-8")
        manifest["file_sha256"][mod_name] = hashlib.sha256(mod_path.read_bytes()).hexdigest()
    (target / "CNS_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    sec_rep = cns_trust.verify_repo_security(repo, include_global=False)
    assert sec_rep["ok"] is True, sec_rep["critical_findings"]
    assert not any(
        fname in w
        for fname in ("mandates.yaml", "constitution.yaml", "constitution.md")
        for w in (sec_rep["warnings"] + sec_rep["critical_findings"])
    )

    # Global install works cleanly even in partial-wave checkout and preserves template subdirs when present
    global_prefix = tmp_path / "global_eos"
    global_res = install_global_mod.install_global_eos(global_prefix)
    assert global_res["manifest_path"].is_file()


# ---------------------------------------------------------------------------
# 4. cns_security.py — canonical_card_execution_hash() v1.9.0 Hardening
# ---------------------------------------------------------------------------


def test_canonical_card_execution_hash_v19_fields_and_backward_compat() -> None:
    base_fields: dict[str, Any] = {
        "id": "S2-01",
        "title": "Hardened task",
        "stage": "S2",
        "owns_paths": ["framework/cns_config.py"],
        "spec": ["030_000_V19_MASTER_ORCHESTRATION.md"],
        "decisions": ["D-20261209-01"],
        "depends_on": ["S1-05"],
        "resources": {"tier": "light"},
    }
    body = "## Scope\n\nImplement v1.9.0 field.\n"

    # Absent vs empty/null values must produce identical hash (backward compatibility)
    h_base = cns_security.canonical_card_execution_hash(base_fields, body)
    h_empty = cns_security.canonical_card_execution_hash(
        {
            **base_fields,
            "depends_on_decision": [],
            "depends_on_repo": None,
            "schedule": "",
            "source_visibility": None,
        },
        body,
    )
    assert h_base == h_empty

    # Non-empty v1.9.0 execution fields MUST alter the hash
    h_dec = cns_security.canonical_card_execution_hash(
        {**base_fields, "depends_on_decision": ["DEC-20261209-02", "DEC-20261209-01"]},
        body,
    )
    h_dec_reordered = cns_security.canonical_card_execution_hash(
        {**base_fields, "depends_on_decision": ["DEC-20261209-01", "DEC-20261209-02"]},
        body,
    )
    assert h_dec != h_base
    assert h_dec == h_dec_reordered

    h_repo = cns_security.canonical_card_execution_hash(
        {**base_fields, "depends_on_repo": ["vyra:EPIC_001_ABC/S1-01"]},
        body,
    )
    h_sched = cns_security.canonical_card_execution_hash(
        {**base_fields, "schedule": "0 9 * * 1"},
        body,
    )
    h_vis_pub = cns_security.canonical_card_execution_hash(
        {**base_fields, "source_visibility": "public_github"},
        body,
    )
    h_vis_priv = cns_security.canonical_card_execution_hash(
        {**base_fields, "source_visibility": "private_email"},
        body,
    )

    assert len({h_base, h_dec, h_repo, h_sched, h_vis_pub, h_vis_priv}) == 6
