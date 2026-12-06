---- MODULE EOSClaimReorder ----
\* Models: framework/epic.py, framework/eos_control.py, framework/eos_board.py
\*
\* Bounded TLA+ model of concurrent EOS card claims, releases, reclaims,
\* human Kanban reorders (expected_queue_rev CAS), quick-capture(top),
\* unclaimed card edits, non-nested lock ordering (epic_lock vs board_lock),
\* and claim_epoch fencing against stale zombie wakeups.

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Agents,          \* Set of agent IDs, e.g. {"a1", "a2"}
    Cards,           \* Set of card IDs, e.g. {"c1", "c2", "c3"}
    Paths,           \* Set of owned path tokens, e.g. {"p1", "p2"}
    MaxEpoch,        \* Bounded max claim_epoch, e.g. 3
    MaxQueueRev,     \* Bounded max queue_rev, e.g. 2
    AllowBuggyRace   \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    status,              \* [Cards -> {"todo", "in_progress", "blocked", "done", "deferred"}]
    holder,              \* [Cards -> Agents \cup {"NONE"}]
    claimEpoch,          \* [Cards -> 0..MaxEpoch]
    priority,            \* [Cards -> 1..4]
    cardPaths,           \* [Cards -> SUBSET Paths]
    eligible,            \* [Cards -> BOOLEAN] (capacity + consent eligibility)
    queueRev,            \* 0..MaxQueueRev
    paused,              \* BOOLEAN (board control paused state)
    epicLock,            \* Agents \cup {"HUMAN", "NONE"}
    boardLock,           \* Agents \cup {"HUMAN", "NONE"}
    boardReserved,       \* [Paths -> Agents \cup {"NONE"}]
    agentPhase,          \* [Agents -> {"idle", "holding_epic", "verify_board", "active", "rollback"}]
    agentCard,           \* [Agents -> Cards \cup {"NONE"}]
    agentEpoch,          \* [Agents -> 0..MaxEpoch]
    claimedSnap,         \* [Cards -> [active: BOOLEAN, prio: 1..4, paths: SUBSET Paths]]
    precedenceViolated   \* BOOLEAN (TRUE if an unacked claim bypassed higher eligible ready card)

vars == <<
    status, holder, claimEpoch, priority, cardPaths, eligible, queueRev,
    paused, epicLock, boardLock, boardReserved, agentPhase, agentCard,
    agentEpoch, claimedSnap, precedenceViolated
>>

\* ---------------------------------------------------------------------------
\* Helpers
\* ---------------------------------------------------------------------------

HasActiveCardPathOverlap(c, a) ==
    \E other \in Cards :
        /\ other /= c
        /\ status[other] = "in_progress"
        /\ holder[other] /= a
        /\ (cardPaths[c] \cap cardPaths[other]) /= {}

HasReservedConflict(c, a) ==
    \E p \in cardPaths[c] :
        boardReserved[p] \notin {"NONE", a}

ExistsHigherEligibleTodo(c) ==
    \E other \in Cards :
        /\ other /= c
        /\ status[other] = "todo"
        /\ eligible[other]
        /\ priority[other] < priority[c]

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ status = [c \in Cards |-> IF c = "c3" THEN "deferred" ELSE "todo"]
    /\ holder = [c \in Cards |-> "NONE"]
    /\ claimEpoch = [c \in Cards |-> 0]
    /\ priority = [c \in Cards |->
        IF c = "c1" THEN 2
        ELSE IF c = "c2" THEN 3
        ELSE 4]
    /\ cardPaths = [c \in Cards |->
        IF c = "c1" THEN {"p1"}
        ELSE {"p2"}]
    /\ eligible = [c \in Cards |-> TRUE]
    /\ queueRev = 0
    /\ paused = FALSE
    /\ epicLock = "NONE"
    /\ boardLock = "NONE"
    /\ boardReserved = [p \in Paths |-> "NONE"]
    /\ agentPhase = [a \in Agents |-> "idle"]
    /\ agentCard = [a \in Agents |-> "NONE"]
    /\ agentEpoch = [a \in Agents |-> 0]
    /\ claimedSnap = [c \in Cards |-> [active |-> FALSE, prio |-> 1, paths |-> {}]]
    /\ precedenceViolated = FALSE

