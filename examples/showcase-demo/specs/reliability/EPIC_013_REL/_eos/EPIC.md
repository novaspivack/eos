---
id: EPIC_013_REL
title: "Reliability, Chaos Testing & Bug Triage"
status: active
scope: "First-class P0–P2 bug triage, soak testing, memory leak hunts, and post-incident reliability hardening."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and _eos/work/ cards"]
created: "2026-11-09"
---

# Reliability, Chaos Testing & Bug Triage — Charter

## Goal and north star

Maintain >=99.95% workflow completion reliability and resolve P0/P1 regressions with regression tests before every release.

## Scope and non-goals

- **In scope:** Bug triage (P0–P2), automated chaos injection, memory soak runs, and post-incident guardrails.
- **Not in scope:** Net-new feature epics (tracked under specs/epics/).

## Standing rules

- Every resolved bug card must add a deterministic regression test and evidence report.
- Open P0 bugs preempt non-critical feature claims across all active agents.

## Specs

- `013_001_REL_BUG_SLA`
- `013_002_REL_CHAOS_PLAYBOOK`
