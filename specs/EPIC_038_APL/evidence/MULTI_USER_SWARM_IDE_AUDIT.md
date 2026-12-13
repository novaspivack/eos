---
id: MULTI_USER_SWARM_IDE_AUDIT
epic: EPIC_038_APL
card: S2-03
status: complete
created: "2026-12-13"
persona: solutions_architect
---

# Multi-User, Multi-Chat Concurrent Autopilot, and Antigravity `/swarm` vs. Cross-IDE Forensic Audit (`S2-03`)

> **Executive Verdict:** SwarmCNS `v2.0.1` already ships strong single-machine building blocks (`cns_remote_leases.py`, `cns_board.py` per-user refs, `cns_control_loops.py`, `cns_worktree.py`, and `ThreadPoolExecutor` in `modules/autopilot/autopilot.py`). However, **wiring between those subsystems has four critical gaps**: (1) `modules/autopilot/autopilot.py` has **zero** integration with `cns_remote_leases.py` or `cns_board.sync_board()`, leaving `team.mode: multi_user` unprotected against concurrent cross-machine claims; (2) several `.cns-local/` and worktree primitives key by bare `card_id` instead of `card_uid` (`<epic>/<card>`), causing **cross-epic directory and decision collisions** under concurrent chats; (3) `evaluate_control_loop_authority_gate()` unconditionally denies `actor="autopilot"` under `multi_swarm` and `hybrid_cos_swarm`, blocking supervised `/swarm` wave orchestration; and (4) built-in runner defaults in `modules/autopilot/runners.py` (`agy run`, `claude --print`, `codex exec`, `opencode run`) lack non-interactive write/sandbox flags and fail on `FORBIDDEN_CREDENTIAL_ENVS` API-key stripping for hosted API runners.

---

## Table of Contents

