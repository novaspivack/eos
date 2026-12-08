# Plan — EPIC_024_WKT (First-Class Native Git Worktree Engine, IDE Worktree Interop & `eos rewind` Negative-Memory Time-Travel)

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage `S1` (Core Worktree & Rewind Engines -> CLI/MCP/Doctor/Config Integration — Wave 1A + 1B):**
  - `S1-01` — Pure-stdlib Native Git Worktree Engine, IDE Worktree Auto-Discovery (`porcelain` + `--git-common-dir`), Squash-Merge-Safe Verification, Safe `.eos-local/worktree_env_allowlist`, Non-Destructive `gc_worktrees()`, & `evaluate_worktree_release_gate()` (`framework/eos_worktree.py`, `tests/test_worktree_lifecycle.py`).
  - `S1-02` — Time-Travel `refs/eos/pre-claim/...` Refs, Archive-Before-Reset `.eos-local/attempts/` Persistence (`0o600`), `verify` Receipt Invalidation, `rework_rewind` FinOps Event, Secret-Safe Negative Memory Formatter, & `evaluate_rewind_gate()` (`framework/eos_rewind.py`, `tests/test_eos_rewind.py`).
  - `S1-03` — Core Integration Wiring: retire legacy `worktree_common`/`worktree_cap_check` stubs, fix `card_worktree_path()` & `_validate_worktree_arg()` sibling-worktree containment bug, route all `_eos/` writes onto primary checkout via `--git-common-dir`, wire `claim --worktree`, `worktree {list,spawn,bind,check,gc}`, `rewind`, fail-closed `release`, upgrade `DOC-08`, and add MCP worktree/rewind tools (`framework/{epic,eos_config,eos_doctor,eos_mcp,eos_orchestrator}.py`, `framework/eos_repo_config.yaml`, `tests/test_worktree_cli_mcp_doctor.py`).
  - **Gate `G1`:** `S1-01`, `S1-02`, and `S1-03` merged, verified via `epic.py verify`, and passing `scripts/check_eos_invariants.py`.
- **Stage `S2` (Formal Proofs, TLA+, AST/Safety Ratchets, Chaos Fuzzing & 14-Language Dashboard UI — Wave 2, 2 parallel workers):**
  - `S2-01` — Auto-export `evaluate_worktree_release_gate()` and `evaluate_rewind_gate()` to zero-`sorry` Lean 4 modules (`WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`), add bounded `EOSWorktreeRewind.tla` (`Fixed` + `Buggy`), extend `scripts/check_eos_invariants.py` (offline, `shell=True`, archive-before-reset, and zero secret/raw-diff leak ratchets), and add seeded chaos fuzz suite (`tests/test_worktree_rewind_chaos.py`).
  - `S2-02` — Dashboard Worktree Health & IDE-Interop panel, non-destructive `gc --dry-run` preview, and per-card Attempt & Negative Memory timeline + local writable `eos rewind` action (`framework/{eos_site,eos_control}.py`, `framework/site_assets/`) localized across all 14 locales in `framework/site_assets/i18n/locales.json` + RTL safety (`ar`, `he`) (`tests/test_dashboard_worktree_rewind.py`).
  - **Gate `G2`:** `S2-01` and `S2-02` merged, `lake --dir formal/lean build` + `scripts/run_tlc.py` + `scripts/check_eos_invariants.py` + `tests/test_i18n_v110.py` + chaos fuzz tests green.
- **Stage `S3` (Handbook, Installer Packaging, Knowledge Sync -> 8-Language `docs/i18n/`, Cold `@verifier` & Full Gate — Wave 3):**
  - `S3-01` — Author `docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md`, update `docs/handbooks/README.md`, `docs/{ARCHITECTURE,FAQ}.md`, `examples/worktrees/README.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `scripts/install*.py`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, and `tests/test_readme_and_quickstart.py`.
  - `S3-02` — Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files to exact canonical SHA-256 parity, run live Chrome `@2x` visual QA (desktop, mobile, RTL), cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), full verification suite, and record results in `docs/VERIFICATION.md` for Project Owner's chosen post-`EPIC_020_GRD` release track.
  - **Gate `G3`:** Full local verification suite green, Chrome visual QA verified, cold `@verifier` PASS, and release readiness documented in `docs/VERIFICATION.md`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 core worktree & rewind engines plus CLI/MCP/Doctor/primary-checkout wiring merged and verified | S1-01, S1-02, S1-03 |
| G2 | Wave 2 Lean 4 `decide` matrices, `EOSWorktreeRewind.tla`, AST/safety ratchets, chaos fuzzing, and 14-language Dashboard UI green | S2-01, S2-02 |
| G3 | Handbook, packaging, canonical + 8-language docs synced, Chrome `@2x` QA & cold `@verifier` PASS, full suite green | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
| | | |
