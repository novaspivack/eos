# 003_002_STR_SNAPSHOTS — Checkpoint Snapshot Format & Recovery

**Owning Epic:** `EPIC_003_STR`

## 1. Purpose & Design Invariants

Specification covering checkpoint snapshot format & recovery for Meridian `EPIC_003_STR`.

## 2. Interface Contract

```python
class STRContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_003_STR'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
