---
id: BUG-03
title: "Noisy passive auto-sentinels spam Dashboard Overview banner across dormant and standing streams"
kind: bug
severity: P1
stage: BUG
lane: null
gate: null
status: todo
owner: null
owns_paths: ["framework/eos_sentinel.py", "framework/site_assets/app.js", "framework/site_assets/i18n/locales.json"]
depends_on: []
decisions: []
spec: []
evidence: []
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

## Remaining

<What is left; 'none' when done.>
