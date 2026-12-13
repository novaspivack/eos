# Composable Workflows, Named Teams, Specialist Personas & Hybrid Panels Handbook

An operational guide to SwarmCNS™'s four **100% opt-in** orchestration layers — **Specialist Personas**, **Named Agent Teams**, **Hybrid Dialectical Panels**, and **Composable & Bounded-Recursive Workflows** — built for teams that want role-scoped specialization, live human-in-the-loop governance, and repeatable multi-stage DAGs without adding overhead to solo or lightweight workflows.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

SwarmCNS's lightweight core (`epic.py new` → `claim` → `verify` → `release`) works out of the box with zero roles, zero teams, zero workflows, and zero configuration files. **Nothing in this handbook is required to run SwarmCNS.**

When a project grows beyond a single developer or simple task loop, you can selectively adopt up to four composable layers without rewriting existing cards or epics:

1. **Specialist Personas (`13` built-in):** Opt-in read-only or doc-scoped roles (such as security auditing, architecture, product design, requirements, research, or technical writing) with mechanical file-write containment.
2. **Named Agent Teams (`5` built-in + first-class human seats):** Reusable team rosters that group specialist personas alongside live `human` or `human:<handle>` leads and members.
3. **Hybrid Dialectical Panels (`/cns-panel`):** Structured `3–10` round multi-perspective deliberations mixing catalog personas, ad-hoc lenses, and live human participants under explicit Moderator rules.
4. **Composable & Bounded-Recursive Workflows (`/cns-flow`):** Pure-YAML multi-stage DAGs (`include_workflow:`) with cycle/depth caps, deterministic `loop:` exit contracts (`epic.py loop evaluate`), and `$0` methodology routing.

### Mental Model: Lightweight Core vs. 4 Opt-In Layers

