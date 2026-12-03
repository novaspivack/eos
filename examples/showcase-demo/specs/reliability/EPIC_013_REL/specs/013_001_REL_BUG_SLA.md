# 013_001_REL_BUG_SLA — Bug Severity Taxonomy & Triage SLA

**Owning Epic:** `EPIC_013_REL`

## 1. Purpose & Design Invariants

Defines P0 (data loss / outage), P1 (major degradation), P2 (scoped defect), and P3 (polish) triage rules.

## 2. Interface Contract

```python
SLA_HOURS = {'P0': 4, 'P1': 24, 'P2': 120, 'P3': 336}
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
