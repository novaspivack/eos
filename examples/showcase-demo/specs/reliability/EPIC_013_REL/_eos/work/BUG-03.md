---
id: BUG-03
title: "Preserve Unicode surrogate pairs in TypeScript SSE decoder"
kind: bug
severity: P2
stage: BUG
lane: sdk
gate: G-REL-1
status: done
owner: elena-kovacs
depends_on: []
decisions: [D-20261111-01]
spec: ["013_001_REL_BUG_SLA"]
evidence: ["evidence/BUG_REGRESSION_SUITE.md"]
tags: [bug, sdk, sse]
related: ["EPIC_010_SDK/S2-01"]
created: "2026-11-09"
updated: "2026-11-26"
---

# BUG-03 — Preserve Unicode surrogate pairs in TypeScript SSE decoder

## Scope

Preserve Unicode surrogate pairs in TypeScript SSE decoder — deterministic reproducer, targeted fix, and regression coverage.

## Acceptance

Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.

## Key facts

Severity `P2`; linked to EPIC_010_SDK/S2-01.

## History

- 2026-11-09 11:00 ET — created.
- 2026-11-26 13:15 ET — status `done`.

## Remaining

none
