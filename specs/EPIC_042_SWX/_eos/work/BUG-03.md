---
id: BUG-03
title: "Filter status-only and meta-pending bullets from mechanical follow-on harvester in cns_followon.py"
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
owns_paths: ["framework/cns_followon.py", "tests/test_v231_followon_harvester.py"]
started: "2026-12-16 06:45"
claimed_at: "2026-12-16T11:45:44Z"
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

## Remaining

<What is left; 'none' when done.>
