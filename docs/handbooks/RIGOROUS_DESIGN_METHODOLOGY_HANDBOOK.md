# SwarmCNS™ Rigorous Design Methodology (`/cns-design`) Handbook

Design clean, accessible user interfaces, developer workflows, APIs, and schema simplifications without ceremony bloat using SwarmCNS's **`/cns-design` native slash command** (one of **17 `/cns*` slash commands** and **18 skills** including `cns-workflow` and `/cns-autopilot`) alongside its companion YAML templates and blueprints.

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

**`/cns-design`** is a lightweight, evidence-backed design workflow built into SwarmCNS across Antigravity, Portable Agent Plugin, Claude Code, Cursor, and OpenCode. It pairs a fast size gate (**Step 0a Anti-Bloat Triage**) with four design modes, at least two role-matched read-only **cold critics**, a single synthesized **Design Contract**, and multi-viewport live Visual QA when user interfaces change.

### What Problem It Solves

Design reviews typically fail in two opposite ways: either teams ship cluttered, inconsistent interfaces with zero upfront critique, or they force a heavy multi-agent ceremony onto a trivial 10-line copy fix. `/cns-design` solves both—trivial tweaks bypass review completely (`< 30 LOC`), while real product, UI, or API surfaces get independent cold critique that cuts bloat *before* code is written.

### Who It Is For

- **Frontend and product engineers** building new Dashboard drawers, pages, or onboarding flows who need mobile (`390×844`) and right-to-left (`ar`/`he`) quality baked in.
- **Systems and API architects** designing state machines, storage contracts, CLI flags, or MCP tools without accidental coupling or footguns.
- **Maintainers simplifying cluttered surfaces** using the read-only `system-redesign-audit` blueprint before touching code.

### Key Mental Model & Core Terms

- **Step 0a Anti-Bloat Triage Gate:** Never run multi-critic ceremony on small fixes under ~30 lines with zero new surface, API, or schema; execute those directly as a normal scoped card.
- **4-Mode Design Classification:** Routes each design task into `visual_ui`, `product_workflow`, `system_api_data`, or `redesign_audit` so critics look for the right failure modes.
- **Cold Critics (`>= 2`):** Independent read-only subagents grounded in exact `path:line` citations so neither critic anchors on the author's pitch or on the other critic's review.
- **Cut First, Build Second:** Critic disagreements are resolved into one minimal Design Contract—explicitly listing what was cut or deferred—before implementation starts.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Small Copy or Padding Fix** | Button label typo or 2 px spacing tweak (`< 30 LOC`, zero new surface) | **Step 0a Skip** — bypasses `/cns-design` and ships immediately as a standard scoped card |
| **New Dashboard Drawer or Page** | Adding an interactive UI panel (`>= 30 LOC`, `visual_ui`) | `rigorous-design-loop` runs UI/UX Designer + First-Time User critics, enforces `1440×900` Light/Dark, `390×844`, and `ar`/`he` RTL QA |
| **New CLI Workflow or Onboarding** | Designing multi-step commands, flags, or guided setup (`product_workflow`) | Critics catch hidden flags, opaque jargon, and unactionable error states before CLI code locks |
| **New API, Schema, or MCP Tool** | Defining state transitions, storage fields, or contracts (`system_api_data`) | Principal Systems Architect + Operator *(+ optional Security Critic)* check backward compatibility and single-owner state |
| **Untangling a Cluttered Screen** | Existing settings dialog or governance modal feels noisy or duplicated (`redesign_audit`) | `system-redesign-audit` runs a strictly read-only audit + cross-seam check and outputs a prioritized remediation plan |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose your team wants to add live API-key status feedback and policy-simulation verdicts to the SwarmCNS Dashboard Settings and Policy Studio (`specs/EPIC_001_UX`):

