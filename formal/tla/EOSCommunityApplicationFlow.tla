---- MODULE EOSCommunityApplicationFlow ----
\* Models: framework/eos_community.py
\* Also references: framework/eos_control.py, framework/eos_board.py
\*
\* Bounded TLA+ model of EOS community onboarding and member revocation:
\* - Concurrent invite minting (`create_invite` / `accept_application`),
\* - Application submit (`apply_contributor`),
\* - Invite redeem (`redeem_invite`),
\* - Leader-only accept (`accept_invite_join`) and kick/revoke (`revoke_member`),
\* - Non-leader member self-service leave (`leave_team`),
\* - Monotone `refs/eos/control` revocation merge (`merge_control_states`).

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Actors,            \* Finite actor set, e.g. {"alice", "bob"}
    Leader,            \* Leader handle, e.g. "alice"
    Nonces,            \* Finite invite/application nonce IDs, e.g. {1, 2}
    MaxControlEpoch,   \* Bounded control epoch, e.g. 2
    BuggyMode          \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    activeMembers,        \* SUBSET Actors
    activeCount,          \* [Actors -> 0..2]
    revoked,              \* SUBSET Actors (local control.json revoked_members)
    everRevoked,          \* SUBSET Actors (ghost history set for monotonicity)
    controlEpoch,         \* 0..MaxControlEpoch
    refControl,           \* [present: BOOLEAN, epoch: 0..MaxControlEpoch, revoked: SUBSET Actors]
    appStatus,            \* [Nonces -> {"none", "pending", "accepted", "declined"}]
    appApplicant,         \* [Nonces -> Actors \cup {"NONE"}]
    invStatus,            \* [Nonces -> {"none", "pending", "join_requested", "accepted", "revoked"}]
    invTarget,            \* [Nonces -> Actors \cup {"NONE"}]
    invAcceptedBy,        \* [Nonces -> Actors \cup {"NONE"}]
    nonLeaderEscalated    \* BOOLEAN (TRUE iff a non-leader ever executed accept/kick)

vars == <<
    activeMembers, activeCount, revoked, everRevoked, controlEpoch,
    refControl, appStatus, appApplicant, invStatus, invTarget,
    invAcceptedBy, nonLeaderEscalated
>>

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ activeMembers = {Leader}
    /\ activeCount = [a \in Actors |-> IF a = Leader THEN 1 ELSE 0]
    /\ revoked = {}
    /\ everRevoked = {}
    /\ controlEpoch = 0
    /\ refControl = [present |-> FALSE, epoch |-> 0, revoked |-> {}]
    /\ appStatus = [n \in Nonces |-> "none"]
    /\ appApplicant = [n \in Nonces |-> "NONE"]
    /\ invStatus = [n \in Nonces |-> "none"]
    /\ invTarget = [n \in Nonces |-> "NONE"]
    /\ invAcceptedBy = [n \in Nonces |-> "NONE"]
    /\ nonLeaderEscalated = FALSE

\* ---------------------------------------------------------------------------
\* Application & Invite Lifecycle Actions
\* ---------------------------------------------------------------------------

SubmitApplication(a, n) ==
    /\ a /= Leader
    /\ a \notin activeMembers
    /\ appStatus[n] = "none"
    /\ appStatus' = [appStatus EXCEPT ![n] = "pending"]
    /\ appApplicant' = [appApplicant EXCEPT ![n] = a]
    /\ UNCHANGED <<
        activeMembers, activeCount, revoked, everRevoked, controlEpoch,
        refControl, invStatus, invTarget, invAcceptedBy, nonLeaderEscalated
       >>

LeaderAcceptApplication(actor, n) ==
    /\ actor = Leader
    /\ appStatus[n] = "pending"
    /\ invStatus[n] = "none"
    /\ LET target == appApplicant[n]
       IN
        /\ target /= "NONE"
        /\ (~BuggyMode => (target \notin revoked /\ target \notin refControl.revoked))
        /\ appStatus' = [appStatus EXCEPT ![n] = "accepted"]
        /\ invStatus' = [invStatus EXCEPT ![n] = "pending"]
        /\ invTarget' = [invTarget EXCEPT ![n] = target]
    /\ UNCHANGED <<
        activeMembers, activeCount, revoked, everRevoked, controlEpoch,
        refControl, appApplicant, invAcceptedBy, nonLeaderEscalated
       >>