\* ---------------------------------------------------------------------------
\* Agent Claim Protocol (epic_lock released BEFORE board_lock verification)
\* ---------------------------------------------------------------------------

ClaimAcquireEpicWrite(a, c, ack, observedRev) ==
    /\ agentPhase[a] = "idle"
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ ~paused
    /\ status[c] = "todo"
    /\ holder[c] = "NONE"
    /\ eligible[c]
    /\ claimEpoch[c] < MaxEpoch
    /\ observedRev = queueRev
    /\ ~HasActiveCardPathOverlap(c, a)
    /\ ~HasReservedConflict(c, a)
    /\ (ack \/ ~ExistsHigherEligibleTodo(c))
    /\ LET newEpoch == claimEpoch[c] + 1
       IN
        /\ status' = [status EXCEPT ![c] = "in_progress"]
        /\ holder' = [holder EXCEPT ![c] = a]
        /\ claimEpoch' = [claimEpoch EXCEPT ![c] = newEpoch]
        /\ claimedSnap' = [claimedSnap EXCEPT ![c] = [
               active |-> TRUE,
               prio |-> priority[c],
               paths |-> cardPaths[c]
           ]]
        /\ epicLock' = a
        /\ agentPhase' = [agentPhase EXCEPT ![a] = "holding_epic"]
        /\ agentCard' = [agentCard EXCEPT ![a] = c]
        /\ agentEpoch' = [agentEpoch EXCEPT ![a] = newEpoch]
        /\ precedenceViolated' = IF (~ack /\ ExistsHigherEligibleTodo(c))
                                 THEN TRUE
                                 ELSE precedenceViolated
    /\ UNCHANGED <<priority, cardPaths, eligible, queueRev, paused, boardLock, boardReserved>>

ClaimReleaseEpicLock(a) ==
    /\ agentPhase[a] = "holding_epic"
    /\ epicLock = a
    /\ epicLock' = "NONE"
    /\ agentPhase' = [agentPhase EXCEPT ![a] = "verify_board"]
    /\ UNCHANGED <<
        status, holder, claimEpoch, priority, cardPaths, eligible, queueRev,
        paused, boardLock, boardReserved, agentCard, agentEpoch, claimedSnap,
        precedenceViolated
       >>

ClaimVerifyBoard(a) ==
    /\ agentPhase[a] = "verify_board"
    /\ epicLock /= a
    /\ boardLock = "NONE"
    /\ LET c == agentCard[a]
       IN
        IF c = "NONE" \/ agentEpoch[a] /= claimEpoch[c] \/ holder[c] /= a THEN
            \* Card was reclaimed while agent was between epic_lock and board_lock: fence out cleanly
            /\ agentPhase' = [agentPhase EXCEPT ![a] = "idle"]
            /\ agentCard' = [agentCard EXCEPT ![a] = "NONE"]
            /\ agentEpoch' = [agentEpoch EXCEPT ![a] = 0]
        ELSE IF paused \/ HasReservedConflict(c, a) THEN
            \* Post-claim linearizability rollback required under epic_lock
            /\ agentPhase' = [agentPhase EXCEPT ![a] = "rollback"]
            /\ UNCHANGED <<agentCard, agentEpoch>>
        ELSE
            /\ agentPhase' = [agentPhase EXCEPT ![a] = "active"]
            /\ UNCHANGED <<agentCard, agentEpoch>>
    /\ UNCHANGED <<
        status, holder, claimEpoch, priority, cardPaths, eligible, queueRev,
        paused, epicLock, boardLock, boardReserved, claimedSnap, precedenceViolated
       >>

