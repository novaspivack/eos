"""Tests for Lean 4 finite decision matrix & control lattice auto-exporter (EPIC_005_FVR S1-02)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
LEAN_MODULE_DIR = REPO_ROOT / "modules" / "lean"
SCRIPTS_DIR = REPO_ROOT / "scripts"
LEAN_DIR = REPO_ROOT / "formal" / "lean"
EXPORTER = SCRIPTS_DIR / "export_cns_tables_to_lean.py"

if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))
if str(LEAN_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(LEAN_MODULE_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cns_board  # noqa: E402
import cns_ambient  # noqa: E402
import cns_chain  # noqa: E402
import cns_community  # noqa: E402
import cns_config  # noqa: E402
import cns_followon  # noqa: E402
import cns_llm_router  # noqa: E402
import cns_mcp  # noqa: E402
import cns_openapi  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_privacy  # noqa: E402
import cns_routing  # noqa: E402
import cns_site  # noqa: E402
import cns_skills  # noqa: E402
import cns_trust  # noqa: E402
import cns_webhooks  # noqa: E402
import epic  # noqa: E402
import export_cns_tables_to_lean as exporter  # noqa: E402
import lean_audit  # noqa: E402


def _run_exporter(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(EXPORTER), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


def test_lean_project_files_and_toolchain_exist() -> None:
    toolchain = LEAN_DIR / "lean-toolchain"
    lakefile = LEAN_DIR / "lakefile.lean"
    root_mod = LEAN_DIR / "CnsFormal.lean"
    matrix_names = (
        "GovernanceMatrix",
        "ControlLattice",
        "ZeroTrustClaimMatrix",
        "McpProfileMatrix",
        "CommunityMembershipMatrix",
        "PublicExportFilterMatrix",
        "PortfolioHttpGateMatrix",
        "LeanProofAuditMatrix",
        "OrchestratorAuthorityMatrix",
        "WebhookSsrfMatrix",
        "SkepticDoneGateMatrix",
        "TrackerImportGateMatrix",
        "ForkedSessionGateMatrix",
        "RetryLoopStallGateMatrix",
        "CardPrivacyGateMatrix",
        "DirtyDiffGateMatrix",
        "BacklogPromotionGateMatrix",
        "CrossModelAuditGateMatrix",
        "PrProofGateMatrix",
        "InitSafetyGateMatrix",
        "ReplayExportFilterMatrix",
        "McpResourcePrivacyMatrix",
        "WorktreeReleaseGateMatrix",
        "RewindGateMatrix",
        "TopControlGateMatrix",
        "FinopsAttributionGateMatrix",
        "RecallPrivacyBridgeMatrix",
        "RecallEmbeddingSsrfMatrix",
        "WakeOnTriggerGateMatrix",
        "BakeoffDispatchGateMatrix",
        "OtlpReceiverGateMatrix",
        "AutopilotCapabilityGateMatrix",
        "BudgetPacingBandGateMatrix",
        "ReflexDispatchGateMatrix",
        "AdmittedSkillPromotionGateMatrix",
        "AutopilotDispatchGateMatrix",
        "InboxQuarantineGateMatrix",
        "EmailIntakeGateMatrix",
        "StaleLockRemediationGateMatrix",
        "ReleaseGateDriftMatrix",
        "FactoryApplyPolicyMatrix",
        "VisibilityExceptionGateMatrix",
        "IntakeRoutingGateMatrix",
        "HousekeepActionGateMatrix",
        "AmbientConflictGateMatrix",
        "OpenApiCallGateMatrix",
        "ChainLaunchGateMatrix",
        "FollowOnTriageGateMatrix",
    )
    matrix_paths = [LEAN_DIR / "CnsFormal" / f"{name}.lean" for name in matrix_names]

    for path in (toolchain, lakefile, root_mod, *matrix_paths):
        assert path.is_file(), f"Missing Lean file: {path}"

    assert toolchain.read_text(encoding="utf-8").strip() == "leanprover/lean4:v4.14.0"

    lake_txt = lakefile.read_text(encoding="utf-8")
    assert "import Lake" in lake_txt
    assert "open Lake DSL" in lake_txt
    assert "package «cns_formal» where" in lake_txt
    assert "@[default_target]" in lake_txt
    assert "lean_lib «CnsFormal» where" in lake_txt
    assert "mathlib" not in lake_txt.lower()

    root_txt = root_mod.read_text(encoding="utf-8")
    for name in matrix_names:
        assert f"import CnsFormal.{name}" in root_txt


def test_zero_sorry_and_zero_axiom_in_all_lean_files() -> None:
    lean_files = sorted(LEAN_DIR.rglob("*.lean"))
    assert len(lean_files) >= 10
    for lean_file in lean_files:
        text = lean_file.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", text), f"Found 'sorry' in {lean_file}"
        assert not re.search(r"\baxiom\b", text), f"Found 'axiom' in {lean_file}"


def test_exporter_check_exits_zero_on_repo() -> None:
    proc = _run_exporter("--check")
    assert proc.returncode == 0, f"--check failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"


def test_exporter_check_detects_tampering_and_missing_files(tmp_path: Path) -> None:
    tmp_lean = tmp_path / "lean"
    shutil.copytree(LEAN_DIR, tmp_lean)

    clean = _run_exporter("--check", "--output-dir", str(tmp_lean))
    assert clean.returncode == 0, clean.stderr

    # 1. Tamper with GovernanceMatrix.lean
    gov_path = tmp_lean / "CnsFormal" / "GovernanceMatrix.lean"
    orig_gov = gov_path.read_text(encoding="utf-8")
    tampered_gov = orig_gov.replace(
        "| Role.observer, MessagingPolicy.all_authorized, Target.to_all => MessagingOutcome.denied",
        "| Role.observer, MessagingPolicy.all_authorized, Target.to_all => MessagingOutcome.approved",
        1,
    )
    assert tampered_gov != orig_gov
    gov_path.write_text(tampered_gov, encoding="utf-8")

    tamper_proc = _run_exporter("--check", "--output-dir", str(tmp_lean))
    assert tamper_proc.returncode != 0
    assert "Drift detected" in tamper_proc.stderr

    # Restore via --write
    restore_proc = _run_exporter("--write", "--output-dir", str(tmp_lean))
    assert restore_proc.returncode == 0
    assert _run_exporter("--check", "--output-dir", str(tmp_lean)).returncode == 0

    # 2. Tamper with ControlLattice.lean
    ctrl_path = tmp_lean / "CnsFormal" / "ControlLattice.lean"
    orig_ctrl = ctrl_path.read_text(encoding="utf-8")
    tampered_ctrl = orig_ctrl.replace(
        "| CardStatus.moved, CardStatus.in_progress, false => false",
        "| CardStatus.moved, CardStatus.in_progress, false => true",
        1,
    )
    assert tampered_ctrl != orig_ctrl
    ctrl_path.write_text(tampered_ctrl, encoding="utf-8")

    tamper_ctrl_proc = _run_exporter("--check", "--output-dir", str(tmp_lean))
    assert tamper_ctrl_proc.returncode != 0
    assert "Drift detected" in tamper_ctrl_proc.stderr

    # 3. Tamper with McpProfileMatrix.lean
    mcp_path = tmp_lean / "CnsFormal" / "McpProfileMatrix.lean"
    orig_mcp = mcp_path.read_text(encoding="utf-8")
    tampered_mcp = orig_mcp.replace(
        "| McpProfile.readonly, McpToolTier.human_only_escape => McpGateDecision.deny_human_only",
        "| McpProfile.readonly, McpToolTier.human_only_escape => McpGateDecision.allow",
        1,
    )
    assert tampered_mcp != orig_mcp
    mcp_path.write_text(tampered_mcp, encoding="utf-8")

    tamper_mcp_proc = _run_exporter("--check", "--output-dir", str(tmp_lean))
    assert tamper_mcp_proc.returncode != 0
    assert "Drift detected" in tamper_mcp_proc.stderr

    # 3b. Tamper with OrchestratorAuthorityMatrix.lean
    orch_path = tmp_lean / "CnsFormal" / "OrchestratorAuthorityMatrix.lean"
    orig_orch = orch_path.read_text(encoding="utf-8")
    tampered_orch = orig_orch.replace(
        "=> OrchestratorDecision.deny_human_only",
        "=> OrchestratorDecision.auto_decide",
        1,
    )
    assert tampered_orch != orig_orch
    orch_path.write_text(tampered_orch, encoding="utf-8")

    tamper_orch_proc = _run_exporter("--check", "--output-dir", str(tmp_lean))
    assert tamper_orch_proc.returncode != 0
    assert "Drift detected" in tamper_orch_proc.stderr

    # 4. Missing file detection
    ctrl_path.unlink()
    missing_proc = _run_exporter("--check", "--output-dir", str(tmp_lean))
    assert missing_proc.returncode != 0
    assert "Missing generated Lean file" in missing_proc.stderr


def test_governance_matrix_theorems_and_live_python_parity() -> None:
    gov_text = (LEAN_DIR / "CnsFormal" / "GovernanceMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "observer_always_denied",
        "unknown_always_denied",
        "observer_and_unknown_never_privileged",
        "leader_always_approved",
        "leader_only_blocks_non_leader_broadcast",
        "moderated_never_auto_approves_non_leader",
        "moderated_routes_writers_to_pending",
        "only_leader_can_approve_moderation",
        "only_leader_can_override_pause",
        "only_leader_can_manage_team",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", gov_text), f"Missing theorem {thm}"

    msg_matches = re.findall(
        r"^\s*\|\s*Role\.(\w+),\s*MessagingPolicy\.(\w+),\s*Target\.(\w+)\s*=>\s*MessagingOutcome\.(\w+)\s*$",
        gov_text,
        flags=re.MULTILINE,
    )
    assert len(msg_matches) == len(exporter.ROLES) * len(exporter.POLICIES) * len(exporter.TARGETS)

    parsed_msg = {(r, p, t): out for r, p, t, out in msg_matches}
    for role in exporter.ROLES:
        for policy in exporter.POLICIES:
            for target_ctor, target_str in exporter.TARGETS:
                expected = cns_config.evaluate_messaging_policy(
                    role,
                    policy,
                    is_broadcast=cns_board._is_broadcast_target(target_str),
                )
                assert parsed_msg[(role, policy, target_ctor)] == expected

    for fn_name, py_fn in (
        ("canApproveModeration", cns_config.can_approve_moderation),
        ("canOverridePause", cns_config.can_override_pause),
        ("canManageTeam", cns_config.can_manage_team),
    ):
        section = gov_text.split(f"def {fn_name}", 1)[1].split("\n\n", 1)[0]
        arms = dict(re.findall(r"\|\s*Role\.(\w+)\s*=>\s*(true|false)", section))
        assert set(arms) == set(exporter.ROLES)
        for role in exporter.ROLES:
            assert (arms[role] == "true") is py_fn(role)


def test_control_lattice_theorems_and_live_python_parity() -> None:
    ctrl_text = (LEAN_DIR / "CnsFormal" / "ControlLattice.lean").read_text(encoding="utf-8")

    required_theorems = (
        "merge_commutative",
        "merge_idempotent",
        "merge_associative",
        "pause_beats_concurrent_resume",
        "higher_epoch_wins",
        "corrupt_paused_absorbs",
        "merge_preserves_paused_at_equal_or_lower_epoch",
        "terminal_statuses_classified",
        "terminal_never_auto_claims_to_in_progress",
        "terminal_never_ready_for_claim",
        "terminal_never_actively_claimed",
        "moved_never_transitions_without_reopen",
        "moved_reopen_to_in_progress_allowed",
        "open_statuses_partition",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", ctrl_text), f"Missing theorem {thm}"

    # Verify mergeControl table matches cns_board.merge_control_states
    merge_matches = re.findall(
        r"^\s*\|\s*ControlState\.(\w+),\s*ControlState\.(\w+)\s*=>\s*ControlState\.(\w+)\s*$",
        ctrl_text,
        flags=re.MULTILINE,
    )
    assert len(merge_matches) == len(exporter.CONTROL_CASES) ** 2
    parsed_merge = {(a, b): out for a, b, out in merge_matches}

    for name_a, dict_a in exporter.CONTROL_CASES:
        for name_b, dict_b in exporter.CONTROL_CASES:
            merged = cns_board.merge_control_states(dict_a, dict_b)
            expected = exporter._classify_control_result(merged)
            assert parsed_merge[(name_a, name_b)] == expected
            # Commutativity check against parsed table
            assert parsed_merge[(name_a, name_b)] == parsed_merge[(name_b, name_a)]

    for name_a, _ in exporter.CONTROL_CASES:
        assert parsed_merge[(name_a, name_a)] == name_a

    # Verify CardStatus lifecycle tables match live epic.py
    lifecycle = exporter._probe_card_lifecycle()
    for st in epic.STATUSES:
        assert re.search(rf"^\s*\|\s*{re.escape(st)}\s*$", ctrl_text, flags=re.MULTILINE)

    autoclaim_sec = ctrl_text.split("def canAutoClaimToInProgress", 1)[1].split("\n\n", 1)[0]
    autoclaim_arms = dict(re.findall(r"\|\s*CardStatus\.(\w+)\s*=>\s*(true|false)", autoclaim_sec))
    assert set(autoclaim_arms) == set(epic.STATUSES)
    for st in epic.STATUSES:
        assert (autoclaim_arms[st] == "true") is lifecycle["auto_claim"][st]
    for terminal_st in ("done", "dropped", "moved"):
        assert autoclaim_arms[terminal_st] == "false"

    set_status_arms = re.findall(
        r"^\s*\|\s*CardStatus\.(\w+),\s*CardStatus\.(\w+),\s*(true|false)\s*=>\s*(true|false)\s*$",
        ctrl_text,
        flags=re.MULTILINE,
    )
    assert len(set_status_arms) == len(epic.STATUSES) * len(epic.STATUSES) * 2
    parsed_set_status = {(s, d, r == "true"): (ok == "true") for s, d, r, ok in set_status_arms}
    for src in epic.STATUSES:
        for dst in epic.STATUSES:
            for reopen in (False, True):
                assert parsed_set_status[(src, dst, reopen)] is lifecycle["set_status"][(src, dst, reopen)]
    assert parsed_set_status[("moved", "in_progress", False)] is False
    assert parsed_set_status[("moved", "in_progress", True)] is True


def test_zero_trust_claim_matrix_theorems_and_live_python_parity() -> None:
    zt_text = (LEAN_DIR / "CnsFormal" / "ZeroTrustClaimMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "solo_never_blocked_by_multiuser_gates",
        "leader_never_requires_sandbox",
        "joiner_bare_metal_always_blocked",
        "joiner_sandboxed_can_run_approved_safe_cards",
        "dangerous_peer_card_never_allowed_without_full_approval",
        "joiner_cannot_bypass_consent_with_accept_remote_flag",
        "quota_exceeded_never_allowed_without_override",
        "human_override_unblocks_quota_for_safe_approved_work",
        "sandbox_error_only_for_unsandboxed_default_joiner",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", zt_text), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*ActorClass\.(\w+),\s*(true|false),\s*CardTrust\.(\w+),\s*CardRisk\.(\w+),\s*(true|false),\s*QuotaState\.(\w+)\s*=>\s*ClaimGateDecision\.(\w+)\s*$",
        zt_text,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(cns_trust.VALID_ACTOR_CLASSES)
        * 2
        * len(cns_trust.VALID_CARD_TRUST_STATES)
        * len(cns_trust.VALID_CARD_RISK_LEVELS)
        * 2
        * len(cns_trust.VALID_QUOTA_STATES)
    )
    assert len(arms) == expected_count == 384

    parsed = {
        (a, sb == "true", ct, cr, acc == "true", q): dec
        for a, sb, ct, cr, acc, q, dec in arms
    }
    for actor in cns_trust.VALID_ACTOR_CLASSES:
        for sb in (False, True):
            for ct in cns_trust.VALID_CARD_TRUST_STATES:
                for cr in cns_trust.VALID_CARD_RISK_LEVELS:
                    for acc in (False, True):
                        for q in cns_trust.VALID_QUOTA_STATES:
                            expected = cns_trust.evaluate_zero_trust_claim_gate(
                                actor, sb, ct, cr, acc, q
                            )
                            assert parsed[(actor, sb, ct, cr, acc, q)] == expected


def test_mcp_profile_matrix_theorems_and_live_python_parity() -> None:
    mcp_text = (LEAN_DIR / "CnsFormal" / "McpProfileMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "human_only_escape_always_denied",
        "readonly_only_allows_read",
        "inbox_only_blind_write_only",
        "core_allows_non_escape_tiers_only",
        "cos_allows_read_and_cos_write_but_denies_claim",
        "full_allows_non_escape_tiers_only",
        "only_human_only_escape_returns_deny_human_only",
        "read_tier_allowed_in_standard_profiles",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", mcp_text), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*McpProfile\.(\w+),\s*McpToolTier\.(\w+)\s*=>\s*McpGateDecision\.(\w+)\s*$",
        mcp_text,
        flags=re.MULTILINE,
    )
    expected_count = len(cns_mcp.VALID_MCP_PROFILES) * len(cns_mcp.VALID_MCP_TOOL_TIERS)
    assert len(arms) == expected_count == 30

    parsed = {(profile, tier): decision for profile, tier, decision in arms}
    for profile in cns_mcp.VALID_MCP_PROFILES:
        for tier in cns_mcp.VALID_MCP_TOOL_TIERS:
            expected = cns_mcp.evaluate_mcp_tool_gate(profile, tier)
            assert parsed[(profile, tier)] == expected

    # Verify every profile denies human_only_escape and standard profiles allow read while inbox_only is blind write-only
    for profile in cns_mcp.VALID_MCP_PROFILES:
        assert parsed[(profile, "human_only_escape")] == "deny_human_only"
        if profile == "inbox_only":
            assert parsed[(profile, "read")] == "deny_profile"
            assert parsed[(profile, "inbox_intake")] == "allow"
            assert parsed[(profile, "cos_write")] == "deny_profile"
            assert parsed[(profile, "execution_claim")] == "deny_profile"
        else:
            assert parsed[(profile, "read")] == "allow"

    # Verify every registered MCP tool uses a valid non-escape tier
    assert len(cns_mcp.TOOL_REGISTRY) >= 27
    for tool_name, spec in cns_mcp.TOOL_REGISTRY.items():
        assert spec.tier in cns_mcp.VALID_MCP_TOOL_TIERS, f"{tool_name} has invalid tier {spec.tier}"
        assert spec.tier != "human_only_escape", f"{tool_name} must never expose human_only_escape"


def test_community_membership_matrix_theorems_and_live_python_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "CommunityMembershipMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "non_leaders_never_accept_decline_kick",
        "revoked_always_denied",
        "revoked_cannot_escalate_or_accept_or_kick",
        "unsigned_never_performs_privileged_mutations",
        "leader_can_accept_or_decline_pending",
        "non_pending_accept_decline_never_allowed",
        "leader_cannot_leave_directly",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*ActorRole\.(\w+),\s*AppState\.(\w+),\s*Action\.(\w+),\s*SignedIdentity\.(\w+)\s*=>\s*Decision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(cns_community.VALID_COMMUNITY_ACTOR_ROLES)
        * len(cns_community.VALID_COMMUNITY_APP_STATES)
        * len(cns_community.VALID_COMMUNITY_ACTIONS)
        * len(cns_community.VALID_COMMUNITY_SIGNED_IDENTITIES)
    )
    assert len(arms) == expected_count == 288

    parsed = {(r, s, a, sid): dec for r, s, a, sid, dec in arms}
    for role in cns_community.VALID_COMMUNITY_ACTOR_ROLES:
        for st in cns_community.VALID_COMMUNITY_APP_STATES:
            for act in cns_community.VALID_COMMUNITY_ACTIONS:
                for sid in cns_community.VALID_COMMUNITY_SIGNED_IDENTITIES:
                    expected = cns_community.evaluate_community_membership_gate(role, st, act, sid)
                    assert parsed[(role, st, act, sid)] == expected
                    if role != "leader" and act in ("accept", "decline", "kick"):
                        assert expected != "allow"
                    if role == "revoked":
                        assert expected == "deny_revoked"
                    if sid == "unsigned" and act in ("accept", "decline", "kick", "escalate_role", "apply"):
                        assert expected != "allow"

    with pytest.raises(ValueError, match="actor_role"):
        cns_community.evaluate_community_membership_gate("bogus", "none", "apply", "signed")


def test_public_export_filter_matrix_theorems_and_live_python_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "PublicExportFilterMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "private_streams_always_stripped",
        "repo_private_streams_always_stripped",
        "ops_streams_always_stripped",
        "ops_pii_always_stripped",
        "repo_root_always_stripped",
        "board_always_stripped",
        "owner_inbox_always_stripped",
        "ops_module_always_stripped",
        "include_implies_public_allowlisted",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*StreamVisibility\.(\w+),\s*FieldClass\.(\w+),\s*ModuleType\.(\w+),\s*RepoVisibility\.(\w+)\s*=>\s*ExportDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(cns_site.VALID_PUBLIC_STREAM_VISIBILITIES)
        * len(cns_site.VALID_PUBLIC_FIELD_CLASSES)
        * len(cns_site.VALID_PUBLIC_MODULE_TYPES)
        * len(cns_site.VALID_PUBLIC_REPO_VISIBILITIES)
    )
    assert len(arms) == expected_count == 288

    sv_map = {
        "public_stream": "public",
        "repo_private_stream": "repo_private",
        "private_stream": "private",
        "ops_stream": "ops",
    }
    rv_map = {"public_repo": "public", "private_repo": "private"}
    dec_map = {"include_field": "include", "strip_field": "strip"}
    parsed = {(sv_map[sv], fc, mt, rv_map[rv]): dec_map[dec] for sv, fc, mt, rv, dec in arms}

    for sv in cns_site.VALID_PUBLIC_STREAM_VISIBILITIES:
        for fc in cns_site.VALID_PUBLIC_FIELD_CLASSES:
            for mt in cns_site.VALID_PUBLIC_MODULE_TYPES:
                for rv in cns_site.VALID_PUBLIC_REPO_VISIBILITIES:
                    expected = cns_site.evaluate_public_export_filter(sv, fc, mt, rv)
                    assert parsed[(sv, fc, mt, rv)] == expected
                    if sv in ("repo_private", "private", "ops") or mt == "ops" or fc in ("ops_pii", "repo_root", "board", "owner_inbox"):
                        assert expected == "strip"

    with pytest.raises(ValueError, match="field_class"):
        cns_site.evaluate_public_export_filter("public", "bad_field", "core", "public")


def test_portfolio_http_gate_matrix_theorems_and_live_python_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "PortfolioHttpGateMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "invalid_host_or_origin_always_deny_403",
        "untrusted_or_readonly_never_allows_mutating",
        "csrf_mismatch_never_allows_post_or_mutating",
        "disallowed_methods_fail_closed",
        "mutating_allow_iff_all_guards_pass",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*RepoTrust\.(\w+),\s*(true|false),\s*HttpMethod\.(\w+),\s*EndpointClass\.(\w+),\s*(true|false),\s*(true|false)\s*=>\s*HttpGateDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(cns_site.VALID_PORTFOLIO_REPO_TRUST)
        * 2
        * len(cns_site.VALID_PORTFOLIO_HTTP_METHODS)
        * len(cns_site.VALID_PORTFOLIO_ENDPOINT_CLASSES)
        * 2
        * 2
    )
    assert len(arms) == expected_count == 144

    parsed = {
        (tr, wr == "true", meth, ep_cls, csrf == "true", host == "true"): dec
        for tr, wr, meth, ep_cls, csrf, host, dec in arms
    }
    for tr in cns_site.VALID_PORTFOLIO_REPO_TRUST:
        for wr in (False, True):
            for meth in cns_site.VALID_PORTFOLIO_HTTP_METHODS:
                for ep_cls in cns_site.VALID_PORTFOLIO_ENDPOINT_CLASSES:
                    for csrf in (False, True):
                        for host in (False, True):
                            expected = cns_site.evaluate_portfolio_http_gate(
                                tr, wr, meth, ep_cls, csrf, host
                            )
                            assert parsed[(tr, wr, meth, ep_cls, csrf, host)] == expected
                            if not host:
                                assert expected == "deny_403"
                            if ep_cls == "mutating" and (tr == "untrusted" or not wr or not csrf):
                                assert expected != "allow"
                            if meth == "other" and host:
                                assert expected == "deny_405"

    with pytest.raises(ValueError, match="http_method"):
        cns_site.evaluate_portfolio_http_gate("trusted", True, "patch", "mutating", True, True)


def test_lean_proof_audit_matrix_theorems_and_live_python_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "LeanProofAuditMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "cheat_axioms_always_reject",
        "untrusted_metaprog_always_reject",
        "protected_spec_never_accepts",
        "unsandboxed_never_accepts",
        "accept_iff_clean_sandboxed_unprotected",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*AxiomClass\.(\w+),\s*MetaprogFlag\.(\w+),\s*(true|false),\s*(true|false)\s*=>\s*LeanAuditDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(lean_audit.VALID_LEAN_AXIOM_CLASSES)
        * len(lean_audit.VALID_LEAN_METAPROG_FLAGS)
        * 2
        * 2
    )
    assert len(arms) == expected_count == 48

    parsed = {(ax, mp, prot == "true", sb == "true"): dec for ax, mp, prot, sb, dec in arms}
    for ax in lean_audit.VALID_LEAN_AXIOM_CLASSES:
        for mp in lean_audit.VALID_LEAN_METAPROG_FLAGS:
            for prot in (False, True):
                for sb in (False, True):
                    expected = lean_audit.evaluate_lean_proof_audit_gate(ax, mp, prot, sb)
                    assert parsed[(ax, mp, prot, sb)] == expected
                    if ax in ("sorry_ax", "native_decide", "custom_axiom") or mp == "untrusted_macro":
                        assert expected == "reject_cheat"
                    if prot or not sb:
                        assert expected != "accept"

    assert lean_audit.evaluate_lean_proof_audit_gate("standard_only", "allowlisted_tactic", False, True) == "accept"
    assert lean_audit.evaluate_lean_proof_audit_gate("standard_only", "none", False, False) == "require_human"

    with pytest.raises(ValueError, match="axiom_class"):
        lean_audit.evaluate_lean_proof_audit_gate("bad_ax", "none", False, True)

    # Verify import boundary: framework/ must never import modules/lean
    for py_path in FRAMEWORK_DIR.glob("*.py"):
        src = py_path.read_text(encoding="utf-8")
        assert "lean_audit" not in src and "lean_dag" not in src, f"Illegal modules/lean reference in {py_path}"


def test_orchestrator_authority_matrix_theorems_and_live_python_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "OrchestratorAuthorityMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "table_matches_model",
        "human_only_escape_always_denied",
        "disabled_when_not_enabled",
        "disabled_never_executes",
        "depth_exceeded_terminates_at_root_human",
        "depth_exceeded_never_auto_or_parent",
        "monotonic_ceiling_escalate_blocks_execution",
        "monotonic_ceiling_notify_blocks_auto_decide",
        "agent_subleader_bounded_by_ceiling",
        "agent_subleader_escalates_up_outside_ceiling",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*AuthorityLevel\.(\w+),\s*AuthorityLevel\.(\w+),\s*AuthorityLevel\.(\w+),\s*AuthorityLevel\.(\w+),\s*(true|false),\s*LeaderType\.(\w+),\s*(true|false),\s*(true|false)\s*=>\s*OrchestratorDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (len(cns_orchestrator.AUTHORITY_LEVELS) ** 4) * 2 * len(cns_orchestrator.VALID_ORCHESTRATOR_LEADER_TYPES) * 2 * 2
    assert len(arms) == expected_count == 1296

    parsed = {
        (m, p, pr, a, esc == "true", l, dep == "true", en == "true"): dec
        for m, p, pr, a, esc, l, dep, en, dec in arms
    }
    for m in cns_orchestrator.AUTHORITY_LEVELS:
        for p in cns_orchestrator.AUTHORITY_LEVELS:
            for pr in cns_orchestrator.AUTHORITY_LEVELS:
                for a in cns_orchestrator.AUTHORITY_LEVELS:
                    for esc in (False, True):
                        for l in cns_orchestrator.VALID_ORCHESTRATOR_LEADER_TYPES:
                            for dep in (False, True):
                                for en in (False, True):
                                    expected = cns_orchestrator.evaluate_orchestrator_authority_gate(
                                        m, p, pr, a, esc, l, dep, en
                                    )
                                    assert parsed[(m, p, pr, a, esc, l, dep, en)] == expected
                                    if esc:
                                        assert expected == "deny_human_only"
                                    elif not en:
                                        assert expected == "disabled"
                                    elif dep:
                                        assert expected == "escalate_root_human"

    # Monotonic ceiling & agent sub-leader edge cases
    assert (
        cns_orchestrator.evaluate_orchestrator_authority_gate(
            "decide_and_notify", "auto_decide", "auto_decide", "auto_decide", False, "agent", False, True
        )
        == "decide_and_notify"
    )
    assert (
        cns_orchestrator.evaluate_orchestrator_authority_gate(
            "auto_decide", "escalate_and_wait", "auto_decide", "auto_decide", False, "agent", False, True
        )
        == "escalate_parent"
    )
    assert (
        cns_orchestrator.evaluate_orchestrator_authority_gate(
            "auto_decide", "auto_decide", "auto_decide", "escalate_and_wait", False, "human", False, True
        )
        == "escalate_root_human"
    )

    with pytest.raises(ValueError, match="leader_type"):
        cns_orchestrator.evaluate_orchestrator_authority_gate(
            "auto_decide", "auto_decide", "auto_decide", "auto_decide", False, "bot", False, True
        )


def test_webhook_ssrf_matrix_theorems_and_live_python_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "WebhookSsrfMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "non_https_scheme_always_denied",
        "embedded_credentials_always_denied",
        "non_public_ip_denied_by_default",
        "allow_implies_https_no_creds_and_safe_ip",
        "https_public_no_creds_always_allowed",
        "link_local_metadata_never_allowed_by_default",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*WebhookScheme\.(\w+),\s*(true|false),\s*IpClass\.(\w+),\s*(true|false)\s*=>\s*WebhookUrlDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(cns_webhooks.VALID_WEBHOOK_SCHEMES)
        * 2
        * len(cns_webhooks.VALID_WEBHOOK_IP_CLASSES)
        * 2
    )
    assert len(arms) == expected_count == 140

    parsed = {
        (s, c == "true", ip, ap == "true"): dec
        for s, c, ip, ap, dec in arms
    }
    for s in cns_webhooks.VALID_WEBHOOK_SCHEMES:
        for c in (False, True):
            for ip in cns_webhooks.VALID_WEBHOOK_IP_CLASSES:
                for ap in (False, True):
                    expected = cns_webhooks.evaluate_webhook_url_policy(s, c, ip, ap)
                    assert parsed[(s, c, ip, ap)] == expected
                    if s != "https":
                        assert expected == "deny_scheme"
                    elif c:
                        assert expected == "deny_credentials"
                    elif ip != "global_public" and not ap:
                        assert expected == "deny_private_ip"
                    else:
                        assert expected == "allow"

    with pytest.raises(ValueError, match="scheme"):
        cns_webhooks.evaluate_webhook_url_policy("gopher", False, "global_public", False)
    with pytest.raises(ValueError, match="ip_class"):
        cns_webhooks.evaluate_webhook_url_policy("https", False, "bogus_ip", False)


def test_skeptic_done_gate_matrix_theorems_and_live_python_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "SkepticDoneGateMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "disabled_bypasses",
        "upstream_locked_blocks_skip",
        "repo_optin_skip_always_audited",
        "defects_with_reopen_always_reopen",
        "defects_never_pass_clean",
        "pass_clean_iff_enabled_unskipped_defect_free",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*SkepticDoneDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 32
    parsed = {
        (a == "true", ul == "true", sk == "true", hd == "true", ro == "true"): dec
        for a, ul, sk, hd, ro, dec in arms
    }
    for a in (False, True):
        for ul in (False, True):
            for sk in (False, True):
                for hd in (False, True):
                    for ro in (False, True):
                        expected = cns_orchestrator.evaluate_skeptic_done_gate(a, ul, sk, hd, ro)
                        assert parsed[(a, ul, sk, hd, ro)] == expected


def test_visibility_exception_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    all_mods = sorted((LEAN_DIR / "CnsFormal").glob("*.lean"))
    assert len(all_mods) == 77
    assert len(exporter.generate_lean_files()) == 77
    assert re.search(r"^import\s+CnsFormal\.HebbianSignalGateMatrix\s*$", root_lean, flags=re.MULTILINE)
    assert re.search(r"^import\s+CnsFormal\.VisibilityExceptionGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "VisibilityExceptionGateMatrix.lean").read_text(encoding="utf-8")
    required_theorems = (
        "table_matches_model",
        "raw_credential_never_allowed",
        "unpinned_tamper_blocks_confidential_git",
        "confidential_never_passes_public_export",
        "local_private_never_in_git_or_public_export",
        "private_team_allows_pinned_repo_private",
        "valid_human_exception_honored_when_pinned",
        "gate_exhaustive_coverage",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*RepoPosture\.(\w+),\s*ContentClass\.(\w+),\s*TargetSurface\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*VisibilityGateDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(cns_privacy.VISIBILITY_GATE_POSTURES)
        * len(cns_privacy.VISIBILITY_GATE_CONTENT_CLASSES)
        * len(cns_privacy.VISIBILITY_GATE_SURFACES)
        * 2
        * 2
        * 2
    )
    assert len(arms) == expected_count == 384

    ctor_to_posture = {
        "public_posture": "public",
        "private_may_publish": "private_may_publish",
        "private_team": "private_team",
        "local_only": "local_only",
    }
    parsed = {
        (ctor_to_posture[rp], cc, ts, pin == "true", fl == "true", exc == "true"): dec
        for rp, cc, ts, pin, fl, exc, dec in arms
    }
    for rp in cns_privacy.VISIBILITY_GATE_POSTURES:
        for cc in cns_privacy.VISIBILITY_GATE_CONTENT_CLASSES:
            for ts in cns_privacy.VISIBILITY_GATE_SURFACES:
                for pin in (False, True):
                    for fl in (False, True):
                        for exc in (False, True):
                            expected = cns_privacy.evaluate_visibility_exception_gate(rp, cc, ts, pin, fl, exc)
                            assert parsed[(rp, cc, ts, pin, fl, exc)] == expected

    with pytest.raises(ValueError):
        cns_privacy.evaluate_visibility_exception_gate("bogus", "public_safe", "git_tracked", True, False, False)


def test_model_routing_budget_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.ModelRoutingBudgetGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "ModelRoutingBudgetGateMatrix.lean").read_text(encoding="utf-8")
    required_theorems = (
        "table_matches_model",
        "unconfigured_never_spends",
        "cap_breach_downgrades_to_zero_cost",
        "verifier_same_family_denied",
        "unapproved_fallback_escalation_denied",
        "max_tokens_never_silent_success",
        "untrusted_card_override_denied",
        "allow_paid_call_iff",
        "gate_exhaustive_coverage",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    table_block = txt.split("def evaluateModelRoutingBudgetGate", 1)[1].split("private theorem", 1)[0]
    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*"
        r"ModelRoutingBudgetDecision\.(\w+)\s*$",
        table_block,
        flags=re.MULTILINE,
    )
    assert len(arms) == 256
    parsed = {tuple(x == "true" for x in row[:8]): row[8] for row in arms}
    for pc in (False, True):
        for ip in (False, True):
            for wb in (False, True):
                for co in (False, True):
                    for vf in (False, True):
                        for ft in (False, True):
                            for cb in (False, True):
                                for nt in (False, True):
                                    expected = cns_llm_router.evaluate_model_routing_budget_gate(
                                        pc, ip, wb, co, vf, ft, cb, nt
                                    )
                                    assert parsed[(pc, ip, wb, co, vf, ft, cb, nt)] == expected


def test_external_skill_admission_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.ExternalSkillAdmissionGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "ExternalSkillAdmissionGateMatrix.lean").read_text(encoding="utf-8")
    required_theorems = (
        "table_matches_model",
        "trap_or_constitution_violation_always_denied",
        "unallowlisted_source_always_denied",
        "unpinned_ref_always_denied",
        "non_osi_license_always_denied",
        "unapproved_agent_never_admits",
        "mandated_agent_never_admits_direct",
        "mandated_agent_without_mandate_never_admits",
        "gate_exhaustive_coverage",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    table_block = txt.split("def evaluateExternalSkillAdmissionGate", 1)[1].split("private theorem", 1)[0]
    arms = re.findall(
        r"^\s*\|\s*ExternalSkillActorKind\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false)\s*=>\s*ExternalSkillAdmissionDecision\.(\w+)\s*$",
        table_block,
        flags=re.MULTILINE,
    )
    assert len(arms) == len(cns_skills.EXTERNAL_SKILL_ACTOR_KINDS) * (2 ** 6) == 192
    parsed = {
        (ak, sa == "true", pv == "true", ol == "true", tc == "true", mo == "true", rc == "true"): dec
        for ak, sa, pv, ol, tc, mo, rc, dec in arms
    }
    for ak in cns_skills.EXTERNAL_SKILL_ACTOR_KINDS:
        for sa in (False, True):
            for pv in (False, True):
                for ol in (False, True):
                    for tc in (False, True):
                        for mo in (False, True):
                            for rc in (False, True):
                                expected = cns_skills.evaluate_external_skill_admission_gate(
                                    ak, sa, pv, ol, tc, mo, rc
                                )
                                assert parsed[(ak, sa, pv, ol, tc, mo, rc)] == expected


def test_intake_routing_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.IntakeRoutingGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "IntakeRoutingGateMatrix.lean").read_text(encoding="utf-8")
    required_theorems = (
        "untrusted_external_executable_unpromoted_quarantined",
        "executable_without_human_promotion_always_quarantined",
        "low_confidence_without_explicit_route_quarantined",
        "low_confidence_no_explicit_route_never_allows",
        "allow_executable_promoted_iff",
        "triage_inbox_and_unknown_always_quarantined",
        "allow_non_code_stream_iff",
        "gate_exhaustive_coverage",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*TargetStreamKind\.(\w+),\s*TrustTier\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*IntakeRoutingDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    expected_count = (
        len(cns_routing.VALID_ROUTING_TARGET_STREAM_KINDS)
        * len(cns_routing.VALID_INTAKE_TRUST_TIERS)
        * 2
        * 2
        * 2
    )
    assert len(arms) == expected_count == 96

    parsed = {
        (sk, tt, promo == "true", conf == "true", expl == "true"): dec
        for sk, tt, promo, conf, expl, dec in arms
    }
    for sk in cns_routing.VALID_ROUTING_TARGET_STREAM_KINDS:
        for tt in cns_routing.VALID_INTAKE_TRUST_TIERS:
            for promo in (False, True):
                for conf in (False, True):
                    for expl in (False, True):
                        expected = cns_routing.evaluate_intake_routing_gate(sk, tt, promo, conf, expl)
                        assert parsed[(sk, tt, promo, conf, expl)] == expected
                        if sk == "executable_code" and not promo:
                            assert expected == "quarantine_executable_unpromoted"
                        if sk == "non_code_stream" and not conf and not expl:
                            assert expected == "quarantine_low_confidence"
                        if sk in ("triage_inbox", "unknown"):
                            assert expected == "quarantine_triage_inbox"

    assert cns_routing.evaluate_intake_routing_gate("bogus", "local_self", True, True, True) == "deny_invalid_input"
    assert cns_routing.evaluate_intake_routing_gate("non_code_stream", "bogus", True, True, True) == "deny_invalid_input"


def test_ambient_conflict_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.AmbientConflictGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "AmbientConflictGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "at_most_one_spokesperson_ask",
        "zero_silent_write_on_active_overlap",
        "guaranteed_resume_on_user_answer",
        "no_overlap_or_same_session_always_allows",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*ConflictState\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*AmbientAction\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == len(cns_ambient.AMBIENT_CONFLICT_STATES) * 32 == 128

    parsed = {
        (ov == "true", same_s == "true", st, spoke == "true", ans == "true", force == "true"): act
        for ov, same_s, st, spoke, ans, force, act in arms
    }
    for ov in (False, True):
        for same_s in (False, True):
            for st in cns_ambient.AMBIENT_CONFLICT_STATES:
                for spoke in (False, True):
                    for ans in (False, True):
                        for force in (False, True):
                            allowed, action, _reason = cns_ambient.evaluate_ambient_conflict_gate(
                                ov, same_s, st, spoke, ans, force
                            )
                            assert parsed[(ov, same_s, st, spoke, ans, force)] == action
                            assert allowed == (action in ("allow", "resume_with_decision"))


def test_openapi_call_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.OpenApiCallGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "OpenApiCallGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "unregistered_always_denied",
        "non_allowlisted_host_always_denied",
        "unsafe_scheme_always_denied",
        "non_env_auth_always_denied",
        "dry_run_always_safe_for_valid_ops",
        "irreversible_always_requires_human_approved",
        "irreversible_execute_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*EffectClass\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*OpenApiGateVerdict\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == len(cns_openapi.OPENAPI_EFFECT_CLASSES) * 128 == 640

    parsed = {
        (
            reg == "true",
            host_ok == "true",
            scheme_ok == "true",
            eff,
            exec_req == "true",
            mut_ok == "true",
            human_ok == "true",
            env_ok == "true",
        ): reason
        for reg, host_ok, scheme_ok, eff, exec_req, mut_ok, human_ok, env_ok, reason in arms
    }
    for reg in (False, True):
        for host_ok in (False, True):
            for scheme_ok in (False, True):
                for eff in cns_openapi.OPENAPI_EFFECT_CLASSES:
                    for exec_req in (False, True):
                        for mut_ok in (False, True):
                            for human_ok in (False, True):
                                for env_ok in (False, True):
                                    allowed, mode, reason = cns_openapi.evaluate_openapi_call_gate(
                                        reg, host_ok, scheme_ok, eff, exec_req, mut_ok, human_ok, env_ok
                                    )
                                    assert parsed[(reg, host_ok, scheme_ok, eff, exec_req, mut_ok, human_ok, env_ok)] == reason
                                    if eff == "irreversible" and exec_req and not human_ok:
                                        assert (allowed, mode) == (False, "deny")


def test_chain_launch_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.ChainLaunchGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "ChainLaunchGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "kill_switch_supremacy",
        "unapproved_or_drifted_digest_always_denied",
        "board_paused_always_denied",
        "upstream_blocked_halts_cascade",
        "awaiting_decision_holds_for_human",
        "stream_limit_and_concurrency_cap_enforced",
        "worktree_and_adapter_containment_enforced",
        "allow_launch_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*UpstreamState\.(\w+),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*ChainLaunchDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == len(cns_chain.CHAIN_UPSTREAM_STATES) * 128 == 512

    parsed = {
        (
            app_ok == "true",
            ks == "true",
            bp == "true",
            ust,
            slim == "true",
            ccap == "true",
            wt == "true",
            ad == "true",
        ): dec
        for app_ok, ks, bp, ust, slim, ccap, wt, ad, dec in arms
    }
    for app_ok in (False, True):
        for ks in (False, True):
            for bp in (False, True):
                for ust in cns_chain.CHAIN_UPSTREAM_STATES:
                    for slim in (False, True):
                        for ccap in (False, True):
                            for wt in (False, True):
                                for ad in (False, True):
                                    expected = cns_chain.evaluate_chain_launch_gate(
                                        app_ok, ks, bp, ust, slim, ccap, wt, ad
                                    )
                                    assert parsed[(app_ok, ks, bp, ust, slim, ccap, wt, ad)] == expected
                                    if ks:
                                        assert expected == "deny_kill_switch"


def test_followon_triage_gate_matrix_theorems_and_live_python_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.FollowOnTriageGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "FollowOnTriageGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "kill_switch_supremacy",
        "decision_kind_always_escalates_to_human",
        "untrusted_source_never_auto_executes",
        "protected_path_never_auto_executes",
        "visibility_private_never_routes_to_public_carding",
        "autopilot_disabled_or_budget_or_policy_blocks_auto",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*FollowOnKind\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*FollowOnTriageDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == len(cns_followon.FOLLOWON_KINDS) * 128 == 512

    parsed = {
        (
            k,
            vis == "true",
            untr == "true",
            prot == "true",
            ap == "true",
            ks == "true",
            pol == "true",
            bud == "true",
        ): dec
        for k, vis, untr, prot, ap, ks, pol, bud, dec in arms
    }
    for k in cns_followon.FOLLOWON_KINDS:
        for vis in (False, True):
            for untr in (False, True):
                for prot in (False, True):
                    for ap in (False, True):
                        for ks in (False, True):
                            for pol in (False, True):
                                for bud in (False, True):
                                    expected = cns_followon.evaluate_followon_triage_gate(
                                        k, vis, untr, prot, ap, ks, pol, bud
                                    )
                                    assert parsed[(k, vis, untr, prot, ap, ks, pol, bud)] == expected
                                    if vis:
                                        assert expected != "autopilot_card_and_queue"
                                    if k == "decision" and not ks:
                                        assert expected == "escalate_human_decision"


def test_hebbian_signal_gate_matrix_theorems_and_live_python_parity() -> None:
    import cns_recall

    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+CnsFormal\.HebbianSignalGateMatrix\s*$", root_lean, flags=re.MULTILINE)

    txt = (LEAN_DIR / "CnsFormal" / "HebbianSignalGateMatrix.lean").read_text(encoding="utf-8")
    assert "sorry" not in txt
    assert "axiom " not in txt
    for thm in (
        "table_matches_model",
        "internal_caller_never_reinforces",
        "unconfirmed_neighbor_never_reinforces",
        "stale_followup_open_never_reinforces",
        "stale_verified_citation_never_reinforces",
        "private_signal_never_reinforces_public",
        "public_context_never_reinforces_private",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*HebbianSignalKind\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*HebbianSignalDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == len(cns_recall.HEBBIAN_SIGNAL_KINDS) * 16 == 64

    parsed = {
        (k, is_int == "true", in_win == "true", t_priv == "true", e_priv == "true"): dec
        for k, is_int, in_win, t_priv, e_priv, dec in arms
    }
    for k in cns_recall.HEBBIAN_SIGNAL_KINDS:
        for is_int in (False, True):
            for in_win in (False, True):
                for t_priv in (False, True):
                    for e_priv in (False, True):
                        expected = cns_recall.evaluate_hebbian_signal_gate(k, is_int, in_win, t_priv, e_priv)
                        assert parsed[(k, is_int, in_win, t_priv, e_priv)] == expected
                        if t_priv:
                            assert expected != "reinforce_public"
                        if is_int or k == "neighbor_exposure":
                            assert expected not in ("reinforce_public", "reinforce_private")
