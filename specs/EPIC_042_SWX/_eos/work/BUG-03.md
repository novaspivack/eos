---
id: BUG-03
title: "Filter status-only and meta-pending bullets from mechanical follow-on harvester in cns_followon.py"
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
owns_paths: ["framework/cns_followon.py", "tests/test_v231_followon_harvester.py"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_042_SWX/evidence/verify-BUG-03.log"]
evidence_hashes: {"specs/EPIC_042_SWX/evidence/verify-BUG-03.log": "sha256:4e15b1463af063728034c3b3324a7379313bc9da3a5a574d3b78bcf31ef5abb2"}
tags: [bug]
created: "2026-12-16"
created_by: owner
updated: "2026-12-16"
---

# BUG-03 — Filter status-only and meta-pending bullets from mechanical follow-on harvester in cns_followon.py

## Scope

cns_followon.py harvested purely informational status bullets ('No workspace git changes: ...') and meta-choice bullets ('Pending your choice above: ...') from ## Follow-on tasks sections; add deterministic noise-filter patterns with unit tests.

## Acceptance

<What 'done' means for this card, checkably.>

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-16 06:30 ET — created (todo).
- 2026-12-16 06:45 ET — status todo → in_progress; agent worker-preflight assigned. Claimed for execution
- 2026-12-16 07:54 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v231_followon_harvester.py`: PASS (exit 0, 4.877s), receipt specs/EPIC_042_SWX/evidence/verify-BUG-03.log [sha256:4e15b1463af0].
- 2026-12-16 07:54 ET — status in_progress → done; cleared agent worker-preflight (started 2026-12-16 06:45). Verified via tests/test_v231_followon_harvester.py and Cold @verifier Round-3 PASS (43fb6b2).

## Remaining

<What is left; 'none' when done.>