ClaimRollback(a) ==
    /\ agentPhase[a] = "rollback"
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ LET c == agentCard[a]
       IN
        /\ IF c /= "NONE" /\ holder[c] = a /\ agentEpoch[a] = claimEpoch[c] THEN
               /\ status' = [status EXCEPT ![c] = "todo"]
               /\ holder' = [holder EXCEPT ![c] = "NONE"]
               /\ claimedSnap' = [claimedSnap EXCEPT ![c].active = FALSE]
           ELSE
               UNCHANGED <<status, holder, claimedSnap>>
        /\ agentPhase' = [agentPhase EXCEPT ![a] = "idle"]
        /\ agentCard' = [agentCard EXCEPT ![a] = "NONE"]
        /\ agentEpoch' = [agentEpoch EXCEPT ![a] = 0]
    /\ UNCHANGED <<
        claimEpoch, priority, cardPaths, eligible, queueRev, paused,
        epicLock, boardLock, boardReserved, precedenceViolated
       >>

\* ---------------------------------------------------------------------------
\* Release & Reclaim (with claim_epoch fencing)
\* ---------------------------------------------------------------------------

ReleaseCard(a, destStatus) ==
    /\ agentPhase[a] = "active"
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ destStatus \in {"done", "todo"}
    /\ LET c == agentCard[a]
       IN
        /\ IF c /= "NONE" /\ holder[c] = a /\ agentEpoch[a] = claimEpoch[c] THEN
               /\ status' = [status EXCEPT ![c] = destStatus]
               /\ holder' = [holder EXCEPT ![c] = "NONE"]
               /\ claimedSnap' = [claimedSnap EXCEPT ![c].active = FALSE]
           ELSE
               \* Stale zombie fenced out by claim_epoch mismatch
               UNCHANGED <<status, holder, claimedSnap>>
        /\ agentPhase' = [agentPhase EXCEPT ![a] = "idle"]
        /\ agentCard' = [agentCard EXCEPT ![a] = "NONE"]
        /\ agentEpoch' = [agentEpoch EXCEPT ![a] = 0]
    /\ UNCHANGED <<
        claimEpoch, priority, cardPaths, eligible, queueRev, paused,
        epicLock, boardLock, boardReserved, precedenceViolated
       >>

ReclaimCard(c) ==
    /\ epicLock = "NONE"
    /\ status[c] = "in_progress"
    /\ claimEpoch[c] < MaxEpoch
    /\ status' = [status EXCEPT ![c] = "todo"]
    /\ holder' = [holder EXCEPT ![c] = "NONE"]
    /\ claimEpoch' = [claimEpoch EXCEPT ![c] = claimEpoch[c] + 1]
    /\ claimedSnap' = [claimedSnap EXCEPT ![c].active = FALSE]
    /\ UNCHANGED <<
        priority, cardPaths, eligible, queueRev, paused, epicLock, boardLock,
        boardReserved, agentPhase, agentCard, agentEpoch, precedenceViolated
       >>

\* ---------------------------------------------------------------------------
\* Human Kanban Reorder (CAS), Quick Capture Top, Unclaimed Edit, Board Control
\* ---------------------------------------------------------------------------

HumanReorder(observedRev, c1, c2) ==
    /\ epicLock = "NONE"
    /\ queueRev < MaxQueueRev
    /\ observedRev = queueRev
    /\ c1 /= c2
    /\ status[c1] \in {"todo", "blocked", "deferred"}
    /\ status[c2] \in {"todo", "blocked", "deferred"}
    /\ priority[c1] /= priority[c2]
    /\ priority' = [priority EXCEPT ![c1] = priority[c2], ![c2] = priority[c1]]
    /\ queueRev' = queueRev + 1
    /\ UNCHANGED <<
        status, holder, claimEpoch, cardPaths, eligible, paused, epicLock,
        boardLock, boardReserved, agentPhase, agentCard, agentEpoch,
        claimedSnap, precedenceViolated
       >>

