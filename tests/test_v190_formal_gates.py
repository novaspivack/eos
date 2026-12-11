"""Tests for EOS v1.9.0 Formal Lean 4 Gate Matrices (56 Modules), TOCTOU Helpers,
and 2 Orthogonal TLA+ Models (9 Models / 18 Configs).
"""

from __future__ import annotations

import ast
import itertools
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
LEAN_DIR = ROOT / "formal" / "lean"
TLA_DIR = ROOT / "formal" / "tla"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import eos_v19_gates as gates  # noqa: E402
import export_eos_tables_to_lean as exporter  # noqa: E402
import run_tlc  # noqa: E402


def _assert_theorems_present(lean_text: str, theorem_names: tuple[str, ...]) -> None:
    for thm in theorem_names:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", lean_text), f"Missing theorem {thm}"


# ---------------------------------------------------------------------------
# 1. Lean 4 49-Module Parity, Zero Sorry/Axiom & Tamper Detection
# ---------------------------------------------------------------------------


def test_lean_49_modules_and_all_8_v19_matrices_live_parity() -> None:
    root_lean = (LEAN_DIR / "EOSFormal.lean").read_text(encoding="utf-8")
    all_mods = sorted((LEAN_DIR / "EOSFormal").glob("*.lean"))
    assert len(all_mods) == 63
    assert len(exporter.generate_lean_files()) == 63

    for lean_file in sorted(LEAN_DIR.rglob("*.lean")):
        txt = lean_file.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt), f"Found 'sorry' in {lean_file}"
        assert not re.search(r"\baxiom\b", txt), f"Found 'axiom' in {lean_file}"

    v19_mods = (
        "OutboundReplyGateMatrix",
        "SelfHealRetryGateMatrix",
        "AutoPrGateMatrix",
        "CrossRepoLinkGateMatrix",
        "KnowledgeCurationGateMatrix",
        "MandateEnforcementGateMatrix",
        "PolicyAmendmentGateMatrix",
        "DecisionBlockGateMatrix",
    )
    for mod in v19_mods:
        assert re.search(rf"^import\s+EOSFormal\.{mod}\s*$", root_lean, flags=re.MULTILINE)
        assert (LEAN_DIR / "EOSFormal" / f"{mod}.lean").is_file()

    # 1. OutboundReplyGateMatrix (288 states)
    or_txt = (LEAN_DIR / "EOSFormal" / "OutboundReplyGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        or_txt,
        (
            "table_matches_model",
            "untrusted_actor_always_denied",
            "autonomous_agent_never_live_sends",
            "unredacted_never_allowed",
            "unapproved_never_live_sends",
            "toctou_mismatch_never_live_sends",
            "rate_fuse_exceeded_never_live_sends",
            "private_visibility_never_posts_to_github_comment",
            "allow_live_send_iff",
            "gate_exhaustive_coverage",
        ),
    )
    or_arms = re.findall(
        r"^\s*\|\s*OutboundActor\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*OutboundChannel\.(\w+),\s*OutboundVisibility\.vis_(\w+)\s*=>\s*OutboundReplyDecision\.(\w+)\s*$",
        or_txt,
        flags=re.MULTILINE,
    )
    assert len(or_arms) == 288
    or_map = {
        (a, b == "true", c == "true", d == "true", e == "true", ch, vis): dec
        for a, b, c, d, e, ch, vis, dec in or_arms
    }
    for actor in gates.VALID_OUTBOUND_ACTORS:
        for ha, tc, rf, pr in itertools.product((False, True), repeat=4):
            for ch in gates.VALID_OUTBOUND_CHANNELS:
                for vis in gates.VALID_OUTBOUND_VISIBILITIES:
                    assert or_map[(actor, ha, tc, rf, pr, ch, vis)] == gates.evaluate_outbound_reply_gate(
                        actor, ha, tc, rf, pr, ch, vis
                    )

    # 2. SelfHealRetryGateMatrix (64 states)
    sh_txt = (LEAN_DIR / "EOSFormal" / "SelfHealRetryGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        sh_txt,
        (
            "kill_switch_always_denied",
            "freeze_or_fence_always_denied",
            "retry_budget_exhausted_never_retries",
            "oscillation_repeat_never_retries",
            "non_monotonic_regression_never_retries",
            "diff_over_cap_never_retries",
            "allow_self_heal_retry_iff",
            "gate_exhaustive_coverage",
        ),
    )
    sh_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*SelfHealRetryDecision\.(\w+)\s*$",
        sh_txt,
        flags=re.MULTILINE,
    )
    assert len(sh_arms) == 64
    sh_map = {tuple(x == "true" for x in row[:6]): row[6] for row in sh_arms}
    for combo in itertools.product((False, True), repeat=6):
        assert sh_map[combo] == gates.evaluate_self_heal_retry_gate(*combo)

    # 3. AutoPrGateMatrix (256 states)
    pr_txt = (LEAN_DIR / "EOSFormal" / "AutoPrGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        pr_txt,
        (
            "table_matches_model",
            "opt_in_disabled_always_denied",
            "push_policy_no_push_never_opens_pr",
            "invalid_branch_prefix_never_opens_pr",
            "non_draft_or_automerge_never_opens_pr",
            "secrets_detected_never_opens_pr",
            "stale_verify_never_opens_pr",
            "cross_model_not_pass_never_opens_pr",
            "rate_fuse_exceeded_never_opens_pr",
            "allow_draft_pr_iff",
            "gate_exhaustive_coverage",
        ),
    )
    pr_table_block = pr_txt.split("def evaluateAutoPrGate", 1)[1].split("private theorem", 1)[0]
    pr_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*AutoPrDecision\.(\w+)\s*$",
        pr_table_block,
        flags=re.MULTILINE,
    )
    assert len(pr_arms) == 256
    pr_map = {tuple(x == "true" for x in row[:8]): row[8] for row in pr_arms}
    for combo in itertools.product((False, True), repeat=8):
        assert pr_map[combo] == gates.evaluate_auto_pr_gate(*combo)

    # 4. CrossRepoLinkGateMatrix (64 states)
    cr_txt = (LEAN_DIR / "EOSFormal" / "CrossRepoLinkGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        cr_txt,
        (
            "invalid_slug_always_denied",
            "unregistered_repo_never_linked",
            "repo_security_failed_never_linked",
            "cycle_or_depth_exceeded_never_linked",
            "foreign_lock_never_allowed",
            "privacy_leak_never_allowed",
            "allow_cross_repo_link_iff",
            "gate_exhaustive_coverage",
        ),
    )
    cr_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*CrossRepoLinkDecision\.(\w+)\s*$",
        cr_txt,
        flags=re.MULTILINE,
    )
    assert len(cr_arms) == 64
    cr_map = {tuple(x == "true" for x in row[:6]): row[6] for row in cr_arms}
    for combo in itertools.product((False, True), repeat=6):
        assert cr_map[combo] == gates.evaluate_cross_repo_link_gate(*combo)

    # 5. KnowledgeCurationGateMatrix (64 states)
    kc_txt = (LEAN_DIR / "EOSFormal" / "KnowledgeCurationGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        kc_txt,
        (
            "invalid_schema_always_denied",
            "layer1_target_never_allowed",
            "privacy_violation_never_allowed",
            "quarantined_source_never_allowed",
            "missing_evidence_never_allowed",
            "ttl_expired_never_allowed",
            "allow_knowledge_curation_iff",
            "gate_exhaustive_coverage",
        ),
    )
    kc_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*KnowledgeCurationDecision\.(\w+)\s*$",
        kc_txt,
        flags=re.MULTILINE,
    )
    assert len(kc_arms) == 64
    kc_map = {tuple(x == "true" for x in row[:6]): row[6] for row in kc_arms}
    for combo in itertools.product((False, True), repeat=6):
        assert kc_map[combo] == gates.evaluate_knowledge_curation_gate(*combo)

    # 6. MandateEnforcementGateMatrix (25 lattice pairs + 160 enforcement states)
    me_txt = (LEAN_DIR / "EOSFormal" / "MandateEnforcementGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        me_txt,
        (
            "combine_commutative",
            "combine_idempotent",
            "combine_associative",
            "deny_dominates",
            "allow_identity",
            "combine_monotonic",
            "table_matches_model",
            "parse_error_always_fails_closed",
            "layer0_constitution_always_immutable",
            "shadow_mode_never_executes",
            "deny_verdict_never_executes",
            "hold_for_human_requires_human_approval",
            "require_cosign_requires_cosign_or_human",
            "gate_exhaustive_coverage",
        ),
    )
    comb_arms = re.findall(
        r"^\s*\|\s*MandateVerdict\.(\w+),\s*MandateVerdict\.(\w+)\s*=>\s*MandateVerdict\.(\w+)\s*$",
        me_txt,
        flags=re.MULTILINE,
    )
    assert len(comb_arms) == 25
    comb_map = {(a, b): c for a, b, c in comb_arms}
    for va in gates.VALID_MANDATE_VERDICTS:
        for vb in gates.VALID_MANDATE_VERDICTS:
            assert comb_map[(va, vb)] == gates.combine_verdicts(va, vb)

    me_arms = re.findall(
        r"^\s*\|\s*MandateVerdict\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*MandateEnforcementDecision\.(\w+)\s*$",
        me_txt,
        flags=re.MULTILINE,
    )
    assert len(me_arms) == 160
    me_map = {
        (v, a == "true", b == "true", c == "true", d == "true", e == "true"): dec
        for v, a, b, c, d, e, dec in me_arms
    }
    for v in gates.VALID_MANDATE_VERDICTS:
        for combo in itertools.product((False, True), repeat=5):
            assert me_map[(v, *combo)] == gates.evaluate_mandate_enforcement_gate(v, *combo)

    # 7. PolicyAmendmentGateMatrix (400 states)
    pa_txt = (LEAN_DIR / "EOSFormal" / "PolicyAmendmentGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        pa_txt,
        (
            "table_matches_model",
            "layer0_constitution_goal_always_immutable",
            "self_promotion_always_denied",
            "shadow_mode_never_mutates",
            "frozen_tier_never_mutates",
            "agent_never_self_widens",
            "agent_never_activates_live_policy",
            "unsigned_never_activates_live_policy",
            "l1_code_never_mutates_higher_layers",
            "l2_propose_never_mutates_l3_or_l4",
            "gate_exhaustive_coverage",
        ),
    )
    pa_arms = re.findall(
        r"^\s*\|\s*ImprovementActorTier\.(\w+),\s*AmendmentTargetLayer\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*PolicyAmendmentDecision\.(\w+)\s*$",
        pa_txt,
        flags=re.MULTILINE,
    )
    assert len(pa_arms) == 400
    pa_map = {
        (actor, layer, a == "true", b == "true", c == "true", d == "true"): dec
        for actor, layer, a, b, c, d, dec in pa_arms
    }
    for actor in gates.VALID_IMPROVEMENT_ACTOR_TIERS:
        for layer in gates.VALID_AMENDMENT_TARGET_LAYERS:
            for combo in itertools.product((False, True), repeat=4):
                assert pa_map[(actor, layer, *combo)] == gates.evaluate_policy_amendment_gate(
                    actor, layer, *combo
                )

    # 8. DecisionBlockGateMatrix (128 block states + 64 rollback states)
    db_txt = (LEAN_DIR / "EOSFormal" / "DecisionBlockGateMatrix.lean").read_text(encoding="utf-8")
    _assert_theorems_present(
        db_txt,
        (
            "block_table_matches_model",
            "inbox_only_always_denied",
            "self_resolution_always_denied",
            "stage4_non_human_always_denied",
            "pending_decision_always_blocks_regardless_of_flags",
            "allow_proceed_iff",
            "block_gate_exhaustive_coverage",
            "non_human_rollback_always_denied",
            "preview_sha_mismatch_never_rolls_back",
            "stale_mandate_epoch_never_rolls_back",
            "human_commit_conflict_never_rolls_back",
            "destructive_main_reset_never_allowed",
            "diamond_conflict_never_rolls_back",
            "allow_causal_rollback_iff",
            "rollback_gate_exhaustive_coverage",
        ),
    )
    db_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*DecisionBlockDecision\.(\w+)\s*$",
        db_txt,
        flags=re.MULTILINE,
    )
    assert len(db_arms) == 128
    db_map = {tuple(x == "true" for x in row[:7]): row[7] for row in db_arms}
    for combo in itertools.product((False, True), repeat=7):
        assert db_map[combo] == gates.evaluate_decision_block_gate(*combo)

    rb_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*DecisionRollbackDecision\.(\w+)\s*$",
        db_txt,
        flags=re.MULTILINE,
    )
    assert len(rb_arms) == 64
    rb_map = {tuple(x == "true" for x in row[:6]): row[6] for row in rb_arms}
    for combo in itertools.product((False, True), repeat=6):
        assert rb_map[combo] == gates.evaluate_decision_rollback_gate(*combo)


