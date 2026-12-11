---
id: IDE-30
title: "Context-Window Footprint & Progressive-Disclosure Audit (Rules, Constitution, Skills, Brief, Recall & MCP Schemas)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_032_PRV/S2-02"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, context-window, progressive-disclosure, token-efficiency, constitution, skills, mcp, v1.10.0, crucible]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-30 — Context-Window Footprint & Progressive-Disclosure Audit (`v1.10.0` Heavy-Duty Crucible)

## Why This Matters

As EOS has grown to 19 Doctor checks, 60 MCP tools, 15 skills, 41 handbooks, Default EOS AI Constitution (`Layer 0.5`), Policy Studio mandates, `eos recall`, and Autopilot middleware, we must verify mechanically that EOS is **not silently bloating agent context windows** on every turn — while also ensuring agents always retain the lean, high-signal signposts needed to discover and obey every invariant (including the Constitution in Autopilot and on-demand index pointers for deeper specs/handbooks).

## Scope

1. **Full Quantitative Byte & Token Inventory:**
   - Measure exact char/token footprints injected at every layer:
     - Always-on rules (`AGENTS.md`, `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, plugin rules).
     - Passive skill frontmatter across all 15 skills (`eos skills context-bill --json`).
     - Per-card `epic.py brief` output (card + decisions + `eos recall` footer + `eos_methodologies` recommendations).
     - `StartupContextMiddleware` & Autopilot worker prompts (Constitution `Layer 0.5` summary vs. full text, mandates, Negative Memory).
     - MCP tool definitions (`60` tools across `readonly` / `owner_readonly` / `inbox_only` / `cos` / `full`) and `eos://` resources.
2. **Always-On vs. On-Demand Architecture Audit:**
   - Separate what **must always be present** (critical invariants, compact Constitution guardrails for Autopilot, thin discovery index so agents know *what exists and where to look*) from what should load **strictly on demand** (deep checklists, full handbook prose, full schemas).
   - Verify whether any critical capability lacks an always-on signpost (making agents miss it) OR whether any verbose block is needlessly injected on every turn.
3. **Concrete Optimization Plan & CI Context Budget Ratchet:**
   - Recommend concrete trims/refactors and add an automated CI context-budget check so future releases cannot regress always-on token footprint silently.

## Acceptance

- Durable quantitative context-footprint report inside the `v1.10.0` Heavy-Duty Crucible.
- Clear always-on vs. on-demand boundary for Constitution, rules, skills, `brief`, `recall`, `StartupContextMiddleware`, and MCP profiles.
- Actionable trim cards (and CI token/byte budget ratchet) queued for `v1.10.0`.

## Key facts

- Queued explicitly by Project Owner (`2026-12-10`) for inclusion in the `v1.10.0` Heavy-Duty Crucible.

## History

- 2026-12-10 11:51 ET — created (deferred, slated for `v1.10.0` Heavy-Duty Crucible) per Project Owner request to audit context-window efficiency, Constitution injection, and always-on index signposting.
- 2026-12-10 20:10 ET — status deferred → moved. Part A (always-on context-budget CI ratchet in `scripts/check_eos_invariants.py`) shipped in `EPIC_032_PRV/S2-02` (`v1.9.3`); full quantitative multi-layer context-window footprint & progressive-disclosure audit split cleanly into `IDE-30-B` for `v1.10.0`.

## Remaining

- Remaining Part B scope tracked in `IDE-30-B` for the `v1.10.0` Heavy-Duty Crucible.
