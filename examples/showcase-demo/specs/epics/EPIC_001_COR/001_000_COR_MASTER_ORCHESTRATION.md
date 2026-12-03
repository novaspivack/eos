# 001_000_COR — Core Workflow Runtime & State Machine

> **Meridian Orchestration Master** · Scope: Deterministic single-owner workflow state machine, typed transition table, and crash-safe execution loop.

## Architecture Overview

Deterministic single-owner workflow state machine, typed transition table, and crash-safe execution loop. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_001_COR
component: meridian.cor
status: complete
gates: ['G-COR-1', 'G-COR-2', 'G-COR-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Define canonical workflow state enum & invariants | S1 | done | `core`, `state-machine` |
| `S1-02` | Implement CAS transition guard & optimistic version check | S1 | done | `core`, `cas` |
| `S1-03` | Build typed step envelope encoder/decoder (v1.1) | S1 | done | `serialization`, `core` |
| `S2-01` | Implement single-threaded deterministic step executor | S2 | done | `runtime` |
| `S2-02` | Add cooperative cancellation & deadline propagation | S2 | done | `runtime`, `cancellation` |
| `S2-03` | Wire structured lifecycle hooks & error taxonomy | S2 | done | `runtime`, `errors` |
| `S3-01` | Property-based state machine fuzzer (10k transition traces) | S3 | done | `testing`, `fuzz` |
| `S3-02` | Crash-recovery restart test suite | S3 | done | `testing`, `resilience` |
| `S3-03` | Runtime v0.1 benchmark baseline & sign-off | S3 | done | `benchmark`, `release` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (3) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