def test_lean_exporter_check_and_tamper_detection_v190(tmp_path: Path) -> None:
    check_live = subprocess.run(
        [sys.executable, str(SCRIPTS / "export_eos_tables_to_lean.py"), "--check"],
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
            "OutboundReplyGateMatrix.lean",
            "=> OutboundReplyDecision.deny_untrusted_actor",
            "=> OutboundReplyDecision.allow_live_send",
        ),
        (
            "SelfHealRetryGateMatrix.lean",
            "=> SelfHealRetryDecision.deny_kill_switch_active",
            "=> SelfHealRetryDecision.allow_self_heal_retry",
        ),
        (
            "AutoPrGateMatrix.lean",
            "=> AutoPrDecision.deny_opt_in_disabled",
            "=> AutoPrDecision.allow_draft_pr",
        ),
        (
            "CrossRepoLinkGateMatrix.lean",
            "=> CrossRepoLinkDecision.deny_invalid_slug",
            "=> CrossRepoLinkDecision.allow_cross_repo_link",
        ),
        (
            "KnowledgeCurationGateMatrix.lean",
            "=> KnowledgeCurationDecision.deny_invalid_schema",
            "=> KnowledgeCurationDecision.allow_knowledge_curation",
        ),
        (
            "MandateEnforcementGateMatrix.lean",
            "=> MandateEnforcementDecision.deny_policy_parse_or_fail_closed",
            "=> MandateEnforcementDecision.execute_allowed",
        ),
        (
            "PolicyAmendmentGateMatrix.lean",
            "=> PolicyAmendmentDecision.deny_immutable_constitution_goal",
            "=> PolicyAmendmentDecision.allow_live_policy_activation",
        ),
        (
            "DecisionBlockGateMatrix.lean",
            "=> DecisionBlockDecision.deny_inbox_only_forbidden",
            "=> DecisionBlockDecision.allow_proceed",
        ),
    )
    for fname, old_tok, new_tok in tamper_targets:
        target = tmp_lean / "EOSFormal" / fname
        orig = target.read_text(encoding="utf-8")
        mutated = orig.replace(old_tok, new_tok, 1)
        assert mutated != orig, fname
        target.write_text(mutated, encoding="utf-8")
        mismatches = exporter.check_lean_files(tmp_lean)
        assert mismatches and any("Drift detected" in m for m in mismatches)
        exporter.write_lean_files(tmp_lean)
        assert exporter.check_lean_files(tmp_lean) == []


