# Plan — EPIC_031_HRD (EOS v1.9.1 Two-Pass Flesh-Out, Deep Hardening & Shakeout)

## Stages & Gates

- **Stage `S1` (Pass 1 / Wave 1 — Completeness, Depth, UX Critics, Hot-Path Profiling & Connector Fidelity Audit, Read-Only, 4 Parallel Auditors):**
  - `S1-01` — Core Engines & All 8 Optional Modules Completeness & Depth Audit (`cold-eye-align` + Principal Systems Architect critic: where did we build something shallow, stubby, or missing obvious edge cases? → `findings/01_COMPLETENESS_BACKEND_AND_MODULES.md`).
  - `S1-02` — External Connectors, Bridges, LLM/MCP/ACP APIs, Client Presets, Plugins & Packaging Fidelity Audit (real upstream payload/auth/pagination/error/schema verification → `findings/02_COMPLETENESS_CONNECTORS_AND_APIS.md`).
  - `S1-03` — UX, Onboarding, CLI, Dashboard & Handbook Quality Audit (`/eos-design` `system-redesign-audit`: Principal UI/UX Designer + First-Time Clueless User critics + audit of our own 37+ handbooks & 13+ blueprints → `findings/03_DESIGN_UX_AND_HANDBOOK_AUDIT.md`).
  - `S1-04` — Measure-First Hot-Path Profiling (`profile-guided-speedup` `cProfile` at 50+ epics / 500+ cards) + Repo Hygiene & Test-Coverage Gap Audit (`hygiene-and-docs-sweep`: deps/CVEs, 40-char SHA pinning, dead-code inventory, missing negative/edge tests → `findings/04_PERF_HYGIENE_AND_TEST_GAPS.md`).
  - **Gate `G1`:** All 4 Pass-1 audit ledgers complete with `path:line` evidence, prioritized `P0`/`P1`/`P2` flesh-out backlog (plus any extra `IMP-*` cards created if a subsystem gap warrants its own card), and cross-examined before Wave 2 edits begin.
- **Stage `S2` (Pass 1 / Wave 2 — Flesh-Out, Strengthen, Optimize & Solidify FIRST, Bounded 3–4 Parallel Workers):**
  - `S2-01` — Flesh Out & Strengthen Core Engines & Optional Modules (`S1-01` completeness upgrades + Policy-Sandboxed `$0` Methodology, Handbook, Template, Blueprint & Local IDE/User Skill Router).
  - `S2-02` — Flesh Out & Solidify External Connectors, Bridges, MCP/ACP, LLM Providers, Client Presets, Plugins & Packaging (`S1-02` upgrades + contract tests).
  - `S2-03` — Polish Dashboard UX, Hybrid Chat, CLI Ergonomics, 14-Language i18n/RTL & `🔐 Permission / Login Needed` Resume Control (`S1-03` Pro + Clueless-User critic fixes + `S2-05` UI + 14-locale parity).
  - `S2-04` — Tier 0/1 Hot-Path Speedups (`profile-guided-speedup` with pinned before/after latency receipts), Repo Hygiene Cleanup (owner-approved only; zero autonomous deletes), & Strengthen Weak EOS Handbooks/Blueprints (`S1-03`/`S1-04` findings).
  - `S2-05` — Cloudflare Turnstile Web Contact & Support Form (`examples/integrations/cloudflare-turnstile-contact-form/` + `epicos.dev` anti-bot human contact form + contract tests; promoted from `IDE-27`).
  - `S2-06` — Deep Integration Shakeout & Edge-Case Flesh-Out of `v1.9.0` Control Loops, Policy-Sandboxed Local Skills/Handbooks & `wait-human` Preflight (`S3-02b`–`S3-02d` follow-through).
  - `S2-07` — Deep Integration Shakeout & Edge-Case Flesh-Out of `v1.9.0` Streamable-HTTP `owner_readonly` MCP, Archive/Trash, Email-to-CoS & macOS `launchd` Auto-Start (`S3-02e`–`S3-02f` follow-through).
  - **Gate `G2`:** All Pass-1 flesh-out, Turnstile contact form, `v1.9.0` operational shakeout, connector, UX, performance, and handbook improvements landed, verified via `epic.py verify`, and passing `pytest -q` + `check_eos_invariants.py` — codebase reaches its **final solidified state** before Pass-2 hardening begins.
