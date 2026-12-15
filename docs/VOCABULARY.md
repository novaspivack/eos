# SwarmCNS™ Vocabulary & Primer

SwarmCNS works best when humans and AI agents share a crisp, unambiguous language. This primer defines the core nouns, card types, streams, everyday verbs ("how to talk to your agent in SwarmCNS"), and rigor practices used across SwarmCNS repositories.

## Table of Contents

1. [Core Nouns](#1-core-nouns)
2. [Building Blocks (Lightweight Core vs. Opt-In Power Tools)](#2-building-blocks-lightweight-core-vs-opt-in-power-tools)
3. [Card Types & Extensible Archetypes](#3-card-types--extensible-archetypes)
4. [Card Statuses & Lifecycle](#4-card-statuses--lifecycle)
5. [Streams (Organizing Parallel Tracks)](#5-streams-organizing-parallel-tracks)
6. [Everyday Verbs ("How to Talk to Your Agent in SwarmCNS")](#6-everyday-verbs-how-to-talk-to-your-agent-in-swarmcns)
7. [Core Engineering & Research Practices](#7-core-engineering--research-practices)
8. [Optional `theory` Module Vocabulary](#8-optional-theory-module-vocabulary)

---

## 1. Core Nouns

SwarmCNS separates design documents, live task state, institutional decisions, and ephemeral multi-agent coordination into distinct files so nothing drifts out of sync.

| Term | What It Is | Where It Lives |
| :--- | :--- | :--- |
| **Epic** | A cohesive project initiative, phase, research programme, or standing backlog with its own charter, dependency graph, and append-only decisions. | `<SPECS_ROOT>/EPIC_<EEE>_<XXX>/` (charter in `_cns/EPIC.md`) |
| **Spec** | Detailed design truth—architecture, schemas, APIs, UI flows, edge cases, or a research pre-registration. Specs describe *what* to build or test and **never** hold duplicated status checkboxes. | `<EPIC_DIR>/<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md` and `<EPIC_DIR>/specs/*.md` *(or any existing PRD, RFC, ADR, or plan linked by `spec:`)* |
| **Card** | The atomic unit of live state. One compact Markdown+YAML file owning status, dependencies (`depends_on`), agent claim locks, spec pointers (`spec:`), cited decisions, concise history, and verifiable evidence paths. | `<EPIC_DIR>/_cns/work/<ID>.md` |
| **Stream** | A named collection or lens of cards, epics, notes, or tables displayed as its own lane in the Dashboard (e.g., Engineering Epics, Deferred Ideas, Sales & Marketing, Watchlists, Notes, or Private CRM). | Configured under `streams:` in `cns/cns_repo_config.yaml` *(or gitignored `cns/cns_local_streams.yaml` for private streams)* |
| **Decision** | An append-only architectural, product, or research ruling (`D-YYYYMMDD-NN`). Past decisions are never silently edited—amend them by appending a new decision with `supersedes:`. | `<EPIC_DIR>/_cns/DECISIONS.md` |
| **Evidence** | Verifiable proof artifacts (test outputs, benchmarks, screenshots, derivation sections) bound by file or section hashes so `epic.py stale --strict` catches drift whenever underlying files change. | Paths listed in a card's `evidence:` (and optional hash-bound audit claims) |
| **Owner Inbox** | A non-blocking queue where humans leave directives or priority changes for agents without editing locked, in-flight cards. | `<EPIC_DIR>/_cns/OWNER_INBOX.md` |
| **Swarm** | A tree of agents (coordinator and subagents/workers) running inside a single chat in an app on one device. | Native AI IDE/CLI chat session (e.g., Antigravity `/swarm`, Claude Code, Codex, Grok Build) |
| **Metaswarm** | A swarm of swarms operating across multiple chats, apps/coding tools, and devices (including teammates and cloud container/agent nodes) over shared SwarmCNS cards, atomic locks, and signed Git board refs. | Coordinated via `_cns/work/`, `.cns-board/`, and `refs/eos/users/*` + `refs/eos/control` |
| **Cross-Session Board** | Ephemeral presence registry (`agent`, IDE, `user@host`, card, `owns_paths`) and message board for coordinating concurrent sessions, IDEs, or devices. Stays silent when solo; syncs across devices via orphan Git ref `refs/eos/board`. | Gitignored `.cns-board/` (primary checkout) & `epic.py board` |
| **DAG** | The **Directed Acyclic Graph** of card dependencies (`depends_on`), automatically rendered to show what is ready next, what is blocked, and the critical path. | `<EPIC_DIR>/_cns/generated/DAG.md` & Dashboard Dependency Graph tab |
| **Gate** | A named milestone boundary (for example `P1`, `Beta`, `Release`) that cards belong to and audits verify before moving forward. | Defined in `<EPIC_DIR>/_cns/PLAN.md` and referenced by card `gate:` |

[↑ Back to Top](#table-of-contents)

---

## 2. Building Blocks (Lightweight Core vs. Opt-In Power Tools)

> **Lightweight core by default:** In everyday lightweight mode, **none** of the building blocks below are required. A solo developer or small swarm can run `epic.py new` → `claim` → `verify` → `release` with zero templates, zero personas, zero teams, and zero workflows configured. Opt into each layer only when you want repeatable structure.

| Building Block | What It Is | How It Differs | When to Use |
| :--- | :--- | :--- | :--- |
| **Template** (`28` card templates, `9` mandate templates) | A single reusable pure-YAML card checklist (`epic.py new --template`) or Policy Studio preset (`epic.py mandate templates`). | Creates **one card** (or one governance policy) with `{{variable}}` substitution—no multi-card graph. | Repeat one proven checklist (e.g., `crucible`, `formal-verify`, `human-gate`) consistently. |
| **Blueprint** (`24` loop blueprints: `19` engineering + `5` vertical) | An atomic, conditional multi-card DAG (`epic.py blueprint apply`) that wires multiple cards, `depends_on` edges, and optional `stream_presets` (`--apply-streams`) under a single `epic_lock`. | Scaffolds **one fixed multi-card loop** with `when:` pruning—no nested workflow composition or bounded iteration loop. | Stamp a proven engineering or vertical starter loop (`hardened-epic`, `breakthrough-discovery`, `solo-founder`, `research-desk`) in one command. |
| **Background Swarm Chain** (`epic.py chain`) | A declarative multi-stream / multi-wave execution DAG (`cns chain plan|approve|tick|start|watch|status|cancel|setup`) managed from **one Orchestrator chat** (`mode: background | chats | notify_only`). | Coordinates **separate streams and worktrees across waves** via pure-stdlib `.pidlock` trampolines and `$0` OS sidecar polling (`AbandonProcessGroup` / `KillMode=process`). | Run multi-wave agent work from one cockpit without manual prompt copy-pasting or sidebar clutter. |
| **Follow-On Ledger** (`epic.py followon`) | A durable `0o600` structured ledger (`.cns-board/followons.json`) recording `explicit | implied | bug | decision` items with SHA-256 deduplication and `PRIV-06` visibility. | Captures **machine-readable follow-ons and blocking decisions** shared across Chat, 14-locale Dashboard, Autopilot v2, and MCP so nothing is dropped in prose. | Track implied ripples, discovered bugs, and blocking owner decisions across waves and sessions. |
| **Composable Workflow** (`4` starter workflows + custom YAML) | A pure-YAML orchestrator DAG (`epic.py workflow plan\|apply`, `/cns-flow`) combining objectives, teams, panels, blueprints (`include_workflow:`), and bounded `loop:` blocks (`max_depth <= 6`, `<= 40` cards, `max_iterations <= 10`, `epic.py loop evaluate`). | **Composes** blueprints, teams, and bounded refinement loops (`on_stall:`) instead of duplicating steps. | Chain discovery → design → delivery → review across an epic with explicit stall/iteration bounds. |
| **Persona** (`13` specialist personas) | An opt-in role specialization (`epic.py personas catalog\|enable`, `--persona <slug>`) defining scope, read/write boundaries (`allowed_write_paths`), and composable capabilities (`researcher` `research_access`). | Defines **one agent's role and write boundary** rather than a sequence of cards. | Enforce read-only security/backlog audits or specialist lenses (`codebase_mapper`, `scientist`, `technical_writer`, etc.). |
| **Team** (`5` named agent teams) | A reusable named roster (`epic.py teams list\|show\|enable`: `core_delivery`, `product_discovery`, `program_governance`, `research_lab`, `design_studio`) pairing a lead (including first-class `human` / `human:<handle>`), member personas, and a default workflow. | Bundles **who works together** across a workflow or epic instead of enabling personas one by one. | Stand up a coordinated multi-role roster (`--team <slug>`) in one step. |
| **Dialectical Panel** (`epic.py panel`, `/cns-panel`) | A structured `3–10` round moderated panel (`>= 3` members, default `5`) supporting catalog personas, ad-hoc lenses, and **live human participant seats** (`human_role`, `turn_mode`) with preserved Panel Notes and minority dissents. | Runs **multi-round live deliberation** where every question must be answered—unlike a single-pass critique or code-build card. | Resolve high-stakes tradeoffs, simulate user/board/management reviews, or break deadlocks. |
| **Methodology** (`epic.py methodology list\|recommend`) | The `$0` offline discovery and recommendation index across SwarmCNS handbooks, templates, blueprints, workflows, and policy-sandboxed skills. | **Recommends** the right practice or skill for a card or roadblock (`--card`, `--epic`); never executes code. | Surface the best pattern when starting unfamiliar work or hitting `rewind` stalls. |

[↑ Back to Top](#table-of-contents)

---

## 3. Card Types & Extensible Archetypes

SwarmCNS includes built-in **execution stages** (which appear in `epic.py ready` and the dependency DAG) alongside **standing ledger stages** (which track non-execution knowledge, ideas, and outreach). By combining `stage:`, `kind:`, `tags:`, `entity_type:`, and `stream:`, you can model almost any project workflow.

### Built-In Card Types

| Card Type | Stage / Kind | Participates in `ready` & DAG? | Typical Use |
| :--- | :--- | :--- | :--- |
| **Work / Execution Card** | `S1`–`S7` (`kind: task \| chore \| spike`) | **Yes** | Implementing features, migrations, experiments, refactors, investigations, or research rounds. |
| **Bug Card** | `BUG` (`kind: bug`, `severity: P0–P3`) | **Yes** | First-class defects (`BUG-NN`) filed via `epic.py bug` or Dashboard `+ Quick Add`. |
| **Deferred Idea Card** | `IDE` (or `D`), `status: deferred` | No *(standing backlog)* | Future features, evaluations, or sparks parked with `tags:` and a concrete revisit trigger. Promoted via `moved`, never deleted. |
| **Note Card** | `NOT` | No *(standing ledger)* | Living engineering notes, design sketches, literature summaries, or reference records linked via `related:`. |
| **CRM / Follow-Up Card** | `CRM` | No *(queried by `epic.py ledger`)* | People, partners, customers, investors, vendors, or scheduled follow-ups using `contact`, `org`, `pipeline_stage`, `last_touch`, and `next_due`. |
| **Watchlist Card** | `WCH` *(or Markdown table)* | No *(standing ledger)* | External companies, competitors, tools, libraries, standards, or upstream repos you want to track and revisit. |
| **Paper / Artifact Card** | `PAP` | No *(standing ledger)* | Manuscripts, publications, or formally bound external artifacts. |

### Unlimited Custom Archetypes

Because `tags:`, `entity_type:`, `related:`, and `external_refs:` are open-ended, teams routinely card far more than software tickets inside the same Git-native system:

- **CRM & Partnerships:** Track investor outreach, design-partner pilots, advisor check-ins, and vendor procurement (`stage: CRM`, `next_due: YYYY-MM-DD`).
- **External Tech & Standards Watchlists:** Monitor competitors, upstream open-source repos, emerging RFCs, or model releases (`stage: WCH`, `tags: [competitor, standard, repo]`).
- **Sales, Marketing & Go-To-Market:** Coordinate launch campaigns, content calendars, partner co-marketing, and case studies (`S1..S7` inside a dedicated `marketing` stream epic).
- **Research Threads & Literature:** Capture reading notes, open questions, dataset leads, experiment ideas, and negative results (`stage: NOT`, `IDE`, or the optional [`theory`](../modules/README.md) module).
- **Follow-Ups & Legal/Ops:** Track security reviews, compliance approvals, and external vendor sign-offs (`status: blocked` with `--awaiting owner`, or `stage: CRM` with `next_due`).

[↑ Back to Top](#table-of-contents)

---

## 4. Card Statuses & Lifecycle

Every card transitions through a small set of explicit statuses so humans and agents always agree on whether work is free, locked, waiting, or retired.

| Status | Meaning |
| :--- | :--- |
| `todo` | Ready or waiting on `depends_on` predecessors. |
| `in_progress` | Actively being executed. When an `agent:` holds it via `epic.py claim`, the card is **locked mid-flight** (`HTTP 409`) so humans cannot overwrite active work. |
| `blocked` | Cannot proceed until a dependency, external input, or owner ruling clears (surface in `STATE.md` and the Dashboard with `--awaiting owner`). |
| `done` | Work completed and verified with recorded `evidence:`. *(Workflow `done` is distinct from release approval or scientific proof.)* |
| `deferred` | Intentionally parked for later with a concrete revisit trigger (used for deferred ideas and future-phase work). |
| `moved` | Closed here with a live forwarding pointer (`moved_to: <TARGET_EPIC>/<TARGET_CARD>`). Used when promoting a deferred idea or relocating a card without losing history. |
| `dropped` | Explicitly declined after review, with the rationale recorded in `## History` or `DECISIONS.md`. |

[↑ Back to Top](#table-of-contents)

---

## 5. Streams (Organizing Parallel Tracks)

A **stream** is a named flow of cards, epics, tables, or notes configured in `cns/cns_repo_config.yaml` (or gitignored `cns/cns_local_streams.yaml` for confidential data). See the [User Guide](USER_GUIDE.md#configuring-custom-streams) for full YAML configuration examples.

- **Active & Completed Epics** (`kind: epics_dir`, `category: epics`): Core engineering or research roadmap.
- **Deferred Ideas Backlog** (`kind: epic_stream`, `category: ideas`): One living backlog of parked ideas with tags and revisit triggers.
- **Sales, Marketing & GTM** (`kind: epic_stream`, `category: marketing`): Launches, campaigns, positioning, and growth work.
- **Strategic Advisory & Partnerships** (`kind: epic_stream`, `category: advisory`): Partner integrations and advisor workstreams.
- **CRM & Outreach** (`kind: epic_stream`, `category: crm`): Contacts, accounts, and due-date follow-ups (kept in `cns_local_streams.yaml` when confidential and automatically omitted by `site build --exclude-private`).
- **Standards, Companies & Tech Watchlist** (`kind: markdown_table` or `epic_stream`, `category: watchlist`): External repos, vendors, competitors, and standards to monitor.
- **Living Notes & Research** (`kind: markdown_dir` or `epic_stream`, `category: notes`): Architecture notes, reading digests, and exploration logs.

[↑ Back to Top](#table-of-contents)

---

## 6. Everyday Verbs ("How to Talk to Your Agent in SwarmCNS")

In day-to-day work, **"card it"** is the core SwarmCNS verb: turn anything important that would otherwise evaporate in chat into a durable `_cns/work/<ID>.md` record.

| Phrase You Say | What the Agent Does |
| :--- | :--- |
| **"Card an epic"** | Initializes `EPIC_<EEE>_<XXX>` via `epic.py init`, sets its charter (`EPIC.md`), links specs, and scaffolds dependency-wired cards. |
| **"Card this spec"** | Breaks an approved spec, PRD, or RFC into compact `_cns/work/<ID>.md` cards pointing to `spec: [...]` with `depends_on:` wired. |
| **"Card this idea"** / **"Defer this"** | Creates a `status: deferred` card (`stage: IDE` or `D`) with searchable `tags:` and a concrete revisit trigger—never left only in chat prose. |
| **"Promote this idea"** | Creates the real card in the target active epic, marks the original idea card `status: moved` with `moved_to`, updates any catalog row, and checkpoints both epics. |
| **"Card a bug"** | Files a first-class bug card (`BUG-NN`) with severity `P0`–`P3`. |
| **"Card a note"** | Creates a `stage: NOT` standing card linking to related epics, cards, or a note file. |
| **"Card a follow-up"** / **"Card this in CRM"** | Creates a `stage: CRM` (or `blocked --awaiting`) card with `contact`, `org`, `next_due`, and `related:` links. |
| **"Card a follow-on"** | Creates a new card with `depends_on: [<claimed_id>]` to queue work right behind an actively locked card without interrupting the running agent. |
| **"Claim / Release"** | Atomically locks a card under POSIX `flock` so concurrent IDEs/agents cannot collide, then releases it when done. |
| **"Brief me on `<ID>`"** | Runs `epic.py brief` to assemble the card, dependencies, cited decisions, and evidence into one clean context packet. |
| **"Hold `<ID>`"** | Sets `hold: true` (or adds a directive to `_cns/OWNER_INBOX.md`) so agents pause before starting that card. |
| **"Checkpoint"** | Runs `epic.py checkpoint` to regenerate derived views (`DAG.md`, `LEDGER.md`, `STATE.md`), pass `validate --strict`, and check cross-epic stale evidence. |
| **"Drop it"** | Marks a card `status: dropped` with a brief rationale (the explicit third outcome alongside *do now* and *card it*—so nothing disappears silently). |

Here is what several of those everyday verbs look like on the command line:

```sh
# 1. File a high-priority bug card
python3 cns/epic.py bug --title "Fix token refresh race" --severity P1 --epic specs/EPIC_001_APP

# 2. Assemble a context brief and atomically claim the card
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py

# 3. Release when done and checkpoint the epic
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

[↑ Back to Top](#table-of-contents)

---

## 7. Core Engineering & Research Practices

SwarmCNS pairs cleanly with structured engineering and research workflows (documented in [instructions/EPIC_DEVELOPMENT_DISCIPLINE.md](../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md) and the [Best Practices Handbook](handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).

| Practice | When to Ask For It | What It Does |
| :--- | :--- | :--- |
| **Pre-Code Adversarial Spec Review** | Before locking a non-trivial epic or spec | Attacks the draft spec for missing edge cases, concurrency races, security gaps, simpler alternatives, and missed integration touchpoints before writing code. |
| **Run a Crucible** | Major architecture, security, pricing, or governance decisions | Spawns 2–4 parallel read-only specialist lenses (Red-Team Security, Unit Economics & Scale, Product/UX & Governance) grounded in live code (`path:line`), runs Round-2 cross-examination, and consolidates a durable spec + phased SwarmCNS roadmap. |
| **Cold-Eye Audit** | Before closing a major milestone gate or release | A fresh-context reviewer walks the repo strictly as a first-time user or engineer from tracked `README.md`, `docs/`, and live UI/CLI to catch onboarding and UX blind spots. |
| **Align Check** | Before closing a major milestone gate or release | Compares implemented code, migrations, config, and tests directly against owning specs, card acceptance criteria, and `DECISIONS.md` to catch silent drift. |
| **Cross-Seam Bug Hunt** | After a major feature wave or before release | Systematically audits subsystem seams (new invariants vs. old readers, auth/RLS role asymmetry, frontend↔backend contracts, cache/lifecycle leaks) and sweeps any defect class repo-wide. |
| **Architectural Hardening & Formal Verification** | Post-wave stabilization or pre-Beta / high-stakes launch | Enforces single-owner CAS state machines and discriminated-union UI reducers, backed by surgical **TLA+** (with failing `*_Buggy*.cfg` race proofs), **Lean 4** (`decide` proofs over auto-exported source tables, `0 sorry`), **Hypothesis / fast-check / proptest** chaos fuzzing, and **AST CI ratchets**. |

[↑ Back to Top](#table-of-contents)

---

## 8. Optional `theory` Module Vocabulary

When a repository enables the optional `theory` module (`--with-module theory`; off by default for code-only repos), SwarmCNS adds **semantic agent memory** for theoretical reasoning ([THEORY_RULES.md](../modules/theory/THEORY_RULES.md) · [Research & Theory Handbook](handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)):

- **Hypothesis (`IDE`, tag `hypothesis`):** An untested conjecture or idea parked with a concrete revisit trigger.
- **Open Question:** Numbered `Q1`, `Q2`, ... inside a card's `## Open questions` section (or `blocked --awaiting owner` when it needs a human ruling).
- **Derivation / Proof & Claim (`claims.yaml`):** An argument written in an evidence Markdown section, owned by a card, and bound by SHA-256 as a **Claim** carrying an explicit verdict (`established`, `conditional`, `open`, `refuted`, or `superseded`).
- **Reasoning Relations:** Five validated graph edges on cards and claims (`supersedes`, `supports`, `derives_from`, `refutes`, and `contradicts`).
- **Refutation / Counterexample:** An `established` (or `conditional`) claim carrying a `refutes` link to the disproved target, flipping that target's verdict to `refuted`.
- **Derived Review Signals:** Computed live on query (`refuted`, `superseded`, `contested`, `undermined`, `stale_premise`) to flag upstream changes without silently propagating verdicts.

[↑ Back to Top](#table-of-contents)
