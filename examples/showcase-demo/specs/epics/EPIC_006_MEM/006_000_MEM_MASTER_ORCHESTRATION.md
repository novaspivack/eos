# 006_000_MEM — Context Graph & Shared Memory Bus

> **Meridian Orchestration Master** · Scope: Typed artifact bus, vector+lexical recall indexes, scoped agent memory namespaces, and TTL compaction.

## Architecture Overview

Typed artifact bus, vector+lexical recall indexes, scoped agent memory namespaces, and TTL compaction. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_006_MEM
component: meridian.mem
status: complete
gates: ['G-MEM-1', 'G-MEM-2', 'G-MEM-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Implement content-addressed blob store & digest API | S1 | done | `memory`, `storage` |
| `S1-02` | Build scoped memory namespace registry & read ACLs | S1 | done | `memory`, `security` |
| `S1-03` | Wire typed step-output handoff pointers into runtime | S1 | done | `memory`, `runtime` |
| `S2-01` | Index memory entries with BM25 + dense vector embeddings | S2 | done | `search`, `embeddings` |
| `S2-02` | Implement reciprocal rank fusion & recency decay | S2 | done | `search`, `ranking` |
| `S2-03` | Add TTL eviction & provenance-preserving compaction | S2 | done | `memory`, `compaction` |
| `S3-01` | Recall quality benchmark across 100k synthetic artifacts | S3 | done | `benchmark`, `search` |
| `S3-02` | Namespace isolation & ACL leakage audit tests | S3 | done | `security`, `testing` |
| `S3-03` | Context bus cookbook & memory sizing guidelines | S3 | done | `docs`, `memory` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

