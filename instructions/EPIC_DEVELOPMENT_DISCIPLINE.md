# The Spec-First Epic Development Discipline & Agent Rigor Playbook (Recommended / Optional)

> **Optional Reference & Precedence Rule:** This document shares a battle-tested **engineering and spec-first development discipline** designed to get the most out of SwarmCNS. **It is not required**—SwarmCNS™ works out of the box with cards alone (`spec: []`) or with your team's existing PRDs, RFCs, ADRs, or design docs. If your repository's `AGENTS.md`, `docs/000.*`, or global agent rules already define a development workflow, **your repository and global rules take precedence**—do not duplicate or override them.

---

## Why Pair SwarmCNS With a Spec-First Engineering Discipline?

SwarmCNS manages **execution truth** (who owns what, what is blocked, what decisions were made, and what evidence was verified). A spec-first engineering discipline manages **design truth** (what we are building, why, schemas, APIs, UI flows, edge cases) and **agent safety** (preventing silent fallbacks, dropped ripples, and destructive accidents).

Keeping them cleanly separated gives AI coding agents superpowers:
- **Cards stay compact and scannable** — an agent can read `_cns/STATE.md`, `DAG.md`, and the active card list in a few thousand tokens without context rot.
- **Deep design lives in linked specs** — each card's `spec: [...]` field points to the exact document(s) the agent should open only when working on that card.
- **Zero duplicated live state** — design docs describe *what to build*; SwarmCNS cards track *whether it is done*. Two copies of status checkboxes can never drift out of sync.

---

## 1. Directory Separation (`docs/` vs. `specs/`)

Keep finished documentation strictly separate from active work plans:

| Directory | Purpose | Rule |
| :--- | :--- | :--- |
| `docs/` | **Adopted, finished documentation only** — architecture, usage guides, operations, testing strategy, security, and benchmarks. | Never put draft specs, experiments, or work plans in `docs/`. Maintain a master `docs/000_INDEX.md` and governing `docs/000.1_...`, `docs/000.2_...` methodologies (testing, architecture, ops, security, performance) that agents scan before starting any new epic. |
| `specs/` | **Active, deferred, and completed design specs & SwarmCNS epics.** | Organize into `specs/INCOMPLETE/IN-PROCESS/`, `specs/INCOMPLETE/DEFERRED/`, and `specs/COMPLETE/` (or a flatter `specs/` for smaller repos). |

---

## 2. The Three-Layer Hierarchy & Collision-Free Numbering

When building a substantial feature wave or phase, organize design and execution in three clean layers:

```text
specs/
├── CNS_HOME.md                                  # Short repo-wide entrypoint
├── INCOMPLETE/
│   ├── IN-PROCESS/
│   │   └── EPIC_001_CFG/                        # Owning numbered epic
│   │       ├── 001_000_CFG_MASTER_ORCHESTRATION.md   # Architecture, spec catalog, integration map
│   │       ├── specs/
│   │       │   ├── 001_001_CFG_MONOREPO_SETUP.md     # Detailed child spec #1
│   │       │   └── 001_002_RLS_DATABASE_SCHEMA.md    # Detailed child spec #2
│   │       └── _cns/
│   │           ├── EPIC.md                      # Charter & acceptance boundaries
│   │           ├── DECISIONS.md                 # Append-only rulings
│   │           ├── STATE.md                     # Live orchestrator handoff
│   │           └── work/
│   │               ├── S1-01.md                 # Compact card -> spec: [001_001_CFG_MONOREPO_SETUP.md]
│   │               └── S1-02.md                 # Compact card -> spec: [001_002_RLS_DATABASE_SCHEMA.md]
│   └── DEFERRED/
│       └── EPIC_049_IDE/                        # Optional standing Deferred Ideas Backlog
└── COMPLETE/
    └── EPIC_000_CNS/                            # Archived finished epics
```

### Why the `NNN_XXX_NAME.md` Numbering Works So Well
- **Epics:** `EPIC_<EEE>_<XXX>` — 3-digit sequential epic number (`001`, `002`, …) + unique 3-character alphanumeric suffix (`CFG`, `RLS`, `AUT`).
- **Master Orchestration:** `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md` inside the epic folder — defines *what we are building and how all pieces fit together* (architecture, spec catalog, integration map, verification gates). **Never put live status checkboxes or status tables here.**
- **Child Specs:** `<EEE>_<NNN>_<XXX>_<ALL_CAPS_NAME>.md` inside `<EPIC_DIR>/specs/` — encoding the epic number + spec number + unique 3-char code guarantees **zero filename or citation collisions** across 50+ epics and parallel agents.
- **Standalone Docs/Specs:** `<NNN>_<XXX>_<ALL_CAPS_NAME>.md` (next sequential 3-digit number across active + completed).

