---- MODULE EOSAutopilotKillSwitch ----
\* Models: framework/eos_autopilot_kernel.py, framework/eos_reflex.py, framework/eos_board.py, modules/autopilot/watchdog.py, modules/autopilot/autopilot.py
\*
\* Bounded TLA+ model of concurrent EOS v1.7.0 Autopilot worker dispatch,
\* global kill-switch / board pause / Orange-Red budget halts, <=5s process-group
\* (PGID) watchdog termination & reaping, archive-before-reset dirty-worktree
\* rewind, bounded reflex hop counters, and non-nested epic_lock/board_lock.

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Workers,         \* Set of worker IDs, e.g. {"w1", "w2"}
    Pgids,           \* Set of OS process-group IDs, e.g. {"pg1", "pg2"}
    MaxHops,         \* Bounded max_reflex_hops, e.g. 2
    AllowBuggyRace   \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    killSwitchActive,           \* BOOLEAN (.eos-local/kill_switch.json)
    boardPaused,                \* BOOLEAN (.eos-board/control.json)
    budgetBand,                 \* {"green", "amber", "orange", "red"}
    workerState,                \* [Workers -> {"idle", "running", "stopping", "stopped"}]
    workerPgid,                 \* [Workers -> Pgids \cup {"NONE"}]
    workerDirty,                \* [Workers -> BOOLEAN]
    workerArchived,             \* [Workers -> BOOLEAN]
    pgidAlive,                  \* [Pgids -> BOOLEAN]
    reflexHops,                 \* 0..MaxHops
    epicLock,                   \* Workers \cup {"NONE"}
    boardLock,                  \* Workers \cup {"NONE"}
    postHaltDispatchViolation,  \* BOOLEAN
    orphanPgidViolation,        \* BOOLEAN
    unarchivedResetViolation,   \* BOOLEAN
    hopOverflowViolation        \* BOOLEAN

vars == <<
    killSwitchActive, boardPaused, budgetBand,
    workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
    reflexHops, epicLock, boardLock,
    postHaltDispatchViolation, orphanPgidViolation,
    unarchivedResetViolation, hopOverflowViolation
>>

\* ---------------------------------------------------------------------------
\* Helpers
\* ---------------------------------------------------------------------------

BudgetAllowsLaunch ==
    budgetBand \in {"green", "amber"}

HaltRequested ==
    killSwitchActive \/ boardPaused \/ budgetBand = "red"

DispatchAllowed ==
    ~killSwitchActive /\ ~boardPaused /\ BudgetAllowsLaunch

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ killSwitchActive = FALSE
    /\ boardPaused = FALSE
    /\ budgetBand = "green"
    /\ workerState = [w \in Workers |-> "idle"]
    /\ workerPgid = [w \in Workers |-> "NONE"]
    /\ workerDirty = [w \in Workers |-> FALSE]
    /\ workerArchived = [w \in Workers |-> FALSE]
    /\ pgidAlive = [p \in Pgids |-> FALSE]
    /\ reflexHops = 0
    /\ epicLock = "NONE"
    /\ boardLock = "NONE"
    /\ postHaltDispatchViolation = FALSE
    /\ orphanPgidViolation = FALSE
    /\ unarchivedResetViolation = FALSE
    /\ hopOverflowViolation = FALSE

\* ---------------------------------------------------------------------------
\* Safe Autopilot Dispatch, Worktree Mutation & Clean Exit
\* ---------------------------------------------------------------------------

DispatchWorker(w, p) ==
    /\ DispatchAllowed
    /\ workerState[w] = "idle"
    /\ ~pgidAlive[p]
    /\ \A w2 \in Workers : workerPgid[w2] /= p
    /\ epicLock = "NONE"
    /\ boardLock = "NONE"
    /\ workerState' = [workerState EXCEPT ![w] = "running"]
    /\ workerPgid' = [workerPgid EXCEPT ![w] = p]
    /\ pgidAlive' = [pgidAlive EXCEPT ![p] = TRUE]
    /\ workerDirty' = [workerDirty EXCEPT ![w] = FALSE]
    /\ workerArchived' = [workerArchived EXCEPT ![w] = FALSE]
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

