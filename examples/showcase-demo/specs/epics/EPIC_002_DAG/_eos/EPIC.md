---
id: EPIC_002_DAG
title: "Deterministic DAG Scheduler & Topological Planner"
status: complete
scope: "Cycle-safe dependency resolver, critical-path planner, fan-out barriers, and deterministic tie-breaking."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-07-18"
---

# Deterministic DAG Scheduler & Topological Planner — Charter

## Goal and north star

Deliver production-grade deterministic dag scheduler & topological planner with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Cycle-safe dependency resolver, critical-path planner, fan-out barriers, and deterministic tie-breaking.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `002_001_DAG_PLANNER`
- `002_002_DAG_PRIORITY`
