---- MODULE EOSWorktreeRewind ----
\* Models: framework/eos_worktree.py, framework/eos_rewind.py
\*
\* Bounded TLA+ model of concurrent EOS linked-worktree claims (stamping
\* pre-claim refs and bumping claim_epoch), primary-checkout _eos/ authority
\* routing, archive-before-reset rewind protocol, stale-epoch fencing against
\* zombie worktree mutations, release merge gates, and non-nested locks.

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Agents,          \* Set of agent IDs, e.g. {"a1", "a2"}
    Cards,           \* Set of card IDs, e.g. {"c1", "c2"}
    Worktrees,       \* Set of linked worktree IDs, e.g. {"wt1", "wt2"}
    MaxEpoch,        \* Bounded max claim_epoch, e.g. 2
    AllowBuggyRace   \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    cardStatus,                   \* [Cards -> {"todo", "in_progress", "done"}]
    cardHolder,                   \* [Cards -> Agents \cup {"NONE"}]
    claimEpoch,                   \* [Cards -> 0..MaxEpoch]
    cardWorktree,                 \* [Cards -> Worktrees \cup {"NONE"}]
    preClaimRef,                  \* [Cards -> 0..MaxEpoch]
    wtDirty,                      \* [Worktrees -> BOOLEAN]
    wtMerged,                     \* [Worktrees -> BOOLEAN]
    wtLocalEosWrite,              \* [Worktrees -> BOOLEAN]
    archived,                     \* [Cards -> [0..MaxEpoch -> BOOLEAN]]
    unarchivedResetViolation,     \* BOOLEAN
    staleEpochMutationViolation,  \* BOOLEAN
    agentPhase,                   \* [Agents -> {"idle", "active"}]
    agentCard,                    \* [Agents -> Cards \cup {"NONE"}]
    agentEpoch,                   \* [Agents -> 0..MaxEpoch]
    agentWt,                      \* [Agents -> Worktrees \cup {"NONE"}]
    epicLock,                     \* Agents \cup {"NONE"}
    boardLock                     \* Agents \cup {"NONE"}

vars == <<
    cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
    wtDirty, wtMerged, wtLocalEosWrite, archived,
    unarchivedResetViolation, staleEpochMutationViolation,
    agentPhase, agentCard, agentEpoch, agentWt, epicLock, boardLock
>>

\* ---------------------------------------------------------------------------
\* Helpers
\* ---------------------------------------------------------------------------

WorktreeInUse(w) ==
    \E c \in Cards : cardStatus[c] = "in_progress" /\ cardWorktree[c] = w

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ cardStatus = [c \in Cards |-> "todo"]
    /\ cardHolder = [c \in Cards |-> "NONE"]
    /\ claimEpoch = [c \in Cards |-> 0]
    /\ cardWorktree = [c \in Cards |-> "NONE"]
    /\ preClaimRef = [c \in Cards |-> 0]
    /\ wtDirty = [w \in Worktrees |-> FALSE]
    /\ wtMerged = [w \in Worktrees |-> FALSE]
    /\ wtLocalEosWrite = [w \in Worktrees |-> FALSE]
    /\ archived = [c \in Cards |-> [e \in 0..MaxEpoch |-> FALSE]]
    /\ unarchivedResetViolation = FALSE
    /\ staleEpochMutationViolation = FALSE
    /\ agentPhase = [a \in Agents |-> "idle"]
    /\ agentCard = [a \in Agents |-> "NONE"]
    /\ agentEpoch = [a \in Agents |-> 0]
    /\ agentWt = [a \in Agents |-> "NONE"]
    /\ epicLock = "NONE"
    /\ boardLock = "NONE"

\* ---------------------------------------------------------------------------
\* Claim (primary _eos/ routing + pre-claim ref stamp + claim_epoch bump)
\* ---------------------------------------------------------------------------

ClaimCard(a, c, w) ==
    /\ agentPhase[a] = "idle"
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ cardStatus[c] = "todo"
    /\ cardHolder[c] = "NONE"
    /\ claimEpoch[c] < MaxEpoch
    /\ ~WorktreeInUse(w)
    /\ ~wtDirty[w]
    /\ LET newEpoch == claimEpoch[c] + 1
       IN
        /\ cardStatus' = [cardStatus EXCEPT ![c] = "in_progress"]
        /\ cardHolder' = [cardHolder EXCEPT ![c] = a]
        /\ claimEpoch' = [claimEpoch EXCEPT ![c] = newEpoch]
        /\ cardWorktree' = [cardWorktree EXCEPT ![c] = w]
        /\ preClaimRef' = [preClaimRef EXCEPT ![c] = newEpoch]
        /\ wtMerged' = [wtMerged EXCEPT ![w] = FALSE]
        /\ agentPhase' = [agentPhase EXCEPT ![a] = "active"]
        /\ agentCard' = [agentCard EXCEPT ![a] = c]
        /\ agentEpoch' = [agentEpoch EXCEPT ![a] = newEpoch]
        /\ agentWt' = [agentWt EXCEPT ![a] = w]
    /\ UNCHANGED <<
        wtDirty, wtLocalEosWrite, archived, unarchivedResetViolation,
        staleEpochMutationViolation, epicLock, boardLock
       >>

