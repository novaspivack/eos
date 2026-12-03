# 005_001_SAN_ISOLATION — Tool Sandbox Isolation & Network Egress Policy

**Owning Epic:** `EPIC_005_SAN`

## 1. Purpose & Design Invariants

Specification covering tool sandbox isolation & network egress policy for Meridian `EPIC_005_SAN`.

## 2. Interface Contract

```python
class SANContract1:
    version: str = '1.0'
    epic_id: str = 'EPIC_005_SAN'
    deterministic: bool = True
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
