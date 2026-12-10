# 031_000_HRD — Master Orchestration: EOS `v1.9.1` (Two-Pass Completeness Flesh-Out, Dogfooded Methodology Audit, Deep Forensic Hardening & Shakeout)

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate checkboxes here).
>
> **Launch Gate:** Execute strictly **after `EPIC_030_V19` (`v1.9.0`) ships and tags green on `origin/main`**.

## Goal & Two-Pass Philosophy

Ship **EOS `v1.9.1`** by putting the entire 30-epic EOS codebase (`v0.1` → `v1.9.0`) through a **strict two-pass solidification and shakeout**:

1. **PASS 1 — Completeness, Depth & Substance Flesh-Out FIRST (`S1` → `S2`):**
   - Explicitly hunt for anything implemented in a shallow, stubby, half-finished, under-thought, slow, or confusing way across core engines, all 8 optional modules, external connectors/APIs, Dashboard/CLI UX, and EOS's own handbooks/blueprints.
   - **Dogfood EOS's own methodologies** (`system-redesign-audit` + `/eos-design` Pro & First-Time Clueless User critics, `cold-eye-align`, `profile-guided-speedup` `cProfile` Tier 0/1 hot-path profiling, and `hygiene-and-docs-sweep`) to discover every completeness/quality gap, card any major gaps cleanly, and **flesh out, strengthen, and solidify everything FIRST** so Pass 2 hardens the **final code** (never hardening half-finished code only to invalidate it later).
2. **PASS 2 — Deep "Roto-Rooter" Hardening & "Rigorous Spanking Machine" Shakeout ON THE FINAL CODE (`S3` → `S4` → `S5`):**
   - Run a cold forensic **Cross-Seam Security, Privacy, Control & Concurrency Hunt** (`cross-seam-hunt`, `security-audit-sweep`) on the finalized Pass-1 code, fixing 100% of `P0`/`P1`/`P2` defects at root cause with sibling sweeps and missing-test backfill.
   - Put the hardened build through **every verification engine we own**: `eos-harden` (expanded zero-`sorry` Lean 4 `decide` theorems + TLA+ TLC + permanent AST ratchets), `eval-regression-gate` (quantitative accuracy evals on Hybrid Chat, GraphRAG Recall, PII/secret detectors, `ready --score`), hostile seeded chaos fuzzing, multi-agent concurrent worktree stress simulation (`eos sim-lab` + 10–25 concurrent worktrees), and literal **Zero-Mock Wheel Stranger E2E** (`pip install dist/epic_operating_system-*.whl` in an isolated venv).
   - Finish with `docs/RELEASE_PLAYBOOK.md` Gates 0–6: canonical + 14-file `docs/i18n/` SHA-256 sync, Cold Cross-Model `@verifier` (`0 P0/0 P1/0 P2 PASS` on final `HEAD`), Live Chrome `@2x` Visual QA Deck (Desktop EN + RTL `ar`/`he` + Mobile `390×844`), Gate 5 Full Suite, and Gate 6 `v1.9.1` Release.

## EOS Methodologies & Handbooks Dogfooded in This Epic

| EOS Methodology / Blueprint | Handbook | Applied In |
| :--- | :--- | :--- |
| **`system-redesign-audit` & `/eos-design`** (Principal Architect + UI/UX + First-Time Clueless User critics) | `docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md` | `S1-01`, `S1-03`, `S2-03` |
| **`profile-guided-speedup`** (`cProfile` measure-first Tier 0/1 hot-path speedups at 50+ epics / 500+ cards) | `docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md` | `S1-04`, `S2-04` |
| **`hygiene-and-docs-sweep`** (Deps/CVEs, 40-char SHA pinning, dead-code inventory, stale evidence, docs freshness) | `docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md` | `S1-04`, `S2-04`, `S5-01` |
| **`cross-seam-hunt` + `security-audit-sweep` + `cold-eye-align`** (`hardened-epic` blueprint) | `docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md` | `S1-01`, `S1-02`, `S3-01`..`S3-03` |
| **`formal-verify` + `eval-regression-gate` + Chaos/Sim-Lab** | `docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md`, `DEMO_AND_COLLISION_LAB_HANDBOOK.md` | `S4-01`, `S4-02` |
| **`verified-release` + Cold Cross-Model `@verifier` + Visual QA** | `docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md`, `docs/RELEASE_PLAYBOOK.md` | `S5-01`, `S5-02` |

## 5-Stage Wave & Parallelism Plan (18 Disjoint Cards)

