---
id: EPIC_003_STR
title: "Event Log & Durable Checkpoint Storage"
status: complete
scope: "Append-only workflow event log, WAL-backed PostgreSQL projections, and incremental snapshot compaction."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-08-01"
---

# Event Log & Durable Checkpoint Storage — Charter

## Goal and north star

Deliver production-grade event log & durable checkpoint storage with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Append-only workflow event log, WAL-backed PostgreSQL projections, and incremental snapshot compaction.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `003_001_STR_EVENT_LOG`
- `003_002_STR_SNAPSHOTS`
