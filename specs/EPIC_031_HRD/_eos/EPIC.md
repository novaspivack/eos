---
id: EPIC_031_HRD
title: "EOS v1.9.1 — Two-Pass Completeness Flesh-Out, Dogfooded Methodology Audit, Deep Hardening & Adversarial Shakeout"
status: complete
scope: "Two-pass solidification & hardening epic after v1.9.0: Pass 1 dogfoods EOS methodologies (system-redesign-audit /eos-design Pro+Clueless-User critics, cold-eye-align, profile-guided-speedup cProfile, hygiene-and-docs-sweep, connector fidelity) to find and flesh out every shallow/half-baked implementation FIRST; Pass 2 runs deep Roto-Rooter security/privacy/control/concurrency hunt + full remediation, expanded Lean 4/TLA+/AST ratchets, eval-regression-gate, hostile chaos fuzzing, multi-agent stress simulation, Zero-Mock wheel Stranger E2E, Cold Cross-Model @verifier PASS, Visual QA, and v1.9.1 release on the final solidified code."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-09"
---

# EOS `v1.9.1` — Two-Pass Completeness Flesh-Out, Deep Hardening & Adversarial Shakeout — Charter

## Goal and north star

After shipping 30 epics (`v0.1` → `v1.9.0`), solidify and battle-test **everything EOS already has** in two disciplined passes:
1. **Pass 1 (`S1`–`S2`) — Find & Flesh Out Weak Spots FIRST:** Dogfood EOS's own operational handbooks and blueprints (`system-redesign-audit` / `/eos-design`, `profile-guided-speedup`, `hygiene-and-docs-sweep`, `cold-eye-align`) to uncover everywhere we built something shallow, incomplete, slow, poorly explained, or half-wired—then strengthen and complete those subsystems cleanly first.
2. **Pass 2 (`S3`–`S5`) — Deep "Roto-Rooter" Hardening & Shakeout ON THE FINAL CODE:** Run a cold security, privacy, control, concurrency, and cross-seam hunt on the finalized Pass-1 code; fix every `P0`/`P1`/`P2` with sibling sweeps and missing-test backfill; run expanded Lean 4 / TLA+ / AST ratchets, `eval-regression-gate`, hostile chaos fuzzing, multi-agent stress simulations, and literal Zero-Mock Wheel Stranger E2E; and ship `v1.9.1` via `docs/RELEASE_PLAYBOOK.md` Gates 0–6 with Cold Cross-Model `@verifier` (`0 P0/0 P1/0 P2 PASS` on final `HEAD`) and Live Chrome `@2x` Visual QA.

## Scope and non-goals

- **In scope:** Pass 1 completeness/depth/UX/perf/hygiene discovery (`S1-01..S1-04`) + flesh-out/solidification (`S2-01..S2-04`) + Cloudflare Turnstile Web Contact Form (`S2-05` from `IDE-27`) + dedicated integration shakeout of `v1.9.0`'s Control Loops, Policy-Sandboxed Skills, `wait-human`, Streamable-HTTP `owner_readonly` MCP, Archive/Trash, Email-to-CoS & `launchd` (`S2-06`, `S2-07`); Pass 2 Roto-Rooter security/privacy/control hunt & remediation (`S3-01..S3-03`) + formal/eval/chaos/stress/wheel-E2E spanking machine (`S4-01..S4-02`) + full-surface docs/cross-links/14-lang i18n/Cold `@verifier`/Visual QA/`v1.9.1` release (`S5-01..S5-02`).
- **Not in scope:** Unrelated net-new commercial verticals (`IDE-08`, `RDM-03`, `RDM-04`), macOS-only OS-model adapters (`IDE-22`), external internet skill catalog fetching (`IDE-23`), or Always-On Cloud Companion Node Active-Standby Failover (`IDE-28`, `v1.10.0`), which remain cleanly deferred until after `v1.9.1` ships.
- **Interface with other epics:** Begins strictly after `EPIC_030_V19` (`v1.9.0`) ships and tags green on `origin/main`.

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`), `docs/RELEASE_PLAYBOOK.md` (Gates 0–6), `framework/EOS_AGENT_RULES.md`, and `031_000_HRD_MASTER_ORCHESTRATION.md`. Always complete Pass-1 flesh-out (`S1`–`S2`) before Pass-2 hardening (`S3`–`S5`); never delete files autonomously; keep security/chaos testing strictly defensive; enforce Post-Verification Drift Invalidation on final `HEAD`.

## Specs

- `031_000_HRD_MASTER_ORCHESTRATION.md` — Master orchestration, EOS methodology dogfooding matrix, 5-stage two-pass wave plan, and standing invariants.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, audit ledgers in `findings/`, work in `work/<ID>.md` cards, stages/gates in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and generated index/DAG in `generated/`.
