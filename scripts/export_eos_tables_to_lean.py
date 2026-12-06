#!/usr/bin/env python3
"""Auto-export finite EOS decision tables and lattices to Lean 4 proofs.

Imports live EOS modules (``eos_config``, ``eos_board``, ``epic``) and evaluates
the real Python functions across their complete finite input spaces — zero
hand-copied tables.

Usage:
    python3 scripts/export_eos_tables_to_lean.py --write
    python3 scripts/export_eos_tables_to_lean.py --check
"""

from __future__ import annotations

import argparse
import difflib
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
DEFAULT_LEAN_DIR = REPO_ROOT / "formal" / "lean"

if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_mcp  # noqa: E402
import eos_trust  # noqa: E402
import epic  # noqa: E402

ROLES: tuple[str, ...] = ("leader", "member", "contributor", "observer", "unknown")
POLICIES: tuple[str, ...] = ("all_authorized", "moderated", "leader_only")
TARGETS: tuple[tuple[str, str], ...] = (
    ("to_all", "@all"),
    ("to_leader", "@leader"),
    ("to_agent", "@agent"),
)

CONTROL_CASES: tuple[tuple[str, dict[str, Any]], ...] = (
    (
        "running_e0",
        {
            "paused": False,
            "pause_epoch": 0,
            "corrupted": False,
            "authority_rank": 3,
            "control_id": "c-run-0",
        },
    ),
    (
        "paused_e0",
        {
            "paused": True,
            "pause_epoch": 0,
            "corrupted": False,
            "authority_rank": 3,
            "control_id": "c-pause-0",
        },
    ),
    (
        "running_e1",
        {
            "paused": False,
            "pause_epoch": 1,
            "corrupted": False,
            "authority_rank": 3,
            "control_id": "c-run-1",
        },
    ),
    (
        "paused_e1",
        {
            "paused": True,
            "pause_epoch": 1,
            "corrupted": False,
            "authority_rank": 3,
            "control_id": "c-pause-1",
        },
    ),
    (
        "running_e2",
        {
            "paused": False,
            "pause_epoch": 2,
            "corrupted": False,
            "authority_rank": 3,
            "control_id": "c-run-2",
        },
    ),
    (
        "paused_e2",
        {
            "paused": True,
            "pause_epoch": 2,
            "corrupted": False,
            "authority_rank": 3,
            "control_id": "c-pause-2",
        },
    ),
    (
        "corrupt_paused",
        {
            "paused": True,
            "pause_epoch": 0,
            "corrupted": True,
            "authority_rank": 0,
            "control_id": "c-corrupt",
        },
    ),
)


def _lean_bool(val: bool) -> str:
    return "true" if val else "false"


def _classify_control_result(res: dict[str, Any]) -> str:
    if bool(res.get("corrupted")) and bool(res.get("paused")):
        return "corrupt_paused"
    prefix = "paused" if bool(res.get("paused")) else "running"
    epoch = int(res.get("pause_epoch") or 0)
    return f"{prefix}_e{epoch}"


def _write_probe_card(
    ep: epic.Epic,
    card_id: str,
    status: str,
    *,
    agent: str | None = None,
) -> None:
    extra = "moved_to: EPIC_998_DST/S1-01\n" if status == "moved" else ""
    agent_val = agent if agent is not None else "null"
    content = (
        "---\n"
        f"id: {card_id}\n"
        "title: Formal probe card\n"
        "stage: S1\n"
        "lane: core\n"
        "gate: null\n"
        f"status: {status}\n"
        f"{extra}"
        f"agent: {agent_val}\n"
        "owner: null\n"
        "depends_on: []\n"
        "decisions: []\n"
        "spec: []\n"
        "evidence: []\n"
        "created: 2026-12-05\n"
        "updated: 2026-12-05\n"
        "---\n\n"
        "## Scope\nProbe card.\n\n"
        "## Acceptance\nProbe acceptance.\n\n"
        "## Key facts\n\n"
        "## History\n"
    )
    (ep.work / f"{card_id}.md").write_text(content, encoding="utf-8")


