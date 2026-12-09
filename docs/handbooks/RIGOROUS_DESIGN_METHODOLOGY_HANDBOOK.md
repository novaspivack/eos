# EOS Rigorous Design Methodology (`/eos-design`) Handbook

This handbook documents EOS's **13th native slash command** (`/eos-design`) and its companion YAML templates and blueprints for designing UIs, developer workflows, APIs/schemas, and system simplifications without ceremony bloat.

## Table of Contents

1. [Overview & Anti-Bloat Triage Gate](#1-overview--anti-bloat-triage-gate)
2. [4-Mode Design Classification](#2-4-mode-design-classification)
3. [Optional Host Design Skill Integration](#3-optional-host-design-skill-integration)
4. [Role-Matched Cold Critics (`>= 2`)](#4-role-matched-cold-critics--2)
5. [YAML Templates & Blueprints (`rigorous-design-loop`, `system-redesign-audit`)](#5-yaml-templates--blueprints-rigorous-design-loop-system-redesign-audit)
6. [Live Visual QA & Owner Sign-Off](#6-live-visual-qa--owner-sign-off)
7. [Related Documentation](#7-related-documentation)

---

## 1. Overview & Anti-Bloat Triage Gate

Design reviews fail in two opposite ways: shipping cluttered, inconsistent interfaces with zero critique, or forcing a heavy multi-agent ceremony onto a 10-line copy fix. `/eos-design` solves both by starting with an explicit **Step 0a Anti-Bloat Triage Gate**:

- **Skip the multi-critic loop (`< 30 LOC`):** If the task is a small, obvious tweak (under ~30 lines changed, copy adjustment, single-control polish, or mechanical refactor with zero new UI surface, API, or schema), execute directly as a normal scoped card.
- **Run `/eos-design` (`>= 30 LOC` or new surface/API/schema):** Proceed through 4-mode classification, role-matched cold critics, tension synthesis, optional live Visual QA, and owner/skeptic sign-off.

`/eos-design` is available natively across Antigravity (`plugins/antigravity-eos/skills/eos-design/SKILL.md`), Portable Agent Plugin (`plugins/agent-plugin/skills/eos-design/SKILL.md`), Claude Code, Cursor, and OpenCode (`plugins/claude-eos/commands/eos-design.md`, installed via `scripts/install_plugin.py`).

[↑ Back to Top](#table-of-contents)

---

## 2. 4-Mode Design Classification

Every non-trivial design task is classified into one primary mode so critics focus on the right failure modes:

| Mode | Focus Areas | Primary Artifacts |
| :--- | :--- | :--- |
| **`visual_ui`** | Pages, dashboards, layouts, visual hierarchy, dark/light/RTL surfaces, touch targets | `design-brief`, `design-multi-critic`, `design-visual-review` |
| **`product_workflow`** | CLI ergonomics, onboarding journeys, multi-step flows, safe defaults, actionable errors | `design-brief`, `design-multi-critic` |
| **`system_api_data`** | Schemas, state machines, APIs, MCP tools, bridges, storage contracts, backward compatibility | `design-brief`, `design-multi-critic`, `formal-verify` |
| **`redesign_audit`** | Simplifying or untangling an existing cluttered, slow, or inconsistent surface | `system-redesign-audit` blueprint |

[↑ Back to Top](#table-of-contents)

---

## 3. Optional Host Design Skill Integration

When your active IDE or agent harness exposes a complementary visual/frontend skill (for example, `modern-web-guidance` or a design-system style guide), `/eos-design` offers or loads it opportunistically for `visual_ui` and `redesign_audit` work.

- **Zero hard coupling:** `/eos-design` has zero external runtime or skill dependencies and works 100% standalone in any CLI, IDE, or headless CI environment.

[↑ Back to Top](#table-of-contents)

---

## 4. Role-Matched Cold Critics (`>= 2`)

Instead of generic "review this" prompts, `/eos-design` dispatches at least two independent read-only cold critics matched to the classified mode:

| Mode Group | Critic 1 | Critic 2 (+ Optional 3rd) |
| :--- | :--- | :--- |
| **`visual_ui` / `product_workflow`** | **Principal UI/UX Designer:** visual hierarchy, progressive disclosure, mobile (`390×844`) & RTL (`ar`/`he`) responsiveness, touch targets, zero clutter | **First-Time Clueless User:** cold-eye clarity, jargon removal, missing defaults, dead ends, actionable errors |
| **`system_api_data` / `redesign_audit`** | **Principal Systems Architect:** single-owner state transitions, minimal coupling, failure modes, backward compatibility | **First-Time Clueless User / Operator:** ergonomics, footguns, discoverability, safe defaults *(+ **Security Critic** when trust boundaries apply)* |

Synthesize critic tensions into one crisp, minimal design brief—explicitly cutting speculative features before writing implementation code.

[↑ Back to Top](#table-of-contents)

---

## 5. YAML Templates & Blueprints (`rigorous-design-loop`, `system-redesign-audit`)

Use the pure-YAML design templates (`design-brief`, `design-multi-critic`, `design-visual-review`) directly or materialize an entire design loop atomically:

```sh
# 1. Start a new UI or workflow feature with the Rigorous Multi-Critic Design Loop
python3 eos/epic.py blueprint apply rigorous-design-loop --epic specs/EPIC_001_UX --var feature="Inbox Triage Drawer" --var mode="visual_ui" --var surface="Kanban & Inspector" --var has_ui="true"

# 2. Audit and simplify an existing cluttered surface
python3 eos/epic.py blueprint apply system-redesign-audit --epic specs/EPIC_001_UX --var system="Settings Modal" --var mode="redesign_audit" --var surface="Settings Dialog" --var has_ui="true"
```

[↑ Back to Top](#table-of-contents)

---

## 6. Live Visual QA & Owner Sign-Off

Whenever a design touches user-facing UI (`has_ui="true"`):

1. **Multi-viewport & theme QA (`design-visual-review`):** Verify Desktop (`1440×900`) Light & Dark, RTL (`ar` or `he` with `<html dir="rtl">`), and Mobile (`390×844`) with `0` console errors, `0` unexpected `4xx`/`5xx` API responses, and `0` horizontal overflow (`scrollWidth <= innerWidth`).
2. **Direct screenshot inspection:** Open and visually inspect captured PNGs directly (`read_file` / browser inspection) rather than relying solely on unit tests.
3. **Owner & Skeptic sign-off:** Record resolved contracts in `_eos/DECISIONS.md`, regenerate the DAG (`epic.py render`), run `epic.py verify` + `epic.py orchestrator skeptic --solo`, and surface any remaining product/UX tradeoffs under `## Decisions for you`.

[↑ Back to Top](#table-of-contents)

---

## 7. Related Documentation

- **[Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — `design-brief`, `design-multi-critic`, `design-visual-review`, and UI Highlight Decks.
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Installing all `13` native `/eos*` slash commands across IDEs.
- **[EOS Best Practices Handbook](EOS_BEST_PRACTICES_HANDBOOK.md)** — Crucibles, Cold-Eye/Align audits, and phased handoffs.

[↑ Back to Top](#table-of-contents)
