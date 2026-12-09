---
id: IDE-20
title: "Opt-In EOS Autopilot (eos dispatch Multi-Agent Factory) & Mechanical Cross-Model Adversarial Verification Gate (Writer != Auditor)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_026_AUT/S1-01"
owner: null
depends_on: [IDE-15, IDE-18]
decisions: []
spec: []
evidence: []
tags: [idea, viral, autopilot, dispatch, multi-agent, cross-model, verification, skeptic, module]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-20 — Opt-In `EOS Autopilot` (`eos dispatch`) & Cross-Model Adversarial Verification

## Scope

Provide an **opt-in** composable execution dispatcher and a **mechanically enforced Cross-Model Adversarial Verification gate** so any team can turn their existing coding-agent CLI/cloud subscriptions into a self-verifying, multi-model software factory without adding any LLM dependency or API tax to core EOS:

1. **Mechanical Cross-Model Adversarial Verification Gate (`framework/eos_orchestrator.py` + `framework/epic.py`):**
   - Extend Skeptic QA (`skeptic:` config) with a strict **`require_different_model_family: true`** option (e.g., `claude` vs. `gemini` vs. `openai` vs. `open-weights`).
   - Record normalized `writer_model_family` / `writer_tool` on `claim`/`release` and `auditor_model_family` / `auditor_tool` on `skeptic` sign-off; fail closed (`same_model_family_denied`) if an agent attempts to close a card audited only by the same model family that authored it.
   - Export the policy matrix (`CrossModelAuditGateMatrix.lean`) to Lean 4 with zero-`sorry` `decide` proofs.
2. **Opt-In `EOS Autopilot` Dispatcher (`modules/autopilot/` — `--with-module autopilot`, strictly dormant by default):**
   - Reads `epic.py ready --json`, respects `max_concurrent_agents`, per-card `budget:`, and `owns_paths`, spawns isolated worktrees (`IDE-18`), and dispatches cards to user-configured local CLI or external cloud adapters (`claude`, `codex`, `opencode`, `openhands`, `devin`, `antigravity`, `gemini`) mapped cleanly by card stage/tier (e.g., fast/cheap runner for `S1` implementation, different frontier model family for cold `skeptic` review).
   - Monitors active subprocesses via EOS's bounded transcript retry-loop detector (`reclaim.retry_loop_threshold`) and wall-clock/cost ceilings, automatically halting runaway sessions, running `eos rewind` Negative Memory capture, or escalating to Owner Inbox.
   - Triggers `epic.py verify` and outputs an `IDE-15` Proof Packet ready for human merge approval (never autonomously bypassing human-only security escapes or pushing to protected branches without explicit policy consent).

## Acceptance

- Core EOS (`framework/`) remains 100% zero-LLM, zero-API-key, and pure Python stdlib + `PyYAML`; `modules/autopilot/` stays strictly opt-in and isolated (`scripts/check_eos_invariants.py` passes with zero `framework/ -> modules/` imports).
- `evaluate_cross_model_audit_gate()` formally proved in Lean 4 (`decide`, `0 sorry`, `0 axiom`) with unit & chaos tests covering missing metadata, same-family denial, cross-family approval, and Master Policy lock-in.
- End-to-end synthetic multi-runner simulation (`tests/test_autopilot_dispatch.py`) verifies concurrent worktree dispatch, budget halt, retry-loop termination, and cross-model skeptic gating.

## Key facts

- Mechanically enforces "never let the same model grade its own homework" across heterogeneous agent stacks.
- Gives developers a zero-SaaS-tax autonomous orchestration harness across their existing subscriptions while cleanly complementing hosted enterprise runners.

## History

- 2026-12-08 17:30 ET — created (deferred) during post-`v1.3.1` viral adoption & roadmap planning.
- 2026-12-08 19:43 ET — status deferred → moved. Promoted Part A (Mechanical Cross-Model Writer != Auditor gate) into EPIC_026_AUT/S1-01 (EOS v1.4.0, 100% AGPL-3.0); Part B (modules/autopilot/) split cleanly into deferred IDE-20-B pending EPIC_024_WKT.

## Remaining

- Evaluate open-source vs. Commercial Edition (`IDE-08`) boundary for enterprise fleet scheduling features before promoting to an implementation epic.
