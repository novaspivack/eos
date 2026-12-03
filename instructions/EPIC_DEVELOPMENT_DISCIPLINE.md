# The Spec-First Epic Development Discipline (Recommended / Optional)

> **Optional Reference & Precedence Rule:** This document describes a battle-tested **development discipline** designed to get the most out of EOS. **It is not required**—EOS works out of the box with cards alone (`spec: []`) or with your team's existing PRDs, RFCs, ADRs, or design docs. If your repository's `AGENTS.md`, `docs/000.*`, or global agent rules already define a spec/epic workflow, **your repository and global rules take precedence**—do not duplicate or override them.

---

## Why Pair EOS With a Spec-First Discipline?

EOS manages **execution truth** (who owns what, what is blocked, what decisions were made, and what evidence was verified). A spec-first discipline manages **design truth** (what we are building, why, schemas, APIs, UI flows, and edge cases).

Keeping them cleanly separated gives AI coding agents superpowers:
- **Cards stay compact and scannable** — an agent can read the entire `_eos/STATE.md`, `DAG.md`, and active card list in a few thousand tokens without context rot.
- **Deep design lives in linked specs** — each card's `spec: [...]` field points to the exact document(s) the agent should open only when working on that card.
- **Zero duplicated live state** — design docs describe *what to build*; EOS cards track *whether it is done*. Two copies of status checkboxes can never drift out of sync.

---

## 1. Directory Separation (`docs/` vs. `specs/`)

Keep finished documentation strictly separate from active work plans:

| Directory | Purpose | Rule |
| :--- | :--- | :--- |
| `docs/` | **Adopted, finished documentation only** — architecture, usage guides, operations, testing strategy, security, and benchmarks. | Never put draft specs, experiments, or work plans in `docs/`. Maintain a master `docs/000_INDEX.md` and governing `docs/000.1_...`, `docs/000.2_...` rules (testing, architecture, ops, security) that agents scan before starting any new epic. |
| `specs/` | **Active, deferred, and completed design specs & EOS epics.** | Organize into `specs/INCOMPLETE/IN-PROCESS/`, `specs/INCOMPLETE/DEFERRED/`, and `specs/COMPLETE/` (or a flatter `specs/` for smaller repos). |

---

## 2. The Three-Layer Hierarchy & Collision-Free Numbering

When building a substantial feature wave or phase, organize design and execution in three clean layers:

```text
specs/
├── EOS_HOME.md                                  # Short repo-wide entrypoint
├── INCOMPLETE/
│   ├── IN-PROCESS/
│   │   └── EPIC_001_CFG/                        # Owning numbered epic
│   │       ├── 001_000_CFG_MASTER_ORCHESTRATION.md   # Architecture, spec catalog, integration map
│   │       ├── specs/
│   │       │   ├── 001_001_CFG_MONOREPO_SETUP.md     # Detailed child spec #1
│   │       │   └── 001_002_RLS_DATABASE_SCHEMA.md    # Detailed child spec #2
│   │       └── _eos/
│   │           ├── EPIC.md                      # Charter & acceptance boundaries
│   │           ├── DECISIONS.md                 # Append-only rulings
│   │           ├── STATE.md                     # Live orchestrator handoff
│   │           └── work/
│   │               ├── S1-01.md                 # Compact card -> spec: [001_001_CFG_MONOREPO_SETUP.md]
│   │               └── S1-02.md                 # Compact card -> spec: [001_002_RLS_DATABASE_SCHEMA.md]
│   └── DEFERRED/
│       └── EPIC_049_IDE/                        # Optional standing Deferred Ideas Backlog
└── COMPLETE/
    └── EPIC_000_EOS/                            # Archived finished epics
```

