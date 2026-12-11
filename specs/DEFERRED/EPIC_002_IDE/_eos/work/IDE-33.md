---
id: IDE-33
title: "Per-Card Budget Breach -> Raise -> Reclaim Lifecycle (Auto-Resolve on Reclaim, Unclaimed-After-Budget-Raise Watchdog & FinOps Handbook Docs)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_033_GOV/S1-03"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, finops, budget, watchdog, owner-inbox, docs, v1.10.0]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-33 — Per-Card Budget Breach -> Raise -> Reclaim Lifecycle (Auto-Resolve on Reclaim, Unclaimed-After-Budget-Raise Watchdog & FinOps Handbook Docs)

## Scope

Close the post-breach card-budget UX gap surfaced by community feedback (@imsthiti): (1) auto-resolve the deduplicated [Budget Escalation] Owner Inbox entry when a card is cleanly re-claimed after its budget is raised (keeping it visibly open until re-claimed); (2) add an optional orchestrator tick watchdog signal/alert when a raised-budget or newly unblocked card sits unclaimed past a configurable threshold while Autopilot is off; (3) document the full breach -> Owner Inbox -> budget raise -> reclaim lifecycle in docs/handbooks/FINOPS_AND_DEVICE_QUOTAS_HANDBOOK.md, plus add the Empty-Chat Watcher / zero-token local sentinel FinOps pattern to FinOps/Swarm handbooks.

## Acceptance

Raising a card budget keeps the Owner Inbox [Budget Escalation] pending until clean re-claim, which auto-resolves it; orchestrator tick surfaces unclaimed-after-budget-raise watchdog alerts when threshold is exceeded; FINOPS_AND_DEVICE_QUOTAS_HANDBOOK.md documents both the budget-raise lifecycle and empty-chat / zero-token watcher hygiene; unit + integration tests cover solo and multi-user modes.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-10 21:31 ET — created (deferred).
- 2026-12-10 22:01 ET — status deferred → moved. Promoted into EOS v1.9.4 Option A Governance & Ergonomics Patch (EPIC_033_GOV/S1-03 per D-20261210-01)

## Remaining

<What is left; 'none' when done.>
