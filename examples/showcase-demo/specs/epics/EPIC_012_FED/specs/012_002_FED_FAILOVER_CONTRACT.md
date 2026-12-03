# 012_002_FED_FAILOVER_CONTRACT — Deterministic Regional Failover & Artifact Replication

**Owning Epic:** `EPIC_012_FED`

## 1. Purpose & Design Invariants

Specifies warm standby snapshot streaming and fencing-token epoch bump during regional failover.

## 2. Interface Contract

```python
def handoff_region(run_id: str, target_region: str, min_epoch: int) -> int:
    return min_epoch + 1
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
