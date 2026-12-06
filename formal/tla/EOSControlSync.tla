---- MODULE EOSControlSync ----
\* Models: framework/eos_board.py
\*
\* Bounded TLA+ model of EOS multi-device board synchronization via per-user
\* orphan Git refs (refs/eos/users/<handle> + refs/eos/control), concurrent
\* Pause / Resume / Check-In transitions, fail-closed corrupt control.json,
\* archive_watermark_ts non-resurrection, and offline reservation merges.

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Clones,           \* Set of device clones, e.g. {"c1", "c2"}
    Users,            \* Set of team handles, e.g. {"alice", "bob"}
    Leader,           \* Leader handle, e.g. "alice"
    Msgs,             \* Set of message IDs, e.g. {"m1", "m2"}
    Resources,        \* Set of reservable resource IDs, e.g. {"r1"}
    MaxEpoch,         \* Bounded max pause_epoch, e.g. 2
    MaxTime,          \* Bounded max logical/wall timestamp, e.g. 2
    AllowBuggyMerge   \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    ctrl,                  \* [Clones -> ControlRecord]
    refControl,            \* RemoteControlRecord (refs/eos/control)
    localMsgs,             \* [Clones -> SUBSET MsgRecord]
    refUserMsgs,           \* [Users -> SUBSET MsgRecord] (refs/eos/users/<u_handle>)
    archiveWatermark,      \* [Clones -> 0..MaxTime]
    archivedMsgs,          \* [Clones -> SUBSET Msgs]
    localRes,              \* [Clones -> [Resources -> ResRecord]]
    refUserRes,            \* [Users -> [Resources -> ResRecord]]
    seenRes,               \* [Clones -> [Resources -> SUBSET ResKey]]
    localClaimed,          \* [Clones -> BOOLEAN] (active card claim on clone)
    checkins,              \* [Clones -> SUBSET Users]
    pauseWinsViolated,     \* BOOLEAN
    pausedClaimViolated,   \* BOOLEAN
    crossUserTampered      \* BOOLEAN

vars == <<
    ctrl, refControl, localMsgs, refUserMsgs, archiveWatermark,
    archivedMsgs, localRes, refUserRes, seenRes, localClaimed, checkins,
    pauseWinsViolated, pausedClaimViolated, crossUserTampered
>>

\* ---------------------------------------------------------------------------
\* Type Helpers (strictly homogeneous record shapes for TLC)
\* ---------------------------------------------------------------------------

EmptyCtrlId == [clone |-> "NONE", epoch |-> 0, paused |-> FALSE]

InitCtrl == [
    paused |-> FALSE,
    corrupted |-> FALSE,
    epoch |-> 0,
    ts |-> 0,
    controlId |-> EmptyCtrlId,
    supersedes |-> EmptyCtrlId
]

InitRefControl == [
    present |-> FALSE,
    paused |-> FALSE,
    corrupted |-> FALSE,
    epoch |-> 0,
    ts |-> 0,
    controlId |-> EmptyCtrlId,
    supersedes |-> EmptyCtrlId
]

EmptyRes == [active |-> FALSE, owner |-> "NONE", createdAt |-> 0]

MsgOwner(m) == IF m = "m1" THEN Leader ELSE "bob"

CloneUser(c) == IF c = "c1" THEN Leader ELSE "bob"

CloneClock(c) == IF c = "c1" THEN 1 ELSE 2

UserRank(u) == IF u = Leader THEN 1 ELSE 2

CtrlTieBreak(a, b) ==
    IF a.ts /= b.ts THEN (IF a.ts > b.ts THEN a ELSE b)
    ELSE IF a.paused /= b.paused THEN (IF a.paused THEN a ELSE b)
    ELSE IF a.controlId.clone = Leader THEN a
    ELSE b

