# Plan — EPIC_026_AUT (Opt-In `EOS Autopilot` & Mechanical Cross-Model `Writer != Auditor`)

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage `S1` (Core `Writer != Auditor` Gate, Opt-In `modules/autopilot/` Dispatcher & Integration — Wave 1A/1B):**
  - `S1-01` — Part A Core Mechanical Cross-Model `Writer != Auditor` Gate (`normalize_model_family`, `evaluate_cross_model_audit_gate()`, `skeptic.require_different_model_family` + Master Policy lock-in, `claim`/`release`/`orchestrator skeptic` & MCP attribution in `framework/`, `tests/test_cross_model_audit_gate.py`).
  - `S1-02` — Part B Opt-In `modules/autopilot/` Dispatcher Engine (`evaluate_autopilot_dispatch_gate()`, declarative `.eos-local/autopilot.yaml` runners, POSIX process-group watchdog, `429` anti-abuse cooldown, budget/`retry_loop_threshold`/`board pause` kill, `eos rewind` hook, synthetic multi-runner simulation `tests/test_autopilot_dispatch.py`).
  - `S1-03` — Module Registry, Installer Packaging, Base 14-Lang `modules.autopilot` Label & `eos doctor` Check (`KNOWN_MODULES`, `scripts/install.py`, `scripts/install_global.py`, `framework/eos_doctor.py`, `tests/test_security_seams.py`, `tests/test_autopilot_cli_doctor.py`).
  - **Gate `G1`:** `S1-01`, `S1-02`, and `S1-03` merged, verified via `epic.py verify`, and passing `scripts/check_eos_invariants.py`.
- **Stage `S2` (Formal Lean 4 + TLA+ Proofs, AST Ratchets, Chaos Fuzzing & 14-Language Dashboard UI — Wave 2, 2 parallel workers):**
  - `S2-01` — Export `evaluate_cross_model_audit_gate()` (128 states) and `evaluate_autopilot_dispatch_gate()` (64 states) to zero-`sorry` Lean 4 modules (`CrossModelAuditGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`), add `formal/tla/EOSAutopilotDispatch.tla` (`_Fixed.cfg` + `_Buggy.cfg`), extend `scripts/check_eos_invariants.py` with autopilot safety ratchets, and add seeded chaos fuzzing (`tests/test_autopilot_chaos_fuzz.py`).
  - `S2-02` — Dashboard Cross-Model Audit (`Writer != Auditor`) card badge & read-only `Autopilot` module panel (`framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/`) 100% localized across all 14 locales in `framework/site_assets/i18n/locales.json` + RTL safety (`ar`, `he`) (`tests/test_dashboard_autopilot.py`).
  - **Gate `G2`:** `S2-01` and `S2-02` merged, `lake --dir formal/lean build` + `scripts/run_tlc.py` + `scripts/check_eos_invariants.py` + `tests/test_i18n_v110.py` + chaos fuzz tests green.
- **Stage `S3` (Canonical Docs -> 8-Language `docs/i18n/` Sync, Cold `@verifier` & Release Readiness — Wave 3):**
  - `S3-01` — Update `modules/README.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, handbooks, `examples/integrations/autopilot-factory.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `SECURITY.md`, and `tests/test_readme_and_quickstart.py`.
  - `S3-02` — Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files to exact canonical SHA-256 parity, live Chrome `@2x` visual QA (incl. RTL), cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), full verification suite, and record results in `docs/VERIFICATION.md` for Project Owner's chosen post-`EPIC_020_GRD` release track.
  - **Gate `G3`:** Full local verification suite green, Chrome visual QA verified, cold `@verifier` PASS, and release readiness documented in `docs/VERIFICATION.md`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 Part A `Writer != Auditor` core gate, Part B `modules/autopilot/` dispatcher/watchdog, and installer/Doctor registration verified | S1-01, S1-02, S1-03 |
| G2 | Wave 2 Lean 4 zero-sorry matrices, TLA+ `EOSAutopilotDispatch` Fixed+Buggy checks, AST ratchets, chaos fuzzing, and 14-language Dashboard UI green | S2-01, S2-02 |
| G3 | Canonical + 8-language docs synced, Chrome `@2x` QA & cold `@verifier` PASS, full suite green, ready for target release | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
| | | |
