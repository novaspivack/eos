---- MODULE CnsChainFollowOnLifecycle ----
\* Models: framework/cns_chain.py, framework/cns_followon.py
\*
\* Bounded TLA+ model of SwarmCNS v2.3.0 Single-Orchestrator Background Swarm
\* Chains and Structured Follow-On Ledger lifecycle under concurrent actors:
\*   - Sidecar `chain tick` (`pending -> launching -> running`) with brief
\*     `chain_lock` release before worktree/trampoline spawn
\*   - Post-approval manifest drift detection (`approved.json` vs draft SHA-256)
\*   - Stream completion emitting a blocking `decision` follow-on vs. `BLOCKED`
\*     sentinel / stream failure cascade halt
\*   - Concurrent human decision answer from Chat or Dashboard vs. attempted
\*     MCP agent spoof (`HUMAN_ONLY_ESCAPE_TOOLS` wall)
\*   - Global kill-switch preemption (`cancel_chain` / `kill_switch`)
\*   - Concurrent `promote` race between Autopilot and Chat/Dashboard
\*     (`followon_lock` double-checked idempotency)
\*
\* Safety invariants enforced:
\*   1. NoLaunchAfterKillSwitch
\*   2. NoLaunchOnBlockedUpstream
\*   3. NoLaunchOnDriftedManifest
\*   4. ConcurrencyCapRespected
\*   5. DecisionUnblocksOnlyAfterHumanAnswer
\*   6. NoAgentDecisionSpoof
\*   7. SingleFollowOnResolution
\*   8. NoDoublePromote

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Streams,        \* e.g. {1, 2, 3} (1, 2 independent; 3 depends on 1)
    MaxConcurrent,  \* e.g. 2
    BuggyFlag       \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    streamState,            \* [Streams -> {"pending", "awaiting_decision", "launching", "running", "completed", "blocked", "cancelled"}]
    upstreamBlocked,        \* [Streams -> BOOLEAN] (sentinel BLOCKED or upstream blocked)
    killSwitch,             \* BOOLEAN
    manifestDrifted,        \* BOOLEAN
    decisionState,          \* {"none", "open", "answered"}
    decisionActor,          \* {"none", "human", "agent_spoof"}
    decisionResolveCount,   \* 0..3
    promoState,             \* {"none", "open", "carded"}
    promoInFlight,          \* [{"autopilot", "human_ui"} -> BOOLEAN]
    promotedCardCount,      \* 0..3
    badLaunchAfterKill,     \* BOOLEAN
    badLaunchOnBlocked,     \* BOOLEAN
    badLaunchOnDrift,       \* BOOLEAN
    badDecisionBypass,      \* BOOLEAN
    agentSpoofSucceeded     \* BOOLEAN

vars == <<
    streamState, upstreamBlocked, killSwitch, manifestDrifted,
    decisionState, decisionActor, decisionResolveCount,
    promoState, promoInFlight, promotedCardCount,
    badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
    badDecisionBypass, agentSpoofSucceeded
>>

PromoActors == {"autopilot", "human_ui"}

\* Stream 3 depends on Stream 1; Streams 1 and 2 have no stream upstream (0).
UpstreamOf(s) == IF s = 3 THEN 1 ELSE 0

ActiveCount ==
    Cardinality({s \in Streams : streamState[s] \in {"launching", "running"}})

HasBlockedDep(s) ==
    \/ upstreamBlocked[s]
    \/ (IF UpstreamOf(s) /= 0 THEN streamState[UpstreamOf(s)] \in {"blocked", "cancelled"} ELSE FALSE)
    \/ \E t \in Streams : streamState[t] = "blocked"

UpstreamReady(s) ==
    /\ ~HasBlockedDep(s)
    /\ (IF UpstreamOf(s) /= 0 THEN streamState[UpstreamOf(s)] = "completed" ELSE TRUE)
    /\ ~(s = 3 /\ decisionState = "open")

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ streamState = [s \in Streams |-> "pending"]
    /\ upstreamBlocked = [s \in Streams |-> FALSE]
    /\ killSwitch = FALSE
    /\ manifestDrifted = FALSE
    /\ decisionState = "none"
    /\ decisionActor = "none"
    /\ decisionResolveCount = 0
    /\ promoState = "open"
    /\ promoInFlight = [a \in PromoActors |-> FALSE]
    /\ promotedCardCount = 0
    /\ badLaunchAfterKill = FALSE
    /\ badLaunchOnBlocked = FALSE
    /\ badLaunchOnDrift = FALSE
    /\ badDecisionBypass = FALSE
    /\ agentSpoofSucceeded = FALSE

\* ---------------------------------------------------------------------------
\* Sidecar `chain tick` Launch & Trampoline Lifecycle
\* ---------------------------------------------------------------------------