| Layer | Core Purpose | Opt-In Surface | When to Use | When to Stay in Simple Mode |
| :--- | :--- | :--- | :--- | :--- |
| **Lightweight Core (Default)** | Atomic claims, file ownership, verification receipts, and checkpointing | Built-in (`epic.py new`, `claim`, `verify`, `release`) | Bug fixes, solo features, tight iterations, and single-agent sessions | Default for 90% of day-to-day coding tasks |
| **Layer 1: Specialist Persona** | Scopes one card or session to a non-code or read-only specialty with enforced `allowed_write_paths` | `epic.py personas enable <slug>` or `--persona <slug>` | Security reviews, specs, research spikes, docs sync, or repo mapping | Small code tasks where one coding agent handles code + tests directly |
| **Layer 2: Named Agent Team** | Bundles a cohesive roster (AI specialists + `human:<handle>` seats) as a reusable default for an epic or workflow | `epic.py teams enable <slug>` or `team: <slug>` | Multi-role product discovery, SDLC delivery, R&D labs, or cross-epic governance | Ad-hoc 1–2 card epics where team attribution adds no clarity |
| **Layer 3: Dialectical Panel** | Runs `3–10` moderated rounds across `>= 3` seats (catalog, ad-hoc, and/or live human) to stress-test hard choices | `/cns-panel` or `epic.py panel apply` | Architectural forks, Tiger Team crises, board/management reviews, or UX panels | Straightforward decisions settled in a single spec or `DEC-*` note |
| **Layer 4: Composable Workflow** | Expands nested pure-YAML DAGs (`include_workflow:`) and bounded `loop:` gates into dependency-wired SwarmCNS cards | `/cns-flow` or `epic.py workflow apply` | Repeatable multi-stage pipelines (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`) | One-off features where `epic.py new` (2–5 manual cards) is faster |

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

- **Enforcing read-only security and architecture separation:** Enable `security_auditor` (`allowed_write_paths: []`) and `solutions_architect` (`specs/**`, `docs/**`) so review agents are mechanically blocked from editing application source files across `claim`, `release`, PR Proof, and Autopilot.
- **Onboarding an existing codebase cleanly:** Run `product-onramp` so `codebase_mapper` creates a bounded `docs/REPO_MAP.md` (`<= 128 KiB`, automatically excerpted in `epic.py brief` unless `--no-repo-map` is passed), `requirements_analyst` writes Gherkin criteria, and `backlog_decomposer` produces `<= 5` atomic DAG cards per story.
- **Keeping humans in the loop without Autopilot interference:** Seat `human:alice` as Team Lead or Dialectical Panel Moderator; SwarmCNS automatically populates `awaiting: alice` and `awaiting_kind: manual_action` on human-owned steps so Autopilot never simulates or overrides human turns.
- **Stress-testing high-stakes decisions with diverse viewpoints:** Launch a `genius_team`, `tiger_team`, `user_panel`, `management_team`, `board_of_directors`, or `expert_panel` session for `3–10` rounds, mixing catalog personas, simulated consumer/thinker lenses, and live human answers before locking a spec.
- **Automating bounded refinement without runaway token loops:** Use `iterative-refinement-loop` (`max_iterations: 3`, `Green` budget zone required) and `epic.py loop evaluate` so stalled iterations escalate cleanly to a `dialectical-panel` instead of repeating failing patches.

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose a team needs to design, stress-test, and ship a new multi-tenant rate limiter on an existing repository.

1. **Discover and enable the right team (`$0`):** List available teams and enable `research_lab` for the discovery phase, then attach `core_delivery` for implementation.
2. **Convene a Hybrid Dialectical Panel (`/cns-panel`):** Run a 5-seat `tiger_team` (`solutions_architect`, `security_auditor`, `domain_expert`, an ad-hoc `SRE Load Engineer`, and `human:lead` as interactive `moderator`) for 4 numbered rounds. In each round, the human moderator answers open tradeoff questions and issues the binding ruling on token-bucket state storage.
3. **Preview and apply `research-to-spec` (`/cns-flow`):** Run `epic.py workflow plan research-to-spec` to inspect the expanded DAG (`breakthrough-discovery` → `dialectical-panel` → `spec_lock` → `plan_gate`), then materialize the cards under `epic_lock` with `epic.py workflow apply`.
4. **Hand off to `full-sdlc-delivery`:** Once `plan_gate` passes, apply `full-sdlc-delivery` (`product-onramp` → `rigorous-design-loop` → `cross-seam-hunt` → `docs_sync` → `qa_gate`), keeping `technical_writer` scoped strictly to docs and `security_auditor` strictly read-only.
5. **Escalate any stalled refinement deterministically:** If a performance optimization sub-loop stalls after 3 iterations, `epic.py loop evaluate <CARD> --stalled` routes it cleanly into `dialectical-panel` rather than burning budget.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Browse and Opt Into Specialist Personas (`13` Built-In)

Inspect the catalog first (100% read-only), review a persona's `allowed_write_paths` and model tier, and enable only the roles you want in `cns/cns_repo_config.yaml`:

```bash
# List all 13 built-in specialist personas (plus any repo-local personas)
python3 cns/epic.py personas catalog

# Inspect a specific persona definition and containment rules
python3 cns/epic.py personas show security_auditor

# Preview enabling a persona before writing cns/cns_repo_config.yaml
python3 cns/epic.py personas enable researcher --research-access related_repos --dry-run

# Enable one specialist (or pass 'all' to enable the full catalog)
python3 cns/epic.py personas enable security_auditor
python3 cns/epic.py personas enable researcher --research-access local_only

# Disable a configured persona later if no longer needed
python3 cns/epic.py personas disable security_auditor
```

> **Note:** Inside the SwarmCNS source repository itself, substitute `python3 framework/epic.py` for `python3 cns/epic.py`.

### Step 2: Inspect and Enable a Named Agent Team (with Optional Human Seats)

Named Teams let you enable a cohesive set of catalog personas in one step and attach a default team roster to epics, workflows, or individual steps:

```bash
# List the 5 built-in teams (and any custom teams under cns/templates/teams/)
python3 cns/epic.py teams list

# Inspect a team's lead, members, and default workflow
python3 cns/epic.py teams show core_delivery

# Enable all catalog personas referenced by a team (preview first with --dry-run)
python3 cns/epic.py teams enable core_delivery --dry-run
python3 cns/epic.py teams enable core_delivery

# Attach a team when initializing an epic
python3 cns/epic.py init-epic --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Rate Limiter" --team core_delivery
```

### Step 3: Run a Hybrid Dialectical Panel (or `/cns-panel`)

Use `epic.py panel` to inspect formats, preview the generated cards, and materialize a multi-round panel into an epic with an explicit live human participation role:

```bash
# List all 6 panel archetypes, 7 built-in formats, human roles, and turn modes
python3 cns/epic.py panel formats

# Preview a 5-round Tiger Team panel where a live human participates as Moderator
python3 cns/epic.py panel plan --topic "Multi-tenant rate limiter state store" --type tiger_team --format open_dialectic --human-role moderator --turn-mode interactive --rounds 5 --epic specs/EPIC_001_APP

# Apply the panel cards atomically and auto-enable referenced catalog personas
python3 cns/epic.py panel apply --topic "Multi-tenant rate limiter state store" --type tiger_team --format open_dialectic --human-role moderator --turn-mode interactive --rounds 5 --epic specs/EPIC_001_APP --enable-personas
```

In interactive AI chat, invoke `/cns-panel` directly to run the moderated `3–10` round dialectic visibly in-thread before persisting Panel Notes and action cards.

### Step 4: Preview and Apply Composable Workflows (`/cns-flow`)

Always run `workflow plan` (or `workflow apply --dry-run`) to inspect the expanded card DAG, dependencies, team inheritance, and depth bounds before writing cards:

```bash
# List available composable workflows (omit blueprint fallbacks with --workflows-only)
python3 cns/epic.py workflow list --workflows-only

# Inspect a starter workflow YAML structure
python3 cns/epic.py workflow show full-sdlc-delivery

# Preview the expanded DAG with variable overrides and a team override
python3 cns/epic.py workflow plan full-sdlc-delivery --epic specs/EPIC_001_APP --var product="Billing API" --var feature="Usage Quotas" --team core_delivery

# Dry-run apply first, then materialize atomically under epic_lock
python3 cns/epic.py workflow apply full-sdlc-delivery --epic specs/EPIC_001_APP --var product="Billing API" --var feature="Usage Quotas" --dry-run
python3 cns/epic.py workflow apply full-sdlc-delivery --epic specs/EPIC_001_APP --var product="Billing API" --var feature="Usage Quotas" --enable-personas

# Design-led UI/UX work: direction sprint -> owner pick -> design loop -> hardening -> sign-off
python3 cns/epic.py workflow plan design-to-delivery --epic specs/EPIC_001_APP --var product="Billing API" --var feature="Usage Quotas" --var surface="Quota Dashboard" --team design_studio
```

### Step 5: Evaluate Bounded Loops and `$0` Methodology Recommendations

Track bounded loop outcomes deterministically and query the `$0` offline recommender whenever a card hits a wall or needs structured guidance:

```bash
# Record a passing loop exit contract
python3 cns/epic.py loop evaluate S3-02 --epic specs/EPIC_001_APP --passed --reason "Rubric score 0.91 with 0 P0/P1 findings"

# Or record a stalled iteration to trigger bounded escalation (e.g. dialectical-panel)
python3 cns/epic.py loop evaluate S3-02 --epic specs/EPIC_001_APP --stalled --reason "Score plateaued at 0.72 across 3 iterations"

# Browse indexed methodologies or get $0 recommendations for a card/roadblock
python3 cns/epic.py methodology list --kind composable_workflow
python3 cns/epic.py methodology recommend --epic specs/EPIC_001_APP --card S1-03 "intermittent deadlock under concurrent claims"
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### 5.1 The `13` Opt-In Specialist Personas & Read-Only Containment

All 13 built-in personas in `framework/cns_templates/personas/*.yaml` set `can_edit_code: false`. File-write containment is enforced mechanically across `claim`, `release`, `epic.py check-pr`, and Autopilot via `is_safe_non_code_path()` in `framework/cns_security.py`, and the assigned `persona` slug is bound inside `canonical_card_execution_hash()`.

| Persona Slug | Role | `can_edit_code` | `allowed_write_paths` | Recommended Tier | Key Behavioral Contract |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `backlog_curator` | `curator` | `false` | `[]` (strictly zero writes) | `low` | Runs `$0` `epic.py backlog hygiene` and `cns recall` to flag duplicates, stale items, missing AC, and broken DAG links |
| `backlog_decomposer` | `planner` | `false` | `["specs/**/_cns/work/*.md"]` | `standard` | Breaks approved stories into `<= 5` atomic, dependency-wired cards with disjoint `owns_paths` |
| `breakthrough_strategist` | `strategist` | `false` | `["docs/research/**", "specs/**/reports/**"]` | `frontier` | Runs Discovery (4-bin foundations, Assumption Ledger, kill tests), Scientific Debugging, or Innovation novelty checks (`composable_capability: true`) |
| `codebase_mapper` | `mapper` | `false` | `["docs/REPO_MAP.md"]` | `standard` | Documents modules, entrypoints, configs, and test suites strictly in `docs/REPO_MAP.md` |
| `domain_expert` | `specialist` | `false` | `["docs/**", "specs/**"]` | `frontier` | Evaluates domain invariants, terminology, regulatory constraints, and edge cases (`composable_capability: true`) |
| `product_designer` | `designer` | `false` | `["specs/**", "docs/**"]` | `standard` | Runs multi-direction visual and IA exploration (`design-direction-sprint`): precedent lookup (Mobbin when installed, else local `refs_dir`, else tagged `Judgement:`), code-grounded noise audit, offline direction portfolio, and app-wide pattern spine; writes design contracts only and never edits production code |
| `program_manager` | `coordinator` | `false` | `["specs/**", "docs/**"]` | `frontier` | Coordinates cross-epic DAGs, sentinel waves, milestones, safe bulk updates, and weekly digests |
| `requirements_analyst` | `analyst` | `false` | `["specs/**"]` | `standard` | Captures user stories, non-goals, and testable Gherkin `Given/When/Then` criteria (`default_ac_format: gherkin`) |
| `researcher` | `researcher` | `false` | `["docs/research/**", "specs/**/reports/**"]` | `standard` | Composable on-demand researcher (`composable_capability: true`) governed by `research_access` (`local_only` default, `related_repos`, or `web_and_apis`) |
| `scientist` | `scientist` | `false` | `["docs/research/**", "specs/**", "papers/**", "experiments/**"]` | `frontier` | Formulates falsifiable hypotheses, formal proof obligations, ablations, and statistical criteria |
| `security_auditor` | `auditor` | `false` | `[]` (strictly zero writes) | `frontier` | Performs strictly read-only defensive security, trust-boundary, containment, and cross-seam P0/P1/P2 audits |
| `solutions_architect` | `architect` | `false` | `["specs/**", "docs/**"]` | `frontier` | Authors technical specs, API/data contracts, seam boundaries, and architectural tradeoffs |
| `technical_writer` | `writer` | `false` | `["docs/**", "README.md", "QUICKSTART.md", "CHANGELOG.md", "docs/i18n/**", "specs/**/evidence/**", "specs/**/reports/**"]` | `standard` | Maintains living docs, handbooks, CLI references, release notes, translations, and scoped epic evidence/reports without editing code or CI |

#### Hardened `is_safe_non_code_path()` Containment Guarantees

When `can_edit_code: false` is active on a card or configured persona:

- **Safe non-code extensions only:** Only `.md`, `.rst`, `.adoc`, `.tex`, `.bib`, `.csv`, `.tsv`, `.txt`, `.svg`, and `.png` are eligible; code, script, config, and workflow extensions (`.py`, `.sh`, `.js`, `.ts`, `.yaml`, `.yml`, `.json`, etc.) are rejected.
- **Protected & holdout denial:** `.env*`, `DEFAULT_PROTECTED_PATHS`, holdout paths, symlinks escaping `repo_root`, and `_cns/**` paths (unless explicitly listed in `allowed_write_paths`, as for `backlog_decomposer`) are always rejected.
- **Zero-diff audit support:** Personas with `allowed_write_paths: []` (`backlog_curator`, `security_auditor`) pass PR Proof and release checks with zero changed files when paired with a valid verification receipt or audit note.
- **Composable `researcher` + `research_access`:** Setting `--research-access` (`local_only` | `related_repos` | `web_and_apis`) scopes whether `researcher` stays strictly offline, consults configured `related_repos`, or gathers public web/API citations (always fenced as untrusted data and never transmitting private repo contents).
- **Zero-trust `.claude/agents/*.md` import:** `epic.py personas import <path>` validates front matter and scans instructions with fail-closed checks before adding a persona to `cns/cns_repo_config.yaml`.
- **Non-Code Persona `L1`/`L2` Envelope (`D-20261213-04`):** `_cns/**`, `_eos/**`, `mandates.yaml`, `constitution.yaml`, and `0*.md` epic specs remain strictly `L3_spec_and_backlog`-locked, while `L1`/`L2` cards with explicit `owns_paths` and matching non-code `persona.allowed_write_paths` (`docs/**`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `specs/**/evidence/**`, `specs/**/reports/**`) pass autonomous `claim` and `check-pr` cleanly. Meanwhile, any card marked `awaiting:` stays shielded from autonomous claim/execution until a human resolves it.

#### `product-onramp` & Bounded `docs/REPO_MAP.md` Auto-Briefs

The built-in `product-onramp` blueprint (`framework/cns_templates/blueprints/product-onramp.yaml`) chains:

1. `map` (`codebase_mapper`, gated by `when: "has_existing_code=true"`, writing `docs/REPO_MAP.md`)
2. `requirements` (`requirements_analyst`, Gherkin acceptance criteria)
3. `architecture` (`solutions_architect`)
4. Parallel `decompose` (`backlog_decomposer`, `<= 5` cards/story) and `security_precheck` (`security_auditor`, gated by `when: "include_security_precheck=true"`)
5. `curate` (`backlog_curator`, running `$0` `backlog hygiene` + `recall`)
6. `signoff` (`human-gate`)

Whenever `docs/REPO_MAP.md` exists, `epic.py brief` automatically embeds a sanitized, `PRIV-06`-filtered, size-bounded (`MAX_REPO_MAP_BYTES = 131072` / `128 KiB`) excerpt via `format_repo_map_brief_block()`. Pass `--no-repo-map` to omit it:

```bash
# Generate a card brief without the automatic docs/REPO_MAP.md excerpt
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP --no-repo-map
```

---

### 5.2 The `5` Named Agent Teams & First-Class Human Seats

Built-in teams live in `framework/cns_templates/teams/*.yaml`:

| Team Slug | Lead | Members | Default Workflow / Blueprint | Best For |
| :--- | :--- | :--- | :--- | :--- |
| `core_delivery` | `solutions_architect` | `solutions_architect`, `requirements_analyst`, `backlog_decomposer`, `security_auditor`, `technical_writer` | `full-sdlc-delivery` | End-to-end engineering delivery alongside coding workers |
| `product_discovery` | `requirements_analyst` | `requirements_analyst`, `domain_expert`, `solutions_architect`, `product_designer`, `backlog_curator` | `product-onramp` | Turning open-ended product goals into verified specs and curated DAGs |
| `program_governance` | `program_manager` | `program_manager`, `security_auditor`, `backlog_curator`, `technical_writer` | `nested-program` | Multi-epic portfolio coordination, hygiene, releases, and docs stewardship |
| `research_lab` | `scientist` | `scientist`, `researcher`, `breakthrough_strategist`, `domain_expert` | `research-to-spec` | Theoretical, empirical, and breakthrough R&D campaigns |
| `design_studio` | `product_designer` | `product_designer`, `requirements_analyst`, `researcher`, `solutions_architect` | `design-to-delivery` | UI/UX direction exploration, IA overhauls, and app-wide pattern systems from precedent through hardened delivery |

#### Attaching Teams Across Epics, Workflows & Steps

- **On an epic:** Pass `--team <slug>` to `epic.py init` or `epic.py init-epic` to write `team: <slug>` into `EPIC.md` front matter.
- **On a workflow:** Set `team: <slug>` at workflow root or pass `--team <slug>` to `epic.py workflow plan|apply`.
- **On an individual step:** Set `team: <slug>` on a step inside a workflow YAML to override the workflow-level team for that specific sub-DAG or step.

#### First-Class Human Seats (`human` / `human:<handle>`) & `awaiting: human` Protection

SwarmCNS treats humans as first-class participants rather than afterthoughts:

- **In Team rosters (`lead` or `members`):** Any slot may use `human` or `human:<handle>` (for example `human:alice` or `human:security-lead`).
- **On workflow steps (`persona: human` or `persona: human:<handle>`):** When `cns_blueprints.py` expands a step assigned to a `human` or `human:<handle>` seat, it automatically injects:
  - `awaiting: <handle>` (or `"human"` if no handle suffix is given)
  - `awaiting_kind: manual_action`
  - a default `question:` prompt summarizing the required human decision
- **Autopilot shield:** Cards marked with `awaiting:` are mechanically shielded from autonomous claim/execution by Autopilot and stream triage; only a human CLI or Dashboard `resume-human` / approval action clears the wait.
- **Zero-Tax Dashboard Orchestration Inspector:** When personas, named teams, dialectical panels, or `loop_contract` workflows are opted in, the SwarmCNS Dashboard surfaces a read-only **Modules → Orchestration** view (and card pills for `persona`, `team`, and `loop_contract`) — staying strictly hidden and Zero-Tax silent when unused.

#### Custom Repo-Local Teams (`cns/templates/teams/<slug>.yaml`)

Create repo-specific rosters in `cns/templates/teams/<slug>.yaml` (validated automatically against forbidden execution keys and trap scanning):

```yaml
name: platform_security_team
title: "Platform Security & Delivery Team"
description: "Custom team pairing a human security lead with SwarmCNS read-only specialists."
lead: "human:sec-lead"
members:
  - "human:sec-lead"
  - solutions_architect
  - security_auditor
  - technical_writer
default_workflow: full-sdlc-delivery
tags: [team, custom, security]
```

Verify and enable it:

```bash
python3 cns/epic.py teams show platform_security_team
python3 cns/epic.py teams enable platform_security_team
```

---

### 5.3 Hybrid Dialectical Panels & Live Human Participation

A Dialectical Panel convenes at least `3` panelists (default `5`, or any larger count) plus a **Moderator** chair for `3–10` consecutively numbered rounds.

#### All 6 Panel Archetypes

| Archetype (`--type`) | Composition & Purpose |
| :--- | :--- |
| `genius_team` | Multidisciplinary domain leaders (optionally using published reasoning frameworks of historical or iconic thinkers — always explicitly labeled as simulated analytical lenses, never fabricated endorsements) |
| `tiger_team` | High-stakes engineering, safety, reliability, security, and crisis-response specialists |
| `user_panel` | Simulated users/consumers (first-time user, power user, skeptical buyer/admin, accessibility/mobile user) reviewing UX, onboarding, specs, or releases |
| `management_team` | Department heads (Engineering, Product, Security, Finance/FinOps, Legal/Compliance, Growth/Marketing, Operations) reviewing launches, budgets, and tradeoffs |
| `board_of_directors` | Strategic and fiduciary oversight board reviewing long-term strategy, governance, risk, and capital allocation |
| `expert_panel` | Domain, regulatory, economic, or architectural advisors |

#### All `panel_format` Modes

- `open_dialectic` *(default)* — Free multi-round thesis, challenge, rebuttal, and synthesis.
- `roundtable` — Structured sequential round-robin contributions per round.
- `formal_debate` — Explicit proposition vs. opposition turns with structured rebuttals.
- `standardized_questionnaire` — Walks **every panelist** systematically through every item in `standardized_questions` to complete a full comparison matrix before cross-reaction rounds.
- `advisory_review` — Advisory critique with concrete recommendations and risk ratings.
- `management_team` — Cross-functional department-head operational review.
- `board_of_directors` — Fiduciary governance and strategic oversight review.
- `custom` — Custom agenda defined in the motivating prompt or workflow variables (usable via `/cns-panel` or `blueprint apply dialectical-panel --var panel_format=custom`).

#### The 3 Seat Sources & Live Human Seat Controls

Every panel seat can draw from any mix of:

1. **SwarmCNS Catalog Personas** (for example `solutions_architect`, `security_auditor`, `scientist`, `domain_expert`, `breakthrough_strategist`, `program_manager`, `technical_writer`).
2. **Ad-Hoc / Bespoke Seats** defined on the fly (simulated users, executives, board roles, or simulated historical thinker lenses — zero repo config pre-registration required; AI seats stay read-only during deliberation).
3. **Live Human Participant (`human` / `human:<handle>`)** controlled by two flags:
   - `--human-role {observer,member,moderator}` *(default `observer`)*: As `observer`, AI seats execute all rounds visibly while the user watches or interjects. As `member` or `moderator`, the human holds a formal voting/chair seat.
   - `--turn-mode {interactive,autonomous}` *(default `interactive`)*: When `human_role != observer`, **never fabricate or simulate answers for `human` / `human:<handle>`**. Interactive chat pauses on the human's turn in every round; headless/Autopilot runs park cleanly via `awaiting: human` until resumed.

#### Moderator Rules & Panel Outputs

Every Dialectical Panel enforces five Moderator invariants:

1. **Equal turn-taking:** Every panelist presents ideas and asks questions in every round.
2. **100% answered questions:** Every question raised must receive an explicit response (zero dropped threads).
3. **Healthy dialectic (`3–10` numbered rounds):** Execute `Round 1` through `Round N` (`3 <= N <= 10`) — never terminate after Round 1.
4. **Live transcript visibility:** Display numbered rounds, turns, Q&A exchanges, and Moderator synthesis visibly in chat.
5. **Binding conclusion & preserved Panel Notes:** Drive to consensus or a binding Moderator ruling preserving minority dissents, record ruled-out paths, and persist Panel Notes (`preserve_panel_notes`) plus `panel_signoff`.

---

### 5.4 Composable & Bounded-Recursive Workflows + Executable Loops

#### How `include_workflow:` Composes DAGs

A workflow YAML (`framework/cns_templates/workflows/*.yaml` or `cns/templates/workflows/*.yaml`) declares `vars:` and `steps:`. Any step can either define a card directly (inline fields or `template:`) or compose another workflow/blueprint via `include_workflow: <slug>`:

- **Automatic entry/exit DAG wiring:** When step `B` sets `depends_on: [A]` and `A` expands via `include_workflow:` into a multi-card sub-DAG, SwarmCNS automatically wires `B`'s entry card(s) to depend on *all exit cards* of `A` — no manual node ID plumbing required.
- **`exclude_steps: [...]`:** Strip redundant terminal gates (such as `[signoff]`) from an included sub-workflow so the parent workflow supplies one unified final gate.
- **Conditional steps (`when: "var=value"` or `!=`):** Prune optional branches statically at plan/apply time.
- **Scoped variable passing (`vars:`):** Pass parent variables into child workflows with `{{var}}` substitution.

#### Built-In Starter Workflows (`4`)

| Workflow Slug | Team Default | Composed Pipeline |
| :--- | :--- | :--- |
| `research-to-spec` | `research_lab` | `breakthrough-discovery` → `dialectical-panel` → `spec_lock` → `plan_gate` |
| `full-sdlc-delivery` | `core_delivery` | `product-onramp` (excl. `signoff`) → `rigorous-design-loop` (excl. `signoff`) → `cross-seam-hunt` → `docs_sync` → `qa_gate` |
| `iterative-refinement-loop` | *(none)* | Bounded `loop:` (`max_iterations: 3`, `evaluator-optimizer` excl. `monotonic_exit`) → `stall_escalation_check` (`on_stall: dialectical-panel`) → `monotonic_exit` |
| `design-to-delivery` | `design_studio` | `design-direction-sprint` (excl. `build_handoff`) → `rigorous-design-loop` (excl. `brief`, `signoff`) → `cross-seam-hunt` → `delivery_gate` (`human-gate`) |

#### Static Cycle, Depth, Card, Loop & Security Guards

`framework/cns_blueprints.py` enforces strict compile-time safety before creating a single card:

| Guard | Exact Limit / Behavior |
| :--- | :--- |
| `max_depth` | Default `4`, hard cap `HARD_MAX_WORKFLOW_DEPTH = 6` (`--max-depth` cannot exceed `6`) |
| Card count | Hard cap `HARD_MAX_WORKFLOW_CARDS = 40` expanded cards per workflow application |
| Expansion steps | Hard cap `HARD_MAX_WORKFLOW_EXPANSION_STEPS = 200` to prevent combinatorial YAML bombs |
| Loop iterations | Hard cap `HARD_MAX_LOOP_ITERATIONS = 10` (`1..10`) |
| Cycle & fixed-point guard | Direct/indirect cycles fail unless guarded by a progressing `when:` state change or a bounded `loop:` (`unroll: true` up to `max_iterations`, or back-edge termination) |
| Zero executable code | Rejects forbidden keys (`eval`, `exec`, `shell`, `command`, `regex`, `pattern`, `script`, `code`, `python`) |
| Security & `PRIV-06` | Repo-local workflow/team/persona YAML files are symlink-rejected and scanned via `cns_skills.scan_skill_content()`, and all writes enforce `PRIV-06` and forbidden-metadata checks |

#### Writing a Custom Repo-Local Workflow (`cns/templates/workflows/<slug>.yaml`)

```yaml
name: api-feature-delivery
title: "API Feature Delivery Workflow"
description: "Discovery panel followed by scoped API implementation and security audit."
objective: "Validate API contract via panel, implement, and verify before QA."
team: core_delivery
vars:
  feature: "New Endpoint"
  panel_type: "tiger_team"
steps:
  - key: panel
    include_workflow: dialectical-panel
    exclude_steps: [panel_signoff]
    vars:
      topic: "API Contract & Threat Model: {{feature}}"
      panel_type: "{{panel_type}}"
  - key: implement
    stage: S2
    depends_on: [panel]
    tags: [api, implementation]
    title: "Implement {{feature}}"
    scope: "Implement {{feature}} adhering to the panel-approved API contract."
    acceptance: "Unit and integration tests pass with zero regression."
  - key: audit
    stage: S3
    depends_on: [implement]
    persona: security_auditor
    tags: [security, audit]
    title: "Security Audit: {{feature}}"
    scope: "Run strictly read-only security and trust-boundary audit for {{feature}}."
    acceptance: "Zero P0/P1 findings reported."
```

Preview and apply it with `/cns-flow` or CLI:

```bash
python3 cns/epic.py workflow plan api-feature-delivery --epic specs/EPIC_001_APP --var feature="Webhook Signatures"
python3 cns/epic.py workflow apply api-feature-delivery --epic specs/EPIC_001_APP --var feature="Webhook Signatures" --dry-run
```

#### Deterministic Loop Evaluation & Autopilot `cognitive_methodologies`

Cards created from a `loop:` workflow carry structured `loop_contract` metadata (`workflow`, `iteration`, `max_iterations`, `exit_condition`, `on_stall`, `budget_zone_required: green`).

- **Manual / CI transition (`epic.py loop evaluate`):**
  - `--passed` marks the exit contract satisfied and transitions the gate card cleanly.
  - `--stalled` advances the bounded iteration counter if `< max_iterations` (requiring a `Green` Autopilot budget zone unless a human passes `--force`), or triggers `on_stall` escalation (such as `dialectical-panel`) once `max_iterations` is exhausted.
- **$0 Offline Methodology Router (`epic.py methodology`):** `list` indexes all handbooks, templates, blueprints, composable workflows, and skills; `recommend` scores up to `3` matches offline for any free-text query or card state (e.g., high `rewind_count`).
- **Autopilot `cognitive_methodologies` & Routing:** Under `autopilot.cognitive_methodologies` in `cns/cns_repo_config.yaml`, `mode` defaults safely to `recommend_only` (and can opt into `Green`-budget-gated, non-recursive `auto_spawn` capped by `max_panels_per_epic`, `max_breakthroughs_per_epic`, `max_designs_per_epic`, and `min_rewinds_before_breakthrough`). Headless Autopilot workers also propagate `CNS_MODEL_*` via `resolve_headless_worker_model_route()` (recording `writer_model_family` for `Writer != Auditor` checks) and support loop-safe `--kind consult` peer consultations (`consult_before_reject`, `consult_wait_seconds`, `max_consult_rounds`) before rejecting a card.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Full catalog of `28` card templates, `9` mandate templates, `19` nested-loop blueprints, and UI Highlight Decks
- **[Breakthrough Discovery & Roadblock-Breaking Handbook](BREAKTHROUGH_DISCOVERY_HANDBOOK.md)** — Deep dive into the 8 roadblock-breaking strategies and `breakthrough-discovery`
- **[Rigorous Design Methodology (`/cns-design`) Handbook](RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md)** — Multi-critic design loops and live Visual QA
- **[Quality Gates, Remote Leases & Fork Mode Handbook](QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)** — Opt-in `plan_gate`, `qa_gate`, Gherkin AC enforcement, Reviewer Sandbox, and Remote CAS Leases
- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — Autopilot v2, `awaiting:` human gates (`wait-human`/`resume-human`), Policy Studio, and Layer `0.5` Constitution
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Installing `/cns-panel`, `/cns-flow`, and the `PreToolUse` card guard hook

[↑ Back to Top](#table-of-contents)
