# Plan — EPIC_027_V16 (EOS `v1.6.0` Memory, Triggers, Bake-Offs, Portfolio/FinOps v2, Wave-2 Ecosystem & `$0` Sim-Lab)

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage `S1` (Wave 1 — Pure-Stdlib Core Engines & CI Security Hygiene, 5 Disjoint Cards):**
  - `S1-01` — Hybrid Anchor-and-Bridge Recall Engine (`framework/eos_recall.py`, `tests/test_eos_recall_v160.py`).
  - `S1-02` — Local Mechanical `wake_on:` Trigger Engine (`framework/eos_triggers.py`, `tests/test_wake_on_triggers_v160.py`).
  - `S1-03` — FinOps Parsers v2: Antigravity OTLP JSONL + Loopback Receiver, OpenCode RO-SQLite, Devin ACU (`framework/eos_finops.py`, `framework/eos_finops_parsers.py`, `tests/test_finops_otlp_v160.py`).
  - `S1-04` — Role-Stack `eos bakeoff` (`compare` + `run`), `1200x630` SVG Scorecard & `forked_from` Worktree Lineage (`framework/eos_bakeoff.py`, `framework/eos_worktree.py`, `tests/test_eos_bakeoff_v160.py`).
  - `S1-05` — Deferred `v1.5.2` CI Security Hygiene (40-Char SHA Pinning + `sha256sum` Checksums) & Dev-Only `pytest-xdist` CI Parallelization (`requirements-dev.txt`, `.github/workflows/{ci,formal,publish-mcp,eos-pr-proof-reusable}.yml`, `actions/eos-proof-check/action.yml`, `examples/ci/`, `tests/test_ci_sha_pinning_v160.py`).
  - **Gate `G1`:** All Wave 1 cards (`S1-01`..`S1-05`) verified via `epic.py verify`, merged cleanly to primary checkout, and passing targeted tests + `scripts/check_eos_invariants.py`.
- **Stage `S2` (Wave 2 — CLI, MCP, Portfolio, Skeptic E2E, `$0` Sim-Lab, Wave-2 Clients & 14-Language Dashboard UI, 5 Disjoint Cards):**
  - `S2-01` — CLI (`recall`, `bakeoff`, `otlp-listen`, `sim-lab`, `--acus`), `wake_on:` Execution Hash, `eos brief` Cap & Skeptic Consumer-E2E Anti-Spoofing (`framework/{epic,eos_security,eos_proof,eos_orchestrator}.py`, `tests/test_skeptic_e2e_and_cli_v160.py`).
  - `S2-02` — MCP `eos_recall_related` (`20/36/38`), Wave-2 `MCP_CLIENT_SPECS`, `eos top --portfolio` & `DOC-15`/`DOC-16` (`framework/{eos_mcp,eos_top,eos_doctor}.py`, `tests/test_eos_mcp.py`, `tests/test_top_portfolio_and_doctor_v160.py`).
  - `S2-04` — Wheel-Packaged `$0` Real-Process Sim-Lab (`framework/eos_sim.py`, `scripts/eos_bench_sim.py`, `examples/sim-lab/`, `tests/test_sim_lab_v160.py`).
  - `S2-03` — Wave-2 Clients (`zed`/`goose`/`amp`), `eos_trust.py` Manifest & Trap Scanner, Installers & Integration Recipes (`framework/{eos_clients,eos_trust}.py`, `scripts/{install,install_plugin}.py`, `examples/integrations/`, `tests/test_wave2_clients_and_trust_v160.py`).
  - `S2-05` — Dashboard Multi-Repo APIs (`RUNTIME.*_api`), Recall/Wake/Bakeoff UI, `$0` Assistant & 14-Language RTL `i18n` (`framework/{eos_control,eos_site}.py`, `framework/site_assets/`, `tests/test_dashboard_v160.py`).
  - **Gate `G2`:** All Wave 2 cards (`S2-01`..`S2-05`) verified via `epic.py verify`, merged cleanly, `tests/test_i18n_v110.py` + `tests/test_eos_mcp.py` + `epic.py sim-lab` green.
- **Stage `S3` (Wave 3 — Formal Verification, Docs/14-File `docs/i18n/`, Cold `@verifier`, Live Visual QA & Release, 3 Sequential Cards):**
  - `S3-01` — 5 New Lean 4 `decide` Matrices (`26 -> 31`), Extended AST/Lock/CI Ratchets & Seeded Chaos Fuzz Suite (`scripts/{export_eos_tables_to_lean,check_eos_invariants}.py`, `formal/lean/`, `tests/test_v160_formal_and_chaos.py`).
  - `S3-02` — `v1.6.0` Manifests (13 files), 32nd Handbook (`RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md`), `EOS_ASSISTANT_KNOWLEDGE.md`, Canonical Docs, 14 `docs/i18n/` Translations, `specs/EOS_HOME.md` & Count-Lock Tests.
  - `S3-03` — Cold Cross-Model `@verifier` (`0 P0/P1/P2`), Live Chrome Visual QA (`1440x900` EN+AR/HE + `390x844` Mobile -> gitignored `internal/screenshots/` Deck), `epic.py sim-lab` `$0` Gate, Gate 3B Stranger E2E, Gate 5 Full Suite & Gate 6 Release (`v1.6.0`) (`docs/VERIFICATION.md`).
  - **Gate `G3`:** `docs/RELEASE_PLAYBOOK.md` Gates 0–6 complete (`0 P0/P1/P2` cold `@verifier`, `lake build` 31 modules, TLC 10/10, Visual QA deck, 5/5 green GitHub Actions CI, immutable `v1.6.0` tag, Release + PyPI + MCP Registry + Discussion `#5`, local `~/.eos` upgraded & `doctor --strict` green).

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 core engines (`eos_recall`, `eos_triggers`, `eos_finops*` v2, `eos_bakeoff`) and CI SHA pinning + `pytest-xdist` merged and verified | S1-01, S1-02, S1-03, S1-04, S1-05 |
| G2 | Wave 2 CLI/Skeptic, MCP/Portfolio/Doctor, `$0` Sim-Lab, Wave-2 Clients/Trust, and 14-language RTL Dashboard UI merged and verified | S2-01, S2-02, S2-03, S2-04, S2-05 |
| G3 | 31 Lean 4 modules, AST/chaos ratchets, canonical + 14-file `docs/i18n/`, cold `@verifier` PASS, Live Visual QA deck, Gate 5–6 `v1.6.0` release live | S3-01, S3-02, S3-03 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
| | | |