WorkerMutateWorktree(w) ==
    /\ workerState[w] = "running"
    /\ ~HaltRequested
    /\ workerDirty' = [workerDirty EXCEPT ![w] = TRUE]
    /\ workerArchived' = [workerArchived EXCEPT ![w] = FALSE]
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

WorkerFinishClean(w) ==
    /\ workerState[w] = "running"
    /\ ~HaltRequested
    /\ LET p == workerPgid[w]
       IN
        /\ pgidAlive' = IF p /= "NONE" THEN [pgidAlive EXCEPT ![p] = FALSE] ELSE pgidAlive
        /\ workerState' = [workerState EXCEPT ![w] = "idle"]
        /\ workerPgid' = [workerPgid EXCEPT ![w] = "NONE"]
        /\ workerDirty' = [workerDirty EXCEPT ![w] = FALSE]
        /\ workerArchived' = [workerArchived EXCEPT ![w] = FALSE]
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

\* ---------------------------------------------------------------------------
\* Global Kill-Switch, Board Pause & Budget Band Transitions
\* ---------------------------------------------------------------------------

TriggerKillSwitch ==
    /\ ~killSwitchActive
    /\ killSwitchActive' = TRUE
    /\ UNCHANGED <<
        boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

PauseBoard ==
    /\ ~boardPaused
    /\ boardPaused' = TRUE
    /\ UNCHANGED <<
        killSwitchActive, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

SetBudgetBand(b) ==
    /\ b \in {"green", "amber", "orange", "red"}
    /\ b /= budgetBand
    /\ budgetBand' = b
    /\ UNCHANGED <<
        killSwitchActive, boardPaused,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

\* ---------------------------------------------------------------------------
\* Watchdog <=5s Process-Group Termination & Archive-Before-Reset Rewind
\* ---------------------------------------------------------------------------

WatchdogDetectHalt(w) ==
    /\ workerState[w] = "running"
    /\ HaltRequested
    /\ workerState' = [workerState EXCEPT ![w] = "stopping"]
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

WatchdogKillGroupAndReap(w) ==
    /\ workerState[w] = "stopping"
    /\ LET p == workerPgid[w]
       IN
        /\ pgidAlive' = IF p /= "NONE" THEN [pgidAlive EXCEPT ![p] = FALSE] ELSE pgidAlive
        /\ workerState' = [workerState EXCEPT ![w] = "stopped"]
        /\ workerPgid' = [workerPgid EXCEPT ![w] = "NONE"]
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerDirty, workerArchived,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

ArchiveDirtyWork(w) ==
    /\ workerState[w] = "stopped"
    /\ workerDirty[w]
    /\ ~workerArchived[w]
    /\ workerArchived' = [workerArchived EXCEPT ![w] = TRUE]
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

RewindResetAndIdle(w) ==
    /\ workerState[w] = "stopped"
    /\ (~workerDirty[w] \/ workerArchived[w])
    /\ workerDirty' = [workerDirty EXCEPT ![w] = FALSE]
    /\ workerArchived' = [workerArchived EXCEPT ![w] = FALSE]
    /\ workerState' = [workerState EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerPgid, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

\* ---------------------------------------------------------------------------
\* Reflex Hop Bounding (framework/eos_reflex.py)
\* ---------------------------------------------------------------------------

ReflexFire ==
    /\ DispatchAllowed
    /\ reflexHops < MaxHops
    /\ reflexHops' = reflexHops + 1
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

\* ---------------------------------------------------------------------------
\* Non-Nested Lock Steps (epic_lock vs board_lock never held together)
\* ---------------------------------------------------------------------------

AcquireEpicLock(w) ==
    /\ epicLock = "NONE"
    /\ boardLock /= w
    /\ epicLock' = w
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

ReleaseEpicLock(w) ==
    /\ epicLock = w
    /\ epicLock' = "NONE"
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, boardLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

AcquireBoardLock(w) ==
    /\ boardLock = "NONE"
    /\ epicLock /= w
    /\ boardLock' = w
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

ReleaseBoardLock(w) ==
    /\ boardLock = w
    /\ boardLock' = "NONE"
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock,
        postHaltDispatchViolation, orphanPgidViolation,
        unarchivedResetViolation, hopOverflowViolation
       >>

