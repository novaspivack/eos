# 012_000_FED — Multi-Region Federation & Mesh Routing

> **Meridian Orchestration Master** · Scope: Geo-aware workflow routing, regional failover leases, and cross-region checkpoint replication.

## Architecture Overview

Geo-aware workflow routing, regional failover leases, and cross-region checkpoint replication. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
federation:
  regions: [us-east, eu-central, ap-northeast]
  detector: phi_accrual
  failover_slo_seconds: 30
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Implement regional mTLS mesh membership table | S1 | done | `federation`, `mesh` |
| `S1-02` | Build phi-accrual liveness detector & peer scoring | S1 | done | `federation`, `reliability` |
| `S1-03` | Enforce EU/US/AP data-residency placement pins | S1 | done | `residency`, `compliance` |
| `S1-04` | Add geo-aware control-plane router middleware | S1 | done | `routing`, `api` |
| `S2-01` | Stream compacted run checkpoints to standby regions | S2 | done | `replication`, `storage` |
| `S2-02` | Implement deterministic epoch-bump failover handoff | S2 | in_progress | `federation`, `failover` |
| `BUG-01` | Fix stale DNS cache pinning traffic to drained eu-central edge | BUG | done | `bug`, `federation`, `dns` |
| `S2-03` | Add cross-region content-addressed artifact pull-through cache | S2 | todo | `caching`, `memory` |
| `S3-01` | Simulate full us-east region blackout & verify <30s recovery | S3 | todo | `chaos`, `testing` |
| `S3-02` | Publish multi-region operator deployment guide & Helm chart | S3 | todo | `docs`, `release` |

## Verification Checklist

- [x] Regional mTLS membership & residency pins verified
- [ ] Deterministic failover handoff (`S2-02`) merged & chaos-tested
- [ ] Edge DNS drain fix (`BUG-01`) verified in staging