\* ---------------------------------------------------------------------------
\* Agent Worktree Edit & Merge (fenced by claim_epoch + primary _eos/ routing)
\* ---------------------------------------------------------------------------

AgentEditWorktree(a) ==
    /\ agentPhase[a] = "active"
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ LET c == agentCard[a]
           w == agentWt[a]
       IN
        /\ c /= "NONE"
        /\ w /= "NONE"
        /\ cardStatus[c] = "in_progress"
        /\ cardHolder[c] = a
        /\ agentEpoch[a] = claimEpoch[c]
        /\ cardWorktree[c] = w
        /\ wtDirty' = [wtDirty EXCEPT ![w] = TRUE]
        /\ wtMerged' = [wtMerged EXCEPT ![w] = FALSE]
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtLocalEosWrite, archived, unarchivedResetViolation,
        staleEpochMutationViolation, agentPhase, agentCard, agentEpoch,
        agentWt, epicLock, boardLock
       >>

AgentCommitAndMerge(a) ==
    /\ agentPhase[a] = "active"
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ LET c == agentCard[a]
           w == agentWt[a]
       IN
        /\ c /= "NONE"
        /\ w /= "NONE"
        /\ cardStatus[c] = "in_progress"
        /\ cardHolder[c] = a
        /\ agentEpoch[a] = claimEpoch[c]
        /\ cardWorktree[c] = w
        /\ wtDirty' = [wtDirty EXCEPT ![w] = FALSE]
        /\ wtMerged' = [wtMerged EXCEPT ![w] = TRUE]
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtLocalEosWrite, archived, unarchivedResetViolation,
        staleEpochMutationViolation, agentPhase, agentCard, agentEpoch,
        agentWt, epicLock, boardLock
       >>

\* ---------------------------------------------------------------------------
\* Rewind Phase A (Archive) & Phase B (Gate + Reset + Epoch Bump)
\* ---------------------------------------------------------------------------

RewindArchive(c) ==
    /\ epicLock = "NONE"
    /\ cardStatus[c] = "in_progress"
    /\ cardWorktree[c] /= "NONE"
    /\ preClaimRef[c] > 0
    /\ ~archived[c][claimEpoch[c]]
    /\ archived' = [archived EXCEPT ![c][claimEpoch[c]] = TRUE]
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtDirty, wtMerged, wtLocalEosWrite, unarchivedResetViolation,
        staleEpochMutationViolation, agentPhase, agentCard, agentEpoch,
        agentWt, epicLock, boardLock
       >>

RewindResetAndBump(c) ==
    /\ epicLock = "NONE"
    /\ boardLock = "NONE"
    /\ cardStatus[c] = "in_progress"
    /\ cardWorktree[c] /= "NONE"
    /\ preClaimRef[c] > 0
    /\ claimEpoch[c] < MaxEpoch
    /\ (~wtDirty[cardWorktree[c]] \/ archived[c][claimEpoch[c]])
    /\ LET w == cardWorktree[c]
       IN
        /\ wtDirty' = [wtDirty EXCEPT ![w] = FALSE]
        /\ wtMerged' = [wtMerged EXCEPT ![w] = FALSE]
        /\ cardStatus' = [cardStatus EXCEPT ![c] = "todo"]
        /\ cardHolder' = [cardHolder EXCEPT ![c] = "NONE"]
        /\ claimEpoch' = [claimEpoch EXCEPT ![c] = claimEpoch[c] + 1]
        /\ cardWorktree' = [cardWorktree EXCEPT ![c] = "NONE"]
        /\ preClaimRef' = [preClaimRef EXCEPT ![c] = 0]
    /\ UNCHANGED <<
        wtLocalEosWrite, archived, unarchivedResetViolation,
        staleEpochMutationViolation, agentPhase, agentCard, agentEpoch,
        agentWt, epicLock, boardLock
       >>

\* ---------------------------------------------------------------------------
\* Release Merge Gate (requires clean + merged worktree, or fences stale zombie)
\* ---------------------------------------------------------------------------

ReleaseCard(a) ==
    /\ agentPhase[a] = "active"
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ LET c == agentCard[a]
           w == agentWt[a]
       IN
        /\ IF c /= "NONE" /\ w /= "NONE" /\ cardStatus[c] = "in_progress" /\ cardHolder[c] = a /\ agentEpoch[a] = claimEpoch[c] /\ cardWorktree[c] = w THEN
               /\ ~wtDirty[w]
               /\ wtMerged[w]
               /\ cardStatus' = [cardStatus EXCEPT ![c] = "done"]
               /\ cardHolder' = [cardHolder EXCEPT ![c] = "NONE"]
               /\ cardWorktree' = [cardWorktree EXCEPT ![c] = "NONE"]
               /\ preClaimRef' = [preClaimRef EXCEPT ![c] = 0]
           ELSE
               \* Stale epoch fenced out cleanly
               UNCHANGED <<cardStatus, cardHolder, cardWorktree, preClaimRef>>
        /\ agentPhase' = [agentPhase EXCEPT ![a] = "idle"]
        /\ agentCard' = [agentCard EXCEPT ![a] = "NONE"]
        /\ agentEpoch' = [agentEpoch EXCEPT ![a] = 0]
        /\ agentWt' = [agentWt EXCEPT ![a] = "NONE"]
    /\ UNCHANGED <<
        claimEpoch, wtDirty, wtMerged, wtLocalEosWrite, archived,
        unarchivedResetViolation, staleEpochMutationViolation,
        epicLock, boardLock
       >>