MergeControl(a, b) ==
    LET aCorrupt == a.corrupted /\ a.paused
        bCorrupt == b.corrupted /\ b.paused
    IN
    IF aCorrupt /\ ~bCorrupt THEN a
    ELSE IF bCorrupt /\ ~aCorrupt THEN b
    ELSE IF aCorrupt /\ bCorrupt THEN CtrlTieBreak(a, b)
    ELSE IF AllowBuggyMerge THEN
        \* Buggy naive LWW timestamp merge: higher wall-clock ts overwrites Pause!
        IF b.ts > a.ts THEN b
        ELSE IF a.ts > b.ts THEN a
        ELSE IF a.paused /= b.paused THEN (IF a.paused THEN a ELSE b)
        ELSE CtrlTieBreak(a, b)
    ELSE
        \* Causal lattice from framework/eos_board.py merge_control_states:
        IF a.epoch /= b.epoch THEN (IF a.epoch > b.epoch THEN a ELSE b)
        ELSE IF a.supersedes.clone /= "NONE" /\ a.supersedes = b.controlId /\ ~(b.supersedes = a.controlId) THEN a
        ELSE IF b.supersedes.clone /= "NONE" /\ b.supersedes = a.controlId /\ ~(a.supersedes = b.controlId) THEN b
        ELSE IF a.paused /= b.paused THEN (IF a.paused THEN a ELSE b)
        ELSE CtrlTieBreak(a, b)

MergeRes(lRes, rRes) ==
    IF ~lRes.active /\ ~rRes.active THEN lRes
    ELSE IF lRes.active /\ ~rRes.active THEN lRes
    ELSE IF ~lRes.active /\ rRes.active THEN rRes
    ELSE IF lRes.createdAt < rRes.createdAt THEN lRes
    ELSE IF rRes.createdAt < lRes.createdAt THEN rRes
    ELSE IF UserRank(lRes.owner) <= UserRank(rRes.owner) THEN lRes
    ELSE rRes

ConcurrentPauseOverwritten(a, b, merged) ==
    LET neitherCorrupt == ~(a.corrupted /\ a.paused) /\ ~(b.corrupted /\ b.paused)
        neitherSup == ~(a.supersedes.clone /= "NONE" /\ a.supersedes = b.controlId)
                      /\ ~(b.supersedes.clone /= "NONE" /\ b.supersedes = a.controlId)
    IN
    neitherCorrupt /\ neitherSup /\ ~merged.paused /\
    (   (a.epoch = b.epoch /\ a.paused /= b.paused)
     \/ (a.epoch > b.epoch /\ a.paused)
     \/ (b.epoch > a.epoch /\ b.paused))

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ ctrl = [c \in Clones |-> InitCtrl]
    /\ refControl = InitRefControl
    /\ localMsgs = [c \in Clones |-> {}]
    /\ refUserMsgs = [u \in Users |-> {}]
    /\ archiveWatermark = [c \in Clones |-> 0]
    /\ archivedMsgs = [c \in Clones |-> {}]
    /\ localRes = [c \in Clones |-> [r \in Resources |-> EmptyRes]]
    /\ refUserRes = [u \in Users |-> [r \in Resources |-> EmptyRes]]
    /\ seenRes = [c \in Clones |-> [r \in Resources |-> {}]]
    /\ localClaimed = [c \in Clones |-> FALSE]
    /\ checkins = [c \in Clones |-> {}]
    /\ pauseWinsViolated = FALSE
    /\ pausedClaimViolated = FALSE
    /\ crossUserTampered = FALSE

\* ---------------------------------------------------------------------------
\* Control Actions (Pause / Resume / Corrupt / CheckIn / Control Ref Sync)
\* ---------------------------------------------------------------------------

PauseBoard(c) ==
    /\ ctrl[c].epoch < MaxEpoch
    /\ LET newEpoch == ctrl[c].epoch + 1
           newCid == [clone |-> c, epoch |-> newEpoch, paused |-> TRUE]
       IN
        ctrl' = [ctrl EXCEPT ![c] = [
            paused |-> TRUE,
            corrupted |-> FALSE,
            epoch |-> newEpoch,
            ts |-> CloneClock(c),
            controlId |-> newCid,
            supersedes |-> ctrl[c].controlId
        ]]
    /\ UNCHANGED <<
        refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

