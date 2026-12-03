---
id: BUG-07
title: "Deduplicate repeated tool-error summaries in memory compaction"
kind: bug
severity: P2
stage: BUG
lane: memory
gate: G-REL-2
status: todo
priority: 4
owner: elena-kovacs
depends_on: []
decisions: [D-20261111-01]
spec: ["013_001_REL_BUG_SLA"]
evidence: []
tags: [bug, p2, memory]
related: ["EPIC_006_MEM/S2-03"]
created: "2026-11-09"
updated: "2026-12-03"
---

# BUG-07 — Deduplicate repeated tool-error summaries in memory compaction

## Scope

Deduplicate repeated tool-error summaries in memory compaction — deterministic reproducer, targeted fix, and regression coverage.

## Acceptance

Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.

## Key facts

Severity `P2`; linked to EPIC_006_MEM/S2-03.

## History

- 2026-11-09 11:00 ET — created.
- 2026-12-03 13:15 ET — status `todo`.

## Remaining

Ship verified fix and close regression gate.
