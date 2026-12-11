---
id: IDE-32
title: "Two-Phase CMO + Chief Editor Overhaul (README Breakthrough Positioning, 41 Handbooks Story/Worked-Example Standard, Pitch Ladder & Show HN Launch Kit)"
stage: IDE
lane: null
gate: null
status: deferred
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, editorial, cmo, marketing, readme, handbooks, knowledge-factory, crm-business-ops, hacker-news, i18n, v1.10.1]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-32 — Two-Phase CMO + Chief Editor Overhaul (`README.md`, 41 Handbooks, Pitch Ladder & `Show HN` Kit)

## Why This Matters

EOS is a genuine breakthrough in Git-native multi-agent swarm intelligence, metaswarms, constitutional autopilot, and verifiable software/knowledge factories — **but today's `README.md` and handbooks bury the breakthrough under technical details**, making EOS read like a dense collection of tools (or redundant to built-in IDE swarms) instead of an irresistible, next-generation control plane. Many handbooks (such as `KNOWLEDGE_FACTORY_HANDBOOK.md` and `CRM_OUTREACH_AND_OPS_HANDBOOK.md`) jump straight into CLI flags and jargon ("Knowledge decays silently", ambiguous "Ops" vs. DevOps) without first explaining the concept, use cases, or a concrete worked example.

## Scope

Three-phase execution (Phase 1 & 2 before `v1.10.0`; Phase 3 refresh right before `v1.10.0` launch):

1. **Phase 1 — Diagnose, Collaborate on `.eos-board/` & Recommend Outlines (Read-Only; Owner Approval Gate):**
   - Two collaborating personas via EOS `.eos-board/`:
     - **DevRel CMO Persona:** Competitive README study (LangChain, LangGraph, CrewAI, etc.), breakthrough positioning ("why EOS makes Antigravity/Claude/Cursor swarms dramatically more powerful, not redundant"), Top-10 "Why You Should Care" hooks, **Pitch Ladder** (1-sentence, 1-blurb, 1-paragraph), and draft **`Show HN` launch headline + founder top comment** for `v1.10.0`.
     - **Chief Technical Editor Persona:** Dual-audience narrative design (somewhat technical agent users + very technical engineers), restructured `README.md` outline (Why EOS & Breakthrough Positioning → Quick Start → **TOC moved up** → **"Ways to Use EOS"** [single-IDE day-to-day, parallel multi-chat in one IDE, cross-IDE, Metaswarms, Optional Constitutional Intelligent Autopilot with tunable autonomy & token-burn/local-model advisory, Domain Factories: Software / Knowledge / Theoretical Research / Lean 4 Theorem-Proving / CRM & Business Operations] → What's New moved below TOC), and a **Standard 5-Part Handbook Architecture** for all 41 handbooks:
       1. Executive Summary ("What is this? What is it for? Why should I care?")
       2. Real-World Use Cases
       3. Concrete High-Level Worked Example ("What it actually looks like in EOS")
       4. Step-by-Step Setup & Implementation Guide ("Here are the steps to do this")
       5. Full Technical Specification & Reference Details
   - Explicitly fix `KNOWLEDGE_FACTORY_HANDBOOK.md` (explain what a Knowledge Factory is, clarify that freshness/TTL checks prevent *doc rot* and **never delete knowledge**), clarify `CRM_OUTREACH_AND_OPS_HANDBOOK.md` as **CRM & Business Operations** (distinct from DevOps), and include the Autopilot token-burn / local-model advisory (`IDE-31`).
   - Present concise outlines + "why this is better" rationale for Project Owner approval before editing.
2. **Phase 2 — Implement Approved Overhaul (Pre-`v1.10.0`):**
   - Rewrite `README.md`, `QUICKSTART.md`, and handbooks to the approved standard; sync `framework/EOS_ASSISTANT_KNOWLEDGE.md` and all 14 `docs/i18n/` front-door translations; verify `check_eos_invariants.py` and full doc/i18n tests.
3. **Phase 3 — Post-`v1.10.1` Final Editorial Refresh:**
   - Re-pass affected handbooks, `README.md`, and the `Show HN` launch kit after the `v1.10.1` Heavy-Duty Crucible lands, right before the `v1.10.1` public launch.

## Acceptance

- Phase 1 outlines, Pitch Ladder, `Show HN` draft, and 41-handbook triage approved by Project Owner.
- Phase 2 applied cleanly with 100% passing doc/link/anchor/i18n ratchets (`scripts/check_eos_invariants.py`, `tests/test_readme_and_quickstart.py`, `tests/test_eos_assistant.py`).
- Phase 3 refresh tracked for final `v1.10.1` release gate.

## Key facts

- Executed in a dedicated `/swarm` Editorial & CMO chat right after `v1.9.1` and **before** resuming the paused `v1.10.0` Heavy-Duty Crucible.

## History

- 2026-12-10 11:51 ET — created per Project Owner direction for immediate dedicated Editorial + CMO `/swarm` execution (Phase 1 Diagnose -> Approve -> Phase 2 Implement) plus a post-`v1.10.0` refresh pass.
- 2026-12-10 13:45 ET — Phase 1 (CMO + Chief Editor diagnosis, Pitch Ladder, `Show HN` draft, and 5-Part Handbook Architecture) approved and Phase 2 shipped in `v1.9.2` (`README.md`, `QUICKSTART.md`, `docs/COMPARISON_MATRIX.md`, `docs/DOCS_STYLE_GUIDE.md`, all 41 operational handbooks, 14-file `docs/i18n/`, `CHANGELOG.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and `framework/eos_control.py`).

## Remaining

- Phase 3 final editorial refresh (affected handbooks, `README.md`, and final `Show HN` launch kit polish) remains queued for the end of `v1.10.1` right before public launch.
