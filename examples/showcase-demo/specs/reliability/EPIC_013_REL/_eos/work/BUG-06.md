---
id: BUG-06
title: "Resolve cgroup v2 OOM-kill exit-code masking on Debian 12 kernels"
kind: bug
severity: P1
stage: BUG
lane: sandbox
gate: G-REL-2
status: blocked
priority: 3
owner: elena-kovacs
awaiting: owner
question: "Drop Debian 11 kernel support (<5.19) to read memory.events directly, or keep fallback polling?"
depends_on: []
decisions: [D-20261111-01]
spec: ["013_001_REL_BUG_SLA"]
evidence: []
tags: [bug, p1, sandbox, linux]
related: ["EPIC_005_SAN/S1-02"]
created: "2026-11-09"
updated: "2026-12-03"
---

# BUG-06 — Resolve cgroup v2 OOM-kill exit-code masking on Debian 12 kernels

## Scope

Resolve cgroup v2 OOM-kill exit-code masking on Debian 12 kernels — deterministic reproducer, targeted fix, and regression coverage.

## Acceptance

Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.

## Key facts

Severity `P1`; linked to EPIC_005_SAN/S1-02.

## History

- 2026-11-09 11:00 ET — created.
- 2026-12-03 13:15 ET — status `blocked`.
- 2026-12-03 06:36 ET — status todo → blocked. Kernel cgroup v2 PSI vs OOM-event workaround needs Maintainer Council call

## Remaining

Ship verified fix and close regression gate.