\* ---------------------------------------------------------------------------
\* Non-nested Lock Steps (epic_lock vs board_lock never held together)
\* ---------------------------------------------------------------------------

AcquireEpicLock(a) ==
    /\ epicLock = "NONE"
    /\ boardLock /= a
    /\ epicLock' = a
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtDirty, wtMerged, wtLocalEosWrite, archived,
        unarchivedResetViolation, staleEpochMutationViolation,
        agentPhase, agentCard, agentEpoch, agentWt, boardLock
       >>

ReleaseEpicLock(a) ==
    /\ epicLock = a
    /\ epicLock' = "NONE"
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtDirty, wtMerged, wtLocalEosWrite, archived,
        unarchivedResetViolation, staleEpochMutationViolation,
        agentPhase, agentCard, agentEpoch, agentWt, boardLock
       >>

AcquireBoardLock(a) ==
    /\ boardLock = "NONE"
    /\ epicLock /= a
    /\ boardLock' = a
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtDirty, wtMerged, wtLocalEosWrite, archived,
        unarchivedResetViolation, staleEpochMutationViolation,
        agentPhase, agentCard, agentEpoch, agentWt, epicLock
       >>

ReleaseBoardLock(a) ==
    /\ boardLock = a
    /\ boardLock' = "NONE"
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtDirty, wtMerged, wtLocalEosWrite, archived,
        unarchivedResetViolation, staleEpochMutationViolation,
        agentPhase, agentCard, agentEpoch, agentWt, epicLock
       >>

\* ---------------------------------------------------------------------------
\* Intentional Bug Injectors (Enabled ONLY when AllowBuggyRace = TRUE)
\* ---------------------------------------------------------------------------

BuggyUnarchivedReset(c) ==
    /\ AllowBuggyRace
    /\ epicLock = "NONE"
    /\ cardStatus[c] = "in_progress"
    /\ cardWorktree[c] /= "NONE"
    /\ wtDirty[cardWorktree[c]]
    /\ ~archived[c][claimEpoch[c]]
    /\ wtDirty' = [wtDirty EXCEPT ![cardWorktree[c]] = FALSE]
    /\ unarchivedResetViolation' = TRUE
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtMerged, wtLocalEosWrite, archived, staleEpochMutationViolation,
        agentPhase, agentCard, agentEpoch, agentWt, epicLock, boardLock
       >>

BuggyStaleEpochWorktreeMutation(a) ==
    /\ AllowBuggyRace
    /\ agentPhase[a] = "active"
    /\ agentCard[a] /= "NONE"
    /\ agentWt[a] /= "NONE"
    /\ (agentEpoch[a] < claimEpoch[agentCard[a]] \/ cardHolder[agentCard[a]] /= a)
    /\ wtDirty' = [wtDirty EXCEPT ![agentWt[a]] = TRUE]
    /\ staleEpochMutationViolation' = TRUE
    /\ UNCHANGED <<
        cardStatus, cardHolder, claimEpoch, cardWorktree, preClaimRef,
        wtMerged, wtLocalEosWrite, archived, unarchivedResetViolation,
        agentPhase, agentCard, agentEpoch, agentWt, epicLock, boardLock
       >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E a \in Agents, c \in Cards, w \in Worktrees : ClaimCard(a, c, w)
    \/ \E a \in Agents : AgentEditWorktree(a)
    \/ \E a \in Agents : AgentCommitAndMerge(a)
    \/ \E c \in Cards : RewindArchive(c)
    \/ \E c \in Cards : RewindResetAndBump(c)
    \/ \E a \in Agents : ReleaseCard(a)
    \/ \E a \in Agents : AcquireEpicLock(a)
    \/ \E a \in Agents : ReleaseEpicLock(a)
    \/ \E a \in Agents : AcquireBoardLock(a)
    \/ \E a \in Agents : ReleaseBoardLock(a)
    \/ \E c \in Cards : BuggyUnarchivedReset(c)
    \/ \E a \in Agents : BuggyStaleEpochWorktreeMutation(a)

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

ArchiveBeforeReset ==
    ~unarchivedResetViolation

NoStaleEpochWorktreeMutation ==
    ~staleEpochMutationViolation

PrimaryEosAuthority ==
    \A w \in Worktrees : ~wtLocalEosWrite[w]

NoNestedLockDeadlock ==
    \A a \in Agents : ~(epicLock = a /\ boardLock = a)

====
