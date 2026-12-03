# 007_000_RET — Retry Policies, Backoff & Dead-Letter Queues

> **Meridian Orchestration Master** · Scope: Configurable exponential backoff with full jitter, idempotency keys, circuit breakers, and DLQ replay.

## Architecture Overview

Configurable exponential backoff with full jitter, idempotency keys, circuit breakers, and DLQ replay. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_007_RET
component: meridian.ret
status: complete
gates: ['G-RET-1', 'G-RET-2', 'G-RET-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Define retry policy DSL & error classification matrix | S1 | done | `retries`, `reliability` |
| `S1-02` | Implement full-jitter backoff timer wheel | S1 | done | `retries`, `scheduler` |
| `S1-03` | Build per-provider adaptive circuit breaker | S1 | done | `circuit-breaker`, `reliability` |
| `S2-01` | Create durable dead-letter queue table & inspection API | S2 | done | `dlq`, `storage` |
| `S2-02` | Implement selective & batch DLQ replay with dry-run | S2 | done | `dlq`, `ops` |
| `S3-01` | Fault-injection brownout simulation (50% 429/503 rate) | S3 | done | `chaos`, `testing` |
| `S3-02` | Idempotency verification across 1,000 forced redeliveries | S3 | done | `testing`, `idempotency` |
| `S3-03` | Operator DLQ triage runbook & retry presets | S3 | done | `docs`, `ops` |

## Verification Checklist

- [x] All 8 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

