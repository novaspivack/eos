# 007_001_RET_BACKOFF — Retry Policy & Circuit-Breaker State Machine

**Owning Epic:** `EPIC_007_RET`

## 1. Purpose & Design Invariants

Specification covering retry policy & circuit-breaker state machine for Meridian `EPIC_007_RET`.

## 2. Interface Contract

```python
class RETContract1:
    version: str = '1.0'
    epic_id: str = 'EPIC_007_RET'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
