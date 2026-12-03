# 008_001_AUT_RBAC — Multi-Tenant RBAC & Row-Level Security Contract

**Owning Epic:** `EPIC_008_AUT`

## 1. Purpose & Design Invariants

Specification covering multi-tenant rbac & row-level security contract for Meridian `EPIC_008_AUT`.

## 2. Interface Contract

```python
class AUTContract1:
    version: str = '1.0'
    epic_id: str = 'EPIC_008_AUT'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
