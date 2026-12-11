---
id: IDE-35
title: "v1.9.4 patch: marking a card done must never crash on non-standard card IDs; add a clean per-close skeptic override for low-stakes cards"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_033_GOV/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-35 — v1.9.4 patch: marking a card done must never crash on non-standard card IDs; add a clean per-close skeptic override for low-stakes cards

## Scope

Bug: set_status(done) runs auto-skeptic, whose comment writer raises 'invalid card id' (raw traceback) for cards whose ID prefix is not in the repo's configured stage/card-id set (e.g. a private roadmap epic with a custom stage prefix). Fix: (1) skeptic/comment paths must accept any ID that set_status already accepted, or fail with a clean actionable error and leave status unchanged; (2) design a sanctioned, logged way to close low-stakes cards (CRM/ops/inbox, private streams, or a per-card skeptic: skip) without a cross-model review when the Master Policy permits, while keeping locked policies fail-closed; (3) regression tests for custom-prefix cards and the override; ship in v1.9.4 patch and fold into v1.10.0.

## Acceptance

Closing a custom-prefix card never raises a traceback; policy-locked skeptic is still enforced; documented low-stakes close path exists with tests.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-10 21:37 ET — created (todo).
- 2026-12-10 22:01 ET — status todo → moved. Promoted into EOS v1.9.4 Option A Governance & Ergonomics Patch (EPIC_033_GOV/S1-01, S1-02, S2-01, S3-01 per D-20261210-01..03)

## Remaining

<What is left; 'none' when done.>
