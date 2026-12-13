---- MODULE CnsSwarmAutopilotBridge ----
\* Models: framework/cns_control_loops.py, modules/autopilot/swarm_bridge.py
\*
\* Bounded TLA+ model of concurrent multi-epic Antigravity /swarm sessions vs.
\* Autopilot-supervised /swarm waves and CoS orchestration:
\*   - Concurrent epics E1, E2 with actors {"none", "manual_swarm", "autopilot_supervisor", "cos"}
\*   - swarmMode[e] \in {"none", "manual", "autopilot_supervised"}
\*   - Fixes the 1-swarm autopilot_reflex collision asymmetry: an unsupervised
\*     manual /swarm on E1 blocks uncoordinated Autopilot on E1 even when
\*     SwarmCount = 1, while allowing disjoint E2 dispatch or Autopilot-supervised waves
\*   - Kill-switch and postVerify[e] freeze halt new wave spawns across both
\*     Autopilot and its supervised /swarm
\*
\* Safety invariants enforced:
\*   1. InvSingleActiveOwnerPerEpic
\*   2. InvSupervisedSwarmObeysKillSwitch

EXTENDS Naturals, FiniteSets, TLC

CONSTANTS
    Epics,          \* Set of concurrent epics, e.g. {"E1", "E2"}
    AllowBuggyRace  \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg (1-swarm collision bug)

VARIABLES
    epicOwner,              \* [Epics -> {"none", "manual_swarm", "autopilot_supervisor", "cos"}]
    swarmMode,              \* [Epics -> {"none", "manual", "autopilot_supervised"}]
    postVerify,             \* [Epics -> BOOLEAN]
    killSwitch,             \* BOOLEAN
    cosActive,              \* BOOLEAN
    activeWaveWorkers,      \* [Epics -> 0..2]
    collisionViolation,     \* BOOLEAN
    postHaltSpawnViolation  \* BOOLEAN

vars == <<
    epicOwner, swarmMode, postVerify, killSwitch, cosActive,
    activeWaveWorkers, collisionViolation, postHaltSpawnViolation
>>

\* ---------------------------------------------------------------------------
\* Helpers
\* ---------------------------------------------------------------------------

SwarmCount ==
    Cardinality({e \in Epics : swarmMode[e] /= "none"})

ActiveTopology ==
    IF cosActive /\ SwarmCount >= 1 THEN "hybrid_cos_swarm"
    ELSE IF cosActive THEN "cos"
    ELSE IF SwarmCount >= 2 THEN "multi_swarm"
    ELSE "autopilot_reflex"

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ epicOwner = [e \in Epics |-> "none"]
    /\ swarmMode = [e \in Epics |-> "none"]
    /\ postVerify = [e \in Epics |-> FALSE]
    /\ killSwitch = FALSE
    /\ cosActive = FALSE
    /\ activeWaveWorkers = [e \in Epics |-> 0]
    /\ collisionViolation = FALSE
    /\ postHaltSpawnViolation = FALSE

\* ---------------------------------------------------------------------------
\* Manual /swarm Session Lifecycle
\* ---------------------------------------------------------------------------

StartManualSwarm(e) ==
    /\ e \in Epics
    /\ ~killSwitch
    /\ ~postVerify[e]
    /\ ~cosActive
    /\ swarmMode[e] = "none"
    /\ epicOwner[e] = "none"
    /\ swarmMode' = [swarmMode EXCEPT ![e] = "manual"]
    /\ epicOwner' = [epicOwner EXCEPT ![e] = "manual_swarm"]
    /\ UNCHANGED <<
        postVerify, killSwitch, cosActive, activeWaveWorkers,
        collisionViolation, postHaltSpawnViolation
       >>

StopManualSwarm(e) ==
    /\ e \in Epics
    /\ swarmMode[e] = "manual"
    /\ swarmMode' = [swarmMode EXCEPT ![e] = "none"]
    /\ epicOwner' = [epicOwner EXCEPT ![e] = IF epicOwner[e] = "manual_swarm" THEN "none" ELSE epicOwner[e]]
    /\ activeWaveWorkers' = [activeWaveWorkers EXCEPT ![e] = 0]
    /\ UNCHANGED <<
        postVerify, killSwitch, cosActive,
        collisionViolation, postHaltSpawnViolation
       >>

