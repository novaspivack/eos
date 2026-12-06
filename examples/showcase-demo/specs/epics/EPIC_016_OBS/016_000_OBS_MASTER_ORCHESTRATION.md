# 016_000_OBS — Distributed Tracing, Live Topology & Observability v2

> **Demo Project Orchestration Master** · Scope: OpenTelemetry OTLP span ingestion, live multi-agent topology streaming, adaptive tail sampling, cost flamegraphs, and SLO alerting.

## Architecture Overview

OpenTelemetry OTLP span ingestion, live multi-agent topology streaming, adaptive tail sampling, cost flamegraphs, and SLO alerting. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
observability_v2:
  protocol: otlp-grpc-v1        # 64k non-blocking ring buffer
  tail_sampling: { window_s: 15, errors: 1.0, p99_slow: 1.0, baseline: 0.05 }
  redaction: pre_ingestion_strict
  slo_target_spans_per_sec: 10000
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Define OTLP span schema & W3C trace context propagation | S1 | done | `observability`, `otlp`, `schema` |
| `S1-02` | Build lock-free 64k ring buffer & batch span collector | S1 | done | `observability`, `performance`, `collector` |
| `S1-03` | Implement live agent run state projector & metric aggregator | S1 | done | `observability`, `metrics` |
| `S2-01` | Build live topology graph stream API & backpressure controls | S2 | in_progress | `topology`, `streaming`, `api` |
| `S2-02` | Implement span waterfall & token-cost attribution flamegraph | S2 | in_progress | `flamegraph`, `cost`, `ui` |
| `S2-03` | Implement adaptive 15s tail-sampling policy evaluator | S2 | in_progress | `sampling`, `collector`, `performance` |
| `BUG-01` | Fix trace-ID propagation drop across gRPC retry boundaries | BUG | todo | `bug`, `p1`, `grpc`, `tracing` |
| `S2-04` | Wire pre-ingestion tenant PII redaction & secret scrubbing | S2 | todo | `privacy`, `security`, `redaction` |
| `S2-05` | Configure cold-tier Parquet compaction & object-store TTL | S2 | blocked | `storage`, `parquet`, `retention` |
| `S3-01` | Build interactive topology diff & latency regression highlighter | S3 | todo | `topology`, `evals`, `ui` |
| `S3-02` | Implement multi-window SLO burn-rate alerting & runbook links | S3 | todo | `alerts`, `slo`, `ops` |
| `S3-03` | Add tenant external OTLP export allowlist & webhook signing | S3 | blocked | `otlp`, `security`, `export` |
| `S4-01` | Execute chaos fault-injection & 10k-span/s load certification | S4 | todo | `chaos`, `benchmark`, `qa` |
| `S4-02` | Observability v2 release gate, migration guide & GA rollout | S4 | todo | `release`, `docs` |

## Verification Checklist

- [x] Stage S1 foundation (`S1-01`..`S1-03`) verified at 14,800 spans/s (`evidence/S1_FOUNDATION_VERIFICATION.md`)
- [ ] Stage S2 parallel workers (`S2-01` Antigravity, `S2-02` Claude Code, `S2-03` Cursor) complete & merged
- [ ] Resolve `BUG-01` (P1 gRPC retry trace-ID drop) & Maintainer Council decisions on `S2-05` and `S3-03`
- [ ] Pass Gate `G-OBS-4` 10k-span/s chaos load certification (`S4-01` -> `S4-02`)