---

## 3. The Spec-First Adversarial Delivery Loop

For any non-trivial feature or multi-part build:

1. **Draft faithful specs before coding:** Ground the Master Orchestration doc and child specs in the live codebase, existing architecture, and governing `docs/000.*` rules. Trace cross-surface integration ripples upfront (APIs, UI, workers, CLI/MCP tools, auth/RBAC, migrations, tests, docs).
2. **Run at least one pre-code adversarial spec review:** Before locking specs for implementation, review them adversarially for missing edge cases, race conditions, security gaps, simpler alternatives, and missed touchpoints — then refine.
3. **Card the work cleanly in SwarmCNS:** Create compact `_cns/work/<ID>.md` cards pointing to the locked specs (`spec: [...]`), wiring `depends_on: [...]`, and recording architectural rulings in `_cns/DECISIONS.md`.
4. **Build real code (register every mock/flag):** Implement real feature-flagged production code by default. Whenever a capability must be temporarily mocked or gated behind a feature flag, mark it visibly in the UI (if mocked) and record it in a Mock/Feature-Flag Registry card/spec so it is never forgotten.
5. **Adversarial edge-case sweep & real-path verification:** Run categorized tests (`unit`, `integration`, `security`, `e2e`), verify fixes through the real consumer API/UI/CLI read path (not only raw database queries), and visually inspect rendered UI/charts/PDFs/screenshots before claiming completion.

---

## 4. The Crucible Methodology (Major Design, Security & Architecture Decisions)

For high-stakes decisions — new architectures, pricing/unit economics, multi-tenant security boundaries, or major refactors *(skip on routine tasks)* — run a structured **Crucible**:

1. **Round 1 — Parallel Read-Only Specialist Lenses:** Launch 2–4 independent read-only reviewers grounded in live code and metrics (`path:line` citations):
   - **Red-Team Security** *(strictly defensive static analysis and benign verification tests)*,
   - **Unit Economics & Scale** (cost per user/request, database/queue bottlenecks, concurrency limits),
   - **Product, UX & Governance** (user mental model, failure states, abuse/compliance boundaries).
2. **Round 2 — Cross-Examination:** Feed Round-1 findings across lenses to resolve tensions, eliminate wishful assumptions, and uncover hidden code landmines.
3. **Consolidate & Card:** Write one durable numbered spec/blueprint + phased SwarmCNS roadmap, and escalate only genuine tradeoffs to the project owner under `## Decisions for you`.

---

## 5. Cold-Eye Audits, Align Checks, Cross-Seam Bug Hunts & Architectural Hardening

### Milestone Gates: Cold-Eye, Align & Cross-Seam Audits
Before closing a major phase gate or cutting a release *(skip on routine edits)*, run complementary fresh-context read-only audits:

- **Cold-Eye Audit:** A fresh-context reviewer walks the repository strictly as a first-time engineer/user starting from tracked `README.md`, `docs/`, and the live UI/CLI. Catches onboarding blind spots, broken commands, undocumented env vars, and UX friction insiders stop seeing.
- **Align Check:** Compares implemented code, migrations, config, and tests directly against the owning specs, card acceptance criteria, and `_cns/DECISIONS.md` to catch silent scope drift or half-wired surfaces.
- **Cross-Seam Bug Hunt:** Systematically inverts checks across subsystem boundaries (new invariants vs. legacy readers, auth/RLS role asymmetry, frontend↔backend JSON contracts, cache/lifecycle leaks, and outbound/AI boundaries), sweeps any discovered defect class repo-wide, and ratchets it in CI.

### Architectural Hardening, Formal Verification & CI Ratchets (Optional, Post-Wave / Pre-Launch)
After major feature waves stabilize, before Beta / real-money / enterprise launch, or when recurring state/concurrency/UI-stuck bugs appear, run a closed-loop **Architectural Hardening & Surgical Formal Verification** pass *(never formalize trivial CRUD or write disconnected toy models)*:

1. **Explicit Single-Owner State Machines & Functional Core / Imperative Shell:**
   - Route every persisted status column and multi-step async flow through **one authoritative owner module** with pure zero-I/O transition tables/reducers and compare-and-swap (CAS) write paths (keep hot reads lock-free).
   - Replace coupled frontend boolean ladders (`isLoading` + `isErrored` + `hasSubmitted`) with discriminated unions and monotonic `requestGen` / unmount guards so illegal or stuck UI states become unrepresentable.
