# Plan — EPIC_033_GOV (EOS v1.9.4 Governance, Stream Settings, Model Router, External Skill Catalog & Ecosystem Interop)

## Stages & Gates

- **Stage `S1` (Wave 1 — Core Runtime, Security, Model Router, External Skill Catalog & Ecosystem Interop):**
  - `S1-01` — `PRIV-06`-Safe Custom Card-ID Prefixes, `stream_settings` Schema, `L0` Local-Streams Lockdown & 12-Surface Bare-Regex Sweep (`IDE-35`).
  - `S1-02` — Stream-Scoped Skeptic Governance (`delivery_epics` default), 3-Tier Pre-Mutation `--override-skeptic`, Non-Forged Provenance & Fast-Delete Proof Hardening (`IDE-35`).
  - `S1-03` — Per-Card Budget Breach → Raise → Reclaim Lifecycle (`IDE-33`), No Auto-Push Policy Standard (`IDE-34`), & `$0` Wake-on-Release (`card_freed` / `card_unblocked` + `wait-card` / `board watch --wake-on-release`).
  - `S1-04` — Unified Optional Per-Task Model Router (`framework/eos_llm_router.py`), OpenRouter + 11 Providers, Ordered Fallback Chains, Anti-Escalation & FinOps Hard Caps, SSRF/Secret/Privacy Fixes & `IDE-31` Autopilot Advisory (`IDE-29-B` + `IDE-31`).
  - `S1-05` — Approved External Skill Catalog Discovery & Human-Gated SHA-256 Admission (`IDE-23`, `allow_mandated_agent_constrained: false` default) + Agent Skills `spec/` Frontmatter Interop, Companion-File Trap Scan & Mandatory OSI License Gate.
  - `S1-06` — High-Leverage Ecosystem Interop & Cleanup: Wave-2 Transcript Retry-Loop Parser Parity (`opencode`, `openhands`, `cline`, `roo`, `goose` from `EPIC_025_ECO/S2-01`) + stale `EPIC_026_AUT` closeout, `evaluator-optimizer.yaml` blueprint, `$0` Contextual Recall chunk headers, pure-stdlib Declarative Rubric Grader, zero-trust `.claude/agents/*.md` persona importer wired to `eos_llm_router`, and MCP `2025-06-18` complete `ToolAnnotations` / `structuredContent` + multi-MCP `filesystem`/`git` guardrail audit.
  - **Gate `G1`:** All 6 core runtime workstreams pass targeted + regression pytest suites with zero regressions.
- **Stage `S2` (Wave 2 — Formal Verification on Lean 4.14.0 [`58 → 60` Modules], Chaos Fuzzing, AST Ratchets & Release Workflow Polish):**
  - `S2-01` — Upgrade & Prove `SkepticDoneGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `AutoPrGateMatrix.lean` on `leanprover/lean4:v4.14.0`, AST CI Ratchets, Seeded Chaos Fuzzing (Stream/Skeptic/Fast-Delete/`IDE-33`/`IDE-34`), & Discussion `#5` Marker-Bounded Top-Body Auto-Refresh.
  - `S2-02` — Export & Prove **#59 `ModelRoutingBudgetGateMatrix.lean`** (256 states) + **#60 `ExternalSkillAdmissionGateMatrix.lean`** (192 states) on `leanprover/lean4:v4.14.0` (`0 sorry`, `0 axiom`), update network-isolation / human-only / POST-route AST ratchets, & Seeded Router/SSRF/License/Trap Chaos Fuzzing.
  - **Gate `G2`:** `export_eos_tables_to_lean.py --check`, all `60` Lean 4 modules built on `leanprover/lean4:v4.14.0` (`0 sorry`, `0 axiom`), `run_tlc.py --require-tlc`, `check_eos_invariants.py`, and all chaos fuzz suites pass exit `0`.
- **Stage `S3` (Wave 3 — 14-Language RTL Dashboard UI, Handbooks, Rules & 14-File `docs/i18n/` Sync):**
  - `S3-01` — Segmented 4-Tab Settings Shell (`General | Privacy | Streams | Models & AI`) + 14-Language RTL `Settings → Streams` UI, Card Inspector `✅ Mark Done` / Inline Human Override Panel, 10s Trash/Archive Undo Toast & Swapped Private-Stream Copy Fix.
  - `S3-02` — 14-Language RTL Dashboard `Settings → Models & AI` (`Simple`/`Advanced` Profiles, Per-Task Routing, Ordered Fallback Chains, 1-Click `Test Connection`, `IDE-31` Autopilot & Policy Studio Banners) + `Audit → Governance` External Skill Proposals Approval UI.
  - `S3-03` — `v1.9.4` Version Manifests, Surgical Rules Sync (strictly under CI context-budget ceilings), `MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md` + `FINOPS_AND_DEVICE_QUOTAS_HANDBOOK.md` + Core Handbooks, `EOS_ASSISTANT_KNOWLEDGE.md` + `$0` Chat Assistant, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `EOS_HOME.md`, `VERIFICATION.md`.
  - `S3-04` — 14-File `docs/i18n/` Front-Door SHA-256 Translation Sync (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`).
  - **Gate `G3`:** 14-language UI i18n parity, context-budget CI ceilings, all version/docs/assistant/handbook syncs, and 14-file `docs/i18n/` SHA-256 parity pass cleanly.
- **Stage `S4` (Wave 4 — Release Playbook Gates 2–6):**
  - `S4-01` — Inverted Multi-Plane Cross-Seam Bug Hunt + Cold Cross-Model `@verifier` Audit (`0 P0, 0 P1, 0 P2 PASS`).
  - `S4-02` — Live Chrome `@2x` Visual QA (`1440×900` EN + RTL + Mobile `390×844` covering `Settings → Streams`, `Settings → Models & AI`, `Governance → External Skill Proposals`, `Mark Done` + Override, Trash 10s Undo; inspect every PNG; archive gitignored deck) & Gate 3B Stranger E2E / Sim-Lab.
  - `S4-03` — Gate 5 Full Local Verification Suite + Gate 6 Push, Green CI (`ubuntu` 3.10–3.13 + `macos-latest` + `Verified by EOS` + `Formal Verification`), Tag `v1.9.4`, GitHub Release, floating `v1`, PyPI + MCP Registry, Discussion `#5` Verification & Local Workstation Upgrade.
  - **Gate `G4`:** `v1.9.4` live and verified green across all channels; `EPIC_033_GOV` marked `complete`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1** | All 6 core runtime/router/skills/interop workstreams complete and tested | `S1-01`, `S1-02`, `S1-03`, `S1-04`, `S1-05`, `S1-06` |
| **G2** | 60 Lean 4 (`v4.14.0`, `0 sorry`) modules, TLC, AST ratchets, chaos fuzzing, and `release.yml` polish passing | `S2-01`, `S2-02` |
| **G3** | 14-language UI (Streams + Models + External Skills), manifests, rules, handbooks, Assistant Knowledge, and 14-file `docs/i18n/` synced | `S3-01`, `S3-02`, `S3-03`, `S3-04` |
| **G4** | Cross-Seam Hunt + Cold `@verifier` PASS, Live Visual QA clean, Gate 5 green, and `v1.9.4` published | `S4-01`, `S4-02`, `S4-03` |

## Fixed times

| Item | Time | Rule |
|---|---|---|
