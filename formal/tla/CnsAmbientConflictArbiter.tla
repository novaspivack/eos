---- MODULE CnsAmbientConflictArbiter ----
\* Models: framework/cns_ambient.py
\*
\* Bounded TLA+ model of N=3 concurrent ad-hoc IDE sessions (Antigravity, Claude Code,
\* Codex, Cursor) discovering live path overlaps, negotiating splits, deterministically
\* electing at most ONE spokesperson on escalation ("one asks, all hold, answer anywhere"),
\* and unblocking all holding peers when the user answers from any chat or Dashboard.
\*
\* Safety invariants enforced:
\*   1. InvAtMostOneSpokesperson
\*   2. InvNoConcurrentConflictingWrite
\*   3. InvHoldingPeersUnblockOnAnswer

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Sessions,   \* e.g. {1, 2, 3}
    Paths,      \* e.g. {"P1", "P2"}
    BuggyFlag   \* FALSE in CnsAmbientConflictArbiter.cfg, TRUE in _Buggy.cfg

VARIABLES
    phase,            \* [Sessions -> {"idle", "leased", "negotiating", "asking", "holding", "writing", "done"}]
    leasePath,        \* [Sessions -> Paths \cup {"none"}]
    conflictState,    \* {"none", "negotiating", "escalated", "resolved"}
    conflictPath,     \* Paths \cup {"none"}
    spokesperson,     \* Sessions \cup {"none"}
    spokespersonsSet, \* SUBSET Sessions
    userAnswered,     \* BOOLEAN
    writingSessions   \* SUBSET Sessions

vars == <<
    phase, leasePath, conflictState, conflictPath,
    spokesperson, spokespersonsSet, userAnswered, writingSessions
>>

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ phase = [s \in Sessions |-> "idle"]
    /\ leasePath = [s \in Sessions |-> "none"]
    /\ conflictState = "none"
    /\ conflictPath = "none"
    /\ spokesperson = "none"
    /\ spokespersonsSet = {}
    /\ userAnswered = FALSE
    /\ writingSessions = {}

\* ---------------------------------------------------------------------------
\* Actions
\* ---------------------------------------------------------------------------

AcquireCleanLease(s, p) ==
    /\ s \in Sessions
    /\ p \in Paths
    /\ phase[s] = "idle"
    /\ (conflictState \in {"none", "resolved"} \/ p /= conflictPath)
    /\ \A t \in Sessions : t /= s => leasePath[t] /= p
    /\ phase' = [phase EXCEPT ![s] = "leased"]
    /\ leasePath' = [leasePath EXCEPT ![s] = p]
    /\ UNCHANGED <<conflictState, conflictPath, spokesperson, spokespersonsSet, userAnswered, writingSessions>>

DetectOverlap(s, p) ==
    /\ s \in Sessions
    /\ p \in Paths
    /\ phase[s] = "idle"
    /\ \E t \in Sessions : t /= s /\ leasePath[t] = p
    /\ IF conflictState = "none" THEN
           /\ conflictState' = "negotiating"
           /\ conflictPath' = p
           /\ phase' = [phase EXCEPT ![s] = "negotiating"]
           /\ leasePath' = [leasePath EXCEPT ![s] = p]
           /\ UNCHANGED <<spokesperson, spokespersonsSet, userAnswered, writingSessions>>
       ELSE IF conflictState = "negotiating" /\ conflictPath = p THEN
           /\ phase' = [phase EXCEPT ![s] = "negotiating"]
           /\ leasePath' = [leasePath EXCEPT ![s] = p]
           /\ UNCHANGED <<conflictState, conflictPath, spokesperson, spokespersonsSet, userAnswered, writingSessions>>
       ELSE IF conflictState = "escalated" /\ conflictPath = p /\ ~userAnswered THEN
           /\ phase' = [phase EXCEPT ![s] = IF s = spokesperson THEN "asking" ELSE "holding"]
           /\ leasePath' = [leasePath EXCEPT ![s] = p]
           /\ UNCHANGED <<conflictState, conflictPath, spokesperson, spokespersonsSet, userAnswered, writingSessions>>
       ELSE
           FALSE