1. **Step 0a Triage & Mode Classification:** Touching Settings UI feedback and validation states exceeds 30 lines and introduces new UI behavior, so `/cns-design` activates in `visual_ui` + `product_workflow` mode.
2. **Materialize the Design Loop:** You apply the `rigorous-design-loop` blueprint (`epic.py blueprint apply rigorous-design-loop --epic specs/EPIC_001_UX --var feature="Settings Key-Status & Policy Simulation" --var mode="visual_ui" --var surface="Settings & Policy Studio" --var has_ui="true"`), creating the `design-brief`, `design-multi-critic`, build, `design-visual-review`, `cold-eye-align`, and `human-gate` cards atomically.
3. **Dispatch Role-Matched Cold Critics (`>= 2`):** Two read-only subagents inspect the exact `app.js` and `index.html` lines without seeing each other's output:
   - *Principal UI/UX Designer* insists on keeping env-var-only API key security and cutting any multi-step wizard modal.
   - *First-Time Clueless User* flags that silent status badges confuse newcomers unless `#settingsKeyBadge` reacts immediately on `input`/`change` with a clear raw-secret paste warning.
4. **Synthesize Contract, Build, and Verify Visually:** The tensions merge into a concise `design-brief` contract (`state.policyStudioSim` renders beneath `#govRunLintSimBtn`; wizard modal cut). After implementation, `epic.py site serve --writable --port 8765` verifies `1440×900` Light & Dark, `390×844` Mobile, and `ar`/`he` RTL with `0` console errors and `0` horizontal overflow, followed by direct PNG inspection, `_cns/DECISIONS.md` logging, and `epic.py orchestrator skeptic --solo`.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Run the Step 0a Anti-Bloat Triage Gate

Check whether the change is `< 30 LOC` with zero new UI surface, CLI flag, API endpoint, or schema. If it is small and self-contained, skip `/cns-design` and execute it as a normal card; otherwise continue to Step 2.

### Step 2: Classify the Mode and Apply a Design Blueprint

Instantiate either `rigorous-design-loop` (for new features) or `system-redesign-audit` (read-only simplification of an existing surface):

```sh
# 1. Start a new UI or workflow feature with the Rigorous Multi-Critic Design Loop
python3 cns/epic.py blueprint apply rigorous-design-loop --epic specs/EPIC_001_UX --var feature="Inbox Triage Drawer" --var mode="visual_ui" --var surface="Kanban & Inspector" --var has_ui="true"

# 2. Audit and simplify an existing cluttered surface
python3 cns/epic.py blueprint apply system-redesign-audit --epic specs/EPIC_001_UX --var system="Settings Modal" --var mode="redesign_audit" --var surface="Settings Dialog" --var has_ui="true"

# 3. Compare several visual directions before building (see "Design Direction Sprint" in section 5)
python3 cns/epic.py blueprint apply design-direction-sprint --epic specs/EPIC_001_UX --var product="Acme Console" --var surface="Orders Dashboard"
```

### Step 3: Dispatch Cold Critics (`>= 2`) and Lock the Design Contract

Launch at least two independent read-only subagents matching your classified mode (requiring exact `path:line` citations and explicit cuts), then synthesize one crisp Design Contract before writing implementation code.

### Step 4: Implement Scoped Changes and Run Live Visual QA (`has_ui="true"`)

Start the local writable Dashboard, verify Desktop (`1440×900` Light & Dark), Mobile (`390×844`), and RTL (`ar` / `he` with `<html dir="rtl">`), and inspect every captured screenshot PNG directly:

```sh
# 1. Start the live writable Dashboard for visual QA inspection
python3 cns/epic.py site serve --writable --port 8765

# 2. Build an offline UI Highlight Deck from final verified PNGs + captions.json
python3 cns/epic.py showcase build --epic specs/EPIC_001_UX --out .cns-site/showcase-EPIC_001_UX.html
```

### Step 5: Record Decisions and Run Strict Validation + Skeptic Sign-Off

Log resolved contracts in `_cns/DECISIONS.md`, regenerate the DAG (`epic.py render`), validate strictly, and run standalone Skeptic QA before surfacing any remaining product tradeoffs under `## Decisions for you`:

