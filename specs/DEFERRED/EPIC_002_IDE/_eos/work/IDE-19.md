---
id: IDE-19
title: "Universal Coding-Agent Ecosystem Expansion (OpenCode, OpenHands, Cline/Roo, Factory, Jules, Amp, Goose, Zed, Sentry/CI Bug Intake & Code-Graph Bridges)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_025_ECO/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, viral, ecosystem, plugins, mcp, opencode, openhands, cline, factory, jules, sentry, integrations]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-19 — Universal Coding-Agent Ecosystem Expansion Pack

## Scope

Expand EOS's zero-dependency plugin, MCP preset, container detection, and zero-network intake surface to cover every major open-source and cloud coding-agent ecosystem:

1. **High-Momentum Open-Source Terminal & Editor Agents:**
   - **OpenCode:** Native plugin/skill bundle, `eos mcp config --client opencode`, rule wiring, and transcript retry-loop parser compatibility.
   - **Cline & Roo Code:** `.clinerules` / `.roo/rules` non-clobbering installer target (`scripts/install_plugin.py --target cline`) + `eos mcp config --client cline`.
   - **Sourcegraph Amp, Block Goose & Zed:** Native `eos mcp config --client amp|goose|zed` presets and concise setup snippets.
2. **Autonomous Cloud Coding Agents (Universal Cloud Control Plane):**
   - **OpenHands (formerly OpenDevin):** `openhands-cloud` container hint in `framework/eos_sandbox.py`, MCP/CLI wiring, and an open-source multi-agent workflow recipe pairing EOS + OpenHands.
   - **Factory (Droids) & Google Jules:** Cloud container hints (`factory-cloud`, `jules-cloud`) and thin bidirectional card-dispatch recipes under `examples/integrations/`.
3. **Production Observability & CI Failure → Quarantined `BUG-*` Card Intake:**
   - Extend `modules/trackers/` (`epic.py sync --provider sentry | datadog | ci-log`) with zero-network JSON/log intake adapters that turn production error payloads or failing GitHub Actions logs into quarantined, `<untrusted_external>`-fenced `BUG-*` cards with pinned `eos snapshot` stack-trace artifacts and an auto-populated reproduction test acceptance criterion.
4. **Code-Graph & Cross-Harness Memory Interop (`Repomix`, `DeepWiki`, `Agent Beacon`, `LangGraph`):**
   - Expose clean read-only MCP resources (`eos://decisions`, `eos://proof-packets`, `eos://active-scope`) and document lightweight `eos snapshot` bridges so codebase-indexers and cross-harness memory tools consume EOS's append-only decisions and active scopes as ground truth.

## Acceptance

- Every new `--client` preset in `framework/eos_mcp.py` and cloud hint in `framework/eos_sandbox.py` has full unit test coverage and preserves strict anti-spoofing and least-privilege profile invariants.
- Zero network imports or third-party credentials added to EOS core or `modules/trackers/` (enforced by `scripts/check_eos_invariants.py`).
- All new integration recipes under `examples/integrations/` pass link, anchor, and CLI verification in `tests/test_readme_and_quickstart.py`.

## Key facts

- Builds on EOS's existing 6-ecosystem plugin reach (Antigravity, Claude Code, Cursor/Grok Build, Codex, Nous Hermes, Official MCP Registry) and `IDE-14` (Cognition Devin).
- Broad cross-ecosystem coverage maximizes organic developer adoption and cements EOS as a neutral, vendor-agnostic standard across local and cloud agents.

## History

- 2026-12-08 17:30 ET — created (deferred) during post-`v1.3.1` viral adoption & ecosystem expansion planning.
- 2026-12-08 19:43 ET — status deferred → moved. Promoted into EPIC_025_ECO/S1-01 (EOS v1.4.0 Viral Growth Pack Wave 1, 100% AGPL-3.0; Wave 2 CLI presets deferred to thin examples/integrations/ recipes).

## Remaining

- Prioritize Wave 1 (`OpenCode`, `OpenHands`, `Cline/Roo`, `Sentry/CI` intake) vs. Wave 2 (`Factory`, `Jules`, `Amp`, `Goose`, `Zed`) when scoping `EPIC_021_*`.
