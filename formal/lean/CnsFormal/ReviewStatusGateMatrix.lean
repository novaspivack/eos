/-
  ReviewStatusGateMatrix — Formal Finite State Gate for SwarmCNS v2.3.2
  Source: framework/cns_review.py, framework/cns_recall.py
  All theorems proved mechanically by `decide` with zero unproved gaps.
-/

namespace CnsFormal.ReviewStatusGateMatrix

inductive ReviewStatus where
  | draft
  | reviewed
  | unreviewed
  deriving DecidableEq, Repr, BEq

inductive ReviewAction where
  | markReviewed
  | editContent
  | markDraft
  | unknownAction
  deriving DecidableEq, Repr, BEq

inductive ReviewTransitionReason where
  | empty_reviewer
  | self_review_denied
  | reviewed_ok
  | post_edit_drift_demoted
  | no_drift_demotion
  | marked_draft
  | unknown_action
  deriving DecidableEq, Repr, BEq

structure ReviewTransitionResult where
  allowed : Bool
  nextStatus : ReviewStatus
  driftDemoted : Bool
  reason : ReviewTransitionReason
  deriving DecidableEq, Repr, BEq

/-- Finite 192-state model of `cns_review.evaluate_review_transition`. -/
def evalReviewTransitionModel
    (currentStatus : ReviewStatus)
    (action : ReviewAction)
    (actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :
    ReviewTransitionResult :=
  match action with
  | ReviewAction.markReviewed =>
    if !actorNonEmpty then
      { allowed := false
      , nextStatus := currentStatus
      , driftDemoted := false
      , reason := ReviewTransitionReason.empty_reviewer }
    else if !actorIsOwner && sameActorAsAuthor then
      { allowed := false
      , nextStatus := currentStatus
      , driftDemoted := false
      , reason := ReviewTransitionReason.self_review_denied }
    else
      { allowed := true
      , nextStatus := ReviewStatus.reviewed
      , driftDemoted := false
      , reason := ReviewTransitionReason.reviewed_ok }
  | ReviewAction.editContent =>
    if (currentStatus == ReviewStatus.reviewed) && hasContentEdit then
      { allowed := true
      , nextStatus := ReviewStatus.draft
      , driftDemoted := true
      , reason := ReviewTransitionReason.post_edit_drift_demoted }
    else
      { allowed := true
      , nextStatus := currentStatus
      , driftDemoted := false
      , reason := ReviewTransitionReason.no_drift_demotion }
  | ReviewAction.markDraft =>
    { allowed := true
    , nextStatus := ReviewStatus.draft
    , driftDemoted := false
    , reason := ReviewTransitionReason.marked_draft }
  | ReviewAction.unknownAction =>
    { allowed := false
    , nextStatus := currentStatus
    , driftDemoted := false
    , reason := ReviewTransitionReason.unknown_action }

/-- Finite recall filter model corresponding to `cns_recall.query_recall(..., reviewed_only=...)`. -/
def recallReviewedFilter (reviewedOnly : Bool) (entryStatus : ReviewStatus) : Bool :=
  if reviewedOnly then entryStatus == ReviewStatus.reviewed else true

/-- Non-owner same-actor self-review is ALWAYS denied. -/
theorem non_owner_self_review_always_denied
    (currentStatus : ReviewStatus) (actorNonEmpty hasContentEdit : Bool) :
    (evalReviewTransitionModel currentStatus ReviewAction.markReviewed actorNonEmpty true false hasContentEdit).allowed = false := by
  cases currentStatus <;> cases actorNonEmpty <;> cases hasContentEdit <;> decide

/-- Empty reviewer (`actorNonEmpty = false`) is ALWAYS denied (`empty_reviewer`). -/
theorem empty_reviewer_always_denied
    (currentStatus : ReviewStatus) (sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :
    (evalReviewTransitionModel currentStatus ReviewAction.markReviewed false sameActorAsAuthor actorIsOwner hasContentEdit).allowed = false ∧
    (evalReviewTransitionModel currentStatus ReviewAction.markReviewed false sameActorAsAuthor actorIsOwner hasContentEdit).reason =
      ReviewTransitionReason.empty_reviewer := by
  cases currentStatus <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> cases hasContentEdit <;> decide

/-- Owner review (`actorIsOwner = true`) is ALWAYS allowed when actor is non-empty. -/
theorem owner_review_allowed_when_actor_nonempty
    (currentStatus : ReviewStatus) (sameActorAsAuthor hasContentEdit : Bool) :
    (evalReviewTransitionModel currentStatus ReviewAction.markReviewed true sameActorAsAuthor true hasContentEdit).allowed = true ∧
    (evalReviewTransitionModel currentStatus ReviewAction.markReviewed true sameActorAsAuthor true hasContentEdit).nextStatus =
      ReviewStatus.reviewed := by
  cases currentStatus <;> cases sameActorAsAuthor <;> cases hasContentEdit <;> decide

/-- Distinct non-empty reviewer (`sameActorAsAuthor = false`) is ALWAYS allowed. -/
theorem distinct_reviewer_allowed_when_actor_nonempty
    (currentStatus : ReviewStatus) (actorIsOwner hasContentEdit : Bool) :
    (evalReviewTransitionModel currentStatus ReviewAction.markReviewed true false actorIsOwner hasContentEdit).allowed = true ∧
    (evalReviewTransitionModel currentStatus ReviewAction.markReviewed true false actorIsOwner hasContentEdit).nextStatus =
      ReviewStatus.reviewed := by
  cases currentStatus <;> cases actorIsOwner <;> cases hasContentEdit <;> decide

/-- Substantive content edit on a `reviewed` card ALWAYS demotes to `draft`. -/
theorem substantive_edit_on_reviewed_always_demotes_to_draft
    (actorNonEmpty sameActorAsAuthor actorIsOwner : Bool) :
    (evalReviewTransitionModel ReviewStatus.reviewed ReviewAction.editContent actorNonEmpty sameActorAsAuthor actorIsOwner true).allowed = true ∧
    (evalReviewTransitionModel ReviewStatus.reviewed ReviewAction.editContent actorNonEmpty sameActorAsAuthor actorIsOwner true).nextStatus =
      ReviewStatus.draft ∧
    (evalReviewTransitionModel ReviewStatus.reviewed ReviewAction.editContent actorNonEmpty sameActorAsAuthor actorIsOwner true).driftDemoted = true := by
  cases actorNonEmpty <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> decide

/-- Explicit `markDraft` ALWAYS transitions to `draft`. -/
theorem mark_draft_always_sets_draft
    (currentStatus : ReviewStatus) (actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :
    (evalReviewTransitionModel currentStatus ReviewAction.markDraft actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).allowed = true ∧
    (evalReviewTransitionModel currentStatus ReviewAction.markDraft actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).nextStatus =
      ReviewStatus.draft := by
  cases currentStatus <;> cases actorNonEmpty <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> cases hasContentEdit <;> decide

/-- Unknown actions ALWAYS fail closed (`allowed = false`, preserving `currentStatus`). -/
theorem unknown_action_always_fails_closed
    (currentStatus : ReviewStatus) (actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit : Bool) :
    (evalReviewTransitionModel currentStatus ReviewAction.unknownAction actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).allowed = false ∧
    (evalReviewTransitionModel currentStatus ReviewAction.unknownAction actorNonEmpty sameActorAsAuthor actorIsOwner hasContentEdit).nextStatus =
      currentStatus := by
  cases currentStatus <;> cases actorNonEmpty <;> cases sameActorAsAuthor <;> cases actorIsOwner <;> cases hasContentEdit <;> decide

/-- `reviewedOnly = true` NEVER returns `draft` or `unreviewed` entries. -/
theorem reviewed_only_never_returns_draft_or_unreviewed :
    recallReviewedFilter true ReviewStatus.draft = false ∧
    recallReviewedFilter true ReviewStatus.unreviewed = false ∧
    recallReviewedFilter true ReviewStatus.reviewed = true := by
  decide

/-- `recallReviewedFilter true s = true` iff `s = ReviewStatus.reviewed`. -/
theorem reviewed_only_iff_reviewed (s : ReviewStatus) :
    recallReviewedFilter true s = true ↔ s = ReviewStatus.reviewed := by
  cases s <;> decide

/-- When `reviewedOnly = false`, all review statuses remain eligible. -/
theorem non_reviewed_only_allows_all (s : ReviewStatus) :
    recallReviewedFilter false s = true := by
  cases s <;> decide

end CnsFormal.ReviewStatusGateMatrix
