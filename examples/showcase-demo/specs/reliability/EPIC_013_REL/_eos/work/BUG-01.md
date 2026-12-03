---
id: BUG-01
title: "Fix WAL checkpoint race truncating trailing event batch"
kind: bug
severity: P0
stage: BUG
lane: storage
gate: G-REL-1
status: done
owner: elena-kovacs
depends_on: []
decisions: [D-20261111-01]
spec: ["013_001_REL_BUG_SLA"]
evidence: ["evidence/BUG_REGRESSION_SUITE.md"]
tags: [bug, storage, p0]
related: ["EPIC_003_STR/S2-01"]
created: "2026-11-09"
updated: "2026-11-26"
---

# BUG-01 — Fix WAL checkpoint race truncating trailing event batch

## Scope

Fix WAL checkpoint race truncating trailing event batch — deterministic reproducer, targeted fix, and regression coverage.

## Acceptance

Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.

## Key facts

Severity `P0`; linked to EPIC_003_STR/S2-01.

## History

- 2026-11-09 11:00 ET — created.
- 2026-11-26 13:15 ET — status `done`.

## Remaining

none
