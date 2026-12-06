# Local Metaswarm Handbook: Running Multiple Chats & IDEs on One Machine

Run multiple AI coding sessions in parallel on the same repository and epic — for example, two or three **Antigravity `/swarm` chats** alongside **Claude Code**, **OpenAI Codex**, and **Grok Build (formerly Cursor)** — with **zero invites**, **zero cloud servers**, and **mechanical collision prevention**.

On a single machine, EOS resolves `.eos-board/` to your primary Git checkout via `git rev-parse --git-common-dir` and coordinates every local chat, CLI, and `git worktree` through POSIX `flock` locks, compare-and-swap (`claim_epoch`), active `owns_paths` reservations, and the Cross-Session Board.

---

## Table of Contents

1. [What Is a Local Metaswarm?](#what-is-a-local-metaswarm)
2. [Zero-Invite Automatic Coordination on One Device](#zero-invite-automatic-coordination-on-one-device)
3. [Mixing Tools and Multiple Chats Safely](#mixing-tools-and-multiple-chats-safely)
4. [Partitioning File Scopes vs. Git Worktrees](#partitioning-file-scopes-vs-git-worktrees)
5. [Watching Dashboard Board and Presence](#watching-dashboard-board-and-presence)
6. [Steering Running Swarms Without Breaking Locks](#steering-running-swarms-without-breaking-locks)
7. [Avoiding Main Branch Commit Collisions](#avoiding-main-branch-commit-collisions)
8. [Chaining Overnight and Sequential Swarms With Sentinels](#chaining-overnight-and-sequential-swarms-with-sentinels)
9. [Tool-Agnostic Launch Prompts & Executive Chain Watcher](#tool-agnostic-launch-prompts--executive-chain-watcher)
10. [Pre-Flight Checklist and Honest Boundaries](#pre-flight-checklist-and-honest-boundaries)

---

## What Is a Local Metaswarm?

| Mode | Scope | Coordination Layer |
| :--- | :--- | :--- |
| **Single-app Swarm** *(e.g. one Antigravity `/swarm` chat)* | Subagents inside **one chat session** in **one tool** | Ephemeral IDE in-memory board ("LAN") |
| **Local Metaswarm** | **Multiple independent chats and/or tools** working on the **same repo on one machine** | `_eos/` cards + gitignored `.eos-board/` + `git worktree`s ("WAN") |

EOS does not replace your IDE's native swarm or subagent orchestrator. Instead, it gives independent swarms a shared, crash-safe nervous system so they never double-claim the same card or overwrite each other's files.

### The Strict LAN-vs-WAN Rule

- **Inside one swarm ("LAN"):** Implementation workers spawned inside a single `/swarm` chat communicate **only** on their native IDE board and never read or post to `eos/epic.py board`, and never touch `_eos/` or `eos/`.
- **Between swarms and standalone sessions ("WAN"):** Only swarm coordinators (`--role coordinator`), standalone sessions (`--role standalone`), or an optional overarching lead session (`--role program-lead`) claim cards, update `_eos/`, and post to `eos/epic.py board`.

[↑ Back to Top](#table-of-contents)

---

## Zero-Invite Automatic Coordination on One Device

If all chats and tools are running on **your own computer**, you **do not** need `team:` multi-user mode or `eos team invite`. Coordination works automatically out of the box:

1. **Shared board across linked worktrees:** Even if Chat A is in `/path/to/repo` and Chat B is in a linked `git worktree` at `/path/to/repo-wt-2`, EOS resolves the primary checkout via `git rev-parse --git-common-dir` so every local session shares the same `.eos-board/` directory and `_eos/work/` lock space.
2. **OS-level atomic serialization (`flock` + `os.replace`):** Every `claim`, `release`, `board reserve`, `board post`, and Kanban reorder acquires an advisory POSIX `flock` (never nesting `epic_lock` with `board_lock`) and writes via same-directory `mkstemp` + `fsync` + `os.replace`.
3. **Auto-quiet solo mode:** When `<= 1` session is active and no unread direct messages exist, `.eos-board/` stays quiet (`should_surface: false`). The moment a second chat or IDE claims a card or sends a heartbeat, EOS automatically surfaces active peers and unread messages on `ready` and `claim`. *(Unacked `human_owner` / `human_collaborator` or `high` / `critical` directives always appear in a `📣 OWNER PRIORITY DIRECTIVES` banner, even when solo.)*

### Quick Start for Two Local Chats

In **Chat 1** (coordinator or standalone session):

```sh
# 1. Inspect ready cards and active peers
python3 eos/epic.py ready --epic specs/EPIC_001_APP

# 2. Register presence (optional if immediately claiming)
python3 eos/epic.py board heartbeat --agent antigravity-chat-1 --role coordinator --epic specs/EPIC_001_APP

# 3. Atomically claim the top card with explicit file ownership
python3 eos/epic.py claim S1-01 --agent antigravity-chat-1 --epic specs/EPIC_001_APP \
  --owns-paths src/auth/ --branch feat/s1-01
```

In **Chat 2** (second Antigravity `/swarm`, Claude Code, Codex, or Cursor session):

```sh
# 1. ready immediately shows S1-01 is claimed and lists S1-02 as next available
python3 eos/epic.py ready --epic specs/EPIC_001_APP

# 2. Claim the next non-overlapping card
python3 eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP \
  --owns-paths src/billing/ --branch feat/s1-02
```

[↑ Back to Top](#table-of-contents)

---

## Mixing Tools and Multiple Chats Safely

Because EOS operates on plain files and a pure-Python CLI (`eos/epic.py`), you can mix **Antigravity**, **Claude Code**, **OpenAI Codex**, **Grok Build (Cursor)**, **Windsurf**, and terminal scripts in the same Metaswarm.

### Unique Agent Identifiers and Session Auto-Capture

Give each independent chat or CLI window a distinct `--agent` handle (for example, `ag-auth`, `ag-ui`, `claude-api`, `codex-tests`, `cursor-docs`). When you run `epic.py claim` or `epic.py status ... in_progress`, EOS automatically detects ambient tool session variables:

- **Antigravity:** `ANTIGRAVITY_CONVERSATION_ID` (`session_tool: antigravity`)
- **Claude Code:** `CLAUDE_SESSION_ID` or `CLAUDE_CODE_SESSION_ID` (`session_tool: claude-code`)
- **Codex:** `CODEX_SESSION_ID` or `CODEX_THREAD_ID` (`session_tool: codex`)
- **Cursor / Grok Build:** `CURSOR_SESSION_ID`, `CURSOR_TRACE_ID`, or `TERM_PROGRAM=cursor` (`session_tool: cursor`)

You can also override or enrich metadata explicitly:

```sh
python3 eos/epic.py claim S1-03 --agent codex-tests --epic specs/EPIC_001_APP \
  --session-tool codex --chat-title "Billing Integration Tests" \
  --owns-paths tests/billing/
```

### Queue Precedence and Compare-and-Swap Fencing

- **Queue Precedence Gate (`QueuePrecedenceError`, exit code `2`):** `epic.py claim` enforces pending Owner Inbox directives and unified `(priority, p0_bug_rank, card_sort_key)` order among locally eligible cards. If a higher-priority card is ready, `claim` fails closed unless you handle/ack the directive (`eos/epic.py inbox ack <ENTRY_ID> --epic <EPIC>`) or pass an audited rationale (`--ack-precedence "<reason>"`).
- **Kanban CAS (`--queue-rev`):** Pass `--queue-rev <rev>` from `ready --json` if you want `claim` to fail closed whenever the human reordered the queue in the Dashboard between `ready` and `claim`.
- **Epoch Fencing (`StaleClaimEpochError`):** Every `claim` increments the card's monotonic `claim_epoch`. You can guard `claim` or `release` with `--expected-claim-epoch <N>` so a paused or stale session never overwrites a reclaimed card.

### Cross-Session Messaging Between Chats

```sh
# Coordinator 1 asks Coordinator 2 a contract question
python3 eos/epic.py board post --from ag-auth --to @claude-api --kind question \
  --epic EPIC_001_APP --card S1-01 --message "Keep JWT sub claim as UUID string?"

# Coordinator 2 checks unread messages and replies in-thread
python3 eos/epic.py board read --for claude-api --unread
python3 eos/epic.py board post --from claude-api --to @ag-auth --kind answer \
  --reply-to MSG-20261206-120102-a1b2c3 --message "Confirmed — UUID string in v2."
python3 eos/epic.py board ack --agent claude-api
```

When a session finishes its card, release it and post a completion handoff with `--done` so its presence moves cleanly to **Recently Completed / Released** instead of lingering as active:

```sh
python3 eos/epic.py release S1-01 --agent ag-auth --status done --note "Auth tests passing" --epic specs/EPIC_001_APP
python3 eos/epic.py board post --from ag-auth --to @all --kind handoff --epic EPIC_001_APP --card S1-01 --done \
  --message "S1-01 complete; src/auth/ lock released."
```

[↑ Back to Top](#table-of-contents)

---

## Partitioning File Scopes vs. Git Worktrees

EOS supports two complementary isolation mechanisms. Choose based on how your local chats work:

| Scenario | Recommended Isolation | How EOS Enforces It |
| :--- | :--- | :--- |
| **Strict disjoint files, sequential commits** | Shared working tree + `--owns-paths` | `claim` hard-refuses any overlapping file, directory, or glob claim or reservation |
| **Parallel editing, building, or testing** | Isolated `git worktree` per card/swarm + `--worktree` + `--branch` | Prevents `.git/index` and build-artifact collisions; path overlaps warn by default |
| **Parallel worktrees that must never touch the same file** | Isolated `git worktree` + `strict_path_locks: true` (or `--strict-paths`) | `claim` hard-refuses overlapping `owns_paths` even across separate worktrees |

### Declaring and Expanding Owned Paths

Always pass `--owns-paths` when claiming (or set `owns_paths:` on `epic.py new`). If an agent discovers mid-flight that it needs an extra file:

```sh
# Atomically expand your own active claim's file scope before editing the new file
python3 eos/epic.py claim S1-01 --agent ag-auth --epic specs/EPIC_001_APP \
  --owns-paths src/auth/ src/middleware/session.py
```

If another active card or board reservation already holds `src/middleware/session.py` on a shared checkout, `claim` refuses immediately. (If a human intentionally wants parallel overlap across separate branches for a planned manual merge, pass `--allow-overlap`.)

### Atomic Reservations Before Creating Files or IDs

Before creating a new epic folder, new card ID, or brand-new file that does not exist on disk yet, reserve it atomically on `.eos-board/` (default TTL `1800` seconds, max `7200` seconds):

```sh
# Reserve the next free EPIC_<NNN> number
python3 eos/epic.py board reserve epic --agent ag-auth --note "Telemetry epic"

# Reserve the next card ID in a stage
python3 eos/epic.py board reserve card --epic specs/EPIC_001_APP --stage S1 --agent ag-auth

# Reserve not-yet-created file paths (enforced automatically by `claim`)
python3 eos/epic.py board reserve path src/telemetry/ring_buffer.py --agent ag-auth --epic EPIC_001_APP

# Inspect or release reservations early
python3 eos/epic.py board reservations
python3 eos/epic.py board unreserve path:src/telemetry/ring_buffer.py --agent ag-auth
```

### Setting Up Linked Git Worktrees & the Pre-Dispatch Claim Rule

**Mandatory Pre-Dispatch `epic.py claim` Rule:** Before a `/swarm` coordinator (or any multi-subagent orchestrator) spawns isolated worker branches or linked `git worktree`s, it **MUST** run `epic.py claim <ID>` on the primary checkout first (and `release --status done` on merge). Why?

- Live locks (`status: in_progress`, `agent:`, `owns_paths`) prevent a second chat or tool from claiming the same card while your workers are mid-flight.
- Live Dashboard presence and **Overview Subway Map** pulsing live-train halo rings light up in real time instead of appearing idle until merge.

Standard `git worktree add` works cleanly out of the box even while `worktree.enabled: false` stays set in `eos/eos_repo_config.yaml`:

```sh
git worktree add ../repo-wt-s1-02 -b feat/s1-02 main
python3 eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP \
  --worktree ../repo-wt-s1-02 --branch feat/s1-02 --owns-paths src/billing/
```

When `S1-02` is merged back to `main`, remove the worktree (`git worktree remove`) and pass `--clear-worktree` on `release`:

```sh
python3 eos/epic.py release S1-02 --agent claude-code-1 --status done --clear-worktree \
  --note "Merged feat/s1-02 to main" --epic specs/EPIC_001_APP
```

*(To enforce hard file-scope locks even across separate worktrees, add `strict_path_locks: true` at top level or under `coordination:` in `eos/eos_repo_config.yaml`, or pass `--strict-paths` to `claim`.)*

[↑ Back to Top](#table-of-contents)

---

## Watching Dashboard Board and Presence

Start the local writable Dashboard on loopback `127.0.0.1` alongside your Metaswarm:

```sh
python3 eos/epic.py site serve --writable --port 8765
```

Open **Overview** (for the 3-mode **Live Visual Progress Map**: `Subway Map | Completion Grid | Gantt Timeline`) and the **Board & Swarms** tab to monitor everything in one place:

- **Active Sessions & Presence Roster:** Shows every active coordinator/standalone session (`agent`, `role`, `tool`, `host`, active `epic`/`card`, declared `owns_paths`, and `last_seen`).
- **Recently Completed / Released:** Shows sessions that posted `--done` or released their card.
- **Main Agent Stream & Threads:** Displays threaded messages with 1-click copyable `MSG-...` ID chips and type-ahead autocomplete on `To` and `Reply To`.
- **Direct to You (`@owner`) & Action-Intent Pills:** Surfaces escalations and messages directed to `@owner` with clear **`FYI · No Action Needed`** vs. **`Decision / Reply Needed`** pills and 1-click **`✓ Mark Read`**.
- **Opt-In Browser Desktop Alerts (`🔔 Alerts`):** Click **`🔔 Alerts`** in the Dashboard header utility bar (available when live API + HTML5 `Notification` API are active) to get native OS desktop notifications on live refreshes for (1) actionable unread `Decision / Reply Needed` direct messages, (2) cards `Awaiting Your Decision`, (3) Overnight Sentinels flipping to `READY` or `BLOCKED`, (4) Metaswarm `PAUSED` events, and (5) `100%` epic completions. Existing backlog items are seeded on opt-in so old items never spam you, and fired event IDs are deduplicated in `localStorage`.
- **Live Session Jump & Redacted Transcript Peek:** Clicking any claimed card in Kanban or Overview shows tool-specific session links (`conversation://`, `claude --resume`, `codex resume`, `cursor://file/...`) and a secret-redacted live transcript tail via `GET /api/transcript`.
- **Archived Board History:** Active `.eos-board/messages.jsonl` rolls past 500 messages (or on `eos/epic.py board archive --confirm`) into `.eos-board/archive/<epic>/board-NNN.jsonl`, searchable from the CLI:

```sh
python3 eos/epic.py board search "ring_buffer"
python3 eos/epic.py board archives
python3 eos/epic.py board read --archive board-001
```

[↑ Back to Top](#table-of-contents)

---

## Steering Running Swarms Without Breaking Locks

Actively claimed cards (`status: in_progress` or non-empty `agent:`) are **locked mid-flight**: the Dashboard highlights them in cyan and rejects direct edits with `HTTP 409 card_claimed_by_agent` (`CardClaimedError` in Python). This prevents you from editing a card's acceptance criteria while an agent is mid-execution on the old criteria.

Instead, use the four non-destructive steering channels:

1. **Owner Inbox (`_eos/OWNER_INBOX.md`):** Queue a directive that agents inspect on `ready`, `brief`, `state`, and `checkpoint`:

   ```sh
   python3 eos/epic.py inbox add --epic specs/EPIC_001_APP --card S1-01 \
     --kind directive --message "Keep backwards compatibility for v1 payload headers"
   ```

   Agents acknowledge processed items with `eos/epic.py inbox ack <OI-...> --epic specs/EPIC_001_APP --by ag-auth --note "Added v1 header fallback"`.

2. **Direct Board Message (`Message @<agent>`):** Click **`💬 Message @<agent>`** on the claimed card inspector (or run `board post`) to send an in-thread course correction without altering the card file:

   ```sh
   python3 eos/epic.py board post --from owner --sender-type human_owner --to @ag-auth \
     --kind directive --priority high --card S1-01 --message "Add rate-limit unit test before releasing."
   ```

3. **Queue a Follow-On Card (`depends_on`):** Create the next card wired to `depends_on: [S1-01]` (from the Dashboard card inspector or `epic.py new`). It stays out of `ready` until `S1-01` finishes.
4. **Emergency Pause / Resume (`board pause`, `board watch`, `board resume`):** Stop new claims immediately and require active coordinators to check in:

   ```sh
   python3 eos/epic.py board pause --message "Hold new claims for schema review"
   python3 eos/epic.py board status
   python3 eos/epic.py board resume --message "Schema approved — resume ready queue"
   ```

   While paused, any running coordinator invokes `board watch` and respects its exit codes:

   ```sh
   python3 eos/epic.py board watch --agent ag-auth --timeout 30
   # Exit 0  = RESUMED (safe to re-check ready and resume)
   # Exit 10 = OWNER_PROMPT_WHILE_PAUSED (reply with --kind checkin --reply-to <MSG-ID>, stay paused!)
   # Exit 11 = STILL_PAUSED_TIMEOUT (stay paused and re-enter board watch)
   ```

[↑ Back to Top](#table-of-contents)

---

## Avoiding Main Branch Commit Collisions

Two rules prevent `.git/index` races and merge conflicts across local chats:

1. **Never commit to `main` simultaneously from multiple chats:** Run each parallel chat on its own feature branch (`feat/<card-id>`) in its own `git worktree` (or serialize commits through a single designated integration coordinator).
2. **One checkpoint coordinator per epic:** Inside a swarm, only the coordinator runs `eos/epic.py checkpoint --epic <EPIC>`. Do not run `checkpoint` inside multiple parallel feature branches and merge conflicting `STATE.md` / `generated/` diffs — merge the card code + `_eos/work/<ID>.md` changes into `main` first, then run `checkpoint` once on `main`:

```sh
python3 eos/epic.py checkpoint --epic specs/EPIC_001_APP
```

### Recovering Stalled or Duplicate Local Claims

- **If a chat window crashed or closed mid-card:** Inspect 4-signal liveness (claim age, board presence `last_seen`, local transcript mtime, and OS `owner_pid` + dirty tree check) before reclaiming:

  ```sh
  python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
  python3 eos/epic.py reclaim S1-01 --by owner --reason "Chat closed unexpectedly" --epic specs/EPIC_001_APP
  ```

  *(If uncommitted local edits exist, `reclaim` defaults to `status: blocked` (`local_dirty_action: block`) so work is never silently overwritten.)*

- **If two offline or parallel sessions accidentally created the same card ID:** Renumber one cleanly across `depends_on`, `related`, and `OWNER_INBOX.md`:

  ```sh
  python3 eos/epic.py renumber S1-05 S1-09 --epic specs/EPIC_001_APP --note "Resolve parallel ID collision"
  ```

[↑ Back to Top](#table-of-contents)

---

## Chaining Overnight and Sequential Swarms With Sentinels

Inside an epic, use card-to-card `depends_on:` edges. When you want to chain **two separate overnight or multi-epic swarm chats sequentially** (e.g., Chat A finishes Series 1, pushes, and waits for green CI before Chat B automatically starts Series 2), use EOS's native **Swarm Chaining Sentinels** (`epic.py sentinel`, stored atomically in gitignored `.eos-board/sentinels/<slug>.json`).

Why Sentinels complement cards:

- **Post-card external exit gates:** Flips to `READY` only *after* `git push` and confirmed green CI (`ci_verified_green: true`), recording the exact `head_sha`.
- **Fail-closed `BLOCKED` signaling:** If the upstream swarm hits red CI or an unresolvable blocker, writing `BLOCKED` + `--error` tells the waiting chat to cancel its timer immediately and alert you instead of polling all night.
- **High-water-mark offsets:** Passes exact next-number offsets (`--hwm last_migration=0104 --hwm last_doc=067`) so Series B never collides on sequential numbers.

### 1. Upstream Chat (Producer Contract)

Emit `READY` **only** after verifier sign-off, `git push`, and green CI (add `--broadcast` to also post a cross-device `handoff` note on `.eos-board/`):

```sh
python3 eos/epic.py sentinel set series-a-complete \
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

If an unresolvable blocker stops the upstream chat, emit `BLOCKED` cleanly:

```sh
python3 eos/epic.py sentinel set series-a-complete \
  --status BLOCKED \
  --error "CI matrix failed on Python 3.10; needs manual review."
```

### 2. Downstream Chat (Zero-Interference Watcher)

While waiting, the downstream chat edits **zero** files and runs **zero** Git commands — it only polls `sentinel check` on a recurring schedule (e.g., every 5 minutes via your IDE's scheduler or Chief of Staff MCP `eos_sentinel_check`):

```sh
python3 eos/epic.py sentinel check series-a-complete --require-ci --verify-head --json
# Exit 0 = READY (CI green + HEAD matches; cancel timer, read high_water_marks, start Series B)
# Exit 2 = PENDING / MISSING / waiting on CI or git fast-forward (keep waiting)
# Exit 3 = BLOCKED (cancel timer immediately and report error_summary to human)
```

Manage existing sentinels with `python3 eos/epic.py sentinel list` and `python3 eos/epic.py sentinel clear <slug>`.

[↑ Back to Top](#table-of-contents)

---

## Tool-Agnostic Launch Prompts & Executive Chain Watcher

### 1. Tool-Agnostic Ready-to-Paste Launch Prompts

Whenever planning, epics, and cards are locked and ready to execute, generate clean, copy-ready fresh-session launch prompt(s) tailored to the user's coding tool rather than forcing IDE-specific jargon:

- **Claude Code, Cursor, Codex, Windsurf, Cline, or CLI:** Use plain-English task prompts referencing the exact EOS entrypoint (`specs/EOS_HOME.md`), epic/card IDs, pre-dispatch `epic.py claim` step, and verification gates.
- **Antigravity:** Prefix multi-agent prompts with `/swarm` (or `/boost` for thorough verification) so Antigravity launches workers automatically.
- **2–3+ Sentinel-Chained Prompts + 1-Chat Override:** For large multi-wave roadmaps (`>= 3` epics or distinct foundation → UI/QA → formal verification/release phases), emit 2–3 fresh-session prompts chained via `epic.py sentinel check <slug> --require-ci --verify-head` **plus** an effortless 1-chat fallback note (*"Or paste Waves 1–3 into one chat to run everything sequentially in a single session"*).

```text
# Example Fresh-Session Prompt (Wave 2 — Plain English / Tool-Agnostic; prefix with /swarm in Antigravity)
First wait until `python3 eos/epic.py sentinel check wave-1-complete --require-ci --verify-head` exits 0 (exit 3 = BLOCKED, stop and report).
Rehydrate from `specs/EOS_HOME.md` and `specs/EPIC_002_UI/_eos/STATE.md`.
Claim each ready card via `eos/epic.py claim` BEFORE dispatching parallel branches/worktrees, verify UI + pytest + `validate --strict`, merge & checkpoint on `main`, push, confirm CI green, and emit `eos/epic.py sentinel set wave-2-complete --status READY --ci-green`.
```

### 2. Proactive Automation Recommendation & Read-Only Executive Chain Watcher

Do **not** suggest an extra watcher automation for a single standalone swarm chat (the single session already supervises itself).

When chaining **2–3+ Sentinel-linked chats** across a multi-wave or overnight roadmap, proactively recommend (and **ask for user approval first** before creating) a lightweight **Read-Only Executive Chain Watcher**:

- **Strict read-only scope (`~10-minute` cadence):** Monitors active Sentinels (`epic.py sentinel list --json`), Board control/escalations (`epic.py board status --json`), per-epic card counts (`epic.py ready --json` / `epic.py overview`), and remote CI run status. **Never edits repo files, never runs `git commit`/`push`, and never claims cards.**
- **Auto-cancel on completion or blocker:** Stops automatically as soon as the final wave's Sentinel flips `READY` with CI green, or alerts the user immediately if any Sentinel reports `BLOCKED`, `board status` reports `paused`, or an escalation hits `@owner`.
- **Wire via native IDE/CLI scheduler:** Use whatever native recurring scheduler the user's environment supports — Antigravity Automations / `/schedule`, Claude scheduled tasks, OpenClaw cron, GitHub Actions `schedule:`, or local `cron`/`launchd` — and also offer domain-specific automations when relevant (e.g., Master Orchestrator `eos orchestrator tick` watchdogs, community PR/Discussion stewards, or morning `ops due` / `cos_daily_briefing` digests).
- **Persist in `_eos/AUTOMATIONS.md`:** Record every active automation's name/ID, cadence, source session, cursor, and auto-stop rule in `<EPIC_DIR>/_eos/AUTOMATIONS.md` (template: [`framework/eos_templates/AUTOMATIONS.md`](../../framework/eos_templates/AUTOMATIONS.md)) so handoffs never leak or duplicate timers.

[↑ Back to Top](#table-of-contents)

---

## Pre-Flight Checklist and Honest Boundaries

### Local Metaswarm Pre-Flight Checklist

- [ ] `.eos-board/`, `.eos-site/`, `.eos-chat/`, `.eos-local/`, and `**/.eos.lock` are in `.gitignore`.
- [ ] Every active chat/tool has a distinct `--agent` handle.
- [ ] Coordinators run `eos/epic.py claim <ID>` on the primary checkout **before** dispatching isolated worker branches/worktrees (and `release --status done` on merge) so live locks & Overview Subway Map trains reflect active work.
- [ ] Every claimed card declares bounded `--owns-paths` (and uses a separate `git worktree` + `--branch` whenever running concurrent builds, tests, or commits).
- [ ] Workers inside a single IDE swarm stay on their native IDE board and never write `_eos/**` or `eos/**`.
- [ ] `eos/epic.py checkpoint --epic <EPIC>` runs on `main` after merging feature branches.
- [ ] Multi-wave Sentinel chains have clean Launch Prompts (plus 1-chat override) and any approved Read-Only Executive Chain Watcher recorded in `_eos/AUTOMATIONS.md`.
- [ ] Optional Master Orchestrator: `orchestrator.enabled` defaults to **`false`** in `solo` mode (zero overhead). Add `orchestrator: {enabled: true}` in `eos/eos_repo_config.yaml` for multi-worktree/overnight watchdogs (`epic.py orchestrator tick | adjudicate | skeptic`), bounded monotonically by `~/.eos/master_policy.yaml` — see [METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

### Honest Operational Boundaries

- **Local POSIX filesystem required:** Advisory `flock` and atomic `os.replace` rely on a macOS or Linux local POSIX filesystem (`--git-common-dir` linking worktrees on the same host). Core EOS is not validated for shared network filesystems (NFS/SMB) or Windows `flock` semantics.
- **No distributed locking across separate machines locally:** Single-machine Metaswarms enjoy machine-checked `EOSClaimReorder.tla` (`11,448` states) guarantees and pass the 6-process OS collision simulator (`examples/collision-lab/create_lab.py`). Once you add a second laptop or remote cloud pod, use cross-device sync (see [MULTI_USER_METASWARM_ADMIN_HANDBOOK.md](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Explicit override escapes exist:** Passing `--allow-overlap` or `--ack-precedence` is intentionally permitted for human/coordinator judgment calls and is logged to card history and the board.

### Further Reading

- [EOS FAQ](../FAQ.md)
- [EOS Vocabulary](../VOCABULARY.md)
- [EOS Agent Operating Rules](../../instructions/EOS_AGENT_RULES.md)
- [30-Second Collision Lab](../../examples/collision-lab/README.md)
- [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
