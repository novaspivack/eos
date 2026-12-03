# 003_001_STR_EVENT_LOG — Append-Only Event Log Schema & Compaction

**Owning Epic:** `EPIC_003_STR`

## 1. Purpose & Design Invariants

Specification covering append-only event log schema & compaction for Meridian `EPIC_003_STR`.

## 2. Interface Contract

```python
class STRContract1:
    version: str = '1.0'
    epic_id: str = 'EPIC_003_STR'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
