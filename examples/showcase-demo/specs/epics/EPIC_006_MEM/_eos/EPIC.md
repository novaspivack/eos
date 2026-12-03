---
id: EPIC_006_MEM
title: "Context Graph & Shared Memory Bus"
status: complete
scope: "Typed artifact bus, vector+lexical recall indexes, scoped agent memory namespaces, and TTL compaction."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-09-08"
---

# Context Graph & Shared Memory Bus — Charter

## Goal and north star

Deliver production-grade context graph & shared memory bus with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Typed artifact bus, vector+lexical recall indexes, scoped agent memory namespaces, and TTL compaction.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `006_001_MEM_BUS`
- `006_002_MEM_RECALL`
