---
id: BUG-02
title: "Prevent heartbeat goroutine leak after cancelled tool step"
kind: bug
severity: P1
stage: BUG
lane: workers
gate: G-REL-1
status: done
owner: elena-kovacs
depends_on: []
decisions: [D-20261111-01]
spec: ["013_001_REL_BUG_SLA"]
evidence: ["evidence/BUG_REGRESSION_SUITE.md"]
tags: [bug, workers, memory-leak]
related: ["EPIC_004_WKR/S2-01"]
created: "2026-11-09"
updated: "2026-11-26"
---

# BUG-02 — Prevent heartbeat goroutine leak after cancelled tool step

## Scope

Prevent heartbeat goroutine leak after cancelled tool step — deterministic reproducer, targeted fix, and regression coverage.

## Acceptance

Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.

## Key facts

Severity `P1`; linked to EPIC_004_WKR/S2-01.

## History

- 2026-11-09 11:00 ET — created.
- 2026-11-26 13:15 ET — status `done`.

## Remaining

none
