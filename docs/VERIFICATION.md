# Verification

## v1.8.0 verification (Complete 10-Phase Software Factory Lifecycle: Quarantined `#1 Inbox` + Blind `inbox_only` MCP + Push-on-Intake + Dual Email Bridge, `DOC-18` Stale Git Lock Self-Healing, Customizable Consumer Release Playbook & `HEAD`-Pinned Formal QA, `/eos-design` 13th Slash Command + `20` Templates + `13` Blueprints, Google Workspace Gemini + `--client gemini-cli`, `$0` `ready --score` + PR Proof `Merge Confidence` + `eos_factory.yaml`, `5` New Lean 4 Modules, `7`th TLA+ Model `EOSStaleLockRace.tla`, 7-Round Cold Cross-Model `@verifier` PASS & Live Chrome Visual QA)

Verified 2026-12-09 on macOS (Python 3.9.6 / pytest, PyYAML, Lean 4 `lake build` v4.36.0, TLA+ TLC, Live Headless Google Chrome `@2x` Visual QA across Desktop `1440×900` EN + Arabic RTL `ar` & Mobile `390×844`):

- **Full test suite:** `1,744 passed, 1 skipped` (`+187` new tests vs `v1.7.0` across `144` test files, `0` failures; the single skipped test is the optional legacy worktree adapter check):
  - **Quarantined `#1 Inbox`, Blind `inbox_only` MCP, Push-on-Intake, `$0` `--watch-inbox` & Dual Email Bridge (`tests/test_eos_intake.py`, `tests/test_inbox_stream_reflex.py`, `tests/test_verifier_r1_v180_intake.py`):** Verifies pure-stdlib `framework/eos_intake.py`, pinned built-in Stream #1 (`kind: triage_inbox`, `auto_dispatch: false`), `evaluate_inbox_quarantine_gate()` across `ready_cards`, `claim_card`, `eos_reflex`, `eos_autopilot_kernel`, and `modules/autopilot/`, fail-closed `eos_reflex._resolve_card_trust_tier()`, mandatory Cloudflare Worker HMAC-SHA256 + signed-payload binding (`resolve_verified_email_record`), `worker.js` `authResults` array + `fail_closed_on_any_fail=True`, fenced metadata-only `<untrusted_intake_notice>` `.eos-board/` notices (`10s` coalescing) + `$0` `board watch --watch-inbox` (`EXIT_NEW_INBOX_DROP = 13`), and `new_id` path traversal containment.
  - **Doctor `DOC-18` Stale Git Lockfiles & Workspace Friction Self-Healing (`tests/test_doctor_doc18.py`):** Verifies read-only `DOC-18` detection (allowlisted `.git/*.lock` & worktree locks `age >= 120s`, stuck mid-op markers, orphaned worktree `gitdir` pointers, dead local claim PIDs), opt-in TOCTOU-safe `eos doctor --fix-stale-locks` (`O_RDONLY | O_NOFOLLOW`, `S_ISREG`, `st_nlink == 1`, `(st_dev, st_ino, st_mtime_ns)` check, zero live writer), and `O(1)` `check_git_index_lock_preflight()` warnings.
  - **Customizable Consumer Release Playbook & `HEAD`-Pinned Formal QA (`tests/test_releases_playbook_v18.py`, `tests/test_pr_proof_confidence.py`, `tests/test_verifier_r1_v180_core.py`):** Verifies `release_playbook:` (`minimal | standard | high_assurance`), `epic.py rel init-playbook`, `epic.py rel gate-check` enforcing `strict_head=True` (`receipt_git_head == HEAD`), fail-closed `_resolve_master_policy_for_clamp()` with monotonic profile floor, and PR Proof 1-line `compute_merge_confidence()` (`HIGH | MEDIUM | LOW`).
  - **Full-Lifecycle Methodology Packs, `/eos-design`, Templates/Blueprints & `eos_factory.yaml` (`tests/test_blueprints_v18.py`, `tests/test_eos_factory.py`, `tests/test_v18_config_mcp_trust.py`, `tests/test_v18_cli_wiring.py`, `tests/test_ide_plugins_v120.py`):** Verifies `13` native slash commands (adding `/eos-design` across Antigravity, Portable Agent Plugin, Claude Code, Cursor, OpenCode), `20` YAML card templates (`+10`), `13` loop blueprints (`+8`), standalone `--client gemini-cli` (`15` presets + reversible `GEMINI.md` markers), `43` typed MCP tools (`23` readonly / `1` `inbox_only` / `41` cos / `43` full), `$0` `ready --score`, atomic `eos factory export|plan|apply` strictly subordinate to `~/.eos/master_policy.yaml`, and automated `.github/workflows/release.yml` Discussion `#5` title bumping + backtick-safe relative repo link rewriting (`tests/test_release_workflow.py`, `12/12` PASS).
  - **Dashboard `#1 Inbox` 1-Click Triage, Direct-to-You `Unread | Read | All` + `✓ Read` Stamp, Repo-Anchored Restart Command, 14-Language RTL UI & Full Docs/Knowledge Sync (`tests/test_v18_dashboard_triage.py`, `tests/test_dashboard_ux_v150.py`, `tests/test_i18n_v110.py`, `tests/test_eos_assistant.py`, `tests/test_readme_and_quickstart.py`, `tests/test_v18_chaos_fuzz.py`, `tests/test_stranger_cli_e2e.py`):** Verifies `1,954` localized keys across all `14` UI locales (topbar `#topInboxBtn` renamed to `Attention`), all `13` manifests at `1.8.0`, `37` operational handbooks (`+4`), `72` FAQs, `$0` local EOS Assistant `v1.8.0` freshness audit, `IDE-20-B` reconciliation, `837` internal + cross-file markdown anchors across all `47` `docs/**/*.md` files, all `14` `docs/i18n/` front-door translations at exact canonical SHA-256 parity, `78` seeded chaos fuzz tests, `$0` `epic.py sim-lab --json` (`6/6` in `7.178s`), and Gate 3B Zero-Mock Stranger Real-CLI E2E.
