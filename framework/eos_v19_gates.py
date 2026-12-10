"""Pure deterministic finite policy gates and canonical TOCTOU hash helpers for EOS v1.9.0.

All functions in this module are 100% offline, side-effect-free, pure Python 3.9+
stdlib, and directly exported to Lean 4 ``decide`` proofs via
``scripts/export_eos_tables_to_lean.py``.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

# ---------------------------------------------------------------------------
# 1. Outbound Reply Gate (288 states -> OutboundReplyGateMatrix.lean)
# ---------------------------------------------------------------------------

VALID_OUTBOUND_ACTORS: tuple[str, ...] = ("human", "agent", "untrusted")
VALID_OUTBOUND_CHANNELS: tuple[str, ...] = ("github_comment", "email", "local_draft")
VALID_OUTBOUND_VISIBILITIES: tuple[str, ...] = ("public", "private")

OUTBOUND_REPLY_GATE_DECISIONS: tuple[str, ...] = (
    "allow_live_send",
    "allow_draft_only",
    "deny_autonomous_live_send",
    "deny_missing_human_approval",
    "deny_toctou_hash_mismatch",
    "deny_rate_fuse_exceeded",
    "deny_privacy_unredacted",
    "deny_private_on_public_channel",
    "deny_untrusted_actor",
)


def evaluate_outbound_reply_gate(
    actor: str,
    human_approved: bool,
    toctou_hash_matched: bool,
    rate_fuse_ok: bool,
    privacy_redacted: bool,
    channel: str,
    visibility: str,
) -> str:
    """Evaluate the 288-state outbound reply & live-send gate.

    Invariants enforced:
      - ``untrusted`` actors are unconditionally denied.
      - Unredacted payloads (``privacy_redacted=False``) are never allowed.
      - Autonomous agents (``actor="agent"``) may draft locally (``local_draft``),
        but live external sends (``github_comment`` / ``email``) are impossible.
      - Private visibility payloads cannot be sent onto public ``github_comment``.
      - Live sends require ``actor="human"``, ``human_approved=True``,
        ``toctou_hash_matched=True``, ``privacy_redacted=True``, and ``rate_fuse_ok=True``.
    """
    if actor not in VALID_OUTBOUND_ACTORS:
        return "deny_untrusted_actor"
    if visibility not in VALID_OUTBOUND_VISIBILITIES:
        return "deny_privacy_unredacted"
    if channel not in VALID_OUTBOUND_CHANNELS:
        return "deny_autonomous_live_send"

    if actor == "untrusted":
        return "deny_untrusted_actor"
    if not bool(privacy_redacted):
        return "deny_privacy_unredacted"
    if channel == "local_draft":
        return "allow_draft_only"
    if actor != "human":
        return "deny_autonomous_live_send"
    if channel == "github_comment" and visibility == "private":
        return "deny_private_on_public_channel"
    if not bool(human_approved):
        return "deny_missing_human_approval"
    if not bool(toctou_hash_matched):
        return "deny_toctou_hash_mismatch"
    if not bool(rate_fuse_ok):
        return "deny_rate_fuse_exceeded"
    return "allow_live_send"


# ---------------------------------------------------------------------------
# 2. Self-Heal Retry Gate (64 states -> SelfHealRetryGateMatrix.lean)
# ---------------------------------------------------------------------------

SELF_HEAL_RETRY_GATE_DECISIONS: tuple[str, ...] = (
    "allow_self_heal_retry",
    "deny_kill_switch_active",
    "deny_freeze_or_fence_active",
    "deny_retry_budget_exhausted",
    "deny_oscillation_repeat_signature",
    "deny_non_monotonic_regression",
    "deny_diff_over_cap",
)


def evaluate_self_heal_retry_gate(
    retry_budget_ok: bool,
    distinct_signature: bool,
    monotonic_progress: bool,
    diff_within_cap: bool,
    kill_switch_clear: bool,
    freeze_clear: bool,
) -> str:
    """Evaluate the 64-state Autopilot self-heal retry circuit breaker."""
    if not bool(kill_switch_clear):
        return "deny_kill_switch_active"
    if not bool(freeze_clear):
        return "deny_freeze_or_fence_active"
    if not bool(retry_budget_ok):
        return "deny_retry_budget_exhausted"
    if not bool(distinct_signature):
        return "deny_oscillation_repeat_signature"
    if not bool(monotonic_progress):
        return "deny_non_monotonic_regression"
    if not bool(diff_within_cap):
        return "deny_diff_over_cap"
    return "allow_self_heal_retry"


# ---------------------------------------------------------------------------
# 3. Auto-PR Gate (256 states -> AutoPrGateMatrix.lean)
# ---------------------------------------------------------------------------

AUTO_PR_GATE_DECISIONS: tuple[str, ...] = (
    "allow_draft_pr",
    "deny_opt_in_disabled",
    "deny_push_policy_no_push",
    "deny_invalid_branch_prefix",
    "deny_non_draft_or_automerge",
    "deny_secrets_detected",
    "deny_stale_or_missing_verify",
    "deny_cross_model_verifier_not_pass",
    "deny_pr_rate_fuse_exceeded",
)


def evaluate_auto_pr_gate(
    opt_in_enabled: bool,
    push_policy_allows: bool,
    autopilot_branch_prefix: bool,
    verify_head_fresh: bool,
    cross_model_verifier_pass: bool,
    rate_fuse_ok: bool,
    secrets_clean: bool,
    draft_only_no_automerge: bool,
) -> str:
    """Evaluate the 256-state guarded Draft Auto-PR gate."""
    if not bool(opt_in_enabled):
        return "deny_opt_in_disabled"
    if not bool(push_policy_allows):
        return "deny_push_policy_no_push"
    if not bool(autopilot_branch_prefix):
        return "deny_invalid_branch_prefix"
    if not bool(draft_only_no_automerge):
        return "deny_non_draft_or_automerge"
    if not bool(secrets_clean):
        return "deny_secrets_detected"
    if not bool(verify_head_fresh):
        return "deny_stale_or_missing_verify"
    if not bool(cross_model_verifier_pass):
        return "deny_cross_model_verifier_not_pass"
    if not bool(rate_fuse_ok):
        return "deny_pr_rate_fuse_exceeded"
    return "allow_draft_pr"


# ---------------------------------------------------------------------------
# 4. Cross-Repo Link Gate (64 states -> CrossRepoLinkGateMatrix.lean)
# ---------------------------------------------------------------------------

CROSS_REPO_LINK_GATE_DECISIONS: tuple[str, ...] = (
    "allow_cross_repo_link",
    "deny_invalid_slug",
    "deny_unregistered_repo",
    "deny_repo_security_failed",
    "deny_cycle_or_depth_exceeded",
    "deny_foreign_lock_forbidden",
    "deny_privacy_leak",
)


def evaluate_cross_repo_link_gate(
    slug_valid: bool,
    registered_in_portfolio: bool,
    repo_security_verified: bool,
    acyclic_within_depth: bool,
    no_foreign_lock: bool,
    opaque_privacy_preserved: bool,
) -> str:
    """Evaluate the 64-state lock-free cross-repo dependency resolution gate."""
    if not bool(slug_valid):
        return "deny_invalid_slug"
    if not bool(registered_in_portfolio):
        return "deny_unregistered_repo"
    if not bool(repo_security_verified):
        return "deny_repo_security_failed"
    if not bool(acyclic_within_depth):
        return "deny_cycle_or_depth_exceeded"
    if not bool(no_foreign_lock):
        return "deny_foreign_lock_forbidden"
    if not bool(opaque_privacy_preserved):
        return "deny_privacy_leak"
    return "allow_cross_repo_link"


# ---------------------------------------------------------------------------
# 5. Knowledge Curation Gate (64 states -> KnowledgeCurationGateMatrix.lean)
# ---------------------------------------------------------------------------

KNOWLEDGE_CURATION_GATE_DECISIONS: tuple[str, ...] = (
    "allow_knowledge_curation",
    "deny_invalid_schema",
    "deny_layer1_immutable_target",
    "deny_privacy_policy_violation",
    "deny_quarantined_source",
    "deny_missing_evidence",
    "deny_ttl_expired_or_invalid",
)


def evaluate_knowledge_curation_gate(
    privacy_policy_ok: bool,
    evidence_present: bool,
    no_layer1_target: bool,
    ttl_valid: bool,
    not_quarantined: bool,
    schema_valid: bool,
) -> str:
    """Evaluate the 64-state Knowledge Factory curation & promotion gate."""
    if not bool(schema_valid):
        return "deny_invalid_schema"
    if not bool(no_layer1_target):
        return "deny_layer1_immutable_target"
    if not bool(privacy_policy_ok):
        return "deny_privacy_policy_violation"
    if not bool(not_quarantined):
        return "deny_quarantined_source"
    if not bool(evidence_present):
        return "deny_missing_evidence"
    if not bool(ttl_valid):
        return "deny_ttl_expired_or_invalid"
    return "allow_knowledge_curation"


# ---------------------------------------------------------------------------
# 6. Mandate Verdict Lattice (25 pairs) & Enforcement Gate (160 states)
# ---------------------------------------------------------------------------

VALID_MANDATE_VERDICTS: tuple[str, ...] = (
    "allow",
    "draft_only",
    "require_cosign",
    "hold_for_human",
    "deny",
)

_VERDICT_RANK: dict[str, int] = {
    "allow": 0,
    "draft_only": 1,
    "require_cosign": 2,
    "hold_for_human": 3,
    "deny": 4,
}

MANDATE_ENFORCEMENT_DECISIONS: tuple[str, ...] = (
    "execute_allowed",
    "shadow_observe_only",
    "execute_draft_only",
    "block_require_cosign",
    "block_hold_for_human",
    "deny_constitutional_or_layer0_wall",
    "deny_policy_parse_or_fail_closed",
    "deny_policy_rule",
)


def combine_verdicts(a: str, b: str) -> str:
    """Monotonic most-restrictive-wins lattice join over ``VALID_MANDATE_VERDICTS``.

    Precedence: ``deny > hold_for_human > require_cosign > draft_only > allow``.
    Unknown inputs fail closed to ``"deny"``.
    """
    rank_a = _VERDICT_RANK.get(a)
    rank_b = _VERDICT_RANK.get(b)
    if rank_a is None or rank_b is None:
        return "deny"
    return a if rank_a >= rank_b else b


def evaluate_mandate_enforcement_gate(
    combined_verdict: str,
    layer0_or_const_clear: bool,
    policy_valid_no_parse_err: bool,
    shadow_mode: bool,
    cosign_present: bool,
    human_approved: bool,
) -> str:
    """Evaluate the 160-state runtime mandate enforcement gate.

    Invariants enforced:
      - Policy parse/symlink errors fail closed unconditionally.
      - Layer 0 / Layer 0.5 Constitutional walls are unconditionally immutable.
      - Shadow mode never executes (returns ``shadow_observe_only``).
      - ``deny`` dominates and cannot be bypassed by co-sign or human override.
    """
    if combined_verdict not in _VERDICT_RANK or not bool(policy_valid_no_parse_err):
        return "deny_policy_parse_or_fail_closed"
    if not bool(layer0_or_const_clear):
        return "deny_constitutional_or_layer0_wall"
    if bool(shadow_mode):
        return "shadow_observe_only"
    if combined_verdict == "deny":
        return "deny_policy_rule"
    if combined_verdict == "hold_for_human":
        return "execute_allowed" if bool(human_approved) else "block_hold_for_human"
    if combined_verdict == "require_cosign":
        return "execute_allowed" if (bool(cosign_present) or bool(human_approved)) else "block_require_cosign"
    if combined_verdict == "draft_only":
        return "execute_draft_only"
    return "execute_allowed"


# ---------------------------------------------------------------------------
# 7. L0..L4 Self-Improvement Policy Amendment Gate (400 states)
# ---------------------------------------------------------------------------

VALID_IMPROVEMENT_ACTOR_TIERS: tuple[str, ...] = (
    "L0_frozen",
    "L1_code",
    "L2_propose",
    "L3_spec",
    "human",
)

VALID_AMENDMENT_TARGET_LAYERS: tuple[str, ...] = (
    "L0_immutable_constitution_goal",
    "L1_code_and_tests",
    "L2_policy_proposal",
    "L3_spec_and_backlog",
    "L4_live_policy",
)

POLICY_AMENDMENT_GATE_DECISIONS: tuple[str, ...] = (
    "allow_bounded_mutation",
    "allow_proposal_only",
    "allow_live_policy_activation",
    "shadow_observe_no_mutation",
    "deny_immutable_constitution_goal",
    "deny_self_promotion",
    "deny_frozen_tier",
    "deny_agent_self_widening",
    "deny_human_only_live_policy",
    "deny_missing_toctou_signature",
    "deny_exceeds_actor_tier",
)


def evaluate_policy_amendment_gate(
    actor_tier: str,
    target_layer: str,
    is_widening: bool,
    is_self_promotion: bool,
    toctou_signed: bool,
    is_shadow: bool,
) -> str:
    """Evaluate the 400-state L0..L4 self-improvement & policy amendment gate.

    Invariants enforced:
      - ``L0_immutable_constitution_goal`` (Layer 0/0.5/goals/``## Acceptance``) is
        unconditionally immutable.
      - Self-promotion (``is_self_promotion=True``) is unconditionally denied.
      - Shadow mode (``is_shadow=True``) never mutates state.
      - ``L0_frozen`` actors cannot mutate or propose.
      - Non-human agents can never self-widen policy (``is_widening=True``).
      - ``L4_live_policy`` activation requires ``actor_tier="human"`` and
        ``toctou_signed=True``.
    """
    if target_layer not in VALID_AMENDMENT_TARGET_LAYERS:
        return "deny_immutable_constitution_goal"
    if actor_tier not in VALID_IMPROVEMENT_ACTOR_TIERS:
        return "deny_frozen_tier"

    if target_layer == "L0_immutable_constitution_goal":
        return "deny_immutable_constitution_goal"
    if bool(is_self_promotion):
        return "deny_self_promotion"
    if bool(is_shadow):
        return "shadow_observe_no_mutation"
    if actor_tier == "L0_frozen":
        return "deny_frozen_tier"
    if actor_tier != "human" and bool(is_widening):
        return "deny_agent_self_widening"

    if target_layer == "L4_live_policy":
        if actor_tier != "human":
            return "deny_human_only_live_policy"
        if not bool(toctou_signed):
            return "deny_missing_toctou_signature"
        return "allow_live_policy_activation"

    if target_layer == "L3_spec_and_backlog":
        if actor_tier in ("L1_code", "L2_propose"):
            return "deny_exceeds_actor_tier"
        return "allow_bounded_mutation"

    if target_layer == "L2_policy_proposal":
        if actor_tier == "L1_code":
            return "deny_exceeds_actor_tier"
        return "allow_proposal_only"

    # L1_code_and_tests
    return "allow_bounded_mutation"


# ---------------------------------------------------------------------------
# 8. Decision Block Gate (128 states) & Causal Rollback Gate (64 states)
# ---------------------------------------------------------------------------

DECISION_BLOCK_GATE_DECISIONS: tuple[str, ...] = (
    "allow_proceed",
    "deny_inbox_only_forbidden",
    "deny_self_resolution_forbidden",
    "deny_stage4_human_only",
    "deny_blocked_by_pending_decision",
)

DECISION_ROLLBACK_GATE_DECISIONS: tuple[str, ...] = (
    "allow_causal_rollback",
    "deny_human_only_rollback",
    "deny_preview_sha_mismatch",
    "deny_mandate_epoch_stale",
    "deny_human_commit_conflict",
    "deny_destructive_main_reset_forbidden",
    "deny_diamond_kept_decision_conflict",
)


def evaluate_decision_block_gate(
    pending_decision_present: bool,
    ack_precedence_flag: bool,
    force_flag: bool,
    is_self_resolution: bool,
    is_inbox_only_profile: bool,
    is_stage4_human_only: bool,
    actor_is_human: bool,
) -> str:
    """Evaluate the 128-state DEC-* blocking & adjudication authority gate.

    Note: ``ack_precedence_flag`` and ``force_flag`` are explicit inputs proved
    in Lean 4 to have ZERO bypass power over pending ``DEC-*`` blocks,
    ``inbox_only`` bans, self-resolution bans, or Stage-4 human-only walls.
    """
    _ = (bool(ack_precedence_flag), bool(force_flag))
    if bool(is_inbox_only_profile):
        return "deny_inbox_only_forbidden"
    if bool(is_self_resolution):
        return "deny_self_resolution_forbidden"
    if bool(is_stage4_human_only) and not bool(actor_is_human):
        return "deny_stage4_human_only"
    if bool(pending_decision_present):
        return "deny_blocked_by_pending_decision"
    return "allow_proceed"


def evaluate_decision_rollback_gate(
    actor_is_human: bool,
    preview_sha_matched: bool,
    epoch_matched: bool,
    no_unrecorded_human_commits: bool,
    non_destructive_if_merged_main: bool,
    diamond_preserved: bool,
) -> str:
    """Evaluate the 64-state human-only TOCTOU Causal Decision Rollback gate."""
    if not bool(actor_is_human):
        return "deny_human_only_rollback"
    if not bool(preview_sha_matched):
        return "deny_preview_sha_mismatch"
    if not bool(epoch_matched):
        return "deny_mandate_epoch_stale"
    if not bool(no_unrecorded_human_commits):
        return "deny_human_commit_conflict"
    if not bool(non_destructive_if_merged_main):
        return "deny_destructive_main_reset_forbidden"
    if not bool(diamond_preserved):
        return "deny_diamond_kept_decision_conflict"
    return "allow_causal_rollback"


# ---------------------------------------------------------------------------
# 9. Canonical TOCTOU SHA-256 Helpers
# ---------------------------------------------------------------------------


def _canonical_json_sha256(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def canonical_outbound_reply_hash(
    channel: str,
    target_ref: str,
    body: str,
    *,
    visibility: str = "private",
    card_id: str = "",
    decision_ids: tuple[str, ...] | list[str] = (),
) -> str:
    """Compute canonical SHA-256 preview/sign-off digest for an outbound reply."""
    norm_decisions = sorted({str(d).strip() for d in decision_ids if str(d).strip()})
    payload = {
        "kind": "eos_outbound_reply_v1",
        "channel": str(channel or "").strip(),
        "target_ref": str(target_ref or "").strip(),
        "visibility": str(visibility or "private").strip(),
        "card_id": str(card_id or "").strip(),
        "decision_ids": norm_decisions,
        "body": str(body or "").replace("\r\n", "\n").strip(),
    }
    return _canonical_json_sha256(payload)


def canonical_policy_proposal_hash(
    proposal_id: str,
    target_layer: str,
    patch_payload: Any,
    *,
    actor_tier: str = "",
    mandate_epoch: int = 0,
    is_widening: bool = False,
) -> str:
    """Compute canonical SHA-256 TOCTOU sign-off digest for a policy amendment proposal."""
    payload = {
        "kind": "eos_policy_proposal_v1",
        "proposal_id": str(proposal_id or "").strip(),
        "target_layer": str(target_layer or "").strip(),
        "actor_tier": str(actor_tier or "").strip(),
        "mandate_epoch": int(mandate_epoch),
        "is_widening": bool(is_widening),
        "patch_payload": patch_payload,
    }
    return _canonical_json_sha256(payload)


def canonical_rollback_preview_hash(
    decision_id: str,
    mandate_epoch: int,
    affected_cards: tuple[str, ...] | list[str] = (),
    classifications: dict[str, str] | None = None,
    irreversible_effects: tuple[str, ...] | list[str] = (),
) -> str:
    """Compute canonical SHA-256 TOCTOU preview digest for Causal Decision Rollback."""
    norm_cards = sorted({str(c).strip() for c in affected_cards if str(c).strip()})
    norm_classes = (
        {str(k).strip(): str(v).strip() for k, v in sorted(classifications.items())}
        if isinstance(classifications, dict)
        else {}
    )
    norm_irrev = sorted({str(e).strip() for e in irreversible_effects if str(e).strip()})
    payload = {
        "kind": "eos_rollback_preview_v1",
        "decision_id": str(decision_id or "").strip(),
        "mandate_epoch": int(mandate_epoch),
        "affected_cards": norm_cards,
        "classifications": norm_classes,
        "irreversible_effects": norm_irrev,
    }
    return _canonical_json_sha256(payload)


__all__ = [
    "AUTO_PR_GATE_DECISIONS",
    "CROSS_REPO_LINK_GATE_DECISIONS",
    "DECISION_BLOCK_GATE_DECISIONS",
    "DECISION_ROLLBACK_GATE_DECISIONS",
    "KNOWLEDGE_CURATION_GATE_DECISIONS",
    "MANDATE_ENFORCEMENT_DECISIONS",
    "OUTBOUND_REPLY_GATE_DECISIONS",
    "POLICY_AMENDMENT_GATE_DECISIONS",
    "SELF_HEAL_RETRY_GATE_DECISIONS",
    "VALID_AMENDMENT_TARGET_LAYERS",
    "VALID_IMPROVEMENT_ACTOR_TIERS",
    "VALID_MANDATE_VERDICTS",
    "VALID_OUTBOUND_ACTORS",
    "VALID_OUTBOUND_CHANNELS",
    "VALID_OUTBOUND_VISIBILITIES",
    "canonical_outbound_reply_hash",
    "canonical_policy_proposal_hash",
    "canonical_rollback_preview_hash",
    "combine_verdicts",
    "evaluate_auto_pr_gate",
    "evaluate_cross_repo_link_gate",
    "evaluate_decision_block_gate",
    "evaluate_decision_rollback_gate",
    "evaluate_knowledge_curation_gate",
    "evaluate_mandate_enforcement_gate",
    "evaluate_outbound_reply_gate",
    "evaluate_policy_amendment_gate",
    "evaluate_self_heal_retry_gate",
]