\* ---------------------------------------------------------------------------
\* Intentional Bug Injectors (Enabled ONLY when AllowBuggyRace = TRUE)
\* ---------------------------------------------------------------------------

BuggyPostHaltDispatch(w, p) ==
    /\ AllowBuggyRace
    /\ ~DispatchAllowed
    /\ workerState[w] = "idle"
    /\ ~pgidAlive[p]
    /\ \A w2 \in Workers : workerPgid[w2] /= p
    /\ workerState' = [workerState EXCEPT ![w] = "running"]
    /\ workerPgid' = [workerPgid EXCEPT ![w] = p]
    /\ pgidAlive' = [pgidAlive EXCEPT ![p] = TRUE]
    /\ postHaltDispatchViolation' = TRUE
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerDirty, workerArchived,
        reflexHops, epicLock, boardLock,
        orphanPgidViolation, unarchivedResetViolation, hopOverflowViolation
       >>

BuggyOrphanPgidAfterKill(w) ==
    /\ AllowBuggyRace
    /\ workerState[w] = "stopping"
    /\ workerPgid[w] /= "NONE"
    /\ pgidAlive[workerPgid[w]]
    /\ workerState' = [workerState EXCEPT ![w] = "stopped"]
    /\ orphanPgidViolation' = TRUE
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, unarchivedResetViolation, hopOverflowViolation
       >>

BuggyUnarchivedReset(w) ==
    /\ AllowBuggyRace
    /\ workerState[w] = "stopped"
    /\ workerDirty[w]
    /\ ~workerArchived[w]
    /\ workerDirty' = [workerDirty EXCEPT ![w] = FALSE]
    /\ workerState' = [workerState EXCEPT ![w] = "idle"]
    /\ unarchivedResetViolation' = TRUE
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerPgid, workerArchived, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation, hopOverflowViolation
       >>

BuggyReflexHopOverflow ==
    /\ AllowBuggyRace
    /\ reflexHops >= MaxHops
    /\ hopOverflowViolation' = TRUE
    /\ UNCHANGED <<
        killSwitchActive, boardPaused, budgetBand,
        workerState, workerPgid, workerDirty, workerArchived, pgidAlive,
        reflexHops, epicLock, boardLock,
        postHaltDispatchViolation, orphanPgidViolation, unarchivedResetViolation
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E w \in Workers, p \in Pgids : DispatchWorker(w, p)
    \/ \E w \in Workers : WorkerMutateWorktree(w)
    \/ \E w \in Workers : WorkerFinishClean(w)
    \/ TriggerKillSwitch
    \/ PauseBoard
    \/ \E b \in {"green", "amber", "orange", "red"} : SetBudgetBand(b)
    \/ \E w \in Workers : WatchdogDetectHalt(w)
    \/ \E w \in Workers : WatchdogKillGroupAndReap(w)
    \/ \E w \in Workers : ArchiveDirtyWork(w)
    \/ \E w \in Workers : RewindResetAndIdle(w)
    \/ ReflexFire
    \/ \E w \in Workers : AcquireEpicLock(w)
    \/ \E w \in Workers : ReleaseEpicLock(w)
    \/ \E w \in Workers : AcquireBoardLock(w)
    \/ \E w \in Workers : ReleaseBoardLock(w)
    \/ \E w \in Workers, p \in Pgids : BuggyPostHaltDispatch(w, p)
    \/ \E w \in Workers : BuggyOrphanPgidAfterKill(w)
    \/ \E w \in Workers : BuggyUnarchivedReset(w)
    \/ BuggyReflexHopOverflow

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

InvNoPostHaltDispatch ==
    ~postHaltDispatchViolation

InvNoOrphanPgidAfterKill ==
    /\ ~orphanPgidViolation
    /\ \A w \in Workers : workerState[w] = "stopped" => workerPgid[w] = "NONE"
    /\ \A p \in Pgids : pgidAlive[p] => \E w \in Workers : workerState[w] \in {"running", "stopping"} /\ workerPgid[w] = p

InvDirtyWorkArchivedBeforeReset ==
    ~unarchivedResetViolation

InvReflexHopBounded ==
    ~hopOverflowViolation /\ reflexHops <= MaxHops

InvNoNestedLocks ==
    \A w \in Workers : ~(epicLock = w /\ boardLock = w)

====