1. [1. Multiple Human Users Running Autopilot on the Same Repo (`team.mode: multi_user`)](#1-multiple-human-users-running-autopilot-on-the-same-repo-team-mode-multi_user)
2. [2. Multiple Concurrent Autopilots in Separate Chats / Same IDE](#2-multiple-concurrent-autopilots-in-separate-chats--same-ide)
3. [3. Antigravity `/swarm` vs. Non-Swarm IDEs & Control-Loop Authority Gate](#3-antigravity-swarm-vs-non-swarm-ides--control-loop-authority-gate)
4. [4. Patch (`v2.0.x`) vs. Follow-On Epic (`v2.2.0+`) Classification](#4-patch-v20x-vs-follow-on-epic-v220-classification)

---

## 1. Multiple Human Users Running Autopilot on the Same Repo (`team.mode: multi_user`)

### 1.1 Verified Codebase Audit (`path:line` Anchors)

> **Module Path Clarification:** The Remote Git CAS Lease engine lives at `framework/cns_remote_leases.py` (there is no `framework/cns_leases.py` in the repository). `framework/epic.py:24089` exposes it on the CLI (`cns lease acquire|renew|release|revoke|inspect|verify`), and `formal/tla/CnsRemoteCasLease.tla` + `RemoteCasLeaseGateMatrix.lean` formally verify its 256-state CAS & monotonic fencing-token invariants.

| Seam | Observed Code Reality (`path:line`) | Failure / Split-Brain Risk in `multi_user` |
| :--- | :--- | :--- |
| **Missing `cns_remote_leases` import & usage** | `modules/autopilot/autopilot.py:44-59` imports `cns_autopilot_kernel`, `cns_board`, `cns_config`, `cns_control_loops`, `cns_mandates`, `cns_remote_transport`, `cns_worktree`, etc., but **never imports `cns_remote_leases`**. | When Alice and Bob run `cns dispatch` on separate clones with `team.mode: multi_user` and `leases.remote_enabled: true`, neither Autopilot ever acquires `refs/eos/leases/<epic>/<card>`. |
| **Claim loop checks local locks only** | `modules/autopilot/autopilot.py:3204-3241` calls `epic_mod.claim_card(...)` (local `epic_lock` + local `.cns-board/presence.json` + local `cns_worktree.spawn_worktree()`) and `create_journal_entry(...)`. | Two remote machines both claim the same `todo` card, spawn separate worktrees, and burn LLM tokens duplicating work until PR conflict. |
| **Heartbeat updates local presence only** | `modules/autopilot/autopilot.py:1964-1986` (`_heartbeat()`) calls `cns_board.record_presence(...)` into local `.cns-board/presence.json` every `60s`; never calls `cns_remote_leases.renew_remote_lease()`. | Even if a user manually acquired a remote lease before launching Autopilot, a worker running longer than `ttl_seconds` (`1800s` default at `framework/cns_remote_leases.py:55`) loses its remote lease silently mid-execution. |
| **Guarded Auto-PR skips fencing verification** | `modules/autopilot/autopilot.py:1290-1459` (`open_guarded_autopilot_pr`) checks `evaluate_auto_pr_gate` (`1355`) and calls `push_autopilot_branch` (`1396`) + `open_autopilot_pr` (`1412`), with **zero** call to `cns_remote_leases.verify_fencing_token()`. | A paused/expired/revoked worker (zombie holder after TTL expiry or maintainer `lease revoke`) can push a branch and open a draft PR, violating `CnsRemoteCasLease.tla` invariants `InvSingleActiveFencedWriter` and `InvRevokedTokenCannotCommit` (`formal/tla/CnsRemoteCasLease.tla:287-307`). |
| **Release paths ignore remote leases** | `modules/autopilot/autopilot.py:793, 1689, 1821, 2170, 2485, 2577, 2644` call `epic_mod.release_card()` locally, never `cns_remote_leases.release_remote_lease()`. | Completed or failed cards hold remote leases until `ttl_seconds` expires (`30m` default), blocking teammates from picking up rewound `todo` cards or follow-on work. |
| **Zero `.cns-board/` remote ref sync on wave boundaries** | `modules/autopilot/autopilot.py` has **zero** calls to `cns_board.sync_board()` (`framework/cns_board.py:9320-9500`, which delegates to `_sync_per_user_refs()` at `8572` when `team.mode == "multi_user"`). | User A's Autopilot never fetches `refs/eos/users/<bob>` or `refs/eos/control` before `_select_ready_candidates()` (`3086`) or between waves (`3449-3468`), and never pushes `refs/eos/users/<alice>` after `post_message(kind="consult")` (`2390`) or wave finish. Remote `control.paused`, remote `owns_paths` reservations, and remote `--kind consult` replies are invisible. |
| **No `require_remote_lease` config flag** | `framework/cns_remote_leases.py:424-478` (`load_remote_lease_config`) reads only `remote_enabled`, `remote`, and `ttl_seconds`. | There is no policy toggle requiring Autopilot to fail closed if remote leases cannot be acquired or if the remote is offline in `multi_user` mode. |

### 1.2 Concrete Design: Optional `require_remote_lease` & Wave-Boundary `.cns-board/` Sync

#### A. Configuration Schema (`cns_repo_config.yaml` + `master_policy.yaml` monotonic clamp)

Extend `leases:` (parsed in `framework/cns_remote_leases.py:455-478` and validated in `cns_config.py`):

```yaml
leases:
  remote_enabled: false          # true enables refs/eos/leases/<epic>/<card>
  require_remote_lease: false    # when true (or opt-in in multi_user), Autopilot fails closed on conflict/offline
  remote: origin                 # validated via validate_remote_name()
  ttl_seconds: 1800              # [60, 86400]; renewal interval = max(30, ttl_seconds // 3)
  fail_open_when_offline: false  # monotonic: master_policy.yaml can only tighten to false
```

And under `autopilot:`:

```yaml
autopilot:
  multi_user:
    board_sync_on_wave: true     # pull before wave candidate selection; push own user shard after wave/consult
    board_sync_remote: origin
```

> **Invariants:** In `solo` mode (`team.mode: solo`), both `remote_enabled` and `require_remote_lease` default to `false` (zero network latency, 100% local-first). When `team.mode == "multi_user"`, `master_policy.yaml` may enforce `require_remote_lease: true` monotonically, preventing a repo config or agent from weakening it.

#### B. Wave-Boundary `.cns-board/` Ref Sync Protocol (Zero Nested Locks)

`cns_board.sync_board()` (`framework/cns_board.py:9342-9343`) already performs all Git network calls (`git fetch --prune --force <remote> +refs/eos/*:refs/eos/_remote/*`, signature verification, and `git push`) **outside** `board_lock`. Autopilot should invoke it at three exact boundaries:

1. **Wave Pre-Flight (`dispatch_epic()` before `_select_ready_candidates()` at `modules/autopilot/autopilot.py:2807`):**
   - When `team.mode == "multi_user"` and `board_sync_on_wave` is enabled: call `cns_board.sync_board(primary_root, remote=sync_remote, pull_only=True)`.
   - Re-evaluate `is_board_paused(primary_root)` **after** the pull so a Leader pause on `refs/eos/control` immediately blocks dispatch (`CnsControlSync.tla` `PauseWins` invariant).
   - If the local user's role in `team_cfg` is `"unknown"` or `"observer"` (`framework/cns_board.py:8621`), keep `pull_only=True` (never attempt push, avoiding `BoardPolicyError`).
2. **Consult Loop (`modules/autopilot/autopilot.py:2390-2457`):**
   - After `cns_board.post_message(..., kind="consult")`, call `sync_board(..., pull_only=False)` (if role >= `"contributor"`) to publish the consult shard, and perform a throttled `sync_board(..., pull_only=True)` inside the consult polling window (e.g., every `5s`, not every `50ms`!).
3. **Wave Post-Flight (`dispatch_epic()` exit & `dispatch_multi_wave()` wave boundary `3462-3468`):**
   - Call `sync_board(..., pull_only=False)` (if role >= `"contributor"`) to publish presence `released` status and wave completion messages before wave `N+1` starts.

#### C. Remote CAS Lease Lifecycle Inside `dispatch_epic()` & `_execute_claimed_card_worker()`

Keep local `epic_lock` and remote Git network I/O **strictly separated** (zero locks held across network calls):

```text
[1] Pre-Flight: sync_board(pull_only=True) -> re-check is_board_paused() & owns_paths reservations
[2] Candidate Selection: _select_ready_candidates()
[3] Remote Lease Acquire (when require_remote_lease or leases.remote_enabled):
      holder = f"{local_handle}:{worker_agent}"  (or f"{host}:{os.getpid()}:{worker_agent}" in solo)
      res = cns_remote_leases.acquire_remote_lease(primary_root, ep.name, card.id, holder=holder, ...)
      - On LeaseConflictError (active_lease_held / cas_conflict): skip card -> record reason "remote_lease_conflict"
      - On RemoteLeaseOfflineError:
          * if require_remote_lease=True -> abort candidate / gate ("deny_remote_lease_offline")
          * if require_remote_lease=False -> log warning & proceed local-only
[4] Local Claim + Worktree Spawn + Journal:
      epic_mod.claim_card(...) -> create_journal_entry(..., lease_holder=holder, fencing_token=token, lease_ref=ref)
      - If local claim_card raises: immediately call release_remote_lease(...) compensating rollback!
[5] Worker Heartbeat (_heartbeat at line 1964):
      Every max(30, ttl // 3) seconds:
        renew_remote_lease(primary_root, ep.name, card.id, holder=holder, fencing_token=token)
      - On LeaseConflictError / RemoteLeaseStateError (revoked/expired):
        set atomic halt_flag = "remote_lease_lost" -> _combined_halt_poll() halts watchdog in <= 5s!
[6] Pre-Commit / Pre-PR Fencing Check:
      Inside open_guarded_autopilot_pr() & before release_card(status="done"):
        verify_fencing_token(primary_root, ep.name, card.id, holder=holder, fencing_token=token, raise_on_fail=True)
      - On failure -> rewind dirty worktree to .cns-local/attempts/, release card to todo, mark loss.
[7] Terminal Release (DONE / PR_OPENED / REWOUND_TODO / HELD):
      Best-effort release_remote_lease(primary_root, ep.name, card.id, holder=holder, fencing_token=token)
      (swallowing lease_expired / lease_revoked so terminal cleanup never crashes).
```

---

## 2. Multiple Concurrent Autopilots in Separate Chats / Same IDE

### 2.1 Verified Codebase Audit (`path:line` Anchors)

#### A. `reconcile_autopilot_crash_journal()` Cross-PID Safety

- **Core PID check (`framework/cns_autopilot_kernel.py:4967-4999`):** Under `autopilot_journal_lock` (`fcntl.flock` on `.cns-local/autopilot_journal.lock`), `reconcile_autopilot_crash_journal()` checks `owner_alive = _is_pid_alive(rec.get("owner_pid"))` and `child_alive = _is_pid_alive(rec.get("child_pid"))` (`4982-4984`). If either PID is alive (`os.kill(pid, 0)` succeeds or raises `PermissionError` at `4187-4204`), it **skips** the entry.
- **Finding 2A (Safe for active runs, but window between `claim_card` and `create_journal_entry`):**
  In `modules/autopilot/autopilot.py:3205-3241`, `epic_mod.claim_card(..., worktree="auto")` (`3205-3215`) runs **before** `cns_autopilot_kernel.create_journal_entry(...)` (`3226-3241`). If Dispatcher #1 receives `SIGKILL` or OOMs after spawning the worktree (`3211`) and before writing `autopilot_journal.json` (`3226`), the card stays `in_progress` with an orphaned worktree and **zero journal entry**, so Dispatcher #2's `reconcile_autopilot_crash_journal()` cannot recover it.
- **Finding 2B (`budget_reservations.json` cross-PID pruning):**
  `_prune_and_normalize_reservations_doc()` (`framework/cns_autopilot_kernel.py:4437-4441`) similarly checks `pid_dead = (pid is not None) and not _is_pid_alive(pid)` under `autopilot_dispatch_lock` (`4591`). Neither `autopilot_journal.json` nor `budget_reservations.json` stores `owner_pid_started_at` (process start time), leaving a theoretical PID-reuse edge case after a crash + reboot/wraparound within `DEFAULT_RESERVATION_TTL_SECONDS` (`3600s`).
- **Finding 2C (Global `active_managed` check vs. TOCTOU race in `dispatch_epic`):**
  `modules/autopilot/autopilot.py:2790-2805` reads `cns_board.list_presence(primary_root, include_inactive=False)` **lock-free** before candidate selection and increments `active_managed` across **all epics** in the repo.
  - *Cross-epic starvation:* If Chat 1 (`EPIC_A`) has `2` active workers (`clamped_workers = 2`), Chat 2 (`EPIC_B`) sees `available_slots = 0` (`2804`) and fails with `within_cap = False` (`deny_concurrency_cap` at `framework/cns_autopilot_kernel.py:1111-1112`).
  - *Concurrent TOCTOU over-subscription:* Because `presence.json` is not updated until `_on_spawn()` inside `_execute_claimed_card_worker()` (`1934`), two concurrent `dispatch_epic()` calls starting together both observe `active_managed = 0`, both pass `evaluate_autopilot_dispatch_gate()`, and both can launch `clamped_workers` workers (`2x` over-subscription).

#### B. Shared `.cns-local/` Locks

| Lock File (`path:line`) | Scope & Mechanism | Concurrent Multi-Chat Behavior |
| :--- | :--- | :--- |
| `.cns-local/autopilot_dispatch.lock` (`framework/cns_autopilot_kernel.py:3995, 4093`) | Repo-wide `fcntl.flock` + `threading.Lock` (non-nested) | Safely serializes `budget_reservations.json` slot reservation & reconciliation. |
| `.cns-local/autopilot_journal.lock` (`4005, 4100`) | Repo-wide `fcntl.flock` + `threading.Lock` | Safely serializes `autopilot_journal.json` reads/writes/reconcile. |
| `.cns-local/wave_history.lock` (`4015, 4107`) | Repo-wide `fcntl.flock` + `threading.Lock` | Safely serializes `wave_history.json` (7-day / 1000-event cap). |
| `.cns-local/autopilot_prs.lock` (`4025, 4114`) | Repo-wide `fcntl.flock` + `threading.Lock` | Safely serializes `autopilot_prs.json`. |
| `.cns-local/results_ledger.lock` (`2066, 2166`) | Repo-wide `fcntl.flock` + `threading.Lock` | Safe against JSON corruption, but `results_ledger.json` caps at `max_entries = 200` repo-wide (`2090-2091`) — high-volume Epic A runs evict Epic B hints. |
| `.cns-local/decision_ledger.lock` (`framework/cns_mandates.py:554, 823`) | Repo-wide `fcntl.flock` + `threading.Lock` | Safe locking, **but schema collides cross-epic** (see Finding 2E). |
| `.cns-local/worktree_lineage.lock` (`framework/cns_worktree.py:85, 777`) | Repo-wide `fcntl.flock` + `threading.Lock` | Safe locking, keyed by `str(wt_path)` (`1108`). |
| **Dispatcher coordination lock** | **MISSING** | **No** `autopilot_daemon.lock` or `autopilot_epic_<epic>.lock` exists anywhere in `framework/` or `modules/autopilot/`. |

#### C. Finding 2D: Cross-Epic Worktree Directory Naming Collision (`<repo>-wt-<card_id>-e<epoch>`)

Verified at **`framework/cns_worktree.py:1401, 1443-1446`**:

```python
# framework/cns_worktree.py:1443-1446
card_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", safe_card).strip("-")
wt_dir = parent_dir / f"{primary.name}-wt-{card_slug}-e{epoch_num}"
if wt_dir.exists() or wt_dir.is_symlink():
    raise WorktreeError(f"Target worktree path already exists: {wt_dir}")
```

- While the Git branch includes `<epic_id>` (`<branch_prefix>/<safe_epic>/<safe_card>` at `framework/cns_worktree.py:1415`), the **worktree directory path omits `<epic_id>`**!
- Because nearly every epic uses sequential card IDs (`S1-01`, `S1-02`, `BUG-01`), running Autopilot (or manual `cns claim --worktree auto`) concurrently on `EPIC_038_APL/S1-01` and `EPIC_039_XYZ/S1-01` (both at `claim_epoch=1`) maps both to **`../<repo>-wt-S1-01-e1`**.
- The second claim hits `WorktreeError: Target worktree path already exists`, rolls back its card (`framework/epic.py:8495-8497`), and in `modules/autopilot/autopilot.py:3242-3255` is **silently swallowed** by `except Exception:` and mislabeled `attempt_outcome="released_claim_race"`!
- **Related secondary collision (`framework/cns_worktree.py:1865-1870`):** `_match_bound_card_id()` falls back to `tail = branch.rsplit("/", 1)[-1]` against `card_statuses` keys if `card_worktrees` does not match, which also assumes unique bare `card_id`s when `card_statuses` is not keyed by `card_uid`.
- **Remediation:** Include a normalized `<epic_slug>` (e.g., `f"{primary.name}-wt-{epic_slug}-{card_slug}-e{epoch_num}"` with a truncated hash fallback if path length exceeds OS limits, while keeping `discover_worktrees` / `classify_worktree_provider` matching `"-wt-"` at `framework/cns_worktree.py:269` backward-compatible with existing worktrees).

#### D. Finding 2E: Repo-Wide `decision_ledger.json` (and Sibling State Files) Cross-Epic `card_id` Collisions

Four separate repo-wide state readers/writers omit `epic_id` scoping when matching `DEC-*` or `card_id`:

1. **`decision_ledger.json` keyed solely by `dec_id` (`framework/cns_mandates.py:2950-3058, 3072-3146, 3226-3232`):**
   - Line `3042` stores `decisions[dec_id] = entry` in repo-wide `.cns-local/decision_ledger.json`. If two epics both register `DEC-001`, the second entry overwrites the first (unless `scope_hash` collides into `deduplicated=True` or the first was `rolled_back` at line `2990`).
2. **`resolve_blocking_decisions()` ignores `epic_root` (`framework/cns_mandates.py:3258-3465`):**
   - Line `3275` explicitly discards `_ = epic_root`, and line `3428` checks `if card_id and card_id in (ld.get("blocked_cards") or []):` **across all entries in `decision_ledger.json` without checking `ld.get("epic")`**!
   - Thus a blocking `DEC-*` in `EPIC_A` with `blocked_cards: ["S1-01"]` falsely blocks `EPIC_B/S1-01`!
3. **`is_rollback_fence_active()` ignores `epic_id` (`modules/autopilot/autopilot.py:173-187`, `framework/cns_mandates.py:3301-3302`):**
   - `rollback_fence.json` stores `affected_cards` (often bare `card_id`s per `framework/epic.py:16048`), and `is_rollback_fence_active(root, card_id=card.id)` checks `str(card_id).strip() in affected` without `epic_id`. An active rollback on `EPIC_A/S1-01` freezes `EPIC_B/S1-01`.
4. **`ResultsLedger.tombstone_cards()` & `collect_dispatch_cycle_history()` match bare `card_id` (`framework/cns_autopilot_kernel.py:2171-2179`, `framework/cns_control_loops.py:827-930`):**
   - `ResultsLedger.tombstone_cards()` matches `cuid_short in targets` (`2173-2177`), tombstoning `EPIC_B/S1-01` when `EPIC_A/S1-01` rolls back.
   - `collect_dispatch_cycle_history(repo_root, card_id=card.id)` (`framework/cns_control_loops.py:827-930`, called at `modules/autopilot/autopilot.py:2917, 3123`) filters only by `card_id`, not `epic_id` — so `EPIC_A/S1-01` failures trip `halt_cyclic_deadlock` on `EPIC_B/S1-01`!

### 2.2 Policy Comparison: Option 1 (Epic-Scoped Multi-Autopilot — Recommended) vs. Option 2 (Strict 1-per-Repo Lock)

| Dimension | **Option 1: Epic-Scoped Multi-Autopilot *(Recommended)*** | **Option 2: Strict 1-per-Repo Lock (`autopilot_daemon.lock`)** |
| :--- | :--- | :--- |
| **Concurrency Model** | Multiple `cns dispatch --epic <E>` processes run concurrently in separate chats/tabs when targeting **disjoint `--epic` scopes**; same-epic concurrent dispatchers fail fast via non-blocking `flock` on `.cns-local/locks/autopilot_<epic_slug>.lock` unless `--allow-shared-epic` is passed. Unscoped `cns dispatch` (no `--epic`) takes `.cns-local/locks/autopilot_repo.lock` (`LOCK_EX \| LOCK_NB`). | Single `.cns-local/autopilot_daemon.lock` (`LOCK_EX \| LOCK_NB`) permits strictly 1 `cns dispatch` process per repository at any time; a second chat gets immediate `deny_autopilot_already_running`. |
| **Multi-Chat / Multi-Epic UX** | **High.** A developer can run Autopilot on `EPIC_038_APL` in Chat 1 while running Autopilot on `EPIC_039_DOC` in Chat 2, matching how users open multiple IDE tabs per workstream. | **Low.** Chat 2 blocks or fails completely whenever Chat 1 is running a multi-wave dispatch, forcing manual serialization across unrelated epics. |
| **Shared Budget & Worker Ceiling Safety** | Enforced repo-wide via existing `autopilot_dispatch_lock` + `budget_reservations.json` (`framework/cns_autopilot_kernel.py:4569-4600`) **plus** reserving `max_workers` slots inside `budget_reservations.json` (fixing the lock-free `presence.json` TOCTOU race in `autopilot.py:2790-2805`). | Automatically avoids concurrent `max_workers` TOCTOU races because only 1 dispatcher runs at a time. |
| **Cross-Epic File Overlap Protection** | Preserved repo-wide: `_select_ready_candidates()` (`454-460`) + `epic.claim_card()` (`epic_lock`) + `cns_board.record_presence(verify_path_reservations=True)` prevent two epics from claiming overlapping `owns_paths` simultaneously. | Preserved repo-wide (trivial when serialized). |
| **Required Prerequisite Fixes** | Requires fixing worktree naming (`<repo>-wt-<epic>-<card>-e<epoch>`), `card_uid` (`<epic>/<card>`) scoping in `decision_ledger` / `rollback_fence` / `tombstone_cards` / `collect_dispatch_cycle_history`, and atomic slot counting in `budget_reservations.json`. | Masks worktree/ledger cross-epic `card_id` collisions during concurrent Autopilot runs (though manual `cns claim` across two epics still hits the worktree directory bug!). |
| **Implementation Complexity** | Medium (~200–300 LOC across `cns_worktree.py`, `cns_mandates.py`, `cns_control_loops.py`, `autopilot.py`, plus `flock` helper). | Small (~40 LOC in `autopilot.py` + `cns_autopilot_kernel.py`). |

**Recommendation:** Adopt **Option 1 (Epic-Scoped Multi-Autopilot)** as the target architecture (`v2.2.0+`), while shipping the underlying `card_uid` / worktree-directory fixes immediately as `v2.0.x` patches because they also affect manual multi-chat `cns claim`! If a short-term stopgap is desired before Option 1's per-epic lock + slot-reservation hardening lands, a lightweight **same-epic `flock` guard** (or temporary repo-wide warning/lock when `--epic` is omitted) eliminates the TOCTOU window cleanly.

---

## 3. Antigravity `/swarm` vs. Non-Swarm IDEs & Control-Loop Authority Gate

### 3.1 Audit of `evaluate_control_loop_authority_gate(topology='multi_swarm', actor='autopilot')`

#### Exact Denial Trace (`path:line` Anchors)

1. **Presence Probe (`framework/cns_control_loops.py:362-402`):** `_probe_presence_swarms_and_roles()` reads `.cns-board/presence.json` (`list_presence(root)`). For every active row with an `epic` and `role not in ("cos", "chief_of_staff", "orchestrator", "program_lead")`, it appends the epic to `swarm_items` (`393-401`) — **even if `managed_by_autopilot=True`** (`387-388` records `autopilot_seen = True` separately, but never filters Autopilot-managed entries out of `swarm_items`!).
2. **Topology Classification (`framework/cns_control_loops.py:665-712`):** `detect_active_topology()` assigns:
   - `hybrid_cos_swarm` if `eff_cos and swarm_count >= 1` (`701-702`) -> `TOPOLOGY_PRIMARY_DISPATCHER["hybrid_cos_swarm"] = "cos"` (`93`)
   - `multi_swarm` if `swarm_count >= 2` (`705-706`) -> `TOPOLOGY_PRIMARY_DISPATCHER["multi_swarm"] = "swarm_coordinator"` (`92`)
   - `autopilot_reflex` if `eff_autopilot or eff_reflex` (`707-708`) -> `TOPOLOGY_PRIMARY_DISPATCHER["autopilot_reflex"] = "autopilot"` (`91`)
   **Verified Asymmetry:** A single manual `/swarm` (`swarm_count == 1`, `has_cos == False`) yields `topology = "autopilot_reflex"`, allowing `actor="autopilot"` to dispatch *even into the same epic*, whereas `2` active swarms (or `1` swarm + `cos`, OR `2` Autopilot workers in 2 epics!) flips topology to `multi_swarm` and **blocks Autopilot globally**, even on a completely unrelated epic! (Verified empirically in `specs/EPIC_038_APL/evidence/verify-S1-02.log:255`: `topology=multi_swarm, gate_reason=deny_control_loop:deny_non_authoritative_actor`.)
3. **Dispatch Gate Chain (`framework/cns_autopilot_kernel.py:1133-1143`, `framework/cns_control_loops.py:211-268`):** `evaluate_autopilot_dispatch_gate()` invokes `evaluate_control_loop_authority_gate(topology=topology, actor="autopilot", ...)`. At `framework/cns_control_loops.py:258-260`, `actor != primary_auto` unconditionally returns `"deny_non_authoritative_actor"`.
4. **Root Cause:** `evaluate_control_loop_authority_gate()` has only `5 * 5 * 2^4 = 400` states (`ControlLoopAuthorityGateMatrix.lean:67-68`) and collapses two fundamentally different situations into one boolean-free `multi_swarm` state:
   - **Collision (MUST DENY):** An independent human/CoS `/swarm` owns the target epic, and an uncoordinated Autopilot tries to dispatch into it.
   - **Supervision / Disjoint Coexistence (SHOULD ALLOW):** Either (a) Autopilot itself is the configured wave supervisor driving Antigravity `/swarm` waves (`supervised_by_autopilot=True`), or (b) the active `/swarm` sessions are scoped to **other** epics while Autopilot dispatches an uncontested epic (provided `owns_paths` are disjoint).

### 3.2 Exact Lean 4 & TLA+ Gate Updates Required

#### A. Lean 4 Update: `ControlLoopAuthorityGateMatrix.lean` (`400 -> 800` or `1600` states)

To preserve strict single-owner authority (zero double-dispatch wars) while supporting Autopilot-supervised `/swarm` waves and disjoint-epic coexistence:

1. **Python Gate Signature (`framework/cns_control_loops.py:211`):**
   Add one explicit boolean (or two, see below) — recommended minimal 1-bit extension (`800` states: `5 topologies x 5 actors x 2^5 booleans`) or 2-bit extension (`1600` states: `5 x 5 x 2^6`):
   - `target_swarm_unsupervised: bool = False` (or explicitly `target_has_active_swarm: bool`, `autopilot_supervises_target: bool`):
     - When `topology == "multi_swarm"` and `actor == "autopilot"`:
       - If `autopilot_supervises_target == True` (and `target_has_active_swarm == False` OR the active swarm on target carries `managed_by_autopilot=True` with valid `supervisor_run_id`) -> **`allow_dispatch`**.
       - Otherwise -> **`deny_non_authoritative_actor`**.
     - **Important Fix for the 1-Swarm Asymmetry:** When `target_has_active_swarm == True` and `autopilot_supervises_target == False`, **even if `swarm_count == 1`** (currently `autopilot_reflex`), `actor == "autopilot"` MUST receive `deny_non_authoritative_actor` so Autopilot cannot collide with a single manual `/swarm` on the same epic!
2. **Exporter & Lean 4 Proof Updates (`scripts/export_cns_tables_to_lean.py:6869-7019` -> `formal/lean/CnsFormal/ControlLoopAuthorityGateMatrix.lean`):**
   - Update `isPrimaryDispatcher` to take `(topo : ControlTopology) (actor : ControlActor) (targetHasSwarm apSupervises : Bool) : Bool` (or `isAuthoritativeDispatcherForScope`).
   - Update `evalControlLoopAuthorityModel` and regenerate the `800`-arm or `1600`-arm `evaluateControlLoopAuthorityGate` pattern match table (`cases ... <;> decide` remains sub-second in Lean 4).
   - **Updated Theorems to Prove (`0 sorry`, `0 axiom`):**
     - `table_matches_model`: exact equivalence over all 1,600 states.
     - `single_owner_authority_per_scope`: for fixed `(topo, targetHasSwarm, apSupervises)`, at most ONE non-human actor can ever obtain `allow_dispatch` (`a1 = a2`).
     - `unsupervised_swarm_blocks_autopilot`: `targetHasSwarm = true -> apSupervises = false -> actor = ControlActor.autopilot -> isDispatchDecision (...) = false`.
     - `reflex_never_dispatches`, `cyclic_deadlock_always_halts`, `quarantine_blocks_non_human_dispatch`, `post_verify_freeze_blocks_non_human_injection` (unchanged).
3. **`AutopilotDispatchGateMatrix.lean` (`scripts/export_cns_tables_to_lean.py:4734-4879`):**
   Keep `AutopilotDispatchGateMatrix.lean` focused on the 8 core Layer-1 preconditions (256 states) OR add a thin composition theorem in `tests/test_v190_addons_lean_gates.py` + `tests/test_v170_formal_and_chaos.py` verifying that `evaluate_autopilot_dispatch_gate` returns `"allow_dispatch"` iff both `AutopilotDispatchGateMatrix` AND `ControlLoopAuthorityGateMatrix` allow.

#### B. TLA+ Update: New `formal/tla/CnsSwarmAutopilotBridge.tla` (`_Fixed.cfg` + `_Buggy.cfg`)

Currently, `formal/tla/` has `CnsControlSync.tla` (board ref sync), `CnsRemoteCasLease.tla` (remote CAS leases), `CnsAutopilotKillSwitch.tla`, and `CnsAutopilotSelfHealLoop.tla`, but **no TLA+ model of Autopilot supervising Antigravity `/swarm` waves vs. manual `/swarm` sessions**. Add `CnsSwarmAutopilotBridge.tla` modeling:
- Concurrent epics `E1, E2`, actors `{manual_swarm, autopilot_supervisor, cos}`.
- Variables: `epicOwner[e]`, `swarmMode[e] \in {"none", "manual", "autopilot_supervised"}`, `postVerify[e]`, `killSwitch`.
- Invariants:
  1. `InvSingleActiveOwnerPerEpic`: `manual_swarm` and `autopilot_supervisor` never hold concurrent dispatch authority on the same epic.
  2. `InvSupervisedSwarmObeysKillSwitch`: triggering kill-switch or `postVerify[e]` freezes new wave spawns across both Autopilot and its supervised `/swarm`.
  3. `_Buggy.cfg` reproduces the current `autopilot_reflex` 1-swarm collision bug (`swarm_count == 1` allowing uncoordinated Autopilot into a manual swarm's epic).

### 3.3 Antigravity `/swarm` Supervisor Bridge vs. Non-Swarm IDEs

#### How Antigravity `/swarm` Differs from Headless CLI Runners

- In Antigravity, `/swarm` is an **in-IDE multi-agent coordinator** backed by the Antigravity `ConversationService` loopback API and the shared swarm message board (`swarm(action: "add"|"status"|"kill")`), **not** the `agy run` headless CLI (`modules/autopilot/runners.py:328`, which does not exist in `PATH` on the audited host).
- **Bridge Design (Follow-On Epic `v2.2.0+`):** Add an opt-in `antigravity-swarm` driver (under `modules/autopilot/` + loopback HTTP client) that:
  1. Registers the Autopilot wave as `role="autopilot"`, `managed_by_autopilot=True`, `supervisor_run_id=<run_id>` in `.cns-board/presence.json` and launches a `/swarm` coordinator session targeting only the bounded wave's ready cards (capped by `max_workers` & `budget_reservations.json`), passing `supervised_by_autopilot=True`.
  2. Polls `.cns-board/` + `cns_autopilot_kernel` journal/kill-switch (`<= 5s` abort) + `post_verify` freeze (`queue_next_wave_hold`).
  3. Falls back cleanly to native `ThreadPoolExecutor` + isolated `cns_worktree` runners whenever Antigravity `ConversationService` is unavailable or running headless in CI/SSH.

#### How Non-Swarm IDEs Achieve Parallelism Natively (Already Shipped!)

IDEs without native `/swarm` (Claude Code, Codex, OpenCode, Cursor, Zed/ACP, Ollama/vLLM) **already get bounded multi-worker parallelism natively inside SwarmCNS** without any IDE swarm feature:
- `modules/autopilot/autopilot.py:3189-3274` sequentially claims up to `available_slots` disjoint-`owns_paths` cards (`454-460`) and spawns an isolated sibling `cns_worktree` (`../<repo>-wt-...`) per card.
- `modules/autopilot/autopilot.py:3346-3385` executes all `claimed_jobs` concurrently via `concurrent.futures.ThreadPoolExecutor(max_workers=len(claimed_jobs))`, each invoking `_execute_claimed_card_worker()` with its own scrubbed environment, `CNS_RUN_TOKEN`, `os.killpg` watchdog, 4-phase journal, local `verify_cmd`, and cross-model verifier!

### 3.4 Complete Cross-IDE Runner Capability Matrix

Audited directly against `modules/autopilot/runners.py:56-63, 170-260, 290-343`, `framework/cns_autopilot_kernel.py:175-201, 300-313, 457-552`, `framework/cns_acp.py`, `framework/cns_llm_router.py`, and local CLI inspection (`codex exec --help`, `cursor --help`, `which`):

| IDE / Runtime | Current `runners.py` Status (`runners.py:290-342`) | Exact Working Non-Interactive Argv & Permission Mode | Auth & `FORBIDDEN_CREDENTIAL_ENVS` Interaction (`runners.py:170-260`) | Native Parallelism & Gaps |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity IDE (`/swarm` & CLI)** | Built-in `antigravity`: `("agy", "run")`, `stdin` (`326-333`). **`agy` not found in default `PATH`.** | **Gap:** `agy run` is unverified/missing on host. Requires either verified headless `agy` CLI flags OR an opt-in **Antigravity Swarm Bridge** via loopback `ConversationService` (`/swarm` per wave). | Subscription OAuth lives in Antigravity IDE/app state (not `*_API_KEY` env vars). `scrub_forbidden_env()` does not break IDE auth, though `GIT_CONFIG_GLOBAL=/dev/null` (`227`) hides user git identity unless set in repo `.git/config`. | Native `/swarm` for interactive/bridge mode; `ThreadPoolExecutor` + worktrees for CLI mode. Needs `ControlLoopAuthorityGateMatrix` update (`800`/`1600` states). |
| **Claude Code (`claude`)** | Built-in `claude-code`: `("claude", "--print")`, `stdin` (`310-317`). **`claude` not in `_MINIMAL_SAFE_PATH` (`93`) unless linked to `/usr/local/bin` or `/opt/homebrew/bin`.** | Needs `("--print", "--permission-mode", "acceptEdits", "--output-format", "json")` (or `--allowedTools` scoped to file/test tools). `--dangerously-skip-permissions` remains strictly **blocked** by `FORBIDDEN_HUMAN_ONLY_FLAGS` (`cns_autopilot_kernel.py:303`). | **Subscription OAuth (Keychain/macOS `HOME`) works** under `scrub_forbidden_env()`. **API-key auth (`ANTHROPIC_API_KEY`) is stripped** by `FORBIDDEN_CREDENTIAL_ENVS:185` + `runners.py:239` even if listed in `allow_env`. | Full `ThreadPoolExecutor` + `cns_worktree` parallelism works out of the box once PATH & `--permission-mode` are fixed. |
| **Codex CLI (`codex`)** | Built-in `codex`: `("codex", "exec")`, `stdin` (`318-325`). Verified installed at `/opt/homebrew/bin/codex`. | Observed via `codex exec --help`: supports `("codex", "exec", "-s", "workspace-write", "--json", "-")` (or `--approve-for-me`; optional `-C <worktree>`). Without `-s workspace-write`, defaults can block edits; `--dangerously-bypass-approvals-and-sandbox` should be added to `FORBIDDEN_HUMAN_ONLY_FLAGS`. | **`~/.codex/auth.json` under `HOME` works** with `scrub_forbidden_env()`. **`OPENAI_API_KEY` is stripped** (`cns_autopilot_kernel.py:184`); `--oss --local-provider ollama` works at `$0` with no API key! | Full `ThreadPoolExecutor` + `cns_worktree` parallelism. Needs `-s workspace-write` + `--json` token/cost parsing in `runners.py`. |
| **OpenCode (`opencode`)** | Built-in `opencode`: `("opencode", "run")`, `stdin` (`334-341`). Not installed on audited host. | Requires live verification of `opencode run` stdin vs positional prompt (`prompt_mode: "arg"` or `"stdin"`) and non-interactive auto-permission config. | Local/OAuth provider configs under `HOME` (`~/.config/opencode` / `~/.local/share/opencode`) pass `scrub_forbidden_env()`; raw `*_API_KEY` env vars are stripped (`runners.py:178-180`). | Full `ThreadPoolExecutor` + `cns_worktree` parallelism once stdin/arg mode is verified. |
| **Cursor (`cursor` / `cursor-agent`)** | **Missing** from `BUILTIN_RUNNER_NAMES` (`56-63`). | `/usr/local/bin/cursor` on host is the GUI IDE launcher (`--diff`, `--goto`, `--new-window`, `--wait`), **not** a headless coding CLI. Headless dispatch requires Cursor's agent CLI (`cursor-agent` / `agent`) configured via `custom-local` (`.cns-local/autopilot_runners.json`) or a new optional preset once flags are verified. | Cursor IDE auth lives in app data under `HOME`; `CURSOR_API_KEY` (if headless) is stripped by `_FORBIDDEN_ENV_SUFFIXES` (`_API_KEY` at `runners.py:74`). | `ThreadPoolExecutor` + `cns_worktree` works when driven via `cursor-agent` `custom-local`; GUI `cursor` binary is unsuitable for headless Autopilot. |
| **Zed / ACP Clients** | **Inbound ACP Server only** (`framework/cns_acp.py`, `cns acp serve --mode readonly\|cos\|full`). Not a `runners.py` worker. | Zed acts as an **ACP client** calling SwarmCNS tools over stdio JSON-RPC (`Content-Length` / NDJSON), not as a headless worker spawned by `cns dispatch`. | Uses caller's editor session + SwarmCNS `--mode` and `--exclude-private` clamps; no `FORBIDDEN_CREDENTIAL_ENVS` conflict. | Parallelism comes from Zed calling `cns` tools or launching `cns dispatch --runner <cli>` in the background. |
| **Ollama / vLLM / OpenRouter (`cns_llm_router.py`)** | **Model Router only** (`framework/cns_llm_router.py:144-183`), not a standalone file-editing CLI runner. | Pair with an agentic CLI harness: e.g., `("codex", "exec", "--oss", "--local-provider", "ollama", "-s", "workspace-write")`, `opencode run` pointed at Ollama, or a `custom-local` minimal Python tool-loop runner using `cns_llm_router` (`127.0.0.1:11434`). | **Ollama / LM Studio on `127.0.0.1:11434` require zero API key** (`$0`, works cleanly under `scrub_forbidden_env()`). **Hosted vLLM / OpenRouter API keys** (`OPENROUTER_API_KEY`, `VLLM_API_KEY`) are stripped from worker env (`74, 184-192`) — must be injected **only** by an out-of-process loopback gateway/proxy (`cns_llm_router` / local HTTP shim) that holds the key outside the worker's `environ`, **never** by relaxing `FORBIDDEN_CREDENTIAL_ENVS`! | Full `ThreadPoolExecutor` + `cns_worktree` parallelism; ideal `$0` continuous worker tier. |

#### Handling API-Key Auth Without Weakening `FORBIDDEN_CREDENTIAL_ENVS`

`FORBIDDEN_CREDENTIAL_ENVS` (`framework/cns_autopilot_kernel.py:175-193`) and `_FORBIDDEN_ENV_SUFFIXES` (`modules/autopilot/runners.py:71-78`) exist for a non-negotiable security invariant: **an autonomous worker executing arbitrary code/tests in a worktree must never read `GH_TOKEN`, `GITHUB_TOKEN`, `SSH_AUTH_SOCK`, `AWS_SECRET_ACCESS_KEY`, or raw vendor API keys from `os.environ`**.
- **Never** add `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `OPENROUTER_API_KEY` to `RunnerSpec.allow_env` bypasses.
- **Safe Pattern for API-Key Runners (Follow-On Epic):** Run a short-lived, per-run **loopback OpenAI/Anthropic-compatible proxy** inside the parent SwarmCNS process (bound to `127.0.0.1:<ephemeral_port>`, authenticated by `CNS_RUN_TOKEN`, enforcing `budget_cap_usd` & `max_tokens` per request, and injecting the real vendor key only on outbound HTTPS calls from the parent process), passing `OPENAI_BASE_URL=http://127.0.0.1:<port>/v1` + `OPENAI_API_KEY=<ephemeral_CNS_RUN_TOKEN>` (a non-secret loopback session token, not the real vendor key!) to the child worker. That gives hosted API runners (`codex`, `claude`, `opencode`, `vLLM` with auth) full headless compatibility with **zero** credential exposure inside the worker sandbox!

---

## 4. Patch (`v2.0.x`) vs. Follow-On Epic (`v2.2.0+`) Classification

| ID | Severity | Finding Summary & Verified Anchor | Classification | Est. Scope / Target Files |
| :--- | :--- | :--- | :--- | :--- |
| **MS-01** | **P0** | **Cross-epic worktree directory collision:** `spawn_worktree()` (`framework/cns_worktree.py:1401, 1443-1446`) omits `<epic_id>` (`<repo>-wt-<card>-e<epoch>`), causing concurrent multi-epic claims on shared card IDs (`S1-01`) to crash (`released_claim_race` at `autopilot.py:3242`). | **Patch (`v2.0.x`)** | ~40 LOC in `framework/cns_worktree.py` + unit test (keep `discover_worktrees` backward-compatible). |
| **MS-02** | **P0** | **Cross-epic `card_id` / `dec_id` collisions in repo-wide ledgers:** `resolve_blocking_decisions()` ignores `epic_root` (`framework/cns_mandates.py:3275, 3428`), `is_rollback_fence_active()` (`modules/autopilot/autopilot.py:173-187`), `ResultsLedger.tombstone_cards()` (`framework/cns_autopilot_kernel.py:2171-2179`), and `collect_dispatch_cycle_history()` (`framework/cns_control_loops.py:827-930`) match bare `card_id` instead of `card_uid` (`<epic>/<card>`). | **Patch (`v2.0.x`)** | ~100 LOC across `cns_mandates.py`, `cns_control_loops.py`, `cns_autopilot_kernel.py`, `autopilot.py` (prefer `card_uid`, backward-compatible fallback only when entry lacks `epic`). |
| **MS-03** | **P1** | **Broken/incomplete built-in runner defaults:** `codex` missing `-s workspace-write` (`runners.py:320`), `claude-code` missing `--permission-mode acceptEdits` (`runners.py:312`), `--dangerously-bypass-approvals-and-sandbox` missing from `FORBIDDEN_HUMAN_ONLY_FLAGS` (`cns_autopilot_kernel.py:300-313`), and `_MINIMAL_SAFE_PATH` (`runners.py:93`) missing user CLI dirs (`~/.local/bin`) when `PATH` is scrubbed/empty. | **Patch (`v2.0.x`)** | ~30 LOC in `modules/autopilot/runners.py` & `framework/cns_autopilot_kernel.py` + test updates (`tests/test_autopilot_dispatch_v170.py`). |
| **MS-04** | **P1** | **Silent claim-to-journal crash gap & `released_claim_race` swallow:** `autopilot.py:3205-3241` claims + spawns worktree before writing `autopilot_journal.json` (`3226`), and `3242` catches all exceptions as `released_claim_race` without surfacing worktree errors. | **Patch (`v2.0.x`)** | ~40 LOC in `modules/autopilot/autopilot.py` (pre-journal `CLAIMING` intent or compensating error detail). |
| **MS-05** | **P1** | **Remote Git CAS Lease integration (`cns_remote_leases.py` -> `autopilot.py`) + `require_remote_lease`:** Wire `acquire_remote_lease`, heartbeat `renew_remote_lease`, pre-PR `verify_fencing_token`, `release_remote_lease`, and wave-boundary `cns_board.sync_board()` in `team.mode: multi_user`. | **Follow-On Epic (`v2.2.0+`)** | ~300–400 LOC across `autopilot.py`, `cns_remote_leases.py`, `cns_config.py`, `cns_autopilot_kernel.py`, handbooks & multi-clone integration tests. |
| **MS-06** | **P1** | **Option 1 Epic-Scoped Multi-Autopilot Concurrency Policy:** Per-epic `flock` (`autopilot_epic_<epic>.lock` + `--allow-shared-epic`), atomic slot counting in `budget_reservations.json` (fixing lock-free `presence.json` TOCTOU at `autopilot.py:2790-2805`), and `owner_pid_started_at` PID-reuse guard. | **Follow-On Epic (`v2.2.0+`)** | ~250 LOC across `cns_autopilot_kernel.py`, `autopilot.py`, `cns_mandates.py` (key `decision_ledger.json` by `<epic>/<dec_id>`). |
| **MS-07** | **P1** | **Supervised Antigravity `/swarm` vs. Autopilot Authority Gate & Formal Proofs:** Extend `evaluate_control_loop_authority_gate()` (`cns_control_loops.py:211`) to `800`/`1600` states (`target_has_active_swarm`, `autopilot_supervises_target`), fix 1-swarm collision asymmetry, regenerate `ControlLoopAuthorityGateMatrix.lean`, add `CnsSwarmAutopilotBridge.tla` (`Fixed` + `Buggy`), and build the Antigravity `/swarm` wave supervisor bridge. | **Follow-On Epic (`v2.2.0+`)** | ~500+ LOC + Lean 4 `lake build` + TLC verification + handbook updates. |
| **MS-08** | **P2** | **Loopback Token-Isolated LLM Proxy & Cross-IDE Runners (`cursor-agent`, `opencode`, Ollama/vLLM):** Add optional parent-process loopback proxy (`CNS_RUN_TOKEN` -> `127.0.0.1`) so API-key runners (`codex`, `claude`, `opencode`, `vLLM`) work without weakening `FORBIDDEN_CREDENTIAL_ENVS`, plus verified `cursor-agent` and `ollama` custom runner templates. | **Follow-On Epic (`v2.2.0+`)** | ~350 LOC in `modules/autopilot/runners.py`, `framework/cns_llm_router.py`, and handbooks. |
