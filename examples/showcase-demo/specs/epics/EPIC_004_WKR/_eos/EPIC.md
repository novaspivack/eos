---
id: EPIC_004_WKR
title: "Distributed Worker Pool & Lease Coordinator"
status: complete
scope: "Pull-based worker dispatch, fencing-token leases, heartbeat expiry, and graceful drain."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-08-13"
---

# Distributed Worker Pool & Lease Coordinator — Charter

## Goal and north star

Deliver production-grade distributed worker pool & lease coordinator with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Pull-based worker dispatch, fencing-token leases, heartbeat expiry, and graceful drain.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `004_001_WKR_LEASES`
- `004_002_WKR_AUTOSCALE`
