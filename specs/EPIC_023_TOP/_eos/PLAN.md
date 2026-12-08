# Plan — EPIC_023_TOP (`eos top` Live Terminal Control Room & Empirical Multi-Agent FinOps Leaderboard)

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage `S1` (Empirical FinOps Ledger, Opt-In Session Parsers/Pricing & `eos top` Control Room — Wave 1, 3 parallel workers):**
  - `S1-01` — Empirical FinOps ledger schema, durable `.eos-local/finops_rollup.json` archive, Verified-Done vs. Rework vs. Unattributed attribution, `evaluate_finops_attribution_gate()`, and leaderboard engine (`framework/eos_finops.py`, `framework/eos_device.py`, `tests/test_finops_ledger.py`).
  - `S1-02` — User-configurable pricing overrides with explicit `DEFAULT_PRICING_FALLBACK` warning, opt-in read-only local session-log parsers (`claude`, `codex`, `opencode`, `antigravity`, `devin`), `epic.py usage record/ingest/leaderboard` CLI, and `DOC-13` check (`framework/eos_finops_parsers.py`, `framework/eos_doctor.py`, `tests/test_finops_parsers.py`).
  - `S1-03` — Pure-stdlib `curses` + VT100 ANSI + `--once --json` Terminal Control Room (`framework/eos_top.py`), `stat()`-gated refresh, `SIGWINCH` resize & ANSI sanitization, `evaluate_top_action_gate()`, safe `p`/`r`/`d`/`m`/`l`/`q` controls (`eos_diff.py` & `eos_board.py`), and MCP `eos_finops_leaderboard` (`framework/eos_mcp.py`, `tests/test_eos_top.py`).
  - **Gate `G1`:** `S1-01`, `S1-02`, and `S1-03` merged, CLI/MCP wiring unified in `framework/epic.py`, and all Wave 1 unit tests + `scripts/check_eos_invariants.py` green.

- **Stage `S2` (Dashboard FinOps UI + 14-Lang i18n, Formal Proofs & AST/Chaos Ratchets — Wave 2, 2 parallel workers):**
  - `S2-01` — Dashboard FinOps Leaderboard view + local-only `GET /api/finops/leaderboard`, `$0` EOS Chat Assistant intents (`framework/eos_control.py`), full 14-language + RTL UI localization across `framework/site_assets/i18n/*.json`, and live headless Chrome `1440x900 @2x` visual QA (`tests/test_dashboard_finops.py`).
  - `S2-02` — Export `evaluate_top_action_gate()` (`TopControlGateMatrix.lean`) and `evaluate_finops_attribution_gate()` (`FinopsAttributionGateMatrix.lean`) to Lean 4 (`0 sorry`, `0 axiom`, `lake --dir formal/lean build` green), extend `scripts/check_eos_invariants.py` with `.eos-local/` leak + ANSI-sanitization + HTTP-gate ratchets, and add seeded chaos fuzz suite (`tests/test_top_finops_chaos.py`).
  - **Gate `G2`:** `S2-01` and `S2-02` merged, `lake --dir formal/lean build`, `scripts/check_eos_invariants.py`, `tests/test_i18n_v110.py`, and chaos fuzz tests green.

- **Stage `S3` (Handbooks, Viral Benchmark Guides, 8-Language `docs/i18n/` Sync & Cold Verification — Wave 3, sequential):**
  - `S3-01` — Update `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md` (tmux/Ghostty/iTerm2 side-pane + pricing override + `--share-card` guides), `docs/FAQ.md`, and verify PyPI `eos` entrypoint + `scripts/install*.py` manifest packaging.
  - `S3-02` — Sync all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` SHA-256 checksums, run cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), run full verification suite (`pytest`, `check_eos_invariants.py`, `export_eos_tables_to_lean.py --check`, `lake build`, `run_tlc.py`, `check-rules --strict`, `stale --strict`, `doctor --strict`, `examples/EPIC_001_DEM`), record results in `docs/VERIFICATION.md`, and checkpoint `EPIC_023_TOP`.
  - **Gate `G3`:** Full verification suite green, cold `@verifier` PASS, `docs/VERIFICATION.md` updated, and `EPIC_023_TOP` ready for Project Owner release-track decision.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 FinOps ledger/rollup, opt-in session parsers & pricing overrides, `eos top` stdlib TUI + safe controls, and MCP tool verified | S1-01, S1-02, S1-03 |
| G2 | Wave 2 Dashboard FinOps Leaderboard (14-lang i18n + RTL), 2 new Lean 4 zero-sorry modules, AST/ANSI/privacy ratchets, and chaos fuzzing green | S2-01, S2-02 |
| G3 | Canonical + 8-language docs synced, packaging verified, cold `@verifier` PASS, and full verification suite green | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
