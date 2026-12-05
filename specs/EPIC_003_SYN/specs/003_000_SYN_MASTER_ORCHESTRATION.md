# 003_000_SYN — Live Kanban Queue-Sync, Pause-Mode Check-Ins & Multi-User Directive Resolution

> **Scope & Authority:** Governing design specification for `EPIC_003_SYN` (synthesized from Crucible `C02` + `C01`/`C03`). Depends on `EPIC_002_SEC/S1-02` (zero-nested-lock invariant & `unreserve` pause fix). Live status lives exclusively in `_eos/STATE.md`, `_eos/generated/DAG.md`, and `_eos/work/S*.md`.

---

## 1. Wave 1 — Atomic Kanban Reorder, Insert-at-Top & Mechanical Queue-Sync (`S1-01`, `S1-02`)

### `S1-01` — Single-Lock Atomic Reorder, Filtered-Column Fix & Insert-at-Top Priority
1. **Single-lock `reorder_cards()` (`framework/eos_control.py`):**
   - Acquire `with epic_mod.epic_lock(ep):` ONCE around `load_cards`, claimed-card re-check (`409 card_claimed_by_agent` if `dragged_card_id` is claimed; skip other claimed cards), and all card priority mutations so mid-loop claim races can never produce torn or duplicate priorities.
2. **Filtered-column slot-permutation safety (`app.js` + `eos_control.py`):**
   - When the user drags inside a filtered Kanban column, permute only the existing sorted priority slots owned by the cards in `ordered_card_ids` (initializing unranked cards after max priority) rather than overwriting with colliding `10, 20, 30...`.
3. **First-class `priority` & `insert_position: "top"|"bottom"` on `new_card()` & Quick Add:**
   - Support `--priority` / `insert_position="top"` on `epic.py new`, `epic.py bug`, `eos_control.quick_capture_card()`, and Dashboard `+ Quick Add` modal (`P0` bugs default to `top`).
   - Under `epic_lock`, inserting at `"top"` assigns `priority: 10` and shifts existing unclaimed prioritized cards `+10` so new urgent work never sinks below unranked `S1..S7` cards in `ready_cards()`.
4. **Dependency-inversion hint:** Return `blocked_by_open_deps` from `reorder_cards()` when a dragged card depends on an open `todo` card below it, letting the UI offer a 1-click toast to also elevate its prerequisite.

### `S1-02` — Deterministic `queue_rev`, Dual-Channel Alerts & Fail-Closed Claim Precedence Gate
1. **Deterministic Queue Revision (`queue_rev`):**
   - `queue_rev = f"q{local_seq}:{sha256(ordered_ready_ids_and_priorities + approved_pending_inbox_ids)[:8]}"` (monotonic `local_seq` stored in gitignored `.eos-board/queue_revs.json`).
2. **Dual-channel emission on queue mutations (`reorder_cards`, `set_priority`, `set_hold`, `quick_capture_card` todo, `add_follow_on`):**
   - Under `epic_lock`: upsert a coalesced `_eos/OWNER_INBOX.md` entry (`kind: queue_reorder|priority_change|new_card`, coalescing consecutive unacked `queue_reorder` entries within 15s to prevent drag spam).
   - **After releasing `epic_lock`**, under `board_lock`: bump `queue_revs.json` and post a `kind="directive"`, `sender_type="human_owner"`, `priority="high"` event to `.eos-board/messages.jsonl`.
3. **Fail-closed `claim_card()` precedence & inbox gate (`QueuePrecedenceError`, exit code `2`):**
   - Inside `epic_lock`, refuse claiming `card_id` if:
     - There are unacked `approved` Owner Inbox entries targeting `card_id` or epic-wide queue changes, OR
     - An unblocked, unclaimed, unheld ready card `A != card_id` has strictly higher priority (`card_priority(A) < card_priority(card_id)` or `P0` bug ahead of non-`P0`), OR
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
   - Polls `.eos-board/control.json` + `messages.jsonl` every 2–3s with structured JSON output and explicit exit codes:
     - `0` (`RESUMED`): `paused` flipped to `false` (returns `resume_message`, `queue_rev`, pending inbox).
     - `10` (`OWNER_PROMPT_WHILE_PAUSED`): new human message arrived while still paused (agent collects worker status on LAN, posts `--kind checkin --reply-to <MSG-ID>`, stays paused, and re-enters `board watch`).
     - `11` (`STILL_PAUSED_TIMEOUT`): timeout elapsed while still paused.

### `S2-02` — Multi-User Directive Conflict Resolution (`conflict_held`) & Stress Tests
- Add `Approval: approved | pending_moderation | conflict_held | superseded | rejected` and `Scope:` metadata to `_eos/OWNER_INBOX.md` entries.
- Lower-rank directives enter `pending_moderation` (ignored by swarms until Leader approves); Leader directives supersede overlapping lower-rank pending directives; equal-rank overlapping directives on the same `scope_key` (`board:global`, `epic:<ID>`, `card:<ID>`) transition both to `conflict_held` (scoped strictly so unrelated epics keep running!) and emit a deduplicated `escalation` tagging both users.
- Add `epic.py inbox approve <ID>` and `epic.py inbox resolve --winner <ID> --supersedes <OTHER_ID> --by <leader>`.
- Add `multiprocessing` stress tests verifying: (a) `reorder_cards` racing `claim_card` (zero torn priorities, zero deadlocks), (b) 3-worker parallel fan-out wave + mid-wave priority preemption, (c) Pause + mid-pause owner question + `board watch` check-in staying blocked until explicit `resume`, and (d) deterministic offline `refs/eos/board` conflict convergence.