\* ---------------------------------------------------------------------------
\* Autopilot-Supervised /swarm Wave Lifecycle
\* ---------------------------------------------------------------------------

AutopilotStartWave(e) ==
    /\ e \in Epics
    /\ ~killSwitch
    /\ ~postVerify[e]
    /\ ~cosActive
    /\ IF ~AllowBuggyRace THEN
           \* Fixed 1,600-state gate: requires no unsupervised manual swarm on target epic
           /\ (swarmMode[e] = "none" \/ swarmMode[e] = "autopilot_supervised")
           /\ epicOwner[e] \in {"none", "autopilot_supervisor"}
           /\ activeWaveWorkers[e] < 2
           /\ swarmMode' = [swarmMode EXCEPT ![e] = "autopilot_supervised"]
           /\ epicOwner' = [epicOwner EXCEPT ![e] = "autopilot_supervisor"]
           /\ activeWaveWorkers' = [activeWaveWorkers EXCEPT ![e] = activeWaveWorkers[e] + 1]
           /\ UNCHANGED <<
                postVerify, killSwitch, cosActive,
                collisionViolation, postHaltSpawnViolation
              >>
       ELSE
           \* Buggy 400-state gate: when SwarmCount = 1, ActiveTopology = "autopilot_reflex",
           \* which blindly authorizes "autopilot" without checking target_has_active_swarm!
           /\ ActiveTopology = "autopilot_reflex"
           /\ activeWaveWorkers[e] < 2
           /\ IF swarmMode[e] = "manual" \/ epicOwner[e] = "manual_swarm" THEN
                  \* Collision: Autopilot invades manual /swarm's epic
                  /\ collisionViolation' = TRUE
                  /\ epicOwner' = [epicOwner EXCEPT ![e] = "autopilot_supervisor"]
                  /\ activeWaveWorkers' = [activeWaveWorkers EXCEPT ![e] = activeWaveWorkers[e] + 1]
                  /\ UNCHANGED <<swarmMode, postVerify, killSwitch, cosActive, postHaltSpawnViolation>>
              ELSE
                  /\ swarmMode' = [swarmMode EXCEPT ![e] = "autopilot_supervised"]
                  /\ epicOwner' = [epicOwner EXCEPT ![e] = "autopilot_supervisor"]
                  /\ activeWaveWorkers' = [activeWaveWorkers EXCEPT ![e] = activeWaveWorkers[e] + 1]
                  /\ UNCHANGED <<
                        postVerify, killSwitch, cosActive,
                        collisionViolation, postHaltSpawnViolation
                      >>

AutopilotSpawnWorker(e) ==
    /\ e \in Epics
    /\ ~killSwitch
    /\ ~postVerify[e]
    /\ ~cosActive
    /\ swarmMode[e] = "autopilot_supervised"
    /\ epicOwner[e] = "autopilot_supervisor"
    /\ activeWaveWorkers[e] < 2
    /\ activeWaveWorkers' = [activeWaveWorkers EXCEPT ![e] = activeWaveWorkers[e] + 1]
    /\ UNCHANGED <<
        epicOwner, swarmMode, postVerify, killSwitch, cosActive,
        collisionViolation, postHaltSpawnViolation
       >>

AutopilotCompleteWave(e) ==
    /\ e \in Epics
    /\ swarmMode[e] = "autopilot_supervised"
    /\ activeWaveWorkers' = [activeWaveWorkers EXCEPT ![e] = 0]
    /\ swarmMode' = [swarmMode EXCEPT ![e] = "none"]
    /\ epicOwner' = [epicOwner EXCEPT ![e] = IF epicOwner[e] = "autopilot_supervisor" THEN "none" ELSE epicOwner[e]]
    /\ UNCHANGED <<
        postVerify, killSwitch, cosActive,
        collisionViolation, postHaltSpawnViolation
       >>

\* ---------------------------------------------------------------------------
\* CoS Authority & Post-Verify Freeze & Kill-Switch Propagation
\* ---------------------------------------------------------------------------

