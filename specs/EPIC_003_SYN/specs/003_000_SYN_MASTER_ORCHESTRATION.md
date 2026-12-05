# 003_000_SYN — Live Kanban Queue-Sync, Pause-Mode Check-Ins & Multi-User Directive Resolution

> **Scope & Authority:** Governing design specification for `EPIC_003_SYN` (synthesized from Crucible `C02` + `C01`/`C03`). Depends on `EPIC_002_SEC/S1-02` (zero-nested-lock invariant & `unreserve` pause fix). Live status lives exclusively in `_eos/STATE.md`, `_eos/generated/DAG.md`, and `_eos/work/S*.md`.

---

## 1. Wave 1 — Atomic Kanban Reorder, Insert-at-Top & Mechanical Queue-Sync (`S1-01`, `S1-02`)

### `S1-01` — Single-Lock Atomic Reorder, Sparse Midpoint Priorities, `expected_queue_rev` CAS & Insert-at-Top Priority
1. **Single-lock `reorder_cards()` with `expected_queue_rev` CAS (`framework/eos_control.py`):**
   - Acquire `with epic_mod.epic_lock(ep):` ONCE around `load_cards`, `expected_queue_rev` check (returning HTTP `409 {error: "queue_rev_conflict", current_queue_rev, snapshot}` on multi-tab / concurrent-user drag collision!), claimed-card re-check (`409 card_claimed_by_agent` if `dragged_card_id` is claimed; skip other claimed cards), and priority writes.
   - **Sparse midpoint priorities (`1000, 2000, 3000...`, rebalance only when gap `< 2`) + skip unchanged cards:** Dragging one card between two others mutates **only the dragged card** (cutting multi-file Git merge conflicts by ~95% and eliminating redundant `fsync`s!).
