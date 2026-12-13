# SwarmCNS™ Best Practices: Epics, Specs, Crucibles & End-to-End Delivery

Running AI coding agents without shared structure leads to familiar failures: chat history compacts and drops requirements, two agents edit the same files, plans duplicate status checkboxes that go stale, and bugs get deferred silently in prose. This handbook gives solo engineers, team leads, and swarm coordinators a repeatable end-to-end delivery playbook grounded in [`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md), [`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md), and [Vocabulary](../VOCABULARY.md).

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

SwarmCNS Engineering Best Practices is a Git-native delivery discipline that structures multi-step software work into clean design specs, atomic work cards, pre-code adversarial reviews, disjoint parallel waves, and verifiable release gates.

### What Problem It Solves

Long agent sessions routinely lose requirements to chat compaction, collide when two chats edit the same source files, drift when Markdown checklists are copied in three places, and drop follow-on fixes inside chat replies. Separating *what to build* from *who owns what right now* keeps every session small, deterministic, and recoverable across restarts.

### Who It Is For

- **Solo engineers** running multi-step features across multiple sessions without losing context or forgetting edge-case fixes.
- **Swarm coordinators** dispatching parallel subagents or multi-IDE Metaswarms across disjoint file scopes or linked Git worktrees.
- **Tech leads and reviewers** enforcing pre-code design Crucibles, SHA-256 verification receipts, and strict pre-release quality gates.

### Key Mental Model & Core Terms

SwarmCNS separates project knowledge into three distinct layers so neither humans nor agents hunt through chat transcripts for what is real:

- **Design truth (`specs/`):** *What* to build—architecture, schemas, APIs, UI flows, and edge cases, with zero live status checkboxes or assignees.
- **Execution truth (`_eos/work/` and `_eos/DECISIONS.md`):** *Who* owns what now, `todo` / `in_progress` / `blocked` / `done` status, `depends_on` edges, append-only rulings (`D-YYYYMMDD-NN`), and hash-bound `evidence:` files.
- **Adopted documentation (`docs/`):** *Finished, verified truth* for users and engineers—never unbuilt plans or scratch notes.

Before writing code on any high-stakes change, coordinators run an **Adversarial Crucible** (parallel read-only specialist reviews) and slice implementation into non-overlapping **dependency waves**, ending every turn with a **Zero Dropped Balls** audit and clean disk checkpoints instead of lossy chat compaction.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **New Multi-Card Feature Epic** | Starting a cohesive initiative across backend, CLI, UI, and tests | Clean `EPIC_<EEE>_<XXX>` directory with `MASTER_ORCHESTRATION.md`, compact `_eos/work/` cards, and zero duplicated progress tables. |
| **High-Stakes Architecture or Security Change** | Designing auth, billing, concurrency, or policy boundaries | 2-round **Adversarial Crucible** (`S1-00`) uncovers security, scale, and UX flaws on paper before `S2-*` code cards become ready. |
| **Parallel Multi-Agent or Multi-IDE Swarm** | 2–6 agents implementing modules concurrently | Crisp `owns_paths:` locks and `git worktree` isolation prevent file clobbering while waves converge cleanly at integration gates. |
| **Private-Repo High-Velocity Swarm** | Swarm pushing frequent branch/wave commits to metered CI | `concurrency` cancellation, `paths-ignore` on doc/spec commits, and `ubuntu-latest` runners keep CI fast and inexpensive. |
| **Major Milestone or Release Gate** | Preparing `P1`, `Beta`, or `Release` sign-off | 6-check gate combines formal verification, Cross-Seam Bug Hunts, Zero-Mock Stranger E2E, Cold-Eye & Align audits, and `stale --strict`. |
| **Multi-Day or Overnight Roadmap** | Work spans phase transitions or 2–3+ fresh chats | Clean `checkpoint` + `CNS_HOME.md` handoffs and Sentinel chains replace lossy mid-task chat compaction. |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose your team is hardening configuration parsing, CLI validation, and Dashboard settings across an existing repository (`EPIC_001_CFG`):