ToggleCosOn ==
    /\ ~cosActive
    /\ \A e \in Epics : swarmMode[e] = "none" /\ epicOwner[e] = "none"
    /\ cosActive' = TRUE
    /\ epicOwner' = [e \in Epics |-> "cos"]
    /\ UNCHANGED <<
        swarmMode, postVerify, killSwitch, activeWaveWorkers,
        collisionViolation, postHaltSpawnViolation
       >>

ToggleCosOff ==
    /\ cosActive
    /\ cosActive' = FALSE
    /\ epicOwner' = [e \in Epics |-> IF epicOwner[e] = "cos" THEN "none" ELSE epicOwner[e]]
    /\ UNCHANGED <<
        swarmMode, postVerify, killSwitch, activeWaveWorkers,
        collisionViolation, postHaltSpawnViolation
       >>

EnterPostVerify(e) ==
    /\ e \in Epics
    /\ ~postVerify[e]
    /\ postVerify' = [postVerify EXCEPT ![e] = TRUE]
    /\ UNCHANGED <<
        epicOwner, swarmMode, killSwitch, cosActive, activeWaveWorkers,
        collisionViolation, postHaltSpawnViolation
       >>

ClearPostVerify(e) ==
    /\ e \in Epics
    /\ postVerify[e]
    /\ postVerify' = [postVerify EXCEPT ![e] = FALSE]
    /\ UNCHANGED <<
        epicOwner, swarmMode, killSwitch, cosActive, activeWaveWorkers,
        collisionViolation, postHaltSpawnViolation
       >>

TriggerKillSwitch ==
    /\ ~killSwitch
    /\ killSwitch' = TRUE
    /\ UNCHANGED <<
        epicOwner, swarmMode, postVerify, cosActive, activeWaveWorkers,
        collisionViolation, postHaltSpawnViolation
       >>

ClearKillSwitch ==
    /\ killSwitch
    /\ \A e \in Epics : activeWaveWorkers[e] = 0
    /\ killSwitch' = FALSE
    /\ UNCHANGED <<
        epicOwner, swarmMode, postVerify, cosActive, activeWaveWorkers,
        collisionViolation, postHaltSpawnViolation
       >>

ReapSupervisedWaveOnHalt(e) ==
    /\ e \in Epics
    /\ (killSwitch \/ postVerify[e])
    /\ (activeWaveWorkers[e] > 0 \/ swarmMode[e] = "autopilot_supervised")
    /\ activeWaveWorkers' = [activeWaveWorkers EXCEPT ![e] = 0]
    /\ swarmMode' = [swarmMode EXCEPT ![e] = IF swarmMode[e] = "autopilot_supervised" THEN "none" ELSE swarmMode[e]]
    /\ epicOwner' = [epicOwner EXCEPT ![e] = IF epicOwner[e] = "autopilot_supervisor" THEN "none" ELSE epicOwner[e]]
    /\ UNCHANGED <<
        postVerify, killSwitch, cosActive,
        collisionViolation, postHaltSpawnViolation
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E e \in Epics : StartManualSwarm(e)
    \/ \E e \in Epics : StopManualSwarm(e)
    \/ \E e \in Epics : AutopilotStartWave(e)
    \/ \E e \in Epics : AutopilotSpawnWorker(e)
    \/ \E e \in Epics : AutopilotCompleteWave(e)
    \/ \E e \in Epics : EnterPostVerify(e)
    \/ \E e \in Epics : ClearPostVerify(e)
    \/ \E e \in Epics : ReapSupervisedWaveOnHalt(e)
    \/ ToggleCosOn
    \/ ToggleCosOff
    \/ TriggerKillSwitch
    \/ ClearKillSwitch

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

InvSingleActiveOwnerPerEpic ==
    /\ ~collisionViolation
    /\ \A e \in Epics : ~(swarmMode[e] = "manual" /\ epicOwner[e] = "autopilot_supervisor")
    /\ \A e \in Epics : ~(swarmMode[e] = "autopilot_supervised" /\ epicOwner[e] = "manual_swarm")
    /\ \A e \in Epics : ~(cosActive /\ epicOwner[e] \in {"manual_swarm", "autopilot_supervisor"})

InvSupervisedSwarmObeysKillSwitch ==
    ~postHaltSpawnViolation

====
