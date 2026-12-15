# SwarmCNS v2.3.2: Unified Next-Batch Triage Audit, Reviewed-vs-Draft Working Notes, Dashboard What's New Banner & Experiments Platform Filter — Plan

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

<!-- One section or row per stage (S1..S7, X for hygiene, Z for assurance): goal, entry condition, exit gate. -->

## Gates

<!-- Define every gate a card names in its `gate:` field; `epic.py validate` warns about a gate PLAN.md does not define. A gate is defined by a row here (first cell), a heading, or a bold name in this file. -->

| Gate | Meaning (exit condition) | Cards |
|---|---|---|

## Streams (optional)

<!-- Use when the epic's work splits into parallel streams: one row per stream, matching the `stream:` field on its cards (`epic.py ready --stream`). Entry and exit are conditions or gates, never dates; sequencing is the cards' `depends_on`. Delete this section if the epic has no streams. -->

| Stream | Scope (cards or stages) | Entry | Exit |
|---|---|---|---|

## Fixed times (the only times in this plan)

<!-- External deadlines and fixed commitments (submission windows, review dates, public-release dates Project Owner has approved). `epic.py state` lists the upcoming dated rows in STATE.md; put the date in the Time column ("Mon Oct 12, 09:30 ET" or "2026-10-12"). Mark a row finished by writing **Done** in its Time cell (it then drops out of the generated "Next fixed times" list) and keep it for the record. Fixed times for this epic are rows here, not prose elsewhere. -->

| Item | Time | Rule |
|---|---|---|
