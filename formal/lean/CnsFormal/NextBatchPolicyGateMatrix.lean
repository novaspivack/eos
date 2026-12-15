/-
  Formal finite decision matrix for SwarmCNS v2.3.2 Next-Batch Triage & Autopilot Policy Gate.
  Mirrors `framework/cns_backlog.py::classify_next_batch_tier` across all 512 finite states
  (8 categories x 2^6 booleans) with pure `decide` proofs.
-/

namespace CnsFormal.NextBatchPolicyGateMatrix

inductive NextBatchCategory where
  | quarantinedIntake
  | fastFiled
  | openFollowon
  | closeoutCandidate
  | draftOrBlocked
  | readyQuickWin
  | plannedEpic
  | unknown
  deriving DecidableEq, Repr, BEq

inductive NextBatchTier where
  | filteredPrivate
  | tier1AutoSafe
  | tier2PolicyBounded
  | tier3HumanApproval
  deriving DecidableEq, Repr, BEq

inductive NextBatchAutoAction where
  | exclude
  | autoExecute
  | suggest
  | escalateHuman
  deriving DecidableEq, Repr, BEq

structure NextBatchPolicyDecision where
  allowed : Bool
  tier : NextBatchTier
  autoAction : NextBatchAutoAction
  deriving DecidableEq, Repr, BEq

/-- Pure 512-state finite decision gate matching `cns_backlog.classify_next_batch_tier`. -/
def evaluateNextBatchPolicyGate
    (category : NextBatchCategory)
    (isQuarantined isPrivate excludePrivate hasDecisionGate
     autopilotEnabled autopilotTier2Allowed : Bool) : NextBatchPolicyDecision :=
  if excludePrivate && isPrivate then
    { allowed := false, tier := .filteredPrivate, autoAction := .exclude }
  else if isQuarantined then
    { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }
  else if hasDecisionGate then
    { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }
  else match category with
  | .quarantinedIntake =>
      { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }
  | .draftOrBlocked =>
      { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }
  | .plannedEpic =>
      { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }
  | .unknown =>
      { allowed := true, tier := .tier3HumanApproval, autoAction := .escalateHuman }
  | .closeoutCandidate =>
      { allowed := true
      , tier := .tier1AutoSafe
      , autoAction := if autopilotEnabled then .autoExecute else .suggest }
  | .readyQuickWin =>
      if autopilotEnabled && autopilotTier2Allowed then
        { allowed := true, tier := .tier2PolicyBounded, autoAction := .autoExecute }
      else
        { allowed := true, tier := .tier3HumanApproval, autoAction := .suggest }
  | .openFollowon =>
      if autopilotEnabled && autopilotTier2Allowed then
        { allowed := true, tier := .tier2PolicyBounded, autoAction := .autoExecute }
      else
        { allowed := true, tier := .tier3HumanApproval, autoAction := .suggest }
  | .fastFiled =>
      if autopilotEnabled && autopilotTier2Allowed then
        { allowed := true, tier := .tier2PolicyBounded, autoAction := .autoExecute }
      else
        { allowed := true, tier := .tier3HumanApproval, autoAction := .suggest }