TickClaimLaunchSlot(s) ==
    /\ s \in Streams
    /\ streamState[s] \in {"pending", "awaiting_decision"}
    /\ IF ~BuggyFlag THEN
           /\ ~killSwitch
           /\ ~manifestDrifted
           /\ UpstreamReady(s)
           /\ ActiveCount < MaxConcurrent
           /\ streamState' = [streamState EXCEPT ![s] = "launching"]
           /\ UNCHANGED <<
                upstreamBlocked, killSwitch, manifestDrifted,
                decisionState, decisionActor, decisionResolveCount,
                promoState, promoInFlight, promotedCardCount,
                badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
                badDecisionBypass, agentSpoofSucceeded
              >>
       ELSE
           \* Buggy mode: skips kill-switch/drift/blocked/decision/concurrency checks
           /\ (IF UpstreamOf(s) /= 0 THEN streamState[UpstreamOf(s)] \in {"completed", "blocked"} ELSE TRUE)
           /\ streamState' = [streamState EXCEPT ![s] = "launching"]
           /\ badLaunchAfterKill' = (badLaunchAfterKill \/ killSwitch)
           /\ badLaunchOnBlocked' = (badLaunchOnBlocked \/ HasBlockedDep(s))
           /\ badLaunchOnDrift' = (badLaunchOnDrift \/ manifestDrifted)
           /\ badDecisionBypass' = (badDecisionBypass \/ (s = 3 /\ decisionState = "open"))
           /\ UNCHANGED <<
                upstreamBlocked, killSwitch, manifestDrifted,
                decisionState, decisionActor, decisionResolveCount,
                promoState, promoInFlight, promotedCardCount,
                agentSpoofSucceeded
              >>

TrampolineStartRunning(s) ==
    /\ s \in Streams
    /\ streamState[s] = "launching"
    /\ ~killSwitch
    /\ ~manifestDrifted
    /\ streamState' = [streamState EXCEPT ![s] = "running"]
    /\ UNCHANGED <<
        upstreamBlocked, killSwitch, manifestDrifted,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

StreamCompleteClean(s) ==
    /\ s \in Streams
    /\ streamState[s] = "running"
    /\ streamState' = [streamState EXCEPT ![s] = "completed"]
    /\ UNCHANGED <<
        upstreamBlocked, killSwitch, manifestDrifted,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

StreamCompleteWithDecision(s) ==
    /\ s \in Streams
    /\ s = 1
    /\ streamState[s] = "running"
    /\ decisionState = "none"
    /\ streamState' = [t \in Streams |->
           IF t = s THEN "completed"
           ELSE IF t = 3 /\ streamState[t] = "pending" THEN "awaiting_decision"
           ELSE streamState[t]]
    /\ decisionState' = "open"
    /\ UNCHANGED <<
        upstreamBlocked, killSwitch, manifestDrifted,
        decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

StreamFailOrBlocked(s) ==
    /\ s \in Streams
    /\ streamState[s] = "running"
    /\ streamState' = [streamState EXCEPT ![s] = "blocked"]
    /\ UNCHANGED <<
        upstreamBlocked, killSwitch, manifestDrifted,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

SentinelTurnsBlocked(s) ==
    /\ s \in Streams
    /\ streamState[s] \in {"pending", "awaiting_decision"}
    /\ ~upstreamBlocked[s]
    /\ upstreamBlocked' = [upstreamBlocked EXCEPT ![s] = TRUE]
    /\ UNCHANGED <<
        streamState, killSwitch, manifestDrifted,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

\* ---------------------------------------------------------------------------
\* Manifest Drift, Kill-Switch & Decision Resolution (Human vs. Agent Spoof)
\* ---------------------------------------------------------------------------

TamperManifestDrift ==
    /\ ~manifestDrifted
    /\ manifestDrifted' = TRUE
    /\ UNCHANGED <<
        streamState, upstreamBlocked, killSwitch,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

TriggerKillSwitch ==
    /\ ~killSwitch
    /\ killSwitch' = TRUE
    /\ UNCHANGED <<
        streamState, upstreamBlocked, manifestDrifted,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

ReapActiveStreamOnKillSwitch(s) ==
    /\ s \in Streams
    /\ killSwitch
    /\ streamState[s] \in {"launching", "running"}
    /\ streamState' = [streamState EXCEPT ![s] = "cancelled"]
    /\ UNCHANGED <<
        upstreamBlocked, killSwitch, manifestDrifted,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