- **Lean 4 Formal Proofs (`41` modules / `325` public theorems / `297` public `decide` theorems / `359` total theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added `5` auto-exported load-bearing proof modules + upgraded 20-state `McpProfileMatrix.lean` (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `86` jobs PASS):
    - `formal/lean/EOSFormal/InboxQuarantineGateMatrix.lean` (`eos_intake.evaluate_inbox_quarantine_gate`, `48` states).
    - `formal/lean/EOSFormal/EmailIntakeGateMatrix.lean` (`eos_intake.evaluate_email_intake_gate`, `64` states).
    - `formal/lean/EOSFormal/StaleLockRemediationGateMatrix.lean` (`eos_doctor.evaluate_stale_lock_gate`, `64` states).
    - `formal/lean/EOSFormal/ReleaseGateDriftMatrix.lean` (`releases.evaluate_release_drift_gate`, `64` states).
    - `formal/lean/EOSFormal/FactoryApplyPolicyMatrix.lean` (`eos_factory.evaluate_factory_apply_gate`, `64` states).
- **TLA+ / TLC Concurrency Model Checker (`scripts/run_tlc.py --require-tlc`):** All `7` models / `14` Fixed+Buggy configs PASS (`2,978,644` Fixed states PASS, adding `formal/tla/EOSStaleLockRace.tla` `178` Fixed states PASS and Buggy `NoLiveLockDeleted` caught in `55` states).
- **Cold Cross-Model `@verifier` Audit (`gemini-4-neon-high`):** 9 cold read-only audit rounds enforcing `D-20261209-03` (`R1`: `1 P0 / 5 P1 / 6 P2`, `R2`: `0 P0 / 2 P1 / 3 P2`, `R3`: `0 P0 / 0 P1 / 2 P2`, `R4`: `0 P0 / 0 P1 / 1 P2`, `R5`: `PASS` on `0bc29c5`, `R6`: `0 P0 / 0 P1 / 1 P2` on mobile CSS delta `b698e65`, `R7`: `PASS` on `a60752b`, `R8`: `0 P0 / 3 P1 / 2 P2` on CI/docs delta `367355e`, `R9`: **`0 P0, 0 P1, 0 P2 — VERDICT: PASS`** on final code+docs commit `a7db27d` covering `_MODULE_LOAD_LOCK` bytecode guard, per-repo `tool_path` resolution, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/COMPARISON_MATRIX.md`, and 7-language `docs/i18n/` sync).
- **Post-Fix Live Chrome `@2x` Visual UI QA & Showcase Deck:** Verified live `epic.py site serve --writable` on realistic disposable `v1.8.0` fixture across Desktop `1440×900` EN (Overview, Kanban `#1 Inbox` 1-Click Triage Drawer + `ready --score` micro-pills, Board & Swarms Direct-to-You `Unread | Read | All` + green `✓ Read` stamp + `Attention 1` topbar badge), Desktop `1440×900` Arabic RTL (`<html dir="rtl" lang="ar">`, isolated `@mention` chips), and Mobile `390×844` EN + AR (wrapped full-width tablist + unclipped `#modulesDropdown`) with **`0` console errors, `0` page errors, `0` HTTP 4xx/5xx responses, and `0px` horizontal overflow**; visually inspected every PNG via `read_file` and archived the 7-slide showcase deck in gitignored `internal/screenshots/EPIC_029_v180_factory_deck.html` (`git ls-files internal/` empty).
- **Static AST Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict --check-backlog` (`0/0`), `framework/epic.py doctor --no-global --strict` (`0/0`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, and `framework/epic.py validate --strict --epic specs/EPIC_029_V18` all passed.
- **Untested limits:** Local POSIX `flock`/PGID process-group signaling and single-writer coordinated Markdown checkpoints remain local-machine assumptions; live GitHub Actions CI matrix, GitHub Release `v1.8.0`, floating `v1` tag sync, Discussion `#5` auto-bumped title & rewritten links announcement, PyPI OIDC publish (`epic-operating-system==1.8.0`), and Official MCP Registry publish (`io.github.novaspivack/eos@1.8.0`) execute in GitHub Actions upon pushing annotated tag `v1.8.0`.

---

## v1.7.0 verification (Autopilot Safety Kernel & Budget Pacing, Zero-Token Reactive Reflex Tree, Admitted Skill & Rule Library, Native EOS ACP Adapter, Opt-In `modules/autopilot/` Local Dispatcher & `<= 5s` Global Kill-Switch, `42` Typed MCP Tools, `DOC-17`, 6-Scenario `$0` Sim-Lab, 5 New Lean 4 Modules, 6th TLA+ Model, Full 26-PNG Visual Refresh & 5-Round Cold Cross-Model `@verifier` PASS)

Verified 2026-12-09 on macOS (Python 3.9.6 / pytest, PyYAML, Lean 4 `lake build` v4.36.0, TLA+ TLC, Live Headless Google Chrome `@2x` Visual QA across Desktop `1440×900` EN + Arabic RTL `ar` & Mobile `390×844`):

- **Full test suite:** `1,557 passed, 1 skipped` (`+204` new tests vs `v1.6.0` across `131` test files including `13` new `v1.7.0` test suites, `0` failures; the single skipped test is the optional legacy worktree adapter check):
  - **Autopilot Safety Kernel, Budget Pacing & Out-of-Process Open Plugin SPI (`tests/test_autopilot_kernel_v170.py`):** Verifies pure-stdlib `framework/eos_autopilot_kernel.py`, Layer-1 immutable `master_policy.yaml` monotonic clamping (`allow` intersection, `deny` union, zero top/nested shadowing), Green/Amber/Orange/Red budget pacing (`evaluate_budget_pacing_gate`), symmetric `ResultsLedger` & `StartupContextMiddleware`, and strictly out-of-process stdio JSON-RPC Open Plugin SPI (`zero` `importlib` dynamic loading, argv safety revalidation at both load and invoke time).
  - **Zero-Token Local Reactive Reflex Tree (`tests/test_reflex_v170.py`):** Verifies pure-stdlib `framework/eos_reflex.py`, `evaluate_reflex_action_gate()`, loop-breaker & backoff suppression, safe read-only / non-destructive local reactions (`0` LLM tokens), and monotonic cap enforcement.
  - **Native EOS ACP Stdio Adapter (`tests/test_acp_v170.py`):** Verifies pure-stdlib `framework/eos_acp.py`, `epic.py acp serve`, NDJSON JSON-RPC 2.0 protocol compliance (`initialize`, `session/new`, `session/prompt`, `session/cancel`), strict trust/privacy boundaries, and bounded payloads.
  - **Admitted Skill & Rule Library (`tests/test_admitted_skills_v170.py`):** Verifies pure-stdlib `framework/eos_skills.py`, `evaluate_skill_admission_gate()`, SHA-256 content pinning, Layer-1 policy immutability, symlink rejection, and zero secret leakage.
  - **Opt-In `modules/autopilot/` Local Dispatcher, Scrubbed Runners & Watchdog (`tests/test_autopilot_dispatch_v170.py`):** Verifies `modules/autopilot/{autopilot,runners,watchdog,hooks}.py`, `KNOWN_MODULES` = `8` (`autopilot`), declarative scrubbed runner environments, `<= 5s` process-group (`PGID`) watchdog enforcement, archive-before-reset rewind integration, and monotonic budget cap resolution.
  - **Global `<= 5s` Kill-Switch & Live Agent Registry (`tests/test_registry_killswitch_v170.py`):** Verifies `framework/eos_board.py` atomic kill-switch (`active`/`engaged_at`/`reason`), presence PID/PGID tracking, and `framework/eos_device.py` rolling 24h budget-band computation.
  - **CLI, Config, Trust, Packaging, MCP (`23/40/42`), `DOC-17` & `$0` Sim-Lab (`tests/test_v170_cli_config_trust.py`, `tests/test_v170_mcp_doctor_sim.py`, `tests/test_stranger_cli_e2e.py`, `tests/test_security_seams.py`):** Verifies `epic.py {acp serve,reflex,skills,kill-switch,autopilot}`, `4` new typed MCP tools (`42` total: `23` readonly / `40` cos / `42` full with `effect_class` + `outcome_state`), `DOC-17` Autopilot health & local-host dead-PID scanning, wheel-packaged `epic.py sim-lab --json` (`6/6` real-process scenarios incl. `autopilot_safety_cycle` in `6.758s`, `$0.00` AI tokens, PGID killed in `23.9ms`), and Gate 3B Zero-Mock Stranger Real-CLI E2E (`4/4` PASS).
  - **Dashboard Autopilot UI, 14-Language RTL Localization & Docs/Manifest Sync (`tests/test_dashboard_v170.py`, `tests/test_i18n_v110.py`, `tests/test_readme_and_quickstart.py`, `tests/test_eos_assistant.py`, `tests/test_ide_plugins_v120.py`):** Verifies `GET /api/autopilot/status`, `POST /api/autopilot/kill-switch`, Dashboard Autopilot & Safety Kernel panel, `1,892` localized keys across all `14` UI locales (incl. `modules.autopilot` and RTL `ar`/`he`), all `13` manifests at `1.7.0`, `33` operational handbooks (`AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md`), `65` FAQs, `$0` local EOS Assistant `v1.7.0` freshness audit, SuperPlane recipe, `.gitattributes`, self-dogfooding `.github/workflows/eos-pr-proof.yml`, and all `14` `docs/i18n/` front-door translations at exact canonical SHA-256 parity.
  - **5-Round Cold Cross-Model `@verifier` Regression Suites (`tests/test_verifier_r1_v170_core.py`, `tests/test_verifier_r1_v170_surface.py`, `tests/test_verifier_r2_v170.py`, `tests/test_v170_formal_and_chaos.py`):** Covers every remediated finding across Rounds 1–4 plus seeded stdlib chaos fuzzing and AST ratchets.
- **Lean 4 Formal Proofs (`36` modules / `285` public theorems / `258` public `decide` theorems / `319` total theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added `5` auto-exported load-bearing proof modules (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `76` jobs PASS):
    - `formal/lean/EOSFormal/AutopilotDispatchGateMatrix.lean` (`eos_autopilot_kernel.evaluate_autopilot_dispatch_gate`).
    - `formal/lean/EOSFormal/BudgetPacingGateMatrix.lean` (`eos_autopilot_kernel.evaluate_budget_pacing_gate`).
    - `formal/lean/EOSFormal/ReflexActionGateMatrix.lean` (`eos_reflex.evaluate_reflex_action_gate`).
    - `formal/lean/EOSFormal/SkillAdmissionGateMatrix.lean` (`eos_skills.evaluate_skill_admission_gate`).
    - `formal/lean/EOSFormal/AcpMethodGateMatrix.lean` (`eos_acp.evaluate_acp_method_gate`).
- **TLA+ / TLC Concurrency Model Checker (`scripts/run_tlc.py --require-tlc`):** All `6` models / `12` Fixed+Buggy configs PASS (`2,978,466` Fixed states PASS, adding `formal/tla/EOSAutopilotKillSwitch.tla` `37,632` Fixed states PASS and Buggy `InvNoPostHaltDispatch` caught in `102` states).
- **Cold Cross-Model `@verifier` Audit (`gemini-4-neon-high`):** 5 cold read-only audit rounds across all seams (`R1`: `4 P0 / 8 P1 / 6 P2`, `R2`: `0 P0 / 4 P1 / 2 P2`, `R3`: `0 P0 / 2 P1 / 1 P2`, `R4`: `0 P0 / 1 P1 / 0 P2` — all `28` findings fixed with dedicated regression tests); final Round-5 cold audit on final code stamped **`0 P0, 0 P1, 0 P2 — VERDICT: PASS`**.
- **Post-Fix Live Chrome `@2x` Visual UI QA, Full 26-PNG Refresh & Showcase Deck:** Verified live `epic.py site serve --writable` on realistic disposable `v1.7.0` fixture across Desktop `1440×900 @2x` (refreshed all `24` existing `docs/images/dashboard-*.png` views + NEW `docs/images/dashboard-autopilot.png` + NEW `1280×640` `docs/images/eos-social-preview.png` + Arabic RTL `<html dir="rtl" lang="ar">`) and Mobile `390×844` (`0px` horizontal overflow) with **`0` console errors, `0` page errors, and `0` HTTP 4xx/5xx responses**; visually inspected every PNG via `read_file` and archived the 5-slide showcase deck in gitignored `internal/screenshots/EPIC_028_v170_autopilot_deck.html` (`git ls-files internal/` empty).
- **Static AST Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict --check-backlog` (`0/0`), `framework/epic.py doctor --no-global --strict` (`0/0`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, and `framework/epic.py validate --strict --epic specs/EPIC_028_V17` all passed.
- **Untested limits:** Local POSIX `flock`/PGID process-group signaling and single-writer coordinated Markdown checkpoints remain local-machine assumptions; live GitHub Actions CI matrix, GitHub Release `v1.7.0`, floating `v1` tag sync, Discussion `#5` announcement, PyPI OIDC publish (`epic-operating-system==1.7.0`), and Official MCP Registry publish (`io.github.novaspivack/eos@1.7.0`) execute in GitHub Actions upon pushing annotated tag `v1.7.0`.

---

## v1.6.0 verification (Open-Source AI Software Factory Control Plane: Hybrid Anchor-and-Bridge Recall, Local Mechanical `wake_on:` Triggers, Role-Stack `eos bakeoff`, Multi-Repo `eos top --portfolio` & FinOps v2 OTLP/OpenCode/Devin, Wave-2 Clients & CI SHA Pinning, Wheel-Packaged `$0` Sim-Lab, Skeptic Consumer-E2E + Holdout Scenarios + Typed Personas, Discord-Style `#epic` Factory Rooms, 5 New Lean 4 Proof Modules & Live Chrome Visual UI QA)

Verified 2026-12-09 on macOS (Python 3.9.6 / pytest, PyYAML, Lean 4 `lake build` v4.36.0, TLA+ TLC, Live Headless Google Chrome `@2x` Visual QA across Desktop `1440×900` EN + Arabic RTL `ar` & Mobile `390×844`):

- **Full test suite:** `1,353 passed, 1 skipped` (`+157` new tests vs `v1.5.2` across `118` test files including `11` new `v1.6.0` test suites, `0` failures; the single skipped test is the optional legacy worktree adapter check):
  - **Hybrid Anchor-and-Bridge Recall (`tests/test_eos_recall_v160.py`, `16` tests):** Verifies pure-stdlib `framework/eos_recall.py`, dual-table FTS5 (`fts_public` / `fts_private`) zero-IDF/zero-snippet leakage, pre-BFS private vertex/edge stripping (zero `A(pub)->B(priv)->C(pub)` leaks), live `privacy_policy.yaml` re-evaluation without reindex, `0o600` + `O_NOFOLLOW` + symlink/sidecar guards, BM25 × 45-day exponential recency decay (with `standing: true`, active-card, and `--no-decay` exemptions), opt-in loopback-only Tier-2 embeddings (SSRF direct-IP pinning, zero 3xx redirects), `format_brief_recall_footer` (`<= 3` anchors, `<= 1` bridge, `<= 600` chars / `<= 8` lines, `<untrusted_recall_hit>` fencing), and zero static-export reads.
  - **Local Mechanical `wake_on:` Triggers (`tests/test_wake_on_triggers_v160.py`, `63` tests):** Verifies pure-stdlib `framework/eos_triggers.py`, strict mapping-only grammar (`date`, `epic_complete`, `card_done`, `git_tag`, `sentinel_ready`, `mode: any|all`, `snoozed_until`), `normalize_wake_on_for_hash()` excluding `snoozed_until`, all 32 states of `evaluate_wake_on_gate()` proving zero auto-execution without human confirmation, read-only passive surfacing, and `exclude_private` filtering.
  - **FinOps Parsers v2 (`tests/test_finops_otlp_v160.py`, `tests/test_finops_parsers.py`, `tests/test_finops_ledger.py`):** Verifies Antigravity `2.39.0+` dual opt-in OTLP (`ingest_otlp_jsonl` `256 KiB` pre-`json.loads` line cap + `127.0.0.1` `OtlpLoopbackServer` with per-boot `0o600` bearer token, `compare_digest`, `application/json`-only `415`, `512 KiB`/`500` spans/`60 req/s` limits, strict in-memory metric-only allowlist dropping prompts/tool args/emails), isolated read-only SQLite URI helper for OpenCode (preserving `.sqlite`/`.db` in `BINARY_LOG_SUFFIXES`), and Devin finite `--acus` + configurable `acu_usd` pricing.
  - **Role-Stack `eos bakeoff` & Worktree Lineage (`tests/test_eos_bakeoff_v160.py`):** Verifies `evaluate_bakeoff_dispatch_gate()`, zero-runner `eos bakeoff compare` + lean single-card `eos bakeoff run` in isolated `eos_worktree` worktrees from identical base SHAs, per-stack scrubbed runner env (stripping `GH_TOKEN`/`SSH_AUTH_SOCK`/cross-stack creds), `git mv --no-renames` protected-path & `owns_paths` discipline, privacy-scrubbed `1200×630` SVG + Markdown Scorecards, and optional `forked_from` lineage in `framework/eos_worktree.py`.
  - **CI Supply-Chain Hygiene & Dev-Only `pytest-xdist` (`tests/test_ci_sha_pinning_v160.py`):** Verifies 40-char SHA pinning on all third-party `uses:` across `.github/workflows/`, `actions/`, and `examples/ci/`, `sha256sum -c -` verification on pinned `elan-init.sh` and `mcp-publisher` downloads, dev-only `pytest-xdist>=3.6.0,<4` in `requirements-dev.txt` (zero new runtime deps in `pyproject.toml`), and `-n auto --dist loadfile` in `.github/workflows/ci.yml`.
  - **CLI, Skeptic Consumer-E2E Anti-Spoofing, Holdout Scenarios & Typed Personas (`tests/test_skeptic_e2e_and_cli_v160.py`):** Verifies `epic.py {recall,bakeoff,usage otlp-listen,sim-lab}`, `usage record --acus`, `Receipt Schema: v2` + `.eos-local/verify_receipts.jsonl` (`0o600`) mirror cross-check, trivial/no-op argv and `mocked_only_verification` detection, Holdout Scenario read-only path protection + `--holdout` verification + `git mv --no-renames` tamper detection, and Typed Agent Personas (`can_edit_code: false` fail-closed `claim` + PR proof enforcement).
  - **MCP (`20/36/38` + `effect_class`/`outcome_state`), Multi-Repo `eos top --portfolio` & `DOC-15`/`DOC-16` (`tests/test_eos_mcp.py`, `tests/test_top_portfolio_and_doctor_v160.py`):** Verifies `eos_recall_related` privacy/fencing, typed 5-class `effect_class` (`read|change|send|spend|irreversible`) and 5-state `outcome_state` (`done|refused|failed|cancelled|unknown`) across all `38` MCP tools, `14` `--client` presets (`zed`, `goose`, `amp`), `eos top --portfolio` read-only `eos_trust` inspection + `exclude_private` isolation + active-swarm pinning, and `DOC-15`/`DOC-16`.
  - **Wave-2 Clients, `eos_trust` Traps, Integration Recipes & `$0` Real-Process Sim-Lab (`tests/test_wave2_clients_and_trust_v160.py`, `tests/test_sim_lab_v160.py`, `tests/test_stranger_cli_e2e.py`):** Verifies `zed`/`goose`/`amp` presets + `.goosehints`/`.rules`/`.zed/settings.json`/`.amp/settings.json` trap scanners, `scripts/install.py` packaging of all 4 new runtime modules, Alook/Discord + The Harness/ACP + Factory/Jules/Repomix/DeepWiki/LangGraph recipes, wheel-packaged `epic.py sim-lab --json` (`5/5` real-process scenarios passing in `5.50s` for `$0.00` AI tokens), and Gate 3B Zero-Mock Stranger Real-CLI E2E (`4/4` PASS).
  - **Dashboard Multi-Repo APIs, `#epic` Factory Rooms, 14-Language RTL UI & Gate 2 Verifier Regressions (`tests/test_dashboard_v160.py`, `tests/test_verifier_r1_v160.py`, `tests/test_i18n_v110.py`, `tests/test_readme_and_quickstart.py`, `tests/test_eos_assistant.py`, `tests/test_ide_plugins_v120.py`):** Verifies `/api/recall`, `/api/wake-triggers`, `/api/card/wake`, `/api/card/snooze` (`replace_multiline_keys=frozenset({"wake_on"})`), `/api/bakeoffs`, `/api/board/post` `exclude_private` hardening, Discord-style `#epic` Factory Rooms, `1,828` localized keys across all `14` UI locales + RTL, all `13` manifests at `1.6.0`, `32` handbooks, `61` FAQs, `$0` local EOS Assistant, and all `14` `docs/i18n/` front-door translations at exact canonical SHA-256 parity.
- **Lean 4 Formal Proofs (`31` modules / `238` public theorems / `214` public `decide` theorems / `264` total theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added `5` auto-exported load-bearing proof modules (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `66` jobs PASS):
    - `formal/lean/EOSFormal/RecallPrivacyBridgeMatrix.lean` (`eos_recall.evaluate_recall_visibility_gate`).
    - `formal/lean/EOSFormal/RecallEmbeddingSsrfMatrix.lean` (`eos_recall.evaluate_recall_embedding_endpoint_gate`).
    - `formal/lean/EOSFormal/WakeOnTriggerGateMatrix.lean` (`eos_triggers.evaluate_wake_on_gate`).
    - `formal/lean/EOSFormal/BakeoffDispatchGateMatrix.lean` (`eos_bakeoff.evaluate_bakeoff_dispatch_gate`).
    - `formal/lean/EOSFormal/OtlpReceiverGateMatrix.lean` (`eos_finops_parsers.evaluate_otlp_receiver_gate`).
- **TLA+ / TLC Concurrency Model Checker (`scripts/run_tlc.py --require-tlc`):** All `5` models / `10` Fixed+Buggy configs PASS (`2,940,834` Fixed states PASS; all `5` Buggy configs caught expected safety violations).
- **Cold Cross-Model `@verifier` Audit (`gemini-4-neon-high`):** 3 cold audit rounds across all seams; remediated all `10` findings (`3 P0, 4 P1, 3 P2`) with real regression tests (`tests/test_verifier_r1_v160.py`); Round-3 cold audit stamped **`0 P0, 0 P1, 0 P2 — VERDICT: PASS`**.
- **Post-Fix Live Chrome `@2x` Visual UI QA & Showcase Deck:** Verified live `epic.py site serve --writable --port 8797` on realistic disposable `v1.6.0` fixture across Desktop `1440×900 @2x` (EN Recall 5-group Drawer + 1-line bridges, Kanban `wake_on:` Trigger chips, Board & Swarms Presence & `#epic` Factory Room, FinOps `1200×630` Bake-Off SVG Scorecard, Arabic RTL `<html dir="rtl" lang="ar">` zero raw keys) and Mobile `390×844` (`scrollWidth 390 === innerWidth 390`, `0px` horizontal overflow) with **`0` console errors, `0` page errors, and `0` HTTP 4xx/5xx responses**; visually inspected all `6` PNGs via `read_file` and archived in gitignored `internal/screenshots/EPIC_027_v160_software_factory_deck.html` (`git ls-files internal/` empty).
- **Static AST Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict --check-backlog` (`0/0`), `framework/epic.py doctor --no-global --strict`, `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, and `framework/epic.py validate --strict --epic specs/EPIC_027_V16` all passed.
- **Untested limits:** Local POSIX `flock` requirement and single-writer coordinated Markdown checkpoints remain unchanged; Tier-2 optional local embeddings require a user-configured loopback endpoint in `.eos-local/recall.yaml`; live GitHub Actions CI matrix, GitHub Release `v1.6.0`, floating `v1` tag sync, Discussion `#5` announcement, PyPI OIDC publish (`epic-operating-system==1.6.0`), and Official MCP Registry publish (`io.github.novaspivack/eos@1.6.0`) execute in GitHub Actions upon pushing annotated tag `v1.6.0`.

---

## v1.5.2 verification (Multi-Plane Security Audit, Cross-Seam Privacy Hardening, MCP Prompt Fencing & Correctness)

Verified 2026-12-09 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Lean 4 `lake build` v4.36.0, TLA+ TLC):

- **Full test suite:** `1,196 passed, 1 skipped` (`+31` new security audit & cross-seam regression tests vs `v1.5.1`, `0` failures):
  - `tests/test_security_audit_core_v152.py` (PASS): verifies structural `_is_broad_root_wildcard`, `Owned Files SHA-256` 1-commit waiver & deleted-owned-file fail-closed handling, `base=None` `HEAD~1..HEAD`/root PR proof diff, missing `evidence:` failure, `mutated_in_pr` warning, multi-epic `orchestrator_tick` (`applied_epics`), unified cross-model attribution + parent `allow_unknown_model_family: false` monotonicity, non-mutating unlocked board readers (`allow_repair=False`), monotonic `ack_human_attention`, `:nosid` disambiguation + `post_message` env `session_id` parity, `worktree gc` global-prune guard, unconditional parent realpath containment in `eos_diff.py`/`eos_rewind.py`, and TLS refcounted re-entrant `epic_lock`.
  - `tests/test_security_audit_ui_v152.py` (PASS): verifies strict `exclude_private` parity across snapshots, `/api/board*`, `/api/doc`, `_is_path_in_private_scope`, mutating card routes, `collect_chronology`, `control.checkins`/`resume_message`, post-filter `/api/board/archive` pagination, resolved worktree paths, `?repo=` `404 unknown_repo`, `_EPIC_INGEST_CACHE` `ev_sig`, Dashboard `worktreesRepo`/`finopsRepo` invalidation, RTL Kanban drag & widget Gantt fixes, `CSS.escape`, bounded `docCache`, `sanitizeEmbedBaseUrl` `https?://` allowlist, `eos_init` SSH port/HTTPS userinfo parsing, `eos_top` ANSI/overlay guards, `eos_replay` bounding, `eos_finops` `cache_write_per_1m` fallback, and HTTP `400` JSON `PrivacyPolicyError` handling in `/api/stream/{create,delete}`.
  - `tests/test_security_audit_sec_v152.py` (PASS): verifies `eos_doctor` `DOC-03`/`DOC-04` `--no-global` isolation & `DOC-09` unconditional checks, `eos_trust` external `.git` `gitdir:` boundary & lowercase Lean traps, `eos_mcp` `evaluate_mcp_resource_gate()` across `eos_ready`/`eos_card_read`/`eos_search`/`eos_get_card_dirty_diff`/`eos_board_snapshot`/`eos://board` plus peer metadata `<untrusted_peer_meta>` fencing (anti-breakout escaping, `from_user`/`user_handle` lookup, reservation `note`, `pause_reason`, `control.checkins`, and mixed vs. purely-private archive sanitization), `eos_sandbox` read-only `.eos-local` devcontainer mounts, `eos_security` case-insensitive protected paths & leading-wildcard rejection, `eos_privacy`/`install_global` symlink guards, `github_bridge`/`trackers` private card filtering + `missing_evidence_file` + phone/address/Luhn CC scrubbing, `actions/eos-proof-check` zero-SHA merge-base, and bounded fork-PR ZIP artifact extraction.
  - `tests/test_eos_assistant.py`, `tests/test_readme_and_quickstart.py`, `tests/test_ide_plugins_v120.py`: verifies `v1.5.2` across all `13` package/plugin manifests, `$0` local EOS Chat Assistant, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and all `14` `docs/i18n/` front-door translations at exact canonical SHA-256 parity.
- **Multi-Plane Security Audit & Cold Cross-Model `@verifier` Sign-Off:** 3-lane read-only audit (`audit-sec`, `audit-core`, `audit-ui`) followed by 3-worker remediation and 8 rounds of cold cross-model `@verifier` review (`gemini-4-neon-high`); final Round-8 cold audit stamped **`0 P0, 0 P1, 0 P2 — VERDICT: PASS`**.
- **Lean 4, TLA+ / TLC, Static Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `lake --dir formal/lean build` (`56` jobs, `26` modules / `200` public `decide` theorems, `0 sorry`, `0 axiom`), `scripts/run_tlc.py --require-tlc` (`5` models / `10` Fixed+Buggy configs, `2,940,834` Fixed states PASS, all `5` Buggy configs caught violations), `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict --check-backlog` (`0/0`), `framework/epic.py doctor --no-global --strict` (`0/0`), and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all passed.
- **Untested limits:** Same platform boundaries as `v1.5.1`; live GitHub Actions CI matrix, GitHub Release `v1.5.2`, floating `v1` tag sync, Discussion `#5` announcement, PyPI OIDC publish (`epic-operating-system==1.5.2`), and Official MCP Registry publish (`io.github.novaspivack/eos@1.5.2`) execute in GitHub Actions upon pushing annotated tag `v1.5.2`.

---

## v1.5.1 verification (Universal `Verified by EOS` Badges for Direct Pushes, GitHub Releases & `README.md`s)

Verified 2026-12-09 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Lean 4 `lake build` v4.36.0):

- **Full test suite:** `1,165 passed, 1 skipped` (`+2` new tests vs `v1.5.0`, `0` failures):
  - `tests/test_pr_proof_action_workflows.py` (`5/5` PASS): verifies `actions/eos-proof-check/action.yml` on `push` events (`env:`-bound `GH_EVENT_NAME`/`GH_EVENT_BEFORE`/`GH_SHA`, zero inline `${{ github.event.* }}` shell interpolation, `GITHUB_STEP_SUMMARY` output, fail-closed `fail_stale_or_invalid_evidence` on drifted owned-file push and `fail_no_linked_cards` on unlinked rogue push) and `push: branches: [main]` in `examples/ci/eos-pr-proof.yml`.
  - `tests/test_release_workflow.py` (PASS): verifies automated `Verified by EOS` badge and verification footer in `.github/workflows/release.yml` (`build_release_body()`).
  - `tests/test_eos_init_v150.py` & `tests/test_stranger_cli_e2e.py` (PASS): verifies offline `build_verified_badge_snippet()` HTTPS/SSH `origin` parsing (with `<owner>/<repo>` fallback) and live `README badge:` output in `eos init --yes --no-open`.
  - `tests/test_dashboard_pr_proof.py` (`5/5` PASS): verifies Dashboard `PR_PROOF_WORKFLOW_SNIPPET` in `framework/site_assets/app.js` matches `examples/ci/eos-pr-proof.yml` (`pull_request` + `push: branches: [main]`).
  - `tests/test_eos_assistant.py`, `tests/test_readme_and_quickstart.py`, `tests/test_ide_plugins_v120.py`: verifies `v1.5.1` across all `13` package/plugin manifests, `$0` local EOS Chat Assistant, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `31` operational handbooks, and all `14` `docs/i18n/` front-door translations at exact canonical SHA-256 parity.
- **Lean 4, Static Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `lake --dir formal/lean build` (`56` jobs, `26` modules / `200` public `decide` theorems, `0 sorry`, `0 axiom`), `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict --check-backlog` (`0/0`), and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all passed.
- **Untested limits:** Same platform boundaries as `v1.5.0`; live GitHub Actions `on: push` run, GitHub Release `v1.5.1`, floating `v1` tag sync, Discussion `#5` announcement, PyPI OIDC publish (`epic-operating-system==1.5.1`), and Official MCP Registry publish (`io.github.novaspivack/eos@1.5.1`) execute in GitHub Actions upon pushing annotated tag `v1.5.1`.

---

## v1.5.0 verification (Power Fleet Pack: Native Git Worktree Engine & IDE Interop, `eos rewind` Negative Memory, `eos top` Live Terminal Control Room & Empirical Multi-Agent FinOps Leaderboard, Opt-In Signed Commit Verification & Count-Only Diffstats, 12-Command Native `/eos*` Slash Command Pack, Dashboard Power Fleet UX Upgrades, Automated Tag Releases + Floating `@v1` Tag, Zero-Mock Stranger Real-CLI E2E, 4 New Lean 4 Modules, 5th TLA+ Model & Live Chrome Visual UI QA)

Verified 2026-12-09 on macOS (Python 3.9.6 / pytest, PyYAML, Lean 4 `lake build` v4.36.0, TLA+ TLC, Live Chrome Browser QA across Desktop `1440×900 @2x` EN + Arabic RTL `ar` & Mobile `390×844`):

- **Full test suite:** `1,163 passed, 1 skipped` (`+122` new tests vs `v1.4.0` across `11` new test files plus expanded regression suites; the single skipped test is the optional non-core legacy stub check):
  - **Native Git Worktree Engine, IDE Interop & `eos rewind` Negative Memory:** `tests/test_worktree_engine_v150.py`, `tests/test_rewind_engine_v150.py`, `tests/test_worktree_rewind_cli_v150.py`, `tests/test_worktree_rewind_chaos.py`, `tests/test_proof_signed_commits_v150.py` — verifies pure-stdlib `framework/eos_worktree.py` (retiring legacy `worktree_common`/`worktree_cap_check` stubs), external/sibling worktree containment fix (`card_worktree_path` + `_validate_worktree_arg`), IDE provider auto-discovery (`antigravity` incl. `swarm-*` branches, `claude-code`, `cursor`, `devin`, `eos`, `manual`), `--git-common-dir` primary `_eos/` authority across `set_status`/`verify`/`checkpoint`/`validate`, squash-merge-safe release gate with Git `< 2.38` fallback, non-destructive `worktree gc --dry-run | --confirm`, `framework/eos_rewind.py` (`refs/eos/pre-claim/...`, safe pre-claim untracked-file manifest never running blind `git clean`, `0o600` `.eos-local/attempts/` archive-before-reset, secret-redacted `## Prior Attempt Summary (Do Not Repeat)` Negative Memory, secret-safe count-only 1-line `diffstat: N files changed, +X/-Y`), and opt-in GPG/SSH commit signature verification (`security.require_signed_commits` / `pr_proof.require_signed_commits`) + `Owned Files SHA-256` 1-commit PR HEAD-drift fix.
  - **`eos top` Terminal Control Room & Empirical Multi-Agent FinOps Leaderboard:** `tests/test_finops_ledger_v150.py`, `tests/test_finops_parsers_v150.py`, `tests/test_eos_top_v150.py`, `tests/test_top_finops_chaos.py`, `tests/test_mcp_doctor_v150.py` — verifies `framework/eos_finops.py`, additive `eos_device.record_usage_event()` v2 + durable `.eos-local/finops_rollup.json` archive + `.eos-local/pricing.json` / `~/.eos/pricing.json` overrides (`DEFAULT_PRICING_FALLBACK` flagged explicitly), `framework/eos_finops_parsers.py` v1 (opt-in Claude Code + Codex JSONL + explicit `eos usage record`), pure-stdlib `framework/eos_top.py` (`curses` + VT100 + `--once --json`/`--plain`/`--status-line`, `stat()`-gated, `sanitize_terminal_text()`, 1-keystroke `p`/`r`/`d`/`l`/`q` + 1-line `m` prompt/CLI handoff), MCP `37` tools (`19` readonly / `35` cos / `37` full, adding `eos_worktree_status`, `eos_rewind_card`, `eos_finops_leaderboard`, `eos_top_snapshot`, `eos_get_card_attempts`) + `8` `eos://` resources (adding `eos://finops`), `DOC-08` upgrade, `DOC-13` self-referenced tag check, and `DOC-15`.
  - **Dashboard Power Fleet UX, 14-Language RTL UI & Live Local APIs:** `tests/test_dashboard_worktree_finops_v150.py`, `tests/test_dashboard_ux_v150.py`, `tests/test_i18n_v110.py` — verifies Worktree Health & IDE Interop panel + Dry-Run GC preview, Card Inspector `Attempts & Negative Memory` + `Dirty Worktree Diff`, FinOps Leaderboard tab, local-only upgrade/reload banners + default-OFF opt-in `POST /api/check-updates`, calm non-pulsing held/idle cards & held exclusion from `Actively Claimed by Agents`, Live Swarm epic sorting/badge, `Latest #` & `Jump to Now`, Overview `Active Epics Progress & Remaining Tasks`, Local-TZ Gantt with real execution timestamps & multi-epic labels, `'Agent'` color-mode `display_agent` + pill/edge spacing, and `1,768` keys across all `14` UI locales (including Arabic & Hebrew RTL).
  - **Zero-Mock Stranger Real-CLI E2E (Gate 3B), 12-Command `/eos*` Slash Pack, Release Automation & Canonical Docs:** `tests/test_stranger_cli_e2e.py` (`4/4` PASS — literal first-time-user subprocess workflows with zero hand-crafted fixtures), `tests/test_ide_plugins_v120.py`, `tests/test_readme_and_quickstart.py`, `tests/test_eos_assistant.py`, `tests/test_v120_formal_and_fuzz.py`, `tests/test_release_workflow_v150.py` — verifies all `12` native `/eos*` slash commands across Antigravity, Claude Code, Cursor, and OpenCode plugins + `install_plugin.py`, tag-triggered `.github/workflows/release.yml` (Latest GitHub Release + floating `v1` tag + Discussion `#5` announcement + `workflow_run` PyPI & Official MCP Registry chain), `31` operational handbooks, `56` FAQs, `$0` local EOS Chat Assistant `v1.5.0` accuracy, and all `14` `docs/i18n/` front-door translations at exact canonical SHA-256 parity.
- **Lean 4 Formal Proofs (`26` modules / `200` public machine-checked `decide` theorems, `226` total theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added `4` auto-exported load-bearing proof modules (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `56` jobs PASS):
    - `formal/lean/EOSFormal/WorktreeReleaseGateMatrix.lean` (`eos_worktree.evaluate_worktree_release_gate`).
    - `formal/lean/EOSFormal/RewindGateMatrix.lean` (`eos_rewind.evaluate_rewind_gate`).
    - `formal/lean/EOSFormal/TopControlGateMatrix.lean` (`eos_top.evaluate_top_control_gate`).
    - `formal/lean/EOSFormal/FinopsAttributionGateMatrix.lean` (`eos_finops.evaluate_finops_attribution_gate`).
- **TLA+ / TLC Concurrency Model Checker (`python3 scripts/run_tlc.py --require-tlc`):** All `5` models / `10` configs PASS (`2,940,834` total Fixed states; added `formal/tla/EOSWorktreeRewind.tla` — `6,307` Fixed states PASS, Buggy config caught `ArchiveBeforeReset` violation in `93` states; all `5` Buggy configs caught expected safety violations).
- **Multi-Plane Cross-Seam Bug Hunt & Cold Cross-Model `@verifier` Audit:** Remediated all `10` findings across 2 audit rounds with regression tests; final cold `@verifier` (Gemini 4 Neon High) stamped **`0 P0, 0 P1, 0 P2 — VERDICT: PASS`**.
- **Post-Fix Live Chrome Visual UI QA & Showcase Deck:** Verified live `epic.py site serve --writable` on disposable `v1.5.0` fixture (ephemeral port `8799`, terminated immediately post-capture) across Desktop `1440×900 @2x` (EN Overview calm held cards & Live Swarm badge, Worktree Health & Dry-Run GC Preview, Local-TZ Gantt in `'Agent'` mode, Card Inspector Dirty Diff + expanded Attempts & Negative Memory, FinOps Leaderboard with verified cards & rework cost, Settings Opt-In Release Checker, Arabic RTL `<html dir="rtl" lang="ar">`) and Mobile `390×844` with **`0` console errors, `0` page errors, `0` HTTP 4xx/5xx responses, and `0px` horizontal overflow**; archived 8 verified `@2x` PNGs in gitignored `internal/screenshots/EPIC_024_023_v150_power_fleet_deck.html` (`git ls-files internal/screenshots/` empty).
- **Static AST Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py` (including self-referenced GitHub Action tag ratchet, ANSI escape hygiene, FinOps/worktree/rewind ratchets, 14-locale UI parity, and 14-file front-door SHA-256 sync), `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict --check-backlog` (`0/0`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, `framework/epic.py validate --strict` on `EPIC_018_DOC`, `EPIC_024_WKT`, and `EPIC_023_TOP`, and `framework/epic.py doctor --strict` (after Gate 6 global & plugin upgrade to `v1.5.0`) all passed.
- **Untested limits:** Local POSIX `flock` requirement and single-writer coordinated Markdown checkpoints remain unchanged; `eos_finops_parsers.py` v1 scopes opt-in local log ingestion to Claude Code + Codex JSONL + explicit `eos usage record` (OpenCode SQLite & Antigravity `.pb` deferred); live GitHub Release, floating `v1` tag sync, Discussion `#5` announcement, PyPI OIDC publish (`epic-operating-system==1.5.0`), and Official MCP Registry publish (`io.github.novaspivack/eos@1.5.0`) execute in GitHub Actions upon pushing annotated tag `v1.5.0`.

---

## v1.4.0 verification (EOS Proof Packets & 5-Line Verified-by-EOS GitHub PR Gate, 10-Second `uvx`/`eos init` Onboarding & Zero-CDN `eos replay` Build Movies, Mechanical Cross-Model `Writer != Auditor` Gate, Universal Agent Ecosystem Wave 1 + Privacy-Filtered MCP Resources + Offline Observability Intake, Active Epics / Paused Dashboard UX, 5 New Lean 4 Proof Modules & Live Chrome Visual UI QA)

Verified 2026-12-08 on macOS (Python 3.9.6 / pytest, PyYAML, Lean 4 `lake build` v4.36.0, TLA+ TLC, Live Chrome Browser QA across Desktop `1440×900` EN + Arabic RTL & Mobile `390×844`):

- **Full test suite:** `1,041 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration; `+126` new tests vs `v1.3.2` across `17` new test files plus expanded regression suites):
  - **EOS Proof Packets & GitHub PR Gate:** `tests/test_pr_proof_gate.py` (`11` tests), `tests/test_pr_proof_cli_mcp.py` (`4` tests), `tests/test_pr_proof_action_workflows.py` (`4` tests), `tests/test_dashboard_pr_proof.py` (`5` tests), `tests/test_pr_proof_chaos_fuzz.py` (`5` tests) — verifies `framework/eos_proof.py` (`evaluate_pr_proof_gate()` 256-state matrix, `owns_paths` blast radius, non-bypassable `security.protected_paths`, SHA-256 `verify-*.log` receipts, post-verify `Git HEAD` drift, PR-mutated receipt rejection, private-path scrubbing), core `epic.py check-pr --strict` & `epic.py gh check-pr --strict`, MCP `eos_check_pr_proof`, composite `actions/eos-proof-check/action.yml`, 5-line reusable workflow `.github/workflows/eos-pr-proof-reusable.yml`, safe two-stage `workflow_run` fork-PR commenter (`examples/ci/eos-pr-proof-fork-comment.yml`), `DOC-13`, and 14-language Dashboard PR Proof Readiness panel.
  - **10-Second Onboarding (`eos init`) & Zero-CDN Animated Build Replays (`eos replay`):** `tests/test_eos_init_v150.py` (`10` tests), `tests/test_onb_cli_integration_v150.py` (`7` tests), `tests/test_eos_replay_v150.py` (`12` tests), `tests/test_dashboard_onb_v150.py` (`4` tests), `tests/test_onb_chaos_fuzz.py` (`5` tests) — verifies wheel-safe `framework/eos_clients.py` + `eos_pkg/_instructions`, `framework/eos_init.py` (default read-only X-Ray with `--scan-todos` strictly opt-in, reversible `<!-- eos:start -->` markers, `--dry-run`, `--trial`, `--uninstall`, interactive Cross-Model opt-in), `DOC-14`, `framework/eos_replay.py` + `framework/site_assets/replay.html` (zero-CDN strict-CSP HTML + 1200×630 SVG card, zero `innerHTML`, private/ops/`.eos-local/`/email omission), and Dashboard Replay modal (`GET /api/replay/download`, `POST /api/replay/export` with Host/CSRF/writable/`?repo=` guards).
  - **Mechanical Cross-Model Adversarial Verification (`Writer != Auditor`):** `tests/test_cross_model_audit_gate.py` (`11` tests), `tests/test_cross_model_audit_chaos_fuzz.py` (`4` tests) — verifies default-OFF `skeptic.require_different_model_family: false`, 1-line opt-in `true`, Master/Parent Policy `locked_true` enforcement, `allowed_writer_models` / `allowed_auditor_models` / `recommended_pairings`, raw model ID preservation, stale `reviewer_model` clearing on reopen, and non-blocking `Same-Model Self-Audit` notice in Proof Packets.
  - **Universal Ecosystem Wave 1, Privacy-Filtered MCP Resources, Observability Intake & Doctor:** `tests/test_eco_mcp_presets_and_resources.py` (`4` tests), `tests/test_eco_plugins_and_sandbox.py` (`11` tests), `tests/test_eco_observability_intake.py` (`12` tests), `tests/test_doctor_v140.py` (`10` tests), `tests/test_eco_chaos_fuzz.py` (`5` tests) — verifies `opencode`, `cline`, `roo` (`11` `--client` presets + `install_plugin.py` + `DOC-10`), `openhands-cloud` container hints (isolated from `eos_trust` kernel sandbox checks), `eos://overview` privacy leak fix + `3` new privacy-filtered read-only resources (`eos://decisions`, `eos://proof-packets`, `eos://active-scope` — `7` total `eos://` resources), offline `sentry`/`datadog`/`ci-log` -> quarantined `BUG-*` intake (`modules/trackers/observability.py`), `DOC-13`/`DOC-14`, and Dashboard `Active Epics` auto-scope + `Paused (On Hold)` 14-language localization (`1,639` keys/locale).
  - **Canonical Docs, Assistant Knowledge, Rules & 8-Language Front Door:** `tests/test_readme_and_quickstart.py` (`8` tests), `tests/test_eos_assistant.py`, `tests/test_ide_plugins_v120.py`, `tests/test_direct_swarm_messaging_v110.py` (`15` tests), `tests/test_v120_formal_and_fuzz.py` — verified `v1.4.0` across all `13` manifests/plugins, `32` MCP tools (`16` readonly / `30` cos / `32` full), `$0` local EOS Chat Assistant `v1.4.0` accuracy, `50` FAQs, `26` handbooks, Sentinel-Chained Program Orchestrator rules, and all `14` `docs/i18n/` front-door translations at exact canonical SHA-256 parity.
- **Lean 4 Formal Proofs (`22` modules / `174` public machine-checked `decide` theorems, `192` total theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added `5` auto-exported load-bearing proof modules (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `48` jobs PASS):
    - `formal/lean/EOSFormal/CrossModelAuditGateMatrix.lean` (`8` public `decide` theorems + `2` bridge lemmas over `eos_orchestrator.evaluate_cross_model_audit_gate`).
    - `formal/lean/EOSFormal/PrProofGateMatrix.lean` (`9` public `decide` theorems + `4` bridge lemmas over `256` states of `eos_proof.evaluate_pr_proof_gate`).
    - `formal/lean/EOSFormal/InitSafetyGateMatrix.lean` (`7` public `decide` theorems over `eos_init.evaluate_init_safety_gate`).
    - `formal/lean/EOSFormal/ReplayExportFilterMatrix.lean` (`12` public `decide` theorems + `3` bridge lemmas over `eos_replay.evaluate_replay_export_gate`).
    - `formal/lean/EOSFormal/McpResourcePrivacyMatrix.lean` (`7` public `decide` theorems over `eos_mcp.evaluate_mcp_resource_gate`).
- **TLA+ / TLC Concurrency Model Checker (`python scripts/run_tlc.py`):** All `4` models / `8` configs PASS (`2,934,527` total Fixed states; all `4` Buggy configs caught expected safety violations).
- **Multi-Plane Cross-Seam Bug Hunt & Cold Cross-Model `@verifier` Audit:** Remediated all cross-seam findings across CLI, MCP, Dashboard API, Frontend JS, Static/Public Exporters, Wheel Packaging, GitHub Actions Workflows, Doctor, and Trust/Sandbox across 3 audit rounds; final cold `@verifier` audit returned **`0 P0, 0 P1, 0 P2 — VERDICT: PASS`**.
- **Post-Fix Live Chrome Visual UI QA & Showcase Deck:** Verified live `epic.py site serve --writable` across Desktop `1440×900 @2x` (EN Overview `Active Epics`, Export Replay modal + live SVG preview, GitHub Bridge PR Proof Readiness, Kanban `Paused (On Hold)`, Card Inspector `PR Proof: PASS`, Arabic RTL `<html dir="rtl" lang="ar">`), Mobile `390×844` (`0px` horizontal overflow), and standalone zero-CDN `replay.html` with **`0` console errors, `0` page errors, `0` unexpected 4xx/5xx responses, `0px` mobile overflow, and `0` secret leaks**; archived 8 verified post-fix PNGs in gitignored `internal/screenshots/EPIC_021_022_025_026_v140_viral_growth_deck.html` (`git ls-files internal/screenshots/` empty).
- **Static AST Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict --check-backlog` (`0/0`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, `framework/epic.py validate --strict` across all 4 release epics (`EPIC_021_PRF`, `EPIC_022_ONB`, `EPIC_025_ECO`, `EPIC_026_AUT`), and `framework/epic.py doctor --strict` (after upgrading `~/.eos/trusted/` + plugins to `v1.4.0`) all passed.
- **Untested limits:** Same platform boundaries as `v1.3.2` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement; live `python -m build` wheel packaging, `twine check`, isolated wheel install smoke test, PyPI OIDC upload, and Official MCP Registry publish execute in GitHub Actions upon publishing the `v1.4.0` GitHub Release).

---

## v1.3.2 verification (Strictly Private Stream & Card Leak-Prevention Guardrails, Reclaimed Dirty Worktree Diff Viewer across Dashboard/CLI/MCP, First-Class Cognition Devin Integration, Atomic Card Promotion & Cross-Epic Backlog Reconciliation, Mandatory Release Playbook, 3 New Lean 4 Proof Modules & Live Visual UI QA)

Verified 2026-12-08 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Lean 4 `lake build`, TLA+ TLC, Live Chrome Browser QA across Desktop `1440×900` EN + Arabic RTL & Mobile `390×844`):

- **Full test suite:** `915 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration; `+68` new tests vs `v1.3.1`):
  - `tests/test_privacy_guardrails_v140.py` (`15` tests): Verifies `framework/eos_privacy.py` (`evaluate_card_privacy_gate()` exhaustive matrix, fail-closed write-time/edit-time/quick-add/blueprint refusal for untracked/tracked/unignored private streams and `visibility: private` cards, symlink-safe physical `epic.py privacy move` with dual-epic re-render, `epic.py check-privacy --strict`, optional `.git/hooks/pre-commit` installer `epic.py privacy install-hook`, `DOC-11`, and card-level `visibility: private` stripping across `site_snapshot()`, static builds, and `export_public_progress()`).
  - `tests/test_reclaimed_dirty_diff_v140.py` (`9` tests): Verifies `framework/eos_diff.py` (`evaluate_dirty_diff_gate()`, bounded secret-redacted worktree diff engine shielding `.env`/keys/secrets and redacting inline token patterns, local-only `.eos-local/reclaim-diffs/` snapshots with zero raw diff bytes in tracked `_eos/work/<ID>.md`, `epic.py diff`, `epic.py reclaim --diff`, and MCP `eos_get_card_dirty_diff` with `<untrusted_diff>` fencing).
  - `tests/test_devin_integration_v140.py` (`6` tests): Verifies informational `devin-cloud` hints in `framework/eos_sandbox.py` (strictly isolated from `eos_trust.detect_sandbox_environment()` kernel checks), `--client devin` MCP preset in `framework/eos_mcp.py`, `examples/integrations/devin-eos-integration.md`, and offline cross-agent zero-collision demo `examples/collision-lab/devin_cross_agent_demo.py`.
  - `tests/test_backlog_promotion_v140.py` (`13` tests): Verifies `framework/eos_backlog.py` (`evaluate_backlog_promotion_gate()`, atomic sorted-lock `epic.py promote` preserving `visibility` and `promoted_from:` backlinks, MCP `eos_promote_card` honoring `check_peer_card_safety` and `auto_approve_dangerous`, and cross-epic backlog reconciliation in `stale --strict`, `stale --check-backlog`, `validate --strict`, and `DOC-12`).
  - `tests/test_dashboard_v140.py` (`10` tests): Verifies Dashboard `GET /api/card/dirty-diff`, `GET /api/privacy/streams`, `POST /api/card/move-to-private` (Host/CSRF/writable/`confirm is True`/`?repo=` multi-repo isolation + strict `exclude_private` refusal), `GET /api/doc` local `.eos-local/{streams,private}/` safe access (keeping secrets/snapshots `403`), Kanban private badges, collapsible local-only Dirty Worktree Diff drawer + `Unblock -> todo`, and 100% 14-language `i18n` parity (`1,572` keys/locale, RTL `ar`/`he`).
  - `tests/test_v140_chaos_fuzz.py` (`12` tests): Deterministic stdlib `random.Random` chaos/property fuzzing across privacy paths/symlinks, secret redaction & diff bounding, env-spoofing isolation, atomic promotion lock ordering, and Lean 17-module export sync.
  - `tests/test_eos_assistant.py`, `tests/test_readme_and_quickstart.py`, `tests/test_ide_plugins_v120.py`, `tests/test_eos_mcp.py`: Verified canonical `v1.3.2` version parity across all manifests/plugins, `31` MCP tools (`15` readonly / `29` cos / `31` full), `$0` local EOS Chat Assistant `v1.3.2` accuracy, `46` FAQs, and all 8 front-door languages (`README.md`, `QUICKSTART.md`, and all 14 `docs/i18n/` files with exact canonical SHA-256 sync).
- **Lean 4 Formal Proofs (`17` modules / `131` public machine-checked `decide` theorems, `140` total theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added 3 auto-exported load-bearing proof modules (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `38` jobs PASS):
    - `formal/lean/EOSFormal/CardPrivacyGateMatrix.lean` (`8` public `decide` theorems over `eos_privacy.evaluate_card_privacy_gate`).
    - `formal/lean/EOSFormal/DirtyDiffGateMatrix.lean` (`8` public `decide` theorems over `eos_diff.evaluate_dirty_diff_gate`).
    - `formal/lean/EOSFormal/BacklogPromotionGateMatrix.lean` (`8` public `decide` theorems over `eos_backlog.evaluate_backlog_promotion_gate`).
- **TLA+ / TLC Concurrency Model Checker (`python scripts/run_tlc.py`):** All `4` models / `8` configs PASS (`2,934,527` total Fixed states; all `4` Buggy configs caught expected safety violations).
- **Multi-Plane Cross-Seam Bug Hunt & Cold Cross-Model `@verifier` Audit:** Remediated all `4 P0`, `8 P1`, and `6 P2` cross-seam findings across CLI, MCP, Dashboard API, Frontend JS, Static/Public Exporters, Blueprints, and Zero-Trust core lists with regression tests; Round-2 cold `@verifier` audit returned **`0 P0, 0 P1, 0 P2 — VERDICT: PASS`**.
- **Post-Fix Live Visual UI QA & Showcase Deck:** Verified live `epic.py site serve --writable` across Desktop `1440×900` (EN + Arabic RTL `<html dir="rtl">` with LTR-isolated diffs) and Mobile `390×844` with **`0` console errors, `0` unexpected 4xx/5xx responses, `0px` mobile horizontal overflow, zero raw secrets in DOM, `200 OK` on moved private card docs, and single-toast dedup**; archived 8 verified post-fix PNGs in gitignored `internal/screenshots/EPIC_020_GRD_v132_privacy_diff_deck.html` (`git ls-files internal/screenshots/` empty).
- **Static AST Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py check-privacy --strict` (`0/0`), `framework/epic.py stale --strict` (`0 stale`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, `framework/epic.py validate --strict --epic specs/EPIC_020_GRD`, and `framework/epic.py doctor --strict` (after upgrading `~/.eos/trusted/` + plugins to `v1.3.2`) all passed.
- **Untested limits:** Same platform boundaries as `v1.3.1` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement; live PyPI wheel upload & Official MCP Registry publish execute on GitHub Actions upon publishing the `v1.3.2` GitHub Release).

---

## v1.3.1 verification (Official PyPI Package `epic-operating-system`, OIDC Trusted Publishing Workflow, Portable Agent Plugins v1.0.0 `plugins/agent-plugin/`, Strict Antigravity Marketplace Bundle & Official MCP Registry PyPI `server.json`)

Verified 2026-12-08 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Lean 4 export check):

- **Full test suite:** `847 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration; `+1` new test vs `v1.3.0`):
  - `tests/test_ide_plugins_v120.py`: Verifies `pyproject.toml` (`epic-operating-system` `1.3.1`, `eos` / `eos-mcp` scripts), `eos_pkg` zero-trust `sys.path` isolation (stripping `""`, `"."`, `cwd`, `--repo`, and `<repo>/eos`) and `python -m eos_pkg --version`, strict Antigravity Marketplace bundle (`plugins/antigravity-eos/README.md` + official-schema-only `plugin.json`), configuration-only Portable Agent Plugins v1.0.0 bundle (`plugins/agent-plugin/` with `https://agent-plugins.org/schemas/1.0.0/{plugin,mcp}.schema.json`, bare `"command": "eos"`, valid `skills/eos-workflow/SKILL.md`, Rule 13 `README.md`, and zero `.py` files), live-schema `examples/integrations/hermes-plugin-catalog-eos.yaml` (`sha`, `title`, `maintainer`, `requires_hermes`, `capabilities`, `subdir: plugins/agent-plugin`), `server.json` (`registryType: "pypi"`, `identifier: "epic-operating-system"`, `runtimeHint: "uvx"`), and `<!-- mcp-name: io.github.novaspivack/eos -->` in `README.md`.
  - `tests/test_eos_assistant.py` & `tests/test_readme_and_quickstart.py`: Verifies `EOS_VERSION == "1.3.1"`, `EOS_ASSISTANT_KNOWLEDGE.md` parity, local `$0` EOS Chat Assistant `v1.3.1` responses, and all 8 front-door languages (`README.md`, `QUICKSTART.md`, and all 14 `docs/i18n/` files with exact canonical SHA-256 sync).
- **Static AST, All-Language UI & Front-Door i18n Ratchets, Lean Export & Strict CLI Gates:** `scripts/check_eos_invariants.py` (OK), `scripts/export_eos_tables_to_lean.py --check` (OK; 14 Lean 4 modules / 107 public `decide` theorems), `epic.py check-rules --strict` (`0/0/0`), `epic.py stale --strict` (`0 stale`), `epic.py validate --strict --epic examples/EPIC_001_DEM` (OK).
- **Untested limits:** Same platform boundaries as `v1.3.0`; actual wheel build (`python -m build`), `twine check`, isolated wheel install smoke test (`eos --version` + `eos-mcp --profile readonly` JSON-RPC `initialize`), and OIDC PyPI publish run in `.github/workflows/publish-pypi.yml` on GitHub Actions upon publishing the `v1.3.1` GitHub Release.

---

## v1.3.0 verification (Selective Tracker & CRM Working-Set Bridge `modules/trackers/`, Conversation Forking Safety `ForkedSessionError`, Transcript Retry-Loop Stall Detection `reclaim.retry_loop_threshold`, 6-Ecosystem Marketplace Plugin Wrappers + Antigravity `PreInvocation` Auto-Directive Push Hook, Dynamic All-Language UI i18n Ratchet & 3 New Lean 4 Proof Modules)

Verified 2026-12-08 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Lean 4 `lake build`, TLA+ TLC):

- **Full test suite:** `846 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration; `+50` new tests vs `v1.2.1`):
  - `tests/test_trackers_bridge_v130.py`: Verifies all 6 provider normalizers (`jira` incl. ADF, `linear`, `trello`, `notion`, `salesforce`, `generic`), `evaluate_tracker_import_gate()` fail-closed verdict precedence, `--limit 25` / `100` hard cap rejection, `<= 4096` thin-card bounds, `<untrusted_external>` + reserved-heading neutralization, idempotent `external_refs` dedup + `status_drift`, fail-closed PII & secret blocking (public tracked streams vs. untracked gitignored private streams with `--allow-pii-private`), `export-status` with real `epic.py verify` receipts, `validate()`, and `site_snapshot()` private-stream exclusion.
  - `tests/test_conversation_fork_safety_v130.py`: Verifies the exhaustive 64-case `evaluate_forked_session_gate()` truth table, `ForkedSessionError(EosError)` CLI exit code `2` on `claim` re-claim/expand and `release`, matching-session and legacy sessionless compatibility, `reclaim` recovery + stale `session_id` clearing, `.eos-board/presence.json` multi-session `sid:` tags, and Fork-Aware rule parity across `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, and `plugins/antigravity-eos/skills/eos-workflow/SKILL.md`.
  - `tests/test_retry_loop_stall_v130.py`: Verifies the 16-case `evaluate_retry_loop_stall_gate()` truth table, bounded `64 KB` local JSONL tail inspection across separate-line (Antigravity/Claude) and single-line (Codex/generic) tool/command events, streak reset on success (`is_error: false` guard included) or distinct failures, `.pb`/malformed/`OSError` resilience, `assess_card_liveness()` override even while `pid_alive` is `True`, and end-to-end `sweep_stale_claims()`.
  - `tests/test_v130_formal_and_chaos.py`: Seeded `random.Random` chaos/property fuzzing across all 6 tracker providers, PII/secret injection, batch caps, prompt-injection fencing, forked-session sequences, randomized JSONL retry-loop transcripts, dynamic `check_dashboard_i18n_parity()` (15-locale positive + negative tests), Lean 14-module export parity, and `install.py --with-module trackers` E2E packaging.
  - `tests/test_ide_plugins_v120.py` & `tests/test_live_directive_push_v130.py`: Verifies all 6 Marketplace plugin bundles & manifests (Antigravity `$schema`/`author`/`hooks.json`/`hooks/eos_board_poll.py` pure-stdlib `PreInvocation` hook + `$PLUGIN_DATA` dedup, Nous Hermes `plugins/hermes-eos/` + catalog template, Claude Code `.claude-plugin/`, Cursor/Grok `.cursor-plugin/`, Codex/`skills.sh` `.agents/skills/eos-workflow/SKILL.md`, Official MCP Registry `server.json`), race-free `board ack --up-to <MSG-ID>`, unread coordinator/epic directive CLI banners on `claim`/`release`/`verify`/`checkpoint` (text + `--json`), and `board watch --epic --wake-on-message`.
  - `tests/test_eos_assistant.py` & `tests/test_readme_and_quickstart.py`: Verifies `EOS_VERSION == "1.3.0"`, `EOS_ASSISTANT_KNOWLEDGE.md` parity, local `$0` EOS Chat Assistant `v1.3.0` responses, and all 8 front-door languages (`README.md`, `QUICKSTART.md`, and all 14 `docs/i18n/` files with high-visibility flag-icon `> [!TIP]` switcher + 14-language UI note and exact canonical SHA-256 sync).
- **Lean 4 Formal Proofs (`14` modules / `107` public machine-checked `decide` theorems, `116` total theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added 3 auto-exported load-bearing proof modules (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `32` jobs PASS):
    - `formal/lean/EOSFormal/TrackerImportGateMatrix.lean` (`64` states, `9` `decide` theorems over `modules.trackers.bridge.evaluate_tracker_import_gate`).
    - `formal/lean/EOSFormal/ForkedSessionGateMatrix.lean` (`64` states, `7` `decide` theorems over `epic.evaluate_forked_session_gate`).
    - `formal/lean/EOSFormal/RetryLoopStallGateMatrix.lean` (`16` states, `5` `decide` theorems over `epic.evaluate_retry_loop_stall_gate`).
- **TLA+ / TLC Concurrency Model Checker:** `4` models / `8` configs (`4` Fixed PASS — including `2,922,408` states on `EOSControlSync_Fixed.cfg` — and `4` Buggy expected-FAIL counterexamples).
- **Static AST, Dynamic All-Language UI i18n Ratchets & Strict CLI Gates:** `scripts/check_eos_invariants.py` (including strict AST zero-network import ban across `modules/trackers/*.py`, dynamic `check_dashboard_i18n_parity()` reading `framework/site_assets/i18n/locales.json` + `KNOWN_MODULES` across all 14 current UI languages and any future locales, and 14-file front-door SHA-256 sync), `epic.py check-rules --strict` (`0/0/0`), `epic.py stale --strict` (`0 stale`), `epic.py validate --strict --epic examples/EPIC_001_DEM`, `epic.py validate --strict --epic specs/EPIC_019_TRK`, and cold `@verifier` (`0 P0`, `0 P1`, `0 P2`) all passed.
- **Untested limits:** Same platform boundaries as `v1.2.1` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement; third-party Marketplace submissions and live third-party IDE reloads verified via schema/unit tests against isolated `tmp_path` homes rather than live marketplace uploads).

---

## v1.2.1 verification (Multi-Language Front-Door Docs in 7 Top Global Developer Languages + Multi-IDE Plugin Staleness Detection `DOC-10` & 1-Command Upgrade)

Verified 2026-12-08 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, pure-stdlib Python 3.15 check for `install_plugin.py`, Lean 4 `lake build`):

- **Full test suite:** `796 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration; `+6` new tests vs `v1.2.0`):
  - `tests/test_readme_and_quickstart.py` (`8` tests): Verifies canonical `README.md` and `QUICKSTART.md` plus all **14 front-door localized files** (`docs/i18n/{README,QUICKSTART}.{zh-CN,ja,ko,es,pt-BR,de,fr}.md`) for exact `<!-- eos-i18n-source-sha256: ... -->` parity, top language bar cross-links, all relative paths & cross-file `#anchors`, all Unicode internal `#anchor` slugs (`_github_slug`), balanced code fences, `250+` parsed fenced CLI commands (`epic.build_parser()` with all 6 optional modules), all 12 demo screenshots, and negative-case drift / BiDi Trojan Source (`U+202E`) / leaked internal epic/idea ID detection.
  - `tests/test_ide_plugins_v120.py` (`14` tests) & `tests/test_doctor_and_upgrade_hygiene.py` (`11` tests): Verifies `.eos-plugin.json` version stamps across `claude`/`cursor`/`codex` alongside Antigravity `plugin.json`, `detect_installed_plugins()` (stamped, legacy un-stamped fallback, symlink rejection, non-UTF-8 resilience), fail-closed `--target all` without `--upgrade` or with `--prefix`, selective `--target all --upgrade` (never creating unused IDE directories or clobbering user files), `DOC-10` (`stale_ide_plugin`) semver comparison (catching older/un-stamped plugins while staying clean on newer `v9.9.9` plugins and `--no-global`), and `scripts/install_global.py --upgrade --upgrade-plugins` (`--dry-run`, live upgrade, and multi-IDE `_audit_global_rules_and_plugins()`).
- **Lean 4 Formal Proofs & Static Ratchets:** `scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` (`26` jobs PASS; `11` modules / `86` public machine-checked `decide` theorems, `0 sorry`, `0 axiom`), and `scripts/check_eos_invariants.py` (including new `check_i18n_frontdoor_sync` SHA-256, BiDi Trojan Source, and leaked-ID ratchets) exit `0`.
- **Strict CLI, Global Hygiene & Cold `@verifier` Audit:** `framework/epic.py check-rules --strict` (`0/0/0`), `framework/epic.py stale --strict` (`0 stale`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` (OK), `framework/epic.py validate --strict --epic specs/EPIC_018_DOC` (OK), maintainer `framework/epic.py doctor --strict` (with global checks enabled after upgrading `~/.eos/trusted/` to `v1.2.1`), and cold independent `@verifier` (`0 P0`, `0 P1`, `0 P2`) all passed.
- **Untested limits:** Same platform boundaries as `v1.2.0` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement; IDE plugin installers verified against isolated `tmp_path` homes rather than live third-party IDE reloads).

---

## v1.2.0 verification (Universal Ecosystem Bridges: Signed Outbound Webhooks + `repository_dispatch` Intake, Official Antigravity & Multi-IDE Plugin Bundle, Optional `github_bridge` Module, Two-Way Mobile Approval Relay / Linear / Jira / OpenResearch Handbooks, 2 New Lean 4 Proof Modules, Doctor `DOC-09`, Portfolio Placeholder Label Fix & Dual-License `CLA.md`)

Verified 2026-12-08 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Lean 4 `lake build`, TLA+ TLC):

- **Full test suite:** `790 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration; `+99` new tests vs `v1.1.0`):
  - `tests/test_webhooks_v120.py` (`62` tests): SSRF blocking (non-`https://`, embedded credentials, loopback, RFC1918 private, link-local / cloud metadata `169.254.169.254` & `fe80::1`, IPv4-mapped IPv6 `::ffff:127.0.0.1`, 6to4, Teredo, non-canonical IPv4, DNS private resolution, SSRF redirect blocking), `allow_private=True` opt-in, HMAC-SHA256 signing (`X-EOS-Signature-256`), all 5 payload formats (`generic`/`zapier`/`ifttt`/`slack`/`discord`), URL redaction, dry-run, fail-safe error isolation (including symlinked log & non-JSON metadata), zero network calls when unconfigured, `0600` log permissions, and mock `ThreadingHTTPServer` delivery.
  - `tests/test_ide_plugins_v120.py` (`10` tests): Antigravity plugin manifest (`plugin.json` v1.2.0), `mcp_config.json`, standalone SVG hygiene, `check-rules --strict` compatibility of `plugins/antigravity-eos/rules/AGENTS.md`, pure-stdlib `scripts/install_plugin.py` dry-run/install/no-overwrite/upgrade/`--json` flows across all 4 targets (`antigravity`, `claude`, `cursor`, `codex`) in `tmp_path`, and zero machine-local paths.
  - `tests/test_github_bridge_and_intake_v120.py` (`9` tests): YAML & security invariants of `examples/ci/eos-intake.yml` and `examples/ci/eos-github-bridge.yml` (job-scoped concurrency & least-privilege permissions, zero `${{ github.event.* }}` shell interpolation, `github-actions[bot]` PR comment filter, zero `git add -A`), embedded `eos-intake.yml` `card`/`inbox`/`snapshot` execution with EOS heading neutralization & `multi_user` non-auto-approval, `modules/github_bridge/` (`gh import-issue`, idempotent dedup, `<untrusted_external>` fencing, `gh format-pr-comment` with `evidence_hashes` & `verify` receipts, `gh sync-plan` all 4 buckets, `validate`, `site_snapshot`).
  - `tests/test_notify_cli_and_hooks_v120.py` (`16` tests): `epic.py notify status|test|send --dry-run --json`, config-error stderr reporting, automatic non-blocking lifecycle hooks on `board pause`/`resume`/`inbox add`/`sentinel set READY`/`CardBudgetExceededError`/`orchestrator_tick`, MCP `eos_notify_status` across `readonly` (`14`), `cos` (`27`), and `full` (`29`) profiles, and `install.py --with-module github_bridge` + `install_global.py` packaging end-to-end.
  - `tests/test_v120_formal_and_fuzz.py` (`10` tests): `1,670+` seeded chaos-fuzzing trials across webhook SSRF/redaction/HMAC and `github_bridge` prompt-injection fencing, Doctor `DOC-09` tracked-webhook error & broad-permission warning, `install_global.py` stale-global-rule & plugin version audit, Portfolio/snapshot placeholder `example-project` → folder-name fallback, and upgraded `$0` local EOS Chat Assistant (`framework/eos_control.py`).
- **Lean 4 Formal Proofs (`11` modules / `86` public machine-checked `decide` theorems, `0 sorry`, `0 axiom`, zero Mathlib):**
  - Added 2 new auto-exported load-bearing proof modules (`scripts/export_eos_tables_to_lean.py --check` exit `0`, `lake --dir formal/lean build` `26` jobs PASS):
    - `formal/lean/EOSFormal/WebhookSsrfMatrix.lean` (`140` finite states, `6` `decide` theorems over `eos_webhooks.evaluate_webhook_url_policy`).
    - `formal/lean/EOSFormal/SkepticDoneGateMatrix.lean` (`32` finite states, `6` `decide` theorems over `eos_orchestrator.evaluate_skeptic_done_gate`).
- **TLA+ / TLC Concurrency Model Checker (`python scripts/run_tlc.py`):** All `4` models / `8` configs PASS (`EOSClaimReorder` `11,448` states PASS / Buggy `22` states; `EOSControlSync` `2,922,408` states PASS / Buggy `1,824` states; `EOSCommunityApplicationFlow` `401` states PASS / Buggy `192` states; `EOSPortfolioCsrfIsolation` `270` states PASS / Buggy `39` states).
- **Static AST Ratchets, Strict CLI Checks & Cold `@verifier` Audit:** `scripts/check_eos_invariants.py` (including new SSRF opener, offline `github_bridge`, tracked `webhooks.yaml`, and root `AGENTS.md`/`CLA.md`/`CONTRIBUTING.md`/`SECURITY.md` hygiene ratchets), `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, `framework/epic.py doctor --no-global --strict`, maintainer `framework/epic.py doctor --strict` (with global checks enabled, zero stale global rule warnings after upgrading `~/.eos/trusted/` to `v1.2.0`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, `framework/epic.py validate --strict --epic specs/EPIC_017_ECO`, and cold independent `@verifier` audit (`0 P0`, `0 P1`, `0 P2`) all passed.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement; external webhook delivery tested against local `ThreadingHTTPServer` and monkeypatched openers rather than live third-party SaaS endpoints).

---

## v1.1.0 verification (14-Language Dashboard Localization + Full RTL, Multi-Monitor Pop-Out Tabs, Direct-to-Live-Swarm Messaging, `board watch --wake-on-message`, Program Orchestrator & Autonomous Bot Fleet Handbooks, Agent Permissions & Solo Dedup)

Verified 2026-12-07 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Node.js v24.12.0, Headless Chrome Playwright `1440×900 @2x`):

- **Full test suite:** `691 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration).
  - Adds `11` dedicated tests in `tests/test_i18n_v110.py` covering 14-locale `locales.json` metadata (`ar`/`he` RTL, 12 LTR), 100% sorted key + `{placeholder}` parity across all 14 `<code >.json` catalogs (`1,525` keys each, 0 missing/extra/empty), 100% `index.html` `data-i18n*` + `app.js` `t(...)` key coverage, `>= 90%` translation coverage per non-`en` locale + `94.5%` `zh` vs `zh-TW` distinction, zero BiDi Trojan Source chars / CDN URLs / machine-local paths, live HTTP `/api/i18n/<locale>.json` `200`/`ETag`/`304`/`404` traversal/allowlist security, offline `site build` inline `window.__EOS_I18N_BUNDLES__` safe `<\/` escaping, Node runtime execution (`__EOS_I18N_API__`, `setLocale`, always-on Settings switcher with `settings_api: false`, `__EOS_POPOUT_API__` allowlist + loop-safe `BroadcastChannel` dedup, zero-`innerHTML` 14-locale `eos-widget.js`), and `scripts/install.py` + `scripts/install_global.py` manifest SHA-256 packaging.
  - Adds `15` dedicated tests in `tests/test_direct_swarm_messaging_v110.py` covering `board post --to-epic` / `--allow-offline` / `--json` (coordinator preference, single/multi-agent routing, path normalization, sender exclusion, fail-closed offline guidance), pure-stdlib `os.stat()`-gated `board watch --wake-on-message` (exit `12` `NEW_BOARD_MESSAGE` sync & async, self/acked filtering, `0` timeout, pause transition), multiline YAML `owns_paths:` `claim_epoch` insertion fix, solo Team Members deduplication across `eos_board.py` + `app.js`, Pop-Out & `BroadcastChannel` sync, and rules/handbooks/`AGENT_PERMISSIONS.md` coverage.
