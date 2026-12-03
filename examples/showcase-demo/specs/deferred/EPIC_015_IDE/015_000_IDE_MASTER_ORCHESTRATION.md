# 015_000_IDE — Meridian Deferred Ideas Catalog

> Single searchable catalog of deferred proposals (`stage: D`) and promoted ideas (`status: moved` with `moved_to:` pointers).

## Master Ideas Catalog

| Card ID | Proposal | Horizon | Status | Promoted / Target | Tags |
| --- | --- | --- | --- | --- | --- |
| `D-01` | Live Topology Graph Stream API for Multi-Agent Swarms | H1 | `moved` | `EPIC_016_OBS/S2-01` | `observability`, `topology`, `streaming` |
| `D-02` | Deterministic Cross-Region Epoch Failover Handoff | H1 | `moved` | `EPIC_012_FED/S2-02` | `federation`, `failover`, `leases` |
| `D-03` | Speculative Parallel Branch Execution with Cost Guard | H2 | `deferred` | `—` | `scheduler`, `performance`, `cost` |
| `D-04` | Zero-Copy Arrow Flight Artifact Bus for Large Tensors | H2 | `deferred` | `—` | `memory`, `arrow`, `performance` |
| `D-05` | WebAssembly Edge Worker Runtime for Sub-5ms Cold Starts | H2 | `deferred` | `—` | `edge`, `wasm`, `sandbox` |
| `D-06` | Differential Privacy Scrubber for Shared Eval Datasets | H2 | `deferred` | `—` | `privacy`, `evals`, `security` |
| `D-07` | Rust Native Core Binding for High-Frequency Step Dispatch | H3 | `deferred` | `—` | `rust`, `runtime`, `performance` |
| `D-08` | Visual Time-Travel Replay Scrubbing in Dashboard UI | H2 | `deferred` | `—` | `dx`, `observability`, `replay` |
| `D-09` | Declarative Cost-Budget Auto-Downgrade Model Router | H1 | `deferred` | `—` | `cost`, `routing`, `models` |
| `D-10` | Cryptographic Hardware Attestation for Confidential Sandboxes | H3 | `deferred` | `—` | `security`, `tee`, `compliance` |
| `D-11` | Kubernetes Custom Resource Operator (MeridianCluster CRD) | H2 | `deferred` | `—` | `kubernetes`, `ops`, `federation` |
| `D-12` | Autonomous Chaos Monkey for Staging Swarm Canaries | H2 | `deferred` | `—` | `chaos`, `reliability`, `agents` |

## Promotion Workflow

```sh
python3 framework/epic.py status D-09 moved --moved-to EPIC_017_RTR/S1-01 --note "Promoted for v2.1" --epic specs/deferred/EPIC_015_IDE
```

## Quarterly Review Checklist

- [x] Reconcile `D-01` (`EPIC_016_OBS/S2-01`) and `D-02` (`EPIC_012_FED/S2-02`) promoted pointers
- [ ] Score `H1`/`H2` proposals against design-partner pilot requests (`EPIC_014_CRM`)