LeaderDeclineApplication(actor, n) ==
    /\ actor = Leader
    /\ appStatus[n] = "pending"
    /\ appStatus' = [appStatus EXCEPT ![n] = "declined"]
    /\ UNCHANGED <<
        activeMembers, activeCount, revoked, everRevoked, controlEpoch,
        refControl, appApplicant, invStatus, invTarget, invAcceptedBy, nonLeaderEscalated
       >>

MintDirectInvite(actor, target, n) ==
    /\ actor = Leader
    /\ target /= Leader
    /\ invStatus[n] = "none"
    /\ (~BuggyMode => (target \notin revoked /\ target \notin refControl.revoked /\ target \notin activeMembers))
    /\ invStatus' = [invStatus EXCEPT ![n] = "pending"]
    /\ invTarget' = [invTarget EXCEPT ![n] = target]
    /\ UNCHANGED <<
        activeMembers, activeCount, revoked, everRevoked, controlEpoch,
        refControl, appStatus, appApplicant, invAcceptedBy, nonLeaderEscalated
       >>

RedeemInvite(actor, n) ==
    /\ invStatus[n] = "pending"
    /\ invTarget[n] = actor
    /\ (~BuggyMode => (actor \notin revoked /\ actor \notin refControl.revoked /\ actor \notin activeMembers))
    /\ invStatus' = [invStatus EXCEPT ![n] = "join_requested"]
    /\ UNCHANGED <<
        activeMembers, activeCount, revoked, everRevoked, controlEpoch,
        refControl, appStatus, appApplicant, invTarget, invAcceptedBy, nonLeaderEscalated
       >>

LeaderAcceptInviteJoin(actor, n) ==
    /\ actor = Leader
    /\ invStatus[n] = "join_requested"
    /\ LET target == invTarget[n]
       IN
        /\ target /= "NONE"
        /\ (~BuggyMode => (target \notin revoked /\ target \notin refControl.revoked /\ target \notin activeMembers))
        /\ invStatus' = [invStatus EXCEPT ![n] = "accepted"]
        /\ invAcceptedBy' = [invAcceptedBy EXCEPT ![n] = actor]
        /\ activeMembers' = activeMembers \cup {target}
        /\ activeCount' = [activeCount EXCEPT ![target] =
            IF target \in activeMembers THEN activeCount[target] ELSE activeCount[target] + 1]
    /\ UNCHANGED <<
        revoked, everRevoked, controlEpoch, refControl, appStatus,
        appApplicant, invTarget, nonLeaderEscalated
       >>

\* ---------------------------------------------------------------------------
\* Revocation, Voluntary Leave & refs/eos/control Merge
\* ---------------------------------------------------------------------------

LeaderKickMember(actor, target) ==
    /\ actor = Leader
    /\ target /= Leader
    /\ controlEpoch < MaxControlEpoch
    /\ (target \in activeMembers \/ \E n \in Nonces : invTarget[n] = target /\ invStatus[n] \in {"pending", "join_requested"})
    /\ revoked' = revoked \cup {target}
    /\ everRevoked' = everRevoked \cup {target}
    /\ activeMembers' = activeMembers \ {target}
    /\ activeCount' = [activeCount EXCEPT ![target] = 0]
    /\ controlEpoch' = controlEpoch + 1
    /\ invStatus' = IF BuggyMode
                    THEN invStatus
                    ELSE [n \in Nonces |->
                            IF invTarget[n] = target /\ invStatus[n] \in {"pending", "join_requested"}
                            THEN "revoked"
                            ELSE invStatus[n]]
    /\ UNCHANGED <<
        refControl, appStatus, appApplicant, invTarget, invAcceptedBy, nonLeaderEscalated
       >>

