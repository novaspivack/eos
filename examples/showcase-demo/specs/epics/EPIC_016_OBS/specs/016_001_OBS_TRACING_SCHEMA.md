# 016_001_OBS_TRACING_SCHEMA — OTLP Span Schema, Ring Buffer & Cost Attribution

**Owning Epic:** `EPIC_016_OBS`

## 1. Purpose & Design Invariants

Defines Meridian's OpenTelemetry attribute taxonomy, non-blocking ring buffer sizing, and live topology SSE delta frames.

## 2. Interface Contract

```python
@dataclass(frozen=True)
class MeridianSpan:
    trace_id: str
    span_id: str
    run_id: str
    step_id: str
    tenant_id: str
    duration_ms: float
    usd_micros: int
    status: Literal["ok", "error", "retried"]
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
