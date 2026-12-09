# Plan — EPIC_028_V17 (EOS `v1.7.0` Autopilot Safety Kernel, Reflex Tree, Admitted Skills, Native ACP, `modules/autopilot` & `<= 5s` Kill-Switch)

Stages, gates and fixed times only. Work items are cards in `work/`.

## Stages

- **Stage `S1` (Wave 1A Core Engines + Wave 1B Opt-In Autopilot & Kill-Switch, 6 Disjoint Cards):**
  - `S1-01` — Layer-1 Immutable Autopilot Safety Kernel, Budget Pacing, Results Ledger, Startup Context & Out-of-Process SPI (`framework/eos_autopilot_kernel.py`, `tests/test_autopilot_kernel_v170.py`).
  - `S1-02` — Zero-Token Local Reactive Reflex Tree (`framework/eos_reflex.py`, `tests/test_reflex_v170.py`).
  - `S1-03` — Native EOS ACP Adapter (`framework/eos_acp.py`, `tests/test_acp_v170.py`).
  - `S1-04` — Admitted Skill & Rule Library (`framework/eos_skills.py`, `tests/test_admitted_skills_v170.py`).
  - `S1-05` — Opt-In `modules/autopilot/` Local Dispatcher (`basic`/`engineer`, isolated worktrees, `5s` watchdog, rewind hook) (`modules/autopilot/`, `tests/test_autopilot_dispatch_v170.py`).
  - `S1-06` — Agent Registry (`presence.json`), `<= 5s` Global Kill-Switch & Budget-Band Hooks (`framework/eos_board.py`, `framework/eos_device.py`, `tests/test_registry_killswitch_v170.py`).
  - **Gate `G1`:** All 6 Wave 1 cards verified via `epic.py verify` and merged cleanly.
- **Stage `S2` (Wave 2 CLI/Config/Trust, MCP/Doctor/Sim-Lab & 14-Language RTL Dashboard UI, 3 Disjoint Cards):**
  - `S2-01` — CLI (`acp serve`, `reflex`, `skills`, `kill-switch`), `KNOWN_MODULES += "autopilot"`, `eos_trust` & Installer Manifests (`framework/{epic,eos_config,eos_trust}.py`, `scripts/{install,install_global}.py`, `tests/test_v170_cli_config_trust.py`, `tests/test_security_seams.py`).
  - `S2-02` — MCP Autopilot/Kill-Switch/Reflex Tools + `DOC-17` + `$0` Sim-Lab Autopilot Cycle (`framework/{eos_mcp,eos_doctor,eos_sim}.py`, `tests/test_eos_mcp.py`, `tests/test_v170_mcp_doctor_sim.py`).
  - `S2-03` — Dashboard Autopilot Panel, Budget Pacing Gauge, Agent Registry + 1-Click Kill-Switch, Reflex/Skills View, `$0` Assistant & 14-Language RTL `i18n` incl. `modules.autopilot` (`framework/{eos_control,eos_site}.py`, `framework/site_assets/`, `tests/test_dashboard_v170.py`).
  - **Gate `G2`:** All 3 Wave 2 cards verified via `epic.py verify`, `test_i18n_v110.py`, `test_eos_mcp.py`, and `epic.py sim-lab --json` green.
- **Stage `S3` (Wave 3 Formal Proofs + TLA+ + Ratchets -> Docs/14 `docs/i18n/` -> Cold `@verifier`, Live Visual QA & Release, 3 Sequential Cards):**
  - `S3-01` — 5 Lean 4 `decide` Matrices (`31 -> 36`), `EOSAutopilotKillSwitch.tla` (`Fixed`+`Buggy`), AST/Static-Export/Lock Ratchets & Seeded Chaos Fuzzing (`scripts/{export_eos_tables_to_lean,check_eos_invariants,run_tlc}.py`, `formal/lean/`, `formal/tla/`, `tests/test_v170_formal_and_chaos.py`).
  - `S3-02` — `v1.7.0` Manifests (13 files), 33rd Handbook (`AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md`), `EOS_ASSISTANT_KNOWLEDGE.md`, Canonical Docs, 14 `docs/i18n/`, `specs/EOS_HOME.md` & Count-Lock Tests.
  - `S3-03` — Cold Cross-Model `@verifier` (`0 P0/P1/P2`), Live Chrome Visual QA Deck, `$0` Sim-Lab + Stranger E2E, Gate 5 Full Suite & Gate 6 Release (`v1.7.0`) (`docs/VERIFICATION.md`).
  - **Gate `G3`:** `docs/RELEASE_PLAYBOOK.md` Gates 0–6 complete (`0 P0/P1/P2` cold `@verifier`, `36` Lean 4 modules, `12/12` TLC, Live Visual QA deck, `5/5` green CI, immutable `v1.7.0` tag, Release + PyPI + MCP Registry + Discussion `#5`, local `~/.eos` upgraded & `doctor --strict` green).

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 core kernel, reflex, ACP, skills, `modules/autopilot/` & kill-switch merged and verified | S1-01, S1-02, S1-03, S1-04, S1-05, S1-06 |
| G2 | Wave 2 CLI/config/trust, MCP/DOC-17/Sim-Lab, and 14-language RTL Dashboard UI merged and verified | S2-01, S2-02, S2-03 |
| G3 | 36 Lean 4 modules, 6 TLA+ models (`12/12`), docs/14 `docs/i18n/`, cold `@verifier` PASS, Live Visual QA, Gate 5–6 `v1.7.0` live | S3-01, S3-02, S3-03 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
| | | |