NegotiateSelfResolve ==
    /\ conflictState = "negotiating"
    /\ \E s \in Sessions : phase[s] = "negotiating" /\ leasePath[s] = conflictPath
    /\ phase' = [t \in Sessions |-> IF phase[t] = "negotiating" THEN "idle" ELSE phase[t]]
    /\ leasePath' = [t \in Sessions |-> IF phase[t] = "negotiating" THEN "none" ELSE leasePath[t]]
    /\ conflictState' = "none"
    /\ conflictPath' = "none"
    /\ UNCHANGED <<spokesperson, spokespersonsSet, userAnswered, writingSessions>>

EscalateAndElect(s) ==
    /\ s \in Sessions
    /\ conflictState \in {"negotiating", "escalated"}
    /\ conflictPath /= "none"
    /\ leasePath[s] = conflictPath
    /\ phase[s] \in {"leased", "negotiating"}
    /\ \A t \in writingSessions : leasePath[t] /= conflictPath
    /\ ~userAnswered
    /\ IF ~BuggyFlag THEN
           LET involved == {t \in Sessions : leasePath[t] = conflictPath}
               elected == IF spokesperson /= "none"
                          THEN spokesperson
                          ELSE CHOOSE m \in involved : \A t \in involved : m <= t
           IN
           /\ conflictState' = "escalated"
           /\ spokesperson' = elected
           /\ spokespersonsSet' = {elected}
           /\ phase' = [t \in Sessions |->
                  IF t \in involved /\ phase[t] \in {"leased", "negotiating"}
                  THEN (IF t = elected THEN "asking" ELSE "holding")
                  ELSE phase[t]]
           /\ UNCHANGED <<leasePath, conflictPath, userAnswered, writingSessions>>
       ELSE
           \* Buggy racing election without board_lock: each caller elects itself!
           /\ conflictState' = "escalated"
           /\ spokesperson' = s
           /\ spokespersonsSet' = spokespersonsSet \cup {s}
           /\ phase' = [phase EXCEPT ![s] = "asking"]
           /\ UNCHANGED <<leasePath, conflictPath, userAnswered, writingSessions>>

UserAnswerAnywhere ==
    /\ conflictState = "escalated"
    /\ ~userAnswered
    /\ userAnswered' = TRUE
    /\ conflictState' = "resolved"
    /\ phase' = [t \in Sessions |->
           IF phase[t] \in {"asking", "holding", "negotiating"} THEN "leased" ELSE phase[t]]
    /\ UNCHANGED <<leasePath, conflictPath, spokesperson, spokespersonsSet, writingSessions>>

StartWrite(s) ==
    /\ s \in Sessions
    /\ phase[s] = "leased"
    /\ leasePath[s] /= "none"
    /\ ~(conflictState \in {"negotiating", "escalated"} /\ ~userAnswered /\ leasePath[s] = conflictPath)
    /\ \A t \in writingSessions : leasePath[t] /= leasePath[s]
    /\ phase' = [phase EXCEPT ![s] = "writing"]
    /\ writingSessions' = writingSessions \cup {s}
    /\ UNCHANGED <<leasePath, conflictState, conflictPath, spokesperson, spokespersonsSet, userAnswered>>

FinishWrite(s) ==
    /\ s \in Sessions
    /\ phase[s] = "writing"
    /\ phase' = [phase EXCEPT ![s] = "done"]
    /\ leasePath' = [leasePath EXCEPT ![s] = "none"]
    /\ writingSessions' = writingSessions \ {s}
    /\ UNCHANGED <<conflictState, conflictPath, spokesperson, spokespersonsSet, userAnswered>>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E s \in Sessions, p \in Paths : AcquireCleanLease(s, p)
    \/ \E s \in Sessions, p \in Paths : DetectOverlap(s, p)
    \/ NegotiateSelfResolve
    \/ \E s \in Sessions : EscalateAndElect(s)
    \/ UserAnswerAnywhere
    \/ \E s \in Sessions : StartWrite(s)
    \/ \E s \in Sessions : FinishWrite(s)

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

InvAtMostOneSpokesperson ==
    Cardinality(spokespersonsSet) <= 1

InvNoConcurrentConflictingWrite ==
    /\ (\A s1, s2 \in writingSessions :
           (s1 /= s2 /\ leasePath[s1] /= "none") => leasePath[s1] /= leasePath[s2])
    /\ ((conflictState = "escalated" /\ ~userAnswered) =>
           \A s \in writingSessions : leasePath[s] /= conflictPath)

InvHoldingPeersUnblockOnAnswer ==
    (conflictState = "resolved" /\ userAnswered) =>
        (\A s \in Sessions : phase[s] \notin {"asking", "holding", "negotiating"})

====