2. **Surgical Formal Verification (High ROI Only — Grounded in Production Source):**
   - **TLA+ (TLC):** Model the highest-risk concurrent, locking, or recovery flows honestly (matching real lock granularity). Every `.tla` spec declares `Models: <source files>`, passes `*_Fixed.cfg` (`distinct states > 1`), **and** includes at least one negative `*_Buggy*.cfg` reproducing a real race that **must fail** in CI (proving the model actually catches bugs).
   - **Lean 4 (`decide`, zero `sorry`/`axiom`):** Prove universal properties (exhaustiveness, disjoint partitions, authorization/enforcement locks, transition invariants) **strictly over finite tables auto-exported from production source** (`Generated.lean` + CI `--check` drift gate so proofs never diverge from live code).
   - **Property & Chaos Fuzzing:** Add `Hypothesis` / `fast-check` / `proptest` suites verifying pure-core algebraic invariants and randomized latency / out-of-order / `AbortError` / `5xx` / multi-tab client chaos proving **zero stuck UI states**.
3. **Enforceable AST CI Ratchets & Cold 5-Lens Review:**
   - Lock structural invariants into automated CI ratchets whose violation count can only stay flat or drop (`state-writes`, `json-spreads`, `cross-layer-imports`, `any-baseline`, `formal-model-sync`, `lean-table-drift`).
   - Close each hardening wave with a **fresh, cold, read-only 5-lens adversarial review** (`Money & Races`, `External Boundaries & Clocks`, `UI Stuck States`, `Formal Spec Honesty`, `DRY & Restraint`).

#### Formal Verification & Chaos Fuzzing Toolchain — What to Install & How to Use It
You only need the tools that match your stack (always ask the project owner before installing new toolchains into a workspace):

