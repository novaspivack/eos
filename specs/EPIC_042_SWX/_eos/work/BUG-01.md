---
id: BUG-01
title: "Widen idle_timeout_seconds timing margin in test_watchdog_idle_stdout_stall_and_worktree_mtime_crosscheck for xdist CI load"
kind: bug
severity: P2
stage: BUG
lane: null
gate: null
status: in_progress
fast_filed: true
owner: null
agent: worker-preflight
writer_tool: antigravity
session_tool: antigravity
session_id: "25c42d21-eae9-4f96-8e68-6c4218bdcb87"
claimed_session_id: "25c42d21-eae9-4f96-8e68-6c4218bdcb87"
owns_paths: ["tests/test_ap2_escalation_breakers.py"]
started: "2026-12-16 06:45"
claimed_at: "2026-12-16T11:45:41Z"
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: []
tags: [bug]
created: "2026-12-15"
created_by: owner
updated: "2026-12-16"
---

# BUG-01 — Widen idle_timeout_seconds timing margin in test_watchdog_idle_stdout_stall_and_worktree_mtime_crosscheck for xdist CI load

## Scope

tests/test_ap2_escalation_breakers.py:256 uses idle_timeout_seconds=0.35 with 0.12s sleeps; under pytest -n auto CPU contention on Python 3.13 cold interpreter startup can exceed 0.35s before artifact_0.tmp is written.

## Acceptance

<What 'done' means for this card, checkably.>

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-15 13:53 ET — created (todo).
- 2026-12-16 06:45 ET — status todo → in_progress; agent worker-preflight assigned. Claimed for execution

## Remaining

<What is left; 'none' when done.>
