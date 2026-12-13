# Program Orchestrator Handbook: Interactive Multi-Swarm Supervision

The **Interactive Program Orchestrator** (`--role program-lead`) is an optional, human-facing supervisory chat session that coordinates multiple concurrent or Sentinel-chained swarms, routes mid-run directives, monitors stalls and CI gates, and keeps chat and the visual SwarmCNS™ Dashboard in sync — without editing code while execution swarms hold cards.

Unlike the automated policy, tick, and Skeptic engine documented in the [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md), a Program Orchestrator is a live interactive session running in your coding tool alongside your swarms. Pair this guide with the [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md) for local worktree and file-scope mechanics, and [Agent Terminal Permissions](../AGENT_PERMISSIONS.md) for safe allowlist setup.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

An **Interactive Program Orchestrator** is an optional, strictly read-only supervisory session (`--role program-lead`) running inside your coding IDE or CLI that coordinates two or more parallel or Sentinel-chained swarms through SwarmCNS's cross-session message board (`.eos-board/`).

### What Problem It Solves

Running several coding swarms at once usually forces you to babysit four terminal tabs, manually copy-paste priority changes between windows, clean up dangling side-chat edits, and reconcile unanswered prompts across chat and the Dashboard. A Program Orchestrator centralizes oversight in one calm session that steers active coordinators directly, waits at zero LLM token cost between events, and keeps chat and the Dashboard mirrored in both directions.

### Who It Is For

- **Engineers and leads** running two or more concurrent or Sentinel-chained epics who want one supervisory point of contact (explicitly **skipped** on single standalone swarms).
- **Multi-user or multi-device operators** needing attributed "Running State of Play" rollups across laptops, tools, and team members.

### Key Mental Model & Non-Collision Defaults

Think of the Program Orchestrator as **air-traffic control outside the write path**:

- **Strict Non-Collision Contract:** While execution swarms hold active cards, `--role program-lead` never edits, commits, or pushes repository files—preventing `.git/index` races and conflicting `checkpoint` diffs.
- **LAN vs. WAN Boundary:** Subagent workers inside a single IDE swarm stay on their internal native IDE board ("LAN"). The Program Orchestrator communicates strictly on `.eos-board/` ("WAN") with swarm coordinators and standalone sessions.
- **Zero-Token Reactive Waiting:** Between directives, it sleeps via pure-stdlib filesystem `os.stat()` polling (`epic.py board watch --wake-on-message`), waking only on new board messages, Pause transitions, or timeouts.

| Capability | Interactive Program Orchestrator (`--role program-lead`) | Automated Master Orchestrator (`epic.py orchestrator`) |
| :--- | :--- | :--- |
| **How it runs** | Live interactive chat session in Antigravity, Claude Code, Codex, Cursor, or Windsurf | Pure-stdlib policy engine via CLI ticks, cron, and Chief of Staff MCP tools |
| **Primary job** | Human communication, mid-run steering, Sentinel handoffs, Dashboard mirroring, and dangling-file sweeps | Monotonic `~/.eos/master_policy.yaml` ceilings, conflict adjudication, Skeptic QA, and circuit-breaker auto-pause |
| **Full guide** | This handbook | [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) |