def _probe_card_lifecycle() -> dict[str, Any]:
    statuses = tuple(epic.STATUSES)
    open_map: dict[str, bool] = {}
    ready_map: dict[str, bool] = {}
    claimed_map: dict[str, bool] = {}
    auto_claim_map: dict[str, bool] = {}
    set_status_map: dict[tuple[str, str, bool], bool] = {}

    old_settings = os.environ.get("EOS_GLOBAL_SETTINGS_PATH")
    try:
        with tempfile.TemporaryDirectory(prefix="eos-lean-export-") as tmp:
            root = Path(tmp)
            os.environ["EOS_GLOBAL_SETTINGS_PATH"] = str(root / "nonexistent-settings.json")
            ep_dir = root / "_eos"
            (ep_dir / "work").mkdir(parents=True, exist_ok=True)
            (ep_dir / "EPIC.md").write_text(
                "---\nid: EPIC_999_TST\ntitle: Probe\nstatus: active\ncreated: 2026-12-05\nupdated: 2026-12-05\n---\n",
                encoding="utf-8",
            )
            (ep_dir / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")
            (ep_dir / "STATE.md").write_text("# State\n", encoding="utf-8")
            ep = epic.Epic(root)
            card_id = "S1-01"

            for st in statuses:
                open_map[st] = st in epic.OPEN_STATUSES

                # Probe ready_cards and is_card_claimed (with agent metadata present)
                _write_probe_card(ep, card_id, st, agent="probe")
                parsed_with_agent = epic.parse_card(ep.work / f"{card_id}.md")
                claimed_map[st] = bool(epic.is_card_claimed(parsed_with_agent))
                ready_map[st] = len(epic.ready_cards({card_id: parsed_with_agent})) > 0

                # Probe live epic.claim_card (auto-transition to in_progress)
                claim_agent = "probe" if st == "in_progress" else None
                _write_probe_card(ep, card_id, st, agent=claim_agent)
                try:
                    epic.claim_card(ep, card_id, agent="probe", note="lean export probe")
                    auto_claim_map[st] = True
                except Exception:
                    auto_claim_map[st] = False

            # Probe live epic.set_status across all (src, dst, reopen)
            for src in statuses:
                for dst in statuses:
                    for reopen in (False, True):
                        _write_probe_card(ep, card_id, src, agent=None)
                        try:
                            epic.set_status(
                                ep,
                                card_id,
                                dst,
                                "lean export probe",
                                moved_to="EPIC_998_DST/S1-01" if dst == "moved" else None,
                                reopen=reopen,
                            )
                            set_status_map[(src, dst, reopen)] = True
                        except Exception:
                            set_status_map[(src, dst, reopen)] = False
    finally:
        if old_settings is None:
            os.environ.pop("EOS_GLOBAL_SETTINGS_PATH", None)
        else:
            os.environ["EOS_GLOBAL_SETTINGS_PATH"] = old_settings

    return {
        "statuses": statuses,
        "open": open_map,
        "ready": ready_map,
        "claimed": claimed_map,
        "auto_claim": auto_claim_map,
        "set_status": set_status_map,
    }


def render_governance_matrix_lean() -> str:
    # Sanity check against eos_config constants so drift is caught immediately.
    for role in eos_config.VALID_TEAM_ROLES:
        if role not in ROLES:
            raise RuntimeError(f"Role {role!r} from eos_config.VALID_TEAM_ROLES missing in exporter")
    for pol in eos_config.VALID_MESSAGING_POLICIES:
        if pol not in POLICIES:
            raise RuntimeError(f"Policy {pol!r} from eos_config.VALID_MESSAGING_POLICIES missing in exporter")

    msg_arms: list[str] = []
    for role in ROLES:
        for policy in POLICIES:
            for target_ctor, target_str in TARGETS:
                is_bcast = eos_board._is_broadcast_target(target_str)
                outcome = eos_config.evaluate_messaging_policy(role, policy, is_broadcast=is_bcast)
                if outcome not in ("approved", "pending_moderation", "denied"):
                    raise RuntimeError(f"Unexpected outcome {outcome!r} from evaluate_messaging_policy")
                msg_arms.append(
                    f"  | Role.{role}, MessagingPolicy.{policy}, Target.{target_ctor} => MessagingOutcome.{outcome}"
                )

    approve_arms = [f"  | Role.{r} => {_lean_bool(eos_config.can_approve_moderation(r))}" for r in ROLES]
    pause_arms = [f"  | Role.{r} => {_lean_bool(eos_config.can_override_pause(r))}" for r in ROLES]
    manage_arms = [f"  | Role.{r} => {_lean_bool(eos_config.can_manage_team(r))}" for r in ROLES]

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_eos_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/eos_config.py, framework/eos_board.py",
        "-/",
        "",
        "namespace EOSFormal.GovernanceMatrix",
        "",
        "inductive Role where",
        "  | leader",
        "  | member",
        "  | contributor",
        "  | observer",
        "  | unknown",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive MessagingPolicy where",
        "  | all_authorized",
        "  | moderated",
        "  | leader_only",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive Target where",
        "  | to_all",
        "  | to_leader",
        "  | to_agent",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive MessagingOutcome where",
        "  | approved",
        "  | pending_moderation",
        "  | denied",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Messaging decision exported directly from `eos_config.evaluate_messaging_policy`",
        "    and `eos_board._is_broadcast_target`. -/",
        "def evaluateMessaging : Role → MessagingPolicy → Target → MessagingOutcome",
        *msg_arms,
        "",
        "/-- Moderation approval authority exported from `eos_config.can_approve_moderation`. -/",
        "def canApproveModeration : Role → Bool",
        *approve_arms,
        "",
        "/-- Pause override authority exported from `eos_config.can_override_pause`. -/",
        "def canOverridePause : Role → Bool",
        *pause_arms,
        "",
        "/-- Team management authority exported from `eos_config.can_manage_team`. -/",
        "def canManageTeam : Role → Bool",
        *manage_arms,
        "",
        "/-- Observers are denied under every messaging policy and target. -/",
        "theorem observer_always_denied (p : MessagingPolicy) (t : Target) :",
        "    evaluateMessaging Role.observer p t = MessagingOutcome.denied := by",
        "  cases p <;> cases t <;> decide",
        "",
        "/-- Unknown handles fail closed to denied under every messaging policy and target. -/",
        "theorem unknown_always_denied (p : MessagingPolicy) (t : Target) :",
        "    evaluateMessaging Role.unknown p t = MessagingOutcome.denied := by",
        "  cases p <;> cases t <;> decide",
        "",
        "/-- Observer and unknown roles never hold moderation, pause-override, or team-management authority. -/",
        "theorem observer_and_unknown_never_privileged (r : Role) :",
        "    (r = Role.observer ∨ r = Role.unknown) →",
        "    canApproveModeration r = false ∧ canOverridePause r = false ∧ canManageTeam r = false := by",
        "  cases r <;> decide",
        "",
        "/-- Leader messages are always approved across every valid policy and target. -/",
        "theorem leader_always_approved (p : MessagingPolicy) (t : Target) :",
        "    evaluateMessaging Role.leader p t = MessagingOutcome.approved := by",
        "  cases p <;> cases t <;> decide",
        "",
        "/-- Under `leader_only`, non-leader roles can never broadcast to `@all` (strictly denied). -/",
        "theorem leader_only_blocks_non_leader_broadcast (r : Role) :",
        "    r ≠ Role.leader →",
        "    evaluateMessaging r MessagingPolicy.leader_only Target.to_all = MessagingOutcome.denied := by",
        "  cases r <;> decide",
        "",
        "/-- Under `moderated`, non-leader messages are never directly approved. -/",
        "theorem moderated_never_auto_approves_non_leader (r : Role) (t : Target) :",
        "    r ≠ Role.leader →",
        "    evaluateMessaging r MessagingPolicy.moderated t ≠ MessagingOutcome.approved := by",
        "  cases r <;> cases t <;> decide",
        "",
        "/-- Under `moderated`, authorized non-leader writers (`member`, `contributor`) route to `pending_moderation`. -/",
        "theorem moderated_routes_writers_to_pending (r : Role) (t : Target) :",
        "    (r = Role.member ∨ r = Role.contributor) →",
        "    evaluateMessaging r MessagingPolicy.moderated t = MessagingOutcome.pending_moderation := by",
        "  cases r <;> cases t <;> decide",
        "",
        "/-- Only `leader` can approve or reject moderated messages. -/",
        "theorem only_leader_can_approve_moderation (r : Role) :",
        "    canApproveModeration Role.leader = true ∧",
        "    (r ≠ Role.leader → canApproveModeration r = false) := by",
        "  cases r <;> decide",
        "",
        "/-- Only `leader` can override or lift a global pause. -/",
        "theorem only_leader_can_override_pause (r : Role) :",
        "    canOverridePause Role.leader = true ∧",
        "    (r ≠ Role.leader → canOverridePause r = false) := by",
        "  cases r <;> decide",
        "",
        "/-- Only `leader` can manage team membership (invites and revocations). -/",
        "theorem only_leader_can_manage_team (r : Role) :",
        "    canManageTeam Role.leader = true ∧",
        "    (r ≠ Role.leader → canManageTeam r = false) := by",
        "  cases r <;> decide",
        "",
        "end EOSFormal.GovernanceMatrix",
        "",
    ]
    return "\n".join(lines)


