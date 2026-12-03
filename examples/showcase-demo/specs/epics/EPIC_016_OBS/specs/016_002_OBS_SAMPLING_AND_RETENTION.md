# 016_002_OBS_SAMPLING_AND_RETENTION — Adaptive Tail-Sampling, PII Redaction & Tiered Retention

**Owning Epic:** `EPIC_016_OBS`

## 1. Purpose & Design Invariants

Specifies 15-second trace assembly buffers, tail-sampling rules, pre-write PII redaction, and hot/cold Parquet tiering.

## 2. Interface Contract

```python
SAMPLING_POLICY = {
    "error_or_retry_rate": 1.00,
    "slow_p99_rate": 1.00,
    "nominal_baseline_rate": 0.05,
    "assembly_window_seconds": 15,
}
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