- **Live Headless Chrome `1440×900 @2x` Visual QA:** Verified `11` live captures + offline `file://` static build across `en`, `de`, `ja`, `ar` (RTL Light & Dark), and `he` (RTL Light & Dark) covering Overview, Progress Map, Settings Language Switcher (`14` options), Kanban, Epics & Specs, EOS Chat drawer, Board & Swarms (`1 person(s) · solo`), and Multi-Monitor Pop-Out window (`?popout=kanban#kanban`, `body.eos-popout` slim header + `↙ Dock Back`) with **`0` console errors, `0` page errors, and `0px` horizontal overflow**; final verified captures packaged in gitignored `internal/screenshots/EPIC_016_I18_i18n_v110_deck.html`.
- **Static AST, Lean export sync, cold verifier & strict CLI checks:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, `framework/epic.py doctor --no-global --strict` (after upgrading `~/.eos/trusted/` to `v1.1.0`), `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, and cold independent `@cold-verifier` audit (`0 P0`, `0 P1`, `0 P2`) all passed.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.11 verification (Anti-Fake-`done` Hardening: Anti-Laundering `done -> done`, Master-Locked `--skip-skeptic`, `epic.py verify` Receipts & `skeptic.require_evidence_files`)

Verified 2026-12-07 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML):

- **Full test suite:** `665 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration).
  - Adds `8` dedicated regression tests in `tests/test_v1011_anti_fake_done.py` covering:
    - Anti-laundering on `done -> done` transitions (`epic.py status <ID> done` preserves existing pinned `evidence_hashes` on both edited and deleted evidence files so `stale --strict` continues to exit `1`), plus explicit `--rehash-evidence` and `stale --backfill --rehash` logging `[EVIDENCE REHASHED: ...]` audibly in `## History`.
    - `--skip-skeptic` auditing on repo-level opt-in (`[SKEPTIC QA SKIPPED]` in `## Comments` + `stderr` warning) and fail-closed refusal (`skip_skeptic_denied` + immediate reopen to `todo`) whenever `skeptic.auto_on_done: true` is locked by Master or Parent Policy (`upstream_locked_true`).
    - Real command-receipt runner (`epic.py verify <ID> --epic <DIR> -- <CMD...>`) writing tamper-evident `EOS Verification Receipt` logs (`Git HEAD`, command, UTC timestamps, duration, `Status: PASS|FAIL|TIMEOUT`, real `Exit Code`, bounded `STDOUT`/`STDERR`), attaching to `card.evidence:`, pinning SHA-256 on `done`, failing `stale --strict` on tampering, returning non-zero exit codes on failure, and rejecting non-zero receipts in Skeptic QA (`failed_verification_receipt`).
    - Monotonic `skeptic.require_evidence_files: true` blocking prose-only summaries (`missing_evidence_files`) and accepting fresh hashed local evidence / `epic.py verify` receipts.