2. **Filtered-column slot-permutation safety & unified comparator (`epic.py`, `eos_control.py`, `app.js`):**
   - When dragging inside a filtered Kanban column, permute only the existing sorted priority slots owned by cards in `ordered_card_ids`.
   - Unify one shared deterministic comparator `(priority_or_inf, p0_bug_rank, card_sort_key)` across `ready_cards()`, `claim_card()`, and `app.js` (so `claim_card` NEVER rejects the #1 card printed by `epic.py ready`!), and emit a `validate` warning + Dashboard badge when two open `todo` cards tie on the exact same numeric `priority` after a Git merge.
3. **First-class `priority` & `insert_position: "top"|"bottom"` on `new_card()` & Quick Add (Lock-Safe Auto-IDs):**
   - Move `_next_card_id()` (`add_follow_on`, `quick_capture_card`) and `cmd_bug` auto-ID generation **inside `epic_lock(ep)`** and exclude active `card:<epic>/*` keys from `reservations.json` (lock-free atomic read) so Quick Add never steals a reserved card ID.
   - Support `--priority` / `insert_position="top"` on `epic.py new`, `epic.py bug`, `eos_control.quick_capture_card()`, and Dashboard `+ Quick Add` modal (`P0` bugs default to `top`, placing at midpoint `< min_priority` or shifting only on collision).
4. **Dependency-inversion hint:** Return `blocked_by_open_deps` from `reorder_cards()` when a dragged card depends on an open `todo` card below it, letting the UI offer a 1-click toast to also elevate its prerequisite.

### `S1-02` — Deterministic `queue_rev`, Dual-Channel Alerts & Fail-Closed Claim Precedence Gate
1. **Deterministic Queue Revision (`queue_rev`):**
   - `queue_rev = f"q{local_seq}:{sha256(ordered_ready_ids_and_priorities + effective_approved_pending_inbox_ids)[:8]}"` (monotonic `local_seq` stored in gitignored `.eos-board/queue_revs.json`, read lock-free inside `epic_lock` so zero nested locks!).
2. **Dual-channel emission on queue mutations (`reorder_cards`, `set_priority`, `set_hold`, `quick_capture_card` todo, `add_follow_on`):**
   - Under `epic_lock`: upsert a coalesced Owner Inbox entry (`kind: queue_reorder|priority_change|new_card`, coalescing consecutive unacked `queue_reorder` entries within 15s to prevent drag spam).
   - **After releasing `epic_lock`**, under `board_lock`: bump `queue_revs.json` and post a `kind="directive"`, `sender_type="human_owner"`, `priority="high"` event to `.eos-board/messages.jsonl`.
3. **Fail-closed `claim_card()` precedence & inbox gate (`QueuePrecedenceError`, exit code `2`):**
   - Inside `epic_lock`, refuse claiming `card_id` if:
     - There are unacked `approved` Owner Inbox entries (via unified `load_effective_owner_inbox(epic)`) targeting `card_id` or epic-wide queue changes, OR
     - Among **locally eligible** ready cards (passing local `eos_device` capacity, local `S2-02` consent, and matching `--lane`/`--stream` — preventing deadlocks when `#1` needs a GPU or remote consent!), there exists `A != card_id` with strictly higher rank under the unified comparator, OR
     - Caller passed `--queue-rev` and it no longer matches current `queue_rev`.
   - **Parallel fan-out waves keep working seamlessly:** Claiming `#1` moves it to `in_progress` (leaving `ready_cards()`), so claiming `#2` next sees `#2` as the new top ready card and succeeds cleanly!
   - **Audited escape hatch:** `--ack-precedence "<reason>"` (logged to card History + board) for deliberate exceptions.
   - **Chat-prompt conflict rule (codified in `EOS_AGENT_RULES.md`):** Open-ended queue prompts pivot cleanly to the new top card after `inbox ack`; pinned-scope chat prompts that conflict with a Kanban drag MUST escalate (`--kind escalation --to @owner`) and ask the owner before claiming.

---

## 2. Wave 2 — Pause-Mode Check-Ins, Solo-Swarm Priority Surfacing & Multi-User Conflict Resolution (`S2-01`, `S2-02`)

### `S2-01` — Pause-Mode Check-In Protocol & `epic.py board watch`
1. **Fix solo-swarm owner-message blind spot (`eos_board.py:active_peer_summary`):**
   - Always surface unacked messages with `sender_type in ("human_owner", "human_collaborator")` or `priority in ("critical", "high")` — **even when `active_count <= 1` and `for_agent` is omitted** — in a dedicated `📣 OWNER PRIORITY DIRECTIVES` banner above normal peer chatter.
2. **Upgrade `.eos-board/control.json` to schema v2:**
   - Add `pause_epoch` (monotonic int), `control_id`, `supersedes_control_id`, `paused_by_role`, `last_owner_prompt_id`, and `checkins: {<session_key>: {agent, pause_epoch, replied_to_msg_id, state, card, summary, updated_at}}`.
   - Extend message schema with `sender_type`, `priority` (`critical|high|normal`), `pause_epoch`, `requires_checkin`, `approval_state`, and kinds `directive`, `checkin`, `escalation`. Add `presence.status = "paused"`.
3. **Pause-mode human prompt handling (NEVER lifts pause):**
   - Posting a human message while `control.paused == True` stamps `priority="high"`, `pause_epoch`, `requires_checkin=True`, and updates `last_owner_prompt_id` while **keeping `paused: True`**.
   - While paused: `claim`, `board reserve`, and agent `new`/`bug` remain hard-blocked; `board post --kind checkin|answer|question|escalation` (updating `control.checkins`), `board heartbeat --status paused`, `board read/status/watch`, `release`, and `board unreserve` stay allowed and print `⏸ PAUSE STILL ACTIVE (epoch N). Reply/check-in only — DO NOT resume work until explicit Resume.`
4. **Reactive Pause Loop (`epic.py board watch --agent <id> --timeout <sec>`):**
   - Resolves `bdir` once before polling and `stat()`-gates `(mtime_ns, size, ino)` of `control.json` + `messages.jsonl` every 2–3s (`~0.03 ms/tick`, 0 subprocesses) with structured JSON output and explicit exit codes:
     - `0` (`RESUMED`): `paused` flipped to `false` (returns `resume_message`, `queue_rev`, pending inbox).
     - `10` (`OWNER_PROMPT_WHILE_PAUSED`): new human message arrived while still paused (agent collects worker status on LAN, posts `--kind checkin --reply-to <MSG-ID>`, stays paused, and re-enters `board watch`).
     - `11` (`STILL_PAUSED_TIMEOUT`): timeout elapsed while still paused.
   - Key `control.checkins` by `(user_handle, agent)` as well as `session_key` so compacted/restarted agents inherit pause-epoch state cleanly; surface active `control.paused` + `conflict_held` banners at line 1 of `status`, `brief`, `ready`, `state`, and `checkpoint` (and mandate Step 0 `board status` in `EOS_AGENT_RULES.md` §2).

### `S2-02` — Multi-User Directive Conflict Resolution (`conflict_held`) & Stress Tests
- Add `Approval: approved | pending_moderation | conflict_held | superseded | rejected` and `Scope:` metadata (`board:global`, `epic:<ID>`, `card:<ID>`, `path:<norm_path>`) to `_eos/OWNER_INBOX.md` entries.
- Lower-rank directives enter `pending_moderation` (ignored by swarms until Leader approves); Leader directives supersede overlapping lower-rank pending directives; equal-rank overlapping directives on the same `scope_key` transition both to `conflict_held` (scoped strictly so unrelated epics keep running!) and emit a deduplicated `escalation` tagging both users.
- Add `epic.py inbox approve <ID>` and `epic.py inbox resolve --winner <ID> --supersedes <OTHER_ID> --by <leader>`.
- Add `multiprocessing` stress tests verifying: (a) `reorder_cards` racing `claim_card` (zero torn priorities, zero deadlocks), (b) 3-worker parallel fan-out wave + mid-wave priority preemption, (c) Pause + mid-pause owner question + `board watch` check-in staying blocked until explicit `resume`, and (d) deterministic offline `refs/eos/board` conflict convergence.

### `S2-03` — Crash/Zombie-Lock Recovery, Policy-Driven Stall/Offline Auto-Reclaim, Cross-Epic `owns_paths`, Archive Watermark & Checkpoint Fast-Path
1. **Fail-closed `release_card()`, `claim_epoch` fencing, `epic.py reclaim <ID>` & Policy-Driven Auto-Reclaim (`reclaim:` config):**
   - Refuse `release_card()` whenever a card is claimed and `clean_agent != holder` (even if `--agent` is omitted — closes silent live-agent steal!).
   - Stamp monotonic `claim_epoch` on card front matter on every `claim_card()` so waking zombie/reconnected offline sessions fail closed with `StaleClaimEpochError` on `release` / `claim --owns-paths` (warning them to inspect/rebase any uncommitted local edits rather than clobbering the new holder!).
   - Add `epic.py reclaim <ID> --epic ... --by <handle> --reason "..." [--force]` with a **4-signal liveness check** (presence `last_seen < ttl`, local transcript tail mtime `< 600s`, optional same-host `owner_pid` `os.kill(pid, 0)`, and dirty working-tree check defaulting to `status: blocked` instead of `todo` so half-finished crash edits aren't overwritten).
   - **Configurable Stall, Long-Lock & Offline Auto-Reclaim Policy (`reclaim:` in `eos_repo_config.yaml`, editable in Dashboard Settings):**
     - `auto_reclaim_enabled` (default `false` in solo mode so long local builds are never interrupted unless opted in; configurable to `true`), `idle_timeout_minutes` (default `60`), `blocking_timeout_minutes` (default `30` — tighter idle deadline whenever downstream open `todo` cards depend on the locked card or wait on its `owns_paths`), `max_blocking_claim_minutes` (default `null` / optional hard wall-clock cap such as `120` min so an extraordinarily long task actively blocking the swarm auto-releases even if still heartbeating!), `local_stall_minutes` (default `20`), `local_dirty_action` (`"block"` default | `"todo"`), `remote_uncommitted_action` (`"todo"` default — returns offline remote card with no visible commits cleanly back to the pool while incrementing `claim_epoch`), `notify_board` (`true`).
     - **Admin/Leader manual force-release:** Leader (or local owner in solo mode) can manually force-release any claimed/stalled/long-running card immediately via `epic.py reclaim <ID> --epic ... --by <leader> --force --to-status todo|blocked --reason "..."` (bypassing liveness checks, incrementing `claim_epoch` so the displaced agent fails closed on next action, and posting a board warning).
     - **`epic.py reclaim --check-stalls` & `epic.py reclaim --sweep` (plus automatic pre-`ready`/`claim` sweep when `reclaim.auto_reclaim_enabled: true`):**
       - **Remote / cross-device offline stall OR max-blocking-duration exceeded:** when a card is held by another host/user whose presence `last_seen` exceeds `blocking_timeout_minutes` (if blocking downstream cards) or `idle_timeout_minutes`, OR when total claim elapsed time exceeds `max_blocking_claim_minutes` while blocking downstream cards, auto-releases it back to `todo` (incrementing `claim_epoch`, logging `[auto-reclaimed: ...]` in `## History`, and posting a `priority="high"` `warning` on `.eos-board/`).
       - **Automatic Priority Boost on Reclaimed Blocking Cards (`boost_blocking_priority: true` default):** Whenever a card that is actively blocking downstream cards (or has `--boost-priority`) is auto-released (or force-released to `todo`), automatically promote its numeric `priority` to **top-of-queue** (sparse midpoint strictly ahead of the current top `todo` card, bumping `queue_rev`) so the very next available agent picks it up immediately!
       - **Local device stall:** evaluates all 4 local signals (`owner_pid` dead or heartbeat + transcript silent > `local_stall_minutes`) and classifies into `healthy`, `stalled_clean` (safe to auto-release to `todo` when enabled, also boosting priority if blocking!), or `stalled_dirty` (uncommitted local edits detected -> moves to `status: blocked` and posts an urgent `@owner` escalation rather than overwriting uncommitted work!).
2. **Cross-epic `owns_paths` collision check, glob/case fix & `epic.py renumber`:**
   - Check cross-epic active claims inside `claim_card()` via scoped `_scan_active_card_path_owners(repo_root)`.
   - Unify `_paths_overlap()` into one shared helper fixing prefix-glob vs. suffix-glob false negatives (`src/a*.py` vs `src/*_test.py`) and macOS APFS case normalization; warn in `validate()` / `quick_capture_card()` when two unsequenced open `todo` cards declare overlapping `owns_paths`.
   - Add `epic.py renumber <OLD_ID> <NEW_ID> --epic ...` to recover cleanly from offline duplicate card IDs (rewriting `id:`, `depends_on`, `related`, and `OWNER_INBOX.md`), plus optional handle-suffixed IDs (`S1-05-alice`) in `multi_user` mode.
3. **Archive safety & watermark + Git rebase/worktree resilience:**
   - Refuse `archive_board()` while `control.paused` or unread escalations / `pending_moderation` items exist unless `force=True`; persist `archive_watermark_ts` so `_merge_messages()` never resurrects archived messages on `board sync`.
   - Detect `.git/rebase-merge` / `MERGE_HEAD` in `validate_decisions()` (warn cleanly instead of crashing) and resolve `eos_chat_store` via `resolve_primary_repo_root()`.
4. **CLI & Checkpoint Performance (`D02` Perf-2):**
   - Release `epic_lock` **before** the read-only cross-epic stale check in `run_checkpoint()`, give `scan_repo_stale_evidence()` a dedicated fast path (checking ONLY card `evidence:` + `_eos/audit/`, skipping specs/decisions/KG/board — **10–20× faster**), cache `find_epic_folder`, pass loaded `cards`/`follow` through `render_epic` → `validate` → `run_checkpoint` (eliminating 5× duplicate `load_cards`), and batch `_is_gitignored` via `git check-ignore --stdin`.

### `S2-04` — Serverless 10-Minute Metaswarm Invites, GitHub Identity & Leader Kick/Revoke
1. **Serverless Expiring Invite Protocol (`framework/eos_board.py` + `epic.py team invite|join|kick|invites`):**
   - **GitHub/Git auth foundation:** Collaborators authenticate to the Git remote using their GitHub credentials (SSH key or HTTPS) and optional GitHub SSH signing keys (`eos/allowed_signers`); EOS's Leader (`team.leader`) manages Metaswarm membership without any backend server or database.
   - **Leader creates expiring invite (`epic.py team invite --github <gh_user> [--handle <h>] --role member|contributor|observer [--ttl 600]`):**
     - Generates a single-use `invite_id` + 128-bit cryptographic nonce (`secrets.token_urlsafe(24)`), default TTL `600s` (10 minutes; clamped `60s..86400s`).
     - Stores **ONLY the SHA-256 `token_hash`** + `{invite_id, handle, github_username, role, issued_by, issued_at, expires_at, status: "pending"}` in `.eos-board/invites.json` synced via Leader's `refs/eos/control` — the plaintext invite token is **never** written to Git or disk.
     - Outputs a compact self-contained `eos-invite://v1/<b64url>` link + 1-line CLI command (`python3 eos/epic.py team join <token>`) that the Leader emails/messages to the invitee.
   - **Invitee redeems invite (`epic.py team join <token> [--handle <h>] [--ssh-pub <path>]`):**
     - Verifies local expiry (`now <= expires_at`), verifies `sha256(token) == invite["token_hash"]` and `status == "pending"` against synced `refs/eos/control`, refuses expired/revoked/already-used tokens loudly (`InviteError`).
     - Writes invitee's local `.eos-local/identity.json` (`0600`), records a single-use join receipt (including optional SSH public key + GitHub handle) on `refs/eos/users/<handle>`, and marks the invite redeemed upon Leader acceptance (`epic.py team accept-join <invite_id>` or automatic sync-time finalization into `team.members` + `eos/allowed_signers`).
   - **Leader Kick / Revoke (`epic.py team kick <handle> --by <leader> [--reason "..."]`):**
     - Leader-only (`can_manage_team(role) == (role == "leader")`).
     - Immediately records `{uid, handle, revoked_at, revoked_by, reason}` in `control.revoked_members` (synced on `refs/eos/control`, bumping control epoch so peers immediately reject future messages/claims/reservations from the kicked member at ingest time), strips their key from `eos/allowed_signers` (busting `verified_refs.json` cache), auto-reclaims any active `in_progress` cards / path reservations held by them (incrementing `claim_epoch` + priority-boosting blocking cards), and prints the GitHub repo access URL reminder (`https://github.com/<owner>/<repo>/settings/access`).
