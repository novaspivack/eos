---- MODULE EOSPolicyEpochDecisionBlock ----
\* Models: framework/eos_v19_gates.py, framework/epic.py, framework/eos_orchestrator.py, framework/eos_board.py, framework/eos_rewind.py
\*
\* Bounded TLA+ model of EOS v1.9.0 Governance Engine `mandate_epoch` hot-reload
\* fencing, unconditional `DEC-*` card blocking, zero self-adjudication, TOCTOU
\* signed non-shadow policy activation, narrowing-only TTL overrides, non-nested
\* `mandate_lock`/`decision_ledger_lock`, and Causal Decision Rollback parking.
\*
\* Safety invariants enforced:
\*   1. NoPostRollbackReexecution
\*   2. NoStaleEpochActionCommit
\*   3. NoClaimWhileDecisionPending
\*   4. NoSelfAdjudication
\*   5. NoUnsignedOrShadowPolicyMutation
\*   6. NoTtlOverrideWidening
\*   7. NoNestedGovernanceLocks

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Agents,         \* Set of autonomous agents, e.g. {"a1", "a2"}
    LockHolders,    \* Set of lock holders, e.g. {"a1", "human"}
    MaxEpoch,       \* Bounded monotonic mandate_epoch ceiling, e.g. 3
    AllowBuggyRace  \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    mandateEpoch,                    \* 1..MaxEpoch
    decisionState,                   \* {"none", "pending", "resolved_active", "rolled_back"}
    decisionAuthor,                  \* Agents \cup {"NONE"}
    cardState,                       \* {"todo", "claimed", "committed", "held"}
    cardOwner,                       \* Agents \cup {"NONE"}
    workerSnapEpoch,                 \* 0..MaxEpoch
    rollbackFenceActive,             \* BOOLEAN
    shadowMode,                      \* BOOLEAN
    policyProposalSigned,            \* BOOLEAN
    ttlOverrideActive,               \* BOOLEAN
    ttlOverrideIsWidening,           \* BOOLEAN
    mandateLock,                     \* LockHolders \cup {"NONE"}
    decisionLock,                    \* LockHolders \cup {"NONE"}
    postRollbackReexecViolation,     \* BOOLEAN
    staleEpochCommitViolation,       \* BOOLEAN
    claimWhilePendingViolation,      \* BOOLEAN
    selfAdjudicationViolation,       \* BOOLEAN
    unsignedOrShadowPolicyViolation, \* BOOLEAN
    ttlWideningViolation,            \* BOOLEAN
    nestedLockViolation              \* BOOLEAN

vars == <<
    mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
    workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
    ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
    postRollbackReexecViolation, staleEpochCommitViolation,
    claimWhilePendingViolation, selfAdjudicationViolation,
    unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
>>

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ mandateEpoch = 1
    /\ decisionState = "none"
    /\ decisionAuthor = "NONE"
    /\ cardState = "todo"
    /\ cardOwner = "NONE"
    /\ workerSnapEpoch = 0
    /\ rollbackFenceActive = FALSE
    /\ shadowMode = FALSE
    /\ policyProposalSigned = FALSE
    /\ ttlOverrideActive = FALSE
    /\ ttlOverrideIsWidening = FALSE
    /\ mandateLock = "NONE"
    /\ decisionLock = "NONE"
    /\ postRollbackReexecViolation = FALSE
    /\ staleEpochCommitViolation = FALSE
    /\ claimWhilePendingViolation = FALSE
    /\ selfAdjudicationViolation = FALSE
    /\ unsignedOrShadowPolicyViolation = FALSE
    /\ ttlWideningViolation = FALSE
    /\ nestedLockViolation = FALSE

\* ---------------------------------------------------------------------------
\* Decision Lifecycle, Card Claiming & Epoch-Fenced Commit
\* ---------------------------------------------------------------------------

RaisePendingDecision(a) ==
    /\ a \in Agents
    /\ decisionState = "none"
    /\ decisionState' = "pending"
    /\ decisionAuthor' = a
    /\ UNCHANGED <<
        mandateEpoch, cardState, cardOwner, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ClaimCard(a) ==
    /\ a \in Agents
    /\ cardState = "todo"
    /\ decisionState \in {"none", "resolved_active"}
    /\ ~rollbackFenceActive
    /\ cardState' = "claimed"
    /\ cardOwner' = a
    /\ workerSnapEpoch' = mandateEpoch
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

