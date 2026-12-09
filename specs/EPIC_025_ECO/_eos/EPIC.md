---
id: EPIC_025_ECO
title: "Universal Coding-Agent Ecosystem Expansion (OpenCode, OpenHands, Cline/Roo, Factory, Jules, Amp, Goose, Zed, Sentry/CI Bug Intake & Code-Graph Bridges)"
status: complete
scope: "Deliver a declarative MCP client preset registry (--client opencode|cline|roo|amp|goose|zed), non-clobbering plugin/rule targets with DOC-10 staleness tracking, informational cloud hints (openhands-cloud, factory-cloud, jules-cloud), zero-network observability/CI bug intake (sentry, datadog, ci-log) with stack-trace secret scrubbing and eos snapshot pinning, privacy-filtered MCP resources (eos://decisions, eos://proof-packets, eos://active-scope) backed by Lean 4 McpResourcePrivacyMatrix (0 sorry, 0 axiom), AST/anti-spoof ratchets, chaos fuzzing, integration/code-graph recipes, and 8-language docs sync (designed from deferred IDE-19 for a post-EPIC_020_GRD release)."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# Universal Coding-Agent Ecosystem Expansion — Charter

## Goal and north star

Make **EOS (Epic Operating System)** the universal, zero-dependency coordination, bug-intake, and execution-memory layer across every major open-source and cloud coding-agent ecosystem:
1. **Wave 1 High-Momentum Ecosystems (`OpenCode`, `OpenHands`, `Cline/Roo`):** Declarative `--client` MCP presets, non-clobbering plugin/rule targets (`<!-- eos:start --> ... <!-- eos:end -->` & `.roo/rules/eos.md`), `openhands-cloud` container hints, and `DOC-10` plugin staleness tracking.
2. **Zero-Network Production Observability & CI Failure Intake (`sentry`, `datadog`, `ci-log`):** Offline parsers in `modules/trackers/` with aggressive stack-trace/header/DSN secret scrubbing, `<untrusted_external>` fencing, scrubbed `eos snapshot` pinning, and auto-populated reproduction test acceptance criteria on `BUG-*` cards.
3. **Privacy-Filtered Read-Only MCP Resources & Code-Graph Interop (`eos://decisions`, `eos://proof-packets`, `eos://active-scope`):** Standard `resources/read` endpoints gated by `evaluate_mcp_resource_gate()` (`McpResourcePrivacyMatrix.lean`, `0 sorry`, `0 axiom`) so `Repomix`, `DeepWiki`, `Agent Beacon`, and `LangGraph` consume EOS decisions and active scopes without leaking `private: true` streams.
4. **Wave 2 Long-Tail Ecosystems & Transcript Parity (`Factory`, `Jules`, `Amp`, `Goose`, `Zed`):** Declarative JSON/YAML client presets, `factory-cloud` / `jules-cloud` hints, and `detect_transcript_retry_loop()` compatibility across OpenCode, OpenHands, Cline, Roo, and Goose logs.

## Scope and non-goals

- **In scope:** `S1-01` (declarative `MCP_CLIENT_SPECS`, Wave 1 presets, `evaluate_mcp_resource_gate()`, `eos://decisions`, `eos://proof-packets`, `eos://active-scope` + `eos://overview` privacy alignment), `S1-02` (`install_plugin.py` targets `opencode|cline|roo`, reversible markers, `CLIENT_DETECTION_SPECS`, `openhands-cloud`/`factory-cloud`/`jules-cloud` hints, `eos_trust`/`eos_rules_lint`/`DOC-10` coverage), `S1-03` (`modules/trackers/observability.py` `sentry`/`datadog`/`ci-log` zero-network parsers, header/DSN secret scrubbing, scrubbed `eos snapshot` pinning, auto-repro `BUG-*` cards), `S2-01` (Wave 2 presets `amp|goose|zed` + transcript retry-loop parser parity), `S2-02` (Lean 4 `McpResourcePrivacyMatrix.lean`, cloud anti-spoofing & secret-scrubbing AST ratchets, seeded chaos fuzzing), `S3-01` (integration & code-graph recipes, 1-command CI bug-intake workflow, Assistant Knowledge, canonical docs), and `S3-02` (8-language `docs/i18n/` sync, full verification suite, cold `@verifier`, `docs/VERIFICATION.md`).
- **Not in scope:** Network HTTP/OAuth clients inside `framework/` or `modules/trackers/`, auto-mutating user global IDE config files (`settings.json`, `config.yaml`, `opencode.json`), adding new `KNOWN_MODULES` entries, hosting remote SaaS webhook endpoints (`IDE-08`, remains deferred), or bundling into `EPIC_020_GRD` (`v1.3.2`; ships on a subsequent release track TBD).
- **Interface with other epics:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-19.md` (`IDE-19` remains `status: deferred` until Project Owner runs `epic.py promote`); coordinates seams with `EPIC_020_GRD` (privacy/secret/anti-spoofing), `EPIC_021_PRF` (`eos://proof-packets` & `BUG-*` proof readiness), `EPIC_022_ONB` (`CLIENT_DETECTION_SPECS` & marker helpers), `EPIC_023_TOP` (`session_tool` labels & transcript stalls), `EPIC_024_WKT` (`worktree`/`branch` in `eos://active-scope`), and `EPIC_026_AUT` (multi-harness dispatch & monitoring).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, `docs/DOCS_STYLE_GUIDE.md`, zero-dependency Python 3.10+ stdlib + `PyYAML` core), `025_000_ECO_MASTER_ORCHESTRATION.md`, and `025_001_ECO_CRUCIBLE_AND_SPEC.md`. Preserve zero network imports inside `modules/trackers/` and `framework/`; keep cloud env hints strictly informational inside kernel-verified sandboxes; claim cards with `epic.py claim` before editing and verify with `epic.py verify`.

## Specs

- `025_000_ECO_MASTER_ORCHESTRATION.md` — Master orchestration, 5-pillar synthesis, wave plan, cross-epic seams, and open Project Owner decisions.
- `025_001_ECO_CRUCIBLE_AND_SPEC.md` — 4-lens Crucible, hidden-landmine & red-team analysis, exact schemas, and 5-pillar technical specification.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
