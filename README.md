# EOS — Epic Operating System

[![CI](https://github.com/novaspivack/eos/actions/workflows/ci.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/ci.yml)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](requirements.txt)

**A Git-native operating system for AI coding agents and humans.**  
*End context rot, agent amnesia, and multi-agent clobbering — with zero databases, zero vendor lock-in, and real mechanical guardrails.*

![EOS — Epic Operating System](docs/images/eos-cover.png)

> [!NOTE]
> **What's New in v0.7 (`v0.7.0`)**
> - **Multi-User Metaswarm Security, Local Execution Sovereignty & Signed Sibling Refs (`EPIC_002_SEC`):** Strict transport/plugin allowlists (`.eos-local/policy.json`), path containment, zero-CDN CSP & loopback `Host` DNS-rebinding defense, zero-nested-lock & lock-free Git sync, `CSafeLoader` + zero-subprocess `.git` fast path, ANSI/bidi/Unicode-tag prompt-injection fencing (`<untrusted_*>`), canonical SHA-256 card consent gate (`epic.py trust approve`), pure-stdlib Device Capacity Profiler (`epic.py device detect|show`, `ready --fit-local`), and SSH-signed sibling refs (`refs/eos/users/<handle>` + `refs/eos/control`) with a fail-safe causal control lattice where Pause always beats concurrent Resume.
> - **Live Kanban Queue-Sync, Pause-Mode Check-Ins, Stall Auto-Reclaim & Serverless Invites (`EPIC_003_SYN`):** Single-lock sparse midpoint Kanban reorder with `expected_queue_rev` 409 CAS, deterministic `QueuePrecedenceError` (exit 2) respecting locally-eligible cards, stat-gated `epic.py board watch` (exit `0`/`10`/`11`), multi-user `conflict_held` directive resolution, fail-closed `release`, `claim_epoch` fencing, 4-signal `epic.py reclaim` with configurable stall/long-lock/offline auto-reclaim & automatic top-of-queue priority boost for blocking cards, cross-epic `owns_paths`, `epic.py renumber`, archive watermark, and serverless 10-minute expiring Metaswarm invites & Leader kick (`epic.py team invite|join|kick`).
> - **Dashboard Human Attention Rail, Universal Card Actions, Chronology Timeline, Scaling & Export (`EPIC_004_UXG`):** Asymmetric 2-column Board workspace with pinned Human Attention Inbox, cross-tab unread badge, Moderation Queue, and Identity & Governance modal; universal **Edit** (unclaimed), **💬 Message @<agent>** / **💬 Discuss on Board**, and persistent **`## Comments`** (`epic.py comment`) across every card view (hover-reveal on Kanban); unified **Chronology** timeline tab (`ET` → `UTC`); Perf-3 per-file `mtime` caches + `ETag`/`304` + `gzip` + `lite` live snapshots; zero-CDN 1-click **Screenshot Copy (PNG)** & uniform **Export JSON/Markdown** menu on every tab; fork-safe `EOS_MANIFEST.json` upgrade guard & opt-in `epic.py upgrade-check`. See [CHANGELOG.md](CHANGELOG.md).

---

## Why EOS Exists

Anyone building real software or research projects with AI coding agents (**Antigravity, Grok Build (formerly Cursor), Claude Code, Codex**, or multi-agent swarms) quickly hits the same wall:

- **Context rot & session amnesia:** Chats get long, get compacted, or reset — and agents forget architectural decisions, open bugs, or why a constraint existed yesterday.
- **Status drift:** Plans live in one Markdown file, checkboxes in another, and chat summaries in a third — until nobody knows what is actually done, blocked, or safe to work on next.
- **Unverified "done" claims:** Agents mark tasks complete when code changed later or tests were never re-run.
- **Multi-agent & human collisions:** A human reprioritizes or edits a task while a swarm worker is actively modifying it, or two parallel agents overwrite the same tracker file.
- **Heavyweight tool tax:** External PM tools, cloud databases, and SaaS sync daemons break offline workflows, add latency, and trap your project's state outside Git.

**EOS solves this by turning Git-versioned Markdown & YAML files inside your repo into a strict, self-verifying nervous system.**

---

## How EOS Thinks: Core Vocabulary

EOS uses a small, consistent vocabulary shared by both humans and AI agents:

- **Epic** (`EPIC_<EEE>_<XXX>`) — A cohesive initiative, phase, research track, or standing backlog with its own charter (`_eos/EPIC.md`), dependency graph, and append-only decision log (`_eos/DECISIONS.md`).
- **Spec** (`specs/*.md` or existing PRDs/RFCs/ADRs) — Detailed design truth (*what* to build or test). Specs never duplicate live status checkboxes.
- **Card** (`_eos/work/<ID>.md`) — The single source of truth for live state: status (`todo`, `in_progress`, `blocked`, `done`, `deferred`, `moved`, `dropped`), dependencies, agent locks, spec pointers, history, and hash-bound **Evidence**.
- **Stream** (`streams:` in `eos_repo_config.yaml`) — Any named lane of cards or docs shown in the Dashboard. Streams are unlimited and customizable: engineering epics, deferred ideas, sales & marketing, strategic advisory, CRM & follow-ups (including gitignored private streams), watchlists for external companies/repos/standards, or living research notes.
- **"Card it"** — The everyday EOS verb: turn anything that shouldn't vanish into chat history into a durable card—*card an epic*, *card a spec*, *card a bug* (`P0–P3`), *card an idea* (`status: deferred`, promoted later via `moved`), *card a note*, or *card a follow-up / CRM item*. You can define new card archetypes freely using built-in stages (`S1..S7`, `BUG`, `IDE`, `NOT`, `CRM`, `WCH`, `PAP`), `kind:`, and open-ended `tags:`.
- **Core Practices** — Named high-rigor workflows you can invoke directly with your agents: **run a Crucible** (parallel specialist design/security review), **pre-code adversarial spec review**, **Cold-Eye & Align audits**, **Cross-Seam Bug Hunts**, and **Architectural Hardening & Formal Verification** (TLA+, Lean 4, property/chaos fuzzing, AST CI ratchets).

> See **[docs/VOCABULARY.md](docs/VOCABULARY.md)** for the full EOS Dictionary, card lifecycle, stream examples, and natural-language prompt phrasebook.

---

## What Makes EOS Different

| Capability | How EOS Handles It |
| :--- | :--- |
| **Zero Database, Zero Lock-In** | Pure Python 3.10+ stdlib + `PyYAML`. Every epic, card, decision, and inbox directive is plain text committed alongside your code. |
| **Model-Agnostic & Zero Overhead** | **Core EOS never calls an LLM or requires API keys.** Your IDE/agent (Antigravity, Grok Build (formerly Cursor), Claude Code, Codex) runs on its own model and operates directly on EOS files via `eos/epic.py`. |
| **Mechanical Guardrails (`validate --strict`)** | Catches dependency cycles, broken spec/decision references, stale hash-bound evidence, missing standing rulings, and edited append-only decisions before you checkpoint. |
| **Crash-Safe Atomic Writes** | All `epic.py` writers use same-directory tempfiles + `fsync` + `os.replace` (`framework/_atomic.py`) with advisory POSIX `flock` locking. |
| **Claimed-Card Immutability Lock** | Cards actively being worked on by an agent (`status: in_progress` or active `agent:`) are **locked mid-flight** (`HTTP 409`). Humans see them highlighted in cyan and are guided to queue a **Follow-On Task** (`depends_on: [<claimed_id>]`) or an **Owner Inbox Directive** (`_eos/OWNER_INBOX.md`) instead of breaking running work. |
| **Multi-Stream Visual Dashboard** | Zero-CDN, single-file HTML Dashboard (`epic.py site build` / `epic.py site serve [--writable]`): **Overview** (clickable KPIs, Active Epics Radar, instant global search), **Kanban** (By-Stream & By-Status, quick filter chips, compact mode), **Epics & Specs Reader**, **Interactive Dependency Graph (DAG)** (newest active epic default, All-Epics cluster atlas, 5%–250% zoom-to-fit, inertial glide panning, trackpad/wheel pan & pinch-zoom, bird's-eye minimap), **Knowledge Graph & Search**, **Decisions & Audit**, and a **`⌘K` / `Ctrl+K` Command Palette** — spanning Epics, Bugs, Ideas, Watchlists, Notes, and gitignored local-only CRM streams. |
| **First-Class Git-Native Bugs** | File bugs directly in any epic via `epic.py bug --title "..." --severity P1` (`kind: bug`, `severity: P0–P3`, `stage: BUG`, auto-ID `BUG-NN`) or **`+ Quick Add → New Bug Report`** in the Dashboard. Bugs participate in `epic.py ready`, DAG critical paths, atomic claiming, and Dashboard severity badges / open-bug triage filters. |
| **Cross-IDE Multi-Agent Coordination** | Run **Antigravity, Claude Code, Codex, and Grok Build (formerly Cursor)** on the **same repo at the same time** — coordinated through one shared EOS queue. Atomic `epic.py claim` / `release` (POSIX `flock` compare-and-swap, auto-resolved onto the primary checkout across linked `git worktree`s) prevents double-claiming, optional `owns_paths:` hard-refuses overlapping file claims on a shared working tree, and each IDE auto-captures its own `session_tool` + `session_id` into one unified mission-control Dashboard. |
| **Cross-Session Presence, Metaswarms & Reservations (`epic.py board`)** | Coordinate separate chats, IDEs (**Antigravity ↔ Claude Code ↔ Codex ↔ Cursor**), or **Metaswarms** (multiple independent swarms collaborating across IDEs or machines) without Redis or a database. Tracks live presence (`agent`, `role`, IDE, `user@host`, card, `owns_paths`), TTL-backed atomic reservations (`board reserve epic\|card\|path`), and threaded messages (`handoff`, `question`/`answer`, `proposal`, `debug`, `warning`) in gitignored `.eos-board/` (shared across worktrees via `git-common-dir`). Stays **100% silent when solo**, auto-surfaces peers & unread messages when `>= 2` sessions are active, renders a dedicated **Board & Presence** Dashboard tab, syncs across laptops via an isolated orphan Git ref (`refs/eos/board`) without touching `main`, and supports an optional pluggable `BoardTransport` adapter. |
| **Live Agent Session Link & Redacted Transcript Peek** | `epic.py claim <ID> --agent ...` or `epic.py status <ID> in_progress --agent ...` auto-captures the active IDE/CLI session (Antigravity, Grok Build (formerly Cursor), Claude Code, Codex) so clicking a claimed card shows a jump/copy link and a live, secret-redacted activity tail. |
| **Optional Theory & Reasoning Module (Semantic Agent Memory)** | For repos that do theoretical work, alone or alongside code, the opt-in `theory` module turns EOS records into memory an agent can reason across: typed links (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`) on cards and claims, validated for cycles, forks and dangling links, with queries that follow a supersession chain to its latest version and a support/derivation chain to its end points, flagging refuted, contested and undermined items on the way. Off by default: code-only repos never install it or see it. See [Theory & Reasoning Module](#optional-theory--reasoning-module). |
| **Rolling Phased Assistant Chat (Never Runs Out of Context)** | Optional browser chat drawer defaults to **$0 offline local grounding** and includes a **Settings** panel for **Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, and Google Gemini**. Conversations persist in gitignored `.eos-chat/`, auto-roll into fresh phases with handoff summaries before hitting token limits, and search across all past phases. |

---

## Cross-IDE, Metaswarms & Multi-Device Collaboration

Most AI coding tools trap their task lists and agent memory inside one vendor's app. Because EOS lives in plain Git-versioned files inside your repository, you can run **Antigravity, Claude Code, Codex, and Grok Build (formerly Cursor) simultaneously on the same project** — across local windows, parallel **Metaswarms** (multiple independent swarms collaborating peer-to-peer across IDEs or machines), or separate laptops — all coordinating through one source of truth:

```sh
# 1. Atomically reserve the next epic prefix, card ID, or not-yet-created file path
python eos/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
# -> EPIC_017
python eos/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer refactor"

# 2. Claim cards atomically (CAS under POSIX flock) with declared file scopes
python eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01

# Claude Code in another window sees S1-01 is locked and claims S1-02 cleanly
python eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Coordinate across swarms/IDEs with threaded message kinds & read cursors
python eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload before S2?"
python eos/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — schema is frozen on feat/s1-02."
python eos/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Sync presence, reservations, and messages across laptops without touching main
python eos/epic.py board sync

# 5. Release when finished (refuses releasing another IDE's card)
python eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

- **Live Presence & Auto-Quiet Solo Mode:** `epic.py claim`, `release`, and `board heartbeat` automatically update live presence (`agent`, `role`, IDE, `user@host`, card, `owns_paths`, worktree/branch) in gitignored `.eos-board/` (shared across all linked `git worktree`s via `git rev-parse --git-common-dir`). Solo runs (`<= 1` active session) stay **100% silent**; once `>= 2` sessions are active or direct unread messages arrive, `ready` and `claim` automatically surface peers and unread messages.
- **Static & Dynamic File-Scope Guards (`owns_paths:`):** Declare `owns_paths:` on `epic.py new` or `claim --owns-paths ...`, and expand mid-flight whenever you discover a new file to edit (`epic.py claim <OWN_CARD> --agent <self> --owns-paths <new_file>`). On a shared working tree, `epic.py claim` **hard-refuses** overlapping active card claims *and* active path reservations held by other agents. Across separate `git worktree`s (`--worktree` / `--branch`), overlaps warn and allow parallel work by default (or hard-refuse when `strict_path_locks: true` or `--strict-paths` is set).
- **Atomic Reservations (`epic.py board reserve epic|card|path`):** Before creating a new epic folder, card file, or brand-new source module, reserve the next `EPIC_<NNN>` number, `<STAGE>-<NN>` card ID, or future file path with a TTL (default `1800s`). Reserving a path refuses collisions against both active path reservations and active claimed cards; `board unreserve <key>` releases early and `board reservations` lists all active locks.
- **Threaded Metaswarm Messaging:** Post typed messages (`note`, `handoff`, `question`, `answer`, `proposal`, `debug`, `warning`, `request`, `reservation`) with `--reply-to <MSG-ID>` / `--thread-id` thread linking, filter with `board read --kind <kind> --unread`, and inspect or compose from the dedicated **Board & Presence** Dashboard tab.
- **Zero-Infra Cross-Device Sync (`refs/eos/board`):** Run `epic.py board sync` (`--pull-only` / `--push-only`) to fetch and merge presence, messages, and reservations across laptops over an isolated orphan Git ref (`refs/eos/board`) using Git plumbing — never touching `main` or any working tree — surfacing any offline duplicate reservation conflicts cleanly (`reservation_conflicts`). Teams wanting sub-second real-time sync can plug in a custom `BoardTransport` adapter (`board.transport` in `eos_repo_config.yaml`).
- **Strict "LAN vs. WAN" Non-Interference Rule:** Intra-swarm workers inside one IDE (e.g., Antigravity `/swarm`) stay strictly on their native internal swarm board ("LAN") and **never touch `epic.py board`**. Only standalone sessions (`--role standalone`), peer swarm coordinators (`--role coordinator`), and an optional designated **Metaswarm** `@program-lead` session (`--role program-lead`) communicate over `epic.py board` ("WAN").
- **Emergency Pause / Resume & Non-Destructive Board Archives:** Click **⏸ Pause All Swarms** in the Dashboard (or run `epic.py board pause --message "..."`) to immediately block new claims/reservations and warn active swarms to finish their current atomic step and hold until `epic.py board resume`. Long-running boards never silently drop history—overflow past 500 messages or **Archive & Clear Board** rolls cleanly into `.eos-board/archive/<epic>/board-NNN.jsonl` indexed at `.eos-board/archive/index.json` and searchable via `epic.py board search "<query>"` or the Dashboard **EOS Assistant Chat**.
- **Stress-test it yourself in 30 seconds:** Run `python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab` to generate a disposable Git repo with an automated 4-process simultaneous claim race, `owns_paths` overlap check, and multi-IDE test prompts. See [examples/collision-lab/README.md](examples/collision-lab/README.md).
- **Multi-human teams (separate laptops — *Pull → Claim → Push*):** Because every card is its own file (`_eos/work/<ID>.md`), teammates working on different cards merge cleanly with zero card conflicts. Before coding, run `git pull`, `python eos/epic.py claim <ID> --agent <name>/<tool>`, and push that 1-file claim commit—Git's non-fast-forward check acts as a distributed lock if two teammates race offline. Keep feature branches touching only their own card + code, and run `epic.py checkpoint` on `main` after merge to avoid derived-file conflicts in `STATE.md` / `generated/`.
- **Unified mission control:** Open `python eos/epic.py site serve --writable` to see every IDE's live claimed cards in cyan, inspect the **Board & Presence** tab, jump/resume each tool (`conversation://`, `claude --resume`, `codex resume`, `cursor://`), inspect redacted transcript tails, and steer upcoming work via `_eos/OWNER_INBOX.md` without interrupting any running IDE.

*Maturity note: Multi-IDE and cross-session coordination is verified locally and via automated two-clone Git-ref sync tests, while large multi-user and multi-device Metaswarm runs are an active frontier where real-world community testing and feedback in [GitHub Discussions](https://github.com/novaspivack/eos/discussions) are warmly welcomed.*

---

## Optional Theory & Reasoning Module

EOS already works as-is for ordinary software projects. The optional **`theory` module** is for repositories
where theoretical reasoning happens: research programmes, mathematics, physics, model building, proof work, or
theory alongside code. It adds **agentic memory with semantics**: besides tracking work, EOS records how results
relate logically, so an agent can ask what the latest version of something is, what a result rests on, where a
line of reasoning ends, and whether anything along it has been refuted.

**It is optional and invisible unless installed.** A plain install or upgrade never copies it; the default agent
rules carry one neutral line saying it exists; and with it off the core never imports it, so validation behaves
exactly as before (a relation field on a card is rejected as an unknown key). Install it for theory, or theory
plus code, not for code-only repositories.

**What it adds**

- **Homes for theory items:** where hypotheses, open questions, notes, derivations, proofs, refutations, decisions
  and findings go (cards, the claims registry with hash-bound source sections, the append-only decision log), with
  a hypothesis lifecycle from idea to settled claim.
- **Five reasoning relations** written as plain list fields on cards and claims (decisions keep their existing
  `supersedes` field): `supersedes` (newer version), `supports`, `derives_from` (premise), `refutes`, and
  `contradicts` (symmetric). They appear as edges in the Knowledge Graph.
- **Validation** inside `epic.py validate` / `checkpoint`: errors for dangling or malformed links, supersession
  cycles, forks (two items superseding one, so no single live head), circular support or derivation, and an item
  that both supports and refutes the same target; warnings when a claim's verdict disagrees with its links (the
  claim that holds a link keeps its own verdict: a refuting claim is `established`, a superseding claim is not
  `superseded`, a claim derived from an open premise is at most `conditional`), an item's only refuters are
  themselves refuted or superseded, a supersession chain ends in a refuted item, two live items contradict each
  other, or two epics disagree about which supersedes which.
- **Derived states, never verdicts:** `refuted`, `superseded`, `contested`, `undermined` (a premise upstream is
  refuted) and `stale_premise` (a premise upstream has a newer version) are computed on each query as review
  signals. Nothing propagates a proof or a refutation automatically.

**Dashboard.** With the module on, the dashboard gains a **Reasoning** tab: supersession chains (LIVE or DEAD),
a chain explorer showing what an item rests on and what rests on it, and a needs-review list of refuted,
contested, undermined and stale-premise items. Knowledge-graph edges are coloured by relation. In a repository
without the module the tab does not exist.

**Install**

```sh
# fresh install with the module
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module theory

# add it to an existing EOS installation
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module theory
```

This copies the rules and tools to `eos/modules/theory/`, adds `modules: [theory]` to `eos/eos_repo_config.yaml`
(the only config line it touches), and prints one line to add to your agent instructions. Later plain `--upgrade`
runs keep the module current.

**Use**

```sh
REL="python eos/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1 in step 3"
$REL relate S2-CX refutes S2-L1 --epic specs/EPIC_001_THY --note "counterexample at n=3"
$REL relate S2-V2 supersedes S2-V1 --epic specs/EPIC_001_THY --note "fixes the boundary term"

$REL latest S2-V1 --epic specs/EPIC_001_THY   # follow supersession to the head (or report a fork/cycle)
$REL chain S2-T1 --epic specs/EPIC_001_THY    # premises and conclusions, end points, refutations on the way
$REL heads                                    # live and dead heads of every supersession chain
$REL contested                                # refuted, contested, undermined and stale-premise items
$REL show claim:H1 --epic specs/EPIC_001_THY  # one item's state and links
```

Every command takes `--format json`. Full rules: [modules/theory/THEORY_RULES.md](modules/theory/THEORY_RULES.md);
module overview: [modules/README.md](modules/README.md).

---

## Dashboard Tour & Live Interactive Showcase

*All screenshots below are captured directly from the bundled synthetic **Demo Project** (`examples/showcase-demo/` — 16 epics, 152 cards, 38 append-only decisions, 4 streams, and 353 Knowledge Graph nodes across 944 edges). Nothing in `examples/` is ever copied into your repository by `scripts/install.py`.*

Launch the full interactive showcase locally in one command:

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Add `--writable` to test the local Human Control Plane, drag-to-prioritize, and claimed-card immutability locks.)*

### Overview (Active Epics Radar, Open Bugs, Multi-IDE Claimed Locks & KPIs)
![EOS Dashboard Overview — Dark Mode](docs/images/dashboard-overview.png)

<details>
<summary>Preview Overview in Light Mode</summary>

![EOS Dashboard Overview — Light Mode](docs/images/dashboard-overview-light.png)

</details>

### Kanban Board (By Status, Claimed Locks, Bug Severity & Quick Filters)
![EOS Dashboard Kanban](docs/images/dashboard-kanban.png)

### Epics & Specs Reader (Newest-First Sidebar, Master Tables & Code Contracts)
![EOS Dashboard Epics and Specs](docs/images/dashboard-epics.png)

### Dependency Graph — Latest Active Epic (Critical Path & Multi-IDE Status Rings)
![EOS Dashboard Dependency Graph — Latest Epic](docs/images/dashboard-dag-latest.png)

### Dependency Graph — All Epics Cluster Atlas (152 Cards Across 16 Epics + Minimap)
![EOS Dashboard Dependency Graph — All Epics Cluster Atlas](docs/images/dashboard-dag.png)

### Knowledge Graph & Universal Search (353 Nodes · 944 Edges + Interactive Neighborhood)
![EOS Dashboard Knowledge Graph](docs/images/dashboard-knowledge.png)

### Decisions, Follow-Ups & Evidence Audit (Unified Queue + Append-Only Ledger)
![EOS Dashboard Decisions and Audit — Dark Mode](docs/images/dashboard-audit.png)

<details>
<summary>Preview Decisions & Audit in Light Mode</summary>

![EOS Dashboard Decisions and Audit — Light Mode](docs/images/dashboard-audit-light.png)

</details>

### Chronology Timeline (Unified UTC Event Rail, Filters & One-Click Export)
![EOS Dashboard Chronology Timeline](docs/images/dashboard-chronology.png)

### Cross-Session Presence & Message Board (Multi-IDE Roster, Human Inbox, Pause/Resume & Threaded Stream)
![EOS Dashboard Board and Presence](docs/images/dashboard-board.png)

<details>
<summary>See a real uncoached 2-Swarm Metaswarm negotiation (two Antigravity /swarm chats collaborating live)</summary>

Two independent Antigravity `/swarm` sessions (`S4-01` and `S4-02`) launched with zero mention of the message board in either prompt—both discovered each other via `AGENTS.md`, locked their `owns_paths`, negotiated the 10-field `SummaryRecord` contract over 5 threaded messages, verified 107/107 combined tests, and landed sequential commits cleanly:

![Live 2-Swarm Metaswarm Negotiation on EOS Board](docs/images/metaswarm-live-negotiation.jpg)

</details>

### Instant `⌘K` / `Ctrl+K` Command Palette
![EOS Dashboard Command Palette](docs/images/dashboard-cmd-palette.png)

---

## Quick Start (2 Minutes)

### Requirements

- **Git (required):** EOS is **designed exclusively for Git repositories** — do not use EOS without Git. Git provides the immutable audit trail behind append-only decision checks (`epic.py validate --strict` diffs `_eos/DECISIONS.md` against `HEAD`), rollback safety for all card/spec edits, `.gitignore` isolation for private/local streams, and branch/worktree coordination across IDEs and teammates.
- **Python 3.10+** + `PyYAML` on macOS or Linux (local POSIX filesystem for `flock`).

### 1. Try EOS Directly in This Checkout

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Inspect the dogfooded EOS roadmap or synthetic showcase demo
python3 framework/epic.py ready --epic specs/EPIC_001_EOS
python3 framework/epic.py stale --strict --repo examples/showcase-demo

# Explore the 16-epic Demo Project dashboard locally (loopback 127.0.0.1 only)
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Or launch the dashboard for this repository itself
python3 framework/epic.py site serve --writable --port 8765
```

### 2. Install EOS Into Your Own Project

```sh
# Fresh install + optional 4-card onboarding epic (specs/EPIC_000_EOS)
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter
```

This copies **only** the runtime framework (`eos/`), the repo-independent agent operating rulebook (`eos/EOS_AGENT_RULES.md`), the optional engineering playbook (`eos/EPIC_DEVELOPMENT_DISCIPLINE.md`), and a starter template (`AGENTS.eos.example.md`) — never your existing `AGENTS.md`, and **never** EOS's own `specs/` roadmap or `examples/` showcase demos.

Passing `--with-starter` scaffolds four lightweight onboarding cards (`S1-01` → `S2-02`) under `specs/EPIC_000_EOS` and `specs/EOS_HOME.md` so you immediately have a working Kanban, DAG, and setup checklist on Day 1.

Add local generated artifacts to your project's `.gitignore`:

```gitignore
.eos-site/
.eos-chat/
.eos-board/
**/.eos.lock
eos/eos_local_streams.yaml
```

### 3. Bringing EOS Into an Existing Repository

Already have a working repo with PRDs, RFCs, ADRs, `ROADMAP.md`, `TODO.md`, or GitHub Issues (and no EOS epics yet)? Install EOS with `scripts/install.py`, then paste the 3-phase onboarding prompt from **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md)** into Antigravity, Claude Code, Codex, or Grok Build (formerly Cursor). It inspects your existing artifacts read-only, proposes a clean non-bloated EOS map (pointing card `spec:` links at your existing docs without renaming them), and scaffolds epics only after you approve.

### 4. Safe Upgrades (Quiet Window)

When upgrading an existing `<project>/eos` copy (while no agents are actively mutating `_eos/`):

```sh
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
```

`--upgrade` atomically updates EOS framework code, templates, `site_assets/`, `eos/EOS_AGENT_RULES.md`, and `eos/EPIC_DEVELOPMENT_DISCIPLINE.md` (pass `--skip-discipline` to omit the optional playbook) while **strictly preserving** `eos/eos_repo_config.yaml`, `eos/eos_local_streams.yaml`, `eos/ENV_PREFIX`, custom `eos/footers/`, and `AGENTS.md`.

---

## Agent Instructions, Rules & Recommended Methodologies

EOS is a **file-and-protocol contract between humans and AI agents** — installing the Python CLI alone is not enough. Without clear operating rules loaded into your agent's instructions, agents fall back to chat memory, duplicate live status into spec prose, forget to card ideas or ripples, skip checkpoints, or collide on `_eos/` edits during parallel runs.

This repository ships **four repo-independent instruction files** under [`instructions/`](instructions/) (the first three are copied automatically by `scripts/install.py`):

| File | Role | When to Read & Use |
| :--- | :--- | :--- |
| **[`instructions/EOS_AGENT_RULES.md`](instructions/EOS_AGENT_RULES.md)** | **Required** core EOS operating contract | Wire into every EOS repo. Headed by a **Localization Checklist** (`<PYTHON_BIN>`, `<EOS_DIR>`, `<SPECS_ROOT>`, `<APPROVAL_AUTHORITY>`, `<PRIVATE_DIR>`, `<PUSH_POLICY>`, `<SITE_OUT_DIR>`). Governs file-based rehydration, single-source-of-truth separation, continuous checkpoints, zero dropped balls, Deferred Ideas promotion (`moved`), CRM/Watchlist ledgers, atomic `claim`/`release` cross-IDE coordination, Claimed-Card Immutability, `_eos/OWNER_INBOX.md`, and session capture. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **Recommended / Optional** engineering & spec-first playbook | Installed passively alongside `eos/EOS_AGENT_RULES.md` (`0` always-on context cost; pass `--skip-discipline` on `--upgrade` to omit). Adopt selectively alongside EOS — your repo's `AGENTS.md`, `docs/000.*`, and global rules always take precedence. |
| **[`instructions/AGENTS.example.md`](instructions/AGENTS.example.md)** | Starter repo-local rule template | Merge into your project's `AGENTS.md` (Antigravity / Codex), `CLAUDE.md` (Claude Code), or `.cursor/rules/eos.mdc` (Grok Build / Cursor). |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Existing-repo onboarding prompt | Paste into your coding agent to map an existing repo's PRDs, RFCs, ADRs, or `ROADMAP.md` cleanly into EOS without renaming existing docs. |

### What's Inside the Spec-First Development Discipline (`EPIC_DEVELOPMENT_DISCIPLINE.md`)

Even if you already have your own engineering workflow, **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** packages a complete, modular set of AI-native engineering practices you can read and adopt à la carte:

- **Spec-First Hierarchy & Collision-Free Numbering:** Keep adopted documentation (`docs/` + governing `docs/000.*` standards) strictly separate from active work (`specs/`), organized as **Epic → Master Orchestration → Numbered Child Specs (`NNN_XXX`) → Compact EOS Cards** with zero duplicated status checkboxes.
- **Adversarial Delivery Loop, Crucible & Milestone Audits:** Run pre-code adversarial spec reviews, multi-specialist **Crucible** reviews (Security, Scale/Economics, Product/UX) for high-stakes design calls, and fresh-context **Cold-Eye** (first-time user) + **Align** (spec-vs-code) audits before closing major gates.
- **Architectural Hardening, Formal Verification & Fuzzing Toolchain:** Practical install, setup, and CI recipes for single-owner CAS state machines, discriminated-union UI reducers (`requestGen` guards), **TLA+ / TLC** (with mandatory failing `*_Buggy*.cfg` race proofs), **Lean 4** (`decide` proofs over finite tables auto-exported from live source, `0 sorry`), **Hypothesis** (Python), **fast-check** (TS/JS UI chaos), **proptest** (Rust), and **AST CI ratchets** (`state-writes`, `json-spreads`, `cross-layer-imports`, `formal-model-sync`).
- **MIT Axiomatic Design & Production Resilience Defaults:** Run FR-vs-DP **Design Matrix** coupling reviews to untangle cyclic modules, plus universal defaults for 3-layer separation, immutable forward SQL migrations, ephemeral-pod horizontal scaling, exponential backoff with jitter, transactional outbox checkpointing, centralized `AIGateway` cost attribution, and visual UI QA.
- **Turn-Boundary Continuity & Defensive Safety Guardrails:** End-of-turn living-docs sync, cross-surface touchpoint audits, durable follow-on carding (`## Follow-on tasks` and numbered `## Decisions for you`), plus non-negotiable guardrails against autonomous deletions, unsafe recursive deletes, cross-repo edits, and unapproved external actions.
- **Preventing Silent Rule Eviction (3-Layer Rule Architecture):** Concrete blueprint for splitting rules into **Layer 1 (lean always-on global rules)**, **Layer 2 (zero-cost conditional/on-demand sub-rules)**, and **Layer 3 (thin repo-local `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/`)** across Antigravity, Grok Build (Cursor), Claude Code, and Codex so your IDE never silently truncates rules past its always-on context cap.

---

## Dashboard Chat Models & Rolling Context

- **Default (`local`, $0, offline):** Works out of the box with zero API keys — answers structured queries and drafts `[Approve & Apply]` proposals directly from live EOS state.
- **Bring your own model (`Settings` button in Dashboard):** Configure **Ollama**, **LM Studio** (with 1-click **Detect Local Models**), **OpenRouter**, **OpenAI**, **Anthropic**, **Google Gemini**, or any custom OpenAI-compatible server.
- **Zero-leak key handling:** Settings live outside Git (`~/.eos/settings.json` for global defaults, optional per-repo override in gitignored `.eos-chat/settings.json`) and store **environment variable names** (e.g. `OPENROUTER_API_KEY`), never raw API keys.
- **Rolling phased memory:** Chat turns persist per repo in gitignored `.eos-chat/sessions/phase-NNN.jsonl`. When a phase approaches its configurable soft token budget (or when you click **`+ Phase`**), EOS seals the phase into a compact `phase-NNN.summary.md` handoff capsule, opens `phase-(N+1)`, and searches across all prior phases automatically — so the chat never runs out of context and survives reloads.

---

## Documentation

- [QUICKSTART.md](QUICKSTART.md) — 5-minute CLI walkthrough
- [docs/VOCABULARY.md](docs/VOCABULARY.md) — EOS Dictionary & Primer: nouns, card types, custom streams, "card it" verbs, and engineering/research practices
- [instructions/EOS_AGENT_RULES.md](instructions/EOS_AGENT_RULES.md) — Required agent operating contract & localization checklist
- [instructions/EPIC_DEVELOPMENT_DISCIPLINE.md](instructions/EPIC_DEVELOPMENT_DISCIPLINE.md) — Recommended spec-first discipline, formal verification & fuzzing toolchain, MIT Axiomatic Design, and 3-layer agent rule architecture
- [instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md) — 3-phase prompt for adopting EOS in an existing repo
- [docs/INSTALLATION.md](docs/INSTALLATION.md) — Fresh install, `--with-starter`, rule wiring, and safe `--upgrade`
- [modules/README.md](modules/README.md) — Optional modules (off by default); [`theory`](modules/theory/THEORY_RULES.md) is for repositories that do theoretical reasoning, not code-only repositories
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) — Cards, decisions, evidence hashes, multi-stream Dashboard, Control Plane, and Rolling Chat
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System design, data files, and operational boundaries
- [docs/VERIFICATION.md](docs/VERIFICATION.md) — Running the full test suite and strict validation
- [CHANGELOG.md](CHANGELOG.md) — Release history (`v0.1.0` → `v0.7.0`)
- [CONTRIBUTING.md](CONTRIBUTING.md) — Community PR guide, lightweight CLA / dual-license contribution grant, and commit attribution
- [SECURITY.md](SECURITY.md) — Security model and vulnerability disclosure policy
- [examples/showcase-demo/README.md](examples/showcase-demo/README.md) — 16-epic synthetic Demo Project showcase & deterministic generator
- [examples/collision-lab/README.md](examples/collision-lab/README.md) — Disposable multi-agent coordination & anti-collision stress-test lab
- [examples/worktrees/README.md](examples/worktrees/README.md) — Optional isolated worktree examples

---

## Suggestions & Feedback

Have an idea, a feature request, or a question? Post it in [Discussions](https://github.com/novaspivack/eos/discussions); everyone is welcome to suggest features and join in on ideas others have posted. Bug reports go in [Issues](https://github.com/novaspivack/eos/issues).

---

## Operational Boundaries

EOS is a local workflow, evidence, and coordination tool — not a distributed job scheduler or hosted multi-tenant service. Individual `epic.py` file writes are crash-atomic (`tempfile` + `fsync` + `os.replace`) with advisory POSIX `flock` locking, while multi-file checkpoints remain coordinated single-writer updates. The local EOS Dashboard (`epic.py site serve`) binds strictly to loopback (`127.0.0.1`) with no user authentication; it is read-only by default, and `--writable` opts into the CSRF-protected (`X-EOS-CSRF` + loopback `Origin`) local Human Control Plane.

---

## Credits & Multi-Agent Provenance

EOS is created and maintained by **Nova Spivack**, and is actively **dogfooded** using EOS itself across multi-agent and cross-IDE workflows.

In addition to human architecture, design, and review by Nova Spivack, EOS has been built collaboratively across multiple AI coding agents and IDEs:

1. **Antigravity** — Primary builder & multi-agent Metaswarm orchestrator across EOS v0.1 → v0.7.0 (core engine, Dashboard, security hardening, queue-sync, and verification).
2. **Claude Code** — Cross-IDE co-development, optional Theory & Reasoning module contributions, and multi-session testing.
3. **Codex** — Cross-IDE coordination testing, CLI refinement, and code reviews.
4. **Grok Build (formerly Cursor)** — Cross-IDE coordination testing, workspace integration, and UI iteration.

Contributions from the community are warmly welcomed! See [CONTRIBUTING.md](CONTRIBUTING.md) (including our lightweight CLA / dual-license contribution grant and attribution guidelines) and [SECURITY.md](SECURITY.md).

---

## License

EOS is open source under the **[GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)** (`Copyright (c) 2026 Nova Spivack`).

- **Free for personal and commercial projects:** Individuals, researchers, startups, and enterprises can freely install and use EOS as a development/workflow tool inside their personal or commercial repositories — running `eos/epic.py` to manage your repo does **not** make your own application code AGPL.
- **Copyleft protection against closed forks & hosted SaaS:** Anyone who distributes a modified version of EOS or operates a modified network/SaaS version of EOS must release the full source code of their modifications under AGPL-3.0.
- **Commercial dual licensing:** Separate commercial licenses (for non-AGPL enterprise terms, proprietary derivatives, or commercial hosted offerings) are available from the copyright holder.
