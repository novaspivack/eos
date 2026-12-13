---
id: DISCOVERABILITY_AND_UX_AUDIT
epic: EPIC_038_APL
card: S2-04
title: "Discoverability, /cns-autopilot Slash Command, Autonomy Ladder & UX Audit"
status: complete
created: "2026-12-13"
author_agent: audit-ux
spec_refs:
  - "038_000_APL_MASTER_ORCHESTRATION.md"
  - "038_002_APL_BREAKERS_REPORTING_COORDINATION_AND_UX_AUDIT.md"
---

# Discoverability, `/cns-autopilot` Slash Command, Autonomy Ladder & UX Audit

> **Card:** `S2-04` (`EPIC_038_APL`) — Audits how first-time and experienced developers discover and operate **Autopilot**, **Hybrid Dialectical Panels**, **Specialist Personas**, **Named Teams**, and **Composable Workflows** across front-door documentation, handbooks, `$0` Assistant Knowledge, the 14-language Dashboard UI, IDE plugin slash commands, and persona containment rules.

---

## Table of Contents

1. [Executive Summary & Top Findings](#1-executive-summary--top-findings)
2. [Surface-by-Surface Discoverability & UX Audit](#2-surface-by-surface-discoverability--ux-audit)
3. [Real Dogfood Findings: Persona Scoping & Governance Envelope Friction](#3-real-dogfood-findings-persona-scoping--governance-envelope-friction)
4. [Complete Draft Specification: `/cns-autopilot` Slash Command & Cross-IDE Skill](#4-complete-draft-specification-cns-autopilot-slash-command--cross-ide-skill)
5. [Onboarding Table: "Choose Your Autonomy Level" (Levels 0–5)](#5-onboarding-table-choose-your-autonomy-level-levels-05)
6. [Exact Touchpoint Inventory: Quick Patch (`v2.0.x`) vs. Follow-On Epic (`v2.2.0+`)](#6-exact-touchpoint-inventory-quick-patch-v20x-vs-follow-on-epic-v220)

---

## 1. Executive Summary & Top Findings

SwarmCNS (`v2.0.1`) ships a deep, formally verified autonomy and orchestration stack—Autopilot v2 (`3A–3D`), `13` read-only/doc-scoped specialist personas, `5` named agent teams with first-class `human:<handle>` seats, `6 × 8` Hybrid Dialectical Panels (`/cns-panel`), `4` composable starter workflows (`/cns-flow`), and a clean-room `examples/advanced-test-lab/`—yet **first-time and returning users struggle to discover, choose, and safely operate these layers** for six concrete reasons:

1. **Missing `/cns-autopilot` Entry Point (`plugins/`):** SwarmCNS ships `17` skills / `16` slash commands (including `/cns-flow`, `/cns-panel`, and `/cns-govern`), but **zero `/cns-autopilot` slash command**. Measured skill YAML frontmatter totals `3,405` chars against the `5,000`-char ceiling (`scripts/check_cns_invariants.py:133`), leaving `1,595` chars of headroom for an 18th skill.
2. **No Progressive Autonomy Ladder in `README.md` / `QUICKSTART.md`:** `README.md` introduces Autopilot alongside `Layer 0.5`, Policy Studio, 8 dials, and Smart 3-Tier Routing all at once (`README.md:130-139`), while `QUICKSTART.md` Section 5 lists 7 runbooks with **zero Autopilot runbook** and **zero link to `examples/advanced-test-lab/`** (`examples/collision-lab/` is linked at `QUICKSTART.md:328`).
3. **4-Layer Orchestration Stack Hidden Below the Fold:** `13` Personas, `5` Named Teams, `/cns-panel`, and `/cns-flow` appear in `README.md` only inside the collapsed `<details>` release archive (`README.md:183`) and deep inside the CLI Cheat Sheet (`README.md:830-836`), invisible to evaluators scanning *Ways to Use SwarmCNS*.
4. **Dashboard `Modules → Autopilot` Lacks Status Digests, Stop-and-Ask Handoffs & Split-Brain Governance:** `renderAutopilotModuleBody()` (`framework/site_assets/app.js:25507-25873`) renders budget pacing, the `<= 5s` kill-switch, active agents, `$0` reflexes, skills, `ResultsLedger`, and profiles across all `14` locales—but shows **zero** periodic status digest (`AUTOPILOT_STATUS.md`), **zero** structured `why_stopped` Stop-and-Ask banner, **zero** reporting-cadence controls, and splits freeze/canary/cooloff controls into `Audit → Governance` (`app.js:16700-16705`). Meanwhile, Panels, Personas, Teams, and Workflows have **zero Dashboard UI**.
5. **Doc & Count Drift Across Handbooks, FAQ, and `$0` Assistant:** Multiple handbooks still mix `12` vs `13` personas, `4` vs `5` teams, `15` vs `17` skills, `63` vs `67/69` MCP tools, and legacy `/eos` slash command names, while `framework/cns_control.py` (`$0` Chat Assistant) lacks `/cns-autopilot`, the Autonomy Ladder, and `examples/advanced-test-lab/` guidance.
6. **Dogfood Friction on Read-Only / Writer Personas:** `framework/cns_templates/personas/technical_writer.yaml` omits `specs/**/evidence/**` and `specs/**/reports/**` from `allowed_write_paths`, and `framework/epic.py:8286-8299` hardcodes `actor_tier="L1"` during `auto_dispatch` / runtime claim checks against `TIER_LOCKED_PATHS["L3"]` (`specs/**`, `docs/**`, `README.md`, `QUICKSTART.md`), blocking Autopilot from claiming nearly every non-code persona card.

---

## 2. Surface-by-Surface Discoverability & UX Audit

### 2.1 Front-Door Documentation (`README.md`, `QUICKSTART.md`, `docs/FAQ.md`, `docs/i18n/`)

| Surface | Current Coverage | Concrete UX / Discoverability Gaps |
| :--- | :--- | :--- |
| **`README.md`** | Mentions Autopilot v2 in bullet #3 (`line 23`), §1.4 (`lines 130-139`), `<details>` (`lines 172-196`), and CLI Cheat Sheet (`lines 830-836, 985-994`). | 1. **All-or-nothing framing:** §1.4 jumps straight into `Layer 0.5`, 8 dials, and 3-Tier Routing with no 30-second "start at Level 0, try Level 3 Canary, or run the safe `$0` Test Lab" path.<br>2. **Invisible Personas/Teams/Panels/Workflows:** Not represented in *Ways to Use SwarmCNS* or *Quick-Start Runbooks*.<br>3. **No Autonomy Ladder table:** Users cannot tell how `/cns-next`, `/swarm`, `/cns-flow`, `cns dispatch --once`, `cns dispatch --multi-wave`, and `cns reflex` fit together. |
| **`QUICKSTART.md`** | Covers 7 workflows in §5 (`lines 175-336`), plus `epic.py` list commands in Runbook 7 (`lines 317-325`) and `dispatch --dry-run` in §6 (`line 542`). | 1. **Missing Runbook 8 (Safe Autopilot Trial):** None of the 7 Quick-Start Runbooks demonstrates trying Autopilot safely (`examples/advanced-test-lab/run_lab.py` or `cns dispatch --dry-run` → `--once`).<br>2. **Buried 4-layer CLI commands:** `teams list`, `workflow list`, `personas catalog`, `methodology list` appear only inside Runbook 7 (`lines 319-325`) alongside `sim-lab`, with no explanation of when to opt in.<br>3. **No slash command table:** Mentions `/cns-panel`, `/cns-flow`, `/cns-govern` only in the layer-3 table cell (`line 64`). |
| **`docs/FAQ.md`** | `Q62` (`line 79, 1047`), `Q73`, `Q77`, `Q89` cover Autopilot opt-in, `Layer 1` safety, `3A-3D`, and external skills; `line 745` lists 16 slash commands. | 1. `line 745` still lists legacy `/eos` as the first slash command (`(/eos, /cns-status, ...)`).<br>2. No FAQ entry explains periodic status reports (*"How do I ask Autopilot for its status?"*), `/cns-autopilot`, or how `examples/advanced-test-lab/` lets users test Autopilot at `$0`. |
| **`docs/i18n/*` (`14` files)** | 7 language mirrors (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) for both `README.md` and `QUICKSTART.md`, SHA-256 locked (`scripts/check_cns_invariants.py:1189-1235`). | Any edit to `README.md` or `QUICKSTART.md` triggers CI failure unless all `14` `docs/i18n/*.md` files and their `<!-- cns-i18n-source-sha256: ... -->` headers are refreshed in the same patch/epic. |

---

### 2.2 Operational Handbooks & Architecture Map (`docs/handbooks/`, `docs/PLATFORM_ARCHITECTURE_MAP.md`)

| Document | Verified Gaps & Drift |
| :--- | :--- |
| **`docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md`** | 1. **Stale counts & brand terms:** `line 43` uses `eos acp serve`, `line 60-62` uses `[eos reflex]` / `[eos kill-switch]`, `line 119` heading uses `eos acp serve`, `line 246` claims *"All 15 bundled SwarmCNS skills"* (actual: `17`), `line 259` uses `eos mcp serve`, and `line 284` claims *"MCP Tools (`63` total)"* (actual: `67` `cos` / `69` `full` per `README.md:315`).<br>2. **Missing UX surfaces:** Does not document `/cns-autopilot`, periodic reporting cadence, durable `AUTOPILOT_STATUS.md`, or `examples/advanced-test-lab/`. |
| **`docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md`** | Comprehensive on Policy Studio (`cns/mandates.yaml`), `Layer 0.5`, `3A–3D`, and `DEC-*` rollback, but uses legacy `eos` in `lines 198, 276` and lacks a newcomer "first 5 minutes" decision matrix linking to `examples/advanced-test-lab/`. Also documents `038_002_APL`-era capabilities without `/cns-autopilot` or periodic status reports. |
| **`docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md`** | **Internal count contradiction:** `lines 18, 22, 23, 69` state `12` personas / `4` teams (and `line 18` says *"required to run EOS"*, `lines 175/201` use `eos`), whereas `lines 74, 98, 173, 223` correctly state `13` personas / `5` teams (`product_designer` and `design_studio` added in `v1.10.4`). Also omits a clean "How Autopilot interacts with `awaiting: human` and `can_edit_code: false` personas" troubleshooting callout. |
| **`docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`** | 1. **Legacy `/eos` leak:** `lines 37, 47, 112` still refer to `/eos` workflow, `eos` plugin, `<!-- eos-pr-summary -->`, and `eos` issue label.<br>2. **Hardcoded skill count:** `lines 22, 47, 72` hardcode `16` slash commands / `17` skills (needs update to `17` / `18` when `/cns-autopilot` ships). |
| **`docs/handbooks/README.md` & `docs/PLATFORM_ARCHITECTURE_MAP.md`** | Well-organized 45-handbook catalog and `1.`–`11.3` capability map, but lack an **Autonomy Entry Matrix** (mapping user intent → Autonomy Level → CLI/slash command) and `examples/advanced-test-lab/` pointer in the Playground/Demo section. |

---

### 2.3 `$0` Assistant Knowledge & Built-In Chat Assistant (`framework/CNS_ASSISTANT_KNOWLEDGE.md`, `framework/cns_control.py`)

- **`framework/CNS_ASSISTANT_KNOWLEDGE.md`:**
  - Deeply accurate on file paths, MCP tool counts (`67`/`69`), `13` personas / `5` teams / `4` workflows (`line 44, 61`), and `16` slash commands / `17` skills (`line 50`).
  - **Gaps:** No entry for `/cns-autopilot`, no Autonomy Ladder (Levels 0–5), no mention of `examples/advanced-test-lab/`, and no mention of periodic status digests (`AUTOPILOT_STATUS.md`) or `technical_writer` / `L3` persona envelope caveats. Also retains many internal `.eos-*` / `eos` path examples alongside `cns` (`lines 12-58`).
- **`framework/cns_control.py` (`$0` Dashboard Chat Assistant, lines 4059–4735):**
  - Answers keyword queries for `autopilot`, `kill-switch`, `reflex`, `personas`, `teams`, `workflow`, `cns-panel`, `cns-flow`, and `cns-govern` (`lines 4456-4475, 4646-4647, 4729-4730`).
  - **Gaps:** Asking *"How do I start Autopilot safely?"*, *"What autonomy level should I pick?"*, or *"What's the status of Autopilot?"* falls back to generic `v1.7.0` summaries with **zero** `/cns-autopilot` guidance, **zero** `Autonomy Levels 0–5` answer, and **zero** live Status Record summary.

---

### 2.4 Dashboard UI Audit (`framework/site_assets/app.js`, `index.html`, `framework/cns_site.py`, `i18n/`)

#### What Works Well Today (`Modules → Autopilot`)
- **Zero-Tax Gating (`app.js:863-869`):** `isAutopilotSurfaced()` keeps the `Modules → Autopilot` menu item and `#autopilotStatusPill` topbar button (`index.html:136`) completely hidden unless Autopilot is enabled, the kill-switch is active, or managed agents exist.
- **Safety Controls (`app.js:25507-25928`):** Displays Token-Burn & 3-Tier Routing Advisory, Green/Amber/Orange/Red Budget Pacing Gauge, explicit-checkbox `Emergency Stop (<=5s)` (`POST /api/autopilot/kill-switch` gated by `Host`/`CSRF`/`--writable`), Active Agent Registry table (`PID/PGID`, profile, runner, band), `$0` Reflex Tree stats/rules, Admitted Skills vs. Quarantined Observations (`SHA-256 OK`, `TAMPERED`, `External`, `Direct`, `Constrained`), `ResultsLedger`, and Capability Profiles.
- **Full 14-Locale & RTL Parity (`en.json:94-164, 1315`):** All `71` `autopilot.*` + `modules.autopilot` keys exist across all 14 locales in `locales.json` (`en`, `es`, `fr`, `de`, `pt`, `ja`, `zh`, `zh-TW`, `ar` RTL, `ko`, `hi`, `it`, `nl`, `he` RTL).

#### Concrete UX & Visibility Gaps Found in Dashboard UI
| # | Gap | Verified Code Location | User Impact |
| :--- | :--- | :--- | :--- |
| **UI-1** | **No Periodic Status Digest or Reporting Cadence Card** | `app.js:25507-25873` (`renderAutopilotModuleBody`) | Operators running multi-hour/multi-day Autopilot cannot see a concise *"What happened since last check?"* digest (`AUTOPILOT_STATUS.md`) or configured reporting cadence (`on_blocker_or_question`, `on_goal_complete`, `on_task_complete`, `schedule`) in the UI. |
| **UI-2** | **No Structured `why_stopped` Stop-and-Ask Banner** | `app.js:25523-25634` | When Autopilot halts due to a breaker (`orange`/`red` budget, consecutive failure fuse, `3A` retry limit, `DEC-*` block, `wait-human`, or crash journal) without triggering `kill_switch.active`, the UI provides **no banner** stating *(1) why it stopped, (2) what succeeded, (3) what human decision is needed, (4) 1-click/1-command resume*. |
| **UI-3** | **Topbar Pill Vanishes on `stopped_breaker` / `paused_awaiting_human`** | `app.js:25404-25408` (`syncAutopilotControlPill`) | `isActive = Boolean(ks.active) || band !== "green" || agents.length > 0 || spent > 0`. If a run hits a non-kill-switch breaker or `wait-human` while `spent === 0` and `agents` exited, `pill.hidden = true`—hiding the stall from the user! |
| **UI-4** | **Autopilot Controls Split Across Two Distant Tabs** | `app.js:16700-16705` (`Audit → Governance`) vs. `app.js:25507+` (`Modules → Autopilot`) | `freeze`/`unfreeze`, `canary_active` (`Canary Unlock`), `mandate_epoch`, and `Pause` live in **Audit → Governance**, while budget pacing, `<= 5s` Kill-Switch, reflexes, and `ResultsLedger` live in **Modules → Autopilot**. An operator debugging why Autopilot won't dispatch (`frozen` or `canary` wave-1 clamp) gets no diagnostic hint inside `Modules → Autopilot`. |
| **UI-5** | **No Dry-Run Gate Preview or Wave History** | `app.js:25507-25873`, `cns_site.py:8039` | Users cannot trigger a safe `$0` `dispatch --dry-run` preview or inspect `wave_history.json` / `autopilot_journal.json` phases (`CLAIMED → RUNNING → VERIFYING_LOCAL → CROSS_MODEL_AUDITING`) from the Dashboard. |
| **UI-6** | **Zero Dashboard Visibility for Panels, Personas, Teams, or Workflows** | `app.js` (repo-wide search) | While cards can have `persona:`, `team:`, or `loop_contract:` metadata and epics can have `team:`, the Dashboard has **no UI** to browse enabled Personas (`can_edit_code: false` / `allowed_write_paths`), inspect Named Team rosters (`human:<handle>` seats), read Dialectical Panel round transcripts/notes, or view `loop_contract` iteration progress. |

---

### 2.5 IDE Plugin Slash Commands & Cross-IDE Parity (`plugins/`, `scripts/install_plugin.py`)

- **Current State (`17` skills / `16` slash commands):**
  - `plugins/antigravity-swarmcns/skills/` (`17` dirs): `cns`, `cns-audit`, `cns-bug`, `cns-card`, `cns-crucible`, `cns-design`, `cns-flow`, `cns-govern`, `cns-harden`, `cns-next`, `cns-panel`, `cns-plan`, `cns-rewind`, `cns-ship`, `cns-status`, `cns-top`, `cns-workflow`.
  - `plugins/claude-swarmcns/commands/` (`17` `.md` files) and `plugins/agent-plugin/skills/` (`17` dirs) mirror the exact same 17 entries.
  - `scripts/install_plugin.py` distributes skills and/or `commands/*.md` across `antigravity`, `claude`, `cursor`, `codex`, `opencode`, `cline`, `roo`, `zed`, `goose`, `amp` (`VALID_TARGETS`, `lines 58-69`).
- **Measured Always-On Context Budget (`scripts/check_cns_invariants.py:132-133`):**
  - Per-skill ceiling: `MAX_SKILL_FRONTMATTER_CHARS = 450`.
  - Combined 17-skill frontmatter total: **`3,405` chars** (largest single skill: `cns-workflow` at `263` chars).
  - Combined ceiling: `MAX_TOTAL_SKILL_FRONTMATTER_CHARS = 5,000`.
  - **Remaining headroom:** **`1,595` chars** — adding `cns-autopilot` (~`205` chars frontmatter) raises total to ~`3,610` chars (`72.2%` of ceiling), cleanly passing `check_always_on_context_budget()`.
- **Plugin Discovery Gap:** Users who know `/cns-status`, `/cns-next`, `/cns-flow`, `/cns-panel`, and `/cns-govern` naturally expect `/cns-autopilot` to exist in the `/` autocomplete menu—and when it is missing, they assume Autopilot is CLI-only or internal-only.

---

## 3. Real Dogfood Findings: Persona Scoping & Governance Envelope Friction

During real multi-agent execution of `EPIC_038_APL` (`S2-04`) and cross-checking `framework/cns_templates/personas/`, `framework/cns_security.py`, `framework/cns_mandates.py`, `framework/cns_v19_gates.py`, `framework/epic.py`, and `framework/cns_proof.py`, two concrete containment/envelope defects were confirmed:

### 3.1 Dogfood Finding D1 — `technical_writer.yaml` Lacks `specs/**/evidence/**` (and `specs/**/reports/**`)
- **Verified source (`framework/cns_templates/personas/technical_writer.yaml:5-11`):**
  ```yaml
  can_edit_code: false
  allowed_write_paths:
    - "docs/**"
    - "README.md"
    - "QUICKSTART.md"
    - "CHANGELOG.md"
    - "docs/i18n/**"
  ```
- **Sibling comparison:**
  - `breakthrough_strategist.yaml` and `researcher.yaml` allow `["docs/research/**", "specs/**/reports/**"]`.
  - `solutions_architect.yaml`, `product_designer.yaml`, `domain_expert.yaml`, and `program_manager.yaml` allow `["specs/**", "docs/**"]`.
  - `is_safe_non_code_path()` (`framework/cns_security.py:1098-1100`) already explicitly blocks any path containing `_cns` or `_eos` unless explicitly listed in `allowed_write_paths` (as done for `backlog_decomposer.yaml`).
- **Real impact:** Because `technical_writer.yaml` omits `specs/**/evidence/**` and `specs/**/reports/**`, any documentation or UX audit card whose deliverable lives in `specs/<EPIC>/evidence/*.md` (like `S2-04`) **cannot** be executed under `persona: technical_writer`—forcing coordinators to assign `solutions_architect` instead, or risk `PersonaPermissionError` on `claim`/`release`/`check-pr`.

### 3.2 Dogfood Finding D2 — `L1_code` vs. `L3_spec_and_backlog` Envelope Friction Blocks Non-Code Personas in Autopilot & Governed PRs
- **Verified chain across four modules:**
  1. **`TIER_LOCKED_PATHS["L3"]` (`framework/cns_mandates.py:345-352`)** classifies **all** of `specs/**`, `**/_cns/**`, `**/_eos/**`, `docs/**`, `README.md`, and `QUICKSTART.md` under `L3_spec_and_backlog`.
  2. **`evaluate_policy_amendment_gate()` (`framework/cns_v19_gates.py:401-409`)** returns `deny_exceeds_actor_tier` whenever `actor_tier` is `L1_code` or `L2_propose` and `target_layer` is `L3_spec_and_backlog`.
  3. **`epic.py claim` (`framework/epic.py:8286-8299`)** checks `owns_paths` whenever `runtime_expansion`, `auto_dispatch`, or `is_autonomous_actor` is true by calling:
     ```python
     check_change_against_envelope(board_root, paths=env_paths, actor_tier="L1", target_layer="L1")
     ```
     Because `check_change_against_envelope()` (`framework/cns_mandates.py:4131-4136`) upgrades `strictest_layer` to `L3_spec_and_backlog` for any path matching `TIER_LOCKED_PATHS["L3"]` (`docs/**`, `specs/**`, `README.md`, `QUICKSTART.md`), and `actor_tier` is hardcoded to `"L1"`, **Autopilot is mechanically blocked at `claim` time from running ANY card whose `owns_paths` targets `docs/**`, `README.md`, `QUICKSTART.md`, or `specs/**`**—which covers 9 of the 13 built-in read-only/writer personas (`technical_writer`, `codebase_mapper`, `solutions_architect`, `product_designer`, `requirements_analyst`, `researcher`, `scientist`, `domain_expert`, `program_manager`)!
  4. **`cns_proof.py` PR Proof Gate (`framework/cns_proof.py:4498-4545`)** enforces `governance.self_improvement_tier` on git diffs. Six of the 9 mandate templates (`solo-builder`, `community-support`, `security-appsec`, `executive-private-backoffice`, `sre-operations`) set `self_improvement_tier: L1`, and three (`docs-knowledge-factory`, `research-formal-methods`, `oss-maintainer-community`) set `self_improvement_tier: L2`—meaning even `docs-knowledge-factory.yaml` (`L2`) blocks `docs/**` and `README.md` (`L3`) in `check-pr` unless `linked_meta_allowed` matches an explicit card `owns_paths` or `self_improvement_tier: L3` is enabled (`full-team-engineering.yaml` is the only template with `L3`).
- **Root-cause diagnosis:** `TIER_LOCKED_PATHS["L3"]` conflates **backlog/constitution/acceptance-criteria metadata** (`**/_cns/**`, `**/_eos/**`, `specs/**/0*.md` specs) with **project documentation and scoped evidence/research deliverables** (`docs/**`, `README.md`, `QUICKSTART.md`, `specs/**/evidence/**`, `specs/**/reports/**`), and `epic.py claim` ignores the card's `persona:` (`can_edit_code: false` + `allowed_write_paths`) when evaluating `check_change_against_envelope()`.
- **Recommended remediation:**
  - **Patch (`v2.0.x`):** Add `specs/**/evidence/**` and `specs/**/reports/**` to `framework/cns_templates/personas/technical_writer.yaml` (`is_safe_non_code_path()` still protects `_cns/**` and `_eos/**`).
  - **Follow-On Epic (`v2.2.0+`):** Split `L3_spec_and_backlog` vs. `L1_docs_and_evidence` (or allow `L1`/`L2` actors to claim & modify non-`_cns/` doc/evidence paths that are explicitly authorized by an assigned card's `owns_paths` and `persona.allowed_write_paths`), and align `docs-knowledge-factory.yaml` (`L2` vs `docs/**`) with Lean 4 `PolicyAmendmentGateMatrix.lean`.

---

## 4. Complete Draft Specification: `/cns-autopilot` Slash Command & Cross-IDE Skill

### 4.1 Design Principles & Non-Negotiable Invariants

1. **Zero-Tax Preservation:** Never create `cns/mandates.yaml`, modify `cns/cns_repo_config.yaml`, or enable `modules/autopilot/` during `status`, `dry-run`, or `stop`. If Autopilot is not installed/configured, `status` and `dry-run` still report cleanly (`configured: false`, Layer-1 safety kernel state) without nagging or polluting non-Autopilot repos.
2. **Pre-Flight Safety Confirmation Before Any Execution:** `/cns-autopilot start` MUST **never** invoke live `cns dispatch` immediately upon invocation. It must first run read-only diagnostics (`autopilot status`, `autopilot budget`, `mandate show`, `dispatch --dry-run`), display a structured **Pre-Flight Safety Checklist**, and wait for explicit human confirmation (`Yes, launch`) before running `dispatch`.
3. **Human-Only Escape Wall:** Never auto-pass `--allow-high-budget`, `--override-capacity`, `--override-skeptic`, or `autopilot canary-unlock` / `autopilot unfreeze` inside `/cns-autopilot start`. If the repo is frozen, in Canary wave-1 lock, or kill-switched, surface the exact human terminal command instead of bypassing it.
4. **Always-On Context Budget Compliance:** Keep `plugins/antigravity-swarmcns/skills/cns-autopilot/SKILL.md` YAML frontmatter strictly `<= 250` chars (well under `450` per-skill and keeping total skill frontmatter `~3,610 <= 5,000` chars).
5. **Brand & Dual-Read Hygiene:** Canonical command name is **`/cns-autopilot`** (never `/eos-autopilot` in new skills/docs); generated instructions prefer `python3 cns/epic.py` (with `framework/epic.py` fallback inside the SwarmCNS source repo, and `~/.cns/bin/cns --repo <path>` for external/`multi_user` repos).

---

### 4.2 Sub-Actions & Behavioral Contract

| Invocation | Mode | What It Runs / Inspects | Expected Output & Behavior |
| :--- | :--- | :--- | :--- |
| **`/cns-autopilot`** *(no args)* | Interactive Router | `autopilot status --json`, `autopilot budget --json`, `kill-switch status --json` | Prints current Autopilot readiness (`enabled`, budget band, kill-switch, active workers) + 4 quick-pick options (`status`, `dry-run`, `start`, `stop`). Zero file edits. |
| **`/cns-autopilot status`** | Read-Only (`$0`) | `autopilot status --json`, `autopilot budget --json`, `autopilot ledger --limit 5 --json`, `kill-switch status --json`, `reflex status --json`, `board status`, plus `autopilot report --since 24h` *(once `v2.2.0` status record lands)* or `.cns-local/AUTOPILOT_STATUS.md` if present. | Summarizes: (1) Run state (`idle` / `running` / `paused_awaiting_human` / `stopped_breaker` / `kill_switch_active`), (2) Budget band + `$spent / $cap`, (3) Active workers & recent `ResultsLedger` win/loss, (4) Any `why_stopped` blocker or pending `DEC-*` / `wait-human`, (5) 1-command next step. |
| **`/cns-autopilot dry-run <epic>`** | Read-Only (`$0`) | `cns ready --epic <epic> --score`, `cns dispatch --epic <epic> --dry-run --json`, `cns reflex eval --dry-run --json`, `cns models status --json` *(if configured)*. | Previews without mutating state: eligible ready cards (and any shielded `awaiting:` / `INB-*` / `DEC-*` cards), effective capability profile (`basic` vs `engineer`), clamped dials (`max_workers`, `max_waves`, `daily_cap_usd`), active runner/model route, and gate verdict (`allow` vs `deny_*`). |
| **`/cns-autopilot start <epic> [flags]`** | Pre-Flight Gate → Explicit Confirm → Bounded Dispatch | **Supported flags:**<br>`--profile basic\|engineer` *(default `basic`)*<br>`--runner dry-run\|claude-code\|codex\|antigravity\|opencode\|custom-local` *(default `dry-run` unless explicitly chosen)*<br>`--max-waves N` *(default `1` Canary)*<br>`--max-workers N` *(clamped by profile/policy)*<br>`--budget-cap-usd X` *(mandatory bound for live runners)*<br>`--timeout SEC` *(per-worker wall cap)*<br>`--report on-blocker\|on-goal\|on-task\|hourly\|daily\|quiet` *(planned `v2.2.0` cadence; persisted or mapped cleanly)*<br>`--multi-wave` / `--self-heal` / `--auto-pr` *(explicit opt-in only)* | **Step 1 (Pre-Flight Checks):** Verify `modules/autopilot/` is installed (if missing, print `install.py --upgrade --with-module autopilot` and stop); run `autopilot status`, `kill-switch status`, `mandate show`, and `dispatch --epic <epic> --dry-run --json`.<br>**Step 2 (Safety Confirmation Box):** Present exact target epic, ready card count, profile, runner + model tier reminder (suggesting `$0` reflex + local/cost-optimized models for long loops), hard stopping conditions (`--max-waves`, `--budget-cap-usd`, `--timeout`), reporting cadence, and `<= 5s` stop command. **Wait for explicit user confirmation.**<br>**Step 3 (Execute Bounded Dispatch):** Run `cns dispatch` with explicit bounded flags (never uncapped), monitor completion, and print final status + `ResultsLedger` outcome + any `why_stopped` handoff. |
| **`/cns-autopilot stop`** | Emergency Halt (`<= 5s`) | `cns kill-switch trigger --actor owner --reason "<user reason or 'Stopped via /cns-autopilot stop'>" --grace-seconds 5.0 --json` (plus `cns board pause` confirmation). | Triggers deterministic `<= 5s` kill-switch (`SIGTERM → SIGKILL` on managed PGIDs, pauses board, archives dirty worktrees via `cns rewind`), prints terminated PIDs/archived attempts, and prints exact resume commands (`kill-switch clear` + `board resume`). |

---

### 4.3 Cross-IDE Delivery Matrix

| IDE / Tool | Source Asset in SwarmCNS Repo | Installed Location via `scripts/install_plugin.py` | Invocation Ergonomics |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `plugins/antigravity-swarmcns/skills/cns-autopilot/SKILL.md` | `~/.gemini/config/plugins/cns/skills/cns-autopilot/SKILL.md` | Native `/cns-autopilot` slash command in chat + `PreInvocation` live directive hook |
| **Claude Code** | `plugins/claude-swarmcns/commands/cns-autopilot.md` (+ skill mirror) | `~/.claude/commands/cns-autopilot.md` (and marketplace `.claude-plugin/`) | Native `/cns-autopilot` slash command (`$ARGUMENTS` captures sub-action & flags) |
| **Cursor (Grok Build)** | `plugins/claude-swarmcns/commands/cns-autopilot.md` + `plugins/antigravity-swarmcns/skills/cns-autopilot/SKILL.md` | `~/.cursor/commands/cns-autopilot.md` & `~/.cursor/skills/cns-autopilot/SKILL.md` | Native `/cns-autopilot` slash command + skill |
| **OpenCode** | `plugins/claude-swarmcns/commands/cns-autopilot.md` + `plugins/antigravity-swarmcns/skills/cns-autopilot/SKILL.md` | `~/.config/opencode/commands/cns-autopilot.md` & `~/.config/opencode/skills/cns-autopilot/SKILL.md` | Native `/cns-autopilot` command + skill |
| **OpenAI Codex** | `plugins/antigravity-swarmcns/skills/cns-autopilot/SKILL.md` | `~/.codex/skills/cns-autopilot/SKILL.md` (and `npx skills add swarmcns/swarmcns`) | `$cns-autopilot` / skill trigger with identical sub-actions |
| **Portable / Hermes (`agent-plugin`)** | `plugins/agent-plugin/skills/cns-autopilot/SKILL.md` | `~/.hermes/` or portable agent plugin bundle | Standard Agent Skills `SKILL.md` discovery |

> **Installer Note:** `scripts/install_plugin.py` already automatically globs `plugins/antigravity-swarmcns/skills/*/SKILL.md` (`_load_bundle_skills()`, `line 168`) and `plugins/claude-swarmcns/commands/*.md` (`_load_slash_commands()`, `line 156`), so adding those two files (plus `plugins/agent-plugin/skills/cns-autopilot/SKILL.md` and `plugins/claude-swarmcns/skills/` if mirrored) wires all 10 `VALID_TARGETS` cleanly with zero installer code changes!

---

### 4.4 Draft `SKILL.md` & `commands/cns-autopilot.md` Content

#### A. Antigravity & Agent-Plugin Skill (`plugins/antigravity-swarmcns/skills/cns-autopilot/SKILL.md`)

*(Frontmatter length: `194` chars — safely `<= 450` chars per-skill and keeps total `18`-skill frontmatter at `3,599 <= 5,000` chars.)*

```markdown
---
name: cns-autopilot
description: Inspect, dry-run, safely launch with pre-flight bounds, or emergency-stop (<=5s) opt-in SwarmCNS Autopilot runs.
license: Apache-2.0
---

# /cns-autopilot — Bounded SwarmCNS Autopilot Control

*(100% opt-in — preserves Zero-Tax default when Autopilot is unconfigured. Substitute `framework/epic.py` inside the SwarmCNS source repo, or `~/.cns/bin/cns --repo <path>` for external/`multi_user` repos.)*

Parse the requested sub-action (`status`, `dry-run <epic>`, `start <epic> [flags]`, `stop`, or interactive overview if empty).

## 1. `status` (Read-Only, `$0`)

Run without mutating state:
```sh
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py kill-switch status --json
python3 cns/epic.py autopilot ledger --limit 5 --json
python3 cns/epic.py board status
```
Summarize run state, budget band (`green`/`amber`/`orange`/`red`) + USD spend, active workers, recent `ResultsLedger` wins/losses, any `why_stopped` blocker or pending `DEC-*`/`wait-human`, and the exact next command.

## 2. `dry-run <epic>` (Read-Only, `$0`)

Preview eligibility, capability bounds, and gates without dispatching:
```sh
python3 cns/epic.py ready --epic <EPIC_DIR> --score
python3 cns/epic.py dispatch --epic <EPIC_DIR> --dry-run --json
python3 cns/epic.py reflex eval --dry-run --json
```
Report eligible cards, shielded `awaiting:`/`INB-*`/`DEC-*` cards, effective profile/dials, and `gate_reason`.

## 3. `start <epic> [--profile basic|engineer] [--runner ...] [--max-waves N] [--budget-cap-usd X] [--report ...]`

**Mandatory Pre-Flight Safety Confirmation (NEVER skip or auto-launch):**
1. Run `autopilot status --json`, `kill-switch status --json`, `mandate show --json`, and `dispatch --epic <EPIC_DIR> --dry-run --json`.
2. If `modules/autopilot/` is not installed, print `python3 /path/to/swarmcns/scripts/install.py --destination . --upgrade --with-module autopilot` and stop.
3. Never auto-bypass `freeze`, `canary` wave-1 lock, `kill-switch`, or human-only flags (`--allow-high-budget`, `--override-capacity`).
4. Present a **Pre-Flight Summary** and **wait for explicit user confirmation** before executing:
   - Target epic & eligible card count
   - Capability profile (`basic` default) & `--runner` (note Smart 3-Tier Routing: `$0` reflex + local/cost-optimized models for continuous loops)
   - Hard stopping bounds (`--max-waves`, `--budget-cap-usd`, `--timeout`, `--once`)
   - Reporting cadence (`--report`) & `<= 5s` stop command (`/cns-autopilot stop`)
5. Only after explicit confirmation, run bounded `cns dispatch` and report final `ResultsLedger` / `why_stopped` state.

## 4. `stop` (Emergency `<= 5s` Halt)

Trigger deterministic halt, pause board, and archive dirty worktrees cleanly:
```sh
python3 cns/epic.py kill-switch trigger --actor owner --reason "Stopped via /cns-autopilot stop" --grace-seconds 5.0 --json
```
Report stopped processes, archived attempts, and exact human resume commands (`kill-switch clear` + `board resume`).
```

#### B. Claude Code / Cursor / OpenCode Command (`plugins/claude-swarmcns/commands/cns-autopilot.md`)

```markdown
---
description: Inspect, dry-run, safely launch with pre-flight confirmation, or emergency-stop (<=5s) opt-in SwarmCNS Autopilot runs.
---

# /cns-autopilot — Bounded SwarmCNS Autopilot Control

Sub-action & options (optional): `$ARGUMENTS`

*(100% opt-in — zero overhead when Autopilot is not enabled; substitute `framework/epic.py` inside the SwarmCNS source repo.)*

Route by `$ARGUMENTS`:
- **Empty or `status`:** Read-only check (`autopilot status --json`, `autopilot budget --json`, `kill-switch status --json`, `autopilot ledger --limit 5 --json`, `board status`). Summarize state, spend band, active agents, blockers, and next step.
- **`dry-run <epic>`:** Run `$0` preview (`ready --epic <EPIC_DIR> --score`, `dispatch --epic <EPIC_DIR> --dry-run --json`, `reflex eval --dry-run --json`) without mutating state.
- **`start <epic> [--profile basic|engineer] [--runner ...] [--max-waves N] [--budget-cap-usd X] [--report ...]`:** Run `dry-run` + `mandate show --json` first, present target epic, profile/runner, hard stopping bounds, reporting cadence, and `<= 5s` stop path, and **wait for explicit human confirmation** before invoking bounded `cns dispatch` (never bypass freeze/canary/human-only gates).
- **`stop`:** Run `python3 cns/epic.py kill-switch trigger --actor owner --reason "Stopped via /cns-autopilot stop" --grace-seconds 5.0 --json` and report resume commands.
```

---

## 5. Onboarding Table: "Choose Your Autonomy Level" (Levels 0–5)

Designed per `docs/DOCS_STYLE_GUIDE.md` (plain English first, zero code-pill soup, copy-ready command column, progressive disclosure) for direct drop-in to `README.md` (*Ways to Use SwarmCNS*) and `QUICKSTART.md`:

### Choose Your Autonomy Level (Levels 0–5)

Start at **Level 0** for everyday coding—every higher level is 100% opt-in and preserves full Git safety, file locks, and verification receipts underneath.

| Level | Mode | Who Drives Execution | Best For | Primary Command / Entry Point | Safety Guardrails |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **Solo Git Memory** | You + 1 coding chat | Day-to-day features, bug fixes, and preserving decisions across chat resets | `cns new` → `claim` → `verify` → `release` (`/cns-card`) | Zero ceremony, POSIX `flock`, SHA-256 verification receipts |
| **1** | **Guided Next-Card Loop** | 1 coding agent pulling from your prioritized queue | Working steadily through a small backlog with human review per card | `/cns-next` | Precedence checks, `owns_paths` collision lock, strict `verify` |
| **2** | **Coordinated Swarms, Teams, Panels & Workflows** | Parallel chats/IDEs (`/swarm`) + optional Specialist Personas, Named Teams & Dialectical Panels | Multi-file features, cross-IDE teamwork, architectural debates, and repeatable SDLC or R&D pipelines | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Disjoint `owns_paths` locks, read-only personas (`can_edit_code: false`), `awaiting: human` shields |
| **3** | **Autopilot Canary** *(First Unattended Step)* | Opt-in local Autopilot running **1 card at a time** | Trying unattended execution safely on a scoped task or in the `$0` Test Lab | `/cns-autopilot dry-run <epic>` → `/cns-autopilot start <epic> --once` | Isolated Git worktree, Canary wave-1 lock, `basic` profile, `<= 5s` kill-switch |
| **4** | **Bounded Multi-Wave Autopilot** | Autopilot v2 (`3A–3D`) advancing a multi-card DAG within hard caps | Overnight sprints with bounded self-healing and Draft PRs ready for morning review | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red spend caps, monotonic `3A` self-heal, Cross-Model `@verifier`, Draft-only Auto-PR |
| **5** | **Reflex-Driven Continuous Autopilot** | `$0` local Reflex rules waking workers only on actionable events | Continuous Inbox triage, CI repair, or multi-day autonomous factories | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` Constitution, 3-Choice Policy Studio, `DEC-*` blocking, Causal Rollback, `L4` human-only wall |

**Try Level 3–5 safely in 60 seconds (`$0` tokens):** Run SwarmCNS's clean-room Advanced Test Lab in a disposable temporary Git repo before touching your real project:

```sh
# 1. Run all 7 deterministic Autopilot, Breaker, Panel, Team & Workflow suites ($0 tokens)
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

---

## 6. Exact Touchpoint Inventory: Quick Patch (`v2.0.x`) vs. Follow-On Epic (`v2.2.0+`)

Classified strictly by scope, schema/i18n/formal impact, and `038_002_APL` §5 triage criteria:

### 6.1 Quick Patch Candidates (`v2.0.x` — Small, Zero-Schema-Break Fixes)

| # | Area | Exact File(s) & Line/Symbol Touchpoints | Change Summary & Verification |
| :--- | :--- | :--- | :--- |
| **P1** | **`technical_writer` Evidence Write Scope** | `framework/cns_templates/personas/technical_writer.yaml:6-11` | Add `"specs/**/evidence/**"` and `"specs/**/reports/**"` to `allowed_write_paths` (`is_safe_non_code_path()` continues blocking `_cns/**` / `_eos/**`). Verify via `tests/test_persona_containment*.py` & `pytest -q`. |
| **P2** | **Autonomy Ladder + Safe Lab Link in Front-Door Docs** | `README.md` (§1 *Ways to Use SwarmCNS* + §4 Autopilot intro), `QUICKSTART.md` (§5 add Runbook 8 for safe Autopilot / `examples/advanced-test-lab/`, surface Personas/Teams/Panels/Workflows), `docs/i18n/{README,QUICKSTART}.*.md` (all `14` files) | Insert the Levels 0–5 *Choose Your Autonomy Level* table + 60-second `examples/advanced-test-lab/` command + refresh all `14` `docs/i18n/` SHA-256 headers. Verify via `pytest -q tests/test_readme_and_quickstart.py` & `scripts/check_cns_invariants.py`. |
| **P3** | **Handbook Count, Brand & Legacy `/eos` Drift Cleanup** | `docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md:43,60-62,119,246,259,284`, `WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md:18,22,23,69,175,201`, `IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md:22,37,47,72,112`, `docs/FAQ.md:745` | Sync `13` personas, `5` teams, `17` skills (`18` once `/cns-autopilot` ships), `67`/`69` MCP tools, and canonical `/cns*` / `cns` CLI names. Verify via `tests/test_readme_and_quickstart.py` & `scripts/check_cns_invariants.py`. |
| **P4** | **`$0` Chat Assistant Autonomy & Lab Answers** | `framework/cns_control.py:4456-4475,4646-4647,4729-4730`, `framework/CNS_ASSISTANT_KNOWLEDGE.md` | Teach `$0` Chat Assistant to answer *"autonomy levels"*, *"how to try autopilot safely"* (`examples/advanced-test-lab/`), and *"personas/teams/panels/workflows"* cleanly. Verify via Dashboard chat unit tests. |
| **P5** | **Topbar Pill Visibility on Non-Kill-Switch Stops** | `framework/site_assets/app.js:25404-25408` (`syncAutopilotControlPill`) | Keep `#autopilotStatusPill` visible whenever Autopilot has an active stop/pause/breaker/freeze state (not solely `ks.active || band !== "green" || agents.length > 0 || spent > 0`). |

---

### 6.2 Follow-On Epic (`v2.2.0+` — New UX Surfaces, 14-Locale i18n, Cross-IDE Skill & Envelope Upgrades)

| # | Area | Exact File(s) & Symbol Touchpoints | Scope & Required Gates |
| :--- | :--- | :--- | :--- |
| **E1** | **Ship `/cns-autopilot` 18th Skill & Cross-IDE Slash Command** | `plugins/antigravity-swarmcns/skills/cns-autopilot/SKILL.md`, `plugins/claude-swarmcns/commands/cns-autopilot.md`, `plugins/agent-plugin/skills/cns-autopilot/SKILL.md`, `plugins/antigravity-swarmcns/README.md:9`, `framework/CNS_ASSISTANT_KNOWLEDGE.md:50`, `framework/cns_control.py:4646-4647`, `README.md:315`, `QUICKSTART.md:64`, `docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`, `docs/i18n/*` | Implement §4 specification (`status`, `dry-run`, `start` with mandatory pre-flight confirm, `stop`), update skill/command counts (`17` slash commands / `18` skills), and verify `scripts/check_cns_invariants.py` (`MAX_TOTAL_SKILL_FRONTMATTER_CHARS <= 5,000`) + `install_plugin.py --dry-run` across all 10 targets. |
| **E2** | **Dashboard `Modules → Autopilot` Status Record, Cadence & Stop-and-Ask UX** | `framework/site_assets/app.js:25507-25928` (`renderAutopilotModuleBody`, `bindAutopilotModuleEvents`), `framework/cns_site.py:1412-1413,8039` (`/api/autopilot/status` + new report/dry-run endpoints), `framework/site_assets/i18n/{locales.json,en.json + 13 locales}` | Add: (1) Periodic Status Digest panel (`AUTOPILOT_STATUS.md` + `autopilot_status_log.jsonl`), (2) Structured `why_stopped` Stop-and-Ask handoff banner with 1-command resume, (3) Unified `frozen` / `canary_active` / `cooloff_active` status pills (eliminating `Audit → Governance` split-brain), (4) Reporting cadence selector (`on_blocker_or_question`, `on_goal_complete`, `on_task_complete`, `schedule`), (5) `$0` Dry-Run Preview button. Requires 14-language native translations (`tests/test_i18n_v110.py`) & live Light/Dark/RTL browser QA. |
| **E3** | **Dashboard Visibility for Panels, Personas, Teams & Composable Workflows** | `framework/site_assets/app.js`, `framework/cns_site.py`, `framework/site_assets/i18n/*.json` (`14` locales) | Surface read-only badges & inspector drawers when opted in: active card `persona:` containment summary (`can_edit_code: false`), epic/card `team:` roster (`human:<handle>` seats), Dialectical Panel round notes, and `loop_contract` iteration progress (`iteration / max_iterations`), preserving strict Zero-Tax silence when unused. |
| **E4** | **Fix `L1_code` vs. `L3_spec_and_backlog` Persona Envelope Friction** | `framework/epic.py:8286-8299`, `framework/cns_mandates.py:345-369,516-543,4102-4158`, `framework/cns_v19_gates.py:401-412`, `framework/cns_proof.py:4498-4545`, `framework/cns_templates/mandates/docs-knowledge-factory.yaml`, `formal/lean/` (`PolicyAmendmentGateMatrix.lean`) | Decouple **persona-authorized docs/evidence** (`docs/**`, `README.md`, `QUICKSTART.md`, `specs/**/evidence/**`, `specs/**/reports/**`) from **backlog/charter/acceptance mutations** (`**/_cns/**`, `**/_eos/**`), honor `persona.allowed_write_paths` in Autopilot claim checks, and re-export + verify Lean 4 `PolicyAmendmentGateMatrix.lean` (`0 sorry`). |
| **E5** | **FAQ & Handbook Deep-Links for Status Reporting & Autonomy Ladder** | `docs/FAQ.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md`, `docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md` | Document `cns autopilot report`, `cns_autopilot_report` MCP tool, 4-tier escalation matrix, `/cns-autopilot`, and Autonomy Levels 0–5 across handbooks and FAQ. |
