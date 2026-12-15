# Local Metaswarm Handbook: Running Multiple Chats & IDEs on One Machine

Run multiple AI coding sessions in parallel on the same repository and epic — for example, two or three **Antigravity `/swarm` chats** alongside **Claude Code**, **OpenAI Codex**, and **Grok Build (formerly Cursor)** — with zero invites, zero cloud servers, and mechanical collision prevention. This guide serves solo developers and local coordinators orchestrating concurrent sessions on one workstation.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Zero-Invite Automatic Coordination on One Device](#zero-invite-automatic-coordination-on-one-device)
7. [Mixing Tools and Multiple Chats Safely](#mixing-tools-and-multiple-chats-safely)
8. [Partitioning File Scopes vs. Git Worktrees](#partitioning-file-scopes-vs-git-worktrees)
9. [Watching Dashboard Board and Presence](#watching-dashboard-board-and-presence)
10. [Steering Running Swarms Without Breaking Locks](#steering-running-swarms-without-breaking-locks)
11. [Avoiding Main Branch Commit Collisions](#avoiding-main-branch-commit-collisions)
12. [Conversation Forking Safety (`/fork` & `ForkedSessionError`)](#conversation-forking-safety-fork--forkedsessionerror)
13. [Transcript Retry-Loop Stall Detection](#transcript-retry-loop-stall-detection)
14. [Chaining Overnight and Sequential Swarms With Sentinels](#chaining-overnight-and-sequential-swarms-with-sentinels)
15. [Single-Orchestrator Background Swarm Chains (`cns chain`) & Follow-On Ledger (`cns followon`)](#single-orchestrator-background-swarm-chains-cns-chain--follow-on-ledger-cns-followon)
16. [Tool-Agnostic Launch Prompts, Program Orchestrator & Chain Watcher](#tool-agnostic-launch-prompts-program-orchestrator--chain-watcher)
17. [Pre-Flight Checklist and Honest Boundaries](#pre-flight-checklist-and-honest-boundaries)
18. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

A single coding chat works well for one task, but larger features quickly exceed one context window or benefit from running different AI tools side by side. A **Local Metaswarm** lets independent chats and IDEs share one live state on your machine so they never double-claim cards or clobber each other's files.

SwarmCNS™ does not replace your IDE's native swarm or subagent orchestrator. Instead, it gives independent swarms a shared, crash-safe nervous system grounded in plain Git-tracked `_cns/` cards, gitignored `.cns-board/` coordination files, and optional `git worktree` checkouts.

| Mode | Scope | Coordination Layer |
| :--- | :--- | :--- |
| **Single-app Swarm** *(e.g., one Antigravity `/swarm` chat)* | Subagents inside **one chat session** in **one tool** | Ephemeral IDE in-memory board ("LAN") |
| **Local Metaswarm** | **Multiple independent chats or tools** working on the **same repo on one machine** | `_cns/` cards, gitignored `.cns-board/`, and `git worktree` checkouts ("WAN") |

### The Strict LAN-vs-WAN Rule

Keeping internal subagent chatter separate from cross-session coordination prevents lock contention and noisy boards:

- **Inside one swarm ("LAN"):** Implementation workers spawned inside a single `/swarm` chat communicate **only** on their native IDE board, and never read or post to `cns/epic.py board` or touch `_cns/` or `cns/`.
- **Between swarms and standalone sessions ("WAN"):** Only swarm coordinators (`--role coordinator`), standalone sessions (`--role standalone`), or an optional overarching lead session (`--role program-lead`) claim cards, update `_cns/`, and post to `cns/epic.py board`.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role or Scenario | Trigger Event | How a Local Metaswarm Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Mixing AI Tools on One Epic** | Running Antigravity `/swarm` for backend APIs alongside Claude Code for billing and Codex for tests | Each session uses a unique `--agent` handle, `--owns-paths` scope, and shared `.cns-board/` via `--git-common-dir` | Zero double-claimed cards and zero overwritten files across tools |
| **Parallel Builds & Test Suites** | Two chats need to run `pytest` or builds simultaneously | Pairs `git worktree add` + `epic.py claim --worktree ... --branch ...` before dispatching workers | Eliminates `.git/index` and build-directory races while lighting up Dashboard live trains |
| **Forking an Active Chat (`/fork`)** | Splitting an IDE or CLI session mid-feature | Mechanical `session_id` fencing (`ForkedSessionError`) blocks the fork from touching the parent's card | Fork safely claims a fresh non-overlapping card instead of releasing live work |
| **Overnight Multi-Wave Execution** | Chaining Wave 1 -> Wave 2 -> Wave 3 across fresh contexts | Coordinates via `cns chain` (`mode: background`), `epic.py sentinel`, and `cns followon` | Runs streams in isolated worktrees from one Orchestrator chat without manual prompt copy-pasting or dropped follow-ons |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Running Antigravity, Claude Code & Codex Together on `EPIC_001_APP`

1. **Pre-Dispatch Claim (`ag-auth`):** Before spawning subagents inside an Antigravity `/swarm` chat, the coordinator runs `epic.py claim S1-01 --agent ag-auth --owns-paths src/auth/ --branch feat/s1-01`. In the Dashboard **Overview Subway Map**, `S1-01` immediately shows a pulsing live-train ring.
2. **Parallel Worktree Claim (`claude-api`):** In a separate terminal, a Claude Code session runs `epic.py ready`. Because `S1-01` is locked, Claude Code creates a sibling `git worktree` and claims `S1-02` (`--owns-paths src/billing/ --worktree ../repo-wt-s1-02 --branch feat/s1-02`).
3. **Cross-Session Contract Question:** `ag-auth` posts a quick schema question to `@claude-api` on the SwarmCNS board (`board post --kind question`). `claude-api` checks `board read --for claude-api --unread`, replies in-thread (`--kind answer`), and both sessions stay in their own file scopes.
4. **Live Owner Steering & Clean Merge:** Midway through the run, the human posts a high-priority directive straight to the active swarm (`board post --to-epic EPIC_001_APP --kind directive`) and watches progress on `http://127.0.0.1:8765`. Once `ag-auth` and `claude-api` verify and merge their feature branches, the coordinator runs `epic.py checkpoint` once on `main` and broadcasts `--done`.

```text
[board post] ag-auth -> @claude-api (S1-01): "Keep JWT sub claim as UUID string?"
[board post] claude-api -> @ag-auth (reply-to MSG-...): "Confirmed — UUID string in v2."
[board post] owner -> @ag-auth (--to-epic EPIC_001_APP, high): "Add rate-limit unit test before releasing."
[checkpoint] S1-01 & S1-02 merged to main -> checkpoint clean -> ag-auth posted --done handoff.
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Verify `.gitignore` Hygiene & Launch the Live Dashboard

Ensure `.cns-board/`, `.cns-site/`, `.cns-chat/`, `.cns-local/`, and `**/.cns.lock` are in `.gitignore`, then launch the local writable Dashboard on loopback:

```sh
# Launch the local writable Dashboard on loopback 127.0.0.1:8765
python3 cns/epic.py site serve --writable --port 8765
```

### Step 2: Claim Disjoint Scopes from Each Session

In **Chat 1** (coordinator or standalone session), inspect ready cards and lock the first card before spawning workers:

```sh
# 1. Inspect ready cards and active peers
python3 cns/epic.py ready --epic specs/EPIC_001_APP

# 2. Register presence (optional if immediately claiming)
python3 cns/epic.py board heartbeat --agent antigravity-chat-1 --role coordinator --epic specs/EPIC_001_APP

# 3. Atomically claim the top card with explicit file ownership
python3 cns/epic.py claim S1-01 --agent antigravity-chat-1 --epic specs/EPIC_001_APP \
  --owns-paths src/auth/ --branch feat/s1-01
```

In **Chat 2**, create a linked `git worktree` whenever parallel builds or tests run simultaneously, and claim the next ready card:

```sh
# Create an isolated worktree and record its path and branch on the claim
git worktree add ../repo-wt-s1-02 -b feat/s1-02 main
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP \
  --worktree ../repo-wt-s1-02 --branch feat/s1-02 --owns-paths src/billing/
```

### Step 3: Coordinate Across Sessions on `.cns-board/`

Exchange API contracts or steering directives without touching another session's files:

```sh
# 1. Coordinator 1 asks Coordinator 2 a contract question
python3 cns/epic.py board post --from ag-auth --to @claude-api --kind question \
  --epic EPIC_001_APP --card S1-01 --message "Keep JWT sub claim as UUID string?"

# 2. Coordinator 2 checks unread messages, replies in-thread, and acknowledges receipt
python3 cns/epic.py board read --for claude-api --unread
python3 cns/epic.py board post --from claude-api --to @ag-auth --kind answer \
  --reply-to MSG-20261206-120102-a1b2c3 --message "Confirmed — UUID string in v2."
python3 cns/epic.py board ack --agent claude-api
```

### Step 4: Merge, Release & Run `checkpoint` Once on `main`

When a card finishes, merge its branch to `main`, release the card, broadcast `--done`, and run `checkpoint` once on `main`:

```sh
# 1. Clear worktree metadata and release the merged card
python3 cns/epic.py release S1-02 --agent claude-code-1 --status done --clear-worktree \
  --note "Merged feat/s1-02 to main" --epic specs/EPIC_001_APP

# 2. Broadcast completion handoff so presence moves cleanly to Recently Completed
python3 cns/epic.py board post --from claude-code-1 --to @all --kind handoff --epic EPIC_001_APP --card S1-02 --done \
  --message "S1-02 complete; src/billing/ lock released."

# 3. Run checkpoint once on main after merging completed card branches
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

The sections below provide the complete technical reference for Local Metaswarms: automatic single-device locking, multi-tool session auto-capture, CAS fencing, `git worktree` vs. `--owns-paths` isolation, Dashboard alerts, live steering rules, collision recovery, `/fork` safety, transcript retry-loop stall detection, Sentinel chaining, and the optional Program Orchestrator contract.

[↑ Back to Top](#table-of-contents)

---

## Zero-Invite Automatic Coordination on One Device

When every chat and IDE runs on **your own machine**, coordination works out of the box with no `team:` configuration or invites. SwarmCNS detects your primary checkout automatically, serializes state mutations at the OS level, and stays completely quiet until a second session joins.

| Mechanism | How It Works Under the Hood |
| :--- | :--- |
| **Shared board across linked worktrees** | Resolves your primary checkout via `git rev-parse --git-common-dir`, so Chat A in the main repo and Chat B in a linked `git worktree` share the exact same `.cns-board/` directory and `_cns/work/` lock space. |
| **OS-level atomic serialization** | Every `claim`, `release`, `board reserve`, `board post`, and Kanban reorder acquires an advisory POSIX `flock` (never nesting `epic_lock` with `board_lock`) and writes via same-directory `mkstemp` + `fsync` + `os.replace`. |
| **Auto-quiet solo mode** | When `<= 1` session is active and no unread direct messages exist, `.cns-board/` stays silent (`should_surface: false`). Once a second session claims a card or posts a heartbeat, `ready` and `claim` surface peers and messages automatically. |

*(Exception: Unacknowledged `human_owner` or `human_collaborator` directives — and any `high` or `critical` directives — always appear in a `📣 OWNER PRIORITY DIRECTIVES` banner, even in solo mode.)*

[↑ Back to Top](#table-of-contents)

---

## Mixing Tools and Multiple Chats Safely

Because SwarmCNS operates through plain files and a pure-Python CLI (`cns/epic.py`), you can freely combine **Antigravity**, **Claude Code**, **OpenAI Codex**, **Grok Build (Cursor)**, **Windsurf**, and terminal scripts in the same Metaswarm. Giving each session a clear handle lets SwarmCNS track who owns what, detect your tool automatically, and protect card order against races.

### Unique Agent Identifiers and Session Auto-Capture

Give each independent chat or CLI window a distinct `--agent` handle (such as `ag-auth`, `ag-ui`, `claude-api`, `codex-tests`, or `cursor-docs`). When you run `epic.py claim` or `epic.py status ... in_progress`, SwarmCNS automatically reads ambient session environment variables to record where the session lives:

| Coding Tool | Ambient Env Vars Inspected | Recorded `session_tool` |
| :--- | :--- | :--- |
| **Antigravity** | `ANTIGRAVITY_CONVERSATION_ID` | `antigravity` |
| **Claude Code** | `CLAUDE_SESSION_ID`, `CLAUDE_CODE_SESSION_ID` | `claude-code` |
| **OpenAI Codex** | `CODEX_SESSION_ID`, `CODEX_THREAD_ID` | `codex` |
| **Cursor / Grok Build** | `CURSOR_SESSION_ID`, `CURSOR_TRACE_ID`, `TERM_PROGRAM=cursor` | `cursor` |

You can also set or override session metadata explicitly on `claim`:

```sh
# Claim with explicit tool label, human-readable chat title, and test directory scope
python3 cns/epic.py claim S1-03 --agent codex-tests --epic specs/EPIC_001_APP \
  --session-tool codex --chat-title "Billing Integration Tests" \
  --owns-paths tests/billing/
```

### Queue Precedence and Compare-and-Swap Fencing

When multiple chats pull from the same epic, SwarmCNS enforces strict ordering and optimistic concurrency checks so no session jumps the queue or overwrites a newer claim:

| Safeguard | Error / Flag | Exact Behavior |
| :--- | :--- | :--- |
| **Queue Precedence Gate** | `QueuePrecedenceError` (exit `2`) | `claim` enforces pending Owner Inbox directives and unified `(priority, p0_bug_rank, card_sort_key)` order among locally eligible cards. Fails closed if higher-priority work is ready unless you ack the directive (`inbox ack`) or pass `--ack-precedence "<reason>"`. |
| **Kanban CAS** | `--queue-rev <rev>` | Pass `--queue-rev` from `ready --json` so `claim` fails closed if a human reordered the Kanban queue in the Dashboard between `ready` and `claim`. |
| **Claim Epoch Fencing** | `StaleClaimEpochError` (`--expected-claim-epoch <N>`) | Every `claim` increments the card's monotonic `claim_epoch`. Guard `claim` or `release` with `--expected-claim-epoch` so a paused or stale session never overwrites a reclaimed card. |

[↑ Back to Top](#table-of-contents)

---

## Partitioning File Scopes vs. Git Worktrees

Two chats editing different files on one checkout can coordinate purely with declared file scopes (`--owns-paths`), while two chats running parallel builds or test suites need separate `git worktree` directories so `.git/index` and build artifacts never collide. SwarmCNS supports both modes and lets you combine them.

| Scenario | Recommended Isolation | How SwarmCNS Enforces It |
| :--- | :--- | :--- |
| **Strict disjoint files, sequential commits** | Shared working tree + `--owns-paths` | `claim` hard-refuses any overlapping file, directory, or glob claim or reservation. |
| **Parallel editing, building, or testing** | Isolated `git worktree` per card/swarm + `--worktree` + `--branch` | Prevents `.git/index` and build-artifact collisions; path overlaps warn by default. |
| **Parallel worktrees that must never touch the same file** | Isolated `git worktree` + `strict_path_locks: true` (or `--strict-paths`) | `claim` hard-refuses overlapping `owns_paths` even across separate worktrees. |

### Declaring and Expanding Owned Paths

Always pass `--owns-paths` when claiming (or set `owns_paths:` at creation time via `epic.py new`). If an agent discovers mid-flight that it needs an extra file, expand its active claim atomically before editing:

```sh
# Atomically expand an active claim's file scope before editing the new file
python3 cns/epic.py claim S1-01 --agent ag-auth --epic specs/EPIC_001_APP \
  --owns-paths src/auth/ src/middleware/session.py
```

If another active card or board reservation already holds `src/middleware/session.py` on a shared checkout, `claim` refuses immediately. When a human intentionally wants parallel overlap across separate branches for a planned manual merge, pass `--allow-overlap`.

### Atomic Reservations Before Creating Files or IDs

Before creating a new epic folder, new card ID, or brand-new file that does not exist on disk yet, reserve it atomically on `.cns-board/`. Reservations default to a `1800`-second TTL (max `7200` seconds) and are enforced automatically by `claim`:

```sh
# Reserve the next free EPIC_<NNN> number
python3 cns/epic.py board reserve epic --agent ag-auth --note "Telemetry epic"

# Reserve the next card ID in a stage
python3 cns/epic.py board reserve card --epic specs/EPIC_001_APP --stage S1 --agent ag-auth

# Reserve not-yet-created file paths (enforced automatically by claim)
python3 cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent ag-auth --epic EPIC_001_APP

# Inspect active reservations or release one early
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/telemetry/ring_buffer.py --agent ag-auth
```

### Setting Up Linked Git Worktrees & the Pre-Dispatch Claim Rule

**Mandatory Pre-Dispatch `epic.py claim` Rule:** Before a `/swarm` coordinator (or any multi-subagent orchestrator) spawns isolated worker branches or linked `git worktree`s, it **must** run `epic.py claim <ID>` on the primary checkout first (and `release --status done` on merge).

Why this rule matters:

- **Real-time collision lock:** Setting `status: in_progress`, `agent:`, and `owns_paths` up front prevents a second chat or tool from claiming the same card while your workers are mid-flight.
- **Live Dashboard visibility:** Active claims light up **Overview Subway Map** pulsing live-train halo rings and Dashboard presence immediately instead of appearing idle until merge.

Standard `git worktree add` works cleanly out of the box even while `worktree.enabled: false` stays set in `cns/cns_repo_config.yaml`. *(To enforce hard file-scope locks even across separate worktrees, add `strict_path_locks: true` at top level or under `coordination:` in `cns/cns_repo_config.yaml`, or pass `--strict-paths` to `claim`.)*

[↑ Back to Top](#table-of-contents)

---

## Watching Dashboard Board and Presence

Start the local writable Dashboard on loopback `127.0.0.1` alongside your Metaswarm to watch every session, progress map, and message thread in real time (`python3 cns/epic.py site serve --writable --port 8765`).

Open **Overview** (for the 3-mode **Live Visual Progress Map**: `Subway Map | Completion Grid | Gantt Timeline`) and the **Board & Swarms** tab to inspect live swarm state:

- **Active Sessions & Presence Roster:** Lists every active coordinator or standalone session (`agent`, `role`, `tool`, `host`, active `epic`/`card`, declared `owns_paths`, and `last_seen`).
- **Recently Completed / Released:** Displays sessions that posted `--done` or released their card cleanly.
- **Main Agent Stream & Threads:** Shows threaded messages with 1-click copyable `MSG-...` ID chips and type-ahead autocomplete on `To` and `Reply To`.
- **Direct to You (`@owner`) & Action-Intent Pills:** Surfaces escalations and messages directed to `@owner` with **`FYI · No Action Needed`** vs. **`Decision / Reply Needed`** pills and 1-click **`✓ Mark Read`**.
- **Live Session Jump & Redacted Transcript Peek:** Clicking any claimed card in Kanban or Overview shows tool-specific session links (`conversation://`, `claude --resume`, `codex resume`, `cursor://file/...`) and a secret-redacted live transcript tail via `GET /api/transcript`.

### Opt-In Browser Desktop Alerts (`🔔 Alerts`)

Click **`🔔 Alerts`** in the Dashboard header utility bar (active whenever live API mode and the HTML5 `Notification` API are available) to receive native OS desktop notifications on live refreshes for five high-signal transitions:

| Trigger Event | Condition |
| :--- | :--- |
| **Actionable Direct Messages** | Unread `Decision / Reply Needed` message directed to `@owner` |
| **Owner Decisions** | Cards entering `Awaiting Your Decision` (`awaiting: owner`) |
| **Sentinel Flips** | Overnight Sentinels transitioning to `READY` or `BLOCKED` |
| **Metaswarm Pauses** | Board control transitioning to `PAUSED` |
| **Epic Completions** | An epic reaching `100%` completion |

Existing backlog items are seeded on opt-in so old events never spam you, and fired event IDs are deduplicated in `localStorage`.

### Archived Board History

Active `.cns-board/messages.jsonl` logs automatically roll past `500` messages (or manually via `board archive`) into `.cns-board/archive/<epic>/board-NNN.jsonl`. Search and inspect archived threads directly from the CLI:

```sh
# Search board history, list archives, read a shard, or archive manually
python3 cns/epic.py board search "ring_buffer"
python3 cns/epic.py board archives
python3 cns/epic.py board read --archive board-001
python3 cns/epic.py board archive --confirm
```

[↑ Back to Top](#table-of-contents)

---

## Steering Running Swarms Without Breaking Locks

Actively claimed cards (`status: in_progress` or non-empty `agent:`) are **locked mid-flight**: the Dashboard highlights them in cyan and rejects direct edits with `HTTP 409 card_claimed_by_agent` (`CardClaimedError` in Python). This lock prevents a human or another agent from changing acceptance criteria underneath a running session.

Use these four non-destructive steering channels instead:

### 1. Owner Inbox (`_cns/OWNER_INBOX.md`)

Queue a durable directive that agents inspect on `ready`, `brief`, `state`, and `checkpoint`, then acknowledge once applied:

```sh
# Queue a durable directive targeting an active card
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --card S1-01 \
  --kind directive --message "Keep backwards compatibility for v1 payload headers"

# Agent acknowledges the directive after applying it
python3 cns/epic.py inbox ack OI-20261206-121000-001 --epic specs/EPIC_001_APP \
  --by ag-auth --note "Added v1 header fallback"
```

### 2. Direct Live-Swarm Messaging (`--to-epic` & `Message @<agent>`)

Never ask a human to copy-paste an update, approval, or ops finding into an already-running swarm chat when you can deliver it straight to that swarm's message board. Always inspect live sessions with `epic.py board presence` first, then route directly by epic with `--to-epic` (or click **`💬 Message @<agent>`** in the Dashboard card inspector).

When `--to-epic <EPIC_ID>` is passed, SwarmCNS inspects active sessions in `.cns-board/presence.json` (normalizing paths like `specs/EPIC_001_APP` to `EPIC_001_APP` and excluding the sender):

| Active Presence on `<EPIC_ID>` | Resolved `to` Target | Behavior |
| :--- | :--- | :--- |
| **1 active coordinator** (`role=coordinator` or `coordinator` in handle) | `@<coordinator>` | Routes directly to the coordinator and records `resolved_recipients`. |
| **1 active non-coordinator agent** | `@<agent>` | Routes directly to that live agent handle. |
| **Multiple active non-coordinator agents** | `@all` (`epic=<EPIC_ID>`) | Scopes broadcast to the epic and lists all live handles in `resolved_recipients`. |
| **No live session active** | *(fails closed, exit `1`)* | Returns actionable offline guidance (`epic.py inbox add` or fresh-session prompt). Pass `--allow-offline` to intentionally queue with `to=@all`. |

```sh
# 1. Inspect active sessions before drafting a message or prompt
python3 cns/epic.py board presence

# 2. Route an authorized directive straight to a running epic swarm (with JSON receipt)
python3 cns/epic.py board post --from owner --sender-type human_owner \
  --to-epic EPIC_001_APP --kind directive --priority high \
  --message "Add rate-limit unit test before releasing." --json

# 3. Intentionally queue on the board even if the target epic is currently offline
python3 cns/epic.py board post --from owner --sender-type human_owner \
  --to-epic EPIC_001_APP --allow-offline --kind directive --priority high \
  --message "Pick up rate-limit coverage on next startup."
```

Follow this **3-step mid-run routing ladder** whenever a human adds an item, approval, or change while swarms are running (always inspect `epic.py board presence` first):

1. **Orchestrator active (`--role program-lead`):** Route the item directly to `@program-lead` via `epic.py board post` (send immediately if already authorized/requested, or state clearly that you will post it directly on approval).
2. **No Orchestrator running:** Route directly to the right active swarm via `epic.py board post --to-epic <EPIC_ID>` (or `@coordinator`) and report the posted `MSG-...` ID and resolved live recipient(s). If human approval is needed first, state under `## Decisions for you` that once approved you will post directly to the running swarm's SwarmCNS message board with no copy-pasting needed.
3. **Two or more swarms with no Orchestrator yet:** When `>= 2` swarms are active or Sentinel-chained and no `--role program-lead` session is running, also offer the optional Program Orchestrator (stay in this chat vs. open a fresh chat vs. skip).

Reserve copy-paste prompts for launching a **brand-new** session, when `board presence` shows no live session on that epic, or when a hard boundary prevents direct delivery (explicitly explaining why). Running swarm coordinators check unread board messages (`epic.py board read --for <you> --unread`) between waves alongside automatic `📣 OWNER PRIORITY DIRECTIVES` banners.

### 3. Queue a Follow-On Card (`depends_on`)

Create a follow-on card wired with `depends_on: [S1-01]` from the Dashboard card inspector or via `epic.py new`. It stays out of `ready` until `S1-01` finishes cleanly.

### 4. Emergency Pause / Resume (`board pause`, `board watch`, `board resume`)

Halt all new claims immediately across every local chat and require active coordinators to check in before proceeding:

```sh
# Pause new claims, inspect control state, and resume when ready
python3 cns/epic.py board pause --message "Hold new claims for schema review"
python3 cns/epic.py board status
python3 cns/epic.py board resume --message "Schema approved — resume ready queue"
```

While paused, any running coordinator enters `board watch` and branches strictly on its exit code:

```sh
# Poll pause control cleanly with deterministic exit codes
python3 cns/epic.py board watch --agent ag-auth --timeout 30
# Exit 0  = RESUMED (safe to re-check ready and resume)
# Exit 10 = OWNER_PROMPT_WHILE_PAUSED (reply with --kind checkin --reply-to <MSG-ID>, stay paused!)
# Exit 11 = STILL_PAUSED_TIMEOUT (stay paused and re-enter board watch)
```

*(Outside emergency pause, `--role program-lead` Orchestrators and waiting coordinators can pass `--wake-on-message` to `board watch` for a zero-token `os.stat()` wakeup loop that exits `12` (`NEW_BOARD_MESSAGE`) immediately on unread board messages or `0` (`TIMEOUT`) after `--timeout` seconds; see [Program Orchestrator Operating Rules](#3-proactive-multi-swarm-program-orchestrator---role-program-lead).)*

[↑ Back to Top](#table-of-contents)

---

## Avoiding Main Branch Commit Collisions

Two simple rules eliminate `.git/index` races and merge conflicts across parallel local chats:

- **Never commit to `main` simultaneously from multiple chats:** Run each parallel chat on its own feature branch (`feat/<card-id>`) inside its own `git worktree`, or serialize commits through one designated integration coordinator.
- **Run `checkpoint` once on `main`:** Inside a swarm, only the coordinator runs `epic.py checkpoint`. Never run `checkpoint` inside multiple feature branches and try to merge conflicting `STATE.md` or `generated/` diffs — merge the card code and `_cns/work/<ID>.md` changes into `main` first, then run `checkpoint` once on `main`:

```sh
# Run checkpoint once on main after merging completed card branches
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### Handing Off Uncommitted Side-Chat Files & Sweeping Dangling Edits

When a separate side chat finishes files while an execution swarm is actively pushing to `main`, holding off on commits avoids index races — provided the side chat leaves a clean handoff rather than silent dangling files:

- **Uncommitted-Work Handoff (Producer Rule):** Any side chat that holds off on committing or pushing finished files because another swarm is running **must** immediately post a structured handoff on `.cns-board/` (to `@program-lead` if active on `board presence`, else to the active `@coordinator` / `--to-epic <EPIC_ID>`) listing the exact file paths (`--paths ...`), `ready-to-commit` vs `draft` status, and a suggested commit summary so the user can safely close or unpin the side chat.

```sh
# Post a structured uncommitted-file handoff before closing a side chat
python3 cns/epic.py board post --from side-chat-docs --to @program-lead --kind handoff \
  --paths docs/AGENT_PERMISSIONS.md \
  --message "Status: ready-to-commit | Suggested commit: docs: add agent permissions guide"
```

- **Dangling-Files Sweep (Consumer Rule — Orchestrator-First, Swarm-Coordinator Fallback):** Once the execution swarm pushes, if a `--role program-lead` Orchestrator is running, it sweeps those handoffs and inspects `git status` — committing explicitly `ready-to-commit` handoffs in a clean separate scoped commit and escalating any unexplained mystery dirty files under `## Decisions for you`. If **no** Orchestrator is running, the finishing Swarm Coordinator runs that same sweep right after pushing its own work (committing explicitly handed-off `ready-to-commit` files in a separate scoped commit, and **never** silently bundling or ignoring unexplained dirty files — always surfacing them under `## Decisions for you`).

### Recovering Stalled or Duplicate Local Claims

If a chat window crashed or closed mid-card, run `reclaim --check-stalls` first — it **only inspects** liveness signals (claim age, board presence `last_seen`, local transcript mtime plus [retry-loop stall detection](#transcript-retry-loop-stall-detection), and OS `owner_pid` + dirty tree check) without modifying any card. Then run `reclaim --sweep` (or `reclaim <CARD_ID>`) to perform the recovery (returning clean stalls to `todo`, moving dirty ones to `blocked`, and bumping `claim_epoch`):

```sh
# 1. Inspect 4-signal liveness across active claims (read-only; modifies nothing)
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP

# 2. Sweep all confirmed stalls (clean -> todo, dirty -> blocked, bumps claim_epoch)
python3 cns/epic.py reclaim --sweep --by owner --epic specs/EPIC_001_APP

# 3. Or reclaim one specific crashed session by card ID
python3 cns/epic.py reclaim S1-01 --by owner --reason "Chat closed unexpectedly" --epic specs/EPIC_001_APP
```

*(If uncommitted local edits exist, `reclaim` defaults to `status: blocked` via `local_dirty_action: block` so in-flight work is never silently overwritten.)*

If two offline or parallel sessions accidentally created the same card ID, renumber one cleanly across `depends_on`, `related`, and `OWNER_INBOX.md`:

```sh
# Renumber a colliding card ID cleanly across all references
python3 cns/epic.py renumber S1-05 S1-09 --epic specs/EPIC_001_APP --note "Resolve parallel ID collision"
```

[↑ Back to Top](#table-of-contents)

---

## Conversation Forking Safety (`/fork` & `ForkedSessionError`)

Modern AI IDEs and CLIs — including **Antigravity `v2.39.0`** (*"Fork in Current Folder"* and *"Fork in New Git Worktree"*) and CLI `/fork` commands — let you split an active conversation into a second parallel branch at any point. While convenient, a forked chat starts with a **new `session_id`** while inheriting the parent chat's transcript memory of previously claimed cards, branches, and `--agent` handles.

Without explicit fencing, a forked session can mistakenly believe it still owns the parent chat's active card, collide on the shared working tree, launch a duplicate `/swarm` coordinator, or release a card the parent session is still editing. SwarmCNS prevents these collisions mechanically and procedurally.

### Mechanical `session_id` Fencing (`ForkedSessionError`, Exit Code `2`)

Whenever `epic.py claim` runs, SwarmCNS auto-detects the caller's session ID (`ANTIGRAVITY_CONVERSATION_ID`, `CLAUDE_SESSION_ID`, `CODEX_SESSION_ID`, `CURSOR_SESSION_ID`, or explicit `--session-id`) and stores it on the card (`claimed_session_id` / `session_id`) as well as in `.cns-board/presence.json`.

Both `claim_card()` (when re-claiming or expanding `--owns-paths` on an active card) and `release_card()` enforce `evaluate_forked_session_gate()`:

| Condition | Gate Result | Behavior |
| :--- | :--- | :--- |
| Different `--agent` handle holds the card | `deny_other_agent` | Raises `CardClaimedError` (fail-closed ownership protection). |
| Same `--agent` handle, both card and caller have differing `session_id` values | `deny_forked_session_collision` | Raises `ForkedSessionError` (**CLI exit code `2`**) refusing the re-claim or release. |
| Matching `session_id`, legacy card/caller without `session_id`, or explicit `epic.py reclaim` | `allow` | Preserves backward compatibility while enabling safe recovery of dead parents. |

### Fork in Current Folder vs. Fork in New Git Worktree

Treat every forked chat as a **brand-new concurrent session** and follow the rules matching how you forked:

| Fork Mode | Shared State & Risk | Required Discipline |
| :--- | :--- | :--- |
| **Fork in Current Folder** | Shares the exact same working directory and `.git/index` as the parent chat. | Inspect `epic.py board presence` and `git status` first, adopt a fresh `--agent` handle (for example `<tool>-fork-<short>`), claim an **unclaimed non-overlapping** card, and never launch a duplicate `/swarm` on an epic that already has an active coordinator. |
| **Fork in New Git Worktree** | Gives the fork an isolated directory and branch, while sharing `_cns/` and `.cns-board/` via `git-common-dir`. | Follow worktree discipline: register `--worktree` and `--branch` on your new claim, keep `_cns/` edits and `epic.py checkpoint` on the primary checkout, verify `git merge-base --is-ancestor <branch> main` before `done`, and check `epic.py doctor` (`DOC-08`) so zero unmerged worktrees sit abandoned. |

```sh
# 1. Always inspect live sessions, working tree, and worktrees immediately after forking
python3 cns/epic.py board presence
git status
git worktree list

# 2. Adopt a fresh --agent handle and claim a separate ready card (never steal the parent's card)
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py claim S1-04 --agent ag-fork-01 --epic specs/EPIC_001_APP --owns-paths src/reports/

# 3. Run reclaim ONLY if the parent session actually crashed or closed
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim S1-01 --by ag-fork-01 --reason "Parent chat closed before release" --epic specs/EPIC_001_APP
```

*(Never run `epic.py release --force` on a card whose parent conversation is still open and editing files.)*

[↑ Back to Top](#table-of-contents)

---

## Transcript Retry-Loop Stall Detection

Checking only whether an OS process is alive (`pid_alive`) and whether its transcript file was modified recently (`transcript_age_seconds`) has a classic blind spot: an agent trapped in a tight retry loop — executing the exact same failing test, linter, or shell command over and over — keeps its process alive and keeps updating its transcript timestamp until optional token or wall-time caps run out.

SwarmCNS closes that blind spot inside `assess_card_liveness()` by pairing mtime liveness with bounded retry-loop inspection across local JSONL/NDJSON transcripts (**Antigravity** `transcript.jsonl`/`.ndjson`, **Claude Code** `~/.claude/projects/*/<sid>.jsonl`, and **OpenAI Codex** `~/.codex/sessions/<sid>.jsonl`; binary `.pb` files are skipped).

### How Bounded Tail Inspection Works

- **Constant-memory 64 KB tail scan:** `detect_transcript_retry_loop()` reads at most the trailing **64 KB** (`65,536` bytes) of the session's active JSONL transcript, so long multi-hour sessions never slow down `reclaim --check-stalls`.
- **Normalized failure signatures:** Consecutive failing tool or command results are normalized into a canonical `(tool, target_or_cmd, error_preview)` signature after stripping ephemeral ISO timestamps, times, UUIDs, hex addresses, PIDs, request IDs, durations, and large numbers.
- **Instant reset on progress:** Any successful tool call (`exit_code == 0`, `is_error: false`, or `ok`/`success`/`completed`) — or switching to a different command or error — resets the failure streak counter back to zero.
- **Early reclaim override:** When consecutive identical failures reach `reclaim.retry_loop_threshold` (default **`5`**), SwarmCNS overrides `transcript_fresh` even while `pid_alive` is `True`, flagging `retry_loop_detected: true` and reclaiming the card safely (**`blocked`** if uncommitted dirty code files exist, or **`todo`** if clean).

### Configuration & Inspection Commands

Tune or disable retry-loop detection per repository under `reclaim:` in `cns/cns_repo_config.yaml` (set `0` to disable):

```yaml
reclaim:
  retry_loop_threshold: 5    # consecutive identical failing tool/command calls (0 disables)
  local_dirty_action: block  # preserve uncommitted edits as blocked; clean trees return to todo
```

Inspect active claims for retry loops and sweep confirmed stalls cleanly:

```sh
# 1. Inspect liveness and retry-loop diagnostics across claimed cards (read-only)
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP --json

# 2. Reclaim confirmed stalled or retry-looping cards safely (dirty -> blocked, clean -> todo)
python3 cns/epic.py reclaim --sweep --by owner --epic specs/EPIC_001_APP
```

| Field / Config Key | Default | Meaning |
| :--- | :---: | :--- |
| `reclaim.retry_loop_threshold` | `5` | Consecutive identical failing calls before marking the card stalled (`0` disables). |
| `retry_loop_detected` *(JSON output)* | `false` | `true` when the trailing 64 KB transcript tail hit or exceeded the threshold. |
| `retry_loop_count` *(JSON output)* | `0` | Current trailing streak of identical failing calls. |
| `retry_loop_signature` *(JSON output)* | `""` | Normalized `tool\|target\|error` signature causing the stall. |

[↑ Back to Top](#table-of-contents)

---

## Chaining Overnight and Sequential Swarms With Sentinels

Inside an epic, `depends_on:` edges sequence cards cleanly. When you want to chain **two or more separate overnight or multi-epic swarm chats sequentially** — where Chat A finishes Series 1, pushes, and waits for green CI before Chat B automatically starts Series 2 — use SwarmCNS's native **Swarm Chaining Sentinels** (`epic.py sentinel`, stored atomically in gitignored `.cns-board/sentinels/<slug>.json`).

Why Sentinels complement cards:

- **Post-card external exit gates:** Flips to `READY` only *after* `git push` and confirmed green CI (`ci_verified_green: true`), recording the exact `head_sha`.
- **Fail-closed `BLOCKED` signaling:** If the upstream swarm hits red CI or an unresolvable blocker, writing `BLOCKED` with `--error` tells the waiting chat to cancel its timer immediately and alert you instead of polling all night.
- **High-water-mark offsets:** Passes exact next-number offsets (`--hwm last_migration=0104 --hwm last_doc=067`) so Series B never collides on sequential file or doc numbers.

| Sentinel Status | `sentinel check` Exit Code | Downstream Action |
| :--- | :---: | :--- |
| **`READY`** *(CI green + HEAD matches)* | `0` | Cancel timer, read `high_water_marks`, and start the downstream wave |
| **`PENDING` / `MISSING`** *(or waiting on fast-forward)* | `2` | Keep waiting without modifying files or running Git writes |
| **`BLOCKED`** | `3` | Cancel timer immediately and surface `error_summary` to the human |

### 1. Upstream Chat (Producer Contract)

Emit `READY` **only** after verifier sign-off, `git push`, and confirmed green CI (pass `--broadcast` to also post a cross-device `handoff` note on `.cns-board/`):

```sh
# Signal downstream chats that Series A is pushed and CI-verified green
python3 cns/epic.py sentinel set series-a-complete \
  --status READY \
  --ci-green \
  --completed-epic EPIC_001_MON \
  --completed-epic EPIC_002_CAT \
  --gate G1 \
  --hwm last_migration=0104 \
  --hwm last_doc=067 \
  --next-series "Series B" \
  --notes "Pushed and CI green; safe to start Series B." \
  --broadcast
```

If an unresolvable blocker stops the upstream chat, emit `BLOCKED` cleanly so downstream watchers halt right away:

```sh
# Signal an unresolvable blocker to downstream watchers
python3 cns/epic.py sentinel set series-a-complete \
  --status BLOCKED \
  --error "CI matrix failed on Python 3.10; needs manual review."
```

### 2. Downstream Chat (Zero-Interference Watcher)

While waiting, the downstream chat edits **zero** files and runs **zero** Git commands — it only polls `sentinel check` on a recurring schedule (for example, every 5 minutes via your IDE's scheduler or Chief of Staff MCP `cns_sentinel_check`):

```sh
# Poll Sentinel status cleanly (exit 0 = READY, 2 = wait, 3 = BLOCKED)
python3 cns/epic.py sentinel check series-a-complete --require-ci --verify-head --json

# List or clear Sentinels when a chain completes
python3 cns/epic.py sentinel list
python3 cns/epic.py sentinel clear series-a-complete
```

[↑ Back to Top](#table-of-contents)

---

## Single-Orchestrator Background Swarm Chains (`cns chain`) & Follow-On Ledger (`cns followon`)

Instead of opening many IDE tabs and manually pasting Sentinel prompts across chats, you can declare a multi-stream / multi-wave DAG chain and run it from **one Orchestrator chat** (`framework/cns_chain.py`) paired with a durable structured follow-on ledger (`framework/cns_followon.py`):

### 1. Declarative Chain Lifecycle (`cns chain`)

1. **Plan (`--save` optional):** `cns chain plan --file examples/chains/two-wave-demo.json` validates DAG acyclicity, disjoint `owns_paths` across concurrent streams, `PRIV-06` visibility inheritance, and adapter allowlists in dry-run mode (`--save` writes a draft to `.cns-board/chains/`).
2. **SHA-256 TOCTOU Approval:** `cns chain approve <chain_id> --confirm-sha <sha>` pins an immutable `0o600` approved snapshot under `.cns-local/chains/<id>.approved.json` (human-only CLI; `cns_chain_approve` and `cns_chain_start` are denied across all MCP profiles via `HUMAN_ONLY_ESCAPE_TOOLS`).
3. **Dispatch & `$0` Sidecar:** `cns chain start <chain_id>` (or `cns chain setup --apply` for the `30s` `$0` OS sidecar with `AbandonProcessGroup: True` on macOS and `KillMode=process` on Linux) evaluates the `512`-state Lean 4 gate (`ChainLaunchGateMatrix.lean` `#68`) and launches ready streams inside isolated `cns_worktree` checkouts via a pure-stdlib Python trampoline (`_run-stream`) holding an exclusive `fcntl.flock` `.pidlock`.
4. **`<= 5s` Halt & Private Redaction:** `cns chain cancel <chain_id>` and the global kill-switch terminate active trampoline PGIDs within `<= 5s`, and private chains redact `.cns-board/messages.jsonl` posts per `PRIV-06`.

### 2. Honest 3-Tier IDE Adapter Matrix

| Execution Mode | Supported Runners / IDEs | Transport & Guarantees |
| :--- | :--- | :--- |
| **`background`** *(default)* | `claude` / `claude-code`, `codex` (ChatGPT CLI), `gemini` (Gemini CLI), `cursor-agent` (Cursor CLI), `opencode`, `print_only` | Pure-stdlib trampoline (`shell=False`), stdin-only prompts, mandatory edit-mode flags, scrubbed credential envs, isolated Git worktrees |
| **`chats`** *(opt-in)* | Antigravity (`cns_control_loops.invoke_antigravity_conversation_service`) | Explicit opt-in only; opens fresh Antigravity chat via local loopback RPC when available |
| **`notify_only`** | Closed GUI-only IDEs | Honest `.cns-board/` + Sentinel prompt emission with zero AppleScript or UI-automation hacks |

### 3. Durable Structured Follow-On Ledger (`cns followon`)

Every completed stream, swarm, or worker records `explicit | implied | bug | decision` items in `0o600` `.cns-board/followons.json` (with FIFO `.cns-local/followons_archive.jsonl`, SHA-256 deduplication, strict untrusted runner harvester field allowlisting, and monotonic `PRIV-06` visibility):

- **Three Synchronized Consumers:** Single Orchestrator Chat (`cns_overview` Turn-1 counts + `cns followon`), the **14-Locale Web Dashboard** (Chains & Follow-Ons cockpit + Attention badge), and **Autopilot v2** (`autopilot.followons` bounded Tier-1/Tier-2 consumer).
- **Human-Only Decision Walls:** `decision` items and chain-unblocking follow-ons can only be resolved by humans via CLI or Dashboard (`cns_followon_resolve_decision_human` is denied over MCP), verified by `FollowOnTriageGateMatrix.lean` (`#69`, `512` states) and `CnsChainFollowOnLifecycle.tla` (`#13`).

```sh
# Plan, approve, inspect, and watch a Single-Orchestrator Background Swarm Chain
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status --json
python3 cns/epic.py followon list --status open --json
python3 cns/epic.py followon summary --json
```

[↑ Back to Top](#table-of-contents)

---

## Tool-Agnostic Launch Prompts, Program Orchestrator & Chain Watcher

When planning, epics, and cards are locked, giving each fresh session a clean, tool-agnostic launch prompt — and pairing multi-wave overnight chains with a read-only watcher — keeps multi-chat execution predictable across any IDE or CLI.

### 1. Tool-Agnostic Ready-to-Paste Launch Prompts

Tailor fresh-session launch prompts to the user's coding tool rather than forcing IDE-specific jargon:

- **Claude Code, Cursor, Codex, Windsurf, Cline, or CLI:** Use plain-English task prompts referencing the exact SwarmCNS entrypoint (`specs/CNS_HOME.md`), epic/card IDs, pre-dispatch `epic.py claim` step, and verification gates.
- **Antigravity:** Prefix multi-agent prompts with `/swarm` (or `/boost` for thorough verification) so Antigravity spawns workers automatically.
- **2–3+ Sentinel-Chained Prompts + 1-Chat Override:** For large multi-wave roadmaps (`>= 3` epics or distinct foundation → UI/QA → formal verification/release phases), emit 2–3 fresh-session prompts chained via `epic.py sentinel check` **plus** an effortless 1-chat fallback note (*"Or paste Waves 1–3 into one chat to run everything sequentially in a single session"*).

```text
# Example Fresh-Session Prompt (Wave 2 — Plain English / Tool-Agnostic; prefix with /swarm in Antigravity)
First wait until `python3 cns/epic.py sentinel check wave-1-complete --require-ci --verify-head` exits 0 (exit 3 = BLOCKED, stop and report).
Rehydrate from `specs/CNS_HOME.md` and `specs/EPIC_002_UI/_cns/STATE.md`.
Claim each ready card via `cns/epic.py claim` BEFORE dispatching parallel branches/worktrees, verify UI + pytest + `validate --strict`, merge & checkpoint on `main`, push, confirm CI green, and emit `cns/epic.py sentinel set wave-2-complete --status READY --ci-green`.
```

### 2. Proactive Automation Recommendation & Read-Only Executive Chain Watcher

Do **not** suggest an extra watcher automation for a single standalone swarm chat (the single session already supervises itself). When chaining **2–3+ Sentinel-linked chats** across a multi-wave or overnight roadmap, proactively recommend — and **ask for user approval first** before creating — a lightweight **Read-Only Executive Chain Watcher**:

- **Strict read-only scope (`~10-minute` cadence):** Monitors active Sentinels (`sentinel list`), Board control and escalations (`board status`), per-epic card counts (`ready` / `overview`), and remote CI run status. Never edits repo files, never runs `git commit` or `git push`, and never claims cards.
- **Auto-cancel on completion or blocker:** Stops automatically as soon as the final wave's Sentinel flips `READY` with CI green, or alerts the user immediately if any Sentinel reports `BLOCKED`, `board status` reports `paused`, or an escalation hits `@owner`.
- **Wire via native IDE/CLI scheduler:** Use whatever recurring scheduler the user's environment supports — Antigravity Automations / `/schedule`, Claude scheduled tasks, OpenClaw cron, GitHub Actions `schedule:`, or local `cron`/`launchd` — and offer domain-specific automations when relevant (such as Master Orchestrator `orchestrator tick` watchdogs, community PR stewards, or morning `ops due` / `cos_daily_briefing` digests).
- **Persist in `_cns/AUTOMATIONS.md`:** Record every active automation's name/ID, cadence, source session, cursor, and auto-stop rule in `<EPIC_DIR>/_cns/AUTOMATIONS.md` (using [`framework/cns_templates/AUTOMATIONS.md`](../../framework/cns_templates/AUTOMATIONS.md)) so handoffs never leak or duplicate timers.

### 3. Proactive Multi-Swarm Program Orchestrator (`--role program-lead`)

When two or more concurrent or Sentinel-chained swarms run on the same program, an **explicitly optional** **Program Orchestrator** (`--role program-lead`) gives you one calm supervisory point of contact. You can start it upfront or mid-run at any time — it watches gates, Sentinels, CI runs, dangling-file handoffs, and cross-swarm dependencies, and steers live swarms directly via `--to-epic`, without editing repository code while execution swarms hold cards. See the dedicated [Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md) for the complete launch template and operating contract, and [Agent Terminal Permissions](../AGENT_PERMISSIONS.md) for safe allowlist rules.

- **Explicitly optional (zero overhead for single swarms):** Do **not** offer a Program Orchestrator when running 1 standalone swarm, and always let users skip it on multi-swarm runs if they prefer swarms to coordinate peer-to-peer.
- **When to offer it:** Whenever an agent creates, launches, or detects **`>= 2` concurrent or Sentinel-chained swarms** on the same program or epic chain, and `.cns-board/presence.json` does **not** already list an active `--role program-lead` session.
- **Orchestrator Announce-on-Join Rule (`--role program-lead`):** Whenever a `--role program-lead` Orchestrator starts (especially mid-run after swarms are already active), on its very first turn it **must** post a high-priority announcement to `@all` announcing (a) that it is now live as Program Orchestrator, (b) which epics or Sentinel chain it oversees, and (c) that active swarms and side chats should route escalations, gate completions, and uncommitted-file handoffs to `@program-lead`. Posting this directive also registers `program-lead` immediately in `.cns-board/presence.json` for automatic discovery by `board presence` and mid-run routing.

```sh
# First turn when a Program Orchestrator starts (registers presence + alerts all live swarms)
python3 cns/epic.py board post --from program-lead --role program-lead --to @all \
  --priority high --kind directive \
  --message "Program Orchestrator live overseeing EPIC_001_APP & EPIC_002_API. Route escalations, gate completions, and uncommitted-file handoffs to @program-lead."
```

When the offer trigger applies, proactively present these three options under `## Decisions for you`:

| Option | Behavior |
| :--- | :--- |
| **1. Stay in this chat as Program Orchestrator** | Register `--role program-lead` right away, start a calm `15–20 min` recurring check, obey strict non-collision (never edit, commit, or push repo files while execution swarms hold cards), monitor stalls/gates/CI/Sentinels, and steer swarms via `epic.py board post --to-epic <EPIC_ID>`. |
| **2. Open a fresh Program Orchestrator chat** | Output a self-contained, ready-to-paste `--role program-lead` launch prompt tailored to the active/chained epics, specs, Sentinels, and strict non-collision contract. |
| **3. Skip orchestrator** | Let the swarms run standalone with no orchestrator session. |

```sh
# Register a Program Orchestrator session (strictly read-only on repo files)
python3 cns/epic.py board heartbeat --agent program-lead --role program-lead \
  --note "Supervising multi-epic wave; read-only + board steering"

# Steer a running epic swarm directly without editing code or cards
python3 cns/epic.py board post --from program-lead --role program-lead \
  --to-epic EPIC_001_APP --kind directive --priority high \
  --message "Hold merge until EPIC_002_API lands its schema migration."
```

#### Program Orchestrator Operating Rules & Zero-Token Wakeup

When running as a `--role program-lead` Orchestrator (or coordinating `@coordinator` handoffs), follow these five conventions so chat and the visual Dashboard stay synchronized with zero noisy polling:

- **Orchestrator First-Turn Dashboard Command:** Always include a copy-ready fenced code block on your first turn showing how to launch the visual SwarmCNS Dashboard for both the active repository and Multi-Repo Portfolio mode:

```sh
# Launch the writable SwarmCNS Dashboard for the current repository
python3 cns/epic.py site serve --writable --port 8765

# Or launch Multi-Repo Portfolio mode across several repositories
~/.cns/bin/cns site serve --repos <repo1> <repo2> --writable-repos <repo1> <repo2> --port 8765
```

- **Acknowledge-on-Pickup (`@coordinator` & `@program-lead`):** Whenever `@coordinator` or `@program-lead` reads a new unread directive or handoff on `.cns-board/`, reply on the board with a 1-line `--kind answer --reply-to <MSG-ID>` confirming receipt and target card/wave, **and** mention picked-up directives briefly in your next visible chat milestone update so the human sees confirmation in both chat and the Dashboard:

```sh
# Confirm pickup on the board immediately after reading an unread directive
python3 cns/epic.py board post --from program-lead --role program-lead --to @owner \
  --kind answer --reply-to MSG-20261206-120102-a1b2c3 \
  --message "Ack: picked up directive for Wave 2 / S2-01."
```

- **Bidirectional Chat <-> Dashboard Mirroring:**
  - *Orchestrator -> Dashboard (`@owner`):* Mirror every chat milestone update, blocker, or decision request as a concise summary to `@owner` on `.cns-board/` (`--kind note` or `--kind handoff` for FYI milestones; `--kind question` or `--kind escalation` for decisions needing a reply) so it renders live in the Dashboard `Direct to You (@owner)` inbox.
  - *User (via chat) -> Dashboard symmetry:* Also mirror user-initiated chat messages, approvals, and instructions sent to the Orchestrator onto `.cns-board/` with honest sender attribution (for example, `User (via chat) -> @program-lead: <summary>`, passing `--reply-to <MSG-ID>` when answering a board prompt), followed by the Orchestrator's response so the two-way Human <-> Orchestrator log stays 100% in sync.
  - *Reply in either place:* If the human replies in the Dashboard, `program-lead` picks it up via `board read`, posts a 1-line `--kind answer` ack on the board, and reflects it in the next chat update; if the human replies in chat, `program-lead` posts a 1-line `--kind answer` or `--kind note` resolution (`--reply-to <MSG-ID>`) on the board so the Dashboard inbox never shows a stale unanswered prompt.

- **Multi-User / Multi-Device Metaswarm 'State of Play' Rollups:** In multi-user or multi-device Metaswarms, on periodic check-ins (after `epic.py board sync` when remote refs exist, and only when relevant updates occurred), deliver a concise, attributed **"Running State of Play"** in chat (mirrored to `@owner` on the Dashboard). Attribute every update clearly by `@user`, device/host, swarm/tool, epic, and card — highlighting cross-user dependencies, handoffs, blocks, and pending approvals while strictly preserving SwarmCNS zero-trust fencing (informational status only; never auto-execute peer cards without local consent).

- **Reactive Zero-Token Wakeup (`board watch --wake-on-message`):** Instead of burning LLM tokens in tight polling loops, run `board watch --wake-on-message` in the background. It polls `.cns-board/messages.jsonl` and `.cns-board/control.json` using pure-stdlib `os.stat()` (zero LLM tokens) and wakes you only when something relevant happens:

```sh
# Wait silently with 0 LLM tokens until an unread message arrives (or timeout after 300s)
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# JSON mode for automated orchestrator loops (custom poll interval)
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300 --interval 1.5 --json
```

| Exit Code | Status | Meaning & Orchestrator Action |
| :---: | :--- | :--- |
| **`12`** | `NEW_BOARD_MESSAGE` | One or more unread messages addressed to `--agent`, `@all`, or `@owner` arrived (own messages and already-acked messages are ignored). Read, act/ack, and speak in chat if relevant. |
| **`14`** | `CARD_RELEASED` | Fired by `board watch --wake-on-release` (or `$0` `epic.py wait-card <ID>`) when `.cns-board/events.jsonl` logs a metadata-only `card_freed` or `card_unblocked` event (separating machine wake signals from human `board read --unread`). |
| **`0`** | `TIMEOUT` | `--timeout` elapsed with zero matching unread messages. Run a quiet periodic stall/CI/State-of-Play check without noisy chat chatter unless an update occurred. |
| **`11`** | `STILL_PAUSED_TIMEOUT` | Board control transitioned to `paused` during the watch; follow pause-mode check-in rules. |

SwarmCNS also supports bounded `64 KiB` JSONL transcript retry-loop stall detection across Wave-2 clients (`opencode`, `openhands`, `cline`, `roo`, and `goose`) alongside Antigravity, Claude Code, and Codex.

[↑ Back to Top](#table-of-contents)

---

## Pre-Flight Checklist and Honest Boundaries

### Local Metaswarm Pre-Flight Checklist

- [ ] `.cns-board/`, `.cns-site/`, `.cns-chat/`, `.cns-local/`, and `**/.cns.lock` are in `.gitignore`.
- [ ] Every active chat or tool uses a distinct `--agent` handle.
- [ ] Coordinators run `cns/epic.py claim <ID>` on the primary checkout **before** dispatching isolated worker branches/worktrees (and `release --status done` on merge) so live locks and Overview Subway Map trains reflect active work.
- [ ] Every claimed card declares bounded `--owns-paths` (and uses a separate `git worktree` + `--branch` whenever running concurrent builds, tests, or commits).
- [ ] Workers inside a single IDE swarm stay on their native IDE board and never write `_cns/**` or `cns/**`.
- [ ] `cns/epic.py checkpoint` runs once on `main` after merging feature branches.
- [ ] Multi-wave Sentinel chains have clean launch prompts (plus a 1-chat override), a Program Orchestrator (`--role program-lead`) choice when `>= 2` swarms run together, and any approved Read-Only Executive Chain Watcher recorded in `_cns/AUTOMATIONS.md`.
- [ ] Optional Master Orchestrator: `orchestrator.enabled` defaults to **`false`** in `solo` mode (zero overhead). Add `orchestrator: {enabled: true}` in `cns/cns_repo_config.yaml` for multi-worktree or overnight watchdogs bounded monotonically by `~/.cns/master_policy.yaml` — see the [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

### Honest Operational Boundaries

- **Local POSIX filesystem required:** Advisory `flock` and atomic `os.replace` rely on a macOS or Linux local POSIX filesystem (`--git-common-dir` linking worktrees on the same host). Core SwarmCNS is not validated for shared network filesystems (NFS/SMB) or Windows `flock` semantics.
- **No distributed locking across separate machines locally:** Single-machine Metaswarms enjoy machine-checked `CnsClaimReorder.tla` (`11,448` states) guarantees and pass the 6-process OS collision simulator ([Collision Lab](../../examples/collision-lab/README.md)). Once you add a second laptop or remote cloud pod, use cross-device sync (see the [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Explicit override escapes exist:** Passing `--allow-overlap` or `--ack-precedence` is intentionally permitted for human/coordinator judgment calls and is logged to card history and the board.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [SwarmCNS User Guide](../USER_GUIDE.md)
- [SwarmCNS FAQ](../FAQ.md)
- [SwarmCNS Vocabulary](../VOCABULARY.md)
- [Security Model](../../SECURITY.md)
- [Verification Matrix](../VERIFICATION.md)
- [SwarmCNS Agent Operating Rules](../../instructions/CNS_AGENT_RULES.md)
- [30-Second Collision Lab](../../examples/collision-lab/README.md)
- [Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)
- [Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md)
- [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [Agent Terminal Permissions](../AGENT_PERMISSIONS.md)

[↑ Back to Top](#table-of-contents)
