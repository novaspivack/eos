# Distributed Worker Pool & Lease Coordinator — Decisions

Append-only architectural rulings for `EPIC_004_WKR`.

## D-20260814-01 — Monotonic fencing tokens on every worker task lease

- **date/time (ET):** 2026-08-14 11:10
- **by:** Maintainer Council
- **decision:** Require storage writes to verify the caller's lease fencing token matches the latest issued epoch.
- **verbatim:** none recorded
- **rationale:** Eliminates zombie-worker duplicate writes after GC pauses or network partitions.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 004_001_WKR_LEASES §1

## D-20260816-02 — Adaptive lease TTL with jittered renewal at 40% interval

- **date/time (ET):** 2026-08-16 11:22
- **by:** tomas-silva
- **decision:** Renew active task leases at 40% TTL with +/-15% jitter to avoid thundering herds.
- **verbatim:** none recorded
- **rationale:** Prevents synchronized lease expiration spikes during bursty fan-out workloads.
- **supersedes:** []
- **source:** 004_001_WKR_LEASES §1
