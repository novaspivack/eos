---- MODULE CnsPortfolioCsrfIsolation ----
\* Models: framework/cns_site.py
\*
\* Bounded TLA+ model of EOS multi-repo portfolio HTTP isolation:
\* - Frozen repo registry with trusted/writable vs untrusted/forced-readonly repos,
\* - Per-repo scoped CSRF tokens (X-SwarmCNS-CSRF bound to repo_id),
\* - Loopback Host + Origin / Sec-Fetch-Site validation (_check_host / _check_csrf),
\* - Concurrent HTTP POST mutations across repos and per-repo snapshot cache invalidation.

EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
    Repos,        \* Set of portfolio repo IDs, e.g. {"r1", "r2", "r3"}
    Workers,      \* Concurrent HTTP handler workers, e.g. {"w1", "w2"}
    MaxVersion,   \* Bounded per-repo mutation version, e.g. 1
    BuggyMode     \* FALSE in _Fixed.cfg, TRUE in _Buggy.cfg

VARIABLES
    repoTrusted,          \* [Repos -> BOOLEAN]
    repoWritable,         \* [Repos -> BOOLEAN]
    repoVersion,          \* [Repos -> 0..MaxVersion]
    cacheValid,           \* [Repos -> BOOLEAN]
    cacheVersion,         \* [Repos -> 0..MaxVersion]
    workerPhase,          \* [Workers -> {"idle", "commit"}]
    workerTarget,         \* [Workers -> Repos \cup {"NONE"}]
    workerTokRepo,        \* [Workers -> Repos \cup {"NONE"}]
    crossRepoCsrfViolated,\* BOOLEAN
    staleCacheServed      \* BOOLEAN

vars == <<
    repoTrusted, repoWritable, repoVersion, cacheValid, cacheVersion,
    workerPhase, workerTarget, workerTokRepo, crossRepoCsrfViolated,
    staleCacheServed
>>

\* ---------------------------------------------------------------------------
\* Initial State
\* ---------------------------------------------------------------------------

Init ==
    /\ repoTrusted = [r \in Repos |-> IF r = "r3" THEN FALSE ELSE TRUE]
    /\ repoWritable = [r \in Repos |-> IF r = "r3" THEN FALSE ELSE TRUE]
    /\ repoVersion = [r \in Repos |-> 0]
    /\ cacheValid = [r \in Repos |-> TRUE]
    /\ cacheVersion = [r \in Repos |-> 0]
    /\ workerPhase = [w \in Workers |-> "idle"]
    /\ workerTarget = [w \in Workers |-> "NONE"]
    /\ workerTokRepo = [w \in Workers |-> "NONE"]
    /\ crossRepoCsrfViolated = FALSE
    /\ staleCacheServed = FALSE

\* ---------------------------------------------------------------------------
\* HTTP Mutation Gate (_check_host -> writable/trust -> _check_csrf) & Cache
\* ---------------------------------------------------------------------------

StartPost(w, targetRepo, tokRepo, hostValid, originValid) ==
    /\ workerPhase[w] = "idle"
    /\ hostValid
    /\ originValid
    /\ repoTrusted[targetRepo]
    /\ repoWritable[targetRepo]
    /\ repoVersion[targetRepo] < MaxVersion
    /\ (BuggyMode \/ tokRepo = targetRepo)
    /\ workerPhase' = [workerPhase EXCEPT ![w] = "commit"]
    /\ workerTarget' = [workerTarget EXCEPT ![w] = targetRepo]
    /\ workerTokRepo' = [workerTokRepo EXCEPT ![w] = tokRepo]
    /\ UNCHANGED <<
        repoTrusted, repoWritable, repoVersion, cacheValid, cacheVersion,
        crossRepoCsrfViolated, staleCacheServed
       >>

CommitMutation(w) ==
    /\ workerPhase[w] = "commit"
    /\ LET r == workerTarget[w]
           tokR == workerTokRepo[w]
       IN
        /\ r /= "NONE"
        /\ repoVersion[r] < MaxVersion
        /\ repoVersion' = [repoVersion EXCEPT ![r] = repoVersion[r] + 1]
        /\ cacheValid' = [cacheValid EXCEPT ![r] = FALSE]
        /\ crossRepoCsrfViolated' = IF tokR /= r THEN TRUE ELSE crossRepoCsrfViolated
        /\ workerPhase' = [workerPhase EXCEPT ![w] = "idle"]
        /\ workerTarget' = [workerTarget EXCEPT ![w] = "NONE"]
        /\ workerTokRepo' = [workerTokRepo EXCEPT ![w] = "NONE"]
    /\ UNCHANGED <<repoTrusted, repoWritable, cacheVersion, staleCacheServed>>

ReadSnapshot(r) ==
    IF cacheValid[r] THEN
        /\ staleCacheServed' = IF cacheVersion[r] < repoVersion[r]
                               THEN TRUE
                               ELSE staleCacheServed
        /\ UNCHANGED <<
            repoTrusted, repoWritable, repoVersion, cacheValid, cacheVersion,
            workerPhase, workerTarget, workerTokRepo, crossRepoCsrfViolated
           >>
    ELSE
        /\ cacheValid' = [cacheValid EXCEPT ![r] = TRUE]
        /\ cacheVersion' = [cacheVersion EXCEPT ![r] = repoVersion[r]]
        /\ UNCHANGED <<
            repoTrusted, repoWritable, repoVersion, workerPhase, workerTarget,
            workerTokRepo, crossRepoCsrfViolated, staleCacheServed
           >>

\* ---------------------------------------------------------------------------
\* Next-State Relation & Specification
\* ---------------------------------------------------------------------------

Next ==
    \/ \E w \in Workers, tr, tok \in Repos, hv, ov \in BOOLEAN :
        StartPost(w, tr, tok, hv, ov)
    \/ \E w \in Workers : CommitMutation(w)
    \/ \E r \in Repos : ReadSnapshot(r)

Spec == Init /\ [][Next]_vars

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

NoCrossRepoCsrfMutation ==
    ~crossRepoCsrfViolated

ReadOnlyOrUntrustedNeverMutated ==
    \A r \in Repos :
        (~repoTrusted[r] \/ ~repoWritable[r]) => repoVersion[r] = 0

NoStalePostMutationCacheRead ==
    /\ ~staleCacheServed
    /\ \A r \in Repos :
        cacheValid[r] => cacheVersion[r] = repoVersion[r]

====