```sh
# Validate epic state and run standalone Skeptic QA before human sign-off
python3 cns/epic.py validate --strict --epic specs/EPIC_001_UX
python3 cns/epic.py orchestrator skeptic --solo --json
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Step 0a Anti-Bloat Triage Gate & Plugin Availability

| Change Example | Estimated Scope | Gate Verdict |
| :--- | :--- | :--- |
| Fix typo in button label or adjust padding by 2 px | `< 30 LOC`, zero new surface | **Skip** — run directly as a standard card |
| Add a new Policy Studio drawer, CLI workflow, or REST endpoint | `>= 30 LOC` or new surface/API | **Run `/cns-design`** (`visual_ui` / `product_workflow` / `system_api_data`) |
| Untangle cluttered settings screen or duplicate governance modals | Existing multi-surface friction | **Run `system-redesign-audit`** (`redesign_audit` mode) |

- **Native plugin paths:** `/cns-design` ships across Antigravity (`plugins/antigravity-swarmcns/skills/cns-design/SKILL.md`), Portable Agent Plugin (`plugins/agent-plugin/skills/cns-design/SKILL.md`), Claude Code, Cursor, and OpenCode (`plugins/claude-swarmcns/commands/cns-design.md`, installed via `scripts/install_plugin.py`).

### 4-Mode Design Classification

Every non-trivial design task is classified into one primary mode so critics focus on the right failure modes:

| Mode | Focus Areas | Primary Artifacts |
| :--- | :--- | :--- |
| **`visual_ui`** | Pages, dashboards, layouts, visual hierarchy, dark/light/RTL surfaces, touch targets | `design-brief`, `design-multi-critic`, `design-visual-review` |
| **`product_workflow`** | CLI ergonomics, onboarding journeys, multi-step flows, safe defaults, actionable errors | `design-brief`, `design-multi-critic` |
| **`system_api_data`** | Schemas, state machines, APIs, MCP tools, bridges, storage contracts, backward compatibility | `design-brief`, `design-multi-critic`, `formal-verify` |
| **`redesign_audit`** | Simplifying or untangling an existing cluttered, slow, or inconsistent surface | `system-redesign-audit` blueprint |

### Optional Host Design Skill Integration

- When your active IDE or agent harness exposes a complementary visual/frontend skill (for example, `modern-web-guidance` or a design-system style guide), `/cns-design` offers or loads it opportunistically for `visual_ui` and `redesign_audit` work.
- **Zero hard coupling:** `/cns-design` has zero external runtime or skill dependencies and works 100% standalone in any CLI, IDE, or headless CI environment.

### Role-Matched Cold Critics (`>= 2`) & Prompt Templates

| Mode Group | Critic 1 | Critic 2 (+ Optional 3rd) |
| :--- | :--- | :--- |
| **`visual_ui` / `product_workflow`** | **Principal UI/UX Designer:** visual hierarchy, progressive disclosure, mobile (`390×844`) & RTL (`ar`/`he`) responsiveness, touch targets, zero clutter | **First-Time Clueless User:** cold-eye clarity, jargon removal, missing defaults, dead ends, actionable errors |
| **`system_api_data` / `redesign_audit`** | **Principal Systems Architect:** single-owner state transitions, minimal coupling, failure modes, backward compatibility | **First-Time Clueless User / Operator:** ergonomics, footguns, discoverability, safe defaults *(+ **Security Critic** when trust boundaries apply)* |

Dispatch critics as **read-only subagents** grounded in exact `path:line` evidence so neither critic anchors on the other's conclusions:

```text
# Critic 1 Prompt Template (Principal UI/UX Designer / Systems Architect)
Read <target_files> read-only. Audit for visual hierarchy, progressive disclosure,
single-owner state transitions, mobile <720px (390x844) overflow, RTL (ar/he)
directionality, and unnecessary knobs. Cite exact path:line for every P0/P1/P2
finding and propose what to cut or merge. Do not edit files.