ResumeBoard(c) ==
    /\ ctrl[c].paused
    /\ ~ctrl[c].corrupted
    /\ ctrl[c].epoch < MaxEpoch
    /\ LET newEpoch == ctrl[c].epoch + 1
           newCid == [clone |-> c, epoch |-> newEpoch, paused |-> FALSE]
       IN
        ctrl' = [ctrl EXCEPT ![c] = [
            paused |-> FALSE,
            corrupted |-> FALSE,
            epoch |-> newEpoch,
            ts |-> CloneClock(c),
            controlId |-> newCid,
            supersedes |-> ctrl[c].controlId
        ]]
    /\ UNCHANGED <<
        refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

CorruptControlFile(c) ==
    /\ c = "c1"
    /\ ~ctrl[c].corrupted
    \* Fail-closed: corrupt control.json forces paused = TRUE, corrupted = TRUE
    /\ ctrl' = [ctrl EXCEPT ![c].paused = TRUE, ![c].corrupted = TRUE]
    /\ UNCHANGED <<
        refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

CheckInWhilePaused(c) ==
    \* Check-in replies remain live while paused = TRUE
    /\ ctrl[c].paused
    /\ LET u == CloneUser(c)
       IN checkins' = [checkins EXCEPT ![c] = checkins[c] \cup {u}]
    /\ UNCHANGED <<
        ctrl, refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, pauseWinsViolated, pausedClaimViolated,
        crossUserTampered
       >>

PushControlRef(c) ==
    /\ ctrl[c].controlId.clone /= "NONE"
    /\ refControl' = [
        present |-> TRUE,
        paused |-> ctrl[c].paused,
        corrupted |-> ctrl[c].corrupted,
        epoch |-> ctrl[c].epoch,
        ts |-> ctrl[c].ts,
        controlId |-> ctrl[c].controlId,
        supersedes |-> ctrl[c].supersedes
       ]
    /\ UNCHANGED <<
        ctrl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

PullControlRef(c) ==
    /\ refControl.present
    /\ LET remote == [
               paused |-> refControl.paused,
               corrupted |-> refControl.corrupted,
               epoch |-> refControl.epoch,
               ts |-> refControl.ts,
               controlId |-> refControl.controlId,
               supersedes |-> refControl.supersedes
              ]
           merged == MergeControl(ctrl[c], remote)
       IN
        /\ ctrl' = [ctrl EXCEPT ![c] = merged]
        /\ pauseWinsViolated' = IF ConcurrentPauseOverwritten(ctrl[c], remote, merged)
                                THEN TRUE
                                ELSE pauseWinsViolated
    /\ UNCHANGED <<
        refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, checkins, pausedClaimViolated,
        crossUserTampered
       >>

\* ---------------------------------------------------------------------------
\* Claims, Reservations, Messages, Archives, and Per-User Ref Sync
\* ---------------------------------------------------------------------------

NewReservation(c, r) ==
    /\ ~ctrl[c].paused
    /\ ~localRes[c][r].active
    /\ LET u == CloneUser(c)
           t == CloneClock(c)
       IN
        /\ localRes' = [localRes EXCEPT ![c][r] = [active |-> TRUE, owner |-> u, createdAt |-> t]]
        /\ seenRes' = [seenRes EXCEPT ![c][r] = seenRes[c][r] \cup {[owner |-> u, createdAt |-> t]}]
    /\ UNCHANGED <<
        ctrl, refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        refUserRes, localClaimed, checkins, pauseWinsViolated, pausedClaimViolated,
        crossUserTampered
       >>