HumanQuickCaptureTop(c) ==
    /\ epicLock = "NONE"
    /\ queueRev < MaxQueueRev
    /\ status[c] = "deferred"
    /\ status' = [status EXCEPT ![c] = "todo"]
    /\ priority' = [k \in Cards |->
        IF k = c THEN 1
        ELSE IF status[k] \in {"todo", "blocked", "deferred"} THEN
            (IF priority[k] < 4 THEN priority[k] + 1 ELSE 4)
        ELSE priority[k]]
    /\ queueRev' = queueRev + 1
    /\ UNCHANGED <<
        holder, claimEpoch, cardPaths, eligible, paused, epicLock, boardLock,
        boardReserved, agentPhase, agentCard, agentEpoch, claimedSnap,
        precedenceViolated
       >>

HumanEditUnclaimed(c) ==
    /\ epicLock = "NONE"
    /\ c = "c1"
    /\ status[c] \in {"todo", "blocked", "deferred"}
    /\ eligible' = [eligible EXCEPT ![c] = ~eligible[c]]
    /\ UNCHANGED <<
        status, holder, claimEpoch, priority, cardPaths, queueRev, paused, epicLock,
        boardLock, boardReserved, agentPhase, agentCard, agentEpoch,
        claimedSnap, precedenceViolated
       >>

HumanTogglePause ==
    /\ boardLock = "NONE"
    /\ paused' = ~paused
    /\ UNCHANGED <<
        status, holder, claimEpoch, priority, cardPaths, eligible, queueRev,
        epicLock, boardLock, boardReserved, agentPhase, agentCard, agentEpoch,
        claimedSnap, precedenceViolated
       >>

HumanToggleReserve(p, a) ==
    /\ boardLock = "NONE"
    /\ p = "p1"
    /\ IF boardReserved[p] = "NONE" THEN
           /\ ~paused
           /\ \A q \in Paths : boardReserved[q] = "NONE"
           /\ boardReserved' = [boardReserved EXCEPT ![p] = a]
       ELSE
           /\ boardReserved' = [boardReserved EXCEPT ![p] = "NONE"]
    /\ UNCHANGED <<
        status, holder, claimEpoch, priority, cardPaths, eligible, queueRev,
        paused, epicLock, boardLock, agentPhase, agentCard, agentEpoch,
        claimedSnap, precedenceViolated
       >>

\* ---------------------------------------------------------------------------
\* Intentional Bug Injectors (Enabled ONLY when AllowBuggyRace = TRUE)
\* ---------------------------------------------------------------------------

BuggyZombieOverwrite(a) ==
    /\ AllowBuggyRace
    /\ epicLock = "NONE"
    /\ agentPhase[a] \in {"active", "rollback"}
    /\ agentCard[a] /= "NONE"
    /\ agentEpoch[a] < claimEpoch[agentCard[a]]
    /\ LET c == agentCard[a]
       IN
        /\ status' = [status EXCEPT ![c] = "done"]
        /\ holder' = [holder EXCEPT ![c] = "NONE"]
        /\ claimedSnap' = [claimedSnap EXCEPT ![c].active = FALSE]
        /\ agentPhase' = [agentPhase EXCEPT ![a] = "idle"]
        /\ agentCard' = [agentCard EXCEPT ![a] = "NONE"]
        /\ agentEpoch' = [agentEpoch EXCEPT ![a] = 0]
    /\ UNCHANGED <<
        claimEpoch, priority, cardPaths, eligible, queueRev, paused,
        epicLock, boardLock, boardReserved, precedenceViolated
       >>

BuggyNonCASReorder(c1, c2) ==
    /\ AllowBuggyRace
    /\ epicLock = "NONE"
    /\ c1 /= c2
    /\ status[c1] = "in_progress"
    /\ priority[c1] /= priority[c2]
    /\ priority' = [priority EXCEPT ![c1] = priority[c2], ![c2] = priority[c1]]
    /\ UNCHANGED <<
        status, holder, claimEpoch, cardPaths, eligible, queueRev, paused,
        epicLock, boardLock, boardReserved, agentPhase, agentCard, agentEpoch,
        claimedSnap, precedenceViolated
       >>

