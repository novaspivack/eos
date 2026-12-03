---
id: EPIC_007_RET
title: "Retry Policies, Backoff & Dead-Letter Queues"
status: complete
scope: "Configurable exponential backoff with full jitter, idempotency keys, circuit breakers, and DLQ replay."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-09-20"
---

# Retry Policies, Backoff & Dead-Letter Queues — Charter

## Goal and north star

Deliver production-grade retry policies, backoff & dead-letter queues with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Configurable exponential backoff with full jitter, idempotency keys, circuit breakers, and DLQ replay.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `007_001_RET_BACKOFF`
- `007_002_RET_DLQ`
