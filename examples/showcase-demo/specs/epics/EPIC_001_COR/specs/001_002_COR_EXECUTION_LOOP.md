# 001_002_COR_EXECUTION_LOOP — Worker Loop & Transition Guards

**Owning Epic:** `EPIC_001_COR`

## 1. Purpose & Design Invariants

Specification covering worker loop & transition guards for Meridian `EPIC_001_COR`.

## 2. Interface Contract

```python
class CORContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_001_COR'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
