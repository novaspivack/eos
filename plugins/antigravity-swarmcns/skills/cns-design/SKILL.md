---
name: cns-design
description: Run SwarmCNS Rigorous Design Loop — anti-bloat triage (<30 LOC skip), 4-mode classification, optional host design skill, >=2 role-matched cold critics, visual QA, and owner/skeptic sign-off.
license: Apache-2.0
---

# /cns-design — Rigorous Multi-Critic Design Loop

Design, simplify, or audit a UI, workflow, API/schema, or existing surface with zero ceremony bloat.

## Step 0a — Anti-Bloat Triage Gate

Check whether the change is a small, obvious tweak (`< 30 LOC`, copy fix, single-control polish, or mechanical edit with zero new UI surface, API, or schema):
- **If `< 30 LOC` and low-risk:** Skip the multi-critic loop and execute directly as a normal scoped card.
- **Otherwise:** Proceed through Steps 0b–3 (or apply `rigorous-design-loop` / `system-redesign-audit` / `design-direction-sprint` via `epic.py blueprint apply` — see the Design Mode Selector).

## Design Mode Selector

Pick the blueprint that matches the ask before running the loop:

| If the ask is... | Apply | Notes |
| :--- | :--- | :--- |
| One agreed design to refine and ship | `rigorous-design-loop` | Steps 0b–3 below |
| Audit or simplify an existing system or surface | `system-redesign-audit` | Read-only audit, no alternatives |
| **Compare several visual directions, overhaul an IA, or pick a look before building** | **`design-direction-sprint`** (or `design-to-delivery` to continue through build and hardening) | `python3 cns/epic.py blueprint apply design-direction-sprint --epic <EPIC_DIR> --var product="<product>" --var surface="<surface>"` |

`design-direction-sprint` runs Stage S1 (precedent lookup, code-grounded IA noise audit, offline direction portfolio, independent visual QA), stops at a **human direction pick**, then Stage S1b weaves the chosen direction app-wide (`include_app_wide_spine=true`). No production code changes before the pick.

- **Precedent ladder (`--var precedent_source=auto|mobbin|refs_dir|first_principles`):** prefer live Mobbin precedent when its MCP/plugin is installed (if absent, mention once that installing it enables shipped-product lookup, then continue); otherwise use local screenshots/brand kit via `--var refs_dir="<dir>"`; otherwise run tagged first-principles `Judgement:` calls. Never fabricate external citations.
- **Craft skills:** opportunistically load a locally installed craft skill such as `modern-web-guidance` for the portfolio and spine; never require one.
- **Team:** `epic.py teams enable design_studio` (lead `product_designer`, read-only persona) pairs with the `design-to-delivery` workflow.

## Step 0b — 4-Mode Classification

Classify the target into one primary mode:
1. **`visual_ui`** — pages, dashboards, layouts, visual hierarchy, dark/light/RTL surfaces.
2. **`product_workflow`** — CLI ergonomics, onboarding journeys, multi-step flows, defaults, error recovery.
3. **`system_api_data`** — schemas, state machines, APIs, MCP tools, bridges, storage contracts.
4. **`redesign_audit`** — simplifying or untangling an existing cluttered, slow, or inconsistent surface.

## Step 0c — Optional Host Design Skill Offer

If the active IDE/host exposes a complementary visual or frontend design skill (for example, `modern-web-guidance` or UI styling guidelines), offer or load it opportunistically for `visual_ui` / `redesign_audit`. Never require it — `/cns-design` must work 100% standalone.

## Step 1 — Role-Matched Cold Critics (`>= 2`)

Run at least 2 independent read-only cold critics tailored to the classified mode:
- **`visual_ui` / `product_workflow`:**
  1. **Principal UI/UX Designer:** visual hierarchy, progressive disclosure, mobile/RTL responsiveness, touch targets, zero clutter.
  2. **First-Time Clueless User:** cold-eye clarity, jargon, missing defaults, dead ends, and actionable error messages.
- **`system_api_data` / `redesign_audit`:**
  1. **Principal Systems Architect:** single-owner state transitions, minimal coupling, failure modes, backwards compatibility.
  2. **First-Time Clueless User / Operator:** ergonomics, footguns, discoverability, safe defaults (plus **Security Critic** when trust boundaries apply).

## Step 2 — Tension Synthesis & Live Visual QA

1. Synthesize critic tensions into one crisp, minimal design brief (`design-brief` + `design-multi-critic` cards), cutting speculative features and bloat.
2. Implement the agreed minimal design cleanly.
3. **If UI is touched:** Run live Visual QA (`design-visual-review`) at Desktop (`1440x900`) and Mobile (`390x844`), Light & Dark themes, and LTR + RTL (`ar`/`he`) layouts, checking `0` console/4xx/5xx errors, `0` horizontal overflow, and inspecting captured screenshots directly.

## Step 3 — Owner / Skeptic Sign-Off

1. Record resolved contracts in the owning spec / `_cns/DECISIONS.md` and regenerate the DAG (`epic.py render --epic <EPIC_DIR>`).
2. Run `epic.py verify` and Skeptic checks (`epic.py orchestrator skeptic --solo --epic <EPIC_DIR>`).
3. Surface any genuine unresolved product or UX tradeoffs under a numbered `## Decisions for you` section with clear recommendations.
