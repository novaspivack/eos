---- MODULE EOSAutopilotSelfHealLoop ----
\* Models: framework/eos_v19_gates.py, framework/eos_autopilot_kernel.py, modules/autopilot/autopilot.py, modules/autopilot/runners.py, modules/autopilot/watchdog.py
\*
\* Bounded TLA+ model of EOS v1.9.0 Autopilot v2 transactional 4-phase
\* `.eos-local/autopilot_journal.json` lifecycle, self-heal retry/oscillation/
\* monotonic-progress/diff-size circuit breakers, Cross-Model Verifier round cap,
\* and global kill-switch / Soft Safe Mode (`freeze`) preemption.
\*
\* Fixed protocol enforces:
\*   1. Exit-0 from runner ONLY advances `RUNNING -> VERIFYING_LOCAL` (never directly to `DONE`).
\*   2. Reaching `DONE` requires `hasNonEmptyDiff /\ diffWithinCap /\ verifyReceiptFresh /\ crossModelStatus = "pass"`.
\*   3. Self-heal retries require `retriesUsed < MaxRetries`, distinct failure signature,
\*      monotonic test progress (`newFailed <= prevFailedTests`), `diffWithinCap`, and clear halt flags.
\*   4. Kill-switch or Soft Safe Mode (`freezeActive`) preempts active loops cleanly.
\*
\* Buggy mode (`AllowBuggyRace = TRUE`) injects phantom Exit-0 wins, retry/oscillation
\* bypasses, and post-halt continuations, violating the safety invariants.

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    MaxRetries,        \* Bounded self-heal retry cap, e.g. 2
    MaxVerifierRounds, \* Bounded cross-model verifier round cap, e.g. 2
    AllowBuggyRace     \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    phase,                        \* {"IDLE", "CLAIMED", "RUNNING", "VERIFYING_LOCAL", "CROSS_MODEL_AUDITING", "DONE", "REWOUND_TODO", "HELD"}
    hasNonEmptyDiff,              \* BOOLEAN
    diffWithinCap,                \* BOOLEAN
    verifyReceiptFresh,           \* BOOLEAN
    crossModelStatus,             \* {"none", "fail", "pass"}
    retriesUsed,                  \* 0..MaxRetries
    verifierRounds,               \* 0..MaxVerifierRounds
    lastFailureSig,               \* 0..2 (0=none, 1=sigA, 2=sigB)
    prevFailedTests,              \* 0..2
    killSwitchActive,             \* BOOLEAN
    freezeActive,                 \* BOOLEAN
    unverifiedExit0WinViolation,  \* BOOLEAN
    retryBreakerViolation,        \* BOOLEAN
    haltPreemptionViolation       \* BOOLEAN

vars == <<
    phase, hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh,
    crossModelStatus, retriesUsed, verifierRounds, lastFailureSig,
    prevFailedTests, killSwitchActive, freezeActive,
    unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
>>

\* ---------------------------------------------------------------------------
\* Helpers
\* ---------------------------------------------------------------------------

HaltActive ==
    killSwitchActive \/ freezeActive

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ phase = "IDLE"
    /\ hasNonEmptyDiff = FALSE
    /\ diffWithinCap = TRUE
    /\ verifyReceiptFresh = FALSE
    /\ crossModelStatus = "none"
    /\ retriesUsed = 0
    /\ verifierRounds = 0
    /\ lastFailureSig = 0
    /\ prevFailedTests = 2
    /\ killSwitchActive = FALSE
    /\ freezeActive = FALSE
    /\ unverifiedExit0WinViolation = FALSE
    /\ retryBreakerViolation = FALSE
    /\ haltPreemptionViolation = FALSE

\* ---------------------------------------------------------------------------
\* 4-Phase Journal & Self-Heal Transitions (Fixed Protocol)
\* ---------------------------------------------------------------------------

ClaimCard ==
    /\ phase = "IDLE"
    /\ ~HaltActive
    /\ phase' = "CLAIMED"
    /\ hasNonEmptyDiff' = FALSE
    /\ diffWithinCap' = TRUE
    /\ verifyReceiptFresh' = FALSE
    /\ crossModelStatus' = "none"
    /\ UNCHANGED <<
        retriesUsed, verifierRounds, lastFailureSig, prevFailedTests,
        killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

