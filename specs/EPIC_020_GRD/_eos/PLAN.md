# Plan — EPIC_020_GRD (EOS v1.4.0)

## Stages & Gates

- **Stage `S1` (Core Backends, CLI, MCP, Backlog Hygiene & Devin Integration — Wave 1, 4 parallel workers):**
  - `S1-01` — Strictly Private Local-Only Stream & Card Leak-Prevention Guardrails (`framework/eos_privacy.py`, `evaluate_card_privacy_gate()`, write-time enforcement, `epic.py check-privacy --strict`, `epic.py privacy install-hook`, `eos_doctor.py` privacy check + tests; promoted from `IDE-12`).
  - `S1-02` — Reclaimed Card Dirty Worktree Diff Viewer Engine, CLI & MCP (`framework/eos_diff.py`, `evaluate_dirty_diff_gate()`, bounded secret-redacted git diff reader, gitignored `.eos-local/reclaim-diffs/` snapshot, `epic.py diff` / `reclaim --diff`, MCP `eos_get_card_dirty_diff` with `<untrusted_diff>` fencing + tests; promoted from `IDE-13`).
  - `S1-03` — First-Class Cognition Devin Integration (`framework/eos_sandbox.py` `devin-cloud` hint, `framework/eos_mcp.py` `--client devin` preset, `examples/integrations/devin-eos-integration.md` Playbook/Hooks/Bidirectional dispatch & cross-agent zero-collision demo + tests; promoted from `IDE-14`).
  - `S1-04` — Atomic Card Promotion (`epic.py promote`, `promoted_from:` backlink, MCP `eos_promote_card`) & Cross-Epic Backlog Reconciliation Gate (`framework/eos_backlog.py`, `evaluate_backlog_promotion_gate()`, `stale --strict` / `validate --strict` / `doctor` unclosed-backlog & `WATCHLIST.md` drift checks + tests).
  - **Gate `G1`:** `S1-01`, `S1-02`, `S1-03`, and `S1-04` merged, verified via `epic.py verify`, and passing `scripts/check_eos_invariants.py`.
- **Stage `S2` (Dashboard UI + 14-Lang i18n, Formal Proofs & AST/Chaos Ratchets — Wave 2, 2 parallel workers):**
  - `S2-01` — Dashboard UI Privacy Controls (Private vs. Tracked badges + safe physical Move-to-Private) & Collapsible Dirty Worktree Diff Drawer (`GET /api/card/dirty-diff`, local-only, never static-exported, 100% localized across all locales in `framework/site_assets/i18n/locales.json` + RTL safety + tests).
  - `S2-02` — Formal Verification & Ratchets: export `evaluate_card_privacy_gate`, `evaluate_dirty_diff_gate`, and `evaluate_backlog_promotion_gate` into 3 new zero-`sorry` Lean 4 modules (`CardPrivacyGateMatrix.lean`, `DirtyDiffGateMatrix.lean`, `BacklogPromotionGateMatrix.lean`, 17 modules total, `lake --dir formal/lean build` green), extend `scripts/check_eos_invariants.py` AST/secret-hygiene ratchets, and add seeded chaos fuzz suite (`tests/test_v140_chaos_fuzz.py`).
  - **Gate `G2`:** `S2-01` and `S2-02` merged, `lake --dir formal/lean build` + `scripts/check_eos_invariants.py` + `tests/test_i18n_v110.py` + chaos fuzz tests green.
- **Stage `S3` (Canonical Docs -> 8-Language `docs/i18n/` Sync -> Release — Wave 3):**
  - `S3-01` — Sync canonical `EOS v1.4.0` version (`EOS_VERSION`, `pyproject.toml`, `server.json`, `plugins/*/plugin.json`), `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, handbooks (`CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md`, `CHIEF_OF_STAFF_MCP_HANDBOOK.md`, `docs/handbooks/README.md`, `docs/FAQ.md`, `SECURITY.md`), and `framework/EOS_ASSISTANT_KNOWLEDGE.md` + local EOS Chat Assistant tests.
  - `S3-02` — Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files to exact canonical SHA-256 parity, run cold cross-model `@verifier` (`0 P0`, `0 P1`, `0 P2`), full verification suite (`pytest`, `check_eos_invariants.py`, `export_eos_tables_to_lean.py --check`, `lake build`, `run_tlc.py`, `check-rules --strict`, `stale --strict`, `doctor --strict`, `examples/EPIC_001_DEM`), record results in `docs/VERIFICATION.md`, push to `origin/main`, confirm green CI, tag `v1.4.0`, publish GitHub Release + PyPI + Official MCP Registry + Discussion `#5` (auto-pinned), and upgrade `~/.eos/trusted/` + installed IDE plugins.
  - **Gate `G3`:** Full verification suite green, all GitHub Actions CI green, `v1.4.0` live on GitHub Releases / PyPI / Official MCP Registry / Discussions, and `EPIC_020_GRD` marked `status: complete`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 core privacy guardrails, dirty diff engine/CLI/MCP, Cognition Devin integration, and atomic promotion/backlog reconciliation merged and verified | S1-01, S1-02, S1-03, S1-04 |
| G2 | Wave 2 Dashboard UI (14-lang i18n + RTL), 3 new Lean 4 zero-sorry modules, AST ratchets, and chaos fuzzing green | S2-01, S2-02 |
| G3 | Canonical + 8-language docs synced, cold `@verifier` PASS, full suite & CI green, `v1.4.0` released and workstation upgraded | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