| Pass & Wave | Cards | Parallelism | Purpose | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Pass 1 / Wave 1 (Completeness, Depth, UX Critics & Perf Discovery — Read-Only)** | `S1-01`, `S1-02`, `S1-03`, `S1-04` | 4 parallel cold auditors | Audit for shallow/half-baked implementations across Core/Modules + Control Loops + Agent Methodology/Local-Skill Sandboxing (`S1-01`), External Connectors/APIs/MCP/ACP/Packaging (`S1-02`), Dashboard/CLI UX + Handbooks via Pro & Clueless-User critics (`S1-03`), and Hot-Path `cProfile` + Repo Hygiene + Test-Coverage Gaps (`S1-04`) → durable ledgers in `findings/` | `G1` |
| **Pass 1 / Wave 2 (Flesh-Out, Strengthen, Optimize & Solidify FIRST)** | `S2-01`, `S2-02`, `S2-03`, `S2-04`, `S2-05`, `S2-06`, `S2-07` | Bounded 3–4 parallel workers (disjoint `owns_paths`, `S2-05`/`S2-06`/`S2-07` cleanly sequenced) | Core/Modules flesh-out (`S2-01`), Connectors/Bridges/MCP/ACP/Plugins flesh-out (`S2-02`), Dashboard/Hybrid Chat/CLI UX/14-Lang i18n polish (`S2-03`), Tier 0/1 Hot-Path Speedups + Hygiene + Weak Handbooks/Blueprints (`S2-04`), Cloudflare Turnstile Web Contact Form (`S2-05` / `IDE-27`), Deep Shakeout of `v1.9.0` Control Loops / Policy-Sandboxed Skills / `wait-human` (`S2-06`), and Deep Shakeout of `v1.9.0` Streamable-HTTP `owner_readonly` MCP / Archive-Trash / Email-to-CoS + Cross-Platform `eos service` (`macOS`/`Linux`/`Windows`) Opt-In Installers & Handbook (`S2-07`) | `G2` |
| **Pass 2 / Wave 3 (Deep "Roto-Rooter" Security, Privacy, Control & Cross-Seam Hunt + Remediation ON FINAL CODE)** | `S3-01` → `S3-02`, `S3-03` | `S3-01` cold hunt → 2 parallel fix workers | Run cold Cross-Seam Security/Privacy/Control/Concurrency Roto-Rooter Hunt on finalized Pass-1 code (`S3-01`), then remediate 100% of `P0`/`P1`/`P2` + sibling sweeps + missing-test backfill across Security/Privacy (`S3-02`) and Control/Concurrency/Rollback/Autopilot/Doctor (`S3-03`) | `G3` |
| **Pass 2 / Wave 4 (The "Rigorous Spanking Machine")** | `S4-01`, `S4-02` | 2 parallel workers | `S4-01`: Expanded Lean 4 (`0 sorry`) + TLA+ TLC + permanent AST ratchets + `eval-regression-gate` (Hybrid Chat, GraphRAG Recall, PII/secret detectors, `ready --score`) + hostile seeded chaos fuzz suite · `S4-02`: Extended `eos sim-lab` + 10–25 concurrent agent worktree stress tests + literal Zero-Mock Wheel Stranger E2E (`pip install dist/*.whl`) | `G4` |
| **Pass 2 / Wave 5 (Docs/i18n Sync -> Cold `@verifier` -> Live Visual QA -> `v1.9.1` Release)** | `S5-01` → `S5-02` | Sequential (`docs/RELEASE_PLAYBOOK.md` Gates 0–6) | `S5-01`: `v1.9.1` manifests, living-docs truth sync, Assistant Knowledge, 14 `docs/i18n/` SHA-256 sync, `VERIFICATION.md` · `S5-02`: Multi-round Cold Cross-Model `@verifier` (`0 P0/0 P1/0 P2 PASS` on final `HEAD`), Gate 3 Live Chrome `@2x` Visual QA Deck (EN + RTL `ar`/`he` + Mobile `390×844`), Gate 5 Full Suite, Gate 6 `v1.9.1` Release | `G5` |

## Standing Invariants

- **Flesh Out FIRST, Harden SECOND:** Complete all Pass-1 completeness, robustness, UX, connector, and hot-path improvements (`S1`–`S2`) before running Pass-2 deep hardening, formal verification, chaos/stress simulations, and cold `@verifier` (`S3`–`S5`) on the final solidified code.
- **No Unrelated Product Pivots (Depth Over Sprawl):** Strengthen, complete, and solidify existing EOS subsystems, connectors, UX, and methodologies rather than inventing unrelated new commercial verticals (`IDE-08`, `IDE-22`, `RDM-03`, `RDM-04` stay deferred).
- **No-Masking, No Autonomous Deletions & Strictly Defensive Testing:** Never silently swallow errors (`except Exception: pass` on critical seams), never delete dead files/flags without explicit Project Owner approval (flag in audit ledger instead), and keep all security/chaos testing strictly defensive and local.
- **Post-Verification Drift Invalidation & Full-Surface Doc/Cross-Link/i18n Parity:** Any late fix invalidates prior receipts and triggers delta re-verification against final `HEAD`; EVERY change or improvement in `v1.9.1` MUST be integrated and cross-linked across ALL surfaces (`README.md`, `QUICKSTART.md`, `docs/ARCHITECTURE.md` incl. Control-Loop & Actor Topology diagram, all 40+ `docs/handbooks/`, all `framework/eos_templates/{cards,blueprints}/`, `docs/FAQ.md`, `SECURITY.md`, `CHANGELOG.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat Assistant, `instructions/`, `plugins/`, all 14 `docs/i18n/` files, and all 14 Dashboard UI `framework/site_assets/i18n/` locales with RTL safety — `0` broken links, `0` orphaned handbooks/templates).
- **Single-Owner Control-Loop Authority:** Every inbound loop (`#1 Inbox`, `OWNER_INBOX.md`, `schedule:`/`wake_on:`, CI/GitHub events, running swarms) MUST have unambiguous ownership and safe fallback across all 5 operational topologies (`Solo`, `CoS`, `Autopilot + Reflex`, `Multi-Swarm`, `Hybrid CoS + Running Swarm`) — zero CoS-vs-Autopilot-vs-Swarm double-dispatch wars, zero silently dropped notices, and zero cyclic deadlocks.
