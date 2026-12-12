# Autopilot, Panels, Teams & Workflows Live Test Lab, Circuit-Breaker Audit & UX Discovery — Plan

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage S1 — Single-Repo Shippable Test Lab (`S1-01`, `S1-02`):** Build `examples/advanced-test-lab/` with modular `--bench autopilot` (Suites 1–5) and `--bench orchestration` (Suites 6–7), `$0` deterministic runner harness, constrained live LLM trial runner, `README.md`, and `tests/test_advanced_test_lab.py`. Entry: Owner go-ahead after `v1.10.4` release. Exit: Gate `G1-LAB-READY`.
- **Stage S2 — Empirical Trials & 4-Plane Forensic Audit (`S2-01`, `S2-02`, `S2-03`, `S2-04`):** Run all 7 suites deterministically + constrained live trials, and execute parallel audits of circuit breakers/status reporting, multi-user/multi-chat/Swarm/IDE coordination, and discoverability/`/eos-autopilot`. Entry: `G1-LAB-READY`. Exit: Gate `G2-EVIDENCE-COMPLETE`.
- **Stage S3 — Synthesis, Patch-vs-Epic Triage & Remediation Carding (`S3-01`):** Consolidate empirical & audit findings, separate immediate patch fixes (`v1.10.x`) from follow-on feature epic (`v1.11.0+`), and card every defect/improvement durably in EOS. Entry: `G2-EVIDENCE-COMPLETE`. Exit: Gate `G3-TRIAGE-CARDED`.
- **Stage S4 — Shippable Lab Docs Sync & Cold Verification (`S4-01`):** Wire `examples/advanced-test-lab/` into handbooks and `docs/VERIFICATION.md`, verify `scripts/install.py` exclusion, run full test & `audit-public` gates, and pass Cold Read-Only `@verifier` (`0 P0/P1/P2`). Entry: `G3-TRIAGE-CARDED`. Exit: Gate `G4-EPIC-VERIFIED`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1-LAB-READY** | `create_lab.py` generates all 7 epics cleanly, `run_lab.py --bench all --mode deterministic` exits `0` in `< 60s` at `$0.00`, and `pytest tests/test_advanced_test_lab.py` passes. | `S1-01`, `S1-02` |
| **G2-EVIDENCE-COMPLETE** | Empirical deterministic + capped live trial report and all 3 audit specs (`BREAKERS_AND_REPORTING`, `MULTI_USER_SWARM_IDE`, `DISCOVERABILITY_AND_UX`) are complete and code-grounded (`path:line`). | `S2-01`, `S2-02`, `S2-03`, `S2-04` |
| **G3-TRIAGE-CARDED** | `AUTOPILOT_READINESS_VERDICT.md` separates Patch vs. Follow-On Epic candidates, every discovered bug/improvement is carded in EOS (zero dropped balls), and Owner decisions are surfaced. | `S3-01` |
| **G4-EPIC-VERIFIED** | Lab docs/handbooks/verification updated, `pytest -q` + `epic.py validate --strict` + `epic.py audit-public` pass, and Cold Read-Only `@verifier` returns `PASS (0 P0/P1/P2)`. | `S4-01` |

## Streams

| Stream | Scope (cards or stages) | Entry | Exit |
|---|---|---|---|
| **lab-build** | `S1-01`, `S1-02` | Owner go-ahead | `G1-LAB-READY` |
| **empirical-trials** | `S2-01` | `G1-LAB-READY` | `G2-EVIDENCE-COMPLETE` |
| **audit-planes** | `S2-02`, `S2-03`, `S2-04` | `G1-LAB-READY` | `G2-EVIDENCE-COMPLETE` |
| **triage-and-verify** | `S3-01`, `S4-01` | `G2-EVIDENCE-COMPLETE` | `G4-EPIC-VERIFIED` |

## Fixed times (the only times in this plan)

| Item | Time | Rule |
|---|---|---|
| Execution hold | Pending Owner go-ahead (after `v1.10.4` push) | Do not claim cards or run live trials until Owner authorizes start. |