HumanAnswerDecision ==
    /\ decisionState = "open"
    /\ decisionResolveCount < 2
    /\ decisionState' = "answered"
    /\ decisionActor' = "human"
    /\ decisionResolveCount' = decisionResolveCount + 1
    /\ streamState' = [s \in Streams |->
           IF streamState[s] = "awaiting_decision" /\ ~killSwitch /\ ~HasBlockedDep(s)
           THEN "pending"
           ELSE streamState[s]]
    /\ UNCHANGED <<
        upstreamBlocked, killSwitch, manifestDrifted,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

AgentSpoofDecision ==
    /\ BuggyFlag
    /\ decisionState = "open"
    /\ decisionResolveCount < 2
    /\ decisionState' = "answered"
    /\ decisionActor' = "agent_spoof"
    /\ decisionResolveCount' = decisionResolveCount + 1
    /\ agentSpoofSucceeded' = TRUE
    /\ UNCHANGED <<
        streamState, upstreamBlocked, killSwitch, manifestDrifted,
        promoState, promoInFlight, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass
       >>

\* ---------------------------------------------------------------------------
\* Concurrent `promote` Race: Autopilot vs. Chat/Dashboard
\* ---------------------------------------------------------------------------

BeginPromote(a) ==
    /\ a \in PromoActors
    /\ ~promoInFlight[a]
    /\ promoState = "open"
    /\ promoInFlight' = [promoInFlight EXCEPT ![a] = TRUE]
    /\ UNCHANGED <<
        streamState, upstreamBlocked, killSwitch, manifestDrifted,
        decisionState, decisionActor, decisionResolveCount,
        promoState, promotedCardCount,
        badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
        badDecisionBypass, agentSpoofSucceeded
       >>

CommitPromote(a) ==
    /\ a \in PromoActors
    /\ promoInFlight[a]
    /\ promotedCardCount < 2
    /\ IF ~BuggyFlag THEN
           \* Double-checked idempotency under followon_lock
           /\ IF promoState = "open" THEN
                  /\ promoState' = "carded"
                  /\ promotedCardCount' = promotedCardCount + 1
              ELSE
                  UNCHANGED <<promoState, promotedCardCount>>
           /\ promoInFlight' = [promoInFlight EXCEPT ![a] = FALSE]
           /\ UNCHANGED <<
                streamState, upstreamBlocked, killSwitch, manifestDrifted,
                decisionState, decisionActor, decisionResolveCount,
                badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
                badDecisionBypass, agentSpoofSucceeded
              >>
       ELSE
           \* Buggy mode: commits card creation without re-checking status == "carded"
           /\ promoState' = "carded"
           /\ promotedCardCount' = promotedCardCount + 1
           /\ promoInFlight' = [promoInFlight EXCEPT ![a] = FALSE]
           /\ UNCHANGED <<
                streamState, upstreamBlocked, killSwitch, manifestDrifted,
                decisionState, decisionActor, decisionResolveCount,
                badLaunchAfterKill, badLaunchOnBlocked, badLaunchOnDrift,
                badDecisionBypass, agentSpoofSucceeded
              >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E s \in Streams : TickClaimLaunchSlot(s)
    \/ \E s \in Streams : TrampolineStartRunning(s)
    \/ \E s \in Streams : StreamCompleteClean(s)
    \/ \E s \in Streams : StreamCompleteWithDecision(s)
    \/ \E s \in Streams : StreamFailOrBlocked(s)
    \/ \E s \in Streams : SentinelTurnsBlocked(s)
    \/ \E s \in Streams : ReapActiveStreamOnKillSwitch(s)
    \/ TamperManifestDrift
    \/ TriggerKillSwitch
    \/ HumanAnswerDecision
    \/ AgentSpoofDecision
    \/ \E a \in PromoActors : BeginPromote(a)
    \/ \E a \in PromoActors : CommitPromote(a)

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

NoLaunchAfterKillSwitch ==
    ~badLaunchAfterKill

NoLaunchOnBlockedUpstream ==
    /\ ~badLaunchOnBlocked
    /\ \A s \in Streams :
           IF UpstreamOf(s) /= 0
           THEN streamState[UpstreamOf(s)] = "blocked" =>
                    streamState[s] \notin {"launching", "running", "completed"}
           ELSE TRUE

NoLaunchOnDriftedManifest ==
    ~badLaunchOnDrift

ConcurrencyCapRespected ==
    ActiveCount <= MaxConcurrent

DecisionUnblocksOnlyAfterHumanAnswer ==
    /\ ~badDecisionBypass
    /\ (decisionState = "open" =>
           streamState[3] \notin {"launching", "running", "completed"})

NoAgentDecisionSpoof ==
    /\ ~agentSpoofSucceeded
    /\ (decisionState = "answered" => decisionActor = "human")

SingleFollowOnResolution ==
    decisionResolveCount <= 1

NoDoublePromote ==
    promotedCardCount <= 1

====