Unreserve(c, r) ==
    \* Unreserve remains live even while paused = TRUE
    /\ LET u == CloneUser(c)
       IN
        /\ localRes[c][r].active
        /\ localRes[c][r].owner = u
        /\ localRes' = [localRes EXCEPT ![c][r] = EmptyRes]
        /\ seenRes' = [seenRes EXCEPT ![c][r] = {}]
        /\ refUserRes' = IF refUserRes[u][r].active /\ refUserRes[u][r].owner = u
                         THEN [refUserRes EXCEPT ![u][r] = EmptyRes]
                         ELSE refUserRes
    /\ UNCHANGED <<
        ctrl, refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localClaimed, checkins, pauseWinsViolated, pausedClaimViolated, crossUserTampered
       >>

PostMessage(c, m) ==
    /\ LET u == CloneUser(c)
           t == CloneClock(c)
       IN
        /\ MsgOwner(m) = u
        /\ t > archiveWatermark[c]
        /\ m \notin archivedMsgs[c]
        /\ ~(\E existing \in localMsgs[c] : existing.id = m)
        /\ localMsgs' = [localMsgs EXCEPT ![c] = localMsgs[c] \cup {[id |-> m, author |-> u, ts |-> t]}]
    /\ UNCHANGED <<
        ctrl, refControl, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

ArchiveMessages(c) ==
    /\ ~ctrl[c].paused
    /\ localMsgs[c] /= {}
    /\ LET maxTs == CHOOSE t \in {msg.ts : msg \in localMsgs[c]} :
                        \A msg \in localMsgs[c] : msg.ts <= t
           newWm == IF maxTs > archiveWatermark[c] THEN maxTs ELSE archiveWatermark[c]
           ids == {msg.id : msg \in localMsgs[c]}
       IN
        /\ archiveWatermark' = [archiveWatermark EXCEPT ![c] = newWm]
        /\ archivedMsgs' = [archivedMsgs EXCEPT ![c] = archivedMsgs[c] \cup ids]
        /\ localMsgs' = [localMsgs EXCEPT ![c] = {}]
    /\ UNCHANGED <<
        ctrl, refControl, refUserMsgs, localRes, refUserRes, seenRes,
        localClaimed, checkins, pauseWinsViolated, pausedClaimViolated, crossUserTampered
       >>
    \* Also update claim actions below

ClaimCard(c) ==
    /\ ~ctrl[c].paused
    /\ ~localClaimed[c]
    /\ localClaimed' = [localClaimed EXCEPT ![c] = TRUE]
    /\ UNCHANGED <<
        ctrl, refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

ReleaseClaim(c) ==
    /\ localClaimed[c]
    /\ localClaimed' = [localClaimed EXCEPT ![c] = FALSE]
    /\ UNCHANGED <<
        ctrl, refControl, localMsgs, refUserMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

PushUserShard(c, u) ==
    /\ LET ownMsgs == {msg \in localMsgs[c] : msg.author = u}
       IN refUserMsgs' = [refUserMsgs EXCEPT ![u] = refUserMsgs[u] \cup ownMsgs]
    /\ refUserRes' = [refUserRes EXCEPT ![u] = [r \in Resources |->
        IF localRes[c][r].active /\ localRes[c][r].owner = u
        THEN localRes[c][r]
        ELSE refUserRes[u][r]]]
    /\ UNCHANGED <<
        ctrl, refControl, localMsgs, archiveWatermark, archivedMsgs,
        localRes, seenRes, localClaimed, checkins, pauseWinsViolated, pausedClaimViolated,
        crossUserTampered
       >>

SpoofUserShard(uBad, uVictim, m) ==
    \* Adversarial peer injects a message claiming uVictim's authorship into refs/eos/users/<uBad>
    /\ uBad /= uVictim
    /\ MsgOwner(m) = uVictim
    /\ refUserMsgs' = [refUserMsgs EXCEPT ![uBad] =
        refUserMsgs[uBad] \cup {[id |-> m, author |-> uVictim, ts |-> MaxTime]}]
    /\ UNCHANGED <<
        ctrl, refControl, localMsgs, archiveWatermark, archivedMsgs,
        localRes, refUserRes, seenRes, localClaimed, checkins, pauseWinsViolated,
        pausedClaimViolated, crossUserTampered
       >>