# Critic 2 Prompt Template (First-Time Clueless User / Operator)
Assume you just ran `cns init` for the first time and opened <surface>. Trace the
exact user flow step-by-step from <target_files>. Flag opaque jargon, hidden flags,
stale UI badges, unactionable errors, and dead-end states with exact path:line.
```

### Example Synthesized Design Brief Output (`design-brief`)

```markdown
## Design Contract: Settings Key-Status & Policy Simulation Feedback
- **Mode:** `visual_ui` + `product_workflow`
- **Cut / Deferred:** No multi-step wizard modal; keep existing Settings and Policy Studio layouts.
- **Tension Resolved:** Preserve env-var-only API key security (Designer) while showing instant `#settingsKeyBadge` feedback + raw-secret paste warning on `input`/`change` (First-Time User).
- **Acceptance Gates:** `state.policyStudioSim` renders per-scenario verdicts beneath `#govRunLintSimBtn`; `1440x900`, `390x844`, and `ar`/`he` RTL pass with `0` console errors and `0` horizontal overflow.
```

### Live Visual QA & Owner/Skeptic Sign-Off Gates

Whenever a design touches user-facing UI (`has_ui="true"`):

1. **Multi-viewport & theme QA (`design-visual-review`):** Verify Desktop (`1440×900`) Light & Dark, RTL (`ar` or `he` with `<html dir="rtl">`), and Mobile (`390×844`) with `0` console errors, `0` unexpected `4xx`/`5xx` API responses, and `0` horizontal overflow (`scrollWidth <= innerWidth`).
2. **Direct screenshot inspection:** Open and visually inspect captured PNGs directly (`read_file` / browser inspection) rather than relying solely on unit tests.
3. **Owner & Skeptic sign-off:** Record resolved contracts in `_cns/DECISIONS.md`, regenerate the DAG (`epic.py render`), run `epic.py verify` + `epic.py orchestrator skeptic --solo`, and surface any remaining product/UX tradeoffs under `## Decisions for you`.

### Design Direction Sprint (`design-direction-sprint`) & `design-to-delivery`

Use the sprint when the owner needs to **compare several visual directions or overhaul a cluttered IA before anything is built**. It is a two-stage, IDE-agnostic and model-agnostic methodology; `rigorous-design-loop` still refines one agreed design, and `system-redesign-audit` still audits without proposing alternatives.

| Stage | What happens | Gate |
| :--- | :--- | :--- |
| **S1** | `design-precedent-audit` (precedent lookup, design-token inventory, code-grounded IA noise cut list `NC-01..NN`) → `design-direction-portfolio` (one offline interactive HTML file: `Current (Before)` plus 3-4 distinct directions, strip-by-strip band-count meters, Light/Dark/RTL toggles, deep links `?theme=&vp=&v=&s=&open=&dir=rtl`) → independent Desktop/Mobile/Light/Dark/RTL visual QA | `human-gate` direction pick: no production code changes before it |
| **S1b** | `design-pattern-spine` weaves the chosen direction (or hybrid) across 100% of app views and defines shared primitives and the token contract (`include_app_wide_spine=true`, the default) | Owner build-handoff `human-gate` |

Preview and apply it as a standalone blueprint:

```bash
python3 cns/epic.py blueprint apply design-direction-sprint --epic specs/EPIC_001_UX --var product="Acme Console" --var surface="Orders Dashboard" --dry-run
```

```bash
python3 cns/epic.py blueprint apply design-direction-sprint --epic specs/EPIC_001_UX --var product="Acme Console" --var surface="Orders Dashboard"
```

Skip the app-wide weaving when only one surface is in scope:

```bash
python3 cns/epic.py blueprint apply design-direction-sprint --epic specs/EPIC_001_UX --var product="Acme Console" --var surface="Orders Dashboard" --var include_app_wide_spine=false
```

To continue past the owner pick through the design loop, cross-seam hardening, and one final sign-off, use the composable workflow and its team:

```bash
python3 cns/epic.py workflow plan design-to-delivery --epic specs/EPIC_001_UX --var product="Acme Console" --var feature="Orders Triage" --var surface="Orders Dashboard" --team design_studio
```

```bash
python3 cns/epic.py workflow apply design-to-delivery --epic specs/EPIC_001_UX --var product="Acme Console" --var feature="Orders Triage" --var surface="Orders Dashboard" --enable-personas
```

#### 3-Tier Precedent Ladder (`precedent_source`)

`--var precedent_source=auto|mobbin|refs_dir|first_principles` (default `auto`) picks the highest tier available and records it in `precedent_audit.md`:

| Tier | Source | When it is used |
| :--- | :--- | :--- |
| 1 | **Mobbin** (preferred): live shipped-product precedent when the Mobbin MCP/plugin is installed | `auto` finds it. If it is absent, the sprint prints a single non-blocking tip that installing it enables shipped-product lookup, then continues. |
| 2 | **Local references (`refs_dir`)**: your screenshots, brand kit, or design tokens | `--var refs_dir="design/refs"` |
| 3 | **Transparent model judgement**: the audit runs from the repo's real tokens and IA | Offline, or neither of the first two is available. Every such call is tagged `Judgement:` or `First-Principles:`; external citations are never fabricated. |

```bash
python3 cns/epic.py blueprint apply design-direction-sprint --epic specs/EPIC_001_UX --var product="Acme Console" --var surface="Orders Dashboard" --var precedent_source=refs_dir --var refs_dir="design/refs"
```

```bash
python3 cns/epic.py blueprint apply design-direction-sprint --epic specs/EPIC_001_UX --var product="Acme Console" --var surface="Orders Dashboard" --var precedent_source=first_principles
```

#### Opportunistic Craft Skills (`modern-web-guidance`)

SwarmCNS detects locally installed craft skills (for example `modern-web-guidance`) across IDE skill roots (`.agents/skills`, `.claude/skills`, `~/.gemini/config/skills`, `~/.codex/skills`, `~/.cursor/skills`) and surfaces them in methodology recommendations so the portfolio and pattern spine can use them. They are never a hard dependency: the sprint works identically without them.

```bash
python3 cns/epic.py methodology recommend --epic specs/EPIC_001_UX "compare visual directions for the orders dashboard"
```

#### `product_designer` Persona & `design_studio` Team

`product_designer` is an opt-in, read-only persona (`can_edit_code: false`, `allowed_write_paths: ["specs/**", "docs/**"]`): it writes design contracts only and never edits production code. `design_studio` (lead `product_designer`; members `requirements_analyst`, `researcher`, `solutions_architect`; default workflow `design-to-delivery`) bundles it for design-led work, and `product_discovery` also seats `product_designer`.

```bash
python3 cns/epic.py personas show product_designer
```

```bash
python3 cns/epic.py teams enable design_studio --dry-run
```

```bash
python3 cns/epic.py teams enable design_studio
```

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `system-redesign-audit` skipped `visual_review` | `has_ui` defaulted to `"false"` | Pass `--var has_ui=true` when auditing a UI surface |
| Critics rubber-stamp the proposal | Critics shared context or lacked `path:line` grounding | Dispatch critics cold and require exact `path:line` citations + cuts |
| Mobile `390x844` shows horizontal scroll | Fixed pixel widths or desktop inline `style="width: ..."` | Clamp containers with `max-width: 100%` / `@media (max-width: 720px)` |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — `design-brief`, `design-multi-critic`, `design-visual-review`, all `28` templates, `19` blueprints (including `design-direction-sprint`), and `9` mandates.
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Installing all `17` native `/cns*` slash commands (`18` skills) across IDEs.
- **[SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** — Crucibles, Cold-Eye/Align audits, and phased handoffs.
- **[Composable Workflows, Teams, Personas & Panels Handbook](WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)** — `product_designer`, the `design_studio` team, and the `design-to-delivery` workflow.

[↑ Back to Top](#table-of-contents)
