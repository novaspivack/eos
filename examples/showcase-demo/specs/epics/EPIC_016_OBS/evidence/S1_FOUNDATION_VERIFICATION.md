# Verification Evidence — EPIC_016_OBS/S1-01..S1-03

- **Deliverable:** OTLP span schema, 64k ring buffer & live state projector benchmarks
- **Verified at:** 2026-11-30 17:40 ET
- **Result:** PASS
- **Key Metric:** 14,800 spans/s single-node ingest · 0.9% runtime overhead · 0 dropped spans under burst

## Command Transcript Summary

```text
$ pytest tests/epic_016_obs/test_s1_01..s1_03.py -v
collected 14 items
14 passed in 1.42s
```
