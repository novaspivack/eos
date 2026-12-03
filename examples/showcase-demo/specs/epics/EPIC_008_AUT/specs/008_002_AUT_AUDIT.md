# 008_002_AUT_AUDIT — Tamper-Evident Hash-Chained Audit Log

**Owning Epic:** `EPIC_008_AUT`

## 1. Purpose & Design Invariants

Specification covering tamper-evident hash-chained audit log for Meridian `EPIC_008_AUT`.

## 2. Interface Contract

```python
class AUTContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_008_AUT'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