/-- Privacy filter (`excludePrivate = true ∧ isPrivate = true`) ALWAYS denies and excludes. -/
theorem privacy_filter_always_excludes
    (category : NextBatchCategory)
    (isQuarantined hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :
    (evaluateNextBatchPolicyGate category isQuarantined true true hasDecisionGate autopilotEnabled autopilotTier2Allowed).allowed = false ∧
    (evaluateNextBatchPolicyGate category isQuarantined true true hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .filteredPrivate ∧
    (evaluateNextBatchPolicyGate category isQuarantined true true hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .exclude := by
  cases category <;> cases isQuarantined <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide

/-- Quarantined flag (`isQuarantined = true`) NEVER auto-executes, and ALWAYS requires human approval when not privacy-excluded. -/
theorem quarantined_flag_never_auto_executes
    (category : NextBatchCategory)
    (isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :
    (evaluateNextBatchPolicyGate category true isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute ∧
    ((excludePrivate && isPrivate) = false →
      (evaluateNextBatchPolicyGate category true isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier3HumanApproval ∧
      (evaluateNextBatchPolicyGate category true isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .escalateHuman) := by
  cases category <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide

/-- Quarantined intake category (`category = .quarantinedIntake`) NEVER auto-executes, and ALWAYS requires human approval when not privacy-excluded. -/
theorem quarantined_category_never_auto_executes
    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :
    (evaluateNextBatchPolicyGate .quarantinedIntake isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute ∧
    ((excludePrivate && isPrivate) = false →
      (evaluateNextBatchPolicyGate .quarantinedIntake isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier3HumanApproval ∧
      (evaluateNextBatchPolicyGate .quarantinedIntake isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .escalateHuman) := by
  cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide

/-- Decision-gated items (`hasDecisionGate = true`) NEVER auto-execute. -/
theorem decision_gate_never_auto_executes
    (category : NextBatchCategory)
    (isQuarantined isPrivate excludePrivate autopilotEnabled autopilotTier2Allowed : Bool) :
    (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate true autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute := by
  cases category <;> cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide

/-- When `autopilotEnabled = false` (interactive mode), NO item ever auto-executes. -/
theorem interactive_mode_never_auto_executes
    (category : NextBatchCategory)
    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotTier2Allowed : Bool) :
    (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate false autopilotTier2Allowed).autoAction ≠ .autoExecute := by
  cases category <;> cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotTier2Allowed <;> decide

/-- Non-quarantined, non-gated `closeoutCandidate` with `autopilotEnabled = true` and not privacy-excluded is `tier1AutoSafe` and `autoExecute`. -/
theorem closeout_candidate_autopilot_tier1_auto_safe
    (isPrivate excludePrivate autopilotTier2Allowed : Bool) :
    (excludePrivate && isPrivate) = false →
    (evaluateNextBatchPolicyGate .closeoutCandidate false isPrivate excludePrivate false true autopilotTier2Allowed).allowed = true ∧
    (evaluateNextBatchPolicyGate .closeoutCandidate false isPrivate excludePrivate false true autopilotTier2Allowed).tier = .tier1AutoSafe ∧
    (evaluateNextBatchPolicyGate .closeoutCandidate false isPrivate excludePrivate false true autopilotTier2Allowed).autoAction = .autoExecute := by
  cases isPrivate <;> cases excludePrivate <;> cases autopilotTier2Allowed <;> decide

/-- Tier-2 policy-bounded categories NEVER auto-execute when `autopilotTier2Allowed = false`. -/
theorem tier2_policy_false_blocks_auto_execute
    (category : NextBatchCategory)
    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled : Bool) :
    (category = .readyQuickWin ∨ category = .openFollowon ∨ category = .fastFiled) →
    (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled false).autoAction ≠ .autoExecute := by
  cases category <;> cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> decide

/-- Unknown categories fail closed and NEVER auto-execute. -/
theorem unknown_category_fail_closed
    (isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed : Bool) :
    (evaluateNextBatchPolicyGate .unknown isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction ≠ .autoExecute := by
  cases isQuarantined <;> cases isPrivate <;> cases excludePrivate <;> cases hasDecisionGate <;> cases autopilotEnabled <;> cases autopilotTier2Allowed <;> decide

/-- Exhaustive coverage: every finite state maps to one of the 4 `NextBatchTier` and 4 `NextBatchAutoAction` constructors. -/
theorem gate_exhaustive_coverage
    (category : NextBatchCategory)
    (isQuarantined isPrivate excludePrivate hasDecisionGate
     autopilotEnabled autopilotTier2Allowed : Bool) :
    ((evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .filteredPrivate ∨
     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier1AutoSafe ∨
     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier2PolicyBounded ∨
     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier = .tier3HumanApproval) ∧
    ((evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .exclude ∨
     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .autoExecute ∨
     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .suggest ∨
     (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction = .escalateHuman) := by
  cases (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).tier <;>
  cases (evaluateNextBatchPolicyGate category isQuarantined isPrivate excludePrivate hasDecisionGate autopilotEnabled autopilotTier2Allowed).autoAction <;>
  decide

end CnsFormal.NextBatchPolicyGateMatrix