1. **Scope and initialize the epic:** The coordinator runs `epic.py init` to create `specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG/` with `001_000_CFG_MASTER_ORCHESTRATION.md` and two child specs (`001_001_CFG_API_SCHEMA.md` and `001_002_CFG_UI_FLOW.md`). No status checkboxes live inside any spec file.
2. **Lock the design with a Crucible (`S1-00`):** Before coding begins, three read-only lenses inspect the specs against live code (`path:line` citations), catching a path-traversal edge case in config includes and a missing CSRF gate in Dashboard settings. Round-2 cross-examination resolves both, records `D-20261201-01` in `_eos/DECISIONS.md`, and releases `S1-00`.
3. **Execute Wave 2 in parallel with crisp `owns_paths:`:** Once `S1-00` finishes, `epic.py ready` surfaces `S2-01` (`src/config.py`, `tests/test_config.py`) and `S2-02` (`src/ui/settings.js`, `tests/test_settings_ui.py`). Two workers claim disjoint paths, run `epic.py verify` to attach real exit-code and stdout/stderr command receipts under `_eos/evidence/`, and transition cards to `done` (pinning SHA-256 `evidence_hashes:`).
4. **Apply Zero Dropped Balls at turn end:** A worker notices an unrelated legacy caller missing strict schema mode. Rather than mentioning it only in chat prose, the coordinator opens `BUG-01` via `epic.py bug` wired before the integration gate, runs `epic.py checkpoint`, and passes `validate --strict`.
5. **Pass Milestone Gates and hand off cleanly:** At Gate close, the coordinator passes the 4-layer formal verification checks, runs a Zero-Mock Stranger E2E CLI check, executes a fresh-context Cold-Eye and Align audit, verifies `epic.py stale --strict`, and updates `CNS_HOME.md` and `_eos/STATE.md` for the next phase—leaving zero stale locks or dropped follow-ons.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Initialize the Epic and Separate Design from Execution

Scaffold the epic charter under `specs/INCOMPLETE/IN-PROCESS/` and create dependency-wired cards pointing `spec:` at your design specs:

```sh
# 1. Initialize the epic charter and _eos/ skeleton
python3 eos/epic.py init --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG \
  --id EPIC_001_CFG \
  --title "Configuration & Schema Hardening" \
  --scope "Unify config parsing, validation, and Dashboard settings."

# 2. Create dependency-wired cards pointing spec: at your design specs
python3 eos/epic.py new S1-01 \
  --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG \
  --title "Implement unified config validator" \
  --stage S1 \
  --kind task \
  --spec "001_001_CFG_API_SCHEMA.md §2" \
  --owns-paths src/config.py tests/test_config.py \
  --evidence tests/test_config.py
```

Record initial architectural rulings in `_eos/DECISIONS.md` using sequential `D-YYYYMMDD-NN` IDs so downstream agents inherit them automatically.

### Step 2: Run an Adversarial Crucible Before Locking Designs

