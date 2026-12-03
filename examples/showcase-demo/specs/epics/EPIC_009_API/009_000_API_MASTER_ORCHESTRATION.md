# 009_000_API — Control Plane REST, gRPC & Streaming Gateway

> **Meridian Orchestration Master** · Scope: Versioned REST/gRPC control plane, Server-Sent Events run streaming, OpenAPI 3.1 contract, and rate limits.

## Architecture Overview

Versioned REST/gRPC control plane, Server-Sent Events run streaming, OpenAPI 3.1 contract, and rate limits. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_009_API
component: meridian.api
status: complete
gates: ['G-API-1', 'G-API-2', 'G-API-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Author Protobuf v1 definitions for runs, steps & events | S1 | done | `api`, `protobuf` |
| `S1-02` | Generate OpenAPI 3.1 spec & REST gateway handlers | S1 | done | `api`, `openapi` |
| `S1-03` | Implement token-bucket rate limiter & quota headers | S1 | done | `api`, `rate-limit` |
| `S2-01` | Build resumable SSE run-event stream with Last-Event-ID | S2 | done | `streaming`, `sse` |
| `S2-02` | Implement gRPC worker bi-directional control channel | S2 | done | `grpc`, `workers` |
| `S2-03` | Add idempotency-key middleware on mutating POST routes | S2 | done | `api`, `idempotency` |
| `S3-01` | Contract-compatibility CI suite & fuzzing harness | S3 | done | `testing`, `api` |
| `S3-02` | 10k concurrent SSE stream fan-out memory benchmark | S3 | done | `benchmark`, `streaming` |
| `S3-03` | API reference portal & backward-compatibility policy | S3 | done | `docs`, `api` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

