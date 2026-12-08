# Plan — EPIC_025_ECO (Universal Coding-Agent Ecosystem Expansion Pack)

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage `S1` (Wave 1 — Declarative MCP & Resources, Wave 1 Plugins/Sandbox/Lint, Zero-Network Sentry/CI Intake — 3 parallel workers):**
  - `S1-01` — Declarative `MCP_CLIENT_SPECS` registry, Wave 1 presets (`opencode`, `cline`, `roo`), pure `evaluate_mcp_resource_gate()`, read-only resources (`eos://decisions`, `eos://proof-packets`, `eos://active-scope`) + `eos://overview` privacy alignment (`framework/eos_mcp.py`, `tests/test_eco_mcp_presets_and_resources.py`).
  - `S1-02` — Non-clobbering Wave 1 plugin/rule targets (`opencode`, `cline`, `roo`), shared `CLIENT_DETECTION_SPECS`, cloud hints (`openhands-cloud`, `factory-cloud`, `jules-cloud`), `eos_trust`/`eos_rules_lint`/`DOC-10` coverage (`scripts/install_plugin.py`, `framework/{eos_sandbox,eos_trust,eos_rules_lint,eos_doctor}.py`, `tests/test_eco_plugins_and_sandbox.py`).
  - `S1-03` — Zero-network observability & CI failure intake (`sentry`, `datadog`, `ci-log`) with header/DSN/cookie/stack-var secret scrubbing, scrubbed `eos snapshot` pinning, and auto-repro `BUG-*` cards (`modules/trackers/{observability.py,bridge.py,__init__.py,TRACKERS_RULES.md}`, `tests/test_eco_observability_intake.py`).
  - **Gate `G1`:** `S1-01`, `S1-02`, and `S1-03` merged, verified via `epic.py verify`, and passing `scripts/check_eos_invariants.py`.
- **Stage `S2` (Wave 2 — Wave 2 Clients + Transcript Parity, Lean 4 Matrix & AST/Chaos Ratchets — 2 parallel workers):**
  - `S2-01` — Wave 2 presets (`amp`, `goose` YAML/JSON, `zed` `context_servers`), `detect_transcript_retry_loop()` compatibility & fixtures (`opencode`, `openhands`, `cline`, `roo`, `goose`), and Wave 2 plugin/snippet hints (`framework/eos_mcp.py`, `framework/epic.py`, `scripts/install_plugin.py`, `tests/test_eco_wave2_clients_and_transcripts.py`).
  - `S2-02` — Auto-export `evaluate_mcp_resource_gate()` to zero-`sorry` Lean 4 module (`formal/lean/EOSFormal/McpResourcePrivacyMatrix.lean`), generalize `check_cloud_anti_spoof_ratchet` + MCP resource privacy & observability scrubbing ratchets in `scripts/check_eos_invariants.py`, and add seeded chaos fuzz suite (`tests/test_eco_chaos_fuzz.py`).
  - **Gate `G2`:** `S2-01` and `S2-02` merged, `lake --dir formal/lean build` + `scripts/check_eos_invariants.py` + chaos fuzz tests green.
- **Stage `S3` (Wave 3 — Integration Recipes, Code-Graph Bridges, Docs -> 8-Language `docs/i18n/` Sync & Cold `@verifier` — Sequential):**
  - `S3-01` — Integration recipes (`OpenCode`, `OpenHands`, `Cline/Roo`, `Sentry/CI` 1-command hook, `Repomix/DeepWiki/LangGraph` code-graph bridges, Wave 2 setup), `examples/ci/eos-ci-bug-intake.yml`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `instructions/`, `docs/`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, and `tests/test_readme_and_quickstart.py`.
  - `S3-02` — Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files to exact canonical SHA-256 parity, run full test/formal/rules/stale/validate suite, execute cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), and record results in `docs/VERIFICATION.md` for Project Owner's chosen post-`EPIC_020_GRD` release track.
  - **Gate `G3`:** Full local verification suite green, cold `@verifier` PASS, and release readiness documented in `docs/VERIFICATION.md`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 declarative MCP/resources, non-clobbering plugins/sandbox/lint/DOC-10, and zero-network Sentry/Datadog/CI intake verified | S1-01, S1-02, S1-03 |
| G2 | Wave 2 Amp/Goose/Zed presets + transcript parity, Lean 4 zero-sorry `McpResourcePrivacyMatrix`, AST/anti-spoof ratchets, and chaos fuzzing green | S2-01, S2-02 |
| G3 | Integration & code-graph recipes, canonical + 8-language docs synced, cold `@verifier` PASS, full suite green, ready for target release | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
| | | |
