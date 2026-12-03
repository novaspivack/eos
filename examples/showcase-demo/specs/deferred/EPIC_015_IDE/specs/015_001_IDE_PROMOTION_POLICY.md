# 015_001_IDE_PROMOTION_POLICY — Idea Capture, Tagging & Promotion Protocol

**Owning Epic:** `EPIC_015_IDE`

## 1. Purpose & Design Invariants

Explains how Horizon H1/H2/H3 ideas are triaged quarterly and promoted into active build epics.

## 2. Interface Contract

```python
HORIZONS = {'H1': 'Next Release', 'H2': '2-3 Quarters', 'H3': 'Exploratory Research'}
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
