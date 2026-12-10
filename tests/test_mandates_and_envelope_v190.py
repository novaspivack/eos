"""Comprehensive tests for EOS v1.9.0 Unified Governance Engine, Default AI Constitution
(Layer 0.5), Decision Ledger, Causal Rollback Planner, Policy Studio & L0..L4 Envelope.
"""

from __future__ import annotations

import os
import stat
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_blueprints  # noqa: E402
import eos_mandates  # noqa: E402
import eos_orchestrator  # noqa: E402
import eos_v19_gates  # noqa: E402
import epic as epic_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_MASTER_POLICY_PATH", raising=False)
    eos_mandates.clear_governance_cache()
    epic_mod.clear_path_caches()
    return fake_home


def _make_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    (repo / ".git").mkdir(parents=True, exist_ok=True)
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "src").mkdir(parents=True, exist_ok=True)
    return repo


def _assert_0600_all_local(repo: Path) -> None:
    local_dir = repo / ".eos-local"
    if not local_dir.exists():
        return
    for p in local_dir.rglob("*"):
        if p.is_file() and os.name != "nt":
            mode = stat.S_IMODE(p.stat().st_mode)
            assert mode == 0o600, f"Expected 0o600 on {p}, got 0o{mode:03o}"


# ---------------------------------------------------------------------------
# 1. Constitutional Walls, Immutable Paths & L0..L4 Classification
# ---------------------------------------------------------------------------


def test_constitutional_walls_immutable_paths_and_tier_classification() -> None:
    expected_walls = {
        "eos_policy_activate",
        "eos_mandate_steer",
        "eos_decision_resolve_human",
        "eos_decision_rollback",
        "live_outbound_send",
        "merge_to_main",
        "release_publish",
        "modify_constitution",
        "modify_layer0_gates",
    }
    assert expected_walls <= eos_mandates.CONSTITUTIONAL_HUMAN_ONLY_WALLS
    for w in expected_walls:
        assert eos_mandates.is_constitutional_human_only_wall(w)
        assert eos_orchestrator.is_root_human_escape(w)

    expected_immut = {
        "eos/constitution.yaml",
        "eos/constitution.md",
        "EOS_AI_CONSTITUTION.md",
        "eos_ai_constitution.yaml",
        "eos/mandates.yaml",
        "framework/eos_v19_gates.py",
        "framework/eos_mandates.py",
        "framework/eos_autopilot_kernel.py",
        "framework/eos_trust.py",
        "framework/eos_proof.py",
        "framework/eos_remote_transport.py",
        "framework/eos_cross_repo.py",
    }
    assert expected_immut <= set(eos_mandates.CONSTITUTIONAL_IMMUTABLE_PATHS)
    for p in expected_immut:
        assert eos_mandates.is_constitutional_immutable_path(p)

    assert eos_mandates.classify_artifact_path("eos/constitution.yaml") == "L0"
    assert eos_mandates.classify_artifact_path("framework/eos_v19_gates.py") == "L0"
    assert eos_mandates.classify_artifact_path("../escape.py") == "L0"
    assert eos_mandates.classify_artifact_path("/etc/passwd") == "L0"
    assert eos_mandates.classify_artifact_path("eos/mandates.yaml") == "L4"
    assert eos_mandates.classify_artifact_path("specs/EPIC_030_V19/_eos/work/S2-01a.md") == "L3"
    assert eos_mandates.classify_artifact_path(".eos-local/policy_proposals.json") == "L2"
    assert eos_mandates.classify_artifact_path("src/app.py") == "L1"
    assert eos_mandates.classify_artifact_path("tests/test_app.py") == "L1"


# ---------------------------------------------------------------------------
# 2. Zero-Tax Default, 4-Layer Precedence, Hot-Reload & Fail-Closed
# ---------------------------------------------------------------------------


def test_zero_tax_and_default_constitution_layer_05(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "zerotax")
    assert eos_mandates.is_governance_configured(repo) is False
    gov = eos_mandates.load_effective_governance(repo)
    assert gov["ok"] is True
    assert gov["configured"] is False
    assert gov["fail_closed"] is False
    assert gov["enforcement_mode"] == "off"
    assert gov["constitution"]["layer"] == "0.5"
    assert gov["constitution"]["immutable_to_agents"] is True
    assert gov["constitution"]["fair_competition_clause"] is True
    assert len(gov["constitution"]["articles"]) == 5

    # Normal action is allowed with zero tax, while Layer 0 wall is still blocked!
    ok_ev = eos_mandates.evaluate_policy(repo, {"action": "run_tests", "path": "tests/test_a.py"})
    assert ok_ev["allowed"] is True
    assert ok_ev["gate_decision"] == "execute_allowed"

    wall_ev = eos_mandates.evaluate_policy(repo, {"action": "eos_policy_activate"})
    assert wall_ev["allowed"] is False
    assert wall_ev["gate_decision"] == "deny_constitutional_or_layer0_wall"