# ---------------------------------------------------------------------------
# 2. Pure Python Gate Fail-Closed Semantics, Lattice Laws & TOCTOU Hashes
# ---------------------------------------------------------------------------


def test_gates_fail_closed_on_unknown_inputs_and_lattice_laws() -> None:
    assert gates.evaluate_outbound_reply_gate("rogue", True, True, True, True, "email", "private") == "deny_untrusted_actor"
    assert gates.evaluate_outbound_reply_gate("human", True, True, True, True, "webhook", "public") == "deny_autonomous_live_send"
    assert gates.evaluate_outbound_reply_gate("human", True, True, True, True, "email", "secret") == "deny_privacy_unredacted"

    assert gates.combine_verdicts("allow", "unknown_verdict") == "deny"
    assert gates.combine_verdicts("bogus", "allow") == "deny"
    for a in gates.VALID_MANDATE_VERDICTS:
        assert gates.combine_verdicts(a, a) == a
        assert gates.combine_verdicts("deny", a) == "deny"
        assert gates.combine_verdicts("allow", a) == a
        for b in gates.VALID_MANDATE_VERDICTS:
            assert gates.combine_verdicts(a, b) == gates.combine_verdicts(b, a)
            for c in gates.VALID_MANDATE_VERDICTS:
                assert gates.combine_verdicts(gates.combine_verdicts(a, b), c) == gates.combine_verdicts(
                    a, gates.combine_verdicts(b, c)
                )

    assert gates.evaluate_mandate_enforcement_gate("bogus", True, True, False, True, True) == "deny_policy_parse_or_fail_closed"
    assert gates.evaluate_policy_amendment_gate("rogue_tier", "L1_code_and_tests", False, False, True, False) == "deny_frozen_tier"
    assert gates.evaluate_policy_amendment_gate("human", "unknown_layer", False, False, True, False) == "deny_immutable_constitution_goal"


