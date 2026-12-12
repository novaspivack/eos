---
id: BUG-03
title: "Noisy passive auto-sentinels spam Dashboard Overview banner across dormant and standing streams"
kind: bug
severity: P1
stage: BUG
lane: null
gate: null
status: done
owner: null
completed_by: coordinator
skeptic_by: verifier
writer_tool: antigravity
cross_model_attestation: transcript_corroborated
session_tool: antigravity
session_id: "1755de18-b7be-421b-af5d-7c26fcacef5d"
owns_paths: ["framework/eos_sentinel.py", "framework/site_assets/app.js", "framework/site_assets/i18n/locales.json"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_034_P10/evidence/verify-BUG-03.log"]
evidence_hashes: {"specs/EPIC_034_P10/evidence/verify-BUG-03.log": "sha256:ffe0378e2c8c57489e445ee917b65c6511d473e868120ea87f2ccc3081d43044"}
tags: [bug, v1.10.1, sentinel, dashboard, ux]
created: "2026-12-11"
created_by: owner
updated: "2026-12-11"
---

# BUG-03 — Noisy passive auto-sentinels spam Dashboard Overview banner across dormant and standing streams

## Scope

Skip sync_auto_sentinel() for standing/ledger/triage streams (CRM, Ideas, Inbox, Roadmap, Watchlist, Advisory) that never terminate at done==total; mark auto-generated sentinels cleanly (origin: auto vs explicit sentinel set/wait/next_series); update Dashboard Overview alert banner in app.js to alert ONLY on BLOCKED sentinels or explicitly chained / live-swarm PENDING sentinels (never passive auto-sentinels from dormant epics), showing a clean summary count when >1 sentinel alerts instead of gluing alertSentinels[0].notes onto unrelated epics; keep passive auto-sentinels quietly viewable/clearable in Board & Swarms; sync all 14 locales in locales.json.

## Acceptance

1. sync_auto_sentinel skips standing/ledger/triage streams and stamps origin: auto on checkpoint/release auto-sentinels. 2. Dashboard Overview banner alerts only on BLOCKED or explicitly chained/live-swarm PENDING sentinels and formats multi-sentinel counts cleanly. 3. Passive auto-sentinels remain quietly viewable/clearable in Board & Swarms. 4. All 14 locales in locales.json stay in sync with zero hardcoded English and unit/snapshot tests pass.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-11 17:35 ET — created (todo).
- 2026-12-11 19:44 ET — status todo → in_progress; agent coordinator assigned. Claimed for execution
- 2026-12-11 19:44 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v1101_sentinel_overview.py`: PASS (exit 0, 0.608s), receipt specs/EPIC_034_P10/evidence/verify-BUG-03.log [sha256:ffe0378e2c8c].
- 2026-12-11 19:44 ET — status in_progress → done; cleared agent coordinator (started 2026-12-11 19:44). Verified in full 2775-test suite and Cold Cross-Model @verifier Round-2 PASS (0 P0, 0 P1, 0 P2) on 8123822.

## Remaining

<What is left; 'none' when done.>
