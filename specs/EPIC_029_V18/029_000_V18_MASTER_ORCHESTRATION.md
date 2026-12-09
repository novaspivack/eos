---
id: 029_000_V18
title: "EOS v1.8.0 — Master Orchestration (Complete 10-Phase Software Factory Lifecycle)"
epic: EPIC_029_V18
status: active
created: "2026-12-09"
---

# EOS `v1.8.0` (`EPIC_029_V18`) — Master Orchestration

**Catchphrase:** *Turn EOS into a complete 10-phase software factory — adding a quarantined `#1 Inbox` with Push-on-Intake notices and Dual Email Bridge, `DOC-18` stale-lock self-healing, customizable Release Playbooks + Formal QA, `/eos-design` & 4 full-lifecycle methodology packs, Google Workspace Gemini / `gemini-cli`, `$0` readiness scoring, PR Proof Merge Confidence, and declarative `eos_factory.yaml`.*

## Wave Architecture (13 Strictly Disjoint Cards, 3 Waves)

### Wave 1 — Parallel Core Engines, Doctor, Proof, Factory & Full-Lifecycle Methodology Packs (`5` Disjoint Cards)
- **`S1-01`**: Intake Core (`framework/eos_intake.py`), Quarantine & Email Gates, Fenced `<untrusted_intake_notice>` Formatter, and Dual Zero-Server Email Bridge (`examples/integrations/cloudflare-email-to-eos-inbox/**`).
- **`S1-02`**: Doctor `DOC-18` Stale Git Lockfiles, Workspace Friction Self-Healing (`--fix-stale-locks`) & `O(1)` Preflight (`framework/eos_doctor.py`, `framework/eos_worktree.py`).
- **`S1-04`**: PR Proof 1-Line `Merge Confidence` & Public `check_receipt_head_freshness()` Helper (`framework/eos_proof.py`).
- **`S1-05`**: Declarative Single-File `eos_factory.yaml` Compiler (`export|plan|apply` + `lifecycle_packs:` Presets, `framework/eos_factory.py`).
- **`S1-06`**: 10 New YAML Templates (`10 -> 20`), 8 Loop Blueprints (`5 -> 13`), `/eos-design` (13th Native Slash Command), Opt-In CI/Automation Pack Recipes & Google Workspace Gemini Integration Guide (`examples/integrations/google-workspace-gemini-eos.md`).

### Wave 2A — Parallel Subsystem Integration (`3` Disjoint Cards)
- **`S2-01`**: Built-In `#1 Inbox` Stream, Push-on-Intake Board Notify + `$0` 60s `--watch-inbox` Fallback (`EXIT_NEW_INBOX_DROP = 13`), `$0` Reflex Triage Watcher & Hard Autopilot Quarantine (`streams.py`, `eos_board.py`, `eos_reflex.py`, `eos_autopilot_kernel.py`, `modules/autopilot/autopilot.py`).
- **`S2-02`**: Config Validators (`INB`/`inbox`/`release_playbook`), Blind Write-Only `inbox_only` MCP Profile (`eos_intake_add`, `42 -> 43` tools), Standalone `--client gemini-cli` Preset & `GEMINI.md` Markers (`14 -> 15` presets), `xray` Multi-Language Profiler Hints, Trust & Installers (`eos_config.py`, `eos_mcp.py`, `eos_clients.py`, `eos_trust.py`, `eos_init.py`, `scripts/install*.py`).
- **`S2-04`**: Generalized Consumer Release Playbook (`epic.py rel init-playbook` & `HEAD`-Pinned `epic.py rel gate-check`) in `modules/releases/`.

### Wave 2B — Parallel Dashboard UI & Unified CLI Consolidation (`2` Disjoint Cards)
- **`S2-03`**: Dashboard `#1 Inbox` 1-Click Triage UI, Topbar `#topInboxBtn` Label Rename to **`Attention`** across all 14 Locales, `ready --score` Micro-Pill & PR Proof Merge Confidence Badge, `$0` Assistant `v1.8.0` & 14-Language RTL `i18n`.
- **`S3-01`**: Unified `framework/epic.py` CLI Wiring (`intake add|sync-email|triage`, `board watch --watch-inbox`, `ready --score`, `factory export|plan|apply`, `doctor --fix-stale-locks`, `O(1)` `index.lock` preflight).

### Wave 3 — Formal Verification -> Docs/i18n Sync -> Cold `@verifier`, Live Chrome Visual QA & Gate 6 Release (`3` Sequential Cards)
- **`S3-02`**: 5 New Lean 4 `decide` Matrices (`36 -> 41`: `InboxQuarantineGateMatrix`, `EmailIntakeGateMatrix`, `StaleLockRemediationGateMatrix`, `ReleaseGateDriftMatrix`, `FactoryApplyPolicyMatrix`) + 20-State `McpProfileMatrix`, `EOSStaleLockRace.tla` (`6 -> 7`, `14` configs), 5 AST Ratchets (`scripts/check_eos_invariants.py`), and Seeded Chaos Fuzzing (`tests/test_v18_chaos_fuzz.py`).
- **`S3-03`**: `v1.8.0` Sync Across All 13 Manifests, 4 New Operational Handbooks (`33 -> 37`), Full-File `EOS_ASSISTANT_KNOWLEDGE.md` Freshness Audit, `instructions/` Push+Watch & Lifecycle Rules, `README.md`/`QUICKSTART.md`/`CHANGELOG.md`/`docs/FAQ.md`/`SECURITY.md`, All 14 `docs/i18n/` SHA-256 Translations, `specs/EOS_HOME.md`, and `IDE-20-B` Reconciliation.
- **`S3-04`**: Multi-Plane Cross-Seam Sweep & Cold Cross-Model `@verifier` (`0 P0, 0 P1, 0 P2 PASS` on final `HEAD` per `D-20261209-03`), Live Chrome `@2x` Visual QA Deck (`1440x900` EN+AR/HE + `390x844` Mobile), Zero-Mock Stranger E2E, Gate 5 Full Local Verification Suite, and Gate 6 Multi-Channel Release (`v1.8.0` Tag, GitHub Release, floating `v1`, PyPI, Official MCP Registry, Discussion `#5`, local `~/.eos` upgrade).

## Standing Invariants
- **100% Free / AGPL-3.0 OSS**; pure Python 3.9+ stdlib + PyYAML only (zero new third-party runtime dependencies, zero LLM SDKs, zero dynamic `importlib` plugin loading, zero new `KNOWN_MODULES`).
- Preserve `eos inbox` / `eos_inbox_add` backward-compatibly for `OI-*` `OWNER_INBOX.md`; use `eos intake add|sync-email|triage` and blind write-only MCP `inbox_only` (`eos_intake_add`) for quarantined `INB-*` drops.
- All `internal/` files remain strictly gitignored (`git ls-files internal/` MUST be empty).
- Follow `docs/RELEASE_PLAYBOOK.md` Gates 0–6 strictly in order, including `D-20261209-03` Post-Verification Drift Invalidation.
