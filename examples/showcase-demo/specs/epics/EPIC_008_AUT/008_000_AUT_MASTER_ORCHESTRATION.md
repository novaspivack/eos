# 008_000_AUT — Tenant Isolation, RBAC & Signed Audit Ledger

> **Meridian Orchestration Master** · Scope: Row-level tenant isolation, fine-grained RBAC scopes, API key rotation, and hash-chained audit logs.

## Architecture Overview

Row-level tenant isolation, fine-grained RBAC scopes, API key rotation, and hash-chained audit logs. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_008_AUT
component: meridian.aut
status: complete
gates: ['G-AUT-1', 'G-AUT-2', 'G-AUT-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Define tenant, role, and scoped capability model | S1 | done | `auth`, `rbac` |
| `S1-02` | Apply FORCE RLS policies & tenant session middleware | S1 | done | `postgres`, `rls`, `security` |
| `S1-03` | Implement prefixed scoped API keys with dual-key rotation | S1 | done | `auth`, `keys` |
| `S2-01` | Build hash-chained admin & policy mutation audit log | S2 | done | `audit`, `security` |
| `S2-02` | Add Ed25519 daily root signing & CLI verifier | S2 | done | `crypto`, `audit` |
| `S2-03` | Wire RBAC enforcement into sandbox & memory ACLs | S2 | done | `rbac`, `integration` |
| `S3-01` | Cross-tenant isolation penetration & RLS matrix tests | S3 | done | `security`, `testing` |
| `S3-02` | Audit chain tamper-detection & key-rotation drills | S3 | done | `audit`, `testing` |
| `S3-03` | Enterprise security compliance guide & SOC2 mapping | S3 | done | `docs`, `compliance` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

