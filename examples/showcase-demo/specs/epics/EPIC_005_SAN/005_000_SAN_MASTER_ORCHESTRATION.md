# 005_000_SAN — Sandboxed Tool Execution & Resource Quotas

> **Meridian Orchestration Master** · Scope: MicroVM/container tool isolation, egress allowlists, per-step CPU/RAM/wall-clock quotas, and secret scrubbing.

## Architecture Overview

MicroVM/container tool isolation, egress allowlists, per-step CPU/RAM/wall-clock quotas, and secret scrubbing. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
epic: EPIC_005_SAN
component: meridian.san
status: complete
gates: ['G-SAN-1', 'G-SAN-2', 'G-SAN-3']
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `S1-01` | Define sandbox capability manifest & syscall profile | S1 | done | `security`, `sandbox` |
| `S1-02` | Implement cgroup v2 CPU, memory & PID quota enforcer | S1 | done | `sandbox`, `quotas` |
| `S1-03` | Build default-deny egress proxy & domain allowlist | S1 | done | `security`, `network` |
| `S2-01` | Implement streaming secret redactor for tool outputs | S2 | done | `security`, `redaction` |
| `S2-02` | Add ephemeral read-only workspace mount & artifact staging | S2 | done | `sandbox`, `filesystem` |
| `S2-03` | Enforce per-tenant concurrency & token-budget ceilings | S2 | done | `quotas`, `tenants` |
| `S3-01` | Red-team sandbox escape & egress bypass verification | S3 | done | `security`, `testing` |
| `S3-02` | Cold-start latency optimization (<90ms p95 warm pool) | S3 | done | `performance`, `sandbox` |
| `S3-03` | Security threat model & sandbox hardening checklist | S3 | done | `security`, `docs` |

## Verification Checklist

- [x] All 9 work cards verified with local evidence artifacts
- [x] Append-only decisions (2) recorded and cross-linked
- [x] Zero stale evidence verified via `epic.py stale --strict`

