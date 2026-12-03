---
id: BUG-04
title: "Eliminate lease double-dispatch during clock-skew recovery burst"
kind: bug
severity: P0
stage: BUG
lane: workers
gate: G-REL-2
status: in_progress
priority: 1
owner: elena-kovacs
agent: codex-sre-1
session_tool: codex
session_id: codex-meridian-330b-sre
chat_title: "P0 BUG-04 Lease Clock-Skew Fix"
branch: "fix/bug-04-lease-clock-skew"
started: "2026-12-03 06:36"
depends_on: []
decisions: [D-20261111-01]
spec: ["013_001_REL_BUG_SLA"]
evidence: []
tags: [bug, p0, leases, concurrency]
related: ["EPIC_004_WKR/S1-01", "EPIC_012_FED/S2-02"]
created: "2026-11-09"
updated: "2026-12-03"
---

# BUG-04 — Eliminate lease double-dispatch during clock-skew recovery burst

## Scope

Eliminate lease double-dispatch during clock-skew recovery burst — deterministic reproducer, targeted fix, and regression coverage.

## Acceptance

Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.

## Key facts

Severity `P0`; linked to EPIC_004_WKR/S1-01, EPIC_012_FED/S2-02.

## History

- 2026-11-09 11:00 ET — created.
- 2026-12-03 13:15 ET — status `in_progress`.
- 2026-12-03 06:36 ET — status todo → in_progress; agent codex-sre-1 assigned. Reproducing lease double-dispatch under synthetic 4s NTP step & patching fencing check

## Remaining

Ship verified fix and close regression gate.
