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
SCRIPTS_DIR = REPO_ROOT / "scripts"
LEAN_DIR = REPO_ROOT / "formal" / "lean"
EXPORTER = SCRIPTS_DIR / "export_eos_tables_to_lean.py"

if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_mcp  # noqa: E402
import eos_trust  # noqa: E402
import epic  # noqa: E402
import export_eos_tables_to_lean as exporter  # noqa: E402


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
    root_mod = LEAN_DIR / "EOSFormal.lean"
    gov = LEAN_DIR / "EOSFormal" / "GovernanceMatrix.lean"
    ctrl = LEAN_DIR / "EOSFormal" / "ControlLattice.lean"
    zt = LEAN_DIR / "EOSFormal" / "ZeroTrustClaimMatrix.lean"
    mcp = LEAN_DIR / "EOSFormal" / "McpProfileMatrix.lean"

    for path in (toolchain, lakefile, root_mod, gov, ctrl, zt, mcp):
        assert path.is_file(), f"Missing Lean file: {path}"

    assert toolchain.read_text(encoding="utf-8").strip() == "leanprover/lean4:v4.14.0"

    lake_txt = lakefile.read_text(encoding="utf-8")
    assert "import Lake" in lake_txt
    assert "open Lake DSL" in lake_txt
    assert "package «eos_formal» where" in lake_txt
    assert "@[default_target]" in lake_txt
    assert "lean_lib «EOSFormal» where" in lake_txt
    assert "mathlib" not in lake_txt.lower()

    root_txt = root_mod.read_text(encoding="utf-8")
    assert "import EOSFormal.GovernanceMatrix" in root_txt
    assert "import EOSFormal.ControlLattice" in root_txt
    assert "import EOSFormal.ZeroTrustClaimMatrix" in root_txt
    assert "import EOSFormal.McpProfileMatrix" in root_txt


def test_zero_sorry_and_zero_axiom_in_all_lean_files() -> None:
    lean_files = sorted(LEAN_DIR.rglob("*.lean"))
    assert len(lean_files) >= 5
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
    gov_path = tmp_lean / "EOSFormal" / "GovernanceMatrix.lean"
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
    ctrl_path = tmp_lean / "EOSFormal" / "ControlLattice.lean"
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
    mcp_path = tmp_lean / "EOSFormal" / "McpProfileMatrix.lean"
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

    # 4. Missing file detection
    ctrl_path.unlink()
    missing_proc = _run_exporter("--check", "--output-dir", str(tmp_lean))
    assert missing_proc.returncode != 0
    assert "Missing generated Lean file" in missing_proc.stderr


def test_governance_matrix_theorems_and_live_python_parity() -> None:
    gov_text = (LEAN_DIR / "EOSFormal" / "GovernanceMatrix.lean").read_text(encoding="utf-8")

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
                expected = eos_config.evaluate_messaging_policy(
                    role,
                    policy,
                    is_broadcast=eos_board._is_broadcast_target(target_str),
                )
                assert parsed_msg[(role, policy, target_ctor)] == expected

    for fn_name, py_fn in (
        ("canApproveModeration", eos_config.can_approve_moderation),
        ("canOverridePause", eos_config.can_override_pause),
        ("canManageTeam", eos_config.can_manage_team),
    ):
        section = gov_text.split(f"def {fn_name}", 1)[1].split("\n\n", 1)[0]
        arms = dict(re.findall(r"\|\s*Role\.(\w+)\s*=>\s*(true|false)", section))
        assert set(arms) == set(exporter.ROLES)
        for role in exporter.ROLES:
            assert (arms[role] == "true") is py_fn(role)


def test_control_lattice_theorems_and_live_python_parity() -> None:
    ctrl_text = (LEAN_DIR / "EOSFormal" / "ControlLattice.lean").read_text(encoding="utf-8")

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

    # Verify mergeControl table matches eos_board.merge_control_states
    merge_matches = re.findall(
        r"^\s*\|\s*ControlState\.(\w+),\s*ControlState\.(\w+)\s*=>\s*ControlState\.(\w+)\s*$",
        ctrl_text,
        flags=re.MULTILINE,
    )
    assert len(merge_matches) == len(exporter.CONTROL_CASES) ** 2
    parsed_merge = {(a, b): out for a, b, out in merge_matches}

    for name_a, dict_a in exporter.CONTROL_CASES:
        for name_b, dict_b in exporter.CONTROL_CASES:
            merged = eos_board.merge_control_states(dict_a, dict_b)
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
    zt_text = (LEAN_DIR / "EOSFormal" / "ZeroTrustClaimMatrix.lean").read_text(encoding="utf-8")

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
        len(eos_trust.VALID_ACTOR_CLASSES)
        * 2
        * len(eos_trust.VALID_CARD_TRUST_STATES)
        * len(eos_trust.VALID_CARD_RISK_LEVELS)
        * 2
        * len(eos_trust.VALID_QUOTA_STATES)
    )
    assert len(arms) == expected_count == 384

    parsed = {
        (a, sb == "true", ct, cr, acc == "true", q): dec
        for a, sb, ct, cr, acc, q, dec in arms
    }
    for actor in eos_trust.VALID_ACTOR_CLASSES:
        for sb in (False, True):
            for ct in eos_trust.VALID_CARD_TRUST_STATES:
                for cr in eos_trust.VALID_CARD_RISK_LEVELS:
                    for acc in (False, True):
                        for q in eos_trust.VALID_QUOTA_STATES:
                            expected = eos_trust.evaluate_zero_trust_claim_gate(
                                actor, sb, ct, cr, acc, q
                            )
                            assert parsed[(actor, sb, ct, cr, acc, q)] == expected


def test_mcp_profile_matrix_theorems_and_live_python_parity() -> None:
    mcp_text = (LEAN_DIR / "EOSFormal" / "McpProfileMatrix.lean").read_text(encoding="utf-8")

    required_theorems = (
        "human_only_escape_always_denied",
        "readonly_only_allows_read",
        "cos_allows_read_and_cos_write_but_denies_claim",
        "full_allows_non_escape_tiers_only",
        "only_human_only_escape_returns_deny_human_only",
        "read_tier_allowed_in_all_profiles",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", mcp_text), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*McpProfile\.(\w+),\s*McpToolTier\.(\w+)\s*=>\s*McpGateDecision\.(\w+)\s*$",
        mcp_text,
        flags=re.MULTILINE,
    )
    expected_count = len(eos_mcp.VALID_MCP_PROFILES) * len(eos_mcp.VALID_MCP_TOOL_TIERS)
    assert len(arms) == expected_count == 12

    parsed = {(profile, tier): decision for profile, tier, decision in arms}
    for profile in eos_mcp.VALID_MCP_PROFILES:
        for tier in eos_mcp.VALID_MCP_TOOL_TIERS:
            expected = eos_mcp.evaluate_mcp_tool_gate(profile, tier)
            assert parsed[(profile, tier)] == expected

    # Verify every profile denies human_only_escape and allows read
    for profile in eos_mcp.VALID_MCP_PROFILES:
        assert parsed[(profile, "human_only_escape")] == "deny_human_only"
        assert parsed[(profile, "read")] == "allow"

    # Verify every registered MCP tool uses a valid non-escape tier
    assert len(eos_mcp.TOOL_REGISTRY) == 24
    for tool_name, spec in eos_mcp.TOOL_REGISTRY.items():
        assert spec.tier in eos_mcp.VALID_MCP_TOOL_TIERS, f"{tool_name} has invalid tier {spec.tier}"
        assert spec.tier != "human_only_escape", f"{tool_name} must never expose human_only_escape"
