# 010_002_SDK_TYPESCRIPT — TypeScript ESM SDK & Strict Schema Inference

**Owning Epic:** `EPIC_010_SDK`

## 1. Purpose & Design Invariants

Specification covering typescript esm sdk & strict schema inference for Meridian `EPIC_010_SDK`.

## 2. Interface Contract

```python
class SDKContract2:
    version: str = '1.1'
    epic_id: str = 'EPIC_010_SDK'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
