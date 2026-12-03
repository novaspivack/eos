# 011_002_EVL_SCORERS — Statistical Regression Gates & Rubric Scorers

**Owning Epic:** `EPIC_011_EVL`

## 1. Purpose & Design Invariants

Specification covering statistical regression gates & rubric scorers for Meridian `EPIC_011_EVL`.

## 2. Interface Contract

```python
class EVLContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_011_EVL'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
