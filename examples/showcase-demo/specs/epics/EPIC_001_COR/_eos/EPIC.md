---
id: EPIC_001_COR
title: "Core Workflow Runtime & State Machine"
status: complete
scope: "Deterministic single-owner workflow state machine, typed transition table, and crash-safe execution loop."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-07-06"
---

# Core Workflow Runtime & State Machine — Charter

## Goal and north star

Deliver production-grade core workflow runtime & state machine with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Deterministic single-owner workflow state machine, typed transition table, and crash-safe execution loop.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `001_001_COR_STATE_MACHINE`
- `001_002_COR_EXECUTION_LOOP`
