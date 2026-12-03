---
id: BUG-01
title: "Fix trace-ID propagation drop across gRPC retry boundaries"
kind: bug
severity: P1
stage: BUG
lane: ingest
gate: G-OBS-2
status: todo
priority: 1
owner: mira-chen
depends_on: [S1-02]
decisions: [D-20261122-01]
spec: ["016_001_OBS_TRACING_SCHEMA"]
evidence: []
tags: [bug, p1, grpc, tracing]
related: ["EPIC_009_API/S2-02", "EPIC_007_RET/S1-02"]
created: "2026-11-21"
updated: "2026-12-03"
---

# BUG-01 — Fix trace-ID propagation drop across gRPC retry boundaries

## Scope

Fix trace-ID propagation drop across gRPC retry boundaries in accordance with `016_001_OBS_TRACING_SCHEMA`.

## Acceptance

Meets <2% runtime overhead target, passes OTLP schema validation, and keeps zero PII leakage.

## Key facts

Gate `G-OBS-2`; decisions: D-20261122-01; related: EPIC_009_API/S2-02, EPIC_007_RET/S1-02.

## History

- 2026-11-21 10:00 ET — created.
- 2026-12-03 13:45 ET — transitioned to `todo`.

## Remaining

Complete implementation, benchmarks, and verifier sign-off.
