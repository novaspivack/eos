---
id: BUG-02
title: "Relax macOS xdist wall-clock ceiling in test_advanced_test_lab.py (150s -> 240s)"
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
owns_paths: ["tests/test_advanced_test_lab.py"]
started: "2026-12-16 06:45"
claimed_at: "2026-12-16T11:45:42Z"
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: []
tags: [bug]
created: "2026-12-16"
created_by: owner
updated: "2026-12-16"
---

# BUG-02 — Relax macOS xdist wall-clock ceiling in test_advanced_test_lab.py (150s -> 240s)

## Scope

tests/test_advanced_test_lab.py:112 hit 159.9s vs 150.0s on macos-latest xdist in CI #146 attempt 1 (sc[passed] was True); raise macos/CI xdist margin alongside BUG-01.

## Acceptance

<What 'done' means for this card, checkably.>

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-16 04:33 ET — created (todo).
- 2026-12-16 06:45 ET — status todo → in_progress; agent worker-preflight assigned. Claimed for execution

## Remaining

<What is left; 'none' when done.>
