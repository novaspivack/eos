# 013_000_REL — Reliability, Chaos Testing & Bug Triage

> **Meridian Orchestration Master** · Scope: First-class P0–P2 bug triage, chaos testing, and release reliability gates.

## Architecture Overview

First-class P0–P2 bug triage, chaos testing, and release reliability gates. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
reliability:
  slo_completion: 99.95%
  p0_sla_hours: 4
  soak_duration_hours: 12
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `BUG-01` | Fix WAL checkpoint race truncating trailing event batch | BUG | done | `bug`, `storage`, `p0` |
| `BUG-02` | Prevent heartbeat goroutine leak after cancelled tool step | BUG | done | `bug`, `workers`, `memory-leak` |
| `BUG-03` | Preserve Unicode surrogate pairs in TypeScript SSE decoder | BUG | done | `bug`, `sdk`, `sse` |
| `S1-01` | Build automated 4-hour chaos soak runner in CI | S1 | done | `chaos`, `ci` |
| `BUG-04` | Eliminate lease double-dispatch during clock-skew recovery burst | BUG | in_progress | `bug`, `p0`, `leases`, `concurrency` |
| `BUG-05` | Prevent SSE reconnect storm from saturating Postgres pool | BUG | done | `bug`, `p1`, `streaming`, `postgres` |
| `BUG-06` | Resolve cgroup v2 OOM-kill exit-code masking on Debian 12 kernels | BUG | blocked | `bug`, `p1`, `sandbox`, `linux` |
| `BUG-07` | Deduplicate repeated tool-error summaries in memory compaction | BUG | todo | `bug`, `p2`, `memory` |
| `S1-02` | Add synthetic WAN partition & DNS flap fault injector | S1 | todo | `chaos`, `networking` |
| `S2-01` | Run v2.0 pre-release 12-hour soak & publish reliability report | S2 | todo | `soak`, `release` |

## Verification Checklist

- [x] Historical P0/P1 defects (`BUG-01`..`BUG-03`) fixed with regression tests
- [ ] Active P0 lease clock-skew fix (`BUG-04`, claimed by `codex-sre-1`)
- [ ] Kernel policy decision on `BUG-06` (`awaiting: owner`)

