# 004_001_WKR_LEASES — Fencing-Token Lease Protocol

**Owning Epic:** `EPIC_004_WKR`

## 1. Purpose & Design Invariants

Specification covering fencing-token lease protocol for Meridian `EPIC_004_WKR`.

## 2. Interface Contract

```python
class WKRContract1:
    version: str = '1.0'
    epic_id: str = 'EPIC_004_WKR'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