- **Static AST, Lean export sync & strict CLI checks:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, `framework/epic.py doctor --no-global --strict`, and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.10 verification (Git Worktree Discipline Rules & `DOC-08` Unmerged-Worktree Doctor Guard)

Verified 2026-12-07 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML):

- **Full test suite:** `657 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration).
  - Adds `test_doctor_doc08_detects_unmerged_and_dirty_linked_worktrees_and_rules_document_workflow` in `tests/test_doctor_and_upgrade_hygiene.py` verifying zero false positives on clean repos, `DOC-08` warning on linked worktrees with unmerged commits or dirty files, clearing once merged & clean, and presence of the 5-step Git Worktree Discipline in `instructions/EOS_AGENT_RULES.md`.
- **Static AST, Lean export sync & strict CLI checks:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, `framework/epic.py doctor --no-global --strict`, and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree checkpoint adapter `worktree.enabled: false`, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.9 verification (Card Evidence SHA-256 Hashing & Legacy Backfill, Solo Opt-In Skeptic QA + Independent-Agent Enforcement & External Input Snapshots)

Verified 2026-12-07 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML):

- **Full test suite:** `656 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration).
  - Adds `9` dedicated regression tests in `tests/test_evidence_hashing_and_skeptic_v109.py` covering:
    - Post-completion edit, restore, and deletion detection via `evidence_hashes:` SHA-256 digests (`stale --strict`), including directory evidence hashing, direct `new_card(..., status="done")` hashing, and hash clearing on card reopen.
    - Legacy pre-`v1.0.9` unhashed `done` card warnings (stderr + `--json` `unhashed_warnings`), Post-Upgrade Doctor info-only `DOC-07` backfill suggestion (`0` errors / `0` warnings), fail-closed `--require-hashes`, `epic.py stale --backfill [--dry-run] [--rehash]`, and closed-epic living-file evolution (epic-local `evidence/` stays hash-locked forever while shared repo files outside closed epics can evolve cleanly).
    - Solo Skeptic QA default-off behavior, `--solo` on-demand override, opt-in `skeptic.auto_on_done: true` reopening corner-cut cards (`SkepticQaError`), `skeptic.require_different_agent: true` (`self_audit_not_allowed` + `preferred_model` guidance), and Master Policy monotonic clamping.
    - External non-repo input snapshots (`epic.py snapshot --stdin|--from-file --format json|md|text|raw --card <ID>`) invalidating dependent `done` cards via `stale --strict` whenever a new snapshot changes content bytes.
  - Updated `tests/test_fast_stale_and_chat_root.py::test_fast_scan_repo_stale_evidence_50_epics_no_snapshot` to assert that mutating `evidence/proof.md` on `EPIC_030_TST/S1-01` now triggers both the audit claim binding AND card SHA-256 hash mismatch.
