# EOS Vocabulary & Primer

EOS works best when humans and AI agents share a crisp, unambiguous language. This primer defines the core nouns, card types, streams, everyday verbs ("how to talk to your agent in EOS"), and rigor practices used across EOS repositories.

## Table of Contents

1. [Core Nouns](#1-core-nouns)
2. [Card Types & Extensible Archetypes](#2-card-types--extensible-archetypes)
3. [Card Statuses & Lifecycle](#3-card-statuses--lifecycle)
4. [Streams (Organizing Parallel Tracks)](#4-streams-organizing-parallel-tracks)
5. [Everyday Verbs ("How to Talk to Your Agent in EOS")](#5-everyday-verbs-how-to-talk-to-your-agent-in-eos)
6. [Core Engineering & Research Practices](#6-core-engineering--research-practices)
7. [Optional `theory` Module Vocabulary](#7-optional-theory-module-vocabulary)

---

## 1. Core Nouns

EOS separates design documents, live task state, institutional decisions, and ephemeral multi-agent coordination into distinct files so nothing drifts out of sync.

| Term | What It Is | Where It Lives |
| :--- | :--- | :--- |
| **Epic** | A cohesive project initiative, phase, research programme, or standing backlog with its own charter, dependency graph, and append-only decisions. | `<SPECS_ROOT>/EPIC_<EEE>_<XXX>/` (charter in `_eos/EPIC.md`) |
| **Spec** | Detailed design truth—architecture, schemas, APIs, UI flows, edge cases, or a research pre-registration. Specs describe *what* to build or test and **never** hold duplicated status checkboxes. | `<EPIC_DIR>/<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md` and `<EPIC_DIR>/specs/*.md` *(or any existing PRD, RFC, ADR, or plan linked by `spec:`)* |
| **Card** | The atomic unit of live state. One compact Markdown+YAML file owning status, dependencies (`depends_on`), agent claim locks, spec pointers (`spec:`), cited decisions, concise history, and verifiable evidence paths. | `<EPIC_DIR>/_eos/work/<ID>.md` |
| **Stream** | A named collection or lens of cards, epics, notes, or tables displayed as its own lane in the Dashboard (e.g., Engineering Epics, Deferred Ideas, Sales & Marketing, Watchlists, Notes, or Private CRM). | Configured under `streams:` in `eos/eos_repo_config.yaml` *(or gitignored `eos/eos_local_streams.yaml` for private streams)* |
| **Decision** | An append-only architectural, product, or research ruling (`D-YYYYMMDD-NN`). Past decisions are never silently edited—amend them by appending a new decision with `supersedes:`. | `<EPIC_DIR>/_eos/DECISIONS.md` |
| **Evidence** | Verifiable proof artifacts (test outputs, benchmarks, screenshots, derivation sections) bound by file or section hashes so `epic.py stale --strict` catches drift whenever underlying files change. | Paths listed in a card's `evidence:` (and optional hash-bound audit claims) |
| **Owner Inbox** | A non-blocking queue where humans leave directives or priority changes for agents without editing locked, in-flight cards. | `<EPIC_DIR>/_eos/OWNER_INBOX.md` |
| **Swarm** | A tree of agents (coordinator and subagents/workers) running inside a single chat in an app on one device. | Native AI IDE/CLI chat session (e.g., Antigravity `/swarm`, Claude Code, Codex, Grok Build) |
| **Metaswarm** | A swarm of swarms operating across multiple chats, apps/coding tools, and devices (including teammates and cloud container/agent nodes) over shared EOS cards, atomic locks, and signed Git board refs. | Coordinated via `_eos/work/`, `.eos-board/`, and `refs/eos/users/*` + `refs/eos/control` |
| **Cross-Session Board** | Ephemeral presence registry (`agent`, IDE, `user@host`, card, `owns_paths`) and message board for coordinating concurrent sessions, IDEs, or devices. Stays silent when solo; syncs across devices via orphan Git ref `refs/eos/board`. | Gitignored `.eos-board/` (primary checkout) & `epic.py board` |
| **DAG** | The **Directed Acyclic Graph** of card dependencies (`depends_on`), automatically rendered to show what is ready next, what is blocked, and the critical path. | `<EPIC_DIR>/_eos/generated/DAG.md` & Dashboard Dependency Graph tab |
| **Gate** | A named milestone boundary (for example `P1`, `Beta`, `Release`) that cards belong to and audits verify before moving forward. | Defined in `<EPIC_DIR>/_eos/PLAN.md` and referenced by card `gate:` |

[↑ Back to Top](#table-of-contents)

---

## 2. Card Types & Extensible Archetypes

EOS includes built-in **execution stages** (which appear in `epic.py ready` and the dependency DAG) alongside **standing ledger stages** (which track non-execution knowledge, ideas, and outreach). By combining `stage:`, `kind:`, `tags:`, `entity_type:`, and `stream:`, you can model almost any project workflow.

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

## 3. Card Statuses & Lifecycle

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

## 4. Streams (Organizing Parallel Tracks)

A **stream** is a named flow of cards, epics, tables, or notes configured in `eos/eos_repo_config.yaml` (or gitignored `eos/eos_local_streams.yaml` for confidential data). See the [User Guide](USER_GUIDE.md#configuring-custom-streams) for full YAML configuration examples.

- **Active & Completed Epics** (`kind: epics_dir`, `category: epics`): Core engineering or research roadmap.
- **Deferred Ideas Backlog** (`kind: epic_stream`, `category: ideas`): One living backlog of parked ideas with tags and revisit triggers.
- **Sales, Marketing & GTM** (`kind: epic_stream`, `category: marketing`): Launches, campaigns, positioning, and growth work.
- **Strategic Advisory & Partnerships** (`kind: epic_stream`, `category: advisory`): Partner integrations and advisor workstreams.
- **CRM & Outreach** (`kind: epic_stream`, `category: crm`): Contacts, accounts, and due-date follow-ups (kept in `eos_local_streams.yaml` when confidential and automatically omitted by `site build --exclude-private`).
- **Standards, Companies & Tech Watchlist** (`kind: markdown_table` or `epic_stream`, `category: watchlist`): External repos, vendors, competitors, and standards to monitor.
- **Living Notes & Research** (`kind: markdown_dir` or `epic_stream`, `category: notes`): Architecture notes, reading digests, and exploration logs.

[↑ Back to Top](#table-of-contents)

---

## 5. Everyday Verbs ("How to Talk to Your Agent in EOS")

In day-to-day work, **"card it"** is the core EOS verb: turn anything important that would otherwise evaporate in chat into a durable `_eos/work/<ID>.md` record.

| Phrase You Say | What the Agent Does |
| :--- | :--- |
| **"Card an epic"** | Initializes `EPIC_<EEE>_<XXX>` via `epic.py init`, sets its charter (`EPIC.md`), links specs, and scaffolds dependency-wired cards. |
| **"Card this spec"** | Breaks an approved spec, PRD, or RFC into compact `_eos/work/<ID>.md` cards pointing to `spec: [...]` with `depends_on:` wired. |
| **"Card this idea"** / **"Defer this"** | Creates a `status: deferred` card (`stage: IDE` or `D`) with searchable `tags:` and a concrete revisit trigger—never left only in chat prose. |
| **"Promote this idea"** | Creates the real card in the target active epic, marks the original idea card `status: moved` with `moved_to`, updates any catalog row, and checkpoints both epics. |
| **"Card a bug"** | Files a first-class bug card (`BUG-NN`) with severity `P0`–`P3`. |
| **"Card a note"** | Creates a `stage: NOT` standing card linking to related epics, cards, or a note file. |
| **"Card a follow-up"** / **"Card this in CRM"** | Creates a `stage: CRM` (or `blocked --awaiting`) card with `contact`, `org`, `next_due`, and `related:` links. |
| **"Card a follow-on"** | Creates a new card with `depends_on: [<claimed_id>]` to queue work right behind an actively locked card without interrupting the running agent. |
| **"Claim / Release"** | Atomically locks a card under POSIX `flock` so concurrent IDEs/agents cannot collide, then releases it when done. |
| **"Brief me on `<ID>`"** | Runs `epic.py brief` to assemble the card, dependencies, cited decisions, and evidence into one clean context packet. |
| **"Hold `<ID>`"** | Sets `hold: true` (or adds a directive to `_eos/OWNER_INBOX.md`) so agents pause before starting that card. |
| **"Checkpoint"** | Runs `epic.py checkpoint` to regenerate derived views (`DAG.md`, `LEDGER.md`, `STATE.md`), pass `validate --strict`, and check cross-epic stale evidence. |
| **"Drop it"** | Marks a card `status: dropped` with a brief rationale (the explicit third outcome alongside *do now* and *card it*—so nothing disappears silently). |

Here is what several of those everyday verbs look like on the command line:

```sh
# 1. File a high-priority bug card
python3 eos/epic.py bug --title "Fix token refresh race" --severity P1 --epic specs/EPIC_001_APP

# 2. Assemble a context brief and atomically claim the card
python3 eos/epic.py brief S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py

# 3. Release when done and checkpoint the epic
python3 eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 eos/epic.py checkpoint --epic specs/EPIC_001_APP
```

[↑ Back to Top](#table-of-contents)

---

## 6. Core Engineering & Research Practices

EOS pairs cleanly with structured engineering and research workflows (documented in [instructions/EPIC_DEVELOPMENT_DISCIPLINE.md](../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md) and the [Best Practices Handbook](handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)).

| Practice | When to Ask For It | What It Does |
| :--- | :--- | :--- |
| **Pre-Code Adversarial Spec Review** | Before locking a non-trivial epic or spec | Attacks the draft spec for missing edge cases, concurrency races, security gaps, simpler alternatives, and missed integration touchpoints before writing code. |
| **Run a Crucible** | Major architecture, security, pricing, or governance decisions | Spawns 2–4 parallel read-only specialist lenses (Red-Team Security, Unit Economics & Scale, Product/UX & Governance) grounded in live code (`path:line`), runs Round-2 cross-examination, and consolidates a durable spec + phased EOS roadmap. |
| **Cold-Eye Audit** | Before closing a major milestone gate or release | A fresh-context reviewer walks the repo strictly as a first-time user or engineer from tracked `README.md`, `docs/`, and live UI/CLI to catch onboarding and UX blind spots. |
| **Align Check** | Before closing a major milestone gate or release | Compares implemented code, migrations, config, and tests directly against owning specs, card acceptance criteria, and `DECISIONS.md` to catch silent drift. |
| **Cross-Seam Bug Hunt** | After a major feature wave or before release | Systematically audits subsystem seams (new invariants vs. old readers, auth/RLS role asymmetry, frontend↔backend contracts, cache/lifecycle leaks) and sweeps any defect class repo-wide. |
| **Architectural Hardening & Formal Verification** | Post-wave stabilization or pre-Beta / high-stakes launch | Enforces single-owner CAS state machines and discriminated-union UI reducers, backed by surgical **TLA+** (with failing `*_Buggy*.cfg` race proofs), **Lean 4** (`decide` proofs over auto-exported source tables, `0 sorry`), **Hypothesis / fast-check / proptest** chaos fuzzing, and **AST CI ratchets**. |

[↑ Back to Top](#table-of-contents)

---

## 7. Optional `theory` Module Vocabulary

When a repository enables the optional `theory` module (`--with-module theory`; off by default for code-only repos), EOS adds **semantic agent memory** for theoretical reasoning ([THEORY_RULES.md](../modules/theory/THEORY_RULES.md) · [Research & Theory Handbook](handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)):

- **Hypothesis (`IDE`, tag `hypothesis`):** An untested conjecture or idea parked with a concrete revisit trigger.
- **Open Question:** Numbered `Q1`, `Q2`, ... inside a card's `## Open questions` section (or `blocked --awaiting owner` when it needs a human ruling).
- **Derivation / Proof & Claim (`claims.yaml`):** An argument written in an evidence Markdown section, owned by a card, and bound by SHA-256 as a **Claim** carrying an explicit verdict (`established`, `conditional`, `open`, `refuted`, or `superseded`).
- **Reasoning Relations:** Five validated graph edges on cards and claims (`supersedes`, `supports`, `derives_from`, `refutes`, and `contradicts`).
- **Refutation / Counterexample:** An `established` (or `conditional`) claim carrying a `refutes` link to the disproved target, flipping that target's verdict to `refuted`.
- **Derived Review Signals:** Computed live on query (`refuted`, `superseded`, `contested`, `undermined`, `stale_premise`) to flag upstream changes without silently propagating verdicts.

[↑ Back to Top](#table-of-contents)
