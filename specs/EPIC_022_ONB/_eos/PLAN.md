# Plan — EPIC_022_ONB (10-Second Onboarding `uvx/eos init` & Shareable `eos replay` Build Movies)

## Stages & Gates

- **Stage `S1` (Core Backends, CLI Disambiguation & Doctor Checks — Wave 1):**
  - `S1-01` — Implement `framework/eos_init.py` (IDE auto-detection, `evaluate_init_target_gate()`, reversible `<!-- eos:start --> ... <!-- eos:end -->` rule wrapping, secret-redacted Repo X-Ray scanner, `--dry-run` / `--trial` / `--uninstall`, non-TTY guardrails) + `tests/test_eos_init_v150.py`.
  - `S1-02` — Implement `framework/eos_replay.py` + `framework/site_assets/replay.html` (event-timeline compiler, `evaluate_replay_export_filter()`, `check_public_secret_hygiene()`, XSS-safe zero-CDN HTML player, standalone SVG summary card `--svg-out`) + `tests/test_eos_replay_v150.py`.
  - `S1-03` — Wire `eos init` (disambiguated cleanly from legacy `init --id`) and `eos replay` in `framework/epic.py`, harden `eos_pkg/__init__.py` against ephemeral `uvx` cache path leaks, add `DOC-13` in `framework/eos_doctor.py`, align `scripts/install.py`, and add `tests/test_onb_cli_integration_v150.py`.
  - **Gate `G1`:** `S1-01`, `S1-02`, and `S1-03` verified via `epic.py verify` with zero regressions to legacy `epic.py init --id` or `install.py`.
- **Stage `S2` (Dashboard UI + 14-Lang i18n, Lean 4 Proofs & AST/Chaos Ratchets — Wave 2, 2 parallel workers):**
  - `S2-01` — Add Dashboard Replay Export modal & SVG/HTML download routes (`framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/{app.js,index.html,styles.css,i18n/*}`) localized across all 14 locales in `locales.json` with RTL safety + `tests/test_dashboard_onb_v150.py`.
  - `S2-02` — Export `evaluate_init_target_gate()` and `evaluate_replay_export_filter()` into zero-`sorry` Lean 4 modules (`InitSafetyGateMatrix.lean`, `ReplayExportFilterMatrix.lean`), extend `scripts/check_eos_invariants.py` AST/XSS/CDN ratchets for replay assets, and add `tests/test_onb_chaos_fuzz.py`.
  - **Gate `G2`:** `S2-01` and `S2-02` verified; `lake --dir formal/lean build`, `scripts/check_eos_invariants.py`, `tests/test_i18n_v110.py`, and chaos fuzz tests green.
- **Stage `S3` (Canonical + 8-Language Docs, Onboarding Playbooks & Release Gate — Wave 3):**
  - `S3-01` — Update `README.md`, `QUICKSTART.md`, `instructions/DRY_RUN_PROMPT.md`, `instructions/GET_STARTED_PROMPT.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `docs/handbooks/`, `docs/i18n/*`, and `tests/test_readme_and_quickstart.py`.
  - `S3-02` — Execute cold `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), full local verification suite, PyPI wheel `uvx` smoke test, `docs/VERIFICATION.md` update, and release-version/bundling gate (post-`EPIC_020_GRD`).
  - **Gate `G3`:** Cold `@verifier` PASS, full suite green, Project Owner release-bundling & commercial-boundary decisions resolved, and `EPIC_022_ONB` ready to ship.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 core `eos_init`, `eos_replay`, CLI disambiguation, `uvx` path safety, and `DOC-13` verified | S1-01, S1-02, S1-03 |
| G2 | Wave 2 Dashboard Replay modal (14-lang i18n + RTL), 2 new Lean 4 zero-sorry modules, AST/XSS ratchets, and chaos fuzzing green | S2-01, S2-02 |
| G3 | Canonical + 8-language docs synced, cold `@verifier` PASS, `uvx` wheel smoke test & full suite green, ready for post-`EPIC_020_GRD` release | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
