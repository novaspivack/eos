---
id: BUG-05
title: "Prevent SSE reconnect storm from saturating Postgres pool"
kind: bug
severity: P1
stage: BUG
lane: api
gate: G-REL-2
status: done
owner: elena-kovacs
depends_on: []
decisions: [D-20261111-01]
spec: ["013_001_REL_BUG_SLA"]
evidence: ["evidence/BUG_REGRESSION_SUITE.md"]
tags: [bug, p1, streaming, postgres]
related: ["EPIC_009_API/S2-01", "EPIC_012_FED/BUG-01"]
created: "2026-11-09"
updated: "2026-11-26"
---

# BUG-05 — Prevent SSE reconnect storm from saturating Postgres pool

## Scope

Prevent SSE reconnect storm from saturating Postgres pool — deterministic reproducer, targeted fix, and regression coverage.

## Acceptance

Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.

## Key facts

Severity `P1`; linked to EPIC_009_API/S2-01, EPIC_012_FED/BUG-01.

## History

- 2026-11-09 11:00 ET — created.
- 2026-11-26 13:15 ET — status `done`.

## Remaining

none