- **Static AST, Lean export sync & strict CLI checks:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict` (reporting 0 stale items + legacy unhashed warning), and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`. `framework/epic.py doctor --no-global --strict` verified 0 errors (and 0 warnings once `~/.eos/trusted/` is upgraded via `scripts/install_global.py --upgrade`).
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.8 verification (Present-First Auto-Follow Focus, Progress Map Ordering & `Jump to Now`, Kanban `Recently Added` & Custom Streams CRUD, Pill Overflow Fix & Zero-Occlusion Floating Chat FAB)

Verified 2026-12-07 on macOS (Python 3.10.8 Anaconda / pytest, PyYAML, Node.js v24.12.0, Headless Chrome Playwright `1440×900 @2x`):

- **Full test suite:** `647 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration).
  - Adds `8` dedicated backend CRUD & security tests in `tests/test_stream_crud_v108.py` covering CSRF/Host/read-only/multi-user actor gates, path traversal & intra-repo symlink rejection, built-in stream `403 builtin_stream_protected`, `--extra-streams` fail-closed `403 external_stream_protected` prior to any mutation, shared/private custom stream creation + immediate `+ Quick Add`, non-leaking `specs/STREAMS/` & `.eos-local/streams/` isolation, empty custom stream delete (clean vs `files_preserved`), non-empty card reassignment (including ID-collision auto-renumbering, H1/`depends_on` rewrite, History note, and claimed/`in_progress` `409 stream_has_active_cards` guard), and `archive_config_only`.
  - Adds `5` dedicated Node UI regression tests in `tests/test_portfolio_and_ui_v10.py` covering timezone-safe `parseRecencyEpochMs()` (`Z`, `[+-]HH:MM`, `ET`/`EST`/`EDT`, naive local under both local TZ and `TZ=UTC`), `pickPresentEpic()` (`active` priority, standing-ledger exclusion, `requireCards` `0`-card skip with populated-ledger fallback), `pickHighestNumberEpicId()`, `resetRepoFocusState()`, Present-First Subway Map / Completion Grid / Gantt Timeline ordering + `Jump to Now`, Kanban `virtual:recently_added` column + disabled virtual drag + `.k-card { flex-shrink: 0 }` + `.k-card .pill` truncation + tooltips, Custom Stream Manager UI helpers/modals/Hide-only guard, and `#chatFabBtn` / `.chat-fab` zero-occlusion CSS rules + `eos_chat_fab_hidden` persistence.
- **Cold cross-model `@verifier` audit (Gemini 4 Neon High):** `PASS` (`0 P0`, `0 P1`, `0 P2` after resolving 1 P1 `--extra-streams` reassign pre-check + 3 P2 symlink/ledger-fallback/minimap-collision findings).
- **Live Headless Chrome `1440×900 @2x` Visual QA (Light & Dark themes):** `9/9` captures verified with `0` console errors, `0` page errors, `0px` horizontal pill overflow across `857` rendered pills (`3` long Watchlist/CRM pills cleanly truncated with ellipsis), `minCardHeight: 138px` (`0px` vertical clipping after `.k-card { flex-shrink: 0 }`), `405px` clearance between `.dag-minimap` and `#chatFabBtn`, and verified automatic FAB hiding under `#chatDrawer`, `dialog[open]`, and `#kColumnsMenu`. Preserved locally in gitignored `internal/screenshots/EPIC_015_UX2_dashboard_ux2_deck.html`.
- **Static AST, syntax, Lean export sync & strict CLI checks:** `node --check framework/site_assets/app.js`, `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py doctor --no-global --strict`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, and `framework/epic.py validate --strict --epic specs/EPIC_015_UX2` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.7 verification (Agent-First 1-Prompt Quick Start, CLI Cheat Sheet & Tool-Agnostic `/swarm` Handling Rule)

Verified 2026-12-07 on macOS (Python 3.12.16, PyYAML, pytest):

- **Full test suite (Python 3.12.16):** `634 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration). Verified `instructions/GET_STARTED_PROMPT.md`, synced `instructions/ADOPT_EXISTING_REPO_PROMPT.md`, tool-agnostic `/swarm` rule in `instructions/EOS_AGENT_RULES.md`, and every fenced `epic.py` / `~/.eos/bin/eos` command, blueprint `--var`, TOC entry, relative link, and `#anchor` across `README.md`, `QUICKSTART.md`, and core docs via `tests/test_readme_and_quickstart.py`.
- **Static AST, hygiene, Lean export sync & strict validation:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.6 verification (`Recent Epic` Navigation, Epics Status Filter Pills, Persistent Kanban Column Manager & Plain-English Chat UX)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML, pytest, Node.js):

- **Full test suite (Python 3.12.16):** `634 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration). Updated `test_dashboard_latest_epic_picker_skips_standing_ledgers_and_buttons_present` in `tests/test_portfolio_and_ui_v10.py` to execute `pickRecentEpicId()`, `_normRecencyTs()`, `epicMatchesStatusFilter()`, `applyKanbanColumnPrefs()`, `moveKanbanColumnInOrder()`, and `reorderKanbanColumns()` in Node against out-of-sequence recently finished epics, older untouched open backlog epics, standing ledgers, Epics & Specs status filter pills, persistent Kanban column reordering + show/hide controls, and plain-English EOS Assistant chat controls (`History`, `New Chat`, `Model`, `Close`) with tooltips (`node --check` syntax verified).
- **Static AST, hygiene, Doctor, Lean export sync & strict validation:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py doctor --no-global --strict`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.5 verification (Multi-Repo Portfolio Trusted-Runtime Fix & Unified `Latest Epic` Navigation)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML, pytest, Node.js):

