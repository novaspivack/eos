# 011_000_EVL — Evaluation Harness & Replay Benchmarks

> **Meridian Orchestration Master** · Scope: Deterministic trace replay against golden datasets, latency/cost regression gates, and rubric scorers.

## Architecture Overview

Deterministic trace replay against golden datasets, latency/cost regression gates, and rubric scorers. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_011_EVL
component: meridian.evl
status: complete
gates: ['G-EVL-1', 'G-EVL-2', 'G-EVL-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Define golden trace dataset format & digest manifest | S1 | done | `evals`, `datasets` |
| `S1-02` | Build deterministic cassette stubber for model & tool calls | S1 | done | `evals`, `replay` |
| `S1-03` | Implement parallel benchmark runner with cost ledger | S1 | done | `evals`, `performance` |
| `S2-01` | Build pluggable exact-match, JSON-diff & rubric scorers | S2 | done | `evals`, `scoring` |
| `S2-02` | Add bootstrap CI regression detector & markdown diff | S2 | done | `evals`, `ci` |
| `S3-01` | Run 1,000-trace nightly suite & publish baseline ledger | S3 | done | `benchmark`, `evals` |
| `S3-02` | Verify deterministic reproducibility across 5 consecutive runs | S3 | done | `testing`, `determinism` |
| `S3-03` | Author evaluation authoring guide & CI workflow template | S3 | done | `docs`, `evals` |

## Verification Checklist

- [x] All 8 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

