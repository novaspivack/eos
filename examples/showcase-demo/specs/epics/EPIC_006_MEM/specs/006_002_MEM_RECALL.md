# 006_002_MEM_RECALL — Hybrid Lexical + Vector Memory Recall

**Owning Epic:** `EPIC_006_MEM`

## 1. Purpose & Design Invariants

Specification covering hybrid lexical + vector memory recall for Meridian `EPIC_006_MEM`.

## 2. Interface Contract

```python
class MEMContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_006_MEM'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