BuggyNestedLock(a) ==
    /\ AllowBuggyRace
    /\ epicLock = a
    /\ boardLock = "NONE"
    /\ boardLock' = a
    /\ UNCHANGED <<
        status, holder, claimEpoch, priority, cardPaths, eligible, queueRev,
        paused, epicLock, boardReserved, agentPhase, agentCard, agentEpoch,
        claimedSnap, precedenceViolated
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E a \in Agents, c \in Cards, ack \in BOOLEAN, rev \in 0..MaxQueueRev :
        ClaimAcquireEpicWrite(a, c, ack, rev)
    \/ \E a \in Agents : ClaimReleaseEpicLock(a)
    \/ \E a \in Agents : ClaimVerifyBoard(a)
    \/ \E a \in Agents : ClaimRollback(a)
    \/ \E a \in Agents, ds \in {"done", "todo"} : ReleaseCard(a, ds)
    \/ \E c \in Cards : ReclaimCard(c)
    \/ \E rev \in 0..MaxQueueRev, c1, c2 \in Cards : HumanReorder(rev, c1, c2)
    \/ \E c \in Cards : HumanQuickCaptureTop(c)
    \/ \E c \in Cards : HumanEditUnclaimed(c)
    \/ HumanTogglePause
    \/ \E p \in Paths, a \in Agents : HumanToggleReserve(p, a)
    \/ \E a \in Agents : BuggyZombieOverwrite(a)
    \/ \E c1, c2 \in Cards : BuggyNonCASReorder(c1, c2)
    \/ \E a \in Agents : BuggyNestedLock(a)

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

NoDoubleClaim ==
    /\ \A c \in Cards : (status[c] = "in_progress") <=> (holder[c] \in Agents)
    /\ \A a1, a2 \in Agents :
        (a1 /= a2
         /\ agentPhase[a1] \in {"holding_epic", "verify_board", "active"}
         /\ agentPhase[a2] \in {"holding_epic", "verify_board", "active"}
         /\ agentCard[a1] /= "NONE"
         /\ agentCard[a1] = agentCard[a2]
         /\ agentEpoch[a1] = claimEpoch[agentCard[a1]]
         /\ agentEpoch[a2] = claimEpoch[agentCard[a2]]) => FALSE

NoOverlappingActivePaths ==
    \A c1, c2 \in Cards :
        (c1 /= c2 /\ status[c1] = "in_progress" /\ status[c2] = "in_progress") =>
            (cardPaths[c1] \cap cardPaths[c2] = {})

ClaimedCardImmutable ==
    \A c \in Cards :
        (status[c] = "in_progress") =>
            /\ claimedSnap[c].active
            /\ claimedSnap[c].prio = priority[c]
            /\ claimedSnap[c].paths = cardPaths[c]

PrecedenceRespected ==
    ~precedenceViolated

NoNestedLockDeadlock ==
    \A actor \in (Agents \cup {"HUMAN"}) :
        ~(epicLock = actor /\ boardLock = actor)

ClaimEpochFencing ==
    /\ \A c \in Cards :
        (status[c] = "in_progress") =>
            /\ holder[c] \in Agents
            /\ agentCard[holder[c]] = c
            /\ agentEpoch[holder[c]] = claimEpoch[c]
            /\ agentPhase[holder[c]] \in {"holding_epic", "verify_board", "active", "rollback"}
    /\ \A a \in Agents :
        (agentPhase[a] \in {"holding_epic", "verify_board", "active", "rollback"}
         /\ agentCard[a] /= "NONE"
         /\ agentEpoch[a] = claimEpoch[agentCard[a]]) =>
            /\ status[agentCard[a]] = "in_progress"
            /\ holder[agentCard[a]] = a

====
