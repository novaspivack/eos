---- MODULE EOSStaleLockRace ----
\* Models: framework/eos_doctor.py, framework/eos_worktree.py
\*
\* Bounded TLA+ model of DOC-18 stale Git lockfile remediation
\* (`eos doctor --fix-stale-locks`) racing against concurrent `git` writers,
\* external lock replacement, and symlink/hardlink substitution.
\*
\* Fixed protocol enforces:
\*   1. Explicit `--fix-stale-locks` flag (`docFlag = TRUE`).
\*   2. Symlink/hardlink rejection (`~lockSymlinkOrHardlink`).
\*   3. Stale-age >= 120s (`lockStale`) and zero active writer (`lockOwner = "STALE"`).
\*   4. TOCTOU O_NOFOLLOW open + fstat inode match + writer re-check before unlink.
\*
\* Buggy mode (`AllowBuggyRace = TRUE`) models unguarded unlink after initial
\* `lstat` without inode / active-writer re-check, violating `NoLiveLockDeleted`.

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Writers,         \* Set of concurrent git writers, e.g. {"g1", "g2"}
    MaxInode,        \* Bounded inode counter for finite state space, e.g. 4
    AllowBuggyRace   \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    lockPresent,               \* BOOLEAN: .git/index.lock exists
    lockInode,                 \* 0..MaxInode (0 when absent)
    nextInode,                 \* 1..(MaxInode + 1)
    lockOwner,                 \* Writers \cup {"STALE", "NONE"}
    lockStale,                 \* BOOLEAN: lock age >= 120s
    lockSymlinkOrHardlink,     \* BOOLEAN: symlink component or nlink > 1
    writerPhase,               \* [Writers -> {"idle", "holding_lock", "writing_index"}]
    doctorPhase,               \* {"idle", "lstat_ok", "opened_fd"}
    docFixFlag,                \* BOOLEAN: explicit --fix-stale-locks flag
    docSnapInode,              \* 0..MaxInode from lstat_1
    docFdInode,                \* 0..MaxInode from O_NOFOLLOW fstat_2
    liveLockDeletedViolation,  \* BOOLEAN
    indexCorrupted             \* BOOLEAN

vars == <<
    lockPresent, lockInode, nextInode, lockOwner, lockStale,
    lockSymlinkOrHardlink, writerPhase, doctorPhase, docFixFlag,
    docSnapInode, docFdInode, liveLockDeletedViolation, indexCorrupted
>>

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ lockPresent = FALSE
    /\ lockInode = 0
    /\ nextInode = 1
    /\ lockOwner = "NONE"
    /\ lockStale = FALSE
    /\ lockSymlinkOrHardlink = FALSE
    /\ writerPhase = [w \in Writers |-> "idle"]
    /\ doctorPhase = "idle"
    /\ docFixFlag = FALSE
    /\ docSnapInode = 0
    /\ docFdInode = 0
    /\ liveLockDeletedViolation = FALSE
    /\ indexCorrupted = FALSE

\* ---------------------------------------------------------------------------
\* Concurrent Git Writer Actions
\* ---------------------------------------------------------------------------

GitAcquireLock(w) ==
    /\ writerPhase[w] = "idle"
    /\ ~lockPresent
    /\ nextInode <= MaxInode
    /\ lockPresent' = TRUE
    /\ lockInode' = nextInode
    /\ nextInode' = nextInode + 1
    /\ lockOwner' = w
    /\ lockStale' = FALSE
    /\ lockSymlinkOrHardlink' = FALSE
    /\ writerPhase' = [writerPhase EXCEPT ![w] = "holding_lock"]
    /\ UNCHANGED <<
        doctorPhase, docFixFlag, docSnapInode, docFdInode,
        liveLockDeletedViolation, indexCorrupted
       >>

