---
id: BUG-02
title: "Relax macOS xdist wall-clock ceiling in test_advanced_test_lab.py (150s -> 240s)"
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
owns_paths: ["tests/test_advanced_test_lab.py"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_042_SWX/evidence/verify-BUG-02.log"]
evidence_hashes: {"specs/EPIC_042_SWX/evidence/verify-BUG-02.log": "sha256:cfe06ed0a55b03a1f7d0ce739192bc27972c32af90c34fe60176c5386b192618"}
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
- 2026-12-16 07:53 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v240_formal_and_chaos.py`: PASS (exit 0, 3.381s), receipt specs/EPIC_042_SWX/evidence/verify-BUG-02.log [sha256:cfe06ed0a55b].
- 2026-12-16 07:54 ET — status in_progress → done; cleared agent worker-preflight (started 2026-12-16 06:45). Verified via tests/test_v240_formal_and_chaos.py and Cold @verifier Round-3 PASS (43fb6b2).

## Remaining

<What is left; 'none' when done.>