CommitCardAction(a) ==
    /\ a \in Agents
    /\ cardState = "claimed"
    /\ cardOwner = a
    /\ workerSnapEpoch = mandateEpoch
    /\ ~rollbackFenceActive
    /\ decisionState \in {"none", "resolved_active"}
    /\ cardState' = "committed"
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardOwner, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ResolveDecision(resolver) ==
    /\ resolver \in (Agents \cup {"arbiter", "human"})
    /\ decisionState = "pending"
    /\ resolver /= decisionAuthor
    /\ decisionState' = "resolved_active"
    /\ UNCHANGED <<
        mandateEpoch, decisionAuthor, cardState, cardOwner, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

\* ---------------------------------------------------------------------------
\* Causal Decision Rollback Saga & Epoch Bump
\* ---------------------------------------------------------------------------

HumanCausalRollback ==
    /\ decisionState = "resolved_active"
    /\ mandateEpoch < MaxEpoch
    /\ mandateLock = "NONE"
    /\ decisionLock = "NONE"
    /\ mandateEpoch' = mandateEpoch + 1
    /\ decisionState' = "rolled_back"
    /\ rollbackFenceActive' = TRUE
    /\ cardState' = "held"
    /\ cardOwner' = "NONE"
    /\ workerSnapEpoch' = 0
    /\ UNCHANGED <<
        decisionAuthor, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ClearRollbackFence ==
    /\ rollbackFenceActive
    /\ rollbackFenceActive' = FALSE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

\* ---------------------------------------------------------------------------
\* Policy Activation, Shadow Mode & Narrowing TTL Overrides
\* ---------------------------------------------------------------------------

SignPolicyProposal ==
    /\ ~policyProposalSigned
    /\ policyProposalSigned' = TRUE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ToggleShadowMode ==
    /\ shadowMode' = ~shadowMode
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ActivateLivePolicyHuman ==
    /\ policyProposalSigned
    /\ ~shadowMode
    /\ mandateEpoch < MaxEpoch
    /\ mandateEpoch' = mandateEpoch + 1
    /\ policyProposalSigned' = FALSE
    /\ UNCHANGED <<
        decisionState, decisionAuthor, cardState, cardOwner, workerSnapEpoch,
        rollbackFenceActive, shadowMode,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ApplyNarrowingTtlOverride ==
    /\ ~ttlOverrideActive
    /\ ttlOverrideActive' = TRUE
    /\ ttlOverrideIsWidening' = FALSE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
        mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

\* ---------------------------------------------------------------------------
\* Non-Nested Governance Locks (mandate_lock vs decision_ledger_lock)
\* ---------------------------------------------------------------------------

AcquireMandateLock(h) ==
    /\ h \in LockHolders
    /\ mandateLock = "NONE"
    /\ decisionLock /= h
    /\ mandateLock' = h
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ReleaseMandateLock(h) ==
    /\ mandateLock = h
    /\ mandateLock' = "NONE"
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

AcquireDecisionLock(h) ==
    /\ h \in LockHolders
    /\ decisionLock = "NONE"
    /\ mandateLock /= h
    /\ decisionLock' = h
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

ReleaseDecisionLock(h) ==
    /\ decisionLock = h
    /\ decisionLock' = "NONE"
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation, nestedLockViolation
       >>

\* ---------------------------------------------------------------------------
\* Intentional Bug Injectors (Enabled ONLY when AllowBuggyRace = TRUE)
\* ---------------------------------------------------------------------------

BuggyPostRollbackReexecution(a) ==
    /\ AllowBuggyRace
    /\ a \in Agents
    /\ decisionState = "rolled_back"
    /\ cardState' = "claimed"
    /\ cardOwner' = a
    /\ postRollbackReexecViolation' = TRUE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        staleEpochCommitViolation, claimWhilePendingViolation,
        selfAdjudicationViolation, unsignedOrShadowPolicyViolation,
        ttlWideningViolation, nestedLockViolation
       >>

BuggyStaleEpochCommit(a) ==
    /\ AllowBuggyRace
    /\ a \in Agents
    /\ cardState = "claimed"
    /\ cardOwner = a
    /\ workerSnapEpoch < mandateEpoch
    /\ cardState' = "committed"
    /\ staleEpochCommitViolation' = TRUE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardOwner, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, claimWhilePendingViolation,
        selfAdjudicationViolation, unsignedOrShadowPolicyViolation,
        ttlWideningViolation, nestedLockViolation
       >>

