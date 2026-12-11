---
id: IDE-30-B
title: "Full Quantitative Context-Window Footprint & Progressive-Disclosure Audit — Deferred Part B of IDE-30"
stage: IDE
lane: null
gate: null
status: deferred
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, context-window, progressive-disclosure, token-efficiency, constitution, skills, mcp, v1.10.1, crucible]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-30-B — Full Quantitative Context-Window Footprint & Progressive-Disclosure Audit (Part B)

## Scope

Deferred Part B of `IDE-30` (`v1.10.1` Heavy-Duty Crucible; re-targeted from `v1.10.0` after `EPIC_033_GOV` promoted to `v1.10.0`). Part A (lightweight always-on context-budget CI ratchet in `scripts/check_eos_invariants.py` covering `AGENTS.md`, `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `plugins/antigravity-eos/rules/AGENTS.md`, and passive skill frontmatter totals) shipped in `v1.9.3` (`EPIC_032_PRV/S2-02`).

Remaining Part B scope for `v1.10.1`:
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
3. **Concrete Optimization Plan:**
   - Recommend concrete trims/refactors and tighten CI context-budget ceilings based on empirical measurements.

## Acceptance

- Durable quantitative context-footprint report inside the `v1.10.1` Heavy-Duty Crucible.
- Clear always-on vs. on-demand boundary for Constitution, rules, skills, `brief`, `recall`, `StartupContextMiddleware`, and MCP profiles.
- Actionable trim cards queued for `v1.10.1`.

## Key facts

- Split from `IDE-30` after Part A (always-on context-budget CI ratchet) shipped in `v1.9.3` (`EPIC_032_PRV/S2-02`); Part B remains queued for the `v1.10.0` Heavy-Duty Crucible.

## History

- 2026-12-10 20:10 ET — created as clean deferred Part B split of `IDE-30` (`v1.10.0` full multi-layer context-window & progressive-disclosure audit) after `IDE-30` Part A shipped in `v1.9.3`.

## Remaining

- Fold directly into the `v1.10.1` Heavy-Duty Crucible scope.
