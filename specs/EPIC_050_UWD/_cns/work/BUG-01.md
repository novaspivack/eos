---
id: BUG-01
title: "Harden 2 Ubuntu CI runner timing/cleanup flakes (test_housekeep_v221.py & scale_sim.py)"
kind: bug
severity: P2
stage: BUG
lane: null
gate: null
status: todo
owner: null
owns_paths: ["tests/test_housekeep_v221.py", "examples/advanced-test-lab/scale_sim.py"]
depends_on: []
decisions: []
spec: []
evidence: []
tags: [bug]
created: "2026-12-16"
created_by: owner
updated: "2026-12-16"
---

# BUG-01 — Harden 2 Ubuntu CI runner timing/cleanup flakes (test_housekeep_v221.py & scale_sim.py)

## Scope

Eliminate two transient Ubuntu CI runner flakes observed on v2.4.1 CI run #49860493717: (1) tests/test_housekeep_v221.py:369 single-call 50.0ms cooldown ceiling (observed 53.49ms under busy runner jitter — switch to median across the 10 calls or generous CI ceiling while preserving zero-scan assertion), and (2) examples/advanced-test-lab/scale_sim.py:648 FileExistsError when creating .git/index.lock decoy symlink in _run_chaos_plane() (unlink any stale index.lock first before symlink_to).

## Acceptance

Both test_housekeep_v221.py and test_swarm_scale_sim_v21.py pass reliably under parallel pytest -n auto --dist worksteal on Linux and macOS CI runners with zero timing/cleanup flakes.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-16 13:30 ET — created (todo).

## Remaining

<What is left; 'none' when done.>
