---
id: EPIC_011_EVL
title: "Evaluation Harness & Replay Benchmarks"
status: complete
scope: "Deterministic trace replay against golden datasets, latency/cost regression gates, and rubric scorers."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-11-05"
---

# Evaluation Harness & Replay Benchmarks — Charter

## Goal and north star

Deliver production-grade evaluation harness & replay benchmarks with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Deterministic trace replay against golden datasets, latency/cost regression gates, and rubric scorers.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `011_001_EVL_HARNESS`
- `011_002_EVL_SCORERS`
