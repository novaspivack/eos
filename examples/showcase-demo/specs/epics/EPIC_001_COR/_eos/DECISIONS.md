# Core Workflow Runtime & State Machine — Decisions

Append-only architectural rulings for `EPIC_001_COR`.

## D-20260707-01 — Single-owner CAS state transitions

- **date/time (ET):** 2026-07-07 11:10
- **by:** Maintainer Council
- **decision:** Every workflow run state mutation flows through one compare-and-swap transition guard.
- **verbatim:** none recorded
- **rationale:** Prevents split-brain updates between scheduler heartbeats and worker completions.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 001_001_COR_STATE_MACHINE §1

## D-20260709-02 — JSON-schema payload envelope v1

- **date/time (ET):** 2026-07-09 11:22
- **by:** mira-chen
- **decision:** Adopt canonical JSON envelopes with explicit schema_version headers on every step payload.
- **verbatim:** none recorded
- **rationale:** Enables deterministic replay and zero-downtime rolling upgrades.
- **supersedes:** []
- **source:** 001_001_COR_STATE_MACHINE §1

## D-20260711-03 — Envelope v1.1 with compact binary headers

- **date/time (ET):** 2026-07-11 11:34
- **by:** Maintainer Council
- **decision:** Upgrade step envelopes to v1.1 with optional zstd compression above 16 KiB.
- **verbatim:** none recorded
- **rationale:** Cuts median state-log storage footprint by 61% without changing replay semantics.
- **supersedes:** D-20260709-02
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 001_001_COR_STATE_MACHINE §1
