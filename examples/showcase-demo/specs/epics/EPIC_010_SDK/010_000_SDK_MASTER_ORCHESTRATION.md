# 010_000_SDK — Python & TypeScript Agent Authoring SDKs

> **Meridian Orchestration Master** · Scope: Ergonomic decorator/builder APIs, typed tool schemas, local replay debugger, and zero-boilerplate streaming.

## Architecture Overview

Ergonomic decorator/builder APIs, typed tool schemas, local replay debugger, and zero-boilerplate streaming. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_010_SDK
component: meridian.sdk
status: complete
gates: ['G-SDK-1', 'G-SDK-2', 'G-SDK-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Build Python async client & generated Protobuf bindings | S1 | done | `sdk`, `python` |
| `S1-02` | Implement Python @workflow / @step decorators & typing | S1 | done | `sdk`, `python` |
| `S1-03` | Build TypeScript ESM client with Zod schema inference | S1 | done | `sdk`, `typescript` |
| `S2-01` | Add TypeScript workflow builder & typed stream iterator | S2 | done | `sdk`, `streaming` |
| `S2-02` | Build local offline replay debugger CLI for both SDKs | S2 | done | `cli`, `dx` |
| `S2-03` | Implement shared cross-language conformance test suite | S2 | done | `testing`, `sdk` |
| `S3-01` | Publish PyPI/npm release candidates & smoke-test installs | S3 | done | `release`, `sdk` |
| `S3-02` | Type-check matrix (mypy strict + tsc strict + pyright) | S3 | done | `typing`, `qa` |
| `S3-03` | Quickstart templates & multi-agent tutorial notebooks | S3 | done | `docs`, `examples` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

