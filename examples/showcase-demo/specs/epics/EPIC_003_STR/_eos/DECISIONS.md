# Event Log & Durable Checkpoint Storage — Decisions

Append-only architectural rulings for `EPIC_003_STR`.

## D-20260802-01 — PostgreSQL 17 partitioned event log with immutable seq IDs

- **date/time (ET):** 2026-08-02 11:10
- **by:** Maintainer Council
- **decision:** Partition workflow_events by tenant_bucket and monthly range with monotonic per-run sequence numbers.
- **verbatim:** none recorded
- **rationale:** Provides strong transactional consistency with predictable vacuum and retention drops.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 003_001_STR_EVENT_LOG §1

## D-20260804-02 — Snapshot every 250 events or 60 seconds per active run

- **date/time (ET):** 2026-08-04 11:22
- **by:** priya-nair
- **decision:** Write periodic compacted run snapshots asynchronously off the hot transition path.
- **verbatim:** none recorded
- **rationale:** Caps cold recovery time below 120ms even for long-running multi-hour agent sessions.
- **supersedes:** []
- **source:** 003_001_STR_EVENT_LOG §1