For any non-trivial epic, run a pre-code adversarial spec review—and for major architecture, security, pricing, or governance designs, copy the [Ready-to-Use Crucible Review Card Template](#adversarial-crucible-methodology--review-card-template) into `<EPIC_DIR>/_eos/work/S1-00.md` and wire `S2-*` cards with `depends_on: [S1-00]`.

### Step 3: Claim Disjoint Paths and Launch Parallel Waves

Before dispatching workers or linked worktrees, check board health, clear pending Owner Inbox items, and claim exact file paths:

```sh
# 1. Confirm no active Metaswarm Pause or conflict_held alert exists
python3 eos/epic.py board status

# 2. Inspect pending _eos/OWNER_INBOX.md directives and ready cards
python3 eos/epic.py ready --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG

# 3. Acknowledge handled Owner Inbox entries before proceeding
python3 eos/epic.py inbox ack <ENTRY_ID> --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG
```

If an agent discovers an extra file mid-flight, expand its claim atomically *before* editing that file:

```sh
# Expand an active claim's owns_paths before editing a newly discovered file
python3 eos/epic.py claim <CARD_ID> --agent <self> --epic <EPIC_DIR> --owns-paths <new_file>
```

### Step 4: Verify Evidence, Run Turn-End Audits & Close Milestone Gates

Attach real command receipts with `epic.py verify`, promote any deferred backlog items cleanly without deleting history, checkpoint state, and validate strictly before ending any turn or closing a gate:

```sh
# 1. Capture a real command receipt (Git HEAD, exit code, stdout/stderr) under <epic>/evidence/
python3 eos/epic.py verify S1-01 --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG -- pytest -q tests/test_config.py

# 2. Promote a deferred backlog idea cleanly without deleting history
python3 eos/epic.py status <IDEA_ID> moved --moved-to <TARGET_EPIC>/<TARGET_CARD> --epic <BACKLOG_EPIC_DIR> --note "Promoted to active epic"

# 3. Verify hash-bound evidence across all epics and strict integrity on the owning epic
python3 eos/epic.py stale --strict
python3 eos/epic.py checkpoint --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG
python3 eos/epic.py validate --strict --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG
```

### Step 5: Hand Off Cleanly Between Phases or Sequential Sentinels

At major phase boundaries (or before starting a fresh session instead of compacting a heavy chat), flush state to disk and rehydrate cleanly in the new session:

```sh
# 1. In the finishing session: persist narrative + generated DAG/LEDGER state
python3 eos/epic.py checkpoint --epic <EPIC_DIR>

# 2. In the fresh session: confirm no Pause/conflict alert, then generate a self-contained brief
python3 eos/epic.py board status
python3 eos/epic.py brief <CARD_ID> --epic <EPIC_DIR>
```

For multi-wave roadmaps across 2–3+ fresh chats, seal and verify **Swarm Chaining Sentinels**:

```sh
# Upstream chat: seal a green handoff Sentinel after pushing verified commits
python3 eos/epic.py sentinel set <slug> --status READY --ci-green --hwm <COMMIT_SHA>

# Downstream chat: verify the Sentinel and green CI before starting
python3 eos/epic.py sentinel check <slug> --require-ci --verify-head
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Core Principle: Execution Truth vs. Design Truth

**What it is:** SwarmCNS separates project knowledge into three distinct layers—design specifications, live execution state, and finished user documentation—so neither humans nor agents have to hunt through chat transcripts for what is real.

**Why it helps:** Keeping live status out of spec prose keeps work cards compact (a few dozen lines instead of 500-line monoliths) and lets a brand-new agent session rehydrate an entire epic in seconds without context rot.

| Truth Type | Where It Lives | What Belongs Here | What Never Belongs Here |
| :--- | :--- | :--- | :--- |
| **Design truth** | `specs/` (or existing PRDs, RFCs, ADRs) | *What* to build—architecture, schemas, APIs, UI flows, and edge cases | Live status checkboxes, assignee names, or progress tables |
| **Execution truth** | `_eos/work/<ID>.md` and `_eos/DECISIONS.md` | *Who* owns what now, `todo` / `in_progress` / `blocked` / `done` state, `depends_on` edges, append-only rulings (`D-YYYYMMDD-NN`), and hash-bound `evidence:` | Long architectural prose copied from specs |
| **Adopted docs** | `docs/` and `docs/000_INDEX.md` | *Finished, verified truth* for users and engineers—architecture, FAQs, guides, and verification records | Unbuilt plans, scratch work notes, or draft experiments |

*(Already have PRDs, RFCs, or a `ROADMAP.md` in an active repo? See the [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md).)*

### Epic Structure, Naming & Sizing Rules

Every substantial initiative in SwarmCNS gets a numbered epic folder under `specs/INCOMPLETE/IN-PROCESS/` containing clean design specs alongside a compact `_eos/` state directory:

```text
docs/                                          # Adopted, finished documentation ONLY
└── 000_INDEX.md                               # Master doc index + 000.* governing rules

specs/                                         # Active, deferred, and completed work
├── CNS_HOME.md                                # Short repo-wide entrypoint
├── INCOMPLETE/
│   ├── IN-PROCESS/
│   │   └── EPIC_001_CFG/                      # Numbered active epic
│   │       ├── 001_000_CFG_MASTER_ORCHESTRATION.md
│   │       ├── specs/
│   │       │   ├── 001_001_CFG_API_SCHEMA.md
│   │       │   └── 001_002_CFG_UI_FLOW.md
│   │       └── _eos/
│   │           ├── EPIC.md                    # Charter, scope & acceptance boundaries
│   │           ├── DECISIONS.md               # Append-only rulings (D-YYYYMMDD-NN)
│   │           ├── PLAN.md                    # Stages, gates & milestones
│   │           ├── OWNER_INBOX.md             # Non-blocking human directives
│   │           ├── STATE.md                   # Live orchestrator handoff
│   │           ├── generated/                 # Auto-rendered DAG.md & LEDGER.md
│   │           └── work/
│   │               ├── S1-01.md
│   │               └── S1-02.md
│   └── DEFERRED/
│       └── EPIC_099_IDE/                      # Standing Deferred Ideas Backlog
└── COMPLETE/
    └── EPIC_000_EOS/                          # Archived completed epics
```

| Artifact or Option | Pattern / Rule | Purpose and Sizing Guidance |
| :--- | :--- | :--- |
| **Epic folder** | `EPIC_<EEE>_<XXX>` (e.g., `EPIC_001_CFG`) | Uses a 3-digit sequential number plus a unique 3-character uppercase alphanumeric suffix; enforced via `epic_id.pattern` in `eos/cns_repo_config.yaml`. |
| **Master Orchestration** | `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md` | Lives at the epic root; summarizes the goal, cross-surface integration map (API, UI, CLI/MCP, DB, tests, docs), child spec catalog, and milestone gates. |
| **Child specs** | `<EEE>_<NNN>_<XXX>_<ALL_CAPS_NAME>.md` | Live in `<EPIC_DIR>/specs/`; encoding both the epic number and 3-character suffix prevents filename collisions across 50+ epics. |
| **Small vs. full epics** | Pass `--light` to `epic.py init` for small initiatives | `--light` scaffolds only `EPIC.md`, `DECISIONS.md`, `STATE.md`, and `work/`; omit `--light` for multi-wave epics needing `PLAN.md`, `LOG/`, and `generated/DAG.md`. |
| **Anti-bloat ceiling** | Split or archive `done` cards early | Keep epics below the `validate` warning thresholds of `500` cards or `400` decisions. |

### Crisp Owned Paths & Checkable Acceptance Criteria

Two card fields determine whether parallel agents glide past each other or collide constantly: **`owns_paths:`** (which files a card may edit) and **`## Acceptance`** (what "done" must prove).

#### Crisp Owned-Paths Guidelines

- **Be specific, not greedy:** Declare the exact files or narrow subdirectories the card modifies (for example, `src/billing/ledger.py` and `tests/test_billing_ledger.py`), never broad catch-alls like `.` or `src/` (non-leaders cannot even reserve `.`, `*`, or `**` on the board).
- **Shared-tree hard refusal:** On a shared working tree, `epic.py claim` hard-refuses (`CardClaimedError`) any overlapping `owns_paths:` across the current epic, active cross-epic cards, and active `.eos-board/` path reservations.
- **Worktree overlap warnings vs. strict mode:** Across separate `git worktree`s, overlaps emit a warning by default so parallel work merges cleanly via Git—or hard-refuse when `strict_path_locks: true` is set in `eos/cns_repo_config.yaml` (or `--strict-paths` is passed).
- **Expand dynamically before editing:** If an agent discovers an extra file mid-flight, it must expand its claim atomically *before* touching that file via `epic.py claim <CARD_ID> --agent <self> --epic <EPIC_DIR> --owns-paths <new_file>`.

#### Checkable `## Acceptance` Guidelines

Weak acceptance criteria produce weak verification. Replace vague prose with **verifiable commands and observable outcomes**:

| Weak (Avoid) | Crisp and Checkable (Use This) |
| :--- | :--- |
| "Config validation works properly." | "`pytest -q tests/test_config.py` passes (including negative tests for missing keys and invalid types); malformed YAML raises `SwarmCNSConfigError`." |
| "Dashboard UI looks good." | "`epic.py site build` renders zero console errors; live `1440x900` screenshot inspected with no clipped controls or horizontal overflow." |
| "Update docs when done." | "`docs/USER_GUIDE.md` and `README.md` document the new `--strict` flag; `python3 scripts/check_cns_invariants.py` exits `0`." |

Always list the exact test, doc, or artifact paths in the card's `evidence:` YAML array — or run `epic.py verify <ID> --epic <DIR> -- <CMD...>` to capture a real command receipt log (`Git HEAD`, real exit code, stdout/stderr) under `<epic>/evidence/` and attach it automatically. When the card transitions to `done`, SwarmCNS records each local evidence file or directory's SHA-256 digest in `evidence_hashes:` so `epic.py stale --strict` catches both deletions and later content edits, and re-running `status <ID> done` preserves existing pinned hashes instead of silently renewing them (explicit `--rehash-evidence` or `stale --backfill --rehash` is logged audibly in `## History`; use `epic.py snapshot` to pin external API/DB/model outputs as hash-tracked repo artifacts).

### Adversarial Crucible Methodology & Review Card Template

A **Crucible** is a structured, read-only adversarial review run *before* writing code so architectural flaws, security gaps, and scale bottlenecks are caught on paper rather than mid-implementation.

**When to run each level** (see [`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)):

1. **Standard Pre-Code Adversarial Spec Review (every non-trivial epic):** Before locking `MASTER_ORCHESTRATION.md` and child specs, run at least one dedicated adversarial pass hunting for missing edge cases, concurrency races, security gaps, simpler designs, and missed cross-surface touchpoints.
2. **Full Crucible Methodology (major architecture, security, pricing, or governance decisions):** Skip on routine edits; run a structured 2-round multi-lens review:
   - **Round 1 — Parallel Read-Only Specialist Lenses:** Spawn 2–4 independent read-only reviewers grounded in live code and metrics (`path:line` citations):
     1. **Red-Team Security:** Strictly defensive static analysis, authorization boundaries, untrusted input fencing, and DoS/path-traversal checks.
     2. **Unit Economics & Scale:** Cost per request/user, lock contention, N+1 queries, and memory/payload bounds.
     3. **Product, UX & Governance:** User mental model, failure/recovery UX, progressive disclosure, and compliance/safety boundaries.
   - **Round 2 — Cross-Examination:** Feed Round-1 findings across all lenses to resolve contradictions (for example, where a security gate hurts solo UX), kill wishful assumptions, and catch hidden code landmines.
   - **Consolidate & Card:** Lock the updated Master Orchestration and child specs, append binding rulings to `_eos/DECISIONS.md`, create dependency-wired SwarmCNS cards, and surface only genuine tradeoffs under `## Decisions for you`.

#### Ready-to-Use Crucible Review Card Template

Copy this template into `<EPIC_DIR>/_eos/work/S1-00.md` and wire implementation cards (`S2-*`) with `depends_on: [S1-00]` so no code starts until Round 1 and Round 2 complete:

```markdown
---
id: S1-00
title: "Adversarial Crucible review of <EPIC_NAME> design"
stage: S1
lane: architecture
gate: DesignLock
status: todo
kind: spike
owner: null
depends_on: []
decisions: []
spec:
  - "<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md"
owns_paths:
  - "<EPIC_DIR>/<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md"
  - "<EPIC_DIR>/specs/"
evidence:
  - "<EPIC_DIR>/_eos/DECISIONS.md"
tags:
  - crucible
  - spec-review
  - security
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
---

# S1-00 — Adversarial Crucible review of <EPIC_NAME> design

## Scope

Run a 2-round, read-only Adversarial Crucible before locking `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md` and child specs for implementation:

- **Round 1 (Parallel Read-Only Lenses, grounded in live `path:line` citations):**
  - *Lens A — Red-Team Security:* Threat model, path containment, privilege boundaries, untrusted-input fencing, DoS bounds, failure modes.
  - *Lens B — Unit Economics & Scale:* Lock hold times, query/scan complexity, payload sizes, token/compute budgets, horizontal bottlenecks.
  - *Lens C — Product, UX & Governance:* First-time user mental model, error messages, reversible defaults, human override paths.
- **Round 2 (Cross-Examination):** Reconcile conflicting recommendations across Lenses A–C, eliminate unsupported assumptions, and resolve hidden integration ripples across API, CLI/MCP, UI, migrations, and docs.
- **Consolidation:** Patch specs with fixes, log binding architectural choices as `D-YYYYMMDD-NN` in `_eos/DECISIONS.md`, and surface any unresolved owner tradeoffs under `## Decisions for you`.

## Acceptance

- All three Round-1 specialist reports cite real `path:line` evidence (zero unverified claims).
- Round-2 cross-examination resolves or explicitly documents every P0/P1 conflict.
- Owning specs updated *before* `S2-*` implementation cards become `ready`.
- Open tradeoffs approved by `<APPROVAL_AUTHORITY>` and recorded in `_eos/DECISIONS.md`.

## Key facts

- Reviewers operate strictly read-only on codebase; only the coordinator consolidates spec edits and `_eos/DECISIONS.md`.

## History

## Remaining

- Execute Round 1 lenses, synthesize Round 2, update specs, and checkpoint epic.
```

### Dependency Waves, Swarm Execution & CI Cost Optimization

Dependency waves group non-overlapping cards into parallel stages driven automatically by each card's `depends_on:` graph (`epic.py ready` and `_eos/generated/DAG.md`), letting agents inside a single swarm—or across separate IDEs in a [Local Metaswarm](LOCAL_METASWARM_HANDBOOK.md)—work concurrently on disjoint paths and converge cleanly at integration gates:

```text
Wave 1 (Design & Contracts)    Wave 2 (Disjoint Implementation)      Wave 3 (Integration & Gates)
[S1-00 Crucible] ------------> [S2-01 Backend Core] (src/core/)  ---+
                           +-> [S2-02 CLI / MCP]    (src/cli/)   ---+--> [S4-01 Integration E2E]
                           +-> [S2-03 Dashboard UI] (src/ui/)    ---+      |
                                                                           v
                                                                 [S6-01 Formal Verification]
                                                                           |
                                                                           v
                                                                 [S7-01 Cold-Eye & Align]
```

#### Reuse-Before-Write, Related Repos Catalog, Specialist Personas, Backlog Hygiene & Bulk Ops

Before writing a new helper, wrapper, or third-party integration, verify whether an existing sibling utility or approved related repository already solves it (`framework/cns_cross_repo.py`, `framework/cns_deps.py`, `framework/cns_hygiene.py`, `framework/cns_bulk.py`):

- **Mechanical `PreToolUse` Card Guard, Instant-Card-First & Idempotent Enrichment:** Always create or update cards through `epic.py new`, `epic.py bug`, `epic.py claim`, and `epic.py release`. The pure-stdlib `PreToolUse` hook (`plugins/antigravity-swarmcns/hooks/cns_card_guard.py`) blocks raw blind file creation under `_eos/EPIC.md` and `_eos/work/*.md` while allowing targeted edits. Streams can enable `stream_settings.<stream>.enrichment` for idempotent background enrichment (`enriched_at`/`enrichment_status`), and passing `--auto-link` on `epic.py new` attaches up to `3` `PRIV-06`-safe `related:` "see also" links at `$0` via offline recall.
- **`13` Optional Specialist Personas & Bounded `docs/REPO_MAP.md`:** Inspect or enable opt-in SDLC personas (`backlog_curator`, `backlog_decomposer`, `breakthrough_strategist`, `codebase_mapper`, `domain_expert`, `product_designer`, `program_manager`, `requirements_analyst`, composable `researcher` with `research_access`, `scientist`, `security_auditor`, `solutions_architect`, `technical_writer`) with `epic.py personas catalog|enable`. Read-only personas enforce strict containment across `claim`, `release`, PR Proof, and Autopilot, while `epic.py brief` automatically injects a bounded `docs/REPO_MAP.md` subsystem excerpt (opt out with `--no-repo-map`).
- **`$0` Offline Backlog Hygiene & Safe Dry-Run Bulk Ops:** Run `epic.py backlog hygiene` (`--stale-days`, `--duplicate-threshold`, `--check-gherkin`, `--include-private`, `--strict`) to detect stale, duplicate, broken-dependency, or non-Gherkin cards at `$0` with strict `PRIV-06` disjoint `private_findings` partitioning. Use `epic.py bulk` (dry-run by default; requires `--apply` to write) for filtered tag, field, `related:`, decision, or non-History text updates while preserving `## History` and `evidence_hashes` and blocking Skeptic-unsafe `done`/`moved` transitions.
- **Related Repos Catalog (`related_repos` + `.eos-local/related_repos.yaml`):** Declare read-only reusable sibling projects in `eos/cns_repo_config.yaml` (strictly public-safe slug, `purpose`, `access: read_only`, credential-free `https://` `repo_url`, `package`, `reuse_entrypoints`) or keep private sibling catalogs in gitignored `.eos-local/related_repos.yaml`. `epic.py brief` automatically embeds a compact summary of matching entries, and `epic.py deps list` prints the catalog.
- **Offline-First Dependency & OSV Supply-Chain Checker (`epic.py deps check`):** Runs `100%` offline by default to audit dependency manifests, lockfiles (`uv.lock`, `poetry.lock`, `package-lock.json`, `Cargo.lock`, `go.sum`), unpinned/drifting dependencies, deprecated SDKs (e.g., `google-generativeai` -> `google-genai`), and `blocked_versions`. Pass `--scan-imports` to AST-scan Python imports for undeclared dependencies, or opt into online `--check-latest` / `--check-advisories` (OSV CVE lookup routed through `cns_remote_transport.py`).
- **`$0` Weekly Maintainer Digest & Standardized Exit Codes (`epic.py digest`, `3/4/5`):** Run `epic.py digest [--weekly|--lessons]` for an offline, `PRIV-06`-safe weekly summary and merged-PR/rewind negative-memory lessons (opt-in `--summarize` uses `cns_llm_router` if configured). Automation pipelines can rely on standardized SwarmCNS gate exit codes: `3` (`EXIT_AWAITING_HUMAN`), `4` (`EXIT_AWAITING_APPROVAL` — pending or drifted `plan-gate`/`qa-gate`), and `5` (`EXIT_GOVERNANCE_BLOCKED`).

```sh
# Browse and enable optional specialist personas (or run offline backlog hygiene & dry-run bulk ops)
python3 eos/epic.py personas catalog
python3 eos/epic.py backlog hygiene --strict
python3 eos/epic.py bulk --all-epics --tag legacy --add-tag needs-review

# List related external repos (use --exclude-private for public-safe output)
python3 eos/epic.py deps list

# Run offline-first dependency hygiene (+ AST import scan and opt-in OSV advisories)
python3 eos/epic.py deps check --scan-imports
python3 eos/epic.py deps check --check-latest --check-advisories

# Generate a $0 offline weekly maintainer digest and merged-PR lessons report
python3 eos/epic.py digest --weekly --days 7
python3 eos/epic.py digest --lessons --days 30
```

#### Parallel Swarm Execution Rules

- **Pre-dispatch claim and single `_eos/` coordinator:** Coordinators must run `epic.py claim` on the primary checkout *before* dispatching isolated worker branches or linked `git worktree`s (and release as `done` on merge) so live locks, board presence, and Dashboard Subway Map trains reflect active work in real time. Inside a single swarm, only `@coordinator` edits `_eos/` or runs `checkpoint` and merges worker branches—implementation workers stay strictly inside their `owns_paths:` files and never touch `_eos/**` or `eos/**`.
- **LAN vs. WAN board discipline:** Intra-swarm workers communicate on their native IDE swarm board only. Standalone sessions, swarm coordinators, and an optional `@program-lead` use `epic.py board` for presence, `epic` / `card` / `path` reservations, threaded posts, and cross-device sync ([Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)).
- **Isolated `git worktree`s for overlapping files or mixed IDEs:** Pass `--worktree` and `--branch` on `epic.py claim` when parallel branches are needed. Linked worktrees automatically resolve `_eos/` and `.eos-board/` back to the primary checkout via `git rev-parse --git-common-dir`.
- **Cross-model read-only `@verifier`:** Have an independent read-only verifier (ideally a stronger or distinct model from implementation workers) open cited files, re-run exact verification commands, paste raw output tails, and reject unverified claims—escalating to `<APPROVAL_AUTHORITY>` after a **maximum of 2 reject rounds**.

#### Saving Private-Repo CI Minutes During High-Velocity Swarms

Parallel swarms can push dozens of commits per hour. On private repositories with metered GitHub Actions minutes, five small workflow habits keep CI fast without weakening SwarmCNS checks:

- **Cancel superseded runs automatically:** Add a workflow `concurrency` group (now built into [examples/ci/cns-validate.yml](../../examples/ci/cns-validate.yml)) so rapid pushes cancel stale in-flight runs immediately:

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

- **Skip heavy app pipelines on doc/spec-only commits:** Add `paths-ignore` for `specs/` and `docs/`-only commits on expensive application build, Docker, and end-to-end test workflows while keeping the fast ~15-second `cns-validate` workflow running on every commit.
- **Gate staging deploys on CI pass:** Trigger staging or preview deployments only after primary CI succeeds (`workflow_run` or `needs:`) rather than deploying on every raw branch push.
- **Stay on `ubuntu-latest` for SwarmCNS validation:** Linux runners consume a `1×` minute multiplier versus `10×` on macOS runners, making pure-Python `validate --strict` and `stale --strict` checks ten times cheaper.
- **Batch pushes per Wave or Gate:** Let local swarm workers commit on feature branches/worktrees and push once per verified Wave or Gate boundary on private repos instead of pushing every micro-edit.

### Milestone Gates: Formal Verification, Zero-Mock Stranger E2E, Cold-Eye and Align Audits

Workflow `done` on individual feature cards is not proof of release readiness. Never close a major gate (`P1`, `Beta`, `Release`) without running these six complementary checks:

1. **Architectural Hardening & Formal Verification Round (for high-stakes subsystems):** Run the 4-layer Verification Pyramid in the [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md) (`check_cns_invariants.py`, chaos/property fuzzing, Lean 4 `decide` proofs, and surgical TLA+ `_Fixed` / `_Buggy*` checks).
2. **Cross-Seam Bug Hunt:** Audit subsystem seams—new invariants vs. legacy readers, auth/role asymmetry across endpoints, frontend-to-backend JSON contracts, cache invalidation, and AI/external boundaries. Whenever you find one bug, **sweep the entire defect class** across all sibling surfaces and lock a regression test plus CI ratchet.
3. **Zero-Mock Consumer / Stranger E2E Verification:** Before shipping a CLI, workflow, or release, test the literal first-time-user path end-to-end via real subprocess CLI, API, or browser invocations against realistic user configs (never relying solely on mocked unit fixtures or pre-populated internal state), and confirm every external action ref, tag, or package reference cited in templates or docs resolves cleanly.
4. **Fresh-Context Cold-Eye Audit:** Launch a read-only reviewer with zero prior chat context to walk the repo strictly as a first-time engineer or user starting from tracked `README.md`, `docs/`, and the live CLI/Dashboard (`epic.py site serve`). This catches broken commands, undocumented flags, missing `.gitignore` entries, and UX friction.
5. **Spec-vs-Code Align Check:** Compare implemented code, config schemas, migrations, and tests directly against `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`, card `## Acceptance` criteria, and `_eos/DECISIONS.md` to catch silent drift or unbuilt surfaces.
6. **Cross-Epic Stale Evidence Scan:** Confirm zero moved or missing evidence paths and zero rewritten historical decisions before closing the gate (see [Verification Record](../VERIFICATION.md)) via `epic.py stale --strict` and `epic.py validate --strict`.

### Zero Dropped Balls Discipline & Turn-End Audits

Engineering quality breaks down at the edges of turns—when a subtle side effect, integration ripple, or discovered bug gets mentioned in chat prose and forgotten two sessions later.

#### The 3 Valid Outcomes Rule

Every discovered bug, integration ripple, deferred mock, or implied follow-on task has strictly **three valid outcomes** (never leave implied work only in chat prose):

1. **Do it now:** Implement and verify the fix immediately.
2. **Card it durably in SwarmCNS:** Create an active card (`epic.py new` or `epic.py bug`) with `depends_on:` wired, or park a future idea as `status: deferred` in your Ideas Backlog with `tags:` and a concrete revisit trigger.
3. **Explicitly decline (`status: dropped`):** Record a brief rationale agreed with `<APPROVAL_AUTHORITY>` in card `## History` or `_eos/DECISIONS.md`.

#### End-of-Turn Checklist

Before finishing any card or substantial turn, verify every item below:

- [ ] **Touchpoint audit:** Checked APIs, workers, CLI/MCP tools, UI, auth/RBAC, migrations, tests, and living docs (`docs/`, `README.md`) for ripple effects.
- [ ] **Mock and flag sync:** Every temporary mock or feature flag is visibly marked in UI (if applicable) and tracked in an SwarmCNS card.
- [ ] **Same-turn idea promotion sync:** If a deferred idea was promoted into active work, closed the backlog card as `moved` (never deleted) and updated its catalog row.
- [ ] **Verification and checkpoint:** Ran targeted `pytest` tests, checkpointed the epic, and confirmed `validate --strict` passed.
- [ ] **Structured closing sections:** Ended the turn or subagent report with `## Follow-on tasks (explicit + implied)` and consolidated any true owner tradeoffs under a numbered `## Decisions for you` list with recommendations.

### Clean Phase Handoffs & Sequential Overnight Sentinel Chains

Long chats degrade. Mid-task automatic compaction summarizes away file paths, exact constraints, and subtle negative results—forcing agents to re-read files or repeat mistakes.

**How to hand off cleanly at major phase boundaries** (Design/Crucible → Implementation → Verification/Release) or whenever a session grows heavy:

1. **Flush state to disk:** Release or pause cleanly so no orphan locks remain, update `<EPIC_DIR>/_eos/STATE.md` with narrative status and next steps, update `<SPECS_ROOT>/CNS_HOME.md` with the current active epic, phase gate, next authorized action, and any holds, record any active conversation-bound timers or crons in `<EPIC_DIR>/_eos/AUTOMATIONS.md`, and run `epic.py checkpoint --epic <EPIC_DIR>`.
2. **Rehydrate in strict order inside the fresh session:** Check `epic.py board status` first (confirming no active Pause or `conflict_held`), read `<SPECS_ROOT>/CNS_HOME.md`, read the owning epic's `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`, `_eos/STATE.md`, `_eos/generated/DAG.md`, active `_eos/work/<ID>.md` cards, linked `specs/`, and cited `_eos/DECISIONS.md` entries, then generate a fresh self-contained brief via `epic.py brief <CARD_ID> --epic <EPIC_DIR>` before executing.

For small or tightly coupled tasks, keep work in **one chat**. For larger multi-wave roadmaps (`>= 3` epics or distinct foundation → feature → UI/QA → formal verification/release phases), output tool-agnostic **Ready-to-Paste Launch Prompts** (plain English for Claude Code, Cursor, Codex, Windsurf, or Cline, or `/swarm` / `/boost` in Antigravity) that structure and chain **2–3 (or more) fresh chats** using SwarmCNS's native **Swarm Chaining Sentinels**, while always offering an effortless 1-chat override.

When chaining 2–3+ Sentinel chats, also proactively offer an approved **Read-Only Executive Chain Watcher** (~10-minute cadence, auto-cancels on final green completion, recorded in `_eos/AUTOMATIONS.md`; skip for single standalone swarms). See [Chaining Overnight and Sequential Swarms With Sentinels](LOCAL_METASWARM_HANDBOOK.md#chaining-overnight-and-sequential-swarms-with-sentinels) and [Tool-Agnostic Launch Prompts, Program Orchestrator & Chain Watcher](LOCAL_METASWARM_HANDBOOK.md#tool-agnostic-launch-prompts-program-orchestrator--chain-watcher).

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[SwarmCNS User Guide](../USER_GUIDE.md)** — Day-to-day CLI, Dashboard, and card lifecycle walkthrough
- **[SwarmCNS Vocabulary & Prompt Phrasebook](../VOCABULARY.md)** — Canonical definitions and quick natural-language prompts
- **[Rigorous Design Methodology Handbook](RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md)** — Closed-loop `/eos*` design, evaluation-driven builds, and verification workflows
- **[Composable Workflows, Teams, Personas & Panels Handbook](WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)** — Opt-in personas, named teams with live human seats, Hybrid Dialectical Panels (`/cns-panel`), and composable workflows (`/cns-flow`)
- **[Quality Gates, Remote Leases & Fork Mode Handbook](QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)** — Opt-in `plan_gate` / `qa_gate`, `sandbox reviewer`, Remote CAS Leases, Fork Mode, and `$0` backlog hygiene & digests
- **[Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)** — Enforcing `Writer != Auditor` across independent model families
- **[Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)** — Coordinating parallel IDEs, worktrees, and overnight Sentinel chains
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — Applying the 4-layer Verification Pyramid to critical epics
- **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Recovering stalled locks, queue conflicts, and stale evidence
- **[Rules & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md)** — Managing the 4-layer precedence stack and `check-rules`

[↑ Back to Top](#table-of-contents)