> **Antigravity `/goal` + `/swarm` Overnight Pattern *(Antigravity Only)*:** For unattended overnight multi-wave execution in Antigravity, use `/goal` as the outer relentless-completion wrapper with bounded `/swarm` waves inside it — guarded mechanically by SwarmCNS atomic `owns_paths` locks, SHA-256 `epic.py verify` receipts, `~/.eos/master_policy.yaml` budget caps + `<= 5s` kill-switch (`eos kill-switch trigger`), and `eos rewind` Negative Memory.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Scenario | Recommended Setup | Practical Outcome |
| :--- | :--- | :--- |
| **Single Standalone Swarm** | **Skip Program Orchestrator** | Zero extra overhead; one coordinator already supervises its own workers cleanly. Never offer an orchestrator on solo runs. |
| **2+ Concurrent or Sentinel-Chained Swarms** | **Default: Stay in planning chat as `--role program-lead`** *(or launch a dedicated chat)* | Coordinates cross-epic dependencies, Sentinel handoffs, CI checks, and dangling-file sweeps without adding merge conflicts. |
| **Mid-Run Priority Pivot or Approval** | **Direct-to-Live-Swarm (`--to-epic`)** | Routes urgent instructions directly to the live coordinator on `.eos-board/` without manual copy-pasting between chat windows. |
| **Side-Chat Docs/Config Edits During Active Swarms** | **Uncommitted-Work Handoff (`ready-to-commit`)** | Side chats post structured handoffs and close safely; `--role program-lead` sweeps and commits them cleanly after swarms push. |
| **Multi-User or Multi-Device Metaswarm** | **Recommended Program Orchestrator** | Syncs isolated Git board refs, attributes updates by `@user \| device \| tool \| epic \| card`, and mirrors `@owner` decisions in the Dashboard. |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose two swarms are running concurrently—one building backend endpoints (`EPIC_001_API`) and another building the web client (`EPIC_002_WEB`)—while a separate side chat finishes `docs/AGENT_PERMISSIONS.md`:

1. **Join and launch the Dashboard:** In your planning chat (`--role program-lead`), the orchestrator checks `board status`, `board presence`, and `sentinel list`, posts an `@all` high-priority directive registering `program-lead` in `.eos-board/presence.json`, and prints copy-ready commands for the writable Dashboard (`site serve --writable --port 8765`) and Multi-Repo Portfolio mode.
2. **Route a mid-run hold directly to the live swarm:** You say in chat, *"Tell the API swarm to hold merging until the OpenAPI schema is ready."* Rather than making you copy-paste into another window, the orchestrator mirrors `"User (via chat) -> @program-lead: ..."` to `@owner` and sends a high-priority `--to-epic EPIC_001_API` directive. The API coordinator replies immediately on-board with `--kind answer --reply-to <MSG-ID>` (Acknowledge-on-Pickup).
3. **Sleep at zero token cost:** The orchestrator runs `epic.py board watch --agent program-lead --wake-on-message --timeout 300`, consuming **0 LLM tokens** while both swarms build. When `EPIC_002_WEB` posts a question for `@owner`, `board watch` exits with code `12` (`NEW_BOARD_MESSAGE`).
4. **Mirror replies cleanly between Dashboard and chat:** The question appears in both chat and the Dashboard's `Direct to You (@owner)` panel. Whether you answer in the Dashboard UI or in chat, the orchestrator posts the `--kind answer --reply-to <MSG-ID>` resolution so both views clear together.
5. **Sweep side-chat handoffs after swarms push:** Meanwhile, the docs side chat held off on committing to avoid `.git/index` collisions and posted a `ready-to-commit` `--kind handoff` for `docs/AGENT_PERMISSIONS.md`. Immediately before pushing, both swarms run `board read --for <agent> --unread` to catch late directives; once they push, `--role program-lead` audits `git status` and commits `docs/AGENT_PERMISSIONS.md` in its own clean scoped commit.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Decide Whether to Start Upfront or Join Mid-Run

