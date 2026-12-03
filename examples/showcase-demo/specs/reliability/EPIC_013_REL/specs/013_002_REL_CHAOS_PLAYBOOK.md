# 013_002_REL_CHAOS_PLAYBOOK — Chaos Injection & Memory Soak Playbook

**Owning Epic:** `EPIC_013_REL`

## 1. Purpose & Design Invariants

Specifies network-partition, clock-skew, and worker-kill scenarios executed before release gates.

## 2. Interface Contract

```python
CHAOS_SCENARIOS = ['kill_worker_mid_step', 'pg_failover_5s', 'wan_packet_loss_15pct']
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
