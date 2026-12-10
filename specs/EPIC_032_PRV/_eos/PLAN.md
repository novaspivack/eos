# Plan — EPIC_032_PRV (EOS v1.9.3 Privacy Posture, Publication Audit & Fast-Path Carding)

## Stages & Gates

- **Stage `S1` (Wave 1 — Core Runtime, 8 Discovered v1.9.2 Seam Fixes & Fast-Path Carding):**
  - `S1-01` — Unified `eos_secret_patterns.py`, 4 Repo Postures × 4 Storage Tiers, Stream-Owned `visibility:`, 4-Layer Policy Precedence, Out-of-Band Human Pin & TOCTOU Exceptions, Confidential-Split (`PRIV-06`), 384-State `evaluate_visibility_exception_gate()`, `eos_init.py` Posture Detection & Banner.
  - `S1-02` — All Remaining `v1.9.2` Privacy-Seam Fixes (`eos_site.py`, `streams.py`, `eos_mcp.py`, `eos_backlog.py`, `eos_recall.py`, `eos_doctor.py`, `modules/trackers/bridge.py`, `modules/trackers/observability.py`, `modules/ops/ops.py`) + Dashboard Privacy Posture/Exceptions API Endpoints.
  - `S1-03` — Fast-Path Card Creation (`eos new --private --auto-id --batch-json --render-validate --json`), Pure-Stdlib YAML Frontmatter Fallback (`eos_yaml_fallback.py`), `epic.py` `OWNER_INBOX`/`STATE.md` & Private-Card Tracked-View Leak Fixes, Installer Packaging & Lean `eos-card` Skill.
  - **Gate `G1`:** All core privacy, seam fixes, and fast-path features pass targeted + regression pytest suites with zero regressions.
- **Stage `S2` (Wave 2 — 5-Plane `eos audit-public`, Lean 4 Proofs, Chaos Fuzzing & Context-Budget Ratchet):**
  - `S2-01` — Offline Read-Only 5-Plane Publication Audit (`framework/eos_publish_audit.py` + CLI `eos audit-public` / `eos privacy audit-publish` + `0o600` `.eos-local/publish_audit_<ts>.md` punch list + 3 human-executed dry-run paths).
  - `S2-02` — Lean 4 `VisibilityExceptionGateMatrix.lean` (384 states, `decide`, `0 sorry`, `0 axiom`) + Updated `PublicExportFilterMatrix.lean` + Seeded Chaos Fuzzing + Unified Secret Scanner & Always-On Context-Budget CI Ratchet in `scripts/check_eos_invariants.py`.
  - **Gate `G2`:** `eos audit-public`, Lean 4 `lake build`, `export_eos_tables_to_lean.py --check`, `check_eos_invariants.py`, and seeded chaos fuzz tests all pass exit `0`.
- **Stage `S3` (Wave 3 — 14-Language Dashboard UI, Docs, Handbooks, Manifests & 14-File `docs/i18n/` Sync):**
  - `S3-01` — Dashboard Settings UI for Repo Posture, Policy Disclosure & Human Exceptions across all 14 locales + RTL safety.
  - `S3-02` — `v1.9.3` Version Manifests, `AGENTS.md`, Rules, Plugins, Handbooks (incl. MCP counts), `ARCHITECTURE.md`, `PLATFORM_ARCHITECTURE_MAP.md`, `COMPARISON_MATRIX.md`, `FAQ.md`, `SECURITY.md`, Full-File `EOS_ASSISTANT_KNOWLEDGE.md` & `$0` Chat Assistant, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `EOS_HOME.md`, `VERIFICATION.md`.
  - `S3-03` — 14-File `docs/i18n/` Front-Door SHA-256 Translation Sync (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`).
  - **Gate `G3`:** 14-language UI i18n parity, all version/docs/assistant/handbook syncs, and 14-file `docs/i18n/` SHA-256 parity pass cleanly.
- **Stage `S4` (Wave 4 — Release Playbook Gates 2–6):**
  - `S4-01` — Inverted Multi-Plane Cross-Seam Bug Hunt + Cold Cross-Model `@verifier` Audit (`0 P0, 0 P1, 0 P2 PASS`).
  - `S4-02` — Live Chrome `@2x` Visual QA (`1440×900` EN + RTL + Mobile `390×844`, `0` console/4xx/5xx/overflow, inspect every PNG, archive gitignored showcase deck).
  - `S4-03` — Gate 5 Full Local Verification Suite + Gate 6 Push, Green CI, Tag `v1.9.3`, GitHub Release, PyPI + MCP Registry, Discussion `#5` Auto-Pin & Workstation Upgrade.
  - **Gate `G4`:** `v1.9.3` live and verified green across all channels; `EPIC_032_PRV` marked `complete`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1** | Core privacy posture, 8 seam fixes, and fast-path card creation complete and tested | `S1-01`, `S1-02`, `S1-03` |
| **G2** | 5-plane `eos audit-public`, Lean 4 proofs (`0 sorry`), chaos fuzzing, and context-budget CI ratchet passing | `S2-01`, `S2-02` |
| **G3** | 14-language UI, manifests, docs, handbooks, Assistant Knowledge, and 14-file `docs/i18n/` fully synced | `S3-01`, `S3-02`, `S3-03` |
| **G4** | Cross-Seam Hunt + Cold `@verifier` PASS, Live Visual QA clean, Gate 5 suite green, and `v1.9.3` published | `S4-01`, `S4-02`, `S4-03` |

## Fixed times

| Item | Time | Rule |
|---|---|---|
