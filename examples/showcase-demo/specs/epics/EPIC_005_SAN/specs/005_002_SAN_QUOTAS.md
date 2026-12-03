# 005_002_SAN_QUOTAS — Per-Tenant Compute Quotas & Secret Redaction

**Owning Epic:** `EPIC_005_SAN`

## 1. Purpose & Design Invariants

Specification covering per-tenant compute quotas & secret redaction for Meridian `EPIC_005_SAN`.

## 2. Interface Contract

```python
class SANContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_005_SAN'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
