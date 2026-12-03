# 004_000_WKR — Distributed Worker Pool & Lease Coordinator

> **Meridian Orchestration Master** · Scope: Pull-based worker dispatch, fencing-token leases, heartbeat expiry, and graceful drain.

## Architecture Overview

Pull-based worker dispatch, fencing-token leases, heartbeat expiry, and graceful drain. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_004_WKR
component: meridian.wkr
status: complete
gates: ['G-WKR-1', 'G-WKR-2', 'G-WKR-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Implement lease acquisition & fencing-token allocator | S1 | done | `workers`, `leases` |
| `S1-02` | Enforce fencing-token validation on step commit API | S1 | done | `workers`, `safety` |
| `S1-03` | Build pull-based long-poll task dispatcher | S1 | done | `workers`, `dispatch` |
| `S2-01` | Add jittered heartbeat renewal & zombie reaper | S2 | done | `workers`, `heartbeats` |
| `S2-02` | Implement SIGTERM graceful drain & lease handoff | S2 | done | `workers`, `ops` |
| `S2-03` | Expose worker pool saturation & queue-depth metrics | S2 | done | `metrics`, `workers` |
| `S3-01` | Jepsen-style split-brain zombie-worker fencing test | S3 | done | `testing`, `chaos` |
| `S3-02` | Rolling deployment zero-drop drain verification | S3 | done | `testing`, `ops` |
| `S3-03` | Worker autoscaling tuning guide & SLO targets | S3 | done | `docs`, `workers` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

