"""Tests for EOS v1.9.0 Addons Lean 4 Gate Matrices (49 -> 56 Modules, S3-02g).

Verifies 100% exhaustive live-Python parity, zero ``sorry`` / ``axiom``,
import wiring in ``formal/lean/CnsFormal.lean``, required safety theorems,
and exporter tamper detection across all 7 newly formalized operational-addon
gates:
  1. ControlLoopAuthorityGateMatrix (400 states)
  2. SkillPolicySandboxGateMatrix (64 states)
  3. HumanWaitGateMatrix (160 states)
  4. CapabilityPreflightGateMatrix (48 states)
  5. McpHttpAuthGateMatrix (64 states)
  6. CardArchiveTrashGateMatrix (160 states)
  7. OwnerEmailCosGateMatrix (64 states)
"""

from __future__ import annotations

import itertools
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
LEAN_DIR = ROOT / "formal" / "lean"

for _p in (FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_card_lifecycle  # noqa: E402
import cns_control_loops  # noqa: E402
import cns_email_cos  # noqa: E402
import cns_human_wait  # noqa: E402
import cns_mcp_http  # noqa: E402
import cns_methodologies  # noqa: E402
import export_cns_tables_to_lean as exporter  # noqa: E402


def _assert_theorems_present(lean_text: str, theorem_names: tuple[str, ...]) -> None:
    for thm in theorem_names:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", lean_text), f"Missing theorem {thm}"


def test_lean_56_modules_zero_sorry_zero_axiom_and_7_addon_matrices_live_parity() -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    all_mods = sorted((LEAN_DIR / "CnsFormal").glob("*.lean"))
    assert len(all_mods) == 70
    assert len(exporter.generate_lean_files()) == 70

    for lean_file in sorted(LEAN_DIR.rglob("*.lean")):
        txt = lean_file.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt), f"Found 'sorry' in {lean_file}"
        assert not re.search(r"\baxiom\b", txt), f"Found 'axiom' in {lean_file}"

    addon_mods = (
        "ControlLoopAuthorityGateMatrix",
        "SkillPolicySandboxGateMatrix",
        "HumanWaitGateMatrix",
        "CapabilityPreflightGateMatrix",
        "McpHttpAuthGateMatrix",
        "CardArchiveTrashGateMatrix",
        "OwnerEmailCosGateMatrix",
    )
    for mod in addon_mods:
        assert re.search(rf"^import\s+CnsFormal\.{mod}\s*$", root_lean, flags=re.MULTILINE)
        assert (LEAN_DIR / "CnsFormal" / f"{mod}.lean").is_file()

    # 1. ControlLoopAuthorityGateMatrix (1,600 states)
    cl_txt = (LEAN_DIR / "CnsFormal" / "ControlLoopAuthorityGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        cl_txt,
        (
            "table_matches_model",
            "cyclic_deadlock_always_halts",
            "quarantine_blocks_non_human_dispatch",
            "reflex_never_dispatches",
            "unsupervised_swarm_blocks_autopilot",
            "non_human_allow_dispatch_implies_primary",
            "single_owner_authority_per_scope",
            "single_owner_authority",
            "post_verify_freeze_blocks_non_human_injection",
            "watcher_inactive_holds_for_human_triage",
            "gate_exhaustive_coverage",
        ),
    )
    cl_arms = re.findall(
        r"^\s*\|\s*ControlTopology\.(\w+),\s*ControlActor\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*ControlAuthorityDecision\.(\w+)\s*$",
        cl_txt,
        flags=re.MULTILINE,
    )
    assert len(cl_arms) == 1600
    cl_map = {
        (topo, actor, q == "true", pv == "true", cyc == "true", w == "true", ths == "true", aps == "true"): dec
        for topo, actor, q, pv, cyc, w, ths, aps, dec in cl_arms
    }
    for topo in cns_control_loops.TOPOLOGIES:
        for actor in cns_control_loops.CONTROL_ACTORS:
            for combo in itertools.product((False, True), repeat=6):
                assert cl_map[(topo, actor, *combo)] == cns_control_loops.evaluate_control_loop_authority_gate(
                    topo, actor, *combo
                )

    # 2. SkillPolicySandboxGateMatrix (64 states)
    sp_txt = (LEAN_DIR / "CnsFormal" / "SkillPolicySandboxGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        sp_txt,
        (
            "trap_unconditionally_denies",
            "constitution_or_layer0_conflict_unconditionally_denies",
            "hard_conflict_without_authorized_mandate_escalates_to_human",
            "hard_conflict_with_authorized_mandate_escalates_to_mandated_agent",
            "allow_direct_iff_zero_conflicts",
            "gate_exhaustive_coverage",
        ),
    )
    sp_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*SkillPolicySandboxDecision\.(\w+)\s*$",
        sp_txt,
        flags=re.MULTILINE,
    )
    assert len(sp_arms) == 64
    sp_map = {tuple(x == "true" for x in row[:6]): row[6] for row in sp_arms}
    for combo in itertools.product((False, True), repeat=6):
        assert sp_map[combo] == cns_methodologies.evaluate_skill_policy_sandbox_gate(*combo)

    # 3. HumanWaitGateMatrix (160 states)
    hw_txt = (LEAN_DIR / "CnsFormal" / "HumanWaitGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        hw_txt,
        (
            "table_matches_model",
            "waiting_card_exempt_from_stale_reclaim",
            "wall_clock_paused_while_waiting",
            "single_reminder_never_double_fires",
            "send_reminder_iff",
            "resume_strictly_human_only_on_active_wait",
            "gate_exhaustive_coverage",
        ),
    )
    hw_arms = re.findall(
        r"^\s*\|\s*HumanWaitAction\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*HumanWaitDecision\.(\w+)\s*$",
        hw_txt,
        flags=re.MULTILINE,
    )
    assert len(hw_arms) == 160
    hw_map = {
        (act, vk == "true", w == "true", ih == "true", rem == "true", el == "true"): dec
        for act, vk, w, ih, rem, el, dec in hw_arms
    }
    for act in cns_human_wait.VALID_HUMAN_WAIT_GATE_ACTIONS:
        for combo in itertools.product((False, True), repeat=5):
            assert hw_map[(act, *combo)] == cns_human_wait.evaluate_human_wait_gate(act, *combo)

    # 4. CapabilityPreflightGateMatrix (48 states)
    cp_txt = (LEAN_DIR / "CnsFormal" / "CapabilityPreflightGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        cp_txt,
        (
            "table_matches_model",
            "local_ide_allows_all",
            "remote_env_fails_fast_on_any_desktop_capability",
            "allow_preflight_iff",
            "gate_exhaustive_coverage",
        ),
    )
    cp_arms = re.findall(
        r"^\s*\|\s*ExecutionEnv\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*CapabilityPreflightDecision\.(\w+)\s*$",
        cp_txt,
        flags=re.MULTILINE,
    )
    assert len(cp_arms) == 48
    cp_map = {
        (env, br == "true", kc == "true", lg == "true", gui == "true"): dec
        for env, br, kc, lg, gui, dec in cp_arms
    }
    for env in cns_human_wait.VALID_EXECUTION_ENVS:
        for combo in itertools.product((False, True), repeat=4):
            assert cp_map[(env, *combo)] == cns_human_wait.evaluate_capability_preflight_gate(env, *combo)

    # 5. McpHttpAuthGateMatrix (64 states)
    mh_txt = (LEAN_DIR / "CnsFormal" / "McpHttpAuthGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        mh_txt,
        (
            "non_loopback_bind_always_denies",
            "invalid_token_store_always_denies",
            "invalid_bearer_always_denies",
            "rate_limit_exceeded_always_denies",
            "invalid_profile_always_denies",
            "disallowed_method_always_denies",
            "allow_mcp_http_iff",
            "gate_exhaustive_coverage",
        ),
    )
    mh_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*McpHttpAuthDecision\.(\w+)\s*$",
        mh_txt,
        flags=re.MULTILINE,
    )
    assert len(mh_arms) == 64
    mh_map = {tuple(x == "true" for x in row[:6]): row[6] for row in mh_arms}
    for combo in itertools.product((False, True), repeat=6):
        assert mh_map[combo] == cns_mcp_http.evaluate_mcp_http_auth_gate(*combo)

    # 6. CardArchiveTrashGateMatrix (160 states)
    ca_txt = (LEAN_DIR / "CnsFormal" / "CardArchiveTrashGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        ca_txt,
        (
            "table_matches_model",
            "private_boundary_violation_always_denies",
            "purge_strictly_human_trashed_confirmed_unclaimed_iff",
            "non_human_never_purges",
            "claimed_card_cannot_archive_trash_or_purge",
            "restore_requires_in_trash",
            "gate_exhaustive_coverage",
        ),
    )
    ca_arms = re.findall(
        r"^\s*\|\s*CardLifecycleAction\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*CardArchiveTrashDecision\.(\w+)\s*$",
        ca_txt,
        flags=re.MULTILINE,
    )
    assert len(ca_arms) == 160
    ca_map = {
        (act, ih == "true", cl == "true", it == "true", cp == "true", pb == "true"): dec
        for act, ih, cl, it, cp, pb, dec in ca_arms
    }
    for act in cns_card_lifecycle.VALID_CARD_LIFECYCLE_ACTIONS:
        for combo in itertools.product((False, True), repeat=5):
            assert ca_map[(act, *combo)] == cns_card_lifecycle.evaluate_card_archive_trash_gate(act, *combo)

    # 7. OwnerEmailCosGateMatrix (64 states)
    oe_txt = (LEAN_DIR / "CnsFormal" / "OwnerEmailCosGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        oe_txt,
        (
            "allow_owner_cos_dispatch_iff",
            "any_failure_quarantines_to_inbox",
            "spf_failure_quarantines",
            "dkim_failure_quarantines",
            "dmarc_failure_quarantines",
            "non_owner_sender_quarantines",
            "loop_detected_quarantines",
            "replayed_email_quarantines",
            "gate_exhaustive_coverage",
        ),
    )
    oe_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*OwnerEmailCosDecision\.(\w+)\s*$",
        oe_txt,
        flags=re.MULTILINE,
    )
    assert len(oe_arms) == 64
    oe_map = {tuple(x == "true" for x in row[:6]): row[6] for row in oe_arms}
    for combo in itertools.product((False, True), repeat=6):
        assert oe_map[combo] == cns_email_cos.evaluate_owner_email_cos_gate(*combo)