def render_control_lattice_lean() -> str:
    valid_ctors = {name for name, _ in CONTROL_CASES}
    merge_arms: list[str] = []
    for name_a, dict_a in CONTROL_CASES:
        for name_b, dict_b in CONTROL_CASES:
            merged = eos_board.merge_control_states(dict_a, dict_b)
            out_ctor = _classify_control_result(merged)
            if out_ctor not in valid_ctors:
                raise RuntimeError(f"Unexpected control merge state {out_ctor!r}")
            merge_arms.append(f"  | ControlState.{name_a}, ControlState.{name_b} => ControlState.{out_ctor}")

    lifecycle = _probe_card_lifecycle()
    statuses: tuple[str, ...] = lifecycle["statuses"]

    status_ctors = [f"  | {st}" for st in statuses]
    open_arms = [f"  | CardStatus.{st} => {_lean_bool(lifecycle['open'][st])}" for st in statuses]
    ready_arms = [f"  | CardStatus.{st} => {_lean_bool(lifecycle['ready'][st])}" for st in statuses]
    claimed_arms = [f"  | CardStatus.{st} => {_lean_bool(lifecycle['claimed'][st])}" for st in statuses]
    autoclaim_arms = [f"  | CardStatus.{st} => {_lean_bool(lifecycle['auto_claim'][st])}" for st in statuses]
    set_status_arms: list[str] = []
    for src in statuses:
        for dst in statuses:
            for reopen in (False, True):
                ok = lifecycle["set_status"][(src, dst, reopen)]
                set_status_arms.append(
                    f"  | CardStatus.{src}, CardStatus.{dst}, {_lean_bool(reopen)} => {_lean_bool(ok)}"
                )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_eos_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/eos_board.py, framework/epic.py",
        "-/",
        "",
        "namespace EOSFormal.ControlLattice",
        "",
        "inductive Epoch where",
        "  | e0",
        "  | e1",
        "  | e2",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def Epoch.lt : Epoch → Epoch → Bool",
        "  | Epoch.e0, Epoch.e1 => true",
        "  | Epoch.e0, Epoch.e2 => true",
        "  | Epoch.e1, Epoch.e2 => true",
        "  | _, _ => false",
        "",
        "inductive ControlState where",
        "  | running_e0",
        "  | paused_e0",
        "  | running_e1",
        "  | paused_e1",
        "  | running_e2",
        "  | paused_e2",
        "  | corrupt_paused",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def ControlState.isPaused : ControlState → Bool",
        "  | ControlState.running_e0 => false",
        "  | ControlState.paused_e0 => true",
        "  | ControlState.running_e1 => false",
        "  | ControlState.paused_e1 => true",
        "  | ControlState.running_e2 => false",
        "  | ControlState.paused_e2 => true",
        "  | ControlState.corrupt_paused => true",
        "",
        "def ControlState.isCorruptPaused : ControlState → Bool",
        "  | ControlState.corrupt_paused => true",
        "  | _ => false",
        "",
        "def ControlState.epoch : ControlState → Epoch",
        "  | ControlState.running_e0 => Epoch.e0",
        "  | ControlState.paused_e0 => Epoch.e0",
        "  | ControlState.running_e1 => Epoch.e1",
        "  | ControlState.paused_e1 => Epoch.e1",
        "  | ControlState.running_e2 => Epoch.e2",
        "  | ControlState.paused_e2 => Epoch.e2",
        "  | ControlState.corrupt_paused => Epoch.e0",
        "",
        "def ControlState.ofPausedEpoch : Bool → Epoch → ControlState",
        "  | false, Epoch.e0 => ControlState.running_e0",
        "  | true, Epoch.e0 => ControlState.paused_e0",
        "  | false, Epoch.e1 => ControlState.running_e1",
        "  | true, Epoch.e1 => ControlState.paused_e1",
        "  | false, Epoch.e2 => ControlState.running_e2",
        "  | true, Epoch.e2 => ControlState.paused_e2",
        "",
        "/-- Causal control-state merge exported directly from `eos_board.merge_control_states`. -/",
        "def mergeControl : ControlState → ControlState → ControlState",
        *merge_arms,
        "",
        "/-- Causal control merge is commutative across all finite control states. -/",
        "theorem merge_commutative (a b : ControlState) :",
        "    mergeControl a b = mergeControl b a := by",
        "  cases a <;> cases b <;> rfl",
        "",
        "/-- Causal control merge is idempotent across all finite control states. -/",
        "theorem merge_idempotent (a : ControlState) :",
        "    mergeControl a a = a := by",
        "  cases a <;> rfl",
        "",
        "/-- Causal control merge is associative across all finite control states. -/",
        "theorem merge_associative (a b c : ControlState) :",
        "    mergeControl (mergeControl a b) c = mergeControl a (mergeControl b c) := by",
        "  cases a <;> cases b <;> cases c <;> rfl",
        "",
        "/-- Fail-safe dominance: concurrent Pause strictly beats Resume at equal epoch. -/",
        "theorem pause_beats_concurrent_resume (e : Epoch) :",
        "    mergeControl (ControlState.ofPausedEpoch true e) (ControlState.ofPausedEpoch false e) =",
        "      ControlState.ofPausedEpoch true e ∧",
        "    mergeControl (ControlState.ofPausedEpoch false e) (ControlState.ofPausedEpoch true e) =",
        "      ControlState.ofPausedEpoch true e := by",
        "  cases e <;> decide",
        "",
        "/-- Higher `pause_epoch` strictly wins when neither state is fail-closed `corrupt_paused`. -/",
        "theorem higher_epoch_wins (a b : ControlState) :",
        "    a.isCorruptPaused = false →",
        "    b.isCorruptPaused = false →",
        "    Epoch.lt b.epoch a.epoch = true →",
        "    mergeControl a b = a := by",
        "  cases a <;> cases b <;> decide",
        "",
        "/-- Fail-closed `corrupt_paused` dominates every state in the lattice. -/",
        "theorem corrupt_paused_absorbs (a : ControlState) :",
        "    mergeControl ControlState.corrupt_paused a = ControlState.corrupt_paused ∧",
        "    mergeControl a ControlState.corrupt_paused = ControlState.corrupt_paused := by",
        "  cases a <;> decide",
        "",
        "/-- A paused state cannot be cleared by a concurrent state at equal or lower epoch. -/",
        "theorem merge_preserves_paused_at_equal_or_lower_epoch (a b : ControlState) :",
        "    a.isPaused = true →",
        "    Epoch.lt a.epoch b.epoch = false →",
        "    (mergeControl a b).isPaused = true := by",
        "  cases a <;> cases b <;> decide",
        "",
        "-- ---------------------------------------------------------------------------",
        "-- Card Lifecycle Transition Table (exported from `framework/epic.py`)",
        "-- ---------------------------------------------------------------------------",
        "",
        "inductive CardStatus where",
        *status_ctors,
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Whether status is in `epic.OPEN_STATUSES`. -/",
        "def isOpenStatus : CardStatus → Bool",
        *open_arms,
        "",
        "/-- Closed/terminal card status (`done`, `dropped`, `moved`). -/",
        "def isTerminalStatus (s : CardStatus) : Bool :=",
        "  !(isOpenStatus s)",
        "",
        "/-- Whether `epic.ready_cards` admits a card in this status for queue pickup. -/",
        "def isReadyForClaimStatus : CardStatus → Bool",
        *ready_arms,
        "",
        "/-- Whether `epic.is_card_claimed` considers a card with recorded agent active in this status. -/",
        "def isActivelyClaimedStatus : CardStatus → Bool",
        *claimed_arms,
        "",
        "/-- Whether `epic.claim_card` allows transitioning to `in_progress` from this status. -/",
        "def canAutoClaimToInProgress : CardStatus → Bool",
        *autoclaim_arms,
        "",
        "/-- Whether `epic.set_status(..., reopen=explicitReopen)` permits `src -> dst`. -/",
        "def canTransitionViaSetStatus : CardStatus → CardStatus → Bool → Bool",
        *set_status_arms,
        "",
        "/-- Closed statuses (`done`, `dropped`, `moved`) are classified as terminal. -/",
        "theorem terminal_statuses_classified :",
        "    isTerminalStatus CardStatus.done = true ∧",
        "    isTerminalStatus CardStatus.dropped = true ∧",
        "    isTerminalStatus CardStatus.moved = true := by",
        "  decide",
        "",
        "/-- Terminal statuses (`done`, `dropped`, `moved`) never auto-transition to `in_progress` via `claim_card`. -/",
        "theorem terminal_never_auto_claims_to_in_progress (s : CardStatus) :",
        "    isTerminalStatus s = true → canAutoClaimToInProgress s = false := by",
        "  cases s <;> decide",
        "",
        "/-- Terminal statuses never appear in `ready_cards`. -/",
        "theorem terminal_never_ready_for_claim (s : CardStatus) :",
        "    isTerminalStatus s = true → isReadyForClaimStatus s = false := by",
        "  cases s <;> decide",
        "",
        "/-- Terminal statuses are never considered actively claimed even with stale agent metadata. -/",
        "theorem terminal_never_actively_claimed (s : CardStatus) :",
        "    isTerminalStatus s = true → isActivelyClaimedStatus s = false := by",
        "  cases s <;> decide",
        "",
        "/-- A `moved` card cannot transition to any non-`moved` status without explicit `reopen = true`. -/",
        "theorem moved_never_transitions_without_reopen (dst : CardStatus) :",
        "    dst ≠ CardStatus.moved → canTransitionViaSetStatus CardStatus.moved dst false = false := by",
        "  cases dst <;> decide",
        "",
        "/-- Explicit `reopen = true` allows bringing a `moved` card back to `in_progress`. -/",
        "theorem moved_reopen_to_in_progress_allowed :",
        "    canTransitionViaSetStatus CardStatus.moved CardStatus.in_progress true = true := by",
        "  decide",
        "",
        "/-- Open and terminal statuses form an exact Boolean partition. -/",
        "theorem open_statuses_partition (s : CardStatus) :",
        "    isOpenStatus s = !(isTerminalStatus s) := by",
        "  cases s <;> rfl",
        "",
        "end EOSFormal.ControlLattice",
        "",
    ]
    return "\n".join(lines)


