---
id: EPIC_016_OBS
title: "Distributed Tracing, Live Topology & Observability v2"
status: active
scope: "OpenTelemetry span ingestion, live multi-agent topology streaming, adaptive tail sampling, cost flamegraphs, and SLO burn-rate alerts."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and _eos/work/ cards"]
created: "2026-11-21"
---

# Distributed Tracing, Live Topology & Observability v2 — Charter

## Goal and north star

Give Demo Project operators real-time visibility into 10,000+ spans/sec across multi-agent DAGs with sub-2% overhead and strict PII redaction.

## Scope and non-goals

- **In scope:** OTLP span pipeline, live topology SSE graph, cost attribution flamegraphs, tail-sampling evaluator, retention pipeline, and SLO alerts.
- **Not in scope:** Custom proprietary telemetry agents (Meridian emits and consumes standard OpenTelemetry OTLP exclusively).

## Standing rules

- Zero unredacted prompts, tokens, or secrets may enter any span attribute or exported OTLP batch.
- All tail-sampling policies must retain 100% of error, P0/P1, and >p99 latency traces.
- Observability pipeline backpressure must never block or fail workflow execution steps.

## Specs

- `016_001_OBS_TRACING_SCHEMA`
- `016_002_OBS_SAMPLING_AND_RETENTION`