SyncUserShard(c, u) ==
    /\ LET validMsgs == {
               msg \in refUserMsgs[u] :
                   /\ msg.author = u
                   /\ msg.ts > archiveWatermark[c]
                   /\ msg.id \notin archivedMsgs[c]
                   /\ ~(\E lm \in localMsgs[c] : lm.id = msg.id)
           }
           newLocalRes == [r \in Resources |->
               IF refUserRes[u][r].active /\ refUserRes[u][r].owner = u
               THEN MergeRes(localRes[c][r], refUserRes[u][r])
               ELSE localRes[c][r]
              ]
           newSeenRes == [r \in Resources |->
               IF refUserRes[u][r].active /\ refUserRes[u][r].owner = u
               THEN seenRes[c][r] \cup {[owner |-> refUserRes[u][r].owner, createdAt |-> refUserRes[u][r].createdAt]}
               ELSE seenRes[c][r]
              ]
       IN
        /\ localMsgs' = [localMsgs EXCEPT ![c] = localMsgs[c] \cup validMsgs]
        /\ localRes' = [localRes EXCEPT ![c] = newLocalRes]
        /\ seenRes' = [seenRes EXCEPT ![c] = newSeenRes]
        /\ crossUserTampered' = IF \E msg \in validMsgs : msg.author /= u
                                THEN TRUE
                                ELSE crossUserTampered
    /\ UNCHANGED <<
        ctrl, refControl, refUserMsgs, archiveWatermark, archivedMsgs,
        refUserRes, localClaimed, checkins, pauseWinsViolated, pausedClaimViolated
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E c \in Clones : PauseBoard(c)
    \/ \E c \in Clones : ResumeBoard(c)
    \/ \E c \in Clones : CorruptControlFile(c)
    \/ \E c \in Clones : CheckInWhilePaused(c)
    \/ \E c \in Clones : PushControlRef(c)
    \/ \E c \in Clones : PullControlRef(c)
    \/ \E c \in Clones, r \in Resources : NewReservation(c, r)
    \/ \E c \in Clones, r \in Resources : Unreserve(c, r)
    \/ \E c \in Clones, m \in Msgs : PostMessage(c, m)
    \/ \E c \in Clones : ArchiveMessages(c)
    \/ \E c \in Clones : ClaimCard(c)
    \/ \E c \in Clones : ReleaseClaim(c)
    \/ \E c \in Clones, u \in Users : PushUserShard(c, u)
    \/ \E u1, u2 \in Users, m \in Msgs : SpoofUserShard(u1, u2, m)
    \/ \E c \in Clones, u \in Users : SyncUserShard(c, u)

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

PauseBeatsConcurrentResume ==
    /\ ~pauseWinsViolated
    /\ \A c \in Clones : ctrl[c].corrupted => ctrl[c].paused

PausedBlocksNewClaims ==
    /\ ~pausedClaimViolated
    /\ \A c \in Clones : ctrl[c].corrupted => ctrl[c].paused

SingleWinnerReservation ==
    /\ \A c \in Clones, r \in Resources :
        localRes[c][r].active => localRes[c][r].owner \in Users
    /\ \A c1, c2 \in Clones, r \in Resources :
        (seenRes[c1][r] /= {} /\ seenRes[c1][r] = seenRes[c2][r]) =>
            localRes[c1][r] = localRes[c2][r]

NoCrossUserMessageTamper ==
    /\ ~crossUserTampered
    /\ \A c \in Clones : \A msg \in localMsgs[c] :
        /\ msg.id \notin archivedMsgs[c]
        /\ msg.ts > archiveWatermark[c]
        /\ msg.author = MsgOwner(msg.id)

====
