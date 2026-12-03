# 004_002_WKR_AUTOSCALE — Worker Pool Heartbeats & Graceful Drain

**Owning Epic:** `EPIC_004_WKR`

## 1. Purpose & Design Invariants

Specification covering worker pool heartbeats & graceful drain for Meridian `EPIC_004_WKR`.

## 2. Interface Contract

```python
class WKRContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_004_WKR'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
