# 010_001_SDK_PYTHON — Python Async SDK & Workflow Decorators

**Owning Epic:** `EPIC_010_SDK`

## 1. Purpose & Design Invariants

Specification covering python async sdk & workflow decorators for Meridian `EPIC_010_SDK`.

## 2. Interface Contract

```python
class SDKContract1:
    version: str = '1.0'
    epic_id: str = 'EPIC_010_SDK'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
