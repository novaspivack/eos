# EOS `v1.9.0` (`EPIC_030_V19`) — Plan

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file.

## Stages

- **S1 (Wave 1 — Core Foundations, Formal Proofs & Templates):** Pure-stdlib SSRF-guarded remote transport + rate fuse (`S1-01`), 8 Lean 4 `decide` gate matrices (`41 -> 49`) + 2 TLA+ models (`7 -> 9`, `18` configs) (`S1-02`), lock-free multi-repo cross-link resolver (`S1-03`), coalescing UTC 5-field cron evaluator (`S1-04`), single-source `CORE_STAGES`/`V19_CARD_OPTIONAL_KEYS`/preserved manifests/execution-hash hardening (`S1-05`), and 9 department templates + Default EOS AI Constitution `Layer 0.5` (`S1-06`).
- **S2 (Wave 2A/2B/2C — Governance, GraphRAG, Bridges, Intake, Autopilot v2, Reflex & Core CLI):** Unified Governance/Decision-Ledger/Rollback engine (`S2-01a`), `O(N)` Large-Graph GraphRAG (`S2-01c`), offline-deterministic `github_bridge` (`S2-02`), Git-native Knowledge Factory (`S2-05`); Two-Tier Firewall + Git-base Proof guards (`S2-01b`), hardened Autopilot v2 (`S2-03`), partitioned Watch-and-Act Reflexes (`S2-06`); core `epic.py` `DEC-*` blocking + 6-step Causal Rollback Saga + Worktree/Rewind/Board/Hook/Streams/Doctor `DOC-18`/`DOC-19` (`S2-04`).
- **S3 (Wave 3 — MCP, Zero-Tax RTL Dashboard, AST/Chaos/E2E, Docs/Plugins & Release Gate):** MCP `43 -> 52` + `human_only_escape` locks (`S3-01`), Zero-Tax 14-language RTL Dashboard + Flight Recorder + 3-Choice Policy Studio + `[Disagree & Roll Back]` Preview Modal (`S3-02`), 8 `check_v190_*` AST ratchets + lock-ordering + Chaos Fuzz + Zero-Tax/Stranger E2E (`S3-03`), `v1.9.0` manifests + `/eos-govern` across 4 plugin mirrors + `release.yml` fix + Handbooks `#38–#40` + Knowledge/Docs/14 `docs/i18n/` + Count-Locks (`S3-04`), and Cold Cross-Model `@verifier` (`0 P0/0 P1/0 P2 PASS` on final `HEAD`) + Gate 3 Live Chrome `@2x` Visual QA Deck + Gate 5 Full Suite + Gate 6 Multi-Channel Release (`S3-05`).

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1** | Wave 1 core modules, 49 Lean 4 modules (`0 sorry`), 9 TLA+ models (`18` configs), single-source config/trust manifests, and 9 templates + Default EOS AI Constitution pass targeted tests cleanly. | `S1-01`, `S1-02`, `S1-03`, `S1-04`, `S1-05`, `S1-06` |
| **G2A** | Wave 2A unified Governance/Decision-Ledger/Rollback engine, `O(N)` GraphRAG, offline `github_bridge`, and Knowledge Factory pass targeted tests cleanly. | `S2-01a`, `S2-01c`, `S2-02`, `S2-05` |
| **G2B** | Wave 2B Two-Tier Firewall + Git-base Proof guards, hardened Autopilot v2, and partitioned Watch-and-Act Reflexes pass targeted tests cleanly. | `S2-01b`, `S2-03`, `S2-06` |
| **G2C** | Wave 2C core `epic.py` `DEC-*` blocking, 6-step Causal Rollback Saga, CLI subcommands, Worktree/Rewind/Board/Hook/Streams, and Doctor `DOC-18`/`DOC-19` pass targeted tests cleanly. | `S2-04` |
| **G3** | MCP (`43 -> 52`), Zero-Tax 14-language RTL Dashboard, 8 AST ratchets + Chaos Fuzz + Zero-Tax/Stranger E2E, `/eos-govern` across 4 mirrors + Handbooks `#38–#40` + 14 `docs/i18n/` sync, Cold `@verifier` (`0 P0/0 P1/0 P2 PASS` on final `HEAD`), Gate 3 Visual QA Deck, Gate 5 Full Suite, and Gate 6 `v1.9.0` Release all pass green. | `S3-01`, `S3-02`, `S3-03`, `S3-04`, `S3-05` |

## Fixed times (the only times in this plan)

| Item | Time | Rule |
|---|---|---|