- **Stage `S3` (Pass 2 / Wave 3 — Deep "Roto-Rooter" Security, Privacy, Control & Cross-Seam Hunt + Full Remediation ON FINAL CODE):**
  - `S3-01` — Cold Cross-Seam Security, Privacy, Control, Concurrency & Failure-Recovery Roto-Rooter Hunt (`cross-seam-hunt` + `security-audit-sweep` across the finalized Pass-1 codebase → `findings/05_ROTO_ROOTER_SECURITY_CONTROL_AUDIT.md`).
  - `S3-02` — Full Security, Privacy, Trust-Boundary & Constitution Remediation (`S3-01` findings + sibling sweeps + regression tests).
  - `S3-03` — Full Control-Plane, Concurrency, Lock-Order, Rollback Saga, Autopilot v2, Doctor & Missing-Test Backfill Remediation (`S3-01` + `S1-04` test gaps + sibling sweeps + regression tests).
  - **Gate `G3`:** 100% of Pass-2 `P0`/`P1`/`P2` security, privacy, control, concurrency, and test-gap findings remediated with sibling sweeps and `epic.py verify` receipts.
- **Stage `S4` (Pass 2 / Wave 4 — The "Rigorous Spanking Machine": Formal Proofs, Eval Gate, Chaos Fuzz, Stress Sim & Zero-Mock Wheel E2E, 2 Parallel Workers):**
  - `S4-01` — Formal Hardening (`eos-harden` expanded Lean 4 `0 sorry` + TLA+ TLC), Permanent AST Ratchets (`scripts/check_eos_invariants.py`), Quantitative `eval-regression-gate` (Hybrid Chat `/slash` + pre-extractor, GraphRAG `eos recall`, PII/secret detectors, `ready --score`), and Hostile Seeded Chaos Fuzz Suite (`tests/test_v191_hardening_chaos.py`).
  - `S4-02` — Extended Multi-Agent Stress Simulation (`eos sim-lab` + 10–25 concurrent worktrees + kill-switch/rollback/fork/reclaim stress) & Literal Zero-Mock Wheel Stranger E2E (`pip install dist/epic_operating_system-*.whl` in isolated venv).
  - **Gate `G4`:** Lean 4 (`0 sorry`/`0 axiom`), TLA+ TLC (`run_tlc.py`), AST ratchets, Eval Regression Gate, hostile chaos fuzzing, multi-agent stress simulation, and Zero-Mock Wheel Stranger E2E all pass 100% green.
- **Stage `S5` (Pass 2 / Wave 5 — Release Playbook Gates 0–6: Docs/i18n Sync, Cold `@verifier`, Live Visual QA & `v1.9.1` Release, Sequential):**
  - `S5-01` — Bump `1.9.0` → `1.9.1` across all manifests, complete `hygiene-and-docs-sweep` living-docs freshness sync (`CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `SECURITY.md`, `docs/FAQ.md`, `EOS_ASSISTANT_KNOWLEDGE.md`, 14 `docs/i18n/` SHA-256 translations), and record complete Pass 1 + Pass 2 results in `docs/VERIFICATION.md`.
  - `S5-02` — Multi-Round Cold Cross-Model `@verifier` (`0 P0/0 P1/0 P2 PASS` on final `HEAD`), Gate 3 Live Chrome `@2x` Visual QA Deck (Desktop EN + RTL `ar`/`he` + Mobile `390×844`), Gate 5 Full Suite, and Gate 6 `v1.9.1` Multi-Channel Release (GitHub Release + PyPI + Official MCP Registry + auto-pinned Discussion `#5` + workstation upgrade).
  - **Gate `G5`:** Cold `@verifier` PASS on final `HEAD`, Visual QA Deck clean, full local + GitHub Actions CI green, `v1.9.1` live across all channels, and `EPIC_031_HRD` marked `status: complete`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1** | Pass 1 discovery complete: all 4 completeness, connector, UX-critic, perf & hygiene audit ledgers delivered and cross-examined | `S1-01`, `S1-02`, `S1-03`, `S1-04` |
| **G2** | Pass 1 flesh-out complete: all shallow/incomplete core, connector, UX, perf, handbook, Turnstile contact form & `v1.9.0` operational shakeout upgrades landed and verified before Pass-2 hardening | `S2-01`, `S2-02`, `S2-03`, `S2-04`, `S2-05`, `S2-06`, `S2-07` |
| **G3** | Pass 2 Roto-Rooter security, privacy, control, concurrency & test-gap hunt + 100% remediation with sibling sweeps verified | `S3-01`, `S3-02`, `S3-03` |
| **G4** | Formal proofs, AST ratchets, Eval Regression Gate, hostile chaos fuzzing, multi-agent stress simulation & Zero-Mock wheel Stranger E2E all green | `S4-01`, `S4-02` |
| **G5** | `v1.9.1` docs & 14 `docs/i18n/` synced, Cold `@verifier` PASS on final `HEAD`, Visual QA Deck green, full CI green & `v1.9.1` released | `S5-01`, `S5-02` |

## Fixed times

| Item | Time | Rule |
|---|---|---|