- **Full test suite (Python 3.12.16):** `634 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration). Adds two regression tests in `tests/test_portfolio_and_ui_v10.py`:
  - `test_portfolio_trusted_runtime_allows_clean_solo_repos_and_blocks_unverified_multi_user` verifying that clean solo repos passing live `verify_repo_security()` under `EOS_TRUSTED_RUNTIME=1` (`~/.eos/bin/eos`) stay writable in Multi-Repo Portfolio mode while unverified `multi_user` repos still fail closed to `forced_readonly`.
  - `test_dashboard_latest_epic_picker_skips_standing_ledgers_and_buttons_present` verifying via Node execution of `framework/site_assets/app.js` that `pickLatestEpicId()` prioritizes active/open/highest-numbered engineering epics over standing `CRM`/`WCH`/`IDE`/`NOT`/`PAP` ledgers (falling back only when ledger-only), and that `#pmQuickLatest`, `#kQuickLatest`, `#epicQuickLatest`, `#dagQuickLatest`, and `.btn[aria-pressed="true"]` styling are wired cleanly (`node --check` syntax verified).
- **Static AST, hygiene, Doctor, Lean export sync & strict validation:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py doctor --no-global --strict`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.4 verification (29-Doc Readability & CLI Overhaul, Consumer GitHub Actions CI Template & `DOC-06` Forgotten-Card Guard)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML, pytest):

- **Full test suite (Python 3.12.16):** `632 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration). Includes the new `DOC-06` regression test in `tests/test_doctor_and_upgrade_hygiene.py` covering bypassed earlier-stage `todo` cards, stale `>=7d` `awaiting:` cards, and zero false positives on healthy sequential/deferred epics.
- **Cross-file documentation & CLI verification:** Verified all `31` docs (`29` overhauled docs + `README.md` + `docs/DOCS_STYLE_GUIDE.md`), `1,091` local links, `548` anchors, and `452` fenced `epic.py` / `~/.eos/bin/eos` CLI commands against live `argparse` (`0` errors, `0` warnings).
- **Static AST, hygiene, Doctor & Lean export sync:** `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `framework/epic.py doctor --no-global --strict`, `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.3 verification (Target-Repo `sys.executable` Doctor Fix, Dashboard Manifest-Skew Remediation Guidance & Immutable Releases Rule)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML, pytest, Node.js):

- **Full test suite (Python 3.12.16):** `631 passed, 1 skipped` (the 1 skipped test is the explicitly disabled core worktree integration). Includes the new regression test in `tests/test_doctor_and_upgrade_hygiene.py` verifying that both `scripts/install.py --upgrade` and cross-repo `eos_doctor.run_doctor()` invoke the target repo's own `eos/epic.py` via `sys.executable` against its own `eos/eos_repo_config.yaml` (0 false `DOC-05` failures) and verifying the calm `OFFICIAL_MANIFEST.json` skew remediation guidance in `framework/site_assets/app.js` (`node --check` syntax verified).
- **Static AST, hygiene & Lean export sync:** `scripts/check_eos_invariants.py` and `scripts/export_eos_tables_to_lean.py --check` both exited `0`.
- **Rule linter, stale evidence, doc/version sync & strict validation:** `EOS_VERSION = "1.0.3"` synchronized across `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, and `QUICKSTART.md`; `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict`, and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.2 verification (Post-Upgrade Doctor, Universal Upgrade Watermark, Legacy Pre-Manifest Migration & Scanner Fixes)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML, pytest):

- **Full test suite (Python 3.12.16):** `630 passed, 1 skipped` (`tests/test_epic_os.py` updated invalid-stage fixture from `S9` to `BADSTAGE` matching numeric `S[1-9][0-9]*` compatibility; the 1 skipped test is the explicitly disabled core worktree integration). Adds **8 dedicated tests** in `tests/test_doctor_and_upgrade_hygiene.py` covering `eos_trust.py` OS metadata junk separation (`.DS_Store`, `._*`, `Thumbs.db`), `eos_security.py` narrowed `.env` shell-context high-risk regex (eliminating `AGENTS.md` false positives on `.env.example` / defensive docs while blocking real exfiltration), `eos_rules_lint.py` sandboxed `PermissionError` resilience and gitignore/backup skipping in `RL-09`, legacy `S8..S99+` stage compatibility (zero errors on closed epics, soft warning on open `S8+` cards), `scripts/install.py` clean pre-manifest multi-upgrade detection + `--migrate-legacy` (still blocking uncommitted edits and active `in_progress` cards), `eos_doctor.py` read-only audit + opt-in `--fix-gitignore` / `--clean-junk` + Dashboard server restart reminder + optional automation tip, and universal per-machine `.eos-local/last_seen_eos_version.json` upgrade notice across CLI, MCP `eos_overview`, and Dashboard Overview (silently auto-advancing on clean repos).
- **Static AST, hygiene & Lean export sync:** `scripts/check_eos_invariants.py` and `scripts/export_eos_tables_to_lean.py --check` both exited `0`.
- **Rule linter, stale evidence, doc/version sync & strict validation:** `EOS_VERSION = "1.0.2"` synchronized across `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, and `QUICKSTART.md`; `framework/epic.py check-rules --strict` (`0` errors, `0` warnings across 15 epics), `framework/epic.py stale --strict` (`0` stale paths), and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.1 verification (Per-Card Budgets, Orphan-Lock FAQ & README Polish)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML, pytest):

- **Full test suite (Python 3.12.16):** `622 passed, 1 skipped` (`214.11s`; the 1 skipped test is the explicitly disabled core worktree integration). Adds **7 dedicated tests** in `tests/test_per_card_budgets.py` covering `budget:` card schema validation, monotonic zero-trust per-card ceilings (`resolve_effective_card_budget()` ensuring peer cards can tighten but never exceed local `.eos-local/device_profile.json` per-card caps and `on_exceed: warn` cannot downgrade a breached local ceiling), `>= 80%` warning & `>= 100%` fail-closed enforcement across tokens/USD cost/wall-clock minutes, `epic.py claim` + `epic.py usage record` + `epic.py usage show --card <ID>` CLI behavior, deduplicated automatic Owner Inbox escalation under `pause_and_escalate`, non-bypassable MCP `eos_claim` / `eos_usage_record` / `eos_usage_show` enforcement, Master Orchestrator `orchestrator_tick()` `signals.budget_alerts` & Tier-3 `spend_quota_breach` escalation, and Dashboard `streams.py` `budget_status` snapshot projection.
- **Static AST, hygiene & Lean export sync:** `scripts/check_eos_invariants.py` and `scripts/export_eos_tables_to_lean.py --check` both exited `0`.
- **Rule linter, stale evidence, doc/version sync & strict validation:** `EOS_VERSION = "1.0.1"` synchronized across `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, and `QUICKSTART.md` (`tests/test_readme_and_quickstart.py` & `tests/test_board_v062.py` passed); `framework/epic.py check-rules --strict` (`0` errors, `0` warnings across 15 epics), `framework/epic.py stale --strict` (`0` stale paths), and `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` all exited `0`.
- **Untested limits:** Same platform boundaries as `v1.0.0` (disabled core worktree integration, single-writer coordinated Markdown checkpoints, local POSIX `flock` requirement).

---

## v1.0.0 verification (EPIC_013_V10 — EOS v1.0.0 Ship Gate: 9 Lean 4 Matrices, 4 TLA+ Models, AST Ratchets, Full-Read Docs & Carbon Audit)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML, pytest, Lean 4 `v4.36.0` `lake build`, OpenJDK + `tla2tools.jar` v1.8.0, Node.js v24.12.0, headless Google Chrome `1440×900 @2x`):

- **Full test suite (Python 3.12.16):** `615 passed, 1 skipped` (`231.05s`; the 1 skipped test is the explicitly disabled core worktree integration). Adds dedicated formal-parity, AST-ratchet, runbook-argparse, and Carbon audit regression coverage across `tests/test_formal_lean.py`, `tests/test_formal_tla.py`, `tests/test_readme_and_quickstart.py`, `tests/test_community_swarms.py`, `tests/test_optional_modules.py`, `tests/test_lean_module.py`, `tests/test_blueprints_and_showcase.py`, `tests/test_portfolio_and_ui_v10.py`, and `tests/test_control_plane_and_chat.py`.
- **Lean 4 formal verification (`lake -d formal/lean build` + `export_eos_tables_to_lean.py --check`):**
  - Compiled locally with Lean 4 (`lake -d formal/lean build`: **22 jobs succeeded**, **`0 sorry`**, **`0 admit`**, **`0 axiom`**, zero Mathlib) across **9 machine-checked modules / 74 public `decide` theorems** (plus 9 private table-model bridge lemmas in `OrchestratorAuthorityMatrix.lean`), auto-exported directly from live Python functions with `0` drift:
    - `GovernanceMatrix.lean` (`10` theorems)
    - `ControlLattice.lean` (`14` theorems)
    - `ZeroTrustClaimMatrix.lean` (`9` theorems, `384` states)
    - `McpProfileMatrix.lean` (`6` theorems, `12` states)
    - `CommunityMembershipMatrix.lean` (`7` theorems, `288` states — wired into `eos_community.py`)
    - `PublicExportFilterMatrix.lean` (`8` theorems, `216` states — wired into `eos_site.py:export_public_progress`)
    - `PortfolioHttpGateMatrix.lean` (`5` theorems, `144` states — wired into `eos_site.py:_Handler`)
    - `LeanProofAuditMatrix.lean` (`5` theorems, `48` states — wired into `modules/lean/lean_audit.py`)
    - `OrchestratorAuthorityMatrix.lean` (`10` public theorems + `9` private bridge lemmas, `1,296` gate states — wired into `eos_orchestrator.py`)
  - `python3 scripts/export_eos_tables_to_lean.py --check` exited `0` (`0` drift).
- **TLA+ / TLC model checker (`scripts/run_tlc.py --require-tlc`, `tla2tools.jar` v1.8.0, default `--timeout 300`):** **8/8 configs PASSED** (4 Fixed PASS + 4 Buggy expected-FAIL counterexamples):
  - `EOSClaimReorder_Fixed.cfg`: **PASS** (`11,448` distinct states, `0.504s`) | `_Buggy.cfg`: **EXPECTED FAIL** (`NoNestedLockDeadlock`, `22` states, `0.463s`).
  - `EOSControlSync_Fixed.cfg`: **PASS** (`2,922,408` distinct states, `120.422s`) | `_Buggy.cfg`: **EXPECTED FAIL** (`PauseBeatsConcurrentResume`, `2,248` states, `0.454s`).
  - `EOSCommunityApplicationFlow_Fixed.cfg`: **PASS** (`401` distinct states, `0.331s`) | `_Buggy.cfg`: **EXPECTED FAIL** (`RevokedNeverReplaysInvite`, `192` states, `0.340s`).
  - `EOSPortfolioCsrfIsolation_Fixed.cfg`: **PASS** (`270` distinct states, `0.339s`) | `_Buggy.cfg`: **EXPECTED FAIL** (`NoCrossRepoCsrfMutation`, `39` states, `0.339s`).
- **Extended static AST & hygiene ratchets (`scripts/check_eos_invariants.py`):** exited `0` — enforces stdlib + PyYAML import purity across `framework/`, `scripts/`, and `modules/`, zero `framework/ -> modules/` or cross-module `modules/A -> modules/B` imports, `spec_from_file_location` allowlist, non-nested `epic_lock` + `board_lock`, mandatory `_check_host` / `_check_csrf` / `writable` AST gate on every `eos_site.py` `POST` route (recursing through `elif`/`else` + `do_PATCH`), zero `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write` and zero CDN in `eos-widget.js` & `embed.html`, Git-tracked `ops` PII/secret gate, invisible Unicode tag ban, core instruction isolation, public secret/local-path hygiene, and formal sync.
- **Version sync, full-read docs, handbooks & rules (`S1-02`):** `EOS_VERSION = "1.0.0"` synchronized across `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and `CHANGELOG.md`; full-content read and audit across `README.md`, `QUICKSTART.md`, `docs/FAQ.md`, `docs/ARCHITECTURE.md`, `SECURITY.md`, `modules/README.md`, and all `21` files under `docs/handbooks/` (`0` broken anchors, `0` broken relative links, `0` CommonMark list/fence errors; `test_readme_and_quickstart.py` validates `>= 40` Runbook CLI commands + blueprint `--var` keys against `epic.build_parser()`); added pre-dispatch `epic.py claim`, Tool-Agnostic Ready-to-Paste Launch Prompts, Proactive Automation Recommendation / Read-Only Executive Chain Watcher to `instructions/EOS_AGENT_RULES.md` & `instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`, and refreshed `.github/PULL_REQUEST_TEMPLATE.md`.
- **Independent cross-model Carbon audit (`@verifier-v10`, Gemini 4 Carbon High):** Read-only audit across `EPIC_008_BPL`..`EPIC_014_ORC` and Wave 4 surfaced `0 P0`, `4 P1`, `3 P2`, and `2 P3` findings (revoked-member invite replay & `sync_board` sweep, multi-repo `sys.modules` module-hook isolation via synthetic per-repo packages, Dashboard Community Application Inspector role alignment + single-use `invite_uri` preservation, `autoresearch` `EXP` stage + schema coercion + Runbook CLI flags, `Origin`/`Sec-Fetch-Site` enforcement in `_check_host()` + AST `elif` recursion, direct dirty locked-spec detection in `lean audit --strict` / `validate --strict`, and Dashboard `+ Quick Add` / `add_follow_on` template-field forwarding). All findings were fixed with regression tests (`cbecbd1`, `3140d9a`, `496e587`), and Carbon's independent read-only delta re-audit returned **`PASS` (`0 P0`, `0 P1`, `0 P2`, `0 P3`)**.
- **Live v1.0.0 Retina Screenshot Refresh & Visual QA (`1440×900 @2x`):** Recaptured all `23` live Dashboard screenshots in `docs/images/` against live `EOS v1.0.0` (including the 8 previously pre-v1.0.0 modal/drawer/palette views, distinct `Latest Epic` `dashboard-dag-latest.png` vs `All Epics` 152-card / 16-epic Cluster Atlas `dashboard-dag.png`, and unclipped `Modules ▾ 5` `dashboard-modules-dropdown.png`) with `0` console errors and `0` page errors, visually verified via `read_file`.
- **Strict validation, rules & stale checks:** `framework/epic.py check-rules --strict` (`0` errors, `0` warnings across 15 epics), `framework/epic.py stale --strict` (`0` stale paths), and `framework/epic.py validate --strict` on untouched `examples/EPIC_001_DEM` and all 7 `v1.0.0` epics (`EPIC_008_BPL`..`EPIC_014_ORC`, all `status: complete`) passed.
- **Untested limits:** Core worktree integration remains explicitly disabled (`worktree.enabled: false`; the 1 skipped pytest test); multi-file Markdown checkpoints remain coordinated single-writer updates rather than crash-atomic multi-file ACID transactions; distributed/network filesystems (NFS/SMB) and native Windows execution remain outside local POSIX `flock` guarantees; live Docker daemon container launches, third-party GUI MCP host launchers, and interactive OS Notification Center permission clicks were verified via unit/argv/subprocess/JS-gating tests rather than host-OS UI automation.

---

## v1.0.0 Wave 3 verification (EPIC_012_UIV — Dashboard IA Overhaul, 3-Mode Live Progress Map, Multi-Repo Portfolio & Chrome Visual QA)

Verified 2026-12-06 on macOS (Python 3.12.13, PyYAML, pytest 8.4.2, Node.js v24.12.0, headless Google Chrome `1440×900 @2x` Light & Dark + `1180×900 @2x`):

- **Full test suite:** `596 passed, 1 skipped` (`198.44s`, Python 3.12.13; the 1 skipped test is the explicitly disabled core worktree integration). Adds **22 new tests** (`8` in `tests/test_stream_autodiscovery.py` for `BUG-01` nested sub-project and `examples/`/`fixtures/` auto-discovery pruning while preserving explicit `streams:` and `--repo examples/showcase-demo`, plus `14` in `tests/test_portfolio_and_ui_v10.py` covering frozen `MappingProxyType` multi-repo `--repos` registry + `404` on unknown/traversal slugs, per-repo HMAC-SHA256 CSRF isolation, per-repo `--writable-repos` enforcement, startup `verify_repo_security()` forced read-only isolation on `.vscode/tasks.json` and tampered `EOS_MANIFEST.json` traps, `/api/portfolio`, `/api/rules-check`, `/api/sentinels`, `/api/orchestrator`, `/api/board/applications`, `/api/templates`, `/api/templates/apply-blueprint`, `SNAP.progress_map`/telemetry/enabled_modules, `#dag`/`#knowledge`/`#reasoning` legacy redirects, zero-DOM hidden `Modules` menu, `https://`-only Embed URL validation, and full XSS escaping).
- **Static AST, asset hygiene & Lean export sync:** `scripts/check_eos_invariants.py` (extended with inline `</script>` and `</style>` breakout bans across `framework/site_assets/`) and `scripts/export_eos_tables_to_lean.py --check` both exited `0`.
- **Rule linter, stale evidence & strict validation:** `framework/epic.py check-rules --strict`, `framework/epic.py stale --strict` (`0` stale paths), and `framework/epic.py validate --strict` on `examples/EPIC_001_DEM` and `specs/EPIC_012_UIV` (6/6 cards done) all passed.
- **Mandatory Headless Chrome Visual QA (`S2-02`):** Verified live multi-repo writable server + standalone exported `embed.html` in headless Google Chrome at `1440×900 @2x` (Dark & Light) and `1180×900 @2x` across all 21 views (`Overview` Subway/Grid/Gantt × Status/Actor, 1-Click `Embed` dialog, `Graphs` DAG & Knowledge Graph, `Audit & Rules` 4-layer Rule Health, `Board & Swarms` Sentinels/Orchestrator/Action-Intent + Mark Read/Applications, unclipped `Modules ▾` dropdown & declarative Module view, Multi-Repo Portfolio drawer, `+ Quick Add` Template/Blueprint picker, `Kanban`, `Epics & Specs` telemetry header, `Chronology`, and standalone `embed.html` Dark/Light). Live browser QA caught and fixed 6 defects (inline `</script>` breakout in `app.js` Embed snippet, off-center Completion Grid SVG pulse rings, `1180px` tab-bar badge clipping, `&amp;` double-escaping in Embed `<iframe>` snippet, `modules.enabled` list unwrapping in `eos_config.py`, and high-opacity cross-epic dashes in `eos-widget.js`), re-verified with **`0` console errors, `0` page errors, `0` external CDN requests, `0` horizontal overflow, and `0` clipping**. Refreshed 16 screenshots in `docs/images/` and generated + visually verified the local gitignored 21-slide `EPIC_012_UIV` UI Highlight Deck via `epic.py showcase build`.
- **Untested limits:** Native OS Desktop Notification popups (`Notification` API) were verified via opt-in JS gating and deduplication logic rather than interactive macOS Notification Center permission clicks; formal Lean 4/TLA+ v1.0 matrices, `EOS_VERSION = "1.0.0"` bump, and full documentation/handbook polish are scheduled in Wave 4 (`EPIC_013_V10`); distributed/network filesystems (NFS/SMB) and Windows native execution remain outside local POSIX `flock` guarantees.