def render_zero_trust_claim_matrix_lean() -> str:
    actor_classes = eos_trust.VALID_ACTOR_CLASSES
    card_trusts = eos_trust.VALID_CARD_TRUST_STATES
    card_risks = eos_trust.VALID_CARD_RISK_LEVELS
    quota_states = eos_trust.VALID_QUOTA_STATES
    decisions = eos_trust.VALID_CLAIM_GATE_DECISIONS

    gate_arms: list[str] = []
    for actor in actor_classes:
        for is_sb in (False, True):
            for c_trust in card_trusts:
                for c_risk in card_risks:
                    for accept_flag in (False, True):
                        for q_state in quota_states:
                            out = eos_trust.evaluate_zero_trust_claim_gate(
                                actor,
                                is_sb,
                                c_trust,
                                c_risk,
                                accept_flag,
                                q_state,
                            )
                            if out not in decisions:
                                raise RuntimeError(
                                    f"Unexpected zero-trust claim gate decision {out!r}"
                                )
                            gate_arms.append(
                                f"  | ActorClass.{actor}, {_lean_bool(is_sb)}, "
                                f"CardTrust.{c_trust}, CardRisk.{c_risk}, "
                                f"{_lean_bool(accept_flag)}, QuotaState.{q_state} "
                                f"=> ClaimGateDecision.{out}"
                            )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_eos_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/eos_trust.py",
        "-/",
        "",
        "namespace EOSFormal.ZeroTrustClaimMatrix",
        "",
        "inductive ActorClass where",
        *(f"  | {a}" for a in actor_classes),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive CardTrust where",
        *(f"  | {c}" for c in card_trusts),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive CardRisk where",
        *(f"  | {r}" for r in card_risks),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive QuotaState where",
        *(f"  | {q}" for q in quota_states),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ClaimGateDecision where",
        *(f"  | {d}" for d in decisions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Zero-trust claim gate decision table exported directly from",
        "    `eos_trust.evaluate_zero_trust_claim_gate` (all 384 finite states). -/",
        "def evaluateZeroTrustClaimGate :",
        "    ActorClass → Bool → CardTrust → CardRisk → Bool → QuotaState → ClaimGateDecision",
        *gate_arms,
        "",
        "/-- Solo mode is never blocked by multi-user sandbox, danger, or consent gates",
        "    when local contribution quotas are within bounds. -/",
        "theorem solo_never_blocked_by_multiuser_gates",
        "    (sb : Bool) (ct : CardTrust) (cr : CardRisk) (acc : Bool) :",
        "    evaluateZeroTrustClaimGate ActorClass.solo sb ct cr acc QuotaState.within_quota =",
        "      ClaimGateDecision.allow := by",
        "  cases sb <;> cases ct <;> cases cr <;> cases acc <;> decide",
        "",
        "/-- Team leaders (`team.leader`) never trigger `SandboxRequiredError`. -/",
        "theorem leader_never_requires_sandbox",
        "    (sb : Bool) (ct : CardTrust) (cr : CardRisk) (acc : Bool) (q : QuotaState) :",
        "    evaluateZeroTrustClaimGate ActorClass.leader sb ct cr acc q ≠",
        "      ClaimGateDecision.deny_sandbox_required := by",
        "  cases sb <;> cases ct <;> cases cr <;> cases acc <;> cases q <;> decide",
        "",
        "/-- Default non-leader multi-user joiners on bare metal are ALWAYS blocked",
        "    with `deny_sandbox_required` (preceding every other gate). -/",
        "theorem joiner_bare_metal_always_blocked",
        "    (ct : CardTrust) (cr : CardRisk) (acc : Bool) (q : QuotaState) :",
        "    evaluateZeroTrustClaimGate ActorClass.joiner_default false ct cr acc q =",
        "      ClaimGateDecision.deny_sandbox_required := by",
        "  cases ct <;> cases cr <;> cases acc <;> cases q <;> decide",
        "",
        "/-- Inside a verified OCI or Cloud-Agent container, a default joiner can execute",
        "    an approved non-dangerous peer card when within contribution quotas. -/",
        "theorem joiner_sandboxed_can_run_approved_safe_cards :",
        "    evaluateZeroTrustClaimGate ActorClass.joiner_default true",
        "      CardTrust.peer_basic_approved CardRisk.normal false QuotaState.within_quota =",
        "      ClaimGateDecision.allow := by",
        "  decide",
        "",
        "/-- A dangerous peer card (protected paths or high-risk patterns) is NEVER allowed",
        "    in multi-user mode without explicit full approval (`peer_full_approved`). -/",
        "theorem dangerous_peer_card_never_allowed_without_full_approval",
        "    (a : ActorClass) (sb : Bool) (ct : CardTrust) (acc : Bool) (q : QuotaState) :",
        "    a ≠ ActorClass.solo →",
        "    ct ≠ CardTrust.local_author →",
        "    ct ≠ CardTrust.peer_full_approved →",
        "    evaluateZeroTrustClaimGate a sb ct CardRisk.dangerous acc q ≠",
        "      ClaimGateDecision.allow := by",
        "  cases a <;> cases sb <;> cases ct <;> cases acc <;> cases q <;> decide",
        "",
        "/-- Joined multi-user collaborators cannot bypass explicit card consent via",
        "    `--accept-remote-card`, even inside a sandbox or after opting out of sandboxing. -/",
        "theorem joiner_cannot_bypass_consent_with_accept_remote_flag",
        "    (a : ActorClass) (sb : Bool) (cr : CardRisk) (q : QuotaState) :",
        "    (a = ActorClass.joiner_default ∨ a = ActorClass.joiner_opted_out) →",
        "    evaluateZeroTrustClaimGate a sb CardTrust.peer_unapproved cr true q ≠",
        "      ClaimGateDecision.allow := by",
        "  cases a <;> cases sb <;> cases cr <;> cases q <;> decide",
        "",
        "/-- Exceeding local SETI@home contribution quotas ALWAYS blocks execution without",
        "    explicit human `--override-quota` across every actor class and sandbox state. -/",
        "theorem quota_exceeded_never_allowed_without_override",
        "    (a : ActorClass) (sb : Bool) (ct : CardTrust) (cr : CardRisk) (acc : Bool) :",
        "    evaluateZeroTrustClaimGate a sb ct cr acc QuotaState.exceeded ≠",
        "      ClaimGateDecision.allow := by",
        "  cases a <;> cases sb <;> cases ct <;> cases cr <;> cases acc <;> decide",
        "",
        "/-- Explicit human `--override-quota` unblocks safe approved work while keeping",
        "    sandbox and dangerous-card gates strictly enforced. -/",
        "theorem human_override_unblocks_quota_for_safe_approved_work",
        "    (a : ActorClass) (acc : Bool) :",
        "    evaluateZeroTrustClaimGate a true CardTrust.peer_full_approved",
        "      CardRisk.dangerous acc QuotaState.exceeded_overridden =",
        "      ClaimGateDecision.allow := by",
        "  cases a <;> cases acc <;> decide",
        "",
        "/-- Only `joiner_default` on bare metal ever produces `deny_sandbox_required`. -/",
        "theorem sandbox_error_only_for_unsandboxed_default_joiner",
        "    (a : ActorClass) (sb : Bool) (ct : CardTrust) (cr : CardRisk) (acc : Bool) (q : QuotaState) :",
        "    evaluateZeroTrustClaimGate a sb ct cr acc q = ClaimGateDecision.deny_sandbox_required ↔",
        "    (a = ActorClass.joiner_default ∧ sb = false) := by",
        "  cases a <;> cases sb <;> cases ct <;> cases cr <;> cases acc <;> cases q <;> decide",
        "",
        "end EOSFormal.ZeroTrustClaimMatrix",
        "",
    ]
    return "\n".join(lines)


