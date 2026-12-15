# Templates, Nested-Loop Blueprints & Optional UI Highlight Decks Handbook

Instantiate proven single-card engineering or research checklists, atomic multi-card dependency graphs, governance mandate presets, and optional offline UI Highlight Decks in SwarmCNS™ using pure YAML with zero code-execution risk.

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

SwarmCNS separates **durable execution state** (the work cards inside an epic's `_cns/work/` directory) from **reusable engineering and research methodologies**. In lightweight core mode, **none** of these layers are required—solo builders can stick to plain `epic.py new` → `claim` → `verify` → `release`. When you want repeatable structure, SwarmCNS ships declarative opt-in building blocks:

- **28 Built-In Card Templates:** Pure-YAML single-card blueprints (`epic.py new --template`) covering architecture Crucibles, formal verification, Cold-Eye reviews, migrations, eval gates, `breakthrough-spike`, `dialectical-panel`, `decision-gate` / Knowledge Factory cards, and the three design-sprint cards (`design-precedent-audit`, `design-direction-portfolio`, `design-pattern-spine`).
- **24 Built-In Loop Blueprints (`19` Engineering + `5` Non-Engineering Verticals):** Atomic multi-card dependency graphs (`epic.py blueprint apply`) that wire entire workflows—from `hardened-epic`, `product-onramp`, `breakthrough-discovery`, `dialectical-panel`, `rigorous-design-loop`, `design-direction-sprint`, `knowledge-curator-loop`, and `evaluator-optimizer` to vertical starter packs (`solo-founder`, `research-desk`, `agency-multi-client`, `operations-triage`, `growth-and-content`)—under a single lock.
- **4 Composable & Bounded-Recursive Starter Workflows:** Pure-YAML workflows (`epic.py workflow list|plan|apply`, `/cns-flow`: `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`) that compose blueprints, named teams, and bounded `loop:` blocks (`max_depth <= 6`, `<= 40` cards, `max_iterations <= 10`, `epic.py loop evaluate`).
- **5 Opt-In Named Agent Teams:** Reusable multi-role rosters (`epic.py teams list|show|enable`: `core_delivery`, `product_discovery`, `program_governance`, `research_lab`, `design_studio`) supporting catalog personas and first-class `human` / `human:<handle>` members or leads.
- **13 Built-In Optional Specialist Personas:** Opt-in SDLC, governance, and discovery personas (`epic.py personas catalog|enable`: `backlog_curator`, `backlog_decomposer`, `breakthrough_strategist`, `codebase_mapper`, `domain_expert`, `product_designer`, `program_manager`, `requirements_analyst`, `researcher`, `scientist`, `security_auditor`, `solutions_architect`, `technical_writer`) with read-only containment where appropriate.
- **9 Built-In Mandate Templates:** Policy Studio governance presets (`cns/mandates.yaml`) bundling 8 operational dials, enforcement modes (`shadow` vs `enforced`), self-improvement ceilings (`L1..L3`), and deterministic AST rules.
- **Optional Zero-CDN UI Highlight Decks:** Single-file offline HTML visual evolution decks (`epic.py showcase build`) compiled strictly on demand for UI-facing epics.

### What Problem It Solves

Re-typing multi-step checklists in chat wastes prompt tokens, causes inconsistent quality bars across agents, and leaves dependency edges half-wired. Meanwhile, repositories that are purely backend, math, or formal verification should never pay screenshot or frontend overhead just because another team ships UI decks.

### Who It Is For

- **Solo builders and Metaswarm coordinators** who want repeatable rigor in one command or Dashboard click.
- **Engineering and security leads** enforcing Policy Studio guardrails (`9 built-in mandate templates`) and fail-closed eval or release gates.
- **Team maintainers** authoring custom repo-local or module YAML workflows without modifying core SwarmCNS Python code.

### Key Mental Model & Core Terms

- **Pure YAML, Zero Code Execution:** Templates and blueprints load strictly via safe YAML parsing with `{{variable}}` regex substitution—never Python code or shell hooks.
- **All-or-Nothing Atomicity:** Applying a blueprint validates required modules, required variables, ID collisions, and dependency acyclicity under a single `epic_lock` before writing any file.
- **Conditional Graph Pruning:** Blueprint cards with `when: "var=value"` (such as `has_ui=true`) are included or skipped cleanly while automatically pruning downstream `depends_on` edges so the graph stays valid.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Hardened Feature Delivery** | Starting a multi-wave user-facing feature in a production repo | `hardened-epic` wires `crucible` → build → `cross-seam-hunt` + `formal-verify` → `cold-eye-align` → `ui-showcase-deck` → `human-gate` atomically |
| **Knowledge Factory Curation** | Auditing stale docs, TTL expiration, or governance drift on a schedule | `knowledge-curator-loop` scans freshness, triages `knowledge-flag`, updates `knowledge-card`, and locks `decision-gate` |
| **Formal Proof & Research Campaigns** | Running multi-agent Lean 4 proofs or falsifiable theory cycles | `lean-proof-campaign` (`lean` module) or `research-discovery` (`theory` module) fans out disjoint leaf cards with zero vacuous proofs |
| **Policy Studio Onboarding** | Setting safe spend, concurrency, and Auto-PR guardrails for a repo | `epic.py mandate templates` applies one of the `9 built-in mandate templates` (`solo-builder`, `oss-maintainer-community`, `full-team-engineering`, etc.) |
| **Team-Specific Repeatable Flows** | Every new REST endpoint needs schema lock, handler build, and RBAC QA | Custom YAML under `cns/templates/blueprints/api-endpoint.yaml` integrates automatically into CLI and Dashboard **`+ Quick Add`** |
| **Offline Visual Stakeholder Review** | Reviewers need to inspect milestone UI states without running a dev server | `epic.py showcase build` embeds screenshots as Base64 data URIs into a zero-CDN HTML deck with keyboard lightbox navigation |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose an engineering team wants to ship a new Checkout Flow with strict verification and an offline visual review deck (`specs/EPIC_001_APP`):

1. **Choose a Governance Mandate Preset:** The maintainer previews `epic.py mandate templates --id oss-maintainer-community --json` to verify its `$30` daily cap, `3`-worker cap, `L2` ceiling, and draft-only Auto-PR setting before activating `cns/mandates.yaml`.
2. **Preview & Apply `hardened-epic` Atomically:** The coordinator runs `epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Checkout Flow" --var has_ui=true --dry-run` to inspect the generated DAG. Confirming `ui-showcase-deck` is included because `has_ui=true`, they re-run without `--dry-run`. Under one `epic_lock`, SwarmCNS writes the linked cards (`crucible` → parallel build → `cross-seam-hunt` + `formal-verify` → `cold-eye-align` → `ui-showcase-deck` → `human-gate`).
3. **Execute & Capture Visual Evidence:** After the `crucible`, build, and `cross-seam-hunt` cards earn `epic.py verify` receipts, the UI agent saves `1440×900` and `390×844` screenshots alongside `captions.json` in `specs/EPIC_001_APP/screenshots/`.
4. **Compile Offline Deck & Close Human Gate:** Running `epic.py showcase build --epic specs/EPIC_001_APP --out .cns-site/showcase-EPIC_001_APP.html` produces a self-contained Base64 slide deck. Reviewers inspect it in any browser (`ArrowLeft`/`ArrowRight` + `T` theme toggle) and approve the `human-gate` card in the Dashboard.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: List and Instantiate Single-Card Templates

Browse built-in, module, and repo-local card templates from the terminal (or Dashboard **`+ Quick Add`** → **`+ From Template`**) and create single cards with `--var`:

```sh
# 1. List all built-in, enabled-module, and repo-local card templates
python3 cns/epic.py template list

# 2. Create a Crucible review card with a custom topic variable
python3 cns/epic.py new S1-01 --epic specs/EPIC_001_APP --template crucible --var topic="Billing API Architecture"

# 3. Create an explicit human approval gate card
python3 cns/epic.py new S3-01 --epic specs/EPIC_001_APP --template human-gate --var gate_name="Production Launch"
```

### Step 2: Preview and Apply Multi-Card Loop Blueprints

Inspect a blueprint definition, dry-run its dependency graph and `when:` conditional pruning, then materialize all cards atomically:

```sh
# 1. List available blueprints and inspect the hardened-epic definition
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint show hardened-epic

# 2. Preview generated cards and dependency links without writing files
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Checkout Flow" --var has_ui=true --dry-run

# 3. Materialize the full blueprint atomically under epic_lock
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Checkout Flow" --var has_ui=true
```

### Step 3: Inspect Built-In Governance Mandate Templates

Review the available Policy Studio presets before configuring `cns/mandates.yaml`:

```sh
# 1. List all 9 mandate templates with enforcement mode, tier, and dials
python3 cns/epic.py mandate templates --json

# 2. Inspect a specific mandate template before activating
python3 cns/epic.py mandate templates --id oss-maintainer-community --json
```

### Step 4: Author Repo-Local or Module Templates *(Optional)*

Place custom pure-YAML templates inside `cns/templates/cards/<slug>.yaml` or `cns/templates/blueprints/<slug>.yaml` (or inside a custom module's `templates/` folder) so `template list`, `blueprint list`, and the Dashboard pick them up automatically:

```yaml
# cns/templates/blueprints/api-endpoint.yaml
name: api-endpoint
title: "API Endpoint Delivery Loop"
description: "Schema design -> Implementation -> Security & contract tests."
vars:
  endpoint: "/v1/items"
cards:
  - key: schema
    stage: S1
    title: "Freeze OpenAPI & validation schema for {{endpoint}}"
    scope: "Define request/response schemas and error codes for {{endpoint}}."
    acceptance: "Schema reviewed and locked."
  - key: impl
    stage: S1
    title: "Implement handler for {{endpoint}}"
    depends_on: [schema]
    scope: "Build endpoint handler with strict input validation."
    acceptance: "Unit and integration tests pass."
  - key: seam_qa
    template: cross-seam-hunt
    stage: S2
    title: "Auth & RBAC cross-seam audit for {{endpoint}}"
    depends_on: [impl]
```

### Step 5: Build Optional Zero-CDN UI Highlight Decks

Save `.png`, `.jpg`, `.jpeg`, `.webp`, or `.gif` screenshots into `<epic>/screenshots/` (optionally accompanied by `captions.json` mapping filenames to `{caption, card_id}`), then compile either a single-epic deck or a full cross-epic visual history deck:

```sh
# 1. Build a UI Highlight Deck for a single epic
python3 cns/epic.py showcase build --epic specs/EPIC_001_UI --out .cns-site/showcase-EPIC_001_UI.html

# 2. Build a chronological visual evolution deck across every UI epic in the repository
python3 cns/epic.py showcase build --history --repo . --out .cns-site/showcase-history.html
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### All 28 Built-In Card Templates

| Template | Default Stage | Module Requirement | Variables (with Defaults) | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `crucible` | `S1` | *(none)* | `topic="Target Architecture"` | Parallel multi-specialist adversarial design, security, and scale review plus Round-2 cross-examination |
| `formal-verify` | `S2` | *(none)* | `target="Core State Machine"` | Surgical TLA+ (`_Buggy`/`_Fixed`), zero-`sorry` Lean 4 decision matrices, fuzzing, and AST ratchets |
| `cold-eye-align` | `S2` | *(none)* | `milestone="Milestone Gate"` | Fresh-context Cold-Eye walkthrough from tracked docs plus spec-vs-code Align check |
| `cross-seam-hunt` | `S2` | *(none)* | `subsystem="Subsystem Boundaries"` | Systematic cross-seam auth, serialization, cache-invalidation, and error-propagation bug hunt |
| `human-gate` | `S3` | *(none)* | `gate_name="Milestone Gate"` | Explicit Project Owner approval gate (sets `awaiting: owner` and `question:`) |
| `visual-qa` | `S2` | *(none)* | `surface="Dashboard Views"` | Headless Chrome `1440x900 @2x` Light & Dark visual verification with zero console errors |
| `ui-showcase-deck` | `S3` | *(none)* | `feature="UI Milestone"` | Opt-in UI Highlight Deck capture (`1440x900`, `390x844`, RTL, `captions.json`) and build card |
| `autoresearch-run` | `EXP` | `experiments` | `wave="1"`, `hypothesis="Candidate Experiment"`, `metric_name="val_loss"`, `metric_direction="min"` | Karpathy-style mechanical-oracle AutoResearch candidate run (`_cns/experiments/ledger.jsonl`) |
| `lean-sorry-fill` | `S2` | *(`lean` recommended)* | `lemma_name="TargetLemma"`, `lean_file="Proofs/TargetLemma.lean"` | Disjoint Lean 4 leaf proof card importing only frozen `*Defs.lean`/`*Stmt.lean` interfaces |
| `lean-audit` | `S3` | *(`lean` recommended)* | `target="GoalTheorem"` | Smart-reviewer Lean 4 soundness, `#print axioms`, anti-vacuity, and dead-branch audit |
| `perf-hotpath-audit` | `S1` | *(none)* | `target="Hot Path"`, `budget_ms="50"` | Profile-first baseline capture and Tier 0/1 algorithmic & I/O speedup audit |
| `perf-rust-jit-eval` | `S2` | *(none)* | `target="Pure-CPU Kernel"` | Tier 2 Rust/JIT evaluation gated on `ast_purity == pure_cpu`, `self_cpu >= 10%`, and owner approval |
| `security-audit-sweep` | `S2` | *(none)* | `target="Core Subsystem"` | Defensive static security audit and bug-class sweep |
| `release-formal-qa` | `REL` | `releases` | `release_tag="v1.0.0"`, `previous_tag="v0.9.0"`, `rollback_plan="Revert release tag..."` | `releases`-module `HEAD`-pinned formal release QA gate |
| `design-brief` | `S1` | *(none)* | `feature="Target Feature"`, `mode="product_workflow"` | `/cns-design` anti-bloat triage (`<30 LOC` skip) and 4-mode design brief |
| `design-multi-critic` | `S1` | *(none)* | `feature="Target Feature"` | Role-matched cold critics (`>=2`: Principal Designer/Architect + First-Time Clueless User) |
| `design-visual-review` | `S2` | *(none)* | `surface="UI Surface"` | Desktop (`1440×900`), Mobile (`390×844`), Light/Dark, and RTL (`ar`/`he`) visual verification |
| `design-precedent-audit` | `S1` | *(none)* | `product="Target Product"`, `surface="Target UI Surface"`, `precedent_source="auto"` *(`auto \| mobbin \| refs_dir \| first_principles`)*, `refs_dir=""` | Read-only precedent lookup (Mobbin when installed, else local refs, else tagged `Judgement:`) plus a code-grounded IA noise audit (`NC-01..NN` cut list) |
| `design-direction-portfolio` | `S1` | *(none)* | `product="Target Product"`, `surface="Target UI Surface"`, `precedent_source="auto"` | One offline interactive HTML portfolio: `Current (Before)` versus 3-4 distinct directions built only from the product's own design tokens, with Light/Dark/RTL toggles |
| `design-pattern-spine` | `S2` | *(none)* | `product="Target Product"`, `surface="Target UI Surface"`, `design_dir="specs/design_sprint"` | Weaves the human-chosen direction across every app view and defines the shared UI primitives and token contract that build cards implement |
| `eval-regression-gate` | `S2` | *(none)* | `eval_suite="evals/run_golden_eval.py"`, `baseline_ref="HEAD~1"` | Fail-closed frozen golden eval quality, p95 latency, and cost regression gate |
| `migration-safety` | `S2` | *(none)* | `migration_name="Schema Migration"` | Expand-contract phasing, lock-timeout/non-blocking indexes, backfill parity, and tested rollback |
| `sre-ops-round` | `S2` | *(none)* | `environment="staging+prod"` | Strictly read-only multi-plane SRE health round quarantining net-new anomalies into `INC-*`/`BUG-*` |
| `decision-gate` | `DEC` | *(none)* | `decision_id="DEC-PENDING"`, `decision_subject="Policy / Architecture Tradeoff"`, `decision_domain="governance"` | Blocking `DEC-*` adjudication gate pinning `awaiting_decision` and `decision_domains` |
| `knowledge-card` | `KFL` | *(none)* | `topic="Knowledge Topic"`, `knowledge_kind="domain_knowledge"`, `valid_until="2027-12-31"`, `ttl_days="90"` | Git-native Knowledge Factory card (`skill`, `domain_knowledge`, or private `data_access`) with `governs` & `supersedes` |
| `knowledge-flag` | `KFL` | *(none)* | `flag_subject="Stale or Candidate Knowledge"`, `knowledge_kind="domain_knowledge"`, `ttl_days="30"` | Review flag for `ttl_expired()`, `stale_governance()`, or candidate Knowledge Factory curation |
| `breakthrough-spike` | `S1` | *(none)* | `problem="Stalled Problem or Open Question"` | Single-card multi-strategy breakthrough cycle for stalled engineering problems, theoretical roadblocks, or repeated `cns rewind` loops |
| `dialectical-panel` | `S1` | *(none)* | `topic="Target Problem..."`, `panel_type="genius_team"`, `moderator="Moderator (Panel Chair)"`, `panelists="..."`, `min_rounds="3"`, `max_rounds="10"` | `3–10` round multi-persona dialectical panel (`>= 3` members, default `5`) with Moderator chair and preserved Panel Notes |

### All 24 Built-In Loop Blueprints (`19` Engineering + `5` Vertical)

| Blueprint | Required Modules | Template Variables (with Defaults) | Card Topology |
| :--- | :--- | :--- | :--- |
| `hardened-epic` | *(none)* | `feature="Core Feature"`, **`has_ui="false"`** *(gate: `ui_deck`)* | `crucible` → parallel build wave → `cross-seam-hunt` + `formal-verify` → `cold-eye-align` → optional `ui-showcase-deck` (`when: has_ui=true`) → `human-gate` |
| `nested-program` | *(none)* | `program="Program Roadmap"`, `sentinel_slug="wave-1-complete"` | Outer Program Loop architecture lock → Wave 1 inner loop → Sentinel emission (`--require-ci --verify-head`) → Wave 2 inner loop → Outer sign-off gate |
| `autoresearch` | `experiments` | `campaign="AutoResearch Campaign"`, `wave="1"`, `metric_name="val_loss"`, `metric_direction="min"` | Baseline & oracle SHA-256 lock → parallel `autoresearch-run` fan-out → ratchet eval → next-wave sentinel |
| `lean-proof-campaign` | `lean` | `goal_theorem="MainTheorem"`, `namespace="Proofs"` | Frozen interface lock → `lean_dag` sync → parallel `lean-sorry-fill` leaves → `lean-audit` reviewers → Assembly + `#print axioms` gate |
| `research-discovery` | `theory` | `topic="Research Hypothesis"` | Falsifiable hypothesis → prior art survey → adversarial critique → proof/simulation → `theory` premise/supersession check → freeze gate |
| `profile-guided-speedup` | *(none)* | `target="Critical Hot Path"`, `budget_ms="10"`, **`include_native_eval="false"`** *(gate: `native_jit_eval`)* | `perf-hotpath-audit` → Tier 1 speedup → conditional `perf-rust-jit-eval` (`when: include_native_eval=true`) → `security-audit-sweep` → benchmark ratchet → `human-gate` |
| `verified-release` | `releases` | `release_tag="v1.0.0"`, `previous_tag="v0.9.0"`, **`has_ui="false"`** *(gate: `visual_qa`)*, `rollback_plan="Revert release tag..."` | Changelog & doc sync → `security-audit-sweep` + conditional `visual-qa` (`when: has_ui=true`) → `cold-eye-align` → `release-formal-qa` → `human-gate` |
| `rigorous-design-loop` | *(none)* | `feature="Target Feature"`, `mode="product_workflow"` *(`visual_ui \| product_workflow \| system_api_data \| redesign_audit`)*, `surface="Target UI Surface"`, **`has_ui="true"`** *(gate: `visual_review`)* | `design-brief` → `design-multi-critic` → scoped build → conditional `design-visual-review` (`when: has_ui=true`) → `cold-eye-align` → `human-gate` |
| `system-redesign-audit` | *(none)* | `system="Target System"`, `mode="redesign_audit"`, `surface="Target UI Surface"`, **`has_ui="false"`** *(gate: `visual_review`)* | `design-brief` → `design-multi-critic` → `cross-seam-hunt` → conditional `design-visual-review` (`when: has_ui=true`) → prioritized remediation plan → `human-gate` *(read-only audit; no code mutation card)* |
| `design-direction-sprint` | *(none)* | `product="Target Product"`, `surface="Target UI Surface"`, `precedent_source="auto"`, `refs_dir=""`, **`include_app_wide_spine="true"`** *(gate: `app_wide_pattern_spine`)*, **`has_ui="true"`** *(gate: `portfolio_visual_qa`)*, `design_dir="specs/design_sprint"` | `design-precedent-audit` → `design-direction-portfolio` → conditional independent `design-visual-review` → owner `human-gate` direction pick → conditional `design-pattern-spine` → owner build-handoff `human-gate` *(no production code change before the pick)* |
| `eval-driven-feature` | *(none)* | `feature="AI Feature"`, `eval_suite="evals/run_golden_eval.py"`, `baseline_ref="HEAD~1"` | Baseline golden eval pin → implementation → `eval-regression-gate` → `cold-eye-align` → `human-gate` |
| `expand-contract-migration` | *(none)* | `migration_name="Schema Migration"` | Expand schema + dual-write → backfill & parity verification → `migration-safety` → contract old column/path → `human-gate` |
| `incident-postmortem-loop` | *(none)* | `environment="production"`, `incident_title="Service Incident"` | `sre-ops-round` → quarantine `INC-*`/`BUG-*` → fix + regression test → blameless postmortem & preventive check → `human-gate` |
| `hygiene-and-docs-sweep` | *(none)* | `scope_label="Repository Hygiene"` | Dependency/CVE audit → dead-code & stale flags → stale evidence check → living-docs & Assistant Knowledge audit → `human-gate` |
| `knowledge-curator-loop` | *(none)* | `scope_label="Knowledge Factory"`, `schedule="0 9 * * 1"`, `decision_id="DEC-KNOWLEDGE-CURATION"` | Scheduled TTL & stale-governance scan → `knowledge-flag` triage → `knowledge-card` curation & supersession → `decision-gate` |
| `evaluator-optimizer` | *(none)* | `artifact="Target Deliverable"`, `rubric_path="eval/rubric.yaml"`, `max_iterations="3"`, `min_score="0.85"` | Bounded generator → declarative weighted rubric evaluator (`cns_bakeoff` / `cns_sim`) → rewind-on-regression loop → monotonic exit `human-gate` |
| `product-onramp` | *(none)* | `product="Target Product"`, **`has_existing_code="true"`**, **`include_security_precheck="true"`** | Conditional `codebase_mapper` (`docs/REPO_MAP.md`) → `requirements_analyst` (Gherkin AC) → `solutions_architect` → parallel `backlog_decomposer` + `security_auditor` → `backlog_curator` → `human-gate` |
| `breakthrough-discovery` | *(none)* | `problem="Hard Problem or Open Research Question"`, `strategy="first_principles_and_blind_generators"`, `blind_workers="3"` | Foundations, Hole & Assumption Ledger → blind parallel `GENERATE` → pre-registered cheap kill tests → ruthless `JUDGE` & `cold-eye-align` → `human-gate` |
| `dialectical-panel` | *(none)* | `topic="Target Problem..."`, `panel_type="genius_team"`, `moderator="Moderator (Panel Chair)"`, `panelists="..."`, `min_rounds="3"`, `max_rounds="10"` | Compose `>= 3` member panel (`default 5`, `genius_team`/`tiger_team`/`user_panel`/`expert_panel`) → `3–10` numbered dialectical rounds → preserve Panel Notes, consensus & dissents → `human-gate` |
| `solo-founder` *(vertical)* | *(none)* | `venture="Venture Name"`, `week="Week 1"` | Weekly strategy brief (`cns digest --strategy`), priority triage, and customer/investor follow-ons (`cns followon`) → `human-gate` |
| `research-desk` *(vertical)* | *(none)* | `topic="Research Topic"`, `horizon="30d"` | Source triage, synthesis memo, citation verification, and open questions → `human-gate` |
| `agency-multi-client` *(vertical)* | *(none)* | `client="Client Name"`, `sprint="Sprint 1"` | Client intake, scoped deliverables, SLA follow-ons, and approval handoff → `human-gate` |
| `operations-triage` *(vertical)* | *(none)* | `queue="Ops Queue"`, `owner="Ops Lead"` | Inbound alert/ticket triage, escalation routing, runbook sync, and post-shift handoff → `human-gate` |
| `growth-and-content` *(vertical)* | *(none)* | `campaign="Campaign Name"`, `channel="Primary Channel"` | Editorial calendar, draft production, review/distribution checklist, and performance follow-ons → `human-gate` |

### When to Pick A vs. B (Overlapping Blueprints & Workflows)

| If Your Goal Is... | Pick This | Why Not the Alternative? |
| :--- | :--- | :--- |
| **Explore an unfamiliar or existing codebase & shape a first backlog** | `product-onramp` *(blueprint)* | Lighter than `full-sdlc-delivery`; stops cleanly at a curated backlog + human gate without running build/QA loops. |
| **Take a feature from discovery through design, hardened delivery, docs & QA** | `full-sdlc-delivery` *(composable workflow)* | Chains `product-onramp` → `rigorous-design-loop` → hardened build + `docs_sync` + `qa_gate` with `core_delivery` team defaults. |
| **Break a hard architecture or research deadlock before writing a spec** | `research-to-spec` *(composable workflow)* | Pairs `breakthrough-discovery` → `dialectical-panel` → spec lock, whereas `breakthrough-discovery` alone ends at candidate judgment. |
| **Debate a high-stakes decision with multiple viewpoints or live human seat** | `dialectical-panel` (`epic.py panel`, `/cns-panel`) | Runs `3–10` moderated rounds where every question must be answered; use `crucible` for single-pass read-only security/scale review. |
| **Iteratively refine a single deliverable against a weighted rubric** | `iterative-refinement-loop` *(workflow)* or `evaluator-optimizer` *(blueprint)* | Use `iterative-refinement-loop` for bounded `loop:` + `on_stall: dialectical-panel` via `epic.py loop evaluate`; use `autoresearch` for metric-driven code sweeps (`modules/experiments`). |
| **Explore several visual directions or overhaul a cluttered IA before building** | `design-direction-sprint` *(blueprint)*, or `design-to-delivery` *(composable workflow)* to continue through build and hardening | `rigorous-design-loop` refines one agreed design; `system-redesign-audit` audits a system without proposing alternatives. Use the sprint when the owner needs to compare directions and pick one first. |
| **Run multi-wave cross-epic coordination with sentinel handoffs** | `nested-program` *(blueprint)* | Designed for multi-wave sentinel handoffs rather than single-epic feature delivery (`hardened-epic`). |

### Composable & Bounded-Recursive Workflows (`4` Starter Workflows) & Named Teams (`5` Teams)

Opt into pure-YAML workflow composition (`epic.py workflow list|show|plan|apply`, `/cns-flow`) and reusable rosters (`epic.py teams list|show|enable`)—every nested `include_workflow:` is cycle-checked and bounded (`max_depth <= 6`, `<= 40` cards, `loop.max_iterations <= 10`):

| Workflow / Team | Kind | Team / Lead | Composition / Roster |
| :--- | :--- | :--- | :--- |
| `research-to-spec` | Composable Workflow | `research_lab` | `breakthrough-discovery` → `dialectical-panel` → spec lock + `plan_gate` |
| `full-sdlc-delivery` | Composable Workflow | `core_delivery` | `product-onramp` → `rigorous-design-loop` → hardened delivery + `docs_sync` + `qa_gate` |
| `iterative-refinement-loop` | Bounded-Recursive Workflow | *(optional)* | Bounded `loop:` (`max_iterations: 3`, `evaluator-optimizer`, `on_stall: dialectical-panel`, driven by `epic.py loop evaluate`) |
| `design-to-delivery` | Composable Workflow | `design_studio` | `design-direction-sprint` → `rigorous-design-loop` → `cross-seam-hunt` → owner delivery sign-off |
| `core_delivery` | Named Agent Team | `solutions_architect` | `solutions_architect`, `requirements_analyst`, `backlog_decomposer`, `security_auditor`, `technical_writer` |
| `product_discovery` | Named Agent Team | `requirements_analyst` | `requirements_analyst`, `domain_expert`, `solutions_architect`, `product_designer`, `backlog_curator` |
| `program_governance` | Named Agent Team | `program_manager` | `program_manager`, `security_auditor`, `backlog_curator`, `technical_writer` |
| `research_lab` | Named Agent Team | `scientist` | `scientist`, `researcher`, `breakthrough_strategist`, `domain_expert` |
| `design_studio` | Named Agent Team | `product_designer` | `product_designer`, `requirements_analyst`, `researcher`, `solutions_architect` |

*(Teams also support first-class `human` / `human:<handle>` members or leads, and Dialectical Panels accept `--human-role observer|member|moderator` and `--turn-mode interactive|autonomous` via `epic.py panel formats|plan|apply`.)*

```sh
# Preview & apply composable workflows, enable named teams, plan panels, or evaluate bounded loops
python3 cns/epic.py teams list
python3 cns/epic.py teams enable core_delivery --dry-run
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Zero-lock lease protocol"
python3 cns/epic.py panel formats --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"
```

### Optional Generic Specialist Personas (`13` Built-In Roles)

Browse and enable built-in SDLC, governance, and discovery personas with `epic.py personas catalog` and `epic.py personas enable <slug>` (each persona supports optional per-card assignment via `--persona <slug>` and composable `researcher` `research_access`):

| Persona Slug | Write Authority | Default Role / Purpose |
| :--- | :--- | :--- |
| `backlog_curator` | Strictly read-only (`allowed_write_paths: []`) | Runs `$0` `epic.py backlog hygiene` and `cns recall` to audit duplicates, broken deps, and stale cards without editing files |
| `backlog_decomposer` | Cards only (`specs/**/_cns/work/*.md`) | Decomposes stories into `<= 5` atomic DAG cards with wired `depends_on` and disjoint `owns_paths` |
| `breakthrough_strategist` | Discovery / reports (`docs/research/**`, `specs/**/reports/**`) | Runs multi-strategy roadblock-breaking, assumption ledgers, and dialectical panel synthesis |
| `codebase_mapper` | `docs/REPO_MAP.md` only | Read-only repository cartographer documenting modules, entrypoints, and test suites |
| `domain_expert` | Docs / specs only (`docs/**`, `specs/**`) | Subject-matter expert reviewing specs, terminology, edge cases, and real-world domain or regulatory constraints |
| `product_designer` | Specs / docs only (`specs/**`, `docs/**`) | Runs multi-direction UI/UX and IA exploration (`design-direction-sprint`) without editing production code |
| `program_manager` | Specs / docs only (`specs/**`, `docs/**`) | Coordinates cross-epic DAGs, sentinel waves, milestones, risks, bulk shifts, and digests |
| `requirements_analyst` | Specs only (`specs/**`) | Synthesizes user journeys, constraints, non-goals, and Gherkin (`Given/When/Then`) acceptance criteria |
| `researcher` | Docs / research notes (`research_access`) | Composable prior-art, literature, and external-evidence research capability |
| `scientist` | Research / specs / papers / experiments | Academic, theoretical, and empirical scientist designing falsifiable hypotheses, proofs, and reproducible experiments |
| `security_auditor` | Strictly read-only (`allowed_write_paths: []`) | Threat-model and trust-boundary audit with zero-diff verification receipt support |
| `solutions_architect` | Docs / specs only (`specs/**`, `docs/**`) | Authors subsystem boundaries, API/data contracts, failure modes, and security posture |
| `technical_writer` | Living docs & scoped evidence (`docs/**`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `docs/i18n/**`, `specs/**/evidence/**`, `specs/**/reports/**`) | Updates living documentation, handbooks, `README.md`, `CHANGELOG.md`, and scoped epic evidence/reports within doc paths |

**Eval-Driven Feature Rule:** Never ship quality-, prompt-, or retrieval-affecting changes without pinning a frozen golden eval dataset (`eval-regression-gate` / `examples/ci/cns-eval-regression-gate.yml`) and verifying score, p95 latency, and cost bounds fail closed.

### Governance Mandate Templates (9 Built-In Presets)

For opt-in Policy Studio governance (`cns/mandates.yaml`), SwarmCNS ships **9 built-in mandate templates** under `framework/cns_templates/mandates/`. Each template pairs **8 operational dials** (`daily_cap_usd`, `spend_cap_hourly_usd`, `max_workers`, `max_waves`, `max_self_heal_retries`, `max_runner_invocations_per_hour`, `max_reflex_wakes_per_minute`, `auto_pr`), an enforcement mode (`shadow` vs `enforced`), a `L1..L3` self-improvement ceiling, and **4–6 deterministic AST rules**:

| Template | Preset Group | Mode / Tier | Daily Cap / Workers / Auto-PR | Target Use Case |
| :--- | :--- | :--- | :--- | :--- |
| `solo-builder` | `guided_primary` | `shadow` / `L1` | `$15` / `2` / `off` | Solo local developers: observe-first safety, code-only L1, draft-only replies |
| `oss-maintainer-community` | `guided_primary` | `enforced` / `L2` | `$30` / `3` / `draft` | Open-source repos with Two-Tier Community triage, Draft Auto-PRs, and PII isolation |
| `full-team-engineering` | `guided_primary` | `enforced` / `L3` | `$75` / `4` / `draft` | Multi-wave engineering teams with L3 spec evolution and cross-model co-sign gates |
| `community-support` | *(browse all)* | `enforced` / `L2` | `$20` / `2` / `off` | Two-Tier GitHub + private support desk with `$0` recall drafts and human send gate |
| `docs-knowledge-factory` | *(browse all)* | `enforced` / `L2` | `$25` / `3` / `draft` | Knowledge Factory (`KFL`), handbook freshness, GraphRAG curation, and 14-locale docs sync |
| `executive-private-backoffice` | *(browse all)* | `enforced` / `L1` | `$20` / `2` / `off` | Private executive, CRM, legal, and finance workflows isolated in `.cns-local/private/policies/` |
| `research-formal-methods` | *(browse all)* | `enforced` / `L2` | `$40` / `4` / `draft` | Lean 4 proofs, TLA+ model checking, and AutoResearch with zero invariant weakening |
| `security-appsec` | *(browse all)* | `enforced` / `L1` | `$25` / `2` / `off` | High-assurance AppSec reviews: human holds on trust boundaries, zero Auto-PRs |
| `sre-operations` | *(browse all)* | `enforced` / `L2` | `$30` / `2` / `draft` | CI/CD & incident response: bounded watch-and-act triage, human gates on deploys/DNS |

### Custom Template Schema, Conditional Cards & Dependency Pruning

- **Conditional inclusion:** Add `when: "var=value"` or `when: "var!=value"` to any blueprint card entry to include it only for matching variable overrides (for example, `when: "has_ui=true"`).
- **Automatic dependency pruning:** When a conditional card is skipped, any downstream `depends_on` entries pointing to its `key` are cleanly omitted so the resulting graph stays valid.
- **Template composition:** Any card inside a blueprint can inherit from a card template via `template: <slug>` and override fields such as `stage`, `title`, or `depends_on`.

### UI Highlight Deck Capabilities (`framework/cns_showcase.py`)

| Feature | Behavior |
| :--- | :--- |
| **Offline Base64 embedding** | Embeds raster images (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`) as Base64 data URIs with zero external CDN links |
| **Keyboard navigation** | Supports `ArrowLeft`, `ArrowRight`, `Home`, `End`, `Esc` (close lightbox), and `T` (Light/Dark theme toggle) |
| **Lightbox & filmstrip** | Click any slide to open a fullscreen zoom lightbox, or jump directly via the bottom filmstrip thumbnails |
| **History filter & metadata** | `--history` mode adds an epic filter bar and displays per-slide badges (`epic_id`, `card_id`, Git `commit_sha`, UTC timestamp) |

### Security & Operational Guarantees

Because templates, blueprints, and screenshot captions can be shared across repositories and contributors, SwarmCNS enforces strict parsing, containment, and output-escaping boundaries by default:

- **Zero code execution in YAML:** Templates load strictly via `cns_config.yaml_safe_load` (`CSafeLoader`/`SafeLoader`) and substitute `{{var}}` placeholders via regex without `eval` or Python format-string attribute traversal.
- **No symlink or path escapes:** Both `cns_blueprints.py` and `cns_showcase.py` refuse symlinks and verify path containment inside approved repository roots.
- **Strict XSS, CSP & JSON escaping:** Showcase decks enforce a strict Content Security Policy (`default-src 'none'; img-src data:; ...`), escape HTML entities, and serialize embedded JSON with `<`, `>`, `&`, `\u2028`, and `\u2029` escaped so untrusted captions can never break out of `<script>` tags.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — Policy Studio, `mandate templates`, Layer `0.5` AI Constitution, and Causal Decision Rollback.
- **[Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md)** — `KFL` cards, `DEC` gates, `knowledge-curator-loop`, and `O(N)` GraphRAG `cns recall`.
- **[CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Partner/investor pipelines, outreach cadences, and private streams.
- **[SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** — How Crucibles, Cold-Eye/Align checks, and Cross-Seam Bug Hunts work in practice.
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** — How to bundle custom card templates and blueprints inside an optional SwarmCNS module.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — Deep dive on the `formal-verify` template's 4-layer verification pyramid.
- **[Optional Modules Reference](../../modules/README.md)** · **[Security Model](../../SECURITY.md)** · **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)**

[↑ Back to Top](#table-of-contents)