---

## v1.0.0 Waves 1–2 verification (EPIC_008_BPL, EPIC_009_MOD, EPIC_010_LEN, EPIC_011_COM, EPIC_014_ORC)

Verified 2026-12-06 on macOS (Python 3.12.16, PyYAML 6.0.4, pytest 9.2.0, Node.js v24.12.0, `ssh-keygen`):

- **Full test suite:** `574 passed, 1 skipped` (`174.02s`, Python 3.12.16; the 1 skipped test is the explicitly disabled core worktree integration). Adds **101 new tests** across `tests/test_security_seams.py`, `tests/test_blueprints_and_showcase.py`, `tests/test_optional_modules.py`, `tests/test_lean_module.py`, `tests/test_community_swarms.py`, `tests/test_eos_orchestrator.py`, and updated `tests/test_eos_mcp.py`, covering:
  - **`EPIC_008_BPL` (Wave 1 Foundation):** All 7 Crucible security & module core seams (`eos_site.py` fail-closed multi-user actor/UID/role/sender_type enforcement across `/api/board/post`, `/api/board/ack`, `/api/board/identity`, `/api/card/quick-add`, `/api/action`, `405` read-only guards on `/api/chat`/`/api/chat/new-phase`/`/api/settings`, `403` global-settings block in joined/untrusted repos, loopback `Origin` hostname+port + `Sec-Fetch-Site`, `/api/doc` blocks on `.eos-board`/`.eos-chat`/`.env*`/`.private-provenance`/`eos_local_streams.yaml`/private streams/symlinks; `eos_board._validate_ssh_pub_key()` allowlist + OpenSSH wire-format blob validation; `eos_config` `KNOWN_MODULES` registry, `(resolved_dir, name)` multi-repo hook isolation, `EOS_TRUSTED_RUNTIME=1` `0444` SHA-256 verification, typed `CARD_SCHEMA`, dynamic `EXTRA_STAGES`, `BUG` in `moved_to_re`/`CARD_ID_REF_RE`), 10 pure-YAML card templates & 5 atomic loop blueprints (`framework/eos_blueprints.py`), and opt-in zero-CDN UI Highlight Decks (`framework/eos_showcase.py`).
  - **`EPIC_009_MOD` (Optional Modules):** `modules/experiments/` (greedy & top-$k$ `beam_keep` AutoResearch ratchet, locked `eval_script_sha256` rejecting `-c`/`-m`/`env VAR=`, multi-user zero-trust sandbox/consent/danger gates, protected-branch safe discard isolation & winner-overlap skip), `modules/releases/` (`REL-*`/`INC-*`, cross-epic `depends_on` & P0/P1/SEV0/SEV1/rollback gates), `modules/ops/` (CRM cadence, modern secret regexes, hard PII-commit guard, PII-masked `site_snapshot`, read-tier MCP `eos_ops_due` with `readonly` PII redaction), simultaneous 4-module composition (`theory + experiments + releases + ops`), and `0444` `~/.eos/trusted/modules/` SHA-256 packaging (`scripts/install_global.py`).
  - **`EPIC_010_LEN` (Lean 4 Proof Swarms):** `modules/lean/` pure-stdlib Lean 4 lexical scanner (nested `/- ... -/`, `--`, char literals `'\"'`, raw strings `r#*"..."#*`), module & declaration DAGs, interface-locked `LN-*` 2-stage `lean-sorry-fill` -> `lean-audit` sync (universal human `D-*` decision enforcement on `*Defs.lean`/`*Stmt.lean`/`lean.locked_paths` across all tiers), guillemet/csimp/cheat/vacuity/unused-premise auditor, non-destructive dead-branch pruner, and `_scan_lean_traps()` Lakefile RCE scanner in `eos_trust.py`.
  - **`EPIC_011_COM` (Community Swarms & Embeddable Widgets):** `framework/eos_community.py` (opt-in `community.applications_enabled`, `<untrusted_application>` fencing, anti-DoS queue bounds, real `ssh-keygen -Y verify` PoP + `ssh_key_fingerprint` invite binding, leader-only accept/decline, non-leader self-service `team leave` with comma-separated `allowed_signers` pruning & `users.json`/`revoked_members` revocation), allowlist-only `site export-public --with-embed` with fail-closed hygiene check, and zero-CDN Shadow-DOM `eos-widget.js` (`<eos-progress-map>`, zero `innerHTML`, `https://`-only URLs) + CSP-hardened `embed.html`.
  - **`EPIC_014_ORC` (Metaswarm Master Orchestrator):** `framework/eos_orchestrator.py` (tool-agnostic `multi_user` `enabled: true` / `solo` `enabled: false` defaults, recursive multi-hop `Master -> Parent -> Project` monotonic policy engine with `auto_pause_on_trip`/`skeptic` clamping and Master-first `root_human_handle`, unconditional Root Human bypass for `_HUMAN_ONLY_ESCAPE_NAMES`, recursive escalation tree with `max_escalation_depth` & cycle detection, validated worktree/branch deterministic vs. semantic conflict adjudication, skeptical QA, and MCP tools `eos_orchestrator_tick`/`eos_adjudicate_conflict`/`eos_skeptic_audit` + prompts with `directive` fencing; MCP tool counts `readonly=13`, `cos=26`, `full=28`, `4` prompts).
- **Static AST, hygiene & Lean export sync:** `scripts/check_eos_invariants.py` (now also auditing `modules/**/*.py` imports, banned APIs, zero cross-module imports, and `modules/` lock ordering) and `scripts/export_eos_tables_to_lean.py --check` both exited `0`.
- **Rule linter, stale evidence & strict validation:** `framework/epic.py check-rules --strict` (`0` errors, `0` warnings across 15 epics), `framework/epic.py stale --strict` (`0` stale paths), and `framework/epic.py validate --strict` on `EPIC_008_BPL`, `EPIC_009_MOD`, `EPIC_010_LEN`, `EPIC_011_COM`, `EPIC_014_ORC`, and `examples/EPIC_001_DEM` all passed.
- **Independent cross-model security review:** Read-only audit by Gemini 4 Carbon (High) (`@verifier-w2`) surfaced 15 concrete findings (`4 P0`, `8 P1`, `3 P2`). All 15 findings were fixed with dedicated regression tests across 4 parallel remediation tracks, and Carbon's independent read-only delta re-verification (`143 passed in 54.72s`) returned **`PASS`** with zero remaining defects.
- **Untested limits:** Live `lake` / `lean` kernel execution for `#print axioms` in `modules/lean/lean_audit.py` was verified via mocked `subprocess.run` and graceful missing-binary fallback (new v1.0.0 Lean 4 decision matrices and TLA+ models are scheduled in Wave 4 `EPIC_013_V10`); live Chrome visual QA of the new Dashboard IA & Progress Map UI is scheduled in Wave 3 `EPIC_012_UIV`; distributed/network filesystems (NFS/SMB) and Windows native execution remain outside local POSIX `flock` guarantees.

---

## v0.9.0 verification (EPIC_007_MCP — Native Zero-Dependency Local MCP Server for Chief of Staff & Agentic Orchestrators)

Verified 2026-12-05 on macOS (Python 3.12, PyYAML, pytest, Lean 4 `lake build`):

- **Full test suite:** `473 passed, 1 skipped` (`125.39s`, Python 3.12; the 1 skipped test is the explicitly disabled core worktree integration). Includes **10 end-to-end MCP server & security tests** in `tests/test_eos_mcp.py` covering real subprocess `stdio` JSON-RPC 2.0 (`Content-Length` framing + NDJSON), all 3 least-privilege profiles (`readonly`=9 tools, `cos`=19 default, `full`=21), 5 MCP resources & 4 MCP prompts, `eos mcp config` client snippet generation (zero repo-local `.mcp.json` writes), zero human-only escape exposure (`trust approve`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`), zero-trust gate enforcement (`SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, `QueuePrecedenceError`), and full Carbon security hardening regression coverage (`card_id` & `owns_paths`/`worktree` path traversal rejection, `check_peer_card_safety` + `auto_approve_dangerous=False` on `eos_new_card`/`eos_bug`, 4 MiB `Content-Length` / 32-header-line DoS bounds, strict `null` argument and JSON-RPC `id` rejection, `raw_message` stripping & strict-authorship `<untrusted_*>` fencing across `eos_search`/`include_brief`/`moderation_queue`/peer notes/reservations/decisions, `exclude_private` on `eos_search`, and `from_agent` reserved human-handle spoof blocking + fail-closed `local_handle`).
- **Lean 4 formal verification (`lake build` + `export_eos_tables_to_lean.py --check`):**
  - Compiled locally with Lean 4 (`lake build`: **12 jobs succeeded**, **`0 sorry`**, **`0 axiom`**, zero Mathlib) across **39 machine-checked `decide` theorems**: `GovernanceMatrix.lean` (10 theorems, 45-arm `evaluateMessaging`), `ControlLattice.lean` (14 theorems), `ZeroTrustClaimMatrix.lean` (9 theorems, 384 states), and new **`McpProfileMatrix.lean`** (6 theorems over all **12 finite states** exported directly from `eos_mcp.evaluate_mcp_tool_gate`).
  - `python3 scripts/export_eos_tables_to_lean.py --check` exited `0` (`0` drift against live Python code).
