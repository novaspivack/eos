---
id: EPIC_015_UX2
title: "Dashboard v1.0.8 Present-First Focus, Custom Kanban Streams CRUD, Pill Overflow Fix & Floating Chat FAB"
status: complete
scope: "Unify Present-First Auto-Follow focus & ET/UTC recency across all 7 Dashboard tabs and 3 Progress Map modes, add Kanban Recently Added column + pill truncation fix, implement safe CSRF-gated Custom Stream Create/Delete/Reassign CRUD, and add a zero-occlusion floating EOS Assistant FAB for EOS v1.0.8."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: []
created: "2026-12-07"
---

# Dashboard v1.0.8 Present-First Focus, Custom Kanban Streams CRUD, Pill Overflow Fix & Floating Chat FAB — Charter

## Goal and north star

Make every view of the EOS Dashboard immediately open to **the present** (currently running epic first, otherwise most recently worked-on/added epic, auto-following live updates without getting stuck), eliminate Kanban card pill overflow bugs, empower users to create and safely delete/reassign custom Kanban streams, and make EOS Assistant effortlessly discoverable via a zero-occlusion floating launcher.

## Scope and non-goals

- In scope:
  - Timezone-safe ET/UTC recency engine, Auto-Follow `● Active Epic` / `Recent Epic` + `Latest #` focus controls, `0`-card Progress Map guard, and 7-tab present-first audit (`S1-01`).
  - Present-first `All Epics` ordering and 1-click `Jump to Now / Active` across Subway Map, Completion Grid, and Gantt Timeline (`S1-02`).
  - Virtual `Recently Added` Kanban column + global `.pill` truncation & hover tooltips (`S2-01`).
  - CSRF/Host/Writable-gated `POST /api/stream/create` and `POST /api/stream/delete` (built-in protection + safe empty delete + non-empty card reassignment or config-only archive) (`S2-02`) and Kanban Stream Manager UI (`S2-03`).
  - Zero-occlusion floating bottom-right EOS Assistant FAB (`S3-01`).
  - Full Python + Node tests, Chrome `2x` visual QA, AST invariants, and `EOS v1.0.8` release sync (`S4-01`).
- Not in scope:
  - Deleting built-in/default EOS streams (hide-only via `Columns ▾`).
  - Adding external npm/CDN/Python runtime dependencies.
- Interface with other epics: Builds cleanly on `EPIC_012_UIV` (Dashboard IA, Progress Map, Multi-Repo Portfolio) and `EPIC_005_FVR` (HTTP-gate AST invariants).

## Standing rules

- Consumer runtime under `framework/` and `modules/` MUST stay strictly zero-dependency (Python 3.10+ stdlib + `PyYAML` only).
- Every new `POST` route in `framework/eos_site.py` MUST enforce `_check_host`, `_check_csrf`, `ctx.writable`, `multi_user` actor checks, and `is_relative_to(repo_root)` path containment (`scripts/check_eos_invariants.py`).
- Never silently delete non-empty streams or cards; preserve existing history and IDs cleanly.