GitBeginWrite(w) ==
    /\ writerPhase[w] = "holding_lock"
    /\ writerPhase' = [writerPhase EXCEPT ![w] = "writing_index"]
    /\ indexCorrupted' = IF (lockPresent /\ lockOwner = w) THEN indexCorrupted ELSE TRUE
    /\ UNCHANGED <<
        lockPresent, lockInode, nextInode, lockOwner, lockStale,
        lockSymlinkOrHardlink, doctorPhase, docFixFlag, docSnapInode,
        docFdInode, liveLockDeletedViolation
       >>

GitFinishAndUnlock(w) ==
    /\ writerPhase[w] \in {"holding_lock", "writing_index"}
    /\ writerPhase' = [writerPhase EXCEPT ![w] = "idle"]
    /\ IF lockPresent /\ lockOwner = w THEN
           /\ lockPresent' = FALSE
           /\ lockInode' = 0
           /\ lockOwner' = "NONE"
           /\ lockStale' = FALSE
           /\ lockSymlinkOrHardlink' = FALSE
           /\ indexCorrupted' = indexCorrupted
       ELSE
           /\ lockPresent' = lockPresent
           /\ lockInode' = lockInode
           /\ lockOwner' = lockOwner
           /\ lockStale' = lockStale
           /\ lockSymlinkOrHardlink' = lockSymlinkOrHardlink
           /\ indexCorrupted' = TRUE
    /\ UNCHANGED <<
        nextInode, doctorPhase, docFixFlag, docSnapInode, docFdInode,
        liveLockDeletedViolation
       >>

GitCrashLeavingStaleLock(w) ==
    /\ writerPhase[w] = "holding_lock"
    /\ lockPresent
    /\ lockOwner = w
    /\ writerPhase' = [writerPhase EXCEPT ![w] = "idle"]
    /\ lockOwner' = "STALE"
    /\ lockStale' = TRUE
    /\ UNCHANGED <<
        lockPresent, lockInode, nextInode, lockSymlinkOrHardlink,
        doctorPhase, docFixFlag, docSnapInode, docFdInode,
        liveLockDeletedViolation, indexCorrupted
       >>

\* ---------------------------------------------------------------------------
\* Concurrent Filesystem Interference (Symlink/Hardlink or External Unlink)
\* ---------------------------------------------------------------------------

SwapSymlinkOrHardlink ==
    /\ lockPresent
    /\ lockOwner = "STALE"
    /\ ~lockSymlinkOrHardlink
    /\ nextInode <= MaxInode
    /\ lockSymlinkOrHardlink' = TRUE
    /\ lockInode' = nextInode
    /\ nextInode' = nextInode + 1
    /\ UNCHANGED <<
        lockPresent, lockOwner, lockStale, writerPhase,
        doctorPhase, docFixFlag, docSnapInode, docFdInode,
        liveLockDeletedViolation, indexCorrupted
       >>

ExternalRemoveStaleLock ==
    /\ lockPresent
    /\ lockOwner = "STALE"
    /\ lockPresent' = FALSE
    /\ lockInode' = 0
    /\ lockOwner' = "NONE"
    /\ lockStale' = FALSE
    /\ lockSymlinkOrHardlink' = FALSE
    /\ UNCHANGED <<
        nextInode, writerPhase, doctorPhase, docFixFlag,
        docSnapInode, docFdInode, liveLockDeletedViolation, indexCorrupted
       >>

\* ---------------------------------------------------------------------------
\* DOC-18 Doctor Stale-Lock Remediation (Fixed TOCTOU-Safe Protocol)
\* ---------------------------------------------------------------------------

DoctorLstatAndProbe(fixFlag) ==
    /\ fixFlag \in BOOLEAN
    /\ doctorPhase = "idle"
    /\ lockPresent
    /\ ~lockSymlinkOrHardlink
    /\ lockStale
    /\ lockOwner = "STALE"
    /\ doctorPhase' = "lstat_ok"
    /\ docFixFlag' = fixFlag
    /\ docSnapInode' = lockInode
    /\ docFdInode' = 0
    /\ UNCHANGED <<
        lockPresent, lockInode, nextInode, lockOwner, lockStale,
        lockSymlinkOrHardlink, writerPhase,
        liveLockDeletedViolation, indexCorrupted
       >>

