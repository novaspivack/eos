# Multi-Region Federation & Mesh Routing — Decisions

## D-20261115-01 — Single home-region pinning per workflow run

- **date/time (ET):** 2026-11-15 10:15
- **by:** Maintainer Council
- **decision:** Pin every workflow run to a single authoritative home region with explicit lease handoff on failover.
- **verbatim:** none recorded
- **rationale:** Preserves Meridian's single-owner CAS invariant without cross-ocean consensus latency.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 012_001_FED_MESH_PROTOCOL §1

## D-20261118-02 — Mesh gossip interval fixed at 2 seconds

- **date/time (ET):** 2026-11-18 14:20
- **by:** tomas-silva
- **decision:** Exchange regional health digests over mTLS gossip every 2.0s.
- **verbatim:** none recorded
- **rationale:** Initial baseline for 3-region mesh topology.
- **supersedes:** []
- **source:** 012_001_FED_MESH_PROTOCOL §2

## D-20261123-03 — Adaptive 1s–5s mesh gossip with phi-accrual detector

- **date/time (ET):** 2026-11-23 16:45
- **by:** Maintainer Council
- **decision:** Replace fixed 2s gossip with an adaptive phi-accrual failure detector (1s fast probe, 5s steady-state).
- **verbatim:** none recorded
- **rationale:** Eliminates false-positive regional failovers during transient WAN jitter while cutting real failover detection to 4.5s.
- **supersedes:** D-20261118-02
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 012_002_FED_FAILOVER_CONTRACT §2
