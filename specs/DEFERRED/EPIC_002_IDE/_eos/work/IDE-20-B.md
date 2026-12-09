---
id: IDE-20-B
title: "Opt-In EOS Autopilot Dispatcher (modules/autopilot/) — Deferred Part B of IDE-20"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_026_AUT/S1-02"
owner: null
depends_on: [IDE-18]
decisions: []
spec: ["specs/EPIC_026_AUT/026_001_AUT_CRUCIBLE_AND_SPEC.md"]
evidence: []
tags: [idea, autopilot, dispatch, multi-agent, module, deferred]
created: "2026-12-08"
created_by: owner
updated: "2026-12-09"
---

# IDE-20-B — Opt-In `EOS Autopilot` Dispatcher (`modules/autopilot/`) — Part B

## Scope

Deferred Part B of `IDE-20` (`EPIC_026_AUT/S1-02..S3-02`), intentionally held until `EPIC_024_WKT` (`IDE-18` native Git worktrees & `eos rewind` Negative Memory) lands in `v1.5.0`:

- Strictly opt-in `modules/autopilot/` headless multi-runner dispatcher (`--with-module autopilot`), dormant by default.
- Dispatches `ready --json` cards into isolated `EPIC_024_WKT` worktrees, supervises execution with process-group watchdogs (`board pause`, `429` cooldown, `reclaim.retry_loop_threshold`, budget ceilings, `eos rewind`), triggers cold cross-model Skeptic QA (shipped in Part A / `v1.4.0`), and emits Proof Packets for human merge approval.

## Acceptance

- Remains strictly deferred until `EPIC_024_WKT` ships; zero `modules/autopilot/` runtime files in `v1.4.0`.

## Key facts

- Part A (Core Mechanical Cross-Model `Writer != Auditor` Gate + `CrossModelAuditGateMatrix.lean`) was promoted into `EPIC_026_AUT/S1-01` for `EOS v1.4.0` (100% AGPL-3.0).

## History

- 2026-12-08 19:43 ET — created (deferred) splitting Part B (`modules/autopilot/`) cleanly from promoted Part A (`IDE-20` → `EPIC_026_AUT/S1-01`).
- 2026-12-09 — status deferred → moved (`moved_to: EPIC_026_AUT/S1-02`, shipped in `v1.7.0` as `EPIC_028_V17/S1-05`).

## Remaining

- Promote into `EPIC_026_AUT/S1-02..S3-02` after `EPIC_024_WKT` ships.
