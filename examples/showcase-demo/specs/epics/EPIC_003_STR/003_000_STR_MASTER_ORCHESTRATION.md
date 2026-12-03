# 003_000_STR — Event Log & Durable Checkpoint Storage

> **Meridian Orchestration Master** · Scope: Append-only workflow event log, WAL-backed PostgreSQL projections, and incremental snapshot compaction.

## Architecture Overview

Append-only workflow event log, WAL-backed PostgreSQL projections, and incremental snapshot compaction. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_003_STR
component: meridian.str
status: complete
gates: ['G-STR-1', 'G-STR-2', 'G-STR-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Design partitioned workflow_events & runs SQL schema | S1 | done | `storage`, `postgres` |
| `S1-02` | Implement idempotent append with sequence CAS guard | S1 | done | `storage`, `idempotency` |
| `S1-03` | Build transactional outbox projection writer | S1 | done | `storage`, `outbox` |
| `S2-01` | Implement incremental checkpoint serializer & checksums | S2 | done | `snapshots`, `integrity` |
| `S2-02` | Build cold-start replay loader from snapshot + tail | S2 | done | `recovery`, `storage` |
| `S2-03` | Add automated partition rollover & archive exporter | S2 | done | `ops`, `storage` |
| `S3-01` | Verify zero data loss under abrupt primary failover | S3 | done | `testing`, `failover` |
| `S3-02` | Sustained 25k events/s write & projection soak test | S3 | done | `benchmark`, `storage` |
| `S3-03` | Storage migration playbook & recovery runbook | S3 | done | `docs`, `ops` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

