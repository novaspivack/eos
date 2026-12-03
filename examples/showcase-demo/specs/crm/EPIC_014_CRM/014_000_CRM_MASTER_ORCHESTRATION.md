# 014_000_CRM — Partner & Ecosystem CRM

> **Meridian Orchestration Master** · Scope: Fictional partner, telemetry vendor, and cloud provider outreach ledger.

## Architecture Overview

Fictional partner, telemetry vendor, and cloud provider outreach ledger. All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
crm:
  account: partnerships@meridian-oss.example
  followup_window_days: 7
  fictional_domain: .example
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
| `CRM-01` | Northwind Cloud — Multi-Region Marketplace Listing | CRM | todo | `cloud`, `federation`, `marketplace` |
| `CRM-02` | Cobalt Telemetry — OTLP Span Flamegraph Interop | CRM | todo | `observability`, `otlp`, `partner` |
| `CRM-03` | Vellum Labs — 50-Agent Research Swarm Pilot | CRM | todo | `design-partner`, `agents`, `sdk` |
| `CRM-04` | Alder Data — Parquet Cold-Tier Warehouse Connector | CRM | todo | `storage`, `parquet`, `observability` |
| `CRM-05` | Helios Compute — Warm MicroVM Pool Benchmark | CRM | todo | `infrastructure`, `sandbox`, `gpu` |
| `CRM-06` | Kestrel Security — Sandbox Escape External Audit | CRM | todo | `security`, `audit`, `sandbox` |
| `CRM-07` | Linden Research — Open Eval Dataset Co-Publication | CRM | todo | `evals`, `research`, `benchmarks` |
| `CRM-08` | Cinder Edge — WebAssembly Edge Worker Preview | CRM | todo | `edge`, `wasm`, `future` |
| `CRM-09` | Sable Systems — OTLP v1 Reference Integration | CRM | done | `observability`, `certified` |

## Verification Checklist

- [x] Standard OTLP partner conformance rubric published (`D-20261106-01`)
- [ ] Clear 3 overdue partner follow-ups (`CRM-01`, `CRM-02`, `CRM-03`)
- [ ] Complete 4 upcoming 7-day partner syncs (`CRM-04`..`CRM-07`)

