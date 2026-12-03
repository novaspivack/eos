---
id: EPIC_005_SAN
title: "Sandboxed Tool Execution & Resource Quotas"
status: complete
scope: "MicroVM/container tool isolation, egress allowlists, per-step CPU/RAM/wall-clock quotas, and secret scrubbing."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-08-26"
---

# Sandboxed Tool Execution & Resource Quotas — Charter

## Goal and north star

Deliver production-grade sandboxed tool execution & resource quotas with full deterministic test coverage.

## Scope and non-goals

- **In scope:** MicroVM/container tool isolation, egress allowlists, per-step CPU/RAM/wall-clock quotas, and secret scrubbing.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `005_001_SAN_ISOLATION`
- `005_002_SAN_QUOTAS`
