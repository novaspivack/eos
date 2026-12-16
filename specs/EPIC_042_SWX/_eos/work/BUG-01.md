---
id: BUG-01
title: "Widen idle_timeout_seconds timing margin in test_watchdog_idle_stdout_stall_and_worktree_mtime_crosscheck for xdist CI load"
kind: bug
severity: P2
stage: BUG
lane: null
gate: null
status: done
fast_filed: true
owner: null
completed_by: worker-preflight
skeptic_by: verifier
writer_tool: antigravity
session_tool: antigravity
session_id: "25c42d21-eae9-4f96-8e68-6c4218bdcb87"
owns_paths: ["tests/test_ap2_escalation_breakers.py"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_042_SWX/evidence/verify-BUG-01.log"]
evidence_hashes: {"specs/EPIC_042_SWX/evidence/verify-BUG-01.log": "sha256:c02cfd4456d6846d8364cdceb432a274cbf60513c45623c4d33cf2b17bd3cdd7"}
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
- 2026-12-16 07:53 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_ap2_escalation_breakers.py`: PASS (exit 0, 25.779s), receipt specs/EPIC_042_SWX/evidence/verify-BUG-01.log [sha256:c02cfd4456d6].
- 2026-12-16 07:53 ET — status in_progress → done; cleared agent worker-preflight (started 2026-12-16 06:45). Verified via tests/test_ap2_escalation_breakers.py and Cold @verifier Round-3 PASS (43fb6b2).

## Remaining

<What is left; 'none' when done.>