DoctorOpenNoFollowAndFstat ==
    /\ doctorPhase = "lstat_ok"
    /\ docFixFlag
    /\ lockPresent
    /\ ~lockSymlinkOrHardlink
    /\ lockInode = docSnapInode
    /\ doctorPhase' = "opened_fd"
    /\ docFdInode' = lockInode
    /\ UNCHANGED <<
        lockPresent, lockInode, nextInode, lockOwner, lockStale,
        lockSymlinkOrHardlink, writerPhase, docFixFlag, docSnapInode,
        liveLockDeletedViolation, indexCorrupted
       >>

DoctorRecheckAndUnlink ==
    /\ doctorPhase = "opened_fd"
    /\ docFixFlag
    /\ lockPresent
    /\ ~lockSymlinkOrHardlink
    /\ lockStale
    /\ lockOwner = "STALE"
    /\ lockInode = docSnapInode
    /\ lockInode = docFdInode
    /\ lockPresent' = FALSE
    /\ lockInode' = 0
    /\ lockOwner' = "NONE"
    /\ lockStale' = FALSE
    /\ lockSymlinkOrHardlink' = FALSE
    /\ doctorPhase' = "idle"
    /\ docFixFlag' = FALSE
    /\ docSnapInode' = 0
    /\ docFdInode' = 0
    /\ UNCHANGED <<
        nextInode, writerPhase, liveLockDeletedViolation, indexCorrupted
       >>

DoctorAbortCleanly ==
    /\ doctorPhase \in {"lstat_ok", "opened_fd"}
    /\ doctorPhase' = "idle"
    /\ docFixFlag' = FALSE
    /\ docSnapInode' = 0
    /\ docFdInode' = 0
    /\ UNCHANGED <<
        lockPresent, lockInode, nextInode, lockOwner, lockStale,
        lockSymlinkOrHardlink, writerPhase,
        liveLockDeletedViolation, indexCorrupted
       >>

\* ---------------------------------------------------------------------------
\* Intentional TOCTOU Bug Injector (Enabled ONLY when AllowBuggyRace = TRUE)
\* ---------------------------------------------------------------------------

BuggyDoctorUnlinkWithoutRecheck ==
    /\ AllowBuggyRace
    /\ doctorPhase = "lstat_ok"
    /\ docFixFlag
    /\ lockPresent
    /\ lockOwner \in Writers
    /\ lockPresent' = FALSE
    /\ lockInode' = 0
    /\ lockOwner' = "NONE"
    /\ lockStale' = FALSE
    /\ lockSymlinkOrHardlink' = FALSE
    /\ doctorPhase' = "idle"
    /\ docFixFlag' = FALSE
    /\ docSnapInode' = 0
    /\ docFdInode' = 0
    /\ liveLockDeletedViolation' = TRUE
    /\ UNCHANGED <<nextInode, writerPhase, indexCorrupted>>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E w \in Writers : GitAcquireLock(w)
    \/ \E w \in Writers : GitBeginWrite(w)
    \/ \E w \in Writers : GitFinishAndUnlock(w)
    \/ \E w \in Writers : GitCrashLeavingStaleLock(w)
    \/ SwapSymlinkOrHardlink
    \/ ExternalRemoveStaleLock
    \/ \E f \in BOOLEAN : DoctorLstatAndProbe(f)
    \/ DoctorOpenNoFollowAndFstat
    \/ DoctorRecheckAndUnlink
    \/ DoctorAbortCleanly
    \/ BuggyDoctorUnlinkWithoutRecheck

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

NoLiveLockDeleted ==
    /\ ~liveLockDeletedViolation
    /\ \A w \in Writers :
           writerPhase[w] \in {"holding_lock", "writing_index"} =>
               (lockPresent /\ lockOwner = w /\ ~lockSymlinkOrHardlink)

NoIndexCorruption ==
    /\ ~indexCorrupted
    /\ \A w1, w2 \in Writers :
           (writerPhase[w1] /= "idle" /\ writerPhase[w2] /= "idle") => w1 = w2

====