def test_canonical_toctou_sha256_helpers() -> None:
    h1 = gates.canonical_outbound_reply_hash(
        "github_comment",
        "owner/repo#42",
        "Line 1\r\nLine 2  ",
        visibility="public",
        card_id="S1-01",
        decision_ids=["DEC-2", "DEC-1", "DEC-1"],
    )
    h2 = gates.canonical_outbound_reply_hash(
        "github_comment",
        "owner/repo#42",
        "  Line 1\nLine 2",
        visibility="public",
        card_id="S1-01",
        decision_ids=("DEC-1", "DEC-2"),
    )
    assert h1 == h2 and len(h1) == 64
    h3 = gates.canonical_outbound_reply_hash(
        "github_comment",
        "owner/repo#42",
        "Line 1\nLine 2 edited",
        visibility="public",
        card_id="S1-01",
        decision_ids=("DEC-1", "DEC-2"),
    )
    assert h3 != h1

    p1 = gates.canonical_policy_proposal_hash(
        "PROP-1",
        "L4_live_policy",
        {"rules": [{"id": "r1", "verdict": "require_cosign"}]},
        actor_tier="L2_propose",
        mandate_epoch=3,
        is_widening=False,
    )
    p2 = gates.canonical_policy_proposal_hash(
        "PROP-1",
        "L4_live_policy",
        {"rules": [{"verdict": "require_cosign", "id": "r1"}]},
        actor_tier="L2_propose",
        mandate_epoch=3,
        is_widening=False,
    )
    assert p1 == p2 and len(p1) == 64
    p3 = gates.canonical_policy_proposal_hash(
        "PROP-1",
        "L4_live_policy",
        {"rules": [{"id": "r1", "verdict": "require_cosign"}]},
        actor_tier="L2_propose",
        mandate_epoch=4,
        is_widening=False,
    )
    assert p3 != p1

    r1 = gates.canonical_rollback_preview_hash(
        "DEC-001",
        5,
        affected_cards=["S2-02", "S2-01", "S2-01"],
        classifications={"S2-02": "REVERSIBLE_LOCAL", "S2-01": "CONFLICT_HUMAN_WORK"},
        irreversible_effects=["email:msg-2", "email:msg-1"],
    )
    r2 = gates.canonical_rollback_preview_hash(
        "DEC-001",
        5,
        affected_cards=("S2-01", "S2-02"),
        classifications={"S2-01": "CONFLICT_HUMAN_WORK", "S2-02": "REVERSIBLE_LOCAL"},
        irreversible_effects=("email:msg-1", "email:msg-2"),
    )
    assert r1 == r2 and len(r1) == 64
    r3 = gates.canonical_rollback_preview_hash(
        "DEC-001",
        6,
        affected_cards=("S2-01", "S2-02"),
        classifications={"S2-01": "CONFLICT_HUMAN_WORK", "S2-02": "REVERSIBLE_LOCAL"},
        irreversible_effects=("email:msg-1", "email:msg-2"),
    )
    assert r3 != r1


