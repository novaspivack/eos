# 002_002_DAG_PRIORITY — Critical-Path Priority Queue Specification

**Owning Epic:** `EPIC_002_DAG`

## 1. Purpose & Design Invariants

Specification covering critical-path priority queue specification for Meridian `EPIC_002_DAG`.

## 2. Interface Contract

```python
class DAGContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_002_DAG'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