| Tool | Best For | Install / Setup | How to Use & Wire Into CI |
| :--- | :--- | :--- | :--- |
| **TLA+ / TLC** | Concurrent writes, leases, locks, retries, webhooks, multi-tab races | Install Java 21+ (`brew install openjdk@21` or `apt install openjdk-21-jre-headless`) and download a SHA-256–pinned `tla2tools.jar` release into gitignored `formal/tla/.cache/tla2tools.jar` (pin hash in `formal/tla/tla2tools.sha256`). | Write `formal/tla/<Flow>.tla` with a `\* Models: <source paths>` header, a passing `<Flow>_Fixed.cfg` (`distinct states > 1`), and at least one negative `<Flow>_Buggy*.cfg` reproducing a real race that **must fail** TLC. Wrap `java -cp formal/tla/.cache/tla2tools.jar tlc2.TLC` in a runner (`scripts/run_tlc.py`) that verifies the jar SHA-256 and checks every `_Fixed` passes and every `_Buggy*` fails. |
| **Lean 4** (`elan` / `lake`) | Finite decision matrices, RBAC/policy tables, status partitions, transition invariants | Install via [`elan`](https://github.com/leanprover/elan) (`curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf \| sh`), pin the version in `formal/lean/lean-toolchain`, and stick to **pure Lean 4 core (`Init`/`Std`, zero Mathlib)** so builds finish offline in seconds. *(If Mathlib is ever required, never build it from source — always fetch prebuilt oleans via `lake exe cache get`.)* | Write an exporter (`scripts/export_state_tables_to_lean.py --write` / `--check`) that imports your live pure-core modules and emits `formal/lean/<Pkg>/Generated.lean`. Prove universal properties via kernel `theorem ... := by decide` (`0 sorry`, `0 admit`, `0` custom `axiom`). Re-run `--write` + `(cd formal/lean && lake build)` whenever a policy/state table changes, and gate CI on `--check` + `lake build`. |
| **Hypothesis** (Python) | Pure-core algebraic invariants, parsers, planners, policy matrices, state transitions | Add `hypothesis` to dev dependencies (`pip install hypothesis` / `pyproject.toml`). | Write `@given(...)` property tests over pure zero-I/O functions asserting idempotency, monotonicity, conservation, round-trip fidelity, and absence of illegal state combinations; run inside `pytest`. |
| **fast-check** (TS/JS) | Framework-free frontend reducers, `requestGen` guards, async/UI chaos | `npm install --save-dev fast-check` (runs with `node --test`, Vitest, or Jest). | Lift complex UI state into pure discriminated-union reducers with zero DOM/React imports, then run `fc.assert(fc.property(...))` over randomized latency, out-of-order responses, `AbortError`, `5xx`/HTML errors, rapid tab/scope switches, and double-submits to prove **zero stuck UI states**. |
| **proptest** (Rust) | Pure-core Rust state machines, codecs, and invariants | Add `proptest = "1"` under `[dev-dependencies]` in `Cargo.toml`. | Define `proptest! { #[test] fn ... }` strategies over transition sequences and data codecs; run with `cargo test`. |
| **AST CI Ratchets** | Preventing architectural regressions across PRs | Pure stdlib scripts in `scripts/` + a committed `scripts/ratchet_baselines.json` ceiling file (zero extra dependencies). | Enforce non-increasing counts for `state-writes`, `json-spreads`, `cross-layer-imports`, `any-baseline`, and `formal-model-sync` (fails when a file in `\* Models:` changes without updating the `.tla` spec or documenting `Model-unchanged: <reason>`). |

**Recommended `.gitignore` entries for local formal caches:**

```gitignore
formal/tla/.cache/
formal/tla/states/
formal/tla/*_TTrace_*
formal/lean/.lake/
```

**Typical verification loop before closing a hardening wave or milestone gate:**

```sh
python3 scripts/run_tlc.py                               # TLA+: all _Fixed PASS & _Buggy* FAIL
python3 scripts/export_state_tables_to_lean.py --check   # Lean: zero drift from live source tables
(cd formal/lean && lake build)                           # Lean: all `decide` theorems compile (0 sorry)
pytest tests/unit/ && npm test                           # Hypothesis + fast-check property & UI chaos
```

---

## 6. Architecture, Coding, Data & UI Best Practices (Recommended / Optional)

These universal software-engineering defaults keep AI-assisted codebases clean, legible, and resilient as they scale:

### Code Structure & Clean Separation of Concerns
- **Strict three-layer separation:** Routes/handlers call services (never run raw DB queries inside HTTP routes); services own business logic; repositories/DAOs own data access.
- **One writer per row family & clear process boundaries:** Prefer one monorepo with clear runtime directories (`apps/api`, `apps/worker`, `apps/admin`, `apps/web`, shared domain kernel) over premature microservice sprawl. Two services should never `UPDATE` the same row family or import each other's runtime internals — communicate via APIs or job queues.
- **No God files — refactor proactively:** Keep modules cohesive and single-responsibility. When a module grows into a multi-domain "God file," split it cleanly along domain/layer boundaries rather than bolting on more handlers.
- **Role-based, intention-revealing naming:** Name modules, functions, and procedures by their explicit architectural role (e.g., `resolve_*`, `derive_*`, `validate_*`, `apply_*`, `*_service`, `*_repository`, `*_gateway`) instead of vague catch-all `utils` / `helpers` / `manager` buckets.
- **Centralized configuration & production-shaped defaults:** Load configuration, brand tokens, model IDs, and thresholds from one centralized config/env layer — never scatter magic constants inline. Fail fast with actionable errors when required production config is missing instead of silently falling back to dev mode.
- **Idempotent APIs:** `GET` never mutates state; use retry-safe `POST`/`PUT` semantics and paginate all list endpoints (`limit`, cursor/`offset`, total count).

### MIT Axiomatic Design — Coupling Review (Optional for Major Refactors)
During major architecture reviews or when untangling a coupled codebase:
1. Build a **Design Matrix** grounded in live imports and state writes: map **Functional Requirements (FRs — rows)** against **Design Parameters (DPs — columns: concrete modules, services, tables, interfaces)**.
2. Reorder topologically and classify:
   - **Diagonal (*Uncoupled*):** Each FR maps cleanly to one DP — hot-swappable and parallelizable.
   - **Lower-triangular (*Decoupled*):** Acyclic dependency order — changes flow downstream predictably.
   - **Full / cyclic (*Coupled*):** Bidirectional tangles — extract minimal interfaces, exclusive state owners, or queues to break cycles without over-fragmenting legitimate cross-cutting infrastructure (logging, auth, telemetry, shared domain types).
3. **Lock the decoupled boundaries:** Once coupled cycles are split into single-owner pure cores and clean write paths, guard them permanently with the **Section 5 verification & CI ratchet toolchain** (TLA+ for concurrent races, Lean 4 `decide` proofs over exported tables, `Hypothesis` / `fast-check` / `proptest` chaos fuzzing, and AST `state-writes` / `cross-layer-imports` ratchets) so coupling never creeps back in.

### Database & Migration Immutability
- **Golden Rule of Migrations:** Never edit a migration that has already been executed in any shared environment — always add a **new** sequentially numbered, idempotent forward migration (`IF NOT EXISTS` / `IF EXISTS`), wrap multi-step writes in explicit transactions, and test on a fresh database before merging.

### Cloud & Pod Resilience, Horizontal Scalability, Checkpointing & Resumability
- **Assume an ephemeral, moving substrate:** Design every containerized / cloud-hosted service assuming pods will restart, rescale, be reassigned, or hit transient network partitions at any moment. Never store authoritative workflow state, rate limits, locks, or in-flight work solely in process RAM or container-local scratch disks.
- **Design for true horizontal scalability:** Keep API pods and workers stateless so adding replicas scales throughput cleanly — avoid sticky in-memory sessions, single-node locks, uncoordinated background cron loops, `N+1` query traps, and unbounded table scans; route heavy work through shared queues and partitioned/indexed storage.
- **Exponential backoff with jitter & bounded retries:** When a downstream API, database, queue, or model endpoint fails or stops responding, never tight-loop retries — use **exponential backoff with jitter**, explicit timeouts, bounded max attempts (honoring `Retry-After` on `429`/`503`), and circuit breakers or dead-letter queues so a degraded dependency never causes retry storms or cascading outages.
- **Durable checkpointing & transactional outbox:** Persist multi-step pipelines, background jobs, and agent runs as durable checkpoints in shared storage (e.g., transactional outbox + worker leases/heartbeats + `SKIP LOCKED`), so a replacement pod automatically reclaims stale leases and resumes cleanly from the last committed step.
- **Idempotent, retry-safe side effects:** Guard every external write, webhook, payment, email, or model call with idempotency keys and compare-and-swap (CAS) state transitions so pod restarts and retries never double-execute or corrupt state.
- **Resumable streams, graceful shutdown & chaos tests:** Support cursor-resumable streams (e.g., SSE with `Last-Event-ID` replay), handle `SIGTERM` cleanly (stop claiming new work, drain active requests, release leases), and verify restart/network-failure recovery with automated fault-injection tests rather than assuming it works.

### Centralized AI Gateway & Cost Attribution (For Apps That Call LLMs)
- Route 100% of production LLM/embedding calls through **one centralized `AIGateway` module** (enforced by an AST CI ratchet) with model IDs and pricing in a single config file.
- Reserve/settle budget in an append-only usage ledger, support an instant runtime `AI_KILL_SWITCH`, tag synthetic/load-test traffic separately, and require low-cardinality `call_kind` + `app_surface` attribution on every call site so AI spend is never opaque.
- For closed-ended judgments (binary safety, routing, rubric scoring), prefer calibrated/low-token classifiers over verbose generative JSON where available.

### Audience-Scoped UI Copy & Visual QA
- **Audience-scoped copy & anti-clutter:** Use plain everyday words on consumer views (never internal jargon), add concise app-specific guidance on technical/admin views, never clutter already-obvious controls, address the user consistently in second person (`You` / `Your`, never mixed `My` / `Your`), and put deeper explanations behind consistent progressive disclosure (`?` popovers, drawers, or an in-app assistant).
- **Render & visually inspect before shipping:** Never ship UI, charts, diagrams, slides, or PDFs based only on source code — render and inspect the real output in a browser or image viewer to catch clipping, overlap, low contrast, or horizontal overflow before delivery.

---

## 7. Engineering Rigor & Anti-Brittleness Rules

- **Fix pre-existing bugs in the active repo:** Never leave a broken import, error-level lint, or discovered defect unfixed inside the active repository regardless of origin — fix it immediately if it impacts current work, otherwise fix right after or card it in SwarmCNS. *(Never edit sibling repos without explicit approval; report external bugs as a note.)*
- **No-masking & no silent fallbacks:** Fail loudly with actionable errors. Never swallow exceptions, return silent `null`/`[]`/`{}` defaults, or return `200 OK` with fake empty payloads when a required dependency, table, file, or artifact is missing. Never hardcode mutable external reality without a clearly named `*_FALLBACK` and a logged `WARNING`.
- **Sweep the entire bug class:** When fixing a defect, inspect all sibling modules and surfaces for the same defect class rather than patching only the reported instance.
- **Verify counts from source:** Recompute counts (files, tests, modules, LOC) from live source — never copy stale numbers from earlier docs or chat replies.
- **LLM output & thinking token hygiene:** Never silently truncate structured LLM outputs — inspect `finish_reason`/`stop_reason` (`MAX_TOKENS`/`length`) and fail or retry loudly rather than parsing half-written JSON. Budget generous headroom for output and reasoning tokens.
- **Categorized tests:** Group tests by category (`unit`, `integration`, `security`, `e2e`, `ai_eval`) and run targeted categories on routine edits; run the full suite on shared-infra changes or milestone gates.

---

## 8. Turn-Boundary Continuity & Human-in-the-Loop Contracts

These turn-end engineering habits prevent doc rot, missed integration ripples, and dropped balls across long multi-agent projects:

1. **Living Docs Sync at Turn End:** Whenever a feature, behavior, API, CLI flag, or config changes, update `docs/000_INDEX.md`, the owning architecture/feature docs, and any user-facing help corpus in the **same turn / card** — never leave docs stale for "later."
2. **Cross-Surface Touchpoint Audit (Fix Now or Card It):** Before finishing any turn or marking a card `done`, check every touchpoint and integration surface affected by your work — APIs, workers, CLIs/MCP tools, UI, auth/RBAC/audit, feature flags, migrations, localization, tests, and docs. Either **apply the required sync fixes now** or **card them immediately in SwarmCNS** with explicit `depends_on` wiring.
3. **Card Every Implied Follow-On (Zero Dropped Balls — 3 Valid Outcomes):** Whenever work you do implies further work (downstream integrations, sibling refactors, deferred edge cases, discovered bugs, or new ideas), **card it durably in SwarmCNS right away** — every item has strictly **three valid outcomes**:
   - **(1) Do it now** (and verify),
   - **(2) Card it durably in SwarmCNS** (active epic with `depends_on`, or `DEFERRED/EPIC_<EEE>_IDE` ideas backlog with searchable `tags` and revisit trigger), or
   - **(3) Explicitly mark it `dropped`** with rationale agreed by the project owner.
   When a deferred idea is promoted into an active epic, close the backlog card natively with `cns/epic.py status <ID> moved --moved-to <TARGET_EPIC>/<TARGET_CARD>` (never delete it) and re-checkpoint.
4. **End Substantial Turns With `## Follow-on tasks (explicit + implied)`:** At the end of any substantial task or subagent report, always include a brief `## Follow-on tasks (explicit + implied)` section listing:
   - (a) explicit next steps or newly carded follow-ons,
   - (b) implied ripple checks (stale caches, sibling call sites, docs/translations/tests needing sync), and
   - (c) any unrelated pre-existing bugs noticed — or explicitly state `None — checked and found no follow-ons`.
   When a coordinator receives a subagent report, every item must be acted on or carded in SwarmCNS so nothing silently drops.
5. **Consolidate Open Tradeoffs Under `## Decisions for you`:** Resolve genuinely yourself first using context, data, and precedent. Surface true judgment calls, spend/external approvals, and tradeoffs in a single numbered `## Decisions for you` section at the end of your reply — each with a concise recommendation. Carry unresolved items forward until answered.
6. **Interrupt Continuity, Phase Handoffs, Tool-Agnostic Launch Prompts & Proactive Automations:**
   - Treat mid-task clarifications or additions as **amendments**, not scope resets — complete the original checklist alongside the addition unless explicitly told to drop it.
   - At major phase boundaries (research/design → implementation → release) or long threads, **checkpoint SwarmCNS (`STATE.md`, `DECISIONS.md`, `CNS_HOME.md`) and start a clean fresh session from files** rather than relying on lossy mid-task chat compaction.
   - **Tool-Agnostic Ready-to-Paste Launch Prompts & Sentinel-Chained Sequencing:** Once planning, epics, or cards are locked and ready to build, proactively output clean, copy-ready fresh-session launch prompt(s) tailored to the user's tool (plain English for Claude Code, Cursor, Codex, Windsurf, Cline, or any IDE/CLI; `/swarm` or `/boost` prefixes when in Antigravity). Keep small tasks in one chat; for large multi-wave roadmaps (`>= 3` epics or distinct major phases), structure 2–3+ fresh prompts chained by `epic.py sentinel` (`READY`/`BLOCKED` + CI verification) alongside an effortless 1-chat override if the user prefers pasting everything into one session.
   - **Proactive IDE-Agnostic Automation Recommendations & Read-Only Executive Chain Watcher:** Proactively suggest recurring automations when valuable — always asking for user approval first, wiring via the native scheduler of the user's tool (Antigravity Automations/`/schedule`, Claude scheduled tasks, OpenClaw cron, GitHub Actions `schedule:`, or local cron/`launchd`), and logging active IDs in `_cns/AUTOMATIONS.md`. When chaining 2–3+ Sentinel chats, offer a strictly **read-only ~10-minute Executive Chain Watcher** (monitoring Sentinels, Board status, epic progress, and CI without touching files or Git, and auto-stopping on final green completion; skip for single standalone swarms). Also suggest Master Orchestrator `epic.py orchestrator tick` watchdogs, community PR/Discussion stewards, and morning `ops due` / `cos_daily_briefing` digests when relevant.

---

## 9. Defensive Safety & Destructive-Ops Guardrails

Add these non-negotiable guardrails to your agent rules so autonomous sessions stay safe:

- **No autonomous deletions:** Agents must never delete files, directories, repositories, database tables/schemas, remote buckets, or git branches (`git branch -D`) without explicit prior human approval. Prefer archiving (`mv` / `git mv`) when approved.
- **Recursive delete safety (even when approved):**
  - Absolute verified paths only — never pass relative paths or generic directory names (`data`, `logs`, `tmp`, `build`, `dist`, `src`, `tests`, `scratch`, `node_modules`) to `rm -r`, `shutil.rmtree`, or `find ... -delete`.
  - Quote and fail on empty: `rm -rf -- "${DIR:?}"` (never unquoted variables or `rm -rf a || rm -rf b` fallback chains).
  - Print the resolved absolute path before deleting, and never target `/`, `~`, `$PWD`, any parent directory, a repo root, or `.git`.
- **No changes outside the active repository:** Sibling and reference repositories are strictly read-only unless explicitly authorized (including `git push`, PRs, or remote API writes).
- **External action approval gate:** Draft/preview and obtain explicit human approval before external side effects — sending emails, editing shared calendars or permissions, opening public issues/PRs, publishing live posts, running billed external APIs, or mutating live cloud/observability infrastructure.
- **Multi-agent shared-checkout Git safety:** Never run unscoped `git stash`, `--autostash`, `git checkout -- <file>`, `git reset`, `--no-verify`, `git config` edits, force-pushes to `main`/`master`, or amends of already-pushed commits. On unrecognized conflicts, back up the file and stop to inspect both sides.

---

## 10. Managing Always-On Rule Context Budgets & Recommended Rule Structure

A common hidden failure mode in AI coding tools (**Antigravity, Grok Build / Cursor, Claude Code, Codex**) is the **fixed context limit on always-on injected rules**:

- Most tools prefix or inject your always-on rules (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, global rules) into every agent session up to a fixed character or token budget.
- **If your always-on rules exceed that budget, rules past the limit are silently truncated or evicted** — and you won't even realize your agents never saw them.

### How to Prevent Silent Rule Eviction
1. **Know your tool's always-on limit & stay comfortably under it:** Check your IDE/CLI's always-on rule size limit and periodically ask your agent to **trim always-on rules without sacrificing quality** (tighten verbose prose into dense, actionable invariants).
2. **Use the 3-Layer Rule Architecture (Always-On Core + Conditional Sub-Rules + Thin Repo `AGENTS.md`):** Keep always-on rules small and split domain-specific playbooks into on-demand conditional rules so they cost **zero always-on tokens** until a task actually triggers them.

### Recommended Global + Sub-Rule Layout (If You Don't Have One Yet)

If you are setting up your agent rules from scratch across multiple projects, this proven 3-layer split keeps every session fast, safe, and free of silent eviction:

#### Layer 1 — Lean Always-On Global Rules *(4–5 small files; injected every turn)*
- **`engineering-rigor-and-honesty.md`** — Fix pre-existing bugs in the active repo; no silent fallbacks or fake empty payloads; end-of-turn touchpoint audit & living-docs sync; card every implied follow-on (3 valid outcomes: do now / card in SwarmCNS / explicitly drop); verify counts from source; sweep the whole bug class; categorized tests; triggers for Spec-First loop, Crucible, Cold-Eye/Align, and Hardening.
- **`git-and-destructive-ops-safety.md`** — No autonomous deletions (files, branches, tables, buckets); recursive-delete safety guardrails; scoped commits only; multi-agent shared-checkout Git safety.
- **`docs-specs-and-repo-conventions.md`** — `docs/` (adopted) vs. `specs/` (active/deferred/complete); `docs/000_INDEX.md` + `docs/000.*` upfront scan; collision-free `NNN_XXX_NAME.md` numbering; internal-only boundary; always-on rule budget hygiene.
- **`multi-agent-handoffs-and-continuity.md`** — Consolidated numbered `## Decisions for you`; mandatory `## Follow-on tasks (explicit + implied)` on substantial turns and subagent reports; interrupt continuity (amend, don't reset scope); clean phase handoffs from files over mid-task compaction.
- **`repo-boundaries.md`** — Active repository only (sibling repos are read-only unless authorized); explicit approval gate before external side effects (emails, public PRs/issues, billed APIs, cloud infra mutations).

#### Layer 2 — Conditional / On-Demand Global Sub-Rules *(0 always-on cost; loaded only when relevant)*
- **`eos-operating-system.md`** — Triggered when creating a repo, installing/upgrading SwarmCNS, or operating inside `_cns/` (install/upgrade commands, capability-gated `claim`/`release`, Owner Inbox, visual Dashboard, and Ideas Backlog promotion sync).
- **`app-architecture-and-resilience.md`** — Triggered when designing/refactoring apps or cloud services (monorepo process boundaries, 3-layer separation, one writer per row family, no God files, role-based naming, centralized config, cloud/pod resilience, horizontal scalability, exponential backoff with jitter, transactional outbox/checkpointing, and MIT Axiomatic Design).
- **`database-and-query-safety.md`** — Triggered when writing SQL migrations or schemas (immutable forward migrations, explicit transactions, fresh-DB testing, least-privilege / RLS checks).
- **`ai-gateway-and-cost-tracking.md`** — Triggered when building/auditing LLM integrations (single `AIGateway`, append-only usage ledger, `AI_KILL_SWITCH`, `call_kind`/`app_surface` attribution, calibrated classifiers over verbose JSON).
- **`ui-copy-and-visual-qa.md`** — Triggered when building/reviewing UIs or visual artifacts (audience-scoped plain English, consistent second-person copy, progressive disclosure, render and visually inspect before delivery).
- **`formal-verification-and-hardening.md`** *(or reusable skill)* — Triggered post-wave or pre-launch (single-owner CAS state machines, discriminated-union frontend reducers, TLA+ with failing `*_Buggy*.cfg`, Lean 4 over exported tables, chaos fuzzing, AST CI ratchets, cold 5-lens audit).

#### Layer 3 — Thin Repo-Local Instructions (`AGENTS.md` / `CLAUDE.md` / `.cursor/rules/`)
- Keep repo-local instructions short and strictly **repo-specific**: runtime environment (Python/Conda/Node), local DB and categorized test commands, repo-specific privacy/gitignore rules, SwarmCNS rehydration order, and 1-line on-demand pointers to `cns/CNS_AGENT_RULES.md`, `cns/EPIC_DEVELOPMENT_DISCIPLINE.md`, and `docs/000.*`.

#### Where These Layers Live Per Tool
| Tool | Layer 1 (Always-On Global) | Layer 2 (On-Demand Conditional) | Layer 3 (Repo-Local) |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/rules/*.md` (`trigger: always_on`) | `~/.gemini/config/rules/*.md` (`trigger: model_decision` + `description:`) & skills | `<repo>/AGENTS.md` |
| **Grok Build (formerly Cursor)** | `.cursor/rules/*.mdc` (`alwaysApply: true`) / User Rules | `.cursor/rules/*.mdc` (`description:` auto-attach or `globs:`) | `<repo>/.cursor/rules/` or `AGENTS.md` |
| **Claude Code** | `~/.claude/CLAUDE.md` *(keep lean)* | Referenced rule files / `.claude/skills/` | `<repo>/CLAUDE.md` |
| **Codex** | Global `AGENTS.md` *(keep lean)* | Skills & explicit on-demand index pointers | `<repo>/AGENTS.md` |

---

## 11. Adapting to Your Team's Existing Conventions

Already have PRDs, RFCs, ADRs, or a `design/` directory? **Keep them.**

- Point card `spec: [...]` paths directly at your existing files (e.g., `spec: [docs/rfcs/014-billing.md]`), or skip `spec:` entirely (`spec: []`) for lightweight tasks.
- Register existing Markdown notes or watchlists as Dashboard streams in `cns/cns_repo_config.yaml` (`kind: markdown_dir` or `kind: markdown_table`) so everything appears together in the SwarmCNS Dashboard without renaming a single file.
- To bring an existing repository into SwarmCNS cleanly without bloating it with historical tickets, use the copy-paste 3-phase onboarding prompt in [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](ADOPT_EXISTING_REPO_PROMPT.md).
