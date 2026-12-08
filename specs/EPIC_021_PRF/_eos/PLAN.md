# Plan — EPIC_021_PRF (EOS Proof Packets & 1-Line `Verified by EOS` GitHub PR Check)

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage `S1` (Core Proof Packet & Blast-Radius Engine, Core Hardening/MCP/Doctor & 1-Line Reusable Action — Wave 1, 3 parallel workers):**
  - `S1-01` — Pure `evaluate_pr_proof_gate()`, blast-radius scope-creep audit (`owns_paths` + `security.protected_paths`), receipt/`Git HEAD` drift verification, Proof Packet formatter (`<!-- eos-pr-summary -->` + JSON), and `epic.py gh check-pr --strict` (`modules/github_bridge/pr_proof.py`, `bridge.py`, `hooks.py`, `tests/test_pr_proof_gate.py`).
  - `S1-02` — Core `epic.py` / `streams.py` verification & `stale` Git-HEAD/gitignored-receipt hardening, read-only MCP tool `eos_check_pr_proof`, and `eos_doctor.py` `DOC-13` GitHub workflow security check (`tests/test_pr_proof_cli_mcp.py`).
  - `S1-03` — 1-line reusable GitHub workflow (`.github/workflows/eos-pr-proof-reusable.yml`), composite GitHub Action (`actions/eos-proof-check/action.yml`), 5-line copy-paste template (`examples/ci/eos-pr-proof.yml`), safe fork-PR `workflow_run` commenter (`examples/ci/eos-pr-proof-fork-comment.yml`), `examples/ci/eos-github-bridge.yml` integration, and shallow-clone guard (`tests/test_pr_proof_action_workflows.py`).
  - **Gate `G1`:** `S1-01`, `S1-02`, and `S1-03` merged, verified via `epic.py verify`, and passing `scripts/check_eos_invariants.py`.
- **Stage `S2` (Formal Lean 4 Proof, AST/Workflow Ratchets, Chaos Fuzzing & 14-Language Dashboard Preview — Wave 2, 2 parallel workers):**
  - `S2-01` — Auto-export `evaluate_pr_proof_gate()` to zero-`sorry` Lean 4 module (`formal/lean/EOSFormal/PrProofGateMatrix.lean`, `decide`, `0 sorry`, `0 axiom`), extend `scripts/check_eos_invariants.py` (bridge zero-network + workflow `pull_request_target`/`env:` + public PII/secret leak ratchets), and add seeded chaos fuzz suite (`tests/test_pr_proof_chaos_fuzz.py`).
  - `S2-02` — Dashboard `github_bridge` Proof Packet Readiness preview & 1-click CLI/Action copy UX (`framework/eos_site.py`, `framework/site_assets/`) 100% localized across all 14 locales in `framework/site_assets/i18n/locales.json` + RTL safety (`ar`, `he`) (`tests/test_dashboard_pr_proof.py`).
  - **Gate `G2`:** `S2-01` and `S2-02` merged, `lake --dir formal/lean build` + `scripts/check_eos_invariants.py` + `tests/test_i18n_v110.py` + chaos fuzz tests green.
- **Stage `S3` (Canonical Docs & Packaging -> 8-Language `docs/i18n/` Sync, Cold `@verifier` & Release Readiness — Wave 3):**
  - `S3-01` — Update `scripts/install.py` packaging, `modules/github_bridge/GITHUB_BRIDGE_RULES.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, handbooks, `examples/ci/README.md`, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `SECURITY.md`, and `tests/test_readme_and_quickstart.py`.
  - `S3-02` — Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files to exact canonical SHA-256 parity, live Chrome `@2x` visual QA (incl. RTL), cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), full verification suite, and record results in `docs/VERIFICATION.md` for Project Owner's chosen post-`EPIC_020_GRD` release track.
  - **Gate `G3`:** Full local verification suite green, Chrome visual QA verified, cold `@verifier` PASS, and release readiness documented in `docs/VERIFICATION.md`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| G1 | Wave 1 core PR Proof gate, blast-radius engine, core `stale`/MCP/Doctor hardening, and 1-line reusable Action/workflows verified | S1-01, S1-02, S1-03 |
| G2 | Wave 2 Lean 4 zero-sorry `PrProofGateMatrix`, AST/workflow/PII ratchets, chaos fuzzing, and 14-language Dashboard UI green | S2-01, S2-02 |
| G3 | Canonical + 8-language docs synced, Chrome `@2x` QA & cold `@verifier` PASS, full suite green, ready for target release | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
|---|---|---|
| | | |