def render_mcp_profile_matrix_lean() -> str:
    profiles = eos_mcp.VALID_MCP_PROFILES
    tiers = eos_mcp.VALID_MCP_TOOL_TIERS
    decisions = eos_mcp.VALID_MCP_GATE_DECISIONS

    gate_arms: list[str] = []
    for profile in profiles:
        for tier in tiers:
            out = eos_mcp.evaluate_mcp_tool_gate(profile, tier)
            if out not in decisions:
                raise RuntimeError(f"Unexpected MCP gate decision {out!r}")
            gate_arms.append(
                f"  | McpProfile.{profile}, McpToolTier.{tier} => McpGateDecision.{out}"
            )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_eos_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/eos_mcp.py",
        "-/",
        "",
        "namespace EOSFormal.McpProfileMatrix",
        "",
        "inductive McpProfile where",
        *(f"  | {p}" for p in profiles),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive McpToolTier where",
        *(f"  | {t}" for t in tiers),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive McpGateDecision where",
        *(f"  | {d}" for d in decisions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- MCP tool gate decision table exported directly from",
        "    `eos_mcp.evaluate_mcp_tool_gate` (all 12 finite states). -/",
        "def evaluateMcpToolGate : McpProfile → McpToolTier → McpGateDecision",
        *gate_arms,
        "",
        "/-- Human-only security escapes are ALWAYS denied with `deny_human_only` across every MCP profile. -/",
        "theorem human_only_escape_always_denied (p : McpProfile) :",
        "    evaluateMcpToolGate p McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  cases p <;> decide",
        "",
        "/-- The `readonly` profile allows `read` and denies `cos_write`, `execution_claim`, and `human_only_escape`. -/",
        "theorem readonly_only_allows_read :",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.read = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.cos_write = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.execution_claim = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  decide",
        "",
        "/-- The `cos` profile allows `read` and `cos_write` while denying `execution_claim` and `human_only_escape`. -/",
        "theorem cos_allows_read_and_cos_write_but_denies_claim :",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.read = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.cos_write = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.execution_claim = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  decide",
        "",
        "/-- The `full` profile allows every non-escape tier (`read`, `cos_write`, `execution_claim`) and denies `human_only_escape`. -/",
        "theorem full_allows_non_escape_tiers_only (t : McpToolTier) :",
        "    (t ≠ McpToolTier.human_only_escape →",
        "      evaluateMcpToolGate McpProfile.full t = McpGateDecision.allow) ∧",
        "    evaluateMcpToolGate McpProfile.full McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  cases t <;> decide",
        "",
        "/-- `deny_human_only` is returned if and only if the requested tier is `human_only_escape`. -/",
        "theorem only_human_only_escape_returns_deny_human_only (p : McpProfile) (t : McpToolTier) :",
        "    evaluateMcpToolGate p t = McpGateDecision.deny_human_only ↔",
        "    t = McpToolTier.human_only_escape := by",
        "  cases p <;> cases t <;> decide",
        "",
        "/-- The `read` tier is allowed across all MCP profiles. -/",
        "theorem read_tier_allowed_in_all_profiles (p : McpProfile) :",
        "    evaluateMcpToolGate p McpToolTier.read = McpGateDecision.allow := by",
        "  cases p <;> decide",
        "",
        "end EOSFormal.McpProfileMatrix",
        "",
    ]
    return "\n".join(lines)


