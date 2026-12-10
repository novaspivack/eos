# Templates, Nested-Loop Blueprints & Optional UI Highlight Decks Handbook

This handbook explains how to scaffold proven single-card checklists, atomic multi-card workflow graphs, and optional zero-CDN visual highlight decks in EOS. It is written for both teams adopting repeatable engineering or research loops and power users authoring custom YAML blueprints.

## Table of Contents

1. [Overview & Design Philosophy](#1-overview--design-philosophy)
2. [Built-In Card Templates (`epic.py new --template`)](#2-built-in-card-templates-epicpy-new---template)
3. [Built-In Loop Blueprints (`epic.py blueprint apply`)](#3-built-in-loop-blueprints-epicpy-blueprint-apply)
4. [Built-In Governance Mandate Templates (`epic.py mandate templates`)](#4-built-in-governance-mandate-templates-epicpy-mandate-templates)
5. [Authoring Repo-Local & Module Templates](#5-authoring-repo-local--module-templates)
6. [Optional Zero-CDN UI Highlight Decks (`epic.py showcase build`)](#6-optional-zero-cdn-ui-highlight-decks-epicpy-showcase-build)
7. [Security & Operational Guarantees](#7-security--operational-guarantees)
8. [Related Documentation](#8-related-documentation)

---

## 1. Overview & Design Philosophy

EOS separates **durable execution state** (cards stored in `_eos/work/`) from **reusable engineering and research methodologies**. Instead of re-prompting AI agents with long checklists in every new epic, EOS ships pure-YAML card templates and multi-card loop blueprints that materialize validated dependency graphs in a single atomic command.

This separation keeps workflows consistent across solo developers, multi-IDE Metaswarms, and automated CI checks. Pure backend, math, or formal verification repositories get repeatable rigor with zero extra overhead, while UI-facing projects can generate self-contained offline visual evolution decks on demand.

- **Pure YAML, zero code execution:** Templates contain only declarative YAML fields and `{{variable}}` substitutions — never Python code or shell execution hooks.
- **All-or-nothing atomicity:** Applying a blueprint validates required modules, required variables, card ID collisions, and dependency-graph acyclicity under a single `epic_lock` before writing any file.
- **Opt-in UI Highlight Decks:** Visual showcase decks are built only when you run `epic.py showcase build`, so non-UI repositories carry zero screenshot or HTML overhead.

[↑ Back to Top](#table-of-contents)

---

## 2. Built-In Card Templates (`epic.py new --template`)

A **card template** pre-populates a single work card's stage, tags, metadata, scope checklist, and acceptance criteria for a recurring engineering or research practice. Using templates saves prompt tokens and ensures every team member and coding agent follows the same quality bar.

You can list templates from the terminal, pass `--template` to `epic.py new`, or select **`+ Quick Add`** → **`+ From Template`** inside the local EOS Dashboard.

```sh
# 1. List all built-in, enabled-module, and repo-local card templates
python3 eos/epic.py template list

# 2. Create a Crucible review card with a custom topic variable
python3 eos/epic.py new S1-01 --epic specs/EPIC_001_APP --template crucible --var topic="Billing API Architecture"

# 3. Create an explicit human approval gate card
python3 eos/epic.py new S3-01 --epic specs/EPIC_001_APP --template human-gate --var gate_name="Production Launch"
```

### All 23 Built-In Card Templates

| Template | Default Stage | Module Requirement | Variables (with Defaults) | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `crucible` | `S1` | *(none)* | `topic="Target Architecture"` | Parallel multi-specialist adversarial design, security, and scale review plus Round-2 cross-examination |
| `formal-verify` | `S2` | *(none)* | `target="Core State Machine"` | Surgical TLA+ (`_Buggy`/`_Fixed`), zero-`sorry` Lean 4 decision matrices, fuzzing, and AST ratchets |
| `cold-eye-align` | `S2` | *(none)* | `milestone="Milestone Gate"` | Fresh-context Cold-Eye walkthrough from tracked docs plus spec-vs-code Align check |
| `cross-seam-hunt` | `S2` | *(none)* | `subsystem="Subsystem Boundaries"` | Systematic cross-seam auth, serialization, cache-invalidation, and error-propagation bug hunt |
| `human-gate` | `S3` | *(none)* | `gate_name="Milestone Gate"` | Explicit Project Owner approval gate (sets `awaiting: owner` and `question:`) |
| `visual-qa` | `S2` | *(none)* | `surface="Dashboard Views"` | Headless Chrome `1440x900 @2x` Light & Dark visual verification with zero console errors |
| `ui-showcase-deck` | `S3` | *(none)* | `feature="UI Milestone"` | Opt-in UI Highlight Deck capture (`1440x900`, `390x844`, RTL, `captions.json`) and build card |
| `autoresearch-run` | `EXP` | `experiments` | `wave="1"`, `hypothesis="Candidate Experiment"`, `metric_name="val_loss"`, `metric_direction="min"` | Karpathy-style mechanical-oracle AutoResearch candidate run (`_eos/experiments/ledger.jsonl`) |
| `lean-sorry-fill` | `S2` | *(`lean` recommended)* | `lemma_name="TargetLemma"`, `lean_file="Proofs/TargetLemma.lean"` | Disjoint Lean 4 leaf proof card importing only frozen `*Defs.lean`/`*Stmt.lean` interfaces |
| `lean-audit` | `S3` | *(`lean` recommended)* | `target="GoalTheorem"` | Smart-reviewer Lean 4 soundness, `#print axioms`, anti-vacuity, and dead-branch audit |
| `perf-hotpath-audit` | `S1` | *(none)* | `target="Hot Path"`, `budget_ms="50"` | Profile-first baseline capture and Tier 0/1 algorithmic & I/O speedup audit |
| `perf-rust-jit-eval` | `S2` | *(none)* | `target="Pure-CPU Kernel"` | Tier 2 Rust/JIT evaluation gated on `ast_purity == pure_cpu`, `self_cpu >= 10%`, and owner approval |
| `security-audit-sweep` | `S2` | *(none)* | `target="Core Subsystem"` | Defensive static security audit and bug-class sweep |
| `release-formal-qa` | `REL` | `releases` | `release_tag="v1.0.0"`, `previous_tag="v0.9.0"`, `rollback_plan="Revert release tag..."` | `releases`-module `HEAD`-pinned formal release QA gate |
| `design-brief` | `S1` | *(none)* | `feature="Target Feature"`, `mode="product_workflow"` | `/eos-design` anti-bloat triage (`<30 LOC` skip) and 4-mode design brief |
| `design-multi-critic` | `S1` | *(none)* | `feature="Target Feature"` | Role-matched cold critics (`>=2`: Principal Designer/Architect + First-Time Clueless User) |
| `design-visual-review` | `S2` | *(none)* | `surface="UI Surface"` | Desktop (`1440×900`), Mobile (`390×844`), Light/Dark, and RTL (`ar`/`he`) visual verification |
| `eval-regression-gate` | `S2` | *(none)* | `eval_suite="evals/run_golden_eval.py"`, `baseline_ref="HEAD~1"` | Fail-closed frozen golden eval quality, p95 latency, and cost regression gate |
| `migration-safety` | `S2` | *(none)* | `migration_name="Schema Migration"` | Expand-contract phasing, lock-timeout/non-blocking indexes, backfill parity, and tested rollback |
| `sre-ops-round` | `S2` | *(none)* | `environment="staging+prod"` | Strictly read-only multi-plane SRE health round quarantining net-new anomalies into `INC-*`/`BUG-*` |
| `decision-gate` | `DEC` | *(none)* | `decision_id="DEC-PENDING"`, `decision_subject="Policy / Architecture Tradeoff"`, `decision_domain="governance"` | Blocking `DEC-*` adjudication gate pinning `awaiting_decision` and `decision_domains` |
| `knowledge-card` | `KFL` | *(none)* | `topic="Knowledge Topic"`, `knowledge_kind="domain_knowledge"`, `valid_until="2027-12-31"`, `ttl_days="90"` | Git-native Knowledge Factory card (`skill`, `domain_knowledge`, or private `data_access`) with `governs` & `supersedes` |
| `knowledge-flag` | `KFL` | *(none)* | `flag_subject="Stale or Candidate Knowledge"`, `knowledge_kind="domain_knowledge"`, `ttl_days="30"` | Review flag for `ttl_expired()`, `stale_governance()`, or candidate Knowledge Factory curation |

[↑ Back to Top](#table-of-contents)

---

## 3. Built-In Loop Blueprints (`epic.py blueprint apply`)

A **loop blueprint** instantiates an entire multi-stage graph of connected cards in one step, complete with wired `depends_on` edges and stage progression. Blueprints let you spin up proven methodologies — such as a hardened feature delivery loop or a Lean 4 proof campaign — without manually wiring dependencies card by card.

Preview any blueprint's cards and dependency topology with `--dry-run` before writing files to disk, or apply them interactively from the Dashboard's **`+ Quick Add`** → **Blueprint Quick-Apply** modal.

```sh
# 1. List available blueprints and inspect the hardened-epic definition
python3 eos/epic.py blueprint list
python3 eos/epic.py blueprint show hardened-epic

# 2. Preview generated cards and dependency links without writing files
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Checkout Flow" --var has_ui=true --dry-run

# 3. Materialize the full blueprint atomically under epic_lock
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Checkout Flow" --var has_ui=true
```

### All 14 Built-In Loop Blueprints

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
| `eval-driven-feature` | *(none)* | `feature="AI Feature"`, `eval_suite="evals/run_golden_eval.py"`, `baseline_ref="HEAD~1"` | Baseline golden eval pin → implementation → `eval-regression-gate` → `cold-eye-align` → `human-gate` |
| `expand-contract-migration` | *(none)* | `migration_name="Schema Migration"` | Expand schema + dual-write → backfill & parity verification → `migration-safety` → contract old column/path → `human-gate` |
| `incident-postmortem-loop` | *(none)* | `environment="production"`, `incident_title="Service Incident"` | `sre-ops-round` → quarantine `INC-*`/`BUG-*` → fix + regression test → blameless postmortem & preventive check → `human-gate` |
| `hygiene-and-docs-sweep` | *(none)* | `scope_label="Repository Hygiene"` | Dependency/CVE audit → dead-code & stale flags → stale evidence check → living-docs & Assistant Knowledge audit → `human-gate` |
| `knowledge-curator-loop` | *(none)* | `scope_label="Knowledge Factory"`, `schedule="0 9 * * 1"`, `decision_id="DEC-KNOWLEDGE-CURATION"` | Scheduled TTL & stale-governance scan → `knowledge-flag` triage → `knowledge-card` curation & supersession → `decision-gate` |

**Eval-Driven Feature Rule:** Never ship quality-, prompt-, or retrieval-affecting changes without pinning a frozen golden eval dataset (`eval-regression-gate` / `examples/ci/eos-eval-regression-gate.yml`) and verifying score, p95 latency, and cost bounds fail closed.

[↑ Back to Top](#table-of-contents)

---

## 4. Built-In Governance Mandate Templates (`epic.py mandate templates`)

For opt-in Policy Studio governance (`eos/mandates.yaml`), EOS ships **9 built-in mandate templates** under `framework/eos_templates/mandates/`. Each template pairs **8 operational dials** (`daily_cap_usd`, `spend_cap_hourly_usd`, `max_workers`, `max_waves`, `max_self_heal_retries`, `max_runner_invocations_per_hour`, `max_reflex_wakes_per_minute`, `auto_pr`), an enforcement mode (`shadow` vs `enforced`), a `L1..L3` self-improvement ceiling, and **4–6 deterministic AST rules**.

```sh
# 1. List all 9 mandate templates with enforcement mode, tier, and dials
python3 eos/epic.py mandate templates --json

# 2. Inspect a specific mandate template before activating
python3 eos/epic.py mandate templates --id oss-maintainer-community --json
```

| Template | Preset Group | Mode / Tier | Daily Cap / Workers / Auto-PR | Target Use Case |
| :--- | :--- | :--- | :--- | :--- |
| `solo-builder` | `guided_primary` | `shadow` / `L1` | `$15` / `2` / `off` | Solo local developers: observe-first safety, code-only L1, draft-only replies |
| `oss-maintainer-community` | `guided_primary` | `enforced` / `L2` | `$30` / `3` / `draft` | Open-source repos with Two-Tier Community triage, Draft Auto-PRs, and PII isolation |
| `full-team-engineering` | `guided_primary` | `enforced` / `L3` | `$75` / `4` / `draft` | Multi-wave engineering teams with L3 spec evolution and cross-model co-sign gates |
| `community-support` | *(browse all)* | `enforced` / `L2` | `$20` / `2` / `off` | Two-Tier GitHub + private support desk with `$0` recall drafts and human send gate |
| `docs-knowledge-factory` | *(browse all)* | `enforced` / `L2` | `$25` / `3` / `draft` | Knowledge Factory (`KFL`), handbook freshness, GraphRAG curation, and 14-locale docs sync |
| `executive-private-backoffice` | *(browse all)* | `enforced` / `L1` | `$20` / `2` / `off` | Private executive, CRM, legal, and finance workflows isolated in `.eos-local/private/policies/` |
| `research-formal-methods` | *(browse all)* | `enforced` / `L2` | `$40` / `4` / `draft` | Lean 4 proofs, TLA+ model checking, and AutoResearch with zero invariant weakening |
| `security-appsec` | *(browse all)* | `enforced` / `L1` | `$25` / `2` / `off` | High-assurance AppSec reviews: human holds on trust boundaries, zero Auto-PRs |
| `sre-operations` | *(browse all)* | `enforced` / `L2` | `$30` / `2` / `draft` | CI/CD & incident response: bounded watch-and-act triage, human gates on deploys/DNS |

[↑ Back to Top](#table-of-contents)

---

## 5. Authoring Repo-Local & Module Templates

You can define project-specific templates and blueprints in plain YAML without modifying core EOS code. Custom templates are automatically discovered by `epic.py template list`, `epic.py blueprint list`, and the Dashboard **`+ Quick Add`** dialog.

Place repo-local YAML definitions under your repository's `eos/templates/` directory (or inside a custom module's `templates/` folder):

- **Card templates:** `eos/templates/cards/<slug>.yaml`
- **Loop blueprints:** `eos/templates/blueprints/<slug>.yaml`

### Example Repo-Local Blueprint (`eos/templates/blueprints/api-endpoint.yaml`)

```yaml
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

### Conditional Cards & Schema Rules

- **Conditional inclusion:** Add `when: "var=value"` or `when: "var!=value"` to any blueprint card entry to include it only for matching variable overrides (for example, `when: "has_ui=true"`).
- **Automatic dependency pruning:** When a conditional card is skipped, any downstream `depends_on` entries pointing to its `key` are cleanly omitted so the resulting graph stays valid.
- **Template composition:** Any card inside a blueprint can inherit from a card template via `template: <slug>` and override fields such as `stage`, `title`, or `depends_on`.

[↑ Back to Top](#table-of-contents)

---

## 6. Optional Zero-CDN UI Highlight Decks (`epic.py showcase build`)

For UI-facing epics, EOS can compile verified screenshots into a single-file offline **UI Highlight Deck** that works in any browser with zero internet access. Reviewers and teammates can step through every milestone visually without running a local dev server.

Save PNG/WebP/JPEG/GIF screenshots into `<epic>/screenshots/` (and optionally include a `captions.json` mapping filenames to `{caption, card_id}`), then run `epic.py showcase build`:

```sh
# 1. Build a UI Highlight Deck for a single epic
python3 eos/epic.py showcase build --epic specs/EPIC_001_UI --out .eos-site/showcase-EPIC_001_UI.html

# 2. Build a chronological visual evolution deck across every UI epic in the repository
python3 eos/epic.py showcase build --history --repo . --out .eos-site/showcase-history.html
```

### Built-In Highlight Deck Capabilities

| Feature | Behavior |
| :--- | :--- |
| **Offline Base64 embedding** | Embeds raster images (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`) as Base64 data URIs with zero external CDN links |
| **Keyboard navigation** | Supports `ArrowLeft`, `ArrowRight`, `Home`, `End`, `Esc` (close lightbox), and `T` (Light/Dark theme toggle) |
| **Lightbox & filmstrip** | Click any slide to open a fullscreen zoom lightbox, or jump directly via the bottom filmstrip thumbnails |
| **History filter & metadata** | `--history` mode adds an epic filter bar and displays per-slide badges (`epic_id`, `card_id`, Git `commit_sha`, UTC timestamp) |

[↑ Back to Top](#table-of-contents)

---

## 7. Security & Operational Guarantees

Because templates, blueprints, and screenshot captions can be shared across repositories and contributors, EOS enforces strict parsing, containment, and output-escaping boundaries by default.

- **Zero code execution in YAML:** Templates load strictly via `eos_config.yaml_safe_load` (`CSafeLoader`/`SafeLoader`) and substitute `{{var}}` placeholders via regex without `eval` or Python format-string attribute traversal.
- **No symlink or path escapes:** Both `eos_blueprints.py` and `eos_showcase.py` refuse symlinks and verify path containment inside approved repository roots.
- **Strict XSS, CSP & JSON escaping:** Showcase decks enforce a strict Content Security Policy (`default-src 'none'; img-src data:; ...`), escape HTML entities, and serialize embedded JSON with `<`, `>`, `&`, `\u2028`, and `\u2029` escaped so untrusted captions can never break out of `<script>` tags.

[↑ Back to Top](#table-of-contents)

---

## 8. Related Documentation

- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — Policy Studio, `mandate templates`, Layer `0.5` AI Constitution, and Causal Decision Rollback.
- **[Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md)** — `KFL` cards, `DEC` gates, `knowledge-curator-loop`, and `O(N)` GraphRAG `eos recall`.
- **[EOS Best Practices Handbook](EOS_BEST_PRACTICES_HANDBOOK.md)** — How Crucibles, Cold-Eye/Align checks, and Cross-Seam Bug Hunts work in practice.
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** — How to bundle custom card templates and blueprints inside an optional EOS module.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — Deep dive on the `formal-verify` template's 4-layer verification pyramid.
- **[Optional Modules Reference](../../modules/README.md)** · **[Security Model](../../SECURITY.md)** · **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)**

[↑ Back to Top](#table-of-contents)