def test_lean_exporter_check_and_tamper_detection_v190_addons(tmp_path: Path) -> None:
    check_live = subprocess.run(
        [sys.executable, str(SCRIPTS / "export_cns_tables_to_lean.py"), "--check"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert check_live.returncode == 0, check_live.stderr

    tmp_lean = tmp_path / "lean"
    shutil.copytree(LEAN_DIR, tmp_lean)
    assert exporter.check_lean_files(tmp_lean) == []

    tamper_targets = (
        (
            "ControlLoopAuthorityGateMatrix.lean",
            "=> ControlAuthorityDecision.halt_cyclic_deadlock",
            "=> ControlAuthorityDecision.allow_dispatch",
        ),
        (
            "SkillPolicySandboxGateMatrix.lean",
            "=> SkillPolicySandboxDecision.deny_trap_or_constitution_violation",
            "=> SkillPolicySandboxDecision.allow_direct",
        ),
        (
            "HumanWaitGateMatrix.lean",
            "=> HumanWaitDecision.deny_invalid_awaiting_kind",
            "=> HumanWaitDecision.allow_enter_human_wait",
        ),
        (
            "CapabilityPreflightGateMatrix.lean",
            "=> CapabilityPreflightDecision.fail_fast_missing_desktop_capability",
            "=> CapabilityPreflightDecision.allow_preflight",
        ),
        (
            "McpHttpAuthGateMatrix.lean",
            "=> McpHttpAuthDecision.deny_non_loopback_bind",
            "=> McpHttpAuthDecision.allow_mcp_http",
        ),
        (
            "CardArchiveTrashGateMatrix.lean",
            "=> CardArchiveTrashDecision.deny_private_boundary_violation",
            "=> CardArchiveTrashDecision.allow_human_permanent_purge",
        ),
        (
            "OwnerEmailCosGateMatrix.lean",
            "=> OwnerEmailCosDecision.quarantine_to_inbox_spf_failed",
            "=> OwnerEmailCosDecision.allow_owner_cos_dispatch",
        ),
    )
    for fname, old_tok, new_tok in tamper_targets:
        target = tmp_lean / "CnsFormal" / fname
        orig = target.read_text(encoding="utf-8")
        mutated = orig.replace(old_tok, new_tok, 1)
        assert mutated != orig, fname
        target.write_text(mutated, encoding="utf-8")
        mismatches = exporter.check_lean_files(tmp_lean)
        assert mismatches and any("Drift detected" in m for m in mismatches)
        exporter.write_lean_files(tmp_lean)
        assert exporter.check_lean_files(tmp_lean) == []