def test_four_layer_monotonic_precedence_and_hot_reload(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _make_repo(tmp_path, "layered")
    master_p = tmp_path / "master_policy.yaml"
    master_p.write_text(
        yaml.safe_dump(
            {
                "enforcement_mode": "enforced",
                "self_improvement_tier": "L2",
                "dials": {
                    "daily_cap_usd": 30.0,
                    "spend_cap_hourly_usd": 10.0,
                    "max_workers": 3,
                    "max_waves": 2,
                    "auto_pr": "draft",
                },
                "rules": [
                    {
                        "id": "master-cosign-workflows",
                        "description": "Require cosign on workflows",
                        "verdict": "require_cosign",
                        "when": {"field": "path", "op": "startswith_ci", "value": ".github/"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(master_p))

    # Layer 2: eos/mandates.yaml attempts to widen dials & downgrade to shadow -> clamped by master!
    (repo / "eos" / "mandates.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "enforcement_mode": "shadow",
                "self_improvement_tier": "L3",
                "dials": {
                    "daily_cap_usd": 100.0,
                    "spend_cap_hourly_usd": 50.0,
                    "max_workers": 8,
                    "max_waves": 5,
                    "auto_pr": "draft",
                },
                "rules": [
                    {
                        "id": "repo-hold-release",
                        "description": "Hold release stage",
                        "verdict": "hold_for_human",
                        "when": {"field": "stage", "op": "eq", "value": "REL"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    # Layer 2b: private dept policy under 0o600
    priv_dir = repo / ".eos-local" / "private" / "policies"
    priv_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(repo / ".eos-local", 0o700)
    os.chmod(repo / ".eos-local" / "private", 0o700)
    os.chmod(priv_dir, 0o700)
    priv_pol = priv_dir / "crm.yaml"
    priv_pol.write_text(
        yaml.safe_dump(
            {
                "dials": {"max_workers": 2, "auto_pr": "off"},
                "private_departments": ["crm"],
                "rules": [
                    {
                        "id": "priv-deny-crm-public",
                        "description": "Deny CRM public export",
                        "verdict": "deny",
                        "when": {
                            "all": [
                                {"field": "department", "op": "eq", "value": "crm"},
                                {"field": "visibility", "op": "eq", "value": "public"},
                            ]
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    os.chmod(priv_pol, 0o600)

    assert eos_mandates.is_governance_configured(repo) is True
    gov1 = eos_mandates.load_effective_governance(repo)
    assert gov1["hot_reloaded"] is True
    assert gov1["enforcement_mode"] == "enforced"
    assert gov1["self_improvement_tier"] == "L2"  # clamped from L3 to Master's L2
    assert gov1["dials"]["daily_cap_usd"] == 30.0
    assert gov1["dials"]["spend_cap_hourly_usd"] == 10.0
    assert gov1["dials"]["max_workers"] == 2  # clamped by private dept policy
    assert gov1["dials"]["max_waves"] == 2
    assert gov1["dials"]["auto_pr"] == "off"  # clamped by private dept policy
    assert "crm" in gov1["private_departments"]

    # Second read hits stat cache
    gov2 = eos_mandates.load_effective_governance(repo)
    assert gov2["hot_reloaded"] is False

    # Mutating eos/mandates.yaml triggers zero-restart hot reload
    time.sleep(0.02)
    (repo / "eos" / "mandates.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "enforcement_mode": "enforced",
                "dials": {"daily_cap_usd": 12.0, "spend_cap_hourly_usd": 4.0},
                "rules": [],
            }
        ),
        encoding="utf-8",
    )
    gov3 = eos_mandates.load_effective_governance(repo)
    assert gov3["hot_reloaded"] is True
    assert gov3["dials"]["daily_cap_usd"] == 12.0
    assert gov3["dials"]["spend_cap_hourly_usd"] == 4.0


def test_fail_closed_on_symlink_or_corrupt_yaml_or_unsafe_mode(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "failclosed")
    outside = tmp_path / "outside.yaml"
    outside.write_text("enforcement_mode: shadow\nrules: []\n", encoding="utf-8")
    (repo / "eos" / "mandates.yaml").symlink_to(outside)

    gov = eos_mandates.load_effective_governance(repo)
    assert gov["fail_closed"] is True
    assert gov["all_human"] is True
    assert gov["default_verdict"] == "hold_for_human"
    assert gov["dials"]["max_workers"] == 0

    ev = eos_mandates.evaluate_policy(repo, {"action": "run_tests"})
    assert ev["gate_decision"] == "deny_policy_parse_or_fail_closed"
    assert ev["blocked"] is True

    # Also test corrupt YAML
    (repo / "eos" / "mandates.yaml").unlink()
    (repo / "eos" / "mandates.yaml").write_text("::: [unclosed yaml", encoding="utf-8")
    eos_mandates.clear_governance_cache()
    gov_bad = eos_mandates.load_effective_governance(repo)
    assert gov_bad["fail_closed"] is True
    assert gov_bad["all_human"] is True

    # Also test unsafe permissions on .eos-local/mandate_overrides.json
    (repo / "eos" / "mandates.yaml").write_text("schema_version: 1\nrules: []\n", encoding="utf-8")
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    ov_path = local_dir / "mandate_overrides.json"
    ov_path.write_text('{"schema_version": 1, "overrides": []}', encoding="utf-8")
    os.chmod(ov_path, 0o644)
    eos_mandates.clear_governance_cache()
    gov_perm = eos_mandates.load_effective_governance(repo)
    assert gov_perm["fail_closed"] is True


# ---------------------------------------------------------------------------
# 3. Monotonic Epoch, Snapshot Ring & 3-Way Conflict Detection
# ---------------------------------------------------------------------------


def test_activate_policy_snapshot_ring_and_monotonic_restore(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "snapshots")
    p1 = {
        "schema_version": 1,
        "enforcement_mode": "shadow",
        "self_improvement_tier": "L1",
        "dials": dict(eos_mandates.DEFAULT_DIALS),
        "rules": [
            {
                "id": "r1",
                "description": "Hold auto_pr",
                "verdict": "hold_for_human",
                "when": {"field": "action", "op": "eq", "value": "auto_pr"},
            }
        ],
    }
    # Non-human or unsigned activation is rejected
    with pytest.raises(eos_mandates.MandateError, match="deny_human_only_live_policy"):
        eos_mandates.activate_policy(repo, p1, actor="agent-1", toctou_signed=True)
    with pytest.raises(eos_mandates.MandateError, match="deny_missing_toctou_signature"):
        eos_mandates.activate_policy(repo, p1, actor="human", toctou_signed=False)

    res1 = eos_mandates.activate_policy(repo, p1, actor="human", expected_mandate_epoch=1, toctou_signed=True)
    assert res1["ok"] is True
    assert res1["mandate_epoch"] == 2
    assert res1["canary_activated"] is False

    # Promote shadow -> enforced activates Wave-1 Canary Gate!
    p2 = dict(p1, enforcement_mode="enforced")
    res2 = eos_mandates.activate_policy(repo, p2, actor="human", expected_mandate_epoch=2, toctou_signed=True)
    assert res2["mandate_epoch"] == 3
    assert res2["canary_activated"] is True
    assert eos_mandates.is_canary_active(repo) is True

    gov_canary = eos_mandates.load_effective_governance(repo)
    assert gov_canary["dials"]["max_workers"] == 1
    assert gov_canary["dials"]["max_waves"] == 1

    un = eos_mandates.unlock_canary(repo, actor="human")
    assert un["mandate_epoch"] == 4
    assert eos_mandates.is_canary_active(repo) is False

    # Out-of-band edit triggers 3-way conflict on restore unless force=True
    (repo / "eos" / "mandates.yaml").write_text("# manual edit\nenforcement_mode: enforced\nrules: []\n", encoding="utf-8")
    conflict = eos_mandates.restore_policy_epoch(repo, 2, actor="human")
    assert conflict["ok"] is False
    assert conflict["conflict"] is True
    assert eos_mandates.get_mandate_epoch(repo) == 4  # unchanged on conflict

    restored = eos_mandates.restore_policy_epoch(repo, 2, actor="human", force=True)
    assert restored["ok"] is True
    assert restored["mandate_epoch"] == 5  # monotonically incremented, NEVER decremented!
    restored_yaml = yaml.safe_load((repo / "eos" / "mandates.yaml").read_text(encoding="utf-8"))
    assert restored_yaml["enforcement_mode"] == "shadow"
    _assert_0600_all_local(repo)


# ---------------------------------------------------------------------------
# 4. Predicate AST (14 Ops), Shadow Coverage Gate, TTL Steering & Cooloff
# ---------------------------------------------------------------------------


def test_all_14_predicate_operators_and_ttl_steering_and_shadow_coverage(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "predicates")
    rules = [
        {"id": "op-eq", "description": "eq", "verdict": "draft_only", "when": {"field": "action", "op": "eq", "value": "reply"}},
        {"id": "op-neq", "description": "neq", "verdict": "draft_only", "when": {"all": [{"field": "action", "op": "eq", "value": "chk"}, {"field": "actor", "op": "neq", "value": "human"}]}},
        {"id": "op-in", "description": "in", "verdict": "require_cosign", "when": {"field": "stage", "op": "in", "value": ["S5", "REL"]}},
        {"id": "op-not-in", "description": "not_in", "verdict": "draft_only", "when": {"all": [{"field": "action", "op": "eq", "value": "nchk"}, {"field": "channel", "op": "not_in", "value": ["local"]}]}},
        {"id": "op-contains", "description": "contains_ci", "verdict": "hold_for_human", "when": {"field": "branch", "op": "contains_ci", "value": "HOTFIX"}},
        {"id": "op-starts", "description": "startswith_ci", "verdict": "require_cosign", "when": {"field": "path", "op": "startswith_ci", "value": "Framework/"}},
        {"id": "op-ends", "description": "endswith_ci", "verdict": "hold_for_human", "when": {"field": "path", "op": "endswith_ci", "value": ".LEAN"}},
        {"id": "op-lt", "description": "lt", "verdict": "draft_only", "when": {"all": [{"field": "action", "op": "eq", "value": "micro"}, {"field": "diff_loc", "op": "lt", "value": 5}]}},
        {"id": "op-lte", "description": "lte", "verdict": "draft_only", "when": {"all": [{"field": "action", "op": "eq", "value": "small"}, {"field": "diff_loc", "op": "lte", "value": 10}]}},
        {"id": "op-gt", "description": "gt", "verdict": "hold_for_human", "when": {"field": "diff_loc", "op": "gt", "value": 500}},
        {"id": "op-gte", "description": "gte", "verdict": "require_cosign", "when": {"field": "diff_files", "op": "gte", "value": 10}},
        {"id": "op-exists", "description": "exists", "verdict": "draft_only", "when": {"all": [{"field": "action", "op": "eq", "value": "ex"}, {"field": "stream", "op": "exists", "value": True}]}},
        {"id": "op-glob", "description": "glob_exact", "verdict": "draft_only", "when": {"field": "path", "op": "glob_exact", "value": "docs/*"}},
        {"id": "op-tag", "description": "has_tag", "verdict": "hold_for_human", "when": {"field": "tags", "op": "has_tag", "value": "VIP"}},
    ]
    pol = {"schema_version": 1, "enforcement_mode": "shadow", "dials": dict(eos_mandates.DEFAULT_DIALS), "rules": rules}
    eos_mandates.activate_policy(repo, pol, actor="human", toctou_signed=True)

    # Before exercising all rules, shadow promotion coverage warns/blocks
    cov0 = eos_mandates.check_shadow_promotion_coverage(repo)
    assert cov0["can_promote"] is False
    assert cov0["exercised_rules"] == 0
    assert cov0["total_new_rules"] == 14

    # Exercise every single rule via shadow_readonly
    scenarios = [
        {"action": "reply"},
        {"action": "chk", "actor": "agent"},
        {"stage": "S5"},
        {"action": "nchk", "channel": "email"},
        {"branch": "fix/hotfix-1"},
        {"path": "framework/x.py"},
        {"path": "formal/a.lean"},
        {"action": "micro", "diff_loc": 2},
        {"action": "small", "diff_loc": 10},
        {"diff_loc": 600},
        {"diff_files": 12},
        {"action": "ex", "stream": "inbox"},
        {"path": "docs/guide.md"},
        {"tags": ["vip", "urgent"]},
    ]
    for sc in scenarios:
        sh = eos_mandates.evaluate_policy_shadow_readonly(repo, sc)
        assert sh["shadow_observed"] is True
        assert sh["gate_decision"] == "shadow_observe_only"

    cov1 = eos_mandates.check_shadow_promotion_coverage(repo)
    assert cov1["exercised_rules"] == 14
    assert cov1["divergent_denies"] == 0
    assert cov1["can_promote"] is True

    # Narrowing TTL override: rejects allow & invalid TTL, enforces hold_until_human_resume on expire
    with pytest.raises(eos_mandates.MandateError, match="narrowing-only"):
        eos_mandates.apply_mandate_override(repo, verdict="allow", scope={"action": "reply"}, ttl_seconds=120, reason="bad")
    with pytest.raises(eos_mandates.MandateError, match="60 and 86400"):
        eos_mandates.apply_mandate_override(repo, verdict="deny", scope={"action": "reply"}, ttl_seconds=10, reason="too short")

    t0 = 1000.0
    eos_mandates.apply_mandate_override(
        repo,
        verdict="hold_for_human",
        scope={"action": "deploy_preview"},
        ttl_seconds=60,
        reason="Freeze preview deploys",
        actor="human",
        on_expire="hold_until_human_resume",
        now_ts=t0,
    )
    # Active during TTL
    ev_active = eos_mandates.evaluate_policy(repo, {"action": "deploy_preview"}, now_ts=t0 + 30)
    assert ev_active["verdict"] == "hold_for_human"
    # Still held after TTL expiry because on_expire == hold_until_human_resume!
    ev_expired = eos_mandates.evaluate_policy(repo, {"action": "deploy_preview"}, now_ts=t0 + 120)
    assert ev_expired["verdict"] == "hold_for_human"
    assert ev_expired["matched_overrides"][0]["state"] == "expired_hold"

    # Human resumes clears the hold
    eos_mandates.clear_expired_overrides(repo, actor="human")
    ev_resumed = eos_mandates.evaluate_policy(repo, {"action": "deploy_preview"}, now_ts=t0 + 130)
    assert ev_resumed["verdict"] == "allow"
    _assert_0600_all_local(repo)


def test_freeze_and_consecutive_rollback_cooloff(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "fuses")
    eos_mandates.freeze_autopilot(repo, reason="Manual safety pause", actor="human")
    assert eos_mandates.is_autopilot_frozen(repo) is True
    ev = eos_mandates.evaluate_policy(repo, {"action": "autopilot_dispatch", "autonomous": True})
    assert ev["verdict"] == "hold_for_human"
    assert ev["blocked"] is True

    eos_mandates.unfreeze_autopilot(repo, actor="human")
    assert eos_mandates.is_autopilot_frozen(repo) is False

    # 2 rollbacks within 24h triggers auto-cooloff
    t0 = 1_700_000_000.0
    c1 = eos_mandates.record_cooloff_event(repo, "rollback", ref_id="DEC-01", now_ts=t0)
    assert c1["cooloff_active"] is False
    c2 = eos_mandates.record_cooloff_event(repo, "rollback", ref_id="DEC-02", now_ts=t0 + 60)
    assert c2["cooloff_active"] is True
    assert c2["demoted_arbiter_to_human"] is True
    assert c2["forced_auto_pr"] == "off"
    assert c2["forced_max_waves"] == 1
    assert c2["forced_on_expire"] == "hold_until_human_resume"

    gov = eos_mandates.load_effective_governance(repo, now_ts=t0 + 120)
    assert gov["cooloff_active"] is True
    assert gov["dispute_escalation"]["stage_2_arbiter"] is False
    assert gov["dials"]["auto_pr"] == "off"
    assert gov["arbiter_cascade_limit"] == 1
    assert gov["max_waves_after_arbiter"] == 1

    # Stage 2 arbiter dispute is demoted to human during cooloff
    st2 = eos_mandates.evaluate_dispute_stage(repo, stage=2, actor="arbiter-bot", actor_type="agent")
    assert st2["allowed"] is False
    assert st2["gate_decision"] == "deny_stage4_human_only"
    _assert_0600_all_local(repo)


# ---------------------------------------------------------------------------
# 5. Decision Ledger, Blocking Resolver, Flight Recorder & Causal Rollback Planner
# ---------------------------------------------------------------------------


def test_decision_ledger_rate_limits_dedup_wildcards_and_blocking(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "decisions")

    # Reject broad wildcards for agent-created DEC-*
    for bad_pat in ("*", "**", "framework/*", "src/**"):
        with pytest.raises(eos_mandates.DecisionRateLimitError, match="broad wildcard"):
            eos_mandates.register_decision(
                repo,
                "DEC-BAD",
                epic="EPIC_001_TST",
                owner_agent="worker-1",
                actor_type="agent",
                target_paths=[bad_pat],
            )

    # Dedup identical scope_hash
    r1 = eos_mandates.register_decision(
        repo,
        "DEC-01",
        title="Auth token TTL",
        epic="EPIC_001_TST",
        owner_agent="worker-1",
        actor_type="agent",
        target_paths=["src/auth.py"],
        blocked_cards=["S1-01"],
        dispute_stage=4,
    )
    assert r1["deduplicated"] is False
    r1_dup = eos_mandates.register_decision(
        repo,
        "DEC-02",
        title="Auth token TTL",
        epic="EPIC_001_TST",
        owner_agent="worker-2",
        actor_type="agent",
        target_paths=["src/auth.py"],
        blocked_cards=["S1-01"],
    )
    assert r1_dup["deduplicated"] is True
    assert r1_dup["decision"]["id"] == "DEC-01"

    # Rate limit: 10 max_open_agent_decisions_per_epic
    for idx in range(2, 11):
        eos_mandates.register_decision(
            repo,
            f"DEC-{idx:02d}",
            title=f"Decision {idx}",
            epic="EPIC_001_TST",
            owner_agent="worker-1",
            actor_type="agent",
            target_paths=[f"src/mod_{idx}.py"],
        )
    with pytest.raises(eos_mandates.DecisionRateLimitError, match="limit"):
        eos_mandates.register_decision(
            repo,
            "DEC-11",
            title="Too many",
            epic="EPIC_001_TST",
            owner_agent="worker-1",
            actor_type="agent",
            target_paths=["src/mod_11.py"],
        )

    # Zero self-resolution & Stage 4 human-only wall
    with pytest.raises(eos_mandates.MandateError, match="deny_self_resolution_forbidden"):
        eos_mandates.resolve_decision(repo, "DEC-01", resolution="use 1h", actor="worker-1", actor_type="agent", stage=2)
    with pytest.raises(eos_mandates.MandateError, match="deny_stage4_human_only"):
        eos_mandates.resolve_decision(repo, "DEC-01", resolution="use 1h", actor="arbiter-2", actor_type="agent", stage=4)

    # Blocking resolver: direct, transitive, and overlapping owns_paths inheritance
    cards = {
        "S1-01": {"id": "S1-01", "status": "todo", "depends_on_decision": ["DEC-01"], "depends_on": [], "owns_paths": ["src/other.py"]},
        "S1-02": {"id": "S1-02", "status": "todo", "depends_on_decision": [], "depends_on": ["S1-01"], "owns_paths": ["src/consumer.py"]},
        "S1-03": {"id": "S1-03", "status": "todo", "depends_on_decision": [], "depends_on": [], "owns_paths": ["src/auth.py"]},
        "S1-FREE": {"id": "S1-FREE", "status": "todo", "depends_on_decision": [], "depends_on": [], "owns_paths": ["src/unrelated.py"]},
    }
    assert any(b["decision_id"] == "DEC-01" for b in eos_mandates.resolve_blocking_decisions(repo, None, cards["S1-01"], all_cards=cards))
    b_trans = eos_mandates.resolve_blocking_decisions(repo, None, cards["S1-02"], all_cards=cards)
    assert any(b["decision_id"] == "DEC-01" and b["block_type"] == "transitive" for b in b_trans)
    b_owns = eos_mandates.resolve_blocking_decisions(repo, None, cards["S1-03"], all_cards=cards)
    assert any(b["decision_id"] == "DEC-01" and b["block_type"] == "owns_paths" for b in b_owns)
    assert eos_mandates.resolve_blocking_decisions(repo, None, cards["S1-FREE"], all_cards=cards) == []

    # Human resolves DEC-01 -> S1-01, S1-02, S1-03 unblock
    eos_mandates.resolve_decision(repo, "DEC-01", resolution="Approved 1h TTL", actor="human", actor_type="human")
    assert eos_mandates.resolve_blocking_decisions(repo, None, cards["S1-01"], all_cards=cards) == []
    assert eos_mandates.resolve_blocking_decisions(repo, None, cards["S1-02"], all_cards=cards) == []
    assert eos_mandates.resolve_blocking_decisions(repo, None, cards["S1-03"], all_cards=cards) == []
    _assert_0600_all_local(repo)


def test_causal_rollback_planner_guards_and_preview_hash(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "rollback")
    eos_mandates.register_decision(
        repo,
        "DEC-10",
        title="Adopt sync queue",
        epic="EPIC_001_RB",
        owner_agent="worker-1",
        actor_type="agent",
        target_paths=["src/queue.py"],
        blocked_cards=["S1-01"],
    )
    eos_mandates.resolve_decision(repo, "DEC-10", resolution="Use queue", actor="human", actor_type="human")
    eos_mandates.register_decision(
        repo,
        "DEC-KEEP",
        title="Independent logging format",
        epic="EPIC_001_RB",
        owner_agent="worker-2",
        actor_type="agent",
        target_paths=["src/log.py"],
        blocked_cards=["S1-03"],
    )
    eos_mandates.resolve_decision(repo, "DEC-KEEP", resolution="JSON logs", actor="human", actor_type="human")

    eos_mandates.record_decision_lineage(
        repo,
        decision_id="DEC-10",
        affected_cards=["S1-01"],
        pre_decision_ref="refs/eos/pre-decision/DEC-10",
        policy_epoch=1,
        sop_cards=["SOP-01"],
    )

    cards_by_id = {
        "S1-01": {"id": "S1-01", "depends_on": [], "depends_on_decision": ["DEC-10"]},
        "S1-02": {"id": "S1-02", "depends_on": ["S1-01"], "depends_on_decision": []},
        "S1-03": {"id": "S1-03", "depends_on": ["S1-01"], "depends_on_decision": ["DEC-KEEP"]},
        "S1-04": {"id": "S1-04", "depends_on": ["S1-01"], "depends_on_decision": [], "merged_commit": "abc1234"},
    }
    plan = eos_mandates.plan_decision_rollback(
        repo,
        "DEC-10",
        cards_by_id=cards_by_id,
        merged_commits={"S1-04": "abc1234"},
        human_commits_by_card={"S1-02": ["def5678"]},
        kept_decisions=["DEC-KEEP"],
        external_effects=[{"id": "EXT-001", "decision_id": "DEC-10", "channel": "github_comment"}],
    )
    assert set(plan["affected_cards"]) == {"S1-01", "S1-02", "S1-03", "S1-04"}
    assert plan["classifications"]["S1-01"] == "REVERSIBLE_LOCAL"
    assert plan["classifications"]["S1-02"] == "CONFLICT_HUMAN_WORK"  # Human-Commit Guard
    assert plan["classifications"]["S1-03"] == "CONFLICT_HUMAN_WORK"  # Diamond-Dependency Guard
    assert plan["classifications"]["S1-04"] == "REVERSIBLE_WITH_REVERT_COMMIT"
    assert plan["irreversible_effects"] == ["EXT-001"]
    assert plan["external_effects"][0]["classification"] == "IRREVERSIBLE_EXTERNAL"
    assert plan["has_conflicts"] is True
    assert plan["has_irreversible_effects"] is True

    expected_sha = eos_v19_gates.canonical_rollback_preview_hash(
        "DEC-10",
        plan["mandate_epoch"],
        plan["affected_cards"],
        plan["classifications"],
        plan["irreversible_effects"],
    )
    assert plan["preview_sha256"] == expected_sha

    # Locking rolled-back decision records Flight Recorder and blocks re-resolution
    eos_mandates.lock_rolled_back_decision(repo, "DEC-10", reversal_id="D-20261210-01", actor="human", reason="Reverted")
    with pytest.raises(eos_mandates.MandateError, match="rolled back"):
        eos_mandates.resolve_decision(repo, "DEC-10", resolution="retry", actor="human", actor_type="human")

    fr = eos_mandates.read_flight_recorder(repo, limit=20)
    assert any(e["event_type"] == "decision_rolled_back" and e["decision_id"] == "DEC-10" for e in fr)
    _assert_0600_all_local(repo)


# ---------------------------------------------------------------------------
# 6. Policy Studio Lint/Simulate, L0..L4 Proposals & Lock Ordering Guard
# ---------------------------------------------------------------------------


def test_policy_studio_lint_simulate_proposals_and_disputes(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "studio")

    # All 9 built-in mandate templates pass lint_policy cleanly!
    for tpl in eos_blueprints.list_mandate_templates():
        loaded = eos_blueprints.load_mandate_template(tpl["id"])
        res = eos_mandates.lint_policy(loaded, repo_root=repo)
        assert res["ok"] is True, f"Built-in template {tpl['id']} failed lint: {res['errors']}"
        assert res["fair_competition_ok"] is True

    # Self-weakening & fair-competition diagnostics
    bad_pol = {
        "constitution_enabled": False,
        "auto_merge": True,
        "rules": [
            {
                "id": "block-audit",
                "description": "Block defensive audit",
                "verdict": "deny",
                "when": {"field": "action", "op": "eq", "value": "defensive_security_audit"},
            }
        ],
    }
    bad_lint = eos_mandates.lint_policy(bad_pol, repo_root=repo)
    assert bad_lint["ok"] is False
    assert bad_lint["fair_competition_ok"] is False
    assert any("Article V" in e for e in bad_lint["errors"])

    # Simulation dry-run
    sim = eos_mandates.simulate_policy(
        eos_blueprints.load_mandate_template("solo-builder"),
        [
            {"id": "s1", "action": "auto_pr", "expected_verdict": "hold_for_human"},
            {"id": "s2", "action": "outbound_reply", "expected_verdict": "draft_only"},
            {"id": "s3", "action": "run_tests", "expected_verdict": "allow"},
        ],
    )
    assert sim["ok"] is True
    assert sim["mismatches"] == []

    # L0..L4 envelope check
    env_l0 = eos_mandates.check_change_against_envelope(
        repo, paths=["eos/constitution.yaml"], actor_tier="human", target_layer="L0"
    )
    assert env_l0["allowed"] is False
    assert env_l0["gate_decision"] == "deny_immutable_constitution_goal"

    env_l4_agent = eos_mandates.check_change_against_envelope(
        repo, paths=["eos/mandates.yaml"], actor_tier="L2", target_layer="L4"
    )
    assert env_l4_agent["allowed"] is False
    assert env_l4_agent["gate_decision"] == "deny_human_only_live_policy"

    # Agent widening proposal is blocked; narrowing L2 proposal succeeds without activating
    with pytest.raises(eos_mandates.MandateError, match="deny_agent_self_widening"):
        eos_mandates.propose_amendment(
            repo,
            title="Widen workers",
            target_layer="L2",
            patch_payload={"dials": {"max_workers": 10}},
            rationale="Go faster",
            proposer="worker-1",
            actor_tier="L2",
            is_widening=True,
        )

    prop = eos_mandates.propose_amendment(
        repo,
        title="Hold DB migrations",
        target_layer="L2",
        patch_payload={
            "rules": [
                {
                    "id": "hold-migrations",
                    "description": "Hold SQL migrations for human review",
                    "verdict": "hold_for_human",
                    "when": {"field": "path", "op": "endswith_ci", "value": ".sql"},
                }
            ]
        },
        rationale="Protect schema",
        proposer="worker-1",
        actor_tier="L2",
        is_widening=False,
    )
    assert prop["ok"] is True
    assert eos_mandates.is_governance_configured(repo) is False  # NEVER auto-activated!

    # TOCTOU mismatch rejected; valid approve_live activates
    with pytest.raises(eos_mandates.MandateConflictError):
        eos_mandates.decide_policy_proposal(
            repo, prop["proposal"]["id"], action="approve_live", actor="human", expected_sha256="0" * 64
        )
    decided = eos_mandates.decide_policy_proposal(
        repo,
        prop["proposal"]["id"],
        action="approve_live",
        actor="human",
        expected_sha256=prop["proposal_sha256"],
    )
    assert decided["ok"] is True
    assert eos_mandates.is_governance_configured(repo) is True
    ev_sql = eos_mandates.evaluate_policy(repo, {"action": "edit", "path": "migrations/001.sql"})
    assert ev_sql["verdict"] == "hold_for_human"

    # Dispute Evidence Pack + Decide & Save as Rule
    eos_mandates.register_decision(
        repo, "DEC-99", title="Use SQLite WAL", epic="EPIC_001_ST", owner_agent="worker-1", actor_type="agent"
    )
    pack = eos_mandates.build_dispute_evidence_pack(repo, "DEC-99")
    assert pack["fair_competition_clause"] is True
    assert len(pack["article_citations"]) == 5
    saved = eos_mandates.decide_and_save_as_rule(
        repo,
        "DEC-99",
        resolution="Approved WAL mode",
        rule_spec={
            "id": "cosign-sqlite-pragma",
            "description": "Require cosign for pragma changes",
            "verdict": "require_cosign",
            "when": {"field": "path", "op": "contains_ci", "value": "pragma"},
        },
        actor="human",
        actor_type="human",
        activate_live=True,
    )
    assert saved["ok"] is True
    assert saved["decision"]["status"] == "resolved"
    assert saved["rule_result"]["mandate_epoch"] > decided["activation"]["mandate_epoch"]
    _assert_0600_all_local(repo)


def test_non_nested_lock_guard_and_orchestrator_wiring(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "locks_orch")
    # Attempting to nest mandate_lock -> decision_ledger_lock raises RuntimeError
    with eos_mandates.mandate_lock(repo):
        with pytest.raises(RuntimeError, match="Forbidden nested governance lock"):
            with eos_mandates.decision_ledger_lock(repo):
                pass

    # Orchestrator effective_policy & status carry mandate_epoch & fail_closed
    pol = eos_orchestrator.effective_policy(repo)
    assert pol["mandate_epoch"] >= 1
    assert pol["fail_closed"] is False

    # Freezing autopilot makes orchestrator_tick mark actions auto_executable=False
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        yaml.safe_dump({"orchestrator": {"enabled": True}}),
        encoding="utf-8",
    )
    eos_mandates.freeze_autopilot(repo, reason="Maintenance freeze", actor="human")
    tick = eos_orchestrator.orchestrator_tick(repo, apply=True, signals={"ci_failures": 5})
    assert tick["policy_summary"]["autopilot_frozen"] is True
    assert tick["actions"]
    assert all(a["auto_executable"] is False for a in tick["actions"])


def test_v191_consuming_repo_lean_tla_scoping_and_human_directed_claim_envelope(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Owner Addition #2: EOS-internal immutable paths scope to EOS source repo; human-directed claims aren't blocked by L1 envelope."""
    import epic as epic_mod  # noqa: E402

    consuming_repo = _make_repo(tmp_path, "consuming_lean_repo")
    # Configure eos/mandates.yaml so is_governance_configured(consuming_repo) is True
    (consuming_repo / "eos" / "mandates.yaml").write_text(
        "version: 1\nenforcement_mode: enforced\nself_improvement_tier: L1\nrules: []\n",
        encoding="utf-8",
    )
    assert eos_mandates.is_governance_configured(consuming_repo) is True
    assert eos_mandates.is_eos_source_repo(consuming_repo) is False
    assert eos_mandates.is_eos_source_repo(ROOT) is True
    assert eos_mandates.is_eos_source_repo(None) is True

    # 1. Consuming repo: own formal/lean/** and formal/tla/** are NOT blocked as EOS-internal immutable
    assert eos_mandates.is_constitutional_immutable_path("formal/lean/MyProof.lean", repo_root=consuming_repo) is False
    assert eos_mandates.is_constitutional_immutable_path("formal/tla/MyProtocol.tla", repo_root=consuming_repo) is False
    assert eos_mandates.classify_artifact_path("formal/lean/MyProof.lean", repo_root=consuming_repo) == "L1"
    assert eos_mandates.classify_artifact_path("formal/tla/MyProtocol.tla", repo_root=consuming_repo) == "L1"

    # 2. Universal constitutional/governance/holdout paths stay immutable in EVERY repo
    universal_blocked = (
        "eos/constitution.yaml",
        "eos/constitution.md",
        "EOS_AI_CONSTITUTION.md",
        "eos_ai_constitution.yaml",
        "eos/mandates.yaml",
        "master_policy.yaml",
        "nested/master_policy.yaml",
        ".eos-local/mandate_state.json",
        ".git/config",
        "tests/holdout/secret_eval.py",
        "holdout/hidden.py",
    )
    for p in universal_blocked:
        assert eos_mandates.is_constitutional_immutable_path(p, repo_root=consuming_repo) is True, p
    # Mandate templates remain strictly L4 tier-locked (fail_tier_locked in PR proof & blocked at claim_card)
    assert eos_mandates.classify_artifact_path("eos/templates/mandates/strict.yaml", repo_root=consuming_repo) == "L4"

    # 3. EOS source repo AND 1-arg default (repo_root=None) STILL block EOS-internal paths
    for eos_internal in (
        "formal/lean/EOSFormal.lean",
        "formal/tla/EOSLock.tla",
        "framework/eos_mandates.py",
        "framework/eos_templates/constitution/EOS_AI_CONSTITUTION.md",
        "scripts/check_eos_invariants.py",
        "scripts/export_eos_tables_to_lean.py",
        "scripts/run_tlc.py",
    ):
        assert eos_mandates.is_constitutional_immutable_path(eos_internal) is True, eos_internal
        assert eos_mandates.is_constitutional_immutable_path(eos_internal, repo_root=ROOT) is True, eos_internal

    # 4. epic.py claim: normal human-directed agent cards touching docs/**, README.md, specs/**, .github/**, AGENTS.md, formal/lean/** succeed
    ep_dir = consuming_repo / "specs" / "EPIC_001_DEV"
    (ep_dir / "_eos" / "work").mkdir(parents=True)
    (ep_dir / "_eos" / "EPIC.md").write_text("---\nid: EPIC_001_DEV\ntitle: Dev\nstatus: active\n---\n", encoding="utf-8")
    (ep_dir / "_eos" / "STATE.md").write_text("# State\n", encoding="utf-8")
    (ep_dir / "_eos" / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")

    def _mk_card(cid: str, owns: list[str], *, auto_dispatch: bool = False) -> None:
        ad_line = "auto_dispatch: true\n" if auto_dispatch else ""
        owns_yaml = "\n".join(f"  - {p}" for p in owns)
        (ep_dir / "_eos" / "work" / f"{cid}.md").write_text(
            f"---\nid: {cid}\ntitle: Test {cid}\nstage: S1\nstatus: todo\nupdated: \"2026-12-10\"\n{ad_line}owns_paths:\n{owns_yaml}\n---\n\n# {cid}\n\n## Acceptance\n\n- Pass\n\n## History\n\n- 2026-12-10 — created\n",
            encoding="utf-8",
        )

    ep = epic_mod.load_epic(ep_dir)
    _mk_card("S1-DOCS", ["docs/GUIDE.md", "README.md", "specs/EPIC_001_DEV/spec.md", ".github/workflows/ci.yml", "AGENTS.md", "formal/lean/MyProof.lean"])
    epic_mod.claim_card(ep, "S1-DOCS", agent="worker-a")
    assert epic_mod.parse_card(ep_dir / "_eos" / "work" / "S1-DOCS.md").opt("agent") == "worker-a"

    # 5. Autonomous/self-improving claims (auto_dispatch: true, autopilot/reflex actor, or runtime owns_paths expansion) remain envelope-blocked on .github/** / AGENTS.md / docs/**
    _mk_card("S1-AUTO", ["docs/GUIDE.md"], auto_dispatch=True)
    with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-AUTO", agent="worker-b")

    _mk_card("S1-REFLEX", ["AGENTS.md"])
    with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-REFLEX", agent="autopilot-worker")

    _mk_card("S1-REFLEX2", [".github/workflows/ci.yml"])
    with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-REFLEX2", agent="reflex")

    _mk_card("S1-EXPAND", ["src/app.py"])
    epic_mod.claim_card(ep, "S1-EXPAND", agent="worker-exp")
    with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-EXPAND", agent="worker-exp", owns_paths=["AGENTS.md"])

    # 6. Unconditional constitutional / L4 / holdout blocks stay active even for normal human-directed agents
    for cid, bad_path in (("S1-C", "eos/constitution.yaml"), ("S1-M", "eos/mandates.yaml"), ("S1-H", "tests/holdout/secret.py")):
        _mk_card(cid, [bad_path])
        with pytest.raises(epic_mod.eos_security.PersonaPermissionError):
            epic_mod.claim_card(ep, cid, agent="worker-a")

    # 7. Initial-claim runtime owns_paths expansion & custom autopilot prefix/session_id remain envelope-blocked (P1-3)
    _mk_card("S1-INIT-EXP", ["src/app.py"])
    with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-INIT-EXP", agent="worker-a", owns_paths=["AGENTS.md"])

    _mk_card("S1-AP-PREFIX", ["AGENTS.md"])
    with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-AP-PREFIX", agent="codex-bot-1", session_id="autopilot-999-e1")

    _mk_card("S1-AP-FLAG", ["docs/GUIDE.md"])
    with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-AP-FLAG", agent="custom-runner-1", autonomous=True)

    _mk_card("S1-AP-ENV", ["AGENTS.md"])
    monkeypatch.setenv("EOS_SESSION_ID", "autopilot-env-session-1")
    try:
        with pytest.raises(epic_mod.eos_security.PersonaPermissionError, match="governance envelope"):
            epic_mod.claim_card(ep, "S1-AP-ENV", agent="custom-runner-2")
    finally:
        monkeypatch.delenv("EOS_SESSION_ID", raising=False)

    # 8. Cross-seam parity across eos_guard, eos_skills, eos_methodologies, relations & governance payloads (P1-2, P1-4, P2-1)
    import eos_guard  # noqa: E402
    import eos_methodologies  # noqa: E402
    import eos_skills  # noqa: E402
    from modules.theory import relations as theory_relations  # noqa: E402

    assert set(eos_mandates.UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS).issubset(
        set(eos_mandates.CONSTITUTIONAL_IMMUTABLE_PATHS)
    )
    assert eos_mandates.is_eos_source_repo("") is True
    assert eos_mandates.is_eos_source_repo("   ") is True
    assert eos_mandates.classify_artifact_path("framework/eos_mandates.py", repo_root=consuming_repo) == "L0"
    assert eos_mandates.is_constitutional_immutable_path("framework/eos_mandates.py", repo_root=consuming_repo) is True
    assert eos_mandates.classify_artifact_path("formal/lean/MyProof.lean", repo_root=ROOT) == "L0"

    gov_consuming = eos_mandates.load_effective_governance(consuming_repo)
    assert "formal/lean/**" not in gov_consuming["constitutional_immutable_paths"]
    assert "tests/holdout/**" in gov_consuming["constitutional_immutable_paths"]
    gov_eos_src = eos_mandates.load_effective_governance(ROOT)
    assert "formal/lean/**" in gov_eos_src["constitutional_immutable_paths"]
    assert "tests/holdout/**" in gov_eos_src["constitutional_immutable_paths"]

    guard_consuming = eos_guard.check_command_safety(consuming_repo, "touch formal/lean/MyProof.lean")
    assert guard_consuming["allowed"] is True, guard_consuming
    guard_const_tpl = eos_guard.check_command_safety(
        consuming_repo, "touch framework/eos_templates/constitution/custom.yaml", explicit_human_approval=True
    )
    assert guard_const_tpl["allowed"] is False and guard_const_tpl["decision"] == "block_protected_immutable"
    guard_eos_src = eos_guard.check_command_safety(ROOT, "touch formal/lean/MyProof.lean", explicit_human_approval=True)
    assert guard_eos_src["allowed"] is False and guard_eos_src["decision"] == "block_protected_immutable"

    assert eos_skills._scan_target_paths_layer1(["formal/lean/MyProof.lean"], repo_root=consuming_repo) == []
    assert eos_skills._scan_target_paths_layer1(["framework/eos_templates/constitution/x.yaml"], repo_root=consuming_repo) != []
    assert eos_skills._scan_target_paths_layer1(["formal/lean/MyProof.lean"], repo_root=ROOT) != []
    assert eos_skills._scan_target_paths_layer1(["formal/lean/MyProof.lean"]) != []

    # Full consuming-repo eos_skills lifecycle (record -> admit -> verify -> index) on formal/lean/**
    obs_lean = eos_skills.record_observation(
        consuming_repo,
        "Prefer simp only over bare simp in formal/lean proofs.",
        name="lean-simp-only",
        target_paths=["formal/lean/MyProof.lean"],
    )
    assert obs_lean["scan_summary"]["clean"] is True
    adm_lean = eos_skills.admit_skill(
        consuming_repo,
        obs_lean["observation_id"],
        verify_receipt_ok=True,
        bakeoff_delta=0.15,
        local_only=True,
    )
    assert adm_lean["status"] == "admitted"
    ver_lean = eos_skills.verify_admitted_skills(consuming_repo)
    assert ver_lean["ok"] is True and ver_lean["tampered"] == []

    (ep_dir / "_eos" / "work" / "KFL-01.md").write_text(
        "---\nid: KFL-01\ntitle: Lean Skill Card\nstage: KFL\nstatus: todo\nknowledge_kind: skill\nevidence:\n  - docs/GUIDE.md\nowns_paths:\n  - formal/lean/MyProof.lean\nupdated: \"2026-12-10\"\n---\n\n# KFL-01\n\nUse clean tactics in formal/lean/MyProof.lean.\n",
        encoding="utf-8",
    )
    idx_skills = eos_skills.index_knowledge_skills(consuming_repo)
    assert any(item.get("skill_id") == "KFL-SKILL:EPIC_001_DEV/KFL-01" for item in idx_skills), idx_skills

    rel_cur = theory_relations.evaluate_knowledge_card_curation(
        {
            "knowledge_kind": "skill",
            "evidence": ["docs/GUIDE.md"],
            "owns_paths": ["formal/lean/MyProof.lean"],
            "body": "Lean tactic note.",
        },
        repo_root=consuming_repo,
    )
    assert rel_cur["allowed"] is True, rel_cur

    meth_doc = consuming_repo / "docs" / "my_lean_skill.md"
    meth_doc.parent.mkdir(parents=True, exist_ok=True)
    meth_doc.write_text(
        "---\ntarget_paths:\n  - formal/lean/MyProof.lean\n---\n\n# Lean Proof Guide\nWrite clean Lean proofs.\n",
        encoding="utf-8",
    )
    meth_res = eos_methodologies.adjudicate_skill_against_policy(consuming_repo, meth_doc)
    assert meth_res["ok"] is True and meth_res["verdict"] == "allow_direct", meth_res
    assert meth_res["conflicting_clauses"] == [], meth_res

