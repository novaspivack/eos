# EOS `v1.8.0` (`EPIC_029_V18`) — Plan

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file.

## Stages

- **S1 (Wave 1 — Core Engines & Methodology Packs):** Pure-stdlib intake core & Dual Email Bridge (`S1-01`), Doctor `DOC-18` stale lockfiles (`S1-02`), PR Proof Merge Confidence & public freshness helper (`S1-04`), declarative `eos_factory.yaml` compiler (`S1-05`), and full-lifecycle YAML templates, loop blueprints, `/eos-design` 13th slash command, CI/automation recipes & Google Workspace Gemini guide (`S1-06`).
- **S2 (Wave 2 — Subsystem, MCP, Dashboard & Release Playbook Integration):** `#1 Inbox` stream + Push-on-Intake + `$0` `--watch-inbox` fallback + Reflex/Autopilot quarantine (`S2-01`), Config/MCP `inbox_only`/`gemini-cli`/`xray`/Trust/Installers (`S2-02`), Generalized Consumer Release Playbook & Formal QA (`S2-04`), and Dashboard 1-Click Triage UI + `Attention` topbar rename + 14-language RTL `i18n` (`S2-03`).
- **S3 (Wave 3 — Unified CLI, Formal Verification, Docs/i18n Sync & Gate 6 Release):** Unified `epic.py` CLI wiring (`S3-01`), 5 new Lean 4 `decide` modules (`36 -> 41`) + 20-state `McpProfileMatrix` + `EOSStaleLockRace.tla` (`6 -> 7`) + 5 AST ratchets + seeded chaos fuzzing (`S3-02`), 13-manifest bump + 4 new handbooks (`33 -> 37`) + Assistant Knowledge + 14 `docs/i18n/` sync (`S3-03`), and Cold Cross-Model `@verifier` (`0 P0/P1/P2 PASS`) + Live Chrome Visual QA Deck + Gate 5 & Gate 6 `v1.8.0` release (`S3-04`).

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1** | Wave 1 core modules, templates, blueprints, `/eos-design`, and recipes pass targeted unit tests with strictly disjoint ownership. | `S1-01`, `S1-02`, `S1-04`, `S1-05`, `S1-06` |
| **G2** | Wave 2 subsystem wiring (Streams, Board, Reflex, Autopilot, Config, MCP `inbox_only`, `gemini-cli`, Releases, Dashboard 14-locale RTL) and unified CLI pass all integration tests. | `S2-01`, `S2-02`, `S2-04`, `S2-03`, `S3-01` |
| **G3** | Formal proofs (`41` Lean 4 modules / `0 sorry`, `7` TLA+ models / `14` configs), AST ratchets, chaos fuzzing, 14 `docs/i18n/` parity, Cold `@verifier` (`0 P0/P1/P2 PASS` on final `HEAD`), Live Chrome Visual QA, Gate 5 full suite, and Gate 6 multi-channel `v1.8.0` release all pass green. | `S3-02`, `S3-03`, `S3-04` |

## Fixed times (the only times in this plan)

| Item | Time | Rule |
|---|---|---|
