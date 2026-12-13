# SwarmCNS™ User & Agent Guide

This guide explains how humans and AI coding agents operate **SwarmCNS** — **the agentic nervous system**, a breakthrough cross-platform coordination layer for AI agents and swarms — day to day, from claiming cards and verifying evidence to managing deferred ideas, standing ledgers, and the local visual Dashboard. Run `--help` on any subcommand for exact flags; the CLI parser is always the source of truth.

## Table of Contents

1. [Daily Workflow (Ready, Brief, Claim, Release & Checkpoint)](#1-daily-workflow-ready-brief-claim-release--checkpoint)
2. [Evidence Verification & Knowledge Federation](#2-evidence-verification--knowledge-federation)
3. [Optional Hardened Artifact Lifecycle](#3-optional-hardened-artifact-lifecycle)
4. [Hybrid Registry Epics (Deferred Ideas & Structured Notes)](#4-hybrid-registry-epics-deferred-ideas--structured-notes)
5. [Standing Ledger Epics (CRM, Watchlists, Notes & Chat Timers)](#5-standing-ledger-epics-crm-watchlists-notes--chat-timers)
6. [Visual SwarmCNS Dashboard & Local Human Control Plane](#6-visual-swarmcns-dashboard--local-human-control-plane)

---

## 1. Daily Workflow (Ready, Brief, Claim, Release & Checkpoint)

Start every session by reading your repository's short `specs/CNS_HOME.md` entrypoint, then check ready work and assemble a focused context brief for the card you intend to execute.

```sh
# 1. List cards whose dependencies are all done
python3 eos/epic.py ready --epic specs/EPIC_001_APP

# 2. Assemble a card's brief (dependencies, decisions, evidence, standing rules)
python3 eos/epic.py brief S1-01 --epic specs/EPIC_001_APP

# 3. Atomically claim the card with declared file ownership
python3 eos/epic.py claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py

# 4. Record verified evidence and release the card cleanly
python3 eos/epic.py release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP

# 5. Regenerate DAG/LEDGER/STATE views and verify strict invariants
python3 eos/epic.py checkpoint --epic specs/EPIC_001_APP
```

### Core Lifecycle Rules

- **Non-destructive creation:** `epic.py init` refuses an existing `_eos/` directory, and `epic.py new` refuses an already-existing card ID.
- **Status updates & clearing assignment:** `epic.py status` updates a card's status with a required `--note` (use `--clear-agent` to clear active assignment while preserving history).
- **Append-only decisions:** Decisions in `_eos/DECISIONS.md` are verified append-only against `git HEAD` (except documented annotation fields). When direction changes, supersede or move records rather than rewriting history; uncommitted changes outside Git cannot be verified against a baseline until committed.
- **Reconcile stale state explicitly:** Orchestrators run `epic.py checkpoint` and update `CNS_HOME.md` at phase boundaries. Stale cards, stale views, and inconsistent evidence must be reconciled rather than hidden.

[↑ Back to Top](#table-of-contents)

---

## 2. Evidence Verification & Knowledge Federation

SwarmCNS binds card claims and evidence paths to source bytes so changes later in a repository's life never leave outdated "done" claims unflagged.

```sh
# Look up exact Markdown section bindings and freshness status
python3 eos/audit_state.py lookup --epic specs/EPIC_001_APP --query "auth"

# Build or refresh a local lexical inventory across docs and source code
python3 eos/knowledge.py inventory --root . --out .eos-local/knowledge --include docs src
```

- **Read actual bound sources:** Whenever hypotheses, code, or freshness change, inspect the underlying source sections directly rather than relying only on cached summaries.
- **Claim store generation management (`claim_store.py`):** Supports `read`, `migrate`, `update`, `recover`, and guarded `rollback`. Always take a backup before migrating, review expected digests, keep the frozen source file intact, and never hand-edit migrated generations.
- **Knowledge inventory scope:** Configure project-local `knowledge.py` configs with explicit repository IDs, roots, epic paths, and inventory locations. Refreshing a lexical index never implies consumer review or semantic approval of a dependency.

[↑ Back to Top](#table-of-contents)

---

## 3. Optional Hardened Artifact Lifecycle

For manuscripts or high-rigor deliverables requiring cryptographic-style receipt chains across technical, manuscript, and publication gates, SwarmCNS provides an optional hardened lifecycle (`paper_trail.py`). It expects an explicitly initialized ledger rather than auto-importing existing projects.

| Subcommand | Purpose & Key Requirements |
| :--- | :--- |
| `export` | Exports registered artifact metadata (`--epic PATH` required). |
| `commit` | Records a candidate commit requiring the expected previous digest, actor, and reason. |
| `show` | Inspects a registered artifact identity and reports separate technical, manuscript, and publication gates. |
| `validate` | Verifies hash-linked history and committed tip integrity. |
| `recover` | Diagnoses a crashed or incomplete revision without silently adopting or discarding it. |

Workflow status in SwarmCNS never authorizes external publication on its own. When migrating from the older compatibility lifecycle module (`integrations/legacy_lifecycle/`), compare schemas and receiver sets manually, preserve both histories, bind identical source bytes, and review every changed field — no automatic converter exists because identity and approval semantics differ. Default SwarmCNS usage requires neither lifecycle module.

[↑ Back to Top](#table-of-contents)

---

## 4. Hybrid Registry Epics (Deferred Ideas & Structured Notes)

When a project needs a tag-searchable backlog of **deferred ideas** (for example `EPIC_<EEE>_IDE` under `DEFERRED/`) or a **structured notes registry** (`EPIC_<EEE>_NOT`), keep them in a single living **hybrid registry epic** instead of spawning a new epic for every spark.

1. **Maintain one master catalog:** Create a scannable catalog inside the registry epic (starting from `cns_templates/HYBRID_REGISTRY_CATALOG.md`) listing card ID, summary, tags, revisit trigger or topic, **`Promoted / Target`** pointer, and optional spec link — plus a small *Quick-Capture Parking Lot* table for one-line sparks.
2. **Keep per-item cards compact:** Give each substantial idea or note one `_eos/work/<ID>.md` card (`status: deferred`, `stage: D`) with searchable YAML `tags: [...]` and concrete revisit criteria.
3. **Promote or drop without deleting history:** When an idea is approved into an active epic, close the backlog card via native `moved`, update its **`Promoted / Target`** row in the catalog, and run `epic.py checkpoint`. If rejected after analysis, mark it `dropped` with the rationale in `## History` or `DECISIONS.md` and note `Dropped (D-YYYYMMDD-NN)` in the catalog.
4. **Cross-epic resolution:** `find_epic_folder()` resolves `moved_to` targets under `specs/`, `internal/specs/`, and `internal/founder-private/`, and `moved_to_re()` accepts all standard and standing-ledger SwarmCNS card IDs (`S1+`, `X`, `Z`, `D`, `COND`, `PAP`, `CRM`, `IDE`, `WCH`, `NOT`).

```sh
# Promote a deferred idea card cleanly to an active epic without deleting history
python3 eos/epic.py status D-04 moved --moved-to EPIC_002_APP/S1-03 --note "Promoted to active epic" --epic specs/INCOMPLETE/DEFERRED/EPIC_001_IDE
python3 eos/epic.py checkpoint --epic specs/INCOMPLETE/DEFERRED/EPIC_001_IDE
```

[↑ Back to Top](#table-of-contents)

---

## 5. Standing Ledger Epics (CRM, Watchlists, Notes & Chat Timers)

SwarmCNS supports five standing ledger stages — `CRM`, `IDE`, `WCH`, `NOT`, and `PAP` — that pass `epic.py checkpoint` strict validation while staying excluded from engineering `ready` queues and DAG critical paths.

- **CRM & vendor/competitor watchlists:** Use `stage: CRM` (for investors, advisors, partners, vendors, or customers) or `stage: WCH` (for monitored competitors, standards, or tools), starting your master index from `cns_templates/CRM_INDEX.md`.
- **Fast due-date queries:** Use `epic.py ledger` to print due-date-sorted follow-up summaries filtered by tags, entity type, pipeline stage, or due date.
- **Confidential privacy boundary:** Store founder-confidential outreach or personal notes inside a gitignored path (such as `internal/founder-private/CRM/EPIC_001_CRM/`) when collaborating, linking outward to shared technical specs via `related: [...]`.
- **Persistent chat timers (`_eos/AUTOMATIONS.md`):** Conversation-bound recurring schedules do not survive across fresh chat sessions. Record active crons, source chat IDs, baseline cursors, and exact prompts in `_eos/AUTOMATIONS.md` (from `cns_templates/AUTOMATIONS.md`) so a new chat can cleanly cancel old timers and re-register them without duplicates.

### Optional Standing Ledger YAML Fields

| Field | Purpose |
| :--- | :--- |
| `entity_type`, `contact`, `org`, `account` | Identifies the person, organization, or account tracked by a `CRM` or `WCH` card. |
| `pipeline_stage`, `last_touch`, `next_due` | Tracks outreach progression and due-date reminders (`YYYY-MM-DD`). |
| `related`, `external_refs` | Links cross-epic technical cards and external URLs or identifiers. |

```sh
# Query overdue or upcoming follow-ups across a CRM standing ledger
python3 eos/epic.py ledger --epic internal/founder-private/CRM/EPIC_001_CRM --due-before 2026-12-31 --awaiting-only
```

[↑ Back to Top](#table-of-contents)

---

## 6. Visual SwarmCNS Dashboard & Local Human Control Plane

Render a self-contained offline HTML dashboard or serve a live local Dashboard covering every epic, spec, idea backlog, CRM ledger, watchlist, notes folder, and `knowledge.py` inventory in your repository.

```sh
# 1. Build a self-contained static HTML snapshot (default gitignored output: .eos-site/)
python3 eos/epic.py site build --out .eos-site

# 2. Exclude private/local streams (e.g., private CRM) for a collaborator-safe snapshot
python3 eos/epic.py site build --out .eos-site-shared --exclude-private

# 3. Serve a read-only live-refresh Dashboard on loopback (127.0.0.1)
python3 eos/epic.py site serve --port 8765

# 4. Serve with the opt-in Human Control Plane & Agentic Chat enabled
python3 eos/epic.py site serve --port 8765 --writable
```

### How Human Dashboard Edits Reach Running Agents

- **Claimed-card immutability:** Any card with `status: in_progress` or an active `agent:` is highlighted in cyan and locked against mid-flight edits (`HTTP 409 card_claimed_by_agent`). Instead, queue a **Follow-On Task** (`depends_on: [<claimed_id>]`) or post an **Owner Inbox directive**.
- **Priority & Hold controls:** Dragging unclaimed `todo` cards writes `priority:` (lower runs first), and clicking **Hold** sets `hold: true` so `epic.py ready` skips the card until you clear it.
- **Owner Inbox (`_eos/OWNER_INBOX.md`):** Directives, answers, and follow-on notices append atomically to `_eos/OWNER_INBOX.md`. Agents see pending items automatically on `ready`, `brief`, `state`, and `checkpoint`, and acknowledge them once handled:

```sh
# Acknowledge a processed Owner Inbox directive
python3 eos/epic.py inbox ack OI-01 --epic specs/EPIC_001_APP
```

### Guardrailed Agentic Chat & Rolling Phased Memory

- **Works offline for `$0`:** Built-in Dashboard Chat defaults to a deterministic `$0` local mode with zero API keys required.
- **Optional BYO-LLM providers:** Open **Settings** in the Dashboard header to connect **Ollama**, **LM Studio** (with 1-click loopback **Detect Local Models**), **OpenRouter**, **OpenAI**, **Anthropic**, **Google Gemini**, or any OpenAI-compatible endpoint. Global settings persist in `~/.eos/settings.json` and optional per-repo overrides live in gitignored `.eos-chat/settings.json`, storing only environment variable names rather than raw API secrets.
- **Rolling phased history & `[Approve & Apply]`:** Chat turns persist in gitignored `.eos-chat/sessions/phase-NNN.jsonl` and automatically roll into fresh phases with compact `phase-NNN.summary.md` handoff capsules before hitting your token budget (or manually via `+ Phase`), with full-text search across phases. Every proposed card mutation still requires explicit `[Approve & Apply]` confirmation and obeys server-side claimed-card locks.

### Agent Session Auto-Capture & Live Transcript Peek

Claiming a card automatically records `session_tool` and `session_id` from ambient tool environment variables (and accepts optional `--chat-title`). Clicking a claimed card in `site serve` renders tool-specific jump/copy actions and a secret-redacted live transcript tail via `GET /api/transcript?uid=...` (never embedded into static `site build` exports).

| Coding Tool | Captured Env Var | Dashboard Jump / Resume Control |
| :--- | :--- | :--- |
| **Antigravity** | `ANTIGRAVITY_CONVERSATION_ID` | `conversation://` link |
| **Claude Code** | `CLAUDE_SESSION_ID` | `claude --resume` copy action |
| **OpenAI Codex** | `CODEX_SESSION_ID` | `codex resume` copy action |
| **Grok Build (Cursor)** | `CURSOR_SESSION_ID` | `cursor://file/...` link |

### Present-First Focus, `Jump to Now` & Floating SwarmCNS Chat

- **Present-First Auto-Follow:** Overview's **Live Progress Map**, **Epics & Specs**, and **Graphs → Dependency DAG** follow your actively claimed or most recently updated engineering epic by default (`● Active Epic` when agents are working, or `Recent Epic` when idle), while keeping a secondary **`Latest #`** jump button whenever a higher-numbered epic exists. Picking a specific epic manually pauses auto-follow until you click **`● Active Epic`** / **`Recent Epic`** again.
- **Progress Map ordering & `Jump to Now`:** **Subway Map** and **Completion Grid** list active and newest epics at the top (with standing ledgers at the bottom), **Gantt Timeline** places active and recent bars at the top and unscheduled cards at the bottom, and **`Jump to Now`** smoothly scrolls directly to the `Now` hairline or active lane.
- **Floating `SwarmCNS Chat` button:** A persistent **`SwarmCNS Chat`** button sits at the bottom-right corner across every tab for 1-click access to the Assistant drawer and automatically hides whenever a drawer, modal dialog, or toolbar menu is open. Hover its `×` icon (or toggle **Show floating SwarmCNS Chat button** in **Settings**) to hide or restore it anytime.

### Kanban `Recently Added` & Custom Streams

- **`Recently Added` column & clean card pills:** In **By Stream** mode (`All Streams`), a virtual **`Recently Added`** column sits at the far left sorted newest-first across all streams (customizable via **`Columns ▾`**; drag-reprioritizing stays disabled inside the virtual lane so you never confuse cross-stream order with an epic queue). Long card pills truncate cleanly with ellipsis and show their full text on hover.
- **Creating & safely deleting custom streams (`--writable`):** Click **`+ New Stream`** in the Kanban toolbar (or inside **`Columns ▾`**) to scaffold a new shared or private local-only stream ready for **`+ Quick Add`** right away. Built-in default streams and **`Recently Added`** stay **Hide-only** so they cannot be deleted accidentally; custom streams include a **Delete** action that requires explicit confirmation and lets you either **reassign all cards** to another stream or **remove from the Dashboard only** while keeping all Markdown files intact on disk.

### Configuring Custom Streams

Without a `streams:` block, SwarmCNS automatically discovers epics (`_eos/EPIC.md`), ideas, CRM, advisory, marketing, notes, and common watchlists. To pin exact lanes, titles, or custom paths, add `streams:` to `eos/cns_repo_config.yaml` — and place confidential streams in gitignored `eos/cns_local_streams.yaml` (entries there default to `private: true`):

```yaml
streams:
  - id: epics
    title: Build Epics
    kind: epics_dir
    category: epics
    path: internal/specs/INCOMPLETE/IN-PROCESS
  - id: ideas
    title: Ideas Backlog
    kind: epic_stream
    category: ideas
    path: internal/specs/INCOMPLETE/DEFERRED/EPIC_049_IDE
  - id: watchlist
    title: Tech Watchlist
    kind: markdown_table
    category: watchlist
    path: internal/notes/STANDARDS_AND_TECH_WATCHLIST.md
  - id: notes
    title: Notes
    kind: markdown_dir
    category: notes
    path: internal/notes
```

| Stream Kind | Target Format |
| :--- | :--- |
| `epics_dir` | Directory containing multiple `EPIC_*` folders |
| `epic_stream` | Single dedicated epic folder (e.g., Deferred Ideas or CRM) |
| `markdown_table` | Standalone Markdown file containing a structured table |
| `markdown_dir` | Directory of living Markdown notes |
| `knowledge_index` | `knowledge.py` inventory directory containing `CURRENT.json` |

[↑ Back to Top](#table-of-contents)
