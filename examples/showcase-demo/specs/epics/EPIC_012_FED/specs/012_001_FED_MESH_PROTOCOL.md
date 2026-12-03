# 012_001_FED_MESH_PROTOCOL — Regional Mesh Gossip & Placement Protocol

**Owning Epic:** `EPIC_012_FED`

## 1. Purpose & Design Invariants

Defines mTLS regional membership gossip, phi-accrual liveness thresholds, and data-residency placement constraints.

## 2. Interface Contract

```python
class RegionLease:
    run_id: str
    home_region: str
    epoch: int
    residency_pin: str  # 'us' | 'eu' | 'ap'
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