Skip the Program Orchestrator for single standalone swarms. Whenever running two or more concurrent or Sentinel-chained swarms, stay in your planning chat as `--role program-lead` (recommended default) or paste the [Universal Program Orchestrator Launch Prompt Template](#copy-ready-universal-program-orchestrator-launch-prompt-template) into a separate supervisory chat.

### Step 2: Inspect Board State, Announce on Join & Print Dashboard Commands

On the very first turn, inspect existing state, announce `@program-lead` on `.eos-board/` (which registers presence in `.eos-board/presence.json`), and print both single-repo and Multi-Repo Portfolio Dashboard commands:

```sh
# 1. Inspect current board status, active peers, and Sentinels first
python3 eos/epic.py board status
python3 eos/epic.py board presence
python3 eos/epic.py sentinel list

# 2. Announce Program Orchestrator live and register in .eos-board/presence.json
python3 eos/epic.py board post --from program-lead --role program-lead --to @all --priority high --kind directive --message "Program Orchestrator live overseeing EPIC_001_API and EPIC_002_WEB. Route escalations, gate completions, and uncommitted-file handoffs to @program-lead."

# 3. Launch writable Control Plane for this repo (or Multi-Repo Portfolio across repos)
python3 eos/epic.py site serve --writable --port 8765
~/.eos/bin/eos site serve --repos /path/to/repo-one /path/to/repo-two --writable-repos /path/to/repo-one /path/to/repo-two --port 8765
```

### Step 3: Steer Live Swarms & Mirror Chat <-> Dashboard

Route mid-run directives straight to the active coordinator for an epic via `--to-epic`, acknowledge picked-up messages immediately, and mirror `@owner` questions and answers symmetrically:

```sh
# 1. Route a high-priority directive straight to a live epic swarm (with JSON receipt)
python3 eos/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_API --kind directive --priority high --message "Hold merge until EPIC_002_WEB lands its OpenAPI schema." --json

# 2. Acknowledge pickup on-board and advance your read cursor
python3 eos/epic.py board read --for program-lead --unread
python3 eos/epic.py board post --from program-lead --role program-lead --to @owner --kind answer --reply-to MSG-20261206-120102-a1b2c3 --message "Ack: picked up directive for Wave 2 / S2-01."
python3 eos/epic.py board ack --agent program-lead
```

### Step 4: Wait Reactively at Zero Token Cost

Avoid polling `board read` in an LLM loop. Wait reactively with `board watch --wake-on-message`:

```sh
# Wait reactively with 0 LLM tokens until an unread message arrives (default 300s timeout)
python3 eos/epic.py board watch --agent program-lead --wake-on-message --timeout 300
```

### Step 5: Run Pre-Push Directives Check & Sweep Dangling Handoffs

Before any swarm runs `git push`, tags a release, or closes an epic, ensure it checks `board read --for <agent> --unread` (plus `inbox list` and `board sync --pull-only` in multi-device repos). After swarms push to `main`, sweep any `ready-to-commit` `--kind handoff` messages into clean separate commits and escalate any mystery dirty files under `## Decisions for you`.

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Proactive Multi-Swarm Offer & Default Rules

Whenever an agent creates, launches, or detects two or more concurrent or Sentinel-chained swarms on the same program or epic chain, and `.eos-board/presence.json` has no active `--role program-lead` session, it proactively offers clear options under `## Decisions for you`:

- **Sentinel-Chained Program Orchestrator Default Rule:** Whenever an agent delivers **2 or more Sentinel-chained `/swarm` prompts for separate chats**, offer the user a choice between:
  1. **Default (Recommended) — Stay in this planning chat as Program Orchestrator (`--role program-lead`):** Keep the current planning chat on as the strictly read-only Program Orchestrator (zero file/git edits, steering via `.eos-board/` `epic.py board post --to-epic <EPIC_ID>`, calm recurring or reactive monitoring) — **defaulting to this automatically if the user does not specify otherwise**.
  2. **Optional — Separate Program Orchestrator chat:** Emit a ready-to-paste prompt to start a dedicated `--role program-lead` Program Orchestrator in a separate chat tailored to the active epics, specs, and Sentinels.
  3. **Skip orchestrator:** Let the execution swarms run standalone with peer-to-peer coordination.

### Starting Upfront, Heartbeats & Portfolio Serving

You can launch a `--role program-lead` session before any execution swarm starts, or attach it halfway through an active wave. Your first-turn join announcement (`--to @all --priority high --kind directive`) must state three things clearly:

- **Live status:** That `@program-lead` is now active as Program Orchestrator.
- **Oversight scope:** Which epics or Sentinel chain the session oversees.
- **Routing expectation:** That active swarms and side chats should route escalations, gate completions, and uncommitted-file handoffs to `@program-lead`.

To refresh your presence heartbeat later without posting a broadcast message, use `board heartbeat`:

```sh
# Refresh Program Orchestrator presence without claiming a card
python3 eos/epic.py board heartbeat --agent program-lead --role program-lead --note "Monitoring EPIC_001_API and EPIC_002_WEB; read-only + board steering"
```

In Multi-Repo Portfolio mode (`~/.eos/bin/eos site serve --repos ... --writable-repos ...`), `--writable-repos` explicitly limits which repositories allow Control Plane writes, keeping other portfolio repositories strictly read-only.

### Strict Non-Collision Contract & LAN-vs-WAN Boundary

A Program Orchestrator supervises execution from outside the write path. **Never edit, commit, or push repository files while execution swarms hold active cards** — touching code, specs, or `_eos/work/` files alongside running coordinators creates `.git/index` races, dirty-tree stops, and conflicting `checkpoint` diffs.

| Surface | Allowed for `--role program-lead` | Strictly Forbidden While Swarms Hold Cards |
| :--- | :--- | :--- |
| **Source code & specs** | Read-only inspection (`git status`, `git diff`, reading specs and tests) | Editing files, staging changes, committing, or pushing |
| **`_eos/` cards & views** | Read-only inspection (`ready`, `brief`, `state`, `validate`) | Claiming implementation cards, editing locked cards, or running `checkpoint` |
| **`.eos-board/` & Sentinels** | `board post`, `board read`, `board ack`, `board watch`, `board sync`, `sentinel list` | Touching intra-swarm LAN boards or overriding Leader security gates |
| **Dangling handoff sweeps** | Committing explicit `ready-to-commit` handoffs *after* swarms push | Mixing handoff files with unverified edits or bundling mystery dirty files |

Inside a single IDE swarm, subagent workers communicate strictly on their native IDE board ("LAN") and never touch `_eos/` or `.eos-board/`. The Program Orchestrator operates strictly on the cross-session board ("WAN") alongside swarm coordinators and standalone sessions, keeping internal worker chatter isolated from cross-swarm coordination.

### Direct-to-Live-Swarm Messaging (`--to-epic`) & 3-Step Routing Ladder

#### Direct-to-Live-Swarm Messaging (`--to-epic`)

Pass `--to-epic <EPIC_ID>` to `epic.py board post` to resolve the live recipient automatically from `.eos-board/presence.json`. SwarmCNS normalizes full paths (such as `specs/EPIC_001_API` or `specs/EPIC_001_API/_eos`) to `EPIC_001_API`, excludes the sender, and preserves the sender's own `epic` in presence.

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

#### The 3-Step Mid-Run Routing Ladder

Whenever you add a requirement, approval, or operational finding in any chat while swarms are running, agents inspect `epic.py board presence` first and follow this exact ladder:

1. **Program Orchestrator active:** Route the item directly to `@program-lead` via `epic.py board post`. Send immediately when already authorized, or state under `## Decisions for you`: *"Once you approve, I will post this directly to `@program-lead` on the SwarmCNS message board (no copy-pasting needed)."*
2. **No Program Orchestrator running:** Route directly to the right active swarm via `epic.py board post --to-epic <EPIC_ID>` (or `@coordinator`) and report the `MSG-...` ID and resolved live recipients. If approval is needed first, promise direct board delivery on approval with zero copy-pasting.
3. **Two or more swarms with no Orchestrator yet:** When `>= 2` swarms are active or Sentinel-chained with no `--role program-lead` session active, also present the 3-option optional Program Orchestrator offer.

Reserve copy-paste prompts strictly for launching a **brand-new** session, when `board presence` shows no live session on that epic, or when a hard boundary prevents direct delivery (stating why explicitly).

#### Acknowledge-on-Pickup (`@coordinator` and `@program-lead`)

Every directive or handoff must be visibly acknowledged in **both** places so neither you nor the Dashboard are left wondering whether a message was seen:

1. **Board confirmation:** Immediately after reading a new unread directive or handoff, post a 1-line `--kind answer --reply-to <MSG-ID>` confirming receipt and target card or wave.
2. **Chat confirmation:** Mention picked-up directives briefly in your next visible chat milestone update.
3. **Pre-Push & Pre-Release Last-Minute Directives Check:** Immediately **before** running `git push`, tagging a release, or marking an epic `complete`, the finishing coordinator or agent **must** run `epic.py board read --for <agent> --unread` (plus `epic.py inbox list` when Owner Inbox is active, and `epic.py board sync --pull-only` in multi-device/multi-user repos) so late side-chat or `@program-lead` directives are folded and acknowledged before pushing rather than missed by seconds.

### Zero-Token Reactive Monitoring (`epic.py board watch --wake-on-message`)

Polling `board read` repeatedly in an LLM loop wastes tokens, clutters transcripts, and drains quota while swarms are quietly working. Instead, a Program Orchestrator waits using `epic.py board watch --wake-on-message`.

#### How Pure-Stdlib `os.stat()` Polling Works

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

#### Exit Codes and Orchestrator Actions

| Exit Code | Event / Status | Meaning & Next Action |
| :---: | :--- | :--- |
| **`12`** | `NEW_BOARD_MESSAGE` | One or more unread messages for `--agent`, `@all`, or `@owner` arrived. Read them (`board read` or JSON `messages`), acknowledge pickup, act/steer, and post a concise chat update if relevant. |
| **`0`** | `TIMEOUT` | `--timeout` (default `300s` in wake mode vs. `30s` in pause mode) elapsed with no unread messages. Run a quiet periodic check (`board status`, `sentinel list`, `ready`, CI, and `board sync` if remote) and **stay silent in chat unless something relevant changed**. |
| **`11`** | `STILL_PAUSED_TIMEOUT` | Board control transitioned to `paused` during the watch. Enter the Pause-Mode Check-In loop (`epic.py board watch --agent program-lead --timeout 30`) and honor exit `10` (`OWNER_PROMPT_WHILE_PAUSED`) with `--kind checkin` without lifting pause. |

*(Tip: Add `python3 eos/epic.py board` to your terminal allowlist per [Agent Terminal Permissions](../AGENT_PERMISSIONS.md) so reactive `board watch` and `board post` cycles run smoothly without approval popups.)*

### Symmetrical Bidirectional Chat <-> Dashboard Mirroring

Humans switch naturally between chatting in their coding IDE and clicking in the Dashboard (`Board & Swarms` -> `Direct to You (@owner)`). Symmetrical mirroring keeps both surfaces completely synchronized so you can reply in **either** place and never see stale unanswered prompts.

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

### Uncommitted-Work Handoff & Dangling-Files Sweep

When a separate side chat finishes documentation, tests, or config tweaks while an execution swarm is actively pushing to `main`, holding off on `git commit` prevents `.git/index` collisions. To make sure finished edits are never forgotten when you close that side chat, SwarmCNS splits responsibility cleanly between producer and consumer.

#### Producer Rule: Side Chats Holding Off

Any side chat that holds off on committing or pushing finished files because another swarm is running **must** immediately post a structured handoff on `.eos-board/`:

- **Target recipient:** Post to `@program-lead` if active on `board presence`; otherwise post to the active `@coordinator` (or `--to-epic <EPIC_ID>`).
- **Required fields:** Exact file paths (`--paths ...`), explicit status (`ready-to-commit` vs. `draft`), and a suggested commit message so you can safely close or unpin the side chat.

```sh
# Side chat posts a structured uncommitted-file handoff before closing
python3 eos/epic.py board post --from side-chat-docs --to @program-lead --kind handoff --paths docs/AGENT_PERMISSIONS.md --message "Status: ready-to-commit | Suggested commit: docs: add agent permissions guide"
```

#### Consumer Rule: Orchestrator-First, Swarm-Coordinator Fallback

Once the active execution swarm pushes its work to `main`, sweep pending handoffs and working-tree state in strict order:

1. **Who sweeps:** If a `--role program-lead` Orchestrator is active, **it** runs the sweep. If no Orchestrator is running, the finishing **Swarm Coordinator** runs the exact same sweep immediately after pushing its own work.
2. **Audit `git status` and handoffs:** Compare all uncommitted paths in `git status` against unread `--kind handoff` messages on `.eos-board/`.
3. **Commit `ready-to-commit` handoffs cleanly:** Verify and stage *only* the explicit `ready-to-commit` paths in a **separate scoped commit** using the suggested summary (never bundling them into an unrelated swarm commit, and never committing `draft` files autonomously).
4. **Escalate mystery dirty files:** If `git status` shows modified or untracked files with **no** matching handoff message, **never** silently bundle, discard, or ignore them — surface the exact paths under `## Decisions for you`.

### Multi-User & Multi-Device "Running State of Play" Rollups & Zero-Trust Fencing

When running SwarmCNS across two of your own laptops or collaborating in a `multi_user` team Metaswarm, remote board snapshots live on isolated Git refs (`refs/eos/board` in solo cross-device mode, or per-user `refs/eos/users/<handle>` plus Leader `refs/eos/control` in `multi_user` mode) without touching `main`.

During periodic check-ins — after running `epic.py board sync` when remote refs exist, and **only when relevant updates occurred** — the Program Orchestrator delivers a concise, attributed **"Running State of Play"** rollup in chat and mirrors a brief summary to `@owner` on the Dashboard:

```sh
# Sync isolated cross-device / multi-user board refs (never touches main)
python3 eos/epic.py board sync --json
```

Every line in a **Running State of Play** rollup clearly attributes `@user`, `device/host`, `swarm/tool`, `epic`, and `card`, highlighting cross-user dependencies, handoffs, blocks, and pending approvals:

```text
Running State of Play (since last check):
- @alice | laptop-pro | claude-code (ag-api) | EPIC_001_API / S1-02: Completed schema tests; handoff posted for @bob.
- @bob   | workstation | codex (codex-web)   | EPIC_002_WEB / S2-01: Blocked waiting on S1-02 API types (unblocked now).
- Pending approvals: EPIC_002_WEB / S2-03 authored remotely by @bob (needs local trust approve before local claim).
```

#### Zero-Trust Fencing Invariant

Remote board rollups are **strictly informational status summaries** (`peer_cannot_authorize_execution: true`). A Program Orchestrator must **never** treat a peer message, remote card, or rollup item as authorization to claim peer-authored cards, run local builds, or spend local quota without explicit local human consent (`epic.py trust approve <ID> --epic <EPIC_DIR>` or `claim --accept-remote-card`), and external repositories must always be verified first via `~/.eos/bin/eos verify-repo --strict --repo <path>`. See the [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) and [Security Model](../../SECURITY.md) for full details.

### Copy-Ready Universal Program Orchestrator Launch Prompt Template

Paste the prompt below into **Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor / Grok Build**, or **Windsurf** to spin up a `--role program-lead` session cleanly (either upfront or mid-run). Replace the bracketed placeholders with your target epics or Sentinel names before sending:

```markdown
Act as the Interactive **Program Orchestrator** (`--role program-lead`) for this repository under SwarmCNS (`eos/CNS_AGENT_RULES.md` §8.6).

## Scope
- Oversee: `[EPIC_001_API, EPIC_002_WEB / Sentinel chain: wave-1-complete -> wave-2-complete]`
- Strict Non-Collision Contract: **Do NOT edit, commit, or push repository files** while execution swarms hold active cards (read-only inspection, `.eos-board/` steering, Sentinel tracking, and post-push dangling-file sweeps only).

## First-Turn Setup (Required Immediately)
1. Rehydrate state read-only:
   - Read `specs/CNS_HOME.md` and check `python3 eos/epic.py board status`, `python3 eos/epic.py board presence`, `python3 eos/epic.py sentinel list`, and `python3 eos/epic.py ready --epic [specs/EPIC_001_API]`.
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

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)** — Local worktree scoping, file locks, and Sentinel chaining
- **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** — Automated policy ceilings, conflict adjudication, and Skeptic QA
- **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Team setup, isolated Git refs, and zero-trust peer fencing
- **[Agent Terminal Permissions & Command Allowlists](../AGENT_PERMISSIONS.md)** — Safe terminal allowlists for `board watch` and `board post`
- **[SwarmCNS Agent Operating Rules](../../instructions/CNS_AGENT_RULES.md)** — Full operational rules enforced across sessions
- **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Recovering stalled locks, paused boards, and dirty trees
- **[Security Model](../../SECURITY.md)** — Zero-trust fencing and non-delegable human boundaries

[↑ Back to Top](#table-of-contents)