def test_eos_v19_gates_is_pure_offline_stdlib() -> None:
    src_path = FRAMEWORK / "eos_v19_gates.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    forbidden_imports = {"urllib", "http", "socket", "smtplib", "subprocess", "modules"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                assert top not in forbidden_imports, f"Forbidden import {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".", 1)[0]
            assert top not in forbidden_imports, f"Forbidden import from {node.module}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"eval", "exec"}, f"Forbidden call {node.func.id}"


# ---------------------------------------------------------------------------
# 3. TLA+ 2 New Orthogonal Models & 18-Config Discovery
# ---------------------------------------------------------------------------


def _verify_tla_structure(
    mod_name: str,
    expected_var_count: int,
    actions: tuple[str, ...],
    invariants: tuple[str, ...],
) -> None:
    tla_path = TLA_DIR / f"{mod_name}.tla"
    fixed_cfg = TLA_DIR / f"{mod_name}_Fixed.cfg"
    buggy_cfg = TLA_DIR / f"{mod_name}_Buggy.cfg"
    assert tla_path.is_file()
    assert fixed_cfg.is_file()
    assert buggy_cfg.is_file()

    tla_text = tla_path.read_text(encoding="utf-8")
    assert f"---- MODULE {mod_name} ----" in tla_text
    assert "\n====" in tla_text
    assert "EXTENDS Naturals, Sequences, FiniteSets, TLC" in tla_text

    models_m = re.search(r"Models:\s*(.+)", tla_text)
    assert models_m is not None
    for rel in [x.strip().rstrip(".,;:") for x in models_m.group(1).split(",") if x.strip()]:
        assert (ROOT / rel).is_file(), f"Missing Models: target {rel}"

    fixed_text = fixed_cfg.read_text(encoding="utf-8")
    buggy_text = buggy_cfg.read_text(encoding="utf-8")
    assert "AllowBuggyRace = FALSE" in fixed_text
    assert "AllowBuggyRace = TRUE" in buggy_text
    for inv in invariants:
        assert re.search(rf"(?m)^{inv}\s*==", tla_text), f"Missing invariant {inv}"
        assert f"INVARIANT {inv}" in fixed_text
        assert f"INVARIANT {inv}" in buggy_text

    vars_block = re.search(r"vars\s*==\s*<<(.*?)>>", tla_text, flags=re.DOTALL)
    assert vars_block is not None
    all_vars = {v.strip() for v in vars_block.group(1).split(",") if v.strip()}
    assert len(all_vars) == expected_var_count

    for act in actions:
        m = re.search(rf"(?ms)^{act}(?:\([^)]*\))?\s*==\n(.*?)(?=\n[A-Z][A-Za-z0-9_]*|\n\\\*)", tla_text)
        assert m is not None, f"Missing action {act}"
        body = m.group(1)
        primed = set(re.findall(r"\b([a-zA-Z][A-Za-z0-9_]*)'", body))
        unchanged_m = re.search(r"UNCHANGED\s*<<(.*?)>>", body, flags=re.DOTALL)
        unchanged = {v.strip() for v in unchanged_m.group(1).split(",") if v.strip()} if unchanged_m else set()
        assert primed & unchanged == set(), f"{act} overlaps primed & UNCHANGED: {primed & unchanged}"
        assert primed | unchanged == all_vars, f"{act} missing vars: {all_vars - (primed | unchanged)}"