StartRunner ==
    /\ phase = "CLAIMED"
    /\ ~HaltActive
    /\ phase' = "RUNNING"
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh, crossModelStatus,
        retriesUsed, verifierRounds, lastFailureSig, prevFailedTests,
        killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

RunnerExit0ToVerifying(nonEmpty, withinCap) ==
    /\ nonEmpty \in BOOLEAN
    /\ withinCap \in BOOLEAN
    /\ phase = "RUNNING"
    /\ ~HaltActive
    /\ phase' = "VERIFYING_LOCAL"
    /\ hasNonEmptyDiff' = nonEmpty
    /\ diffWithinCap' = withinCap
    /\ verifyReceiptFresh' = FALSE
    /\ crossModelStatus' = "none"
    /\ UNCHANGED <<
        retriesUsed, verifierRounds, lastFailureSig, prevFailedTests,
        killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

LocalVerifyPass ==
    /\ phase = "VERIFYING_LOCAL"
    /\ ~HaltActive
    /\ hasNonEmptyDiff
    /\ diffWithinCap
    /\ verifierRounds < MaxVerifierRounds
    /\ phase' = "CROSS_MODEL_AUDITING"
    /\ verifyReceiptFresh' = TRUE
    /\ verifierRounds' = verifierRounds + 1
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, crossModelStatus,
        retriesUsed, lastFailureSig, prevFailedTests,
        killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

LocalVerifyFailSelfHeal(sig, newFailed) ==
    /\ sig \in {1, 2}
    /\ newFailed \in 0..2
    /\ phase = "VERIFYING_LOCAL"
    /\ ~HaltActive
    /\ hasNonEmptyDiff
    /\ diffWithinCap
    /\ retriesUsed < MaxRetries
    /\ sig /= lastFailureSig
    /\ newFailed <= prevFailedTests
    /\ phase' = "RUNNING"
    /\ retriesUsed' = retriesUsed + 1
    /\ lastFailureSig' = sig
    /\ prevFailedTests' = newFailed
    /\ verifyReceiptFresh' = FALSE
    /\ crossModelStatus' = "none"
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, verifierRounds,
        killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

LocalVerifyAbortToRewoundOrHeld ==
    /\ phase = "VERIFYING_LOCAL"
    /\ (~hasNonEmptyDiff \/ ~diffWithinCap \/ retriesUsed >= MaxRetries \/ verifierRounds >= MaxVerifierRounds)
    /\ phase' = IF ~diffWithinCap THEN "HELD" ELSE "REWOUND_TODO"
    /\ verifyReceiptFresh' = FALSE
    /\ crossModelStatus' = "none"
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, retriesUsed, verifierRounds,
        lastFailureSig, prevFailedTests, killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

CrossModelPassToDone ==
    /\ phase = "CROSS_MODEL_AUDITING"
    /\ ~HaltActive
    /\ hasNonEmptyDiff
    /\ diffWithinCap
    /\ verifyReceiptFresh
    /\ phase' = "DONE"
    /\ crossModelStatus' = "pass"
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh,
        retriesUsed, verifierRounds, lastFailureSig, prevFailedTests,
        killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

CrossModelRejectRetryOrHold ==
    /\ phase = "CROSS_MODEL_AUDITING"
    /\ ~HaltActive
    /\ crossModelStatus' = "fail"
    /\ verifyReceiptFresh' = FALSE
    /\ IF retriesUsed < MaxRetries /\ verifierRounds < MaxVerifierRounds /\ diffWithinCap THEN
           /\ phase' = "RUNNING"
           /\ retriesUsed' = retriesUsed + 1
       ELSE
           /\ phase' = "HELD"
           /\ retriesUsed' = retriesUsed
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, verifierRounds,
        lastFailureSig, prevFailedTests, killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

\* ---------------------------------------------------------------------------
\* Kill-Switch & Soft Safe Mode (`freeze`) Preemption
\* ---------------------------------------------------------------------------