MemberLeave(actor) ==
    /\ actor /= Leader
    /\ actor \in activeMembers
    /\ controlEpoch < MaxControlEpoch
    /\ revoked' = revoked \cup {actor}
    /\ everRevoked' = everRevoked \cup {actor}
    /\ activeMembers' = activeMembers \ {actor}
    /\ activeCount' = [activeCount EXCEPT ![actor] = 0]
    /\ controlEpoch' = controlEpoch + 1
    /\ invStatus' = IF BuggyMode
                    THEN invStatus
                    ELSE [n \in Nonces |->
                            IF invTarget[n] = actor /\ invStatus[n] \in {"pending", "join_requested"}
                            THEN "revoked"
                            ELSE invStatus[n]]
    /\ UNCHANGED <<
        refControl, appStatus, appApplicant, invTarget, invAcceptedBy, nonLeaderEscalated
       >>

PushControlRef ==
    /\ controlEpoch > 0 \/ revoked /= {}
    /\ refControl' = IF BuggyMode
                     THEN [present |-> TRUE, epoch |-> controlEpoch, revoked |-> revoked]
                     ELSE [
                         present |-> TRUE,
                         epoch |-> IF controlEpoch > refControl.epoch THEN controlEpoch ELSE refControl.epoch,
                         revoked |-> refControl.revoked \cup revoked
                     ]
    /\ UNCHANGED <<
        activeMembers, activeCount, revoked, everRevoked, controlEpoch,
        appStatus, appApplicant, invStatus, invTarget, invAcceptedBy, nonLeaderEscalated
       >>

PullControlRef ==
    /\ refControl.present
    /\ IF BuggyMode THEN
           \* Buggy non-monotone overwrite drops local revocations if remote epoch >= local
           /\ controlEpoch' = IF refControl.epoch >= controlEpoch THEN refControl.epoch ELSE controlEpoch
           /\ revoked' = IF refControl.epoch >= controlEpoch THEN refControl.revoked ELSE revoked
           /\ UNCHANGED <<activeMembers, activeCount, invStatus>>
       ELSE
           LET mergedRevoked == revoked \cup refControl.revoked
           IN
            /\ controlEpoch' = IF refControl.epoch > controlEpoch THEN refControl.epoch ELSE controlEpoch
            /\ revoked' = mergedRevoked
            /\ activeMembers' = activeMembers \ mergedRevoked
            /\ activeCount' = [a \in Actors |-> IF a \in mergedRevoked THEN 0 ELSE activeCount[a]]
            /\ invStatus' = [n \in Nonces |->
                                IF invTarget[n] \in mergedRevoked /\ invStatus[n] \in {"pending", "join_requested"}
                                THEN "revoked"
                                ELSE invStatus[n]]
    /\ UNCHANGED <<
        everRevoked, refControl, appStatus, appApplicant, invTarget, invAcceptedBy, nonLeaderEscalated
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E a \in Actors, n \in Nonces : SubmitApplication(a, n)
    \/ \E actor \in Actors, n \in Nonces : LeaderAcceptApplication(actor, n)
    \/ \E actor \in Actors, n \in Nonces : LeaderDeclineApplication(actor, n)
    \/ \E actor \in Actors, target \in Actors, n \in Nonces : MintDirectInvite(actor, target, n)
    \/ \E actor \in Actors, n \in Nonces : RedeemInvite(actor, n)
    \/ \E actor \in Actors, n \in Nonces : LeaderAcceptInviteJoin(actor, n)
    \/ \E actor \in Actors, target \in Actors : LeaderKickMember(actor, target)
    \/ \E actor \in Actors : MemberLeave(actor)
    \/ PushControlRef
    \/ PullControlRef

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

RevokedNeverReplaysInvite ==
    \A a \in Actors :
        (a \in everRevoked \/ a \in revoked \/ a \in refControl.revoked) => a \notin activeMembers

NonLeaderNeverAcceptsOrKicks ==
    /\ ~nonLeaderEscalated
    /\ Leader \in activeMembers
    /\ \A n \in Nonces :
        invStatus[n] = "accepted" => invAcceptedBy[n] = Leader

NoDuplicateActiveMembership ==
    \A a \in Actors :
        /\ activeCount[a] <= 1
        /\ (a \in activeMembers <=> activeCount[a] = 1)

MonotonicRevocations ==
    /\ everRevoked \subseteq revoked
    /\ refControl.revoked \subseteq everRevoked

====