def test_tla_two_new_v190_models_and_18_config_discovery() -> None:
    _verify_tla_structure(
        "EOSAutopilotSelfHealLoop",
        14,
        (
            "ClaimCard",
            "StartRunner",
            "RunnerExit0ToVerifying",
            "LocalVerifyPass",
            "LocalVerifyFailSelfHeal",
            "LocalVerifyAbortToRewoundOrHeld",
            "CrossModelPassToDone",
            "CrossModelRejectRetryOrHold",
            "ActivateKillSwitch",
            "ActivateFreeze",
            "PreemptActiveLoopToRewound",
            "BuggyExit0PhantomWin",
            "BuggyRetryBreakerBypass",
            "BuggyPostHaltContinue",
        ),
        (
            "NoUnverifiedExit0Win",
            "InvRetryAndVerifierBounded",
            "InvHaltPreemptsSelfHeal",
            "InvIdleClean",
        ),
    )

    _verify_tla_structure(
        "EOSPolicyEpochDecisionBlock",
        20,
        (
            "RaisePendingDecision",
            "ClaimCard",
            "CommitCardAction",
            "ResolveDecision",
            "HumanCausalRollback",
            "ClearRollbackFence",
            "SignPolicyProposal",
            "ToggleShadowMode",
            "ActivateLivePolicyHuman",
            "ApplyNarrowingTtlOverride",
            "AcquireMandateLock",
            "ReleaseMandateLock",
            "AcquireDecisionLock",
            "ReleaseDecisionLock",
            "BuggyPostRollbackReexecution",
            "BuggyStaleEpochCommit",
            "BuggyClaimWhileDecisionPending",
            "BuggySelfAdjudication",
            "BuggyUnsignedOrShadowPolicyMutation",
            "BuggyTtlOverrideWidening",
            "BuggyNestedGovernanceLock",
        ),
        (
            "NoPostRollbackReexecution",
            "NoStaleEpochActionCommit",
            "NoClaimWhileDecisionPending",
            "NoSelfAdjudication",
            "NoUnsignedOrShadowPolicyMutation",
            "NoTtlOverrideWidening",
            "NoNestedGovernanceLocks",
        ),
    )

    configs = run_tlc.discover_configs(TLA_DIR)
    assert len(configs) == 20
    by_name = {c["config"].name: c["expected"] for c in configs}
    assert by_name["EOSAutopilotSelfHealLoop_Fixed.cfg"] == "pass"
    assert by_name["EOSAutopilotSelfHealLoop_Buggy.cfg"] == "fail"
    assert by_name["EOSPolicyEpochDecisionBlock_Fixed.cfg"] == "pass"
    assert by_name["EOSPolicyEpochDecisionBlock_Buggy.cfg"] == "fail"
    assert len(run_tlc.KNOWN_TLA_MODULES) == 10

    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "run_tlc.py"), "--list", "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert len(payload["configs"]) == 20