BuggyClaimWhileDecisionPending(a) ==
    /\ AllowBuggyRace
    /\ a \in Agents
    /\ decisionState = "pending"
    /\ cardState = "todo"
    /\ cardState' = "claimed"
    /\ cardOwner' = a
    /\ claimWhilePendingViolation' = TRUE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        selfAdjudicationViolation, unsignedOrShadowPolicyViolation,
        ttlWideningViolation, nestedLockViolation
       >>

BuggySelfAdjudication ==
    /\ AllowBuggyRace
    /\ decisionState = "pending"
    /\ decisionAuthor \in Agents
    /\ decisionState' = "resolved_active"
    /\ selfAdjudicationViolation' = TRUE
    /\ UNCHANGED <<
        mandateEpoch, decisionAuthor, cardState, cardOwner, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, unsignedOrShadowPolicyViolation,
        ttlWideningViolation, nestedLockViolation
       >>

BuggyUnsignedOrShadowPolicyMutation ==
    /\ AllowBuggyRace
    /\ (~policyProposalSigned \/ shadowMode)
    /\ mandateEpoch < MaxEpoch
    /\ mandateEpoch' = mandateEpoch + 1
    /\ unsignedOrShadowPolicyViolation' = TRUE
    /\ UNCHANGED <<
        decisionState, decisionAuthor, cardState, cardOwner, workerSnapEpoch,
        rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        ttlWideningViolation, nestedLockViolation
       >>

BuggyTtlOverrideWidening ==
    /\ AllowBuggyRace
    /\ ~ttlOverrideActive
    /\ ttlOverrideActive' = TRUE
    /\ ttlOverrideIsWidening' = TRUE
    /\ ttlWideningViolation' = TRUE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
        mandateLock, decisionLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, nestedLockViolation
       >>

BuggyNestedGovernanceLock(h) ==
    /\ AllowBuggyRace
    /\ h \in LockHolders
    /\ mandateLock = h
    /\ decisionLock = "NONE"
    /\ decisionLock' = h
    /\ nestedLockViolation' = TRUE
    /\ UNCHANGED <<
        mandateEpoch, decisionState, decisionAuthor, cardState, cardOwner,
        workerSnapEpoch, rollbackFenceActive, shadowMode, policyProposalSigned,
        ttlOverrideActive, ttlOverrideIsWidening, mandateLock,
        postRollbackReexecViolation, staleEpochCommitViolation,
        claimWhilePendingViolation, selfAdjudicationViolation,
        unsignedOrShadowPolicyViolation, ttlWideningViolation
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E a \in Agents : RaisePendingDecision(a)
    \/ \E a \in Agents : ClaimCard(a)
    \/ \E a \in Agents : CommitCardAction(a)
    \/ \E r \in (Agents \cup {"arbiter", "human"}) : ResolveDecision(r)
    \/ HumanCausalRollback
    \/ ClearRollbackFence
    \/ SignPolicyProposal
    \/ ToggleShadowMode
    \/ ActivateLivePolicyHuman
    \/ ApplyNarrowingTtlOverride
    \/ \E h \in LockHolders : AcquireMandateLock(h)
    \/ \E h \in LockHolders : ReleaseMandateLock(h)
    \/ \E h \in LockHolders : AcquireDecisionLock(h)
    \/ \E h \in LockHolders : ReleaseDecisionLock(h)
    \/ \E a \in Agents : BuggyPostRollbackReexecution(a)
    \/ \E a \in Agents : BuggyStaleEpochCommit(a)
    \/ \E a \in Agents : BuggyClaimWhileDecisionPending(a)
    \/ BuggySelfAdjudication
    \/ BuggyUnsignedOrShadowPolicyMutation
    \/ BuggyTtlOverrideWidening
    \/ \E h \in LockHolders : BuggyNestedGovernanceLock(h)

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

NoPostRollbackReexecution ==
    /\ ~postRollbackReexecViolation
    /\ (decisionState = "rolled_back" => (cardState = "held" /\ cardOwner = "NONE"))

NoStaleEpochActionCommit ==
    ~staleEpochCommitViolation

NoClaimWhileDecisionPending ==
    ~claimWhilePendingViolation

NoSelfAdjudication ==
    ~selfAdjudicationViolation

NoUnsignedOrShadowPolicyMutation ==
    ~unsignedOrShadowPolicyViolation

NoTtlOverrideWidening ==
    /\ ~ttlWideningViolation
    /\ (ttlOverrideActive => ~ttlOverrideIsWidening)

NoNestedGovernanceLocks ==
    /\ ~nestedLockViolation
    /\ \A h \in LockHolders : ~(mandateLock = h /\ decisionLock = h)

====