### Why the `NNN_XXX_NAME.md` Numbering Works So Well
- **Epics:** `EPIC_<EEE>_<XXX>` — 3-digit sequential epic number (`001`, `002`, …) + unique 3-character alphanumeric suffix (`CFG`, `RLS`, `AUTH`→`AUT`).
- **Master Orchestration:** `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md` inside the epic folder — defines *what we are building and how all pieces fit together* (architecture, spec catalog, integration map, verification gates). **Never put live status checkboxes or status tables here.**
- **Child Specs:** `<EEE>_<NNN>_<XXX>_<ALL_CAPS_NAME>.md` inside `<EPIC_DIR>/specs/` — encoding the epic number + spec number + unique 3-char code guarantees **zero filename or citation collisions** across 50+ epics and parallel agents.
- **Standalone Docs/Specs:** `<NNN>_<XXX>_<ALL_CAPS_NAME>.md` (next sequential 3-digit number across active + completed).

---

## 3. The Spec-First Adversarial Delivery Loop

For any non-trivial feature or architectural change:

1. **Draft faithful specs before coding:** Ground the Master Orchestration doc and child specs in the live codebase, existing architecture, and governing `docs/000.*` rules. Trace cross-surface integration ripples upfront (APIs, UI, workers, CLI/MCP tools, auth/RBAC, migrations, tests, docs).
2. **Run at least one pre-code adversarial spec review:** Before writing production code, review the drafted specs adversarially for missing edge cases, race conditions, security gaps, simpler alternatives, and missed touchpoints — then refine and lock the specs.
3. **Card the work cleanly in EOS:** Create compact `_eos/work/<ID>.md` cards pointing to the locked specs (`spec: [...]`), wiring `depends_on: [...]` for sequencing, and recording key architectural rulings in `_eos/DECISIONS.md`.
4. **Build real code (register every mock/flag):** Implement real production code by default. Whenever a capability must be temporarily mocked or gated behind a feature flag, mark it visibly and record it in a Mock/Feature-Flag Registry card/spec so it is never forgotten.
5. **Verify through real consumer paths:** Run categorized tests (`unit`, `integration`, `security`, `e2e`), verify fixes through the actual API/UI/CLI caller path (not only raw DB queries), and visually inspect rendered UI/artifacts before claiming completion.
6. **Milestone Cold-Eye & Align Audit:** Before closing a major phase gate or cutting a release, run:
   - a fresh-context **Cold-Eye audit** (first-time engineer/user walkthrough from tracked `README.md`/`docs/` and live UI/CLI), and
   - an **Align check** comparing implemented code and config against the owning specs, card acceptance criteria, and `_eos/DECISIONS.md`.

---

## 4. Zero Dropped Balls (Strictly 3 Valid Outcomes)

During design, coding, or review, every discovered bug, cross-surface integration ripple, deferral, or new user idea has **strictly three valid outcomes**:

1. **Do it now** (and verify with evidence),
2. **Card it durably in EOS** — either in the active epic (with clear `depends_on`) or in a standing Deferred Ideas Backlog (`DEFERRED/EPIC_<EEE>_IDE`, `status: deferred`, searchable `tags`, and a concrete revisit trigger), or
3. **Explicitly decline/drop it** (`status: dropped` with rationale agreed by the project owner).

Never leave bugs, follow-ons, or ideas buried only in chat transcripts. When a deferred idea is later promoted into an active epic, close the backlog card natively with `eos/epic.py status <ID> moved --moved-to <TARGET_EPIC>/<TARGET_CARD>` (never delete it) and re-checkpoint.

---

## 5. Adapting to Your Team's Existing Conventions

Already have PRDs, RFCs, ADRs, or a `design/` directory? **Keep them.**

- Point card `spec: [...]` paths directly at your existing files (e.g., `spec: [docs/rfcs/014-billing.md]`), or skip `spec:` entirely (`spec: []`) for lightweight tasks.
- Register existing Markdown notes or watchlists as Dashboard streams in `eos/eos_repo_config.yaml` (`kind: markdown_dir` or `kind: markdown_table`) so everything shows up together in the EOS Dashboard without renaming a single file.
- To bring an existing repository into EOS cleanly without bloating it with historical tickets, use the copy-paste onboarding prompt in [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](ADOPT_EXISTING_REPO_PROMPT.md).
