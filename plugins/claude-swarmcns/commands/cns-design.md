---
description: Run SwarmCNS Rigorous Design Loop — anti-bloat triage (<30 LOC skip), 4-mode classification, optional host design skill, >=2 role-matched cold critics, visual QA, and owner/skeptic sign-off.
---

# /cns-design — Rigorous Multi-Critic Design Loop

Target design/feature/surface: `$ARGUMENTS`

1. **Step 0a — Anti-Bloat Triage Gate:** If the change is `< 30 LOC` (copy tweak, minor polish, zero new UI/API/schema), skip the multi-critic loop and execute directly as a normal scoped card. Otherwise continue (or apply `rigorous-design-loop` / `system-redesign-audit` / `design-direction-sprint` via `epic.py blueprint apply`).
   **Design Mode Selector:** one agreed design -> `rigorous-design-loop`; audit an existing system -> `system-redesign-audit`; compare several visual directions or overhaul an IA before building -> `design-direction-sprint` (or `design-to-delivery` through build and hardening). The sprint prefers live Mobbin precedent when installed (otherwise mention once that installing it enables shipped-product lookup, then continue), falls back to local `--var refs_dir="<dir>"` references or tagged first-principles `Judgement:` calls, opportunistically uses an installed craft skill such as `modern-web-guidance`, stops at a human direction pick after Stage S1, then weaves the chosen direction app-wide (Stage S1b, `include_app_wide_spine=true`).
2. **Step 0b — 4-Mode Classification:** Classify into `visual_ui`, `product_workflow`, `system_api_data`, or `redesign_audit`.
3. **Step 0c — Optional Host Design Skill Offer:** Opportunistically offer/load an available host visual design skill (e.g., `modern-web-guidance`) for UI modes — zero hard dependency.
4. **Step 1 — Role-Matched Cold Critics (`>= 2`):** Run at least 2 independent read-only cold critics matching the mode:
   - `visual_ui` / `product_workflow`: **Principal UI/UX Designer** + **First-Time Clueless User**.
   - `system_api_data` / `redesign_audit`: **Principal Systems Architect** + **First-Time Clueless User / Operator** (plus Security Critic if trust boundaries apply).
5. **Step 2 — Tension Synthesis & Visual QA:** Synthesize tensions into a minimal design brief, implement cleanly, and if UI is touched inspect live Desktop (`1440x900`) and Mobile (`390x844`) Light/Dark/RTL screenshots (`0` console/4xx/5xx errors, `0` overflow).
6. **Step 3 — Owner / Skeptic Sign-Off:** Persist resolved contracts in specs / `_cns/DECISIONS.md`, run `epic.py render --epic <EPIC_DIR>`, `epic.py verify`, and `epic.py orchestrator skeptic --solo --epic <EPIC_DIR>`, and list genuine unresolved tradeoffs under `## Decisions for you`.
