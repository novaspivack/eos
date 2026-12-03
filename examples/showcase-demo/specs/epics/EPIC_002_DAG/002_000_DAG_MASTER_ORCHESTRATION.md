# 002_000_DAG — Deterministic DAG Scheduler & Topological Planner

> **Meridian Orchestration Master** · Scope: Cycle-safe dependency resolver, critical-path planner, fan-out barriers, and deterministic tie-breaking.

## Architecture Overview

Cycle-safe dependency resolver, critical-path planner, fan-out barriers, and deterministic tie-breaking. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_002_DAG
component: meridian.dag
status: complete
gates: ['G-DAG-1', 'G-DAG-2', 'G-DAG-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Build Kahn topological sorter with cycle diagnostics | S1 | done | `dag`, `scheduler` |
| `S1-02` | Implement fan-out / join barrier state accounting | S1 | done | `dag`, `concurrency` |
| `S1-03` | Add conditional branch pruning & skipped-node propagation | S1 | done | `dag`, `branching` |
| `S2-01` | Compute weighted critical-path depth per active run | S2 | done | `dag`, `priority` |
| `S2-02` | Implement fairness-aware multi-tenant ready queue | S2 | done | `scheduler`, `fairness` |
| `S2-03` | Support dynamic map-reduce subgraph expansion | S2 | done | `dag`, `subgraph` |
| `S3-01` | Benchmark 5,000-node DAG planning under 15ms p99 | S3 | done | `benchmark`, `performance` |
| `S3-02` | Determinism replay matrix across 3 worker topologies | S3 | done | `testing`, `determinism` |
| `S3-03` | DAG scheduler docs & planner contract freeze | S3 | done | `docs`, `release` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

