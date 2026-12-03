# 001_001_COR_STATE_MACHINE — Workflow State Machine Contract

**Owning Epic:** `EPIC_001_COR`

## 1. Purpose & Design Invariants

Specification covering workflow state machine contract for Meridian `EPIC_001_COR`.

## 2. Interface Contract

```python
class CORContract1:
    version: str = '1.0'
    epic_id: str = 'EPIC_001_COR'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
