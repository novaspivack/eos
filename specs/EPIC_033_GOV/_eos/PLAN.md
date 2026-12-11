# Plan — EPIC_033_GOV (EOS v1.9.4 Stream Settings, Skeptic Governance, Fast-Delete, Budget Reclaim & No Auto-Push)

## Stages & Gates

- **Stage `S1` (Wave 1 — Core Runtime: Custom Prefixes, Stream Settings, Skeptic Governance, Fast-Delete, `IDE-33`, `IDE-34`):**
  - `S1-01` — `PRIV-06`-Safe Custom Card-ID Prefixes, `stream_settings` Config Schema, `L0` `eos_local_streams.yaml` Lockdown & Full 12-Surface Bare-Regex Sweep (`eos_config.py`, `eos_privacy.py`, `eos_mandates.py`, `eos_guard.py`, `streams.py`, `eos_replay.py`, `eos_mcp.py`, `epic.py`, `eos_control.py`).
  - `S1-02` — Stream-Scoped Skeptic Governance (`scope: delivery_epics`), Non-Overridable `code_touching` Guard, 3-Tier Pre-Mutation `--override-skeptic`, Honest `skeptic_override_*` Provenance, `P0` Agent-Trash Restriction & `eos_proof.py` Hardening (`eos_orchestrator.py`, `epic.py`, `eos_card_lifecycle.py`, `eos_backlog.py`, `eos_proof.py`, `eos_doctor.py`).
  - `S1-03` — Per-Card Budget Breach → Raise → Reclaim Lifecycle (`IDE-33`) & No Auto-Push Policy Standard (`IDE-34`: `push_on_release`, `RL-10`, `eos_remote_transport.py`, `eos_guard.py`).
  - **Gate `G1`:** All core runtime, security/privacy, budget-reclaim, and push-policy tests pass cleanly with zero regressions.
- **Stage `S2` (Wave 2 — Formal Verification on Lean 4.14.0, Seeded Chaos Fuzzing, AST Ratchets & Release Workflow Polish):**
  - `S2-01` — Upgrade & Prove Lean 4 Matrices (`SkepticDoneGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `AutoPrGateMatrix.lean` on `leanprover/lean4:v4.14.0`, `0 sorry`, `0 axiom`), Seeded Chaos Fuzzing, AST CI Ratchets (`check_eos_invariants.py`), & Discussion `#5` Marker-Bounded Top-Body Auto-Refresh (`.github/workflows/release.yml`).
  - **Gate `G2`:** `export_eos_tables_to_lean.py --check`, `lean +leanprover/lean4:v4.14.0` / `lake build`, `run_tlc.py --require-tlc`, `check_eos_invariants.py`, and chaos fuzz tests all pass exit `0`.
- **Stage `S3` (Wave 3 — 14-Language Dashboard UI, Docs, Handbooks, Rules & 14-File `docs/i18n/` Sync):**
  - `S3-01` — 14-Language RTL Dashboard `Settings → Streams` UI (segmented Settings shell, dynamic per-stream controls + `▸ More` drawer, Master Policy lock pill, automatic privacy pin refresh), Card Inspector `✅ Mark Done` + Inline Human Override Panel, 10-Second Trash/Archive Undo Toast, & Swapped Private-Stream Copy Fix across all 14 locales.
  - `S3-02` — `v1.9.4` Version Manifests, Surgical Rules Sync (under CI context-budget ceilings), `FINOPS_AND_DEVICE_QUOTAS_HANDBOOK.md` & Related Handbooks, `EOS_ASSISTANT_KNOWLEDGE.md` + `$0` Chat Assistant, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `EOS_HOME.md`, `VERIFICATION.md`.
  - `S3-03` — 14-File `docs/i18n/` Front-Door SHA-256 Translation Sync (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`).
  - **Gate `G3`:** 14-language UI i18n parity, context-budget CI ceilings, all version/docs/assistant/handbook syncs, and 14-file `docs/i18n/` SHA-256 parity pass cleanly.
- **Stage `S4` (Wave 4 — Release Playbook Gates 2–6):**
  - `S4-01` — Inverted Multi-Plane Cross-Seam Bug Hunt + Cold Cross-Model `@verifier` Audit (`0 P0, 0 P1, 0 P2 PASS`).
  - `S4-02` — Live Chrome `@2x` Visual QA (`1440×900` EN + RTL + Mobile `390×844` covering `Settings → Streams`, Master-Policy-locked row, `Mark Done` + Override panel, Trash 10s Undo toast; inspect every PNG; archive gitignored deck).
  - `S4-03` — Gate 5 Full Local Verification Suite + Gate 6 Push, Green CI (`ubuntu` 3.10–3.13 + `macos-latest` + `Verified by EOS` + `Formal Verification`), Tag `v1.9.4`, GitHub Release, PyPI + MCP Registry, Discussion `#5` Verification & Local Workstation Upgrade.
  - **Gate `G4`:** `v1.9.4` live and verified green across all channels; `EPIC_033_GOV` marked `complete`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1** | Core prefix/stream/skeptic/fast-delete runtime, `IDE-33`, and `IDE-34` complete and tested | `S1-01`, `S1-02`, `S1-03` |
| **G2** | Lean 4 (`v4.14.0`, `0 sorry`), TLC, AST ratchets, chaos fuzzing, and `release.yml` polish passing | `S2-01` |
| **G3** | 14-language UI, manifests, rules, handbooks, Assistant Knowledge, and 14-file `docs/i18n/` synced | `S3-01`, `S3-02`, `S3-03` |
| **G4** | Cross-Seam Hunt + Cold `@verifier` PASS, Live Visual QA clean, Gate 5 green, and `v1.9.4` published | `S4-01`, `S4-02`, `S4-03` |

## Fixed times

| Item | Time | Rule |
|---|---|---|