ActivateKillSwitch ==
    /\ ~killSwitchActive
    /\ killSwitchActive' = TRUE
    /\ UNCHANGED <<
        phase, hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh,
        crossModelStatus, retriesUsed, verifierRounds, lastFailureSig,
        prevFailedTests, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

ActivateFreeze ==
    /\ ~freezeActive
    /\ freezeActive' = TRUE
    /\ UNCHANGED <<
        phase, hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh,
        crossModelStatus, retriesUsed, verifierRounds, lastFailureSig,
        prevFailedTests, killSwitchActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

PreemptActiveLoopToRewound ==
    /\ HaltActive
    /\ phase \in {"CLAIMED", "RUNNING", "VERIFYING_LOCAL", "CROSS_MODEL_AUDITING"}
    /\ phase' = "REWOUND_TODO"
    /\ verifyReceiptFresh' = FALSE
    /\ crossModelStatus' = "none"
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, retriesUsed, verifierRounds,
        lastFailureSig, prevFailedTests, killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation, haltPreemptionViolation
       >>

\* ---------------------------------------------------------------------------
\* Intentional Bug Injectors (Enabled ONLY when AllowBuggyRace = TRUE)
\* ---------------------------------------------------------------------------

BuggyExit0PhantomWin ==
    /\ AllowBuggyRace
    /\ phase = "RUNNING"
    /\ phase' = "DONE"
    /\ unverifiedExit0WinViolation' = TRUE
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh,
        crossModelStatus, retriesUsed, verifierRounds, lastFailureSig,
        prevFailedTests, killSwitchActive, freezeActive,
        retryBreakerViolation, haltPreemptionViolation
       >>

BuggyRetryBreakerBypass ==
    /\ AllowBuggyRace
    /\ phase = "VERIFYING_LOCAL"
    /\ (retriesUsed >= MaxRetries \/ ~diffWithinCap)
    /\ phase' = "RUNNING"
    /\ retryBreakerViolation' = TRUE
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh,
        crossModelStatus, retriesUsed, verifierRounds, lastFailureSig,
        prevFailedTests, killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, haltPreemptionViolation
       >>

BuggyPostHaltContinue ==
    /\ AllowBuggyRace
    /\ HaltActive
    /\ phase = "IDLE"
    /\ phase' = "RUNNING"
    /\ haltPreemptionViolation' = TRUE
    /\ UNCHANGED <<
        hasNonEmptyDiff, diffWithinCap, verifyReceiptFresh,
        crossModelStatus, retriesUsed, verifierRounds, lastFailureSig,
        prevFailedTests, killSwitchActive, freezeActive,
        unverifiedExit0WinViolation, retryBreakerViolation
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ ClaimCard
    \/ StartRunner
    \/ \E ne \in BOOLEAN, wc \in BOOLEAN : RunnerExit0ToVerifying(ne, wc)
    \/ LocalVerifyPass
    \/ \E s \in {1, 2}, f \in 0..2 : LocalVerifyFailSelfHeal(s, f)
    \/ LocalVerifyAbortToRewoundOrHeld
    \/ CrossModelPassToDone
    \/ CrossModelRejectRetryOrHold
    \/ ActivateKillSwitch
    \/ ActivateFreeze
    \/ PreemptActiveLoopToRewound
    \/ BuggyExit0PhantomWin
    \/ BuggyRetryBreakerBypass
    \/ BuggyPostHaltContinue

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

NoUnverifiedExit0Win ==
    /\ ~unverifiedExit0WinViolation
    /\ (phase = "DONE" => (hasNonEmptyDiff /\ diffWithinCap /\ verifyReceiptFresh /\ crossModelStatus = "pass"))

InvRetryAndVerifierBounded ==
    /\ ~retryBreakerViolation
    /\ retriesUsed <= MaxRetries
    /\ verifierRounds <= MaxVerifierRounds

InvHaltPreemptsSelfHeal ==
    ~haltPreemptionViolation

InvIdleClean ==
    phase = "IDLE" => (~hasNonEmptyDiff /\ ~verifyReceiptFresh /\ crossModelStatus = "none")

====
