# Distributed Tracing, Live Topology & Observability v2 — Decisions

## D-20261122-01 — Standardize on OpenTelemetry OTLP/gRPC semantic conventions

- **date/time (ET):** 2026-11-22 09:40
- **by:** Maintainer Council
- **decision:** Emit every workflow run, DAG step, tool sandbox, and model call as standard OTLP spans with meridian.* attributes.
- **verbatim:** none recorded
- **rationale:** Guarantees out-of-the-box compatibility with external telemetry vendors and zero proprietary collector lock-in.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 016_001_OBS_TRACING_SCHEMA §1

## D-20261124-02 — Non-blocking bounded ring buffer for span emission

- **date/time (ET):** 2026-11-24 11:25
- **by:** mira-chen
- **decision:** Use a 64k-span bounded lock-free ring buffer with drop-oldest backpressure and dropped_spans counter.
- **verbatim:** none recorded
- **rationale:** Protects workflow latency SLOs if a downstream collector stalls.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 016_001_OBS_TRACING_SCHEMA §2

## D-20261126-03 — Fixed 10% head-based sampling for non-error traces

- **date/time (ET):** 2026-11-26 14:10
- **by:** devon-okafor
- **decision:** Sample 10% of incoming traces at root creation while retaining 100% of traces marked debug.
- **verbatim:** none recorded
- **rationale:** Initial storage-cost containment proposal prior to tail-sampling prototype.
- **supersedes:** []
- **source:** 016_002_OBS_SAMPLING_AND_RETENTION §1

## D-20261128-04 — Adaptive tail-sampling retaining 100% of error & p99 traces

- **date/time (ET):** 2026-11-28 16:30
- **by:** Maintainer Council
- **decision:** Replace 10% head-based sampling with a 15-second tail-sampling window retaining 100% of failed, retried, or >p99 traces and 5% of nominal runs.
- **verbatim:** none recorded
- **rationale:** Head-based sampling dropped 90% of intermittent retry failures; tail sampling keeps every actionable trace at 40% lower storage cost.
- **supersedes:** D-20261126-03
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 016_002_OBS_SAMPLING_AND_RETENTION §2

## D-20261201-05 — Inline token-cost & latency attribution on every LLM span

- **date/time (ET):** 2026-12-01 10:50
- **by:** priya-nair
- **decision:** Attach normalized input_tokens, output_tokens, cached_tokens, and estimated_usd_micros directly to step spans.
- **verbatim:** none recorded
- **rationale:** Powers real-time cost flamegraphs without joining separate billing tables.
- **supersedes:** []
- **source:** 016_001_OBS_TRACING_SCHEMA §3

## D-20261202-06 — Pre-ingestion deterministic PII redaction before hot/cold write

- **date/time (ET):** 2026-12-02 15:15
- **by:** Maintainer Council
- **decision:** Execute tenant-configurable PII & secret scrubbing inside the collector before ClickHouse or Parquet persistence.
- **verbatim:** none recorded
- **rationale:** Reuses EPIC_005_SAN redaction rules so sensitive data never reaches cold storage.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 016_002_OBS_SAMPLING_AND_RETENTION §3
