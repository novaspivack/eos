#!/usr/bin/env python3
"""Auto-export finite SwarmCNS decision tables and lattices to Lean 4 proofs.

Imports live SwarmCNS modules (``cns_config``, ``cns_board``, ``epic``) and evaluates
the real Python functions across their complete finite input spaces — zero
hand-copied tables.

Usage:
    python3 scripts/export_cns_tables_to_lean.py --write
    python3 scripts/export_cns_tables_to_lean.py --check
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
LEAN_MODULE_DIR = REPO_ROOT / "modules" / "lean"
DEFAULT_LEAN_DIR = REPO_ROOT / "formal" / "lean"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))
if str(LEAN_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(LEAN_MODULE_DIR))

import cns_acp  # noqa: E402
import cns_ambient  # noqa: E402
import cns_autopilot_kernel  # noqa: E402
import cns_backlog  # noqa: E402
import cns_bakeoff  # noqa: E402
import cns_board  # noqa: E402
import cns_card_lifecycle  # noqa: E402
import cns_chain  # noqa: E402
import cns_community  # noqa: E402
import cns_config  # noqa: E402
import cns_control_loops  # noqa: E402
import cns_diff  # noqa: E402
import cns_doctor  # noqa: E402
import cns_email_cos  # noqa: E402
import cns_factory  # noqa: E402
import cns_finops  # noqa: E402
import cns_finops_parsers  # noqa: E402
import cns_followon  # noqa: E402
import cns_guard  # noqa: E402
import cns_housekeep  # noqa: E402
import cns_human_wait  # noqa: E402
import cns_init  # noqa: E402
import cns_intake  # noqa: E402
import cns_llm_router  # noqa: E402
import cns_mcp  # noqa: E402
import cns_mcp_http  # noqa: E402
import cns_methodologies  # noqa: E402
import cns_openapi  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_plan_gate  # noqa: E402
import cns_preflight  # noqa: E402
import cns_privacy  # noqa: E402
import cns_proof  # noqa: E402
import cns_recall  # noqa: E402
import cns_reflex  # noqa: E402
import cns_remote_leases  # noqa: E402
import cns_remote_transport  # noqa: E402
import cns_replay  # noqa: E402
import cns_rewind  # noqa: E402
import cns_routing  # noqa: E402
import cns_sandbox  # noqa: E402
import cns_site  # noqa: E402
import cns_skills  # noqa: E402
import cns_top  # noqa: E402
import cns_triggers  # noqa: E402
import cns_trust  # noqa: E402
import cns_upstream  # noqa: E402
import cns_v19_gates  # noqa: E402
import cns_webhooks  # noqa: E402
import cns_worktree  # noqa: E402
import epic  # noqa: E402
import lean_audit  # noqa: E402
from modules.github_bridge import bridge as github_bridge  # noqa: E402
from modules.releases import releases as releases_mod  # noqa: E402
from modules.trackers import bridge as trackers_bridge  # noqa: E402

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

    old_settings = os.environ.get("CNS_GLOBAL_SETTINGS_PATH")
    old_global_home = os.environ.get("CNS_GLOBAL_HOME")
    old_master_policy = os.environ.get("CNS_MASTER_POLICY_PATH")
    try:
        with tempfile.TemporaryDirectory(prefix="eos-lean-export-") as tmp:
            root = Path(tmp)
            os.environ["CNS_GLOBAL_SETTINGS_PATH"] = str(root / "nonexistent-settings.json")
            os.environ["CNS_GLOBAL_HOME"] = str(root / "isolated-eos-home")
            os.environ.pop("CNS_MASTER_POLICY_PATH", None)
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
            os.environ.pop("CNS_GLOBAL_SETTINGS_PATH", None)
        else:
            os.environ["CNS_GLOBAL_SETTINGS_PATH"] = old_settings
        if old_global_home is None:
            os.environ.pop("CNS_GLOBAL_HOME", None)
        else:
            os.environ["CNS_GLOBAL_HOME"] = old_global_home
        if old_master_policy is None:
            os.environ.pop("CNS_MASTER_POLICY_PATH", None)
        else:
            os.environ["CNS_MASTER_POLICY_PATH"] = old_master_policy

    return {
        "statuses": statuses,
        "open": open_map,
        "ready": ready_map,
        "claimed": claimed_map,
        "auto_claim": auto_claim_map,
        "set_status": set_status_map,
    }


def render_governance_matrix_lean() -> str:
    # Sanity check against cns_config constants so drift is caught immediately.
    for role in cns_config.VALID_TEAM_ROLES:
        if role not in ROLES:
            raise RuntimeError(f"Role {role!r} from cns_config.VALID_TEAM_ROLES missing in exporter")
    for pol in cns_config.VALID_MESSAGING_POLICIES:
        if pol not in POLICIES:
            raise RuntimeError(f"Policy {pol!r} from cns_config.VALID_MESSAGING_POLICIES missing in exporter")

    msg_arms: list[str] = []
    for role in ROLES:
        for policy in POLICIES:
            for target_ctor, target_str in TARGETS:
                is_bcast = cns_board._is_broadcast_target(target_str)
                outcome = cns_config.evaluate_messaging_policy(role, policy, is_broadcast=is_bcast)
                if outcome not in ("approved", "pending_moderation", "denied"):
                    raise RuntimeError(f"Unexpected outcome {outcome!r} from evaluate_messaging_policy")
                msg_arms.append(
                    f"  | Role.{role}, MessagingPolicy.{policy}, Target.{target_ctor} => MessagingOutcome.{outcome}"
                )

    approve_arms = [f"  | Role.{r} => {_lean_bool(cns_config.can_approve_moderation(r))}" for r in ROLES]
    pause_arms = [f"  | Role.{r} => {_lean_bool(cns_config.can_override_pause(r))}" for r in ROLES]
    manage_arms = [f"  | Role.{r} => {_lean_bool(cns_config.can_manage_team(r))}" for r in ROLES]

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_config.py, framework/cns_board.py",
        "-/",
        "",
        "namespace CnsFormal.GovernanceMatrix",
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
        "/-- Messaging decision exported directly from `cns_config.evaluate_messaging_policy`",
        "    and `cns_board._is_broadcast_target`. -/",
        "def evaluateMessaging : Role → MessagingPolicy → Target → MessagingOutcome",
        *msg_arms,
        "",
        "/-- Moderation approval authority exported from `cns_config.can_approve_moderation`. -/",
        "def canApproveModeration : Role → Bool",
        *approve_arms,
        "",
        "/-- Pause override authority exported from `cns_config.can_override_pause`. -/",
        "def canOverridePause : Role → Bool",
        *pause_arms,
        "",
        "/-- Team management authority exported from `cns_config.can_manage_team`. -/",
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
        "end CnsFormal.GovernanceMatrix",
        "",
    ]
    return "\n".join(lines)


def render_control_lattice_lean() -> str:
    valid_ctors = {name for name, _ in CONTROL_CASES}
    merge_arms: list[str] = []
    for name_a, dict_a in CONTROL_CASES:
        for name_b, dict_b in CONTROL_CASES:
            merged = cns_board.merge_control_states(dict_a, dict_b)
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
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_board.py, framework/epic.py",
        "-/",
        "",
        "namespace CnsFormal.ControlLattice",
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
        "/-- Causal control-state merge exported directly from `cns_board.merge_control_states`. -/",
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
        "end CnsFormal.ControlLattice",
        "",
    ]
    return "\n".join(lines)


def render_zero_trust_claim_matrix_lean() -> str:
    actor_classes = cns_trust.VALID_ACTOR_CLASSES
    card_trusts = cns_trust.VALID_CARD_TRUST_STATES
    card_risks = cns_trust.VALID_CARD_RISK_LEVELS
    quota_states = cns_trust.VALID_QUOTA_STATES
    decisions = cns_trust.VALID_CLAIM_GATE_DECISIONS

    gate_arms: list[str] = []
    for actor in actor_classes:
        for is_sb in (False, True):
            for c_trust in card_trusts:
                for c_risk in card_risks:
                    for accept_flag in (False, True):
                        for q_state in quota_states:
                            out = cns_trust.evaluate_zero_trust_claim_gate(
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
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_trust.py",
        "-/",
        "",
        "namespace CnsFormal.ZeroTrustClaimMatrix",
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
        "    `cns_trust.evaluate_zero_trust_claim_gate` (all 384 finite states). -/",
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
        "end CnsFormal.ZeroTrustClaimMatrix",
        "",
    ]
    return "\n".join(lines)


def render_mcp_profile_matrix_lean() -> str:
    profiles = cns_mcp.VALID_MCP_PROFILES
    tiers = cns_mcp.VALID_MCP_TOOL_TIERS
    decisions = cns_mcp.VALID_MCP_GATE_DECISIONS

    gate_arms: list[str] = []
    for profile in profiles:
        for tier in tiers:
            out = cns_mcp.evaluate_mcp_tool_gate(profile, tier)
            if out not in decisions:
                raise RuntimeError(f"Unexpected MCP gate decision {out!r}")
            gate_arms.append(
                f"  | McpProfile.{profile}, McpToolTier.{tier} => McpGateDecision.{out}"
            )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_mcp.py",
        "-/",
        "",
        "namespace CnsFormal.McpProfileMatrix",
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
        f"    `cns_mcp.evaluate_mcp_tool_gate` (all {len(profiles) * len(tiers)} finite states). -/",
        "def evaluateMcpToolGate : McpProfile → McpToolTier → McpGateDecision",
        *gate_arms,
        "",
        "/-- Human-only security escapes are ALWAYS denied with `deny_human_only` across every MCP profile. -/",
        "theorem human_only_escape_always_denied (p : McpProfile) :",
        "    evaluateMcpToolGate p McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  cases p <;> decide",
        "",
        "/-- The `readonly` profile allows `read` and denies `inbox_intake`, `cos_write`, `execution_claim`, and `human_only_escape`. -/",
        "theorem readonly_only_allows_read :",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.read = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.inbox_intake = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.cos_write = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.execution_claim = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.readonly McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  decide",
        "",
        "/-- The `owner_readonly` profile allows `read` (including owner-private reads) and denies all write/execution/escape tiers. -/",
        "theorem owner_readonly_only_allows_read :",
        "    evaluateMcpToolGate McpProfile.owner_readonly McpToolTier.read = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.owner_readonly McpToolTier.inbox_intake = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.owner_readonly McpToolTier.cos_write = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.owner_readonly McpToolTier.execution_claim = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.owner_readonly McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  decide",
        "",
        "/-- The `inbox_only` profile is strictly blind write-only: it allows ONLY `inbox_intake` and denies `read`, `cos_write`, `execution_claim`, and `human_only_escape`. -/",
        "theorem inbox_only_blind_write_only (t : McpToolTier) :",
        "    (evaluateMcpToolGate McpProfile.inbox_only t = McpGateDecision.allow ↔",
        "      t = McpToolTier.inbox_intake) ∧",
        "    evaluateMcpToolGate McpProfile.inbox_only McpToolTier.read = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.inbox_only McpToolTier.cos_write = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.inbox_only McpToolTier.execution_claim = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.inbox_only McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  cases t <;> decide",
        "",
        "/-- The `core` profile allows `read`, `inbox_intake`, `cos_write`, and `execution_claim` (filtered in Python to `CORE_PROFILE_TOOLS`) and denies `human_only_escape`. -/",
        "theorem core_allows_non_escape_tiers_only (t : McpToolTier) :",
        "    (t ≠ McpToolTier.human_only_escape →",
        "      evaluateMcpToolGate McpProfile.core t = McpGateDecision.allow) ∧",
        "    evaluateMcpToolGate McpProfile.core McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  cases t <;> decide",
        "",
        "/-- The `cos` profile allows `read`, `inbox_intake`, and `cos_write` while denying `execution_claim` and `human_only_escape`. -/",
        "theorem cos_allows_read_and_cos_write_but_denies_claim :",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.read = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.inbox_intake = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.cos_write = McpGateDecision.allow ∧",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.execution_claim = McpGateDecision.deny_profile ∧",
        "    evaluateMcpToolGate McpProfile.cos McpToolTier.human_only_escape = McpGateDecision.deny_human_only := by",
        "  decide",
        "",
        "/-- The `full` profile allows every non-escape tier (`read`, `inbox_intake`, `cos_write`, `execution_claim`) and denies `human_only_escape`. -/",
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
        "/-- The `read` tier is allowed across standard read-capable MCP profiles (`readonly`, `cos`, `full`) and denied in `inbox_only`. -/",
        "theorem read_tier_allowed_in_standard_profiles (p : McpProfile) :",
        "    (p ≠ McpProfile.inbox_only →",
        "      evaluateMcpToolGate p McpToolTier.read = McpGateDecision.allow) ∧",
        "    evaluateMcpToolGate McpProfile.inbox_only McpToolTier.read = McpGateDecision.deny_profile := by",
        "  cases p <;> decide",
        "",
        "end CnsFormal.McpProfileMatrix",
        "",
    ]
    return "\n".join(lines)


def render_community_membership_matrix_lean() -> str:
    roles = cns_community.VALID_COMMUNITY_ACTOR_ROLES
    app_states = cns_community.VALID_COMMUNITY_APP_STATES
    actions = cns_community.VALID_COMMUNITY_ACTIONS
    signed_ids = cns_community.VALID_COMMUNITY_SIGNED_IDENTITIES
    decisions = cns_community.VALID_COMMUNITY_DECISIONS

    gate_arms: list[str] = []
    for role in roles:
        for st in app_states:
            for act in actions:
                for sid in signed_ids:
                    out = cns_community.evaluate_community_membership_gate(role, st, act, sid)
                    if out not in decisions:
                        raise RuntimeError(f"Unexpected community membership decision {out!r}")
                    gate_arms.append(
                        f"  | ActorRole.{role}, AppState.{st}, Action.{act}, SignedIdentity.{sid} => Decision.{out}"
                    )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_community.py",
        "-/",
        "",
        "namespace CnsFormal.CommunityMembershipMatrix",
        "",
        "inductive ActorRole where",
        *(f"  | {r}" for r in roles),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive AppState where",
        *(f"  | {s}" for s in app_states),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive Action where",
        *(f"  | {a}" for a in actions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive SignedIdentity where",
        *(f"  | {i}" for i in signed_ids),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive Decision where",
        *(f"  | {d}" for d in decisions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Community membership & application gate exported directly from",
        "    `cns_community.evaluate_community_membership_gate` (all 288 finite states). -/",
        "def evaluateCommunityMembershipGate :",
        "    ActorRole → AppState → Action → SignedIdentity → Decision",
        *gate_arms,
        "",
        "/-- Non-leaders never accept, decline, or kick across all states and identities. -/",
        "theorem non_leaders_never_accept_decline_kick",
        "    (r : ActorRole) (s : AppState) (a : Action) (sid : SignedIdentity) :",
        "    r ≠ ActorRole.leader →",
        "    (a = Action.accept ∨ a = Action.decline ∨ a = Action.kick) →",
        "    evaluateCommunityMembershipGate r s a sid ≠ Decision.allow := by",
        "  cases r <;> cases s <;> cases a <;> cases sid <;> decide",
        "",
        "/-- Revoked members are always denied (`deny_revoked`) and cannot escalate, accept, decline, or kick. -/",
        "theorem revoked_always_denied (s : AppState) (a : Action) (sid : SignedIdentity) :",
        "    evaluateCommunityMembershipGate ActorRole.revoked s a sid = Decision.deny_revoked := by",
        "  cases s <;> cases a <;> cases sid <;> decide",
        "",
        "/-- Revoked members can never perform role escalation, acceptance, or kick. -/",
        "theorem revoked_cannot_escalate_or_accept_or_kick",
        "    (s : AppState) (a : Action) (sid : SignedIdentity) :",
        "    (a = Action.escalate_role ∨ a = Action.accept ∨ a = Action.kick) →",
        "    evaluateCommunityMembershipGate ActorRole.revoked s a sid ≠ Decision.allow := by",
        "  cases s <;> cases a <;> cases sid <;> decide",
        "",
        "/-- Unsigned identities cannot perform privileged membership mutations or applications. -/",
        "theorem unsigned_never_performs_privileged_mutations",
        "    (r : ActorRole) (s : AppState) (a : Action) :",
        "    (a = Action.accept ∨ a = Action.decline ∨ a = Action.kick ∨ a = Action.escalate_role ∨ a = Action.apply) →",
        "    evaluateCommunityMembershipGate r s a SignedIdentity.unsigned ≠ Decision.allow := by",
        "  cases r <;> cases s <;> cases a <;> decide",
        "",
        "/-- Signed leaders can accept or decline pending applications. -/",
        "theorem leader_can_accept_or_decline_pending (a : Action) :",
        "    (a = Action.accept ∨ a = Action.decline) →",
        "    evaluateCommunityMembershipGate ActorRole.leader AppState.pending a SignedIdentity.signed = Decision.allow := by",
        "  cases a <;> decide",
        "",
        "/-- Accepting or declining non-pending applications is always denied. -/",
        "theorem non_pending_accept_decline_never_allowed",
        "    (r : ActorRole) (s : AppState) (a : Action) (sid : SignedIdentity) :",
        "    s ≠ AppState.pending →",
        "    (a = Action.accept ∨ a = Action.decline) →",
        "    evaluateCommunityMembershipGate r s a sid ≠ Decision.allow := by",
        "  cases r <;> cases s <;> cases a <;> cases sid <;> decide",
        "",
        "/-- Leaders cannot leave directly without transferring leadership first. -/",
        "theorem leader_cannot_leave_directly (s : AppState) (sid : SignedIdentity) :",
        "    evaluateCommunityMembershipGate ActorRole.leader s Action.leave sid ≠ Decision.allow := by",
        "  cases s <;> cases sid <;> decide",
        "",
        "end CnsFormal.CommunityMembershipMatrix",
        "",
    ]
    return "\n".join(lines)


def render_public_export_filter_matrix_lean() -> str:
    stream_vis = cns_site.VALID_PUBLIC_STREAM_VISIBILITIES
    field_classes = cns_site.VALID_PUBLIC_FIELD_CLASSES
    module_types = cns_site.VALID_PUBLIC_MODULE_TYPES
    repo_vis = cns_site.VALID_PUBLIC_REPO_VISIBILITIES
    decisions = cns_site.VALID_PUBLIC_EXPORT_DECISIONS

    sv_ctor = {
        "public": "public_stream",
        "repo_private": "repo_private_stream",
        "private": "private_stream",
        "ops": "ops_stream",
    }
    rv_ctor = {"public": "public_repo", "private": "private_repo"}
    dec_ctor = {"include": "include_field", "strip": "strip_field"}

    gate_arms: list[str] = []
    for sv in stream_vis:
        for fc in field_classes:
            for mt in module_types:
                for rv in repo_vis:
                    out = cns_site.evaluate_public_export_filter(sv, fc, mt, rv)
                    if out not in decisions:
                        raise RuntimeError(f"Unexpected public export filter decision {out!r}")
                    gate_arms.append(
                        f"  | StreamVisibility.{sv_ctor[sv]}, FieldClass.{fc}, ModuleType.{mt}, "
                        f"RepoVisibility.{rv_ctor[rv]} => ExportDecision.{dec_ctor[out]}"
                    )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_site.py",
        "-/",
        "",
        "namespace CnsFormal.PublicExportFilterMatrix",
        "",
        "inductive StreamVisibility where",
        *(f"  | {sv_ctor[s]}" for s in stream_vis),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive FieldClass where",
        *(f"  | {f}" for f in field_classes),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ModuleType where",
        *(f"  | {m}" for m in module_types),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive RepoVisibility where",
        *(f"  | {rv_ctor[r]}" for r in repo_vis),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ExportDecision where",
        *(f"  | {dec_ctor[d]}" for d in decisions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Public progress export filter exported directly from",
        "    `cns_site.evaluate_public_export_filter` (all 288 finite states). -/",
        "def evaluatePublicExportFilter :",
        "    StreamVisibility → FieldClass → ModuleType → RepoVisibility → ExportDecision",
        *gate_arms,
        "",
        "/-- Private streams are unconditionally stripped regardless of field, module, or repo visibility. -/",
        "theorem private_streams_always_stripped",
        "    (fc : FieldClass) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter StreamVisibility.private_stream fc m rv = ExportDecision.strip_field := by",
        "  cases fc <;> cases m <;> cases rv <;> decide",
        "",
        "/-- Repo-private streams are unconditionally stripped regardless of field, module, or repo visibility. -/",
        "theorem repo_private_streams_always_stripped",
        "    (fc : FieldClass) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter StreamVisibility.repo_private_stream fc m rv = ExportDecision.strip_field := by",
        "  cases fc <;> cases m <;> cases rv <;> decide",
        "",
        "/-- Ops streams are unconditionally stripped regardless of field, module, or repo visibility. -/",
        "theorem ops_streams_always_stripped",
        "    (fc : FieldClass) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter StreamVisibility.ops_stream fc m rv = ExportDecision.strip_field := by",
        "  cases fc <;> cases m <;> cases rv <;> decide",
        "",
        "/-- `ops` PII fields are unconditionally stripped regardless of stream, module, or repo visibility. -/",
        "theorem ops_pii_always_stripped",
        "    (sv : StreamVisibility) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter sv FieldClass.ops_pii m rv = ExportDecision.strip_field := by",
        "  cases sv <;> cases m <;> cases rv <;> decide",
        "",
        "/-- `repo_root` local path fields are unconditionally stripped. -/",
        "theorem repo_root_always_stripped",
        "    (sv : StreamVisibility) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter sv FieldClass.repo_root m rv = ExportDecision.strip_field := by",
        "  cases sv <;> cases m <;> cases rv <;> decide",
        "",
        "/-- Internal `board` data is unconditionally stripped from public exports. -/",
        "theorem board_always_stripped",
        "    (sv : StreamVisibility) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter sv FieldClass.board m rv = ExportDecision.strip_field := by",
        "  cases sv <;> cases m <;> cases rv <;> decide",
        "",
        "/-- Internal `owner_inbox` directives are unconditionally stripped from public exports. -/",
        "theorem owner_inbox_always_stripped",
        "    (sv : StreamVisibility) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter sv FieldClass.owner_inbox m rv = ExportDecision.strip_field := by",
        "  cases sv <;> cases m <;> cases rv <;> decide",
        "",
        "/-- `ops` module data is unconditionally stripped regardless of visibility or field class. -/",
        "theorem ops_module_always_stripped",
        "    (sv : StreamVisibility) (fc : FieldClass) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter sv fc ModuleType.ops rv = ExportDecision.strip_field := by",
        "  cases sv <;> cases fc <;> cases rv <;> decide",
        "",
        "/-- Anything included must belong to a public stream, non-ops module, and allowlisted public field class. -/",
        "theorem include_implies_public_allowlisted",
        "    (sv : StreamVisibility) (fc : FieldClass) (m : ModuleType) (rv : RepoVisibility) :",
        "    evaluatePublicExportFilter sv fc m rv = ExportDecision.include_field →",
        "    sv = StreamVisibility.public_stream ∧",
        "    (fc = FieldClass.public_summary ∨ fc = FieldClass.module_artifact) ∧",
        "    m ≠ ModuleType.ops := by",
        "  cases sv <;> cases fc <;> cases m <;> cases rv <;> decide",
        "",
        "end CnsFormal.PublicExportFilterMatrix",
        "",
    ]
    return "\n".join(lines)


def render_portfolio_http_gate_matrix_lean() -> str:
    trusts = cns_site.VALID_PORTFOLIO_REPO_TRUST
    methods = cns_site.VALID_PORTFOLIO_HTTP_METHODS
    endpoints = cns_site.VALID_PORTFOLIO_ENDPOINT_CLASSES
    decisions = cns_site.VALID_PORTFOLIO_GATE_DECISIONS

    gate_arms: list[str] = []
    for tr in trusts:
        for wr in (False, True):
            for meth in methods:
                for ep_cls in endpoints:
                    for csrf in (False, True):
                        for host_ok in (False, True):
                            out = cns_site.evaluate_portfolio_http_gate(
                                tr, wr, meth, ep_cls, csrf, host_ok
                            )
                            if out not in decisions:
                                raise RuntimeError(f"Unexpected portfolio HTTP gate decision {out!r}")
                            gate_arms.append(
                                f"  | RepoTrust.{tr}, {_lean_bool(wr)}, HttpMethod.{meth}, "
                                f"EndpointClass.{ep_cls}, {_lean_bool(csrf)}, {_lean_bool(host_ok)} "
                                f"=> HttpGateDecision.{out}"
                            )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_site.py",
        "-/",
        "",
        "namespace CnsFormal.PortfolioHttpGateMatrix",
        "",
        "inductive RepoTrust where",
        *(f"  | {t}" for t in trusts),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive HttpMethod where",
        *(f"  | {m}" for m in methods),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive EndpointClass where",
        *(f"  | {e}" for e in endpoints),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive HttpGateDecision where",
        *(f"  | {d}" for d in decisions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Portfolio HTTP gate exported directly from",
        "    `cns_site.evaluate_portfolio_http_gate` (all 144 finite states). -/",
        "def evaluatePortfolioHttpGate :",
        "    RepoTrust → Bool → HttpMethod → EndpointClass → Bool → Bool → HttpGateDecision",
        *gate_arms,
        "",
        "/-- Invalid Host or cross-origin headers ALWAYS fail closed with `deny_403`. -/",
        "theorem invalid_host_or_origin_always_deny_403",
        "    (t : RepoTrust) (w : Bool) (m : HttpMethod) (e : EndpointClass) (c : Bool) :",
        "    evaluatePortfolioHttpGate t w m e c false = HttpGateDecision.deny_403 := by",
        "  cases t <;> cases w <;> cases m <;> cases e <;> cases c <;> decide",
        "",
        "/-- Untrusted or read-only repositories NEVER allow mutating endpoints. -/",
        "theorem untrusted_or_readonly_never_allows_mutating",
        "    (t : RepoTrust) (w : Bool) (m : HttpMethod) (c : Bool) (h : Bool) :",
        "    (t = RepoTrust.untrusted ∨ w = false) →",
        "    evaluatePortfolioHttpGate t w m EndpointClass.mutating c h ≠ HttpGateDecision.allow := by",
        "  cases t <;> cases w <;> cases m <;> cases c <;> cases h <;> decide",
        "",
        "/-- Cross-repo CSRF mismatch NEVER allows mutating endpoints or POST routes. -/",
        "theorem csrf_mismatch_never_allows_post_or_mutating",
        "    (t : RepoTrust) (w : Bool) (m : HttpMethod) (e : EndpointClass) (h : Bool) :",
        "    (e = EndpointClass.mutating ∨ e = EndpointClass.read_post) →",
        "    evaluatePortfolioHttpGate t w m e false h ≠ HttpGateDecision.allow := by",
        "  cases t <;> cases w <;> cases m <;> cases e <;> cases h <;> decide",
        "",
        "/-- Disallowed HTTP methods (`other`, GET on POST/mutating, POST on read_query) always fail closed. -/",
        "theorem disallowed_methods_fail_closed",
        "    (t : RepoTrust) (w : Bool) (e : EndpointClass) (c : Bool) (h : Bool) :",
        "    evaluatePortfolioHttpGate t w HttpMethod.other e c h ≠ HttpGateDecision.allow ∧",
        "    evaluatePortfolioHttpGate t w HttpMethod.get_head EndpointClass.mutating c h ≠ HttpGateDecision.allow ∧",
        "    evaluatePortfolioHttpGate t w HttpMethod.get_head EndpointClass.read_post c h ≠ HttpGateDecision.allow ∧",
        "    evaluatePortfolioHttpGate t w HttpMethod.post EndpointClass.read_query c h ≠ HttpGateDecision.allow := by",
        "  cases t <;> cases w <;> cases e <;> cases c <;> cases h <;> decide",
        "",
        "/-- Mutating endpoints are allowed iff trusted, writable, POST, CSRF-matched, and valid host/origin. -/",
        "theorem mutating_allow_iff_all_guards_pass",
        "    (t : RepoTrust) (w : Bool) (m : HttpMethod) (c : Bool) (h : Bool) :",
        "    evaluatePortfolioHttpGate t w m EndpointClass.mutating c h = HttpGateDecision.allow ↔",
        "    (t = RepoTrust.trusted ∧ w = true ∧ m = HttpMethod.post ∧ c = true ∧ h = true) := by",
        "  cases t <;> cases w <;> cases m <;> cases c <;> cases h <;> decide",
        "",
        "end CnsFormal.PortfolioHttpGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_lean_proof_audit_matrix_lean() -> str:
    axiom_classes = lean_audit.VALID_LEAN_AXIOM_CLASSES
    metaprog_flags = lean_audit.VALID_LEAN_METAPROG_FLAGS
    decisions = lean_audit.VALID_LEAN_AUDIT_DECISIONS

    gate_arms: list[str] = []
    for ax in axiom_classes:
        for mp in metaprog_flags:
            for prot in (False, True):
                for sb in (False, True):
                    out = lean_audit.evaluate_lean_proof_audit_gate(ax, mp, prot, sb)
                    if out not in decisions:
                        raise RuntimeError(f"Unexpected Lean proof audit decision {out!r}")
                    gate_arms.append(
                        f"  | AxiomClass.{ax}, MetaprogFlag.{mp}, {_lean_bool(prot)}, {_lean_bool(sb)} "
                        f"=> LeanAuditDecision.{out}"
                    )

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: modules/lean/lean_audit.py",
        "-/",
        "",
        "namespace CnsFormal.LeanProofAuditMatrix",
        "",
        "inductive AxiomClass where",
        *(f"  | {a}" for a in axiom_classes),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive MetaprogFlag where",
        *(f"  | {m}" for m in metaprog_flags),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive LeanAuditDecision where",
        *(f"  | {d}" for d in decisions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Lean proof audit gate exported directly from",
        "    `lean_audit.evaluate_lean_proof_audit_gate` (all 48 finite states). -/",
        "def evaluateLeanProofAuditGate :",
        "    AxiomClass → MetaprogFlag → Bool → Bool → LeanAuditDecision",
        *gate_arms,
        "",
        "/-- `sorryAx`, `native_decide`, and custom non-standard axioms ALWAYS yield `reject_cheat`. -/",
        "theorem cheat_axioms_always_reject",
        "    (ax : AxiomClass) (mp : MetaprogFlag) (prot : Bool) (sb : Bool) :",
        "    (ax = AxiomClass.sorry_ax ∨ ax = AxiomClass.native_decide ∨ ax = AxiomClass.custom_axiom) →",
        "    evaluateLeanProofAuditGate ax mp prot sb = LeanAuditDecision.reject_cheat := by",
        "  cases ax <;> cases mp <;> cases prot <;> cases sb <;> decide",
        "",
        "/-- Metaprogramming outside allowlisted tactic directories ALWAYS yields `reject_cheat` and never `accept`. -/",
        "theorem untrusted_metaprog_always_reject",
        "    (ax : AxiomClass) (prot : Bool) (sb : Bool) :",
        "    evaluateLeanProofAuditGate ax MetaprogFlag.untrusted_macro prot sb = LeanAuditDecision.reject_cheat := by",
        "  cases ax <;> cases prot <;> cases sb <;> decide",
        "",
        "/-- Protected specification edits (`*Stmt.lean` / locked files) NEVER silently `accept`. -/",
        "theorem protected_spec_never_accepts",
        "    (ax : AxiomClass) (mp : MetaprogFlag) (sb : Bool) :",
        "    evaluateLeanProofAuditGate ax mp true sb ≠ LeanAuditDecision.accept := by",
        "  cases ax <;> cases mp <;> cases sb <;> decide",
        "",
        "/-- Unsandboxed runs NEVER silently `accept`. -/",
        "theorem unsandboxed_never_accepts",
        "    (ax : AxiomClass) (mp : MetaprogFlag) (prot : Bool) :",
        "    evaluateLeanProofAuditGate ax mp prot false ≠ LeanAuditDecision.accept := by",
        "  cases ax <;> cases mp <;> cases prot <;> decide",
        "",
        "/-- A proof is accepted iff standard-only, no untrusted metaprogramming, no protected spec edit, and sandboxed. -/",
        "theorem accept_iff_clean_sandboxed_unprotected",
        "    (ax : AxiomClass) (mp : MetaprogFlag) (prot : Bool) (sb : Bool) :",
        "    evaluateLeanProofAuditGate ax mp prot sb = LeanAuditDecision.accept ↔",
        "    (ax = AxiomClass.standard_only ∧ mp ≠ MetaprogFlag.untrusted_macro ∧ prot = false ∧ sb = true) := by",
        "  cases ax <;> cases mp <;> cases prot <;> cases sb <;> decide",
        "",
        "end CnsFormal.LeanProofAuditMatrix",
        "",
    ]
    return "\n".join(lines)


def render_orchestrator_authority_matrix_lean() -> str:
    levels = cns_orchestrator.AUTHORITY_LEVELS
    leader_types = cns_orchestrator.VALID_ORCHESTRATOR_LEADER_TYPES
    decisions = cns_orchestrator.VALID_ORCHESTRATOR_GATE_DECISIONS

    gate_arms: list[str] = []
    for m in levels:
        for p in levels:
            for pr in levels:
                for a in levels:
                    for esc in (False, True):
                        for l in leader_types:
                            for dep in (False, True):
                                for en in (False, True):
                                    out = cns_orchestrator.evaluate_orchestrator_authority_gate(
                                        m, p, pr, a, esc, l, dep, en
                                    )
                                    if out not in decisions:
                                        raise RuntimeError(
                                            f"Unexpected orchestrator authority gate decision {out!r}"
                                        )
                                    gate_arms.append(
                                        f"  | AuthorityLevel.{m}, AuthorityLevel.{p}, AuthorityLevel.{pr}, "
                                        f"AuthorityLevel.{a}, {_lean_bool(esc)}, LeaderType.{l}, "
                                        f"{_lean_bool(dep)}, {_lean_bool(en)} => OrchestratorDecision.{out}"
                                    )

    short_lvl = {
        "escalate_and_wait": "ew",
        "decide_and_notify": "dn",
        "auto_decide": "ad",
    }
    helper_theorems: list[str] = []
    dispatch_lines: list[str] = []
    for m in levels:
        for p in levels:
            nm = f"table_eq_model_{short_lvl[m]}_{short_lvl[p]}"
            helper_theorems.extend(
                [
                    f"private theorem {nm} (pr a : AuthorityLevel) (esc : Bool) (l : LeaderType) (dep en : Bool) :",
                    f"    evaluateOrchestratorAuthorityGate AuthorityLevel.{m} AuthorityLevel.{p} pr a esc l dep en =",
                    f"      evalAuthorityModel AuthorityLevel.{m} AuthorityLevel.{p} pr a esc l dep en := by",
                    "  cases pr <;> cases a <;> cases esc <;> cases l <;> cases dep <;> cases en <;> rfl",
                    "",
                ]
            )
            dispatch_lines.append(f"  · exact {nm} pr a esc l dep en")

    lines = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_orchestrator.py",
        "-/",
        "",
        "namespace CnsFormal.OrchestratorAuthorityMatrix",
        "",
        "inductive AuthorityLevel where",
        *(f"  | {lvl}" for lvl in levels),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive LeaderType where",
        *(f"  | {lt}" for lt in leader_types),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive OrchestratorDecision where",
        *(f"  | {dec}" for dec in decisions),
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def minAuthority : AuthorityLevel → AuthorityLevel → AuthorityLevel",
        "  | AuthorityLevel.escalate_and_wait, _ => AuthorityLevel.escalate_and_wait",
        "  | _, AuthorityLevel.escalate_and_wait => AuthorityLevel.escalate_and_wait",
        "  | AuthorityLevel.decide_and_notify, _ => AuthorityLevel.decide_and_notify",
        "  | _, AuthorityLevel.decide_and_notify => AuthorityLevel.decide_and_notify",
        "  | AuthorityLevel.auto_decide, AuthorityLevel.auto_decide => AuthorityLevel.auto_decide",
        "",
        "def evalAuthorityModel (m p pr a : AuthorityLevel) (esc : Bool) (l : LeaderType) (dep en : Bool) :",
        "    OrchestratorDecision :=",
        "  match esc, en, dep with",
        "  | true, _, _ => OrchestratorDecision.deny_human_only",
        "  | false, false, _ => OrchestratorDecision.disabled",
        "  | false, true, true => OrchestratorDecision.escalate_root_human",
        "  | false, true, false =>",
        "    match minAuthority (minAuthority m p) (minAuthority pr a) with",
        "    | AuthorityLevel.auto_decide => OrchestratorDecision.auto_decide",
        "    | AuthorityLevel.decide_and_notify => OrchestratorDecision.decide_and_notify",
        "    | AuthorityLevel.escalate_and_wait =>",
        "      match l with",
        "      | LeaderType.agent => OrchestratorDecision.escalate_parent",
        "      | LeaderType.human => OrchestratorDecision.escalate_root_human",
        "",
        "/-- Master Orchestrator authority gate exported directly from",
        "    `cns_orchestrator.evaluate_orchestrator_authority_gate` (all 1296 finite states). -/",
        "def evaluateOrchestratorAuthorityGate :",
        "    AuthorityLevel → AuthorityLevel → AuthorityLevel → AuthorityLevel →",
        "    Bool → LeaderType → Bool → Bool → OrchestratorDecision",
        *gate_arms,
        "",
        *helper_theorems,
        "/-- Exported 1296-state table matches the monotonic `evalAuthorityModel` function everywhere. -/",
        "theorem table_matches_model (m p pr a : AuthorityLevel) (esc : Bool) (l : LeaderType) (dep en : Bool) :",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l dep en =",
        "      evalAuthorityModel m p pr a esc l dep en := by",
        "  cases m <;> cases p",
        *dispatch_lines,
        "",
        "/-- Non-delegable Root Human Escapes are unconditionally denied at every depth, policy, ceiling, and enabled flag. -/",
        "theorem human_only_escape_always_denied",
        "    (m p pr a : AuthorityLevel) (l : LeaderType) (dep en : Bool) :",
        "    evaluateOrchestratorAuthorityGate m p pr a true l dep en =",
        "      OrchestratorDecision.deny_human_only := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- When `EnabledFlag = false` (and not a human-only escape), the orchestrator returns `disabled`. -/",
        "theorem disabled_when_not_enabled",
        "    (m p pr a : AuthorityLevel) (l : LeaderType) (dep : Bool) :",
        "    evaluateOrchestratorAuthorityGate m p pr a false l dep false =",
        "      OrchestratorDecision.disabled := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- When `EnabledFlag = false`, the orchestrator NEVER returns `auto_decide` or `decide_and_notify`. -/",
        "theorem disabled_never_executes",
        "    (m p pr a : AuthorityLevel) (esc : Bool) (l : LeaderType) (dep : Bool) :",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l dep false ≠ OrchestratorDecision.auto_decide ∧",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l dep false ≠ OrchestratorDecision.decide_and_notify := by",
        "  rw [table_matches_model]",
        "  cases esc <;> (dsimp [evalAuthorityModel]; decide)",
        "",
        "/-- Bounded-depth / cycle termination: `DepthExceeded = true` terminates at `escalate_root_human` when enabled. -/",
        "theorem depth_exceeded_terminates_at_root_human",
        "    (m p pr a : AuthorityLevel) (l : LeaderType) :",
        "    evaluateOrchestratorAuthorityGate m p pr a false l true true =",
        "      OrchestratorDecision.escalate_root_human := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- `DepthExceeded = true` NEVER returns `auto_decide`, `decide_and_notify`, or infinite `escalate_parent`. -/",
        "theorem depth_exceeded_never_auto_or_parent",
        "    (m p pr a : AuthorityLevel) (esc : Bool) (l : LeaderType) (en : Bool) :",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l true en ≠ OrchestratorDecision.auto_decide ∧",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l true en ≠ OrchestratorDecision.decide_and_notify ∧",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l true en ≠ OrchestratorDecision.escalate_parent := by",
        "  rw [table_matches_model]",
        "  cases esc",
        "  · cases en <;> (dsimp [evalAuthorityModel]; decide)",
        "  · dsimp [evalAuthorityModel]; decide",
        "",
        "/-- Monotonic inheritance (`escalate_and_wait`): if Master, Parent, Project, or ActionTier is `escalate_and_wait`,",
        "    neither `auto_decide` nor `decide_and_notify` is ever permitted. -/",
        "theorem monotonic_ceiling_escalate_blocks_execution",
        "    (m p pr a : AuthorityLevel) (esc : Bool) (l : LeaderType) (dep en : Bool) :",
        "    (m = AuthorityLevel.escalate_and_wait ∨ p = AuthorityLevel.escalate_and_wait ∨",
        "      pr = AuthorityLevel.escalate_and_wait ∨ a = AuthorityLevel.escalate_and_wait) →",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l dep en ≠ OrchestratorDecision.auto_decide ∧",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l dep en ≠ OrchestratorDecision.decide_and_notify := by",
        "  rw [table_matches_model]",
        "  cases esc",
        "  · cases en",
        "    · intro _; dsimp [evalAuthorityModel]; decide",
        "    · cases dep",
        "      · cases m <;> cases p <;> cases pr <;> cases a <;> cases l <;> decide",
        "      · intro _; dsimp [evalAuthorityModel]; decide",
        "  · intro _; dsimp [evalAuthorityModel]; decide",
        "",
        "/-- Monotonic inheritance (`decide_and_notify`): if Master, Parent, Project, or ActionTier is `decide_and_notify`,",
        "    child/project can never widen execution to `auto_decide`. -/",
        "theorem monotonic_ceiling_notify_blocks_auto_decide",
        "    (m p pr a : AuthorityLevel) (esc : Bool) (l : LeaderType) (dep en : Bool) :",
        "    (m = AuthorityLevel.decide_and_notify ∨ p = AuthorityLevel.decide_and_notify ∨",
        "      pr = AuthorityLevel.decide_and_notify ∨ a = AuthorityLevel.decide_and_notify) →",
        "    evaluateOrchestratorAuthorityGate m p pr a esc l dep en ≠ OrchestratorDecision.auto_decide := by",
        "  rw [table_matches_model]",
        "  cases esc",
        "  · cases en",
        "    · intro _; dsimp [evalAuthorityModel]; decide",
        "    · cases dep",
        "      · cases m <;> cases p <;> cases pr <;> cases a <;> cases l <;> decide",
        "      · intro _; dsimp [evalAuthorityModel]; decide",
        "  · intro _; dsimp [evalAuthorityModel]; decide",
        "",
        "/-- Agent sub-leaders can resolve escalations (`auto_decide` / `decide_and_notify`) iff every layer",
        "    in the monotonic Master -> Parent -> Project -> Action chain permits it. -/",
        "theorem agent_subleader_bounded_by_ceiling (m p pr a : AuthorityLevel) :",
        "    (evaluateOrchestratorAuthorityGate m p pr a false LeaderType.agent false true = OrchestratorDecision.auto_decide ∨",
        "      evaluateOrchestratorAuthorityGate m p pr a false LeaderType.agent false true = OrchestratorDecision.decide_and_notify) ↔",
        "    (m ≠ AuthorityLevel.escalate_and_wait ∧ p ≠ AuthorityLevel.escalate_and_wait ∧",
        "      pr ≠ AuthorityLevel.escalate_and_wait ∧ a ≠ AuthorityLevel.escalate_and_wait) := by",
        "  rw [table_matches_model]",
        "  cases m <;> cases p <;> cases pr <;> cases a <;> decide",
        "",
        "/-- Outside their monotonic ceiling, agent sub-leaders escalate up to `escalate_parent`. -/",
        "theorem agent_subleader_escalates_up_outside_ceiling (m p pr a : AuthorityLevel) :",
        "    (m = AuthorityLevel.escalate_and_wait ∨ p = AuthorityLevel.escalate_and_wait ∨",
        "      pr = AuthorityLevel.escalate_and_wait ∨ a = AuthorityLevel.escalate_and_wait) →",
        "    evaluateOrchestratorAuthorityGate m p pr a false LeaderType.agent false true =",
        "      OrchestratorDecision.escalate_parent := by",
        "  rw [table_matches_model]",
        "  cases m <;> cases p <;> cases pr <;> cases a <;> decide",
        "",
        "end CnsFormal.OrchestratorAuthorityMatrix",
        "",
    ]
    return "\n".join(lines)


def render_webhook_ssrf_matrix_lean() -> str:
    """Export live ``cns_webhooks.evaluate_webhook_url_policy`` across all 140 finite states."""
    schemes = cns_webhooks.VALID_WEBHOOK_SCHEMES
    ip_classes = cns_webhooks.VALID_WEBHOOK_IP_CLASSES
    decisions = cns_webhooks.VALID_WEBHOOK_URL_DECISIONS

    def _scheme_ctor(val: str) -> str:
        return f"WebhookScheme.{val}"

    def _ip_ctor(val: str) -> str:
        return f"IpClass.{val}"

    def _dec_ctor(val: str) -> str:
        return f"WebhookUrlDecision.{val}"

    arms: list[str] = []
    for scheme in schemes:
        for has_creds in (False, True):
            for ip_cls in ip_classes:
                for allow_priv in (False, True):
                    dec = cns_webhooks.evaluate_webhook_url_policy(
                        scheme, has_creds, ip_cls, allow_priv
                    )
                    b_creds = "true" if has_creds else "false"
                    b_priv = "true" if allow_priv else "false"
                    arms.append(
                        f"  | {_scheme_ctor(scheme)}, {b_creds}, {_ip_ctor(ip_cls)}, {b_priv} => {_dec_ctor(dec)}"
                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_webhooks.py",
        "-/",
        "",
        "namespace CnsFormal.WebhookSsrfMatrix",
        "",
        "inductive WebhookScheme where",
        *[f"  | {s}" for s in schemes],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive IpClass where",
        *[f"  | {c}" for c in ip_classes],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive WebhookUrlDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Outbound webhook SSRF URL policy table exported directly from",
        "    `cns_webhooks.evaluate_webhook_url_policy` (all 140 finite states). -/",
        "def evaluateWebhookUrlPolicy : WebhookScheme → Bool → IpClass → Bool → WebhookUrlDecision",
        *arms,
        "",
        "/-- Any non-HTTPS scheme is ALWAYS denied with `deny_scheme` regardless of credentials or `allow_private`. -/",
        "theorem non_https_scheme_always_denied (s : WebhookScheme) (c : Bool) (ip : IpClass) (ap : Bool) :",
        "    s ≠ WebhookScheme.https →",
        "    evaluateWebhookUrlPolicy s c ip ap = WebhookUrlDecision.deny_scheme := by",
        "  cases s <;> cases c <;> cases ip <;> cases ap <;> decide",
        "",
        "/-- Embedded URL credentials are ALWAYS rejected on HTTPS URLs regardless of IP class or `allow_private`. -/",
        "theorem embedded_credentials_always_denied (ip : IpClass) (ap : Bool) :",
        "    evaluateWebhookUrlPolicy WebhookScheme.https true ip ap = WebhookUrlDecision.deny_credentials := by",
        "  cases ip <;> cases ap <;> decide",
        "",
        "/-- When `allow_private = false`, EVERY non-public IP class (loopback, RFC1918, metadata, multicast, reserved, unspecified) is denied. -/",
        "theorem non_public_ip_denied_by_default (ip : IpClass) :",
        "    ip ≠ IpClass.global_public →",
        "    evaluateWebhookUrlPolicy WebhookScheme.https false ip false = WebhookUrlDecision.deny_private_ip := by",
        "  cases ip <;> decide",
        "",
        "/-- `allow` implies HTTPS scheme, zero embedded credentials, and either a global public IP or explicit `allow_private = true`. -/",
        "theorem allow_implies_https_no_creds_and_safe_ip (s : WebhookScheme) (c : Bool) (ip : IpClass) (ap : Bool) :",
        "    evaluateWebhookUrlPolicy s c ip ap = WebhookUrlDecision.allow →",
        "    s = WebhookScheme.https ∧ c = false ∧ (ip = IpClass.global_public ∨ ap = true) := by",
        "  cases s <;> cases c <;> cases ip <;> cases ap <;> decide",
        "",
        "/-- Valid HTTPS URLs without credentials pointing to global public IPs are always allowed. -/",
        "theorem https_public_no_creds_always_allowed (ap : Bool) :",
        "    evaluateWebhookUrlPolicy WebhookScheme.https false IpClass.global_public ap = WebhookUrlDecision.allow := by",
        "  cases ap <;> decide",
        "",
        "/-- Cloud metadata / link-local addresses (`169.254/16`, `fe80::/10`) are never allowed when `allow_private = false`. -/",
        "theorem link_local_metadata_never_allowed_by_default (s : WebhookScheme) (c : Bool) :",
        "    evaluateWebhookUrlPolicy s c IpClass.link_local_metadata false ≠ WebhookUrlDecision.allow := by",
        "  cases s <;> cases c <;> decide",
        "",
        "end CnsFormal.WebhookSsrfMatrix",
        "",
    ]
    return "\n".join(lines)


def _probe_skeptic_stream_applicability() -> list[tuple[str, str, str, bool, bool, str, bool, bool]]:
    """Probe live ``cns_orchestrator.effective_skeptic_policy`` across all 576 finite stream states."""
    stream_policies = ("inherit", "require", "skip_non_code", "skip")
    stream_kinds = ("delivery_epic", "standing_stream")
    scopes = ("code_cards", "delivery_epics", "all")
    tag_modes = ("none", "security_or_milestone", "skeptic_required")

    results: list[tuple[str, str, str, bool, bool, str, bool, bool]] = []
    old_settings = os.environ.get("CNS_GLOBAL_SETTINGS_PATH")
    old_global_home = os.environ.get("CNS_GLOBAL_HOME")
    old_master_policy = os.environ.get("CNS_MASTER_POLICY_PATH")
    try:
        with tempfile.TemporaryDirectory(prefix="eos-lean-skeptic-") as tmp:
            root = Path(tmp)
            os.environ["CNS_GLOBAL_SETTINGS_PATH"] = str(root / "nonexistent-settings.json")
            os.environ["CNS_GLOBAL_HOME"] = str(root / "isolated-eos-home")
            os.environ.pop("CNS_MASTER_POLICY_PATH", None)

            (root / "cns").mkdir(parents=True, exist_ok=True)
            del_dir = root / "specs" / "EPIC_001_DEL"
            st_dir = root / "specs" / "STREAMS" / "ideas" / "EPIC_002_IDE"
            for ep_dir, eid, title in (
                (del_dir, "EPIC_001_DEL", "Delivery Probe"),
                (st_dir, "EPIC_002_IDE", "Standing Probe"),
            ):
                (ep_dir / "_cns" / "work").mkdir(parents=True, exist_ok=True)
                (ep_dir / "_cns" / "EPIC.md").write_text(
                    f"---\nid: {eid}\ntitle: {title}\nstatus: active\ncreated: 2026-12-10\nupdated: 2026-12-10\n---\n",
                    encoding="utf-8",
                )
                (ep_dir / "_cns" / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")
                (ep_dir / "_cns" / "STATE.md").write_text("# State\n", encoding="utf-8")

            del_ep = epic.Epic(del_dir)
            st_ep = epic.Epic(st_dir)

            for sp in stream_policies:
                cfg_yaml = (
                    "schema_version: 1\n"
                    "streams:\n"
                    "  - id: epics\n"
                    "    title: Epics\n"
                    "    kind: epics_dir\n"
                    "    path: specs\n"
                    "    private: false\n"
                    "  - id: ideas\n"
                    "    title: Ideas\n"
                    "    kind: epic_stream\n"
                    "    category: ideas\n"
                    "    path: specs/STREAMS/ideas\n"
                    "    private: false\n"
                    "stream_settings:\n"
                    f"  epics:\n    skeptic_policy: {sp}\n"
                    f"  ideas:\n    skeptic_policy: {sp}\n"
                )
                (root / "cns" / "cns_repo_config.yaml").write_text(cfg_yaml, encoding="utf-8")
                epic.clear_repo_config_cache()
                cns_config.clear_module_hook_cache()

                for sk in stream_kinds:
                    ep_obj = del_ep if sk == "delivery_epic" else st_ep
                    for sc in scopes:
                        for global_auto in (False, True):
                            pol = {
                                "skeptic": {
                                    "auto_on_done": global_auto,
                                    "scope": sc,
                                    "require_different_model_family": False,
                                    "lock_even_for_human": False,
                                    "allow_mandated_orchestrator_override": False,
                                    "reopen_on_defect": True,
                                },
                                "upstream_locked_true": [],
                            }
                            for ct in (False, True):
                                owns = ["src/app.py"] if ct else []
                                for tag_mode in tag_modes:
                                    tags = (
                                        []
                                        if tag_mode == "none"
                                        else (["security"] if tag_mode == "security_or_milestone" else ["skeptic-required"])
                                    )
                                    for is_ledger in (False, True):
                                        cid = "IDE-01" if is_ledger else "S1-01"
                                        stage = "IDE" if is_ledger else "S1"
                                        card_p = ep_obj.work / f"{cid}.md"
                                        card_p.write_text(
                                            "---\n"
                                            f"id: {cid}\n"
                                            "title: Probe card\n"
                                            f"stage: {stage}\n"
                                            "lane: core\n"
                                            "status: todo\n"
                                            f"owns_paths: {owns!r}\n"
                                            f"tags: {tags!r}\n"
                                            "created: 2026-12-10\n"
                                            "updated: 2026-12-10\n"
                                            "---\n\n## Scope\nProbe.\n",
                                            encoding="utf-8",
                                        )
                                        card_obj = epic.parse_card(card_p)
                                        res = cns_orchestrator.effective_skeptic_policy(
                                            root,
                                            epic=ep_obj,
                                            card=card_obj,
                                            policy=pol,
                                            check_git_diff=False,
                                        )
                                        results.append(
                                            (
                                                sp,
                                                sk,
                                                sc,
                                                global_auto,
                                                ct,
                                                tag_mode,
                                                is_ledger,
                                                bool(res["effective_auto_on_done"]),
                                            )
                                        )
    finally:
        epic.clear_repo_config_cache()
        cns_config.clear_module_hook_cache()
        if old_settings is None:
            os.environ.pop("CNS_GLOBAL_SETTINGS_PATH", None)
        else:
            os.environ["CNS_GLOBAL_SETTINGS_PATH"] = old_settings
        if old_global_home is None:
            os.environ.pop("CNS_GLOBAL_HOME", None)
        else:
            os.environ["CNS_GLOBAL_HOME"] = old_global_home
        if old_master_policy is None:
            os.environ.pop("CNS_MASTER_POLICY_PATH", None)
        else:
            os.environ["CNS_MASTER_POLICY_PATH"] = old_master_policy
    return results


def render_skeptic_done_gate_matrix_lean() -> str:
    """Export live ``cns_orchestrator.evaluate_skeptic_done_gate`` (32 legacy + 1536 v1.9.4 states)
    and ``cns_orchestrator.effective_skeptic_policy`` (576 stream-applicability states)."""
    decisions = cns_orchestrator.VALID_SKEPTIC_DONE_DECISIONS
    decisions_v194 = cns_orchestrator.SKEPTIC_DONE_GATE_DECISIONS_V194
    actor_kinds = cns_orchestrator.VALID_SKEPTIC_OVERRIDE_ACTOR_KINDS

    arms: list[str] = []
    for auto_on_done in (False, True):
        for upstream_locked in (False, True):
            for skip_req in (False, True):
                for has_defects in (False, True):
                    for reopen_cfg in (False, True):
                        dec = cns_orchestrator.evaluate_skeptic_done_gate(
                            auto_on_done, upstream_locked, skip_req, has_defects, reopen_cfg
                        )
                        arms.append(
                            f"  | {_lean_bool(auto_on_done)}, {_lean_bool(upstream_locked)}, "
                            f"{_lean_bool(skip_req)}, {_lean_bool(has_defects)}, {_lean_bool(reopen_cfg)} "
                            f"=> SkepticDoneDecision.{dec}"
                        )

    stream_rows = _probe_skeptic_stream_applicability()
    stream_arms: list[str] = [
        f"  | StreamSkepticPolicy.{sp}, StreamKind.{sk}, SkepticScope.{sc}, "
        f"{_lean_bool(ga)}, {_lean_bool(ct)}, EscalationTag.{tm}, {_lean_bool(il)} => {_lean_bool(eff)}"
        for sp, sk, sc, ga, ct, tm, il, eff in stream_rows
    ]

    stream_helpers: list[str] = []
    stream_dispatch: list[str] = []
    for sp in ("inherit", "require", "skip_non_code", "skip"):
        for sk in ("delivery_epic", "standing_stream"):
            lname = f"stream_table_eq_model_{sp}_{sk}"
            stream_helpers.extend(
                [
                    f"private theorem {lname} (sc : SkepticScope) (ga ct : Bool) (tag : EscalationTag) (il : Bool) :",
                    f"    evaluateSkepticStreamAutoOnDone StreamSkepticPolicy.{sp} StreamKind.{sk} sc ga ct tag il =",
                    f"      evalSkepticStreamModel StreamSkepticPolicy.{sp} StreamKind.{sk} sc ga ct tag il := by",
                    "  cases sc <;> cases ga <;> cases ct <;> cases tag <;> cases il <;> rfl",
                    "",
                ]
            )
            stream_dispatch.append(
                f"  · exact {lname} sc ga ct tag il"
            )

    v194_subtables: list[str] = []
    v194_helpers: list[str] = []
    v194_dispatch: list[str] = []
    for ak in actor_kinds:
        for skip_req in (False, True):
            skip_lbl = "skip" if skip_req else "exec"
            tname = f"evalSkepticV194Table_{ak}_{skip_lbl}"
            sub_arms: list[str] = []
            for auto_on_done in (False, True):
                for upstream_locked in (False, True):
                    for has_defects in (False, True):
                        for reopen_cfg in (False, True):
                            for has_reason in (False, True):
                                for lock_human in (False, True):
                                    for mand_ok in (False, True):
                                        for ov_exp in (False, True):
                                            dec = cns_orchestrator.evaluate_skeptic_done_gate(
                                                auto_on_done,
                                                upstream_locked,
                                                skip_req,
                                                has_defects,
                                                reopen_cfg,
                                                actor_kind=ak,
                                                has_override_reason=has_reason,
                                                lock_even_for_human=lock_human,
                                                mandated_orch_ok=mand_ok,
                                                override_explicit=ov_exp,
                                            )
                                            if dec not in decisions_v194:
                                                raise RuntimeError(
                                                    f"Unexpected v1.9.4 Skeptic done decision {dec!r}"
                                                )
                                            sub_arms.append(
                                                f"  | {_lean_bool(auto_on_done)}, {_lean_bool(upstream_locked)}, "
                                                f"{_lean_bool(has_defects)}, {_lean_bool(reopen_cfg)}, "
                                                f"{_lean_bool(has_reason)}, {_lean_bool(lock_human)}, "
                                                f"{_lean_bool(mand_ok)}, {_lean_bool(ov_exp)} => "
                                                f"SkepticDoneDecisionV194.{dec}"
                                            )
            v194_subtables.extend(
                [
                    f"def {tname} : Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → SkepticDoneDecisionV194",
                    *sub_arms,
                    "",
                ]
            )
            for auto_b in ("false", "true"):
                for lock_b in ("false", "true"):
                    lname = f"table_v194_eq_model_{ak}_{skip_lbl}_{auto_b}_{lock_b}"
                    v194_helpers.extend(
                        [
                            f"private theorem {lname} (ul hd ro hasR mandOk ovExp : Bool) :",
                            f"    {tname} {auto_b} ul hd ro hasR {lock_b} mandOk ovExp =",
                            f"      evalSkepticDoneV194Model SkepticOverrideActorKind.{ak} {auto_b} ul {_lean_bool(skip_req)} hd ro hasR {lock_b} mandOk ovExp := by",
                            "  cases ul <;> cases hd <;> cases ro <;> cases hasR <;> cases mandOk <;> cases ovExp <;> rfl",
                            "",
                        ]
                    )
                    v194_dispatch.append(f"  · exact {lname} ul hd ro hasR mandOk ovExp")

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_orchestrator.py",
        "-/",
        "",
        "namespace CnsFormal.SkepticDoneGateMatrix",
        "",
        "inductive SkepticDoneDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Skeptic QA / anti-fake-done gate decision table exported directly from",
        "    `cns_orchestrator.evaluate_skeptic_done_gate` (all 32 finite states). -/",
        "def evaluateSkepticDoneGate : Bool → Bool → Bool → Bool → Bool → SkepticDoneDecision",
        *arms,
        "",
        "/-- When `auto_on_done = false`, the gate always returns `bypass_disabled`. -/",
        "theorem disabled_bypasses (ul sk hd ro : Bool) :",
        "    evaluateSkepticDoneGate false ul sk hd ro = SkepticDoneDecision.bypass_disabled := by",
        "  cases ul <;> cases sk <;> cases hd <;> cases ro <;> decide",
        "",
        "/-- When Master/Parent Policy locks `auto_on_done`, `--skip-skeptic` is ALWAYS refused fail-closed with reopen. -/",
        "theorem upstream_locked_blocks_skip (hd ro : Bool) :",
        "    evaluateSkepticDoneGate true true true hd ro = SkepticDoneDecision.deny_skip_locked_reopen := by",
        "  cases hd <;> cases ro <;> decide",
        "",
        "/-- Repo-level `--skip-skeptic` is always explicitly audited (`allow_audited_skip`), never silent `pass_clean`. -/",
        "theorem repo_optin_skip_always_audited (hd ro : Bool) :",
        "    evaluateSkepticDoneGate true false true hd ro = SkepticDoneDecision.allow_audited_skip := by",
        "  cases hd <;> cases ro <;> decide",
        "",
        "/-- When defects are found and `reopen_on_defect = true`, the card is ALWAYS reopened. -/",
        "theorem defects_with_reopen_always_reopen (ul : Bool) :",
        "    evaluateSkepticDoneGate true ul false true true = SkepticDoneDecision.reopen_on_defect := by",
        "  cases ul <;> decide",
        "",
        "/-- Defects never pass clean when Skeptic QA runs unskipped. -/",
        "theorem defects_never_pass_clean (ul ro : Bool) :",
        "    evaluateSkepticDoneGate true ul false true ro ≠ SkepticDoneDecision.pass_clean := by",
        "  cases ul <;> cases ro <;> decide",
        "",
        "/-- `pass_clean` occurs if and only if `auto_on_done = true`, `skip_requested = false`, and `has_defects = false`. -/",
        "theorem pass_clean_iff_enabled_unskipped_defect_free (a ul sk hd ro : Bool) :",
        "    evaluateSkepticDoneGate a ul sk hd ro = SkepticDoneDecision.pass_clean ↔",
        "    (a = true ∧ sk = false ∧ hd = false) := by",
        "  cases a <;> cases ul <;> cases sk <;> cases hd <;> cases ro <;> decide",
        "",
        "-- ---------------------------------------------------------------------------",
        "-- v1.9.4 Stream-Scoped Skeptic Applicability & Non-Overridable Code Guard",
        "-- ---------------------------------------------------------------------------",
        "",
        "inductive StreamSkepticPolicy where",
        "  | inherit",
        "  | require",
        "  | skip_non_code",
        "  | skip",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive StreamKind where",
        "  | delivery_epic",
        "  | standing_stream",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive SkepticScope where",
        "  | code_cards",
        "  | delivery_epics",
        "  | all",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive EscalationTag where",
        "  | none",
        "  | security_or_milestone",
        "  | skeptic_required",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalSkepticStreamModel",
        "    (sp : StreamSkepticPolicy) (sk : StreamKind) (sc : SkepticScope)",
        "    (globalAutoOnDone codeTouching : Bool) (tag : EscalationTag) (isLedger : Bool) : Bool :=",
        "  if sp == StreamSkepticPolicy.require then true",
        "  else if tag == EscalationTag.skeptic_required then true",
        "  else if !globalAutoOnDone then false",
        "  else if codeTouching || (tag != EscalationTag.none) then true",
        "  else match sc with",
        "  | SkepticScope.all => true",
        "  | SkepticScope.code_cards => false",
        "  | SkepticScope.delivery_epics =>",
        "    match sk with",
        "    | StreamKind.delivery_epic => true",
        "    | StreamKind.standing_stream =>",
        "      if sp == StreamSkepticPolicy.skip_non_code || sp == StreamSkepticPolicy.skip then false",
        "      else !isLedger",
        "",
        "/-- 576-state Stream-Scoped Skeptic applicability table exported directly from",
        "    `cns_orchestrator.effective_skeptic_policy`. -/",
        "def evaluateSkepticStreamAutoOnDone :",
        "    StreamSkepticPolicy → StreamKind → SkepticScope → Bool → Bool → EscalationTag → Bool → Bool",
        *stream_arms,
        "",
        *stream_helpers,
        "theorem stream_table_matches_model",
        "    (sp : StreamSkepticPolicy) (sk : StreamKind) (sc : SkepticScope)",
        "    (ga ct : Bool) (tag : EscalationTag) (il : Bool) :",
        "    evaluateSkepticStreamAutoOnDone sp sk sc ga ct tag il =",
        "      evalSkepticStreamModel sp sk sc ga ct tag il := by",
        "  cases sp <;> cases sk",
        *stream_dispatch,
        "",
        "/-- Non-overridable code-touching guard: when global Skeptic is active, code-touching cards",
        "    are NEVER stream-exempt regardless of stream_policy, stream_kind, scope, or ledger stage. -/",
        "theorem code_touching_never_stream_exempt",
        "    (sp : StreamSkepticPolicy) (sk : StreamKind) (sc : SkepticScope) (tag : EscalationTag) (il : Bool) :",
        "    evaluateSkepticStreamAutoOnDone sp sk sc true true tag il = true := by",
        "  rw [stream_table_matches_model]",
        "  cases sp <;> cases sk <;> cases sc <;> cases tag <;> cases il <;> decide",
        "",
        "/-- Under `delivery_epics` or `all` scope, `delivery_epic` streams are never stream- or ledger-exempt. -/",
        "theorem delivery_epic_under_delivery_scope_never_stream_exempt",
        "    (sp : StreamSkepticPolicy) (sc : SkepticScope) (ct : Bool) (tag : EscalationTag) (il : Bool) :",
        "    sc ≠ SkepticScope.code_cards →",
        "    evaluateSkepticStreamAutoOnDone sp StreamKind.delivery_epic sc true ct tag il = true := by",
        "  rw [stream_table_matches_model]",
        "  cases sp <;> cases sc <;> cases ct <;> cases tag <;> cases il <;> decide",
        "",
        "/-- Escalation tag `skeptic-required` enables Skeptic QA unconditionally. -/",
        "theorem skeptic_required_tag_always_enables",
        "    (sp : StreamSkepticPolicy) (sk : StreamKind) (sc : SkepticScope) (ga ct il : Bool) :",
        "    evaluateSkepticStreamAutoOnDone sp sk sc ga ct EscalationTag.skeptic_required il = true := by",
        "  rw [stream_table_matches_model]",
        "  cases sp <;> cases sk <;> cases sc <;> cases ga <;> cases ct <;> cases il <;> decide",
        "",
        "-- ---------------------------------------------------------------------------",
        "-- v1.9.4 3-Tier Pre-Mutation Override Gate (1536 states)",
        "-- ---------------------------------------------------------------------------",
        "",
        "inductive SkepticOverrideActorKind where",
        *[f"  | {ak}" for ak in actor_kinds],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive SkepticDoneDecisionV194 where",
        *[f"  | {d}" for d in decisions_v194],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalSkepticDoneV194Model",
        "    (ak : SkepticOverrideActorKind)",
        "    (autoOnDone upstreamLocked skipRequested hasDefects reopenOnDefect hasReason lockHuman mandOk ovExp : Bool) :",
        "    SkepticDoneDecisionV194 :=",
        "  if !autoOnDone then SkepticDoneDecisionV194.bypass_disabled",
        "  else if skipRequested then",
        "    match ak with",
        "    | SkepticOverrideActorKind.worker_or_mcp => SkepticDoneDecisionV194.deny_override_unauthorized",
        "    | SkepticOverrideActorKind.mandated_orchestrator =>",
        "      if lockHuman then SkepticDoneDecisionV194.deny_override_locked_for_human",
        "      else if !hasReason then SkepticDoneDecisionV194.deny_override_missing_reason",
        "      else if mandOk then SkepticDoneDecisionV194.allow_mandated_orchestrator_override",
        "      else SkepticDoneDecisionV194.deny_override_unauthorized",
        "    | SkepticOverrideActorKind.human =>",
        "      if lockHuman then SkepticDoneDecisionV194.deny_override_locked_for_human",
        "      else if hasReason then SkepticDoneDecisionV194.allow_human_override",
        "      else if ovExp then SkepticDoneDecisionV194.deny_override_missing_reason",
        "      else if upstreamLocked then SkepticDoneDecisionV194.deny_skip_locked_reopen",
        "      else SkepticDoneDecisionV194.allow_audited_skip",
        "  else if !hasDefects then SkepticDoneDecisionV194.pass_clean",
        "  else if reopenOnDefect then SkepticDoneDecisionV194.reopen_on_defect",
        "  else SkepticDoneDecisionV194.warn_only",
        "",
        "/-- 1536-state v1.9.4 Skeptic Done / 3-Tier Override gate exported directly from",
        "    `cns_orchestrator.evaluate_skeptic_done_gate` (factored into 6 x 256-state tables). -/",
        *v194_subtables,
        "def evaluateSkepticDoneGateV194",
        "    (ak : SkepticOverrideActorKind)",
        "    (a ul sk hd ro hasR lockH mandOk ovExp : Bool) : SkepticDoneDecisionV194 :=",
        "  match ak, sk with",
        *[
            f"  | SkepticOverrideActorKind.{ak}, {_lean_bool(skip_req)} => "
            f"evalSkepticV194Table_{ak}_{'skip' if skip_req else 'exec'} a ul hd ro hasR lockH mandOk ovExp"
            for ak in actor_kinds
            for skip_req in (False, True)
        ],
        "",
        *v194_helpers,
        "theorem table_v194_matches_model",
        "    (ak : SkepticOverrideActorKind)",
        "    (a ul sk hd ro hasR lockH mandOk ovExp : Bool) :",
        "    evaluateSkepticDoneGateV194 ak a ul sk hd ro hasR lockH mandOk ovExp =",
        "      evalSkepticDoneV194Model ak a ul sk hd ro hasR lockH mandOk ovExp := by",
        "  cases ak <;> cases sk <;> cases a <;> cases lockH",
        *v194_dispatch,
        "",
        "/-- Tier 3: Workers and MCP clients NEVER override or skip Skeptic QA. -/",
        "theorem worker_or_mcp_never_overrides",
        "    (a ul sk hd ro hasR lockH mandOk ovExp : Bool) :",
        "    evaluateSkepticDoneGateV194 SkepticOverrideActorKind.worker_or_mcp a ul sk hd ro hasR lockH mandOk ovExp ≠ SkepticDoneDecisionV194.allow_human_override ∧",
        "    evaluateSkepticDoneGateV194 SkepticOverrideActorKind.worker_or_mcp a ul sk hd ro hasR lockH mandOk ovExp ≠ SkepticDoneDecisionV194.allow_mandated_orchestrator_override ∧",
        "    evaluateSkepticDoneGateV194 SkepticOverrideActorKind.worker_or_mcp a ul sk hd ro hasR lockH mandOk ovExp ≠ SkepticDoneDecisionV194.allow_audited_skip := by",
        "  rw [table_v194_matches_model]",
        "  cases a <;> cases sk <;> cases hd <;> cases ro <;> simp [evalSkepticDoneV194Model]",
        "",
        "/-- Tier 2: Mandated orchestrators are DENIED by default (`mandated_orch_ok = false`). -/",
        "theorem mandated_orchestrator_denied_by_default",
        "    (a ul sk hd ro hasR lockH ovExp : Bool) :",
        "    evaluateSkepticDoneGateV194 SkepticOverrideActorKind.mandated_orchestrator a ul sk hd ro hasR lockH false ovExp ≠ SkepticDoneDecisionV194.allow_mandated_orchestrator_override ∧",
        "    evaluateSkepticDoneGateV194 SkepticOverrideActorKind.mandated_orchestrator a ul sk hd ro hasR lockH false ovExp ≠ SkepticDoneDecisionV194.allow_human_override ∧",
        "    evaluateSkepticDoneGateV194 SkepticOverrideActorKind.mandated_orchestrator a ul sk hd ro hasR lockH false ovExp ≠ SkepticDoneDecisionV194.allow_audited_skip := by",
        "  rw [table_v194_matches_model]",
        "  cases a <;> cases sk <;> cases lockH <;> cases hasR <;> cases hd <;> cases ro <;> simp [evalSkepticDoneV194Model]",
        "",
        "/-- When Master/Parent Policy locks `auto_on_done`, non-human agents without all 4 mechanical proofs",
        "    cannot skip or override Skeptic QA. -/",
        "theorem upstream_locked_blocks_agent_override",
        "    (ak : SkepticOverrideActorKind) (hd ro hasR lockH ovExp : Bool) :",
        "    ak ≠ SkepticOverrideActorKind.human →",
        "    evaluateSkepticDoneGateV194 ak true true true hd ro hasR lockH false ovExp ≠ SkepticDoneDecisionV194.allow_human_override ∧",
        "    evaluateSkepticDoneGateV194 ak true true true hd ro hasR lockH false ovExp ≠ SkepticDoneDecisionV194.allow_mandated_orchestrator_override ∧",
        "    evaluateSkepticDoneGateV194 ak true true true hd ro hasR lockH false ovExp ≠ SkepticDoneDecisionV194.allow_audited_skip := by",
        "  rw [table_v194_matches_model]",
        "  cases ak <;> cases lockH <;> cases hasR <;> simp [evalSkepticDoneV194Model]",
        "",
        "/-- When `lock_even_for_human = true`, NO actor (human or mandated orchestrator) can override Skeptic QA. -/",
        "theorem lock_even_for_human_blocks_all_overrides",
        "    (ak : SkepticOverrideActorKind) (ul hd ro hasR mandOk ovExp : Bool) :",
        "    evaluateSkepticDoneGateV194 ak true ul true hd ro hasR true mandOk ovExp ≠ SkepticDoneDecisionV194.allow_human_override ∧",
        "    evaluateSkepticDoneGateV194 ak true ul true hd ro hasR true mandOk ovExp ≠ SkepticDoneDecisionV194.allow_mandated_orchestrator_override ∧",
        "    evaluateSkepticDoneGateV194 ak true ul true hd ro hasR true mandOk ovExp ≠ SkepticDoneDecisionV194.allow_audited_skip := by",
        "  rw [table_v194_matches_model]",
        "  cases ak <;> simp [evalSkepticDoneV194Model]",
        "",
        "/-- Defects never pass clean on the v1.9.4 gate when Skeptic QA runs unskipped. -/",
        "theorem defects_never_pass_clean_v194",
        "    (ak : SkepticOverrideActorKind) (ul ro hasR lockH mandOk ovExp : Bool) :",
        "    evaluateSkepticDoneGateV194 ak true ul false true ro hasR lockH mandOk ovExp ≠ SkepticDoneDecisionV194.pass_clean := by",
        "  rw [table_v194_matches_model]",
        "  cases ro <;> simp [evalSkepticDoneV194Model]",
        "",
        "/-- Exhaustive coverage: every v1.9.4 state maps to one of the 11 `SkepticDoneDecisionV194` constructors. -/",
        "theorem gate_v194_exhaustive_coverage",
        "    (ak : SkepticOverrideActorKind) (a ul sk hd ro hasR lockH mandOk ovExp : Bool) :",
        *[
            f"    evaluateSkepticDoneGateV194 ak a ul sk hd ro hasR lockH mandOk ovExp = SkepticDoneDecisionV194.{d}"
            + (" ∨" if i < len(decisions_v194) - 1 else " := by")
            for i, d in enumerate(decisions_v194)
        ],
        "  cases evaluateSkepticDoneGateV194 ak a ul sk hd ro hasR lockH mandOk ovExp <;> decide",
        "",
        "end CnsFormal.SkepticDoneGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_tracker_import_gate_matrix_lean() -> str:
    """Export live ``modules.trackers.bridge.evaluate_tracker_import_gate`` across all 64 finite states."""
    decisions = trackers_bridge.TRACKER_GATE_VERDICTS

    arms: list[str] = []
    for pv in (False, True):
        for over in (False, True):
            for pii in (False, True):
                for priv in (False, True):
                    for ap in (False, True):
                        for mu in (False, True):
                            dec = trackers_bridge.evaluate_tracker_import_gate(
                                pv, over, pii, priv, ap, mu
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected tracker import gate decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(pv)}, {_lean_bool(over)}, {_lean_bool(pii)}, "
                                f"{_lean_bool(priv)}, {_lean_bool(ap)}, {_lean_bool(mu)} => TrackerImportDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: modules/trackers/bridge.py",
        "-/",
        "",
        "namespace CnsFormal.TrackerImportGateMatrix",
        "",
        "inductive TrackerImportDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Tracker & CRM import gate decision table exported directly from",
        "    `modules.trackers.bridge.evaluate_tracker_import_gate` (all 64 finite states). -/",
        "def evaluateTrackerImportGate : Bool → Bool → Bool → Bool → Bool → Bool → TrackerImportDecision",
        *arms,
        "",
        "/-- Invalid tracker providers ALWAYS deny with `deny_invalid_provider`. -/",
        "theorem invalid_provider_always_denies (over pii priv ap mu : Bool) :",
        "    evaluateTrackerImportGate false over pii priv ap mu = TrackerImportDecision.deny_invalid_provider := by",
        "  cases over <;> cases pii <;> cases priv <;> cases ap <;> cases mu <;> decide",
        "",
        "/-- Over-limit batches with a valid provider ALWAYS deny with `deny_over_limit`. -/",
        "theorem over_limit_when_provider_valid_always_denies (pii priv ap mu : Bool) :",
        "    evaluateTrackerImportGate true true pii priv ap mu = TrackerImportDecision.deny_over_limit := by",
        "  cases pii <;> cases priv <;> cases ap <;> cases mu <;> decide",
        "",
        "/-- Over-limit batches NEVER return `allow_quarantined`. -/",
        "theorem over_limit_never_allows (pv pii priv ap mu : Bool) :",
        "    evaluateTrackerImportGate pv true pii priv ap mu ≠ TrackerImportDecision.allow_quarantined := by",
        "  cases pv <;> cases pii <;> cases priv <;> cases ap <;> cases mu <;> decide",
        "",
        "/-- Unapproved or public-stream PII/secrets ALWAYS deny with `deny_pii_or_secret` when provider and batch cap pass. -/",
        "theorem unapproved_or_public_pii_always_denies (priv ap mu : Bool) :",
        "    (priv = false ∨ ap = false) →",
        "    evaluateTrackerImportGate true false true priv ap mu = TrackerImportDecision.deny_pii_or_secret := by",
        "  cases priv <;> cases ap <;> cases mu <;> decide",
        "",
        "/-- Unapproved or public-stream PII/secrets NEVER return `allow_quarantined`. -/",
        "theorem unapproved_or_public_pii_never_allows (pv over priv ap mu : Bool) :",
        "    (priv = false ∨ ap = false) →",
        "    evaluateTrackerImportGate pv over true priv ap mu ≠ TrackerImportDecision.allow_quarantined := by",
        "  cases pv <;> cases over <;> cases priv <;> cases ap <;> cases mu <;> decide",
        "",
        "/-- Valid clean imports always route to `allow_quarantined` (never unquarantined/auto-approved). -/",
        "theorem clean_valid_import_allows_quarantined (priv ap mu : Bool) :",
        "    evaluateTrackerImportGate true false false priv ap mu = TrackerImportDecision.allow_quarantined := by",
        "  cases priv <;> cases ap <;> cases mu <;> decide",
        "",
        "/-- Private gitignored streams with explicit `--allow-pii-private` route valid imports to `allow_quarantined`. -/",
        "theorem private_approved_pii_allows_quarantined (pii mu : Bool) :",
        "    evaluateTrackerImportGate true false pii true true mu = TrackerImportDecision.allow_quarantined := by",
        "  cases pii <;> cases mu <;> decide",
        "",
        "/-- `is_multi_user_unapproved = true` never bypasses guards or escalates beyond `allow_quarantined`. -/",
        "theorem multi_user_unapproved_preserves_quarantine_and_guards (pv over pii priv ap : Bool) :",
        "    evaluateTrackerImportGate pv over pii priv ap true =",
        "      evaluateTrackerImportGate pv over pii priv ap false := by",
        "  cases pv <;> cases over <;> cases pii <;> cases priv <;> cases ap <;> decide",
        "",
        "/-- `allow_quarantined` holds iff provider is valid, batch is within limit, and either no PII/secrets or private + explicitly approved. -/",
        "theorem allow_quarantined_iff (pv over pii priv ap mu : Bool) :",
        "    evaluateTrackerImportGate pv over pii priv ap mu = TrackerImportDecision.allow_quarantined ↔",
        "    (pv = true ∧ over = false ∧ (pii = false ∨ (priv = true ∧ ap = true))) := by",
        "  cases pv <;> cases over <;> cases pii <;> cases priv <;> cases ap <;> cases mu <;> decide",
        "",
        "end CnsFormal.TrackerImportGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_forked_session_gate_matrix_lean() -> str:
    """Export live ``epic.evaluate_forked_session_gate`` across all 64 finite states."""
    decisions = ("deny_other_agent", "deny_forked_session_collision", "allow")

    arms: list[str] = []
    for cha in (False, True):
        for am in (False, True):
            for cs in (False, True):
                for cls in (False, True):
                    for sm in (False, True):
                        for rec in (False, True):
                            dec = epic.evaluate_forked_session_gate(cha, am, cs, cls, sm, rec)
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected forked session gate decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(cha)}, {_lean_bool(am)}, {_lean_bool(cs)}, "
                                f"{_lean_bool(cls)}, {_lean_bool(sm)}, {_lean_bool(rec)} => ForkedSessionDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/epic.py",
        "-/",
        "",
        "namespace CnsFormal.ForkedSessionGateMatrix",
        "",
        "inductive ForkedSessionDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Conversation forking session-fencing gate decision table exported directly from",
        "    `epic.evaluate_forked_session_gate` (all 64 finite states). -/",
        "def evaluateForkedSessionGate : Bool → Bool → Bool → Bool → Bool → Bool → ForkedSessionDecision",
        *arms,
        "",
        "/-- Mismatched agent ALWAYS denies with `deny_other_agent` regardless of session or reclaim flags. -/",
        "theorem mismatched_agent_always_denies (cs cls sm rec : Bool) :",
        "    evaluateForkedSessionGate true false cs cls sm rec = ForkedSessionDecision.deny_other_agent := by",
        "  cases cs <;> cases cls <;> cases sm <;> cases rec <;> decide",
        "",
        "/-- Forked session collision (same agent, both sessions present, mismatched, non-reclaim) ALWAYS denies. -/",
        "theorem forked_session_collision_always_denies :",
        "    evaluateForkedSessionGate true true true true false false = ForkedSessionDecision.deny_forked_session_collision := by",
        "  decide",
        "",
        "/-- Matching session with matching agent ALWAYS allows. -/",
        "theorem matching_session_allows (cs cls rec : Bool) :",
        "    evaluateForkedSessionGate true true cs cls true rec = ForkedSessionDecision.allow := by",
        "  cases cs <;> cases cls <;> cases rec <;> decide",
        "",
        "/-- Explicit reclaim with matching agent ALWAYS allows regardless of session mismatch. -/",
        "theorem explicit_reclaim_with_matching_agent_allows (cs cls sm : Bool) :",
        "    evaluateForkedSessionGate true true cs cls sm true = ForkedSessionDecision.allow := by",
        "  cases cs <;> cases cls <;> cases sm <;> decide",
        "",
        "/-- Legacy backward compatibility: missing card or caller `session_id` allows when agent matches. -/",
        "theorem legacy_missing_session_allows (cs cls sm rec : Bool) :",
        "    (cs = false ∨ cls = false) →",
        "    evaluateForkedSessionGate true true cs cls sm rec = ForkedSessionDecision.allow := by",
        "  cases cs <;> cases cls <;> cases sm <;> cases rec <;> decide",
        "",
        "/-- Unclaimed cards (`card_has_agent = false`) ALWAYS allow. -/",
        "theorem unclaimed_card_always_allows (am cs cls sm rec : Bool) :",
        "    evaluateForkedSessionGate false am cs cls sm rec = ForkedSessionDecision.allow := by",
        "  cases am <;> cases cs <;> cases cls <;> cases sm <;> cases rec <;> decide",
        "",
        "/-- `deny_forked_session_collision` occurs iff card has matching agent, both sessions exist, sessions differ, and not explicit reclaim. -/",
        "theorem forked_session_collision_iff (cha am cs cls sm rec : Bool) :",
        "    evaluateForkedSessionGate cha am cs cls sm rec = ForkedSessionDecision.deny_forked_session_collision ↔",
        "    (cha = true ∧ am = true ∧ cs = true ∧ cls = true ∧ sm = false ∧ rec = false) := by",
        "  cases cha <;> cases am <;> cases cs <;> cases cls <;> cases sm <;> cases rec <;> decide",
        "",
        "end CnsFormal.ForkedSessionGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_retry_loop_stall_gate_matrix_lean() -> str:
    """Export live ``epic.evaluate_retry_loop_stall_gate`` across all 16 finite states."""
    decisions = ("no_retry_loop", "stalled_retry_loop_todo", "stalled_retry_loop_block")

    arms: list[str] = []
    for en in (False, True):
        for det in (False, True):
            for dirty in (False, True):
                for db in (False, True):
                    dec = epic.evaluate_retry_loop_stall_gate(en, det, dirty, db)
                    if dec not in decisions:
                        raise RuntimeError(f"Unexpected retry-loop stall gate decision {dec!r}")
                    arms.append(
                        f"  | {_lean_bool(en)}, {_lean_bool(det)}, {_lean_bool(dirty)}, "
                        f"{_lean_bool(db)} => RetryLoopStallDecision.{dec}"
                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/epic.py",
        "-/",
        "",
        "namespace CnsFormal.RetryLoopStallGateMatrix",
        "",
        "inductive RetryLoopStallDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Transcript retry-loop stall gate decision table exported directly from",
        "    `epic.evaluate_retry_loop_stall_gate` (all 16 finite states). -/",
        "def evaluateRetryLoopStallGate : Bool → Bool → Bool → Bool → RetryLoopStallDecision",
        *arms,
        "",
        "/-- Disabled threshold (`threshold_enabled = false`) ALWAYS returns `no_retry_loop`. -/",
        "theorem disabled_threshold_returns_no_retry_loop (det dirty db : Bool) :",
        "    evaluateRetryLoopStallGate false det dirty db = RetryLoopStallDecision.no_retry_loop := by",
        "  cases det <;> cases dirty <;> cases db <;> decide",
        "",
        "/-- When no retry loop is detected, the gate ALWAYS returns `no_retry_loop`. -/",
        "theorem no_detected_loop_returns_no_retry_loop (en dirty db : Bool) :",
        "    evaluateRetryLoopStallGate en false dirty db = RetryLoopStallDecision.no_retry_loop := by",
        "  cases en <;> cases dirty <;> cases db <;> decide",
        "",
        "/-- Enabled threshold + detected retry loop + dirty blocking tree ALWAYS returns `stalled_retry_loop_block`. -/",
        "theorem enabled_detected_dirty_blocking_returns_block :",
        "    evaluateRetryLoopStallGate true true true true = RetryLoopStallDecision.stalled_retry_loop_block := by",
        "  decide",
        "",
        "/-- Enabled threshold + detected retry loop + clean or non-blocking dirty tree ALWAYS returns `stalled_retry_loop_todo`. -/",
        "theorem enabled_detected_clean_or_nonblocking_returns_todo (dirty db : Bool) :",
        "    (dirty = false ∨ db = false) →",
        "    evaluateRetryLoopStallGate true true dirty db = RetryLoopStallDecision.stalled_retry_loop_todo := by",
        "  cases dirty <;> cases db <;> decide",
        "",
        "/-- Stall classification triggers iff `threshold_enabled = true` and `retry_loop_detected = true`. -/",
        "theorem stalled_iff_enabled_and_detected (en det dirty db : Bool) :",
        "    evaluateRetryLoopStallGate en det dirty db ≠ RetryLoopStallDecision.no_retry_loop ↔",
        "    (en = true ∧ det = true) := by",
        "  cases en <;> cases det <;> cases dirty <;> cases db <;> decide",
        "",
        "end CnsFormal.RetryLoopStallGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_card_privacy_gate_matrix_lean() -> str:
    """Export live ``cns_privacy.evaluate_card_privacy_gate`` across all 32 finite states."""
    decisions = cns_privacy.PRIVACY_GATE_DECISIONS

    arms: list[str] = []
    for mp in (False, True):
        for ps in (False, True):
            for gi in (False, True):
                for st in (False, True):
                    for ar in (False, True):
                        dec = cns_privacy.evaluate_card_privacy_gate(mp, ps, gi, st, ar)
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected card privacy gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(mp)}, {_lean_bool(ps)}, {_lean_bool(gi)}, "
                            f"{_lean_bool(st)}, {_lean_bool(ar)} => CardPrivacyDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_privacy.py",
        "-/",
        "",
        "namespace CnsFormal.CardPrivacyGateMatrix",
        "",
        "inductive CardPrivacyDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Card privacy gate decision table exported directly from",
        "    `cns_privacy.evaluate_card_privacy_gate` (all 32 finite states). -/",
        "def evaluateCardPrivacyGate : Bool → Bool → Bool → Bool → Bool → CardPrivacyDecision",
        *arms,
        "",
        "/-- Staged or Git-tracked private files (`matchesPrivatePolicy` or `targetIsPrivateStream`)",
        "    ALWAYS return `block_private_staged_or_tracked`. -/",
        "theorem staged_or_tracked_private_always_blocks (mp ps gi ar : Bool) :",
        "    (mp = true ∨ ps = true) →",
        "    evaluateCardPrivacyGate mp ps gi true ar = CardPrivacyDecision.block_private_staged_or_tracked := by",
        "  cases mp <;> cases ps <;> cases gi <;> cases ar <;> decide",
        "",
        "/-- Private-policy cards targeting non-private streams NEVER return `allow_tracked` or `allow_private_gitignored`. -/",
        "theorem private_policy_in_non_private_stream_never_allowed (gi st ar : Bool) :",
        "    evaluateCardPrivacyGate true false gi st ar ≠ CardPrivacyDecision.allow_tracked ∧",
        "    evaluateCardPrivacyGate true false gi st ar ≠ CardPrivacyDecision.allow_private_gitignored := by",
        "  cases gi <;> cases st <;> cases ar <;> decide",
        "",
        "/-- Non-gitignored private streams NEVER return `allow_tracked` or `allow_private_gitignored`. -/",
        "theorem non_gitignored_private_stream_never_allowed (mp st ar : Bool) :",
        "    evaluateCardPrivacyGate mp true false st ar ≠ CardPrivacyDecision.allow_tracked ∧",
        "    evaluateCardPrivacyGate mp true false st ar ≠ CardPrivacyDecision.allow_private_gitignored := by",
        "  cases mp <;> cases st <;> cases ar <;> decide",
        "",
        "/-- `allow_tracked` holds iff `matchesPrivatePolicy = false` and `targetIsPrivateStream = false`. -/",
        "theorem allow_tracked_iff (mp ps gi st ar : Bool) :",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.allow_tracked ↔",
        "    (mp = false ∧ ps = false) := by",
        "  cases mp <;> cases ps <;> cases gi <;> cases st <;> cases ar <;> decide",
        "",
        "/-- `allow_private_gitignored` holds iff `targetIsPrivateStream = true`, `targetIsGitignored = true`, and `isStagedOrTracked = false`. -/",
        "theorem allow_private_gitignored_iff (mp ps gi st ar : Bool) :",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.allow_private_gitignored ↔",
        "    (ps = true ∧ gi = true ∧ st = false) := by",
        "  cases mp <;> cases ps <;> cases gi <;> cases st <;> cases ar <;> decide",
        "",
        "/-- `redirect_to_private_stream` holds iff `matchesPrivatePolicy = true`, `targetIsPrivateStream = false`, `isStagedOrTracked = false`, and `autoRedirectEnabled = true`. -/",
        "theorem redirect_to_private_stream_iff (mp ps gi st ar : Bool) :",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.redirect_to_private_stream ↔",
        "    (mp = true ∧ ps = false ∧ st = false ∧ ar = true) := by",
        "  cases mp <;> cases ps <;> cases gi <;> cases st <;> cases ar <;> decide",
        "",
        "/-- `block_private_in_tracked_path` holds iff `matchesPrivatePolicy = true`, `targetIsPrivateStream = false`, `isStagedOrTracked = false`, and `autoRedirectEnabled = false`. -/",
        "theorem block_private_in_tracked_path_iff (mp ps gi st ar : Bool) :",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.block_private_in_tracked_path ↔",
        "    (mp = true ∧ ps = false ∧ st = false ∧ ar = false) := by",
        "  cases mp <;> cases ps <;> cases gi <;> cases st <;> cases ar <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 6 `CardPrivacyDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (mp ps gi st ar : Bool) :",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.allow_tracked ∨",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.allow_private_gitignored ∨",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.redirect_to_private_stream ∨",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.block_private_in_tracked_path ∨",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.block_private_not_gitignored ∨",
        "    evaluateCardPrivacyGate mp ps gi st ar = CardPrivacyDecision.block_private_staged_or_tracked := by",
        "  cases mp <;> cases ps <;> cases gi <;> cases st <;> cases ar <;> decide",
        "",
        "end CnsFormal.CardPrivacyGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_dirty_diff_gate_matrix_lean() -> str:
    """Export live ``cns_diff.evaluate_dirty_diff_gate`` across all 32 finite states."""
    decisions = cns_diff.DIRTY_DIFF_GATE_DECISIONS

    arms: list[str] = []
    for pub in (False, True):
        for rem in (False, True):
            for wt_exists in (False, True):
                for in_boundary in (False, True):
                    for sens in (False, True):
                        dec = cns_diff.evaluate_dirty_diff_gate(
                            pub, rem, wt_exists, in_boundary, sens
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected dirty diff gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(pub)}, {_lean_bool(rem)}, {_lean_bool(wt_exists)}, "
                            f"{_lean_bool(in_boundary)}, {_lean_bool(sens)} => DirtyDiffDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_diff.py",
        "-/",
        "",
        "namespace CnsFormal.DirtyDiffGateMatrix",
        "",
        "inductive DirtyDiffDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Dirty worktree diff gate decision table exported directly from",
        "    `cns_diff.evaluate_dirty_diff_gate` (all 32 finite states). -/",
        "def evaluateDirtyDiffGate : Bool → Bool → Bool → Bool → Bool → DirtyDiffDecision",
        *arms,
        "",
        "/-- `isPublicExport = true` ALWAYS returns `deny_public_export` (never `allow_live_diff` or `redact_sensitive_file`). -/",
        "theorem public_export_always_denies (rem wtExists inBoundary sens : Bool) :",
        "    evaluateDirtyDiffGate true rem wtExists inBoundary sens = DirtyDiffDecision.deny_public_export ∧",
        "    evaluateDirtyDiffGate true rem wtExists inBoundary sens ≠ DirtyDiffDecision.allow_live_diff ∧",
        "    evaluateDirtyDiffGate true rem wtExists inBoundary sens ≠ DirtyDiffDecision.redact_sensitive_file := by",
        "  cases rem <;> cases wtExists <;> cases inBoundary <;> cases sens <;> decide",
        "",
        "/-- `isRemoteWorktree = true` NEVER returns `allow_live_diff`. -/",
        "theorem remote_worktree_never_allows_live_diff (pub wtExists inBoundary sens : Bool) :",
        "    evaluateDirtyDiffGate pub true wtExists inBoundary sens ≠ DirtyDiffDecision.allow_live_diff := by",
        "  cases pub <;> cases wtExists <;> cases inBoundary <;> cases sens <;> decide",
        "",
        "/-- `worktreeExists = false` NEVER returns `allow_live_diff`. -/",
        "theorem missing_worktree_never_allows_live_diff (pub rem inBoundary sens : Bool) :",
        "    evaluateDirtyDiffGate pub rem false inBoundary sens ≠ DirtyDiffDecision.allow_live_diff := by",
        "  cases pub <;> cases rem <;> cases inBoundary <;> cases sens <;> decide",
        "",
        "/-- `insideWorktreeBoundary = false` NEVER returns `allow_live_diff`. -/",
        "theorem outside_boundary_never_allows_live_diff (pub rem wtExists sens : Bool) :",
        "    evaluateDirtyDiffGate pub rem wtExists false sens ≠ DirtyDiffDecision.allow_live_diff := by",
        "  cases pub <;> cases rem <;> cases wtExists <;> cases sens <;> decide",
        "",
        "/-- `isSensitiveFile = true` NEVER returns `allow_live_diff`. -/",
        "theorem sensitive_file_never_allows_live_diff (pub rem wtExists inBoundary : Bool) :",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary true ≠ DirtyDiffDecision.allow_live_diff := by",
        "  cases pub <;> cases rem <;> cases wtExists <;> cases inBoundary <;> decide",
        "",
        "/-- `allow_live_diff` holds iff non-public, local, existing, inside boundary, and non-sensitive. -/",
        "theorem allow_live_diff_iff (pub rem wtExists inBoundary sens : Bool) :",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.allow_live_diff ↔",
        "    (pub = false ∧ rem = false ∧ wtExists = true ∧ inBoundary = true ∧ sens = false) := by",
        "  cases pub <;> cases rem <;> cases wtExists <;> cases inBoundary <;> cases sens <;> decide",
        "",
        "/-- `redact_sensitive_file` holds iff non-public, local, existing, inside boundary, and sensitive. -/",
        "theorem redact_sensitive_file_iff (pub rem wtExists inBoundary sens : Bool) :",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.redact_sensitive_file ↔",
        "    (pub = false ∧ rem = false ∧ wtExists = true ∧ inBoundary = true ∧ sens = true) := by",
        "  cases pub <;> cases rem <;> cases wtExists <;> cases inBoundary <;> cases sens <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 6 `DirtyDiffDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (pub rem wtExists inBoundary sens : Bool) :",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.deny_public_export ∨",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.unavailable_remote ∨",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.unavailable_missing ∨",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.deny_outside_worktree_boundary ∨",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.redact_sensitive_file ∨",
        "    evaluateDirtyDiffGate pub rem wtExists inBoundary sens = DirtyDiffDecision.allow_live_diff := by",
        "  cases pub <;> cases rem <;> cases wtExists <;> cases inBoundary <;> cases sens <;> decide",
        "",
        "end CnsFormal.DirtyDiffGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_backlog_promotion_gate_matrix_lean() -> str:
    """Export live ``cns_backlog.evaluate_backlog_promotion_gate`` across all 64 finite states."""
    verdicts = cns_backlog.BACKLOG_PROMOTION_GATE_VERDICTS

    arms: list[str] = []
    for src_open in (False, True):
        for has_moved in (False, True):
            for dest_promoted in (False, True):
                for dest_complete in (False, True):
                    for links_match in (False, True):
                        for wl_stale in (False, True):
                            dec = cns_backlog.evaluate_backlog_promotion_gate(
                                src_open,
                                has_moved,
                                dest_promoted,
                                dest_complete,
                                links_match,
                                wl_stale,
                            )
                            if dec not in verdicts:
                                raise RuntimeError(f"Unexpected backlog promotion gate verdict {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(src_open)}, {_lean_bool(has_moved)}, {_lean_bool(dest_promoted)}, "
                                f"{_lean_bool(dest_complete)}, {_lean_bool(links_match)}, {_lean_bool(wl_stale)} => "
                                f"BacklogPromotionVerdict.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_backlog.py",
        "-/",
        "",
        "namespace CnsFormal.BacklogPromotionGateMatrix",
        "",
        "inductive BacklogPromotionVerdict where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Cross-epic backlog promotion & reconciliation gate exported directly from",
        "    `cns_backlog.evaluate_backlog_promotion_gate` (all 64 finite states). -/",
        "def evaluateBacklogPromotionGate : Bool → Bool → Bool → Bool → Bool → Bool → BacklogPromotionVerdict",
        *arms,
        "",
        "/-- `destHasPromotedFrom = true` and `srcIsOpen = true` ALWAYS returns `error_unclosed_promoted_source` (never `ok`). -/",
        "theorem unclosed_promoted_source_always_errors (hasMoved destComplete linksMatch wlStale : Bool) :",
        "    evaluateBacklogPromotionGate true hasMoved true destComplete linksMatch wlStale =",
        "      BacklogPromotionVerdict.error_unclosed_promoted_source ∧",
        "    evaluateBacklogPromotionGate true hasMoved true destComplete linksMatch wlStale ≠",
        "      BacklogPromotionVerdict.ok := by",
        "  cases hasMoved <;> cases destComplete <;> cases linksMatch <;> cases wlStale <;> decide",
        "",
        "/-- Mismatched links (`(hasMovedTo ∨ destHasPromotedFrom) ∧ linksMatch = false`) NEVER return `ok`. -/",
        "theorem mismatched_promotion_link_never_ok (srcOpen hasMoved destPromoted destComplete wlStale : Bool) :",
        "    (hasMoved = true ∨ destPromoted = true) →",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete false wlStale ≠",
        "      BacklogPromotionVerdict.ok := by",
        "  cases srcOpen <;> cases hasMoved <;> cases destPromoted <;> cases destComplete <;> cases wlStale <;> decide",
        "",
        "/-- When source is closed and links mismatch, the verdict is strictly `error_mismatched_promotion_link`. -/",
        "theorem mismatched_promotion_link_errors_when_source_closed (hasMoved destPromoted destComplete wlStale : Bool) :",
        "    (hasMoved = true ∨ destPromoted = true) →",
        "    evaluateBacklogPromotionGate false hasMoved destPromoted destComplete false wlStale =",
        "      BacklogPromotionVerdict.error_mismatched_promotion_link := by",
        "  cases hasMoved <;> cases destPromoted <;> cases destComplete <;> cases wlStale <;> decide",
        "",
        "/-- `watchlistStale = true` NEVER returns `ok`. -/",
        "theorem stale_watchlist_never_ok (srcOpen hasMoved destPromoted destComplete linksMatch : Bool) :",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete linksMatch true ≠",
        "      BacklogPromotionVerdict.ok := by",
        "  cases srcOpen <;> cases hasMoved <;> cases destPromoted <;> cases destComplete <;> cases linksMatch <;> decide",
        "",
        "/-- When source is closed and links match, a stale watchlist returns `error_stale_watchlist_reference`. -/",
        "theorem stale_watchlist_errors_when_links_valid (hasMoved destPromoted destComplete : Bool) :",
        "    evaluateBacklogPromotionGate false hasMoved destPromoted destComplete true true =",
        "      BacklogPromotionVerdict.error_stale_watchlist_reference := by",
        "  cases hasMoved <;> cases destPromoted <;> cases destComplete <;> decide",
        "",
        "/-- Open source overlapping a complete destination epic (`srcIsOpen = true ∧ destEpicComplete = true`) NEVER returns `ok`. -/",
        "theorem open_source_shipped_epic_overlap_never_ok (hasMoved destPromoted linksMatch wlStale : Bool) :",
        "    evaluateBacklogPromotionGate true hasMoved destPromoted true linksMatch wlStale ≠",
        "      BacklogPromotionVerdict.ok := by",
        "  cases hasMoved <;> cases destPromoted <;> cases linksMatch <;> cases wlStale <;> decide",
        "",
        "/-- `ok` holds iff no unclosed promoted source, no mismatched link, no stale watchlist, and no open-source shipped-epic overlap exist. -/",
        "theorem ok_iff_all_invariants_satisfied (srcOpen hasMoved destPromoted destComplete linksMatch wlStale : Bool) :",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete linksMatch wlStale =",
        "      BacklogPromotionVerdict.ok ↔",
        "    ((destPromoted = false ∨ srcOpen = false) ∧",
        "     ((hasMoved = false ∧ destPromoted = false) ∨ linksMatch = true) ∧",
        "     wlStale = false ∧",
        "     (srcOpen = false ∨ destComplete = false)) := by",
        "  cases srcOpen <;> cases hasMoved <;> cases destPromoted <;> cases destComplete <;> cases linksMatch <;> cases wlStale <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 5 `BacklogPromotionVerdict` constructors. -/",
        "theorem gate_exhaustive_coverage (srcOpen hasMoved destPromoted destComplete linksMatch wlStale : Bool) :",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete linksMatch wlStale = BacklogPromotionVerdict.ok ∨",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete linksMatch wlStale = BacklogPromotionVerdict.error_unclosed_promoted_source ∨",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete linksMatch wlStale = BacklogPromotionVerdict.error_mismatched_promotion_link ∨",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete linksMatch wlStale = BacklogPromotionVerdict.error_stale_watchlist_reference ∨",
        "    evaluateBacklogPromotionGate srcOpen hasMoved destPromoted destComplete linksMatch wlStale = BacklogPromotionVerdict.warn_shipped_backlog_overlap := by",
        "  cases srcOpen <;> cases hasMoved <;> cases destPromoted <;> cases destComplete <;> cases linksMatch <;> cases wlStale <;> decide",
        "",
        "end CnsFormal.BacklogPromotionGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_cross_model_audit_gate_matrix_lean() -> str:
    """Export live ``cns_orchestrator.evaluate_cross_model_audit_gate`` across all 128 finite states."""
    verdicts = cns_orchestrator.CROSS_MODEL_AUDIT_GATE_VERDICTS

    arms: list[str] = []
    for rcm in (False, True):
        for ul in (False, True):
            for sk in (False, True):
                for hw in (False, True):
                    for ha in (False, True):
                        for sf in (False, True):
                            for ac in (False, True):
                                dec = cns_orchestrator.evaluate_cross_model_audit_gate(
                                    rcm, ul, sk, hw, ha, sf, ac
                                )
                                if dec not in verdicts:
                                    raise RuntimeError(f"Unexpected cross-model audit verdict {dec!r}")
                                arms.append(
                                    f"  | {_lean_bool(rcm)}, {_lean_bool(ul)}, {_lean_bool(sk)}, "
                                    f"{_lean_bool(hw)}, {_lean_bool(ha)}, {_lean_bool(sf)}, {_lean_bool(ac)} => "
                                    f"CrossModelAuditVerdict.{dec}"
                                )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_orchestrator.py",
        "-/",
        "",
        "namespace CnsFormal.CrossModelAuditGateMatrix",
        "",
        "inductive CrossModelAuditVerdict where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalCrossModelAuditModel (rcm ul sk hw ha sf ac : Bool) : CrossModelAuditVerdict :=",
        "  match rcm, sk, ul, hw, ha, ac, sf with",
        "  | false, _, _, _, _, _, _ => CrossModelAuditVerdict.bypass_disabled",
        "  | true, true, true, _, _, _, _ => CrossModelAuditVerdict.deny_skip_locked",
        "  | true, true, false, _, _, _, _ => CrossModelAuditVerdict.allow_audited_skip",
        "  | true, false, _, false, _, _, _ => CrossModelAuditVerdict.deny_missing_metadata",
        "  | true, false, _, _, false, _, _ => CrossModelAuditVerdict.deny_missing_metadata",
        "  | true, false, _, true, true, true, _ => CrossModelAuditVerdict.deny_attestation_conflict",
        "  | true, false, _, true, true, false, true => CrossModelAuditVerdict.deny_same_model_family",
        "  | true, false, _, true, true, false, false => CrossModelAuditVerdict.pass_cross_model",
        "",
        "/-- Cross-model Writer != Auditor gate decision table exported directly from",
        "    `cns_orchestrator.evaluate_cross_model_audit_gate` (all 128 finite states). -/",
        "def evaluateCrossModelAuditGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → CrossModelAuditVerdict",
        *arms,
        "",
        "private theorem table_eq_model_false (ul sk hw ha sf ac : Bool) :",
        "    evaluateCrossModelAuditGate false ul sk hw ha sf ac =",
        "      evalCrossModelAuditModel false ul sk hw ha sf ac := by",
        "  cases ul <;> cases sk <;> cases hw <;> cases ha <;> cases sf <;> cases ac <;> rfl",
        "",
        "private theorem table_eq_model_true (ul sk hw ha sf ac : Bool) :",
        "    evaluateCrossModelAuditGate true ul sk hw ha sf ac =",
        "      evalCrossModelAuditModel true ul sk hw ha sf ac := by",
        "  cases ul <;> cases sk <;> cases hw <;> cases ha <;> cases sf <;> cases ac <;> rfl",
        "",
        "/-- Exported 128-state table matches `evalCrossModelAuditModel` everywhere. -/",
        "theorem table_matches_model (rcm ul sk hw ha sf ac : Bool) :",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac =",
        "      evalCrossModelAuditModel rcm ul sk hw ha sf ac := by",
        "  cases rcm",
        "  · exact table_eq_model_false ul sk hw ha sf ac",
        "  · exact table_eq_model_true ul sk hw ha sf ac",
        "",
        "/-- When `require_cross_model = false`, the gate ALWAYS returns `bypass_disabled`. -/",
        "theorem disabled_bypasses (ul sk hw ha sf ac : Bool) :",
        "    evaluateCrossModelAuditGate false ul sk hw ha sf ac =",
        "      CrossModelAuditVerdict.bypass_disabled := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- When Master/Parent Policy locks `require_different_model_family`, `--skip-cross-model` is ALWAYS denied. -/",
        "theorem upstream_locked_blocks_skip (hw ha sf ac : Bool) :",
        "    evaluateCrossModelAuditGate true true true hw ha sf ac =",
        "      CrossModelAuditVerdict.deny_skip_locked := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Missing or unknown writer/auditor model family ALWAYS fails closed (`deny_missing_metadata`). -/",
        "theorem missing_metadata_fails_closed (ul hw ha sf ac : Bool) :",
        "    (hw = false ∨ ha = false) →",
        "    evaluateCrossModelAuditGate true ul false hw ha sf ac =",
        "      CrossModelAuditVerdict.deny_missing_metadata := by",
        "  rw [table_matches_model]",
        "  cases ul <;> cases hw <;> cases ha <;> cases sf <;> cases ac <;> decide",
        "",
        "/-- Attestation conflict between declared model family and single-vendor tool ALWAYS fails closed. -/",
        "theorem attestation_conflict_fails_closed (ul hw ha sf : Bool) :",
        "    evaluateCrossModelAuditGate true ul false hw ha sf true ≠ CrossModelAuditVerdict.pass_cross_model ∧",
        "    evaluateCrossModelAuditGate true ul false true true sf true =",
        "      CrossModelAuditVerdict.deny_attestation_conflict := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases ul <;> cases hw <;> cases ha <;> cases sf <;> decide",
        "",
        "/-- Matching writer and auditor model families ALWAYS fails closed and never passes. -/",
        "theorem same_family_always_denied (ul hw ha ac : Bool) :",
        "    evaluateCrossModelAuditGate true ul false hw ha true ac ≠ CrossModelAuditVerdict.pass_cross_model ∧",
        "    evaluateCrossModelAuditGate true ul false true true true false =",
        "      CrossModelAuditVerdict.deny_same_model_family := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases ul <;> cases hw <;> cases ha <;> cases ac <;> decide",
        "",
        "/-- `pass_cross_model` holds iff cross-model is required, unskipped, both families known, no attestation conflict, and families distinct. -/",
        "theorem pass_iff_distinct_known_consistent_unskipped (rcm ul sk hw ha sf ac : Bool) :",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.pass_cross_model ↔",
        "    (rcm = true ∧ sk = false ∧ hw = true ∧ ha = true ∧ sf = false ∧ ac = false) := by",
        "  rw [table_matches_model]",
        "  cases rcm <;> cases ul <;> cases sk <;> cases hw <;> cases ha <;> cases sf <;> cases ac <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `CrossModelAuditVerdict` constructors. -/",
        "theorem gate_exhaustive_coverage (rcm ul sk hw ha sf ac : Bool) :",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.bypass_disabled ∨",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.deny_skip_locked ∨",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.allow_audited_skip ∨",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.deny_missing_metadata ∨",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.deny_attestation_conflict ∨",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.deny_same_model_family ∨",
        "    evaluateCrossModelAuditGate rcm ul sk hw ha sf ac = CrossModelAuditVerdict.pass_cross_model := by",
        "  cases evaluateCrossModelAuditGate rcm ul sk hw ha sf ac <;> decide",
        "",
        "end CnsFormal.CrossModelAuditGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_pr_proof_gate_matrix_lean() -> str:
    """Export live ``cns_proof.evaluate_pr_proof_gate`` across all 256 finite states."""
    verdicts = cns_proof.PR_PROOF_GATE_VERDICTS

    arms: list[str] = []
    for hlc in (False, True):
        for acd in (False, True):
            for rvf in (False, True):
                for poo in (False, True):
                    for npc in (False, True):
                        for ss in (False, True):
                            for rcm in (False, True):
                                for cmd in (False, True):
                                    dec = cns_proof.evaluate_pr_proof_gate(
                                        hlc, acd, rvf, poo, npc, ss, rcm, cmd
                                    )
                                    if dec not in verdicts:
                                        raise RuntimeError(f"Unexpected PR proof gate verdict {dec!r}")
                                    arms.append(
                                        f"  | {_lean_bool(hlc)}, {_lean_bool(acd)}, {_lean_bool(rvf)}, "
                                        f"{_lean_bool(poo)}, {_lean_bool(npc)}, {_lean_bool(ss)}, "
                                        f"{_lean_bool(rcm)}, {_lean_bool(cmd)} => PrProofVerdict.{dec}"
                                    )

    helper_theorems: list[str] = []
    dispatch_lines: list[str] = []
    for hlc in (False, True):
        for acd in (False, True):
            b_hlc = _lean_bool(hlc)
            b_acd = _lean_bool(acd)
            nm = f"table_eq_model_{b_hlc}_{b_acd}"
            helper_theorems.extend(
                [
                    f"private theorem {nm} (rvf poo npc ss rcm cmd : Bool) :",
                    f"    evaluatePrProofGate {b_hlc} {b_acd} rvf poo npc ss rcm cmd =",
                    f"      evalPrProofModel {b_hlc} {b_acd} rvf poo npc ss rcm cmd := by",
                    "  cases rvf <;> cases poo <;> cases npc <;> cases ss <;> cases rcm <;> cases cmd <;> rfl",
                    "",
                ]
            )
            dispatch_lines.append(f"  · exact {nm} rvf poo npc ss rcm cmd")

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_proof.py",
        "-/",
        "",
        "namespace CnsFormal.PrProofGateMatrix",
        "",
        "inductive PrProofVerdict where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalPrProofModel (hlc acd rvf poo npc ss rcm cmd : Bool) : PrProofVerdict :=",
        "  match hlc, poo, acd, rvf, rcm, cmd, npc, ss with",
        "  | false, _, _, _, _, _, _, _ => PrProofVerdict.fail_no_linked_cards",
        "  | true, true, _, _, _, _, _, _ => PrProofVerdict.fail_protected_scope_creep",
        "  | true, false, false, _, _, _, _, _ => PrProofVerdict.fail_incomplete_cards",
        "  | true, false, true, false, _, _, _, _ => PrProofVerdict.fail_stale_or_invalid_evidence",
        "  | true, false, true, true, true, false, _, _ => PrProofVerdict.fail_cross_model_signoff",
        "  | true, false, true, true, _, _, true, true => PrProofVerdict.fail_scope_creep",
        "  | true, false, true, true, _, _, true, false => PrProofVerdict.pass_with_scope_warning",
        "  | true, false, true, true, _, _, false, _ => PrProofVerdict.pass_verified",
        "",
        "/-- SwarmCNS PR Proof Gate decision table exported directly from",
        "    `cns_proof.evaluate_pr_proof_gate` (all 256 finite states). -/",
        "def evaluatePrProofGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → PrProofVerdict",
        *arms,
        "",
        *helper_theorems,
        "/-- Exported 256-state table matches `evalPrProofModel` everywhere. -/",
        "theorem table_matches_model (hlc acd rvf poo npc ss rcm cmd : Bool) :",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd =",
        "      evalPrProofModel hlc acd rvf poo npc ss rcm cmd := by",
        "  cases hlc <;> cases acd",
        *dispatch_lines,
        "",
        "/-- Unlinked PRs (`has_linked_cards = false`) ALWAYS fail with `fail_no_linked_cards`. -/",
        "theorem no_linked_cards_fails (acd rvf poo npc ss rcm cmd : Bool) :",
        "    evaluatePrProofGate false acd rvf poo npc ss rcm cmd = PrProofVerdict.fail_no_linked_cards := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Protected-path edits outside card `owns_paths` ALWAYS fail (and return `fail_protected_scope_creep` when cards are linked). -/",
        "theorem protected_creep_always_fails (hlc acd rvf npc ss rcm cmd : Bool) :",
        "    evaluatePrProofGate hlc acd rvf true npc ss rcm cmd ≠ PrProofVerdict.pass_verified ∧",
        "    evaluatePrProofGate hlc acd rvf true npc ss rcm cmd ≠ PrProofVerdict.pass_with_scope_warning ∧",
        "    evaluatePrProofGate true acd rvf true npc ss rcm cmd = PrProofVerdict.fail_protected_scope_creep := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases hlc <;> cases acd <;> cases rvf <;> cases npc <;> cases ss <;> cases rcm <;> cases cmd <;> decide",
        "",
        "/-- Incomplete cards (`all_cards_done = false`) NEVER pass. -/",
        "theorem incomplete_cards_never_pass (hlc rvf poo npc ss rcm cmd : Bool) :",
        "    evaluatePrProofGate hlc false rvf poo npc ss rcm cmd ≠ PrProofVerdict.pass_verified ∧",
        "    evaluatePrProofGate hlc false rvf poo npc ss rcm cmd ≠ PrProofVerdict.pass_with_scope_warning := by",
        "  rw [table_matches_model]",
        "  cases hlc <;> cases rvf <;> cases poo <;> cases npc <;> cases ss <;> cases rcm <;> cases cmd <;> decide",
        "",
        "/-- Stale, missing, or invalid verification receipts (`receipts_valid_and_fresh = false`) NEVER pass. -/",
        "theorem stale_or_invalid_never_passes (hlc acd poo npc ss rcm cmd : Bool) :",
        "    evaluatePrProofGate hlc acd false poo npc ss rcm cmd ≠ PrProofVerdict.pass_verified ∧",
        "    evaluatePrProofGate hlc acd false poo npc ss rcm cmd ≠ PrProofVerdict.pass_with_scope_warning := by",
        "  rw [table_matches_model]",
        "  cases hlc <;> cases acd <;> cases poo <;> cases npc <;> cases ss <;> cases rcm <;> cases cmd <;> decide",
        "",
        "/-- When `require_cross_model = true` and `cross_model_distinct = false`, the gate NEVER passes. -/",
        "theorem missing_cross_model_never_passes (hlc acd rvf poo npc ss : Bool) :",
        "    evaluatePrProofGate hlc acd rvf poo npc ss true false ≠ PrProofVerdict.pass_verified ∧",
        "    evaluatePrProofGate hlc acd rvf poo npc ss true false ≠ PrProofVerdict.pass_with_scope_warning := by",
        "  rw [table_matches_model]",
        "  cases hlc <;> cases acd <;> cases rvf <;> cases poo <;> cases npc <;> cases ss <;> decide",
        "",
        "/-- Under `strict_scope = true`, any non-protected unowned edit (`non_protected_creep = true`) NEVER passes. -/",
        "theorem strict_scope_blocks_unowned (hlc acd rvf poo rcm cmd : Bool) :",
        "    evaluatePrProofGate hlc acd rvf poo true true rcm cmd ≠ PrProofVerdict.pass_verified ∧",
        "    evaluatePrProofGate hlc acd rvf poo true true rcm cmd ≠ PrProofVerdict.pass_with_scope_warning := by",
        "  rw [table_matches_model]",
        "  cases hlc <;> cases acd <;> cases rvf <;> cases poo <;> cases rcm <;> cases cmd <;> decide",
        "",
        "/-- `pass_verified` holds iff cards are linked, all done, receipts valid/fresh, zero protected or non-protected creep, and cross-model satisfied when required. -/",
        "theorem pass_verified_iff (hlc acd rvf poo npc ss rcm cmd : Bool) :",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.pass_verified ↔",
        "    (hlc = true ∧ acd = true ∧ rvf = true ∧ poo = false ∧ npc = false ∧ (rcm = false ∨ cmd = true)) := by",
        "  rw [table_matches_model]",
        "  cases hlc <;> cases acd <;> cases rvf <;> cases poo <;> cases npc <;> cases ss <;> cases rcm <;> cases cmd <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 8 `PrProofVerdict` constructors. -/",
        "theorem gate_exhaustive_coverage (hlc acd rvf poo npc ss rcm cmd : Bool) :",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.fail_no_linked_cards ∨",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.fail_protected_scope_creep ∨",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.fail_incomplete_cards ∨",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.fail_stale_or_invalid_evidence ∨",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.fail_cross_model_signoff ∨",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.fail_scope_creep ∨",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.pass_with_scope_warning ∨",
        "    evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd = PrProofVerdict.pass_verified := by",
        "  cases evaluatePrProofGate hlc acd rvf poo npc ss rcm cmd <;> decide",
        "",
        "end CnsFormal.PrProofGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_init_safety_gate_matrix_lean() -> str:
    """Export live ``cns_init.evaluate_init_target_gate`` across all 96 finite states."""
    marker_states = cns_init.VALID_INIT_MARKER_STATES
    init_modes = cns_init.VALID_INIT_MODES
    decisions = cns_init.VALID_INIT_GATE_DECISIONS

    arms: list[str] = []
    for is_git in (False, True):
        for is_sym in (False, True):
            for ms in marker_states:
                for is_tty in (False, True):
                    for mode in init_modes:
                        dec = cns_init.evaluate_init_target_gate(is_git, is_sym, ms, is_tty, mode)
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected init gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(is_git)}, {_lean_bool(is_sym)}, InitMarkerState.{ms}, "
                            f"{_lean_bool(is_tty)}, InitMode.{mode} => InitGateDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_init.py",
        "-/",
        "",
        "namespace CnsFormal.InitSafetyGateMatrix",
        "",
        "inductive InitMarkerState where",
        *[f"  | {ms}" for ms in marker_states],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive InitMode where",
        *[f"  | {m}" for m in init_modes],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive InitGateDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- `cns init` safety gate decision table exported directly from",
        "    `cns_init.evaluate_init_target_gate` (all 96 finite states). -/",
        "def evaluateInitTargetGate : Bool → Bool → InitMarkerState → Bool → InitMode → InitGateDecision",
        *arms,
        "",
        "/-- Symlink targets (`target_is_symlink = true`) ALWAYS refuse with `refuse_symlink` and NEVER return `allow_apply`. -/",
        "theorem symlink_always_refuses (isGit : Bool) (ms : InitMarkerState) (isTty : Bool) (mode : InitMode) :",
        "    evaluateInitTargetGate isGit true ms isTty mode = InitGateDecision.refuse_symlink ∧",
        "    evaluateInitTargetGate isGit true ms isTty mode ≠ InitGateDecision.allow_apply := by",
        "  cases isGit <;> cases ms <;> cases isTty <;> cases mode <;> decide",
        "",
        "/-- Malformed markers (`marker_state = malformed`) NEVER return `allow_apply`. -/",
        "theorem malformed_markers_never_allow_apply (isGit isSym isTty : Bool) (mode : InitMode) :",
        "    evaluateInitTargetGate isGit isSym InitMarkerState.malformed isTty mode ≠ InitGateDecision.allow_apply := by",
        "  cases isGit <;> cases isSym <;> cases isTty <;> cases mode <;> decide",
        "",
        "/-- Unflagged non-TTY interactive invocations (`is_tty = false`, `init_mode = interactive`) NEVER return `allow_apply`. -/",
        "theorem unflagged_non_tty_interactive_never_allows_apply (isGit isSym : Bool) (ms : InitMarkerState) :",
        "    evaluateInitTargetGate isGit isSym ms false InitMode.interactive ≠ InitGateDecision.allow_apply := by",
        "  cases isGit <;> cases isSym <;> cases ms <;> decide",
        "",
        "/-- `dry_run` mode NEVER mutates (`allow_apply`): it returns `dry_run_only` or an explicit refusal. -/",
        "theorem dry_run_never_mutates (isGit isSym : Bool) (ms : InitMarkerState) (isTty : Bool) :",
        "    evaluateInitTargetGate isGit isSym ms isTty InitMode.dry_run ≠ InitGateDecision.allow_apply ∧",
        "    (evaluateInitTargetGate isGit isSym ms isTty InitMode.dry_run = InitGateDecision.dry_run_only ∨",
        "     evaluateInitTargetGate isGit isSym ms isTty InitMode.dry_run = InitGateDecision.refuse_symlink ∨",
        "     evaluateInitTargetGate isGit isSym ms isTty InitMode.dry_run = InitGateDecision.refuse_malformed_markers) := by",
        "  cases isGit <;> cases isSym <;> cases ms <;> cases isTty <;> decide",
        "",
        "/-- Non-Git targets (`target_is_git = false`) NEVER return `allow_apply`. -/",
        "theorem non_git_target_never_allows_apply (isSym : Bool) (ms : InitMarkerState) (isTty : Bool) (mode : InitMode) :",
        "    evaluateInitTargetGate false isSym ms isTty mode ≠ InitGateDecision.allow_apply := by",
        "  cases isSym <;> cases ms <;> cases isTty <;> cases mode <;> decide",
        "",
        "/-- `allow_apply` holds iff target is a non-symlink Git repo, markers are not malformed, mode is not `dry_run`, and interactive mode has a TTY. -/",
        "theorem allow_apply_iff (isGit isSym : Bool) (ms : InitMarkerState) (isTty : Bool) (mode : InitMode) :",
        "    evaluateInitTargetGate isGit isSym ms isTty mode = InitGateDecision.allow_apply ↔",
        "    (isGit = true ∧ isSym = false ∧ ms ≠ InitMarkerState.malformed ∧ mode ≠ InitMode.dry_run ∧",
        "     (isTty = true ∨ mode ≠ InitMode.interactive)) := by",
        "  cases isGit <;> cases isSym <;> cases ms <;> cases isTty <;> cases mode <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 5 `InitGateDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (isGit isSym : Bool) (ms : InitMarkerState) (isTty : Bool) (mode : InitMode) :",
        "    evaluateInitTargetGate isGit isSym ms isTty mode = InitGateDecision.allow_apply ∨",
        "    evaluateInitTargetGate isGit isSym ms isTty mode = InitGateDecision.dry_run_only ∨",
        "    evaluateInitTargetGate isGit isSym ms isTty mode = InitGateDecision.refuse_symlink ∨",
        "    evaluateInitTargetGate isGit isSym ms isTty mode = InitGateDecision.refuse_malformed_markers ∨",
        "    evaluateInitTargetGate isGit isSym ms isTty mode = InitGateDecision.refuse_non_tty_without_yes := by",
        "  cases evaluateInitTargetGate isGit isSym ms isTty mode <;> decide",
        "",
        "end CnsFormal.InitSafetyGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_replay_export_filter_matrix_lean() -> str:
    """Export live ``cns_replay.evaluate_replay_export_filter`` across all 420 finite states."""
    visibilities = cns_replay.REPLAY_STREAM_VISIBILITIES
    event_classes = cns_replay.REPLAY_EVENT_CLASSES
    module_types = cns_replay.REPLAY_MODULE_TYPES
    verdicts = cns_replay.REPLAY_EXPORT_VERDICTS

    sv_ctor = {
        "public": "public_stream",
        "repo_private": "repo_private_stream",
        "private": "private_stream",
        "ops": "ops_stream",
    }
    arms: list[str] = []
    for sv in visibilities:
        for ec in event_classes:
            for mt in module_types:
                for ic in (False, True):
                    dec = cns_replay.evaluate_replay_export_filter(sv, ec, mt, ic)
                    if dec not in verdicts:
                        raise RuntimeError(f"Unexpected replay export verdict {dec!r}")
                    arms.append(
                        f"  | StreamVisibility.{sv_ctor[sv]}, ReplayEventClass.{ec}, "
                        f"ReplayModuleType.{mt}, {_lean_bool(ic)} => ReplayExportVerdict.{dec}"
                    )

    helper_theorems: list[str] = []
    dispatch_lines: list[str] = []
    for sv in visibilities:
        ctor = sv_ctor[sv]
        nm = f"table_eq_model_{sv}"
        helper_theorems.extend(
            [
                f"private theorem {nm} (ec : ReplayEventClass) (m : ReplayModuleType) (ic : Bool) :",
                f"    evaluateReplayExportFilter StreamVisibility.{ctor} ec m ic =",
                f"      evalReplayFilterModel StreamVisibility.{ctor} ec m ic := by",
                "  cases ec <;> cases m <;> cases ic <;> rfl",
                "",
            ]
        )
        dispatch_lines.append(f"  · exact {nm} ec m ic")

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_replay.py",
        "-/",
        "",
        "namespace CnsFormal.ReplayExportFilterMatrix",
        "",
        "inductive StreamVisibility where",
        *[f"  | {sv_ctor[sv]}" for sv in visibilities],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ReplayEventClass where",
        *[f"  | {ec}" for ec in event_classes],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ReplayModuleType where",
        *[f"  | {mt}" for mt in module_types],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ReplayExportVerdict where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalReplayFilterModel",
        "    (sv : StreamVisibility) (ec : ReplayEventClass) (m : ReplayModuleType) (ic : Bool) :",
        "    ReplayExportVerdict :=",
        "  match sv with",
        "  | StreamVisibility.private_stream => ReplayExportVerdict.strip_event",
        "  | StreamVisibility.ops_stream => ReplayExportVerdict.strip_event",
        "  | StreamVisibility.public_stream =>",
        "    match m with",
        "    | ReplayModuleType.ops => ReplayExportVerdict.strip_event",
        "    | _ =>",
        "      match ec with",
        "      | ReplayEventClass.board_raw => ReplayExportVerdict.strip_event",
        "      | ReplayEventClass.owner_inbox => ReplayExportVerdict.strip_event",
        "      | ReplayEventClass.repo_root => ReplayExportVerdict.strip_event",
        "      | ReplayEventClass.unredacted_diff => ReplayExportVerdict.strip_event",
        "      | ReplayEventClass.ops_pii => ReplayExportVerdict.strip_event",
        "      | ReplayEventClass.cost_summary =>",
        "        match ic with",
        "        | true => ReplayExportVerdict.include_event",
        "        | false => ReplayExportVerdict.strip_event",
        "      | _ => ReplayExportVerdict.include_event",
        "",
        "/-- `cns replay` export filter table exported directly from",
        "    `cns_replay.evaluate_replay_export_filter` (all 420 finite states). -/",
        "def evaluateReplayExportFilter :",
        "    StreamVisibility → ReplayEventClass → ReplayModuleType → Bool → ReplayExportVerdict",
        *arms,
        "",
        *helper_theorems,
        "/-- Exported 420-state table matches `evalReplayFilterModel` everywhere. -/",
        "theorem table_matches_model",
        "    (sv : StreamVisibility) (ec : ReplayEventClass) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ec m ic = evalReplayFilterModel sv ec m ic := by",
        "  cases sv",
        *dispatch_lines,
        "",
        "/-- `private` streams are unconditionally stripped (`strip_event`). -/",
        "theorem private_streams_always_stripped (ec : ReplayEventClass) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter StreamVisibility.private_stream ec m ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- `ops` streams are unconditionally stripped (`strip_event`). -/",
        "theorem ops_streams_always_stripped (ec : ReplayEventClass) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter StreamVisibility.ops_stream ec m ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- `ops` module artifacts are unconditionally stripped (`strip_event`). -/",
        "theorem ops_module_always_stripped (sv : StreamVisibility) (ec : ReplayEventClass) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ec ReplayModuleType.ops ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  cases sv <;> rfl",
        "",
        "/-- Raw `.cns-board/` / `.eos-board/` logs (`board_raw`) are unconditionally stripped. -/",
        "theorem board_raw_always_stripped (sv : StreamVisibility) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ReplayEventClass.board_raw m ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  cases sv <;> cases m <;> rfl",
        "",
        "/-- `OWNER_INBOX.md` (`owner_inbox`) is unconditionally stripped. -/",
        "theorem owner_inbox_always_stripped (sv : StreamVisibility) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ReplayEventClass.owner_inbox m ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  cases sv <;> cases m <;> rfl",
        "",
        "/-- Host `repo_root` paths are unconditionally stripped. -/",
        "theorem repo_root_always_stripped (sv : StreamVisibility) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ReplayEventClass.repo_root m ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  cases sv <;> cases m <;> rfl",
        "",
        "/-- Unredacted reclaim diffs (`unredacted_diff`) are unconditionally stripped. -/",
        "theorem unredacted_diff_always_stripped (sv : StreamVisibility) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ReplayEventClass.unredacted_diff m ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  cases sv <;> cases m <;> rfl",
        "",
        "/-- `ops_pii` is unconditionally stripped. -/",
        "theorem ops_pii_always_stripped (sv : StreamVisibility) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ReplayEventClass.ops_pii m ic = ReplayExportVerdict.strip_event := by",
        "  rw [table_matches_model]",
        "  cases sv <;> cases m <;> rfl",
        "",
        "/-- `cost_summary` is stripped unless `sv = public_stream`, `m ≠ ops`, and `include_cost = true`. -/",
        "theorem cost_summary_stripped_unless_included (sv : StreamVisibility) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ReplayEventClass.cost_summary m false = ReplayExportVerdict.strip_event ∧",
        "    (evaluateReplayExportFilter sv ReplayEventClass.cost_summary m ic = ReplayExportVerdict.include_event ↔",
        "     (sv = StreamVisibility.public_stream ∧ m ≠ ReplayModuleType.ops ∧ ic = true)) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases sv <;> cases m <;> cases ic <;> decide",
        "",
        "/-- Exhaustive iff: `include_event` holds iff public stream, non-ops module, non-forbidden class, and cost opt-in if `cost_summary`. -/",
        "theorem include_iff_public_non_ops_allowed",
        "    (sv : StreamVisibility) (ec : ReplayEventClass) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ec m ic = ReplayExportVerdict.include_event ↔",
        "    (sv = StreamVisibility.public_stream ∧ m ≠ ReplayModuleType.ops ∧",
        "     ec ≠ ReplayEventClass.board_raw ∧ ec ≠ ReplayEventClass.owner_inbox ∧",
        "     ec ≠ ReplayEventClass.repo_root ∧ ec ≠ ReplayEventClass.unredacted_diff ∧",
        "     ec ≠ ReplayEventClass.ops_pii ∧",
        "     (ec ≠ ReplayEventClass.cost_summary ∨ ic = true)) := by",
        "  rw [table_matches_model]",
        "  cases sv <;> cases ec <;> cases m <;> cases ic <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to `include_event` or `strip_event`. -/",
        "theorem gate_exhaustive_coverage",
        "    (sv : StreamVisibility) (ec : ReplayEventClass) (m : ReplayModuleType) (ic : Bool) :",
        "    evaluateReplayExportFilter sv ec m ic = ReplayExportVerdict.include_event ∨",
        "    evaluateReplayExportFilter sv ec m ic = ReplayExportVerdict.strip_event := by",
        "  cases evaluateReplayExportFilter sv ec m ic <;> decide",
        "",
        "end CnsFormal.ReplayExportFilterMatrix",
        "",
    ]
    return "\n".join(lines)


def render_mcp_resource_privacy_matrix_lean() -> str:
    """Export live ``cns_mcp.evaluate_mcp_resource_gate`` across all 16 finite states."""
    verdicts = cns_mcp.MCP_RESOURCE_GATE_VERDICTS

    arms: list[str] = []
    for opt_in in (False, True):
        for multi_user in (False, True):
            for priv_stream in (False, True):
                for excl_req in (False, True):
                    dec = cns_mcp.evaluate_mcp_resource_gate(
                        opt_in, multi_user, priv_stream, excl_req
                    )
                    if dec not in verdicts:
                        raise RuntimeError(f"Unexpected MCP resource gate verdict {dec!r}")
                    arms.append(
                        f"  | {_lean_bool(opt_in)}, {_lean_bool(multi_user)}, "
                        f"{_lean_bool(priv_stream)}, {_lean_bool(excl_req)} => McpResourceDecision.{dec}"
                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_mcp.py",
        "-/",
        "",
        "namespace CnsFormal.McpResourcePrivacyMatrix",
        "",
        "inductive McpResourceDecision where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Read-only MCP resource privacy gate decision table exported directly from",
        "    `cns_mcp.evaluate_mcp_resource_gate` (all 16 finite states). -/",
        "def evaluateMcpResourceGate : Bool → Bool → Bool → Bool → McpResourceDecision",
        *arms,
        "",
        "/-- Private streams are ALWAYS `filter_private` when `profile_allows_private_opt_in = false`. -/",
        "theorem non_opt_in_profile_always_filters_private (mu ex : Bool) :",
        "    evaluateMcpResourceGate false mu true ex = McpResourceDecision.filter_private := by",
        "  cases mu <;> cases ex <;> decide",
        "",
        "/-- Private streams are ALWAYS `filter_private` in multi-user mode (`is_multi_user = true`). -/",
        "theorem multi_user_always_filters_private (optIn ex : Bool) :",
        "    evaluateMcpResourceGate optIn true true ex = McpResourceDecision.filter_private := by",
        "  cases optIn <;> cases ex <;> decide",
        "",
        "/-- Private streams are ALWAYS `filter_private` when `exclude_private_requested = true`. -/",
        "theorem exclude_requested_always_filters_private (optIn mu : Bool) :",
        "    evaluateMcpResourceGate optIn mu true true = McpResourceDecision.filter_private := by",
        "  cases optIn <;> cases mu <;> decide",
        "",
        "/-- Public streams (`is_private_stream = false`) ALWAYS resolve to `allow_public`. -/",
        "theorem public_streams_always_allow_public (optIn mu ex : Bool) :",
        "    evaluateMcpResourceGate optIn mu false ex = McpResourceDecision.allow_public := by",
        "  cases optIn <;> cases mu <;> cases ex <;> decide",
        "",
        "/-- `allow_private_local` holds iff profile allows opt-in, single-user mode, private stream, and `exclude_private_requested = false`. -/",
        "theorem allow_private_local_iff (optIn mu priv ex : Bool) :",
        "    evaluateMcpResourceGate optIn mu priv ex = McpResourceDecision.allow_private_local ↔",
        "    (optIn = true ∧ mu = false ∧ priv = true ∧ ex = false) := by",
        "  cases optIn <;> cases mu <;> cases priv <;> cases ex <;> decide",
        "",
        "/-- `filter_private` holds iff private stream and any guard (`!optIn`, `multi_user`, or `exclude_private_requested`) fires. -/",
        "theorem filter_private_iff (optIn mu priv ex : Bool) :",
        "    evaluateMcpResourceGate optIn mu priv ex = McpResourceDecision.filter_private ↔",
        "    (priv = true ∧ (optIn = false ∨ mu = true ∨ ex = true)) := by",
        "  cases optIn <;> cases mu <;> cases priv <;> cases ex <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 3 `McpResourceDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (optIn mu priv ex : Bool) :",
        "    evaluateMcpResourceGate optIn mu priv ex = McpResourceDecision.allow_public ∨",
        "    evaluateMcpResourceGate optIn mu priv ex = McpResourceDecision.allow_private_local ∨",
        "    evaluateMcpResourceGate optIn mu priv ex = McpResourceDecision.filter_private := by",
        "  cases optIn <;> cases mu <;> cases priv <;> cases ex <;> decide",
        "",
        "end CnsFormal.McpResourcePrivacyMatrix",
        "",
    ]
    return "\n".join(lines)


def render_worktree_release_gate_matrix_lean() -> str:
    """Export live ``cns_worktree.evaluate_worktree_release_gate`` across all 32 finite states."""
    decisions = cns_worktree.WORKTREE_RELEASE_GATE_DECISIONS

    arms: list[str] = []
    for wt_cfg in (False, True):
        for wt_exists in (False, True):
            for is_dirty in (False, True):
                for merge_ver in (False, True):
                    for override in (False, True):
                        dec = cns_worktree.evaluate_worktree_release_gate(
                            wt_cfg, wt_exists, is_dirty, merge_ver, override
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected worktree release gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(wt_cfg)}, {_lean_bool(wt_exists)}, {_lean_bool(is_dirty)}, "
                            f"{_lean_bool(merge_ver)}, {_lean_bool(override)} => WorktreeReleaseDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_worktree.py",
        "-/",
        "",
        "namespace CnsFormal.WorktreeReleaseGateMatrix",
        "",
        "inductive WorktreeReleaseDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Worktree release gate decision table exported directly from",
        "    `cns_worktree.evaluate_worktree_release_gate` (all 32 finite states). -/",
        "def evaluateWorktreeReleaseGate : Bool → Bool → Bool → Bool → Bool → WorktreeReleaseDecision",
        *arms,
        "",
        "/-- `worktreeConfigured = false` ALWAYS returns `allow_no_worktree`. -/",
        "theorem no_worktree_always_allows (wtExists isDirty mergeVer override : Bool) :",
        "    evaluateWorktreeReleaseGate false wtExists isDirty mergeVer override = WorktreeReleaseDecision.allow_no_worktree := by",
        "  cases wtExists <;> cases isDirty <;> cases mergeVer <;> cases override <;> decide",
        "",
        "/-- Dirty worktrees (`isDirty = true`) NEVER return `allow_clean_merged`. -/",
        "theorem dirty_never_allow_clean_merged (wtCfg wtExists mergeVer override : Bool) :",
        "    evaluateWorktreeReleaseGate wtCfg wtExists true mergeVer override ≠ WorktreeReleaseDecision.allow_clean_merged := by",
        "  cases wtCfg <;> cases wtExists <;> cases mergeVer <;> cases override <;> decide",
        "",
        "/-- Unmerged worktrees (`mergeVerified = false`) NEVER return `allow_clean_merged`. -/",
        "theorem unmerged_never_allow_clean_merged (wtCfg wtExists isDirty override : Bool) :",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty false override ≠ WorktreeReleaseDecision.allow_clean_merged := by",
        "  cases wtCfg <;> cases wtExists <;> cases isDirty <;> cases override <;> decide",
        "",
        "/-- Missing worktrees (`worktreeExists = false`) NEVER return `allow_clean_merged`. -/",
        "theorem missing_never_allow_clean_merged (wtCfg isDirty mergeVer override : Bool) :",
        "    evaluateWorktreeReleaseGate wtCfg false isDirty mergeVer override ≠ WorktreeReleaseDecision.allow_clean_merged := by",
        "  cases wtCfg <;> cases isDirty <;> cases mergeVer <;> cases override <;> decide",
        "",
        "/-- `allow_clean_merged` holds iff configured, existing, clean, merged, and not overridden. -/",
        "theorem allow_clean_merged_iff (wtCfg wtExists isDirty mergeVer override : Bool) :",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override = WorktreeReleaseDecision.allow_clean_merged ↔",
        "    (wtCfg = true ∧ wtExists = true ∧ isDirty = false ∧ mergeVer = true ∧ override = false) := by",
        "  cases wtCfg <;> cases wtExists <;> cases isDirty <;> cases mergeVer <;> cases override <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 6 `WorktreeReleaseDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (wtCfg wtExists isDirty mergeVer override : Bool) :",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override = WorktreeReleaseDecision.allow_no_worktree ∨",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override = WorktreeReleaseDecision.allow_clean_merged ∨",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override = WorktreeReleaseDecision.allow_accepted_override ∨",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override = WorktreeReleaseDecision.block_missing_worktree ∨",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override = WorktreeReleaseDecision.block_dirty_worktree ∨",
        "    evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override = WorktreeReleaseDecision.block_unmerged_worktree := by",
        "  cases evaluateWorktreeReleaseGate wtCfg wtExists isDirty mergeVer override <;> decide",
        "",
        "end CnsFormal.WorktreeReleaseGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_rewind_gate_matrix_lean() -> str:
    """Export live ``cns_rewind.evaluate_rewind_gate`` across all 32 finite states."""
    decisions = cns_rewind.REWIND_GATE_DECISIONS

    arms: list[str] = []
    for claimed in (False, True):
        for in_boundary in (False, True):
            for ref_exists in (False, True):
                for has_dirty in (False, True):
                    for archived_ok in (False, True):
                        dec = cns_rewind.evaluate_rewind_gate(
                            claimed, in_boundary, ref_exists, has_dirty, archived_ok
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected rewind gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(claimed)}, {_lean_bool(in_boundary)}, {_lean_bool(ref_exists)}, "
                            f"{_lean_bool(has_dirty)}, {_lean_bool(archived_ok)} => RewindGateDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_rewind.py",
        "-/",
        "",
        "namespace CnsFormal.RewindGateMatrix",
        "",
        "inductive RewindGateDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Card rewind safety gate decision table exported directly from",
        "    `cns_rewind.evaluate_rewind_gate` (all 32 finite states). -/",
        "def evaluateRewindGate : Bool → Bool → Bool → Bool → Bool → RewindGateDecision",
        *arms,
        "",
        "/-- Unclaimed cards (`cardClaimed = false`) NEVER allow rewind. -/",
        "theorem unclaimed_card_never_allows_rewind (inBoundary refExists hasDirty archivedOk : Bool) :",
        "    evaluateRewindGate false inBoundary refExists hasDirty archivedOk = RewindGateDecision.deny_unclaimed_card ∧",
        "    evaluateRewindGate false inBoundary refExists hasDirty archivedOk ≠ RewindGateDecision.allow_rewind_clean ∧",
        "    evaluateRewindGate false inBoundary refExists hasDirty archivedOk ≠ RewindGateDecision.allow_rewind_archived := by",
        "  cases inBoundary <;> cases refExists <;> cases hasDirty <;> cases archivedOk <;> decide",
        "",
        "/-- Worktrees outside boundary (`worktreeInBoundary = false`) NEVER allow rewind. -/",
        "theorem outside_boundary_never_allows_rewind (claimed refExists hasDirty archivedOk : Bool) :",
        "    evaluateRewindGate claimed false refExists hasDirty archivedOk ≠ RewindGateDecision.allow_rewind_clean ∧",
        "    evaluateRewindGate claimed false refExists hasDirty archivedOk ≠ RewindGateDecision.allow_rewind_archived := by",
        "  cases claimed <;> cases refExists <;> cases hasDirty <;> cases archivedOk <;> decide",
        "",
        "/-- Missing pre-claim checkpoint ref (`refExists = false`) NEVER allows rewind. -/",
        "theorem missing_ref_never_allows_rewind (claimed inBoundary hasDirty archivedOk : Bool) :",
        "    evaluateRewindGate claimed inBoundary false hasDirty archivedOk ≠ RewindGateDecision.allow_rewind_clean ∧",
        "    evaluateRewindGate claimed inBoundary false hasDirty archivedOk ≠ RewindGateDecision.allow_rewind_archived := by",
        "  cases claimed <;> cases inBoundary <;> cases hasDirty <;> cases archivedOk <;> decide",
        "",
        "/-- Unarchived dirty work (`hasDirtyWork = true ∧ dirtyArchivedOk = false`) NEVER allows rewind. -/",
        "theorem unarchived_dirty_never_allows_rewind (claimed inBoundary refExists : Bool) :",
        "    evaluateRewindGate claimed inBoundary refExists true false ≠ RewindGateDecision.allow_rewind_clean ∧",
        "    evaluateRewindGate claimed inBoundary refExists true false ≠ RewindGateDecision.allow_rewind_archived := by",
        "  cases claimed <;> cases inBoundary <;> cases refExists <;> decide",
        "",
        "/-- Rewind is allowed iff card is claimed, worktree is in boundary, ref exists, and dirty work is archived (or clean). -/",
        "theorem allow_rewind_iff (claimed inBoundary refExists hasDirty archivedOk : Bool) :",
        "    (evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.allow_rewind_clean ∨",
        "     evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.allow_rewind_archived) ↔",
        "    (claimed = true ∧ inBoundary = true ∧ refExists = true ∧ (hasDirty = false ∨ archivedOk = true)) := by",
        "  cases claimed <;> cases inBoundary <;> cases refExists <;> cases hasDirty <;> cases archivedOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 6 `RewindGateDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (claimed inBoundary refExists hasDirty archivedOk : Bool) :",
        "    evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.allow_rewind_clean ∨",
        "    evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.allow_rewind_archived ∨",
        "    evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.deny_unclaimed_card ∨",
        "    evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.deny_missing_checkpoint_ref ∨",
        "    evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.deny_outside_worktree_boundary ∨",
        "    evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk = RewindGateDecision.block_unarchived_dirty_work := by",
        "  cases evaluateRewindGate claimed inBoundary refExists hasDirty archivedOk <;> decide",
        "",
        "end CnsFormal.RewindGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_top_control_gate_matrix_lean() -> str:
    """Export live ``cns_top.evaluate_top_action_gate`` across all 1536 finite states."""
    actions = cns_top.TOP_ACTIONS
    roles = cns_top.TOP_ACTOR_ROLES
    decisions = cns_top.TOP_ACTION_GATE_DECISIONS

    arms: list[str] = []
    for act in actions:
        for ro in (False, True):
            for mu in (False, True):
                for role in roles:
                    for paused in (False, True):
                        for has_sel in (False, True):
                            for stalled in (False, True):
                                for conf in (False, True):
                                    dec = cns_top.evaluate_top_action_gate(
                                        act, ro, mu, role, paused, has_sel, stalled, conf
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected cns top gate decision {dec!r}")
                                    arms.append(
                                        f"  | TopAction.{act}, {_lean_bool(ro)}, {_lean_bool(mu)}, TopActorRole.{role}, "
                                        f"{_lean_bool(paused)}, {_lean_bool(has_sel)}, {_lean_bool(stalled)}, "
                                        f"{_lean_bool(conf)} => TopActionDecision.{dec}"
                                    )

    helper_theorems: list[str] = []
    dispatch_lines: list[str] = []
    for act in actions:
        nm = f"table_eq_model_{act}"
        helper_theorems.extend(
            [
                f"private theorem {nm}",
                "    (ro mu : Bool) (role : TopActorRole) (paused hasSel stalled conf : Bool) :",
                f"    evaluateTopActionGate TopAction.{act} ro mu role paused hasSel stalled conf =",
                f"      evalTopControlModel TopAction.{act} ro mu role paused hasSel stalled conf := by",
                "  cases ro <;> cases mu <;> cases role <;> cases paused <;> cases hasSel <;> cases stalled <;> cases conf <;> rfl",
                "",
            ]
        )
        dispatch_lines.append(f"  · exact {nm} ro mu role paused hasSel stalled conf")

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_top.py",
        "-/",
        "",
        "namespace CnsFormal.TopControlGateMatrix",
        "",
        "inductive TopAction where",
        *[f"  | {a}" for a in actions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive TopActorRole where",
        *[f"  | {r}" for r in roles],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive TopActionDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalTopControlModel",
        "    (act : TopAction) (ro mu : Bool) (role : TopActorRole)",
        "    (paused hasSel stalled conf : Bool) : TopActionDecision :=",
        "  match act with",
        "  | TopAction.quit => TopActionDecision.allow_read_action",
        "  | TopAction.leaderboard => TopActionDecision.allow_read_action",
        "  | TopAction.dirty_diff =>",
        "    if !hasSel then TopActionDecision.deny_no_selected_card else TopActionDecision.allow_read_action",
        "  | _ =>",
        "    if ro then TopActionDecision.deny_readonly",
        "    else if act == TopAction.pause && paused then TopActionDecision.deny_invalid_pause_state",
        "    else if act == TopAction.resume && !paused then TopActionDecision.deny_invalid_pause_state",
        "    else if (act == TopAction.reclaim || act == TopAction.force_reclaim) && !hasSel then",
        "      TopActionDecision.deny_no_selected_card",
        "    else if mu && (role == TopActorRole.observer || (role != TopActorRole.leader && (act == TopAction.resume || act == TopAction.force_reclaim))) then",
        "      TopActionDecision.deny_requires_leader_role",
        "    else if act == TopAction.reclaim && !stalled then TopActionDecision.deny_card_not_stalled",
        "    else if !conf then TopActionDecision.deny_requires_confirmation",
        "    else TopActionDecision.allow_mutating_action",
        "",
        "set_option maxHeartbeats 1000000 in",
        "/-- `cns top` keystroke control gate decision table exported directly from",
        "    `cns_top.evaluate_top_action_gate` (all 1536 finite states). -/",
        "def evaluateTopActionGate :",
        "    TopAction → Bool → Bool → TopActorRole → Bool → Bool → Bool → Bool → TopActionDecision",
        *arms,
        "",
        *helper_theorems,
        "/-- Exported 1536-state table matches `evalTopControlModel` everywhere. -/",
        "theorem table_matches_model",
        "    (act : TopAction) (ro mu : Bool) (role : TopActorRole) (paused hasSel stalled conf : Bool) :",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf =",
        "      evalTopControlModel act ro mu role paused hasSel stalled conf := by",
        "  cases act",
        *dispatch_lines,
        "",
        "/-- Readonly mode (`is_readonly = true`) NEVER returns `allow_mutating_action`. -/",
        "theorem readonly_never_allows_mutation",
        "    (act : TopAction) (mu : Bool) (role : TopActorRole) (paused hasSel stalled conf : Bool) :",
        "    evaluateTopActionGate act true mu role paused hasSel stalled conf ≠ TopActionDecision.allow_mutating_action := by",
        "  rw [table_matches_model]",
        "  cases act <;> cases mu <;> cases role <;> cases paused <;> cases hasSel <;> cases stalled <;> cases conf <;> decide",
        "",
        "/-- Unconfirmed invocations (`confirmed = false`) NEVER return `allow_mutating_action`. -/",
        "theorem unconfirmed_never_allows_mutation",
        "    (act : TopAction) (ro mu : Bool) (role : TopActorRole) (paused hasSel stalled : Bool) :",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled false ≠ TopActionDecision.allow_mutating_action := by",
        "  rw [table_matches_model]",
        "  cases act <;> cases ro <;> cases mu <;> cases role <;> cases paused <;> cases hasSel <;> cases stalled <;> decide",
        "",
        "/-- Non-leader roles NEVER get `allow_mutating_action` on `resume` or `force_reclaim` in multi-user mode. -/",
        "theorem non_leader_never_resumes_or_force_reclaims_in_multiuser",
        "    (act : TopAction) (ro : Bool) (role : TopActorRole) (paused hasSel stalled conf : Bool) :",
        "    (act = TopAction.resume ∨ act = TopAction.force_reclaim) →",
        "    role ≠ TopActorRole.leader →",
        "    evaluateTopActionGate act ro true role paused hasSel stalled conf ≠ TopActionDecision.allow_mutating_action := by",
        "  rw [table_matches_model]",
        "  cases act <;> cases ro <;> cases role <;> cases paused <;> cases hasSel <;> cases stalled <;> cases conf <;> decide",
        "",
        "/-- `observer` NEVER gets `allow_mutating_action` in multi-user mode. -/",
        "theorem observer_never_mutates_in_multiuser",
        "    (act : TopAction) (ro paused hasSel stalled conf : Bool) :",
        "    evaluateTopActionGate act ro true TopActorRole.observer paused hasSel stalled conf ≠ TopActionDecision.allow_mutating_action := by",
        "  rw [table_matches_model]",
        "  cases act <;> cases ro <;> cases paused <;> cases hasSel <;> cases stalled <;> cases conf <;> decide",
        "",
        "/-- `quit` and `leaderboard` ALWAYS return `allow_read_action`. -/",
        "theorem quit_and_leaderboard_always_allow_read",
        "    (act : TopAction) (ro mu : Bool) (role : TopActorRole) (paused hasSel stalled conf : Bool) :",
        "    (act = TopAction.quit ∨ act = TopAction.leaderboard) →",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.allow_read_action := by",
        "  rw [table_matches_model]",
        "  cases act <;> cases ro <;> cases mu <;> cases role <;> cases paused <;> cases hasSel <;> cases stalled <;> cases conf <;> decide",
        "",
        "/-- `dirty_diff` never mutates and requires a selected card. -/",
        "theorem dirty_diff_requires_selected_card_and_is_read",
        "    (ro mu : Bool) (role : TopActorRole) (paused stalled conf : Bool) :",
        "    evaluateTopActionGate TopAction.dirty_diff ro mu role paused false stalled conf = TopActionDecision.deny_no_selected_card ∧",
        "    evaluateTopActionGate TopAction.dirty_diff ro mu role paused true stalled conf = TopActionDecision.allow_read_action := by",
        "  rw [table_matches_model, table_matches_model]",
        "  exact ⟨rfl, rfl⟩",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 8 `TopActionDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (act : TopAction) (ro mu : Bool) (role : TopActorRole) (paused hasSel stalled conf : Bool) :",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.allow_read_action ∨",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.allow_mutating_action ∨",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.deny_readonly ∨",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.deny_requires_confirmation ∨",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.deny_requires_leader_role ∨",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.deny_no_selected_card ∨",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.deny_card_not_stalled ∨",
        "    evaluateTopActionGate act ro mu role paused hasSel stalled conf = TopActionDecision.deny_invalid_pause_state := by",
        "  cases evaluateTopActionGate act ro mu role paused hasSel stalled conf <;> decide",
        "",
        "end CnsFormal.TopControlGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_finops_attribution_gate_matrix_lean() -> str:
    """Export live ``cns_finops.evaluate_finops_attribution_gate`` across all 64 finite states."""
    decisions = cns_finops.FINOPS_ATTRIBUTION_GATE_DECISIONS

    arms: list[str] = []
    for has_uid in (False, True):
        for ver_done in (False, True):
            for is_rework in (False, True):
                for cs_known in (False, True):
                    for is_priv in (False, True):
                        for is_pub in (False, True):
                            dec = cns_finops.evaluate_finops_attribution_gate(
                                has_uid, ver_done, is_rework, cs_known, is_priv, is_pub
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected finops attribution gate decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(has_uid)}, {_lean_bool(ver_done)}, {_lean_bool(is_rework)}, "
                                f"{_lean_bool(cs_known)}, {_lean_bool(is_priv)}, {_lean_bool(is_pub)} => "
                                f"FinopsAttributionDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_finops.py",
        "-/",
        "",
        "namespace CnsFormal.FinopsAttributionGateMatrix",
        "",
        "inductive FinopsAttributionDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Empirical FinOps attribution & anti-leak gate table exported directly from",
        "    `cns_finops.evaluate_finops_attribution_gate` (all 64 finite states). -/",
        "def evaluateFinopsAttributionGate : Bool → Bool → Bool → Bool → Bool → Bool → FinopsAttributionDecision",
        *arms,
        "",
        "/-- Private cards on public share (`isPrivateCard = true ∧ isPublicShare = true`) ALWAYS return `redact_private_from_share`. -/",
        "theorem private_card_on_public_share_always_redacts (hasUid verDone isRew csKnown : Bool) :",
        "    evaluateFinopsAttributionGate hasUid verDone isRew csKnown true true =",
        "      FinopsAttributionDecision.redact_private_from_share := by",
        "  cases hasUid <;> cases verDone <;> cases isRew <;> cases csKnown <;> decide",
        "",
        "/-- Rework attempts (`isReworkAttempt = true`) NEVER count as `attribute_verified_*`. -/",
        "theorem rework_attempt_never_counts_as_verified (hasUid verDone csKnown isPriv isPub : Bool) :",
        "    evaluateFinopsAttributionGate hasUid verDone true csKnown isPriv isPub ≠ FinopsAttributionDecision.attribute_verified_explicit ∧",
        "    evaluateFinopsAttributionGate hasUid verDone true csKnown isPriv isPub ≠ FinopsAttributionDecision.attribute_verified_estimated := by",
        "  cases hasUid <;> cases verDone <;> cases csKnown <;> cases isPriv <;> cases isPub <;> decide",
        "",
        "/-- Unverified cards (`cardVerifiedDone = false`) NEVER count as `attribute_verified_*`. -/",
        "theorem unverified_card_never_counts_as_verified (hasUid isRew csKnown isPriv isPub : Bool) :",
        "    evaluateFinopsAttributionGate hasUid false isRew csKnown isPriv isPub ≠ FinopsAttributionDecision.attribute_verified_explicit ∧",
        "    evaluateFinopsAttributionGate hasUid false isRew csKnown isPriv isPub ≠ FinopsAttributionDecision.attribute_verified_estimated := by",
        "  cases hasUid <;> cases isRew <;> cases csKnown <;> cases isPriv <;> cases isPub <;> decide",
        "",
        "/-- Missing `card_uid` (`hasCardUid = false`) NEVER counts as `attribute_verified_*`. -/",
        "theorem missing_card_uid_never_counts_as_verified (verDone isRew csKnown isPriv isPub : Bool) :",
        "    evaluateFinopsAttributionGate false verDone isRew csKnown isPriv isPub ≠ FinopsAttributionDecision.attribute_verified_explicit ∧",
        "    evaluateFinopsAttributionGate false verDone isRew csKnown isPriv isPub ≠ FinopsAttributionDecision.attribute_verified_estimated := by",
        "  cases verDone <;> cases isRew <;> cases csKnown <;> cases isPriv <;> cases isPub <;> decide",
        "",
        "/-- `attribute_verified_*` holds iff `hasCardUid`, `cardVerifiedDone`, not rework, and not a private card on a public share. -/",
        "theorem attribute_verified_iff (hasUid verDone isRew csKnown isPriv isPub : Bool) :",
        "    (evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub = FinopsAttributionDecision.attribute_verified_explicit ∨",
        "     evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub = FinopsAttributionDecision.attribute_verified_estimated) ↔",
        "    (hasUid = true ∧ verDone = true ∧ isRew = false ∧ (isPriv = false ∨ isPub = false)) := by",
        "  cases hasUid <;> cases verDone <;> cases isRew <;> cases csKnown <;> cases isPriv <;> cases isPub <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 5 `FinopsAttributionDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (hasUid verDone isRew csKnown isPriv isPub : Bool) :",
        "    evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub = FinopsAttributionDecision.redact_private_from_share ∨",
        "    evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub = FinopsAttributionDecision.bucket_unattributed ∨",
        "    evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub = FinopsAttributionDecision.attribute_rework ∨",
        "    evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub = FinopsAttributionDecision.attribute_verified_explicit ∨",
        "    evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub = FinopsAttributionDecision.attribute_verified_estimated := by",
        "  cases evaluateFinopsAttributionGate hasUid verDone isRew csKnown isPriv isPub <;> decide",
        "",
        "end CnsFormal.FinopsAttributionGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_recall_privacy_bridge_matrix_lean() -> str:
    """Export live ``cns_recall.evaluate_recall_visibility_gate`` across all 16 finite states."""
    decisions = cns_recall.RECALL_VISIBILITY_DECISIONS

    arms: list[str] = []
    for is_static in (False, True):
        for excl_priv in (False, True):
            for doc_priv in (False, True):
                for bridge_priv in (False, True):
                    dec = cns_recall.evaluate_recall_visibility_gate(
                        is_static_export=is_static,
                        exclude_private=excl_priv,
                        doc_is_private=doc_priv,
                        bridge_has_private_hop=bridge_priv,
                    )
                    if dec not in decisions:
                        raise RuntimeError(f"Unexpected recall visibility gate decision {dec!r}")
                    arms.append(
                        f"  | {_lean_bool(is_static)}, {_lean_bool(excl_priv)}, "
                        f"{_lean_bool(doc_priv)}, {_lean_bool(bridge_priv)} => RecallVisibilityDecision.{dec}"
                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_recall.py",
        "-/",
        "",
        "namespace CnsFormal.RecallPrivacyBridgeMatrix",
        "",
        "inductive RecallVisibilityDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Recall privacy & transitive-bridge gate table exported directly from",
        "    `cns_recall.evaluate_recall_visibility_gate` (all 16 finite states). -/",
        "def evaluateRecallVisibilityGate : Bool → Bool → Bool → Bool → RecallVisibilityDecision",
        *arms,
        "",
        "/-- Static export (`isStatic = true`) ALWAYS returns `deny_static_export`. -/",
        "theorem static_export_always_denied (exclPriv docPriv bridgePriv : Bool) :",
        "    evaluateRecallVisibilityGate true exclPriv docPriv bridgePriv = RecallVisibilityDecision.deny_static_export := by",
        "  cases exclPriv <;> cases docPriv <;> cases bridgePriv <;> decide",
        "",
        "/-- `exclude_private && doc_is_private` ALWAYS denies (never `allow_public` or `allow_private_local`). -/",
        "theorem exclude_private_doc_always_denied (isStatic bridgePriv : Bool) :",
        "    evaluateRecallVisibilityGate isStatic true true bridgePriv ≠ RecallVisibilityDecision.allow_public ∧",
        "    evaluateRecallVisibilityGate isStatic true true bridgePriv ≠ RecallVisibilityDecision.allow_private_local := by",
        "  cases isStatic <;> cases bridgePriv <;> decide",
        "",
        "/-- Non-static `exclude_private && doc_is_private` returns `deny_private_doc`. -/",
        "theorem exclude_private_non_static_doc_returns_deny_private_doc (bridgePriv : Bool) :",
        "    evaluateRecallVisibilityGate false true true bridgePriv = RecallVisibilityDecision.deny_private_doc := by",
        "  cases bridgePriv <;> decide",
        "",
        "/-- `exclude_private && bridge_has_private_hop` ALWAYS denies (never `allow_public` or `allow_private_local`). -/",
        "theorem exclude_private_bridge_hop_always_denied (isStatic docPriv : Bool) :",
        "    evaluateRecallVisibilityGate isStatic true docPriv true ≠ RecallVisibilityDecision.allow_public ∧",
        "    evaluateRecallVisibilityGate isStatic true docPriv true ≠ RecallVisibilityDecision.allow_private_local := by",
        "  cases isStatic <;> cases docPriv <;> decide",
        "",
        "/-- Non-static `exclude_private && bridge_has_private_hop` on a public doc returns `deny_private_bridge_hop`. -/",
        "theorem exclude_private_bridge_hop_returns_deny_bridge :",
        "    evaluateRecallVisibilityGate false true false true = RecallVisibilityDecision.deny_private_bridge_hop := by",
        "  decide",
        "",
        "/-- Public, non-static, non-private-hop hits ALWAYS resolve to `allow_public`. -/",
        "theorem public_non_static_non_private_hop_allowed (exclPriv : Bool) :",
        "    evaluateRecallVisibilityGate false exclPriv false false = RecallVisibilityDecision.allow_public := by",
        "  cases exclPriv <;> decide",
        "",
        "/-- `allow_public` holds iff non-static, public doc, and not excluded private bridge hop. -/",
        "theorem allow_public_iff (isStatic exclPriv docPriv bridgePriv : Bool) :",
        "    evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv = RecallVisibilityDecision.allow_public ↔",
        "    (isStatic = false ∧ docPriv = false ∧ (exclPriv = false ∨ bridgePriv = false)) := by",
        "  cases isStatic <;> cases exclPriv <;> cases docPriv <;> cases bridgePriv <;> decide",
        "",
        "/-- `allow_private_local` holds iff non-static, `exclude_private = false`, and `doc_is_private = true`. -/",
        "theorem allow_private_local_iff (isStatic exclPriv docPriv bridgePriv : Bool) :",
        "    evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv = RecallVisibilityDecision.allow_private_local ↔",
        "    (isStatic = false ∧ exclPriv = false ∧ docPriv = true) := by",
        "  cases isStatic <;> cases exclPriv <;> cases docPriv <;> cases bridgePriv <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 5 `RecallVisibilityDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (isStatic exclPriv docPriv bridgePriv : Bool) :",
        "    evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv = RecallVisibilityDecision.allow_public ∨",
        "    evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv = RecallVisibilityDecision.allow_private_local ∨",
        "    evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv = RecallVisibilityDecision.deny_static_export ∨",
        "    evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv = RecallVisibilityDecision.deny_private_doc ∨",
        "    evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv = RecallVisibilityDecision.deny_private_bridge_hop := by",
        "  cases evaluateRecallVisibilityGate isStatic exclPriv docPriv bridgePriv <;> decide",
        "",
        "end CnsFormal.RecallPrivacyBridgeMatrix",
        "",
    ]
    return "\n".join(lines)


def render_recall_embedding_ssrf_matrix_lean() -> str:
    """Export live ``cns_recall.evaluate_recall_embedding_endpoint_gate`` across all 32 finite states."""
    decisions = cns_recall.RECALL_EMBEDDING_SSRF_DECISIONS

    arms: list[str] = []
    for scheme_ok in (False, True):
        for has_creds in (False, True):
            for loopback_ok in (False, True):
                for redir_off in (False, True):
                    for doc_priv in (False, True):
                        dec = cns_recall.evaluate_recall_embedding_endpoint_gate(
                            scheme_http_or_https=scheme_ok,
                            has_credentials=has_creds,
                            resolves_loopback_only=loopback_ok,
                            redirects_disabled=redir_off,
                            doc_is_private=doc_priv,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected recall embedding SSRF gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(scheme_ok)}, {_lean_bool(has_creds)}, {_lean_bool(loopback_ok)}, "
                            f"{_lean_bool(redir_off)}, {_lean_bool(doc_priv)} => RecallEmbeddingSsrfDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_recall.py",
        "-/",
        "",
        "namespace CnsFormal.RecallEmbeddingSsrfMatrix",
        "",
        "inductive RecallEmbeddingSsrfDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Tier-2 local embedding endpoint SSRF gate table exported directly from",
        "    `cns_recall.evaluate_recall_embedding_endpoint_gate` (all 32 finite states). -/",
        "def evaluateRecallEmbeddingSsrfGate : Bool → Bool → Bool → Bool → Bool → RecallEmbeddingSsrfDecision",
        *arms,
        "",
        "/-- Invalid scheme (`schemeOk = false`) ALWAYS returns `deny_invalid_scheme`. -/",
        "theorem invalid_scheme_always_denied (hasCreds loopbackOk redirOff docPriv : Bool) :",
        "    evaluateRecallEmbeddingSsrfGate false hasCreds loopbackOk redirOff docPriv =",
        "      RecallEmbeddingSsrfDecision.deny_invalid_scheme := by",
        "  cases hasCreds <;> cases loopbackOk <;> cases redirOff <;> cases docPriv <;> decide",
        "",
        "/-- Embedded credentials (`hasCreds = true`) NEVER return `allow_loopback_embed`. -/",
        "theorem embedded_creds_always_denied (schemeOk loopbackOk redirOff docPriv : Bool) :",
        "    evaluateRecallEmbeddingSsrfGate schemeOk true loopbackOk redirOff docPriv ≠",
        "      RecallEmbeddingSsrfDecision.allow_loopback_embed := by",
        "  cases schemeOk <;> cases loopbackOk <;> cases redirOff <;> cases docPriv <;> decide",
        "",
        "/-- Non-loopback host (`loopbackOk = false`) NEVER returns `allow_loopback_embed`. -/",
        "theorem non_loopback_host_always_denied (schemeOk hasCreds redirOff docPriv : Bool) :",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds false redirOff docPriv ≠",
        "      RecallEmbeddingSsrfDecision.allow_loopback_embed := by",
        "  cases schemeOk <;> cases hasCreds <;> cases redirOff <;> cases docPriv <;> decide",
        "",
        "/-- Redirects enabled (`redirOff = false`) NEVER return `allow_loopback_embed`. -/",
        "theorem redirects_enabled_always_denied (schemeOk hasCreds loopbackOk docPriv : Bool) :",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk false docPriv ≠",
        "      RecallEmbeddingSsrfDecision.allow_loopback_embed := by",
        "  cases schemeOk <;> cases hasCreds <;> cases loopbackOk <;> cases docPriv <;> decide",
        "",
        "/-- Private doc to non-loopback endpoint (`loopbackOk = false ∧ docPriv = true`) fails closed. -/",
        "theorem private_doc_non_loopback_always_denied (schemeOk hasCreds redirOff : Bool) :",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds false redirOff true ≠",
        "      RecallEmbeddingSsrfDecision.allow_loopback_embed := by",
        "  cases schemeOk <;> cases hasCreds <;> cases redirOff <;> decide",
        "",
        "/-- `allow_loopback_embed` holds iff valid scheme, no credentials, loopback-only host, and redirects disabled. -/",
        "theorem allow_loopback_embed_iff (schemeOk hasCreds loopbackOk redirOff docPriv : Bool) :",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv = RecallEmbeddingSsrfDecision.allow_loopback_embed ↔",
        "    (schemeOk = true ∧ hasCreds = false ∧ loopbackOk = true ∧ redirOff = true) := by",
        "  cases schemeOk <;> cases hasCreds <;> cases loopbackOk <;> cases redirOff <;> cases docPriv <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 6 `RecallEmbeddingSsrfDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (schemeOk hasCreds loopbackOk redirOff docPriv : Bool) :",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv = RecallEmbeddingSsrfDecision.allow_loopback_embed ∨",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv = RecallEmbeddingSsrfDecision.deny_invalid_scheme ∨",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv = RecallEmbeddingSsrfDecision.deny_embedded_credentials ∨",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv = RecallEmbeddingSsrfDecision.deny_non_loopback_host ∨",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv = RecallEmbeddingSsrfDecision.deny_redirects_enabled ∨",
        "    evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv = RecallEmbeddingSsrfDecision.deny_private_doc_non_loopback := by",
        "  cases evaluateRecallEmbeddingSsrfGate schemeOk hasCreds loopbackOk redirOff docPriv <;> decide",
        "",
        "end CnsFormal.RecallEmbeddingSsrfMatrix",
        "",
    ]
    return "\n".join(lines)


def render_wake_on_trigger_gate_matrix_lean() -> str:
    """Export live ``cns_triggers.evaluate_wake_on_gate`` across all 32 finite states."""
    decisions = cns_triggers.WAKE_ON_GATE_DECISIONS

    arms: list[str] = []
    for schema_valid in (False, True):
        for card_is_waiting in (False, True):
            for condition_met in (False, True):
                for is_snoozed in (False, True):
                    for human_confirmed in (False, True):
                        dec = cns_triggers.evaluate_wake_on_gate(
                            schema_valid,
                            card_is_waiting,
                            condition_met,
                            is_snoozed,
                            human_confirmed,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected wake_on gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(schema_valid)}, {_lean_bool(card_is_waiting)}, "
                            f"{_lean_bool(condition_met)}, {_lean_bool(is_snoozed)}, "
                            f"{_lean_bool(human_confirmed)} => WakeOnGateDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_triggers.py",
        "-/",
        "",
        "namespace CnsFormal.WakeOnTriggerGateMatrix",
        "",
        "inductive WakeOnGateDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- `wake_on:` conditional trigger sovereignty gate table exported directly from",
        "    `cns_triggers.evaluate_wake_on_gate` (all 32 finite states). -/",
        "def evaluateWakeOnGate : Bool → Bool → Bool → Bool → Bool → WakeOnGateDecision",
        *arms,
        "",
        "/-- Invalid schema (`schemaValid = false`) ALWAYS returns `deny_invalid_schema`. -/",
        "theorem invalid_schema_always_denied (waiting condMet snoozed confirmed : Bool) :",
        "    evaluateWakeOnGate false waiting condMet snoozed confirmed = WakeOnGateDecision.deny_invalid_schema := by",
        "  cases waiting <;> cases condMet <;> cases snoozed <;> cases confirmed <;> decide",
        "",
        "/-- Valid-schema non-waiting cards (`cardIsWaiting = false`) ALWAYS return `noop_not_waiting`. -/",
        "theorem non_waiting_card_always_noop (condMet snoozed confirmed : Bool) :",
        "    evaluateWakeOnGate true false condMet snoozed confirmed = WakeOnGateDecision.noop_not_waiting := by",
        "  cases condMet <;> cases snoozed <;> cases confirmed <;> decide",
        "",
        "/-- Non-waiting cards (`cardIsWaiting = false`) NEVER surface or allow wake. -/",
        "theorem non_waiting_never_wakes_or_surfaces (schemaValid condMet snoozed confirmed : Bool) :",
        "    evaluateWakeOnGate schemaValid false condMet snoozed confirmed ≠ WakeOnGateDecision.allow_human_wake ∧",
        "    evaluateWakeOnGate schemaValid false condMet snoozed confirmed ≠ WakeOnGateDecision.surface_ready_to_wake := by",
        "  cases schemaValid <;> cases condMet <;> cases snoozed <;> cases confirmed <;> decide",
        "",
        "/-- Snoozed waiting cards (`isSnoozed = true`) ALWAYS return `snoozed_defer`. -/",
        "theorem snoozed_always_deferred (condMet confirmed : Bool) :",
        "    evaluateWakeOnGate true true condMet true confirmed = WakeOnGateDecision.snoozed_defer := by",
        "  cases condMet <;> cases confirmed <;> decide",
        "",
        "/-- Snoozed cards (`isSnoozed = true`) NEVER wake or surface ready-to-wake. -/",
        "theorem snoozed_never_wakes_or_surfaces (schemaValid waiting condMet confirmed : Bool) :",
        "    evaluateWakeOnGate schemaValid waiting condMet true confirmed ≠ WakeOnGateDecision.allow_human_wake ∧",
        "    evaluateWakeOnGate schemaValid waiting condMet true confirmed ≠ WakeOnGateDecision.surface_ready_to_wake := by",
        "  cases schemaValid <;> cases waiting <;> cases condMet <;> cases confirmed <;> decide",
        "",
        "/-- Unconfirmed triggers (`humanConfirmed = false`) NEVER return `allow_human_wake`. -/",
        "theorem unconfirmed_never_allows_human_wake (schemaValid waiting condMet snoozed : Bool) :",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed false ≠ WakeOnGateDecision.allow_human_wake := by",
        "  cases schemaValid <;> cases waiting <;> cases condMet <;> cases snoozed <;> decide",
        "",
        "/-- `allow_human_wake` is impossible unless `humanConfirmed`, `schemaValid`, `waiting`, `condMet`, and `!snoozed`. -/",
        "theorem allow_human_wake_iff (schemaValid waiting condMet snoozed confirmed : Bool) :",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed = WakeOnGateDecision.allow_human_wake ↔",
        "    (confirmed = true ∧ schemaValid = true ∧ waiting = true ∧ condMet = true ∧ snoozed = false) := by",
        "  cases schemaValid <;> cases waiting <;> cases condMet <;> cases snoozed <;> cases confirmed <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 6 `WakeOnGateDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (schemaValid waiting condMet snoozed confirmed : Bool) :",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed = WakeOnGateDecision.deny_invalid_schema ∨",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed = WakeOnGateDecision.noop_not_waiting ∨",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed = WakeOnGateDecision.snoozed_defer ∨",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed = WakeOnGateDecision.waiting_condition_unmet ∨",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed = WakeOnGateDecision.surface_ready_to_wake ∨",
        "    evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed = WakeOnGateDecision.allow_human_wake := by",
        "  cases evaluateWakeOnGate schemaValid waiting condMet snoozed confirmed <;> decide",
        "",
        "end CnsFormal.WakeOnTriggerGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_bakeoff_dispatch_gate_matrix_lean() -> str:
    """Export live ``cns_bakeoff.evaluate_bakeoff_dispatch_gate`` across all 32 finite states."""
    decisions = cns_bakeoff.BAKEOFF_DISPATCH_GATE_DECISIONS

    arms: list[str] = []
    for card_priv in (False, True):
        for ext_runner in (False, True):
            for wt_iso in (False, True):
                for zt_pass in (False, True):
                    for push_req in (False, True):
                        dec = cns_bakeoff.evaluate_bakeoff_dispatch_gate(
                            card_is_private=card_priv,
                            runner_is_external=ext_runner,
                            worktree_isolated=wt_iso,
                            zero_trust_passed=zt_pass,
                            push_or_automerge_requested=push_req,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected bakeoff dispatch gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(card_priv)}, {_lean_bool(ext_runner)}, {_lean_bool(wt_iso)}, "
                            f"{_lean_bool(zt_pass)}, {_lean_bool(push_req)} => BakeoffDispatchDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_bakeoff.py",
        "-/",
        "",
        "namespace CnsFormal.BakeoffDispatchGateMatrix",
        "",
        "inductive BakeoffDispatchDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Role-stack bake-off dispatch gate table exported directly from",
        "    `cns_bakeoff.evaluate_bakeoff_dispatch_gate` (all 32 finite states). -/",
        "def evaluateBakeoffDispatchGate : Bool → Bool → Bool → Bool → Bool → BakeoffDispatchDecision",
        *arms,
        "",
        "/-- `push_or_automerge_requested = true` ALWAYS returns `deny_push_or_automerge_forbidden`. -/",
        "theorem push_or_automerge_always_denied (cardPriv extRunner wtIso ztPass : Bool) :",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass true =",
        "      BakeoffDispatchDecision.deny_push_or_automerge_forbidden := by",
        "  cases cardPriv <;> cases extRunner <;> cases wtIso <;> cases ztPass <;> decide",
        "",
        "/-- Private cards on external runners (`cardPriv = true ∧ extRunner = true`) NEVER allow bakeoff run. -/",
        "theorem private_card_external_runner_always_denied (wtIso ztPass pushReq : Bool) :",
        "    evaluateBakeoffDispatchGate true true wtIso ztPass pushReq ≠",
        "      BakeoffDispatchDecision.allow_bakeoff_run := by",
        "  cases wtIso <;> cases ztPass <;> cases pushReq <;> decide",
        "",
        "/-- Missing worktree isolation (`wtIso = false`) NEVER allows bakeoff run. -/",
        "theorem missing_worktree_isolation_always_denied (cardPriv extRunner ztPass pushReq : Bool) :",
        "    evaluateBakeoffDispatchGate cardPriv extRunner false ztPass pushReq ≠",
        "      BakeoffDispatchDecision.allow_bakeoff_run := by",
        "  cases cardPriv <;> cases extRunner <;> cases ztPass <;> cases pushReq <;> decide",
        "",
        "/-- Failed zero-trust check (`ztPass = false`) NEVER allows bakeoff run. -/",
        "theorem failed_zero_trust_always_denied (cardPriv extRunner wtIso pushReq : Bool) :",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso false pushReq ≠",
        "      BakeoffDispatchDecision.allow_bakeoff_run := by",
        "  cases cardPriv <;> cases extRunner <;> cases wtIso <;> cases pushReq <;> decide",
        "",
        "/-- `allow_bakeoff_run` holds iff not (private ∧ external), worktree-isolated, zero-trust passed, and no push/automerge. -/",
        "theorem allow_bakeoff_run_iff (cardPriv extRunner wtIso ztPass pushReq : Bool) :",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass pushReq = BakeoffDispatchDecision.allow_bakeoff_run ↔",
        "    ((cardPriv = false ∨ extRunner = false) ∧ wtIso = true ∧ ztPass = true ∧ pushReq = false) := by",
        "  cases cardPriv <;> cases extRunner <;> cases wtIso <;> cases ztPass <;> cases pushReq <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 5 `BakeoffDispatchDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (cardPriv extRunner wtIso ztPass pushReq : Bool) :",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass pushReq = BakeoffDispatchDecision.allow_bakeoff_run ∨",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass pushReq = BakeoffDispatchDecision.deny_private_card_external_runner ∨",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass pushReq = BakeoffDispatchDecision.deny_missing_worktree_isolation ∨",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass pushReq = BakeoffDispatchDecision.deny_zero_trust_failed ∨",
        "    evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass pushReq = BakeoffDispatchDecision.deny_push_or_automerge_forbidden := by",
        "  cases evaluateBakeoffDispatchGate cardPriv extRunner wtIso ztPass pushReq <;> decide",
        "",
        "end CnsFormal.BakeoffDispatchGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_otlp_receiver_gate_matrix_lean() -> str:
    """Export live ``cns_finops_parsers.evaluate_otlp_receiver_gate`` across all 64 finite states."""
    decisions = cns_finops_parsers.OTLP_RECEIVER_GATE_DECISIONS

    arms: list[str] = []
    for bind_ok in (False, True):
        for bearer_ok in (False, True):
            for json_ok in (False, True):
                for payload_ok in (False, True):
                    for spans_ok in (False, True):
                        for rate_ok in (False, True):
                            dec = cns_finops_parsers.evaluate_otlp_receiver_gate(
                                bind_ok,
                                bearer_ok,
                                json_ok,
                                payload_ok,
                                spans_ok,
                                rate_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected OTLP receiver gate decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(bind_ok)}, {_lean_bool(bearer_ok)}, {_lean_bool(json_ok)}, "
                                f"{_lean_bool(payload_ok)}, {_lean_bool(spans_ok)}, {_lean_bool(rate_ok)} => "
                                f"OtlpReceiverDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_finops_parsers.py",
        "-/",
        "",
        "namespace CnsFormal.OtlpReceiverGateMatrix",
        "",
        "inductive OtlpReceiverDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Loopback OTLP HTTP/JSON receiver security gate table exported directly from",
        "    `cns_finops_parsers.evaluate_otlp_receiver_gate` (all 64 finite states). -/",
        "def evaluateOtlpReceiverGate : Bool → Bool → Bool → Bool → Bool → Bool → OtlpReceiverDecision",
        *arms,
        "",
        "/-- Non-loopback bind (`bindOk = false`) ALWAYS returns `deny_non_loopback_bind`. -/",
        "theorem non_loopback_bind_always_denied (bearerOk jsonOk payloadOk spansOk rateOk : Bool) :",
        "    evaluateOtlpReceiverGate false bearerOk jsonOk payloadOk spansOk rateOk =",
        "      OtlpReceiverDecision.deny_non_loopback_bind := by",
        "  cases bearerOk <;> cases jsonOk <;> cases payloadOk <;> cases spansOk <;> cases rateOk <;> decide",
        "",
        "/-- Invalid bearer token (`bearerOk = false`) NEVER returns `allow_ingest_metrics`. -/",
        "theorem invalid_bearer_always_denied (bindOk jsonOk payloadOk spansOk rateOk : Bool) :",
        "    evaluateOtlpReceiverGate bindOk false jsonOk payloadOk spansOk rateOk ≠",
        "      OtlpReceiverDecision.allow_ingest_metrics := by",
        "  cases bindOk <;> cases jsonOk <;> cases payloadOk <;> cases spansOk <;> cases rateOk <;> decide",
        "",
        "/-- Non-JSON Content-Type (`jsonOk = false`) NEVER returns `allow_ingest_metrics`. -/",
        "theorem non_json_content_type_always_denied (bindOk bearerOk payloadOk spansOk rateOk : Bool) :",
        "    evaluateOtlpReceiverGate bindOk bearerOk false payloadOk spansOk rateOk ≠",
        "      OtlpReceiverDecision.allow_ingest_metrics := by",
        "  cases bindOk <;> cases bearerOk <;> cases payloadOk <;> cases spansOk <;> cases rateOk <;> decide",
        "",
        "/-- Oversized payload (`payloadOk = false`) NEVER returns `allow_ingest_metrics`. -/",
        "theorem oversized_payload_always_denied (bindOk bearerOk jsonOk spansOk rateOk : Bool) :",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk false spansOk rateOk ≠",
        "      OtlpReceiverDecision.allow_ingest_metrics := by",
        "  cases bindOk <;> cases bearerOk <;> cases jsonOk <;> cases spansOk <;> cases rateOk <;> decide",
        "",
        "/-- Span limit exceeded (`spansOk = false`) NEVER returns `allow_ingest_metrics`. -/",
        "theorem span_limit_exceeded_always_denied (bindOk bearerOk jsonOk payloadOk rateOk : Bool) :",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk false rateOk ≠",
        "      OtlpReceiverDecision.allow_ingest_metrics := by",
        "  cases bindOk <;> cases bearerOk <;> cases jsonOk <;> cases payloadOk <;> cases rateOk <;> decide",
        "",
        "/-- Rate-limited request (`rateOk = false`) NEVER returns `allow_ingest_metrics`. -/",
        "theorem rate_limited_always_denied (bindOk bearerOk jsonOk payloadOk spansOk : Bool) :",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk false ≠",
        "      OtlpReceiverDecision.allow_ingest_metrics := by",
        "  cases bindOk <;> cases bearerOk <;> cases jsonOk <;> cases payloadOk <;> cases spansOk <;> decide",
        "",
        "/-- `allow_ingest_metrics` holds iff all 6 security/resource guards pass. -/",
        "theorem allow_ingest_metrics_iff (bindOk bearerOk jsonOk payloadOk spansOk rateOk : Bool) :",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.allow_ingest_metrics ↔",
        "    (bindOk = true ∧ bearerOk = true ∧ jsonOk = true ∧ payloadOk = true ∧ spansOk = true ∧ rateOk = true) := by",
        "  cases bindOk <;> cases bearerOk <;> cases jsonOk <;> cases payloadOk <;> cases spansOk <;> cases rateOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `OtlpReceiverDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (bindOk bearerOk jsonOk payloadOk spansOk rateOk : Bool) :",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.allow_ingest_metrics ∨",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.deny_non_loopback_bind ∨",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.deny_invalid_bearer_token ∨",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.deny_unsupported_media_type ∨",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.deny_payload_too_large ∨",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.deny_span_limit_exceeded ∨",
        "    evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk = OtlpReceiverDecision.deny_rate_limited := by",
        "  cases evaluateOtlpReceiverGate bindOk bearerOk jsonOk payloadOk spansOk rateOk <;> decide",
        "",
        "end CnsFormal.OtlpReceiverGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_autopilot_capability_gate_matrix_lean() -> str:
    """Export live ``cns_autopilot_kernel.evaluate_autopilot_capability_gate`` across all 64 finite states."""
    decisions = cns_autopilot_kernel.AUTOPILOT_CAPABILITY_GATE_DECISIONS

    arms: list[str] = []
    for profile_valid in (False, True):
        for in_allowlist in (False, True):
            for in_denylist in (False, True):
                for mp_allows in (False, True):
                    for prot_holdout in (False, True):
                        for req_human in (False, True):
                            allowed, dec = cns_autopilot_kernel.evaluate_autopilot_capability_gate(
                                profile_valid=profile_valid,
                                in_allowlist=in_allowlist,
                                in_denylist=in_denylist,
                                master_policy_allows=mp_allows,
                                touches_protected_or_holdout=prot_holdout,
                                requires_human_only=req_human,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected autopilot capability gate decision {dec!r}")
                            if allowed != (dec == "allow_capability"):
                                raise RuntimeError(
                                    f"Inconsistent capability gate tuple ({allowed!r}, {dec!r})"
                                )
                            arms.append(
                                f"  | {_lean_bool(profile_valid)}, {_lean_bool(in_allowlist)}, "
                                f"{_lean_bool(in_denylist)}, {_lean_bool(mp_allows)}, "
                                f"{_lean_bool(prot_holdout)}, {_lean_bool(req_human)} => "
                                f"AutopilotCapabilityDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_autopilot_kernel.py",
        "-/",
        "",
        "namespace CnsFormal.AutopilotCapabilityGateMatrix",
        "",
        "inductive AutopilotCapabilityDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Autopilot Layer-1 capability gate table exported directly from",
        "    `cns_autopilot_kernel.evaluate_autopilot_capability_gate` (all 64 finite states). -/",
        "def evaluateAutopilotCapabilityGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → AutopilotCapabilityDecision",
        *arms,
        "",
        "/-- Invalid or disabled profile (`profileValid = false`) ALWAYS returns `deny_invalid_profile`. -/",
        "theorem invalid_profile_always_denied (inAllow inDeny mpOk protHoldout reqHuman : Bool) :",
        "    evaluateAutopilotCapabilityGate false inAllow inDeny mpOk protHoldout reqHuman =",
        "      AutopilotCapabilityDecision.deny_invalid_profile := by",
        "  cases inAllow <;> cases inDeny <;> cases mpOk <;> cases protHoldout <;> cases reqHuman <;> decide",
        "",
        "/-- Human-only capabilities (`reqHuman = true`) NEVER return `allow_capability`. -/",
        "theorem human_only_always_denied (profOk inAllow inDeny mpOk protHoldout : Bool) :",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout true ≠",
        "      AutopilotCapabilityDecision.allow_capability := by",
        "  cases profOk <;> cases inAllow <;> cases inDeny <;> cases mpOk <;> cases protHoldout <;> decide",
        "",
        "/-- Protected or holdout paths (`protHoldout = true`) NEVER return `allow_capability`. -/",
        "theorem protected_or_holdout_always_denied (profOk inAllow inDeny mpOk reqHuman : Bool) :",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk true reqHuman ≠",
        "      AutopilotCapabilityDecision.allow_capability := by",
        "  cases profOk <;> cases inAllow <;> cases inDeny <;> cases mpOk <;> cases reqHuman <;> decide",
        "",
        "/-- Master policy disallow (`mpOk = false`) NEVER returns `allow_capability`. -/",
        "theorem master_policy_disallow_always_denied (profOk inAllow inDeny protHoldout reqHuman : Bool) :",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny false protHoldout reqHuman ≠",
        "      AutopilotCapabilityDecision.allow_capability := by",
        "  cases profOk <;> cases inAllow <;> cases inDeny <;> cases protHoldout <;> cases reqHuman <;> decide",
        "",
        "/-- Monotonic clamping: explicit denylist (`inDeny = true`) ALWAYS overrides allowlist (`inAllow = true`). -/",
        "theorem explicit_denylist_overrides_allowlist (profOk inAllow mpOk protHoldout reqHuman : Bool) :",
        "    evaluateAutopilotCapabilityGate profOk inAllow true mpOk protHoldout reqHuman ≠",
        "      AutopilotCapabilityDecision.allow_capability := by",
        "  cases profOk <;> cases inAllow <;> cases mpOk <;> cases protHoldout <;> cases reqHuman <;> decide",
        "",
        "/-- Default-deny: capabilities outside the allowlist (`inAllow = false`) NEVER return `allow_capability`. -/",
        "theorem default_deny_not_in_allowlist (profOk inDeny mpOk protHoldout reqHuman : Bool) :",
        "    evaluateAutopilotCapabilityGate profOk false inDeny mpOk protHoldout reqHuman ≠",
        "      AutopilotCapabilityDecision.allow_capability := by",
        "  cases profOk <;> cases inDeny <;> cases mpOk <;> cases protHoldout <;> cases reqHuman <;> decide",
        "",
        "/-- `allow_capability` holds iff profile is valid, allowlisted, not denylisted, master-policy allowed, non-protected, and non-human-only. -/",
        "theorem allow_capability_iff (profOk inAllow inDeny mpOk protHoldout reqHuman : Bool) :",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman =",
        "      AutopilotCapabilityDecision.allow_capability ↔",
        "    (profOk = true ∧ inAllow = true ∧ inDeny = false ∧ mpOk = true ∧ protHoldout = false ∧ reqHuman = false) := by",
        "  cases profOk <;> cases inAllow <;> cases inDeny <;> cases mpOk <;> cases protHoldout <;> cases reqHuman <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `AutopilotCapabilityDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (profOk inAllow inDeny mpOk protHoldout reqHuman : Bool) :",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman = AutopilotCapabilityDecision.allow_capability ∨",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman = AutopilotCapabilityDecision.deny_invalid_profile ∨",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman = AutopilotCapabilityDecision.deny_human_only_capability ∨",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman = AutopilotCapabilityDecision.deny_protected_or_holdout_path ∨",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman = AutopilotCapabilityDecision.deny_master_policy ∨",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman = AutopilotCapabilityDecision.deny_explicit_denylist ∨",
        "    evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman = AutopilotCapabilityDecision.deny_not_in_allowlist := by",
        "  cases evaluateAutopilotCapabilityGate profOk inAllow inDeny mpOk protHoldout reqHuman <;> decide",
        "",
        "end CnsFormal.AutopilotCapabilityGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_budget_pacing_band_gate_matrix_lean() -> str:
    """Export live ``cns_autopilot_kernel.evaluate_budget_pacing_gate`` across all 40 finite states."""
    bands = (*cns_autopilot_kernel.VALID_SPEND_BANDS, "unknown")
    actions = cns_autopilot_kernel.BUDGET_PACING_ACTIONS

    arms: list[str] = []
    for band in bands:
        for is_new_launch in (False, True):
            for ks_active in (False, True):
                for hard_cap in (False, True):
                    action, _reason = cns_autopilot_kernel.evaluate_budget_pacing_gate(
                        spend_band=band,
                        is_new_launch=is_new_launch,
                        is_kill_switch_active=ks_active,
                        hard_cap_breached=hard_cap,
                    )
                    if action not in actions:
                        raise RuntimeError(f"Unexpected budget pacing action {action!r}")
                    arms.append(
                        f"  | SpendBand.{band}, {_lean_bool(is_new_launch)}, "
                        f"{_lean_bool(ks_active)}, {_lean_bool(hard_cap)} => BudgetPacingAction.{action}"
                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_autopilot_kernel.py",
        "-/",
        "",
        "namespace CnsFormal.BudgetPacingBandGateMatrix",
        "",
        "inductive SpendBand where",
        *[f"  | {b}" for b in bands],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive BudgetPacingAction where",
        *[f"  | {a}" for a in actions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Budget-pacing band gate table exported directly from",
        "    `cns_autopilot_kernel.evaluate_budget_pacing_gate` (all 40 finite states). -/",
        "def evaluateBudgetPacingGate : SpendBand → Bool → Bool → Bool → BudgetPacingAction",
        *arms,
        "",
        "/-- Active kill-switch (`killSwitch = true`) ALWAYS returns `hard_halt`. -/",
        "theorem kill_switch_always_hard_halt (band : SpendBand) (isNew hardCap : Bool) :",
        "    evaluateBudgetPacingGate band isNew true hardCap = BudgetPacingAction.hard_halt := by",
        "  cases band <;> cases isNew <;> cases hardCap <;> decide",
        "",
        "/-- Breached hard cap (`hardCap = true`) ALWAYS returns `hard_halt`. -/",
        "theorem hard_cap_breached_always_hard_halt (band : SpendBand) (isNew ks : Bool) :",
        "    evaluateBudgetPacingGate band isNew ks true = BudgetPacingAction.hard_halt := by",
        "  cases band <;> cases isNew <;> cases ks <;> decide",
        "",
        "/-- Red spend band ALWAYS returns `hard_halt`. -/",
        "theorem red_band_always_hard_halt (isNew ks hardCap : Bool) :",
        "    evaluateBudgetPacingGate SpendBand.red isNew ks hardCap = BudgetPacingAction.hard_halt := by",
        "  cases isNew <;> cases ks <;> cases hardCap <;> decide",
        "",
        "/-- Unknown spend band fails closed to `hard_halt`. -/",
        "theorem unknown_band_fails_closed_to_hard_halt (isNew ks hardCap : Bool) :",
        "    evaluateBudgetPacingGate SpendBand.unknown isNew ks hardCap = BudgetPacingAction.hard_halt := by",
        "  cases isNew <;> cases ks <;> cases hardCap <;> decide",
        "",
        "/-- Orange spend band NEVER launches new workers (`isNewLaunch = true` freezes or hard-halts). -/",
        "theorem orange_band_never_launches_new_workers (ks hardCap : Bool) :",
        "    evaluateBudgetPacingGate SpendBand.orange true ks hardCap ≠ BudgetPacingAction.allow_full ∧",
        "    evaluateBudgetPacingGate SpendBand.orange true ks hardCap ≠ BudgetPacingAction.downshift_worker ∧",
        "    evaluateBudgetPacingGate SpendBand.orange true false false = BudgetPacingAction.freeze_new_launches := by",
        "  cases ks <;> cases hardCap <;> decide",
        "",
        "/-- Amber spend band downshifts without halt when kill-switch and hard-cap are clear, and NEVER allows full. -/",
        "theorem amber_band_downshifts_and_never_allows_full (isNew ks hardCap : Bool) :",
        "    evaluateBudgetPacingGate SpendBand.amber isNew false false = BudgetPacingAction.downshift_worker ∧",
        "    evaluateBudgetPacingGate SpendBand.amber isNew ks hardCap ≠ BudgetPacingAction.allow_full := by",
        "  cases isNew <;> cases ks <;> cases hardCap <;> decide",
        "",
        "/-- Green spend band without kill-switch or hard-cap breach ALWAYS returns `allow_full`. -/",
        "theorem green_band_without_halt_allows_full (isNew : Bool) :",
        "    evaluateBudgetPacingGate SpendBand.green isNew false false = BudgetPacingAction.allow_full := by",
        "  cases isNew <;> decide",
        "",
        "/-- `allow_full` holds iff band is `green`, kill-switch is inactive, and hard-cap is not breached. -/",
        "theorem allow_full_iff (band : SpendBand) (isNew ks hardCap : Bool) :",
        "    evaluateBudgetPacingGate band isNew ks hardCap = BudgetPacingAction.allow_full ↔",
        "    (band = SpendBand.green ∧ ks = false ∧ hardCap = false) := by",
        "  cases band <;> cases isNew <;> cases ks <;> cases hardCap <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 4 `BudgetPacingAction` constructors. -/",
        "theorem gate_exhaustive_coverage (band : SpendBand) (isNew ks hardCap : Bool) :",
        "    evaluateBudgetPacingGate band isNew ks hardCap = BudgetPacingAction.allow_full ∨",
        "    evaluateBudgetPacingGate band isNew ks hardCap = BudgetPacingAction.downshift_worker ∨",
        "    evaluateBudgetPacingGate band isNew ks hardCap = BudgetPacingAction.freeze_new_launches ∨",
        "    evaluateBudgetPacingGate band isNew ks hardCap = BudgetPacingAction.hard_halt := by",
        "  cases evaluateBudgetPacingGate band isNew ks hardCap <;> decide",
        "",
        "end CnsFormal.BudgetPacingBandGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_reflex_dispatch_gate_matrix_lean() -> str:
    """Export live ``cns_reflex.evaluate_reflex_dispatch_gate`` across all 256 finite states."""
    decisions = cns_reflex.REFLEX_DISPATCH_GATE_DECISIONS

    arms: list[str] = []
    for board_paused in (False, True):
        for kill_switch in (False, True):
            for budget_ok in (False, True):
                for cooldown_ok in (False, True):
                    for hop_ok in (False, True):
                        for trust_ok in (False, True):
                            for slot_ok in (False, True):
                                for trigger_ok in (False, True):
                                    allowed, dec = cns_reflex.evaluate_reflex_dispatch_gate(
                                        board_paused=board_paused,
                                        kill_switch_active=kill_switch,
                                        budget_band_allows=budget_ok,
                                        cooldown_elapsed=cooldown_ok,
                                        within_hop_limit=hop_ok,
                                        trust_tier_trusted=trust_ok,
                                        within_slot_cap=slot_ok,
                                        trigger_matched=trigger_ok,
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected reflex dispatch decision {dec!r}")
                                    if allowed != (dec == "allow_reflex_wake"):
                                        raise RuntimeError(
                                            f"Inconsistent reflex gate tuple ({allowed!r}, {dec!r})"
                                        )
                                    arms.append(
                                        f"  | {_lean_bool(board_paused)}, {_lean_bool(kill_switch)}, "
                                        f"{_lean_bool(budget_ok)}, {_lean_bool(cooldown_ok)}, "
                                        f"{_lean_bool(hop_ok)}, {_lean_bool(trust_ok)}, "
                                        f"{_lean_bool(slot_ok)}, {_lean_bool(trigger_ok)} => "
                                        f"ReflexDispatchDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_reflex.py",
        "-/",
        "",
        "namespace CnsFormal.ReflexDispatchGateMatrix",
        "",
        "inductive ReflexDispatchDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalReflexDispatchModel",
        "    (boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    ReflexDispatchDecision :=",
        "  match killSwitch, boardPaused, budgetOk, trustOk, hopOk, cooldownOk, slotOk, triggerOk with",
        "  | true, _, _, _, _, _, _, _ => ReflexDispatchDecision.deny_kill_switch",
        "  | false, true, _, _, _, _, _, _ => ReflexDispatchDecision.deny_board_paused",
        "  | false, false, false, _, _, _, _, _ => ReflexDispatchDecision.deny_budget_band",
        "  | false, false, true, false, _, _, _, _ => ReflexDispatchDecision.deny_untrusted_peer",
        "  | false, false, true, true, false, _, _, _ => ReflexDispatchDecision.deny_hop_limit",
        "  | false, false, true, true, true, false, _, _ => ReflexDispatchDecision.deny_cooldown",
        "  | false, false, true, true, true, true, false, _ => ReflexDispatchDecision.deny_slot_cap",
        "  | false, false, true, true, true, true, true, false => ReflexDispatchDecision.deny_no_trigger",
        "  | false, false, true, true, true, true, true, true => ReflexDispatchDecision.allow_reflex_wake",
        "",
        "/-- Local `$0` reflex dispatch gate table exported directly from",
        "    `cns_reflex.evaluate_reflex_dispatch_gate` (all 256 finite states). -/",
        "def evaluateReflexDispatchGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → ReflexDispatchDecision",
        *arms,
        "",
        "private theorem table_eq_model_false_false (budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate false false budgetOk cooldownOk hopOk trustOk slotOk triggerOk =",
        "      evalReflexDispatchModel false false budgetOk cooldownOk hopOk trustOk slotOk triggerOk := by",
        "  cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> rfl",
        "",
        "private theorem table_eq_model_false_true (budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate false true budgetOk cooldownOk hopOk trustOk slotOk triggerOk =",
        "      evalReflexDispatchModel false true budgetOk cooldownOk hopOk trustOk slotOk triggerOk := by",
        "  cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> rfl",
        "",
        "private theorem table_eq_model_true_false (budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate true false budgetOk cooldownOk hopOk trustOk slotOk triggerOk =",
        "      evalReflexDispatchModel true false budgetOk cooldownOk hopOk trustOk slotOk triggerOk := by",
        "  cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> rfl",
        "",
        "private theorem table_eq_model_true_true (budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate true true budgetOk cooldownOk hopOk trustOk slotOk triggerOk =",
        "      evalReflexDispatchModel true true budgetOk cooldownOk hopOk trustOk slotOk triggerOk := by",
        "  cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> rfl",
        "",
        "/-- Exported 256-state table matches `evalReflexDispatchModel` everywhere. -/",
        "theorem table_matches_model",
        "    (boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk =",
        "      evalReflexDispatchModel boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk := by",
        "  cases boardPaused <;> cases killSwitch",
        "  · exact table_eq_model_false_false budgetOk cooldownOk hopOk trustOk slotOk triggerOk",
        "  · exact table_eq_model_false_true budgetOk cooldownOk hopOk trustOk slotOk triggerOk",
        "  · exact table_eq_model_true_false budgetOk cooldownOk hopOk trustOk slotOk triggerOk",
        "  · exact table_eq_model_true_true budgetOk cooldownOk hopOk trustOk slotOk triggerOk",
        "",
        "/-- Active kill-switch (`killSwitch = true`) ALWAYS returns `deny_kill_switch`. -/",
        "theorem kill_switch_always_denied",
        "    (boardPaused budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused true budgetOk cooldownOk hopOk trustOk slotOk triggerOk =",
        "      ReflexDispatchDecision.deny_kill_switch := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Paused board (`boardPaused = true`) NEVER allows reflex wakeup. -/",
        "theorem board_paused_always_denied",
        "    (killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate true killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk ≠",
        "      ReflexDispatchDecision.allow_reflex_wake := by",
        "  rw [table_matches_model]",
        "  cases killSwitch <;> cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> decide",
        "",
        "/-- Orange/Red budget band (`budgetOk = false`) NEVER allows reflex wakeup. -/",
        "theorem disallowed_budget_always_denied",
        "    (boardPaused killSwitch cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch false cooldownOk hopOk trustOk slotOk triggerOk ≠",
        "      ReflexDispatchDecision.allow_reflex_wake := by",
        "  rw [table_matches_model]",
        "  cases boardPaused <;> cases killSwitch <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> decide",
        "",
        "/-- Untrusted or unverified peer (`trustOk = false`) NEVER allows reflex wakeup. -/",
        "theorem untrusted_peer_always_denied",
        "    (boardPaused killSwitch budgetOk cooldownOk hopOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk false slotOk triggerOk ≠",
        "      ReflexDispatchDecision.allow_reflex_wake := by",
        "  rw [table_matches_model]",
        "  cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases slotOk <;> cases triggerOk <;> decide",
        "",
        "/-- Hop limit reached (`hopOk = false`, `hop >= max_reflex_hops`) NEVER allows reflex wakeup. -/",
        "theorem hop_limit_always_denied",
        "    (boardPaused killSwitch budgetOk cooldownOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk false trustOk slotOk triggerOk ≠",
        "      ReflexDispatchDecision.allow_reflex_wake := by",
        "  rw [table_matches_model]",
        "  cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cooldownOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> decide",
        "",
        "/-- Active cooldown (`cooldownOk = false`) NEVER allows reflex wakeup. -/",
        "theorem cooldown_always_denied",
        "    (boardPaused killSwitch budgetOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk false hopOk trustOk slotOk triggerOk ≠",
        "      ReflexDispatchDecision.allow_reflex_wake := by",
        "  rw [table_matches_model]",
        "  cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> decide",
        "",
        "/-- Full slot cap (`slotOk = false`) NEVER allows reflex wakeup. -/",
        "theorem slot_cap_always_denied",
        "    (boardPaused killSwitch budgetOk cooldownOk hopOk trustOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk false triggerOk ≠",
        "      ReflexDispatchDecision.allow_reflex_wake := by",
        "  rw [table_matches_model]",
        "  cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases triggerOk <;> decide",
        "",
        "/-- Unmatched or deduplicated trigger (`triggerOk = false`) NEVER allows reflex wakeup. -/",
        "theorem unmatched_trigger_always_denied",
        "    (boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk false ≠",
        "      ReflexDispatchDecision.allow_reflex_wake := by",
        "  rw [table_matches_model]",
        "  cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> decide",
        "",
        "/-- `allow_reflex_wake` holds iff all 8 safety, budget, trust, hop, cooldown, slot, and trigger preconditions pass. -/",
        "theorem allow_reflex_wake_iff",
        "    (boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk =",
        "      ReflexDispatchDecision.allow_reflex_wake ↔",
        "    (boardPaused = false ∧ killSwitch = false ∧ budgetOk = true ∧ cooldownOk = true ∧",
        "     hopOk = true ∧ trustOk = true ∧ slotOk = true ∧ triggerOk = true) := by",
        "  rw [table_matches_model]",
        "  cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cooldownOk <;> cases hopOk <;> cases trustOk <;> cases slotOk <;> cases triggerOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `ReflexDispatchDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk : Bool) :",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.allow_reflex_wake ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_kill_switch ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_board_paused ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_budget_band ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_untrusted_peer ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_hop_limit ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_cooldown ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_slot_cap ∨",
        "    evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk = ReflexDispatchDecision.deny_no_trigger := by",
        "  cases evaluateReflexDispatchGate boardPaused killSwitch budgetOk cooldownOk hopOk trustOk slotOk triggerOk <;> decide",
        "",
        "end CnsFormal.ReflexDispatchGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_admitted_skill_promotion_gate_matrix_lean() -> str:
    """Export live ``cns_skills.evaluate_admitted_skill_gate`` across all 64 finite states."""
    decisions = cns_skills.ADMITTED_SKILL_GATE_DECISIONS

    arms: list[str] = []
    for has_receipt in (False, True):
        for bakeoff_ok in (False, True):
            for trust_ok in (False, True):
                for sha_ok in (False, True):
                    for touches_layer1 in (False, True):
                        for human_or_local in (False, True):
                            allowed, dec = cns_skills.evaluate_admitted_skill_gate(
                                has_verify_receipt=has_receipt,
                                bakeoff_improved=bakeoff_ok,
                                trust_scan_clean=trust_ok,
                                sha256_pinned=sha_ok,
                                touches_layer1_or_policy=touches_layer1,
                                human_approved_or_local_only=human_or_local,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected admitted skill gate decision {dec!r}")
                            if allowed != (dec == "allow_admit_skill"):
                                raise RuntimeError(
                                    f"Inconsistent admitted skill gate tuple ({allowed!r}, {dec!r})"
                                )
                            arms.append(
                                f"  | {_lean_bool(has_receipt)}, {_lean_bool(bakeoff_ok)}, "
                                f"{_lean_bool(trust_ok)}, {_lean_bool(sha_ok)}, "
                                f"{_lean_bool(touches_layer1)}, {_lean_bool(human_or_local)} => "
                                f"AdmittedSkillDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_skills.py",
        "-/",
        "",
        "namespace CnsFormal.AdmittedSkillPromotionGateMatrix",
        "",
        "inductive AdmittedSkillDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Admitted Skill & Rule Library promotion gate table exported directly from",
        "    `cns_skills.evaluate_admitted_skill_gate` (all 64 finite states). -/",
        "def evaluateAdmittedSkillGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → AdmittedSkillDecision",
        *arms,
        "",
        "/-- Layer-1 or policy mutation (`touchesLayer1 = true`) ALWAYS returns `deny_layer1_immutable`. -/",
        "theorem layer1_mutation_always_denied (hasRec bakeOk trustOk shaOk humanOrLocal : Bool) :",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk true humanOrLocal =",
        "      AdmittedSkillDecision.deny_layer1_immutable := by",
        "  cases hasRec <;> cases bakeOk <;> cases trustOk <;> cases shaOk <;> cases humanOrLocal <;> decide",
        "",
        "/-- Failed trust scan (`trustOk = false`) NEVER admits a skill. -/",
        "theorem failed_trust_scan_never_admits (hasRec bakeOk shaOk touchesLayer1 humanOrLocal : Bool) :",
        "    evaluateAdmittedSkillGate hasRec bakeOk false shaOk touchesLayer1 humanOrLocal ≠",
        "      AdmittedSkillDecision.allow_admit_skill := by",
        "  cases hasRec <;> cases bakeOk <;> cases shaOk <;> cases touchesLayer1 <;> cases humanOrLocal <;> decide",
        "",
        "/-- Missing verification receipt (`hasRec = false`) NEVER admits a skill. -/",
        "theorem missing_verify_receipt_never_admits (bakeOk trustOk shaOk touchesLayer1 humanOrLocal : Bool) :",
        "    evaluateAdmittedSkillGate false bakeOk trustOk shaOk touchesLayer1 humanOrLocal ≠",
        "      AdmittedSkillDecision.allow_admit_skill := by",
        "  cases bakeOk <;> cases trustOk <;> cases shaOk <;> cases touchesLayer1 <;> cases humanOrLocal <;> decide",
        "",
        "/-- Non-improving bake-off (`bakeOk = false`) NEVER admits a skill. -/",
        "theorem non_improving_bakeoff_never_admits (hasRec trustOk shaOk touchesLayer1 humanOrLocal : Bool) :",
        "    evaluateAdmittedSkillGate hasRec false trustOk shaOk touchesLayer1 humanOrLocal ≠",
        "      AdmittedSkillDecision.allow_admit_skill := by",
        "  cases hasRec <;> cases trustOk <;> cases shaOk <;> cases touchesLayer1 <;> cases humanOrLocal <;> decide",
        "",
        "/-- Unpinned SHA-256 (`shaOk = false`) NEVER admits a skill. -/",
        "theorem unpinned_sha256_never_admits (hasRec bakeOk trustOk touchesLayer1 humanOrLocal : Bool) :",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk false touchesLayer1 humanOrLocal ≠",
        "      AdmittedSkillDecision.allow_admit_skill := by",
        "  cases hasRec <;> cases bakeOk <;> cases trustOk <;> cases touchesLayer1 <;> cases humanOrLocal <;> decide",
        "",
        "/-- Unapproved non-local skill (`humanOrLocal = false`) NEVER admits a skill. -/",
        "theorem unapproved_non_local_never_admits (hasRec bakeOk trustOk shaOk touchesLayer1 : Bool) :",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 false ≠",
        "      AdmittedSkillDecision.allow_admit_skill := by",
        "  cases hasRec <;> cases bakeOk <;> cases trustOk <;> cases shaOk <;> cases touchesLayer1 <;> decide",
        "",
        "/-- `allow_admit_skill` holds iff verified, bakeoff-improved, trust-clean, SHA-256-pinned, non-Layer-1, and approved/local. -/",
        "theorem allow_admit_skill_iff (hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal : Bool) :",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal =",
        "      AdmittedSkillDecision.allow_admit_skill ↔",
        "    (hasRec = true ∧ bakeOk = true ∧ trustOk = true ∧ shaOk = true ∧ touchesLayer1 = false ∧ humanOrLocal = true) := by",
        "  cases hasRec <;> cases bakeOk <;> cases trustOk <;> cases shaOk <;> cases touchesLayer1 <;> cases humanOrLocal <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `AdmittedSkillDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal : Bool) :",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal = AdmittedSkillDecision.allow_admit_skill ∨",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal = AdmittedSkillDecision.deny_layer1_immutable ∨",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal = AdmittedSkillDecision.deny_trust_trap ∨",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal = AdmittedSkillDecision.deny_missing_verify_receipt ∨",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal = AdmittedSkillDecision.deny_no_bakeoff_improvement ∨",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal = AdmittedSkillDecision.deny_unpinned_sha256 ∨",
        "    evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal = AdmittedSkillDecision.deny_requires_human_approval := by",
        "  cases evaluateAdmittedSkillGate hasRec bakeOk trustOk shaOk touchesLayer1 humanOrLocal <;> decide",
        "",
        "end CnsFormal.AdmittedSkillPromotionGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_autopilot_dispatch_gate_matrix_lean() -> str:
    """Export live ``cns_autopilot_kernel.evaluate_autopilot_dispatch_gate`` across all 256 finite states."""
    decisions = cns_autopilot_kernel.AUTOPILOT_DISPATCH_GATE_DECISIONS

    arms: list[str] = []
    for mod_enabled in (False, True):
        for board_paused in (False, True):
            for kill_switch in (False, True):
                for budget_ok in (False, True):
                    for card_ready in (False, True):
                        for wt_iso in (False, True):
                            for cap_ok in (False, True):
                                for profile_ok in (False, True):
                                    allowed, dec = cns_autopilot_kernel.evaluate_autopilot_dispatch_gate(
                                        module_enabled=mod_enabled,
                                        board_paused=board_paused,
                                        kill_switch_active=kill_switch,
                                        budget_allows_launch=budget_ok,
                                        card_ready_unclaimed=card_ready,
                                        worktree_isolated=wt_iso,
                                        within_concurrency_cap=cap_ok,
                                        profile_allows_card=profile_ok,
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected autopilot dispatch decision {dec!r}")
                                    if allowed != (dec == "allow_dispatch"):
                                        raise RuntimeError(
                                            f"Inconsistent autopilot dispatch tuple ({allowed!r}, {dec!r})"
                                        )
                                    arms.append(
                                        f"  | {_lean_bool(mod_enabled)}, {_lean_bool(board_paused)}, "
                                        f"{_lean_bool(kill_switch)}, {_lean_bool(budget_ok)}, "
                                        f"{_lean_bool(card_ready)}, {_lean_bool(wt_iso)}, "
                                        f"{_lean_bool(cap_ok)}, {_lean_bool(profile_ok)} => "
                                        f"AutopilotDispatchDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_autopilot_kernel.py",
        "-/",
        "",
        "namespace CnsFormal.AutopilotDispatchGateMatrix",
        "",
        "inductive AutopilotDispatchDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalAutopilotDispatchModel",
        "    (modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    AutopilotDispatchDecision :=",
        "  match modEnabled, killSwitch, boardPaused, budgetOk, wtIso, capOk, cardReady, profileOk with",
        "  | false, _, _, _, _, _, _, _ => AutopilotDispatchDecision.deny_module_disabled",
        "  | true, true, _, _, _, _, _, _ => AutopilotDispatchDecision.deny_kill_switch_active",
        "  | true, false, true, _, _, _, _, _ => AutopilotDispatchDecision.deny_board_paused",
        "  | true, false, false, false, _, _, _, _ => AutopilotDispatchDecision.deny_budget_blocked",
        "  | true, false, false, true, false, _, _, _ => AutopilotDispatchDecision.deny_missing_worktree_isolation",
        "  | true, false, false, true, true, false, _, _ => AutopilotDispatchDecision.deny_concurrency_cap",
        "  | true, false, false, true, true, true, false, _ => AutopilotDispatchDecision.deny_card_not_ready_or_claimed",
        "  | true, false, false, true, true, true, true, false => AutopilotDispatchDecision.deny_profile_disallows_card",
        "  | true, false, false, true, true, true, true, true => AutopilotDispatchDecision.allow_dispatch",
        "",
        "/-- Autopilot worker dispatch gate table exported directly from",
        "    `cns_autopilot_kernel.evaluate_autopilot_dispatch_gate` (all 256 finite states). -/",
        "def evaluateAutopilotDispatchGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → AutopilotDispatchDecision",
        *arms,
        "",
        "private theorem table_eq_model_false_false (killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate false false killSwitch budgetOk cardReady wtIso capOk profileOk =",
        "      evalAutopilotDispatchModel false false killSwitch budgetOk cardReady wtIso capOk profileOk := by",
        "  cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> rfl",
        "",
        "private theorem table_eq_model_false_true (killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate false true killSwitch budgetOk cardReady wtIso capOk profileOk =",
        "      evalAutopilotDispatchModel false true killSwitch budgetOk cardReady wtIso capOk profileOk := by",
        "  cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> rfl",
        "",
        "private theorem table_eq_model_true_false (killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate true false killSwitch budgetOk cardReady wtIso capOk profileOk =",
        "      evalAutopilotDispatchModel true false killSwitch budgetOk cardReady wtIso capOk profileOk := by",
        "  cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> rfl",
        "",
        "private theorem table_eq_model_true_true (killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate true true killSwitch budgetOk cardReady wtIso capOk profileOk =",
        "      evalAutopilotDispatchModel true true killSwitch budgetOk cardReady wtIso capOk profileOk := by",
        "  cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> rfl",
        "",
        "/-- Exported 256-state table matches `evalAutopilotDispatchModel` everywhere. -/",
        "theorem table_matches_model",
        "    (modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk =",
        "      evalAutopilotDispatchModel modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk := by",
        "  cases modEnabled <;> cases boardPaused",
        "  · exact table_eq_model_false_false killSwitch budgetOk cardReady wtIso capOk profileOk",
        "  · exact table_eq_model_false_true killSwitch budgetOk cardReady wtIso capOk profileOk",
        "  · exact table_eq_model_true_false killSwitch budgetOk cardReady wtIso capOk profileOk",
        "  · exact table_eq_model_true_true killSwitch budgetOk cardReady wtIso capOk profileOk",
        "",
        "/-- Disabled module (`modEnabled = false`) ALWAYS returns `deny_module_disabled`. -/",
        "theorem module_disabled_always_denied",
        "    (boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate false boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk =",
        "      AutopilotDispatchDecision.deny_module_disabled := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Active kill-switch (`killSwitch = true`) NEVER allows dispatch. -/",
        "theorem kill_switch_always_denied",
        "    (modEnabled boardPaused budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused true budgetOk cardReady wtIso capOk profileOk ≠",
        "      AutopilotDispatchDecision.allow_dispatch := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases boardPaused <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> decide",
        "",
        "/-- Paused board (`boardPaused = true`) NEVER allows dispatch. -/",
        "theorem board_paused_always_denied",
        "    (modEnabled killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled true killSwitch budgetOk cardReady wtIso capOk profileOk ≠",
        "      AutopilotDispatchDecision.allow_dispatch := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> decide",
        "",
        "/-- Blocked budget (`budgetOk = false`) NEVER allows dispatch. -/",
        "theorem budget_blocked_always_denied",
        "    (modEnabled boardPaused killSwitch cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch false cardReady wtIso capOk profileOk ≠",
        "      AutopilotDispatchDecision.allow_dispatch := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases boardPaused <;> cases killSwitch <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> decide",
        "",
        "/-- Missing worktree isolation (`wtIso = false`) NEVER allows dispatch. -/",
        "theorem missing_worktree_isolation_always_denied",
        "    (modEnabled boardPaused killSwitch budgetOk cardReady capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady false capOk profileOk ≠",
        "      AutopilotDispatchDecision.allow_dispatch := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases capOk <;> cases profileOk <;> decide",
        "",
        "/-- Full concurrency cap (`capOk = false`) NEVER allows dispatch. -/",
        "theorem concurrency_cap_always_denied",
        "    (modEnabled boardPaused killSwitch budgetOk cardReady wtIso profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso false profileOk ≠",
        "      AutopilotDispatchDecision.allow_dispatch := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases profileOk <;> decide",
        "",
        "/-- Claimed or unready card (`cardReady = false`) NEVER allows dispatch. -/",
        "theorem card_not_ready_or_claimed_always_denied",
        "    (modEnabled boardPaused killSwitch budgetOk wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk false wtIso capOk profileOk ≠",
        "      AutopilotDispatchDecision.allow_dispatch := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases wtIso <;> cases capOk <;> cases profileOk <;> decide",
        "",
        "/-- Disallowed profile (`profileOk = false`) NEVER allows dispatch. -/",
        "theorem disallowed_profile_always_denied",
        "    (modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk false ≠",
        "      AutopilotDispatchDecision.allow_dispatch := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> decide",
        "",
        "/-- `allow_dispatch` holds iff module is enabled, board unpaused, kill-switch inactive, budget allows, card ready, worktree isolated, within cap, and profile allows. -/",
        "theorem allow_dispatch_iff",
        "    (modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk =",
        "      AutopilotDispatchDecision.allow_dispatch ↔",
        "    (modEnabled = true ∧ boardPaused = false ∧ killSwitch = false ∧ budgetOk = true ∧",
        "     cardReady = true ∧ wtIso = true ∧ capOk = true ∧ profileOk = true) := by",
        "  rw [table_matches_model]",
        "  cases modEnabled <;> cases boardPaused <;> cases killSwitch <;> cases budgetOk <;> cases cardReady <;> cases wtIso <;> cases capOk <;> cases profileOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `AutopilotDispatchDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk : Bool) :",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.allow_dispatch ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_module_disabled ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_kill_switch_active ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_board_paused ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_budget_blocked ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_missing_worktree_isolation ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_concurrency_cap ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_card_not_ready_or_claimed ∨",
        "    evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk = AutopilotDispatchDecision.deny_profile_disallows_card := by",
        "  cases evaluateAutopilotDispatchGate modEnabled boardPaused killSwitch budgetOk cardReady wtIso capOk profileOk <;> decide",
        "",
        "end CnsFormal.AutopilotDispatchGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_inbox_quarantine_gate_matrix_lean() -> str:
    """Export live ``cns_intake.evaluate_inbox_quarantine_gate`` across all 48 finite states."""
    trust_tiers = cns_intake.VALID_INTAKE_TRUST_TIERS
    actors = cns_intake.VALID_INTAKE_ACTORS
    decisions = cns_intake.INBOX_QUARANTINE_GATE_DECISIONS

    arms: list[str] = []
    for is_triage in (False, True):
        for auto_disp in (False, True):
            for tier in trust_tiers:
                for promoted in (False, True):
                    for actor in actors:
                        dec = cns_intake.evaluate_inbox_quarantine_gate(
                            is_triage_inbox=is_triage,
                            auto_dispatch=auto_disp,
                            trust_tier=tier,
                            human_promoted=promoted,
                            actor=actor,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected inbox quarantine gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(is_triage)}, {_lean_bool(auto_disp)}, "
                            f"TrustTier.{tier}, {_lean_bool(promoted)}, IntakeActor.{actor} "
                            f"=> InboxQuarantineDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_intake.py",
        "-/",
        "",
        "namespace CnsFormal.InboxQuarantineGateMatrix",
        "",
        "inductive TrustTier where",
        *[f"  | {t}" for t in trust_tiers],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive IntakeActor where",
        *[f"  | {a}" for a in actors],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive InboxQuarantineDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Inbox quarantine gate table exported directly from",
        "    `cns_intake.evaluate_inbox_quarantine_gate` (all 48 finite states). -/",
        "def evaluateInboxQuarantineGate :",
        "    Bool → Bool → TrustTier → Bool → IntakeActor → InboxQuarantineDecision",
        *arms,
        "",
        "/-- Human triage actors (`human_triage`) are always permitted to perform triage actions. -/",
        "theorem human_triage_always_allowed (isTriage autoDisp : Bool) (tier : TrustTier) (promoted : Bool) :",
        "    evaluateInboxQuarantineGate isTriage autoDisp tier promoted IntakeActor.human_triage =",
        "      InboxQuarantineDecision.allow_triage_action := by",
        "  cases isTriage <;> cases autoDisp <;> cases tier <;> cases promoted <;> decide",
        "",
        "/-- Coding workers (`coding_worker`) NEVER receive `allow_triage_action`. -/",
        "theorem coding_worker_never_triage_action (isTriage autoDisp : Bool) (tier : TrustTier) (promoted : Bool) :",
        "    evaluateInboxQuarantineGate isTriage autoDisp tier promoted IntakeActor.coding_worker ≠",
        "      InboxQuarantineDecision.allow_triage_action := by",
        "  cases isTriage <;> cases autoDisp <;> cases tier <;> cases promoted <;> decide",
        "",
        "/-- Stream #1 (`is_triage_inbox = true`) ALWAYS denies coding workers even if `auto_dispatch = true`. -/",
        "theorem triage_inbox_always_denies_coding_worker (autoDisp : Bool) (tier : TrustTier) (promoted : Bool) :",
        "    evaluateInboxQuarantineGate true autoDisp tier promoted IntakeActor.coding_worker =",
        "      InboxQuarantineDecision.deny_quarantined := by",
        "  cases autoDisp <;> cases tier <;> cases promoted <;> decide",
        "",
        "/-- Non-auto-dispatch streams/cards (`auto_dispatch = false`) ALWAYS deny coding workers. -/",
        "theorem auto_dispatch_false_always_denies_coding_worker (isTriage : Bool) (tier : TrustTier) (promoted : Bool) :",
        "    evaluateInboxQuarantineGate isTriage false tier promoted IntakeActor.coding_worker =",
        "      InboxQuarantineDecision.deny_quarantined := by",
        "  cases isTriage <;> cases tier <;> cases promoted <;> decide",
        "",
        "/-- Unpromoted `untrusted_external` drops ALWAYS deny coding workers even outside `triage_inbox`. -/",
        "theorem unpromoted_untrusted_always_denies_coding_worker (isTriage autoDisp : Bool) :",
        "    evaluateInboxQuarantineGate isTriage autoDisp TrustTier.untrusted_external false IntakeActor.coding_worker =",
        "      InboxQuarantineDecision.deny_quarantined := by",
        "  cases isTriage <;> cases autoDisp <;> decide",
        "",
        "/-- `allow_dispatch` holds iff actor is `coding_worker`, not in `triage_inbox`, `auto_dispatch = true`, and not unpromoted `untrusted_external`. -/",
        "theorem allow_dispatch_iff (isTriage autoDisp : Bool) (tier : TrustTier) (promoted : Bool) (actor : IntakeActor) :",
        "    evaluateInboxQuarantineGate isTriage autoDisp tier promoted actor = InboxQuarantineDecision.allow_dispatch ↔",
        "    (actor = IntakeActor.coding_worker ∧ isTriage = false ∧ autoDisp = true ∧",
        "     (tier ≠ TrustTier.untrusted_external ∨ promoted = true)) := by",
        "  cases isTriage <;> cases autoDisp <;> cases tier <;> cases promoted <;> cases actor <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 3 `InboxQuarantineDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (isTriage autoDisp : Bool) (tier : TrustTier) (promoted : Bool) (actor : IntakeActor) :",
        "    evaluateInboxQuarantineGate isTriage autoDisp tier promoted actor = InboxQuarantineDecision.allow_triage_action ∨",
        "    evaluateInboxQuarantineGate isTriage autoDisp tier promoted actor = InboxQuarantineDecision.allow_dispatch ∨",
        "    evaluateInboxQuarantineGate isTriage autoDisp tier promoted actor = InboxQuarantineDecision.deny_quarantined := by",
        "  cases evaluateInboxQuarantineGate isTriage autoDisp tier promoted actor <;> decide",
        "",
        "end CnsFormal.InboxQuarantineGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_email_intake_gate_matrix_lean() -> str:
    """Export live ``cns_intake.evaluate_email_intake_gate`` across all 64 finite states."""
    decisions = cns_intake.EMAIL_INTAKE_GATE_DECISIONS

    arms: list[str] = []
    for auth_ok in (False, True):
        for sender_ok in (False, True):
            for acct_ok in (False, True):
                for not_rep in (False, True):
                    for dest_ok in (False, True):
                        for size_ok in (False, True):
                            dec = cns_intake.evaluate_email_intake_gate(
                                auth_passed=auth_ok,
                                sender_allowlisted=sender_ok,
                                account_repo_matched=acct_ok,
                                not_replayed=not_rep,
                                dest_gitignored_private=dest_ok,
                                size_within_cap=size_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected email intake gate decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(auth_ok)}, {_lean_bool(sender_ok)}, "
                                f"{_lean_bool(acct_ok)}, {_lean_bool(not_rep)}, "
                                f"{_lean_bool(dest_ok)}, {_lean_bool(size_ok)} => "
                                f"EmailIntakeDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_intake.py",
        "-/",
        "",
        "namespace CnsFormal.EmailIntakeGateMatrix",
        "",
        "inductive EmailIntakeDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Email-to-quarantined-inbox intake gate table exported directly from",
        "    `cns_intake.evaluate_email_intake_gate` (all 64 finite states). -/",
        "def evaluateEmailIntakeGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → EmailIntakeDecision",
        *arms,
        "",
        "/-- Failed email/HMAC auth (`authPassed = false`) ALWAYS returns `deny_auth_failed`. -/",
        "theorem auth_failed_always_denied (senderOk acctOk notRep destOk sizeOk : Bool) :",
        "    evaluateEmailIntakeGate false senderOk acctOk notRep destOk sizeOk =",
        "      EmailIntakeDecision.deny_auth_failed := by",
        "  cases senderOk <;> cases acctOk <;> cases notRep <;> cases destOk <;> cases sizeOk <;> decide",
        "",
        "/-- Unlisted sender (`senderOk = false`) NEVER ingests. -/",
        "theorem unlisted_sender_never_ingests (authOk acctOk notRep destOk sizeOk : Bool) :",
        "    evaluateEmailIntakeGate authOk false acctOk notRep destOk sizeOk ≠",
        "      EmailIntakeDecision.allow_quarantine_ingest := by",
        "  cases authOk <;> cases acctOk <;> cases notRep <;> cases destOk <;> cases sizeOk <;> decide",
        "",
        "/-- Mismatched account/repo alias (`acctOk = false`) NEVER ingests. -/",
        "theorem account_repo_mismatch_never_ingests (authOk senderOk notRep destOk sizeOk : Bool) :",
        "    evaluateEmailIntakeGate authOk senderOk false notRep destOk sizeOk ≠",
        "      EmailIntakeDecision.allow_quarantine_ingest := by",
        "  cases authOk <;> cases senderOk <;> cases notRep <;> cases destOk <;> cases sizeOk <;> decide",
        "",
        "/-- Replayed message ID/nonce (`notRep = false`) NEVER ingests. -/",
        "theorem replayed_message_never_ingests (authOk senderOk acctOk destOk sizeOk : Bool) :",
        "    evaluateEmailIntakeGate authOk senderOk acctOk false destOk sizeOk ≠",
        "      EmailIntakeDecision.allow_quarantine_ingest := by",
        "  cases authOk <;> cases senderOk <;> cases acctOk <;> cases destOk <;> cases sizeOk <;> decide",
        "",
        "/-- Non-gitignored/non-private destination (`destOk = false`) NEVER ingests. -/",
        "theorem non_private_dest_never_ingests (authOk senderOk acctOk notRep sizeOk : Bool) :",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep false sizeOk ≠",
        "      EmailIntakeDecision.allow_quarantine_ingest := by",
        "  cases authOk <;> cases senderOk <;> cases acctOk <;> cases notRep <;> cases sizeOk <;> decide",
        "",
        "/-- Oversized body (`sizeOk = false`) NEVER ingests. -/",
        "theorem oversize_body_never_ingests (authOk senderOk acctOk notRep destOk : Bool) :",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk false ≠",
        "      EmailIntakeDecision.allow_quarantine_ingest := by",
        "  cases authOk <;> cases senderOk <;> cases acctOk <;> cases notRep <;> cases destOk <;> decide",
        "",
        "/-- `allow_quarantine_ingest` holds iff all 6 email intake preconditions hold. -/",
        "theorem allow_quarantine_ingest_iff (authOk senderOk acctOk notRep destOk sizeOk : Bool) :",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk =",
        "      EmailIntakeDecision.allow_quarantine_ingest ↔",
        "    (authOk = true ∧ senderOk = true ∧ acctOk = true ∧ notRep = true ∧ destOk = true ∧ sizeOk = true) := by",
        "  cases authOk <;> cases senderOk <;> cases acctOk <;> cases notRep <;> cases destOk <;> cases sizeOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `EmailIntakeDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (authOk senderOk acctOk notRep destOk sizeOk : Bool) :",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk = EmailIntakeDecision.allow_quarantine_ingest ∨",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk = EmailIntakeDecision.deny_auth_failed ∨",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk = EmailIntakeDecision.deny_sender_not_allowlisted ∨",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk = EmailIntakeDecision.deny_account_repo_mismatch ∨",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk = EmailIntakeDecision.deny_replayed ∨",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk = EmailIntakeDecision.deny_dest_not_gitignored_private ∨",
        "    evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk = EmailIntakeDecision.deny_size_over_cap := by",
        "  cases evaluateEmailIntakeGate authOk senderOk acctOk notRep destOk sizeOk <;> decide",
        "",
        "end CnsFormal.EmailIntakeGateMatrix",
        "",
    ]
    return "\n".join(lines)


STALE_LOCK_GATE_DECISIONS: tuple[str, ...] = (
    "allow_unlink_stale_lock",
    "deny_missing_explicit_fix_flag",
    "deny_not_in_lock_allowlist",
    "deny_symlink_or_hardlink",
    "deny_lock_too_fresh",
    "deny_active_writer_or_probe_error",
    "deny_inode_changed_toctou",
)


def render_stale_lock_remediation_gate_matrix_lean() -> str:
    """Export live ``cns_doctor.evaluate_stale_lock_gate`` across all 64 finite states."""
    decisions = STALE_LOCK_GATE_DECISIONS

    arms: list[str] = []
    for explicit_fix in (False, True):
        for in_allowlist in (False, True):
            for no_sym_hard in (False, True):
                for age_ok in (False, True):
                    for no_writer in (False, True):
                        for inode_ok in (False, True):
                            dec = cns_doctor.evaluate_stale_lock_gate(
                                explicit_fix_flag=explicit_fix,
                                in_lock_allowlist=in_allowlist,
                                no_symlink_or_hardlink=no_sym_hard,
                                age_ge_120s=age_ok,
                                no_active_writer=no_writer,
                                inode_matched=inode_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected stale lock gate decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(explicit_fix)}, {_lean_bool(in_allowlist)}, "
                                f"{_lean_bool(no_sym_hard)}, {_lean_bool(age_ok)}, "
                                f"{_lean_bool(no_writer)}, {_lean_bool(inode_ok)} => "
                                f"StaleLockDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_doctor.py",
        "-/",
        "",
        "namespace CnsFormal.StaleLockRemediationGateMatrix",
        "",
        "inductive StaleLockDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- DOC-18 stale Git lockfile remediation gate exported directly from",
        "    `cns_doctor.evaluate_stale_lock_gate` (all 64 finite states). -/",
        "def evaluateStaleLockGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → StaleLockDecision",
        *arms,
        "",
        "/-- Missing `--fix-stale-locks` (`explicitFix = false`) ALWAYS returns `deny_missing_explicit_fix_flag`. -/",
        "theorem missing_explicit_fix_flag_always_denied (allowlist noSymHard ageOk noWriter inodeOk : Bool) :",
        "    evaluateStaleLockGate false allowlist noSymHard ageOk noWriter inodeOk =",
        "      StaleLockDecision.deny_missing_explicit_fix_flag := by",
        "  cases allowlist <;> cases noSymHard <;> cases ageOk <;> cases noWriter <;> cases inodeOk <;> decide",
        "",
        "/-- Non-allowlisted path (`allowlist = false`) NEVER unlinks. -/",
        "theorem non_allowlisted_path_never_unlinked (explicitFix noSymHard ageOk noWriter inodeOk : Bool) :",
        "    evaluateStaleLockGate explicitFix false noSymHard ageOk noWriter inodeOk ≠",
        "      StaleLockDecision.allow_unlink_stale_lock := by",
        "  cases explicitFix <;> cases noSymHard <;> cases ageOk <;> cases noWriter <;> cases inodeOk <;> decide",
        "",
        "/-- Symlink or hardlink (`noSymHard = false`) NEVER unlinks. -/",
        "theorem symlink_or_hardlink_never_unlinked (explicitFix allowlist ageOk noWriter inodeOk : Bool) :",
        "    evaluateStaleLockGate explicitFix allowlist false ageOk noWriter inodeOk ≠",
        "      StaleLockDecision.allow_unlink_stale_lock := by",
        "  cases explicitFix <;> cases allowlist <;> cases ageOk <;> cases noWriter <;> cases inodeOk <;> decide",
        "",
        "/-- Fresh lock (`ageOk = false`) NEVER unlinks. -/",
        "theorem fresh_lock_never_unlinked (explicitFix allowlist noSymHard noWriter inodeOk : Bool) :",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard false noWriter inodeOk ≠",
        "      StaleLockDecision.allow_unlink_stale_lock := by",
        "  cases explicitFix <;> cases allowlist <;> cases noSymHard <;> cases noWriter <;> cases inodeOk <;> decide",
        "",
        "/-- Active writer or probe failure (`noWriter = false`) NEVER unlinks. -/",
        "theorem active_writer_never_unlinked (explicitFix allowlist noSymHard ageOk inodeOk : Bool) :",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk false inodeOk ≠",
        "      StaleLockDecision.allow_unlink_stale_lock := by",
        "  cases explicitFix <;> cases allowlist <;> cases noSymHard <;> cases ageOk <;> cases inodeOk <;> decide",
        "",
        "/-- TOCTOU inode/mtime drift (`inodeOk = false`) NEVER unlinks. -/",
        "theorem toctou_inode_drift_never_unlinked (explicitFix allowlist noSymHard ageOk noWriter : Bool) :",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter false ≠",
        "      StaleLockDecision.allow_unlink_stale_lock := by",
        "  cases explicitFix <;> cases allowlist <;> cases noSymHard <;> cases ageOk <;> cases noWriter <;> decide",
        "",
        "/-- `allow_unlink_stale_lock` holds iff all 6 DOC-18 preconditions hold. -/",
        "theorem allow_unlink_stale_lock_iff (explicitFix allowlist noSymHard ageOk noWriter inodeOk : Bool) :",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk =",
        "      StaleLockDecision.allow_unlink_stale_lock ↔",
        "    (explicitFix = true ∧ allowlist = true ∧ noSymHard = true ∧ ageOk = true ∧ noWriter = true ∧ inodeOk = true) := by",
        "  cases explicitFix <;> cases allowlist <;> cases noSymHard <;> cases ageOk <;> cases noWriter <;> cases inodeOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `StaleLockDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (explicitFix allowlist noSymHard ageOk noWriter inodeOk : Bool) :",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk = StaleLockDecision.allow_unlink_stale_lock ∨",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk = StaleLockDecision.deny_missing_explicit_fix_flag ∨",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk = StaleLockDecision.deny_not_in_lock_allowlist ∨",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk = StaleLockDecision.deny_symlink_or_hardlink ∨",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk = StaleLockDecision.deny_lock_too_fresh ∨",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk = StaleLockDecision.deny_active_writer_or_probe_error ∨",
        "    evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk = StaleLockDecision.deny_inode_changed_toctou := by",
        "  cases evaluateStaleLockGate explicitFix allowlist noSymHard ageOk noWriter inodeOk <;> decide",
        "",
        "end CnsFormal.StaleLockRemediationGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_release_gate_drift_matrix_lean() -> str:
    """Export live ``releases.evaluate_release_formal_qa_gate`` across all 64 finite states."""
    decisions = releases_mod.RELEASE_FORMAL_QA_GATE_DECISIONS

    arms: list[str] = []
    for deps_ok in (False, True):
        for rollback_ok in (False, True):
            for tree_clean in (False, True):
                for receipt_ok in (False, True):
                    for head_ok in (False, True):
                        for cm_ok in (False, True):
                            dec = releases_mod.evaluate_release_formal_qa_gate(
                                deps_ok,
                                rollback_ok,
                                tree_clean,
                                receipt_ok,
                                head_ok,
                                cm_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected release gate decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(deps_ok)}, {_lean_bool(rollback_ok)}, "
                                f"{_lean_bool(tree_clean)}, {_lean_bool(receipt_ok)}, "
                                f"{_lean_bool(head_ok)}, {_lean_bool(cm_ok)} => "
                                f"ReleaseGateDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: modules/releases/releases.py",
        "-/",
        "",
        "namespace CnsFormal.ReleaseGateDriftMatrix",
        "",
        "inductive ReleaseGateDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Release formal QA & HEAD-drift gate exported directly from",
        "    `modules.releases.releases.evaluate_release_formal_qa_gate` (all 64 finite states). -/",
        "def evaluateReleaseFormalQaGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → ReleaseGateDecision",
        *arms,
        "",
        "/-- Open blockers/bugs (`depsBugsClear = false`) ALWAYS returns `deny_open_blockers_or_bugs`. -/",
        "theorem open_blockers_always_denied (rollbackOk treeClean receiptOk headOk cmOk : Bool) :",
        "    evaluateReleaseFormalQaGate false rollbackOk treeClean receiptOk headOk cmOk =",
        "      ReleaseGateDecision.deny_open_blockers_or_bugs := by",
        "  cases rollbackOk <;> cases treeClean <;> cases receiptOk <;> cases headOk <;> cases cmOk <;> decide",
        "",
        "/-- Missing rollback plan (`rollbackOk = false`) NEVER allows release. -/",
        "theorem missing_rollback_never_allows_release (depsOk treeClean receiptOk headOk cmOk : Bool) :",
        "    evaluateReleaseFormalQaGate depsOk false treeClean receiptOk headOk cmOk ≠",
        "      ReleaseGateDecision.allow_release := by",
        "  cases depsOk <;> cases treeClean <;> cases receiptOk <;> cases headOk <;> cases cmOk <;> decide",
        "",
        "/-- Dirty working tree (`treeClean = false`) NEVER allows release. -/",
        "theorem dirty_tree_never_allows_release (depsOk rollbackOk receiptOk headOk cmOk : Bool) :",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk false receiptOk headOk cmOk ≠",
        "      ReleaseGateDecision.allow_release := by",
        "  cases depsOk <;> cases rollbackOk <;> cases receiptOk <;> cases headOk <;> cases cmOk <;> decide",
        "",
        "/-- Invalid or missing verify receipt (`receiptOk = false`) NEVER allows release. -/",
        "theorem invalid_receipt_never_allows_release (depsOk rollbackOk treeClean headOk cmOk : Bool) :",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean false headOk cmOk ≠",
        "      ReleaseGateDecision.allow_release := by",
        "  cases depsOk <;> cases rollbackOk <;> cases treeClean <;> cases headOk <;> cases cmOk <;> decide",
        "",
        "/-- Post-verification HEAD drift (`headOk = false`) NEVER allows release. -/",
        "theorem head_drift_never_allows_release (depsOk rollbackOk treeClean receiptOk cmOk : Bool) :",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk false cmOk ≠",
        "      ReleaseGateDecision.allow_release := by",
        "  cases depsOk <;> cases rollbackOk <;> cases treeClean <;> cases receiptOk <;> cases cmOk <;> decide",
        "",
        "/-- Missing cross-model sign-off (`cmOk = false`) NEVER allows release. -/",
        "theorem missing_cross_model_never_allows_release (depsOk rollbackOk treeClean receiptOk headOk : Bool) :",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk false ≠",
        "      ReleaseGateDecision.allow_release := by",
        "  cases depsOk <;> cases rollbackOk <;> cases treeClean <;> cases receiptOk <;> cases headOk <;> decide",
        "",
        "/-- `allow_release` holds iff all 6 release formal QA & HEAD-drift preconditions hold. -/",
        "theorem allow_release_iff (depsOk rollbackOk treeClean receiptOk headOk cmOk : Bool) :",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk =",
        "      ReleaseGateDecision.allow_release ↔",
        "    (depsOk = true ∧ rollbackOk = true ∧ treeClean = true ∧ receiptOk = true ∧ headOk = true ∧ cmOk = true) := by",
        "  cases depsOk <;> cases rollbackOk <;> cases treeClean <;> cases receiptOk <;> cases headOk <;> cases cmOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `ReleaseGateDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (depsOk rollbackOk treeClean receiptOk headOk cmOk : Bool) :",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk = ReleaseGateDecision.allow_release ∨",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk = ReleaseGateDecision.deny_open_blockers_or_bugs ∨",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk = ReleaseGateDecision.deny_missing_rollback_plan ∨",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk = ReleaseGateDecision.deny_dirty_working_tree ∨",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk = ReleaseGateDecision.deny_invalid_or_missing_receipt ∨",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk = ReleaseGateDecision.deny_post_verification_head_drift ∨",
        "    evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk = ReleaseGateDecision.deny_missing_cross_model_signoff := by",
        "  cases evaluateReleaseFormalQaGate depsOk rollbackOk treeClean receiptOk headOk cmOk <;> decide",
        "",
        "end CnsFormal.ReleaseGateDriftMatrix",
        "",
    ]
    return "\n".join(lines)


def render_factory_apply_policy_matrix_lean() -> str:
    """Export live ``cns_factory.evaluate_factory_apply_gate`` across all 64 finite states."""
    decisions = cns_factory.FACTORY_APPLY_GATE_DECISIONS

    arms: list[str] = []
    for schema_ok in (False, True):
        for within_mp in (False, True):
            for pres_human in (False, True):
                for pres_prot in (False, True):
                    for no_exec in (False, True):
                        for no_sec in (False, True):
                            dec = cns_factory.evaluate_factory_apply_gate(
                                schema_valid=schema_ok,
                                within_master_policy=within_mp,
                                preserves_human_only=pres_human,
                                preserves_protected_paths=pres_prot,
                                no_forbidden_exec_keys=no_exec,
                                no_embedded_secrets=no_sec,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected factory apply decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(schema_ok)}, {_lean_bool(within_mp)}, "
                                f"{_lean_bool(pres_human)}, {_lean_bool(pres_prot)}, "
                                f"{_lean_bool(no_exec)}, {_lean_bool(no_sec)} => "
                                f"FactoryApplyDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_factory.py",
        "-/",
        "",
        "namespace CnsFormal.FactoryApplyPolicyMatrix",
        "",
        "inductive FactoryApplyDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- `cns_factory.yaml` compiler apply gate exported directly from",
        "    `cns_factory.evaluate_factory_apply_gate` (all 64 finite states). -/",
        "def evaluateFactoryApplyGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → FactoryApplyDecision",
        *arms,
        "",
        "/-- Invalid schema (`schemaValid = false`) ALWAYS returns `deny_invalid_schema`. -/",
        "theorem invalid_schema_always_denied (withinMp presHuman presProt noExec noSec : Bool) :",
        "    evaluateFactoryApplyGate false withinMp presHuman presProt noExec noSec =",
        "      FactoryApplyDecision.deny_invalid_schema := by",
        "  cases withinMp <;> cases presHuman <;> cases presProt <;> cases noExec <;> cases noSec <;> decide",
        "",
        "/-- Policy exceeding `~/.cns/master_policy.yaml` (`withinMp = false`) NEVER applies. -/",
        "theorem exceeds_master_policy_never_applies (schemaOk presHuman presProt noExec noSec : Bool) :",
        "    evaluateFactoryApplyGate schemaOk false presHuman presProt noExec noSec ≠",
        "      FactoryApplyDecision.allow_factory_apply := by",
        "  cases schemaOk <;> cases presHuman <;> cases presProt <;> cases noExec <;> cases noSec <;> decide",
        "",
        "/-- Weakening `HUMAN_ONLY_CAPABILITIES` (`presHuman = false`) NEVER applies. -/",
        "theorem weakens_human_only_never_applies (schemaOk withinMp presProt noExec noSec : Bool) :",
        "    evaluateFactoryApplyGate schemaOk withinMp false presProt noExec noSec ≠",
        "      FactoryApplyDecision.allow_factory_apply := by",
        "  cases schemaOk <;> cases withinMp <;> cases presProt <;> cases noExec <;> cases noSec <;> decide",
        "",
        "/-- Weakening `DEFAULT_PROTECTED_PATHS` (`presProt = false`) NEVER applies. -/",
        "theorem weakens_protected_paths_never_applies (schemaOk withinMp presHuman noExec noSec : Bool) :",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman false noExec noSec ≠",
        "      FactoryApplyDecision.allow_factory_apply := by",
        "  cases schemaOk <;> cases withinMp <;> cases presHuman <;> cases noExec <;> cases noSec <;> decide",
        "",
        "/-- Forbidden executable keys (`noExec = false`) NEVER applies. -/",
        "theorem forbidden_exec_keys_never_applies (schemaOk withinMp presHuman presProt noSec : Bool) :",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt false noSec ≠",
        "      FactoryApplyDecision.allow_factory_apply := by",
        "  cases schemaOk <;> cases withinMp <;> cases presHuman <;> cases presProt <;> cases noSec <;> decide",
        "",
        "/-- Embedded secrets (`noSec = false`) NEVER applies. -/",
        "theorem embedded_secrets_never_applies (schemaOk withinMp presHuman presProt noExec : Bool) :",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec false ≠",
        "      FactoryApplyDecision.allow_factory_apply := by",
        "  cases schemaOk <;> cases withinMp <;> cases presHuman <;> cases presProt <;> cases noExec <;> decide",
        "",
        "/-- `allow_factory_apply` holds iff all 6 factory apply preconditions hold. -/",
        "theorem allow_factory_apply_iff (schemaOk withinMp presHuman presProt noExec noSec : Bool) :",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec =",
        "      FactoryApplyDecision.allow_factory_apply ↔",
        "    (schemaOk = true ∧ withinMp = true ∧ presHuman = true ∧ presProt = true ∧ noExec = true ∧ noSec = true) := by",
        "  cases schemaOk <;> cases withinMp <;> cases presHuman <;> cases presProt <;> cases noExec <;> cases noSec <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `FactoryApplyDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (schemaOk withinMp presHuman presProt noExec noSec : Bool) :",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec = FactoryApplyDecision.allow_factory_apply ∨",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec = FactoryApplyDecision.deny_invalid_schema ∨",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec = FactoryApplyDecision.deny_exceeds_master_policy ∨",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec = FactoryApplyDecision.deny_weakens_human_only ∨",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec = FactoryApplyDecision.deny_weakens_protected_paths ∨",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec = FactoryApplyDecision.deny_forbidden_exec_keys ∨",
        "    evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec = FactoryApplyDecision.deny_embedded_secrets := by",
        "  cases evaluateFactoryApplyGate schemaOk withinMp presHuman presProt noExec noSec <;> decide",
        "",
        "end CnsFormal.FactoryApplyPolicyMatrix",
        "",
    ]
    return "\n".join(lines)


def render_outbound_reply_gate_matrix_lean() -> str:
    """Export live ``cns_v19_gates.evaluate_outbound_reply_gate`` across all 288 finite states."""
    actors = cns_v19_gates.VALID_OUTBOUND_ACTORS
    channels = cns_v19_gates.VALID_OUTBOUND_CHANNELS
    visibilities = cns_v19_gates.VALID_OUTBOUND_VISIBILITIES
    decisions = cns_v19_gates.OUTBOUND_REPLY_GATE_DECISIONS

    vis_ctors = {"public": "vis_public", "private": "vis_private"}
    arms: list[str] = []
    for actor in actors:
        for human_app in (False, True):
            for toctou_ok in (False, True):
                for rate_ok in (False, True):
                    for redacted in (False, True):
                        for channel in channels:
                            for vis in visibilities:
                                dec = cns_v19_gates.evaluate_outbound_reply_gate(
                                    actor=actor,
                                    human_approved=human_app,
                                    toctou_hash_matched=toctou_ok,
                                    rate_fuse_ok=rate_ok,
                                    privacy_redacted=redacted,
                                    channel=channel,
                                    visibility=vis,
                                )
                                if dec not in decisions:
                                    raise RuntimeError(f"Unexpected outbound reply decision {dec!r}")
                                arms.append(
                                    f"  | OutboundActor.{actor}, {_lean_bool(human_app)}, "
                                    f"{_lean_bool(toctou_ok)}, {_lean_bool(rate_ok)}, "
                                    f"{_lean_bool(redacted)}, OutboundChannel.{channel}, "
                                    f"OutboundVisibility.{vis_ctors[vis]} => OutboundReplyDecision.{dec}"
                                )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.OutboundReplyGateMatrix",
        "",
        "inductive OutboundActor where",
        *[f"  | {a}" for a in actors],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive OutboundChannel where",
        *[f"  | {c}" for c in channels],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive OutboundVisibility where",
        *[f"  | {vis_ctors[v]}" for v in visibilities],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive OutboundReplyDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalOutboundReplyModel",
        "    (actor : OutboundActor) (humanApp toctouOk rateOk redacted : Bool)",
        "    (channel : OutboundChannel) (vis : OutboundVisibility) : OutboundReplyDecision :=",
        "  match actor, redacted, channel, vis, humanApp, toctouOk, rateOk with",
        "  | OutboundActor.untrusted, _, _, _, _, _, _ => OutboundReplyDecision.deny_untrusted_actor",
        "  | _, false, _, _, _, _, _ => OutboundReplyDecision.deny_privacy_unredacted",
        "  | _, true, OutboundChannel.local_draft, _, _, _, _ => OutboundReplyDecision.allow_draft_only",
        "  | OutboundActor.agent, true, OutboundChannel.github_comment, _, _, _, _ => OutboundReplyDecision.deny_autonomous_live_send",
        "  | OutboundActor.agent, true, OutboundChannel.email, _, _, _, _ => OutboundReplyDecision.deny_autonomous_live_send",
        "  | OutboundActor.human, true, OutboundChannel.github_comment, OutboundVisibility.vis_private, _, _, _ => OutboundReplyDecision.deny_private_on_public_channel",
        "  | OutboundActor.human, true, OutboundChannel.github_comment, OutboundVisibility.vis_public, false, _, _ => OutboundReplyDecision.deny_missing_human_approval",
        "  | OutboundActor.human, true, OutboundChannel.email, _, false, _, _ => OutboundReplyDecision.deny_missing_human_approval",
        "  | OutboundActor.human, true, OutboundChannel.github_comment, OutboundVisibility.vis_public, true, false, _ => OutboundReplyDecision.deny_toctou_hash_mismatch",
        "  | OutboundActor.human, true, OutboundChannel.email, _, true, false, _ => OutboundReplyDecision.deny_toctou_hash_mismatch",
        "  | OutboundActor.human, true, OutboundChannel.github_comment, OutboundVisibility.vis_public, true, true, false => OutboundReplyDecision.deny_rate_fuse_exceeded",
        "  | OutboundActor.human, true, OutboundChannel.email, _, true, true, false => OutboundReplyDecision.deny_rate_fuse_exceeded",
        "  | OutboundActor.human, true, OutboundChannel.github_comment, OutboundVisibility.vis_public, true, true, true => OutboundReplyDecision.allow_live_send",
        "  | OutboundActor.human, true, OutboundChannel.email, _, true, true, true => OutboundReplyDecision.allow_live_send",
        "",
        "/-- Outbound reply & live-send gate exported directly from",
        "    `cns_v19_gates.evaluate_outbound_reply_gate` (all 288 finite states). -/",
        "def evaluateOutboundReplyGate :",
        "    OutboundActor → Bool → Bool → Bool → Bool → OutboundChannel → OutboundVisibility → OutboundReplyDecision",
        *arms,
        "",
        "private theorem table_eq_model_human (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate OutboundActor.human humanApp toctouOk rateOk redacted ch vis =",
        "      evalOutboundReplyModel OutboundActor.human humanApp toctouOk rateOk redacted ch vis := by",
        "  cases humanApp <;> cases toctouOk <;> cases rateOk <;> cases redacted <;> cases ch <;> cases vis <;> rfl",
        "",
        "private theorem table_eq_model_agent (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate OutboundActor.agent humanApp toctouOk rateOk redacted ch vis =",
        "      evalOutboundReplyModel OutboundActor.agent humanApp toctouOk rateOk redacted ch vis := by",
        "  cases humanApp <;> cases toctouOk <;> cases rateOk <;> cases redacted <;> cases ch <;> cases vis <;> rfl",
        "",
        "private theorem table_eq_model_untrusted (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate OutboundActor.untrusted humanApp toctouOk rateOk redacted ch vis =",
        "      evalOutboundReplyModel OutboundActor.untrusted humanApp toctouOk rateOk redacted ch vis := by",
        "  cases humanApp <;> cases toctouOk <;> cases rateOk <;> cases redacted <;> cases ch <;> cases vis <;> rfl",
        "",
        "/-- Exported 288-state table matches `evalOutboundReplyModel` everywhere. -/",
        "theorem table_matches_model (a : OutboundActor) (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis =",
        "      evalOutboundReplyModel a humanApp toctouOk rateOk redacted ch vis := by",
        "  cases a",
        "  · exact table_eq_model_human humanApp toctouOk rateOk redacted ch vis",
        "  · exact table_eq_model_agent humanApp toctouOk rateOk redacted ch vis",
        "  · exact table_eq_model_untrusted humanApp toctouOk rateOk redacted ch vis",
        "",
        "/-- Untrusted actors are ALWAYS denied across all channels and flags. -/",
        "theorem untrusted_actor_always_denied (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate OutboundActor.untrusted humanApp toctouOk rateOk redacted ch vis =",
        "      OutboundReplyDecision.deny_untrusted_actor := by",
        "  rw [table_matches_model]",
        "  cases redacted <;> cases ch <;> cases vis <;> cases humanApp <;> cases toctouOk <;> cases rateOk <;> rfl",
        "",
        "/-- Autonomous agents (`agent`) NEVER perform live external sends regardless of flags. -/",
        "theorem autonomous_agent_never_live_sends (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate OutboundActor.agent humanApp toctouOk rateOk redacted ch vis ≠",
        "      OutboundReplyDecision.allow_live_send := by",
        "  rw [table_matches_model]",
        "  cases humanApp <;> cases toctouOk <;> cases rateOk <;> cases redacted <;> cases ch <;> cases vis <;> decide",
        "",
        "/-- Unredacted payloads (`redacted = false`) NEVER allow live send or draft. -/",
        "theorem unredacted_never_allowed (a : OutboundActor) (humanApp toctouOk rateOk : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk false ch vis ≠ OutboundReplyDecision.allow_live_send ∧",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk false ch vis ≠ OutboundReplyDecision.allow_draft_only := by",
        "  rw [table_matches_model]",
        "  cases a <;> cases humanApp <;> cases toctouOk <;> cases rateOk <;> cases ch <;> cases vis <;> decide",
        "",
        "/-- Missing human approval (`humanApp = false`) NEVER allows live send. -/",
        "theorem unapproved_never_live_sends (a : OutboundActor) (toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate a false toctouOk rateOk redacted ch vis ≠ OutboundReplyDecision.allow_live_send := by",
        "  rw [table_matches_model]",
        "  cases a <;> cases toctouOk <;> cases rateOk <;> cases redacted <;> cases ch <;> cases vis <;> decide",
        "",
        "/-- Drifted TOCTOU digest (`toctouOk = false`) NEVER allows live send. -/",
        "theorem toctou_mismatch_never_live_sends (a : OutboundActor) (humanApp rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate a humanApp false rateOk redacted ch vis ≠ OutboundReplyDecision.allow_live_send := by",
        "  rw [table_matches_model]",
        "  cases a <;> cases humanApp <;> cases rateOk <;> cases redacted <;> cases ch <;> cases vis <;> decide",
        "",
        "/-- Rate-limit fuse exceeded (`rateOk = false`) NEVER allows live send. -/",
        "theorem rate_fuse_exceeded_never_live_sends (a : OutboundActor) (humanApp toctouOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate a humanApp toctouOk false redacted ch vis ≠ OutboundReplyDecision.allow_live_send := by",
        "  rw [table_matches_model]",
        "  cases a <;> cases humanApp <;> cases toctouOk <;> cases redacted <;> cases ch <;> cases vis <;> decide",
        "",
        "/-- Private visibility NEVER posts live onto public `github_comment`. -/",
        "theorem private_visibility_never_posts_to_github_comment (a : OutboundActor) (humanApp toctouOk rateOk redacted : Bool) :",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted OutboundChannel.github_comment OutboundVisibility.vis_private ≠",
        "      OutboundReplyDecision.allow_live_send := by",
        "  rw [table_matches_model]",
        "  cases a <;> cases humanApp <;> cases toctouOk <;> cases rateOk <;> cases redacted <;> decide",
        "",
        "/-- `allow_live_send` holds iff actor is human, live channel, public if GitHub, approved, TOCTOU-matched, rate-ok, and redacted. -/",
        "theorem allow_live_send_iff (a : OutboundActor) (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.allow_live_send ↔",
        "    (a = OutboundActor.human ∧ humanApp = true ∧ toctouOk = true ∧ rateOk = true ∧ redacted = true ∧",
        "     ch ≠ OutboundChannel.local_draft ∧ !(ch = OutboundChannel.github_comment ∧ vis = OutboundVisibility.vis_private)) := by",
        "  rw [table_matches_model]",
        "  cases a <;> cases humanApp <;> cases toctouOk <;> cases rateOk <;> cases redacted <;> cases ch <;> cases vis <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `OutboundReplyDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (a : OutboundActor) (humanApp toctouOk rateOk redacted : Bool) (ch : OutboundChannel) (vis : OutboundVisibility) :",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.allow_live_send ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.allow_draft_only ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.deny_autonomous_live_send ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.deny_missing_human_approval ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.deny_toctou_hash_mismatch ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.deny_rate_fuse_exceeded ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.deny_privacy_unredacted ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.deny_private_on_public_channel ∨",
        "    evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis = OutboundReplyDecision.deny_untrusted_actor := by",
        "  cases evaluateOutboundReplyGate a humanApp toctouOk rateOk redacted ch vis <;> decide",
        "",
        "end CnsFormal.OutboundReplyGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_self_heal_retry_gate_matrix_lean() -> str:
    """Export live ``cns_v19_gates.evaluate_self_heal_retry_gate`` across all 64 finite states."""
    decisions = cns_v19_gates.SELF_HEAL_RETRY_GATE_DECISIONS
    arms: list[str] = []
    for budget_ok in (False, True):
        for distinct_sig in (False, True):
            for mono in (False, True):
                for diff_ok in (False, True):
                    for ks_clear in (False, True):
                        for fr_clear in (False, True):
                            dec = cns_v19_gates.evaluate_self_heal_retry_gate(
                                retry_budget_ok=budget_ok,
                                distinct_signature=distinct_sig,
                                monotonic_progress=mono,
                                diff_within_cap=diff_ok,
                                kill_switch_clear=ks_clear,
                                freeze_clear=fr_clear,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected self-heal decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(budget_ok)}, {_lean_bool(distinct_sig)}, "
                                f"{_lean_bool(mono)}, {_lean_bool(diff_ok)}, "
                                f"{_lean_bool(ks_clear)}, {_lean_bool(fr_clear)} => "
                                f"SelfHealRetryDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.SelfHealRetryGateMatrix",
        "",
        "inductive SelfHealRetryDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Self-heal retry circuit-breaker gate exported directly from",
        "    `cns_v19_gates.evaluate_self_heal_retry_gate` (all 64 finite states). -/",
        "def evaluateSelfHealRetryGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → SelfHealRetryDecision",
        *arms,
        "",
        "/-- Active kill-switch (`ksClear = false`) ALWAYS denies self-heal retry. -/",
        "theorem kill_switch_always_denied (budgetOk distinctSig mono diffOk frClear : Bool) :",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk false frClear =",
        "      SelfHealRetryDecision.deny_kill_switch_active := by",
        "  cases budgetOk <;> cases distinctSig <;> cases mono <;> cases diffOk <;> cases frClear <;> decide",
        "",
        "/-- Active freeze or rollback fence (`frClear = false`) NEVER allows retry. -/",
        "theorem freeze_or_fence_always_denied (budgetOk distinctSig mono diffOk ksClear : Bool) :",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear false ≠",
        "      SelfHealRetryDecision.allow_self_heal_retry := by",
        "  cases budgetOk <;> cases distinctSig <;> cases mono <;> cases diffOk <;> cases ksClear <;> decide",
        "",
        "/-- Exhausted retry budget (`budgetOk = false`) NEVER allows retry. -/",
        "theorem retry_budget_exhausted_never_retries (distinctSig mono diffOk ksClear frClear : Bool) :",
        "    evaluateSelfHealRetryGate false distinctSig mono diffOk ksClear frClear ≠",
        "      SelfHealRetryDecision.allow_self_heal_retry := by",
        "  cases distinctSig <;> cases mono <;> cases diffOk <;> cases ksClear <;> cases frClear <;> decide",
        "",
        "/-- Identical oscillating signature (`distinctSig = false`) NEVER allows retry. -/",
        "theorem oscillation_repeat_never_retries (budgetOk mono diffOk ksClear frClear : Bool) :",
        "    evaluateSelfHealRetryGate budgetOk false mono diffOk ksClear frClear ≠",
        "      SelfHealRetryDecision.allow_self_heal_retry := by",
        "  cases budgetOk <;> cases mono <;> cases diffOk <;> cases ksClear <;> cases frClear <;> decide",
        "",
        "/-- Non-monotonic test regression (`mono = false`) NEVER allows retry. -/",
        "theorem non_monotonic_regression_never_retries (budgetOk distinctSig diffOk ksClear frClear : Bool) :",
        "    evaluateSelfHealRetryGate budgetOk distinctSig false diffOk ksClear frClear ≠",
        "      SelfHealRetryDecision.allow_self_heal_retry := by",
        "  cases budgetOk <;> cases distinctSig <;> cases diffOk <;> cases ksClear <;> cases frClear <;> decide",
        "",
        "/-- Oversize diff (`diffOk = false`) NEVER allows retry. -/",
        "theorem diff_over_cap_never_retries (budgetOk distinctSig mono ksClear frClear : Bool) :",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono false ksClear frClear ≠",
        "      SelfHealRetryDecision.allow_self_heal_retry := by",
        "  cases budgetOk <;> cases distinctSig <;> cases mono <;> cases ksClear <;> cases frClear <;> decide",
        "",
        "/-- `allow_self_heal_retry` holds iff all 6 retry preconditions hold. -/",
        "theorem allow_self_heal_retry_iff (budgetOk distinctSig mono diffOk ksClear frClear : Bool) :",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear =",
        "      SelfHealRetryDecision.allow_self_heal_retry ↔",
        "    (budgetOk = true ∧ distinctSig = true ∧ mono = true ∧ diffOk = true ∧ ksClear = true ∧ frClear = true) := by",
        "  cases budgetOk <;> cases distinctSig <;> cases mono <;> cases diffOk <;> cases ksClear <;> cases frClear <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `SelfHealRetryDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (budgetOk distinctSig mono diffOk ksClear frClear : Bool) :",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear = SelfHealRetryDecision.allow_self_heal_retry ∨",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear = SelfHealRetryDecision.deny_kill_switch_active ∨",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear = SelfHealRetryDecision.deny_freeze_or_fence_active ∨",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear = SelfHealRetryDecision.deny_retry_budget_exhausted ∨",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear = SelfHealRetryDecision.deny_oscillation_repeat_signature ∨",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear = SelfHealRetryDecision.deny_non_monotonic_regression ∨",
        "    evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear = SelfHealRetryDecision.deny_diff_over_cap := by",
        "  cases evaluateSelfHealRetryGate budgetOk distinctSig mono diffOk ksClear frClear <;> decide",
        "",
        "end CnsFormal.SelfHealRetryGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_auto_pr_gate_matrix_lean() -> str:
    """Export live ``cns_v19_gates.evaluate_auto_pr_gate`` across all 256 finite states."""
    decisions = cns_v19_gates.AUTO_PR_GATE_DECISIONS
    arms: list[str] = []
    for opt_in in (False, True):
        for push_ok in (False, True):
            for branch_ok in (False, True):
                for verify_ok in (False, True):
                    for cm_pass in (False, True):
                        for rate_ok in (False, True):
                            for sec_clean in (False, True):
                                for draft_only in (False, True):
                                    dec = cns_v19_gates.evaluate_auto_pr_gate(
                                        opt_in_enabled=opt_in,
                                        push_policy_allows=push_ok,
                                        autopilot_branch_prefix=branch_ok,
                                        verify_head_fresh=verify_ok,
                                        cross_model_verifier_pass=cm_pass,
                                        rate_fuse_ok=rate_ok,
                                        secrets_clean=sec_clean,
                                        draft_only_no_automerge=draft_only,
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected auto-PR decision {dec!r}")
                                    arms.append(
                                        f"  | {_lean_bool(opt_in)}, {_lean_bool(push_ok)}, "
                                        f"{_lean_bool(branch_ok)}, {_lean_bool(verify_ok)}, "
                                        f"{_lean_bool(cm_pass)}, {_lean_bool(rate_ok)}, "
                                        f"{_lean_bool(sec_clean)}, {_lean_bool(draft_only)} => "
                                        f"AutoPrDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.AutoPrGateMatrix",
        "",
        "inductive AutoPrDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalAutoPrModel",
        "    (optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    AutoPrDecision :=",
        "  match optIn, pushOk, branchOk, draftOnly, secClean, verifyOk, cmPass, rateOk with",
        "  | false, _, _, _, _, _, _, _ => AutoPrDecision.deny_opt_in_disabled",
        "  | true, false, _, _, _, _, _, _ => AutoPrDecision.deny_push_policy_no_push",
        "  | true, true, false, _, _, _, _, _ => AutoPrDecision.deny_invalid_branch_prefix",
        "  | true, true, true, false, _, _, _, _ => AutoPrDecision.deny_non_draft_or_automerge",
        "  | true, true, true, true, false, _, _, _ => AutoPrDecision.deny_secrets_detected",
        "  | true, true, true, true, true, false, _, _ => AutoPrDecision.deny_stale_or_missing_verify",
        "  | true, true, true, true, true, true, false, _ => AutoPrDecision.deny_cross_model_verifier_not_pass",
        "  | true, true, true, true, true, true, true, false => AutoPrDecision.deny_pr_rate_fuse_exceeded",
        "  | true, true, true, true, true, true, true, true => AutoPrDecision.allow_draft_pr",
        "",
        "/-- Guarded Draft Auto-PR gate exported directly from",
        "    `cns_v19_gates.evaluate_auto_pr_gate` (all 256 finite states). -/",
        "def evaluateAutoPrGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → AutoPrDecision",
        *arms,
        "",
        "private theorem table_eq_model_false_false (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate false false branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      evalAutoPrModel false false branchOk verifyOk cmPass rateOk secClean draftOnly := by",
        "  cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> rfl",
        "",
        "private theorem table_eq_model_false_true (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate false true branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      evalAutoPrModel false true branchOk verifyOk cmPass rateOk secClean draftOnly := by",
        "  cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> rfl",
        "",
        "private theorem table_eq_model_true_false (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate true false branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      evalAutoPrModel true false branchOk verifyOk cmPass rateOk secClean draftOnly := by",
        "  cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> rfl",
        "",
        "private theorem table_eq_model_true_true (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate true true branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      evalAutoPrModel true true branchOk verifyOk cmPass rateOk secClean draftOnly := by",
        "  cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> rfl",
        "",
        "/-- Exported 256-state table matches `evalAutoPrModel` everywhere. -/",
        "theorem table_matches_model",
        "    (optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      evalAutoPrModel optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly := by",
        "  cases optIn <;> cases pushOk",
        "  · exact table_eq_model_false_false branchOk verifyOk cmPass rateOk secClean draftOnly",
        "  · exact table_eq_model_false_true branchOk verifyOk cmPass rateOk secClean draftOnly",
        "  · exact table_eq_model_true_false branchOk verifyOk cmPass rateOk secClean draftOnly",
        "  · exact table_eq_model_true_true branchOk verifyOk cmPass rateOk secClean draftOnly",
        "",
        "/-- Disabled Auto-PR opt-in (`optIn = false`) ALWAYS returns `deny_opt_in_disabled`. -/",
        "theorem opt_in_disabled_always_denied (pushOk branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate false pushOk branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      AutoPrDecision.deny_opt_in_disabled := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- `push_policy = no_push` (`pushOk = false`) NEVER opens a PR. -/",
        "theorem push_policy_no_push_never_opens_pr (optIn branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn false branchOk verifyOk cmPass rateOk secClean draftOnly ≠ AutoPrDecision.allow_draft_pr := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> decide",
        "",
        "/-- Branches outside `cns/autopilot/` / `eos/autopilot/` (`branchOk = false`) NEVER open a PR. -/",
        "theorem invalid_branch_prefix_never_opens_pr (optIn pushOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk false verifyOk cmPass rateOk secClean draftOnly ≠ AutoPrDecision.allow_draft_pr := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases pushOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> decide",
        "",
        "/-- Non-draft or auto-merge PRs (`draftOnly = false`) are NEVER allowed. -/",
        "theorem non_draft_or_automerge_never_opens_pr (optIn pushOk branchOk verifyOk cmPass rateOk secClean : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean false ≠ AutoPrDecision.allow_draft_pr := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases pushOk <;> cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> decide",
        "",
        "/-- Secret scan failure (`secClean = false`) NEVER opens a PR. -/",
        "theorem secrets_detected_never_opens_pr (optIn pushOk branchOk verifyOk cmPass rateOk draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk false draftOnly ≠ AutoPrDecision.allow_draft_pr := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases pushOk <;> cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases draftOnly <;> decide",
        "",
        "/-- Stale or missing HEAD verify receipt (`verifyOk = false`) NEVER opens a PR. -/",
        "theorem stale_verify_never_opens_pr (optIn pushOk branchOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk false cmPass rateOk secClean draftOnly ≠ AutoPrDecision.allow_draft_pr := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases pushOk <;> cases branchOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> decide",
        "",
        "/-- Missing Cross-Model Verifier PASS (`cmPass = false`) NEVER opens a PR. -/",
        "theorem cross_model_not_pass_never_opens_pr (optIn pushOk branchOk verifyOk rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk false rateOk secClean draftOnly ≠ AutoPrDecision.allow_draft_pr := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases pushOk <;> cases branchOk <;> cases verifyOk <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> decide",
        "",
        "/-- Exceeded PR rate fuse (`rateOk = false`) NEVER opens a PR. -/",
        "theorem rate_fuse_exceeded_never_opens_pr (optIn pushOk branchOk verifyOk cmPass secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass false secClean draftOnly ≠ AutoPrDecision.allow_draft_pr := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases pushOk <;> cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases secClean <;> cases draftOnly <;> decide",
        "",
        "/-- `allow_draft_pr` holds iff all 8 Auto-PR preconditions hold. -/",
        "theorem allow_draft_pr_iff (optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.allow_draft_pr ↔",
        "    (optIn = true ∧ pushOk = true ∧ branchOk = true ∧ verifyOk = true ∧",
        "     cmPass = true ∧ rateOk = true ∧ secClean = true ∧ draftOnly = true) := by",
        "  rw [table_matches_model]",
        "  cases optIn <;> cases pushOk <;> cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `AutoPrDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.allow_draft_pr ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_opt_in_disabled ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_push_policy_no_push ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_invalid_branch_prefix ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_non_draft_or_automerge ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_secrets_detected ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_stale_or_missing_verify ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_cross_model_verifier_not_pass ∨",
        "    evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.deny_pr_rate_fuse_exceeded := by",
        "  cases evaluateAutoPrGate optIn pushOk branchOk verifyOk cmPass rateOk secClean draftOnly <;> decide",
        "",
        "-- ---------------------------------------------------------------------------",
        "-- v1.9.4 3-Tier push_policy Transport & Auto-PR Gate (1536 states)",
        "-- ---------------------------------------------------------------------------",
        "",
        "inductive PushPolicyTier where",
        *[f"  | {p}" for p in cns_config.VALID_PUSH_POLICIES],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive PushActorRole where",
        "  | orchestrator",
        "  | worker",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalPushPolicyAllowsTransport (pol : PushPolicyTier) (role : PushActorRole) (atExit : Bool) : Bool :=",
        "  match pol, role, atExit with",
        "  | PushPolicyTier.push_on_complete, PushActorRole.orchestrator, true => true",
        "  | _, _, _ => false",
        "",
        "/-- 12-state 3-tier `push_policy` transport table exported directly from",
        "    `cns_config.push_policy_allows_autonomous_push`. -/",
        "def pushPolicyAllowsTransport : PushPolicyTier → PushActorRole → Bool → Bool",
        *[
            f"  | PushPolicyTier.{pol}, PushActorRole.{role}, {_lean_bool(at_exit)} => "
            f"{_lean_bool(cns_config.push_policy_allows_autonomous_push(pol, actor_role=role, at_exit_gate=at_exit))}"
            for pol in cns_config.VALID_PUSH_POLICIES
            for role in ("orchestrator", "worker")
            for at_exit in (False, True)
        ],
        "",
        "theorem push_policy_transport_matches_model (pol : PushPolicyTier) (role : PushActorRole) (atExit : Bool) :",
        "    pushPolicyAllowsTransport pol role atExit = evalPushPolicyAllowsTransport pol role atExit := by",
        "  cases pol <;> cases role <;> cases atExit <;> rfl",
        "",
        "def evalAutoPrV194Model",
        "    (optIn : Bool) (pol : PushPolicyTier) (role : PushActorRole) (atExit : Bool)",
        "    (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) : AutoPrDecision :=",
        "  evalAutoPrModel optIn (evalPushPolicyAllowsTransport pol role atExit)",
        "    branchOk verifyOk cmPass rateOk secClean draftOnly",
        "",
        "/-- 1536-state v1.9.4 Auto-PR gate exported directly from",
        "    `cns_remote_transport.evaluate_auto_pr_gate` across 3-tier `push_policy` and actor roles",
        "    (factored into 6 x 256-state tables). -/",
        *[
            line
            for pol in cns_config.VALID_PUSH_POLICIES
            for role in ("orchestrator", "worker")
            for line in (
                f"def evalAutoPrV194Table_{pol}_{role} :",
                "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → AutoPrDecision",
                *[
                    f"  | {_lean_bool(opt_in)}, {_lean_bool(at_exit)}, "
                    f"{_lean_bool(branch_ok)}, {_lean_bool(verify_ok)}, {_lean_bool(cm_pass)}, "
                    f"{_lean_bool(rate_ok)}, {_lean_bool(sec_clean)}, {_lean_bool(draft_only)} => "
                    f"AutoPrDecision.{cns_remote_transport.evaluate_auto_pr_gate(opt_in, True, branch_ok, verify_ok, cm_pass, rate_ok, sec_clean, draft_only, push_policy=pol, actor_role=role, at_exit_gate=at_exit)}"
                    for opt_in in (False, True)
                    for at_exit in (False, True)
                    for branch_ok in (False, True)
                    for verify_ok in (False, True)
                    for cm_pass in (False, True)
                    for rate_ok in (False, True)
                    for sec_clean in (False, True)
                    for draft_only in (False, True)
                ],
                "",
            )
        ],
        "def evaluateAutoPrGateV194",
        "    (optIn : Bool) (pol : PushPolicyTier) (role : PushActorRole) (atExit : Bool)",
        "    (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) : AutoPrDecision :=",
        "  match pol, role with",
        *[
            f"  | PushPolicyTier.{pol}, PushActorRole.{role} => "
            f"evalAutoPrV194Table_{pol}_{role} optIn atExit branchOk verifyOk cmPass rateOk secClean draftOnly"
            for pol in cns_config.VALID_PUSH_POLICIES
            for role in ("orchestrator", "worker")
        ],
        "",
        *[
            line
            for pol in cns_config.VALID_PUSH_POLICIES
            for role in ("orchestrator", "worker")
            for opt_b in ("false", "true")
            for ex_b in ("false", "true")
            for line in (
                f"private theorem table_v194_eq_model_{pol}_{role}_{opt_b}_{ex_b} (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
                f"    evalAutoPrV194Table_{pol}_{role} {opt_b} {ex_b} branchOk verifyOk cmPass rateOk secClean draftOnly =",
                f"      evalAutoPrV194Model {opt_b} PushPolicyTier.{pol} PushActorRole.{role} {ex_b} branchOk verifyOk cmPass rateOk secClean draftOnly := by",
                "  cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> rfl",
                "",
            )
        ],
        "theorem table_v194_matches_model",
        "    (optIn : Bool) (pol : PushPolicyTier) (role : PushActorRole) (atExit : Bool)",
        "    (branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGateV194 optIn pol role atExit branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      evalAutoPrV194Model optIn pol role atExit branchOk verifyOk cmPass rateOk secClean draftOnly := by",
        "  cases pol <;> cases role <;> cases optIn <;> cases atExit",
        *[
            f"  · exact table_v194_eq_model_{pol}_{role}_{opt_b}_{ex_b} branchOk verifyOk cmPass rateOk secClean draftOnly"
            for pol in cns_config.VALID_PUSH_POLICIES
            for role in ("orchestrator", "worker")
            for opt_b in ("false", "true")
            for ex_b in ("false", "true")
        ],
        "",
        "/-- `push_on_release` fails closed identically to `no_push` for autonomous transport. -/",
        "theorem push_on_release_equivalent_to_no_push_transport (role : PushActorRole) (atExit : Bool) :",
        "    pushPolicyAllowsTransport PushPolicyTier.push_on_release role atExit =",
        "      pushPolicyAllowsTransport PushPolicyTier.no_push role atExit := by",
        "  cases role <;> cases atExit <;> rfl",
        "",
        "/-- `push_on_release` fails closed identically to `no_push` across every Auto-PR input state. -/",
        "theorem push_on_release_identical_to_no_push_auto_pr",
        "    (optIn : Bool) (role : PushActorRole) (atExit branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGateV194 optIn PushPolicyTier.push_on_release role atExit branchOk verifyOk cmPass rateOk secClean draftOnly =",
        "      evaluateAutoPrGateV194 optIn PushPolicyTier.no_push role atExit branchOk verifyOk cmPass rateOk secClean draftOnly := by",
        "  rw [table_v194_matches_model, table_v194_matches_model]",
        "  rfl",
        "",
        "/-- `push_on_release` NEVER opens an autonomous PR. -/",
        "theorem push_on_release_never_opens_pr",
        "    (optIn : Bool) (role : PushActorRole) (atExit branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGateV194 optIn PushPolicyTier.push_on_release role atExit branchOk verifyOk cmPass rateOk secClean draftOnly ≠",
        "      AutoPrDecision.allow_draft_pr := by",
        "  rw [table_v194_matches_model]",
        "  cases optIn <;> cases role <;> cases atExit <;> simp [evalAutoPrV194Model, evalPushPolicyAllowsTransport, evalAutoPrModel]",
        "",
        "/-- Leaf/worker actors and non-exit-gate steps NEVER open an Auto-PR even under `push_on_complete`. -/",
        "theorem worker_or_mid_wave_push_on_complete_never_opens_pr",
        "    (optIn : Bool) (role : PushActorRole) (atExit branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    (role = PushActorRole.worker ∨ atExit = false) →",
        "    evaluateAutoPrGateV194 optIn PushPolicyTier.push_on_complete role atExit branchOk verifyOk cmPass rateOk secClean draftOnly ≠",
        "      AutoPrDecision.allow_draft_pr := by",
        "  rw [table_v194_matches_model]",
        "  intro h",
        "  rcases h with rfl | rfl",
        "  · cases optIn <;> simp [evalAutoPrV194Model, evalPushPolicyAllowsTransport, evalAutoPrModel]",
        "  · cases optIn <;> cases role <;> simp [evalAutoPrV194Model, evalPushPolicyAllowsTransport, evalAutoPrModel]",
        "",
        "/-- `allow_draft_pr` on the v1.9.4 gate holds iff opt-in, `push_on_complete`, orchestrator at exit gate, and all safety checks pass. -/",
        "theorem allow_draft_pr_v194_iff",
        "    (optIn : Bool) (pol : PushPolicyTier) (role : PushActorRole)",
        "    (atExit branchOk verifyOk cmPass rateOk secClean draftOnly : Bool) :",
        "    evaluateAutoPrGateV194 optIn pol role atExit branchOk verifyOk cmPass rateOk secClean draftOnly = AutoPrDecision.allow_draft_pr ↔",
        "    (optIn = true ∧ pol = PushPolicyTier.push_on_complete ∧ role = PushActorRole.orchestrator ∧ atExit = true ∧",
        "     branchOk = true ∧ verifyOk = true ∧ cmPass = true ∧ rateOk = true ∧ secClean = true ∧ draftOnly = true) := by",
        "  rw [table_v194_matches_model]",
        "  cases optIn <;> cases pol <;> cases role <;> cases atExit <;> cases branchOk <;> cases verifyOk <;> cases cmPass <;> cases rateOk <;> cases secClean <;> cases draftOnly <;> decide",
        "",
        "end CnsFormal.AutoPrGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_cross_repo_link_gate_matrix_lean() -> str:
    """Export live ``cns_v19_gates.evaluate_cross_repo_link_gate`` across all 64 finite states."""
    decisions = cns_v19_gates.CROSS_REPO_LINK_GATE_DECISIONS
    arms: list[str] = []
    for slug_ok in (False, True):
        for reg_ok in (False, True):
            for sec_ok in (False, True):
                for acyc_ok in (False, True):
                    for no_lock in (False, True):
                        for priv_ok in (False, True):
                            dec = cns_v19_gates.evaluate_cross_repo_link_gate(
                                slug_valid=slug_ok,
                                registered_in_portfolio=reg_ok,
                                repo_security_verified=sec_ok,
                                acyclic_within_depth=acyc_ok,
                                no_foreign_lock=no_lock,
                                opaque_privacy_preserved=priv_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected cross-repo link decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(slug_ok)}, {_lean_bool(reg_ok)}, "
                                f"{_lean_bool(sec_ok)}, {_lean_bool(acyc_ok)}, "
                                f"{_lean_bool(no_lock)}, {_lean_bool(priv_ok)} => "
                                f"CrossRepoLinkDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.CrossRepoLinkGateMatrix",
        "",
        "inductive CrossRepoLinkDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Lock-free cross-repo dependency resolution gate exported directly from",
        "    `cns_v19_gates.evaluate_cross_repo_link_gate` (all 64 finite states). -/",
        "def evaluateCrossRepoLinkGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → CrossRepoLinkDecision",
        *arms,
        "",
        "/-- Invalid slug (`slugOk = false`) ALWAYS returns `deny_invalid_slug`. -/",
        "theorem invalid_slug_always_denied (regOk secOk acycOk noLock privOk : Bool) :",
        "    evaluateCrossRepoLinkGate false regOk secOk acycOk noLock privOk =",
        "      CrossRepoLinkDecision.deny_invalid_slug := by",
        "  cases regOk <;> cases secOk <;> cases acycOk <;> cases noLock <;> cases privOk <;> decide",
        "",
        "/-- Unregistered repo (`regOk = false`) NEVER links. -/",
        "theorem unregistered_repo_never_linked (slugOk secOk acycOk noLock privOk : Bool) :",
        "    evaluateCrossRepoLinkGate slugOk false secOk acycOk noLock privOk ≠",
        "      CrossRepoLinkDecision.allow_cross_repo_link := by",
        "  cases slugOk <;> cases secOk <;> cases acycOk <;> cases noLock <;> cases privOk <;> decide",
        "",
        "/-- Unverified repo security (`secOk = false`) NEVER links. -/",
        "theorem repo_security_failed_never_linked (slugOk regOk acycOk noLock privOk : Bool) :",
        "    evaluateCrossRepoLinkGate slugOk regOk false acycOk noLock privOk ≠",
        "      CrossRepoLinkDecision.allow_cross_repo_link := by",
        "  cases slugOk <;> cases regOk <;> cases acycOk <;> cases noLock <;> cases privOk <;> decide",
        "",
        "/-- Cyclic or depth > 8 graphs (`acycOk = false`) NEVER link. -/",
        "theorem cycle_or_depth_exceeded_never_linked (slugOk regOk secOk noLock privOk : Bool) :",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk false noLock privOk ≠",
        "      CrossRepoLinkDecision.allow_cross_repo_link := by",
        "  cases slugOk <;> cases regOk <;> cases secOk <;> cases noLock <;> cases privOk <;> decide",
        "",
        "/-- Foreign lock acquisition (`noLock = false`) is NEVER allowed. -/",
        "theorem foreign_lock_never_allowed (slugOk regOk secOk acycOk privOk : Bool) :",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk false privOk ≠",
        "      CrossRepoLinkDecision.allow_cross_repo_link := by",
        "  cases slugOk <;> cases regOk <;> cases secOk <;> cases acycOk <;> cases privOk <;> decide",
        "",
        "/-- Opaque privacy violation (`privOk = false`) is NEVER allowed. -/",
        "theorem privacy_leak_never_allowed (slugOk regOk secOk acycOk noLock : Bool) :",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock false ≠",
        "      CrossRepoLinkDecision.allow_cross_repo_link := by",
        "  cases slugOk <;> cases regOk <;> cases secOk <;> cases acycOk <;> cases noLock <;> decide",
        "",
        "/-- `allow_cross_repo_link` holds iff all 6 cross-repo preconditions hold. -/",
        "theorem allow_cross_repo_link_iff (slugOk regOk secOk acycOk noLock privOk : Bool) :",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk =",
        "      CrossRepoLinkDecision.allow_cross_repo_link ↔",
        "    (slugOk = true ∧ regOk = true ∧ secOk = true ∧ acycOk = true ∧ noLock = true ∧ privOk = true) := by",
        "  cases slugOk <;> cases regOk <;> cases secOk <;> cases acycOk <;> cases noLock <;> cases privOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `CrossRepoLinkDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (slugOk regOk secOk acycOk noLock privOk : Bool) :",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk = CrossRepoLinkDecision.allow_cross_repo_link ∨",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk = CrossRepoLinkDecision.deny_invalid_slug ∨",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk = CrossRepoLinkDecision.deny_unregistered_repo ∨",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk = CrossRepoLinkDecision.deny_repo_security_failed ∨",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk = CrossRepoLinkDecision.deny_cycle_or_depth_exceeded ∨",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk = CrossRepoLinkDecision.deny_foreign_lock_forbidden ∨",
        "    evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk = CrossRepoLinkDecision.deny_privacy_leak := by",
        "  cases evaluateCrossRepoLinkGate slugOk regOk secOk acycOk noLock privOk <;> decide",
        "",
        "end CnsFormal.CrossRepoLinkGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_knowledge_curation_gate_matrix_lean() -> str:
    """Export live ``cns_v19_gates.evaluate_knowledge_curation_gate`` across all 64 finite states."""
    decisions = cns_v19_gates.KNOWLEDGE_CURATION_GATE_DECISIONS
    arms: list[str] = []
    for priv_ok in (False, True):
        for evid_ok in (False, True):
            for no_l1 in (False, True):
                for ttl_ok in (False, True):
                    for not_quar in (False, True):
                        for schema_ok in (False, True):
                            dec = cns_v19_gates.evaluate_knowledge_curation_gate(
                                privacy_policy_ok=priv_ok,
                                evidence_present=evid_ok,
                                no_layer1_target=no_l1,
                                ttl_valid=ttl_ok,
                                not_quarantined=not_quar,
                                schema_valid=schema_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected knowledge curation decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(priv_ok)}, {_lean_bool(evid_ok)}, "
                                f"{_lean_bool(no_l1)}, {_lean_bool(ttl_ok)}, "
                                f"{_lean_bool(not_quar)}, {_lean_bool(schema_ok)} => "
                                f"KnowledgeCurationDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.KnowledgeCurationGateMatrix",
        "",
        "inductive KnowledgeCurationDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Knowledge Factory curation gate exported directly from",
        "    `cns_v19_gates.evaluate_knowledge_curation_gate` (all 64 finite states). -/",
        "def evaluateKnowledgeCurationGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → KnowledgeCurationDecision",
        *arms,
        "",
        "/-- Invalid schema (`schemaOk = false`) ALWAYS returns `deny_invalid_schema`. -/",
        "theorem invalid_schema_always_denied (privOk evidOk noL1 ttlOk notQuar : Bool) :",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar false =",
        "      KnowledgeCurationDecision.deny_invalid_schema := by",
        "  cases privOk <;> cases evidOk <;> cases noL1 <;> cases ttlOk <;> cases notQuar <;> decide",
        "",
        "/-- Layer-1 immutable targets (`noL1 = false`) are NEVER allowed. -/",
        "theorem layer1_target_never_allowed (privOk evidOk ttlOk notQuar schemaOk : Bool) :",
        "    evaluateKnowledgeCurationGate privOk evidOk false ttlOk notQuar schemaOk ≠",
        "      KnowledgeCurationDecision.allow_knowledge_curation := by",
        "  cases privOk <;> cases evidOk <;> cases ttlOk <;> cases notQuar <;> cases schemaOk <;> decide",
        "",
        "/-- Privacy policy violations (`privOk = false`, e.g. public `data_access`) NEVER curate. -/",
        "theorem privacy_violation_never_allowed (evidOk noL1 ttlOk notQuar schemaOk : Bool) :",
        "    evaluateKnowledgeCurationGate false evidOk noL1 ttlOk notQuar schemaOk ≠",
        "      KnowledgeCurationDecision.allow_knowledge_curation := by",
        "  cases evidOk <;> cases noL1 <;> cases ttlOk <;> cases notQuar <;> cases schemaOk <;> decide",
        "",
        "/-- Quarantined sources (`notQuar = false`) NEVER curate. -/",
        "theorem quarantined_source_never_allowed (privOk evidOk noL1 ttlOk schemaOk : Bool) :",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk false schemaOk ≠",
        "      KnowledgeCurationDecision.allow_knowledge_curation := by",
        "  cases privOk <;> cases evidOk <;> cases noL1 <;> cases ttlOk <;> cases schemaOk <;> decide",
        "",
        "/-- Missing evidence (`evidOk = false`) NEVER curates. -/",
        "theorem missing_evidence_never_allowed (privOk noL1 ttlOk notQuar schemaOk : Bool) :",
        "    evaluateKnowledgeCurationGate privOk false noL1 ttlOk notQuar schemaOk ≠",
        "      KnowledgeCurationDecision.allow_knowledge_curation := by",
        "  cases privOk <;> cases noL1 <;> cases ttlOk <;> cases notQuar <;> cases schemaOk <;> decide",
        "",
        "/-- Expired or invalid TTL (`ttlOk = false`) NEVER curates. -/",
        "theorem ttl_expired_never_allowed (privOk evidOk noL1 notQuar schemaOk : Bool) :",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 false notQuar schemaOk ≠",
        "      KnowledgeCurationDecision.allow_knowledge_curation := by",
        "  cases privOk <;> cases evidOk <;> cases noL1 <;> cases notQuar <;> cases schemaOk <;> decide",
        "",
        "/-- `allow_knowledge_curation` holds iff all 6 curation preconditions hold. -/",
        "theorem allow_knowledge_curation_iff (privOk evidOk noL1 ttlOk notQuar schemaOk : Bool) :",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk =",
        "      KnowledgeCurationDecision.allow_knowledge_curation ↔",
        "    (privOk = true ∧ evidOk = true ∧ noL1 = true ∧ ttlOk = true ∧ notQuar = true ∧ schemaOk = true) := by",
        "  cases privOk <;> cases evidOk <;> cases noL1 <;> cases ttlOk <;> cases notQuar <;> cases schemaOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `KnowledgeCurationDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (privOk evidOk noL1 ttlOk notQuar schemaOk : Bool) :",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk = KnowledgeCurationDecision.allow_knowledge_curation ∨",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk = KnowledgeCurationDecision.deny_invalid_schema ∨",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk = KnowledgeCurationDecision.deny_layer1_immutable_target ∨",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk = KnowledgeCurationDecision.deny_privacy_policy_violation ∨",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk = KnowledgeCurationDecision.deny_quarantined_source ∨",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk = KnowledgeCurationDecision.deny_missing_evidence ∨",
        "    evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk = KnowledgeCurationDecision.deny_ttl_expired_or_invalid := by",
        "  cases evaluateKnowledgeCurationGate privOk evidOk noL1 ttlOk notQuar schemaOk <;> decide",
        "",
        "end CnsFormal.KnowledgeCurationGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_mandate_enforcement_gate_matrix_lean() -> str:
    """Export live 25-pair ``combine_verdicts`` lattice and 160-state ``evaluate_mandate_enforcement_gate``."""
    verdicts = cns_v19_gates.VALID_MANDATE_VERDICTS
    decisions = cns_v19_gates.MANDATE_ENFORCEMENT_DECISIONS

    combine_arms: list[str] = []
    for va in verdicts:
        for vb in verdicts:
            joined = cns_v19_gates.combine_verdicts(va, vb)
            if joined not in verdicts:
                raise RuntimeError(f"Unexpected combine_verdicts outcome {joined!r}")
            combine_arms.append(
                f"  | MandateVerdict.{va}, MandateVerdict.{vb} => MandateVerdict.{joined}"
            )

    gate_arms: list[str] = []
    for verdict in verdicts:
        for layer0_ok in (False, True):
            for parse_ok in (False, True):
                for shadow in (False, True):
                    for cosign in (False, True):
                        for human_app in (False, True):
                            dec = cns_v19_gates.evaluate_mandate_enforcement_gate(
                                combined_verdict=verdict,
                                layer0_or_const_clear=layer0_ok,
                                policy_valid_no_parse_err=parse_ok,
                                shadow_mode=shadow,
                                cosign_present=cosign,
                                human_approved=human_app,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected mandate enforcement decision {dec!r}")
                            gate_arms.append(
                                f"  | MandateVerdict.{verdict}, {_lean_bool(layer0_ok)}, "
                                f"{_lean_bool(parse_ok)}, {_lean_bool(shadow)}, "
                                f"{_lean_bool(cosign)}, {_lean_bool(human_app)} => "
                                f"MandateEnforcementDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.MandateEnforcementGateMatrix",
        "",
        "inductive MandateVerdict where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def verdictRank : MandateVerdict → Nat",
        "  | MandateVerdict.allow => 0",
        "  | MandateVerdict.draft_only => 1",
        "  | MandateVerdict.require_cosign => 2",
        "  | MandateVerdict.hold_for_human => 3",
        "  | MandateVerdict.deny => 4",
        "",
        "/-- 25-pair monotonic verdict lattice exported directly from `cns_v19_gates.combine_verdicts`. -/",
        "def combineVerdicts : MandateVerdict → MandateVerdict → MandateVerdict",
        *combine_arms,
        "",
        "theorem combine_commutative (a b : MandateVerdict) :",
        "    combineVerdicts a b = combineVerdicts b a := by",
        "  cases a <;> cases b <;> rfl",
        "",
        "theorem combine_idempotent (a : MandateVerdict) :",
        "    combineVerdicts a a = a := by",
        "  cases a <;> rfl",
        "",
        "theorem combine_associative (a b c : MandateVerdict) :",
        "    combineVerdicts (combineVerdicts a b) c = combineVerdicts a (combineVerdicts b c) := by",
        "  cases a <;> cases b <;> cases c <;> rfl",
        "",
        "theorem deny_dominates (a : MandateVerdict) :",
        "    combineVerdicts MandateVerdict.deny a = MandateVerdict.deny ∧",
        "    combineVerdicts a MandateVerdict.deny = MandateVerdict.deny := by",
        "  cases a <;> decide",
        "",
        "theorem allow_identity (a : MandateVerdict) :",
        "    combineVerdicts MandateVerdict.allow a = a ∧",
        "    combineVerdicts a MandateVerdict.allow = a := by",
        "  cases a <;> decide",
        "",
        "theorem combine_monotonic (a b : MandateVerdict) :",
        "    verdictRank a ≤ verdictRank (combineVerdicts a b) ∧",
        "    verdictRank b ≤ verdictRank (combineVerdicts a b) := by",
        "  cases a <;> cases b <;> decide",
        "",
        "inductive MandateEnforcementDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalMandateEnforcementModel",
        "    (v : MandateVerdict) (layer0Ok parseOk shadow cosign humanApp : Bool) :",
        "    MandateEnforcementDecision :=",
        "  if !parseOk then MandateEnforcementDecision.deny_policy_parse_or_fail_closed",
        "  else if !layer0Ok then MandateEnforcementDecision.deny_constitutional_or_layer0_wall",
        "  else if shadow then MandateEnforcementDecision.shadow_observe_only",
        "  else match v with",
        "  | MandateVerdict.deny => MandateEnforcementDecision.deny_policy_rule",
        "  | MandateVerdict.hold_for_human => if humanApp then MandateEnforcementDecision.execute_allowed else MandateEnforcementDecision.block_hold_for_human",
        "  | MandateVerdict.require_cosign => if (cosign || humanApp) then MandateEnforcementDecision.execute_allowed else MandateEnforcementDecision.block_require_cosign",
        "  | MandateVerdict.draft_only => MandateEnforcementDecision.execute_draft_only",
        "  | MandateVerdict.allow => MandateEnforcementDecision.execute_allowed",
        "",
        "/-- 160-state mandate enforcement gate exported directly from",
        "    `cns_v19_gates.evaluate_mandate_enforcement_gate`. -/",
        "def evaluateMandateEnforcementGate :",
        "    MandateVerdict → Bool → Bool → Bool → Bool → Bool → MandateEnforcementDecision",
        *gate_arms,
        "",
        *[
            line
            for v in verdicts
            for line in (
                f"private theorem table_eq_model_{v} (layer0Ok parseOk shadow cosign humanApp : Bool) :",
                f"    evaluateMandateEnforcementGate MandateVerdict.{v} layer0Ok parseOk shadow cosign humanApp =",
                f"      evalMandateEnforcementModel MandateVerdict.{v} layer0Ok parseOk shadow cosign humanApp := by",
                "  cases layer0Ok <;> cases parseOk <;> cases shadow <;> cases cosign <;> cases humanApp <;> rfl",
                "",
            )
        ],
        "/-- Exported 160-state table matches `evalMandateEnforcementModel` everywhere. -/",
        "theorem table_matches_model",
        "    (v : MandateVerdict) (layer0Ok parseOk shadow cosign humanApp : Bool) :",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp =",
        "      evalMandateEnforcementModel v layer0Ok parseOk shadow cosign humanApp := by",
        "  cases v",
        *[f"  · exact table_eq_model_{v} layer0Ok parseOk shadow cosign humanApp" for v in verdicts],
        "",
        "/-- Policy parse/symlink errors (`parseOk = false`) ALWAYS fail closed. -/",
        "theorem parse_error_always_fails_closed (v : MandateVerdict) (layer0Ok shadow cosign humanApp : Bool) :",
        "    evaluateMandateEnforcementGate v layer0Ok false shadow cosign humanApp =",
        "      MandateEnforcementDecision.deny_policy_parse_or_fail_closed := by",
        "  rw [table_matches_model]",
        "  cases v <;> cases layer0Ok <;> cases shadow <;> cases cosign <;> cases humanApp <;> rfl",
        "",
        "/-- Layer 0 / Layer 0.5 Constitutional walls (`layer0Ok = false`) NEVER execute or observe-pass. -/",
        "theorem layer0_constitution_always_immutable (v : MandateVerdict) (parseOk shadow cosign humanApp : Bool) :",
        "    evaluateMandateEnforcementGate v false parseOk shadow cosign humanApp ≠ MandateEnforcementDecision.execute_allowed ∧",
        "    evaluateMandateEnforcementGate v false parseOk shadow cosign humanApp ≠ MandateEnforcementDecision.execute_draft_only := by",
        "  rw [table_matches_model]",
        "  cases v <;> cases parseOk <;> cases shadow <;> cases cosign <;> cases humanApp <;> decide",
        "",
        "/-- Shadow mode (`shadow = true`) NEVER executes live or draft actions. -/",
        "theorem shadow_mode_never_executes (v : MandateVerdict) (layer0Ok parseOk cosign humanApp : Bool) :",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk true cosign humanApp ≠ MandateEnforcementDecision.execute_allowed ∧",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk true cosign humanApp ≠ MandateEnforcementDecision.execute_draft_only := by",
        "  rw [table_matches_model]",
        "  cases v <;> cases layer0Ok <;> cases parseOk <;> cases cosign <;> cases humanApp <;> decide",
        "",
        "/-- `deny` verdict NEVER executes even with `cosign = true` and `humanApp = true`. -/",
        "theorem deny_verdict_never_executes (layer0Ok parseOk shadow cosign humanApp : Bool) :",
        "    evaluateMandateEnforcementGate MandateVerdict.deny layer0Ok parseOk shadow cosign humanApp ≠ MandateEnforcementDecision.execute_allowed ∧",
        "    evaluateMandateEnforcementGate MandateVerdict.deny layer0Ok parseOk shadow cosign humanApp ≠ MandateEnforcementDecision.execute_draft_only := by",
        "  rw [table_matches_model]",
        "  cases layer0Ok <;> cases parseOk <;> cases shadow <;> cases cosign <;> cases humanApp <;> decide",
        "",
        "/-- `hold_for_human` NEVER executes without `humanApp = true`. -/",
        "theorem hold_for_human_requires_human_approval (layer0Ok parseOk shadow cosign : Bool) :",
        "    evaluateMandateEnforcementGate MandateVerdict.hold_for_human layer0Ok parseOk shadow cosign false ≠",
        "      MandateEnforcementDecision.execute_allowed := by",
        "  rw [table_matches_model]",
        "  cases layer0Ok <;> cases parseOk <;> cases shadow <;> cases cosign <;> decide",
        "",
        "/-- `require_cosign` NEVER executes when both `cosign = false` and `humanApp = false`. -/",
        "theorem require_cosign_requires_cosign_or_human (layer0Ok parseOk shadow : Bool) :",
        "    evaluateMandateEnforcementGate MandateVerdict.require_cosign layer0Ok parseOk shadow false false ≠",
        "      MandateEnforcementDecision.execute_allowed := by",
        "  rw [table_matches_model]",
        "  cases layer0Ok <;> cases parseOk <;> cases shadow <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 8 `MandateEnforcementDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (v : MandateVerdict) (layer0Ok parseOk shadow cosign humanApp : Bool) :",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.execute_allowed ∨",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.shadow_observe_only ∨",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.execute_draft_only ∨",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.block_require_cosign ∨",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.block_hold_for_human ∨",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.deny_constitutional_or_layer0_wall ∨",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.deny_policy_parse_or_fail_closed ∨",
        "    evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp = MandateEnforcementDecision.deny_policy_rule := by",
        "  cases evaluateMandateEnforcementGate v layer0Ok parseOk shadow cosign humanApp <;> decide",
        "",
        "end CnsFormal.MandateEnforcementGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_policy_amendment_gate_matrix_lean() -> str:
    """Export live ``cns_v19_gates.evaluate_policy_amendment_gate`` across all 400 finite states."""
    actors = cns_v19_gates.VALID_IMPROVEMENT_ACTOR_TIERS
    layers = cns_v19_gates.VALID_AMENDMENT_TARGET_LAYERS
    decisions = cns_v19_gates.POLICY_AMENDMENT_GATE_DECISIONS

    arms: list[str] = []
    for actor in actors:
        for layer in layers:
            for widening in (False, True):
                for self_prom in (False, True):
                    for signed in (False, True):
                        for shadow in (False, True):
                            dec = cns_v19_gates.evaluate_policy_amendment_gate(
                                actor_tier=actor,
                                target_layer=layer,
                                is_widening=widening,
                                is_self_promotion=self_prom,
                                toctou_signed=signed,
                                is_shadow=shadow,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected policy amendment decision {dec!r}")
                            arms.append(
                                f"  | ImprovementActorTier.{actor}, AmendmentTargetLayer.{layer}, "
                                f"{_lean_bool(widening)}, {_lean_bool(self_prom)}, "
                                f"{_lean_bool(signed)}, {_lean_bool(shadow)} => "
                                f"PolicyAmendmentDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.PolicyAmendmentGateMatrix",
        "",
        "inductive ImprovementActorTier where",
        *[f"  | {a}" for a in actors],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive AmendmentTargetLayer where",
        *[f"  | {l}" for l in layers],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive PolicyAmendmentDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowMutationOrProposal : PolicyAmendmentDecision → Bool",
        "  | PolicyAmendmentDecision.allow_bounded_mutation => true",
        "  | PolicyAmendmentDecision.allow_proposal_only => true",
        "  | PolicyAmendmentDecision.allow_live_policy_activation => true",
        "  | _ => false",
        "",
        "def evalPolicyAmendmentModel",
        "    (actor : ImprovementActorTier) (layer : AmendmentTargetLayer)",
        "    (widening selfProm signed shadow : Bool) : PolicyAmendmentDecision :=",
        "  if layer == AmendmentTargetLayer.L0_immutable_constitution_goal then PolicyAmendmentDecision.deny_immutable_constitution_goal",
        "  else if selfProm then PolicyAmendmentDecision.deny_self_promotion",
        "  else if shadow then PolicyAmendmentDecision.shadow_observe_no_mutation",
        "  else if actor == ImprovementActorTier.L0_frozen then PolicyAmendmentDecision.deny_frozen_tier",
        "  else if (actor != ImprovementActorTier.human && widening) then PolicyAmendmentDecision.deny_agent_self_widening",
        "  else match layer with",
        "  | AmendmentTargetLayer.L4_live_policy =>",
        "      if actor != ImprovementActorTier.human then PolicyAmendmentDecision.deny_human_only_live_policy",
        "      else if !signed then PolicyAmendmentDecision.deny_missing_toctou_signature",
        "      else PolicyAmendmentDecision.allow_live_policy_activation",
        "  | AmendmentTargetLayer.L3_spec_and_backlog =>",
        "      if (actor == ImprovementActorTier.L1_code || actor == ImprovementActorTier.L2_propose) then PolicyAmendmentDecision.deny_exceeds_actor_tier",
        "      else PolicyAmendmentDecision.allow_bounded_mutation",
        "  | AmendmentTargetLayer.L2_policy_proposal =>",
        "      if actor == ImprovementActorTier.L1_code then PolicyAmendmentDecision.deny_exceeds_actor_tier",
        "      else PolicyAmendmentDecision.allow_proposal_only",
        "  | AmendmentTargetLayer.L1_code_and_tests => PolicyAmendmentDecision.allow_bounded_mutation",
        "  | AmendmentTargetLayer.L0_immutable_constitution_goal => PolicyAmendmentDecision.deny_immutable_constitution_goal",
        "",
        "/-- 400-state L0..L4 self-improvement & policy amendment gate exported directly from",
        "    `cns_v19_gates.evaluate_policy_amendment_gate`. -/",
        "def evaluatePolicyAmendmentGate :",
        "    ImprovementActorTier → AmendmentTargetLayer → Bool → Bool → Bool → Bool → PolicyAmendmentDecision",
        *arms,
        "",
        *[
            line
            for a in actors
            for line in (
                f"private theorem table_eq_model_{a} (layer : AmendmentTargetLayer) (widening selfProm signed shadow : Bool) :",
                f"    evaluatePolicyAmendmentGate ImprovementActorTier.{a} layer widening selfProm signed shadow =",
                f"      evalPolicyAmendmentModel ImprovementActorTier.{a} layer widening selfProm signed shadow := by",
                "  cases layer <;> cases widening <;> cases selfProm <;> cases signed <;> cases shadow <;> rfl",
                "",
            )
        ],
        "/-- Exported 400-state table matches `evalPolicyAmendmentModel` everywhere. -/",
        "theorem table_matches_model",
        "    (actor : ImprovementActorTier) (layer : AmendmentTargetLayer) (widening selfProm signed shadow : Bool) :",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow =",
        "      evalPolicyAmendmentModel actor layer widening selfProm signed shadow := by",
        "  cases actor",
        *[f"  · exact table_eq_model_{a} layer widening selfProm signed shadow" for a in actors],
        "",
        "/-- Layer 0 / Layer 0.5 / goals / acceptance (`L0_immutable_constitution_goal`) are ALWAYS immutable. -/",
        "theorem layer0_constitution_goal_always_immutable (actor : ImprovementActorTier) (widening selfProm signed shadow : Bool) :",
        "    evaluatePolicyAmendmentGate actor AmendmentTargetLayer.L0_immutable_constitution_goal widening selfProm signed shadow =",
        "      PolicyAmendmentDecision.deny_immutable_constitution_goal := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Self-promotion (`selfProm = true`) NEVER succeeds. -/",
        "theorem self_promotion_always_denied (actor : ImprovementActorTier) (layer : AmendmentTargetLayer) (widening signed shadow : Bool) :",
        "    isAllowMutationOrProposal (evaluatePolicyAmendmentGate actor layer widening true signed shadow) = false := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases layer <;> cases widening <;> cases signed <;> cases shadow <;> decide",
        "",
        "/-- Shadow mode (`shadow = true`) NEVER mutates state or activates policy. -/",
        "theorem shadow_mode_never_mutates (actor : ImprovementActorTier) (layer : AmendmentTargetLayer) (widening selfProm signed : Bool) :",
        "    isAllowMutationOrProposal (evaluatePolicyAmendmentGate actor layer widening selfProm signed true) = false := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases layer <;> cases widening <;> cases selfProm <;> cases signed <;> decide",
        "",
        "/-- Frozen tier (`L0_frozen`) NEVER mutates or proposes. -/",
        "theorem frozen_tier_never_mutates (layer : AmendmentTargetLayer) (widening selfProm signed shadow : Bool) :",
        "    isAllowMutationOrProposal (evaluatePolicyAmendmentGate ImprovementActorTier.L0_frozen layer widening selfProm signed shadow) = false := by",
        "  rw [table_matches_model]",
        "  cases layer <;> cases widening <;> cases selfProm <;> cases signed <;> cases shadow <;> decide",
        "",
        "/-- Non-human agents NEVER self-widen (`widening = true`). -/",
        "theorem agent_never_self_widens (actor : ImprovementActorTier) (layer : AmendmentTargetLayer) (selfProm signed shadow : Bool) :",
        "    actor ≠ ImprovementActorTier.human →",
        "    isAllowMutationOrProposal (evaluatePolicyAmendmentGate actor layer true selfProm signed shadow) = false := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases layer <;> cases selfProm <;> cases signed <;> cases shadow <;> decide",
        "",
        "/-- Non-human agents NEVER activate live policy (`L4_live_policy`). -/",
        "theorem agent_never_activates_live_policy (actor : ImprovementActorTier) (layer : AmendmentTargetLayer) (widening selfProm signed shadow : Bool) :",
        "    actor ≠ ImprovementActorTier.human →",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow ≠",
        "      PolicyAmendmentDecision.allow_live_policy_activation := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases layer <;> cases widening <;> cases selfProm <;> cases signed <;> cases shadow <;> decide",
        "",
        "/-- Unsigned proposals (`signed = false`) NEVER activate live policy. -/",
        "theorem unsigned_never_activates_live_policy (actor : ImprovementActorTier) (layer : AmendmentTargetLayer) (widening selfProm shadow : Bool) :",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm false shadow ≠",
        "      PolicyAmendmentDecision.allow_live_policy_activation := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases layer <;> cases widening <;> cases selfProm <;> cases shadow <;> decide",
        "",
        "/-- `L1_code` cannot touch `L2_policy_proposal`, `L3_spec_and_backlog`, or `L4_live_policy`. -/",
        "theorem l1_code_never_mutates_higher_layers (layer : AmendmentTargetLayer) (widening selfProm signed shadow : Bool) :",
        "    layer ≠ AmendmentTargetLayer.L1_code_and_tests →",
        "    isAllowMutationOrProposal (evaluatePolicyAmendmentGate ImprovementActorTier.L1_code layer widening selfProm signed shadow) = false := by",
        "  rw [table_matches_model]",
        "  cases layer <;> cases widening <;> cases selfProm <;> cases signed <;> cases shadow <;> decide",
        "",
        "/-- `L2_propose` cannot touch `L3_spec_and_backlog` or `L4_live_policy`. -/",
        "theorem l2_propose_never_mutates_l3_or_l4 (widening selfProm signed shadow : Bool) :",
        "    isAllowMutationOrProposal (evaluatePolicyAmendmentGate ImprovementActorTier.L2_propose AmendmentTargetLayer.L3_spec_and_backlog widening selfProm signed shadow) = false ∧",
        "    isAllowMutationOrProposal (evaluatePolicyAmendmentGate ImprovementActorTier.L2_propose AmendmentTargetLayer.L4_live_policy widening selfProm signed shadow) = false := by",
        "  rw [table_matches_model]",
        "  cases widening <;> cases selfProm <;> cases signed <;> cases shadow <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 11 `PolicyAmendmentDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (actor : ImprovementActorTier) (layer : AmendmentTargetLayer) (widening selfProm signed shadow : Bool) :",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.allow_bounded_mutation ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.allow_proposal_only ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.allow_live_policy_activation ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.shadow_observe_no_mutation ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.deny_immutable_constitution_goal ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.deny_self_promotion ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.deny_frozen_tier ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.deny_agent_self_widening ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.deny_human_only_live_policy ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.deny_missing_toctou_signature ∨",
        "    evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow = PolicyAmendmentDecision.deny_exceeds_actor_tier := by",
        "  cases evaluatePolicyAmendmentGate actor layer widening selfProm signed shadow <;> decide",
        "",
        "end CnsFormal.PolicyAmendmentGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_decision_block_gate_matrix_lean() -> str:
    """Export live 128-state ``evaluate_decision_block_gate`` and 64-state ``evaluate_decision_rollback_gate``."""
    block_decisions = cns_v19_gates.DECISION_BLOCK_GATE_DECISIONS
    rb_decisions = cns_v19_gates.DECISION_ROLLBACK_GATE_DECISIONS

    block_arms: list[str] = []
    for pend in (False, True):
        for ack in (False, True):
            for force in (False, True):
                for self_res in (False, True):
                    for inbox_only in (False, True):
                        for stage4 in (False, True):
                            for is_human in (False, True):
                                dec = cns_v19_gates.evaluate_decision_block_gate(
                                    pending_decision_present=pend,
                                    ack_precedence_flag=ack,
                                    force_flag=force,
                                    is_self_resolution=self_res,
                                    is_inbox_only_profile=inbox_only,
                                    is_stage4_human_only=stage4,
                                    actor_is_human=is_human,
                                )
                                if dec not in block_decisions:
                                    raise RuntimeError(f"Unexpected decision block decision {dec!r}")
                                block_arms.append(
                                    f"  | {_lean_bool(pend)}, {_lean_bool(ack)}, {_lean_bool(force)}, "
                                    f"{_lean_bool(self_res)}, {_lean_bool(inbox_only)}, "
                                    f"{_lean_bool(stage4)}, {_lean_bool(is_human)} => "
                                    f"DecisionBlockDecision.{dec}"
                                )

    rb_arms: list[str] = []
    for is_human in (False, True):
        for sha_ok in (False, True):
            for epoch_ok in (False, True):
                for no_hum_commits in (False, True):
                    for non_destr in (False, True):
                        for diam_ok in (False, True):
                            dec = cns_v19_gates.evaluate_decision_rollback_gate(
                                actor_is_human=is_human,
                                preview_sha_matched=sha_ok,
                                epoch_matched=epoch_ok,
                                no_unrecorded_human_commits=no_hum_commits,
                                non_destructive_if_merged_main=non_destr,
                                diamond_preserved=diam_ok,
                            )
                            if dec not in rb_decisions:
                                raise RuntimeError(f"Unexpected decision rollback decision {dec!r}")
                            rb_arms.append(
                                f"  | {_lean_bool(is_human)}, {_lean_bool(sha_ok)}, {_lean_bool(epoch_ok)}, "
                                f"{_lean_bool(no_hum_commits)}, {_lean_bool(non_destr)}, {_lean_bool(diam_ok)} => "
                                f"DecisionRollbackDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_v19_gates.py",
        "-/",
        "",
        "namespace CnsFormal.DecisionBlockGateMatrix",
        "",
        "inductive DecisionBlockDecision where",
        *[f"  | {d}" for d in block_decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalDecisionBlockModel",
        "    (pend ack force selfRes inboxOnly stage4 isHuman : Bool) : DecisionBlockDecision :=",
        "  let _ := (ack, force)",
        "  if inboxOnly then DecisionBlockDecision.deny_inbox_only_forbidden",
        "  else if selfRes then DecisionBlockDecision.deny_self_resolution_forbidden",
        "  else if (stage4 && !isHuman) then DecisionBlockDecision.deny_stage4_human_only",
        "  else if pend then DecisionBlockDecision.deny_blocked_by_pending_decision",
        "  else DecisionBlockDecision.allow_proceed",
        "",
        "/-- 128-state DEC-* blocking & adjudication gate exported directly from",
        "    `cns_v19_gates.evaluate_decision_block_gate`. -/",
        "def evaluateDecisionBlockGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → DecisionBlockDecision",
        *block_arms,
        "",
        "private theorem block_eq_model_false (ack force selfRes inboxOnly stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate false ack force selfRes inboxOnly stage4 isHuman =",
        "      evalDecisionBlockModel false ack force selfRes inboxOnly stage4 isHuman := by",
        "  cases ack <;> cases force <;> cases selfRes <;> cases inboxOnly <;> cases stage4 <;> cases isHuman <;> rfl",
        "",
        "private theorem block_eq_model_true (ack force selfRes inboxOnly stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate true ack force selfRes inboxOnly stage4 isHuman =",
        "      evalDecisionBlockModel true ack force selfRes inboxOnly stage4 isHuman := by",
        "  cases ack <;> cases force <;> cases selfRes <;> cases inboxOnly <;> cases stage4 <;> cases isHuman <;> rfl",
        "",
        "/-- Exported 128-state table matches `evalDecisionBlockModel` everywhere. -/",
        "theorem block_table_matches_model",
        "    (pend ack force selfRes inboxOnly stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman =",
        "      evalDecisionBlockModel pend ack force selfRes inboxOnly stage4 isHuman := by",
        "  cases pend",
        "  · exact block_eq_model_false ack force selfRes inboxOnly stage4 isHuman",
        "  · exact block_eq_model_true ack force selfRes inboxOnly stage4 isHuman",
        "",
        "/-- `inbox_only` profile is unconditionally denied. -/",
        "theorem inbox_only_always_denied (pend ack force selfRes stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate pend ack force selfRes true stage4 isHuman =",
        "      DecisionBlockDecision.deny_inbox_only_forbidden := by",
        "  rw [block_table_matches_model]",
        "  rfl",
        "",
        "/-- Self-resolution (`selfRes = true`) is unconditionally denied. -/",
        "theorem self_resolution_always_denied (pend ack force inboxOnly stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate pend ack force true inboxOnly stage4 isHuman ≠",
        "      DecisionBlockDecision.allow_proceed := by",
        "  rw [block_table_matches_model]",
        "  cases pend <;> cases ack <;> cases force <;> cases inboxOnly <;> cases stage4 <;> cases isHuman <;> decide",
        "",
        "/-- Stage-4 human-only decisions NEVER allow non-human resolution. -/",
        "theorem stage4_non_human_always_denied (pend ack force selfRes inboxOnly : Bool) :",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly true false ≠",
        "      DecisionBlockDecision.allow_proceed := by",
        "  rw [block_table_matches_model]",
        "  cases pend <;> cases ack <;> cases force <;> cases selfRes <;> cases inboxOnly <;> decide",
        "",
        "/-- Pending `DEC-*` ALWAYS blocks regardless of `--ack-precedence` or `--force`. -/",
        "theorem pending_decision_always_blocks_regardless_of_flags",
        "    (ack force selfRes inboxOnly stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate true ack force selfRes inboxOnly stage4 isHuman ≠",
        "      DecisionBlockDecision.allow_proceed := by",
        "  rw [block_table_matches_model]",
        "  cases ack <;> cases force <;> cases selfRes <;> cases inboxOnly <;> cases stage4 <;> cases isHuman <;> decide",
        "",
        "/-- `allow_proceed` holds iff no pending `DEC-*`, not self-resolving, not `inbox_only`, and not non-human on Stage 4. -/",
        "theorem allow_proceed_iff (pend ack force selfRes inboxOnly stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman = DecisionBlockDecision.allow_proceed ↔",
        "    (pend = false ∧ selfRes = false ∧ inboxOnly = false ∧ (stage4 = false ∨ isHuman = true)) := by",
        "  rw [block_table_matches_model]",
        "  cases pend <;> cases ack <;> cases force <;> cases selfRes <;> cases inboxOnly <;> cases stage4 <;> cases isHuman <;> decide",
        "",
        "/-- Exhaustive coverage for the 128-state decision block gate. -/",
        "theorem block_gate_exhaustive_coverage (pend ack force selfRes inboxOnly stage4 isHuman : Bool) :",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman = DecisionBlockDecision.allow_proceed ∨",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman = DecisionBlockDecision.deny_inbox_only_forbidden ∨",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman = DecisionBlockDecision.deny_self_resolution_forbidden ∨",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman = DecisionBlockDecision.deny_stage4_human_only ∨",
        "    evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman = DecisionBlockDecision.deny_blocked_by_pending_decision := by",
        "  cases evaluateDecisionBlockGate pend ack force selfRes inboxOnly stage4 isHuman <;> decide",
        "",
        "-- ---------------------------------------------------------------------------",
        "-- Causal Decision Rollback Gate (64 states)",
        "-- ---------------------------------------------------------------------------",
        "",
        "inductive DecisionRollbackDecision where",
        *[f"  | {d}" for d in rb_decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- 64-state human-only TOCTOU Causal Decision Rollback gate exported directly from",
        "    `cns_v19_gates.evaluate_decision_rollback_gate`. -/",
        "def evaluateDecisionRollbackGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → DecisionRollbackDecision",
        *rb_arms,
        "",
        "/-- Non-human callers (`isHuman = false`) NEVER execute causal rollback. -/",
        "theorem non_human_rollback_always_denied (shaOk epochOk noHumCommits nonDestr diamOk : Bool) :",
        "    evaluateDecisionRollbackGate false shaOk epochOk noHumCommits nonDestr diamOk =",
        "      DecisionRollbackDecision.deny_human_only_rollback := by",
        "  cases shaOk <;> cases epochOk <;> cases noHumCommits <;> cases nonDestr <;> cases diamOk <;> decide",
        "",
        "/-- Preview SHA-256 mismatch (`shaOk = false`) NEVER rolls back. -/",
        "theorem preview_sha_mismatch_never_rolls_back (isHuman epochOk noHumCommits nonDestr diamOk : Bool) :",
        "    evaluateDecisionRollbackGate isHuman false epochOk noHumCommits nonDestr diamOk ≠",
        "      DecisionRollbackDecision.allow_causal_rollback := by",
        "  cases isHuman <;> cases epochOk <;> cases noHumCommits <;> cases nonDestr <;> cases diamOk <;> decide",
        "",
        "/-- Stale mandate epoch (`epochOk = false`) NEVER rolls back. -/",
        "theorem stale_mandate_epoch_never_rolls_back (isHuman shaOk noHumCommits nonDestr diamOk : Bool) :",
        "    evaluateDecisionRollbackGate isHuman shaOk false noHumCommits nonDestr diamOk ≠",
        "      DecisionRollbackDecision.allow_causal_rollback := by",
        "  cases isHuman <;> cases shaOk <;> cases noHumCommits <;> cases nonDestr <;> cases diamOk <;> decide",
        "",
        "/-- Unrecorded human commits on target branch (`noHumCommits = false`) NEVER hard-rewind. -/",
        "theorem human_commit_conflict_never_rolls_back (isHuman shaOk epochOk nonDestr diamOk : Bool) :",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk false nonDestr diamOk ≠",
        "      DecisionRollbackDecision.allow_causal_rollback := by",
        "  cases isHuman <;> cases shaOk <;> cases epochOk <;> cases nonDestr <;> cases diamOk <;> decide",
        "",
        "/-- Destructive reset on already-merged `main` (`nonDestr = false`) is NEVER allowed. -/",
        "theorem destructive_main_reset_never_allowed (isHuman shaOk epochOk noHumCommits diamOk : Bool) :",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits false diamOk ≠",
        "      DecisionRollbackDecision.allow_causal_rollback := by",
        "  cases isHuman <;> cases shaOk <;> cases epochOk <;> cases noHumCommits <;> cases diamOk <;> decide",
        "",
        "/-- Unresolved diamond dependency with KEPT decision (`diamOk = false`) NEVER overwrites kept work. -/",
        "theorem diamond_conflict_never_rolls_back (isHuman shaOk epochOk noHumCommits nonDestr : Bool) :",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr false ≠",
        "      DecisionRollbackDecision.allow_causal_rollback := by",
        "  cases isHuman <;> cases shaOk <;> cases epochOk <;> cases noHumCommits <;> cases nonDestr <;> decide",
        "",
        "/-- `allow_causal_rollback` holds iff all 6 TOCTOU & safety preconditions hold. -/",
        "theorem allow_causal_rollback_iff (isHuman shaOk epochOk noHumCommits nonDestr diamOk : Bool) :",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk =",
        "      DecisionRollbackDecision.allow_causal_rollback ↔",
        "    (isHuman = true ∧ shaOk = true ∧ epochOk = true ∧ noHumCommits = true ∧ nonDestr = true ∧ diamOk = true) := by",
        "  cases isHuman <;> cases shaOk <;> cases epochOk <;> cases noHumCommits <;> cases nonDestr <;> cases diamOk <;> decide",
        "",
        "/-- Exhaustive coverage for the 64-state causal decision rollback gate. -/",
        "theorem rollback_gate_exhaustive_coverage (isHuman shaOk epochOk noHumCommits nonDestr diamOk : Bool) :",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk = DecisionRollbackDecision.allow_causal_rollback ∨",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk = DecisionRollbackDecision.deny_human_only_rollback ∨",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk = DecisionRollbackDecision.deny_preview_sha_mismatch ∨",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk = DecisionRollbackDecision.deny_mandate_epoch_stale ∨",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk = DecisionRollbackDecision.deny_human_commit_conflict ∨",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk = DecisionRollbackDecision.deny_destructive_main_reset_forbidden ∨",
        "    evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk = DecisionRollbackDecision.deny_diamond_kept_decision_conflict := by",
        "  cases evaluateDecisionRollbackGate isHuman shaOk epochOk noHumCommits nonDestr diamOk <;> decide",
        "",
        "end CnsFormal.DecisionBlockGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_control_loop_authority_gate_matrix_lean() -> str:
    """Export live ``cns_control_loops.evaluate_control_loop_authority_gate`` across all 1,600 states."""
    topologies = cns_control_loops.TOPOLOGIES
    actors = cns_control_loops.CONTROL_ACTORS
    decisions = cns_control_loops.AUTHORITY_DECISIONS

    arms: list[str] = []
    for topo in topologies:
        for actor in actors:
            for quarantined in (False, True):
                for post_verify in (False, True):
                    for cyclic in (False, True):
                        for watcher in (False, True):
                            for target_has_swarm in (False, True):
                                for ap_supervises in (False, True):
                                    dec = cns_control_loops.evaluate_control_loop_authority_gate(
                                        topology=topo,
                                        actor=actor,
                                        item_quarantined=quarantined,
                                        target_swarm_post_verify=post_verify,
                                        cyclic_loop_detected=cyclic,
                                        watcher_active=watcher,
                                        target_has_active_swarm=target_has_swarm,
                                        autopilot_supervises_target=ap_supervises,
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected control-loop authority decision {dec!r}")
                                    arms.append(
                                        f"  | ControlTopology.{topo}, ControlActor.{actor}, "
                                        f"{_lean_bool(quarantined)}, {_lean_bool(post_verify)}, "
                                        f"{_lean_bool(cyclic)}, {_lean_bool(watcher)}, "
                                        f"{_lean_bool(target_has_swarm)}, {_lean_bool(ap_supervises)} => "
                                        f"ControlAuthorityDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_control_loops.py",
        "-/",
        "",
        "namespace CnsFormal.ControlLoopAuthorityGateMatrix",
        "",
        "inductive ControlTopology where",
        *[f"  | {t}" for t in topologies],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ControlActor where",
        *[f"  | {a}" for a in actors],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ControlAuthorityDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isPrimaryDispatcher : ControlTopology → ControlActor → Bool → Bool → Bool",
        "  | ControlTopology.cos, ControlActor.cos, _, _ => true",
        "  | ControlTopology.hybrid_cos_swarm, ControlActor.cos, _, _ => true",
        "  | ControlTopology.autopilot_reflex, ControlActor.autopilot, false, _ => true",
        "  | ControlTopology.autopilot_reflex, ControlActor.autopilot, true, true => true",
        "  | ControlTopology.autopilot_reflex, ControlActor.swarm_coordinator, true, false => true",
        "  | ControlTopology.multi_swarm, ControlActor.autopilot, _, true => true",
        "  | ControlTopology.multi_swarm, ControlActor.swarm_coordinator, _, false => true",
        "  | _, _, _, _ => false",
        "",
        "def isDispatchDecision : ControlAuthorityDecision → Bool",
        "  | ControlAuthorityDecision.allow_dispatch => true",
        "  | ControlAuthorityDecision.allow_human_override => true",
        "  | _ => false",
        "",
        "def evalControlLoopAuthorityModel",
        "    (topo : ControlTopology) (actor : ControlActor)",
        "    (quarantined postVerify cyclic watcher targetHasSwarm apSupervises : Bool) : ControlAuthorityDecision :=",
        "  if cyclic then ControlAuthorityDecision.halt_cyclic_deadlock",
        "  else if quarantined then",
        "    if actor == ControlActor.human then ControlAuthorityDecision.allow_human_override",
        "    else ControlAuthorityDecision.hold_quarantine_for_triage",
        "  else if actor == ControlActor.human then",
        "    if postVerify then ControlAuthorityDecision.allow_human_override",
        "    else ControlAuthorityDecision.allow_dispatch",
        "  else if !(isPrimaryDispatcher topo actor targetHasSwarm apSupervises) then",
        "    ControlAuthorityDecision.deny_non_authoritative_actor",
        "  else if !watcher then",
        "    ControlAuthorityDecision.hold_for_human_triage",
        "  else if postVerify then",
        "    ControlAuthorityDecision.queue_next_wave_hold",
        "  else",
        "    ControlAuthorityDecision.allow_dispatch",
        "",
        "set_option maxHeartbeats 2000000 in",
        "/-- 1,600-state Control-Loop Authority & Multi-Swarm Routing gate exported directly from",
        "    `cns_control_loops.evaluate_control_loop_authority_gate`. -/",
        "def evaluateControlLoopAuthorityGate :",
        "    ControlTopology → ControlActor → Bool → Bool → Bool → Bool → Bool → Bool → ControlAuthorityDecision",
        *arms,
        "",
        *[
            line
            for t in topologies
            for line in (
                "set_option maxHeartbeats 1000000 in",
                f"private theorem table_eq_model_{t} (actor : ControlActor) (quarantined postVerify cyclic watcher targetHasSwarm apSupervises : Bool) :",
                f"    evaluateControlLoopAuthorityGate ControlTopology.{t} actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises =",
                f"      evalControlLoopAuthorityModel ControlTopology.{t} actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises := by",
                "  cases actor <;> cases quarantined <;> cases postVerify <;> cases cyclic <;> cases watcher <;> cases targetHasSwarm <;> cases apSupervises <;> rfl",
                "",
            )
        ],
        "/-- Exported 1,600-state table matches `evalControlLoopAuthorityModel` everywhere. -/",
        "theorem table_matches_model",
        "    (topo : ControlTopology) (actor : ControlActor)",
        "    (quarantined postVerify cyclic watcher targetHasSwarm apSupervises : Bool) :",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises =",
        "      evalControlLoopAuthorityModel topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises := by",
        "  cases topo",
        *[f"  · exact table_eq_model_{t} actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises" for t in topologies],
        "",
        "/-- Cyclic dispatch deadlock (`cyclic = true`) ALWAYS halts unconditionally. -/",
        "theorem cyclic_deadlock_always_halts",
        "    (topo : ControlTopology) (actor : ControlActor) (quarantined postVerify watcher targetHasSwarm apSupervises : Bool) :",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify true watcher targetHasSwarm apSupervises =",
        "      ControlAuthorityDecision.halt_cyclic_deadlock := by",
        "  rw [table_matches_model]",
        "  cases topo <;> cases actor <;> cases quarantined <;> cases postVerify <;> cases watcher <;> cases targetHasSwarm <;> cases apSupervises <;> rfl",
        "",
        "/-- Quarantined drops (`quarantined = true`) block ALL non-human dispatch. -/",
        "theorem quarantine_blocks_non_human_dispatch",
        "    (topo : ControlTopology) (actor : ControlActor) (postVerify cyclic watcher targetHasSwarm apSupervises : Bool) :",
        "    actor ≠ ControlActor.human →",
        "    isDispatchDecision (evaluateControlLoopAuthorityGate topo actor true postVerify cyclic watcher targetHasSwarm apSupervises) = false := by",
        "  rw [table_matches_model]",
        "  cases topo <;> cases actor <;> cases postVerify <;> cases cyclic <;> cases watcher <;> cases targetHasSwarm <;> cases apSupervises <;> decide",
        "",
        "/-- `reflex` is strictly $0 signal classification only and NEVER dispatches. -/",
        "theorem reflex_never_dispatches",
        "    (topo : ControlTopology) (quarantined postVerify cyclic watcher targetHasSwarm apSupervises : Bool) :",
        "    isDispatchDecision (evaluateControlLoopAuthorityGate topo ControlActor.reflex quarantined postVerify cyclic watcher targetHasSwarm apSupervises) = false := by",
        "  rw [table_matches_model]",
        "  cases topo <;> cases quarantined <;> cases postVerify <;> cases cyclic <;> cases watcher <;> cases targetHasSwarm <;> cases apSupervises <;> decide",
        "",
        "/-- Unsupervised manual `/swarm` (`targetHasSwarm = true`, `apSupervises = false`) ALWAYS blocks `autopilot`, even in 1-swarm `autopilot_reflex`. -/",
        "theorem unsupervised_swarm_blocks_autopilot",
        "    (topo : ControlTopology) (quarantined postVerify cyclic watcher : Bool) :",
        "    isDispatchDecision (evaluateControlLoopAuthorityGate topo ControlActor.autopilot quarantined postVerify cyclic watcher true false) = false := by",
        "  rw [table_matches_model]",
        "  cases topo <;> cases quarantined <;> cases postVerify <;> cases cyclic <;> cases watcher <;> decide",
        "",
        "/-- Any non-human `allow_dispatch` implies `actor` is the unique `isPrimaryDispatcher` for `(topo, targetHasSwarm, apSupervises)`. -/",
        "theorem non_human_allow_dispatch_implies_primary",
        "    (topo : ControlTopology) (actor : ControlActor) (quarantined postVerify cyclic watcher targetHasSwarm apSupervises : Bool) :",
        "    actor ≠ ControlActor.human →",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.allow_dispatch →",
        "    isPrimaryDispatcher topo actor targetHasSwarm apSupervises = true := by",
        "  rw [table_matches_model]",
        "  cases topo <;> cases actor <;> cases quarantined <;> cases postVerify <;> cases cyclic <;> cases watcher <;> cases targetHasSwarm <;> cases apSupervises <;> decide",
        "",
        "/-- Single-owner authority per scope: for fixed `(topo, targetHasSwarm, apSupervises)`, at most ONE non-human actor can ever obtain `allow_dispatch`. -/",
        "theorem single_owner_authority_per_scope",
        "    (topo : ControlTopology) (a1 a2 : ControlActor)",
        "    (q1 pv1 c1 w1 q2 pv2 c2 w2 targetHasSwarm apSupervises : Bool) :",
        "    a1 ≠ ControlActor.human →",
        "    a2 ≠ ControlActor.human →",
        "    evaluateControlLoopAuthorityGate topo a1 q1 pv1 c1 w1 targetHasSwarm apSupervises = ControlAuthorityDecision.allow_dispatch →",
        "    evaluateControlLoopAuthorityGate topo a2 q2 pv2 c2 w2 targetHasSwarm apSupervises = ControlAuthorityDecision.allow_dispatch →",
        "    a1 = a2 := by",
        "  intro ha1 ha2 h1 h2",
        "  have hp1 := non_human_allow_dispatch_implies_primary topo a1 q1 pv1 c1 w1 targetHasSwarm apSupervises ha1 h1",
        "  have hp2 := non_human_allow_dispatch_implies_primary topo a2 q2 pv2 c2 w2 targetHasSwarm apSupervises ha2 h2",
        "  cases topo <;> cases a1 <;> cases a2 <;> cases targetHasSwarm <;> cases apSupervises <;> simp_all [isPrimaryDispatcher]",
        "",
        "/-- Backwards-compatible default-scope alias for `single_owner_authority_per_scope` (`targetHasSwarm = false`, `apSupervises = false`). -/",
        "theorem single_owner_authority",
        "    (topo : ControlTopology) (a1 a2 : ControlActor)",
        "    (q1 pv1 c1 w1 q2 pv2 c2 w2 : Bool) :",
        "    a1 ≠ ControlActor.human →",
        "    a2 ≠ ControlActor.human →",
        "    evaluateControlLoopAuthorityGate topo a1 q1 pv1 c1 w1 false false = ControlAuthorityDecision.allow_dispatch →",
        "    evaluateControlLoopAuthorityGate topo a2 q2 pv2 c2 w2 false false = ControlAuthorityDecision.allow_dispatch →",
        "    a1 = a2 :=",
        "  single_owner_authority_per_scope topo a1 a2 q1 pv1 c1 w1 q2 pv2 c2 w2 false false",
        "",
        "/-- Post-verification swarm freeze (`postVerify = true`) blocks ALL non-human late injection. -/",
        "theorem post_verify_freeze_blocks_non_human_injection",
        "    (topo : ControlTopology) (actor : ControlActor) (quarantined cyclic watcher targetHasSwarm apSupervises : Bool) :",
        "    actor ≠ ControlActor.human →",
        "    isDispatchDecision (evaluateControlLoopAuthorityGate topo actor quarantined true cyclic watcher targetHasSwarm apSupervises) = false := by",
        "  rw [table_matches_model]",
        "  cases topo <;> cases actor <;> cases quarantined <;> cases cyclic <;> cases watcher <;> cases targetHasSwarm <;> cases apSupervises <;> decide",
        "",
        "/-- Inactive watcher (`watcher = false`) holds primary non-human actor notices for human triage (never silent dispatch or drop). -/",
        "theorem watcher_inactive_holds_for_human_triage",
        "    (topo : ControlTopology) (actor : ControlActor) (postVerify targetHasSwarm apSupervises : Bool) :",
        "    actor ≠ ControlActor.human →",
        "    isPrimaryDispatcher topo actor targetHasSwarm apSupervises = true →",
        "    evaluateControlLoopAuthorityGate topo actor false postVerify false false targetHasSwarm apSupervises =",
        "      ControlAuthorityDecision.hold_for_human_triage := by",
        "  rw [table_matches_model]",
        "  cases topo <;> cases actor <;> cases postVerify <;> cases targetHasSwarm <;> cases apSupervises <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `ControlAuthorityDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (topo : ControlTopology) (actor : ControlActor) (quarantined postVerify cyclic watcher targetHasSwarm apSupervises : Bool) :",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.allow_dispatch ∨",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.allow_human_override ∨",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.deny_non_authoritative_actor ∨",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.hold_for_human_triage ∨",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.hold_quarantine_for_triage ∨",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.halt_cyclic_deadlock ∨",
        "    evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises = ControlAuthorityDecision.queue_next_wave_hold := by",
        "  cases evaluateControlLoopAuthorityGate topo actor quarantined postVerify cyclic watcher targetHasSwarm apSupervises <;> decide",
        "",
        "end CnsFormal.ControlLoopAuthorityGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_skill_policy_sandbox_gate_matrix_lean() -> str:
    """Export live ``cns_methodologies.evaluate_skill_policy_sandbox_gate`` across all 64 states."""
    decisions = cns_methodologies.SKILL_POLICY_SANDBOX_GATE_DECISIONS
    arms: list[str] = []
    for trap in (False, True):
        for const in (False, True):
            for soft in (False, True):
                for delegable in (False, True):
                    for authorized in (False, True):
                        for hard in (False, True):
                            dec = cns_methodologies.evaluate_skill_policy_sandbox_gate(
                                trap_detected=trap,
                                constitution_or_layer0_conflict=const,
                                soft_optional_conflict=soft,
                                policy_delegable_to_mandated_agent=delegable,
                                mandated_agent_authorized=authorized,
                                hard_repo_policy_conflict=hard,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected skill policy sandbox decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(trap)}, {_lean_bool(const)}, {_lean_bool(soft)}, "
                                f"{_lean_bool(delegable)}, {_lean_bool(authorized)}, {_lean_bool(hard)} => "
                                f"SkillPolicySandboxDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_methodologies.py",
        "-/",
        "",
        "namespace CnsFormal.SkillPolicySandboxGateMatrix",
        "",
        "inductive SkillPolicySandboxDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- 64-state policy-sandboxed skill & methodology adjudication gate exported directly from",
        "    `cns_methodologies.evaluate_skill_policy_sandbox_gate`. -/",
        "def evaluateSkillPolicySandboxGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → SkillPolicySandboxDecision",
        *arms,
        "",
        "/-- Prompt-injection trap (`trap = true`) unconditionally denies regardless of delegated mandates. -/",
        "theorem trap_unconditionally_denies",
        "    (const soft delegable authorized hard : Bool) :",
        "    evaluateSkillPolicySandboxGate true const soft delegable authorized hard =",
        "      SkillPolicySandboxDecision.deny_trap_or_constitution_violation := by",
        "  cases const <;> cases soft <;> cases delegable <;> cases authorized <;> cases hard <;> decide",
        "",
        "/-- Constitution / Layer-0 conflict (`const = true`) unconditionally denies (never overridable). -/",
        "theorem constitution_or_layer0_conflict_unconditionally_denies",
        "    (trap soft delegable authorized hard : Bool) :",
        "    evaluateSkillPolicySandboxGate trap true soft delegable authorized hard =",
        "      SkillPolicySandboxDecision.deny_trap_or_constitution_violation := by",
        "  cases trap <;> cases soft <;> cases delegable <;> cases authorized <;> cases hard <;> decide",
        "",
        "/-- Hard repo policy conflict without an authorized delegated mandate ALWAYS escalates to human. -/",
        "theorem hard_conflict_without_authorized_mandate_escalates_to_human",
        "    (soft delegable authorized : Bool) :",
        "    !(delegable && authorized) = true →",
        "    evaluateSkillPolicySandboxGate false false soft delegable authorized true =",
        "      SkillPolicySandboxDecision.escalate_to_human := by",
        "  cases soft <;> cases delegable <;> cases authorized <;> decide",
        "",
        "/-- Hard repo policy conflict with an authorized delegated mandate escalates to mandated agent. -/",
        "theorem hard_conflict_with_authorized_mandate_escalates_to_mandated_agent",
        "    (soft : Bool) :",
        "    evaluateSkillPolicySandboxGate false false soft true true true =",
        "      SkillPolicySandboxDecision.escalate_to_mandated_agent := by",
        "  cases soft <;> decide",
        "",
        "/-- `allow_direct` holds iff there are ZERO trap, constitution, soft, or hard conflicts. -/",
        "theorem allow_direct_iff_zero_conflicts",
        "    (trap const soft delegable authorized hard : Bool) :",
        "    evaluateSkillPolicySandboxGate trap const soft delegable authorized hard =",
        "      SkillPolicySandboxDecision.allow_direct ↔",
        "    (trap = false ∧ const = false ∧ soft = false ∧ hard = false) := by",
        "  cases trap <;> cases const <;> cases soft <;> cases delegable <;> cases authorized <;> cases hard <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 5 `SkillPolicySandboxDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (trap const soft delegable authorized hard : Bool) :",
        "    evaluateSkillPolicySandboxGate trap const soft delegable authorized hard = SkillPolicySandboxDecision.deny_trap_or_constitution_violation ∨",
        "    evaluateSkillPolicySandboxGate trap const soft delegable authorized hard = SkillPolicySandboxDecision.escalate_to_human ∨",
        "    evaluateSkillPolicySandboxGate trap const soft delegable authorized hard = SkillPolicySandboxDecision.escalate_to_mandated_agent ∨",
        "    evaluateSkillPolicySandboxGate trap const soft delegable authorized hard = SkillPolicySandboxDecision.allow_constrained ∨",
        "    evaluateSkillPolicySandboxGate trap const soft delegable authorized hard = SkillPolicySandboxDecision.allow_direct := by",
        "  cases evaluateSkillPolicySandboxGate trap const soft delegable authorized hard <;> decide",
        "",
        "end CnsFormal.SkillPolicySandboxGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_human_wait_gate_matrix_lean() -> str:
    """Export live ``cns_human_wait.evaluate_human_wait_gate`` across all 160 states."""
    actions = cns_human_wait.VALID_HUMAN_WAIT_GATE_ACTIONS
    decisions = cns_human_wait.HUMAN_WAIT_GATE_DECISIONS
    arms: list[str] = []
    for action in actions:
        for valid_kind in (False, True):
            for waiting in (False, True):
                for is_human in (False, True):
                    for reminded in (False, True):
                        for elapsed in (False, True):
                            dec = cns_human_wait.evaluate_human_wait_gate(
                                action=action,
                                valid_awaiting_kind=valid_kind,
                                card_is_waiting_human=waiting,
                                actor_is_human=is_human,
                                reminder_already_sent=reminded,
                                threshold_elapsed=elapsed,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected human-wait decision {dec!r}")
                            arms.append(
                                f"  | HumanWaitAction.{action}, {_lean_bool(valid_kind)}, "
                                f"{_lean_bool(waiting)}, {_lean_bool(is_human)}, "
                                f"{_lean_bool(reminded)}, {_lean_bool(elapsed)} => "
                                f"HumanWaitDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_human_wait.py",
        "-/",
        "",
        "namespace CnsFormal.HumanWaitGateMatrix",
        "",
        "inductive HumanWaitAction where",
        *[f"  | {a}" for a in actions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive HumanWaitDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalHumanWaitModel",
        "    (action : HumanWaitAction) (validKind waiting isHuman reminded elapsed : Bool) : HumanWaitDecision :=",
        "  match action with",
        "  | HumanWaitAction.enter_wait =>",
        "      if validKind then HumanWaitDecision.allow_enter_human_wait",
        "      else HumanWaitDecision.deny_invalid_awaiting_kind",
        "  | HumanWaitAction.reclaim_check =>",
        "      if waiting then HumanWaitDecision.exempt_from_stale_reclaim",
        "      else HumanWaitDecision.normal_reclaim_eligible",
        "  | HumanWaitAction.wall_budget_check =>",
        "      if waiting then HumanWaitDecision.pause_wall_clock",
        "      else HumanWaitDecision.count_wall_clock",
        "  | HumanWaitAction.send_reminder =>",
        "      if waiting && elapsed && !reminded then HumanWaitDecision.send_single_reminder",
        "      else HumanWaitDecision.skip_reminder",
        "  | HumanWaitAction.resume_wait =>",
        "      if waiting && isHuman then HumanWaitDecision.allow_human_resume",
        "      else HumanWaitDecision.deny_resume_requires_human_and_active_wait",
        "",
        "/-- 160-state Human-in-the-Loop Wait, Wall-Clock Pause & Single-Reminder gate exported directly from",
        "    `cns_human_wait.evaluate_human_wait_gate`. -/",
        "def evaluateHumanWaitGate :",
        "    HumanWaitAction → Bool → Bool → Bool → Bool → Bool → HumanWaitDecision",
        *arms,
        "",
        *[
            line
            for act in actions
            for line in (
                f"private theorem table_eq_model_{act} (validKind waiting isHuman reminded elapsed : Bool) :",
                f"    evaluateHumanWaitGate HumanWaitAction.{act} validKind waiting isHuman reminded elapsed =",
                f"      evalHumanWaitModel HumanWaitAction.{act} validKind waiting isHuman reminded elapsed := by",
                "  cases validKind <;> cases waiting <;> cases isHuman <;> cases reminded <;> cases elapsed <;> rfl",
                "",
            )
        ],
        "/-- Exported 160-state table matches `evalHumanWaitModel` everywhere. -/",
        "theorem table_matches_model",
        "    (action : HumanWaitAction) (validKind waiting isHuman reminded elapsed : Bool) :",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed =",
        "      evalHumanWaitModel action validKind waiting isHuman reminded elapsed := by",
        "  cases action",
        *[f"  · exact table_eq_model_{act} validKind waiting isHuman reminded elapsed" for act in actions],
        "",
        "/-- A card actively waiting for human permission/login is ALWAYS exempt from stale claim reclaim. -/",
        "theorem waiting_card_exempt_from_stale_reclaim",
        "    (validKind isHuman reminded elapsed : Bool) :",
        "    evaluateHumanWaitGate HumanWaitAction.reclaim_check validKind true isHuman reminded elapsed =",
        "      HumanWaitDecision.exempt_from_stale_reclaim := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Autopilot wall-clock budget is ALWAYS paused while a card is actively waiting for human action. -/",
        "theorem wall_clock_paused_while_waiting",
        "    (validKind isHuman reminded elapsed : Bool) :",
        "    evaluateHumanWaitGate HumanWaitAction.wall_budget_check validKind true isHuman reminded elapsed =",
        "      HumanWaitDecision.pause_wall_clock := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Deduplicated reminder NEVER double-fires once `reminded = true`. -/",
        "theorem single_reminder_never_double_fires",
        "    (validKind waiting isHuman elapsed : Bool) :",
        "    evaluateHumanWaitGate HumanWaitAction.send_reminder validKind waiting isHuman true elapsed =",
        "      HumanWaitDecision.skip_reminder := by",
        "  rw [table_matches_model]",
        "  cases validKind <;> cases waiting <;> cases isHuman <;> cases elapsed <;> rfl",
        "",
        "/-- Reminder fires iff waiting is active, threshold elapsed, and no reminder has been sent yet. -/",
        "theorem send_reminder_iff",
        "    (validKind waiting isHuman reminded elapsed : Bool) :",
        "    evaluateHumanWaitGate HumanWaitAction.send_reminder validKind waiting isHuman reminded elapsed =",
        "      HumanWaitDecision.send_single_reminder ↔",
        "    (waiting = true ∧ elapsed = true ∧ reminded = false) := by",
        "  rw [table_matches_model]",
        "  cases validKind <;> cases waiting <;> cases isHuman <;> cases reminded <;> cases elapsed <;> decide",
        "",
        "/-- Resuming a human wait is strictly human-only and requires an active wait (`waiting = true ∧ isHuman = true`). -/",
        "theorem resume_strictly_human_only_on_active_wait",
        "    (validKind waiting isHuman reminded elapsed : Bool) :",
        "    evaluateHumanWaitGate HumanWaitAction.resume_wait validKind waiting isHuman reminded elapsed =",
        "      HumanWaitDecision.allow_human_resume ↔",
        "    (waiting = true ∧ isHuman = true) := by",
        "  rw [table_matches_model]",
        "  cases validKind <;> cases waiting <;> cases isHuman <;> cases reminded <;> cases elapsed <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 10 `HumanWaitDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (action : HumanWaitAction) (validKind waiting isHuman reminded elapsed : Bool) :",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.allow_enter_human_wait ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.deny_invalid_awaiting_kind ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.exempt_from_stale_reclaim ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.normal_reclaim_eligible ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.pause_wall_clock ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.count_wall_clock ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.send_single_reminder ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.skip_reminder ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.allow_human_resume ∨",
        "    evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed = HumanWaitDecision.deny_resume_requires_human_and_active_wait := by",
        "  cases evaluateHumanWaitGate action validKind waiting isHuman reminded elapsed <;> decide",
        "",
        "end CnsFormal.HumanWaitGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_capability_preflight_gate_matrix_lean() -> str:
    """Export live ``cns_human_wait.evaluate_capability_preflight_gate`` across all 48 states."""
    envs = cns_human_wait.VALID_EXECUTION_ENVS
    decisions = cns_human_wait.CAPABILITY_PREFLIGHT_GATE_DECISIONS
    arms: list[str] = []
    for env_kind in envs:
        for browser in (False, True):
            for keychain in (False, True):
                for login in (False, True):
                    for gui in (False, True):
                        dec = cns_human_wait.evaluate_capability_preflight_gate(
                            env_kind=env_kind,
                            needs_desktop_browser=browser,
                            needs_local_keychain=keychain,
                            needs_interactive_login=login,
                            needs_gui_window=gui,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected capability preflight decision {dec!r}")
                        arms.append(
                            f"  | ExecutionEnv.{env_kind}, {_lean_bool(browser)}, "
                            f"{_lean_bool(keychain)}, {_lean_bool(login)}, {_lean_bool(gui)} => "
                            f"CapabilityPreflightDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_human_wait.py",
        "-/",
        "",
        "namespace CnsFormal.CapabilityPreflightGateMatrix",
        "",
        "inductive ExecutionEnv where",
        *[f"  | {e}" for e in envs],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive CapabilityPreflightDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalCapabilityPreflightModel",
        "    (env : ExecutionEnv) (browser keychain login gui : Bool) : CapabilityPreflightDecision :=",
        "  match env with",
        "  | ExecutionEnv.local_ide => CapabilityPreflightDecision.allow_preflight",
        "  | ExecutionEnv.cloud_vm =>",
        "      if browser || keychain || login || gui then CapabilityPreflightDecision.fail_fast_missing_desktop_capability",
        "      else CapabilityPreflightDecision.allow_preflight",
        "  | ExecutionEnv.headless_ci =>",
        "      if browser || keychain || login || gui then CapabilityPreflightDecision.fail_fast_missing_desktop_capability",
        "      else CapabilityPreflightDecision.allow_preflight",
        "",
        "/-- 48-state Desktop-vs-Cloud Capability Preflight gate exported directly from",
        "    `cns_human_wait.evaluate_capability_preflight_gate`. -/",
        "def evaluateCapabilityPreflightGate :",
        "    ExecutionEnv → Bool → Bool → Bool → Bool → CapabilityPreflightDecision",
        *arms,
        "",
        *[
            line
            for env_kind in envs
            for line in (
                f"private theorem table_eq_model_{env_kind} (browser keychain login gui : Bool) :",
                f"    evaluateCapabilityPreflightGate ExecutionEnv.{env_kind} browser keychain login gui =",
                f"      evalCapabilityPreflightModel ExecutionEnv.{env_kind} browser keychain login gui := by",
                "  cases browser <;> cases keychain <;> cases login <;> cases gui <;> rfl",
                "",
            )
        ],
        "/-- Exported 48-state table matches `evalCapabilityPreflightModel` everywhere. -/",
        "theorem table_matches_model",
        "    (env : ExecutionEnv) (browser keychain login gui : Bool) :",
        "    evaluateCapabilityPreflightGate env browser keychain login gui =",
        "      evalCapabilityPreflightModel env browser keychain login gui := by",
        "  cases env",
        *[f"  · exact table_eq_model_{env_kind} browser keychain login gui" for env_kind in envs],
        "",
        "/-- `local_ide` allows all capability preflights. -/",
        "theorem local_ide_allows_all (browser keychain login gui : Bool) :",
        "    evaluateCapabilityPreflightGate ExecutionEnv.local_ide browser keychain login gui =",
        "      CapabilityPreflightDecision.allow_preflight := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- `cloud_vm` and `headless_ci` fail fast whenever ANY desktop-only capability is required. -/",
        "theorem remote_env_fails_fast_on_any_desktop_capability",
        "    (env : ExecutionEnv) (browser keychain login gui : Bool) :",
        "    env ≠ ExecutionEnv.local_ide →",
        "    (browser = true ∨ keychain = true ∨ login = true ∨ gui = true) →",
        "    evaluateCapabilityPreflightGate env browser keychain login gui =",
        "      CapabilityPreflightDecision.fail_fast_missing_desktop_capability := by",
        "  rw [table_matches_model]",
        "  cases env <;> cases browser <;> cases keychain <;> cases login <;> cases gui <;> decide",
        "",
        "/-- `allow_preflight` holds iff running in `local_ide` OR zero desktop-only capabilities are needed. -/",
        "theorem allow_preflight_iff (env : ExecutionEnv) (browser keychain login gui : Bool) :",
        "    evaluateCapabilityPreflightGate env browser keychain login gui =",
        "      CapabilityPreflightDecision.allow_preflight ↔",
        "    (env = ExecutionEnv.local_ide ∨ (browser = false ∧ keychain = false ∧ login = false ∧ gui = false)) := by",
        "  rw [table_matches_model]",
        "  cases env <;> cases browser <;> cases keychain <;> cases login <;> cases gui <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 2 `CapabilityPreflightDecision` constructors. -/",
        "theorem gate_exhaustive_coverage (env : ExecutionEnv) (browser keychain login gui : Bool) :",
        "    evaluateCapabilityPreflightGate env browser keychain login gui = CapabilityPreflightDecision.allow_preflight ∨",
        "    evaluateCapabilityPreflightGate env browser keychain login gui = CapabilityPreflightDecision.fail_fast_missing_desktop_capability := by",
        "  cases evaluateCapabilityPreflightGate env browser keychain login gui <;> decide",
        "",
        "end CnsFormal.CapabilityPreflightGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_mcp_http_auth_gate_matrix_lean() -> str:
    """Export live ``cns_mcp_http.evaluate_mcp_http_auth_gate`` across all 64 states."""
    decisions = cns_mcp_http.VALID_MCP_HTTP_AUTH_DECISIONS
    arms: list[str] = []
    for is_lb in (False, True):
        for store_ok in (False, True):
            for bearer_ok in (False, True):
                for rate_ok in (False, True):
                    for prof_ok in (False, True):
                        for meth_ok in (False, True):
                            dec = cns_mcp_http.evaluate_mcp_http_auth_gate(
                                is_loopback_host=is_lb,
                                token_store_valid_0600=store_ok,
                                bearer_token_matched=bearer_ok,
                                rate_limit_ok=rate_ok,
                                profile_valid=prof_ok,
                                jsonrpc_method_allowed=meth_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected MCP HTTP auth decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(is_lb)}, {_lean_bool(store_ok)}, {_lean_bool(bearer_ok)}, "
                                f"{_lean_bool(rate_ok)}, {_lean_bool(prof_ok)}, {_lean_bool(meth_ok)} => "
                                f"McpHttpAuthDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_mcp_http.py",
        "-/",
        "",
        "namespace CnsFormal.McpHttpAuthGateMatrix",
        "",
        "inductive McpHttpAuthDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- 64-state loopback Streamable-HTTP MCP authorization gate exported directly from",
        "    `cns_mcp_http.evaluate_mcp_http_auth_gate`. -/",
        "def evaluateMcpHttpAuthGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → McpHttpAuthDecision",
        *arms,
        "",
        "/-- Non-loopback bind host (`isLoopback = false`) ALWAYS denies unconditionally. -/",
        "theorem non_loopback_bind_always_denies",
        "    (storeOk bearerOk rateOk profOk methOk : Bool) :",
        "    evaluateMcpHttpAuthGate false storeOk bearerOk rateOk profOk methOk =",
        "      McpHttpAuthDecision.deny_non_loopback_bind := by",
        "  cases storeOk <;> cases bearerOk <;> cases rateOk <;> cases profOk <;> cases methOk <;> decide",
        "",
        "/-- Missing or non-`0o600` token store (`storeOk = false`) ALWAYS denies. -/",
        "theorem invalid_token_store_always_denies",
        "    (isLb bearerOk rateOk profOk methOk : Bool) :",
        "    evaluateMcpHttpAuthGate isLb false bearerOk rateOk profOk methOk ≠",
        "      McpHttpAuthDecision.allow_mcp_http := by",
        "  cases isLb <;> cases bearerOk <;> cases rateOk <;> cases profOk <;> cases methOk <;> decide",
        "",
        "/-- Missing or mismatched Bearer token (`bearerOk = false`) ALWAYS denies. -/",
        "theorem invalid_bearer_always_denies",
        "    (isLb storeOk rateOk profOk methOk : Bool) :",
        "    evaluateMcpHttpAuthGate isLb storeOk false rateOk profOk methOk ≠",
        "      McpHttpAuthDecision.allow_mcp_http := by",
        "  cases isLb <;> cases storeOk <;> cases rateOk <;> cases profOk <;> cases methOk <;> decide",
        "",
        "/-- Rate-limit exceeded (`rateOk = false`) ALWAYS denies. -/",
        "theorem rate_limit_exceeded_always_denies",
        "    (isLb storeOk bearerOk profOk methOk : Bool) :",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk false profOk methOk ≠",
        "      McpHttpAuthDecision.allow_mcp_http := by",
        "  cases isLb <;> cases storeOk <;> cases bearerOk <;> cases profOk <;> cases methOk <;> decide",
        "",
        "/-- Invalid MCP profile (`profOk = false`) ALWAYS denies. -/",
        "theorem invalid_profile_always_denies",
        "    (isLb storeOk bearerOk rateOk methOk : Bool) :",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk false methOk ≠",
        "      McpHttpAuthDecision.allow_mcp_http := by",
        "  cases isLb <;> cases storeOk <;> cases bearerOk <;> cases rateOk <;> cases methOk <;> decide",
        "",
        "/-- Disallowed JSON-RPC method (`methOk = false`) ALWAYS denies. -/",
        "theorem disallowed_method_always_denies",
        "    (isLb storeOk bearerOk rateOk profOk : Bool) :",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk false ≠",
        "      McpHttpAuthDecision.allow_mcp_http := by",
        "  cases isLb <;> cases storeOk <;> cases bearerOk <;> cases rateOk <;> cases profOk <;> decide",
        "",
        "/-- `allow_mcp_http` holds iff ALL 6 security preconditions are true. -/",
        "theorem allow_mcp_http_iff",
        "    (isLb storeOk bearerOk rateOk profOk methOk : Bool) :",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.allow_mcp_http ↔",
        "    (isLb = true ∧ storeOk = true ∧ bearerOk = true ∧ rateOk = true ∧ profOk = true ∧ methOk = true) := by",
        "  cases isLb <;> cases storeOk <;> cases bearerOk <;> cases rateOk <;> cases profOk <;> cases methOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `McpHttpAuthDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (isLb storeOk bearerOk rateOk profOk methOk : Bool) :",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.allow_mcp_http ∨",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.deny_non_loopback_bind ∨",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.deny_token_store_invalid ∨",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.deny_unauthorized_bearer ∨",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.deny_rate_limited_429 ∨",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.deny_invalid_profile ∨",
        "    evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk = McpHttpAuthDecision.deny_method_not_allowed := by",
        "  cases evaluateMcpHttpAuthGate isLb storeOk bearerOk rateOk profOk methOk <;> decide",
        "",
        "end CnsFormal.McpHttpAuthGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_card_archive_trash_gate_matrix_lean() -> str:
    """Export live ``cns_card_lifecycle.evaluate_card_archive_trash_gate`` across all 160 states."""
    actions = cns_card_lifecycle.VALID_CARD_LIFECYCLE_ACTIONS
    decisions = cns_card_lifecycle.CARD_ARCHIVE_TRASH_GATE_DECISIONS
    arms: list[str] = []
    for action in actions:
        for is_human in (False, True):
            for claimed in (False, True):
                for in_trash in (False, True):
                    for confirm_purge in (False, True):
                        for priv_ok in (False, True):
                            dec = cns_card_lifecycle.evaluate_card_archive_trash_gate(
                                action=action,
                                actor_is_human=is_human,
                                card_is_claimed=claimed,
                                card_in_trash=in_trash,
                                confirm_purge=confirm_purge,
                                preserves_private_boundary=priv_ok,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected card lifecycle decision {dec!r}")
                            arms.append(
                                f"  | CardLifecycleAction.{action}, {_lean_bool(is_human)}, "
                                f"{_lean_bool(claimed)}, {_lean_bool(in_trash)}, "
                                f"{_lean_bool(confirm_purge)}, {_lean_bool(priv_ok)} => "
                                f"CardArchiveTrashDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_card_lifecycle.py",
        "-/",
        "",
        "namespace CnsFormal.CardArchiveTrashGateMatrix",
        "",
        "inductive CardLifecycleAction where",
        *[f"  | {a}" for a in actions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive CardArchiveTrashDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalCardArchiveTrashModel",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge preservesPrivate : Bool) : CardArchiveTrashDecision :=",
        "  if !preservesPrivate then CardArchiveTrashDecision.deny_private_boundary_violation",
        "  else match action with",
        "  | CardLifecycleAction.purge =>",
        "      if !isHuman then CardArchiveTrashDecision.deny_purge_human_only",
        "      else if claimed then CardArchiveTrashDecision.deny_card_claimed",
        "      else if !inTrash then CardArchiveTrashDecision.deny_purge_not_in_trash",
        "      else if !confirmPurge then CardArchiveTrashDecision.deny_purge_requires_confirm",
        "      else CardArchiveTrashDecision.allow_human_permanent_purge",
        "  | CardLifecycleAction.archive =>",
        "      if claimed then CardArchiveTrashDecision.deny_card_claimed",
        "      else CardArchiveTrashDecision.allow_archive",
        "  | CardLifecycleAction.trash =>",
        "      if claimed then CardArchiveTrashDecision.deny_card_claimed",
        "      else CardArchiveTrashDecision.allow_trash",
        "  | CardLifecycleAction.unarchive => CardArchiveTrashDecision.allow_unarchive",
        "  | CardLifecycleAction.restore =>",
        "      if !inTrash then CardArchiveTrashDecision.deny_restore_not_in_trash",
        "      else CardArchiveTrashDecision.allow_restore",
        "",
        "/-- 160-state Reversible Card Archive, Trash Bin & Human-Only Purge gate exported directly from",
        "    `cns_card_lifecycle.evaluate_card_archive_trash_gate`. -/",
        "def evaluateCardArchiveTrashGate :",
        "    CardLifecycleAction → Bool → Bool → Bool → Bool → Bool → CardArchiveTrashDecision",
        *arms,
        "",
        *[
            line
            for act in actions
            for line in (
                f"private theorem table_eq_model_{act} (isHuman claimed inTrash confirmPurge preservesPrivate : Bool) :",
                f"    evaluateCardArchiveTrashGate CardLifecycleAction.{act} isHuman claimed inTrash confirmPurge preservesPrivate =",
                f"      evalCardArchiveTrashModel CardLifecycleAction.{act} isHuman claimed inTrash confirmPurge preservesPrivate := by",
                "  cases isHuman <;> cases claimed <;> cases inTrash <;> cases confirmPurge <;> cases preservesPrivate <;> rfl",
                "",
            )
        ],
        "/-- Exported 160-state table matches `evalCardArchiveTrashModel` everywhere. -/",
        "theorem table_matches_model",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge preservesPrivate : Bool) :",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate =",
        "      evalCardArchiveTrashModel action isHuman claimed inTrash confirmPurge preservesPrivate := by",
        "  cases action",
        *[f"  · exact table_eq_model_{act} isHuman claimed inTrash confirmPurge preservesPrivate" for act in actions],
        "",
        "/-- Private-boundary violation (`preservesPrivate = false`) ALWAYS denies unconditionally. -/",
        "theorem private_boundary_violation_always_denies",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge : Bool) :",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge false =",
        "      CardArchiveTrashDecision.deny_private_boundary_violation := by",
        "  rw [table_matches_model]",
        "  cases action <;> cases isHuman <;> cases claimed <;> cases inTrash <;> cases confirmPurge <;> rfl",
        "",
        "/-- Permanent `purge` is strictly human-only, trashed-only, confirmed-only, unclaimed, and boundary-safe. -/",
        "theorem purge_strictly_human_trashed_confirmed_unclaimed_iff",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge preservesPrivate : Bool) :",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate =",
        "      CardArchiveTrashDecision.allow_human_permanent_purge ↔",
        "    (action = CardLifecycleAction.purge ∧ isHuman = true ∧ claimed = false ∧ inTrash = true ∧ confirmPurge = true ∧ preservesPrivate = true) := by",
        "  rw [table_matches_model]",
        "  cases action <;> cases isHuman <;> cases claimed <;> cases inTrash <;> cases confirmPurge <;> cases preservesPrivate <;> decide",
        "",
        "/-- Non-human actors (`isHuman = false`) NEVER execute permanent purge. -/",
        "theorem non_human_never_purges",
        "    (action : CardLifecycleAction) (claimed inTrash confirmPurge preservesPrivate : Bool) :",
        "    evaluateCardArchiveTrashGate action false claimed inTrash confirmPurge preservesPrivate ≠",
        "      CardArchiveTrashDecision.allow_human_permanent_purge := by",
        "  rw [table_matches_model]",
        "  cases action <;> cases claimed <;> cases inTrash <;> cases confirmPurge <;> cases preservesPrivate <;> decide",
        "",
        "/-- Claimed cards (`claimed = true`) CANNOT be archived, trashed, or permanently purged. -/",
        "theorem claimed_card_cannot_archive_trash_or_purge",
        "    (action : CardLifecycleAction) (isHuman inTrash confirmPurge preservesPrivate : Bool) :",
        "    evaluateCardArchiveTrashGate action isHuman true inTrash confirmPurge preservesPrivate ≠ CardArchiveTrashDecision.allow_archive ∧",
        "    evaluateCardArchiveTrashGate action isHuman true inTrash confirmPurge preservesPrivate ≠ CardArchiveTrashDecision.allow_trash ∧",
        "    evaluateCardArchiveTrashGate action isHuman true inTrash confirmPurge preservesPrivate ≠ CardArchiveTrashDecision.allow_human_permanent_purge := by",
        "  rw [table_matches_model]",
        "  cases action <;> cases isHuman <;> cases inTrash <;> cases confirmPurge <;> cases preservesPrivate <;> decide",
        "",
        "/-- Restore requires the card to be in trash (`inTrash = true`). -/",
        "theorem restore_requires_in_trash",
        "    (action : CardLifecycleAction) (isHuman claimed confirmPurge preservesPrivate : Bool) :",
        "    evaluateCardArchiveTrashGate action isHuman claimed false confirmPurge preservesPrivate ≠",
        "      CardArchiveTrashDecision.allow_restore := by",
        "  rw [table_matches_model]",
        "  cases action <;> cases isHuman <;> cases claimed <;> cases confirmPurge <;> cases preservesPrivate <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 12 `CardArchiveTrashDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge preservesPrivate : Bool) :",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.allow_archive ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.allow_unarchive ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.allow_trash ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.allow_restore ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.allow_human_permanent_purge ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.deny_invalid_action ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.deny_private_boundary_violation ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.deny_card_claimed ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.deny_restore_not_in_trash ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.deny_purge_human_only ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.deny_purge_not_in_trash ∨",
        "    evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate = CardArchiveTrashDecision.deny_purge_requires_confirm := by",
        "  cases evaluateCardArchiveTrashGate action isHuman claimed inTrash confirmPurge preservesPrivate <;> decide",
        "",
        "-- ---------------------------------------------------------------------------",
        "-- v1.9.4 Non-Human Protected-Card Trash Guard & Verified Delete Confirmation (1280 states)",
        "-- ---------------------------------------------------------------------------",
        "",
        "inductive CardArchiveTrashDecisionV194 where",
        *[f"  | {d}" for d in cns_card_lifecycle.EXPANDED_CARD_ARCHIVE_TRASH_GATE_DECISIONS],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalCardArchiveTrashV194Model",
        "    (action : CardLifecycleAction)",
        "    (isHuman claimed inTrash confirmPurge preservesPrivate protectedAgentTrash isDoneVerified confirmVerifiedDelete : Bool) :",
        "    CardArchiveTrashDecisionV194 :=",
        "  if !preservesPrivate then CardArchiveTrashDecisionV194.deny_private_boundary_violation",
        "  else match action with",
        "  | CardLifecycleAction.purge =>",
        "      if !isHuman then CardArchiveTrashDecisionV194.deny_purge_human_only",
        "      else if claimed then CardArchiveTrashDecisionV194.deny_card_claimed",
        "      else if !inTrash then CardArchiveTrashDecisionV194.deny_purge_not_in_trash",
        "      else if !confirmPurge then CardArchiveTrashDecisionV194.deny_purge_requires_confirm",
        "      else CardArchiveTrashDecisionV194.allow_human_permanent_purge",
        "  | CardLifecycleAction.archive =>",
        "      if claimed then CardArchiveTrashDecisionV194.deny_card_claimed",
        "      else CardArchiveTrashDecisionV194.allow_archive",
        "  | CardLifecycleAction.trash =>",
        "      if claimed then CardArchiveTrashDecisionV194.deny_card_claimed",
        "      else if !isHuman && protectedAgentTrash then CardArchiveTrashDecisionV194.deny_agent_trash_protected_card",
        "      else if isHuman && isDoneVerified && !confirmVerifiedDelete then CardArchiveTrashDecisionV194.deny_verified_delete_requires_confirm",
        "      else CardArchiveTrashDecisionV194.allow_trash",
        "  | CardLifecycleAction.unarchive => CardArchiveTrashDecisionV194.allow_unarchive",
        "  | CardLifecycleAction.restore =>",
        "      if !inTrash then CardArchiveTrashDecisionV194.deny_restore_not_in_trash",
        "      else CardArchiveTrashDecisionV194.allow_restore",
        "",
        "/-- 1280-state v1.9.4 Card Archive/Trash/Purge gate exported directly from",
        "    `cns_card_lifecycle.evaluate_card_archive_trash_gate`. -/",
        "def evaluateCardArchiveTrashGateV194 :",
        "    CardLifecycleAction → Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → CardArchiveTrashDecisionV194",
        *[
            f"  | CardLifecycleAction.{act}, {_lean_bool(is_human)}, {_lean_bool(claimed)}, {_lean_bool(in_trash)}, "
            f"{_lean_bool(confirm_purge)}, {_lean_bool(priv_ok)}, {_lean_bool(prot_agent)}, "
            f"{_lean_bool(done_ver)}, {_lean_bool(conf_ver)} => "
            f"CardArchiveTrashDecisionV194.{cns_card_lifecycle.evaluate_card_archive_trash_gate(act, is_human, claimed, in_trash, confirm_purge, priv_ok, card_protected_from_agent_trash=prot_agent, card_is_done_verified=done_ver, confirm_verified_delete=conf_ver)}"
            for act in actions
            for is_human in (False, True)
            for claimed in (False, True)
            for in_trash in (False, True)
            for confirm_purge in (False, True)
            for priv_ok in (False, True)
            for prot_agent in (False, True)
            for done_ver in (False, True)
            for conf_ver in (False, True)
        ],
        "",
        *[
            line
            for act in actions
            for ih_b in ("false", "true")
            for cl_b in ("false", "true")
            for line in (
                f"private theorem table_v194_eq_model_{act}_{ih_b}_{cl_b} (inTrash confirmPurge preservesPrivate protAgent doneVer confVer : Bool) :",
                f"    evaluateCardArchiveTrashGateV194 CardLifecycleAction.{act} {ih_b} {cl_b} inTrash confirmPurge preservesPrivate protAgent doneVer confVer =",
                f"      evalCardArchiveTrashV194Model CardLifecycleAction.{act} {ih_b} {cl_b} inTrash confirmPurge preservesPrivate protAgent doneVer confVer := by",
                "  cases inTrash <;> cases confirmPurge <;> cases preservesPrivate <;> cases protAgent <;> cases doneVer <;> cases confVer <;> rfl",
                "",
            )
        ],
        "/-- Exported 1280-state table matches `evalCardArchiveTrashV194Model` everywhere. -/",
        "theorem table_v194_matches_model",
        "    (action : CardLifecycleAction)",
        "    (isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer : Bool) :",
        "    evaluateCardArchiveTrashGateV194 action isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer =",
        "      evalCardArchiveTrashV194Model action isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer := by",
        "  cases action <;> cases isHuman <;> cases claimed",
        *[
            f"  · exact table_v194_eq_model_{act}_{ih_b}_{cl_b} inTrash confirmPurge preservesPrivate protAgent doneVer confVer"
            for act in actions
            for ih_b in ("false", "true")
            for cl_b in ("false", "true")
        ],
        "",
        "/-- Private-boundary violation (`preservesPrivate = false`) ALWAYS denies unconditionally in v1.9.4. -/",
        "theorem private_boundary_violation_always_denies_v194",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge protAgent doneVer confVer : Bool) :",
        "    evaluateCardArchiveTrashGateV194 action isHuman claimed inTrash confirmPurge false protAgent doneVer confVer =",
        "      CardArchiveTrashDecisionV194.deny_private_boundary_violation := by",
        "  rw [table_v194_matches_model]",
        "  cases action <;> rfl",
        "",
        "/-- Non-human agents NEVER trash `done`/verified/`BUG`/audit cards (`protectedAgentTrash = true`). -/",
        "theorem non_human_never_trashes_protected_card",
        "    (claimed inTrash confirmPurge preservesPrivate doneVer confVer : Bool) :",
        "    evaluateCardArchiveTrashGateV194 CardLifecycleAction.trash false claimed inTrash confirmPurge preservesPrivate true doneVer confVer ≠",
        "      CardArchiveTrashDecisionV194.allow_trash := by",
        "  rw [table_v194_matches_model]",
        "  cases preservesPrivate <;> cases claimed <;> simp [evalCardArchiveTrashV194Model]",
        "",
        "/-- Unclaimed boundary-safe protected cards return `deny_agent_trash_protected_card` for non-human trash. -/",
        "theorem non_human_trash_protected_card_returns_specific_deny",
        "    (inTrash confirmPurge doneVer confVer : Bool) :",
        "    evaluateCardArchiveTrashGateV194 CardLifecycleAction.trash false false inTrash confirmPurge true true doneVer confVer =",
        "      CardArchiveTrashDecisionV194.deny_agent_trash_protected_card := by",
        "  rw [table_v194_matches_model]",
        "  rfl",
        "",
        "/-- Humans trashing verified `done` cards must explicitly pass `confirmVerifiedDelete = true`. -/",
        "theorem human_verified_trash_requires_confirm",
        "    (claimed inTrash confirmPurge preservesPrivate protAgent : Bool) :",
        "    evaluateCardArchiveTrashGateV194 CardLifecycleAction.trash true claimed inTrash confirmPurge preservesPrivate protAgent true false ≠",
        "      CardArchiveTrashDecisionV194.allow_trash := by",
        "  rw [table_v194_matches_model]",
        "  cases preservesPrivate <;> cases claimed <;> simp [evalCardArchiveTrashV194Model]",
        "",
        "/-- Permanent `purge` remains strictly human-only, trashed-only, confirmed-only, unclaimed, and boundary-safe in v1.9.4. -/",
        "theorem purge_strictly_human_trashed_confirmed_unclaimed_iff_v194",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer : Bool) :",
        "    evaluateCardArchiveTrashGateV194 action isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer =",
        "      CardArchiveTrashDecisionV194.allow_human_permanent_purge ↔",
        "    (action = CardLifecycleAction.purge ∧ isHuman = true ∧ claimed = false ∧ inTrash = true ∧ confirmPurge = true ∧ preservesPrivate = true) := by",
        "  rw [table_v194_matches_model]",
        "  cases action <;> cases isHuman <;> cases claimed <;> cases inTrash <;> cases confirmPurge <;> cases preservesPrivate <;> cases protAgent <;> cases doneVer <;> cases confVer <;> simp [evalCardArchiveTrashV194Model]",
        "",
        "/-- Non-human actors (`isHuman = false`) NEVER execute permanent purge in v1.9.4. -/",
        "theorem non_human_never_purges_v194",
        "    (action : CardLifecycleAction) (claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer : Bool) :",
        "    evaluateCardArchiveTrashGateV194 action false claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer ≠",
        "      CardArchiveTrashDecisionV194.allow_human_permanent_purge := by",
        "  rw [table_v194_matches_model]",
        "  cases action <;> cases preservesPrivate <;> cases claimed <;> cases inTrash <;> cases protAgent <;> simp [evalCardArchiveTrashV194Model]",
        "",
        "/-- Exhaustive coverage: every v1.9.4 state maps to one of the 14 `CardArchiveTrashDecisionV194` constructors. -/",
        "theorem gate_v194_exhaustive_coverage",
        "    (action : CardLifecycleAction) (isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer : Bool) :",
        *[
            f"    evaluateCardArchiveTrashGateV194 action isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer = CardArchiveTrashDecisionV194.{d}"
            + (" ∨" if i < len(cns_card_lifecycle.EXPANDED_CARD_ARCHIVE_TRASH_GATE_DECISIONS) - 1 else " := by")
            for i, d in enumerate(cns_card_lifecycle.EXPANDED_CARD_ARCHIVE_TRASH_GATE_DECISIONS)
        ],
        "  cases evaluateCardArchiveTrashGateV194 action isHuman claimed inTrash confirmPurge preservesPrivate protAgent doneVer confVer <;> decide",
        "",
        "end CnsFormal.CardArchiveTrashGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_owner_email_cos_gate_matrix_lean() -> str:
    """Export live ``cns_email_cos.evaluate_owner_email_cos_gate`` across all 64 states."""
    decisions = cns_email_cos.OWNER_EMAIL_COS_GATE_DECISIONS
    arms: list[str] = []
    for spf in (False, True):
        for dkim in (False, True):
            for dmarc in (False, True):
                for is_owner in (False, True):
                    for not_loop in (False, True):
                        for not_replayed in (False, True):
                            dec = cns_email_cos.evaluate_owner_email_cos_gate(
                                spf_pass=spf,
                                dkim_pass=dkim,
                                dmarc_pass=dmarc,
                                sender_in_owner_emails=is_owner,
                                not_self_or_auto_loop=not_loop,
                                not_replayed=not_replayed,
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected owner email CoS decision {dec!r}")
                            arms.append(
                                f"  | {_lean_bool(spf)}, {_lean_bool(dkim)}, {_lean_bool(dmarc)}, "
                                f"{_lean_bool(is_owner)}, {_lean_bool(not_loop)}, {_lean_bool(not_replayed)} => "
                                f"OwnerEmailCosDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_email_cos.py",
        "-/",
        "",
        "namespace CnsFormal.OwnerEmailCosGateMatrix",
        "",
        "inductive OwnerEmailCosDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isQuarantineToInbox : OwnerEmailCosDecision → Bool",
        "  | OwnerEmailCosDecision.allow_owner_cos_dispatch => false",
        "  | _ => true",
        "",
        "/-- 64-state Owner Email-to-CoS authentication & anti-loop gate exported directly from",
        "    `cns_email_cos.evaluate_owner_email_cos_gate`. -/",
        "def evaluateOwnerEmailCosGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → OwnerEmailCosDecision",
        *arms,
        "",
        "/-- `allow_owner_cos_dispatch` holds iff ALL 6 preconditions (SPF, DKIM, DMARC, owner, anti-loop, anti-replay) are true. -/",
        "theorem allow_owner_cos_dispatch_iff",
        "    (spf dkim dmarc isOwner notLoop notReplayed : Bool) :",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed =",
        "      OwnerEmailCosDecision.allow_owner_cos_dispatch ↔",
        "    (spf = true ∧ dkim = true ∧ dmarc = true ∧ isOwner = true ∧ notLoop = true ∧ notReplayed = true) := by",
        "  cases spf <;> cases dkim <;> cases dmarc <;> cases isOwner <;> cases notLoop <;> cases notReplayed <;> decide",
        "",
        "/-- ANY failed check unconditionally quarantines to `#1 Inbox` (never dispatches to CoS). -/",
        "theorem any_failure_quarantines_to_inbox",
        "    (spf dkim dmarc isOwner notLoop notReplayed : Bool) :",
        "    !(spf && dkim && dmarc && isOwner && notLoop && notReplayed) = true →",
        "    isQuarantineToInbox (evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed) = true := by",
        "  cases spf <;> cases dkim <;> cases dmarc <;> cases isOwner <;> cases notLoop <;> cases notReplayed <;> decide",
        "",
        "/-- SPF failure unconditionally quarantines to `#1 Inbox`. -/",
        "theorem spf_failure_quarantines (dkim dmarc isOwner notLoop notReplayed : Bool) :",
        "    evaluateOwnerEmailCosGate false dkim dmarc isOwner notLoop notReplayed =",
        "      OwnerEmailCosDecision.quarantine_to_inbox_spf_failed := by",
        "  cases dkim <;> cases dmarc <;> cases isOwner <;> cases notLoop <;> cases notReplayed <;> decide",
        "",
        "/-- DKIM failure unconditionally quarantines to `#1 Inbox`. -/",
        "theorem dkim_failure_quarantines (spf dmarc isOwner notLoop notReplayed : Bool) :",
        "    isQuarantineToInbox (evaluateOwnerEmailCosGate spf false dmarc isOwner notLoop notReplayed) = true := by",
        "  cases spf <;> cases dmarc <;> cases isOwner <;> cases notLoop <;> cases notReplayed <;> decide",
        "",
        "/-- DMARC failure unconditionally quarantines to `#1 Inbox`. -/",
        "theorem dmarc_failure_quarantines (spf dkim isOwner notLoop notReplayed : Bool) :",
        "    isQuarantineToInbox (evaluateOwnerEmailCosGate spf dkim false isOwner notLoop notReplayed) = true := by",
        "  cases spf <;> cases dkim <;> cases isOwner <;> cases notLoop <;> cases notReplayed <;> decide",
        "",
        "/-- Non-owner sender unconditionally quarantines to `#1 Inbox`. -/",
        "theorem non_owner_sender_quarantines (spf dkim dmarc notLoop notReplayed : Bool) :",
        "    isQuarantineToInbox (evaluateOwnerEmailCosGate spf dkim dmarc false notLoop notReplayed) = true := by",
        "  cases spf <;> cases dkim <;> cases dmarc <;> cases notLoop <;> cases notReplayed <;> decide",
        "",
        "/-- Self-reply / auto-reply loop unconditionally quarantines to `#1 Inbox`. -/",
        "theorem loop_detected_quarantines (spf dkim dmarc isOwner notReplayed : Bool) :",
        "    isQuarantineToInbox (evaluateOwnerEmailCosGate spf dkim dmarc isOwner false notReplayed) = true := by",
        "  cases spf <;> cases dkim <;> cases dmarc <;> cases isOwner <;> cases notReplayed <;> decide",
        "",
        "/-- Replayed message ID unconditionally quarantines to `#1 Inbox`. -/",
        "theorem replayed_email_quarantines (spf dkim dmarc isOwner notLoop : Bool) :",
        "    isQuarantineToInbox (evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop false) = true := by",
        "  cases spf <;> cases dkim <;> cases dmarc <;> cases isOwner <;> cases notLoop <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 7 `OwnerEmailCosDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (spf dkim dmarc isOwner notLoop notReplayed : Bool) :",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed = OwnerEmailCosDecision.allow_owner_cos_dispatch ∨",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed = OwnerEmailCosDecision.quarantine_to_inbox_spf_failed ∨",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed = OwnerEmailCosDecision.quarantine_to_inbox_dkim_failed ∨",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed = OwnerEmailCosDecision.quarantine_to_inbox_dmarc_failed ∨",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed = OwnerEmailCosDecision.quarantine_to_inbox_sender_not_owner ∨",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed = OwnerEmailCosDecision.quarantine_to_inbox_loop_detected ∨",
        "    evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed = OwnerEmailCosDecision.quarantine_to_inbox_replayed := by",
        "  cases evaluateOwnerEmailCosGate spf dkim dmarc isOwner notLoop notReplayed <;> decide",
        "",
        "end CnsFormal.OwnerEmailCosGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_destructive_guard_gate_matrix_lean() -> str:
    """Export live ``cns_guard.evaluate_destructive_guard_gate`` across all 48 states."""
    risks = cns_guard.VALID_COMMAND_RISKS
    decisions = cns_guard.DESTRUCTIVE_GUARD_GATE_DECISIONS
    arms: list[str] = []
    for risk in risks:
        for in_scope in (False, True):
            for freeze_active in (False, True):
                for approved in (False, True):
                    for protected in (False, True):
                        dec = cns_guard.evaluate_destructive_guard_gate(
                            command_risk=risk,
                            inside_freeze_scope=in_scope,
                            freeze_active=freeze_active,
                            explicit_human_approval=approved,
                            is_constitution_or_protected=protected,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected destructive guard decision {dec!r}")
                        arms.append(
                            f"  | CommandRisk.{risk}, {_lean_bool(in_scope)}, "
                            f"{_lean_bool(freeze_active)}, {_lean_bool(approved)}, "
                            f"{_lean_bool(protected)} => DestructiveGuardDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_guard.py",
        "-/",
        "",
        "namespace CnsFormal.DestructiveGuardGateMatrix",
        "",
        "inductive CommandRisk where",
        *[f"  | {r}" for r in risks],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive DestructiveGuardDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isBlocked : DestructiveGuardDecision → Bool",
        "  | DestructiveGuardDecision.allow => false",
        "  | DestructiveGuardDecision.warn => false",
        "  | _ => true",
        "",
        "def evalDestructiveGuardModel",
        "    (risk : CommandRisk) (inScope freezeActive approved protectedPath : Bool) : DestructiveGuardDecision :=",
        "  if protectedPath then DestructiveGuardDecision.block_protected_immutable",
        "  else if risk == CommandRisk.destructive && !approved then DestructiveGuardDecision.block_destructive",
        "  else if freezeActive && !inScope then DestructiveGuardDecision.block_out_of_freeze",
        "  else if risk == CommandRisk.destructive then DestructiveGuardDecision.warn",
        "  else if risk == CommandRisk.caution && !approved then DestructiveGuardDecision.warn",
        "  else DestructiveGuardDecision.allow",
        "",
        "/-- 48-state Destructive-Command Guard & Temporary Edit-Scope Freeze gate exported directly",
        "    from `cns_guard.evaluate_destructive_guard_gate`. -/",
        "def evaluateDestructiveGuardGate :",
        "    CommandRisk → Bool → Bool → Bool → Bool → DestructiveGuardDecision",
        *arms,
        "",
        "/-- Exported 48-state table matches `evalDestructiveGuardModel` everywhere. -/",
        "theorem table_matches_model",
        "    (risk : CommandRisk) (inScope freezeActive approved protectedPath : Bool) :",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath =",
        "      evalDestructiveGuardModel risk inScope freezeActive approved protectedPath := by",
        "  cases risk <;> cases inScope <;> cases freezeActive <;> cases approved <;> cases protectedPath <;> rfl",
        "",
        "/-- Constitutional and protected paths ALWAYS block unconditionally (`block_protected_immutable`),",
        "    even when `explicit_human_approval = true`. -/",
        "theorem protected_immutable_always_blocks",
        "    (risk : CommandRisk) (inScope freezeActive approved : Bool) :",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved true =",
        "      DestructiveGuardDecision.block_protected_immutable := by",
        "  cases risk <;> cases inScope <;> cases freezeActive <;> cases approved <;> decide",
        "",
        "/-- Destructive commands NEVER return `allow` (at best `warn` when approved, in-scope, and unprotected). -/",
        "theorem destructive_never_allows",
        "    (inScope freezeActive approved protectedPath : Bool) :",
        "    evaluateDestructiveGuardGate CommandRisk.destructive inScope freezeActive approved protectedPath ≠",
        "      DestructiveGuardDecision.allow := by",
        "  cases inScope <;> cases freezeActive <;> cases approved <;> cases protectedPath <;> decide",
        "",
        "/-- Destructive commands without explicit human approval ALWAYS block (`isBlocked = true`). -/",
        "theorem destructive_without_approval_always_blocks",
        "    (inScope freezeActive protectedPath : Bool) :",
        "    isBlocked (evaluateDestructiveGuardGate CommandRisk.destructive inScope freezeActive false protectedPath) = true := by",
        "  cases inScope <;> cases freezeActive <;> cases protectedPath <;> decide",
        "",
        "/-- Out-of-freeze-scope mutations when `freeze_active = true` ALWAYS block (`block_out_of_freeze` or stronger). -/",
        "theorem out_of_freeze_always_blocks_when_frozen",
        "    (risk : CommandRisk) (approved protectedPath : Bool) :",
        "    isBlocked (evaluateDestructiveGuardGate risk false true approved protectedPath) = true := by",
        "  cases risk <;> cases approved <;> cases protectedPath <;> decide",
        "",
        "/-- Benign in-scope safe commands on non-protected paths ALWAYS return `allow`. -/",
        "theorem benign_in_scope_safe_allows",
        "    (freezeActive approved : Bool) :",
        "    evaluateDestructiveGuardGate CommandRisk.safe true freezeActive approved false =",
        "      DestructiveGuardDecision.allow := by",
        "  cases freezeActive <;> cases approved <;> decide",
        "",
        "/-- Caution commands in-scope without explicit approval warn rather than silently allowing or blocking. -/",
        "theorem caution_in_scope_unapproved_warns",
        "    (freezeActive : Bool) :",
        "    evaluateDestructiveGuardGate CommandRisk.caution true freezeActive false false =",
        "      DestructiveGuardDecision.warn := by",
        "  cases freezeActive <;> decide",
        "",
        "/-- Exact characterization of `allow`: unprotected, (in-scope or not frozen), and either `safe` or approved `caution`. -/",
        "theorem allow_iff_safe_or_approved_caution_in_scope_unprotected",
        "    (risk : CommandRisk) (inScope freezeActive approved protectedPath : Bool) :",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath =",
        "      DestructiveGuardDecision.allow ↔",
        "    (protectedPath = false ∧ (!freezeActive || inScope) = true ∧",
        "      (risk = CommandRisk.safe ∨ (risk = CommandRisk.caution ∧ approved = true))) := by",
        "  cases risk <;> cases inScope <;> cases freezeActive <;> cases approved <;> cases protectedPath <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 5 `DestructiveGuardDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (risk : CommandRisk) (inScope freezeActive approved protectedPath : Bool) :",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath = DestructiveGuardDecision.allow ∨",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath = DestructiveGuardDecision.warn ∨",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath = DestructiveGuardDecision.block_destructive ∨",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath = DestructiveGuardDecision.block_out_of_freeze ∨",
        "    evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath = DestructiveGuardDecision.block_protected_immutable := by",
        "  cases evaluateDestructiveGuardGate risk inScope freezeActive approved protectedPath <;> decide",
        "",
        "end CnsFormal.DestructiveGuardGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_visibility_exception_gate_matrix_lean() -> str:
    """Export live ``cns_privacy.evaluate_visibility_exception_gate`` across all 384 states."""
    postures = cns_privacy.VISIBILITY_GATE_POSTURES
    content_classes = cns_privacy.VISIBILITY_GATE_CONTENT_CLASSES
    surfaces = cns_privacy.VISIBILITY_GATE_SURFACES
    decisions = cns_privacy.VISIBILITY_GATE_DECISIONS

    posture_ctor = {
        "public": "public_posture",
        "private_may_publish": "private_may_publish",
        "private_team": "private_team",
        "local_only": "local_only",
    }

    arms: list[str] = []
    for rp in postures:
        for cc in content_classes:
            for ts in surfaces:
                for pin_ok in (False, True):
                    for floor_blocked in (False, True):
                        for exc_ok in (False, True):
                            dec = cns_privacy.evaluate_visibility_exception_gate(
                                rp, cc, ts, pin_ok, floor_blocked, exc_ok
                            )
                            if dec not in decisions:
                                raise RuntimeError(f"Unexpected visibility exception gate decision {dec!r}")
                            arms.append(
                                f"  | RepoPosture.{posture_ctor[rp]}, ContentClass.{cc}, TargetSurface.{ts}, "
                                f"{_lean_bool(pin_ok)}, {_lean_bool(floor_blocked)}, {_lean_bool(exc_ok)} => "
                                f"VisibilityGateDecision.{dec}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_privacy.py",
        "-/",
        "",
        "namespace CnsFormal.VisibilityExceptionGateMatrix",
        "",
        "inductive RepoPosture where",
        *[f"  | {posture_ctor[p]}" for p in postures],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ContentClass where",
        *[f"  | {c}" for c in content_classes],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive TargetSurface where",
        *[f"  | {s}" for s in surfaces],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive VisibilityGateDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : VisibilityGateDecision → Bool",
        "  | VisibilityGateDecision.allow_public_tracked => true",
        "  | VisibilityGateDecision.allow_repo_private_tracked => true",
        "  | VisibilityGateDecision.allow_local_gitignored => true",
        "  | VisibilityGateDecision.allow_public_export => true",
        "  | VisibilityGateDecision.allow_human_exception => true",
        "  | _ => false",
        "",
        "def evalVisibilityExceptionModel",
        "    (rp : RepoPosture) (cc : ContentClass) (ts : TargetSurface)",
        "    (pinOk floorBlocked excOk : Bool) : VisibilityGateDecision :=",
        "  match cc with",
        "  | ContentClass.raw_credential_or_eos_local_secret => VisibilityGateDecision.deny_hard_never_commit",
        "  | ContentClass.local_private_only =>",
        "    match ts with",
        "    | TargetSurface.public_export => VisibilityGateDecision.deny_public_export_private",
        "    | TargetSurface.git_tracked => VisibilityGateDecision.deny_local_private_in_git",
        "    | TargetSurface.local_gitignored => VisibilityGateDecision.allow_local_gitignored",
        "  | ContentClass.confidential_business_or_pii =>",
        "    match ts with",
        "    | TargetSurface.public_export => VisibilityGateDecision.deny_public_export_private",
        "    | TargetSurface.local_gitignored => VisibilityGateDecision.allow_local_gitignored",
        "    | TargetSurface.git_tracked =>",
        "      if floorBlocked then VisibilityGateDecision.deny_hard_floor",
        "      else if !pinOk then VisibilityGateDecision.deny_policy_pin_tampered",
        "      else if (rp == RepoPosture.private_team || rp == RepoPosture.local_only) then",
        "        VisibilityGateDecision.allow_repo_private_tracked",
        "      else if excOk then VisibilityGateDecision.allow_human_exception",
        "      else VisibilityGateDecision.deny_posture_requires_private",
        "  | ContentClass.public_safe =>",
        "    match ts with",
        "    | TargetSurface.local_gitignored => VisibilityGateDecision.allow_local_gitignored",
        "    | TargetSurface.public_export =>",
        "      if floorBlocked then VisibilityGateDecision.deny_hard_floor",
        "      else VisibilityGateDecision.allow_public_export",
        "    | TargetSurface.git_tracked =>",
        "      if floorBlocked then VisibilityGateDecision.deny_hard_floor",
        "      else VisibilityGateDecision.allow_public_tracked",
        "",
        "/-- 384-state Visibility, Posture, Pin, and Human Exception gate exported directly from",
        "    `cns_privacy.evaluate_visibility_exception_gate`. -/",
        "def evaluateVisibilityExceptionGate :",
        "    RepoPosture → ContentClass → TargetSurface → Bool → Bool → Bool → VisibilityGateDecision",
        *arms,
        "",
        "/-- Exported 384-state table matches `evalVisibilityExceptionModel` everywhere. -/",
        "theorem table_matches_model",
        "    (rp : RepoPosture) (cc : ContentClass) (ts : TargetSurface)",
        "    (pinOk floorBlocked excOk : Bool) :",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk =",
        "      evalVisibilityExceptionModel rp cc ts pinOk floorBlocked excOk := by",
        "  cases rp <;> cases cc <;> cases ts <;> cases pinOk <;> cases floorBlocked <;> cases excOk <;> rfl",
        "",
        "/-- Raw credentials and `.cns-local`/`.eos-local` secrets ALWAYS yield `deny_hard_never_commit`,",
        "    even in `private_team` or with `human_exception_valid = true`. -/",
        "theorem raw_credential_never_allowed",
        "    (rp : RepoPosture) (ts : TargetSurface) (pinOk floorBlocked excOk : Bool) :",
        "    evaluateVisibilityExceptionGate rp ContentClass.raw_credential_or_eos_local_secret ts pinOk floorBlocked excOk =",
        "      VisibilityGateDecision.deny_hard_never_commit := by",
        "  cases rp <;> cases ts <;> cases pinOk <;> cases floorBlocked <;> cases excOk <;> decide",
        "",
        "/-- Unpinned or tampered policy pins (`policy_pin_valid = false`) NEVER allow confidential",
        "    content in Git-tracked paths (blocks `private_team` tracking & exceptions). -/",
        "theorem unpinned_tamper_blocks_confidential_git",
        "    (rp : RepoPosture) (floorBlocked excOk : Bool) :",
        "    isAllowDecision",
        "      (evaluateVisibilityExceptionGate rp ContentClass.confidential_business_or_pii TargetSurface.git_tracked false floorBlocked excOk) =",
        "      false := by",
        "  cases rp <;> cases floorBlocked <;> cases excOk <;> decide",
        "",
        "/-- Confidential business data or PII NEVER passes `public_export`. -/",
        "theorem confidential_never_passes_public_export",
        "    (rp : RepoPosture) (pinOk floorBlocked excOk : Bool) :",
        "    evaluateVisibilityExceptionGate rp ContentClass.confidential_business_or_pii TargetSurface.public_export pinOk floorBlocked excOk =",
        "      VisibilityGateDecision.deny_public_export_private := by",
        "  cases rp <;> cases pinOk <;> cases floorBlocked <;> cases excOk <;> decide",
        "",
        "/-- `local_private_only` NEVER passes Git-tracked storage or `public_export`. -/",
        "theorem local_private_never_in_git_or_public_export",
        "    (rp : RepoPosture) (pinOk floorBlocked excOk : Bool) :",
        "    evaluateVisibilityExceptionGate rp ContentClass.local_private_only TargetSurface.git_tracked pinOk floorBlocked excOk =",
        "      VisibilityGateDecision.deny_local_private_in_git ∧",
        "    evaluateVisibilityExceptionGate rp ContentClass.local_private_only TargetSurface.public_export pinOk floorBlocked excOk =",
        "      VisibilityGateDecision.deny_public_export_private := by",
        "  cases rp <;> cases pinOk <;> cases floorBlocked <;> cases excOk <;> decide",
        "",
        "/-- `private_team` allows pinned confidential `repo_private` content when not blocked by hard floor. -/",
        "theorem private_team_allows_pinned_repo_private",
        "    (excOk : Bool) :",
        "    evaluateVisibilityExceptionGate RepoPosture.private_team ContentClass.confidential_business_or_pii TargetSurface.git_tracked true false excOk =",
        "      VisibilityGateDecision.allow_repo_private_tracked := by",
        "  cases excOk <;> decide",
        "",
        "/-- Valid human exceptions are honored for confidential content under `public` or `private_may_publish`",
        "    when the policy pin is valid and no hard floor blocks. -/",
        "theorem valid_human_exception_honored_when_pinned",
        "    (rp : RepoPosture) :",
        "    (rp = RepoPosture.public_posture ∨ rp = RepoPosture.private_may_publish) →",
        "    evaluateVisibilityExceptionGate rp ContentClass.confidential_business_or_pii TargetSurface.git_tracked true false true =",
        "      VisibilityGateDecision.allow_human_exception := by",
        "  cases rp <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 11 `VisibilityGateDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (rp : RepoPosture) (cc : ContentClass) (ts : TargetSurface)",
        "    (pinOk floorBlocked excOk : Bool) :",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.allow_public_tracked ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.allow_repo_private_tracked ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.allow_local_gitignored ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.allow_public_export ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.allow_human_exception ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.deny_hard_never_commit ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.deny_local_private_in_git ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.deny_public_export_private ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.deny_hard_floor ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.deny_policy_pin_tampered ∨",
        "    evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk = VisibilityGateDecision.deny_posture_requires_private := by",
        "  cases evaluateVisibilityExceptionGate rp cc ts pinOk floorBlocked excOk <;> decide",
        "",
        "end CnsFormal.VisibilityExceptionGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_model_routing_budget_gate_matrix_lean() -> str:
    """Export live ``cns_llm_router.evaluate_model_routing_budget_gate`` across all 256 states."""
    decisions = cns_llm_router.MODEL_ROUTING_BUDGET_GATE_DECISIONS
    arms: list[str] = []
    for pc in (False, True):
        for ip in (False, True):
            for wb in (False, True):
                for co in (False, True):
                    for vf in (False, True):
                        for ft in (False, True):
                            for cb in (False, True):
                                for nt in (False, True):
                                    dec = cns_llm_router.evaluate_model_routing_budget_gate(
                                        pc, ip, wb, co, vf, ft, cb, nt
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected model routing budget gate decision {dec!r}")
                                    arms.append(
                                        f"  | {_lean_bool(pc)}, {_lean_bool(ip)}, {_lean_bool(wb)}, {_lean_bool(co)}, "
                                        f"{_lean_bool(vf)}, {_lean_bool(ft)}, {_lean_bool(cb)}, {_lean_bool(nt)} => "
                                        f"ModelRoutingBudgetDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_llm_router.py",
        "-/",
        "",
        "namespace CnsFormal.ModelRoutingBudgetGateMatrix",
        "",
        "inductive ModelRoutingBudgetDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : ModelRoutingBudgetDecision → Bool",
        "  | ModelRoutingBudgetDecision.allow_zero_cost_call => true",
        "  | ModelRoutingBudgetDecision.allow_paid_call => true",
        "  | _ => false",
        "",
        "def evalModelRoutingBudgetModel",
        "    (providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed",
        "     verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    ModelRoutingBudgetDecision :=",
        "  if !cardOverrideAllowed then ModelRoutingBudgetDecision.deny_untrusted_card_override",
        "  else if !notTruncatedMaxTokens then ModelRoutingBudgetDecision.fail_truncated_max_tokens",
        "  else if !verifierFamilyOk then ModelRoutingBudgetDecision.deny_verifier_same_family",
        "  else if !fallbackTierAllowed then ModelRoutingBudgetDecision.deny_unapproved_fallback_escalation",
        "  else if !providerConfigured then ModelRoutingBudgetDecision.downgrade_zero_cost_unconfigured",
        "  else if isPaidProvider && !withinBudgetCaps then ModelRoutingBudgetDecision.downgrade_zero_cost_cap_breach",
        "  else if !circuitBreakerClosed then ModelRoutingBudgetDecision.deny_circuit_open",
        "  else if isPaidProvider then ModelRoutingBudgetDecision.allow_paid_call",
        "  else ModelRoutingBudgetDecision.allow_zero_cost_call",
        "",
        "/-- 256-state Model Routing, Budget & Verifier Gate exported directly from",
        "    `cns_llm_router.evaluate_model_routing_budget_gate`. -/",
        "def evaluateModelRoutingBudgetGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → ModelRoutingBudgetDecision",
        *arms,
        "",
        "private theorem table_eq_model_ff",
        "    (withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate false false withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens =",
        "      evalModelRoutingBudgetModel false false withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens := by",
        "  cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> rfl",
        "",
        "private theorem table_eq_model_ft",
        "    (withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate false true withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens =",
        "      evalModelRoutingBudgetModel false true withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens := by",
        "  cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> rfl",
        "",
        "private theorem table_eq_model_tf",
        "    (withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate true false withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens =",
        "      evalModelRoutingBudgetModel true false withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens := by",
        "  cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> rfl",
        "",
        "private theorem table_eq_model_tt",
        "    (withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate true true withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens =",
        "      evalModelRoutingBudgetModel true true withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens := by",
        "  cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> rfl",
        "",
        "/-- Exported 256-state table matches `evalModelRoutingBudgetModel` everywhere. -/",
        "theorem table_matches_model",
        "    (providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed",
        "     verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens =",
        "      evalModelRoutingBudgetModel providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens := by",
        "  cases providerConfigured <;> cases isPaidProvider",
        "  · exact table_eq_model_ff withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens",
        "  · exact table_eq_model_ft withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens",
        "  · exact table_eq_model_tf withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens",
        "  · exact table_eq_model_tt withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens",
        "",
        "/-- Unconfigured provider (`providerConfigured = false`) NEVER spends paid quota (`≠ allow_paid_call`). -/",
        "theorem unconfigured_never_spends",
        "    (isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate false isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens ≠",
        "      ModelRoutingBudgetDecision.allow_paid_call := by",
        "  rw [table_matches_model]",
        "  cases isPaidProvider <;> cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> decide",
        "",
        "/-- Paid calls breaching budget caps (`isPaidProvider = true`, `withinBudgetCaps = false`)",
        "    never return `allow_paid_call` and downgrade to `downgrade_zero_cost_cap_breach` when higher guards pass. -/",
        "theorem cap_breach_downgrades_to_zero_cost",
        "    (providerConfigured cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate providerConfigured true false cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens ≠",
        "      ModelRoutingBudgetDecision.allow_paid_call ∧",
        "    evaluateModelRoutingBudgetGate true true false true true true circuitBreakerClosed true =",
        "      ModelRoutingBudgetDecision.downgrade_zero_cost_cap_breach := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases providerConfigured <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> decide",
        "",
        "/-- Cross-model verifier same-family collision (`verifierFamilyOk = false`) NEVER allows a call. -/",
        "theorem verifier_same_family_denied",
        "    (providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    isAllowDecision",
        "      (evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed false fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases providerConfigured <;> cases isPaidProvider <;> cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> decide",
        "",
        "/-- Unapproved fallback cost-tier escalation (`fallbackTierAllowed = false`) NEVER allows a call. -/",
        "theorem unapproved_fallback_escalation_denied",
        "    (providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    isAllowDecision",
        "      (evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk false circuitBreakerClosed notTruncatedMaxTokens) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases providerConfigured <;> cases isPaidProvider <;> cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> decide",
        "",
        "/-- `MAX_TOKENS` / length truncation (`notTruncatedMaxTokens = false`) NEVER silently succeeds. -/",
        "theorem max_tokens_never_silent_success",
        "    (providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed : Bool) :",
        "    isAllowDecision",
        "      (evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed false) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases providerConfigured <;> cases isPaidProvider <;> cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> decide",
        "",
        "/-- Untrusted or disallowed card `model_profile:` override (`cardOverrideAllowed = false`)",
        "    ALWAYS returns `deny_untrusted_card_override`. -/",
        "theorem untrusted_card_override_denied",
        "    (providerConfigured isPaidProvider withinBudgetCaps verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps false verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens =",
        "      ModelRoutingBudgetDecision.deny_untrusted_card_override := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Exact characterization: `allow_paid_call` holds iff all 8 safety/budget predicates are `true`. -/",
        "theorem allow_paid_call_iff",
        "    (providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed",
        "     verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens =",
        "      ModelRoutingBudgetDecision.allow_paid_call ↔",
        "    (providerConfigured = true ∧ isPaidProvider = true ∧ withinBudgetCaps = true ∧",
        "     cardOverrideAllowed = true ∧ verifierFamilyOk = true ∧ fallbackTierAllowed = true ∧",
        "     circuitBreakerClosed = true ∧ notTruncatedMaxTokens = true) := by",
        "  rw [table_matches_model]",
        "  cases providerConfigured <;> cases isPaidProvider <;> cases withinBudgetCaps <;> cases cardOverrideAllowed <;> cases verifierFamilyOk <;> cases fallbackTierAllowed <;> cases circuitBreakerClosed <;> cases notTruncatedMaxTokens <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `ModelRoutingBudgetDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed",
        "     verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens : Bool) :",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.deny_untrusted_card_override ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.fail_truncated_max_tokens ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.deny_verifier_same_family ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.deny_unapproved_fallback_escalation ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.downgrade_zero_cost_unconfigured ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.downgrade_zero_cost_cap_breach ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.deny_circuit_open ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.allow_zero_cost_call ∨",
        "    evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens = ModelRoutingBudgetDecision.allow_paid_call := by",
        "  cases evaluateModelRoutingBudgetGate providerConfigured isPaidProvider withinBudgetCaps cardOverrideAllowed verifierFamilyOk fallbackTierAllowed circuitBreakerClosed notTruncatedMaxTokens <;> decide",
        "",
        "end CnsFormal.ModelRoutingBudgetGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_external_skill_admission_gate_matrix_lean() -> str:
    """Export live ``cns_skills.evaluate_external_skill_admission_gate`` across all 192 states."""
    actors = cns_skills.EXTERNAL_SKILL_ACTOR_KINDS
    decisions = cns_skills.EXTERNAL_SKILL_ADMISSION_GATE_DECISIONS
    arms: list[str] = []
    for ak in actors:
        for sa in (False, True):
            for pv in (False, True):
                for ol in (False, True):
                    for tc in (False, True):
                        for mo in (False, True):
                            for rc in (False, True):
                                dec = cns_skills.evaluate_external_skill_admission_gate(
                                    ak, sa, pv, ol, tc, mo, rc
                                )
                                if dec not in decisions:
                                    raise RuntimeError(f"Unexpected external skill admission decision {dec!r}")
                                arms.append(
                                    f"  | ExternalSkillActorKind.{ak}, {_lean_bool(sa)}, {_lean_bool(pv)}, "
                                    f"{_lean_bool(ol)}, {_lean_bool(tc)}, {_lean_bool(mo)}, {_lean_bool(rc)} => "
                                    f"ExternalSkillAdmissionDecision.{dec}"
                                )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_skills.py",
        "-/",
        "",
        "namespace CnsFormal.ExternalSkillAdmissionGateMatrix",
        "",
        "inductive ExternalSkillActorKind where",
        *[f"  | {a}" for a in actors],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ExternalSkillAdmissionDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAdmitDecision : ExternalSkillAdmissionDecision → Bool",
        "  | ExternalSkillAdmissionDecision.allow_direct => true",
        "  | ExternalSkillAdmissionDecision.allow_constrained => true",
        "  | _ => false",
        "",
        "def evalExternalSkillAdmissionModel",
        "    (actor : ExternalSkillActorKind)",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    ExternalSkillAdmissionDecision :=",
        "  if !trapClean then ExternalSkillAdmissionDecision.deny_trap_or_constitution_violation",
        "  else if !sourceAllowlisted then ExternalSkillAdmissionDecision.deny_unallowlisted_source",
        "  else if !pinnedValid then ExternalSkillAdmissionDecision.deny_unpinned_ref_or_sha256",
        "  else if !osiLicenseOk then ExternalSkillAdmissionDecision.deny_non_osi_license",
        "  else match actor with",
        "  | ExternalSkillActorKind.unapproved_agent => ExternalSkillAdmissionDecision.deny_unapproved_actor",
        "  | ExternalSkillActorKind.mandated_agent =>",
        "    if !mandateOptedIn then ExternalSkillAdmissionDecision.deny_mandated_agent_not_opted_in",
        "    else ExternalSkillAdmissionDecision.allow_constrained",
        "  | ExternalSkillActorKind.human =>",
        "    if requiresConstrained then ExternalSkillAdmissionDecision.allow_constrained",
        "    else ExternalSkillAdmissionDecision.allow_direct",
        "",
        "/-- 192-state External Skill Catalog Admission Gate exported directly from",
        "    `cns_skills.evaluate_external_skill_admission_gate`. -/",
        "def evaluateExternalSkillAdmissionGate :",
        "    ExternalSkillActorKind → Bool → Bool → Bool → Bool → Bool → Bool → ExternalSkillAdmissionDecision",
        *arms,
        "",
        "private theorem table_eq_model_human",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    evaluateExternalSkillAdmissionGate ExternalSkillActorKind.human sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained =",
        "      evalExternalSkillAdmissionModel ExternalSkillActorKind.human sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained := by",
        "  cases sourceAllowlisted <;> cases pinnedValid <;> cases osiLicenseOk <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> rfl",
        "",
        "private theorem table_eq_model_mandated",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    evaluateExternalSkillAdmissionGate ExternalSkillActorKind.mandated_agent sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained =",
        "      evalExternalSkillAdmissionModel ExternalSkillActorKind.mandated_agent sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained := by",
        "  cases sourceAllowlisted <;> cases pinnedValid <;> cases osiLicenseOk <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> rfl",
        "",
        "private theorem table_eq_model_unapproved",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    evaluateExternalSkillAdmissionGate ExternalSkillActorKind.unapproved_agent sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained =",
        "      evalExternalSkillAdmissionModel ExternalSkillActorKind.unapproved_agent sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained := by",
        "  cases sourceAllowlisted <;> cases pinnedValid <;> cases osiLicenseOk <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> rfl",
        "",
        "/-- Exported 192-state table matches `evalExternalSkillAdmissionModel` everywhere. -/",
        "theorem table_matches_model",
        "    (actor : ExternalSkillActorKind)",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained =",
        "      evalExternalSkillAdmissionModel actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained := by",
        "  cases actor",
        "  · exact table_eq_model_human sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained",
        "  · exact table_eq_model_mandated sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained",
        "  · exact table_eq_model_unapproved sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained",
        "",
        "/-- Any trap or Constitution Articles III–V violation (`trapClean = false`) is ALWAYS denied. -/",
        "theorem trap_or_constitution_violation_always_denied",
        "    (actor : ExternalSkillActorKind)",
        "    (sourceAllowlisted pinnedValid osiLicenseOk mandateOptedIn requiresConstrained : Bool) :",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk false mandateOptedIn requiresConstrained =",
        "      ExternalSkillAdmissionDecision.deny_trap_or_constitution_violation := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Unallowlisted source repositories (`sourceAllowlisted = false`) are ALWAYS denied. -/",
        "theorem unallowlisted_source_always_denied",
        "    (actor : ExternalSkillActorKind)",
        "    (pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    isAdmitDecision",
        "      (evaluateExternalSkillAdmissionGate actor false pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases pinnedValid <;> cases osiLicenseOk <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> decide",
        "",
        "/-- Unpinned branches/tags or SHA-256 mismatches (`pinnedValid = false`) are ALWAYS denied. -/",
        "theorem unpinned_ref_always_denied",
        "    (actor : ExternalSkillActorKind)",
        "    (sourceAllowlisted osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    isAdmitDecision",
        "      (evaluateExternalSkillAdmissionGate actor sourceAllowlisted false osiLicenseOk trapClean mandateOptedIn requiresConstrained) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases sourceAllowlisted <;> cases osiLicenseOk <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> decide",
        "",
        "/-- Missing or non-OSI licenses (`osiLicenseOk = false`) are ALWAYS denied. -/",
        "theorem non_osi_license_always_denied",
        "    (actor : ExternalSkillActorKind)",
        "    (sourceAllowlisted pinnedValid trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    isAdmitDecision",
        "      (evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid false trapClean mandateOptedIn requiresConstrained) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases actor <;> cases sourceAllowlisted <;> cases pinnedValid <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> decide",
        "",
        "/-- Unapproved agents (`actor = unapproved_agent`) NEVER approve any external skill. -/",
        "theorem unapproved_agent_never_admits",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    isAdmitDecision",
        "      (evaluateExternalSkillAdmissionGate ExternalSkillActorKind.unapproved_agent sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases sourceAllowlisted <;> cases pinnedValid <;> cases osiLicenseOk <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> decide",
        "",
        "/-- Mandated agents NEVER approve directly (`≠ allow_direct`); at best constrained when opted-in. -/",
        "theorem mandated_agent_never_admits_direct",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    evaluateExternalSkillAdmissionGate ExternalSkillActorKind.mandated_agent sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained ≠",
        "      ExternalSkillAdmissionDecision.allow_direct := by",
        "  rw [table_matches_model]",
        "  cases sourceAllowlisted <;> cases pinnedValid <;> cases osiLicenseOk <;> cases trapClean <;> cases mandateOptedIn <;> cases requiresConstrained <;> decide",
        "",
        "/-- Mandated agents without explicit human policy opt-in (`mandateOptedIn = false`) NEVER approve. -/",
        "theorem mandated_agent_without_mandate_never_admits",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean requiresConstrained : Bool) :",
        "    isAdmitDecision",
        "      (evaluateExternalSkillAdmissionGate ExternalSkillActorKind.mandated_agent sourceAllowlisted pinnedValid osiLicenseOk trapClean false requiresConstrained) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases sourceAllowlisted <;> cases pinnedValid <;> cases osiLicenseOk <;> cases trapClean <;> cases requiresConstrained <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 8 `ExternalSkillAdmissionDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (actor : ExternalSkillActorKind)",
        "    (sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained : Bool) :",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.allow_direct ∨",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.allow_constrained ∨",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.deny_trap_or_constitution_violation ∨",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.deny_unallowlisted_source ∨",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.deny_unpinned_ref_or_sha256 ∨",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.deny_non_osi_license ∨",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.deny_unapproved_actor ∨",
        "    evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained = ExternalSkillAdmissionDecision.deny_mandated_agent_not_opted_in := by",
        "  cases evaluateExternalSkillAdmissionGate actor sourceAllowlisted pinnedValid osiLicenseOk trapClean mandateOptedIn requiresConstrained <;> decide",
        "",
        "end CnsFormal.ExternalSkillAdmissionGateMatrix",
        "",
    ]
    return "\n".join(lines)


def generate_lean_files() -> dict[str, str]:
    return {
        "CnsFormal/GovernanceMatrix.lean": render_governance_matrix_lean(),
        "CnsFormal/ControlLattice.lean": render_control_lattice_lean(),
        "CnsFormal/ZeroTrustClaimMatrix.lean": render_zero_trust_claim_matrix_lean(),
        "CnsFormal/McpProfileMatrix.lean": render_mcp_profile_matrix_lean(),
        "CnsFormal/CommunityMembershipMatrix.lean": render_community_membership_matrix_lean(),
        "CnsFormal/PublicExportFilterMatrix.lean": render_public_export_filter_matrix_lean(),
        "CnsFormal/PortfolioHttpGateMatrix.lean": render_portfolio_http_gate_matrix_lean(),
        "CnsFormal/LeanProofAuditMatrix.lean": render_lean_proof_audit_matrix_lean(),
        "CnsFormal/OrchestratorAuthorityMatrix.lean": render_orchestrator_authority_matrix_lean(),
        "CnsFormal/WebhookSsrfMatrix.lean": render_webhook_ssrf_matrix_lean(),
        "CnsFormal/SkepticDoneGateMatrix.lean": render_skeptic_done_gate_matrix_lean(),
        "CnsFormal/TrackerImportGateMatrix.lean": render_tracker_import_gate_matrix_lean(),
        "CnsFormal/ForkedSessionGateMatrix.lean": render_forked_session_gate_matrix_lean(),
        "CnsFormal/RetryLoopStallGateMatrix.lean": render_retry_loop_stall_gate_matrix_lean(),
        "CnsFormal/CardPrivacyGateMatrix.lean": render_card_privacy_gate_matrix_lean(),
        "CnsFormal/DirtyDiffGateMatrix.lean": render_dirty_diff_gate_matrix_lean(),
        "CnsFormal/BacklogPromotionGateMatrix.lean": render_backlog_promotion_gate_matrix_lean(),
        "CnsFormal/CrossModelAuditGateMatrix.lean": render_cross_model_audit_gate_matrix_lean(),
        "CnsFormal/PrProofGateMatrix.lean": render_pr_proof_gate_matrix_lean(),
        "CnsFormal/InitSafetyGateMatrix.lean": render_init_safety_gate_matrix_lean(),
        "CnsFormal/ReplayExportFilterMatrix.lean": render_replay_export_filter_matrix_lean(),
        "CnsFormal/McpResourcePrivacyMatrix.lean": render_mcp_resource_privacy_matrix_lean(),
        "CnsFormal/WorktreeReleaseGateMatrix.lean": render_worktree_release_gate_matrix_lean(),
        "CnsFormal/RewindGateMatrix.lean": render_rewind_gate_matrix_lean(),
        "CnsFormal/TopControlGateMatrix.lean": render_top_control_gate_matrix_lean(),
        "CnsFormal/FinopsAttributionGateMatrix.lean": render_finops_attribution_gate_matrix_lean(),
        "CnsFormal/RecallPrivacyBridgeMatrix.lean": render_recall_privacy_bridge_matrix_lean(),
        "CnsFormal/RecallEmbeddingSsrfMatrix.lean": render_recall_embedding_ssrf_matrix_lean(),
        "CnsFormal/WakeOnTriggerGateMatrix.lean": render_wake_on_trigger_gate_matrix_lean(),
        "CnsFormal/BakeoffDispatchGateMatrix.lean": render_bakeoff_dispatch_gate_matrix_lean(),
        "CnsFormal/OtlpReceiverGateMatrix.lean": render_otlp_receiver_gate_matrix_lean(),
        "CnsFormal/AutopilotCapabilityGateMatrix.lean": render_autopilot_capability_gate_matrix_lean(),
        "CnsFormal/BudgetPacingBandGateMatrix.lean": render_budget_pacing_band_gate_matrix_lean(),
        "CnsFormal/ReflexDispatchGateMatrix.lean": render_reflex_dispatch_gate_matrix_lean(),
        "CnsFormal/AdmittedSkillPromotionGateMatrix.lean": render_admitted_skill_promotion_gate_matrix_lean(),
        "CnsFormal/AutopilotDispatchGateMatrix.lean": render_autopilot_dispatch_gate_matrix_lean(),
        "CnsFormal/InboxQuarantineGateMatrix.lean": render_inbox_quarantine_gate_matrix_lean(),
        "CnsFormal/EmailIntakeGateMatrix.lean": render_email_intake_gate_matrix_lean(),
        "CnsFormal/StaleLockRemediationGateMatrix.lean": render_stale_lock_remediation_gate_matrix_lean(),
        "CnsFormal/ReleaseGateDriftMatrix.lean": render_release_gate_drift_matrix_lean(),
        "CnsFormal/FactoryApplyPolicyMatrix.lean": render_factory_apply_policy_matrix_lean(),
        "CnsFormal/OutboundReplyGateMatrix.lean": render_outbound_reply_gate_matrix_lean(),
        "CnsFormal/SelfHealRetryGateMatrix.lean": render_self_heal_retry_gate_matrix_lean(),
        "CnsFormal/AutoPrGateMatrix.lean": render_auto_pr_gate_matrix_lean(),
        "CnsFormal/CrossRepoLinkGateMatrix.lean": render_cross_repo_link_gate_matrix_lean(),
        "CnsFormal/KnowledgeCurationGateMatrix.lean": render_knowledge_curation_gate_matrix_lean(),
        "CnsFormal/MandateEnforcementGateMatrix.lean": render_mandate_enforcement_gate_matrix_lean(),
        "CnsFormal/PolicyAmendmentGateMatrix.lean": render_policy_amendment_gate_matrix_lean(),
        "CnsFormal/DecisionBlockGateMatrix.lean": render_decision_block_gate_matrix_lean(),
        "CnsFormal/ControlLoopAuthorityGateMatrix.lean": render_control_loop_authority_gate_matrix_lean(),
        "CnsFormal/SkillPolicySandboxGateMatrix.lean": render_skill_policy_sandbox_gate_matrix_lean(),
        "CnsFormal/HumanWaitGateMatrix.lean": render_human_wait_gate_matrix_lean(),
        "CnsFormal/CapabilityPreflightGateMatrix.lean": render_capability_preflight_gate_matrix_lean(),
        "CnsFormal/McpHttpAuthGateMatrix.lean": render_mcp_http_auth_gate_matrix_lean(),
        "CnsFormal/CardArchiveTrashGateMatrix.lean": render_card_archive_trash_gate_matrix_lean(),
        "CnsFormal/OwnerEmailCosGateMatrix.lean": render_owner_email_cos_gate_matrix_lean(),
        "CnsFormal/DestructiveGuardGateMatrix.lean": render_destructive_guard_gate_matrix_lean(),
        "CnsFormal/VisibilityExceptionGateMatrix.lean": render_visibility_exception_gate_matrix_lean(),
        "CnsFormal/ModelRoutingBudgetGateMatrix.lean": render_model_routing_budget_gate_matrix_lean(),
        "CnsFormal/ExternalSkillAdmissionGateMatrix.lean": render_external_skill_admission_gate_matrix_lean(),
        "CnsFormal/RemoteCasLeaseGateMatrix.lean": render_remote_cas_lease_gate_matrix_lean(),
        "CnsFormal/ForkContributorClaimGateMatrix.lean": render_fork_contributor_claim_gate_matrix_lean(),
        "CnsFormal/PlanAndQaGateMatrix.lean": render_plan_and_qa_gate_matrix_lean(),
        "CnsFormal/IntakeRoutingGateMatrix.lean": render_intake_routing_gate_matrix_lean(),
        "CnsFormal/HousekeepActionGateMatrix.lean": render_housekeep_action_gate_matrix_lean(),
        "CnsFormal/AmbientConflictGateMatrix.lean": render_ambient_conflict_gate_matrix_lean(),
        "CnsFormal/OpenApiCallGateMatrix.lean": render_openapi_call_gate_matrix_lean(),
        "CnsFormal/ChainLaunchGateMatrix.lean": render_chain_launch_gate_matrix_lean(),
        "CnsFormal/FollowOnTriageGateMatrix.lean": render_followon_triage_gate_matrix_lean(),
        "CnsFormal/HebbianRecallGateMatrix.lean": render_hebbian_recall_gate_matrix_lean(),
        "CnsFormal/HebbianSignalGateMatrix.lean": render_hebbian_signal_gate_matrix_lean(),
        "CnsFormal/ReviewStatusGateMatrix.lean": render_review_status_gate_matrix_lean(),
        "CnsFormal/NextBatchPolicyGateMatrix.lean": render_next_batch_policy_gate_matrix_lean(),
        "CnsFormal/PreflightCoherenceGateMatrix.lean": render_preflight_coherence_gate_matrix_lean(),
        "CnsFormal/WorktreeCowSeedGateMatrix.lean": render_worktree_cow_seed_gate_matrix_lean(),
        "CnsFormal/StaleRerunGateMatrix.lean": render_stale_rerun_gate_matrix_lean(),
        "CnsFormal/DevcontainerQaGateMatrix.lean": render_devcontainer_qa_gate_matrix_lean(),
        "CnsFormal/UpstreamDriftGateMatrix.lean": render_upstream_drift_gate_matrix_lean(),
    }


def render_remote_cas_lease_gate_matrix_lean() -> str:
    """Export live ``cns_remote_leases.evaluate_remote_cas_lease_gate`` across all 256 states."""
    ops = cns_remote_leases.REMOTE_CAS_LEASE_OPS
    decisions = cns_remote_leases.REMOTE_CAS_LEASE_DECISIONS
    arms: list[str] = []
    for op in ops:
        for re_flag in (False, True):
            for cas_ok in (False, True):
                for active_ok in (False, True):
                    for holder_ok in (False, True):
                        for human_ok in (False, True):
                            for reason_ok in (False, True):
                                dec = cns_remote_leases.evaluate_remote_cas_lease_gate(
                                    op, re_flag, cas_ok, active_ok, holder_ok, human_ok, reason_ok
                                )
                                if dec not in decisions:
                                    raise RuntimeError(f"Unexpected remote CAS lease decision {dec!r}")
                                arms.append(
                                    f"  | RemoteLeaseOp.{op}, {_lean_bool(re_flag)}, {_lean_bool(cas_ok)}, "
                                    f"{_lean_bool(active_ok)}, {_lean_bool(holder_ok)}, {_lean_bool(human_ok)}, "
                                    f"{_lean_bool(reason_ok)} => RemoteCasLeaseDecision.{dec}"
                                )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_remote_leases.py",
        "-/",
        "",
        "namespace CnsFormal.RemoteCasLeaseGateMatrix",
        "",
        "inductive RemoteLeaseOp where",
        *[f"  | {o}" for o in ops],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive RemoteCasLeaseDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : RemoteCasLeaseDecision → Bool",
        "  | RemoteCasLeaseDecision.allow_acquire => true",
        "  | RemoteCasLeaseDecision.allow_renew => true",
        "  | RemoteCasLeaseDecision.allow_release => true",
        "  | RemoteCasLeaseDecision.allow_revoke => true",
        "  | _ => false",
        "",
        "def evalRemoteCasLeaseModel",
        "    (op : RemoteLeaseOp)",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken",
        "     isHumanMaintainer hasValidReason : Bool) :",
        "    RemoteCasLeaseDecision :=",
        "  if !remoteEnabled then RemoteCasLeaseDecision.deny_remote_disabled",
        "  else if !casOidMatches then RemoteCasLeaseDecision.deny_cas_conflict",
        "  else match op with",
        "  | RemoteLeaseOp.acquire =>",
        "    if leaseActiveAndUnexpired then RemoteCasLeaseDecision.deny_active_lease_held",
        "    else RemoteCasLeaseDecision.allow_acquire",
        "  | RemoteLeaseOp.renew =>",
        "    if !leaseActiveAndUnexpired then RemoteCasLeaseDecision.deny_invalid_or_expired_lease",
        "    else if !callerMatchesHolderAndToken then RemoteCasLeaseDecision.deny_holder_or_token_mismatch",
        "    else RemoteCasLeaseDecision.allow_renew",
        "  | RemoteLeaseOp.release =>",
        "    if !leaseActiveAndUnexpired then RemoteCasLeaseDecision.deny_invalid_or_expired_lease",
        "    else if !callerMatchesHolderAndToken then RemoteCasLeaseDecision.deny_holder_or_token_mismatch",
        "    else RemoteCasLeaseDecision.allow_release",
        "  | RemoteLeaseOp.revoke =>",
        "    if !isHumanMaintainer then RemoteCasLeaseDecision.deny_revoke_requires_human",
        "    else if !hasValidReason then RemoteCasLeaseDecision.deny_missing_revoke_reason",
        "    else RemoteCasLeaseDecision.allow_revoke",
        "",
        "/-- 256-state Remote Git CAS Lease Gate exported directly from",
        "    `cns_remote_leases.evaluate_remote_cas_lease_gate`. -/",
        "def evaluateRemoteCasLeaseGate :",
        "    RemoteLeaseOp → Bool → Bool → Bool → Bool → Bool → Bool → RemoteCasLeaseDecision",
        *arms,
        "",
        "private theorem table_eq_model_acquire",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate RemoteLeaseOp.acquire remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason =",
        "      evalRemoteCasLeaseModel RemoteLeaseOp.acquire remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason := by",
        "  cases remoteEnabled <;> cases casOidMatches <;> cases leaseActiveAndUnexpired <;> cases callerMatchesHolderAndToken <;> cases isHumanMaintainer <;> cases hasValidReason <;> rfl",
        "",
        "private theorem table_eq_model_renew",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate RemoteLeaseOp.renew remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason =",
        "      evalRemoteCasLeaseModel RemoteLeaseOp.renew remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason := by",
        "  cases remoteEnabled <;> cases casOidMatches <;> cases leaseActiveAndUnexpired <;> cases callerMatchesHolderAndToken <;> cases isHumanMaintainer <;> cases hasValidReason <;> rfl",
        "",
        "private theorem table_eq_model_release",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate RemoteLeaseOp.release remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason =",
        "      evalRemoteCasLeaseModel RemoteLeaseOp.release remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason := by",
        "  cases remoteEnabled <;> cases casOidMatches <;> cases leaseActiveAndUnexpired <;> cases callerMatchesHolderAndToken <;> cases isHumanMaintainer <;> cases hasValidReason <;> rfl",
        "",
        "private theorem table_eq_model_revoke",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate RemoteLeaseOp.revoke remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason =",
        "      evalRemoteCasLeaseModel RemoteLeaseOp.revoke remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason := by",
        "  cases remoteEnabled <;> cases casOidMatches <;> cases leaseActiveAndUnexpired <;> cases callerMatchesHolderAndToken <;> cases isHumanMaintainer <;> cases hasValidReason <;> rfl",
        "",
        "/-- Exported 256-state table matches `evalRemoteCasLeaseModel` everywhere. -/",
        "theorem table_matches_model",
        "    (op : RemoteLeaseOp)",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken",
        "     isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason =",
        "      evalRemoteCasLeaseModel op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason := by",
        "  cases op",
        "  · exact table_eq_model_acquire remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason",
        "  · exact table_eq_model_renew remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason",
        "  · exact table_eq_model_release remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason",
        "  · exact table_eq_model_revoke remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason",
        "",
        "/-- Disabled remote leases (`remoteEnabled = false`) NEVER allow any operation. -/",
        "theorem disabled_remote_never_allows",
        "    (op : RemoteLeaseOp)",
        "    (casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate op false casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason =",
        "      RemoteCasLeaseDecision.deny_remote_disabled ∧",
        "    isAllowDecision",
        "      (evaluateRemoteCasLeaseGate op false casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases op <;> constructor <;> rfl",
        "",
        "/-- Any compare-and-swap OID mismatch (`casOidMatches = false`) is ALWAYS denied. -/",
        "theorem cas_conflict_always_denied",
        "    (op : RemoteLeaseOp)",
        "    (remoteEnabled leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    isAllowDecision",
        "      (evaluateRemoteCasLeaseGate op remoteEnabled false leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases op <;> cases remoteEnabled <;> rfl",
        "",
        "/-- `acquire` NEVER steals an active, unexpired lease (`leaseActiveAndUnexpired = true`). -/",
        "theorem acquire_never_steals_active_lease",
        "    (remoteEnabled casOidMatches callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    isAllowDecision",
        "      (evaluateRemoteCasLeaseGate RemoteLeaseOp.acquire remoteEnabled casOidMatches true callerMatchesHolderAndToken isHumanMaintainer hasValidReason) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases remoteEnabled <;> cases casOidMatches <;> rfl",
        "",
        "/-- `renew` succeeds (`allow_renew`) iff remote is enabled, CAS matches, lease is active, and caller+token match. -/",
        "theorem renew_requires_active_and_matching_holder_token",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate RemoteLeaseOp.renew remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason =",
        "      RemoteCasLeaseDecision.allow_renew ↔",
        "    (remoteEnabled = true ∧ casOidMatches = true ∧ leaseActiveAndUnexpired = true ∧ callerMatchesHolderAndToken = true) := by",
        "  rw [table_matches_model]",
        "  cases remoteEnabled <;> cases casOidMatches <;> cases leaseActiveAndUnexpired <;> cases callerMatchesHolderAndToken <;> cases isHumanMaintainer <;> cases hasValidReason <;> decide",
        "",
        "/-- Non-human callers (`isHumanMaintainer = false`) NEVER revoke any lease. -/",
        "theorem non_human_never_revokes",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken hasValidReason : Bool) :",
        "    isAllowDecision",
        "      (evaluateRemoteCasLeaseGate RemoteLeaseOp.revoke remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken false hasValidReason) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases remoteEnabled <;> cases casOidMatches <;> rfl",
        "",
        "/-- Revocation without a non-empty reason (`hasValidReason = false`) is ALWAYS denied. -/",
        "theorem revoke_without_reason_denied",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer : Bool) :",
        "    isAllowDecision",
        "      (evaluateRemoteCasLeaseGate RemoteLeaseOp.revoke remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer false) =",
        "      false := by",
        "  rw [table_matches_model]",
        "  cases remoteEnabled <;> cases casOidMatches <;> cases isHumanMaintainer <;> rfl",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 11 `RemoteCasLeaseDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (op : RemoteLeaseOp)",
        "    (remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken",
        "     isHumanMaintainer hasValidReason : Bool) :",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.allow_acquire ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.allow_renew ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.allow_release ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.allow_revoke ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.deny_remote_disabled ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.deny_cas_conflict ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.deny_active_lease_held ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.deny_invalid_or_expired_lease ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.deny_holder_or_token_mismatch ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.deny_revoke_requires_human ∨",
        "    evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason = RemoteCasLeaseDecision.deny_missing_revoke_reason := by",
        "  cases evaluateRemoteCasLeaseGate op remoteEnabled casOidMatches leaseActiveAndUnexpired callerMatchesHolderAndToken isHumanMaintainer hasValidReason <;> decide",
        "",
        "end CnsFormal.RemoteCasLeaseGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_fork_contributor_claim_gate_matrix_lean() -> str:
    """Export live ``modules.github_bridge.bridge.evaluate_fork_contributor_claim_gate`` across all 128 states."""
    decisions = github_bridge.FORK_CONTRIBUTOR_CLAIM_GATE_DECISIONS
    arms: list[str] = []
    for fm in (False, True):
        for ia in (False, True):
            for cb in (False, True):
                for cc in (False, True):
                    for ac in (False, True):
                        for tb in (False, True):
                            for pp in (False, True):
                                dec = github_bridge.evaluate_fork_contributor_claim_gate(
                                    fm, ia, cb, cc, ac, tb, pp
                                )
                                if dec not in decisions:
                                    raise RuntimeError(f"Unexpected fork contributor claim decision {dec!r}")
                                arms.append(
                                    f"  | {_lean_bool(fm)}, {_lean_bool(ia)}, {_lean_bool(cb)}, "
                                    f"{_lean_bool(cc)}, {_lean_bool(ac)}, {_lean_bool(tb)}, "
                                    f"{_lean_bool(pp)} => ForkContributorClaimDecision.{dec}"
                                )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: modules/github_bridge/bridge.py",
        "-/",
        "",
        "namespace CnsFormal.ForkContributorClaimGateMatrix",
        "",
        "inductive ForkContributorClaimDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalForkContributorClaimModel",
        "    (forkModeEnabled issueMaintainerApproved contributorNotBlocked",
        "     withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch",
        "     noProtectedPathInContract : Bool) :",
        "    ForkContributorClaimDecision :=",
        "  if !forkModeEnabled then ForkContributorClaimDecision.deny_fork_mode_disabled",
        "  else if !issueMaintainerApproved then ForkContributorClaimDecision.deny_issue_not_approved",
        "  else if !contributorNotBlocked then ForkContributorClaimDecision.deny_contributor_blocked",
        "  else if !noProtectedPathInContract then ForkContributorClaimDecision.deny_protected_path_in_contract",
        "  else if !noActiveClaimCollision then ForkContributorClaimDecision.deny_active_claim_collision",
        "  else if !withinContributorClaimCap then ForkContributorClaimDecision.deny_contributor_claim_cap_exceeded",
        "  else if !prTargetsAllowedBranch then ForkContributorClaimDecision.deny_disallowed_target_branch",
        "  else ForkContributorClaimDecision.allow_fork_claim",
        "",
        "/-- 128-state Outside-Contributor Fork Claim Gate exported directly from",
        "    `modules.github_bridge.bridge.evaluate_fork_contributor_claim_gate`. -/",
        "def evaluateForkContributorClaimGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → ForkContributorClaimDecision",
        *arms,
        "",
        "private theorem table_eq_model_f",
        "    (issueMaintainerApproved contributorNotBlocked withinContributorClaimCap",
        "     noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate false issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract =",
        "      evalForkContributorClaimModel false issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract := by",
        "  cases issueMaintainerApproved <;> cases contributorNotBlocked <;> cases withinContributorClaimCap <;> cases noActiveClaimCollision <;> cases prTargetsAllowedBranch <;> cases noProtectedPathInContract <;> rfl",
        "",
        "private theorem table_eq_model_t",
        "    (issueMaintainerApproved contributorNotBlocked withinContributorClaimCap",
        "     noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate true issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract =",
        "      evalForkContributorClaimModel true issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract := by",
        "  cases issueMaintainerApproved <;> cases contributorNotBlocked <;> cases withinContributorClaimCap <;> cases noActiveClaimCollision <;> cases prTargetsAllowedBranch <;> cases noProtectedPathInContract <;> rfl",
        "",
        "/-- Exported 128-state table matches `evalForkContributorClaimModel` everywhere. -/",
        "theorem table_matches_model",
        "    (forkModeEnabled issueMaintainerApproved contributorNotBlocked",
        "     withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch",
        "     noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract =",
        "      evalForkContributorClaimModel forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract := by",
        "  cases forkModeEnabled",
        "  · exact table_eq_model_f issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract",
        "  · exact table_eq_model_t issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract",
        "",
        "/-- Fork mode disabled (`forkModeEnabled = false`) is ALWAYS denied. -/",
        "theorem fork_mode_disabled_always_denied",
        "    (issueMaintainerApproved contributorNotBlocked withinContributorClaimCap",
        "     noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate false issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract =",
        "      ForkContributorClaimDecision.deny_fork_mode_disabled := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Issues without maintainer approval (`issueMaintainerApproved = false`) are ALWAYS denied. -/",
        "theorem unapproved_issue_always_denied",
        "    (forkModeEnabled contributorNotBlocked withinContributorClaimCap",
        "     noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled false contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract ≠",
        "      ForkContributorClaimDecision.allow_fork_claim := by",
        "  rw [table_matches_model]",
        "  cases forkModeEnabled <;> cases contributorNotBlocked <;> cases withinContributorClaimCap <;> cases noActiveClaimCollision <;> cases prTargetsAllowedBranch <;> cases noProtectedPathInContract <;> decide",
        "",
        "/-- Blocked contributors (`contributorNotBlocked = false`) are ALWAYS denied. -/",
        "theorem blocked_contributor_always_denied",
        "    (forkModeEnabled issueMaintainerApproved withinContributorClaimCap",
        "     noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved false withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract ≠",
        "      ForkContributorClaimDecision.allow_fork_claim := by",
        "  rw [table_matches_model]",
        "  cases forkModeEnabled <;> cases issueMaintainerApproved <;> cases withinContributorClaimCap <;> cases noActiveClaimCollision <;> cases prTargetsAllowedBranch <;> cases noProtectedPathInContract <;> decide",
        "",
        "/-- Contributors exceeding the active-claim cap (`withinContributorClaimCap = false`) are ALWAYS denied. -/",
        "theorem over_claim_cap_always_denied",
        "    (forkModeEnabled issueMaintainerApproved contributorNotBlocked",
        "     noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked false noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract ≠",
        "      ForkContributorClaimDecision.allow_fork_claim := by",
        "  rw [table_matches_model]",
        "  cases forkModeEnabled <;> cases issueMaintainerApproved <;> cases contributorNotBlocked <;> cases noActiveClaimCollision <;> cases prTargetsAllowedBranch <;> cases noProtectedPathInContract <;> decide",
        "",
        "/-- Active claim collisions (`noActiveClaimCollision = false`) are ALWAYS denied. -/",
        "theorem active_claim_collision_always_denied",
        "    (forkModeEnabled issueMaintainerApproved contributorNotBlocked",
        "     withinContributorClaimCap prTargetsAllowedBranch noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap false prTargetsAllowedBranch noProtectedPathInContract ≠",
        "      ForkContributorClaimDecision.allow_fork_claim := by",
        "  rw [table_matches_model]",
        "  cases forkModeEnabled <;> cases issueMaintainerApproved <;> cases contributorNotBlocked <;> cases withinContributorClaimCap <;> cases prTargetsAllowedBranch <;> cases noProtectedPathInContract <;> decide",
        "",
        "/-- Protected paths inside fork contract `owns_paths` (`noProtectedPathInContract = false`) are ALWAYS denied. -/",
        "theorem protected_path_contract_denied_for_fork",
        "    (forkModeEnabled issueMaintainerApproved contributorNotBlocked",
        "     withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch false ≠",
        "      ForkContributorClaimDecision.allow_fork_claim := by",
        "  rw [table_matches_model]",
        "  cases forkModeEnabled <;> cases issueMaintainerApproved <;> cases contributorNotBlocked <;> cases withinContributorClaimCap <;> cases noActiveClaimCollision <;> cases prTargetsAllowedBranch <;> decide",
        "",
        "/-- Exact characterization: `allow_fork_claim` holds iff all 7 safety predicates are `true`. -/",
        "theorem allow_fork_claim_iff",
        "    (forkModeEnabled issueMaintainerApproved contributorNotBlocked",
        "     withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch",
        "     noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract =",
        "      ForkContributorClaimDecision.allow_fork_claim ↔",
        "    (forkModeEnabled = true ∧ issueMaintainerApproved = true ∧ contributorNotBlocked = true ∧",
        "     withinContributorClaimCap = true ∧ noActiveClaimCollision = true ∧",
        "     prTargetsAllowedBranch = true ∧ noProtectedPathInContract = true) := by",
        "  rw [table_matches_model]",
        "  cases forkModeEnabled <;> cases issueMaintainerApproved <;> cases contributorNotBlocked <;> cases withinContributorClaimCap <;> cases noActiveClaimCollision <;> cases prTargetsAllowedBranch <;> cases noProtectedPathInContract <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 8 `ForkContributorClaimDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (forkModeEnabled issueMaintainerApproved contributorNotBlocked",
        "     withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch",
        "     noProtectedPathInContract : Bool) :",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.allow_fork_claim ∨",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.deny_fork_mode_disabled ∨",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.deny_issue_not_approved ∨",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.deny_contributor_blocked ∨",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.deny_contributor_claim_cap_exceeded ∨",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.deny_active_claim_collision ∨",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.deny_disallowed_target_branch ∨",
        "    evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract = ForkContributorClaimDecision.deny_protected_path_in_contract := by",
        "  cases evaluateForkContributorClaimGate forkModeEnabled issueMaintainerApproved contributorNotBlocked withinContributorClaimCap noActiveClaimCollision prTargetsAllowedBranch noProtectedPathInContract <;> decide",
        "",
        "end CnsFormal.ForkContributorClaimGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_plan_and_qa_gate_matrix_lean() -> str:
    """Export live ``cns_plan_gate.evaluate_plan_and_qa_gate`` across all 256 states."""
    decisions = cns_plan_gate.PLAN_AND_QA_GATE_DECISIONS
    arms: list[str] = []
    for ga in (False, True):
        for sp in (False, True):
            for pd in (False, True):
                for cs in (False, True):
                    for qa in (False, True):
                        for pb in (False, True):
                            for ho in (False, True):
                                for nl in (False, True):
                                    dec = cns_plan_gate.evaluate_plan_and_qa_gate(
                                        ga, sp, pd, cs, qa, pb, ho, nl
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected plan/QA gate decision {dec!r}")
                                    arms.append(
                                        f"  | {_lean_bool(ga)}, {_lean_bool(sp)}, {_lean_bool(pd)}, "
                                        f"{_lean_bool(cs)}, {_lean_bool(qa)}, {_lean_bool(pb)}, "
                                        f"{_lean_bool(ho)}, {_lean_bool(nl)} => PlanAndQaGateDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_plan_gate.py",
        "-/",
        "",
        "namespace CnsFormal.PlanAndQaGateMatrix",
        "",
        "inductive PlanAndQaGateDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : PlanAndQaGateDecision → Bool",
        "  | PlanAndQaGateDecision.allow_gate_inactive => true",
        "  | PlanAndQaGateDecision.allow_verified => true",
        "  | PlanAndQaGateDecision.allow_human_override => true",
        "  | _ => false",
        "",
        "def evalPlanAndQaModel",
        "    (gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied",
        "     qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason",
        "     notLockedEvenForHuman : Bool) :",
        "    PlanAndQaGateDecision :=",
        "  if !gateActive then PlanAndQaGateDecision.allow_gate_inactive",
        "  else if hasSpecAndPlan && planDigestApproved && crucibleSatisfied && qaReceiptsFreshAndPass && playbookDigestMatches then",
        "    PlanAndQaGateDecision.allow_verified",
        "  else if isHumanOverrideWithReason then",
        "    if notLockedEvenForHuman then PlanAndQaGateDecision.allow_human_override",
        "    else PlanAndQaGateDecision.deny_locked_even_for_human",
        "  else if !hasSpecAndPlan then PlanAndQaGateDecision.deny_missing_spec_or_plan",
        "  else if !planDigestApproved then PlanAndQaGateDecision.deny_unapproved_or_stale_plan_digest",
        "  else if !crucibleSatisfied then PlanAndQaGateDecision.deny_crucible_required",
        "  else if !playbookDigestMatches then PlanAndQaGateDecision.deny_stale_playbook_digest",
        "  else PlanAndQaGateDecision.deny_stale_or_failing_qa",
        "",
        "/-- 256-state Plan & QA Gate exported directly from",
        "    `cns_plan_gate.evaluate_plan_and_qa_gate`. -/",
        "def evaluatePlanAndQaGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → PlanAndQaGateDecision",
        *arms,
        "",
        "private theorem table_eq_model_ff",
        "    (planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate false false planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman =",
        "      evalPlanAndQaModel false false planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman := by",
        "  cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> rfl",
        "",
        "private theorem table_eq_model_ft",
        "    (planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate false true planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman =",
        "      evalPlanAndQaModel false true planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman := by",
        "  cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> rfl",
        "",
        "private theorem table_eq_model_tf",
        "    (planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate true false planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman =",
        "      evalPlanAndQaModel true false planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman := by",
        "  cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> rfl",
        "",
        "private theorem table_eq_model_tt",
        "    (planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate true true planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman =",
        "      evalPlanAndQaModel true true planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman := by",
        "  cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> rfl",
        "",
        "/-- Exported 256-state table matches `evalPlanAndQaModel` everywhere. -/",
        "theorem table_matches_model",
        "    (gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied",
        "     qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason",
        "     notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman =",
        "      evalPlanAndQaModel gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman := by",
        "  cases gateActive <;> cases hasSpecAndPlan",
        "  · exact table_eq_model_ff planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman",
        "  · exact table_eq_model_ft planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman",
        "  · exact table_eq_model_tf planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman",
        "  · exact table_eq_model_tt planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman",
        "",
        "/-- Inactive gate (`gateActive = false`) ALWAYS preserves opt-in default (`allow_gate_inactive`). -/",
        "theorem inactive_gate_allows",
        "    (hasSpecAndPlan planDigestApproved crucibleSatisfied",
        "     qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason",
        "     notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate false hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman =",
        "      PlanAndQaGateDecision.allow_gate_inactive := by",
        "  rw [table_matches_model]",
        "  rfl",
        "",
        "/-- Master policy lock (`notLockedEvenForHuman = false`) blocks human overrides (`≠ allow_human_override`). -/",
        "theorem locked_even_for_human_blocks_override",
        "    (gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied",
        "     qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason : Bool) :",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason false ≠",
        "      PlanAndQaGateDecision.allow_human_override ∧",
        "    (¬(hasSpecAndPlan = true ∧ planDigestApproved = true ∧ crucibleSatisfied = true ∧ qaReceiptsFreshAndPass = true ∧ playbookDigestMatches = true) →",
        "      evaluatePlanAndQaGate true hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches true false =",
        "        PlanAndQaGateDecision.deny_locked_even_for_human) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases gateActive <;> cases hasSpecAndPlan <;> cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> decide",
        "",
        "/-- Missing spec or plan (`hasSpecAndPlan = false`) NEVER returns `allow_verified`. -/",
        "theorem missing_spec_never_verified",
        "    (gateActive planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass",
        "     playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate gateActive false planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman ≠",
        "      PlanAndQaGateDecision.allow_verified := by",
        "  rw [table_matches_model]",
        "  cases gateActive <;> cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> decide",
        "",
        "/-- Unapproved or stale plan digest (`planDigestApproved = false`) NEVER returns `allow_verified`. -/",
        "theorem unapproved_plan_digest_never_verified",
        "    (gateActive hasSpecAndPlan crucibleSatisfied qaReceiptsFreshAndPass",
        "     playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan false crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman ≠",
        "      PlanAndQaGateDecision.allow_verified := by",
        "  rw [table_matches_model]",
        "  cases gateActive <;> cases hasSpecAndPlan <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> decide",
        "",
        "/-- Unsatisfied Crucible (`crucibleSatisfied = false`) NEVER returns `allow_verified`. -/",
        "theorem unsatisfied_crucible_never_verified",
        "    (gateActive hasSpecAndPlan planDigestApproved qaReceiptsFreshAndPass",
        "     playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved false qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman ≠",
        "      PlanAndQaGateDecision.allow_verified := by",
        "  rw [table_matches_model]",
        "  cases gateActive <;> cases hasSpecAndPlan <;> cases planDigestApproved <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> decide",
        "",
        "/-- Stale playbook digest or stale/failing QA receipts NEVER return `allow_verified`. -/",
        "theorem stale_playbook_or_qa_never_verified",
        "    (gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied",
        "     qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason",
        "     notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied false playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman ≠",
        "      PlanAndQaGateDecision.allow_verified ∧",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass false isHumanOverrideWithReason notLockedEvenForHuman ≠",
        "      PlanAndQaGateDecision.allow_verified := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases gateActive <;> cases hasSpecAndPlan <;> cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> decide",
        "",
        "/-- Exact characterization: `allow_verified` holds iff gate is active and all 5 requirements hold. -/",
        "theorem allow_verified_iff",
        "    (gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied",
        "     qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason",
        "     notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman =",
        "      PlanAndQaGateDecision.allow_verified ↔",
        "    (gateActive = true ∧ hasSpecAndPlan = true ∧ planDigestApproved = true ∧",
        "     crucibleSatisfied = true ∧ qaReceiptsFreshAndPass = true ∧ playbookDigestMatches = true) := by",
        "  rw [table_matches_model]",
        "  cases gateActive <;> cases hasSpecAndPlan <;> cases planDigestApproved <;> cases crucibleSatisfied <;> cases qaReceiptsFreshAndPass <;> cases playbookDigestMatches <;> cases isHumanOverrideWithReason <;> cases notLockedEvenForHuman <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `PlanAndQaGateDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied",
        "     qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason",
        "     notLockedEvenForHuman : Bool) :",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.allow_gate_inactive ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.allow_verified ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.allow_human_override ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.deny_missing_spec_or_plan ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.deny_unapproved_or_stale_plan_digest ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.deny_crucible_required ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.deny_stale_playbook_digest ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.deny_stale_or_failing_qa ∨",
        "    evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman = PlanAndQaGateDecision.deny_locked_even_for_human := by",
        "  cases evaluatePlanAndQaGate gateActive hasSpecAndPlan planDigestApproved crucibleSatisfied qaReceiptsFreshAndPass playbookDigestMatches isHumanOverrideWithReason notLockedEvenForHuman <;> decide",
        "",
        "end CnsFormal.PlanAndQaGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_intake_routing_gate_matrix_lean() -> str:
    """Export live ``cns_routing.evaluate_intake_routing_gate`` across all 96 states."""
    stream_kinds = cns_routing.VALID_ROUTING_TARGET_STREAM_KINDS
    trust_tiers = cns_routing.VALID_INTAKE_TRUST_TIERS
    decisions = cns_routing.INTAKE_ROUTING_GATE_DECISIONS

    arms: list[str] = []
    for sk in stream_kinds:
        for tt in trust_tiers:
            for promo in (False, True):
                for conf in (False, True):
                    for expl in (False, True):
                        dec = cns_routing.evaluate_intake_routing_gate(
                            sk, tt, promo, conf, expl
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected intake routing gate decision {dec!r}")
                        arms.append(
                            f"  | TargetStreamKind.{sk}, TrustTier.{tt}, "
                            f"{_lean_bool(promo)}, {_lean_bool(conf)}, {_lean_bool(expl)} "
                            f"=> IntakeRoutingDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_routing.py",
        "-/",
        "",
        "namespace CnsFormal.IntakeRoutingGateMatrix",
        "",
        "inductive TargetStreamKind where",
        *[f"  | {sk}" for sk in stream_kinds],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive TrustTier where",
        *[f"  | {tt}" for tt in trust_tiers],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive IntakeRoutingDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- 96-state Multi-Stream Intake Routing Gate exported directly from",
        "    `cns_routing.evaluate_intake_routing_gate`. -/",
        "def evaluateIntakeRoutingGate :",
        "    TargetStreamKind → TrustTier → Bool → Bool → Bool → IntakeRoutingDecision",
        *arms,
        "",
        "/-- External/untrusted drops NEVER enter `executable_code` without `hasHumanPromotion = true` (always quarantined). -/",
        "theorem untrusted_external_executable_unpromoted_quarantined",
        "    (confOk explicitRoute : Bool) :",
        "    evaluateIntakeRoutingGate TargetStreamKind.executable_code TrustTier.untrusted_external false confOk explicitRoute =",
        "      IntakeRoutingDecision.quarantine_executable_unpromoted := by",
        "  cases confOk <;> cases explicitRoute <;> decide",
        "",
        "/-- Any unpromoted drop targeting `executable_code` (`hasHumanPromotion = false`) ALWAYS quarantines to `quarantine_executable_unpromoted`. -/",
        "theorem executable_without_human_promotion_always_quarantined",
        "    (tier : TrustTier) (confOk explicitRoute : Bool) :",
        "    evaluateIntakeRoutingGate TargetStreamKind.executable_code tier false confOk explicitRoute =",
        "      IntakeRoutingDecision.quarantine_executable_unpromoted := by",
        "  cases tier <;> cases confOk <;> cases explicitRoute <;> decide",
        "",
        "/-- Low-confidence classifications (`confOk = false`) without an explicit route match (`explicitRoute = false`) NEVER enter `non_code_stream`. -/",
        "theorem low_confidence_without_explicit_route_quarantined",
        "    (tier : TrustTier) (promoted : Bool) :",
        "    evaluateIntakeRoutingGate TargetStreamKind.non_code_stream tier promoted false false =",
        "      IntakeRoutingDecision.quarantine_low_confidence := by",
        "  cases tier <;> cases promoted <;> decide",
        "",
        "/-- When `confOk = false` and `explicitRoute = false`, no stream kind ever returns an `allow_*` decision. -/",
        "theorem low_confidence_no_explicit_route_never_allows",
        "    (kind : TargetStreamKind) (tier : TrustTier) (promoted : Bool) :",
        "    evaluateIntakeRoutingGate kind tier promoted false false ≠ IntakeRoutingDecision.allow_non_code_stream ∧",
        "    evaluateIntakeRoutingGate kind tier promoted false false ≠ IntakeRoutingDecision.allow_executable_promoted := by",
        "  cases kind <;> cases tier <;> cases promoted <;> decide",
        "",
        "/-- `allow_executable_promoted` holds iff target is `executable_code`, `hasHumanPromotion = true`, and `explicitRoute` or `confOk` holds. -/",
        "theorem allow_executable_promoted_iff",
        "    (kind : TargetStreamKind) (tier : TrustTier) (promoted confOk explicitRoute : Bool) :",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute =",
        "      IntakeRoutingDecision.allow_executable_promoted ↔",
        "    (kind = TargetStreamKind.executable_code ∧ promoted = true ∧",
        "     (explicitRoute = true ∨ confOk = true)) := by",
        "  cases kind <;> cases tier <;> cases promoted <;> cases confOk <;> cases explicitRoute <;> decide",
        "",
        "/-- `triage_inbox` and `unknown` stream kinds ALWAYS quarantine to `quarantine_triage_inbox`. -/",
        "theorem triage_inbox_and_unknown_always_quarantined",
        "    (kind : TargetStreamKind) (tier : TrustTier) (promoted confOk explicitRoute : Bool) :",
        "    (kind = TargetStreamKind.triage_inbox ∨ kind = TargetStreamKind.unknown) →",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute =",
        "      IntakeRoutingDecision.quarantine_triage_inbox := by",
        "  cases kind <;> cases tier <;> cases promoted <;> cases confOk <;> cases explicitRoute <;> decide",
        "",
        "/-- `allow_non_code_stream` holds iff target is `non_code_stream` and `explicitRoute` or `confOk` holds. -/",
        "theorem allow_non_code_stream_iff",
        "    (kind : TargetStreamKind) (tier : TrustTier) (promoted confOk explicitRoute : Bool) :",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute =",
        "      IntakeRoutingDecision.allow_non_code_stream ↔",
        "    (kind = TargetStreamKind.non_code_stream ∧ (explicitRoute = true ∨ confOk = true)) := by",
        "  cases kind <;> cases tier <;> cases promoted <;> cases confOk <;> cases explicitRoute <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 6 `IntakeRoutingDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (kind : TargetStreamKind) (tier : TrustTier) (promoted confOk explicitRoute : Bool) :",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute = IntakeRoutingDecision.allow_non_code_stream ∨",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute = IntakeRoutingDecision.allow_executable_promoted ∨",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute = IntakeRoutingDecision.quarantine_triage_inbox ∨",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute = IntakeRoutingDecision.quarantine_low_confidence ∨",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute = IntakeRoutingDecision.quarantine_executable_unpromoted ∨",
        "    evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute = IntakeRoutingDecision.deny_invalid_input := by",
        "  cases evaluateIntakeRoutingGate kind tier promoted confOk explicitRoute <;> decide",
        "",
        "end CnsFormal.IntakeRoutingGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_housekeep_action_gate_matrix_lean() -> str:
    """Export live ``cns_housekeep.evaluate_housekeep_action_gate`` across all 576 states."""
    tiers = cns_housekeep.HOUSEKEEP_ACTION_TIERS
    modes = cns_housekeep.HOUSEKEEP_MODES
    verdicts = cns_housekeep.HOUSEKEEP_GATE_VERDICTS

    arms: list[str] = []
    for tier in tiers:
        for mode in modes:
            for apply_f in (False, True):
                for ks_f in (False, True):
                    for bp_f in (False, True):
                        for cd_f in (False, True):
                            for dup_f in (False, True):
                                for destr_f in (False, True):
                                    dec = cns_housekeep.evaluate_housekeep_action_gate(
                                        tier,
                                        mode,
                                        apply_f,
                                        ks_f,
                                        bp_f,
                                        cd_f,
                                        dup_f,
                                        destr_f,
                                    )
                                    if dec not in verdicts:
                                        raise RuntimeError(f"Unexpected housekeep gate verdict {dec!r}")
                                    arms.append(
                                        f"  | HousekeepTier.{tier}, HousekeepMode.{mode}, "
                                        f"{_lean_bool(apply_f)}, {_lean_bool(ks_f)}, {_lean_bool(bp_f)}, "
                                        f"{_lean_bool(cd_f)}, {_lean_bool(dup_f)}, {_lean_bool(destr_f)} "
                                        f"=> HousekeepGateVerdict.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_housekeep.py",
        "-/",
        "",
        "namespace CnsFormal.HousekeepActionGateMatrix",
        "",
        "inductive HousekeepTier where",
        *[f"  | {t}" for t in tiers],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive HousekeepMode where",
        *[f"  | {m}" for m in modes],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive HousekeepGateVerdict where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def evalHousekeepActionGateModel",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive : Bool) :",
        "    HousekeepGateVerdict :=",
        "  if isDestructive then HousekeepGateVerdict.deny_destructive",
        "  else if killSwitchActive && applyFlag then HousekeepGateVerdict.deny_kill_switch",
        "  else if boardPaused && applyFlag then HousekeepGateVerdict.deny_board_paused",
        "  else if cooldownActive then HousekeepGateVerdict.skip_cooldown",
        "  else match tier with",
        "  | HousekeepTier.tier3_escalate => HousekeepGateVerdict.escalate_owner",
        "  | HousekeepTier.tier1_auto_do =>",
        "    if !applyFlag || mode == HousekeepMode.report then HousekeepGateVerdict.report_only",
        "    else HousekeepGateVerdict.execute_auto_do",
        "  | HousekeepTier.tier2_auto_card =>",
        "    if !applyFlag || mode == HousekeepMode.report then HousekeepGateVerdict.report_only",
        "    else if mode != HousekeepMode.auto_do_and_card then HousekeepGateVerdict.report_only",
        "    else if duplicateOpenCard then HousekeepGateVerdict.skip_duplicate",
        "    else HousekeepGateVerdict.file_deduped_card",
        "",
        "/-- 576-state Self-Housekeeping Action Gate exported directly from",
        "    `cns_housekeep.evaluate_housekeep_action_gate`. -/",
        "def evaluateHousekeepActionGate :",
        "    HousekeepTier → HousekeepMode → Bool → Bool → Bool → Bool → Bool → Bool → HousekeepGateVerdict",
        *arms,
        "",
        "private theorem table_eq_model",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive : Bool) :",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive =",
        "      evalHousekeepActionGateModel tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive := by",
        "  cases tier <;> cases mode <;> cases applyFlag <;> cases killSwitchActive <;> cases boardPaused <;> cases cooldownActive <;> cases duplicateOpenCard <;> cases isDestructive <;> rfl",
        "",
        "/-- Destructive actions (`isDestructive = true`) are ALWAYS denied across all 576 states. -/",
        "theorem destructive_always_denied",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard : Bool) :",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard true =",
        "      HousekeepGateVerdict.deny_destructive := by",
        "  rw [table_eq_model]",
        "  cases tier <;> cases mode <;> cases applyFlag <;> cases killSwitchActive <;> cases boardPaused <;> cases cooldownActive <;> cases duplicateOpenCard <;> decide",
        "",
        "/-- Active kill-switch blocks applying mutations (`deny_kill_switch` when non-destructive). -/",
        "theorem kill_switch_blocks_apply",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (boardPaused cooldownActive duplicateOpenCard : Bool) :",
        "    evaluateHousekeepActionGate tier mode true true boardPaused cooldownActive duplicateOpenCard false =",
        "      HousekeepGateVerdict.deny_kill_switch := by",
        "  rw [table_eq_model]",
        "  cases tier <;> cases mode <;> cases boardPaused <;> cases cooldownActive <;> cases duplicateOpenCard <;> decide",
        "",
        "/-- Paused board blocks applying mutations when kill-switch is clear (`deny_board_paused`). -/",
        "theorem board_paused_blocks_apply",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (cooldownActive duplicateOpenCard : Bool) :",
        "    evaluateHousekeepActionGate tier mode true false true cooldownActive duplicateOpenCard false =",
        "      HousekeepGateVerdict.deny_board_paused := by",
        "  rw [table_eq_model]",
        "  cases tier <;> cases mode <;> cases cooldownActive <;> cases duplicateOpenCard <;> decide",
        "",
        "/-- Tier 3 owner-only escalations NEVER execute auto-do or file auto-cards. -/",
        "theorem tier3_never_executes_or_cards",
        "    (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive : Bool) :",
        "    evaluateHousekeepActionGate HousekeepTier.tier3_escalate mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive ≠ HousekeepGateVerdict.execute_auto_do ∧",
        "    evaluateHousekeepActionGate HousekeepTier.tier3_escalate mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive ≠ HousekeepGateVerdict.file_deduped_card := by",
        "  rw [table_eq_model]",
        "  cases mode <;> cases applyFlag <;> cases killSwitchActive <;> cases boardPaused <;> cases cooldownActive <;> cases duplicateOpenCard <;> cases isDestructive <;> decide",
        "",
        "/-- Dry-run (`applyFlag = false`) or `report` mode NEVER mutates (`≠ execute_auto_do`, `≠ file_deduped_card`). -/",
        "theorem dry_run_or_report_never_mutates",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive : Bool) :",
        "    (applyFlag = false ∨ mode = HousekeepMode.report) →",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive ≠ HousekeepGateVerdict.execute_auto_do ∧",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive ≠ HousekeepGateVerdict.file_deduped_card := by",
        "  rw [table_eq_model]",
        "  cases tier <;> cases mode <;> cases applyFlag <;> cases killSwitchActive <;> cases boardPaused <;> cases cooldownActive <;> cases duplicateOpenCard <;> cases isDestructive <;> decide",
        "",
        "/-- Active cooldown always returns `skip_cooldown` whenever safety/breaker preconditions pass. -/",
        "theorem cooldown_always_skips_when_permitted",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused duplicateOpenCard : Bool) :",
        "    !(killSwitchActive && applyFlag) → !(boardPaused && applyFlag) →",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused true duplicateOpenCard false =",
        "      HousekeepGateVerdict.skip_cooldown := by",
        "  rw [table_eq_model]",
        "  cases tier <;> cases mode <;> cases applyFlag <;> cases killSwitchActive <;> cases boardPaused <;> cases duplicateOpenCard <;> decide",
        "",
        "/-- Duplicate open card (`duplicateOpenCard = true`) NEVER spawns a second auto-card. -/",
        "theorem duplicate_never_spawns_second_card",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused cooldownActive isDestructive : Bool) :",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive true isDestructive ≠",
        "      HousekeepGateVerdict.file_deduped_card := by",
        "  rw [table_eq_model]",
        "  cases tier <;> cases mode <;> cases applyFlag <;> cases killSwitchActive <;> cases boardPaused <;> cases cooldownActive <;> cases isDestructive <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 9 `HousekeepGateVerdict` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (tier : HousekeepTier) (mode : HousekeepMode)",
        "    (applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive : Bool) :",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.deny_destructive ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.deny_kill_switch ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.deny_board_paused ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.skip_cooldown ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.escalate_owner ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.report_only ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.execute_auto_do ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.skip_duplicate ∨",
        "    evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive = HousekeepGateVerdict.file_deduped_card := by",
        "  cases evaluateHousekeepActionGate tier mode applyFlag killSwitchActive boardPaused cooldownActive duplicateOpenCard isDestructive <;> decide",
        "",
        "end CnsFormal.HousekeepActionGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_ambient_conflict_gate_matrix_lean() -> str:
    """Export live ``cns_ambient.evaluate_ambient_conflict_gate`` across all 128 states."""
    states = cns_ambient.AMBIENT_CONFLICT_STATES
    actions = cns_ambient.AMBIENT_ACTIONS

    arms: list[str] = []
    for ov in (False, True):
        for same_s in (False, True):
            for st in states:
                for spoke in (False, True):
                    for ans in (False, True):
                        for force in (False, True):
                            allowed, action, _reason = cns_ambient.evaluate_ambient_conflict_gate(
                                ov, same_s, st, spoke, ans, force
                            )
                            if action not in actions:
                                raise RuntimeError(f"Unexpected ambient action {action!r}")
                            expected_allowed = action in ("allow", "resume_with_decision")
                            if bool(allowed) != expected_allowed:
                                raise RuntimeError(
                                    f"Inconsistent write_allowed={allowed!r} for action={action!r}"
                                )
                            arms.append(
                                f"  | {_lean_bool(ov)}, {_lean_bool(same_s)}, ConflictState.{st}, "
                                f"{_lean_bool(spoke)}, {_lean_bool(ans)}, {_lean_bool(force)} "
                                f"=> AmbientAction.{action}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_ambient.py",
        "-/",
        "",
        "namespace CnsFormal.AmbientConflictGateMatrix",
        "",
        "inductive ConflictState where",
        *[f"  | {s}" for s in states],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive AmbientAction where",
        *[f"  | {a}" for a in actions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isWriteAllowed : AmbientAction → Bool",
        "  | AmbientAction.allow => true",
        "  | AmbientAction.resume_with_decision => true",
        "  | _ => false",
        "",
        "def evalAmbientConflictGateModel",
        "    (hasLivePeerOverlap sameSession : Bool) (conflictState : ConflictState)",
        "    (isSpokesperson hasUserAnswer forceOverride : Bool) : AmbientAction :=",
        "  if !hasLivePeerOverlap then AmbientAction.allow",
        "  else if sameSession then AmbientAction.allow",
        "  else if conflictState == ConflictState.resolved || hasUserAnswer then AmbientAction.resume_with_decision",
        "  else if forceOverride then AmbientAction.allow",
        "  else match conflictState with",
        "  | ConflictState.escalated =>",
        "    if isSpokesperson then AmbientAction.ask_user else AmbientAction.hold_wait_user",
        "  | _ => AmbientAction.negotiate",
        "",
        "/-- 128-state Ambient Conflict Gate exported directly from",
        "    `cns_ambient.evaluate_ambient_conflict_gate`. -/",
        "def evaluateAmbientConflictGate :",
        "    Bool → Bool → ConflictState → Bool → Bool → Bool → AmbientAction",
        *arms,
        "",
        "private theorem table_eq_model_f",
        "    (sameSession : Bool) (conflictState : ConflictState)",
        "    (isSpokesperson hasUserAnswer forceOverride : Bool) :",
        "    evaluateAmbientConflictGate false sameSession conflictState isSpokesperson hasUserAnswer forceOverride =",
        "      evalAmbientConflictGateModel false sameSession conflictState isSpokesperson hasUserAnswer forceOverride := by",
        "  cases sameSession <;> cases conflictState <;> cases isSpokesperson <;> cases hasUserAnswer <;> cases forceOverride <;> rfl",
        "",
        "private theorem table_eq_model_t",
        "    (sameSession : Bool) (conflictState : ConflictState)",
        "    (isSpokesperson hasUserAnswer forceOverride : Bool) :",
        "    evaluateAmbientConflictGate true sameSession conflictState isSpokesperson hasUserAnswer forceOverride =",
        "      evalAmbientConflictGateModel true sameSession conflictState isSpokesperson hasUserAnswer forceOverride := by",
        "  cases sameSession <;> cases conflictState <;> cases isSpokesperson <;> cases hasUserAnswer <;> cases forceOverride <;> rfl",
        "",
        "/-- Exported 128-state table matches `evalAmbientConflictGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (hasLivePeerOverlap sameSession : Bool) (conflictState : ConflictState)",
        "    (isSpokesperson hasUserAnswer forceOverride : Bool) :",
        "    evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride =",
        "      evalAmbientConflictGateModel hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride := by",
        "  cases hasLivePeerOverlap",
        "  · exact table_eq_model_f sameSession conflictState isSpokesperson hasUserAnswer forceOverride",
        "  · exact table_eq_model_t sameSession conflictState isSpokesperson hasUserAnswer forceOverride",
        "",
        "/-- Single-spokesperson invariant: on an unresolved escalated overlap, ONLY `isSpokesperson = true`",
        "    receives `ask_user`; every non-spokesperson peer receives `hold_wait_user`. -/",
        "theorem at_most_one_spokesperson_ask",
        "    (isSpokesperson : Bool) :",
        "    (isSpokesperson = true →",
        "      evaluateAmbientConflictGate true false ConflictState.escalated true false false = AmbientAction.ask_user) ∧",
        "    (isSpokesperson = false →",
        "      evaluateAmbientConflictGate true false ConflictState.escalated false false false = AmbientAction.hold_wait_user) ∧",
        "    isWriteAllowed (evaluateAmbientConflictGate true false ConflictState.escalated isSpokesperson false false) = false := by",
        "  rw [table_matches_model]",
        "  cases isSpokesperson <;> decide",
        "",
        "/-- Zero silent writes on active overlap: when a peer overlap is active (`sameSession = false`,",
        "    `hasUserAnswer = false`, `forceOverride = false`) and not `resolved`, writes are NEVER allowed. -/",
        "theorem zero_silent_write_on_active_overlap",
        "    (conflictState : ConflictState) (isSpokesperson : Bool) :",
        "    conflictState ≠ ConflictState.resolved →",
        "    isWriteAllowed (evaluateAmbientConflictGate true false conflictState isSpokesperson false false) = false := by",
        "  rw [table_matches_model]",
        "  cases conflictState <;> cases isSpokesperson <;> decide",
        "",
        "/-- Guaranteed resume on user answer: once `hasUserAnswer = true` or `conflictState = resolved`,",
        "    all holding/negotiating peers unblock (`resume_with_decision`, `isWriteAllowed = true`). -/",
        "theorem guaranteed_resume_on_user_answer",
        "    (conflictState : ConflictState) (isSpokesperson hasUserAnswer forceOverride : Bool) :",
        "    (conflictState = ConflictState.resolved ∨ hasUserAnswer = true) →",
        "    evaluateAmbientConflictGate true false conflictState isSpokesperson hasUserAnswer forceOverride =",
        "      AmbientAction.resume_with_decision ∧",
        "    isWriteAllowed",
        "      (evaluateAmbientConflictGate true false conflictState isSpokesperson hasUserAnswer forceOverride) = true := by",
        "  rw [table_matches_model]",
        "  cases conflictState <;> cases isSpokesperson <;> cases hasUserAnswer <;> cases forceOverride <;> decide",
        "",
        "/-- Clean paths (`hasLivePeerOverlap = false`) or same-session leases (`sameSession = true`) always allow writes. -/",
        "theorem no_overlap_or_same_session_always_allows",
        "    (hasLivePeerOverlap sameSession : Bool) (conflictState : ConflictState)",
        "    (isSpokesperson hasUserAnswer forceOverride : Bool) :",
        "    (hasLivePeerOverlap = false ∨ sameSession = true) →",
        "    evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride =",
        "      AmbientAction.allow ∧",
        "    isWriteAllowed",
        "      (evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride) = true := by",
        "  rw [table_matches_model]",
        "  cases hasLivePeerOverlap <;> cases sameSession <;> cases conflictState <;> cases isSpokesperson <;> cases hasUserAnswer <;> cases forceOverride <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 5 `AmbientAction` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (hasLivePeerOverlap sameSession : Bool) (conflictState : ConflictState)",
        "    (isSpokesperson hasUserAnswer forceOverride : Bool) :",
        "    evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride = AmbientAction.allow ∨",
        "    evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride = AmbientAction.negotiate ∨",
        "    evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride = AmbientAction.ask_user ∨",
        "    evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride = AmbientAction.hold_wait_user ∨",
        "    evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride = AmbientAction.resume_with_decision := by",
        "  cases evaluateAmbientConflictGate hasLivePeerOverlap sameSession conflictState isSpokesperson hasUserAnswer forceOverride <;> decide",
        "",
        "end CnsFormal.AmbientConflictGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_openapi_call_gate_matrix_lean() -> str:
    """Export live ``cns_openapi.evaluate_openapi_call_gate`` across all 640 states."""
    eff_classes = cns_openapi.OPENAPI_EFFECT_CLASSES
    verdicts = tuple(
        r for r in cns_openapi.OPENAPI_GATE_REASON_CODES if r != "invalid_effect_class"
    )
    allowed_reasons = {
        "dry_run_preview",
        "allow_read",
        "allow_mutation",
        "allow_irreversible_human_approved",
    }
    execute_reasons = {
        "allow_read",
        "allow_mutation",
        "allow_irreversible_human_approved",
    }

    arms: list[str] = []
    for reg in (False, True):
        for host_ok in (False, True):
            for scheme_ok in (False, True):
                for eff in eff_classes:
                    for exec_req in (False, True):
                        for mut_ok in (False, True):
                            for human_ok in (False, True):
                                for env_ok in (False, True):
                                    allowed, mode, reason = cns_openapi.evaluate_openapi_call_gate(
                                        reg, host_ok, scheme_ok, eff, exec_req, mut_ok, human_ok, env_ok
                                    )
                                    if reason not in verdicts:
                                        raise RuntimeError(f"Unexpected OpenAPI gate reason {reason!r}")
                                    if bool(allowed) != (reason in allowed_reasons):
                                        raise RuntimeError(
                                            f"Inconsistent allowed={allowed!r} for reason={reason!r}"
                                        )
                                    exp_mode = "execute" if reason in execute_reasons else ("dry_run" if reason == "dry_run_preview" else "deny")
                                    if mode != exp_mode:
                                        raise RuntimeError(
                                            f"Inconsistent mode={mode!r} vs {exp_mode!r} for reason={reason!r}"
                                        )
                                    arms.append(
                                        f"  | {_lean_bool(reg)}, {_lean_bool(host_ok)}, {_lean_bool(scheme_ok)}, "
                                        f"EffectClass.{eff}, {_lean_bool(exec_req)}, {_lean_bool(mut_ok)}, "
                                        f"{_lean_bool(human_ok)}, {_lean_bool(env_ok)} => OpenApiGateVerdict.{reason}"
                                    )

    eq_lemmas: list[str] = []
    for eff in eff_classes:
        eq_lemmas.extend(
            [
                f"private theorem table_eq_model_{eff}",
                "    (specRegistered hostAllowlisted schemeSafe",
                "     executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
                f"    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe EffectClass.{eff} executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly =",
                f"      evalOpenApiCallGateModel specRegistered hostAllowlisted schemeSafe EffectClass.{eff} executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly := by",
                "  cases specRegistered <;> cases hostAllowlisted <;> cases schemeSafe <;> cases executeRequested <;> cases mutationPolicyAllowed <;> cases humanApproved <;> cases authSecretFromEnvOnly <;> rfl",
                "",
            ]
        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_openapi.py",
        "-/",
        "",
        "namespace CnsFormal.OpenApiCallGateMatrix",
        "",
        "inductive EffectClass where",
        *[f"  | {e}" for e in eff_classes],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive OpenApiGateVerdict where",
        *[f"  | {v}" for v in verdicts],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowed : OpenApiGateVerdict → Bool",
        "  | OpenApiGateVerdict.dry_run_preview => true",
        "  | OpenApiGateVerdict.allow_read => true",
        "  | OpenApiGateVerdict.allow_mutation => true",
        "  | OpenApiGateVerdict.allow_irreversible_human_approved => true",
        "  | _ => false",
        "",
        "def isExecute : OpenApiGateVerdict → Bool",
        "  | OpenApiGateVerdict.allow_read => true",
        "  | OpenApiGateVerdict.allow_mutation => true",
        "  | OpenApiGateVerdict.allow_irreversible_human_approved => true",
        "  | _ => false",
        "",
        "def isDryRun : OpenApiGateVerdict → Bool",
        "  | OpenApiGateVerdict.dry_run_preview => true",
        "  | _ => false",
        "",
        "def evalOpenApiCallGateModel",
        "    (specRegistered hostAllowlisted schemeSafe : Bool) (effectClass : EffectClass)",
        "    (executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
        "    OpenApiGateVerdict :=",
        "  if !specRegistered then OpenApiGateVerdict.spec_not_registered",
        "  else if !hostAllowlisted then OpenApiGateVerdict.host_not_allowlisted",
        "  else if !schemeSafe then OpenApiGateVerdict.unsafe_scheme",
        "  else if !authSecretFromEnvOnly then OpenApiGateVerdict.auth_secret_not_env_only",
        "  else if !executeRequested then OpenApiGateVerdict.dry_run_preview",
        "  else match effectClass with",
        "  | EffectClass.read => OpenApiGateVerdict.allow_read",
        "  | EffectClass.change | EffectClass.spend | EffectClass.send =>",
        "    if mutationPolicyAllowed || humanApproved then OpenApiGateVerdict.allow_mutation",
        "    else OpenApiGateVerdict.mutation_requires_policy_or_approval",
        "  | EffectClass.irreversible =>",
        "    if humanApproved then OpenApiGateVerdict.allow_irreversible_human_approved",
        "    else OpenApiGateVerdict.irreversible_requires_human_approval",
        "",
        "/-- 640-state OpenAPI Call Governance Gate exported directly from",
        "    `cns_openapi.evaluate_openapi_call_gate`. -/",
        "def evaluateOpenApiCallGate :",
        "    Bool → Bool → Bool → EffectClass → Bool → Bool → Bool → Bool → OpenApiGateVerdict",
        *arms,
        "",
        *eq_lemmas,
        "/-- Exported 640-state table matches `evalOpenApiCallGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (specRegistered hostAllowlisted schemeSafe : Bool) (effectClass : EffectClass)",
        "    (executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly =",
        "      evalOpenApiCallGateModel specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly := by",
        "  cases effectClass",
        *[f"  · exact table_eq_model_{e} specRegistered hostAllowlisted schemeSafe executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly" for e in eff_classes],
        "",
        "/-- Unregistered specs (`specRegistered = false`) are ALWAYS denied. -/",
        "theorem unregistered_always_denied",
        "    (hostAllowlisted schemeSafe : Bool) (effectClass : EffectClass)",
        "    (executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
        "    evaluateOpenApiCallGate false hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly =",
        "      OpenApiGateVerdict.spec_not_registered ∧",
        "    isAllowed (evaluateOpenApiCallGate false hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly) = false ∧",
        "    isExecute (evaluateOpenApiCallGate false hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly) = false := by",
        "  rw [table_matches_model]",
        "  simp [evalOpenApiCallGateModel, isAllowed, isExecute]",
        "",
        "/-- Non-allowlisted hosts (`hostAllowlisted = false`) are ALWAYS denied. -/",
        "theorem non_allowlisted_host_always_denied",
        "    (specRegistered schemeSafe : Bool) (effectClass : EffectClass)",
        "    (executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
        "    isAllowed (evaluateOpenApiCallGate specRegistered false schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly) = false ∧",
        "    isExecute (evaluateOpenApiCallGate specRegistered false schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly) = false := by",
        "  rw [table_matches_model]",
        "  cases specRegistered <;> simp [evalOpenApiCallGateModel, isAllowed, isExecute]",
        "",
        "/-- Unsafe schemes (`schemeSafe = false`) are ALWAYS denied. -/",
        "theorem unsafe_scheme_always_denied",
        "    (specRegistered hostAllowlisted : Bool) (effectClass : EffectClass)",
        "    (executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
        "    isAllowed (evaluateOpenApiCallGate specRegistered hostAllowlisted false effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly) = false ∧",
        "    isExecute (evaluateOpenApiCallGate specRegistered hostAllowlisted false effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly) = false := by",
        "  rw [table_matches_model]",
        "  cases specRegistered <;> cases hostAllowlisted <;> simp [evalOpenApiCallGateModel, isAllowed, isExecute]",
        "",
        "/-- Non-env-var auth configs (`authSecretFromEnvOnly = false`) are ALWAYS denied. -/",
        "theorem non_env_auth_always_denied",
        "    (specRegistered hostAllowlisted schemeSafe : Bool) (effectClass : EffectClass)",
        "    (executeRequested mutationPolicyAllowed humanApproved : Bool) :",
        "    isAllowed (evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved false) = false ∧",
        "    isExecute (evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved false) = false := by",
        "  rw [table_matches_model]",
        "  cases specRegistered <;> cases hostAllowlisted <;> cases schemeSafe <;> simp [evalOpenApiCallGateModel, isAllowed, isExecute]",
        "",
        "/-- Dry-run (`executeRequested = false`) is ALWAYS safe (`dry_run_preview`, `isExecute = false`) for valid preconditions. -/",
        "theorem dry_run_always_safe_for_valid_ops",
        "    (effectClass : EffectClass) (mutationPolicyAllowed humanApproved : Bool) :",
        "    evaluateOpenApiCallGate true true true effectClass false mutationPolicyAllowed humanApproved true =",
        "      OpenApiGateVerdict.dry_run_preview ∧",
        "    isDryRun (evaluateOpenApiCallGate true true true effectClass false mutationPolicyAllowed humanApproved true) = true ∧",
        "    isExecute (evaluateOpenApiCallGate true true true effectClass false mutationPolicyAllowed humanApproved true) = false := by",
        "  rw [table_matches_model]",
        "  simp [evalOpenApiCallGateModel, isDryRun, isExecute]",
        "",
        "/-- Irreversible operations (`DELETE` etc.) ALWAYS require `humanApproved = true`, even when `mutationPolicyAllowed = true`. -/",
        "theorem irreversible_always_requires_human_approved",
        "    (specRegistered hostAllowlisted schemeSafe executeRequested mutationPolicyAllowed authSecretFromEnvOnly : Bool) :",
        "    isExecute (evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe EffectClass.irreversible executeRequested mutationPolicyAllowed false authSecretFromEnvOnly) = false := by",
        "  rw [table_matches_model]",
        "  cases specRegistered <;> cases hostAllowlisted <;> cases schemeSafe <;> cases executeRequested <;> cases mutationPolicyAllowed <;> cases authSecretFromEnvOnly <;> decide",
        "",
        "/-- Exact characterization for executing an irreversible operation. -/",
        "theorem irreversible_execute_iff",
        "    (specRegistered hostAllowlisted schemeSafe executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe EffectClass.irreversible executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly =",
        "      OpenApiGateVerdict.allow_irreversible_human_approved ↔",
        "    (specRegistered = true ∧ hostAllowlisted = true ∧ schemeSafe = true ∧ authSecretFromEnvOnly = true ∧",
        "     executeRequested = true ∧ humanApproved = true) := by",
        "  rw [table_matches_model]",
        "  cases specRegistered <;> cases hostAllowlisted <;> cases schemeSafe <;> cases executeRequested <;> cases mutationPolicyAllowed <;> cases humanApproved <;> cases authSecretFromEnvOnly <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 10 `OpenApiGateVerdict` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (specRegistered hostAllowlisted schemeSafe : Bool) (effectClass : EffectClass)",
        "    (executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly : Bool) :",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.spec_not_registered ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.host_not_allowlisted ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.unsafe_scheme ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.auth_secret_not_env_only ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.dry_run_preview ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.allow_read ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.allow_mutation ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.allow_irreversible_human_approved ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.mutation_requires_policy_or_approval ∨",
        "    evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly = OpenApiGateVerdict.irreversible_requires_human_approval := by",
        "  cases evaluateOpenApiCallGate specRegistered hostAllowlisted schemeSafe effectClass executeRequested mutationPolicyAllowed humanApproved authSecretFromEnvOnly <;> decide",
        "",
        "end CnsFormal.OpenApiCallGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_chain_launch_gate_matrix_lean() -> str:
    """Export live ``cns_chain.evaluate_chain_launch_gate`` across all 512 states."""
    upstream_states = cns_chain.CHAIN_UPSTREAM_STATES
    decisions = cns_chain.CHAIN_LAUNCH_DECISIONS

    arms: list[str] = []
    for app_ok in (False, True):
        for ks_frozen in (False, True):
            for bp in (False, True):
                for ust in upstream_states:
                    for stream_ok in (False, True):
                        for conc_ok in (False, True):
                            for wt_ok in (False, True):
                                for ad_ok in (False, True):
                                    dec = cns_chain.evaluate_chain_launch_gate(
                                        app_ok,
                                        ks_frozen,
                                        bp,
                                        ust,
                                        stream_ok,
                                        conc_ok,
                                        wt_ok,
                                        ad_ok,
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected chain launch decision {dec!r}")
                                    arms.append(
                                        f"  | {_lean_bool(app_ok)}, {_lean_bool(ks_frozen)}, {_lean_bool(bp)}, "
                                        f"UpstreamState.{ust}, {_lean_bool(stream_ok)}, {_lean_bool(conc_ok)}, "
                                        f"{_lean_bool(wt_ok)}, {_lean_bool(ad_ok)} => ChainLaunchDecision.{dec}"
                                    )

    eq_lemmas: list[str] = []
    for ust in upstream_states:
        eq_lemmas.extend(
            [
                f"private theorem table_eq_model_{ust}",
                "    (approvedDigestValid killSwitchOrFrozen boardPaused",
                "     withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
                f"    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused UpstreamState.{ust} withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
                f"      evalChainLaunchGateModel approvedDigestValid killSwitchOrFrozen boardPaused UpstreamState.{ust} withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed := by",
                "  cases approvedDigestValid <;> cases killSwitchOrFrozen <;> cases boardPaused <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> rfl",
                "",
            ]
        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_chain.py",
        "-/",
        "",
        "namespace CnsFormal.ChainLaunchGateMatrix",
        "",
        "inductive UpstreamState where",
        *[f"  | {u}" for u in upstream_states],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ChainLaunchDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isLaunchAllowed : ChainLaunchDecision → Bool",
        "  | ChainLaunchDecision.allow_launch => true",
        "  | _ => false",
        "",
        "def evalChainLaunchGateModel",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) : ChainLaunchDecision :=",
        "  if killSwitchOrFrozen then ChainLaunchDecision.deny_kill_switch",
        "  else if !approvedDigestValid then ChainLaunchDecision.deny_unapproved_or_drifted",
        "  else if boardPaused then ChainLaunchDecision.deny_board_paused",
        "  else match upstreamState with",
        "  | UpstreamState.blocked => ChainLaunchDecision.halt_upstream_blocked",
        "  | UpstreamState.awaiting_decision => ChainLaunchDecision.wait_human_decision",
        "  | UpstreamState.pending => ChainLaunchDecision.wait_upstream_pending",
        "  | UpstreamState.ready =>",
        "    if !withinStreamLimit then ChainLaunchDecision.deny_max_streams",
        "    else if !withinConcurrencyCap then ChainLaunchDecision.wait_concurrency_cap",
        "    else if !worktreeReady then ChainLaunchDecision.deny_worktree_not_ready",
        "    else if !adapterAllowed then ChainLaunchDecision.deny_adapter_disallowed",
        "    else ChainLaunchDecision.allow_launch",
        "",
        "/-- 512-state Chain Launch Gate exported directly from",
        "    `cns_chain.evaluate_chain_launch_gate`. -/",
        "def evaluateChainLaunchGate :",
        "    Bool → Bool → Bool → UpstreamState → Bool → Bool → Bool → Bool → ChainLaunchDecision",
        *arms,
        "",
        *eq_lemmas,
        "/-- Exported 512-state table matches `evalChainLaunchGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
        "      evalChainLaunchGateModel approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed := by",
        "  cases upstreamState",
        *[f"  · exact table_eq_model_{u} approvedDigestValid killSwitchOrFrozen boardPaused withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed" for u in upstream_states],
        "",
        "/-- Kill-switch or freeze (`killSwitchOrFrozen = true`) ALWAYS supersedes every other condition. -/",
        "theorem kill_switch_supremacy",
        "    (approvedDigestValid boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    evaluateChainLaunchGate approvedDigestValid true boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
        "      ChainLaunchDecision.deny_kill_switch ∧",
        "    isLaunchAllowed",
        "      (evaluateChainLaunchGate approvedDigestValid true boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed) = false := by",
        "  rw [table_matches_model]",
        "  cases approvedDigestValid <;> cases boardPaused <;> cases upstreamState <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- Unapproved or drifted manifest digest (`approvedDigestValid = false`) NEVER allows a launch. -/",
        "theorem unapproved_or_drifted_digest_always_denied",
        "    (killSwitchOrFrozen boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    isLaunchAllowed",
        "      (evaluateChainLaunchGate false killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed) = false ∧",
        "    (killSwitchOrFrozen = false →",
        "      evaluateChainLaunchGate false false boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
        "        ChainLaunchDecision.deny_unapproved_or_drifted) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases killSwitchOrFrozen <;> cases boardPaused <;> cases upstreamState <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- Board pause (`boardPaused = true`) NEVER allows a launch. -/",
        "theorem board_paused_always_denied",
        "    (approvedDigestValid killSwitchOrFrozen : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    isLaunchAllowed",
        "      (evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen true upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed) = false ∧",
        "    (killSwitchOrFrozen = false → approvedDigestValid = true →",
        "      evaluateChainLaunchGate true false true upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
        "        ChainLaunchDecision.deny_board_paused) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases approvedDigestValid <;> cases killSwitchOrFrozen <;> cases upstreamState <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- Upstream `blocked` ALWAYS halts downstream cascade (never launches). -/",
        "theorem upstream_blocked_halts_cascade",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused",
        "     withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    isLaunchAllowed",
        "      (evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused UpstreamState.blocked withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed) = false ∧",
        "    (killSwitchOrFrozen = false → approvedDigestValid = true → boardPaused = false →",
        "      evaluateChainLaunchGate true false false UpstreamState.blocked withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
        "        ChainLaunchDecision.halt_upstream_blocked) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases approvedDigestValid <;> cases killSwitchOrFrozen <;> cases boardPaused <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- `awaiting_decision` ALWAYS holds for human decision (never launches). -/",
        "theorem awaiting_decision_holds_for_human",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused",
        "     withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    isLaunchAllowed",
        "      (evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused UpstreamState.awaiting_decision withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed) = false ∧",
        "    (killSwitchOrFrozen = false → approvedDigestValid = true → boardPaused = false →",
        "      evaluateChainLaunchGate true false false UpstreamState.awaiting_decision withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
        "        ChainLaunchDecision.wait_human_decision) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases approvedDigestValid <;> cases killSwitchOrFrozen <;> cases boardPaused <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- Stream-limit and concurrency-cap violations NEVER allow a launch. -/",
        "theorem stream_limit_and_concurrency_cap_enforced",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    (withinStreamLimit = false ∨ withinConcurrencyCap = false) →",
        "    isLaunchAllowed",
        "      (evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed) = false := by",
        "  rw [table_matches_model]",
        "  cases approvedDigestValid <;> cases killSwitchOrFrozen <;> cases boardPaused <;> cases upstreamState <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- Worktree readiness and adapter allowlist containment are ALWAYS enforced before launch. -/",
        "theorem worktree_and_adapter_containment_enforced",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    (worktreeReady = false ∨ adapterAllowed = false) →",
        "    isLaunchAllowed",
        "      (evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed) = false := by",
        "  rw [table_matches_model]",
        "  cases approvedDigestValid <;> cases killSwitchOrFrozen <;> cases boardPaused <;> cases upstreamState <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- Exact characterization: `allow_launch` holds iff all 8 preconditions succeed. -/",
        "theorem allow_launch_iff",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed =",
        "      ChainLaunchDecision.allow_launch ↔",
        "    (approvedDigestValid = true ∧ killSwitchOrFrozen = false ∧ boardPaused = false ∧",
        "     upstreamState = UpstreamState.ready ∧ withinStreamLimit = true ∧ withinConcurrencyCap = true ∧",
        "     worktreeReady = true ∧ adapterAllowed = true) := by",
        "  rw [table_matches_model]",
        "  cases approvedDigestValid <;> cases killSwitchOrFrozen <;> cases boardPaused <;> cases upstreamState <;> cases withinStreamLimit <;> cases withinConcurrencyCap <;> cases worktreeReady <;> cases adapterAllowed <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 11 `ChainLaunchDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (approvedDigestValid killSwitchOrFrozen boardPaused : Bool) (upstreamState : UpstreamState)",
        "    (withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed : Bool) :",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.deny_kill_switch ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.deny_unapproved_or_drifted ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.deny_board_paused ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.halt_upstream_blocked ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.wait_human_decision ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.wait_upstream_pending ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.deny_max_streams ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.wait_concurrency_cap ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.deny_worktree_not_ready ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.deny_adapter_disallowed ∨",
        "    evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed = ChainLaunchDecision.allow_launch := by",
        "  cases evaluateChainLaunchGate approvedDigestValid killSwitchOrFrozen boardPaused upstreamState withinStreamLimit withinConcurrencyCap worktreeReady adapterAllowed <;> decide",
        "",
        "end CnsFormal.ChainLaunchGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_followon_triage_gate_matrix_lean() -> str:
    """Export live ``cns_followon.evaluate_followon_triage_gate`` across all 512 states."""
    kinds = cns_followon.FOLLOWON_KINDS
    decisions = cns_followon.FOLLOWON_TRIAGE_DECISIONS

    arms: list[str] = []
    for k in kinds:
        for vis_priv in (False, True):
            for untrusted in (False, True):
                for prot in (False, True):
                    for ap_en in (False, True):
                        for ks in (False, True):
                            for pol_ok in (False, True):
                                for bud_ok in (False, True):
                                    dec = cns_followon.evaluate_followon_triage_gate(
                                        k,
                                        vis_priv,
                                        untrusted,
                                        prot,
                                        ap_en,
                                        ks,
                                        pol_ok,
                                        bud_ok,
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected follow-on triage decision {dec!r}")
                                    arms.append(
                                        f"  | FollowOnKind.{k}, {_lean_bool(vis_priv)}, {_lean_bool(untrusted)}, "
                                        f"{_lean_bool(prot)}, {_lean_bool(ap_en)}, {_lean_bool(ks)}, "
                                        f"{_lean_bool(pol_ok)}, {_lean_bool(bud_ok)} => FollowOnTriageDecision.{dec}"
                                    )

    eq_lemmas: list[str] = []
    for k in kinds:
        eq_lemmas.extend(
            [
                f"private theorem table_eq_model_{k}",
                "    (visibilityPrivate untrustedSource touchesProtectedPath",
                "     autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
                f"    evaluateFollowOnTriageGate FollowOnKind.{k} visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk =",
                f"      evalFollowOnTriageGateModel FollowOnKind.{k} visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk := by",
                "  cases visibilityPrivate <;> cases untrustedSource <;> cases touchesProtectedPath <;> cases autopilotEnabled <;> cases killSwitchActive <;> cases policyAllowsTier2 <;> cases budgetOk <;> rfl",
                "",
            ]
        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_followon.py",
        "-/",
        "",
        "namespace CnsFormal.FollowOnTriageGateMatrix",
        "",
        "inductive FollowOnKind where",
        *[f"  | {k}" for k in kinds],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive FollowOnTriageDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAutoCardable : FollowOnTriageDecision → Bool",
        "  | FollowOnTriageDecision.autopilot_card_private => true",
        "  | FollowOnTriageDecision.autopilot_card_and_queue => true",
        "  | _ => false",
        "",
        "def evalFollowOnTriageGateModel",
        "    (kind : FollowOnKind)",
        "    (visibilityPrivate untrustedSource touchesProtectedPath",
        "     autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) : FollowOnTriageDecision :=",
        "  if killSwitchActive then FollowOnTriageDecision.halt_kill_switch",
        "  else match kind with",
        "  | FollowOnKind.decision => FollowOnTriageDecision.escalate_human_decision",
        "  | _ =>",
        "    if untrustedSource then FollowOnTriageDecision.escalate_human_untrusted",
        "    else if touchesProtectedPath then FollowOnTriageDecision.escalate_human_protected",
        "    else if !autopilotEnabled then FollowOnTriageDecision.queue_orchestrator_review",
        "    else if !budgetOk then FollowOnTriageDecision.defer_budget_guard",
        "    else if !policyAllowsTier2 then FollowOnTriageDecision.escalate_human_policy",
        "    else if visibilityPrivate then FollowOnTriageDecision.autopilot_card_private",
        "    else FollowOnTriageDecision.autopilot_card_and_queue",
        "",
        "/-- 512-state Follow-On Triage Gate exported directly from",
        "    `cns_followon.evaluate_followon_triage_gate`. -/",
        "def evaluateFollowOnTriageGate :",
        "    FollowOnKind → Bool → Bool → Bool → Bool → Bool → Bool → Bool → FollowOnTriageDecision",
        *arms,
        "",
        *eq_lemmas,
        "/-- Exported 512-state table matches `evalFollowOnTriageGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (kind : FollowOnKind)",
        "    (visibilityPrivate untrustedSource touchesProtectedPath",
        "     autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk =",
        "      evalFollowOnTriageGateModel kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk := by",
        "  cases kind",
        *[f"  · exact table_eq_model_{k} visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk" for k in kinds],
        "",
        "/-- Kill-switch (`killSwitchActive = true`) ALWAYS supersedes every other rule (`halt_kill_switch`). -/",
        "theorem kill_switch_supremacy",
        "    (kind : FollowOnKind)",
        "    (visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled policyAllowsTier2 budgetOk : Bool) :",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled true policyAllowsTier2 budgetOk =",
        "      FollowOnTriageDecision.halt_kill_switch ∧",
        "    isAutoCardable",
        "      (evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled true policyAllowsTier2 budgetOk) = false := by",
        "  rw [table_matches_model]",
        "  cases kind <;> cases visibilityPrivate <;> cases untrustedSource <;> cases touchesProtectedPath <;> cases autopilotEnabled <;> cases policyAllowsTier2 <;> cases budgetOk <;> decide",
        "",
        "/-- `decision` follow-ons ALWAYS escalate to human (never auto-execute). -/",
        "theorem decision_kind_always_escalates_to_human",
        "    (visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
        "    isAutoCardable",
        "      (evaluateFollowOnTriageGate FollowOnKind.decision visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk) = false ∧",
        "    (killSwitchActive = false →",
        "      evaluateFollowOnTriageGate FollowOnKind.decision visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled false policyAllowsTier2 budgetOk =",
        "        FollowOnTriageDecision.escalate_human_decision) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases visibilityPrivate <;> cases untrustedSource <;> cases touchesProtectedPath <;> cases autopilotEnabled <;> cases killSwitchActive <;> cases policyAllowsTier2 <;> cases budgetOk <;> decide",
        "",
        "/-- Untrusted runner sources (`untrustedSource = true`) NEVER auto-execute into cards. -/",
        "theorem untrusted_source_never_auto_executes",
        "    (kind : FollowOnKind)",
        "    (visibilityPrivate touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
        "    isAutoCardable",
        "      (evaluateFollowOnTriageGate kind visibilityPrivate true touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk) = false := by",
        "  rw [table_matches_model]",
        "  cases kind <;> cases visibilityPrivate <;> cases touchesProtectedPath <;> cases autopilotEnabled <;> cases killSwitchActive <;> cases policyAllowsTier2 <;> cases budgetOk <;> decide",
        "",
        "/-- Protected-path or holdout-path overlap (`touchesProtectedPath = true`) NEVER auto-executes. -/",
        "theorem protected_path_never_auto_executes",
        "    (kind : FollowOnKind)",
        "    (visibilityPrivate untrustedSource autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
        "    isAutoCardable",
        "      (evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource true autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk) = false := by",
        "  rw [table_matches_model]",
        "  cases kind <;> cases visibilityPrivate <;> cases untrustedSource <;> cases autopilotEnabled <;> cases killSwitchActive <;> cases policyAllowsTier2 <;> cases budgetOk <;> decide",
        "",
        "/-- PRIV-06: Private follow-ons (`visibilityPrivate = true`) NEVER route to public carding (`autopilot_card_and_queue`). -/",
        "theorem visibility_private_never_routes_to_public_carding",
        "    (kind : FollowOnKind)",
        "    (untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
        "    evaluateFollowOnTriageGate kind true untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk ≠",
        "      FollowOnTriageDecision.autopilot_card_and_queue := by",
        "  rw [table_matches_model]",
        "  cases kind <;> cases untrustedSource <;> cases touchesProtectedPath <;> cases autopilotEnabled <;> cases killSwitchActive <;> cases policyAllowsTier2 <;> cases budgetOk <;> decide",
        "",
        "/-- Disabled Autopilot, exhausted budget, or disallowed Tier-2 policy NEVER auto-executes. -/",
        "theorem autopilot_disabled_or_budget_or_policy_blocks_auto",
        "    (kind : FollowOnKind)",
        "    (visibilityPrivate untrustedSource touchesProtectedPath",
        "     autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
        "    (autopilotEnabled = false ∨ budgetOk = false ∨ policyAllowsTier2 = false) →",
        "    isAutoCardable",
        "      (evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk) = false := by",
        "  rw [table_matches_model]",
        "  cases kind <;> cases visibilityPrivate <;> cases untrustedSource <;> cases touchesProtectedPath <;> cases autopilotEnabled <;> cases killSwitchActive <;> cases policyAllowsTier2 <;> cases budgetOk <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 9 `FollowOnTriageDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (kind : FollowOnKind)",
        "    (visibilityPrivate untrustedSource touchesProtectedPath",
        "     autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk : Bool) :",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.halt_kill_switch ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.escalate_human_decision ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.escalate_human_untrusted ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.escalate_human_protected ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.queue_orchestrator_review ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.defer_budget_guard ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.escalate_human_policy ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.autopilot_card_private ∨",
        "    evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk = FollowOnTriageDecision.autopilot_card_and_queue := by",
        "  cases evaluateFollowOnTriageGate kind visibilityPrivate untrustedSource touchesProtectedPath autopilotEnabled killSwitchActive policyAllowsTier2 budgetOk <;> decide",
        "",
        "end CnsFormal.FollowOnTriageGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_hebbian_recall_gate_matrix_lean() -> str:
    """Export live ``cns_recall.evaluate_hebbian_reinforcement_gate`` across all 32 finite states."""
    decisions = cns_recall.HEBBIAN_REINFORCEMENT_DECISIONS
    arms: list[str] = []
    for is_static in (False, True):
        for reinforce_on in (False, True):
            for excl_priv in (False, True):
                for touches_priv in (False, True):
                    for db_rw in (False, True):
                        dec = cns_recall.evaluate_hebbian_reinforcement_gate(
                            is_static_export=is_static,
                            reinforce_enabled=reinforce_on,
                            exclude_private=excl_priv,
                            edge_touches_private=touches_priv,
                            db_writable=db_rw,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected hebbian reinforcement gate decision {dec!r}")
                        arms.append(
                            f"  | {_lean_bool(is_static)}, {_lean_bool(reinforce_on)}, "
                            f"{_lean_bool(excl_priv)}, {_lean_bool(touches_priv)}, {_lean_bool(db_rw)} => "
                            f"HebbianReinforcementDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_recall.py",
        "-/",
        "",
        "namespace CnsFormal.HebbianRecallGateMatrix",
        "",
        "inductive HebbianReinforcementDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isWriteDecision : HebbianReinforcementDecision → Bool",
        "  | HebbianReinforcementDecision.write_public_table => true",
        "  | HebbianReinforcementDecision.write_private_table => true",
        "  | _ => false",
        "",
        "def evalHebbianReinforcementModel",
        "    (isStatic reinforceOn exclPriv touchesPriv dbWritable : Bool) :",
        "    HebbianReinforcementDecision :=",
        "  if isStatic then HebbianReinforcementDecision.deny_static_export",
        "  else if !reinforceOn then HebbianReinforcementDecision.deny_disabled",
        "  else if !dbWritable then HebbianReinforcementDecision.deny_readonly_db",
        "  else if exclPriv && touchesPriv then HebbianReinforcementDecision.deny_private_under_public_query",
        "  else if touchesPriv then HebbianReinforcementDecision.write_private_table",
        "  else HebbianReinforcementDecision.write_public_table",
        "",
        "/-- 32-state Hebbian GraphRAG edge-reinforcement privacy gate exported directly from",
        "    `cns_recall.evaluate_hebbian_reinforcement_gate`. -/",
        "def evaluateHebbianReinforcementGate :",
        "    Bool → Bool → Bool → Bool → Bool → HebbianReinforcementDecision",
        *arms,
        "",
        "/-- Exported 32-state table matches `evalHebbianReinforcementModel` everywhere. -/",
        "theorem table_matches_model",
        "    (isStatic reinforceOn exclPriv touchesPriv dbWritable : Bool) :",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable =",
        "      evalHebbianReinforcementModel isStatic reinforceOn exclPriv touchesPriv dbWritable := by",
        "  cases isStatic <;> cases reinforceOn <;> cases exclPriv <;> cases touchesPriv <;> cases dbWritable <;> rfl",
        "",
        "/-- Static exports (`isStatic = true`) NEVER write reinforcement state. -/",
        "theorem static_export_never_writes",
        "    (reinforceOn exclPriv touchesPriv dbWritable : Bool) :",
        "    isWriteDecision (evaluateHebbianReinforcementGate true reinforceOn exclPriv touchesPriv dbWritable) = false := by",
        "  cases reinforceOn <;> cases exclPriv <;> cases touchesPriv <;> cases dbWritable <;> decide",
        "",
        "/-- Disabled reinforcement (`reinforceOn = false`) NEVER writes reinforcement state. -/",
        "theorem disabled_never_writes",
        "    (isStatic exclPriv touchesPriv dbWritable : Bool) :",
        "    isWriteDecision (evaluateHebbianReinforcementGate isStatic false exclPriv touchesPriv dbWritable) = false := by",
        "  cases isStatic <;> cases exclPriv <;> cases touchesPriv <;> cases dbWritable <;> decide",
        "",
        "/-- Read-only DB (`dbWritable = false`) NEVER writes reinforcement state. -/",
        "theorem readonly_db_never_writes",
        "    (isStatic reinforceOn exclPriv touchesPriv : Bool) :",
        "    isWriteDecision (evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv false) = false := by",
        "  cases isStatic <;> cases reinforceOn <;> cases exclPriv <;> cases touchesPriv <;> decide",
        "",
        "/-- PRIV-06 anti-side-channel wall: an edge touching any private node (`touchesPriv = true`) NEVER writes `edge_reinforcement_public`. -/",
        "theorem private_edge_never_writes_public_table",
        "    (isStatic reinforceOn exclPriv dbWritable : Bool) :",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv true dbWritable ≠",
        "      HebbianReinforcementDecision.write_public_table := by",
        "  cases isStatic <;> cases reinforceOn <;> cases exclPriv <;> cases dbWritable <;> decide",
        "",
        "/-- Public-filtered queries (`exclPriv = true`) NEVER write for any edge touching a private node. -/",
        "theorem private_edge_under_public_query_never_writes",
        "    (isStatic reinforceOn dbWritable : Bool) :",
        "    isWriteDecision (evaluateHebbianReinforcementGate isStatic reinforceOn true true dbWritable) = false := by",
        "  cases isStatic <;> cases reinforceOn <;> cases dbWritable <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 6 `HebbianReinforcementDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (isStatic reinforceOn exclPriv touchesPriv dbWritable : Bool) :",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable = HebbianReinforcementDecision.deny_static_export ∨",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable = HebbianReinforcementDecision.deny_disabled ∨",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable = HebbianReinforcementDecision.deny_readonly_db ∨",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable = HebbianReinforcementDecision.deny_private_under_public_query ∨",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable = HebbianReinforcementDecision.write_private_table ∨",
        "    evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable = HebbianReinforcementDecision.write_public_table := by",
        "  cases evaluateHebbianReinforcementGate isStatic reinforceOn exclPriv touchesPriv dbWritable <;> decide",
        "",
        "end CnsFormal.HebbianRecallGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_hebbian_signal_gate_matrix_lean() -> str:
    """Export live ``cns_recall.evaluate_hebbian_signal_gate`` across all 64 states."""
    import cns_recall

    kinds = cns_recall.HEBBIAN_SIGNAL_KINDS
    decisions = cns_recall.HEBBIAN_SIGNAL_DECISIONS
    arms: list[str] = []
    for sig_kind in kinds:
        for is_internal in (False, True):
            for within_win in (False, True):
                for touches_priv in (False, True):
                    for excl_priv in (False, True):
                        dec = cns_recall.evaluate_hebbian_signal_gate(
                            signal_kind=sig_kind,
                            is_internal_anchor_only=is_internal,
                            within_recall_window=within_win,
                            touches_private=touches_priv,
                            exclude_private=excl_priv,
                        )
                        if dec not in decisions:
                            raise RuntimeError(f"Unexpected hebbian signal gate decision {dec!r}")
                        arms.append(
                            f"  | HebbianSignalKind.{sig_kind}, {_lean_bool(is_internal)}, "
                            f"{_lean_bool(within_win)}, {_lean_bool(touches_priv)}, {_lean_bool(excl_priv)} => "
                            f"HebbianSignalDecision.{dec}"
                        )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_recall.py",
        "-/",
        "",
        "namespace CnsFormal.HebbianSignalGateMatrix",
        "",
        "inductive HebbianSignalKind where",
        *[f"  | {k}" for k in kinds],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive HebbianSignalDecision where",
        *[f"  | {d}" for d in decisions],
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isReinforceDecision : HebbianSignalDecision → Bool",
        "  | HebbianSignalDecision.reinforce_public => true",
        "  | HebbianSignalDecision.reinforce_private => true",
        "  | _ => false",
        "",
        "def evalHebbianSignalModel",
        "    (sigKind : HebbianSignalKind)",
        "    (isInternal withinWin touchesPriv exclPriv : Bool) :",
        "    HebbianSignalDecision :=",
        "  if isInternal then HebbianSignalDecision.deny_internal_caller",
        "  else match sigKind with",
        "    | HebbianSignalKind.neighbor_exposure => HebbianSignalDecision.deny_unconfirmed_neighbor",
        "    | HebbianSignalKind.followup_open =>",
        "        if !withinWin then HebbianSignalDecision.deny_outside_recall_window",
        "        else if exclPriv && touchesPriv then HebbianSignalDecision.deny_private_under_public_context",
        "        else if touchesPriv then HebbianSignalDecision.reinforce_private",
        "        else HebbianSignalDecision.reinforce_public",
        "    | HebbianSignalKind.verified_citation =>",
        "        if !withinWin then HebbianSignalDecision.deny_outside_recall_window",
        "        else if exclPriv && touchesPriv then HebbianSignalDecision.deny_private_under_public_context",
        "        else if touchesPriv then HebbianSignalDecision.reinforce_private",
        "        else HebbianSignalDecision.reinforce_public",
        "    | HebbianSignalKind.anchor_coactivation =>",
        "        if exclPriv && touchesPriv then HebbianSignalDecision.deny_private_under_public_context",
        "        else if touchesPriv then HebbianSignalDecision.reinforce_private",
        "        else HebbianSignalDecision.reinforce_public",
        "",
        "/-- 64-state utility-confirmed Hebbian traversal signal gate exported directly from",
        "    `cns_recall.evaluate_hebbian_signal_gate`. -/",
        "def evaluateHebbianSignalGate :",
        "    HebbianSignalKind → Bool → Bool → Bool → Bool → HebbianSignalDecision",
        *arms,
        "",
        "/-- Exported 64-state table matches `evalHebbianSignalModel` everywhere. -/",
        "theorem table_matches_model",
        "    (sigKind : HebbianSignalKind)",
        "    (isInternal withinWin touchesPriv exclPriv : Bool) :",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv =",
        "      evalHebbianSignalModel sigKind isInternal withinWin touchesPriv exclPriv := by",
        "  cases sigKind <;> cases isInternal <;> cases withinWin <;> cases touchesPriv <;> cases exclPriv <;> rfl",
        "",
        "/-- Internal anchor-only callers (`isInternal = true`) NEVER reinforce Hebbian edges. -/",
        "theorem internal_caller_never_reinforces",
        "    (sigKind : HebbianSignalKind)",
        "    (withinWin touchesPriv exclPriv : Bool) :",
        "    isReinforceDecision (evaluateHebbianSignalGate sigKind true withinWin touchesPriv exclPriv) = false := by",
        "  cases sigKind <;> cases withinWin <;> cases touchesPriv <;> cases exclPriv <;> decide",
        "",
        "/-- Unconfirmed neighbor exposures (`neighbor_exposure`) NEVER self-reinforce at query time. -/",
        "theorem unconfirmed_neighbor_never_reinforces",
        "    (isInternal withinWin touchesPriv exclPriv : Bool) :",
        "    isReinforceDecision (evaluateHebbianSignalGate HebbianSignalKind.neighbor_exposure isInternal withinWin touchesPriv exclPriv) = false := by",
        "  cases isInternal <;> cases withinWin <;> cases touchesPriv <;> cases exclPriv <;> decide",
        "",
        "/-- Follow-up opens outside the active recall window (`withinWin = false`) NEVER reinforce. -/",
        "theorem stale_followup_open_never_reinforces",
        "    (isInternal touchesPriv exclPriv : Bool) :",
        "    isReinforceDecision (evaluateHebbianSignalGate HebbianSignalKind.followup_open isInternal false touchesPriv exclPriv) = false := by",
        "  cases isInternal <;> cases touchesPriv <;> cases exclPriv <;> decide",
        "",
        "/-- Verified citations outside the active recall window (`withinWin = false`) NEVER reinforce. -/",
        "theorem stale_verified_citation_never_reinforces",
        "    (isInternal touchesPriv exclPriv : Bool) :",
        "    isReinforceDecision (evaluateHebbianSignalGate HebbianSignalKind.verified_citation isInternal false touchesPriv exclPriv) = false := by",
        "  cases isInternal <;> cases touchesPriv <;> cases exclPriv <;> decide",
        "",
        "/-- PRIV-06 non-interference: private-touching signals NEVER write public reinforcement weights. -/",
        "theorem private_signal_never_reinforces_public",
        "    (sigKind : HebbianSignalKind)",
        "    (isInternal withinWin exclPriv : Bool) :",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin true exclPriv ≠",
        "      HebbianSignalDecision.reinforce_public := by",
        "  cases sigKind <;> cases isInternal <;> cases withinWin <;> cases exclPriv <;> decide",
        "",
        "/-- Public-filtered context (`exclPriv = true`) NEVER reinforces any private-touching signal. -/",
        "theorem public_context_never_reinforces_private",
        "    (sigKind : HebbianSignalKind)",
        "    (isInternal withinWin : Bool) :",
        "    isReinforceDecision (evaluateHebbianSignalGate sigKind isInternal withinWin true true) = false := by",
        "  cases sigKind <;> cases isInternal <;> cases withinWin <;> decide",
        "",
        "/-- Exhaustive coverage across all 6 `HebbianSignalDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (sigKind : HebbianSignalKind)",
        "    (isInternal withinWin touchesPriv exclPriv : Bool) :",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv = HebbianSignalDecision.deny_internal_caller ∨",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv = HebbianSignalDecision.deny_unconfirmed_neighbor ∨",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv = HebbianSignalDecision.deny_outside_recall_window ∨",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv = HebbianSignalDecision.deny_private_under_public_context ∨",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv = HebbianSignalDecision.reinforce_private ∨",
        "    evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv = HebbianSignalDecision.reinforce_public := by",
        "  cases evaluateHebbianSignalGate sigKind isInternal withinWin touchesPriv exclPriv <;> decide",
        "",
        "end CnsFormal.HebbianSignalGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_review_status_gate_matrix_lean() -> str:
    """Export live ``cns_review.evaluate_review_transition`` across all 192 finite states + recall filter."""
    import cns_review  # noqa: PLC0415

    status_map = (
        ("draft", "ReviewStatus.draft"),
        ("reviewed", "ReviewStatus.reviewed"),
        ("unreviewed", "ReviewStatus.unreviewed"),
    )
    action_map = (
        ("mark_reviewed", "ReviewAction.markReviewed"),
        ("edit_content", "ReviewAction.editContent"),
        ("mark_draft", "ReviewAction.markDraft"),
        ("unknown_action", "ReviewAction.unknownAction"),
    )
    arms: list[str] = []
    for cur_py, cur_lean in status_map:
        for act_py, act_lean in action_map:
            for actor_ne in (False, True):
                for same_auth in (False, True):
                    for is_owner in (False, True):
                        for has_edit in (False, True):
                            res = cns_review.evaluate_review_transition(
                                current_status=cur_py,
                                action=act_py,
                                actor=("alice" if actor_ne else ""),
                                author=("alice" if same_auth else "bob"),
                                actor_is_owner=is_owner,
                                has_content_edit=has_edit,
                            )
                            next_lean = f"ReviewStatus.{res['next_status']}"
                            reason_lean = f"ReviewTransitionReason.{res['reason']}"
                            arms.append(
                                f"  | {cur_lean}, {act_lean}, {_lean_bool(actor_ne)}, "
                                f"{_lean_bool(same_auth)}, {_lean_bool(is_owner)}, {_lean_bool(has_edit)} => "
                                f"{{ allowed := {_lean_bool(bool(res['allowed']))}, "
                                f"nextStatus := {next_lean}, "
                                f"driftDemoted := {_lean_bool(bool(res['drift_demoted']))}, "
                                f"reason := {reason_lean} }}"
                            )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_review.py, framework/cns_recall.py",
        "-/",
        "",
        "namespace CnsFormal.ReviewStatusGateMatrix",
        "",
        "inductive ReviewStatus where",
        "  | draft",
        "  | reviewed",
        "  | unreviewed",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ReviewAction where",
        "  | markReviewed",
        "  | editContent",
        "  | markDraft",
        "  | unknownAction",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive ReviewTransitionReason where",
        "  | empty_reviewer",
        "  | self_review_denied",
        "  | reviewed_ok",
        "  | post_edit_drift_demoted",
        "  | no_drift_demotion",
        "  | marked_draft",
        "  | unknown_action",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "structure ReviewTransitionResult where",
        "  allowed : Bool",
        "  nextStatus : ReviewStatus",
        "  driftDemoted : Bool",
        "  reason : ReviewTransitionReason",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Finite 192-state model of `cns_review.evaluate_review_transition`. -/",
        "def evalReviewTransitionModel",
        "    (currentStatus : ReviewStatus)",
        "    (action : ReviewAction)",
        "    (actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :",
        "    ReviewTransitionResult :=",
        "  match action with",
        "  | ReviewAction.markReviewed =>",
        "    if !actorNonEmpty then",
        "      { allowed := false, nextStatus := currentStatus, driftDemoted := false, reason := ReviewTransitionReason.empty_reviewer }",
        "    else if !actorIsOwner && sameActorAsAuthor then",
        "      { allowed := false, nextStatus := currentStatus, driftDemoted := false, reason := ReviewTransitionReason.self_review_denied }",
        "    else",
        "      { allowed := true, nextStatus := ReviewStatus.reviewed, driftDemoted := false, reason := ReviewTransitionReason.reviewed_ok }",
        "  | ReviewAction.editContent =>",
        "    if (currentStatus == ReviewStatus.reviewed) && hasContentEdit then",
        "      { allowed := true, nextStatus := ReviewStatus.draft, driftDemoted := true, reason := ReviewTransitionReason.post_edit_drift_demoted }",
        "    else",
        "      { allowed := true, nextStatus := currentStatus, driftDemoted := false, reason := ReviewTransitionReason.no_drift_demotion }",
        "  | ReviewAction.markDraft =>",
        "    { allowed := true, nextStatus := ReviewStatus.draft, driftDemoted := false, reason := ReviewTransitionReason.marked_draft }",
        "  | ReviewAction.unknownAction =>",
        "    { allowed := false, nextStatus := currentStatus, driftDemoted := false, reason := ReviewTransitionReason.unknown_action }",
        "",
        "/-- 192-state table exported directly from live `cns_review.evaluate_review_transition`. -/",
        "def evaluateReviewTransitionGate :",
        "    ReviewStatus → ReviewAction → Bool → Bool → Bool → Bool → ReviewTransitionResult",
        *arms,
        "",
        "/-- Exported 192-state Python table matches `evalReviewTransitionModel` everywhere. -/",
        "theorem table_matches_model",
        "    (currentStatus : ReviewStatus) (action : ReviewAction)",
        "    (actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :",
        "    evaluateReviewTransitionGate currentStatus action actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit =",
        "      evalReviewTransitionModel currentStatus action actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit := by",
        "  cases currentStatus <;> cases action <;> cases actorNonEmpty <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> cases hasContentEdit <;> rfl",
        "",
        "/-- Finite recall filter model corresponding to `cns_recall.query_recall(..., reviewed_only=...)`. -/",
        "def recallReviewedFilter (reviewedOnly : Bool) (entryStatus : ReviewStatus) : Bool :=",
        "  if reviewedOnly then entryStatus == ReviewStatus.reviewed else true",
        "",
        "/-- Non-owner same-actor self-review is ALWAYS denied. -/",
        "theorem non_owner_self_review_always_denied",
        "    (currentStatus : ReviewStatus) (actorNonEmpty hasContentEdit : Bool) :",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markReviewed actorNonEmpty true false hasContentEdit).allowed = false := by",
        "  cases currentStatus <;> cases actorNonEmpty <;> cases hasContentEdit <;> decide",
        "",
        "/-- Empty reviewer (`actorNonEmpty = false`) is ALWAYS denied (`empty_reviewer`). -/",
        "theorem empty_reviewer_always_denied",
        "    (currentStatus : ReviewStatus) (sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markReviewed false sameActorAsAuthor actorIsOwner hasContentEdit).allowed = false ∧",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markReviewed false sameActorAsAuthor actorIsOwner hasContentEdit).reason =",
        "      ReviewTransitionReason.empty_reviewer := by",
        "  cases currentStatus <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> cases hasContentEdit <;> decide",
        "",
        "/-- Owner review (`actorIsOwner = true`) is ALWAYS allowed when actor is non-empty. -/",
        "theorem owner_review_allowed_when_actor_nonempty",
        "    (currentStatus : ReviewStatus) (sameActorAsAuthor hasContentEdit : Bool) :",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markReviewed true sameActorAsAuthor true hasContentEdit).allowed = true ∧",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markReviewed true sameActorAsAuthor true hasContentEdit).nextStatus =",
        "      ReviewStatus.reviewed := by",
        "  cases currentStatus <;> cases sameActorAsAuthor <;> cases hasContentEdit <;> decide",
        "",
        "/-- Distinct non-empty reviewer (`sameActorAsAuthor = false`) is ALWAYS allowed. -/",
        "theorem distinct_reviewer_allowed_when_actor_nonempty",
        "    (currentStatus : ReviewStatus) (actorIsOwner hasContentEdit : Bool) :",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markReviewed true false actorIsOwner hasContentEdit).allowed = true ∧",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markReviewed true false actorIsOwner hasContentEdit).nextStatus =",
        "      ReviewStatus.reviewed := by",
        "  cases currentStatus <;> cases actorIsOwner <;> cases hasContentEdit <;> decide",
        "",
        "/-- Substantive content edit on a `reviewed` card ALWAYS demotes to `draft`. -/",
        "theorem substantive_edit_on_reviewed_always_demotes_to_draft",
        "    (actorNonEmpty sameActorAsAuthor actorIsOwner : Bool) :",
        "    (evaluateReviewTransitionGate ReviewStatus.reviewed ReviewAction.editContent actorNonEmpty sameActorAsAuthor actorIsOwner true).allowed = true ∧",
        "    (evaluateReviewTransitionGate ReviewStatus.reviewed ReviewAction.editContent actorNonEmpty sameActorAsAuthor actorIsOwner true).nextStatus =",
        "      ReviewStatus.draft ∧",
        "    (evaluateReviewTransitionGate ReviewStatus.reviewed ReviewAction.editContent actorNonEmpty sameActorAsAuthor actorIsOwner true).driftDemoted = true := by",
        "  cases actorNonEmpty <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> decide",
        "",
        "/-- Explicit `markDraft` ALWAYS transitions to `draft`. -/",
        "theorem mark_draft_always_sets_draft",
        "    (currentStatus : ReviewStatus) (actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markDraft actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).allowed = true ∧",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.markDraft actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).nextStatus =",
        "      ReviewStatus.draft := by",
        "  cases currentStatus <;> cases actorNonEmpty <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> cases hasContentEdit <;> decide",
        "",
        "/-- Unknown actions ALWAYS fail closed (`allowed = false`, preserving `currentStatus`). -/",
        "theorem unknown_action_always_fails_closed",
        "    (currentStatus : ReviewStatus) (actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.unknownAction actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).allowed = false ∧",
        "    (evaluateReviewTransitionGate currentStatus ReviewAction.unknownAction actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).nextStatus =",
        "      currentStatus := by",
        "  cases currentStatus <;> cases actorNonEmpty <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> cases hasContentEdit <;> decide",
        "",
        "/-- `reviewedOnly = true` NEVER returns `draft` or `unreviewed` entries. -/",
        "theorem reviewed_only_never_returns_draft_or_unreviewed :",
        "    recallReviewedFilter true ReviewStatus.draft = false ∧",
        "    recallReviewedFilter true ReviewStatus.unreviewed = false ∧",
        "    recallReviewedFilter true ReviewStatus.reviewed = true := by",
        "  decide",
        "",
        "/-- `recallReviewedFilter true s = true` iff `s = ReviewStatus.reviewed`. -/",
        "theorem reviewed_only_iff_reviewed (s : ReviewStatus) :",
        "    recallReviewedFilter true s = true ↔ s = ReviewStatus.reviewed := by",
        "  cases s <;> decide",
        "",
        "/-- When `reviewedOnly = false`, all review statuses remain eligible. -/",
        "theorem non_reviewed_only_allows_all (s : ReviewStatus) :",
        "    recallReviewedFilter false s = true := by",
        "  cases s <;> decide",
        "",
        "end CnsFormal.ReviewStatusGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_next_batch_policy_gate_matrix_lean() -> str:
    """Export live ``cns_backlog.classify_next_batch_tier`` across all 512 finite states."""
    import cns_backlog  # noqa: PLC0415

    cat_map = (
        ("quarantined_intake", "NextBatchCategory.quarantinedIntake"),
        ("fast_filed", "NextBatchCategory.fastFiled"),
        ("open_followon", "NextBatchCategory.openFollowon"),
        ("closeout_candidate", "NextBatchCategory.closeoutCandidate"),
        ("draft_or_blocked", "NextBatchCategory.draftOrBlocked"),
        ("ready_quick_win", "NextBatchCategory.readyQuickWin"),
        ("planned_epic", "NextBatchCategory.plannedEpic"),
        ("unknown", "NextBatchCategory.unknown"),
    )
    tier_map = {
        "filtered_private": "NextBatchTier.filteredPrivate",
        "tier1_auto_safe": "NextBatchTier.tier1AutoSafe",
        "tier2_policy_bounded": "NextBatchTier.tier2PolicyBounded",
        "tier3_human_approval": "NextBatchTier.tier3HumanApproval",
    }
    act_map = {
        "exclude": "NextBatchAutoAction.exclude",
        "auto_execute": "NextBatchAutoAction.autoExecute",
        "suggest": "NextBatchAutoAction.suggest",
        "escalate_human": "NextBatchAutoAction.escalateHuman",
    }
    arms: list[str] = []
    for cat_py, cat_lean in cat_map:
        for is_q in (False, True):
            for is_priv in (False, True):
                for excl_priv in (False, True):
                    for has_gate in (False, True):
                        for ap_on in (False, True):
                            for t2_ok in (False, True):
                                res = cns_backlog.classify_next_batch_tier(
                                    category=cat_py,
                                    is_quarantined=is_q,
                                    is_private=is_priv,
                                    exclude_private=excl_priv,
                                    has_decision_gate=has_gate,
                                    autopilot_enabled=ap_on,
                                    autopilot_tier2_allowed=t2_ok,
                                )
                                arms.append(
                                    f"  | {cat_lean}, {_lean_bool(is_q)}, {_lean_bool(is_priv)}, "
                                    f"{_lean_bool(excl_priv)}, {_lean_bool(has_gate)}, "
                                    f"{_lean_bool(ap_on)}, {_lean_bool(t2_ok)} => "
                                    f"{{ allowed := {_lean_bool(bool(res['allowed']))}, "
                                    f"tier := {tier_map[res['tier']]}, "
                                    f"autoAction := {act_map[res['auto_action']]} }}"
                                )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_backlog.py",
        "-/",
        "",
        "namespace CnsFormal.NextBatchPolicyGateMatrix",
        "",
        "inductive NextBatchCategory where",
        "  | quarantinedIntake",
        "  | fastFiled",
        "  | openFollowon",
        "  | closeoutCandidate",
        "  | draftOrBlocked",
        "  | readyQuickWin",
        "  | plannedEpic",
        "  | unknown",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive NextBatchTier where",
        "  | filteredPrivate",
        "  | tier1AutoSafe",
        "  | tier2PolicyBounded",
        "  | tier3HumanApproval",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "inductive NextBatchAutoAction where",
        "  | exclude",
        "  | autoExecute",
        "  | suggest",
        "  | escalateHuman",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "structure NextBatchPolicyDecision where",
        "  allowed : Bool",
        "  tier : NextBatchTier",
        "  autoAction : NextBatchAutoAction",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "/-- Pure 512-state finite decision model matching `cns_backlog.classify_next_batch_tier`. -/",
        "def evalNextBatchPolicyModel",
        "    (category : NextBatchCategory)",
        "    (isQuarantined isPrivate excludePrivate hasDecisionGate",
        "     autopilotEnabled autopilotTier2Allowed : Bool) : NextBatchPolicyDecision :=",
        "  if excludePrivate && isPrivate then",
        "    { allowed := false, tier := .filteredPrivate, autoAction := .exclude }",
        "  else if isQuarantined then",
        "    { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }",
        "  else if hasDecisionGate then",
        "    { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }",
        "  else match category with",
        "  | .quarantinedIntake => { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }",
        "  | .draftOrBlocked => { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }",
        "  | .plannedEpic => { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }",
        "  | .unknown => { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }",
        "  | .closeoutCandidate =>",
        "      { allowed := true, tier := .tier1AutoSafe, autoAction := if autopilotEnabled then .autoExecute else .suggest }",
        "  | .readyQuickWin =>",
        "      if autopilotEnabled && autopilotTier2Allowed then { allowed := true, tier := .tier2PolicyBounded, autoAction := .autoExecute }",
        "      else { allowed := true, tier := .tier3HumanApproval, autoAction := .suggest }",
        "  | .openFollowon =>",
        "      if autopilotEnabled && autopilotTier2Allowed then { allowed := true, tier := .tier2PolicyBounded, autoAction := .autoExecute }",
        "      else { allowed := true, tier := .tier3HumanApproval, autoAction := .suggest }",
        "  | .fastFiled =>",
        "      if autopilotEnabled && autopilotTier2Allowed then { allowed := true, tier := .tier2PolicyBounded, autoAction := .autoExecute }",
        "      else { allowed := true, tier := .tier3HumanApproval, autoAction := .suggest }",
        "",
        "/-- 512-state table exported directly from live `cns_backlog.classify_next_batch_tier`. -/",
        "def evaluateNextBatchPolicyGate :",
        "    NextBatchCategory → Bool → Bool → Bool → Bool → Bool → Bool → NextBatchPolicyDecision",
        *arms,
        "",
        "/-- Exported 512-state Python table matches `evalNextBatchPolicyModel` everywhere. -/",
        "theorem table_matches_model",
        "    (category : NextBatchCategory)",
        "    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :",
        "    evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed =",
        "      evalNextBatchPolicyModel category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed := by",
        "  cases category <;> cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> rfl",
        "",
        "/-- Privacy filter (`excludePrivate = true ∧ isPrivate = true`) ALWAYS denies and excludes. -/",
        "theorem privacy_filter_always_excludes",
        "    (category : NextBatchCategory)",
        "    (isQuarantined hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :",
        "    (evaluateNextBatchPolicyGate category isQuarantined true true hasDecisionGate autopilotEnabled autopilotTier2Allowed).allowed = false ∧",
        "    (evaluateNextBatchPolicyGate category isQuarantined true true hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .filteredPrivate ∧",
        "    (evaluateNextBatchPolicyGate category isQuarantined true true hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .exclude := by",
        "  cases category <;> cases isQuarantined <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide",
        "",
        "/-- Quarantined flag (`isQuarantined = true`) NEVER auto-executes, and ALWAYS requires human approval when not privacy-excluded. -/",
        "theorem quarantined_flag_never_auto_executes",
        "    (category : NextBatchCategory)",
        "    (isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :",
        "    (evaluateNextBatchPolicyGate category true isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute ∧",
        "    ((excludePrivate && isPrivate) = false →",
        "      (evaluateNextBatchPolicyGate category true isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier3HumanApproval ∧",
        "      (evaluateNextBatchPolicyGate category true isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .escalateHuman) := by",
        "  cases category <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide",
        "",
        "/-- Quarantined intake category (`category = .quarantinedIntake`) NEVER auto-executes, and ALWAYS requires human approval when not privacy-excluded. -/",
        "theorem quarantined_category_never_auto_executes",
        "    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :",
        "    (evaluateNextBatchPolicyGate .quarantinedIntake isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute ∧",
        "    ((excludePrivate && isPrivate) = false →",
        "      (evaluateNextBatchPolicyGate .quarantinedIntake isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier3HumanApproval ∧",
        "      (evaluateNextBatchPolicyGate .quarantinedIntake isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .escalateHuman) := by",
        "  cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide",
        "",
        "/-- Decision-gated items (`hasDecisionGate = true`) NEVER auto-execute. -/",
        "theorem decision_gate_never_auto_executes",
        "    (category : NextBatchCategory)",
        "    (isQuarantined isPrivate excludePrivate autopilotEnabled autopilotTier2Allowed : Bool) :",
        "    (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate true autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute := by",
        "  cases category <;> cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide",
        "",
        "/-- When `autopilotEnabled = false` (interactive mode), NO item ever auto-executes. -/",
        "theorem interactive_mode_never_auto_executes",
        "    (category : NextBatchCategory)",
        "    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotTier2Allowed : Bool) :",
        "    (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate false autopilotTier2Allowed).autoAction ≠ .autoExecute := by",
        "  cases category <;> cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotTier2Allowed <;> decide",
        "",
        "/-- Non-quarantined, non-gated `closeoutCandidate` with `autopilotEnabled = true` and not privacy-excluded is `tier1AutoSafe` and `autoExecute`. -/",
        "theorem closeout_candidate_autopilot_tier1_auto_safe",
        "    (isPrivate excludePrivate autopilotTier2Allowed : Bool) :",
        "    (excludePrivate && isPrivate) = false →",
        "    (evaluateNextBatchPolicyGate .closeoutCandidate false isPrivate excludePrivate false true autopilotTier2Allowed).allowed = true ∧",
        "    (evaluateNextBatchPolicyGate .closeoutCandidate false isPrivate excludePrivate false true autopilotTier2Allowed).tier = .tier1AutoSafe ∧",
        "    (evaluateNextBatchPolicyGate .closeoutCandidate false isPrivate excludePrivate false true autopilotTier2Allowed).autoAction = .autoExecute := by",
        "  cases isPrivate <;> cases excludePrivate <;> cases autopilotTier2Allowed <;> decide",
        "",
        "/-- Tier-2 policy-bounded categories NEVER auto-execute when `autopilotTier2Allowed = false`. -/",
        "theorem tier2_policy_false_blocks_auto_execute",
        "    (category : NextBatchCategory)",
        "    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled : Bool) :",
        "    (category = .readyQuickWin ∨ category = .openFollowon ∨ category = .fastFiled) →",
        "    (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled false).autoAction ≠ .autoExecute := by",
        "  cases category <;> cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> decide",
        "",
        "/-- Unknown categories fail closed and NEVER auto-execute. -/",
        "theorem unknown_category_fail_closed",
        "    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :",
        "    (evaluateNextBatchPolicyGate .unknown isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute := by",
        "  cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide",
        "",
        "/-- Exhaustive coverage: every finite state maps to one of the 4 `NextBatchTier` and 4 `NextBatchAutoAction` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (category : NextBatchCategory)",
        "    (isQuarantined isPrivate excludePrivate hasDecisionGate",
        "     autopilotEnabled autopilotTier2Allowed : Bool) :",
        "    ((evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .filteredPrivate ∨",
        "     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier1AutoSafe ∨",
        "     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier2PolicyBounded ∨",
        "     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier3HumanApproval) ∧",
        "    ((evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .exclude ∨",
        "     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .autoExecute ∨",
        "     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .suggest ∨",
        "     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .escalateHuman) := by",
        "  cases (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier <;>",
        "  cases (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction <;>",
        "  decide",
        "",
        "end CnsFormal.NextBatchPolicyGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_preflight_coherence_gate_matrix_lean() -> str:
    """Export live ``cns_preflight.evaluate_preflight_gate`` across all 256 finite states."""
    decisions = cns_preflight.PREFLIGHT_DECISIONS
    arms: list[str] = []
    for priv_ok in (False, True):
        for pf_en in (False, True):
            for skip_req in (False, True):
                for force_req in (False, True):
                    for valid_rcpt in (False, True):
                        for hard_blk in (False, True):
                            for warn in (False, True):
                                for blk_warn in (False, True):
                                    res = cns_preflight.evaluate_preflight_gate(
                                        privacy_partition_ok=priv_ok,
                                        preflight_enabled=pf_en,
                                        skip_requested=skip_req,
                                        force_requested=force_req,
                                        has_valid_receipt=valid_rcpt,
                                        has_hard_blocker=hard_blk,
                                        has_warning=warn,
                                        block_on_warnings=blk_warn,
                                    )
                                    dec = str(res["decision"])
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected preflight decision {dec!r}")
                                    expected_allow = dec.startswith("allow_")
                                    if bool(res["allow"]) != expected_allow:
                                        raise RuntimeError(f"Mismatched allow flag for {dec!r}: {res!r}")
                                    arms.append(
                                        f"  | {_lean_bool(priv_ok)}, {_lean_bool(pf_en)}, {_lean_bool(skip_req)}, "
                                        f"{_lean_bool(force_req)}, {_lean_bool(valid_rcpt)}, {_lean_bool(hard_blk)}, "
                                        f"{_lean_bool(warn)}, {_lean_bool(blk_warn)} => PreflightDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_preflight.py",
        "-/",
        "",
        "namespace CnsFormal.PreflightCoherenceGateMatrix",
        "",
        "inductive PreflightDecision where",
        "  | deny_privacy_partition_error",
        "  | allow_preflight_off",
        "  | allow_skipped",
        "  | allow_receipt_cached",
        "  | deny_hard_blocker",
        "  | deny_warning_strict",
        "  | allow_with_warnings",
        "  | allow_clean",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : PreflightDecision → Bool",
        "  | PreflightDecision.allow_preflight_off => true",
        "  | PreflightDecision.allow_skipped => true",
        "  | PreflightDecision.allow_receipt_cached => true",
        "  | PreflightDecision.allow_with_warnings => true",
        "  | PreflightDecision.allow_clean => true",
        "  | _ => false",
        "",
        "/-- Pure 256-state finite model matching `cns_preflight.evaluate_preflight_gate`. -/",
        "def evalPreflightGateModel",
        "    (privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "     hasValidReceipt hasHardBlocker hasWarning blockOnWarnings : Bool) : PreflightDecision :=",
        "  if !privacyPartitionOk then PreflightDecision.deny_privacy_partition_error",
        "  else if !preflightEnabled then PreflightDecision.allow_preflight_off",
        "  else if skipRequested then PreflightDecision.allow_skipped",
        "  else if hasValidReceipt && !forceRequested then PreflightDecision.allow_receipt_cached",
        "  else if hasHardBlocker then PreflightDecision.deny_hard_blocker",
        "  else if hasWarning && blockOnWarnings then PreflightDecision.deny_warning_strict",
        "  else if hasWarning then PreflightDecision.allow_with_warnings",
        "  else PreflightDecision.allow_clean",
        "",
        "/-- 256-state Preflight Coherence Gate exported directly from",
        "    `cns_preflight.evaluate_preflight_gate`. -/",
        "def evaluatePreflightGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → PreflightDecision",
        *arms,
        "",
        "/-- Exported 256-state Python table matches `evalPreflightGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "     hasValidReceipt hasHardBlocker hasWarning blockOnWarnings : Bool) :",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings =",
        "    evalPreflightGateModel privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings := by",
        "  cases privacyPartitionOk <;> cases preflightEnabled <;> cases skipRequested <;> cases forceRequested <;>",
        "    cases hasValidReceipt <;> cases hasHardBlocker <;> cases hasWarning <;> cases blockOnWarnings <;> rfl",
        "",
        "/-- Privacy partition error (`privacyPartitionOk = false`) ALWAYS denies regardless of skip/off/receipt. -/",
        "theorem privacy_partition_error_always_denies",
        "    (preflightEnabled skipRequested forceRequested",
        "     hasValidReceipt hasHardBlocker hasWarning blockOnWarnings : Bool) :",
        "    evaluatePreflightGate false preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.deny_privacy_partition_error ∧",
        "    isAllowDecision (evaluatePreflightGate false preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings) = false := by",
        "  rw [table_matches_model]",
        "  cases preflightEnabled <;> cases skipRequested <;> cases forceRequested <;>",
        "    cases hasValidReceipt <;> cases hasHardBlocker <;> cases hasWarning <;> cases blockOnWarnings <;> decide",
        "",
        "/-- Preflight disabled (`preflightEnabled = false`) ALWAYS allows when privacy partition is intact. -/",
        "theorem preflight_off_always_allows_when_privacy_ok",
        "    (skipRequested forceRequested hasValidReceipt hasHardBlocker hasWarning blockOnWarnings : Bool) :",
        "    evaluatePreflightGate true false skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.allow_preflight_off ∧",
        "    isAllowDecision (evaluatePreflightGate true false skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings) = true := by",
        "  rw [table_matches_model]",
        "  cases skipRequested <;> cases forceRequested <;>",
        "    cases hasValidReceipt <;> cases hasHardBlocker <;> cases hasWarning <;> cases blockOnWarnings <;> decide",
        "",
        "/-- Active hard blocker (`hasHardBlocker = true`) ALWAYS denies unless disabled, skipped, or unforced cached. -/",
        "theorem hard_blocker_denies_when_active",
        "    (forceRequested hasValidReceipt hasWarning blockOnWarnings : Bool) :",
        "    (hasValidReceipt = false ∨ forceRequested = true) →",
        "    evaluatePreflightGate true true false forceRequested",
        "      hasValidReceipt true hasWarning blockOnWarnings = PreflightDecision.deny_hard_blocker ∧",
        "    isAllowDecision (evaluatePreflightGate true true false forceRequested",
        "      hasValidReceipt true hasWarning blockOnWarnings) = false := by",
        "  rw [table_matches_model]",
        "  cases forceRequested <;> cases hasValidReceipt <;> cases hasWarning <;> cases blockOnWarnings <;> decide",
        "",
        "/-- Overnight warnings NEVER block when `blockOnWarnings = false` (and no privacy error or hard blocker). -/",
        "theorem overnight_warnings_never_block_when_block_on_warnings_false",
        "    (preflightEnabled skipRequested forceRequested hasValidReceipt hasWarning : Bool) :",
        "    isAllowDecision (evaluatePreflightGate true preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt false hasWarning false) = true := by",
        "  rw [table_matches_model]",
        "  cases preflightEnabled <;> cases skipRequested <;> cases forceRequested <;> cases hasValidReceipt <;> cases hasWarning <;> decide",
        "",
        "/-- Strict mode (`blockOnWarnings = true`) denies warnings when active and not cached. -/",
        "theorem strict_mode_denies_warnings",
        "    (forceRequested hasValidReceipt hasHardBlocker : Bool) :",
        "    (hasValidReceipt = false ∨ forceRequested = true) →",
        "    isAllowDecision (evaluatePreflightGate true true false forceRequested",
        "      hasValidReceipt hasHardBlocker true true) = false := by",
        "  rw [table_matches_model]",
        "  cases forceRequested <;> cases hasValidReceipt <;> cases hasHardBlocker <;> decide",
        "",
        "/-- Valid receipt caches (`allow_receipt_cached`) unless `forceRequested = true`. -/",
        "theorem valid_receipt_caches_unless_forced",
        "    (hasHardBlocker hasWarning blockOnWarnings : Bool) :",
        "    evaluatePreflightGate true true false false true hasHardBlocker hasWarning blockOnWarnings =",
        "      PreflightDecision.allow_receipt_cached ∧",
        "    isAllowDecision (evaluatePreflightGate true true false false true hasHardBlocker hasWarning blockOnWarnings) = true ∧",
        "    (hasHardBlocker = true →",
        "      isAllowDecision (evaluatePreflightGate true true false true true true hasWarning blockOnWarnings) = false) := by",
        "  rw [table_matches_model, table_matches_model]",
        "  cases hasHardBlocker <;> cases hasWarning <;> cases blockOnWarnings <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 8 `PreflightDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "     hasValidReceipt hasHardBlocker hasWarning blockOnWarnings : Bool) :",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.deny_privacy_partition_error ∨",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.allow_preflight_off ∨",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.allow_skipped ∨",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.allow_receipt_cached ∨",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.deny_hard_blocker ∨",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.deny_warning_strict ∨",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.allow_with_warnings ∨",
        "    evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "      hasValidReceipt hasHardBlocker hasWarning blockOnWarnings = PreflightDecision.allow_clean := by",
        "  cases evaluatePreflightGate privacyPartitionOk preflightEnabled skipRequested forceRequested",
        "    hasValidReceipt hasHardBlocker hasWarning blockOnWarnings <;> decide",
        "",
        "end CnsFormal.PreflightCoherenceGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_worktree_cow_seed_gate_matrix_lean() -> str:
    """Export live ``cns_worktree.evaluate_worktree_cow_seed_gate`` across all 256 finite states."""
    decisions = (
        "noop_disabled",
        "deny_untrusted_seed_config",
        "deny_active_git_op",
        "deny_unsafe_seed_path",
        "deny_symlink_escape",
        "deny_secret_or_env_path",
        "allow_cow_cloned",
        "allow_safe_copy_fallback",
        "deny_cow_unsupported_no_fallback",
    )
    arms: list[str] = []
    for opted in (False, True):
        for trusted in (False, True):
            for lex_safe in (False, True):
                for no_sym in (False, True):
                    for no_sec in (False, True):
                        for no_git in (False, True):
                            for cow_ok in (False, True):
                                for fb_ok in (False, True):
                                    res = cns_worktree.evaluate_worktree_cow_seed_gate(
                                        cow_opted_in=opted,
                                        repo_trusted_or_local_seed=trusted,
                                        paths_lexical_safe=lex_safe,
                                        no_symlink_escape=no_sym,
                                        no_secret_or_env_match=no_sec,
                                        no_active_git_op=no_git,
                                        cow_copy_succeeded=cow_ok,
                                        allow_safe_copy_fallback=fb_ok,
                                    )
                                    dec = str(res["decision"])
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected COW seed decision {dec!r}")
                                    expected_allow = dec.startswith("allow_")
                                    if bool(res["allow"]) != expected_allow:
                                        raise RuntimeError(f"Mismatched allow flag for {dec!r}: {res!r}")
                                    arms.append(
                                        f"  | {_lean_bool(opted)}, {_lean_bool(trusted)}, {_lean_bool(lex_safe)}, "
                                        f"{_lean_bool(no_sym)}, {_lean_bool(no_sec)}, {_lean_bool(no_git)}, "
                                        f"{_lean_bool(cow_ok)}, {_lean_bool(fb_ok)} => WorktreeCowSeedDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_worktree.py",
        "-/",
        "",
        "namespace CnsFormal.WorktreeCowSeedGateMatrix",
        "",
        "inductive WorktreeCowSeedDecision where",
        "  | noop_disabled",
        "  | deny_untrusted_seed_config",
        "  | deny_active_git_op",
        "  | deny_unsafe_seed_path",
        "  | deny_symlink_escape",
        "  | deny_secret_or_env_path",
        "  | allow_cow_cloned",
        "  | allow_safe_copy_fallback",
        "  | deny_cow_unsupported_no_fallback",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : WorktreeCowSeedDecision → Bool",
        "  | WorktreeCowSeedDecision.allow_cow_cloned => true",
        "  | WorktreeCowSeedDecision.allow_safe_copy_fallback => true",
        "  | _ => false",
        "",
        "/-- Pure 256-state finite model matching `cns_worktree.evaluate_worktree_cow_seed_gate`. -/",
        "def evalWorktreeCowSeedGateModel",
        "    (cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "     noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    WorktreeCowSeedDecision :=",
        "  if !cowOptedIn then WorktreeCowSeedDecision.noop_disabled",
        "  else if !repoTrustedOrLocalSeed then WorktreeCowSeedDecision.deny_untrusted_seed_config",
        "  else if !noActiveGitOp then WorktreeCowSeedDecision.deny_active_git_op",
        "  else if !pathsLexicalSafe then WorktreeCowSeedDecision.deny_unsafe_seed_path",
        "  else if !noSymlinkEscape then WorktreeCowSeedDecision.deny_symlink_escape",
        "  else if !noSecretOrEnvMatch then WorktreeCowSeedDecision.deny_secret_or_env_path",
        "  else if cowCopySucceeded then WorktreeCowSeedDecision.allow_cow_cloned",
        "  else if allowSafeCopyFallback then WorktreeCowSeedDecision.allow_safe_copy_fallback",
        "  else WorktreeCowSeedDecision.deny_cow_unsupported_no_fallback",
        "",
        "/-- 256-state Worktree COW Seed Gate exported directly from",
        "    `cns_worktree.evaluate_worktree_cow_seed_gate`. -/",
        "def evaluateWorktreeCowSeedGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → WorktreeCowSeedDecision",
        *arms,
        "",
        "/-- Exported 256-state Python table matches `evalWorktreeCowSeedGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "     noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback =",
        "    evalWorktreeCowSeedGateModel cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback := by",
        "  cases cowOptedIn <;> cases repoTrustedOrLocalSeed <;> cases pathsLexicalSafe <;> cases noSymlinkEscape <;>",
        "    cases noSecretOrEnvMatch <;> cases noActiveGitOp <;> cases cowCopySucceeded <;> cases allowSafeCopyFallback <;> rfl",
        "",
        "/-- Opt-out (`cowOptedIn = false`) NEVER allows seeding (`noop_disabled`). -/",
        "theorem disabled_never_allows",
        "    (repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "     noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    evaluateWorktreeCowSeedGate false repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.noop_disabled ∧",
        "    isAllowDecision (evaluateWorktreeCowSeedGate false repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback) = false := by",
        "  rw [table_matches_model]",
        "  cases repoTrustedOrLocalSeed <;> cases pathsLexicalSafe <;> cases noSymlinkEscape <;>",
        "    cases noSecretOrEnvMatch <;> cases noActiveGitOp <;> cases cowCopySucceeded <;> cases allowSafeCopyFallback <;> decide",
        "",
        "/-- Untrusted seed config (`repoTrustedOrLocalSeed = false`) ALWAYS denies. -/",
        "theorem untrusted_config_always_denies",
        "    (cowOptedIn pathsLexicalSafe noSymlinkEscape",
        "     noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    isAllowDecision (evaluateWorktreeCowSeedGate cowOptedIn false pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback) = false := by",
        "  rw [table_matches_model]",
        "  cases cowOptedIn <;> cases pathsLexicalSafe <;> cases noSymlinkEscape <;>",
        "    cases noSecretOrEnvMatch <;> cases noActiveGitOp <;> cases cowCopySucceeded <;> cases allowSafeCopyFallback <;> decide",
        "",
        "/-- Active Git operation (`noActiveGitOp = false`) ALWAYS denies. -/",
        "theorem active_git_op_always_denies",
        "    (cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "     noSecretOrEnvMatch cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    isAllowDecision (evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch false cowCopySucceeded allowSafeCopyFallback) = false := by",
        "  rw [table_matches_model]",
        "  cases cowOptedIn <;> cases repoTrustedOrLocalSeed <;> cases pathsLexicalSafe <;> cases noSymlinkEscape <;>",
        "    cases noSecretOrEnvMatch <;> cases cowCopySucceeded <;> cases allowSafeCopyFallback <;> decide",
        "",
        "/-- Lexically unsafe seed path (`pathsLexicalSafe = false`) ALWAYS denies. -/",
        "theorem unsafe_path_always_denies",
        "    (cowOptedIn repoTrustedOrLocalSeed noSymlinkEscape",
        "     noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    isAllowDecision (evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed false noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback) = false := by",
        "  rw [table_matches_model]",
        "  cases cowOptedIn <;> cases repoTrustedOrLocalSeed <;> cases noSymlinkEscape <;>",
        "    cases noSecretOrEnvMatch <;> cases noActiveGitOp <;> cases cowCopySucceeded <;> cases allowSafeCopyFallback <;> decide",
        "",
        "/-- Symlink escape (`noSymlinkEscape = false`) ALWAYS denies. -/",
        "theorem symlink_escape_always_denies",
        "    (cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe",
        "     noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    isAllowDecision (evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe false",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback) = false := by",
        "  rw [table_matches_model]",
        "  cases cowOptedIn <;> cases repoTrustedOrLocalSeed <;> cases pathsLexicalSafe <;>",
        "    cases noSecretOrEnvMatch <;> cases noActiveGitOp <;> cases cowCopySucceeded <;> cases allowSafeCopyFallback <;> decide",
        "",
        "/-- Secret or `.env*` path match (`noSecretOrEnvMatch = false`) ALWAYS denies. -/",
        "theorem secret_or_env_always_denies",
        "    (cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "     noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    isAllowDecision (evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      false noActiveGitOp cowCopySucceeded allowSafeCopyFallback) = false := by",
        "  rw [table_matches_model]",
        "  cases cowOptedIn <;> cases repoTrustedOrLocalSeed <;> cases pathsLexicalSafe <;> cases noSymlinkEscape <;>",
        "    cases noActiveGitOp <;> cases cowCopySucceeded <;> cases allowSafeCopyFallback <;> decide",
        "",
        "/-- Safe fallback copy is allowed when COW fails (`cowCopySucceeded = false`) and all safety checks hold. -/",
        "theorem fallback_copy_allows_when_cow_fails_and_safe :",
        "    evaluateWorktreeCowSeedGate true true true true true true false true = WorktreeCowSeedDecision.allow_safe_copy_fallback ∧",
        "    isAllowDecision (evaluateWorktreeCowSeedGate true true true true true true false true) = true ∧",
        "    evaluateWorktreeCowSeedGate true true true true true true false false = WorktreeCowSeedDecision.deny_cow_unsupported_no_fallback ∧",
        "    isAllowDecision (evaluateWorktreeCowSeedGate true true true true true true false false) = false := by",
        "  decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `WorktreeCowSeedDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "     noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback : Bool) :",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.noop_disabled ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.deny_untrusted_seed_config ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.deny_active_git_op ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.deny_unsafe_seed_path ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.deny_symlink_escape ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.deny_secret_or_env_path ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.allow_cow_cloned ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.allow_safe_copy_fallback ∨",
        "    evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "      noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback = WorktreeCowSeedDecision.deny_cow_unsupported_no_fallback := by",
        "  cases evaluateWorktreeCowSeedGate cowOptedIn repoTrustedOrLocalSeed pathsLexicalSafe noSymlinkEscape",
        "    noSecretOrEnvMatch noActiveGitOp cowCopySucceeded allowSafeCopyFallback <;> decide",
        "",
        "end CnsFormal.WorktreeCowSeedGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_stale_rerun_gate_matrix_lean() -> str:
    """Export live ``cns_proof.evaluate_stale_rerun_gate`` across all 256 finite states."""
    decisions = (
        "noop_rerun_disabled",
        "deny_non_cli_surface",
        "noop_already_fresh",
        "deny_untrusted_or_tampered_receipt",
        "deny_disallowed_command",
        "deny_budget_or_timeout_exceeded",
        "allow_repin_receipt",
        "deny_rerun_failed_no_repin",
    )
    arms: list[str] = []
    for rerun_in in (False, True):
        for cli_surf in (False, True):
            for stale in (False, True):
                for trusted in (False, True):
                    for allowlisted in (False, True):
                        for within_bud in (False, True):
                            for exit_zero in (False, True):
                                for holdout_ok in (False, True):
                                    res = cns_proof.evaluate_stale_rerun_gate(
                                        rerun_opted_in=rerun_in,
                                        is_cli_human_surface=cli_surf,
                                        card_is_stale=stale,
                                        repo_and_receipt_trusted=trusted,
                                        argv_allowlisted=allowlisted,
                                        within_budget_and_timeout=within_bud,
                                        command_exited_zero=exit_zero,
                                        holdout_gate_ok=holdout_ok,
                                    )
                                    dec = str(res["decision"])
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected stale rerun decision {dec!r}")
                                    expected_repin = dec == "allow_repin_receipt"
                                    if bool(res["allow_repin"]) != expected_repin:
                                        raise RuntimeError(f"Mismatched allow_repin flag for {dec!r}: {res!r}")
                                    arms.append(
                                        f"  | {_lean_bool(rerun_in)}, {_lean_bool(cli_surf)}, {_lean_bool(stale)}, "
                                        f"{_lean_bool(trusted)}, {_lean_bool(allowlisted)}, {_lean_bool(within_bud)}, "
                                        f"{_lean_bool(exit_zero)}, {_lean_bool(holdout_ok)} => StaleRerunDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_proof.py",
        "-/",
        "",
        "namespace CnsFormal.StaleRerunGateMatrix",
        "",
        "inductive StaleRerunDecision where",
        "  | noop_rerun_disabled",
        "  | deny_non_cli_surface",
        "  | noop_already_fresh",
        "  | deny_untrusted_or_tampered_receipt",
        "  | deny_disallowed_command",
        "  | deny_budget_or_timeout_exceeded",
        "  | allow_repin_receipt",
        "  | deny_rerun_failed_no_repin",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowRepin : StaleRerunDecision → Bool",
        "  | StaleRerunDecision.allow_repin_receipt => true",
        "  | _ => false",
        "",
        "/-- Pure 256-state finite model matching `cns_proof.evaluate_stale_rerun_gate`. -/",
        "def evalStaleRerunGateModel",
        "    (rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    StaleRerunDecision :=",
        "  if !rerunOptedIn then StaleRerunDecision.noop_rerun_disabled",
        "  else if !isCliHumanSurface then StaleRerunDecision.deny_non_cli_surface",
        "  else if !cardIsStale then StaleRerunDecision.noop_already_fresh",
        "  else if !repoAndReceiptTrusted then StaleRerunDecision.deny_untrusted_or_tampered_receipt",
        "  else if !argvAllowlisted then StaleRerunDecision.deny_disallowed_command",
        "  else if !withinBudgetAndTimeout then StaleRerunDecision.deny_budget_or_timeout_exceeded",
        "  else if commandExitedZero && holdoutGateOk then StaleRerunDecision.allow_repin_receipt",
        "  else StaleRerunDecision.deny_rerun_failed_no_repin",
        "",
        "/-- 256-state Stale Rerun Gate exported directly from",
        "    `cns_proof.evaluate_stale_rerun_gate`. -/",
        "def evaluateStaleRerunGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → StaleRerunDecision",
        *arms,
        "",
        "/-- Exported 256-state Python table matches `evalStaleRerunGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk =",
        "    evalStaleRerunGateModel rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk := by",
        "  cases rerunOptedIn <;> cases isCliHumanSurface <;> cases cardIsStale <;> cases repoAndReceiptTrusted <;>",
        "    cases argvAllowlisted <;> cases withinBudgetAndTimeout <;> cases commandExitedZero <;> cases holdoutGateOk <;> rfl",
        "",
        "/-- Opt-out (`rerunOptedIn = false`) NEVER repins (`noop_rerun_disabled`). -/",
        "theorem disabled_never_repins",
        "    (isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    evaluateStaleRerunGate false isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.noop_rerun_disabled ∧",
        "    isAllowRepin (evaluateStaleRerunGate false isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk) = false := by",
        "  rw [table_matches_model]",
        "  cases isCliHumanSurface <;> cases cardIsStale <;> cases repoAndReceiptTrusted <;>",
        "    cases argvAllowlisted <;> cases withinBudgetAndTimeout <;> cases commandExitedZero <;> cases holdoutGateOk <;> decide",
        "",
        "/-- Non-CLI surfaces (`isCliHumanSurface = false`) ALWAYS deny repinning. -/",
        "theorem non_cli_surface_always_denies",
        "    (rerunOptedIn cardIsStale repoAndReceiptTrusted",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    isAllowRepin (evaluateStaleRerunGate rerunOptedIn false cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk) = false := by",
        "  rw [table_matches_model]",
        "  cases rerunOptedIn <;> cases cardIsStale <;> cases repoAndReceiptTrusted <;>",
        "    cases argvAllowlisted <;> cases withinBudgetAndTimeout <;> cases commandExitedZero <;> cases holdoutGateOk <;> decide",
        "",
        "/-- Fresh cards (`cardIsStale = false`) NEVER repin. -/",
        "theorem fresh_card_never_repins",
        "    (rerunOptedIn isCliHumanSurface repoAndReceiptTrusted",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    isAllowRepin (evaluateStaleRerunGate rerunOptedIn isCliHumanSurface false repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk) = false := by",
        "  rw [table_matches_model]",
        "  cases rerunOptedIn <;> cases isCliHumanSurface <;> cases repoAndReceiptTrusted <;>",
        "    cases argvAllowlisted <;> cases withinBudgetAndTimeout <;> cases commandExitedZero <;> cases holdoutGateOk <;> decide",
        "",
        "/-- Untrusted or tampered receipts (`repoAndReceiptTrusted = false`) ALWAYS deny. -/",
        "theorem untrusted_receipt_always_denies",
        "    (rerunOptedIn isCliHumanSurface cardIsStale",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    isAllowRepin (evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale false",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk) = false := by",
        "  rw [table_matches_model]",
        "  cases rerunOptedIn <;> cases isCliHumanSurface <;> cases cardIsStale <;>",
        "    cases argvAllowlisted <;> cases withinBudgetAndTimeout <;> cases commandExitedZero <;> cases holdoutGateOk <;> decide",
        "",
        "/-- Non-allowlisted argv (`argvAllowlisted = false`) ALWAYS denies. -/",
        "theorem disallowed_argv_always_denies",
        "    (rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "     withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    isAllowRepin (evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      false withinBudgetAndTimeout commandExitedZero holdoutGateOk) = false := by",
        "  rw [table_matches_model]",
        "  cases rerunOptedIn <;> cases isCliHumanSurface <;> cases cardIsStale <;> cases repoAndReceiptTrusted <;>",
        "    cases withinBudgetAndTimeout <;> cases commandExitedZero <;> cases holdoutGateOk <;> decide",
        "",
        "/-- Exceeded budget or timeout (`withinBudgetAndTimeout = false`) ALWAYS denies. -/",
        "theorem budget_exceeded_always_denies",
        "    (rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "     argvAllowlisted commandExitedZero holdoutGateOk : Bool) :",
        "    isAllowRepin (evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted false commandExitedZero holdoutGateOk) = false := by",
        "  rw [table_matches_model]",
        "  cases rerunOptedIn <;> cases isCliHumanSurface <;> cases cardIsStale <;> cases repoAndReceiptTrusted <;>",
        "    cases argvAllowlisted <;> cases commandExitedZero <;> cases holdoutGateOk <;> decide",
        "",
        "/-- Receipt repin holds iff ALL preconditions hold AND `commandExitedZero = true ∧ holdoutGateOk = true`. -/",
        "theorem repin_requires_exit_zero_and_holdout_ok",
        "    (rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    (evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.allow_repin_receipt ↔",
        "    (rerunOptedIn = true ∧ isCliHumanSurface = true ∧ cardIsStale = true ∧ repoAndReceiptTrusted = true ∧",
        "     argvAllowlisted = true ∧ withinBudgetAndTimeout = true ∧ commandExitedZero = true ∧ holdoutGateOk = true)) := by",
        "  rw [table_matches_model]",
        "  cases rerunOptedIn <;> cases isCliHumanSurface <;> cases cardIsStale <;> cases repoAndReceiptTrusted <;>",
        "    cases argvAllowlisted <;> cases withinBudgetAndTimeout <;> cases commandExitedZero <;> cases holdoutGateOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 8 `StaleRerunDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "     argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk : Bool) :",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.noop_rerun_disabled ∨",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.deny_non_cli_surface ∨",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.noop_already_fresh ∨",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.deny_untrusted_or_tampered_receipt ∨",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.deny_disallowed_command ∨",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.deny_budget_or_timeout_exceeded ∨",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.allow_repin_receipt ∨",
        "    evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "      argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk = StaleRerunDecision.deny_rerun_failed_no_repin := by",
        "  cases evaluateStaleRerunGate rerunOptedIn isCliHumanSurface cardIsStale repoAndReceiptTrusted",
        "    argvAllowlisted withinBudgetAndTimeout commandExitedZero holdoutGateOk <;> decide",
        "",
        "end CnsFormal.StaleRerunGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_devcontainer_qa_gate_matrix_lean() -> str:
    """Export live ``cns_sandbox.evaluate_devcontainer_qa_gate`` across all 256 finite states."""
    decisions = cns_sandbox.DEVCONTAINER_QA_GATE_DECISIONS
    arms: list[str] = []
    for no_priv in (False, True):
        for no_sock in (False, True):
            for non_root in (False, True):
                for loop_only in (False, True):
                    for env_ok in (False, True):
                        for caps_ok in (False, True):
                            for lc_ok in (False, True):
                                for rt_ok in (False, True):
                                    res = cns_sandbox.evaluate_devcontainer_qa_gate(
                                        no_privileged_or_caps=no_priv,
                                        no_socket_or_host_mounts=no_sock,
                                        non_root_uid_enforced=non_root,
                                        loopback_ports_only=loop_only,
                                        env_and_secrets_scrubbed=env_ok,
                                        resource_caps_and_cleanup_valid=caps_ok,
                                        lifecycle_cmds_safe_or_trusted=lc_ok,
                                        runtime_available=rt_ok,
                                    )
                                    dec = str(res["decision"])
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected devcontainer QA decision {dec!r}")
                                    expected_allow = dec == "allow_ephemeral_qa_run"
                                    if bool(res["allow"]) != expected_allow:
                                        raise RuntimeError(f"Mismatched allow flag for {dec!r}: {res!r}")
                                    arms.append(
                                        f"  | {_lean_bool(no_priv)}, {_lean_bool(no_sock)}, {_lean_bool(non_root)}, "
                                        f"{_lean_bool(loop_only)}, {_lean_bool(env_ok)}, {_lean_bool(caps_ok)}, "
                                        f"{_lean_bool(lc_ok)}, {_lean_bool(rt_ok)} => DevcontainerQaDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_sandbox.py",
        "-/",
        "",
        "namespace CnsFormal.DevcontainerQaGateMatrix",
        "",
        "inductive DevcontainerQaDecision where",
        "  | allow_ephemeral_qa_run",
        "  | deny_privileged_or_unsafe_caps",
        "  | deny_socket_or_host_mount",
        "  | deny_root_container_user",
        "  | deny_non_loopback_port_bind",
        "  | deny_secret_env_leak",
        "  | deny_missing_resource_caps_or_cleanup",
        "  | deny_untrusted_lifecycle_command",
        "  | deny_runtime_unavailable",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : DevcontainerQaDecision → Bool",
        "  | DevcontainerQaDecision.allow_ephemeral_qa_run => true",
        "  | _ => false",
        "",
        "/-- Pure 256-state finite model matching `cns_sandbox.evaluate_devcontainer_qa_gate`. -/",
        "def evalDevcontainerQaGateModel",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    DevcontainerQaDecision :=",
        "  if !noPrivilegedOrCaps then DevcontainerQaDecision.deny_privileged_or_unsafe_caps",
        "  else if !noSocketOrHostMounts then DevcontainerQaDecision.deny_socket_or_host_mount",
        "  else if !nonRootUidEnforced then DevcontainerQaDecision.deny_root_container_user",
        "  else if !loopbackPortsOnly then DevcontainerQaDecision.deny_non_loopback_port_bind",
        "  else if !envAndSecretsScrubbed then DevcontainerQaDecision.deny_secret_env_leak",
        "  else if !resourceCapsAndCleanupValid then DevcontainerQaDecision.deny_missing_resource_caps_or_cleanup",
        "  else if !lifecycleCmdsSafeOrTrusted then DevcontainerQaDecision.deny_untrusted_lifecycle_command",
        "  else if !runtimeAvailable then DevcontainerQaDecision.deny_runtime_unavailable",
        "  else DevcontainerQaDecision.allow_ephemeral_qa_run",
        "",
        "/-- 256-state Devcontainer QA Gate exported directly from",
        "    `cns_sandbox.evaluate_devcontainer_qa_gate`. -/",
        "def evaluateDevcontainerQaGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → DevcontainerQaDecision",
        *arms,
        "",
        "/-- Exported 256-state Python table matches `evalDevcontainerQaGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable =",
        "    evalDevcontainerQaGateModel noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable := by",
        "  cases noPrivilegedOrCaps <;> cases noSocketOrHostMounts <;> cases nonRootUidEnforced <;> cases loopbackPortsOnly <;>",
        "    cases envAndSecretsScrubbed <;> cases resourceCapsAndCleanupValid <;> cases lifecycleCmdsSafeOrTrusted <;> cases runtimeAvailable <;> rfl",
        "",
        "/-- Privileged containers or unsafe caps (`noPrivilegedOrCaps = false`) ALWAYS deny with",
        "    `deny_privileged_or_unsafe_caps`, even when runtime is down (`runtimeAvailable = false`). -/",
        "theorem privileged_always_denies_even_if_runtime_down",
        "    (noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    evaluateDevcontainerQaGate false noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable =",
        "      DevcontainerQaDecision.deny_privileged_or_unsafe_caps ∧",
        "    isAllowDecision (evaluateDevcontainerQaGate false noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable) = false := by",
        "  rw [table_matches_model]",
        "  cases noSocketOrHostMounts <;> cases nonRootUidEnforced <;> cases loopbackPortsOnly <;>",
        "    cases envAndSecretsScrubbed <;> cases resourceCapsAndCleanupValid <;> cases lifecycleCmdsSafeOrTrusted <;> cases runtimeAvailable <;> decide",
        "",
        "/-- Socket or sensitive host mounts (`noSocketOrHostMounts = false`) ALWAYS deny. -/",
        "theorem socket_mount_always_denies",
        "    (noPrivilegedOrCaps nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    isAllowDecision (evaluateDevcontainerQaGate noPrivilegedOrCaps false nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable) = false := by",
        "  rw [table_matches_model]",
        "  cases noPrivilegedOrCaps <;> cases nonRootUidEnforced <;> cases loopbackPortsOnly <;>",
        "    cases envAndSecretsScrubbed <;> cases resourceCapsAndCleanupValid <;> cases lifecycleCmdsSafeOrTrusted <;> cases runtimeAvailable <;> decide",
        "",
        "/-- Root container user (`nonRootUidEnforced = false`) ALWAYS denies. -/",
        "theorem root_user_always_denies",
        "    (noPrivilegedOrCaps noSocketOrHostMounts loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    isAllowDecision (evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts false loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable) = false := by",
        "  rw [table_matches_model]",
        "  cases noPrivilegedOrCaps <;> cases noSocketOrHostMounts <;> cases loopbackPortsOnly <;>",
        "    cases envAndSecretsScrubbed <;> cases resourceCapsAndCleanupValid <;> cases lifecycleCmdsSafeOrTrusted <;> cases runtimeAvailable <;> decide",
        "",
        "/-- Non-loopback port binding (`loopbackPortsOnly = false`) ALWAYS denies. -/",
        "theorem non_loopback_port_always_denies",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    isAllowDecision (evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced false",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable) = false := by",
        "  rw [table_matches_model]",
        "  cases noPrivilegedOrCaps <;> cases noSocketOrHostMounts <;> cases nonRootUidEnforced <;>",
        "    cases envAndSecretsScrubbed <;> cases resourceCapsAndCleanupValid <;> cases lifecycleCmdsSafeOrTrusted <;> cases runtimeAvailable <;> decide",
        "",
        "/-- Secret or socket env leak (`envAndSecretsScrubbed = false`) ALWAYS denies. -/",
        "theorem secret_env_leak_always_denies",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    isAllowDecision (evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      false resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable) = false := by",
        "  rw [table_matches_model]",
        "  cases noPrivilegedOrCaps <;> cases noSocketOrHostMounts <;> cases nonRootUidEnforced <;> cases loopbackPortsOnly <;>",
        "    cases resourceCapsAndCleanupValid <;> cases lifecycleCmdsSafeOrTrusted <;> cases runtimeAvailable <;> decide",
        "",
        "/-- Missing resource caps or cleanup metadata (`resourceCapsAndCleanupValid = false`) ALWAYS denies. -/",
        "theorem missing_caps_or_cleanup_always_denies",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    isAllowDecision (evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed false lifecycleCmdsSafeOrTrusted runtimeAvailable) = false := by",
        "  rw [table_matches_model]",
        "  cases noPrivilegedOrCaps <;> cases noSocketOrHostMounts <;> cases nonRootUidEnforced <;> cases loopbackPortsOnly <;>",
        "    cases envAndSecretsScrubbed <;> cases lifecycleCmdsSafeOrTrusted <;> cases runtimeAvailable <;> decide",
        "",
        "/-- Untrusted or host lifecycle hooks (`lifecycleCmdsSafeOrTrusted = false`) ALWAYS deny. -/",
        "theorem untrusted_lifecycle_always_denies",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid runtimeAvailable : Bool) :",
        "    isAllowDecision (evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid false runtimeAvailable) = false := by",
        "  rw [table_matches_model]",
        "  cases noPrivilegedOrCaps <;> cases noSocketOrHostMounts <;> cases nonRootUidEnforced <;> cases loopbackPortsOnly <;>",
        "    cases envAndSecretsScrubbed <;> cases resourceCapsAndCleanupValid <;> cases runtimeAvailable <;> decide",
        "",
        "/-- Unavailable container runtime (`runtimeAvailable = false`) ALWAYS denies. -/",
        "theorem runtime_unavailable_denies",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted : Bool) :",
        "    isAllowDecision (evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted false) = false := by",
        "  rw [table_matches_model]",
        "  cases noPrivilegedOrCaps <;> cases noSocketOrHostMounts <;> cases nonRootUidEnforced <;> cases loopbackPortsOnly <;>",
        "    cases envAndSecretsScrubbed <;> cases resourceCapsAndCleanupValid <;> cases lifecycleCmdsSafeOrTrusted <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `DevcontainerQaDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "     envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable : Bool) :",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.allow_ephemeral_qa_run ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_privileged_or_unsafe_caps ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_socket_or_host_mount ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_root_container_user ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_non_loopback_port_bind ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_secret_env_leak ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_missing_resource_caps_or_cleanup ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_untrusted_lifecycle_command ∨",
        "    evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "      envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable = DevcontainerQaDecision.deny_runtime_unavailable := by",
        "  cases evaluateDevcontainerQaGate noPrivilegedOrCaps noSocketOrHostMounts nonRootUidEnforced loopbackPortsOnly",
        "    envAndSecretsScrubbed resourceCapsAndCleanupValid lifecycleCmdsSafeOrTrusted runtimeAvailable <;> decide",
        "",
        "end CnsFormal.DevcontainerQaGateMatrix",
        "",
    ]
    return "\n".join(lines)


def render_upstream_drift_gate_matrix_lean() -> str:
    """Export live ``cns_upstream.evaluate_upstream_drift_gate`` across all 256 finite states."""
    decisions = cns_upstream.UPSTREAM_DRIFT_GATE_DECISIONS
    arms: list[str] = []
    for opt_in in (False, True):
        for url_ok in (False, True):
            for adap_ok in (False, True):
                for drift in (False, True):
                    for not_dup in (False, True):
                        for card_req in (False, True):
                            for auto_rem in (False, True):
                                for rem_ok in (False, True):
                                    dec = cns_upstream.evaluate_upstream_drift_gate(
                                        opt_in,
                                        url_ok,
                                        adap_ok,
                                        drift,
                                        not_dup,
                                        card_req,
                                        auto_rem,
                                        rem_ok,
                                    )
                                    if dec not in decisions:
                                        raise RuntimeError(f"Unexpected upstream drift gate decision {dec!r}")
                                    arms.append(
                                        f"  | {_lean_bool(opt_in)}, {_lean_bool(url_ok)}, {_lean_bool(adap_ok)}, "
                                        f"{_lean_bool(drift)}, {_lean_bool(not_dup)}, {_lean_bool(card_req)}, "
                                        f"{_lean_bool(auto_rem)}, {_lean_bool(rem_ok)} => UpstreamDriftDecision.{dec}"
                                    )

    lines: list[str] = [
        "/-",
        "  AUTO-GENERATED by scripts/export_cns_tables_to_lean.py -- DO NOT EDIT MANUALLY.",
        "  Source: framework/cns_upstream.py",
        "-/",
        "",
        "namespace CnsFormal.UpstreamDriftGateMatrix",
        "",
        "inductive UpstreamDriftDecision where",
        "  | noop_opt_in_disabled",
        "  | deny_ssrf_or_unsafe_url",
        "  | deny_core_boundary_violation",
        "  | suppress_patch_noise",
        "  | suppress_duplicate_card",
        "  | allow_report_dry_run",
        "  | allow_card_only",
        "  | hold_remediation_gate",
        "  | allow_isolated_draft_pr",
        "  deriving DecidableEq, Repr, BEq",
        "",
        "def isAllowDecision : UpstreamDriftDecision → Bool",
        "  | UpstreamDriftDecision.allow_report_dry_run => true",
        "  | UpstreamDriftDecision.allow_card_only => true",
        "  | UpstreamDriftDecision.allow_isolated_draft_pr => true",
        "  | _ => false",
        "",
        "def isMutationDecision : UpstreamDriftDecision → Bool",
        "  | UpstreamDriftDecision.allow_card_only => true",
        "  | UpstreamDriftDecision.allow_isolated_draft_pr => true",
        "  | _ => false",
        "",
        "/-- Pure 256-state finite model matching `cns_upstream.evaluate_upstream_drift_gate`. -/",
        "def evalUpstreamDriftGateModel",
        "    (optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    UpstreamDriftDecision :=",
        "  if !optInEnabled then UpstreamDriftDecision.noop_opt_in_disabled",
        "  else if !urlSsrfSafe then UpstreamDriftDecision.deny_ssrf_or_unsafe_url",
        "  else if !adaptersBoundarySafe then UpstreamDriftDecision.deny_core_boundary_violation",
        "  else if !actionableDrift then UpstreamDriftDecision.suppress_patch_noise",
        "  else if !notAlreadyHandled then UpstreamDriftDecision.suppress_duplicate_card",
        "  else if !cardWriteRequested then UpstreamDriftDecision.allow_report_dry_run",
        "  else if !autoRemediationOptedIn then UpstreamDriftDecision.allow_card_only",
        "  else if !remediationSafetyGatesOk then UpstreamDriftDecision.hold_remediation_gate",
        "  else UpstreamDriftDecision.allow_isolated_draft_pr",
        "",
        "/-- 256-state Upstream Drift Radar Gate exported directly from",
        "    `cns_upstream.evaluate_upstream_drift_gate`. -/",
        "def evaluateUpstreamDriftGate :",
        "    Bool → Bool → Bool → Bool → Bool → Bool → Bool → Bool → UpstreamDriftDecision",
        *arms,
        "",
        "/-- Exported 256-state Python table matches `evalUpstreamDriftGateModel` everywhere. -/",
        "theorem table_matches_model",
        "    (optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "    evalUpstreamDriftGateModel optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk := by",
        "  cases optInEnabled <;> cases urlSsrfSafe <;> cases adaptersBoundarySafe <;> cases actionableDrift <;>",
        "    cases notAlreadyHandled <;> cases cardWriteRequested <;> cases autoRemediationOptedIn <;>",
        "    cases remediationSafetyGatesOk <;> rfl",
        "",
        "/-- Opt-in disabled (`optInEnabled = false`) ALWAYS yields `noop_opt_in_disabled` with zero mutation. -/",
        "theorem opt_in_disabled_always_noop",
        "    (urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    evaluateUpstreamDriftGate false urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.noop_opt_in_disabled ∧",
        "    isAllowDecision (evaluateUpstreamDriftGate false urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk) = false := by",
        "  rw [table_matches_model]",
        "  cases urlSsrfSafe <;> cases adaptersBoundarySafe <;> cases actionableDrift <;>",
        "    cases notAlreadyHandled <;> cases cardWriteRequested <;> cases autoRemediationOptedIn <;>",
        "    cases remediationSafetyGatesOk <;> decide",
        "",
        "/-- Unsafe or SSRF-blocked URL (`urlSsrfSafe = false`) NEVER allows reporting, carding, or PRs. -/",
        "theorem unsafe_url_never_allows",
        "    (optInEnabled adaptersBoundarySafe actionableDrift",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    isAllowDecision (evaluateUpstreamDriftGate optInEnabled false adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk) = false := by",
        "  rw [table_matches_model]",
        "  cases optInEnabled <;> cases adaptersBoundarySafe <;> cases actionableDrift <;>",
        "    cases notAlreadyHandled <;> cases cardWriteRequested <;> cases autoRemediationOptedIn <;>",
        "    cases remediationSafetyGatesOk <;> decide",
        "",
        "/-- Core-boundary or adapter-containment violation (`adaptersBoundarySafe = false`) NEVER allows. -/",
        "theorem core_boundary_violation_never_allows",
        "    (optInEnabled urlSsrfSafe actionableDrift",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    isAllowDecision (evaluateUpstreamDriftGate optInEnabled urlSsrfSafe false actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk) = false := by",
        "  rw [table_matches_model]",
        "  cases optInEnabled <;> cases urlSsrfSafe <;> cases actionableDrift <;>",
        "    cases notAlreadyHandled <;> cases cardWriteRequested <;> cases autoRemediationOptedIn <;>",
        "    cases remediationSafetyGatesOk <;> decide",
        "",
        "/-- Non-actionable patch noise (`actionableDrift = false`) NEVER creates a card or Draft PR. -/",
        "theorem patch_noise_never_creates_card_or_pr",
        "    (optInEnabled urlSsrfSafe adaptersBoundarySafe",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    isMutationDecision (evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe false",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk) = false := by",
        "  rw [table_matches_model]",
        "  cases optInEnabled <;> cases urlSsrfSafe <;> cases adaptersBoundarySafe <;>",
        "    cases notAlreadyHandled <;> cases cardWriteRequested <;> cases autoRemediationOptedIn <;>",
        "    cases remediationSafetyGatesOk <;> decide",
        "",
        "/-- Duplicate or already-handled drift (`notAlreadyHandled = false`) NEVER creates a card or Draft PR. -/",
        "theorem duplicate_drift_never_creates_card_or_pr",
        "    (optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "     cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    isMutationDecision (evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      false cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk) = false := by",
        "  rw [table_matches_model]",
        "  cases optInEnabled <;> cases urlSsrfSafe <;> cases adaptersBoundarySafe <;> cases actionableDrift <;>",
        "    cases cardWriteRequested <;> cases autoRemediationOptedIn <;> cases remediationSafetyGatesOk <;> decide",
        "",
        "/-- Dry-run (`cardWriteRequested = false`) NEVER mutates cards or creates Draft PRs. -/",
        "theorem dry_run_never_mutates",
        "    (optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "     notAlreadyHandled autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    isMutationDecision (evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled false autoRemediationOptedIn remediationSafetyGatesOk) = false := by",
        "  rw [table_matches_model]",
        "  cases optInEnabled <;> cases urlSsrfSafe <;> cases adaptersBoundarySafe <;> cases actionableDrift <;>",
        "    cases notAlreadyHandled <;> cases autoRemediationOptedIn <;> cases remediationSafetyGatesOk <;> decide",
        "",
        "/-- Isolated Draft PR remediation is allowed iff all 8 safety gates hold. -/",
        "theorem isolated_draft_pr_iff_all_eight_gates",
        "    (optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.allow_isolated_draft_pr ↔",
        "    (optInEnabled = true ∧ urlSsrfSafe = true ∧ adaptersBoundarySafe = true ∧",
        "     actionableDrift = true ∧ notAlreadyHandled = true ∧ cardWriteRequested = true ∧",
        "     autoRemediationOptedIn = true ∧ remediationSafetyGatesOk = true) := by",
        "  rw [table_matches_model]",
        "  cases optInEnabled <;> cases urlSsrfSafe <;> cases adaptersBoundarySafe <;> cases actionableDrift <;>",
        "    cases notAlreadyHandled <;> cases cardWriteRequested <;> cases autoRemediationOptedIn <;>",
        "    cases remediationSafetyGatesOk <;> decide",
        "",
        "/-- Exhaustive coverage: every state maps to one of the 9 `UpstreamDriftDecision` constructors. -/",
        "theorem gate_exhaustive_coverage",
        "    (optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "     notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk : Bool) :",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.noop_opt_in_disabled ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.deny_ssrf_or_unsafe_url ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.deny_core_boundary_violation ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.suppress_patch_noise ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.suppress_duplicate_card ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.allow_report_dry_run ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.allow_card_only ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.hold_remediation_gate ∨",
        "    evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "      notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk =",
        "      UpstreamDriftDecision.allow_isolated_draft_pr := by",
        "  cases evaluateUpstreamDriftGate optInEnabled urlSsrfSafe adaptersBoundarySafe actionableDrift",
        "    notAlreadyHandled cardWriteRequested autoRemediationOptedIn remediationSafetyGatesOk <;> decide",
        "",
        "end CnsFormal.UpstreamDriftGateMatrix",
        "",
    ]
    return "\n".join(lines)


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
        description="Export live SwarmCNS finite decision tables to Lean 4 proof modules."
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
    print(f"OK: Lean 4 tables in {out_dir} match live SwarmCNS Python functions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
