# Distributed Tracing, Live Topology & Observability v2 — Plan

Stages, gates, and fixed milestones. Individual tasks live in `_eos/work/<ID>.md`.

## Stages

| Stage | Goal | Exit Gate |
| --- | --- | --- |
| S1 | Core OTLP schema, collector ring buffer & state projector | G-OBS-1 |
| S2 | Streaming topology, flamegraphs, sampling, retention & bug fixes | G-OBS-2 |
| S3 | Regression diffing, SLO burn-rate alerts & external OTLP export | G-OBS-3 |
| S4 | Load certification & v2.0 production rollout | G-OBS-4 |

## Gates

| Gate | Exit Condition | Cards |
| --- | --- | --- |
| G-OBS-1 | Span schema, ring buffer & metric projector complete | S1-01, S1-02, S1-03 |
| G-OBS-2 | Live topology stream, flamegraphs, tail-sampling & retention complete | S2-01, S2-02, S2-03, BUG-01, S2-04, S2-05 |
| G-OBS-3 | Topology diff, SLO burn-rate alerts & external OTLP export ready | S3-01, S3-02, S3-03 |
| G-OBS-4 | 10k-span/s load certification & v2.0 release gate passed | S4-01, S4-02 |

## Fixed times

| Item | Time | Rule |
| --- | --- | --- |
| Observability v2 beta preview | 2026-12-09 | Requires G-OBS-2 + BUG-01 resolved |
| Meridian v2.0 GA release cut | 2026-12-17 | Requires G-OBS-4 sign-off |
