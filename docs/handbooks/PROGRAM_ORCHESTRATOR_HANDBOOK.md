# Program Orchestrator Handbook: Interactive Multi-Swarm Supervision

The **Interactive Program Orchestrator** (`--role program-lead`) is an optional, human-facing supervisory chat session that coordinates multiple concurrent or Sentinel-chained swarms, routes mid-run directives, monitors stalls and CI gates, and keeps chat and the visual EOS Dashboard in sync — without editing code while execution swarms hold cards.

Unlike the automated policy, tick, and Skeptic engine documented in the [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md), a Program Orchestrator is a live interactive session running in your coding tool alongside your swarms. Pair this guide with the [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md) for local worktree and file-scope mechanics, and [Agent Terminal Permissions](../AGENT_PERMISSIONS.md) for safe allowlist setup.

## Table of Contents

1. [When to Use an Optional Program Orchestrator](#1-when-to-use-an-optional-program-orchestrator)
2. [Starting Upfront or Joining Mid-Run](#2-starting-upfront-or-joining-mid-run)
3. [Strict Non-Collision Contract](#3-strict-non-collision-contract)
4. [Direct-to-Live-Swarm Messaging, Mid-Run Routing Ladder & Acknowledge-on-Pickup](#4-direct-to-live-swarm-messaging-mid-run-routing-ladder--acknowledge-on-pickup)
5. [Zero-Token Reactive Monitoring (`epic.py board watch --wake-on-message`)](#5-zero-token-reactive-monitoring-epicpy-board-watch---wake-on-message)
6. [Symmetrical Bidirectional Chat <-> Dashboard Mirroring](#6-symmetrical-bidirectional-chat---dashboard-mirroring)
7. [Uncommitted-Work Handoff & Dangling-Files Sweep](#7-uncommitted-work-handoff--dangling-files-sweep)
8. [Multi-User & Multi-Device "Running State of Play" Rollups](#8-multi-user--multi-device-running-state-of-play-rollups)
9. [Copy-Ready Universal Program Orchestrator Launch Prompt Template](#9-copy-ready-universal-program-orchestrator-launch-prompt-template)
10. [Related Documentation](#related-documentation)

---

## 1. When to Use an Optional Program Orchestrator

A Program Orchestrator gives you one calm control point when several independent swarms are running on the same program. Instead of checking four terminal windows or copying updates between chats, you talk to one supervisory session that monitors gates and steers active coordinators over `.eos-board/`.

Using a Program Orchestrator is **explicitly optional**. You can start one upfront before launching waves, spin one up mid-run after swarms are already busy, or skip it completely when swarms can coordinate peer-to-peer.

| Scenario | Recommended Setup | Why |
| :--- | :--- | :--- |
| **Single standalone swarm** | **Skip Program Orchestrator** | Zero extra overhead; one coordinator already supervises its own workers cleanly. Never offer an orchestrator on solo runs. |
| **2+ concurrent or Sentinel-chained swarms** | **Offer Optional Program Orchestrator** | Coordinates cross-epic dependencies, Sentinel handoffs, CI checks, and dangling-file sweeps without adding merge conflicts. |
| **Multi-user or multi-device Metaswarm** | **Recommended Program Orchestrator** | Syncs cross-device board refs, attributes updates by user and host, and mirrors `@owner` decisions cleanly into the Dashboard. |

### Proactive Multi-Swarm Offer Rules

Whenever an agent creates, launches, or detects two or more concurrent or Sentinel-chained swarms on the same program or epic chain, and `.eos-board/presence.json` has no active `--role program-lead` session, it proactively offers clear options under `## Decisions for you`:

- **Sentinel-Chained Program Orchestrator Default Rule:** Whenever an agent delivers **2 or more Sentinel-chained `/swarm` prompts for separate chats**, offer the user a choice between:
  1. **Default (Recommended) — Stay in this planning chat as Program Orchestrator (`--role program-lead`):** Keep the current planning chat on as the strictly read-only Program Orchestrator (zero file/git edits, steering via `.eos-board/` `epic.py board post --to-epic <EPIC_ID>`, calm recurring or reactive monitoring) — **defaulting to this automatically if the user does not specify otherwise**.
  2. **Optional — Separate Program Orchestrator chat:** Emit a ready-to-paste prompt to start a dedicated `--role program-lead` Program Orchestrator in a separate chat tailored to the active epics, specs, and Sentinels.
  3. **Skip orchestrator:** Let the execution swarms run standalone with peer-to-peer coordination.

### Interactive Program Orchestrator vs. Automated Master Orchestrator

EOS provides two distinct orchestration layers that complement each other cleanly:

| Capability | Interactive Program Orchestrator (`--role program-lead`) | Automated Master Orchestrator (`epic.py orchestrator`) |
| :--- | :--- | :--- |
| **How it runs** | Live interactive chat session in Antigravity, Claude Code, Codex, Cursor, or Windsurf | Pure-stdlib policy engine via CLI ticks, cron, and Chief of Staff MCP tools |
| **Primary job** | Human communication, mid-run steering, Sentinel handoffs, Dashboard mirroring, and dangling-file sweeps | Monotonic `~/.eos/master_policy.yaml` ceilings, conflict adjudication, Skeptic QA, and circuit-breaker auto-pause |
| **Full guide** | This handbook | [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) |

> **Antigravity `/goal` + `/swarm` Overnight Pattern *(Antigravity Only)*:** For unattended overnight multi-wave execution in Antigravity, use `/goal` as the outer relentless-completion wrapper with bounded `/swarm` waves inside it — guarded mechanically by EOS atomic `owns_paths` locks, SHA-256 `epic.py verify` receipts, `~/.eos/master_policy.yaml` budget caps + `<= 5s` kill-switch (`eos kill-switch trigger`), and `eos rewind` Negative Memory.

[↑ Back to Top](#table-of-contents)

---

## 2. Starting Upfront or Joining Mid-Run

You can launch a `--role program-lead` session before any execution swarm starts, or attach it halfway through an active wave. Either way, its first turn follows two mandatory steps so live swarms discover it immediately and you get a working visual Dashboard right away.

### Step 1: Announce-on-Join and Presence Registration

On its very first turn, the Program Orchestrator posts a high-priority `@all` directive on `.eos-board/`. Posting this directive automatically registers `program-lead` in `.eos-board/presence.json` so `epic.py board presence` and the 3-step mid-run routing ladder detect it right away.

```sh
# 1. Inspect current board status, active peers, and Sentinels first
python3 eos/epic.py board status
python3 eos/epic.py board presence
python3 eos/epic.py sentinel list

# 2. Announce Program Orchestrator live and register in .eos-board/presence.json
python3 eos/epic.py board post --from program-lead --role program-lead --to @all --priority high --kind directive --message "Program Orchestrator live overseeing EPIC_001_API and EPIC_002_WEB. Route escalations, gate completions, and uncommitted-file handoffs to @program-lead."
```

Your join announcement should state three things clearly:

- **Live status:** That `@program-lead` is now active as Program Orchestrator.
- **Oversight scope:** Which epics or Sentinel chain the session oversees.
- **Routing expectation:** That active swarms and side chats should route escalations, gate completions, and uncommitted-file handoffs to `@program-lead`.

To refresh your presence heartbeat later without posting a broadcast message, use `board heartbeat`:

```sh
# Refresh Program Orchestrator presence without claiming a card
python3 eos/epic.py board heartbeat --agent program-lead --role program-lead --note "Monitoring EPIC_001_API and EPIC_002_WEB; read-only + board steering"
```

### Step 2: First-Turn Visual Dashboard & Portfolio Command

On its very first turn, a `--role program-lead` Orchestrator must always give you copy-ready Dashboard commands for both the current repository and Multi-Repo Portfolio mode. Having the writable Control Plane open lets you answer `@owner` prompts, drag unclaimed cards, or pause the Metaswarm from your browser.

```sh
# Current repository (writable Control Plane on loopback 127.0.0.1:8765)
python3 eos/epic.py site serve --writable --port 8765

# Multi-Repo Portfolio option (supervise multiple repositories in one Dashboard)
~/.eos/bin/eos site serve --repos /path/to/repo-one /path/to/repo-two --writable-repos /path/to/repo-one /path/to/repo-two --port 8765
```

*(In Multi-Repo Portfolio mode, `--writable-repos` explicitly limits which repositories allow Control Plane writes, keeping other portfolio repositories strictly read-only.)*

[↑ Back to Top](#table-of-contents)

---

## 3. Strict Non-Collision Contract

A Program Orchestrator supervises execution from outside the write path. **Never edit, commit, or push repository files while execution swarms hold active cards** — touching code, specs, or `_eos/work/` files alongside running coordinators creates `.git/index` races, dirty-tree stops, and conflicting `checkpoint` diffs.

| Surface | Allowed for `--role program-lead` | Strictly Forbidden While Swarms Hold Cards |
| :--- | :--- | :--- |
| **Source code & specs** | Read-only inspection (`git status`, `git diff`, reading specs and tests) | Editing files, staging changes, committing, or pushing |
| **`_eos/` cards & views** | Read-only inspection (`ready`, `brief`, `state`, `validate`) | Claiming implementation cards, editing locked cards, or running `checkpoint` |
| **`.eos-board/` & Sentinels** | `board post`, `board read`, `board ack`, `board watch`, `board sync`, `sentinel list` | Touching intra-swarm LAN boards or overriding Leader security gates |
| **Dangling handoff sweeps** | Committing explicit `ready-to-commit` handoffs *after* swarms push | Mixing handoff files with unverified edits or bundling mystery dirty files |

### Respecting the LAN-vs-WAN Boundary

Inside a single IDE swarm, subagent workers communicate strictly on their native IDE board ("LAN") and never touch `_eos/` or `.eos-board/`. The Program Orchestrator operates strictly on the cross-session board ("WAN") alongside swarm coordinators and standalone sessions, keeping internal worker chatter isolated from cross-swarm coordination.

[↑ Back to Top](#table-of-contents)

---

## 4. Direct-to-Live-Swarm Messaging, Mid-Run Routing Ladder & Acknowledge-on-Pickup

When you want to change priorities, unblock a dependency, or deliver an approval while swarms are already running, never copy-paste instructions manually between chat windows. EOS routes directives straight to the active coordinator on `.eos-board/` by epic ID.

### Direct-to-Live-Swarm Messaging (`--to-epic`)

Pass `--to-epic <EPIC_ID>` to `epic.py board post` to resolve the live recipient automatically from `.eos-board/presence.json`. EOS normalizes full paths (such as `specs/EPIC_001_API` or `specs/EPIC_001_API/_eos`) to `EPIC_001_API`, excludes the sender, and preserves the sender's own `epic` in presence.

| Active Presence on `<EPIC_ID>` | Resolved Recipient (`to`) | Behavior |
| :--- | :--- | :--- |
| **1 active coordinator** (`role=coordinator` or `"coordinator"` in handle) | `@<coordinator>` | Routes directly to the coordinator and records `resolved_recipients`. |
| **1 active non-coordinator session** | `@<agent>` | Routes directly to that live agent handle. |
| **Multiple active non-coordinator sessions** | `@all` (`epic=<EPIC_ID>`) | Scopes broadcast to that epic and lists all live handles in `resolved_recipients`. |
| **No live session active** | *(fails closed, exit `1`)* | Prints offline guidance (`epic.py inbox add` or fresh-session prompt). Pass `--allow-offline` to queue intentionally as `to=@all`. |

*(Sessions in `paused` status remain reachable by `--to-epic` so emergency instructions and resume checks still reach them cleanly.)*

```sh
# 1. Inspect active sessions before routing
python3 eos/epic.py board presence

# 2. Route a high-priority directive straight to a live epic swarm (with JSON receipt)
python3 eos/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_API --kind directive --priority high --message "Hold merge until EPIC_002_WEB lands its OpenAPI schema." --json

# 3. Intentionally queue a message even if the target epic is currently offline
python3 eos/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_API --allow-offline --kind directive --priority high --message "Pick up rate-limit coverage on next startup."
```

When `--json` is passed, inspect `id`, `to`, `resolved_recipients`, and `offline_fallback` in the receipt so you can confirm exact live delivery in chat.

### The 3-Step Mid-Run Routing Ladder

Whenever you add a requirement, approval, or operational finding in any chat while swarms are running, agents inspect `epic.py board presence` first and follow this exact ladder:

1. **Program Orchestrator active:** Route the item directly to `@program-lead` via `epic.py board post`. Send immediately when already authorized, or state under `## Decisions for you`: *"Once you approve, I will post this directly to `@program-lead` on the EOS message board (no copy-pasting needed)."*
2. **No Program Orchestrator running:** Route directly to the right active swarm via `epic.py board post --to-epic <EPIC_ID>` (or `@coordinator`) and report the `MSG-...` ID and resolved live recipients. If approval is needed first, promise direct board delivery on approval with zero copy-pasting.
3. **Two or more swarms with no Orchestrator yet:** When `>= 2` swarms are active or Sentinel-chained with no `--role program-lead` session active, also present the 3-option optional Program Orchestrator offer.

Reserve copy-paste prompts strictly for launching a **brand-new** session, when `board presence` shows no live session on that epic, or when a hard boundary prevents direct delivery (stating why explicitly).

### Acknowledge-on-Pickup (`@coordinator` and `@program-lead`)

Every directive or handoff must be visibly acknowledged in **both** places so neither you nor the Dashboard are left wondering whether a message was seen:

1. **Board confirmation:** Immediately after reading a new unread directive or handoff, post a 1-line `--kind answer --reply-to <MSG-ID>` confirming receipt and target card or wave.
2. **Chat confirmation:** Mention picked-up directives briefly in your next visible chat milestone update.
3. **Pre-Push & Pre-Release Last-Minute Directives Check:** Immediately **before** running `git push`, tagging a release, or marking an epic `complete`, the finishing coordinator or agent **must** run `epic.py board read --for <agent> --unread` (plus `epic.py inbox list` when Owner Inbox is active, and `epic.py board sync --pull-only` in multi-device/multi-user repos) so late side-chat or `@program-lead` directives are folded and acknowledged before pushing rather than missed by seconds.

```sh
# 1. Read unread messages addressed to program-lead
python3 eos/epic.py board read --for program-lead --unread

# 2. Reply on-board immediately to acknowledge pickup, then advance your read cursor
python3 eos/epic.py board post --from program-lead --role program-lead --to @owner --kind answer --reply-to MSG-20261206-120102-a1b2c3 --message "Ack: picked up directive for Wave 2 / S2-01."
python3 eos/epic.py board ack --agent program-lead
```

[↑ Back to Top](#table-of-contents)

---

## 5. Zero-Token Reactive Monitoring (`epic.py board watch --wake-on-message`)

Polling `board read` repeatedly in an LLM loop wastes tokens, clutters transcripts, and drains quota while swarms are quietly working. Instead, a Program Orchestrator waits using `epic.py board watch --wake-on-message`.

### How Pure-Stdlib `os.stat()` Polling Works

While waiting, `board watch --wake-on-message` runs a pure-Python standard-library loop that checks filesystem metadata signatures (`st_mtime_ns`, `st_size`, and `st_ino`) on three files every `--interval` seconds (default `2.0` seconds, consuming **0 LLM tokens**):

- **`.eos-board/messages.jsonl`:** Detects new messages or thread replies.
- **`.eos-board/control.json`:** Detects emergency Metaswarm Pause or Resume transitions.
- **`.eos-board/cursors.json`:** Detects read-cursor updates.

No board locks are held while polling, and files are only parsed when a stat signature changes. Unread matching checks messages addressed to `--agent`, `@all`, or `@owner` (ignoring messages authored by `--agent` itself and already-acked messages) while preserving zero-trust peer fencing.

```sh
# Wait reactively with 0 LLM tokens until an unread message arrives (default 300s timeout)
python3 eos/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# Structured JSON output with custom 1.5s stat interval and cursor floor
python3 eos/epic.py board watch --agent program-lead --wake-on-message --timeout 300 --interval 1.5 --json
```

### Exit Codes and Orchestrator Actions

Branch deterministically on the exit code returned by `board watch --wake-on-message`:

| Exit Code | Event / Status | Meaning & Next Action |
| :---: | :--- | :--- |
| **`12`** | `NEW_BOARD_MESSAGE` | One or more unread messages for `--agent`, `@all`, or `@owner` arrived. Read them (`board read` or JSON `messages`), acknowledge pickup, act/steer, and post a concise chat update if relevant. |
| **`0`** | `TIMEOUT` | `--timeout` (default `300s` in wake mode vs. `30s` in pause mode) elapsed with no unread messages. Run a quiet periodic check (`board status`, `sentinel list`, `ready`, CI, and `board sync` if remote) and **stay silent in chat unless something relevant changed**. |
| **`11`** | `STILL_PAUSED_TIMEOUT` | Board control transitioned to `paused` during the watch. Enter the Pause-Mode Check-In loop (`epic.py board watch --agent program-lead --timeout 30`) and honor exit `10` (`OWNER_PROMPT_WHILE_PAUSED`) with `--kind checkin` without lifting pause. |

*(Tip: Add `python3 eos/epic.py board` to your terminal allowlist per [Agent Terminal Permissions](../AGENT_PERMISSIONS.md) so reactive `board watch` and `board post` cycles run smoothly without approval popups.)*

[↑ Back to Top](#table-of-contents)

---

## 6. Symmetrical Bidirectional Chat <-> Dashboard Mirroring

Humans switch naturally between chatting in their coding IDE and clicking in the Dashboard (`Board & Swarms` -> `Direct to You (@owner)`). Symmetrical mirroring keeps both surfaces completely synchronized so you can reply in **either** place and never see stale unanswered prompts.

### Mirroring Rules in Both Directions

| Direction | What to Mirror | Exact Board Format |
| :--- | :--- | :--- |
| **Orchestrator -> Dashboard (FYI)** | Chat milestone summaries, Sentinel flips, and sweep completions | `board post --to @owner --kind note` (or `--kind handoff`) |
| **Orchestrator -> Dashboard (Needs Reply)** | Blockers, tradeoff prompts, or approval requests raised in chat | `board post --to @owner --kind question` (or `--kind escalation`) |
| **User (via chat) -> Dashboard** | Instructions, priorities, or approvals typed by the human in chat | Mirror with honest sender attribution: `"User (via chat) -> @program-lead: <summary>"` (include `--reply-to <MSG-ID>` if resolving an open prompt) |
| **Resolution Sync** | Replies given in chat to an open `@owner` prompt, or replies submitted in the Dashboard | Post a 1-line `--kind answer` (or `--kind note`) with `--reply-to <MSG-ID>` so the Dashboard inbox clears cleanly, and reflect Dashboard replies in the next chat update |

```sh
# 1. Mirror a decision needed from the human to @owner so it appears in Dashboard Direct to You
python3 eos/epic.py board post --from program-lead --role program-lead --to @owner --kind question --priority high --message "Approve merging EPIC_001_API before starting EPIC_002_WEB?"

# 2. When the human approves in chat, mirror the chat instruction honestly and resolve the thread
python3 eos/epic.py board post --from program-lead --role program-lead --to @owner --kind note --message "User (via chat) -> @program-lead: Approved merging EPIC_001_API first."
python3 eos/epic.py board post --from program-lead --role program-lead --to @owner --kind answer --reply-to MSG-20261206-120500-d4e5f6 --message "Resolved via chat: proceeding with EPIC_001_API merge."
```

Never forge `--sender-type human_owner` for an agent-written summary unless the human directly invoked the command; honest `"User (via chat) -> @program-lead: ..."` attribution preserves audit integrity.

[↑ Back to Top](#table-of-contents)

---

## 7. Uncommitted-Work Handoff & Dangling-Files Sweep

When a separate side chat finishes documentation, tests, or config tweaks while an execution swarm is actively pushing to `main`, holding off on `git commit` prevents `.git/index` collisions. To make sure finished edits are never forgotten when you close that side chat, EOS splits responsibility cleanly between producer and consumer.

### Producer Rule: Side Chats Holding Off

Any side chat that holds off on committing or pushing finished files because another swarm is running **must** immediately post a structured handoff on `.eos-board/`:

- **Target recipient:** Post to `@program-lead` if active on `board presence`; otherwise post to the active `@coordinator` (or `--to-epic <EPIC_ID>`).
- **Required fields:** Exact file paths (`--paths ...`), explicit status (`ready-to-commit` vs. `draft`), and a suggested commit message so you can safely close or unpin the side chat.

```sh
# Side chat posts a structured uncommitted-file handoff before closing
python3 eos/epic.py board post --from side-chat-docs --to @program-lead --kind handoff --paths docs/AGENT_PERMISSIONS.md --message "Status: ready-to-commit | Suggested commit: docs: add agent permissions guide"
```

### Consumer Rule: Orchestrator-First, Swarm-Coordinator Fallback

Once the active execution swarm pushes its work to `main`, sweep pending handoffs and working-tree state in strict order:

1. **Who sweeps:** If a `--role program-lead` Orchestrator is active, **it** runs the sweep. If no Orchestrator is running, the finishing **Swarm Coordinator** runs the exact same sweep immediately after pushing its own work.
2. **Audit `git status` and handoffs:** Compare all uncommitted paths in `git status` against unread `--kind handoff` messages on `.eos-board/`.
3. **Commit `ready-to-commit` handoffs cleanly:** Verify and stage *only* the explicit `ready-to-commit` paths in a **separate scoped commit** using the suggested summary (never bundling them into an unrelated swarm commit, and never committing `draft` files autonomously).
4. **Escalate mystery dirty files:** If `git status` shows modified or untracked files with **no** matching handoff message, **never** silently bundle, discard, or ignore them — surface the exact paths under `## Decisions for you`.

[↑ Back to Top](#table-of-contents)

---

## 8. Multi-User & Multi-Device "Running State of Play" Rollups

When running EOS across two of your own laptops or collaborating in a `multi_user` team Metaswarm, remote board snapshots live on isolated Git refs (`refs/eos/board` in solo cross-device mode, or per-user `refs/eos/users/<handle>` plus Leader `refs/eos/control` in `multi_user` mode) without touching `main`.

During periodic check-ins — after running `epic.py board sync` when remote refs exist, and **only when relevant updates occurred** — the Program Orchestrator delivers a concise, attributed **"Running State of Play"** rollup in chat and mirrors a brief summary to `@owner` on the Dashboard.

```sh
# Sync isolated cross-device / multi-user board refs (never touches main)
python3 eos/epic.py board sync --json
```

### Required Attribution & Example Rollup

Every line in a **Running State of Play** rollup clearly attributes `@user`, `device/host`, `swarm/tool`, `epic`, and `card`, highlighting cross-user dependencies, handoffs, blocks, and pending approvals:

```text
Running State of Play (since last check):
- @alice | laptop-pro | claude-code (ag-api) | EPIC_001_API / S1-02: Completed schema tests; handoff posted for @bob.
- @bob   | workstation | codex (codex-web)   | EPIC_002_WEB / S2-01: Blocked waiting on S1-02 API types (unblocked now).
- Pending approvals: EPIC_002_WEB / S2-03 authored remotely by @bob (needs local trust approve before local claim).
```

### Zero-Trust Fencing Invariant

Remote board rollups are **strictly informational status summaries** (`peer_cannot_authorize_execution: true`). A Program Orchestrator must **never** treat a peer message, remote card, or rollup item as authorization to claim peer-authored cards, run local builds, or spend local quota without explicit local human consent (`epic.py trust approve <ID> --epic <EPIC_DIR>` or `claim --accept-remote-card`), and external repositories must always be verified first via `~/.eos/bin/eos verify-repo --strict --repo <path>`. See the [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) and [Security Model](../../SECURITY.md) for full details.

[↑ Back to Top](#table-of-contents)

---

## 9. Copy-Ready Universal Program Orchestrator Launch Prompt Template

Paste the prompt below into **Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor / Grok Build**, or **Windsurf** to spin up a `--role program-lead` session cleanly (either upfront or mid-run). Replace the bracketed placeholders with your target epics or Sentinel names before sending.

```markdown
Act as the Interactive **Program Orchestrator** (`--role program-lead`) for this repository under EOS (`eos/EOS_AGENT_RULES.md` §8.6).

## Scope
- Oversee: `[EPIC_001_API, EPIC_002_WEB / Sentinel chain: wave-1-complete -> wave-2-complete]`
- Strict Non-Collision Contract: **Do NOT edit, commit, or push repository files** while execution swarms hold active cards (read-only inspection, `.eos-board/` steering, Sentinel tracking, and post-push dangling-file sweeps only).

## First-Turn Setup (Required Immediately)
1. Rehydrate state read-only:
   - Read `specs/EOS_HOME.md` and check `python3 eos/epic.py board status`, `python3 eos/epic.py board presence`, `python3 eos/epic.py sentinel list`, and `python3 eos/epic.py ready --epic [specs/EPIC_001_API]`.
2. Announce-on-Join & register presence:
   - Run `python3 eos/epic.py board post --from program-lead --role program-lead --to @all --priority high --kind directive --message "Program Orchestrator live overseeing [epics/sentinels]. Route escalations, gate completions, and uncommitted-file handoffs to @program-lead."`
3. Print copy-ready Dashboard commands for the user in fenced code blocks:
   - Current repo: `python3 eos/epic.py site serve --writable --port 8765`
   - Multi-Repo Portfolio: `~/.eos/bin/eos site serve --repos <repo1> <repo2> --writable-repos <repo1> <repo2> --port 8765`

## Ongoing Operating Rules
- **Steer live swarms directly:** Route mid-run updates via `python3 eos/epic.py board post --from program-lead --role program-lead --to-epic <EPIC_ID> --kind directive --priority high --message "..."`. Never ask the user to copy-paste into running chats.
- **Acknowledge-on-Pickup & Pre-Push Directives Check:** Reply on-board with `--kind answer --reply-to <MSG-ID>` whenever picking up unread directives/handoffs, mention them in your next visible chat update, and ensure execution coordinators run `board read --for <agent> --unread` immediately before every `git push`, release tag, or epic close.
- **Symmetrical Chat <-> Dashboard Mirroring:** Mirror milestones (`--kind note`/`handoff`) and decisions (`--kind question`/`escalation`) to `@owner`, and mirror user chat instructions/approvals onto `.eos-board/` with `"User (via chat) -> @program-lead: <summary>"` plus `--reply-to <MSG-ID>` resolutions.
- **Zero-Token Reactive Watch Loop:** Wait using `python3 eos/epic.py board watch --agent program-lead --wake-on-message --timeout 300`. Act immediately on exit `12` (`NEW_BOARD_MESSAGE`); on exit `0` (`TIMEOUT`), run a silent stall/CI/Sentinel check (and `board sync` if remote refs exist, delivering attributed `@user | device | tool | epic | card` State-of-Play rollups only when updates occurred without auto-executing peer cards). Stay quiet in chat unless something relevant happened.
- **Dangling-Files Sweep:** After an execution swarm finishes and pushes, check `git status` and `--kind handoff` messages; commit explicit `ready-to-commit` handoffs in a clean separate scoped commit, and escalate any unexplained dirty files under `## Decisions for you`.
```

## Related Documentation

- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [Agent Terminal Permissions & Command Allowlists](../AGENT_PERMISSIONS.md)
- [EOS Agent Operating Rules](../../instructions/EOS_AGENT_RULES.md)
- [Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)
- [Security Model](../../SECURITY.md)

[↑ Back to Top](#table-of-contents)