- **Static AST & hygiene ratchets:** `python3 scripts/check_eos_invariants.py` exited `0` (verifies `framework/eos_mcp.py` adds zero non-stdlib/PyYAML dependencies, zero banned APIs, zero nested `epic_lock` + `board_lock`, zero secret/path leaks, and formal sync).
- **Reference example & epic strict validation:** `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, `framework/epic.py validate --strict --epic specs/EPIC_007_MCP`, and `framework/epic.py stale --strict` all passed.
- **Independent cross-model security review:** Read-only audit by Gemini 4 Carbon (High) (`@verifier-mcp`) identified 6 concrete issues (2 P0: `card_id` traversal and `eos_new_card` auto-approval/`owns_paths` traversal; 3 P1: stdio framing DoS/`null`/JSON-RPC `id`, `raw_message`/`moderation_queue`/forged-`created_by` fencing leaks + missing `exclude_private`, `from_agent="owner"` pause-spoof & empty `local_handle`; 1 P2: `VERIFICATION.md` entry & `39`-theorem README count). All findings were fixed in `a607788` and confirmed `PASS` on Carbon's read-only re-audit.
- **Untested limits:** Live third-party MCP host GUI clients (Claude Desktop, Antigravity MCP config loader, Cursor/Codex MCP host processes) were verified via real subprocess `stdio` JSON-RPC 2.0 tests and generated JSON/TOML config schema checks rather than live GUI host launches; remote HTTP/SSE MCP transports are intentionally not implemented (local `stdio` only); distributed/network filesystems (NFS/SMB) and Windows native execution remain outside the local POSIX `flock` guarantee.

---

## v0.8.0 verification (EPIC_006_TRB — Zero-Trust Multi-User Metaswarm Security, Supply-Chain Integrity, SETI@home Quotas & Container Sandbox)

Verified 2026-12-05 on macOS (Python 3.12, PyYAML, pytest, Lean 4 `lake build`, OpenJDK + `tla2tools.jar` v1.8.0, Node.js v24.12.0, headless Chrome 1440×900 `@2x`):

- **Full test suite:** `462 passed, 1 skipped` (`131.21s`, Python 3.12; the 1 skipped test is the explicitly disabled core worktree integration). Includes **24 end-to-end zero-trust security tests** in `tests/test_zero_trust_supply_chain.py` covering tampered vendored `eos/` files (both with `EOS_MANIFEST.json` intact and with `EOS_MANIFEST.json` deleted), `.git/config` traps (`core.fsmonitor`, `core.hooksPath`, `[include*]`, `credential.helper`, filters, executable `.git/hooks/*`), `.gitattributes` custom drivers, `.vscode/tasks.json` (`folderOpen` including JSONC comments & `\u004f` unicode escapes), `.devcontainer/devcontainer.json` & `.eos-local/devcontainer/devcontainer.json` (`initializeCommand`, `privileged: true`, `dockerComposeFile`, bare `$HOME`/`~/.ssh`/`/run/docker.sock` mounts), `.mcp.json`/`.vscode/mcp.json`/`.codex/config.toml`/`.claude/settings.local.json`, instruction overrides & invisible Unicode tag characters (`U+E0000..U+E007F`), out-of-repo global launcher `PYTHONPATH`/`sitecustomize`/cwd isolation (`scripts/install_global.py`), asymmetric `SandboxRequiredError` (solo/leader zero-friction vs bare-metal joiner block vs verified OCI/Cloud-Agent container pass vs explicit opt-out), `DangerousCardError` (23 `DEFAULT_PROTECTED_PATHS` + high-risk shell patterns), forged YAML `created_by` non-bypassability, disabled `--accept-remote-card` for joiners, rolling 24h SETI@home contribution quotas (`QuotaExceededError` + cross-epic `max_concurrent_agents` + `flock`-serialized `0600` `.eos-local/usage_ledger.json`), and `eos_sandbox.py` cgroup/RO `.eos-local` overlay mounts & BLAS/OpenMP/MKL/Rayon/Go thread-pool caps.
- **Lean 4 formal verification (`lake build` + `export_eos_tables_to_lean.py --check`):**
  - Compiled locally with Lean 4 (`lake build`: **10 jobs succeeded**, **`0 sorry`**, **`0 axiom`**, zero Mathlib) across **33 machine-checked `decide` theorems**: `GovernanceMatrix.lean` (10 theorems, 45-arm `evaluateMessaging`), `ControlLattice.lean` (14 theorems), and new **`ZeroTrustClaimMatrix.lean`** (9 theorems over all **384 finite states** exported directly from `eos_trust.evaluate_zero_trust_claim_gate`).
  - `python3 scripts/export_eos_tables_to_lean.py --check` exited `0` (`0` drift against live Python code).
- **TLA+ / TLC model checker (`tla2tools.jar` v1.8.0):**
  - `EOSClaimReorder_Fixed.cfg`: **PASS** (`11,448` distinct states, `0` violations; `_Buggy` catches `NoNestedLockDeadlock` in `67` states).
  - `EOSControlSync_Fixed.cfg`: **PASS** (`2,922,408` distinct states, `0` violations; `_Buggy` catches `PauseBeatsConcurrentResume` in `1,314` states).
- **Static AST & hygiene ratchets:** `python3 scripts/check_eos_invariants.py` exited `0`.
- **Reference example & epic strict validation:** `framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, `framework/epic.py validate --strict --epic specs/EPIC_006_TRB`, and `framework/epic.py stale --strict` all passed.
- **Live browser QA:** Captured and visually inspected 2× Retina screenshots of the updated Governance modal, **Supply-Chain, Trust & Joiner Sandbox** card, **SETI@home Contribution Quotas** + 24h usage badge, and Settings modal against writable `examples/showcase-demo` (`docs/images/dashboard-governance.png`, `docs/images/dashboard-device-capacity.png`, `docs/images/dashboard-settings.png`).
- **Independent cross-model security review:** Read-only audit by Gemini 4 Carbon (High) (`@verifier-trb`) uncovered 6 concrete P0–P2 issues (forged `created_by`, RW `.eos-local` container mounts, JSONC/unicode/hook/gitattributes trap evasions, global launcher top-level `--repo`/`PYTHONPATH`/rule preservation, cross-epic `max_concurrent_agents` + `flock` usage ledger, and Dashboard `file://` origin link + global alert banner), all fixed and verified with dedicated regression tests before release.
- **Untested limits:** Real Docker daemon container execution (`eos sandbox shell`/`run`) was verified via argv/mount/env unit tests and DevContainer JSON validation rather than launching a live Docker image in CI; distributed/network filesystems (NFS/SMB) and Windows native execution remain outside the local POSIX `flock` guarantee.

---

## v0.7.0 verification (EPIC_002_SEC, EPIC_003_SYN, EPIC_004_UXG, EPIC_005_FVR)

Verified 2026-12-05 on macOS (Python 3.12) and GitHub Actions CI (`ubuntu-latest` Python 3.10–3.13, `macos-latest` Python 3.12):

- **Full test suite:** `435 passed, 1 skipped` (disabled core worktree integration). Covers multi-user Metaswarm security & local sovereignty, signed sibling refs, canonical SHA-256 card approvals, stdlib Device Capacity Profiler & `POST /api/board/device` user-offered caps + reset, sparse Kanban queue-sync & `expected_queue_rev` CAS, pause/resume check-ins & `board watch`, 4-signal `reclaim`, serverless 10-min invites & kick, Board Human Team Roster, collapsible panes, type-ahead & progressive loading, Chronology timeline, Perf-3 caching/`ETag`/`304`/`gzip`, and README/Quickstart parity.
- **Reference example strict validation:** `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` passed (1 warning: short demo log file).
- **Static AST & hygiene ratchets:** `python3 scripts/check_eos_invariants.py` passed (zero-dep consumer core, dangerous API bans, non-nested `epic_lock`/`board_lock`, zero CDN/XSS assets, Unicode tag hygiene, rule isolation, public secret/path hygiene, TLA+/Lean sync).
- **Formal verification:**
  - **TLA+ / TLC (`tla2tools.jar` v1.8.0):** `EOSClaimReorder_Fixed.cfg` passed (`11,448` distinct states; `_Buggy` catches `NoNestedLockDeadlock` in `78` states); `EOSControlSync_Fixed.cfg` passed (`2,922,408` distinct states; `_Buggy` catches `PauseBeatsConcurrentResume` in `1,941` states).
  - **Lean 4:** `python3 scripts/export_eos_tables_to_lean.py --check` passed (`0` drift, `0 sorry`, `0 axiom`, zero Mathlib).
- **Chaos & scale simulation:** `256`-op stateful chaos fuzzer + Node UI XSS/reducer fuzzer + 6-process OS Metaswarm simulator (`623` ops, `0` violations) + 50-epic / 1,500-card `--scale-bench` (`claim p95 20.67ms`, `warm snapshot p95 35.62ms`, `board poll p95 0.42ms`, `archive search p95 4.79ms`).
- **Live browser QA:** Headless Chrome 1440×900 `@2x` against writable `examples/showcase-demo` (`0` console errors across Overview, Kanban, Epics & Specs, Decisions & Audit, Chronology, Board & Presence, Governance, Local Device Capacity, and Settings).
- **Untested limits:** Distributed/network filesystems (NFS/SMB) where POSIX `flock` semantics differ; real multi-host WAN latency beyond synthetic Git bare-remote sync; Windows native execution; untrusted external repositories run outside an OS/container sandbox (see `SECURITY.md` and `docs/ARCHITECTURE.md`).

---

## v0.1.1 baseline verification

Verified 2026-11-24 in a newly created Python 3.10.8 virtual environment on macOS,
with PyYAML 6.0.2 and pytest 8.4.2 installed from requirements files.

**Version 0.1.1: 169 tests passed; 1 test skipped.** The skipped test concerns disabled core worktree
integration. No live project tests were run against original source state. All runtime
fixtures use invented data and temporary directories. The committed example also
passes strict validation and its brief shows the expected open dependency and
source-bound synthetic finding.

Covered behaviors include card/schema/reference/cycle checks, deterministic views,
ready queues, moved-card resolution, append-only decisions, source drift, exact
section binding, dependency warnings, federated context changes, lifecycle approval
separation and subject binding, history and receiver preservation, competing writers,
missing/orphan journal revisions, installation collision protection and example reuse.

Additional subprocess tests terminate claim-store migration immediately before and
after its authority switch: both states remain readable, dead-owner recovery is
explicit, and a subsequent migration succeeds. Overlapping claim writers are refused
without deleting the first writer's marker. Preimage failures, rollback, tampered
immutable records, competing legacy authority, duplicate keys and unsafe paths fail.
These tests do not establish distributed filesystem, pod-runtime or production-service
resilience. See ARCHITECTURE.md for the remaining boundaries.

Reproduce with `python -m pytest -q` from the package root. Upstream tests requiring
excluded live project state or worktree helpers are listed with reasons in provenance.

## Optional worktree example verification

The 0.1.1 suite adds 22 tests using temporary local Git repositories. Tested with
Git 2.39.5 (Apple Git-154), Python 3.10.8, PyYAML 6.0.2 and pytest 8.4.2 on macOS.
The required Git minimum is 2.36 for NUL-delimited worktree porcelain output.

Tests cover nonmutating previews, exact-base confirmation and moving refs, unchanged
original checkouts, repeat creation without changes, occupied paths and branches,
repository identity through linked trees, symlink aliases and unsafe nesting,
staged changes and rename parsing, unusual filenames, ignored files, submodule dirt,
explicit integration ancestry, missing upstream configuration, active Git operations,
and detached/bare/unborn states. Two additional boundary regressions verify a trailing
newline in a repository name cannot select a similarly named sibling and inherited
Git repository-selection variables cannot redirect an explicit repository argument.

An independent review found the newline-path bug; it was fixed before release and
the complete suite passed afterward. Strict validation of the reference EOS example
also passed. Original personal source files remained unchanged. No worktree was
created in a user's live project by these tests, and no cleanup, merge, fetch or push
operation is exposed by the example CLI. Fixture setup uses local Git repositories
only, with hooks and signing disabled.

This evidence supports the example's stated local behavior, not a distributed or
atomic handoff guarantee. The core's separate worktree adapter remains disabled.
The 0.1.0 baseline had 147 passes and the same one skipped core-integration test.

## v0.7.0 Formal Verification, AST Ratchets, Chaos Fuzzing & Metaswarm Simulation

Verified 2026-12-05 on macOS with Python 3.9.6, PyYAML 6.0.3, pytest 8.4.2, and Node.js v24.12.0:

- **Static AST & Repository-Hygiene Invariants (`scripts/check_eos_invariants.py`):**
  - Command: `python3 scripts/check_eos_invariants.py` -> exited `0` (`OK: all EOS AST, lock-order, asset, Unicode, isolation, secret-hygiene, and formal sync invariants passed.`).
  - Enforces stdlib + PyYAML + sibling-EOS-only imports across `framework/` and `scripts/`, bans `eval`/`exec`/`pickle`/`marshal`/unallowlisted `yaml.load`/`os.system`/`subprocess(..., shell=True)`/runtime `os.umask`/unallowlisted `importlib.import_module`, forbids nested `epic_lock` + `board_lock` calls, enforces zero CDN `<script>`/`<link>` tags or `openDialogSafe`/`window.open('file:...')` in `framework/site_assets/`, bans invisible Unicode tags (`U+E0000..U+E007F`), forbids optional theory keywords and unsafe `file://` links in `instructions/` Markdown templates, scans public repo paths for secrets and local home paths, and checks TLA+ `Models:` headers + Lean table export sync when `formal/` is present.
- **Stateful Chaos Fuzzing, Node UI Chaos & Simulator Smoke (`tests/test_chaos_and_sim.py`):**
  - Command: `python3 -m pytest -q tests/test_chaos_and_sim.py` -> `4 passed in 22.05s`.
  - Covers a deterministic seeded stateful chaos fuzzer (`seed=17`, `seed=42`, `128` randomized ops each = `256` total ops across `claim`, `release`, `reclaim` with `claim_epoch` zombie wakeup fencing, `reorder_cards` with `expected_queue_rev` CAS, `quick_capture_card(top)`, `pause`, `post_while_paused`, `checkin`, `resume`, `reserve`, `unreserve`, `archive` with `archive_watermark_ts`, and `sync_git_ref`, `13.23s` combined fuzzer runtime), a Node-based UI reducer/XSS/filter/`fetchSeq`/chronology chaos test against `framework/site_assets/app.js` (`120` XSS/URL payloads, `200` monotonic `fetchSeq` increments, `120` randomized chronology merges, Kanban sort parity; `0.04s`, skips cleanly if `node` is absent), and a 4-coordinator/10-round simulator smoke check (`8.70s`).
- **Multi-Process Metaswarm Simulator (`examples/collision-lab/metaswarm_sim.py`):**
  - Creates a temporary bare Git remote + 2 cloned repositories in `multi_user` mode, spawns `N` real OS worker processes concurrently racing card claims/releases, dynamic `owns_paths` expansions, path reservations, Kanban `reorder_cards` CAS, Leader `pause` + worker `checkin` + `resume`, rolling archive rollovers, and `refs/eos/users/*` Git syncs.
  - `python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 20 --json`: `ok: true`, `402` ops (`110` claim wins / `10` refusals, `39` reorders / `81` CAS conflicts, `42` reservations / `78` conflicts, `6` pause refusals / `6` check-ins, `276` archived messages, `6` synced user refs, `0` invariant violations, `11.8s`).
  - `python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json`: `ok: true`, `623` ops (`152` claim wins / `28` refusals, `50` reorders / `130` CAS conflicts, `83` reservations / `97` conflicts, `6` pause refusals / `6` check-ins, `389` archived messages, `6` synced refs, `0` invariant violations, `13.946s`).
- **50-Epic / 1,500-Card Scale Benchmark (`examples/collision-lab/metaswarm_sim.py --scale-bench`):**
  - Command: `python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json` (`50` epics × `30` cards = `1,500` cards, `20` archives; `ok: true`, `invariant_violations: []` — all p95 latency budgets met with wide headroom):
    - `claim_ms`: `p50=17.73ms`, `p95=19.57ms` (budget `< 100.0ms`).
    - `warm_collect_repo_snapshot_ms`: `p50=20.47ms`, `p95=25.77ms` (budget `< 100.0ms`).
    - `cached_snapshot_serialize_ms`: `p50=18.38ms`, `p95=20.54ms` (budget `< 100.0ms`).
    - `board_poll_ms`: `p50=0.29ms`, `p95=0.36ms` (budget `< 15.0ms`).
    - `search_messages_archives_ms` (`20` archives): `p50=2.67ms`, `p95=4.87ms` (budget `< 30.0ms`).
- **TLA+ Concurrency Models (`formal/tla/` + `scripts/run_tlc.py`):**
  - Executed live with `tla2tools.jar` v1.8.0 (SHA-256 `05d7411488abe0abaa2a9f6c8cbb2a1cfa5003e25775b3b8e4c80999bb32f63e`) on Homebrew OpenJDK 24.0.2 (`python3 scripts/run_tlc.py --require-tlc --jar /tmp/tla2tools.jar --workers auto`):
    - `EOSClaimReorder_Fixed.cfg`: **PASS** (`11,448` distinct states, `0.543s`, `0` violations across `NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`).
    - `EOSClaimReorder_Buggy.cfg`: **PASS (expected FAIL)** (`78` states, `0.386s`, caught `NoNestedLockDeadlock`).
    - `EOSControlSync_Fixed.cfg`: **PASS** (`2,922,408` distinct states, `21.253s`, `0` violations across `PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`).
    - `EOSControlSync_Buggy.cfg`: **PASS (expected FAIL)** (`1,941` states, `0.441s`, caught `PauseBeatsConcurrentResume`).
- **Lean 4 Finite Decision Matrix Proofs (`formal/lean/` + `scripts/export_eos_tables_to_lean.py`):**
  - `python3 scripts/export_eos_tables_to_lean.py --check` -> exited `0` (`0` drift against live `eos_config`, `eos_board`, and `epic`; `0 sorry`, `0 axiom`, zero Mathlib).
  - Formal CI (`.github/workflows/formal.yml`, `pull_request` + `workflow_dispatch`, SHA-pinned actions, `permissions: { contents: read }`) runs `check_eos_invariants.py`, `run_tlc.py --require-tlc` (with SHA-256-verified `tla2tools.jar`), `export_eos_tables_to_lean.py --check` + `lake build` + `0 sorry`/`axiom` check, `metaswarm_sim.py --coordinators 6 --rounds 30`, and the formal/chaos pytest suites.
- **Reference example strict validation:** `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` passed (`OK: EPIC_001_DEM: 2 cards, 0 decisions (1 warnings)`).
- **Untested local limits:**
  - `elan`/`lake` (Lean 4 compiler) was not installed locally on this Mac during this verification pass, so `lake build` type-checking of `formal/lean/` awaits execution in `.github/workflows/formal.yml` (all table exports, `0 sorry`/`0 axiom` checks, and `tests/test_formal_lean.py` ran and passed locally).

## Atomic writes, multi-stream EOS Dashboard, safe `--upgrade` & Agent Rules verification

Verified 2026-12-02 on macOS with Python 3.12.16, PyYAML, and pytest 9.2.0:

- **Full test suite:** `179 passed, 1 skipped` (`17.09s`), including 8 new tests in
  `tests/test_atomic_and_site.py` covering crash-safe atomic file writes
  (`framework/_atomic.py`, mid-write exception preservation & mode retention),
  multi-stream discovery (`epics_dir`, `epic_stream` specificity over broader
  `epics_dir`, `markdown_table` with escaped pipes, `markdown_dir`, `knowledge_index`,
  zero-config auto-discovery), private-stream exclusion (`--exclude-private` zero
  leakage), static HTML build & XSS script-breakout escaping (`epic.py site build`),
  strict-loopback read-only live server (`epic.py site serve`: refuses `0.0.0.0`,
  returns `405` on `POST`), and non-destructive `scripts/install.py --upgrade`
  (preserving `eos_repo_config.yaml`, `eos_local_streams.yaml`, `ENV_PREFIX`, custom
  footers, and `AGENTS.md`, while installing/updating `eos/EOS_AGENT_RULES.md`,
  `EOS_HOME.md`, and `WATCHLIST.md`).
- **Reference example strict validation:** `framework/epic.py validate --strict --epic examples/EPIC_001_DEM` passed (`OK: EPIC_001_DEM: 2 cards, 0 decisions`).
- **Live Chrome headless visual QA (`1440×900`):** Rendered all 6 dashboard views
  (Overview, Kanban, Epics & Specs, Dependency Graph, Knowledge Graph, Decisions &
  Audit) against a 56-epic / 350-item / 771-KG-node repository snapshot and inspected
  screenshots directly. Fixed four defects found during inspection: auto-selecting an
  active epic with edges for legible initial DAG framing, preserving underscores inside
  alphanumeric IDs, hiding the live-only `Refresh` button in static builds, and
  parsing typed evidence label prefixes (`spec:`, `rule:`, `findings:`, `commit:`).

## v0.3.0 Human Control Plane, Claimed-Card Lock, Owner Inbox & Agentic Chat verification

Verified 2026-12-02 on macOS with Python 3.12.16, PyYAML, and pytest 9.2.0:

- **Full test suite:** `181 passed, 1 skipped`, including `tests/test_control_plane_and_chat.py`
  covering `priority` sorting and `hold: true` exclusion in `epic.py ready`/`brief`/`state`,
  hard `CardClaimedError` / HTTP `409 card_claimed_by_agent` refusal on actively claimed cards,
  non-blocking `add_follow_on` (`depends_on: [<claimed_id>]`) and `_eos/OWNER_INBOX.md`
  (`epic.py inbox list|add|ack`), `X-EOS-CSRF` and loopback origin enforcement on
  `epic.py site serve --writable`, guardrailed `POST /api/chat` Q&A and `[Approve & Apply]`
  proposals (including claimed-card refusal), and regression checks ensuring closed (`done`)
  cards with historical `agent` fields and human-owned `CRM` `in_progress` cards are never
  falsely locked.
- **Live Chrome headless visual QA (`1440×900`):** Verified cyan claimed-card glow, pulsing
  indicator, and `EOS Chat` topbar control on a live 67-epic / 380-item repository snapshot
  with active swarm workers (`w-s56-01`, `w-s56-06`).
- **v0.3.1 Session Auto-Capture & Live Transcript Peek:** Verified `182 passed, 1 skipped`
  including Antigravity session env auto-capture, `--clear-agent` releasing the claim
  while retaining `session_id` for post-run transcript inspection, secret-redacted
  `GET /api/transcript?uid=...`, and strict path-traversal rejection on malformed `session_id`.

## v0.5.3 theory module: verdicts and links for every relation

Verified 2026-12-04 on macOS with Python 3.10.8:

- **Full test suite:** `214 passed, 1 skipped`, including `tests/test_theory_module.py`
  (19 tests, 10 of them new). Two new tests run on a real installation: a superseding
  claim labelled correctly and labelled `superseded`; a `refuted` claim with no refuter,
  with a live refuter, and with only a refuter that is itself marked `refuted`; an item
  refuted only by a refuted item (claims and cards) or only by a superseded item whose
  head does or does not restate the refutation; an `established` claim derived from an
  `open` premise, the same claim marked `conditional`, and weaker evidence attached with
  `supports` (no warning); a claim derived from a refuted premise (`undermined`), and a
  supporter of a refuted claim (stays `live`); a contradiction that is live on both
  sides, then settled by refuting one side. Eight run on hand-built graphs: a disproof
  that was itself disproved (no warning; the `by` and `ignored` lists); mutual refutation
  settled and unsettled; refuters that are refuted, superseded or both, with a live one
  beside them and without; supporters that are all refuted or only partly; a premise
  missing from the graph; a contradiction settled by supersession; an `open` claim
  that refutes; two unsettled mutual refutations on one claim; a claim, and a card,
  that is the latest version with one refuted supporter; epics whose supersession
  fields agree and disagree (each half of the label, the newer epic marked
  `superseded`, an epic replaced by two, an epic that names itself, an entry by folder
  name, an EPIC.md that cannot be decoded, and the same check reached through
  `validate`).
- **Reference example strict validation:** `framework/epic.py validate --strict --epic
  examples/EPIC_001_DEM` passed (1 warning, the short demo log file, as before).
- **Probe of all five relations** (18 hand-built graphs, each relation with correct and
  wrong labels, run before and after the change): the primary derived states for
  correctly labelled items were already right for every relation and are unchanged.
- **Independent review** of the first version of this change, by a separate agent that
  did not write it: old and new module compared on 80,000 random graphs (no difference
  outside the intended ones, no crash, every 0.5.2 warning still raised; `contested` and
  `validate` named the same items in every graph), 46 hand cases and 17 mutations of
  the new code. It found two major problems, both fixed here: the first dead-end rule
  told users to relabel a claim that names a dead idea as `established`; and the 0.5.2
  warning "verdict refuted but it refutes" fired on a disproof that had itself been
  correctly disproved. Its smaller findings are fixed too (mixed refuted and superseded
  refuters, a missing-premise crash, ignored refuters shown as the cause, warnings not
  shown on the dashboard, epic-level supersession, tests for the missed mutations).
- **Second review pass** of the fixed version, by the same reviewer: no major problem.
  The same 80,000 random graphs showed no crash and no difference outside the intended
  ones; the tests caught 19 of 23 mutations. Its five minor findings are fixed here: an
  `open` claim that refutes was counted with no warning; "live head rests on refuted
  premise" still fired for one refuted supporter beside a live one; the epic check
  missed an epic replaced by two, an epic naming itself and entries by folder name; a
  non-UTF-8 EPIC.md crashed the check; and four mutations were not caught (tests added).
  Its smaller points are fixed as well (every unsettled mutual pair is reported; no
  advice to restate a refutation the latest version already holds; clearer epic
  messages; no crash on an edge whose end is missing).
- **After the second pass** the fixes above were not reviewed again by the reviewer. The
  author reran the reviewer's comparison on the same 80,000 graphs: no crash, the same
  errors, and every warning that differs from the reviewed version falls in one of the
  changes just listed (new "verdict open but it refutes"; "every premise it has"
  reworded; the narrowed live-head warning).
- **Not changed, by design:** derived states still follow the stored verdict, so a newer
  claim wrongly marked `superseded` is still reported as superseded (now with a warning
  that says why); nothing reinstates an item automatically when its refuter is refuted.
- **Not tested:** the Reasoning tab in a browser after this change (`node --check`
  passes on `app.js`; the warnings come from the same `check` function the tests cover).

## v0.5.0 optional `theory` module verification

Verified 2026-12-03 on macOS with Python 3.12 and pytest 9:

- **Full test suite:** `203 passed, 1 skipped`, including `tests/test_theory_module.py`
  (9 tests, each against a real `scripts/install.py` installation in a temporary Git repo):
  a code-only install has no `eos/modules/`, no `modules:` config key, agent instruction
  files byte-identical to the shipped core files and free of theory vocabulary, and
  rejects a relation key on a card as an unknown front-matter key exactly as before;
  enabling an uninstalled module is a validation error naming the install command;
  `--with-module theory` installs rules, tools and the config flag together (fresh and
  `--upgrade`), changes no other config line, and plain `--upgrade` refreshes but never
  enables; `latest` follows a three-version chain to its head; `chain` reports upstream
  and downstream end points and a refutation of the root premise (conclusions flagged
  `undermined`, not refuted); validation rejects supersession forks, supersession cycles,
  circular support, dangling and unknown-epic references; claim relations, the
  superseded-but-established verdict warning, and knowledge-graph edges for card and
  claim relations; a code-only site build has no `reasoning` snapshot section and no
  Reasoning tab, while a theory site build carries heads, counts and derived states
  (refuted, undermined, superseded) for the tab. The tab was also checked by screenshot
  in a throwaway install.
- **Reference example strict validation:** `framework/epic.py validate --strict --epic
  examples/EPIC_001_DEM` passed.
- **Not tested:** very large repositories (`relations.py` loads every epic under the repo
  root on each call); relations whose targets live in another repository.
