# EOS Engineering Best Practices: Epics, Specs, Crucibles & End-to-End Delivery

Running AI coding agents without shared structure leads to familiar failures: chat history compacts and drops requirements, two agents edit the same files, plans duplicate status checkboxes that immediately go stale, and critical bugs get deferred silently in prose.

This handbook distills EOS's battle-tested engineering workflow—grounded in [`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md), [`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md), and [`docs/VOCABULARY.md`](../VOCABULARY.md)—into a repeatable end-to-end delivery playbook from initial scoping to verified milestone close.

## Table of Contents

1. [Core Principle: Execution Truth vs. Design Truth](#core-principle-execution-truth-vs-design-truth)
2. [Scoping Initial Epics and Master Orchestration Specs](#scoping-initial-epics-and-master-orchestration-specs)
3. [Writing Crisp Owned Paths and Acceptance Criteria](#writing-crisp-owned-paths-and-acceptance-criteria)
4. [Running Adversarial Crucible Rounds Before Locking Designs](#running-adversarial-crucible-rounds-before-locking-designs)
5. [Ready-to-Use Crucible Review Card Template](#ready-to-use-crucible-review-card-template)
6. [Structuring Dependency Waves for Parallel Swarms](#structuring-dependency-waves-for-parallel-swarms)
7. [Milestone Gates: Formal Verification, Cold-Eye and Align Audits](#milestone-gates-formal-verification-cold-eye-and-align-audits)
8. [Zero Dropped Balls Discipline and Turn-End Audits](#zero-dropped-balls-discipline-and-turn-end-audits)
9. [Clean Phase Handoffs Over Lossy Chat Compaction](#clean-phase-handoffs-over-lossy-chat-compaction)

---

## Core Principle: Execution Truth vs. Design Truth

EOS separates **three different kinds of truth** so neither humans nor agents have to hunt through stale chat logs:

1. **Design truth (`specs/` or existing PRDs/RFCs/ADRs):** *What* to build—architecture, schemas, APIs, UI flows, edge cases. **Never put live status checkboxes or progress tables inside spec prose.**
2. **Execution truth (`_eos/work/<ID>.md` + `_eos/DECISIONS.md`):** *Who* owns what right now, what is `todo` / `in_progress` / `blocked` / `done`, what `depends_on` what, append-only rulings (`D-YYYYMMDD-NN`), and hash-bound `evidence:`.
3. **Adopted documentation (`docs/`):** *Finished, verified truth* for users and engineers—architecture, FAQs, guides, verification records, and master indexes (`docs/000_INDEX.md`).

Keeping these separated keeps EOS cards compact (a few dozen lines instead of 500-line monoliths) and ensures agents can rehydrate an entire epic in seconds without context rot.

[↑ Back to Top](#table-of-contents)

---

## Scoping Initial Epics and Master Orchestration Specs

When launching a substantial initiative, organize `docs/` and `specs/` cleanly:

```text
docs/                                          # Adopted, finished documentation ONLY
└── 000_INDEX.md                               # Master doc index + 000.* governing rules

specs/                                         # Active, deferred, and completed work
├── EOS_HOME.md                                # Short repo-wide entrypoint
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

### Naming and Sizing Rules That Scale

- **Epic folders (`EPIC_<EEE>_<XXX>`):** Use a 3-digit sequential epic number (`001`, `002`, ...) plus a unique 3-character uppercase alphanumeric suffix (`CFG`, `SEC`, `MCP`). Note that `epic.py init --id EPIC_001_CFG` enforces the configured `epic_id.pattern` in `eos/eos_repo_config.yaml`.
- **Master Orchestration (`<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`):** Lives at the epic root. Summarizes the goal, cross-surface integration map (API, UI, CLI/MCP, DB, tests, docs), child spec catalog, and milestone gates.
- **Child specs (`<EEE>_<NNN>_<XXX>_<ALL_CAPS_NAME>.md`):** Live in `<EPIC_DIR>/specs/`. Encoding both the epic number and 3-char suffix guarantees zero filename collisions across 50+ epics.
- **Small vs. full epics:** Use `--light` on `epic.py init` for focused small initiatives (`EPIC.md`, `DECISIONS.md`, `STATE.md`, `work/` only); omit `--light` for multi-wave epics needing `PLAN.md`, `LOG/`, and `generated/DAG.md`.
- **Anti-bloat rule:** Keep each epic focused on one cohesive initiative or phase (and split or archive `done` cards before hitting `500` cards or `400` decisions, where `validate` warns).

### Initialization Commands

```sh
# 1. Initialize the epic charter and _eos/ skeleton
python3 eos/epic.py init --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG \
  --id EPIC_001_CFG \
  --title "Configuration & Schema Hardening" \
  --scope "Unify config parsing, validation, and Dashboard settings."

# 2. Record initial architectural rulings in _eos/DECISIONS.md (D-YYYYMMDD-NN)
# 3. Create dependency-wired cards pointing spec: at your specs
python3 eos/epic.py new S1-01 \
  --epic specs/INCOMPLETE/IN-PROCESS/EPIC_001_CFG \
  --title "Implement unified config validator" \
  --stage S1 \
  --kind task \
  --spec "001_001_CFG_API_SCHEMA.md §2" \
  --owns-paths src/config.py tests/test_config.py \
  --evidence tests/test_config.py
```

[↑ Back to Top](#table-of-contents)

---

## Writing Crisp Owned Paths and Acceptance Criteria

Two fields determine whether parallel agents glide past each other or collide constantly: **`owns_paths:`** and **`## Acceptance`**.

### Crisp Owned-Paths Guidelines

- **Be specific, not greedy:** Declare the exact files or narrow subdirectories the card modifies (e.g., `src/billing/ledger.py`, `tests/test_billing_ledger.py`), never broad catch-alls like `.` or `src/` (non-leaders cannot even reserve `.` / `*` / `**` on the board).
- **Remember how EOS enforces `owns_paths:`:**
  - On a **shared working tree**, `epic.py claim` hard-refuses (`CardClaimedError`) any overlapping `owns_paths:` across both the current epic and active cross-epic cards, as well as active `.eos-board/` path reservations.
  - Across **separate `git worktree`s**, overlaps emit a warning by default so parallel work proceeds cleanly at Git merge time—or hard-refuse when `strict_path_locks: true` is set in `eos/eos_repo_config.yaml` (or `--strict-paths` is passed).
- **Expand dynamically if scope grows:** If an agent discovers an extra file mid-flight, it re-runs `epic.py claim <CARD_ID> --agent <self> --owns-paths <new_file>` *before* editing that file.

### Checkable `## Acceptance` Guidelines

Weak acceptance criteria produce weak verification. Replace vague prose with **verifiable commands and observable outcomes**:

| Weak (Avoid) | Crisp & Checkable (Use This) |
| :--- | :--- |
| "Config validation works properly." | "`pytest -q tests/test_config.py` passes (including negative tests for missing keys and invalid types); malformed YAML raises `EosConfigError`." |
| "Dashboard UI looks good." | "`epic.py site build` renders zero console errors; live `1440x900` screenshot inspected with no clipped controls or horizontal overflow." |
| "Update docs when done." | "`docs/USER_GUIDE.md` and `README.md` document the new `--strict` flag; `python3 scripts/check_eos_invariants.py` exits `0`." |

Always list the exact test/doc/artifact paths in the card's `evidence:` YAML array so `epic.py stale --strict` tracks their SHA-256 hashes automatically.

[↑ Back to Top](#table-of-contents)

---

## Running Adversarial Crucible Rounds Before Locking Designs

Writing code before stress-testing a major design is the single biggest source of rework. EOS recommends two levels of pre-code scrutiny (see [EPIC_DEVELOPMENT_DISCIPLINE.md](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)):

1. **Standard Pre-Code Adversarial Spec Review (every non-trivial epic):** Before locking `MASTER_ORCHESTRATION.md` and child specs, run at least one dedicated adversarial pass hunting for missing edge cases, concurrency races, security gaps, simpler designs, and missed cross-surface touchpoints.
2. **Full Crucible Methodology (major architecture, security, pricing, or governance decisions):** Skip on routine edits; run a structured 2-round multi-lens review:
   - **Round 1 — Parallel Read-Only Specialist Lenses:** Spawn 2–4 independent read-only reviewers grounded in live code and metrics (`path:line` citations):
     1. **Red-Team Security** *(strictly defensive static analysis, authorization boundaries, untrusted input fencing, DoS/path-traversal checks)*
     2. **Unit Economics & Scale** *(cost per request/user, latency/lock contention, N+1 queries, memory/payload bounds)*
     3. **Product, UX & Governance** *(user mental model, failure/recovery UX, progressive disclosure, compliance/safety boundaries)*
   - **Round 2 — Cross-Examination:** Feed Round-1 findings across all lenses to resolve contradictions (e.g., where a security gate hurts solo UX), kill wishful assumptions, and catch hidden code landmines.
   - **Consolidate & Card:** Lock the updated Master Orchestration + child specs, append binding rulings to `_eos/DECISIONS.md`, create the dependency-wired EOS cards, and surface only genuine tradeoffs under `## Decisions for you`.

[↑ Back to Top](#table-of-contents)

---

## Ready-to-Use Crucible Review Card Template

Create a pre-code Crucible card (for example `S1-00`) blocking the implementation wave (`depends_on: [S1-00]` on `S2-*` cards) so no implementation starts until the design survives Round 1 + Round 2:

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

[↑ Back to Top](#table-of-contents)

---

## Structuring Dependency Waves for Parallel Swarms

EOS's `depends_on:` graph automatically drives `epic.py ready` and `_eos/generated/DAG.md`. Organize cards into clean **parallel waves** so multiple agents inside a swarm (or across a multi-IDE Metaswarm) work concurrently with zero collisions:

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

### Parallel Swarm Execution Rules

1. **Pre-dispatch `epic.py claim` & single `_eos/` checkpoint coordinator:** Coordinators MUST run `eos/epic.py claim <ID>` on the primary checkout **before** dispatching isolated worker branches or linked `git worktree`s (and `release --status done` on merge) so live locks, presence, and Overview Subway Map trains reflect active work in real time. Inside a single `/swarm`, only `@coordinator` edits `_eos/` or runs `eos/epic.py checkpoint` and merges worker branches. Implementation workers stay strictly inside their `OWNS:` / `owns_paths:` files and **must not touch** `_eos/**` or `eos/**`.
2. **LAN vs. WAN Board Discipline:** Intra-swarm workers use only their native IDE swarm board. Only standalone sessions, swarm coordinators, and an optional `@program-lead` interact with `epic.py board` (presence, `board reserve epic|card|path`, `board post`, `board sync`).
3. **Check `board status` and `inbox list` at every wave boundary:**
   - Run `python3 eos/epic.py board status` to verify no active Metaswarm Pause or `conflict_held` alert exists.
   - Run `python3 eos/epic.py ready --epic <EPIC_DIR>` to see pending `_eos/OWNER_INBOX.md` directives and the unified locally-eligible priority queue.
   - Acknowledge handled Owner Inbox items (`python3 eos/epic.py inbox ack <ENTRY_ID> --epic <EPIC_DIR>`).
4. **Use isolated `git worktree`s when files overlap or multiple IDEs run together:** Record `--worktree` and `--branch` on `epic.py claim`. Linked worktrees automatically resolve `_eos/` and `.eos-board/` back to the primary checkout via `git rev-parse --git-common-dir`.
5. **Cross-model read-only `@verifier`:** Have an independent read-only verifier (ideally a stronger or distinct model from implementation workers) open cited files, re-run exact verification commands, paste raw output tails, and reject unverified claims (escalating to `<APPROVAL_AUTHORITY>` after **max 2 reject rounds**).

[↑ Back to Top](#table-of-contents)

---

## Milestone Gates: Formal Verification, Cold-Eye and Align Audits

Never close a major phase gate (`P1`, `Beta`, `Release`) solely because individual feature cards say `done`. Workflow `done` is distinct from verified quality or release readiness. Before closing any major gate, run four complementary checks:

1. **Architectural Hardening & Formal Verification Round (when high-stakes):**
   - Run the 4-layer Verification Pyramid documented in [FORMAL_VERIFICATION_HANDBOOK.md](FORMAL_VERIFICATION_HANDBOOK.md) (`check_eos_invariants.py`, chaos/property fuzzing, Lean 4 `decide` proofs, and surgical TLA+ `_Fixed` / `_Buggy*` checks).
2. **Cross-Seam Bug Hunt:**
   - Systematically audit subsystem seams: new invariants vs. legacy readers, auth/role asymmetry across endpoints, frontend↔backend JSON contracts, cache invalidation, and AI/external boundaries.
   - When you find one bug, **sweep the entire defect class** across all sibling surfaces and lock a regression test + CI ratchet so it cannot recur.
3. **Fresh-Context Cold-Eye Audit:**
   - Launch a read-only reviewer with zero prior chat context to walk the repo strictly as a first-time engineer/user starting from tracked `README.md`, `docs/`, and live UI/CLI (`epic.py site serve`). Catches broken commands, undocumented flags, missing `.gitignore` rules, and UX friction.
4. **Spec-vs-Code Align Check:**
   - Compare implemented code, config schemas, migrations, and tests directly against `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`, card `## Acceptance` sections, and `_eos/DECISIONS.md` to catch silent drift or unbuilt surfaces.
5. **Cross-Epic Stale Evidence Scan:**
   - Run `python3 eos/epic.py stale --strict` (plus `validate --strict` on the owning epic) to ensure zero moved/missing evidence paths and zero rewritten past decisions.

[↑ Back to Top](#table-of-contents)

---

## Zero Dropped Balls Discipline and Turn-End Audits

Great engineering breaks down at the edges of turns—when a subtle side effect or discovered bug gets mentioned in chat prose and forgotten two sessions later.

### The 3 Valid Outcomes Rule

Every discovered bug, integration ripple, deferred mock, or implied follow-on task has strictly **three valid outcomes**:

1. **Do it now** (implement and verify immediately).
2. **Card it durably in EOS** (create an active card via `epic.py new` / `epic.py bug` with `depends_on:` wired, or park a future idea as `status: deferred` in your Ideas Backlog with `tags:` and a concrete revisit trigger).
3. **Explicitly decline (`status: dropped`)** with a brief rationale agreed with `<APPROVAL_AUTHORITY>` recorded in `History` or `_eos/DECISIONS.md`.

**Never** leave implied follow-on work only in chat prose.

### End-of-Turn Checklist

Before finishing any card or substantial turn:

- [ ] **Touchpoint audit:** Checked APIs, workers, CLI/MCP tools, UI, auth/RBAC, migrations, tests, and living docs (`docs/`, `README.md`) for ripple effects.
- [ ] **Mock/flag sync:** Every temporary mock or feature flag is visibly marked in UI (if applicable) and tracked in an EOS card.
- [ ] **Same-turn idea promotion sync:** If a deferred idea was promoted into active work, closed the backlog card via `epic.py status <ID> moved --moved-to <TARGET_EPIC>/<TARGET_CARD>` (never deleted!) and updated its catalog row.
- [ ] **Verification & checkpoint:** Ran targeted tests (`pytest`), `python3 eos/epic.py checkpoint --epic <EPIC_DIR>`, and verified `validate --strict` passed.
- [ ] **Structured closing sections:** Ended the turn/subagent report with `## Follow-on tasks (explicit + implied)` and consolidated any true owner tradeoffs under a numbered `## Decisions for you` list with recommendations.

[↑ Back to Top](#table-of-contents)

---

## Clean Phase Handoffs Over Lossy Chat Compaction

Long chats degrade. Mid-task automatic compaction summarizes away file paths, exact constraints, and subtle negative results—forcing agents to re-read files or repeat mistakes.

**Prefer clean phase handoffs from durable EOS files over long compacted threads:**

1. **At every major phase boundary** (Design/Crucible -> Implementation -> Verification/Release) or when a session grows heavy:
   - Release or pause cleanly if needed; never leave orphan locks.
   - Update `<EPIC_DIR>/_eos/STATE.md` (narrative status + next steps) and run:
     ```sh
     python3 eos/epic.py checkpoint --epic <EPIC_DIR>
     ```
   - Update `<SPECS_ROOT>/EOS_HOME.md` with the current active epic, phase gate, next authorized action, and any active holds.
   - Record any active conversation-bound timers/crons in `<EPIC_DIR>/_eos/AUTOMATIONS.md` so the next session can cancel old timers and re-register them cleanly.
2. **In the fresh session, rehydrate in strict order:**
   - Run `python3 eos/epic.py board status` (confirm no active Pause or `conflict_held`).
   - Read `<SPECS_ROOT>/EOS_HOME.md`.
   - Read the owning epic's `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`, `_eos/STATE.md`, `_eos/generated/DAG.md`, active `_eos/work/<ID>.md` cards, linked `specs/`, and cited `_eos/DECISIONS.md` entries.
   - Generate a fresh self-contained brief before executing (`python3 eos/epic.py brief <CARD_ID> --epic <EPIC_DIR>`).

Because the project's full state lives on disk in Git-versioned Markdown and YAML, a brand-new session picks up at 100% fidelity in seconds.

### Chaining Sequential Overnight Swarms (2–3+ Fresh Chats)

For small or tightly coupled tasks, keep work in **one chat**. For larger multi-wave roadmaps (`>= 3` epics or distinct foundation → feature → UI/QA → formal verification/release phases), output tool-agnostic **Ready-to-Paste Launch Prompts** (plain English for Claude Code/Cursor/Codex/Windsurf/Cline, or `/swarm` / `/boost` in Antigravity) that structure and chain **2–3 (or more) fresh chats** using EOS's native **Swarm Chaining Sentinels** (`python3 eos/epic.py sentinel set <slug> --status READY --ci-green --hwm ...` and `sentinel check <slug> --require-ci --verify-head`), while always providing an effortless 1-chat override. When chaining 2–3+ Sentinel chats, also proactively offer an approved **Read-Only Executive Chain Watcher** (~10-min cadence, auto-cancels on final green completion, recorded in `_eos/AUTOMATIONS.md`; skip for single standalone swarms). See [Chaining Overnight and Sequential Swarms With Sentinels](LOCAL_METASWARM_HANDBOOK.md#chaining-overnight-and-sequential-swarms-with-sentinels) and [Tool-Agnostic Launch Prompts & Executive Chain Watcher](LOCAL_METASWARM_HANDBOOK.md#tool-agnostic-launch-prompts--executive-chain-watcher).

[↑ Back to Top](#table-of-contents)
