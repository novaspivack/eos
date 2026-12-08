---
id: EPIC_026_AUT
title: "Opt-In EOS Autopilot (eos dispatch Multi-Agent Factory) & Mechanical Cross-Model Adversarial Verification (Writer != Auditor)"
status: active
scope: "Deliver Part A core mechanical Cross-Model Writer != Auditor verification gate (normalize_model_family, evaluate_cross_model_audit_gate, Master Policy lock-in, CLI/MCP attribution) and Part B strictly opt-in modules/autopilot/ headless multi-runner dispatcher (ready -> EPIC_024_WKT worktree -> process-group watchdog / 429 cooldown / retry-loop & budget kill -> eos rewind Negative Memory -> cold cross-model auditor -> EPIC_021_PRF Proof Packet), backed by 2 zero-sorry Lean 4 modules, TLA+ dispatch model, AST safety ratchets, chaos fuzzing, 14-language Dashboard UI, and 8-language docs sync (designed from deferred IDE-20 for a post-EPIC_020_GRD release)."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# Opt-In `EOS Autopilot` (`eos dispatch`) & Mechanical Cross-Model Adversarial Verification (`Writer != Auditor`) — Charter

## Goal and north star

Turn any heterogeneous set of developer coding-agent subscriptions (`Claude Code`, `Codex`, `Gemini`, `OpenCode`, `OpenHands`, `Devin`, `Antigravity`) into a **zero-SaaS-tax, mechanically self-verifying multi-model software factory** without adding any LLM dependency or API key to EOS core:
1. **Part A — Mechanical Cross-Model `Writer != Auditor` Gate (`framework/`):** Normalize agent/model strings into canonical model families (`anthropic_claude`, `google_gemini`, `openai`, `xai_grok`, `open_weights`), corroborate declared families against local session/runner provenance, enforce `skeptic.require_different_model_family` with Master Policy monotonic lock-in (`~/.eos/master_policy.yaml`), and prove the 128-state decision matrix in Lean 4 (`CrossModelAuditGateMatrix.lean`).
2. **Part B — Strictly Opt-In `EOS Autopilot` Factory (`modules/autopilot/`, `--with-module autopilot`):** Dispatch `ready --json` cards inside isolated `EPIC_024_WKT` worktrees using user-owned declarative `.eos-local/autopilot.yaml` runner specs (zero `shell=True`, zero vendor HTTP SDKs), enforce process-group watchdogs (`board pause`, `429` anti-abuse cooldowns, `reclaim.retry_loop_threshold`, wall-clock/cost limits, `eos rewind` Negative Memory), trigger cold cross-model Skeptic review, and emit `EPIC_021_PRF` Proof Packets for human merge approval.

## Scope and non-goals

- **In scope:** `S1-01` (Part A Core Cross-Model `Writer != Auditor` Gate in `framework/`), `S1-02` (Part B Standalone `modules/autopilot/` Dispatcher, Runner Registry & Watchdog), `S1-03` (`KNOWN_MODULES` registration, installer packaging, base 14-lang `modules.autopilot` label & `eos doctor` check), `S2-01` (`CrossModelAuditGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `EOSAutopilotDispatch.tla`, AST safety ratchets & chaos fuzzing), `S2-02` (Dashboard Cross-Model Audit Badge & Autopilot Panel across 14 locales + RTL), `S3-01` (canonical docs, rules, handbook, cookbook, Assistant Knowledge), and `S3-02` (8-language `docs/i18n/` sync, Chrome QA, cold `@verifier`, release readiness).
- **Not in scope:** Adding LLM SDKs, API keys, or network calls to `framework/` or `modules/autopilot/`; allowing `modules/autopilot/` to pass human-only bypass flags (`--override-quota`, `--accept-remote-card`, `--allow-protected-paths`, `--skip-cross-model`) or auto-push/merge to protected branches; running parallel local subprocesses (`max_concurrent_agents > 1`) without `EPIC_024_WKT` isolated worktrees; or bundling into `EPIC_020_GRD` (`v1.3.1`/`v1.3.2`, ships separately).
- **Interface with other epics:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-20.md` (`IDE-20` intentionally remains `status: deferred` until Project Owner runs `epic.py promote`); integrates with `EPIC_020_GRD` (privacy, redacted dirty diff, consent gates), `EPIC_021_PRF` (`Verified by EOS` Proof Packets), `EPIC_022_ONB` (`eos replay`), `EPIC_023_TOP` (`eos top` & FinOps leaderboard), `EPIC_024_WKT` (worktrees & `eos rewind` Negative Memory — hard prerequisite for parallel Part B), and `EPIC_025_ECO` (canonical agent/tool registry).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, zero-dependency Python 3.10+ stdlib + `PyYAML` core), `026_000_AUT_MASTER_ORCHESTRATION.md`, and `026_001_AUT_CRUCIBLE_AND_SPEC.md`. Preserve strict `framework/` vs. `modules/autopilot/` isolation (`scripts/check_eos_invariants.py`); never use `shell=True`; never bypass human-only security escapes or auto-push; claim cards with `epic.py claim` before editing and verify with `epic.py verify`.

## Specs

- `026_000_AUT_MASTER_ORCHESTRATION.md` — Master orchestration, 5-pillar synthesis, wave plan, cross-epic seams, standing invariants, and open Project Owner decisions.
- `026_001_AUT_CRUCIBLE_AND_SPEC.md` — 4-lens Crucible, honest technical landmines, schemas, formal verification kernels, and 5-pillar technical specification.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