def generate_lean_files() -> dict[str, str]:
    return {
        "EOSFormal/GovernanceMatrix.lean": render_governance_matrix_lean(),
        "EOSFormal/ControlLattice.lean": render_control_lattice_lean(),
        "EOSFormal/ZeroTrustClaimMatrix.lean": render_zero_trust_claim_matrix_lean(),
        "EOSFormal/McpProfileMatrix.lean": render_mcp_profile_matrix_lean(),
    }


def write_lean_files(output_dir: Path = DEFAULT_LEAN_DIR) -> list[Path]:
    written: list[Path] = []
    for rel, content in generate_lean_files().items():
        target = output_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)
    return written


def check_lean_files(output_dir: Path = DEFAULT_LEAN_DIR) -> list[str]:
    mismatches: list[str] = []
    for rel, expected in generate_lean_files().items():
        target = output_dir / rel
        if not target.is_file():
            mismatches.append(f"Missing generated Lean file: {target}")
            continue
        actual = target.read_text(encoding="utf-8")
        if actual != expected:
            diff_lines = list(
                difflib.unified_diff(
                    actual.splitlines(),
                    expected.splitlines(),
                    fromfile=f"actual/{rel}",
                    tofile=f"expected/{rel}",
                    lineterm="",
                    n=2,
                )
            )[:30]
            preview = "\n".join(diff_lines)
            mismatches.append(f"Drift detected in {rel}:\n{preview}")
    return mismatches


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export live EOS finite decision tables to Lean 4 proof modules."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Write generated Lean 4 files")
    mode.add_argument("--check", action="store_true", help="Verify generated Lean 4 files match live Python tables")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_LEAN_DIR,
        help="Target formal/lean directory (default: formal/lean)",
    )
    args = parser.parse_args(argv)
    out_dir = args.output_dir.resolve()

    if args.write:
        written = write_lean_files(out_dir)
        for p in written:
            print(f"Wrote {p}")
        return 0

    mismatches = check_lean_files(out_dir)
    if mismatches:
        for msg in mismatches:
            print(msg, file=sys.stderr)
        return 1
    print(f"OK: Lean 4 tables in {out_dir} match live EOS Python functions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
