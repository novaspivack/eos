# Changelog

## 2.5.2 — 2026-12-18

### Fixed
- **Unified `PRIV-06` private-reference checks (`framework/cns_config.py`, `framework/cns_privacy.py`, `framework/cns_recall.py`):** One shared relation-key registry (`CARD_RELATION_METADATA_KEYS`) now drives both privacy scanning and `cns recall`, so no relationship field (`supersedes`, `refutes`, `contradicts`, `amends`, `blocks`, and the rest) can leak a private card. Front matter is scanned recursively, and exact private card and epic IDs are matched even under built-in prefixes such as `CRM` or `NOT`, while public cards that share a prefix still pass and `triage_inbox` `INB-*` Ship-to-Notify backlinks are preserved. Findings are reported as `private-ref:<sha8>` instead of the raw private ID in CI logs and every other caller.
- **Fail-closed `PRIV-05` parsing:** Unparseable YAML or JSON is now reported as an error instead of being skipped. JSONC, custom YAML tags, and Helm templates are tolerated.
- **Git hooks check the real content:** `pre-commit` inspects staged index blobs and `pre-push` inspects the pushed ref range, including merge commits and Git LFS pointers.
- **Strict public audits (`cns audit-public --strict`):** Truncated history, shallow or partial clones, and failed `rev-list`/`git log` runs are `P1` blockers (`--allow-truncated-history` downgrades them with a loud warning). Paths with newlines are enumerated safely and messages use `cns` wording.
- **Secret scrubbing:** `age` secret-key and plugin-identity patterns are linear-time (ReDoS-safe) across all four scrubbers.
- **Fail-closed visibility:** `normalize_visibility_fail_closed()` clamps unknown or malformed visibility values to the most restrictive setting and reports `PRIV-00` diagnostics.
- **Trusted `ssh-keygen`:** `cns_trust.py` and `cns_community.py` resolve `ssh-keygen` from trusted system paths rather than `PATH`, including NixOS and Linuxbrew locations.
- **Version fallbacks:** Removed stale hardcoded `CNS_VERSION` fallbacks, added an AST ratchet in `scripts/check_cns_invariants.py` to keep them out, and fixed the Dashboard JavaScript fallback.

## 2.5.1 — 2026-12-17

### Added
- **Native OpenCode TypeScript Lifecycle Hooks Plugin (`plugins/opencode-swarmcns/cns.ts`):** Added a zero-dependency TypeScript OpenCode plugin (pure Node/Bun built-ins only, zero npm dependencies) installed non-destructively via `scripts/install_plugin.py --target opencode` (global `~/.config/opencode/plugins/cns.ts` or repo-local `--prefix <repo>/.opencode`), providing parity with Antigravity & Claude Code hooks: `tool.execute.before` card-guard blocking raw file creation/overwrites and shell writes targeting `_cns/EPIC.md` & `_cns/work/*.md` (while allowing targeted edits to existing compliant cards and `cns` CLI commands), live `.cns-board/` unread directive & follow-on radar injection via `experimental.chat.system.transform`, plus `cns doctor` (`DOC-10`) staleness checks and `cns verify-repo` `.opencode/plugins/` & `opencode.json(c)` supply-chain auditing.
- **Vendor-Accurate FinOps Prompt Cache Hit % & Auto-Attribution (`framework/cns_finops.py`, `framework/cns_finops_parsers.py`, `framework/epic.py`):**
  - Computes exact vendor prompt cache hit ratios across Antigravity (`cache_read / (input + cache_read)`), Claude Code (`cache_read / (input + cache_write + cache_read)`), and Codex (`cached_input / input` without double-counting), preserving `cache_write_tokens` and `cache_denom_tokens` across 7-day rollups and exposing `cache_hit_ratio` / `cache_hit_pct` on every row and summary in `cns usage leaderboard --json`, CLI text tables, and the 14-locale Dashboard FinOps KPI card & per-model leaderboard column.
  - Auto-records discoverable IDE session IDs on `cns claim` / `verify` / `release` and adds unambiguous single-card active claim-window fallback matching during ingestion (failing closed on overlapping multi-card windows) so Antigravity & IDE token spend attributes cleanly to verified cards.
  - Adds `gemini-4-hydrogen-tiered-high` and 19 sibling tiered Gemini 4 variants (`gemini-4-{hydrogen,neon,carbon,helium}-tiered{,-low,-medium,-high,-xhigh}`) to `DEFAULT_PRICING_FALLBACK`.
- **Opt-In Dashboard Auto-Import IDE Costs (`framework/cns_config.py`, `framework/cns_site.py`, `framework/site_assets/`):** Added a strictly opt-in (default OFF) **FinOps Auto-Import IDE Costs** toggle (`finops.auto_ingest_enabled: false`, bounded `finops.auto_ingest_cooldown_minutes` `5..1440`) in Dashboard Settings across all `14` UI locales (`2,731` UI keys × `14`, RTL-safe), triggering throttled, non-blocking repo-scoped `POST /api/finops/ingest` on refresh when explicitly enabled in writable mode with zero default `$HOME` reads.
- **Opt-In Always-On Dashboard Service & Upgrade Auto-Restart (`framework/cns_service.py`, `framework/epic.py`, `scripts/install_global.py`):** Added strictly opt-in, loopback-only (`127.0.0.1`, `--no-open`) `cns site service install|uninstall|status|restart` managing macOS `launchd` LaunchAgents and Linux `systemd --user` units (supporting single-repo, `--repos` portfolio mode, and `--readonly`), plus automatic graceful restart of an already-installed Dashboard service during `scripts/install_global.py --upgrade` (`--no-restart-service` opt-out; zero daemons installed unless explicitly opted in).

### Fixed
- **Security & Mobile Hardening (`framework/cns_remote_transport.py`, `framework/cns_trust.py`, `framework/site_assets/styles.css`):** Pinned validated remote transport destination IPs against DNS-rebinding redirects, gated `cns_trust` global home lookups under `--no-global`, relaxed CI GraphRAG timing budgets, and polished mobile (`390×844`) Dashboard header wrapping.

## 2.5.0 — 2026-12-16

### Added
- **Opt-In Zero-Noise Upstream Ecosystem Drift Radar (`framework/cns_upstream.py`):** Added an opt-in (`enabled: false` by default) drift monitor for zero-dependency external ecosystem surfaces—CLIs, MCP specifications, IDE plugins, APIs, and framework integration adapters—with `checked_clean` noise filtering so only actionable breaking, protocol, or security changes surface in deduplicated Stream `#1 Inbox` items and `cns next`.
- **New `cns upstream` CLI & Read-Only MCP Tool:** Added `cns upstream init`, `cns upstream check`, `cns upstream ack`, `cns upstream status`, and `cns upstream sweep` alongside read-only MCP tool `cns_upstream_status` (`86` total tools across `6` profiles: `43/43/2/20/84/86`; `81` offline / `5` outbound; default `core=20` unchanged).
- **Graduated Auto-Maintenance & Lean 4 `#78` Gate:** Added `report_only` (default), `approve_pr`, and opt-in `autopilot_patch` remediation modes (scoped to each repo's own `owned_adapters`, bounded by `mandates.yaml`, Layer 0.5, Autopilot v2, isolated worktree, and Draft PR only — consuming repos never target `cns/`/`eos/`/`framework/`) governed by `evaluate_upstream_drift_gate()` and exhaustively verified across all `256` states in Lean 4 `#78` (`UpstreamDriftGateMatrix.lean`, `0 sorry`, `0 axiom`), with hard consuming-repo core-boundary protection (`validate_owned_adapters()`), pinned-IP SSRF redirection guards, and Expat XML feed safety.
- **Weekly Isolated Live-SDK Canary CI & `$0` Sidecar:** Added an isolated weekly canary workflow (`examples/ci/upstream-canary.yml`) testing `LangGraph`, `CrewAI`, `Google ADK`, and `OpenAI Agents SDK` adapters plus an opt-in `$0` background sidecar (`examples/integrations/upstream-radar-sidecar.sh`).
- **14-Locale Dashboard Upstream Drift Radar UI & 47th Handbook:** Added Settings → **Upstream Drift Radar** controls and a compact Overview Radar card across all `14` UI locales (`2,712` UI keys × `14`, RTL-safe), plus the new [Upstream Drift Radar & Auto-Maintenance Handbook](docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md) (`47` handbooks) and FAQs `#111`–`#112` (`112` total FAQs).

### Fixed
- **Ubuntu CI Reliability & Test Isolation:** Hardened Ubuntu CI subprocess/path handling and invariant coverage across upstream checks, MCP tool profiles, and formal verification suites.

## 2.4.1 — 2026-12-16

**SwarmCNS™ (CNS) `v2.4.1` — MCP `cns_claim` & CLI `--json` Overlap Warnings, Prominent `strict_path_locks` Docs, Compact `PRIV-06`-Safe Export `source_id` Stamps, Light-vs-Full Doc Polish & 3-Shard Fast CI.**

### Added & Improved
- **MCP `cns_claim` & CLI `claim --json` Structured Overlap Warnings (`framework/epic.py`, `framework/cns_mcp.py`, `tests/test_v241_community_polish.py`):**
  - `claim_card()` now collects cross-worktree and `shared_additive_paths` advisory warnings via an optional `warnings_out` list in addition to printing to CLI `stderr`, so **both** MCP `cns_claim` and CLI `cns claim --json` return `warnings: [...]` directly in the agent's structured tool payload (preserving same-worktree hard-refusal and `strict_path_locks: true` / `--strict-paths` cross-worktree hard-refusal).
  - Promoted `strict_path_locks: true` / `--strict-paths` prominently in `README.md` (+ 7 `docs/i18n/` translations), `QUICKSTART.md` (+ 7 `docs/i18n/` translations), `docs/CLI_REFERENCE.md`, and `docs/INSTALLATION.md`.
- **Compact `PRIV-06`-Safe Export `source_id` Provenance Stamps (`framework/cns_config.py`, `framework/cns_proof.py`, `framework/epic.py`, `framework/cns_recall.py`, `framework/cns_digest.py`, `framework/cns_control.py`, `framework/cns_site.py`):**
  - Added pure-stdlib `format_source_id()` generating `<repo_id>@<short_sha>:<artifact>` (zero absolute host paths; private card references redacted via `redact_ref=True` per `PRIV-06`) and stamped all 6 repo-exiting output surfaces: `cns check-pr` PR proof comments/JSON, `cns brief`, `cns recall`, `cns digest` / `cns digest --strategy`, `cns replay` HTML/SVG, and `cns site export-public`.
- **CI Speedup & Light/Full Onboarding Doc Polish (`.github/workflows/ci.yml`, `docs/RELEASE_PLAYBOOK.md`, `README.md`, `docs/CLI_REFERENCE.md`, `docs/INSTALLATION.md`, `instructions/GET_STARTED_PROMPT.md`, `plugins/agent-plugin/README.md`):**
  - Switched GitHub Actions pytest from `--dist loadfile` to `--dist worksteal` and sharded `macos-latest / Python 3.12` into 3 deterministic LPT-balanced shards (zero third-party shard plugins, 100% test coverage) plus pre-push full local `pytest -n auto --dist worksteal` in Release Playbook Gate 5.
  - Clarified `cns init` defaults to `--profile light` (`--profile full` opt-in, reversible `cns upgrade-profile`, quiet `cns hints`) across front-door, CLI, installation, and prompt docs, and synced `plugins/agent-plugin/README.md` MCP profile counts (`83`/`42`/`85`).

## 2.4.0 — 2026-12-16

**SwarmCNS™ (CNS) `v2.4.0` — Two-Tier Cross-Epic Preflight Coherence Gate (`cns preflight` + MCP `cns_preflight_check`), Light-vs-Full Adoption & Quiet Progressive Discovery (`cns init --profile light|full` + `cns upgrade-profile` + `cns hints`), Swarm Ergonomics & Provenance (`cns today`, `cns knowledge coverage`, `reads_paths` + `cns stale --rerun`, CoW Worktree Seeding, `shared_additive_paths`, Reclaim Provenance Triage), Zero-Dependency Agent Framework Interop Pack (LangGraph, CrewAI, Google ADK, OpenAI Agents SDK) & Ephemeral Local Docker/Colima Devcontainer QA Sandbox Harness (`cns qa-gate devcontainer`).**

Ships **SwarmCNS v2.4.0** across five open-source pillars with zero new core runtime dependencies (`Python 3.10+` stdlib + `PyYAML`) and `4` new Lean 4 `decide` proof matrices (`77` Lean 4 modules / `674` public / `854` total theorems, `0 sorry`, `0 axiom`):

### Added & Improved
- **Two-Tier Batch & Cross-Epic Preflight Coherence Gate (`framework/cns_preflight.py`, `framework/cns_mcp.py`, `framework/cns_site.py`, `formal/lean/CnsFormal/PreflightCoherenceGateMatrix.lean` `#74`):**
  - Adds `$0` **`cns preflight [--epics <E...>] [--cards <UID...>] [--deep] [--block-on hard_only|warn_only] [--receipt <TOKEN>] [--json]`** and read-only MCP tool **`cns_preflight_check`** (`85` total MCP tools across `6` profiles: `42/42/2/20/83/85`; `80` offline / `5` outbound; default compact `core` stays strictly at `20`).
  - Runs `<200ms` **Tier-1 Light** checks by default (detecting dependency cycles, cross-card `owns_paths` overlaps, active claim collisions, missing acceptance criteria, unvetted drafts, and `PRIV-06` boundaries without leaking private items into public diagnostics) plus opt-in **Tier-2 Deep** cross-epic `reads_paths` / upstream-evidence / serialization-order scans and tamper-evident `preflight_ok:<sha16>` receipts.
  - Adds 14-locale Dashboard **Settings → Preflight Coherence Gate** (`#settingsPreflightMode`, `#settingsPreflightBlockOn`, persisted via `GET/POST /api/settings` with CSRF/writable guards) and proves the `256`-state gate in Lean 4 (`PreflightCoherenceGateMatrix.lean`, `#74`, `0 sorry`).
- **Light-vs-Full Adoption & Quiet Dismissible Progressive Discovery (`framework/cns_init.py`, `framework/cns_doctor.py`, `framework/site_assets/`):**
  - Adds **`cns init --profile light|full`** (minimal solo core vs. full multi-agent config) and reversible **`cns upgrade-profile light|full [--dry-run | --apply]`** (creating a `0o600` backup under `.cns-local/` before applying config deltas).
  - Adds quiet, dismissible anti-nagging JIT discovery hints (**`cns hints list|dismiss|reset`** persisted in `0o600` `.cns-local/hints_state.json`), a single-banner Dashboard advisory cap (`whatsNew > registration > onboarding`, unified under `cns_jit_hints_v1` with legacy key compatibility), and prominent zero-nag **Cross-Model Verification (`Writer != Auditor`)** discoverability in `cns doctor`, `README.md`, and `QUICKSTART.md`.
- **Developer & Swarm Ergonomics, Provenance & Post-Merge Integrity (`framework/knowledge.py`, `framework/cns_recall.py`, `framework/cns_worktree.py`, `framework/cns_board.py`, `framework/cns_orchestrator.py`, `framework/cns_diff.py`, `framework/cns_proof.py`, `framework/epic.py`):**
  - **Daily Activity & Time-Filtered Search:** Adds **`cns today [--since <duration>] [--json]`** and **`cns find --since <window> | --touched-today`** over `CARD_INDEX_SCHEMA_VERSION = "4"` with read-only SQLite fast-path (`mode=ro`).
  - **Knowledge Provenance Coverage & Recall Provenance Weighting:** Adds **`cns knowledge coverage`** / **`cns knowledge check --coverage`** (computing linked-provenance coverage + collapsible unlinked-tail table across CLI, snapshot, and 14-locale Dashboard **Graphs → Knowledge Graph**), plus deterministic author/verification provenance tier weighting in `cns recall`.
  - **`reads_paths` Drift & Opt-In `cns stale --rerun` (`StaleRerunGateMatrix.lean` `#76`):** `cns verify` hashes declared `reads_paths:` into `Reads Files SHA-256` receipts so `cns stale --strict` catches upstream header/contract drift; opt-in **`cns stale --rerun`** re-executes allowlisted verification commands with budget/timeout bounds and atomically re-pins `evidence_hashes` only on clean pass (`256`-state Lean 4 proof).
  - **Opt-In CoW Worktree Seeding (`WorktreeCowSeedGateMatrix.lean` `#75`):** Adds opt-in `worktree.clone_mode: cow` (`seed_from` allowlist, symlink-escape & `.env`/secret denylist, safe copy/standard fallback) for fast dependency seeding in `cns worktree spawn` and `cns claim --worktree` (`256`-state Lean 4 proof).
  - **Shared Additive Paths, Merge-Driver Hook, Wake Rebase Guard & Reclaim Intent-vs-Wreckage Triage:** Supports `shared_additive_paths` overlap classification + allowlisted pluggable `merge_driver` hooks; guards `cns board watch --wake-on-release` & `cns wait-card` against active `MERGE_HEAD`/`REBASE_HEAD`/`CHERRY_PICK_HEAD` operations (`--ignore-git-op` override); upgrades `.cns-local/reclaim-diffs/` to `v2` provenance (`head_sha`, `intent_signals`, `triage: untriaged|kept|discarded`, prune pinning for `kept` patches) wired to **`cns diff --triage`** and 14-locale Dashboard Card Inspector **`Keep Patch` / `Discard`** buttons (`POST /api/card/dirty-diff/triage`, `2,673` UI keys × `14` locales).
- **Zero-Dependency Public OSS Agent Framework Interop Pack (`examples/integrations/agent-frameworks/`):**
  - Ships runnable integration recipes, MCP `2025-06-18` `cns-mcp` wiring, Autopilot isolated worktree runner glue (`autopilot_worktree_runner_example.py`), and offline smoke tests (`tests/test_agent_framework_interop.py`) for **LangGraph**, **CrewAI**, **Google ADK**, and **OpenAI Agents SDK** with zero new core runtime dependencies.
- **Ephemeral Local Docker/Colima Devcontainer QA Sandbox Harness (`framework/cns_sandbox.py`, `framework/cns_plan_gate.py`, `framework/cns_trust.py`, `examples/integrations/devcontainer-qa/`, `formal/lean/CnsFormal/DevcontainerQaGateMatrix.lean` `#77`):**
  - Adds **`cns qa-gate devcontainer <CARD> --epic <DIR> [--dry-run | --run]`** plus generic opt-in **`cns qa-gate preview`** and **`cns qa-gate rollback`** receipt hooks for black-box HTTP/DB/Playwright QA inside hardened ephemeral local containers (Colima/OrbStack/Docker 3s probe, fail-closed when runtime unavailable, zero `--privileged`, forbids `/var/run/docker.sock` mount and `--network=host`, non-root UID, loopback-only `127.0.0.1` port publishing, credential env scrubbing, CPU/memory/timeout caps, `cns_trust.py` `.devcontainer` risk scanning, and orphan container reaping on `cns kill-switch trigger`; `256`-state Lean 4 proof `#77`).

### Fixed
- **CI Parallel Stability & Follow-On Harvester Noise Filter (`framework/cns_followon.py`, `tests/test_ap2_escalation_breakers.py`, `tests/test_advanced_test_lab.py`):** Eliminated xdist timing flakiness in Autopilot breaker & Advanced Test Lab ceiling tests (`150s -> 240s`), hardened `cns_followon.py` against non-actionable markdown/chat noise, and updated legacy `command="eos"` in `examples/integrations/code-graph-repomix-deepwiki-langgraph.md` to canonical `cns`.

## 2.3.3 — 2026-12-16

**SwarmCNS™ (CNS) `v2.3.3` — Utility-Confirmed Hebbian GraphRAG Traversal Hardening (`evaluate_hebbian_signal_gate` Lean 4 `#73` + 15-Minute Privacy-Partitioned Follow-Up Confirmation across CLI, MCP & Live Dashboard).**

Ships **SwarmCNS v2.3.3** (replacing retrieval-only Hebbian bridge reinforcement with genuine utility-confirmed traversals so GraphRAG strengthens paths that actually prove useful instead of reinforcing its own unvisited guesses):

### Added & Improved
- **Anchor-Only Query-Time Co-Activation & Echo-Chamber Prevention (`framework/cns_recall.py`, `formal/lean/CnsFormal/HebbianSignalGateMatrix.lean` `#73`):**
  - Adds a pure, finite **64-state traversal signal gate** (`evaluate_hebbian_signal_gate()`) exported directly into Lean 4 (`HebbianSignalGateMatrix.lean`, `#73`, `8` theorems, `0 sorry`, `0 axiom`, bringing the formal suite to **`73` Lean 4 modules / `638` public / `818` total theorems**).
  - Restricts query-time `query_recall()` reinforcement strictly to **directly matched anchor-to-anchor co-activations** (`lexical_score > 0` or semantic hit on both bridge endpoints), ignoring PPR-expanded bystander bridges so unvisited `neighbor_paths` can no longer self-reinforce.
  - Passes `reinforce=False` in internal anchor-only helpers (`_suggest_related_card_ids` in `framework/epic.py` and `draft_intake_reply` in `framework/cns_intake.py`) so background lookups that discard bridges never pollute Hebbian weights.
- **15-Minute Privacy-Partitioned Recall Exposure Window & Real-Use Confirmation (`framework/cns_recall.py`, `framework/epic.py`, `framework/cns_mcp.py`, `framework/cns_site.py`):**
  - Records unvisited neighbor-bridge exposures in bounded, strictly `PRIV-06`-partitioned SQLite tables (`recall_recent_exposures_public` / `recall_recent_exposures_private`, `15`-minute TTL, `256`-row cap per table) and exposes `confirm_hebbian_followup()` with single-use consumption (so repeated opens cannot inflate hits) and live on-disk retroactive privacy checking.
  - Confirms pending exposures on real follow-up use across every plane: CLI **`cns brief`** (`followup_open`) and **`cns release --status done`** (`verified_citation` for linked cards, decisions, and specs), MCP **`cns_card_read`** (`followup_open`, clamped via `evaluate_mcp_resource_gate`) and **`cns_release`** (`verified_citation`), and live Dashboard **`GET /api/doc`** (`followup_open` for cards, specs, and decisions, skipping `HEAD` requests and enforcing `?repo=` multi-repo isolation).
  - Enforces strict `caller_is_private` non-interference so releasing or opening a private item that cites a public node can never mutate `edge_reinforcement_public` or consume `recall_recent_exposures_public`.

## 2.3.2 — 2026-12-15

**SwarmCNS™ (CNS) `v2.3.2` — Unified Next-Batch Triage Audit (`cns next`), Explicit `draft` vs. `reviewed` Working-Note Provenance (`cns review` + `cns recall --reviewed-only`), Offline Dismissible Dashboard "What's New" Banner, Experiments Hardware Platform Filter & `cns migrate` Rollback Docs.**

Ships **SwarmCNS v2.3.2** (one-command repo-wide triage for humans and Autopilot orchestrators, explicit draft-vs-reviewed working-note provenance, offline upgrade highlights in the Dashboard, and community-requested Experiments & migration polish):

### Added & Improved
- **Unified Next-Batch Triage Audit (`framework/cns_backlog.py`, `framework/epic.py`, `framework/cns_mcp.py`, `formal/lean/CnsFormal/NextBatchPolicyGateMatrix.lean` `#72`):**
  - Adds `$0` offline **`cns next`** (alias **`cns backlog next`**) and read-only MCP tool **`cns_next_batch`** (`84` total MCP tools across `6` profiles: `41/41/2/20/82/84`; default compact `core` stays `20`) scanning the entire repository into 6 actionable buckets: **Quarantined Intake**, **Fast-Filed Cards**, **Open Follow-Ons**, **Closeout Candidates**, **Needs Review / Blocked / Awaiting Human**, and ranked **Ready Quick Wins** separated from larger **Planned Epics** — complete with copy-pasteable `cns` commands and an Overview Dashboard summary strip.
  - Classifies every item deterministically for Autopilot / Orchestrator workflows (`--mode interactive | autopilot`, `--tier2-allowed`) into `tier1_auto_safe`, `tier2_policy_bounded`, or `tier3_human_approval`, backed by `NextBatchPolicyGateMatrix.lean` (`0 sorry`, `0 axiom`) proving quarantined external intake and decision gates never auto-execute and `exclude_private` never leaks private items.
- **Explicit `draft` vs. `reviewed` Working-Note Provenance (`framework/cns_review.py`, `framework/cns_recall.py`, `framework/epic.py`, `framework/cns_mcp.py`, `formal/lean/CnsFormal/ReviewStatusGateMatrix.lean` `#71`):**
  - Adds optional `review_status` (`draft | reviewed | unreviewed`), `reviewed_by`, and `reviewed_at` frontmatter tracking, **`cns new --draft`**, and **`cns review <ID> --epic <E> [--by <reviewer>] [--draft] [--owner]`** (plus additive `review_status`/`reviewed_by` on `cns_card_status` MCP) with a fail-closed non-owner self-review guard and automatic post-edit drift demotion (`reviewed -> draft`), formally proved in `ReviewStatusGateMatrix.lean` (`0 sorry`, `0 axiom`).
  - Surfaces `[REVIEWED]` / `[DRAFT — unreviewed]` tags in `cns recall` (CLI, JSON, and `cns_recall_related` MCP), applies deterministic provenance ranking (`reviewed` `1.15×` > `unreviewed` `1.0×` > `draft` `0.75×`), adds **`cns recall --reviewed-only`** (`reviewed_only: true` in MCP) so downstream agents can exclude unreviewed drafts completely, and displays 14-locale `Draft` / `Reviewed` badges on Dashboard cards.
- **Offline Dismissible Dashboard "What's New" Post-Upgrade Banner (`framework/cns_version.py`, `framework/cns_site.py`, `framework/site_assets/`):**
  - Bundles `CNS_WHATS_NEW` directly inside `framework/cns_version.py` (shipped into every consuming repo on upgrade with zero network calls and never reading the consuming repo's own `CHANGELOG.md`).
  - Displays a slim, RTL-safe top banner once per version upgrade (`localStorage` key `cns_whats_new_dismissed_version`) with release highlights, a clickable GitHub Release link, 1-click Dismiss, and a Settings **Show What's New** re-open button across all 14 UI locales (`2,634` keys × `14` locales).
- **Dashboard Experiments Hardware Platform Column & Filter Pill (`framework/site_assets/app.js`, `modules/experiments/EXPERIMENTS_RULES.md`):**
  - Adds a sortable **Platform** column and hardware platform filter pill bar to the Dashboard Experiments module view (hidden automatically when `platforms_present` is empty for zero clutter, natively localized across all 14 locales) and documents optional `platform` metadata / `--platform` flags in `modules/experiments/EXPERIMENTS_RULES.md`.
- **Docs, Migration Rollback Clarity & CI Fast Lane (`docs/INSTALLATION.md`, `docs/FAQ.md`, `.github/workflows/ci.yml`):**
  - Documents `cns migrate` dry-run/non-overwrite guarantees, legacy `EOS_*` dual-read key preservation, and standard `git` rollback in `docs/INSTALLATION.md` and `docs/FAQ.md` (Q110; `110` Q&A total).
  - Adds a fail-closed Docs-Only CI Fast Lane in `.github/workflows/ci.yml` (~30s on pure docs commits, keeping `Verified by SwarmCNS` mandatory on every push/PR).

## 2.3.1 — 2026-12-15

**SwarmCNS™ (CNS) `v2.3.1` — Idle/Planned vs. Running Operational Clarity, Mechanical Interactive-Chat Follow-On Harvester (`Stop` Hook + `<50ms` `PreInvocation` Sweeper + `cns release --followon`) & Mobile FAB Padding Polish.**

Ships **SwarmCNS v2.3.1** (eliminating false "running sibling swarm" warnings from idle planning chats or newly scaffolded epics, mechanically capturing interactive-chat follow-ons with zero dropped balls, and polishing mobile Dashboard FAB clearance):

### Added & Improved
- **Idle/Planned Epic & Idle Peer vs. Running Swarm Distinction (`framework/cns_ambient.py`, `framework/epic.py`, `framework/cns_top.py`, `framework/cns_site.py`, `plugins/antigravity-swarmcns/hooks/cns_board_poll.py`, `framework/site_assets/app.js`):**
  - Classifies every ambient peer in `.cns-board/ambient.json` as **`running`** (holds an active non-expired claim in `.cns-board/presence.json`), **`editing`** (holds an active non-expired path lease), or **`idle`** (open/recent read-only or planning chat with zero leases and zero active claims), emitting `[running:<card>]` / `[editing:<paths>]` / `[idle]` tags and `(R running, E editing)` counts in `[CNS AMBIENT] Peers(N): ...` radar output so idle chats are never mistaken for active swarms.
  - Adds derived `execution_state` (`planned | idle | running | blocked | complete`) across `cns status --epic <dir> [--json]`, `cns top`, `cns_site.py` snapshots, and 14-locale Dashboard pills (`status.exec_planned`, `status.exec_idle`, `status.exec_running`; `2,608` UI keys × `14` locales) while keeping `EPIC.md` charter `status:` backward-compatible.
- **Mechanical Interactive-Chat Follow-On Harvester (`framework/cns_followon.py`, `plugins/antigravity-swarmcns/hooks/cns_followon_harvest.py`, `plugins/antigravity-swarmcns/hooks/cns_board_poll.py`, `plugins/antigravity-swarmcns/hooks.json`, `framework/epic.py`, `framework/cns_mcp.py`):**
  - Adds `extract_followons_from_text()` and `harvest_followons_from_text()` parsing both fenced ```` ```cns-followons ```` blocks and Markdown `## Follow-on tasks` sections (skipping explicit no-ops and already-filed IDs) with deterministic 24-hex SHA-256 `harvest_key` deduplication into `0o600` `.cns-board/followons.json`.
  - Ships pure-stdlib `$0` `Stop` hook `plugins/antigravity-swarmcns/hooks/cns_followon_harvest.py` (wired in `hooks.json`; default zero-friction `auto_harvest`, optional `CNS_FOLLOWON_STRICT=1` single-shot stop reminder respecting `stop_hook_active`) plus a `<50ms` incremental byte-offset transcript sweeper and `[CNS FOLLOW-ONS] open=N (high=H)` radar (omitted when `0`) inside `PreInvocation` `cns_board_poll.py`.
  - Adds repeatable `--followon` on `cns release` CLI and optional `followons` array on `cns_release` MCP (`CORE_PROFILE_TOOLS` remains `20`; `83` total tools unchanged).

### Fixed
- **Mobile Chat FAB Clearance (`framework/site_assets/styles.css`):** Added responsive `5.5rem` bottom padding on `#boardChainsFollowonsPanel` / `.board-chains-followons-panel` at `@media (max-width: 640px)` so the floating bottom-right SwarmCNS Chat FAB never overlaps the last follow-on card's `Drop` button on `390×844` mobile viewports.
- **Release Broadcast Policy (`docs/RELEASE_PLAYBOOK.md`):** Codified Atom feed on every release, subscriber email blasts for major releases (optional on patch/minor `.` releases), and mandatory automatic pinned Discussion `#8` title updates via `CNS_DISCUSSION_PAT`.

## 2.3.0 — 2026-12-14

**SwarmCNS™ (CNS) `v2.3.0` — Single-Orchestrator Background Swarm Chains (`cns chain`), Durable Structured Follow-On Ledger (`cns followon`) with 14-Locale Dashboard & Autopilot v2 Parity, Privacy-Partitioned Hebbian GraphRAG + `0.20` Decay Floor, 5 Non-Engineering Vertical Starter Blueprints, Local-Only Strategy Digest (`cns digest --strategy`) & `70` Lean 4 / `13` TLA+ Formal Proofs.**

Ships **SwarmCNS v2.3.0** (calm single-cockpit multi-stream chain execution, zero-drop follow-on governance across Chat/Dashboard/Autopilot, non-engineering vertical starter packs, and strict local-only strategy briefings):

### Added
- **Single-Orchestrator Background Swarm Chains (`framework/cns_chain.py`, `framework/cns_service.py`, `framework/cns_worktree.py`, `framework/cns_board.py`, `cns chain`):**
  - Execute multi-stream / multi-wave DAG chains from **one Orchestrator chat** (`cns chain plan|approve|tick|start|watch|status|cancel|setup`), dry-run by default (`--save` persists draft) and requiring SHA-256 TOCTOU approval (`0o600` `.cns-local/chains/<id>.approved.json`) before dispatch.
  - Default `mode: background` runs each stream via a pure-stdlib Python trampoline (`_run-stream`) with exclusive `fcntl.flock` `.pidlock` (immune to OS PID reuse), isolated Git worktree (`cns_worktree.py`), stdin-only prompts, mandatory edit flags aligned with `modules/autopilot/runners.py`, unconditional credential env scrubbing, and 3-tier IDE adapters (`claude`, `codex`, `gemini`, `cursor-agent`, `opencode`, `print_only`; opt-in Antigravity `mode: chats` loopback; honest `notify_only` for closed GUI-only IDEs — zero AppleScript hacks).
  - `$0` local sidecar service (`cns chain setup` in `cns_service.py`) uses `AbandonProcessGroup: True` on macOS `launchd` and `KillMode=process` on Linux `systemd --user`; `cns chain cancel` and the global kill-switch terminate active trampoline PGIDs within `<= 5s`; and private chains redact `.cns-board/messages.jsonl` posts per `PRIV-06`.
- **Durable Structured Follow-On Ledger & Chat ↔ Dashboard ↔ Autopilot v2 Parity (`framework/cns_followon.py`, `cns followon`, `modules/autopilot/autopilot.py`, `framework/site_assets/`):**
  - Captures `explicit | implied | bug | decision` items in `0o600` `.cns-board/followons.json` (dual-read `.eos-board/followons.json`, bounded open/closed rings with FIFO archive to `0o600` `.cns-local/followons_archive.jsonl`, SHA-256 deduplication, secret/host-path scrubbing, monotonic `PRIV-06` visibility, and strict untrusted runner harvester field allowlisting).
  - Shared across three synchronized consumers: **Single Orchestrator Chat** (`cns_overview` Turn-1 counts + `cns followon` CLI), **14-Locale Web Dashboard** (`2,605` keys × `14` locales with RTL `ar`/`he` parity: Chains & Follow-Ons cockpit + topbar Attention badge + CSRF/Host/writable-guarded `POST /api/chains/control`, `/api/followons/add`, `/api/followons/resolve`, `/api/followons/promote`), and **Autopilot v2** bounded Tier-1/Tier-2 consumer (`cns_control_loops` authority; always escalates `decision` items to humans).
  - Adds `5` MCP tools (`cns_chain_status`, `cns_followon_list`, `cns_strategy_digest` in `read`; `cns_followon_add`, `cns_followon_resolve` in `cos_write`) bringing totals to **`83` tools (`40/40/2/20/81/83`, `78` offline / `5` outbound)** while keeping **`core` strictly at `20` tools** and locking `cns_chain_approve`, `cns_chain_start`, and `cns_followon_resolve_decision_human` inside `HUMAN_ONLY_ESCAPE_TOOLS` across both `cns_mcp.py` and `cns_extensions.py`.
- **5 Non-Engineering Vertical Starter Blueprints (`framework/cns_templates/blueprints/`, `framework/cns_blueprints.py`):**
  - Adds `solo-founder`, `research-desk`, `agency-multi-client`, `operations-triage`, and `growth-and-content` (`category: vertical`, bringing blueprints to **`24` = `19` engineering + `5` vertical**), selectable via `cns blueprint list --category vertical` and `cns blueprint apply <name> --apply-streams --enable-personas` (`custom: true` `stream_presets`, strictly `local_private` `client-intake` in `agency-multi-client`, verified built-in personas, zero coding-repo bloat).
- **Optional Local-Only Strategy Digest (`framework/cns_digest.py`, `cns digest --strategy`):**
  - Pull-based `$0` deterministic daily/weekly executive brief bounded by `--days`, `--max-lines`, and `--max-tokens` and strict `PRIV-06` isolation — **strictly local-only (`0o600` `.cns-local/STRATEGY_BRIEF.md`, never tracked in Git)**, mechanically refused outside local-private directories on `public` and `private_may_publish` repositories, and exposed read-only via MCP `cns_strategy_digest`.
- **Formal Verification, AST Ratchets & Chaos Fuzzing (`formal/lean/`, `formal/tla/`, `scripts/check_cns_invariants.py`, `tests/`):**
  - **Privacy-Partitioned Hebbian GraphRAG & `0.20` Decay Floor (`framework/cns_recall.py`, `cns recall --decay-floor` / `--no-reinforce`):** Adds a gentle `0.20` recency decay floor (`DEFAULT_DECAY_FLOOR = 0.20`) so older shipped cards and specs stay discoverable while standing decisions and active work remain `1.0`; adds privacy-partitioned Hebbian edge strengthening (`edge_reinforcement_public` & `edge_reinforcement_private` in `.cns-local/recall.sqlite`, logarithmic boost capped at `2.0×` with `90`-day relaxation half-life) so frequently traversed architectural bridges strengthen over time without leaking private traversals into public rankings (`HebbianRecallGateMatrix.lean` `#70`, `32` states); clarifies `cns recall` vs. `cns find` vs. `grep` tool selection in shipped agent rules.
  - Adds Lean 4 modules `#68` `ChainLaunchGateMatrix.lean` (`512` states), `#69` `FollowOnTriageGateMatrix.lean` (`512` states), and `#70` `HebbianRecallGateMatrix.lean` (`32` states) bringing Lean 4 totals to **`70` modules / `609` public / `180` private / `789` total theorems (`0 sorry`, `0 axiom`, Lean 4 `v4.36.0`)**; adds TLA+ model `#13` `CnsChainFollowOnLifecycle.tla` (`13` models / `26` Fixed+Buggy configs, `2,998,168` Fixed states TLC PASS); adds `chain_lock`/`followon_lock` + `check_v230_chain_followon_ratchets` + never-tracked ratchets; and adds seeded chaos fuzzing (`tests/test_v230_chain_followon_chaos.py`).

### Fixed & Polished
- **Brand, Discovery & Test Polish (`framework/`, `instructions/`, `tests/`):** Updated remaining legacy brand wording in `framework/footers/portable.md` and `instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`, hardened `cns_digest._discover_epics()` + `_PRIVATE_VISIBILITIES`, widened `FAST_SECONDS` (`3.0` → `8.0`) in `tests/test_v1101_perf_and_hook_fixes.py`, and synchronized `2.3.0` + `40/40/2/20/81/83` across all `13` manifests, canonical docs, `4` handbooks, Assistant Knowledge, `$0` Chat Assistant, and `14` `docs/i18n/` front-door translations.

## 2.2.4 — 2026-12-14

**SwarmCNS™ (CNS) `v2.2.4` — Atomic Auto-ID Card Creation, Privacy-Only Pin Hashing, Unified `--epic` Resolution, Stream Search v3, `cns_card_status` in `core` MCP & `cns status --reopen`.**

Ships **SwarmCNS v2.2.4** (eight real-world dogfooding fixes for concurrent carding, custom streams, compact MCP workflows, and clean `cns` CLI ergonomics):

### Fixed & Improved
- **Atomic `epic_lock` + `O_CREAT|O_EXCL` Auto-ID Creation (`framework/epic.py`, `framework/cns_intake.py`):** Serializes `--auto-id` sequence generation across `new`, `bug`, `card`, and `--batch-json` under `epic_lock` with exclusive file creation (`O_CREAT|O_EXCL`), eliminating duplicate IDs and silent overwrites under concurrent sessions.
- **Privacy-Only Canonical Pin Hash (`framework/cns_privacy.py`):** Hashes only privacy-governing configuration keys (`repo_posture`, `streams.*.private`, `privacy.*`), so adding non-private `streams:` entries in `cns/cns_repo_config.yaml` never invalidates human privacy pins while any privacy weakening still fails closed.
- **Unified Bare `--epic` Resolution & Stream Search v3 (`framework/epic.py`, `framework/cns_recall.py`):** Resolves bare epic IDs (e.g., `EPIC_001_APP`) uniformly across `ready`, `claim`, `comment`, `release`, `status`, `validate`, `checkpoint`, `new`, and `find`; bumps `CARD_INDEX_SCHEMA_VERSION = "3"` so `cns find --stream` matches card `stream:` fields, configured stream IDs/slugs, and owning epic IDs/slugs accurately.
- **Compact `20`-Tool `core` MCP Upgraded with `cns_card_status` (`framework/cns_mcp.py`, `37/37/2/20/76/78`):** Adds `cns_card_status` (`cos_write` tier, `effect_class: "change"`, `78` total tools / `73` offline / `5` outbound `openWorldHint: true`) and swaps `cns_card_status` + `cns_card_archive` into `CORE_PROFILE_TOOLS` (`8` read + `2` intake + `8` CoS write + `2` claim/release = `20` tools, alongside `readonly=37`, `owner_readonly=37`, `inbox_only=2`, `cos=76`, `full=78`), keeping `cns_trust_status` and `cns_check_pr_proof` in `readonly` / `cos` / `full`.
- **One-Command `cns status <ID> todo --epic <E> --reopen` (`framework/epic.py`, `formal/lean/CnsFormal/ControlLattice.lean`):** Extends `--reopen` to `done`, `deferred`, `dropped`, and `moved` cards, automatically clearing stale `owner`, `agent`, and `started` fields (`67` Lean 4 modules / `584` public / `756` total theorems, `0 sorry`; `12` TLA+ models / `24` configs).
- **SwarmCNS `cns` Branding & `docs/FAQ.md` #104 Polish (`framework/`, `docs/FAQ.md`):** Standardizes `cns find:`, `cns mcp config` (`"swarmcns"` server key across all `16` clients), `cns doctor` / `cns_privacy.py` / `cns_bulk.py` / `cns_publish_audit.py` remediation hints, `cns state`/`brief` output, and `docs/FAQ.md` #104 (`cns gc --shipped --apply`).
- **Intake Routing & Resolution Schema Sync (`framework/cns_config.py`, `framework/epic.py`):** Registered all 14 intake/routing/resolution front-matter keys (`department`, `sender_email`, `reply_to`, `target_stream`, `route_id`, `routing_method`, `routing_gate_decision`, `routing_confidence`, `created_by_identity`, `resolution`, `resolution_note`, `reply_url`, `resolved_by`, `resolved_at`) in `V19_CARD_SCHEMA` so resolved and routed intake cards pass `cns validate --strict` and `cns checkpoint` cleanly.
- **Docs, Manifests & 14-File `docs/i18n/` Sync (`v2.2.4`):** Synchronized `2.2.4` and `37/37/2/20/76/78` across all `13` manifests, plugin READMEs, `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `framework/cns_control.py`, `docs/`, `llms.txt`, `specs/CNS_HOME.md`, `README.md`, `QUICKSTART.md`, and all `14` `docs/i18n/` translations.

## 2.2.3 — 2026-12-14

**SwarmCNS™ (CNS) `v2.2.3` — Ambient Cross-Chat Discovery & Single-Spokesperson Arbitration (`cns ambient`), Governed OpenAPI 3.x Tool Bridge (`cns openapi`), 14-Locale Dashboard Conflict Resolver, Multi-Chat Worktree Rules & Bearer Prose Polish.**

Ships **SwarmCNS v2.2.3** (ambient cross-chat collision prevention, dry-run-by-default OpenAPI 3.0/3.1 & Swagger 2.0 integration, Dashboard conflict resolution UI, and multi-chat worktree safety):

### Added & Improved
- **Ambient Cross-Chat Discovery, Pre-Edit Guard & Single-Spokesperson Conflict Arbitration (`framework/cns_ambient.py`, `cns ambient`, `plugins/antigravity-swarmcns/hooks/cns_edit_guard.py`, `AmbientConflictGateMatrix.lean` `#66`, `CnsAmbientConflictArbiter.tla`):**
  - Tracks live cross-chat sessions and path leases in `.cns-board/ambient.json` (with `.eos-board/` dual-read), staying zero-noise silent when solo while surfacing bounded peer radar (`cns ambient status|heartbeat|lease|negotiate|escalate|answer`) when multiple chats overlap.
  - Pre-edit `PreToolUse` hook (`cns_edit_guard.py`) detects exact, directory, and glob overlaps, supports autonomous peer split/sequencing negotiation, and deterministically elects **exactly one spokesperson** on unresolvable conflicts (`CnsAmbientConflictArbiter.tla` `640` Fixed states PASS / Buggy catches `InvAtMostOneSpokesperson` in `122` states; `AmbientConflictGateMatrix.lean` `#66` `128` states, `0 sorry`) so the user is never asked duplicate questions across chats.
  - **Answer-Anywhere Resolution & Dashboard UI (`framework/site_assets/`):** Resolving via `cns ambient answer`, MCP `cns_ambient_conflict_resolve`, or the new zero-noise **Ambient Peer Conflicts** notice inside the Dashboard Board & Attention view (`GET /api/ambient/status`, `POST /api/ambient/resolve` with CSRF + `check_v223_ambient_post_guards`, localized across all `14` UI languages + RTL) unblocks all holding peers simultaneously.
- **Governed OpenAPI 3.0/3.1 & Swagger 2.0 Tool Bridge (`framework/cns_openapi.py`, `cns openapi`, `OpenApiCallGateMatrix.lean` `#67`):**
  - Registers local REST specs in `cns_openapi.yaml` (`cns openapi add|list|inspect|operations|remove|call`), enforcing a `640`-state Lean 4–verified gate (`0 sorry`): **dry-run preview by default** (`--execute` required), strict SSRF host/IP allowlisting + opt-in loopback flag, env-var-only `auth_env` headers, read-only `GET`/`HEAD` default (`allow_mutations` + `--human-approved` for mutations/deletes), `spec_sha256` TOCTOU integrity & `<untrusted_openapi_response>` response fencing, and `0o600` `.cns-local/openapi_audit.jsonl` SHA-256 audit receipts.
  - Exposes `cns_ambient_status`, `cns_ambient_conflict_resolve`, `cns_openapi_list`, and `cns_openapi_call` via MCP (`77` total tools across `6` profiles defaulting to compact `core`: `readonly=37`, `owner_readonly=37`, `inbox_only=2`, `core=20`, `cos=75`, `full=77`, `72` offline / `5` outbound `openWorldHint: true`), bringing formal coverage to **`67` Lean 4 modules (`584` public / `172` private = `756` total theorems, `0 sorry`)** and **`12` TLA+ models (`24` Fixed+Buggy configs)**.
- **AutoResearch Hardware `--platform` Bucketing & Zero-Server `agenthub` Parity (`modules/experiments/experiments.py`, `docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md`):** Added optional `platform` hardware-bucket metadata (`exp evaluate --platform H100|M4-Max|4090`, `exp leaderboard --platform` filtering + `platforms_present`, `exp compare` `platform_mismatch` warnings), native Karpathy `autoresearch` `val_bpb:` summary parsing, and a drop-in zero-server multi-agent `karpathy/autoresearch` recipe.
- **Defensive Multi-Chat Worktree & Sibling `STATE.md` Isolation Rules (`instructions/CNS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `plugins/antigravity-swarmcns/rules/AGENTS.md`):** Guides concurrent chats toward isolated Git worktrees (`cns worktree spawn` / IDE *Fork in New Git Worktree*), forbids scooping or reverting sibling sessions' uncommitted `STATE.md` or card edits (`git add <explicit-paths>` only), and scopes `cns migrate --dry-run`/`--apply` to quiet checkpoints.
- **Docs, Manifests & 14-File `docs/i18n/` Sync (`v2.2.3`):** Updated `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/CLI_REFERENCE.md`, `docs/VERIFICATION.md`, `llms.txt`, `specs/CNS_HOME.md`, `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `framework/cns_control.py`, all `13` manifests + `framework/cns_routing.py`, `README.md`, `QUICKSTART.md`, and all `14` `docs/i18n/` translations.

### Fixed
- **`BUG-01` Bearer Prose False-Positive Polish (`framework/cns_secret_patterns.py`, `framework/cns_factory.py`):** Refined the `bearer_token` secret heuristic so lowercase slash/hyphen English prose (e.g., `bearer token/header`) no longer triggers false-positive secret alerts while preserving strict high-entropy Bearer token detection.

## 2.2.2 — 2026-12-13

**SwarmCNS™ (CNS) `v2.2.2` — Zero-Loss Front-Door `README.md` Redesign (`docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, `docs/INSTALLATION.md`, `llms.txt`, `7`-Language `docs/i18n/` Sync) & CI Consult-Test Timing Hardening.**

Ships **SwarmCNS v2.2.2** (front-door documentation architecture overhaul, 1-shot AI agent index, and CI timing reliability release):

### Added & Improved
- **Zero-Loss Front-Door `README.md` Redesign (`README.md`, `docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, `docs/INSTALLATION.md`, `llms.txt`, `docs/i18n/README.*.md`):**
  - Streamlined `README.md` from `1,141` lines to `~206` lines with the top wordmark banner (`docs/images/swarmcns-cover.png`), above-the-fold Dashboard hero + 2×2 visual tour, 4-layer Central Nervous System pitch (*Why SwarmCNS Exists*), Breakthrough Capabilities featuring Test Labs & Formal Verification, 60-second Quick Start, Ways to Use SwarmCNS, Platform Capabilities at a Glance, Essential CLI (6 daily commands), and Fair Source licensing + multi-agent provenance.
  - Extracted zero-loss reference guides into [`docs/CLI_REFERENCE.md`](docs/CLI_REFERENCE.md) (complete CLI & least-privilege MCP profile reference), [`docs/DASHBOARD_TOUR.md`](docs/DASHBOARD_TOUR.md) (complete Dashboard visual tour & Demo Project showcase), and merged [`docs/INSTALLATION.md`](docs/INSTALLATION.md) (requirements, 10-IDE plugins, 6 marketplaces, MCP client presets, and safe upgrades).
  - Added root [`llms.txt`](llms.txt) for 1-shot AI agent consumption and synchronized all **7 `docs/i18n/README.*.md`** translations (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) with refreshed `cns-i18n-source-sha256` digests and expanded front-door invariant checks (`tests/test_readme_and_quickstart.py`).
- **Version & Manifest Parity (`v2.2.2`):** Synchronized `2.2.2` across `framework/cns_version.py`, `swarmcns_pkg/__init__.py`, `pyproject.toml`, `server.json`, `.claude-plugin/`, `.cursor-plugin/`, `plugins/`, `examples/integrations/hermes-plugin-catalog-swarmcns.yaml`, `framework/cns_routing.py`, `llms.txt`, `README.md`, `QUICKSTART.md`, `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/VERIFICATION.md`, `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `framework/cns_control.py`, and all `14` `docs/i18n/` front-door files.

### Fixed
- **CI Consult-Test Thread Timing Hardening (`tests/test_v1100_panel_and_autopilot.py`):** Hardened `test_autopilot_consult_clamping_fencing_and_private_redaction` against heavy `pytest-xdist` CPU contention on `ubuntu-latest` / Python 3.13 by synchronizing responder thread start with `threading.Event`, guarding `messages.jsonl` test injection with `cns_board.board_lock()`, and widening the clamped `consult_wait_seconds` margin (`1.5s -> 10.0s`) while keeping `<0.2s` fast-exit polling (`0.05s`) and identical monotonic clamping assertions.

## 2.2.1 — 2026-12-13

**SwarmCNS™ (CNS) `v2.2.1` — Opt-In `$0` Self-Housekeeping (`cns housekeep`), Lock-Order AST Ratchet Parity, First-Class Supervised Presence Fields, SPDX License `DOC-02`/`DOC-03` Fix, Discussion `#8` Release Routing & Localized Cadence Pill.**

Ships **SwarmCNS v2.2.1** (surgical reliability, opt-in `$0` self-housekeeping, and polish dot release):

### Added
- **Opt-In `$0` Self-Housekeeping Engine (`framework/cns_housekeep.py`, `cns housekeep`, `cns_housekeep_plan`, `cns_housekeep_run`, `HousekeepActionGateMatrix.lean` `#65`):**
  - Off by default (`housekeeping.enabled: false`, `mode: report|auto_do|auto_do_and_card`, monotonically clamped by `~/.cns/master_policy.yaml`), enforcing a **`576`-state** Lean 4–verified 3-Tier action gate (`HousekeepActionGateMatrix.lean`, `8` public `decide` theorems, `0 sorry`, bringing Lean 4 totals to **`65` modules / `569` public / `480` public `decide` / `165` private / `734` total theorems**) with **strictly zero deletions** (`deleted_files: []`).
  - **Tier 1 (`auto_do`):** Safely closes unclosed shipped epics/cards (`cns_gc.run_shipped_gc`), prunes expired `.cns-board/` reservations, and warms stale GraphRAG (`cns recall`) and `cns find` SQLite indexes.
  - **Tier 2 (`auto_card`):** Files deduplicated `fast_filed: true` intake cards via `cns_intake.add_intake_item()` keyed by `housekeep_fingerprint` (`hk:...`) for forgotten open cards (`DOC-06`), dirty/unmerged worktrees (`DOC-08`), invalid epics (`DOC-05`), and stale evidence/receipts (`STALE-RECEIPT`).
  - **Tier 3 (`escalate`):** Surfaces owner-only findings (`DOC-02`, `DOC-03`, `DOC-11`, `DOC-15`, `DOC-17`, `DOC-19`, `RL-*`, and `severity == "error"`) strictly for human review without auto-mutating or auto-carding.
  - **Zero-Thrash & Boundary Triggers:** Uses `.cns-local/housekeep.lock` (`O_NOFOLLOW`), `0o600` `.cns-local/housekeep_state.json`, cooldown floor clamping, `cns_recall._compute_corpus_stat_signature()` unchanged-repo skipping, `PRIV-06` private stream/card exclusion, opt-in boundary hooks (`post_checkpoint`, `post_gc`, `post_wave`) + periodic `$0` backstop, and read/write MCP tools `cns_housekeep_plan` (`read` tier) and `cns_housekeep_run` (`cos_write` tier), bumping MCP profiles to **`35/35/2/20/71/73`** across `readonly`/`owner_readonly`/`inbox_only`/`core`/`cos`/`full` (with compact `core` staying at `20` tools).

### Fixed & Improved
- **First-Class Supervised Swarm Presence Fields (`framework/cns_board.py`, `modules/autopilot/swarm_bridge.py`):** Added `autopilot` to `VALID_PRESENCE_ROLES` and promoted `supervisor_run_id`, `supervised_by_autopilot`, `wave_card_ids`, and `max_workers` to first-class validated kwargs on `_upsert_presence_unlocked()` and `record_presence()` (preserving values cleanly across subsequent heartbeats when omitted), replacing the secondary `board_lock` enrichment pass in `register_supervised_swarm_presence()` with a single atomic write.
- **SPDX License `DOC-02`/`DOC-03` False-Positive Fix (`framework/cns_doctor.py`):** Scrubs SPDX license tokens (`FSL-1.1-Apache-2.0`, `Apache-2.0`, `GPL-2.0`, `LGPL-2.1`, `MPL-2.0`, `CC-BY-4.0`, `CC0-1.0`, etc.) before scanning rule files in `_find_stale_eos_version_refs()`, eliminating false `DOC-02`/`DOC-03` warnings on Fair Source / Apache lines while still catching genuine stale SwarmCNS/EOS version references on mixed lines.
- **Lock-Order AST Ratchet Deduplication (`scripts/check_cns_invariants.py`):** Registered `autopilot_quarantine_lock` and `autopilot_fuse_lock` in both lock-ordering AST maps and removed the duplicate `autopilot_status_lock` entry.
- **Localized Reporting Cadence Schedule Pill (`framework/site_assets/app.js`):** Renders the localized `cadenceOpts` label (`autopilot.cadence_*` across all 14 Dashboard locales, including Arabic/Hebrew RTL) in `#apCadenceCard` instead of raw schedule keys.
- **v2.x Release Discussion Routing (`.github/workflows/release.yml`, `docs/RELEASE_PLAYBOOK.md`):** Updated `DISCUSSION_NUMBER = 8` and release announcement documentation to target pinned SwarmCNS v2 Discussion `#8`.
- **GraphRAG & Card Search Lazy-Refresh Completeness (`framework/cns_recall.py`):** Unified `_CORPUS_CONFIG_RELS` across both GraphRAG (`_compute_corpus_stat_signature()`) and `cns find` (`_CARD_INDEX_CFG_RELS`) to include all canonical and dual-read legacy config/stream/privacy files, well-known watchlists (`notes/WATCHLIST.md`, `internal/notes/STANDARDS_AND_TECH_WATCHLIST.md`), dual `.cns-local`/`.eos-local` dirs, and nested `internal/` subdirs inside configured streams — keeping batched writes zero-thrash while guaranteeing fresh incremental updates on the very next read without manual `--rebuild`.

## 2.2.0 — 2026-12-13

**SwarmCNS™ (CNS) `v2.2.0` — Autopilot v2.2 Unattended Reliability, Multi-User Remote Leases, Epic-Scoped Concurrency, Antigravity `/swarm` Wave Supervisor Bridge, `/cns-autopilot` & Zero-Tax Orchestration UI.**

Ships **SwarmCNS v2.2.0** (zero-breaking-change reliability, concurrency, and discoverability release; pure Python 3.10+ stdlib + `PyYAML`, **lightweight core by default**, Fair Source `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge):

### Added
- **Periodic `$0` Status Reporting & One-Call Digests (`autopilot.reporting`, `cns autopilot report`, `cns_autopilot_report`):**
  - Added monotonic `autopilot.reporting` configuration (`on_blocker_or_question`, `on_goal_complete`, `on_task_complete`, `schedule: off|hourly|daily|custom_minutes`, `custom_minutes`, `post_to_board`, `render_tracked_status_md`, `webhook_digest`, `history_limit`) with `master_policy.yaml` clamping (`framework/cns_config.py`).
  - Emits `$0` secret-scrubbed status digests at wave boundaries and watchdog heartbeat ticks into `0o600` `.cns-local/autopilot_status_log.jsonl` and `.cns-local/AUTOPILOT_STATUS.md` (plus opt-in `PRIV-06`-filtered tracked `_cns/generated/AUTOPILOT_STATUS.md`), paired with `cns autopilot report`, the read-only `cns_autopilot_report` MCP tool (bumping MCP profiles to `34/34/2/20/69/71` across `readonly`/`owner_readonly`/`inbox_only`/`core`/`cos`/`full`), and `autopilot_status_digest` signed webhooks.
- **4-Tier Escalation Matrix, Mid-Turn Stall Watchdog, Poison Quarantine & Session Cost Caps (`modules/autopilot/`, `framework/cns_autopilot_kernel.py`):**
  - Enforced the **4-Tier Escalation Matrix** (`Tier 0` Auto-Continue, `Tier 1` Warn & Continue, `Tier 2` Quarantine Card & Continue Siblings, `Tier 3` Emergency Hard Halt) with a structured **4-part Stop-and-Ask Handoff** (`why_stopped`, `what_succeeded`, `question_for_human`, `resume_command`) written to status logs, `.cns-board/`, and `_cns/OWNER_INBOX.md`.
  - Added mid-turn `idle_stdout_stall` (`idle_timeout_seconds=120`) and `repetitive_output_loop` (`repeat_output_threshold=25` lines/60s) breakers cross-checked against worktree file mtimes (`_sample_worktree_mtime()`) so active silent builds are not false-killed.
  - Added persistent `0o600` `.cns-local/card_quarantine.json` (`15m -> 60m -> quarantine_until_human`) with `cns autopilot unquarantine`, a consecutive epic failure fuse (`max_consecutive_failures=3` in `.cns-local/autopilot_fuse_state.json`), session-scoped `--max-cost-usd`, `--max-cards`, and `--max-wall-minutes` caps, and real runner JSON/stderr cost parsing (`parse_runner_cost_usd()`) wired into `ResultsLedger` and `reconcile_budget_reservation()`.
- **Multi-User Remote Git CAS Leases, Wave-Boundary Board Sync, Epic-Scoped Multi-Autopilot & Loopback LLM Proxy (`framework/cns_remote_leases.py`, `framework/cns_llm_router.py`):**
  - Wired `cns_remote_leases` (`acquire_remote_lease`, heartbeat `renew_remote_lease`, pre-PR/pre-done `verify_fencing_token`, terminal `release_remote_lease`) and lock-free wave-boundary `cns_board.sync_board()` (`multi_user` default `require_remote_lease: true`, solo mode 100% local-first).
  - Enabled concurrent independent-epic Autopilot execution via per-epic locks (`.cns-local/locks/autopilot_<epic_slug>.lock` + `--allow-shared-epic`), atomic `budget_reservations.json` worker slots, `owner_pid_started_at` PID-reuse guards, and `<epic>/<dec_id>` keying in `decision_ledger.json`.
  - Added an opt-in parent-process loopback token-isolated LLM proxy (`--llm-proxy`, `127.0.0.1` + `CNS_RUN_TOKEN`, strictly in `framework/cns_llm_router.py` keeping `FORBIDDEN_CREDENTIAL_ENVS` scrubbing intact) alongside `cursor-agent`, `opencode`, and `ollama` runner presets.
- **Upgraded `1,600`-State Authority Gate, `CnsSwarmAutopilotBridge.tla` & Antigravity `/swarm` Wave Supervisor Bridge (`modules/autopilot/swarm_bridge.py`, `formal/`):**
  - Extended `evaluate_control_loop_authority_gate()` and auto-exported [`ControlLoopAuthorityGateMatrix.lean`](formal/lean/CnsFormal/ControlLoopAuthorityGateMatrix.lean) to **`1,600` states** (`64` Lean 4 modules / `561` public / `472` public `decide` / `164` private / `725` total theorems, `0 sorry`, `0 axiom`), fixing the 1-swarm `autopilot_reflex` collision asymmetry so unsupervised manual swarms block uncoordinated Autopilot on the same epic while allowing Autopilot-supervised waves or disjoint epics.
  - Added [`CnsSwarmAutopilotBridge.tla`](formal/tla/CnsSwarmAutopilotBridge.tla) (`11` TLA+ models / `22/22` Fixed+Buggy TLC configs) and shipped the opt-in zero-network `antigravity-swarm` Wave Supervisor Bridge (`managed_by_autopilot=True`, `supervisor_run_id`, `<= 5s` kill-switch/post-verify freeze propagation, and automatic `ThreadPoolExecutor` fallback).
- **`/cns-autopilot` (`18`th Skill / `17`th Slash Command), Autonomy Levels 0–5, Runbook 8 & 14-Locale Orchestration Dashboard UI:**
  - Shipped `/cns-autopilot` (`status | report | dry-run | start | stop` with mandatory Pre-Flight Confirmation) across 10 IDEs (`18` skills / `17` slash commands), added **Autonomy Levels 0–5** and **Runbook 8** (`examples/advanced-test-lab/`) across `README.md`, `QUICKSTART.md`, and all `14` `docs/i18n/` translations, upgraded **Modules → Autopilot** (Status Digest, 4-part Stop-and-Ask banner, unified freeze/canary/cooloff/quarantined badges, cadence selector, `$0` dry-run preview), and added Zero-Tax read-only Dashboard views for **Personas**, **Named Teams**, **Panels**, and **Workflows** across all `14` UI locales (RTL-safe).

### Fixed
- **Cross-Epic Isolation & Worktree Discovery (`framework/cns_worktree.py`, `framework/cns_mandates.py`, `framework/cns_site.py`):** Scoped `spawn_worktree()` directories by normalized `epic_slug` (`<repo>-wt-<epic>-<card>-e<epoch>`), scoped `resolve_blocking_decisions()`, `is_rollback_fence_active()`, `ResultsLedger.tombstone_cards()`, and `collect_dispatch_cycle_history()` by `card_uid`/`epic_id`, and kept public epics with a single private card out of `private_epic_ids`.
- **Dispatch Resilience & Cycle Deadlock Prevention (`modules/autopilot/autopilot.py`, `framework/cns_control_loops.py`):** Narrowed `claim_card()`/`create_journal_entry()` error handling with compensating release+rewind and `claim_errors` reporting, isolated Tier 2 single-card failures in `dispatch_multi_wave()` from Tier 3 halts, aligned `collect_dispatch_cycle_history()` with `REWOUND_TODO`/`HELD` journal phases, and filtered deadlocked candidates per-card in `_select_ready_candidates()`.
- **Pure-Stdlib YAML Multi-Line Fallback (`framework/cns_yaml_fallback.py`):** Fixed multi-line single-quoted, double-quoted, and plain YAML scalar accumulation so `cns_repo_config.yaml`, `scripts/install.py`, and `examples/advanced-test-lab/run_lab.py` parse cleanly under stock Python without `PyYAML`.
- **Built-In Runner Edit Flags, Safe PATH & Credential Diagnostics (`modules/autopilot/runners.py`, `framework/cns_autopilot_kernel.py`):** Added non-interactive workspace-edit flags (`codex exec -s workspace-write`, `claude --print --permission-mode acceptEdits`), blocked `--dangerously-bypass-approvals-and-sandbox` in `FORBIDDEN_HUMAN_ONLY_FLAGS`, extended `_MINIMAL_SAFE_PATH` with `~/.local/bin` + clearer `AutopilotRunnerNotFoundError` diagnostics, and surfaced structured `allow_env` stripped-key warnings in `build_runner_env()`.
- **Non-Code Persona Envelope & `technical_writer` Paths (`framework/cns_templates/personas/technical_writer.yaml`, `framework/cns_mandates.py`, `framework/epic.py`, `framework/cns_proof.py`):** Added `specs/**/evidence/**` and `specs/**/reports/**` to `technical_writer` and allowed `L1`/`L2` non-code persona deliverables explicitly authorized by card `owns_paths` while keeping `_cns/**`, mandates, constitutions, and `0*.md` specs strictly `L3`/`L4`-locked.
- **Kill-Switch Board-Pause Visibility & Topbar Pill (`framework/cns_board.py`, `framework/epic.py`, `framework/site_assets/app.js`):** Returned `board_paused` / `board_pause_reason` from `clear_kill_switch()`, added explicit `cns board resume` warning and RBAC-gated `--unpause-board` flag to `cns kill-switch clear`, and kept `#autopilotStatusPill` visible on `stopped_breaker`, `paused_awaiting_human`, and `frozen` states even when `spent == 0` and `agents == 0`.

## 2.1.0 — 2026-12-13

**SwarmCNS™ (CNS) `v2.1.0` — Multi-Stream Intake Routing, Shipped-Card GC (`DOC-21`), Compact `core` MCP Profile, Core Extension Hook SPI, Upgrade Hardening & Advanced Test Lab / 50-Agent Scale Benchmarks.**

Ships **SwarmCNS v2.1.0** (zero-breaking-change feature & hardening release; pure Python 3.10+ stdlib + `PyYAML`, **lightweight core by default**, Fair Source `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge):

### Added
- **Multi-Address & Multi-Stream MCP/Email Intake Routing (`framework/cns_routing.py`, `IntakeRoutingGateMatrix.lean` `#64`):**
  - Declarative routing configuration in `cns/cns_routing.yaml` (or `.cns-local/cns_routing.yaml` / `inbox_bridge.yaml` `routes:` section) mapping multiple inbound email addresses/aliases (`support@`, `inquiries@`, `ideas@`, `notes@`, `+cns-inbox-<stream>`) and per-route MCP `cns_intake_add` bindings (`route` / `target_stream`) into specialized inboxes or non-code streams (`support`, `customer_inquiries`, `ideas`, `notes`, custom streams).
  - Pairs a `$0` deterministic Reflex classifier (keyword/sender/header/regex rules with confidence scoring) with an opt-in local LLM Router classifier (`surface="inbox_triage"` via `framework/cns_llm_router.py`), a turnkey multi-address Cloudflare Email Worker generator (`cns intake render-worker`), and CLI route inspection/simulation (`cns intake routes`).
  - Formally verified across all **96 states** in Lean 4 module `#64` [`IntakeRoutingGateMatrix.lean`](formal/lean/CnsFormal/IntakeRoutingGateMatrix.lean) (`8` zero-`sorry` `decide` theorems): untrusted external drops **never** auto-enter `executable_code` streams without `has_human_promotion`, and low-confidence classifications always fail closed to quarantined Stream #1 `Inbox`.
- **Non-Destructive Shipped-Card Closeout & Garbage Collection (`framework/cns_gc.py`, `cns gc --shipped`, `DOC-21`):**
  - Detects and cleanly closes unclosed shipped epics (`N/N` cards done still marked `status: active`), open release-gate cards on already-tagged versions, and open linked shipped/`public_ref` cards (`--dry-run` default, `--apply` transitions statuses and checkpoints affected epics with **strictly zero file deletions**), backed by `DOC-21` in `cns doctor`, `docs/RELEASE_PLAYBOOK.md`, `CNS_AGENT_RULES.md`, `/cns-ship`, and a `14`-locale Dashboard GC & Routing Settings UI (`framework/cns_site.py`, `framework/site_assets/app.js`, `2,472` keys × `14` locales).
- **Opt-In Registration & Mailing List Banner + Settings Card (`https://updates.swarmcns.ai`, `framework/cns_chat_store.py`, `framework/cns_site.py`, `framework/site_assets/app.js`):**
  - Added an optional, zero-telemetry registration & mailing-list portal (`https://updates.swarmcns.ai` + Atom feed `https://updates.swarmcns.ai/feed.atom`) linked from `README.md`, `QUICKSTART.md`, and a compact live Dashboard top banner (`#registrationBanner`) plus **Settings → General** (`#registrationUpdatesSettingsCard`) across all `14` UI locales (RTL-safe).
  - Dismissing the banner persists `registration_banner_dismissed: true` in user-global `~/.cns/settings.json` (plus `localStorage` fallback), so it stays permanently hidden across all repositories and all future SwarmCNS upgrades while registration and the mailing list remain accessible anytime in **Settings → General**.
- **Compact `20`-Tool Default `core` MCP Profile & Creator-Scoped `cns_intake_resolve` (`framework/cns_mcp.py`, `framework/cns_mcp_http.py`, `framework/cns_intake.py`, `swarmcns_pkg/__init__.py`, `McpProfileMatrix.lean`):**
  - Added the compact **`core`** profile (`CORE_PROFILE_TOOLS`: `10` read + `2` intake + `6` CoS write + `2` claim/release = `20` tools) as the default for `cns-mcp`, `serve_stdio`, and `build_mcp_client_config`, keeping `readonly` (`33`), `owner_readonly` (`33`), `inbox_only` (`2`), `cos` (`68`), and `full` (`70`) preserved across `6` profiles (`33/33/2/20/68/70`) and verified across all **30 finite states** in `McpProfileMatrix.lean`.
  - Added universal **`cns_intake_resolve`** MCP tool (`inbox_intake` tier) and **`cns intake resolve <INB-ID> --note "..." [--reply-url "https://..."]`** CLI to mark quarantined `INB-*` intake items replied/resolved (`status: done`, zero deletions, preserving `quarantine: true` and `auto_dispatch: false`). Under `inbox_only`, closure is strictly fail-closed to items created by the same authenticated caller/token (`created_by_identity` via HTTP bearer fingerprint or stdio agent identity, with non-generic label fallback for legacy pre-v2.1.0 MCP items).
- **Core Extension Hook Boundary SPI (`framework/cns_extensions.py`, `EXTENSION_API_VERSION = "1.0"`):**
  - Pure-stdlib extension hook boundary via `importlib.metadata.entry_points(group="cns_extensions")` and programmatic registration for CLI, MCP, Dashboard tab/route, intake, and governance hooks with a cached `O(1)` zero-overhead fast path when no extensions are installed, strict `repo_posture` / zero-trust sandbox checks, and non-bypassable `HUMAN_ONLY_ESCAPE_TOOLS` and Layer-1 security gates.
- **Shippable 7+1 Advanced Test Lab & 20–50 Agent Swarm Scale Simulation & Chaos Harness (`examples/advanced-test-lab/`):**
  - Added `examples/advanced-test-lab/` (`create_lab.py`, `run_lab.py`, `scale_sim.py`, `tests/test_advanced_test_lab.py`, `tests/test_swarm_scale_sim_v21.py`; never copied by `scripts/install.py`): runs `8/8` `$0` deterministic Autopilot & Orchestration suites (`36/36` checks in `~47–51s`) plus bounded `--mode live` bake-offs and `20–50` concurrent OS-process POSIX `flock` + `--chaos` scale simulations (`0` double-claims, `0` corrupted cards, `0` lost `.cns-board/` messages).

### Fixed & Improved
- **Upgrade Path, Doctor Auto-Remediation & FinOps Pricing Hardening (`scripts/install.py`, `scripts/install_global.py`, `framework/cns_doctor.py`, `framework/cns_finops.py`):**
  - `scripts/install.py --upgrade` safely prunes obsolete legacy v1.x shipped framework artifacts inside the install dir (preserving user configs, `mandates.yaml`, and custom footers; `--no-prune-legacy` to opt out), and `scripts/install_global.py --upgrade` synchronizes both `~/.cns/trusted/OFFICIAL_MANIFEST.json` and legacy `~/.eos/trusted/OFFICIAL_MANIFEST.json` when present.
  - `cns doctor --fix` cleans leftover legacy v1.x framework files, refreshes managed `<!-- cns:start/end -->` / `<!-- eos:start/end -->` rule blocks without touching custom rules (`DOC-02`, ignoring intentional historical continuity prose), and invokes `reprice_unpriced_records()` alongside expanded `DEFAULT_PRICING_FALLBACK` (`gemini-4-helium`, `gpt-5.4-mini`, `gpt-5.4-nano`, `gpt-5.3-codex-spark`, `gpt-4o`, `gpt-4o-mini`, `o3-mini`, `claude-3-7-sonnet`, `claude-3-5-sonnet`, `claude-3-5-haiku`, `codex-auto-review`, `gpt-6.3`, `gpt-6.3-astra`) and clean effort-suffix normalization (`-high`, `-medium`, `-low`, `-xhigh`, `-thinking`) to clear stale `DOC-15` warnings.
- **CI Tracked-Only Receipt Integrity (`framework/cns_proof.py`, `framework/streams.py`):** `check_receipt_integrity()` and `scan_repo_stale_evidence()` now honor `tracked_only=True` with `ignored_paths` / `git check-ignore` when combined with `--require-hashes`, so gitignored non-receipt artifacts (such as `internal/screenshots/*`) no longer fail on fresh CI clones while missing tracked files and missing `verify-*.log` receipts still fail closed.
- **Documentation & Front-Door Readability:** Added the 46th operational handbook [`EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md`](docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) covering external bot automation across coding and non-coding streams (social mentions, X bookmarks to personal notes repos, sales/CRM inbounds, support, industry/competitor tracking, and closed-loop `cns_intake_add`/`cns_intake_resolve`), decluttered `README.md` formal verification walls, added the concise Test Lab & 20–50 Agent Scale Benchmarks table, and updated `docs/VERIFICATION.md`, `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/COMPARISON_MATRIX.md`, `docs/AGENT_PERMISSIONS.md`, `docs/FAQ.md` (`106` Q&A), operational handbooks (`46`), `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat Assistant (`framework/cns_control.py`), and all `14` `docs/i18n/` front-door translations.

## 2.0.1 — 2026-12-13

**SwarmCNS™ (CNS) `v2.0.1` — Community Security, FinOps Honesty, Watchdog Hardening & Visual Refresh.**

Ships **SwarmCNS v2.0.1** (zero-breaking-change hardening patch resolving [GitHub Issue #7](https://github.com/swarmcns/swarmcns/issues/7), tightening verification-receipt integrity and watchdog diagnostics, updating the Dashboard and plugin icon to the new neural splat emblem, and refreshing all `26` README screenshots):

### Security & Integrity
- **Unified Strict Receipt Integrity (`check_receipt_integrity()`):** `check-pr --strict`, `validate --strict`, `stale --strict`, and `cns_orchestrator.py` now share a single receipt-integrity engine that rejects same-PR mutated or forged verification receipts and card SHA-256 hash edits relative to `--base` (`exit 1` / `fail_stale_or_invalid_evidence` / `LOW` confidence) while preserving legitimate 1-commit PR verification flows (resolves Issue #7 bug #1).
- **Diff-Level Test-Weakening Heuristic (`check-pr`):** Added `analyze_test_weakening_diff()` to surface deleted test files, added skip/xfail/ignore markers, net-dropped assertions, and loosened numeric thresholds in `check-pr` JSON, Markdown Proof Packets, and Check Run annotations (warning by default; opt-in `--fail-on-test-weakening` or `pr_proof.strict_test_weakening: true` fails closed).
- **Opt-In Local Claim-Scope Hook (`cns guard install-claim-hook`) & Boundary Clarity:** Clarified Git-native coordination locks vs. OS edit/network sandboxing (`cns sandbox`) in `docs/ARCHITECTURE.md` and `SECURITY.md`, verified `check-pr --strict --strict-scope` fails on out-of-`owns_paths` edits, and added pure-Python `cns guard install-claim-hook` (`pre-commit` / `pre-push` / `both`) to reject out-of-scope edits and stale `claim_epoch` commits locally.

### Fixed
- **Honest FinOps CLI & Unpriced Model Accounting (Issue #7 bugs #2, #3, #4):**
  - Unmetered verified cards now emit `null` in JSON (`cost_per_verified_card_usd`, `verified_cost_usd`, `rework_cost_usd`, `unattributed_cost_usd`) and render `No telemetry` / `—` across `cns usage leaderboard`, `--share-card`, `usage show`, and `usage record` instead of `$0.000` / `$0`.
  - Unknown/unpriced models (e.g., `claude-sonnet-4-7`) record `cost_usd: null`, `unpriced: true`, `has_cost_telemetry: false`, and explicit `pricing_warnings` without masquerading as `$0` priced telemetry, while tracking `unpriced_events` and `unpriced_tokens`.
  - Added `gpt-5.3`, `gpt-5.3-codex`, and `gpt-5.2-codex` starter fallback rates and restricted `_match_pricing_model()` prefix fallback strictly to dated snapshots / `-latest` / `@tag` / `:tag` (never crossing version dots like `gpt-5.3 -> gpt-5` or tier suffixes like `gpt-6-mini -> gpt-6`), tagging prefix matches as `cost_source: prefix_fallback` and surfacing them via `DOC-15` (`cns doctor`). Fixed sibling tier inference in `framework/cns_llm_router.py`.
- **Alternating Retry-Loop Detection (`detect_transcript_retry_loop()`):** Added a bounded `2N` failure sliding window (resetting cleanly on any succeeding tool result) so alternating `A/B/A/B` failure loops trigger stall detection alongside consecutive streaks.
- **Monotonic Owner Inbox `Acked At` Watchdog Anchor:** `ack_owner_inbox()` now preserves `first_acked_at` across re-acks while tracking `Last Acked At` and `Re-Ack Count` (warning at `>= 3`), preventing repeated re-acks from indefinitely resetting the `raised_budget_unclaimed` watchdog.
- **Structured `StaleClaimEpochError` & 4-Signal Reclaim Liveness:** `claim`, `release`, and `update` now emit structured `StaleClaimEpochError` CLI/JSON diagnostics (`expected_epoch`, `actual_epoch`, `current_holder`), post a best-effort board notice to the displaced agent, and persist 4-signal `reclaim_liveness` (`sleeping|dead|active|unknown`) in card History and the Dashboard Card Inspector across all `14` UI locales.
- **Release Workflow Discussion Fallback:** `.github/workflows/release.yml` now falls back to `GH_TOKEN` (and warns non-fatally) if a legacy personal discussion PAT hits `FORBIDDEN`, ensuring release creation never blocks downstream PyPI or MCP Registry publishing.

### Visual & Brand Polish
- **Neural Splat Emblem & Dashboard Polish:** Updated the Dashboard favicon (`index.html`, `embed.html`, `replay.html`), topbar `.brand-mark`, `docs/images/brand/swarmcns-favicon-splat.svg` / `favicon.ico`, and plugin icons (`plugins/antigravity-swarmcns/assets/logo.svg`, `plugins/claude-swarmcns/.claude-plugin/icon.png`) to the new coral-on-navy neural splat mark; added `1px` dark-mode rim polish on `.brand-mark` and responsive `1265px` tab-strip spacing; and refreshed all `25` Dashboard screenshots plus the Collision Lab Metaswarm negotiation screenshot (`docs/images/metaswarm-live-negotiation.jpg`).

## 2.0.0 — 2026-12-12

**SwarmCNS™ (CNS) is the Central Nervous System for AI agent swarms — like a CMS, for agents.**

Ships **SwarmCNS v2.0.0** (rebrand from EOS to **SwarmCNS / CNS**, Fair Source `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge license transition, and zero-breakage dual-read compatibility; pure Python 3.10+ stdlib + `PyYAML`, **lightweight core by default**):

### Changed
- **Rebrand (`EOS` → `SwarmCNS` / `CNS`):** Renamed canonical product identity (*Central Nervous System for AI agent swarms — like a CMS, for agents*; natural phrases like *"card this in your CNS"* / *"add this to your CNS"*), repository (`github.com/swarmcns/swarmcns`), domain (`swarmcns.ai`, `mcp.swarmcns.ai`, `support@swarmcns.ai`), PyPI package (`swarmcns`), MCP server (`ai.swarmcns/swarmcns`), and `cns_*` modules/CLI (`cns`, `swarmcns`, `cns-mcp`, `swarmcns-mcp`).
- **License Transition (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge):**
  - Core framework and CLI are now **Fair Source (`FSL-1.1-Apache-2.0`)** — free unlimited internal commercial & personal use, auto-converting to `Apache-2.0` after 2 years (see [fsl.software](https://fsl.software) and [fair.io](https://fair.io)).
  - Repo-touching CI Actions (`actions/cns-proof-check/`), IDE plugins (`plugins/`), skills, and CI templates (`examples/ci/`) are **`Apache-2.0`**.
  - Historical releases `<= v1.10.x` published under the legacy name (`novaspivack/eos`) remain irrevocably **`AGPL-3.0-only`**.
- **Zero-Breakage Dual-Read Compatibility & Migration:**
  - Dual-read support for legacy `_eos/` directories, `EOS_*` environment/config keys, and `+eos-inbox` email aliases.
  - Deprecated `eos` and `eos-mcp` CLI aliases remain active with a 12-month / `v3.0` sunset window.
  - Added `cns migrate` and `cns service migrate-launchd` plus CI action/workflow forwarders for seamless upgrades.

## 1.10.4 — 2026-12-12

**EOS is the agentic nervous system — a breakthrough cross-platform coordination layer for AI agents and swarms.**

Ships **EOS v1.10.4** (zero-breaking-change Design Direction Sprint, read-only `product_designer` persona, `design_studio` team, silent Dashboard auto-refresh polling & tighter Safe Upgrades docs release; 100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, **lightweight core by default**):

### Added
- **Design Direction Sprint (`design-direction-sprint` blueprint, `design-to-delivery` composable workflow, 3 new card templates):** A two-stage, IDE-agnostic and model-agnostic methodology for comparing several visual directions or overhauling a cluttered information architecture before anything is built.
  - Stage 1 runs a precedent lookup and a code-grounded IA noise audit (`NC-01..NN` cut list, `design-precedent-audit`), builds one offline interactive HTML direction portfolio comparing `Current (Before)` with 3–4 distinct directions using only the product's own design tokens (`design-direction-portfolio`, strip-by-strip band-count meters, Light/Dark/RTL toggles, deep links `?theme=&vp=&v=&s=&open=&dir=rtl`), and runs independent Desktop/Mobile/Light/Dark/RTL visual QA.
  - A **human direction pick** gates everything after it: no production code changes before the pick. Stage 1b (`design-pattern-spine`, `include_app_wide_spine=true`) then weaves the chosen direction across every app view and defines shared primitives.
  - **Mobbin is the preferred precedent source** when its MCP/plugin is installed; when absent, a single polite non-blocking install tip is shown and the sprint continues via `--var precedent_source=auto|mobbin|refs_dir|first_principles` and `--var refs_dir="..."` (local screenshots, brand kit, tokens) or transparent model judgement tagged `Judgement:` / `First-Principles:`. External citations are never fabricated.
  - **Opportunistic craft-skill composition:** `detect_design_sprint_capabilities()` surfaces locally installed craft skills such as `modern-web-guidance` across IDE skill roots (`.agents/skills`, `.claude/skills`, `~/.gemini/config/skills`, `~/.codex/skills`, `~/.cursor/skills`) without hard-depending on them.
  - `/eos-design` gains a **Design Mode Selector** routing multi-direction exploration and IA overhauls to the sprint alongside `rigorous-design-loop` and `system-redesign-audit` (Antigravity, portable agent plugin, and Claude Code command), and `/eos-flow` lists `design-to-delivery`.
- **Opt-in read-only `product_designer` persona and `design_studio` team:** `product_designer` (`can_edit_code: false`, `allowed_write_paths: ["specs/**", "docs/**"]`) is seated in `product_discovery`, and the new fifth named team `design_studio` (`lead: product_designer`, `default_workflow: design-to-delivery`) bundles it for design-led work. EOS now ships **13** optional specialist personas, **5** named agent teams, **4** composable starter workflows, **19** loop blueprints, and **28** card templates; `epic.py personas` and `epic.py teams` help text and the assistant knowledge reflect the new catalog.

### Fixed
- **Silent Chromium Dashboard auto-refresh polling:** `/api/board` and `/api/snapshot.json` accept `?if_none_match=<etag>` and answer unchanged state with a compact `200 {"unchanged": true, "etag": ...}` (standard `If-None-Match` still returns `304`), so Chromium DevTools no longer logs `net::ERR_ABORTED` for bodyless `HTTP/1.0` `304` polls.
- **FinOps KPI cards at narrow widths and RTL:** Scoped `.finops-kpi-grid` responsive `clamp(...)` sizing, `tabular-nums`, and logical inline padding keep large dollar values readable at `1280px` and in right-to-left layouts.

### Changed
- **Tighter `Safe Upgrades` walkthrough:** `README.md`, `QUICKSTART.md`, and `docs/INSTALLATION.md` now present safe upgrades as four short steps, and the localized front-door pages are re-synced.
- **Docs, handbooks & assistant knowledge:** `docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md` documents the sprint, the 3-tier precedent ladder, craft-skill composition, and `product_designer` / `design_studio` usage with runnable commands; the Workflows/Teams/Personas and Templates/Blueprints handbooks, FAQ, Vocabulary, Architecture, Platform Architecture Map, Comparison Matrix, Verification report, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and the `$0` Dashboard chat assistant carry the updated counts.

## 1.10.3 — 2026-12-11

**EOS is the agentic nervous system — a breakthrough cross-platform coordination layer for AI agents and swarms.**

Ships **EOS v1.10.3** (zero-breaking-change single-command upgrade speed, repo-scoped FinOps, 1-click Dashboard cost import, RFC-compliant `304` polling & mandatory Gate 5B live QA release; 100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, **lightweight core by default**):

### Fixed
- **Fast `< 5s` Single-Command `install.py --upgrade` (`scripts/install.py`):**
  - Passed `--no-epics` to the post-upgrade `epic.py doctor` check with live progress output so upgrading large 90+ epic repositories completes in seconds instead of silently hanging for up to 120s running full epic-by-epic validation (users can still run `python3 eos/epic.py doctor` anytime for full validation).
  - Automatically refreshes repo-scoped FinOps usage telemetry (7-day window, `--no-ingest` to opt out) during `--upgrade` so upgrading users no longer need a separate manual ingestion command.
- **Repo-Scoped Claude Code & Codex Session Ingestion (`framework/eos_finops_parsers.py`, `framework/epic.py`, `framework/eos_finops.py`):**
  - Scoped `claude` (`~/.claude/projects/<encoded-cwd>/` + header `cwd`) and `codex` (`session_meta.payload.cwd`, including `>16 KiB` `session_meta` headers) to the target repository and its linked worktrees by default (with negative `scope_ok: False` caching in `ingest_state.json`, preserving backward compatibility for cwd-less synthetic fixtures, and adding `--all-repos` opt-out on `epic.py usage ingest`) so unrelated repositories never pollute a repo's FinOps totals.
  - Added `claude-haiku-5-5` starter fallback pricing in `DEFAULT_PRICING_FALLBACK`.
- **RFC-Compliant `304 Not Modified` Polling & Auto-Refresh In-Flight Guards (`framework/eos_site.py`, `framework/site_assets/app.js`):**
  - Removed `Content-Length: 0` from `_send_304()` (with `Cache-Control: no-cache`) and added in-flight polling guards (`boardRefreshInFlight` / `snapshotRefreshInFlight`) plus `cache: "no-cache"` conditional fetches in `app.js`, eliminating `net::ERR_ABORTED` background polling errors in Chromium.

### Added
- **1-Click Dashboard "Import IDE Costs" Button (`POST /api/finops/ingest`, `framework/eos_site.py`, `framework/site_assets/app.js`, all 14 UI locales):**
  - Added CSRF-protected writable `POST /api/finops/ingest` (and Portfolio `/api/repos/<id>/finops/ingest`) returning the ingested summary and refreshed leaderboard, wired to a localized **Import IDE Costs** button (`#finopsIngestBtn` / `#finopsNoticeIngestBtn`) in the FinOps tab across all 14 Dashboard UI locales (`2,393` keys × `14` locales).
- **Mandatory Gate 5B Live Local E2E & Real-Browser Verification (`docs/RELEASE_PLAYBOOK.md`):**
  - Added **Gate 5B** as a hard pre-push blocker requiring literal local `install.py --upgrade` timing, real-session FinOps checks, and live `site serve` browser QA (`0` console errors, `0` failed/aborted network requests, visually inspected screenshots) before any release push or tag.

## 1.10.2 — 2026-12-11

**EOS is the agentic nervous system — a breakthrough cross-platform coordination layer for AI agents and swarms.**

Ships **EOS v1.10.2** (zero-breaking-change FinOps ingestion performance & CLI ergonomics hotfix release; 100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, **lightweight core by default**):

### Fixed
- **O(N) Batched Usage Ledger Ingestion (`framework/eos_device.py`, `framework/eos_finops.py`, `framework/eos_finops_parsers.py`):**
  - Replaced the `O(N²)` per-event load/serialize/atomic-write loop on `.eos-local/usage_ledger.json` (and repeated `.eos-local/finops_rollup.json` fingerprint reads) inside `ingest_local_sessions()`, `ingest_opencode_sqlite()`, and `_record_otlp_events_to_ledger()` with a single-lock `eos_device.record_usage_events_batch()` pass and `eos_finops.load_archived_fingerprints()`. Scanning tens of thousands of Claude Code, Codex, and Antigravity events now completes in seconds with a single atomic `0600` ledger write instead of stalling.
  - Added bounded warning deduplication (`_cap_warnings()`, preserving at least one sample of every distinct warning code plus a `warnings_truncated` summary and `total_warnings` count) so verbose historical session logs never flood JSON output with tens of thousands of repetitive `unrecognized_event` entries.
  - Guarded unreadable/sandbox-restricted session roots in `_discover_tool_files()`, `_discover_antigravity_transcripts()`, and `_discover_opencode_sqlite_files()` against `OSError`/`PermissionError` (emitting an `unreadable_root` warning instead of aborting ingestion).
  - Added starter fallback pricing prefixes for `gpt-6` and `codex-auto` in `DEFAULT_PRICING_FALLBACK` (overridable via `.eos-local/pricing.json` or `~/.eos/pricing.json`) while keeping unknown models honestly `unattributed`.

### Added
- **`--since-hours` CLI Alias (`framework/epic.py`, `tests/test_v1102_batched_usage_ingest.py`):**
  - Added `--since-hours` as an alias for `--since` on `epic.py usage ingest` (reusing the existing mtime lookback cutoff so older log files are skipped before reading).

## 1.10.1 — 2026-12-11

**EOS is the agentic nervous system — a breakthrough cross-platform coordination layer for AI agents and swarms.**

Ships **EOS v1.10.1** (zero-breaking-change hotfix, multi-IDE FinOps, fast search index & community-feedback patch release; 100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, **lightweight core by default**):

### Fixed
- **Sub-3s Dashboard Startup (`site serve`), `O(N)` Privacy Scan & Instant `doctor --ack` (`framework/eos_privacy.py`, `framework/eos_doctor.py`, `framework/eos_site.py`, `framework/streams.py`, `framework/epic.py`, `framework/site_assets/app.js`):**
  - Added thread-local, re-entrant `eos_privacy.repo_scan_scope()` memoizing stream maps, `_stream_paths()`, and `PRIV-06` epic scopes across a `check_privacy()` pass — cutting 100-epic privacy scans from ~51s to ~1.0s (`O(N²)` → `O(N)`).
  - Removed synchronous `check_post_upgrade_notice()` / `run_doctor()` from `site serve` `GET /` under `build_lock` and exposed non-blocking `GET /api/doctor/notice` (and `/api/repos/<id>/doctor/notice`) backed by a 300s cached background thread + async Dashboard Overview poll, ensuring `GET /` loads in `< 3s` even on 100-epic repositories immediately after upgrade.
  - Made plain `epic.py doctor --ack` stamp `.eos-local/last_seen_eos_version.json` instantaneously via `eos_doctor.fast_ack_report()` without forcing a full slow scan (flags like `--fix-*` or `--strict` still run the full scan).
- **Antigravity `PreToolUse` Card-Creation Guard Allow Contract (`plugins/antigravity-eos/hooks/eos_card_guard.py`):**
  - Fixed `eos_card_guard.py` returning `{}` on allowed Antigravity `toolCall` payloads (which Antigravity's protojson `PreToolUse` runner treated as `deny`, blocking normal `write_file` calls). Allowed Antigravity payloads now explicitly emit `{"decision": "allow"}`, blocked `_eos/EPIC.md` and `_eos/work/*.md` raw writes still emit `{"decision": "deny", "reason": "..."}`, and Claude Code / Cursor payloads retain exact `{}` / `hookSpecificOutput` compatibility.
- **Quiet Passive Auto-Sentinels on Dashboard Overview (`framework/eos_sentinel.py`, `framework/site_assets/app.js`, 14 locales):**
  - Updated `sync_epic_auto_sentinel()` to skip standing/ledger/triage streams (`CRM`, `Ideas`, `Inbox`, `Roadmap`, `Watchlist`, `Advisory`, `Notes`, `Bugs`) that never terminate at `done == total`, and stamped checkpoint/release markers with `origin: "auto"` (preserving `origin: "explicit"` for `sentinel set`/`wait`, `next_series`, `BLOCKED`, and operator-edited sentinels).
  - Updated the Dashboard Overview banner to alert only on `BLOCKED`, explicitly chained, or live-swarm `PENDING` sentinels (filtering passive `origin: "auto"` and legacy `auto-sentinel` bookmarks), showing a clean localized summary count when multiple sentinels alert instead of gluing one sentinel's notes onto unrelated epics while keeping passive sentinels viewable and clearable in **Board & Swarms**.
- **Multi-IDE FinOps Stages, Unmetered Cost Honesty, Modern Pricing & Antigravity Transcript Ingestion (`framework/eos_finops.py`, `framework/eos_finops_parsers.py`, `framework/epic.py`, `framework/site_assets/app.js`, 14 locales):**
  - Fixed `release` and `reclaim` lifecycle markers hardcoding `stage="release"`/`"reclaim"` (which previously bucketed all verified cards under `RELEASE` instead of `S1`/`S2`/`BUG`), and updated `compute_finops_leaderboard()` so legacy `RELEASE`/`RECLAIM`/`VERIFY` stages defer to the card's actual stage.
  - Stopped tagging zero-token lifecycle markers as `cost_source="explicit"` (`$0.0000`); propagated known tool/model metadata from cards or env vars across all IDEs; added `has_cost_telemetry`, `unmetered_cards`, and honest `—` / **No telemetry** Dashboard badges + multi-IDE `epic.py usage ingest --tool all` instructions across all 14 locales.
  - Expanded `DEFAULT_PRICING_FALLBACK` across modern Google Gemini (`gemini-4-neon`/`hydrogen`/`carbon`, `gemini-3`/`3.1`), Anthropic Claude (`claude-opus-5-5`/`sonnet-5-5`/`4-6`), OpenAI (`gpt-5.4`/`5.2`/`o4-mini`), DeepSeek, Grok, Llama, and Mistral models with `-high`/`-medium`/`-low`/`-xhigh` effort-suffix normalization.
  - Added bounded, read-only, metric-only Antigravity transcript ingestion (`~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl`, reading only model/token/timestamp metrics with repo-path matching and idempotent fingerprint deduplication) alongside Claude Code, Codex, OpenCode, and Devin so `epic.py usage ingest --tool all` works seamlessly across every supported IDE.

### Added
- **Default `< 1s` Fast-File Across All Streams, `epic.py bug` Parity & `fast_filed` Triage Stamp (`framework/epic.py`, `framework/eos_backlog.py`, `framework/eos_hygiene.py`, `framework/streams.py`, `framework/site_assets/app.js`, rules & skills):**
  - Upgraded `epic.py bug` to full fast-path parity with `epic.py card`/`new`: optional `--epic` (auto-routing to an active epic or default triage/private stream and never silently picking a `status: complete` epic unless passed explicitly), `--repo`, `--private`, `--batch-json`, `--acceptance`, `--render-validate` (default ON), and `--json`.
  - Made `< 1s` 1-call fast-file the default across all streams, automatically stamping `fast_filed: true` (plus neutral basename `source_repo:` on cross-repo filing) when acceptance/spec fields are omitted, surfacing **Fast-filed · Needs Triage** in `epic.py backlog hygiene`, `epic.py promote`, `/eos-plan`, and the 14-language Dashboard Card Inspector, and clearing the stamp on `promote` or `epic.py triage ... --mark-triaged`.
  - Documented universal 1-line cross-repo commands (`eos bug --repo <path>` / `eos card --repo <path>`) in `plugins/antigravity-eos/rules/AGENTS.md`, `instructions/EOS_AGENT_RULES.md`, and `/eos-bug` / `/eos-card` / `/eos-plan` skills.
- **Fast `< 100ms` SQLite-Backed CLI Card & Epic Search Index (`epic.py find` / `search` / `cards`, `framework/eos_recall.py`, `instructions/AGENTS.example.md`, `plugins/antigravity-eos/rules/AGENTS.md`):**
  - Added `epic.py find` (aliases `search`, `cards`) backed by incrementally `mtime`-refreshed `card_index` / `epic_index` / `card_fts_*` tables inside `.eos-local/recall_index.sqlite`, supporting optional full-text queries, structured filters (`--repo`, `--epic`, `--stream`, `--status open|todo|in_progress|blocked|done|...`, `--kind`, `--severity`, `--tag`, `--owner`, `--fast-filed`, `--exclude-private`, `--limit`, `--json`), compact `--epics` / `--all-epics` repo index mode, `PRIV-06` isolation, and read-only `:memory:` fallback so local and cross-repo agents never need to crawl `specs/` directories.
- **Community Fixes — Recency-First Reclaim Diff Budget & `Acked At` Unclaimed Watchdog Anchor (`framework/eos_diff.py`, `framework/eos_orchestrator.py`, `framework/eos_config.py`):**
  - Ordered dirty worktree files in `eos_diff.py` recency-first (descending worktree `mtime`, deterministic path tie-break) among non-generated source files, deprioritized generated/lock/minified/build files and `.gitattributes` `linguist-generated` paths to the end, and added a generous per-file backstop (`120` lines / `16 KiB`) with explicit omitted line/byte markers while preserving `24 KiB` total bounds and secret redaction.
  - Added `orchestrator.unclaimed_watchdog_anchor: ack | escalation` (default `ack`) in `eos_orchestrator.py` so acknowledged `[Budget Escalation]` Owner Inbox entries continue watching from their existing `Acked At` timestamp (stopping cleanly on claim activity, close, or re-block) across both solo and multi-user local/shared inboxes.

### Localization
- Synchronized **14-language RTL Dashboard UI** to **`2,388` keys/locale** (`+9` keys across `en`, `es`, `fr`, `de`, `pt`, `ja`, `zh`, `zh-TW`, `ar`, `ko`, `hi`, `it`, `nl`, `he`) and all **`14` `docs/i18n/` front-door translation files** at exact SHA-256 parity.

## 1.10.0 — 2026-12-11

**EOS is the agentic nervous system — a breakthrough cross-platform coordination layer for AI agents and swarms.**

Ships **EOS v1.10.0** *(promoted directly from `v1.9.4` — no separate `v1.9.4` tag was published; `v1.9.3` → `v1.10.0`; 100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, zero mandatory API keys, **lightweight core by default — all personas, teams, composable workflows, panels, gates, and model routing are 100% opt-in**)* — **Named Agent Teams (`4` Teams), `12` Opt-In Specialist Personas & Product On-Ramp, Composable & Bounded-Recursive Workflows (`3` Starter Workflows, `/eos-flow`), Hybrid Dialectical Panels with Live Human Seats (`/eos-panel`), Autopilot Persona/Model/Methodology Routing & Bounded `consult`, `$0` Offline Backlog Hygiene & Bulk Ops, Breakthrough Discovery (`8` Strategies), Stream Governance, Optional Per-Task Model Routing (`eos models` + OpenRouter), Opt-In External Skill Catalogs, `$0` Wake-on-Release, Remote CAS Leases, Approved-Base PR Proofs, Signed Build Provenance, Contributor Fork Mode, Plan/QA Gates, Reviewer Sandbox, `$0` Digest & Dependency Hygiene**: expands formal verification to **`63` Lean 4 modules / `550` public theorems (`462` public `decide`, `164` private, `714` total theorems, `0 sorry`, `0 axiom` on `leanprover/lean4:v4.14.0`)**, **`10` TLA+ models / `20` configs (`2,992,338` Fixed / `2,994,940` total states)**, **`69` typed MCP tools across `5` profiles (`33/33/1/67/69`, protocol `2025-06-18` `ToolAnnotations` + `structuredContent`)**, **`8` `eos://` resources**, **`16` slash commands / `17` bundled AGPL-3.0 skills**, **`45` operational handbooks**, **`93` FAQs**, **`3` composable starter workflows**, **`18` loop blueprints**, **`25` card templates**, **`4` named agent teams**, **`12` optional specialist personas**, **`9` mandate templates**, **`12` LLM provider presets**, and **14-language RTL Dashboard (`2,379` keys/locale)** + **`14` `docs/i18n/` front-door files**:

### Added
- **Mechanical `PreToolUse` Card-Creation Guard, Instant-Card-First & Idempotent Background Enrichment (`plugins/antigravity-eos/hooks/eos_card_guard.py`, `framework/eos_config.py`, `epic.py new --auto-link`):**
  - Adds pure-stdlib cross-IDE `PreToolUse` hook (`eos_card_guard.py` via `plugins/antigravity-eos/hooks.json`) blocking raw blind file creation under `_eos/EPIC.md` or `_eos/work/*.md` while allowing targeted edits and test/temp paths, enforcing instant `epic.py new` creation first.
  - Adds policy-driven idempotent background enrichment (`stream_settings.<stream>.enrichment` with `enriched_at`/`enrichment_status` and `--enrich`/`--no-enrich`/`--created-by`), plus `$0` `epic.py new --auto-link` populating up to `3` `PRIV-06`-safe `related:` "see also" links via offline recall.
- **`12` Opt-In Specialist Personas, `4` Named Agent Teams, Hardened Read-Only Containment, `product-onramp` & Bounded `docs/REPO_MAP.md` (`framework/eos_blueprints.py`, `framework/eos_security.py`, `framework/eos_templates/personas/`, `framework/eos_templates/teams/`, `product-onramp.yaml`):**
  - Adds `12` opt-in specialist personas (`epic.py personas catalog|enable`: `backlog_curator`, `backlog_decomposer`, `breakthrough_strategist`, `codebase_mapper`, `domain_expert`, `program_manager`, `requirements_analyst`, composable `researcher` with `research_access`, `scientist`, `security_auditor`, `solutions_architect`, `technical_writer`) with hardened read-only containment (`claim`, `release`, PR Proof, Autopilot diff + zero-diff audit support, `persona` in `canonical_card_execution_hash()`, and strict `is_doc_or_spec_path()`), plus `4` opt-in named agent teams (`epic.py teams list|show|enable`: `core_delivery`, `product_discovery`, `program_governance`, `research_lab`, supporting first-class `human` / `human:<handle>` member or `lead`).
  - Adds the conditional-DAG [`product-onramp.yaml`](framework/eos_templates/blueprints/product-onramp.yaml) blueprint (`has_existing_code`, `include_security_precheck`) and fenced bounded `docs/REPO_MAP.md` auto-brief (`format_repo_map_brief_block()`, opt-out `--no-repo-map`).
- **Composable & Bounded-Recursive Workflows (`3` Starter Workflows, `epic.py workflow`, `epic.py loop evaluate`, `/eos-flow`), `epic.py methodology list|recommend` & Autopilot Cognitive Methodology Routing (`framework/eos_blueprints.py`, `framework/eos_methodologies.py`, `framework/eos_autopilot_kernel.py`, `modules/autopilot/autopilot.py`, `framework/eos_plan_gate.py`, `framework/eos_board.py`):**
  - Adds `3` composable & bounded-recursive starter workflows (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`; `max_depth <= 6`, `<= 40` cards, `loop.max_iterations <= 10`) alongside `epic.py workflow list|show|plan|apply`, `epic.py loop evaluate`, `$0` `epic.py methodology list|recommend`, slash command `/eos-flow` (`16` slash commands / `17` skills total), and 44th handbook [`WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md`](docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md).
  - Adds `resolve_headless_worker_model_route()`, `EOS_MODEL_*` env wiring (`EOS_MODEL_PROFILE`, `EOS_MODEL_PROVIDER`, `EOS_MODEL_ID`, `EOS_MODEL_FAMILY`) enforcing `writer_model_family` cross-model verification (`Writer != Auditor`), `autopilot.cognitive_methodologies` routing, and fail-closed `awaiting:` human-gate safety.
  - Adds loop-safe bounded `--kind consult` (`consult_before_reject` / `consult_wait_seconds` / `max_consult_rounds`, Consult-Before-Reject), optional Gherkin (`Given/When/Then`) acceptance criteria (`epic.py new --ac-format gherkin` + monotonic `plan_gate.require_gherkin_ac` / `gherkin-ac-required`), and opt-in `docs_sync` living-docs QA check (`docs-required`).
- **`$0` Offline Backlog Hygiene & Safe Dry-Run-By-Default Bulk Card Operations (`framework/eos_hygiene.py`, `framework/eos_bulk.py`, `framework/eos_backlog.py`):**
  - Adds pure-stdlib `$0` `epic.py backlog hygiene` (`--stale-days`, `--duplicate-threshold`, `--check-gherkin`, `--include-private`, `--strict`) with strict `PRIV-06` disjoint partitioning (`private_findings`), plus `eos_backlog.py` `DOC-12` overlap partition fix.
  - Adds safe dry-run-by-default `epic.py bulk` (`--apply` required to write; `--epic`/`--all-epics`, `--ids`, status/stage/tag/lane/owner/persona/`--match` filters, tag/field/related/decision/`--replace-text` updates preserving `## History` and `evidence_hashes`, and Skeptic-safe `done`/`moved` refusal).
- **Multi-Strategy Breakthrough Discovery Pack & Multi-Round Dialectical Panels (`breakthrough-discovery.yaml`, `breakthrough-spike.yaml`, `dialectical-panel.yaml`, Handbook #43):**
  - Adds 8-strategy [`breakthrough-discovery.yaml`](framework/eos_templates/blueprints/breakthrough-discovery.yaml) blueprint (`18` total) and [`breakthrough-spike.yaml`](framework/eos_templates/cards/breakthrough-spike.yaml) template (`25` total) with automatic `$0` stuck/rewind recommendations (`eos_methodologies.py`) and 43rd handbook [`BREAKTHROUGH_DISCOVERY_HANDBOOK.md`](docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md).
  - Adds Hybrid Multi-Round Dialectical Panels ([`dialectical-panel.yaml`](framework/eos_templates/blueprints/dialectical-panel.yaml), `epic.py panel formats|plan|apply`, `/eos-panel`): `>= 3` members (default `5`), Moderator chair, `3–10` consecutively numbered dialectical rounds across `genius_team`, `tiger_team`, `user_panel`, `management_team`, `board_of_directors`, `expert_panel`, or historical-thinker analytical lenses, plus live human participant seats (`human_role`, `turn_mode`) with preserved Panel Notes, consensus, and minority dissents.
- **Unified Optional Per-Task Model Router, OpenRouter & Hard FinOps Caps (`framework/eos_llm_router.py`, `epic.py models`, `ModelRoutingBudgetGateMatrix.lean` `#59`, Handbook #42):**
  - Introduces pure-stdlib `framework/eos_llm_router.py` (`$0` local default, strictly decoupled from `companion_node`), routing `7` active task surfaces (`dashboard_chat`, `email_cos`, `inbox_triage`, `autopilot_reflex`, `headless_worker`, `cross_model_verifier`, `summarizer_and_digest`) across **`12` provider presets** (`local`, `ollama`, `lmstudio`, `openrouter`, `openai`, `anthropic`, `gemini`, `deepseek`, `xai`, `groq`, `mistral`, `openai_compat`).
  - Stores **only environment-variable names** (never raw keys) in primary-repo `0o600` `.eos-local/models.json` under strictly non-nested `.eos-local/models.lock`; enforces ordered fallback chains (`max 5` hops), per-profile circuit breakers (`3` failures → `60s` → `180s` → `600s`), anti-escalation cost guards (`zero < low < standard < frontier`), OpenRouter-aware `resolve_model_family()` on every hop (failing closed on `openrouter/auto`), `MAX_TOKENS` fail-loud (`truncated_max_tokens`), SSRF DNS/IP/redirect blocking + `4 MiB` response cap, hard daily/per-card USD caps downgrading cleanly to `$0` local mode + deduplicated Owner Inbox alert, starter fallback pricing for DeepSeek/xAI/Groq/Mistral/GPT-4.1, and 42nd handbook [`MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md`](docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md).
  - Formally proved across all `256` states in Lean 4 module `#59` `ModelRoutingBudgetGateMatrix.lean` (`v4.14.0`, `0 sorry`, `0 axiom`).
- **Opt-In External Skill Catalogs, Human-Gated SHA-256 Admission & Agent Skills `spec/` Interop (`framework/eos_skills.py`, `epic.py skills catalog|propose|admit-external`, `ExternalSkillAdmissionGateMatrix.lean` `#60`):**
  - Keeps core `eos_skills.py` and `eos_methodologies.py` 100% offline while adding strictly opt-in `skills.trusted_catalogs` (`L0` human-pinned 40-char Git commit SHAs inspected via SSRF-guarded Git Trees on `api.github.com`, Markdown-only default `allow_executable_sidecars: false`, fail-closed `64 KiB` / `1024 B` caps).
  - Enforces a mandatory OSI license gate (per-skill `LICENSE*` strictly overriding repo-root `LICENSE`), closes Unicode Variation-Selector smuggling across `eos_skills.py` and `eos_security.py`, scans companion files, adds Agent Skills `spec/` frontmatter validation + `license: AGPL-3.0` on all `17` bundled skills (`16` slash commands), surfaces quarantined `EXTPROP-*` proposals in **Audit → Governance** (`[Approve Direct]` / `[Approve Constrained]` / `[Reject]` with TOCTOU SHA-256), re-verifies catalog allowlists and hashes on every load, and proves all `192` states in Lean 4 `#60` `ExternalSkillAdmissionGateMatrix.lean`.
- **Extensible Per-Stream Settings, `PRIV-06`-Safe Custom `card_id_prefix` & `Settings → Streams` UI:**
  - Validates `^[A-Z][A-Z0-9]{1,7}$` custom prefixes (rejecting reserved tokens) across tracked `eos_repo_config.yaml`, `L0`-immutable `.eos-local/eos_local_streams.yaml`, and `_eos/EPIC.md`; sweeps 12+ bare `CARD_ID_RE`/`STAGES` sites; partitions `include_local` in `all_stages()`/`card_id_re()`; blocks tracked/public cards citing private-exclusive prefixes (`PRIV-06`); includes tracked `stream_settings` in privacy pins; and adds 4-layer stream resolution (`_defaults` → `by_kind` → inline → `stream_settings`) + **Settings → Streams** (`General | Privacy | Streams | Models & AI`) across `14` locales (`2,379` keys/locale + RTL, fixing swapped `kanban.stream_private_*` strings).
- **`$0` Wake-on-Release (`epic.py wait-card`, `board watch --wake-on-release`) & Ecosystem Interop (`evaluator-optimizer.yaml`, `eos personas import`):**
  - Appends compact metadata-only `card_freed` / `card_unblocked` events to `.eos-board/events.jsonl` (separate from human/coordinator `board read --unread`) paired with `$0` `epic.py wait-card <ID>` and `board watch --wake-on-release` (exit `14`).
  - Adds Wave-2 bounded `64 KiB` JSONL transcript retry-loop parity (`opencode`, `openhands`, `cline`, `roo`, `goose`), 15th loop blueprint [`evaluator-optimizer.yaml`](framework/eos_templates/blueprints/evaluator-optimizer.yaml), `$0` contextual recall headers in `framework/eos_recall.py`, shared pure-stdlib weighted rubric grader (`eos_bakeoff.py` / `eos_sim.py`), and zero-trust `eos personas import <path.md>` for `.claude/agents/*.md`.
- **Optional Remote Git CAS Leases (`framework/eos_remote_leases.py`, `epic.py lease`, `RemoteCasLeaseGateMatrix.lean` `#61`, `EOSRemoteCasLease.tla`):**
  - Off by default (`leases.remote_enabled: false`); adds `epic.py lease acquire|renew|release|revoke|status|verify` publishing JSON leases under `refs/eos/leases/<epic>/<card>` via `git push --force-with-lease` with strictly monotonic positive `fencing_token` checks and human-only `revoke`, formally proved in Lean 4 `#61` (`256` states, `8` public theorems) and TLC model `EOSRemoteCasLease.tla` (`4,568` Fixed states PASS / Buggy `InvSingleActiveFencedWriter` caught in `24` states).
- **Turnkey GitHub Issues (`epic.py gh work-issue`) & Outside-Contributor Fork Mode (`examples/ci/eos-fork-coordinator.yml`, `ForkContributorClaimGateMatrix.lean` `#62`):**
  - Adds `epic.py gh work-issue <N>` to turn an issue into a claimed EOS card, optional sibling worktree, and Draft PR Proof Packet body, plus `--fork` outside-contributor claim-cap and protected-path gates (`128` states, `9` public theorems in Lean 4 `#62`) and [`examples/ci/eos-fork-coordinator.yml`](examples/ci/eos-fork-coordinator.yml) with zero untrusted fork head checkout under `pull_request_target`.
- **Opt-In Symmetric Plan-First & Pre-Ship QA/Compliance/Human-Review Gates, Read-Only Reviewer Sandbox, Exit Codes `3/4/5` & `$0` Weekly Digest (`framework/eos_plan_gate.py`, `framework/eos_sandbox.py`, `framework/eos_digest.py`, `PlanAndQaGateMatrix.lean` `#63`):**
  - Keeps `plan_gate` and `qa_gate` `100%` OFF globally by default while allowing monotonic selective opt-in per spec/card (`epic.py plan-gate status|check|approve|record`, `epic.py qa-gate status|check|record`) bound to `spec_sha256`, `playbook_sha256`, harness/methodology digests, `git HEAD`, and surface tree digests with zero untrusted playbook auto-execution and human-only default `human_review` sign-off (`mandated_agent` opt-in via active mandates), proved across `256` states (`9` public theorems) in Lean 4 `#63` and documented in 45th handbook [`QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md`](docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md).
  - Adds read-only network-denied `epic.py sandbox reviewer` (`auto` / `oci` / `macos`), standardized gate exit codes (`3`=`EXIT_AWAITING_HUMAN`, `4`=`EXIT_AWAITING_APPROVAL`, `5`=`EXIT_GOVERNANCE_BLOCKED`), and `$0` offline `epic.py digest [--weekly|--lessons]` (`PRIV-06`-compliant, opt-in `--summarize`).
- **Related Repos Catalog & Offline-First Dependency / OSV Supply-Chain Checker (`framework/eos_cross_repo.py`, `framework/eos_deps.py`, `epic.py deps`):**
  - Adds slug-validated `related_repos` catalogs in `eos_repo_config.yaml` and gitignored `.eos-local/related_repos.yaml` (`epic.py deps list`, embedded cleanly in `epic.py brief`), plus `epic.py deps check [--scan-imports] [--check-latest] [--check-advisories]` (offline by default; checks lockfiles, pins, drift, deprecated SDKs, `blocked_versions`, and opt-in OSV advisories via `eos_remote_transport.py`).

### Changed
- **Stream-Scoped Skeptic Governance, 3-Tier Pre-Mutation `--override-skeptic` & Fast-Delete Trash (`SkepticDoneGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`):**
  - Defaults `skeptic.scope` to `delivery_epics` and non-code standing streams (`inbox`, `crm`, `notes`, `ideas`, `watchlist`) to `skeptic_policy: skip_non_code` while keeping code-owning cards non-overridable (`eos_backlog.promote_card` blocks code-card laundering).
  - Authorizes `--override-skeptic` pre-mutation across explicit humans (`--override-reason`), 4-proof mandated orchestrators, and unconditional worker/MCP denial (`HUMAN_ONLY_ESCAPE_TOOLS`, never on `eos_release`); stamps honest `skeptic_override_*` provenance; adds 10-second Dashboard Trash/Archive Toast **Undo**, quick `🗑` on unclaimed Inbox cards, `✅ Mark Done` + `Close Anyway (Human Override)`, agent-trash protections on `done`/verified/`BUG`/audit cards, `.eos-local/flight_recorder.jsonl` logging, and `eos_proof.py` `dropped`/trashed hardening.
- **`IDE-33` Budget Reclaim Auto-Resolve, `IDE-34` 3-Tier `push_policy` + `RL-10` & Discussion `#5` Polish:**
  - Auto-resolves deduplicated `[Budget Escalation]` Owner Inbox entries on clean reclaim after budget raise; standardizes 3-tier `push_policy` (`no_push` default, `push_on_release`, narrowed `push_on_complete`) enforced by `AutoPrGateMatrix.lean`, `RL-10` (`eos_rules_lint.py`), and advisory `eos guard` push warnings; and refreshes `<!-- eos-latest-release:start/end -->` markers in `.github/workflows/release.yml` (`EOS_DISCUSSION_PAT`).
- **MCP `2025-06-18` `ToolAnnotations`, `structuredContent` (`69` Tools) & Multi-MCP Guardrail:**
  - Expands MCP from `60` to **`69` tools** (`33` `readonly` [adding `eos_models_status`, `eos_skills_catalog_search`, `eos_backlog_hygiene`, `eos_bulk_preview`, `eos_personas_catalog`, `eos_teams_list`, `eos_workflows_list`, `eos_workflow_plan`] / `33` `owner_readonly` / `1` `inbox_only` / `67` `cos` [adding `eos_skills_propose_external`, `eos_bulk_apply`, `eos_workflow_apply`] / `69` `full`), emits complete `ToolAnnotations` (`title`, `idempotentHint`, `openWorldHint: false` on `65` offline tools / `true` on `4` outbound tools) and `structuredContent` alongside `content[0].text` on `protocolVersion >= "2025-06-18"`, and adds `check_mcp_sibling_configs()` (`eos doctor` / `eos guard`).

### Security & Hardening
- **Router, Skill-Catalog, Override, Trash, Approved-Base PR Proof & Build Provenance Security Ratchets (`scripts/check_eos_invariants.py`, `framework/eos_proof.py`, `.github/workflows/publish-pypi.yml`):**
  - Enforces **Approved-Base Monotonic PR Proof Policy** (`approved_base_monotonic` / `approved_base_commit` via `merge-base`) so PR branches can tighten checks but never weaken `pr_proof`, `protected_paths`, `holdout.paths`, or `skeptic` policy from the approved base; adds SLSA build provenance attestations (`actions/attest-build-provenance` SHA-pinned `v4.2.2`) to PyPI wheel/sdist builds in [`.github/workflows/publish-pypi.yml`](.github/workflows/publish-pypi.yml) (`gh attestation verify`).
  - Adds Groq (`gsk_`), xAI (`xai-`), and OpenRouter (`sk-or-v1-`) to `eos_secret_patterns.py`; strips `x-goog-api-key` on HTTP redirects in `eos_remote_transport.py`; locks `framework/eos_llm_router.py`, `.eos-local/models.json`, and `eos_local_streams.yaml` at `L0`; enforces `HUMAN_ONLY_ESCAPE_TOOLS` coverage for Skeptic overrides and external skill admission; pins `.eos-local/plan_qa_receipts.json` and `.eos-local/related_repos.yaml` in never-tracked ratchets; enforces read-only persona containment (`claim`/`release`/PR Proof/Autopilot + `canonical_card_execution_hash()`), `</eos_repo_map_data>` fence neutralization, `PreToolUse` card-creation guard (`eos_card_guard.py`), and `PRIV-06` disjoint hygiene/backlog partitioning; and passes `63` Lean 4 modules (`550` public / `462` `decide` / `714` total / `0 sorry` / `0 axiom`) + `10` TLA+ models (`20` configs, `2,992,338` Fixed / `2,994,940` total states).

## 1.9.3 — 2026-12-10

**EOS is the agentic nervous system — a breakthrough cross-platform coordination layer for AI agents and swarms.**

Ships **EOS v1.9.3** (100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, zero mandatory API keys) — **Posture-Aware Defensive Privacy, 5-Plane Publication Audit (`eos audit-public`), Fast-Path Carding & Context-Budget Ratchet**: expands formal verification to **`58` Lean 4 modules / `480` public theorems (`433` `decide`, `0 sorry`, `0 axiom`)**, **`9` TLA+ models / `18` configs**, **`60` typed MCP tools across `5` profiles (`25/25/1/58/60`)**, **`41` operational handbooks**, **`87` FAQs**, and **14-language RTL Dashboard (`2,229` keys/locale, `+51` privacy settings keys)**:

### Added
- **4 Repository Postures × 4 Storage Tiers × 4 Policy Layers (`framework/eos_privacy.py`, `framework/eos_secret_patterns.py`, `VisibilityExceptionGateMatrix.lean`, `PublicExportFilterMatrix.lean`):**
  - Introduces `privacy.repo_posture` (`public`, `private_may_publish` [fail-safe default when a Git remote exists], `private_team` [allows shared `visibility: repo_private` CRM/ops/Knowledge Factory in private Git while `export-public` and `replay` strip `repo_private` automatically], and `local_only` [default with no Git remote]) across 4 storage tiers (`public_tracked`, `repo_private_tracked`, `local_private_gitignored`, and Layer-0 `hard_never_commit` blocking credentials, keys, PEMs, JWTs, DB URLs, SSNs, and PANs across all 4 postures).
  - Pins `{repo_posture, privacy_policy_sha256}` out-of-band in `0o600` `~/.eos/repo_privacy_ledger.json` (`epic.py privacy posture [--set <posture>]`, failing closed on tampering via `deny_policy_pin_tampered`), locks `EOS_MASTER_POLICY_PATH` outside test mode, adds human-only TOCTOU-bound exceptions (`~/.eos/privacy_exceptions.json`, `epic.py privacy exception add|list|revoke`, formally verified in `#58` `VisibilityExceptionGateMatrix.lean` `384` states / `8` theorems, never bypassing Layer-0 credentials and never exposed on MCP), upgrades `PublicExportFilterMatrix.lean` (`288` states / `9` theorems proving `repo_private_streams_always_stripped`), and enforces `PRIV-06` strict one-way `Private -> Public` references (`public_ref:`).
  - Adds `14`-language Dashboard **Settings → Privacy Posture & Human Exceptions** UI (`+51` `settings.privacy_*` keys, `2,229` keys/locale + RTL) backed by Host/CSRF/writable-gated APIs (`/api/privacy/{posture,exceptions,exception,exception/revoke,audit-public}`).
- **Offline Read-Only 5-Plane Publication Audit (`framework/eos_publish_audit.py`, `epic.py audit-public` / `privacy audit-publish`):**
  - Runs a zero-network, read-only 5-plane scan over working tree, Git index, Git history blobs, `PRIV-05`/`PRIV-06` references, and privacy posture/pins before flipping a private repository public (or auditing a public OSS repo), writing a prioritized `P0`/`P1`/`P2` punch list (`0o600`) to `.eos-local/publish_audit_<ts>.md`.
- **1-Call Fast-Path Carding, Pure-Stdlib YAML Fallback & Smart Thinking (`framework/eos_yaml_fallback.py`, `framework/epic.py`, `/eos-card`):**
  - Eliminates mechanical card-creation friction (`< 3s` single-call `epic.py new --private --auto-id` and `--batch-json` auto-assigning IDs, rendering `LEDGER.md`/`DAG.md`/`STATE.md`, and running `validate --strict`), backed by pure-stdlib `framework/eos_yaml_fallback.py` when `PyYAML` is absent in sandboxed Python interpreters (`DOC-11` checks posture, pin integrity, `local_only`+remote warnings, and PyYAML/fallback health, with `PRIV-05` deduplicated cleanly to `DOC-19`).
  - Refines `/eos-card` into **Fast Plumbing, Smart Thinking** (Mode 1 Quick Inbox Capture vs. Mode 2 Thoughtful Scoped Card) alongside the **Inbox-to-Stream Promotion Enrichment Rule** and **Think First, Bias Toward Safe Action**.
- **Always-On Context-Budget CI Ratchet, Rules & Security Seam Fixes (`scripts/check_eos_invariants.py`):**
  - Enforces byte ceilings in `scripts/check_eos_invariants.py` (`AGENTS.md <= 16,000`, `instructions/EOS_AGENT_RULES.md <= 75,000`, `instructions/AGENTS.example.md <= 28,000`, `plugins/antigravity-eos/rules/AGENTS.md <= 4,000`, total skill frontmatter `<= 5,000` chars), adds the **Coordinator Late Add-On Re-Run Audit** and **Mid-Run Rule-Update Broadcast** rules, and fixes all 8 discovered `v1.9.2` privacy seams (plus `git check-ignore` macOS CI PATH handling).

## 1.9.2 — 2026-12-10

**EOS is the agentic nervous system — a breakthrough cross-platform coordination layer for AI agents and swarms.**

Ships **EOS v1.9.2** (100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, zero mandatory API keys) — **Editorial, Positioning & 41-Handbook Overhaul** built on the `v1.9.1` runtime (`60` MCP tools across `5` profiles, `57` Lean 4 modules / `471` public theorems, `9` TLA+ models / `18` configs, `41` operational handbooks, `84` FAQs, and `14`-language RTL Dashboard):

### Changed
- **Breakthrough Front-Door & "Supercharger, Not Redundant" Positioning ([`README.md`](README.md), [`QUICKSTART.md`](QUICKSTART.md), [`docs/COMPARISON_MATRIX.md`](docs/COMPARISON_MATRIX.md)):**
  - Restructured [`README.md`](README.md) and [`QUICKSTART.md`](QUICKSTART.md) with the breakthrough **agentic nervous system** hero, explicit **"Supercharger, Not Redundant"** positioning showing how EOS makes built-in Antigravity, Claude Code, Codex, and Cursor swarms dramatically more reliable, a moved-up **Table of Contents** right after the 60-second Quick Start, **5 plain-English *Ways to Use EOS*** (Single IDE, Multi-IDE Side-by-Side, Cross-IDE/Machine Metaswarms with the inline uncoached 2-swarm proof screenshot, Optional Intelligent Constitutional Autopilot, and Domain Factories), and **What's New** tucked cleanly below the Table of Contents.
- **Standard 5-Part Handbook Architecture Across All 41 Handbooks ([`docs/DOCS_STYLE_GUIDE.md`](docs/DOCS_STYLE_GUIDE.md), [`docs/handbooks/README.md`](docs/handbooks/README.md)):**
  - Codified the uniform **Standard 5-Part Handbook Architecture** (*Executive Summary → Real-World Use Cases → Concrete High-Level Worked Example → Step-by-Step Setup & Implementation Guide → Full Technical Specification & Reference Details*) in [`docs/DOCS_STYLE_GUIDE.md`](docs/DOCS_STYLE_GUIDE.md) and rolled it out across all **41 operational handbooks** while preserving 100% of technical reference depth.
- **Clearer Knowledge Factory, CRM & Business Operations & Smart Model Routing Guidance:**
  - Clarified in [`KNOWLEDGE_FACTORY_HANDBOOK.md`](docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) and [`README.md`](README.md) that **EOS never deletes knowledge** — TTLs (`valid_until`, `ttl_days`) are strictly non-destructive doc-rot review reminders.
  - Reframed [`CRM_OUTREACH_AND_OPS_HANDBOOK.md`](docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) as **CRM & Business Operations** so partner/investor outreach and watchlists are clearly distinct from DevOps and SRE.
  - Added the **Smart 3-Tier Model Routing Advisory** for optional Autopilot (`$0` deterministic reflexes -> local Ollama, LM Studio, or vLLM or low-cost hosted models for long continuous loops -> frontier models for architecture and cross-model verification).
- **14-File Front-Door Translation & Assistant Sync ([`docs/i18n/`](docs/i18n/README.zh-CN.md)):**
  - Synchronized all 7 localized `README.<lang>.md` and 7 `QUICKSTART.<lang>.md` translations (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) at exact SHA-256 parity alongside version manifests and the `$0` Dashboard Assistant knowledge base.

## 1.9.1 — 2026-12-10

Ships **EOS v1.9.1** (100% Free / AGPL-3.0, pure Python 3.10+ stdlib + `PyYAML`, zero mandatory API keys, strict **Non-Autopilot Zero-Tax default**) — **Two-Pass Full-Stack Hardening, Safety Guards, Cross-Platform Background Services & Connector Shakeout**: expands to **`60` typed MCP tools across `5` profiles (`25` readonly / `25` owner_readonly / `1` inbox_only / `58` cos / `60` full; MCP `2025-06-18` default)**, **`16` `--client` presets** (adding `--client codex`), **`local` + `11` LLM Chat presets** (adding DeepSeek, xAI/Grok, Groq, Mistral), **`41` operational handbooks**, **`84` FAQs**, **14-language RTL Dashboard (`2,178` keys/locale)**, **`57` Lean 4 modules / `471` public theorems (`425` `decide`, `0 sorry`, `0 axiom`)**, **`9` TLA+ models / `18` configs (`2,987,770` Fixed / `2,990,150` total states)**, and **`12`-scenario `$0` Sim-Lab (`--suite extended`)**:

### Added
- **Pure-Python Destructive-Command Guard (`framework/eos_guard.py`, `epic.py guard`, `DestructiveGuardGateMatrix.lean`):**
  - Added pure-stdlib shell command safety analysis (`eos guard check-cmd --json`) catching broad `rm -rf`, `find -delete`/`-exec`, `bash -lc`/`sh -ec` wrapper recursion, `/tmp/../` traversal, `git reset --hard`, `git push --force`, `git clean -fdx`, `DROP TABLE`, and protected-path edits with `100%` destructive recall and `0%` false positives on benign dev commands (`48`-state truth table formally proved in Lean 4 module #57 `DestructiveGuardGateMatrix.lean`).
  - Added temporary directory edit-scope freezing (`eos guard freeze <path>` / `unfreeze` / `status` stored in `.eos-local/guard_freeze.json`).
- **Always-On Canonical Per-Epic Auto-Sentinels (`framework/eos_sentinel.py`, `framework/epic.py`):**
  - Every `claim`, `release`, and `checkpoint` automatically maintains `.eos-board/sentinels/<epic_id_lower>.json` (`PENDING` while cards remain open; automatic `READY` promotion when `done == total` while preserving `ci_verified_green: false` until `--ci-green` is confirmed), enabling instant downstream swarm chaining without manual setup.
- **Cross-Platform Opt-In Background Services (`framework/eos_service.py`, `epic.py service`, Handbook #41):**
  - Added pure-stdlib non-root `eos service render|install|status|uninstall` supporting `watcher`, `reflex`, `dashboard`, and `mcp_http` across macOS (`launchd`), Linux (`systemd --user` with `Persistent=true` catch-up timers), and Windows (least-privilege Task Scheduler XML), with strict `[y/N]` opt-in consent during interactive `eos init` and new [Background Services & Auto-Start Handbook](docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md).
- **Cloudflare Turnstile Web Contact Form (`examples/integrations/cloudflare-turnstile-contact-form/`, `examples/ci/eos-intake-web.yml`):**
  - Added an accessible static HTML Turnstile contact form + hardened Cloudflare Worker (server-side `siteverify`, per-IP rate limiting, `<= 32 KiB` body cap, HTML/script/BiDi stripping, HMAC-SHA256 signing) dispatching strictly into quarantined `#1 Inbox` (`web_turnstile`, `auto_dispatch: false`).
- **Four New First-Class LLM Chat Presets (`framework/eos_chat_store.py`) & `--client codex` (`framework/eos_clients.py`, `framework/eos_mcp.py`):**
  - Added direct OpenAI-compatible presets for **DeepSeek** (`DEEPSEEK_API_KEY`), **xAI / Grok** (`XAI_API_KEY`), **Groq** (`GROQ_API_KEY`), and **Mistral** (`MISTRAL_API_KEY`) alongside OpenRouter, OpenAI, Anthropic, Gemini, Ollama, LM Studio, and Custom (`local` + `11` LLM presets, env-var names only), plus `--client codex` (`16` MCP presets).
- **`garrytan/gstack`-Inspired Quality & Interop Pack (MIT Attribution, 100% Pure Python Stdlib):**
  - Added read-only policy-sandboxed local `gstack` skill discovery (`framework/eos_methodologies.py`), `eos skills context-bill --json` passive frontmatter footprint auditing, mechanical `review_contract:` release gating (`framework/epic.py`), structured `[AUTO-FIX]`/`[ASK]` triage in `/eos-audit`, and premise-challenging `/office-hours` interrogation in `/eos-plan`/`/eos-crucible`.

### Changed
- **MCP (`53 -> 60` Tools, `2025-06-18`), Streamable-HTTP Session Spec, `2×` `streams.py` Speedup & UX Polish:**
  - Exposed `7` new `cos` MCP tools (`eos_card_archive`, `eos_card_unarchive`, `eos_card_trash`, `eos_card_restore`, `eos_email_draft_outbound`, `eos_email_send_outbound`, `eos_email_process_owner` — `25/25/1/58/60` while keeping `eos_trash_purge` strictly human-only), upgraded `eos_mcp_http.py` to `2025-06-18` with `Mcp-Session-Id`, JSON-RPC batch arrays, SSE `GET /mcp`, `DELETE /mcp`, and token rotation/revocation.
  - Eliminated quadratic config/module call storms in `framework/streams.py` (`2×+` faster cold `50`-epic / `500`-card snapshot collection with `<= 10` `load_repo_config` calls), and polished Dashboard Policy Studio, Settings, `wait-human` **Attention** resume, Archive/Trash drawers, RTL (`ar`/`he`), and Mobile (`390×844`) across `2,178` keys × `14` locales.

### Security & Hardening
- **24 Cross-Seam Roto-Rooter Fixes (`SEC-01..SEC-14`, `CTL-01..CTL-09`, `RES-01`):** Fixed `eos-intake-email.yml` HMAC kwarg mismatch, MCP/ACP `exclude_private` & `inbox_only` mode clamping gaps, `eos_control.py` HTTP error secret redaction, `eos_guard` `find -delete` / `bash -lc` / `/tmp/../` bypasses, `eos_service` cross-OS dry-run `PermissionError`, `eos_webhooks` redirect header stripping, `eos_email_cos` watcher hot-loop prevention & bounce/self-loop guards, strict non-nested `_repo_claim_lock -> epic_lock` ordering, and `eos_card_lifecycle` reference-integrity checks.
- **Pass-2 Verification Pyramid Expansion:** Added `DestructiveGuardGateMatrix.lean` (`57` Lean 4 modules / `471` public theorems / `0 sorry`), permanent v1.9.1 AST ratchets in `scripts/check_eos_invariants.py`, quantitative Eval Regression Gate (`tests/test_v191_eval_regression_gate.py`), Hostile Seeded Chaos Fuzz (`tests/test_v191_hardening_chaos.py`), `12`-scenario extended `$0` Sim-Lab + `12`-agent concurrent worktree stress simulation + isolated-venv Zero-Mock Wheel Stranger E2E (`tests/test_v191_stress_sim_and_wheel_e2e.py`).

## 1.9.0 — 2026-12-09

Ships **EOS v1.9.0** (100% Free / AGPL-3.0, pure Python 3.9+ stdlib + PyYAML, zero mandatory API keys, strict **Non-Autopilot Zero-Tax default**) — **Autonomous Project Lifecycle, `Layer 0.5` Default EOS AI Constitution, 3-Choice Policy Studio, Autopilot v2 (`3A–3D`), Causal Decision Rollback, Two-Tier Community & Support Control Plane (`support@epicos.dev`), and Git-Native Knowledge Factory (`O(N)` GraphRAG)**: adds **`53` typed MCP tools across `5` profiles (`25` readonly / `25` owner_readonly / `1` inbox_only / `51` cos / `53` full)** + hardened **Loopback Streamable-HTTP MCP** (`eos mcp serve --transport http`), **`19` Doctor checks (`DOC-01`..`DOC-19`)**, **`14` slash commands / `15` skills** (adding `/eos-govern`), **`23` card templates + `9` mandate templates + `14` loop blueprints**, **`40` operational handbooks (`+3`)**, **`79` FAQs**, **14-language RTL Dashboard (`2,090` keys/locale + `IDE-21` 4-tier Hybrid Dashboard Chat)**, **`56` Lean 4 modules / `462` public theorems (`0 sorry`, `0 axiom`)**, and **`9` TLA+ models / `18` configs (`2,987,770` Fixed states)**:

### Added
- **Default EOS AI Constitution (`Layer 0.5`), 3-Choice Policy Studio, `L0..L4` Envelope & Zero-Tax Default (`framework/eos_mandates.py`, `framework/eos_v19_gates.py`, `framework/eos_templates/constitution/`, `framework/eos_templates/mandates/`, `MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`):**
  - Enforced strict **Non-Autopilot Zero-Tax default** (`is_governance_configured()`): unconfigured solo and multi-IDE repos incur zero governance modals, zero policy friction, and zero `DOC-19` findings.
  - Added the agent-immutable **`Layer 0.5` Default EOS AI Constitution** (`Articles I–V` + explicit **Legal & Ethical Fair-Competition Clause**, grounded in *AI for Good Prime Directives `PD1–PD5`*, *Logical Foundations for Ethical AI*, and Anthropic *Constitutional AI*); human owners may extend additively via `eos/constitution.yaml` (preserved on `--upgrade`) and inspect via `eos mandate constitution`.
  - Added **3-Choice Policy Studio** (`eos/mandates.yaml`, `9` governance mandate templates, pure declarative predicate AST with zero `eval()` or user regexes, `8` monotonic dials, Shadow mode simulation + `.eos-local/shadow_audit.jsonl`, TOCTOU `mandate_epoch` + `50`-epoch snapshot ring, TTL `eos mandate steer`, `/eos-govern` 14th slash command / 15th skill) and `L0..L4` Self-Improvement Envelope (`eos mandate check-change`).
- **Autopilot v2 (`3A–3D`), 4-Phase Journal & Guarded Draft Auto-PR (`framework/eos_autopilot_kernel.py`, `modules/autopilot/`, `framework/eos_remote_transport.py`, `SelfHealRetryGateMatrix.lean`, `AutoPrGateMatrix.lean`, `EOSAutopilotSelfHealLoop.tla`):**
  - Added `0o600` `$0.50` per-slot budget reservations (`.eos-local/budget_reservations.json`), hourly invocation/wall-minute caps (`12/hr`, `90 min/hr`), **4-Phase Crash-Reconciled Journal** (`CLAIMED -> RUNNING -> VERIFYING_LOCAL -> CROSS_MODEL_AUDITING -> PR_OPENED/DONE` preventing phantom exit-0 wins), `3A` bounded self-heal with normalized signatures, monotonic test progress, and 3-wave inverse-patch churn breakers (`max_total_self_heal_retries_per_epic_24h = 10`), `3B–3C` `EOS_RUN_TOKEN` watchdog + diff-size breakers (`25` files / `1500` LOC) + Canary (`1` worker / `1` wave) + Consecutive-Rollback Cooloff (`auto_pr=off`), and `3D` Draft-only Auto-PR routed exclusively via `eos_remote_transport.py` (`eos/autopilot/*` branches, secret-diff scan, physical rate fuse).
- **Blocking `DEC-*` Decisions, Causal Decision Rollback Saga & Operational Add-Ons (`framework/eos_mandates.py`, `eos_control_loops.py`, `eos_methodologies.py`, `eos_human_wait.py`, `eos_card_lifecycle.py`, `DecisionBlockGateMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean`, `SkillPolicySandboxGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `EOSPolicyEpochDecisionBlock.tla`):**
  - Enforced unconditional blocking on pending `DEC-*` decisions (`eos decide register|list|resolve`, optional `--save-rule`) and added **Causal Decision Rollback** (`eos decide rollback --dry-run` + `--confirm-sha`) with **Human-Commit Guard**, **diamond-dependency preservation**, non-destructive `git revert` on `main`, open Auto-PR quarantine, and `tombstoned_by_rollback` in `ResultsLedger`.
  - Added Closed-Loop single-owner **Control-Loop Authority** (`eos_control_loops.py`), **Policy-Sandboxed Methodologies & `$0` Skill Router** (`eos_methodologies.py`), **`wait-human`/`resume-human` Permission Gates & Capability Preflight** (`eos_human_wait.py`), and **Reversible Card Archive/Trash** (`eos_card_lifecycle.py`: `archive`/`unarchive`/`trash`/`restore`, reserving `purge --confirm-purge` strictly for human CLI via `HUMAN_ONLY_ESCAPE_TOOLS`).
- **Two-Tier Community & Support Control Plane (`support@epicos.dev`), Owner Email-to-CoS, `launchd` & Loopback HTTP MCP (`framework/eos_remote_transport.py`, `framework/eos_intake.py`, `framework/eos_email_cos.py`, `framework/eos_mcp_http.py`, `framework/eos_privacy.py`, `OutboundReplyGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`, `McpHttpAuthGateMatrix.lean`):**
  - Unified Public GitHub Front Door (`eos gh sync-community`, `eos intake sync-github`, conditional `ETag` polling) with Private **`support@epicos.dev`** Back Office (`support_public_quarantined` Cloudflare Email Worker HMAC + local sync), **`PRIV-05`** tracked PII/private-department blocking, **Ship-to-Notify** zero-PII `promoted_from` linkage, `$0` recall draft replies (`eos intake reply-draft`) gated by human TOCTOU `--toctou-hash` (`eos intake reply-send`) and physical rate fuses, authenticated **Owner Email-to-CoS** (`SPF`+`DKIM`+`DMARC`+allowlist), macOS `launchd` watchers (`eos service install-launchd`, `eos intake watch-email --install-launchd`), and hardened **Loopback Streamable-HTTP MCP** (`eos mcp serve --transport http` with `0o600` SHA-256 bearer tokens, `60 req/min` limiter, `owner_readonly` across `53` tools / `5` profiles `25/25/1/51/53`, and `HUMAN_ONLY_ESCAPE_TOOLS` denied across all 5 profiles).
- **Git-Native Knowledge Factory (`KFL`/`DEC`), `O(N)` GraphRAG `eos recall` & Cross-Repo Links (`framework/eos_recall.py`, `framework/eos_cross_repo.py`, `KnowledgeCurationGateMatrix.lean`, `CrossRepoLinkGateMatrix.lean`):**
  - Added `KFL`/`DEC` curation (`knowledge-card`, `knowledge-flag`, `decision-gate`, `human-gate`, `knowledge-curator-loop`, `eos knowledge check|flag|impact`) enforcing Layer-1 skill immutability and fail-closed `visibility: private` on `data_access`.
  - Upgraded `eos_recall.py` to `SCHEMA_VERSION = 2` (`O(N)` path-bucket edge index, partitioned `doc_chunks`/`doc_chunks_private` FTS5 tables, pre-redirection `is_private = 0` stripping, weighted bounded PPR, `ResultsLedger` tombstone salience, `--graph-weight`) and added cycle/depth/privacy-checked Cross-Repo Dependency Links (`eos_cross_repo.py`, `~/.eos/repos.yaml`).

### Changed
- **Formal Verification, `IDE-21` 4-Tier Hybrid Dashboard Chat, `DOC-19`, Handbooks `#38–#40` & Full Docs Sync:**
  - Expanded formal proofs to **`56` Lean 4 modules / `462` public theorems (`0 sorry`, `0 axiom`)** (upgraded `25`-state `McpProfileMatrix.lean` + `8` v1.9.0 governance matrices + `7` operational add-on matrices) and **`9` TLA+ models / `18` configs (`2,987,770` Fixed states)**, plus static AST ratchets (`scripts/check_eos_invariants.py`) and chaos fuzz suites.
  - Added `IDE-21` 4-tier Hybrid Dashboard Chat (`framework/eos_chat_store.py`), `DOC-19` silent-when-unconfigured governance hygiene check, **`2,090` UI i18n keys × `14` locales**, synchronized all manifests to `1.9.0` (`25/25/1/51/53`), authored 3 flagship handbooks ([`AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md`](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md), [`COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md`](docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md), [`KNOWLEDGE_FACTORY_HANDBOOK.md`](docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md), `37 -> 40`), updated `README.md`, `QUICKSTART.md`, `docs/FAQ.md` (`79` Q&A), `SECURITY.md` (`support@epicos.dev`), `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/ARCHITECTURE.md`, `docs/COMPARISON_MATRIX.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `specs/EOS_HOME.md` (`EPIC_031_HRD` next), and all 14 `docs/i18n/` front-door translations at exact SHA-256 parity.

## 1.8.0 — 2026-12-09

Ships **EOS v1.8.0** (100% Free / AGPL-3.0, pure stdlib + PyYAML) — **Complete 10-Phase Software Factory Lifecycle**: adds first-class **Quarantined `#1 Inbox` (`INB-*`), metadata-only Push-on-Intake `.eos-board/` notify, `$0` 60s `--watch-inbox` fallback (`EXIT_NEW_INBOX_DROP = 13`), blind write-only `inbox_only` MCP profile (`43` tools: `23` readonly / `1` inbox_only / `41` cos / `43` full), and Dual Email-to-Inbox Bridge (`<mailbox>+eos-inbox[-<repo>]@<domain>` + Cloudflare Email Routing Worker)**, **Doctor `DOC-18` stale Git lockfile detection + TOCTOU-safe `--fix-stale-locks`**, **Customizable Consumer Release Playbook + `HEAD`-pinned formal QA (`rel init-playbook`, `rel gate-check`)**, **13th native slash command `/eos-design`**, **`20` YAML card templates (`+10`) + `13` loop blueprints (`+8`)** covering Hot-Path Speedup, Rigorous Design, Golden Eval Regression Gates, Expand-Contract Migrations, Read-Only SRE Ops Rounds, and Hygiene/Docs Sweeps, **Google Workspace Gemini (`workspace.google.com/gemini`) + standalone `--client gemini-cli` (`15` presets, `13` detection specs)**, **`$0` `ready --score` (`0–100`)**, **PR Proof 1-line `Merge Confidence` (`HIGH`/`MEDIUM`/`LOW`)**, **atomic `eos_factory.yaml` compiler (`eos factory export|plan|apply`)**, **`37` operational handbooks (`+4`)**, **`72` FAQs**, **14-language RTL Dashboard (`1,954` keys/locale, renaming topbar button to `Attention`)**, **5 New Zero-`sorry` Lean 4 `decide` Matrices + upgraded 20-state `McpProfileMatrix.lean` (`41` Lean 4 modules / `325` public theorems [`297` public `decide`, `359` total, `0 sorry`, `0 axiom`])**, and **`EOSStaleLockRace.tla` (`7` TLA+ models / `14` Fixed+Buggy configs, `2,978,644` Fixed states)**:

### Added
- **Quarantined `#1 Inbox`, Push-on-Intake Notify, `$0` 60s `--watch-inbox`, Blind `inbox_only` MCP & Dual Email Bridge (`framework/eos_intake.py`, `framework/eos_board.py`, `framework/streams.py`, `framework/eos_reflex.py`, `framework/eos_mcp.py`, `InboxQuarantineGateMatrix.lean`, `EmailIntakeGateMatrix.lean`):**
  - Pinned built-in Stream #1 (`kind: triage_inbox`, `auto_dispatch: false`, `deletable: false`, excluded from custom-stream reassign targets) and renamed `#topInboxBtn` visible label `topbar.inbox` to **Attention** across all 14 UI locales (`1,954` keys/locale) while preserving DOM IDs and `OWNER_INBOX.md` (`OI-*`) 100% backward-compatibly.
  - Enforced `evaluate_inbox_quarantine_gate()` across `ready_cards`, `claim_card`, `eos_reflex`, `eos_autopilot_kernel`, and `modules/autopilot/`; fixed `eos_reflex._resolve_card_trust_tier()` to fail closed to `"untrusted_external"` on `INB-*`/`triage_inbox`/`source_channel`/`<untrusted_*>` cards.
  - Added `eos intake add|sync-email|triage` and MCP `eos_intake_add` behind strictly blind write-only `inbox_only` (`23` readonly / `1` inbox_only / `41` cos / `43` full), metadata-only fenced `<untrusted_intake_notice>` `.eos-board/` notices (`10s` coalescing) + `$0` `board watch --wake-on-message --watch-inbox` (`EXIT_NEW_INBOX_DROP = 13`, `60s` `os.stat()` fallback, zero subprocesses in loop), suggest-only `$0` Reflex triage (with opt-in allowlisted non-code intel routing), 1-click Dashboard Triage (`POST /api/inbox/promote|route|drop`, explicit `confirm: true` for `untrusted_external`), and standardized `<mailbox>+eos-inbox[-<repo>]@<domain>` Gmail pull + turnkey Cloudflare Email Worker (`examples/integrations/cloudflare-email-to-eos-inbox/`, `examples/integrations/inbox-email-pull-automation.md`).
- **Doctor `DOC-18` Stale Git Lockfiles & Workspace Friction Self-Healing (`framework/eos_doctor.py`, `framework/eos_worktree.py`, `StaleLockRemediationGateMatrix.lean`, `EOSStaleLockRace.tla`):**
  - Added read-only `DOC-18` detecting stale allowlisted `.git/*.lock` and `.git/worktrees/*/index.lock` (`age >= 120s`, zero live writer), stuck `MERGE_HEAD`/`CHERRY_PICK_HEAD`/`REBASE_HEAD`/`rebase-merge/` states (warn-only), broken worktree `gitdir` pointers, and dead local `in_progress` PIDs.
  - Added opt-in TOCTOU-safe `eos doctor --fix-stale-locks` (never `--fix`), enforcing `O_RDONLY | O_NOFOLLOW`, `S_ISREG`, `st_nlink == 1`, `age >= 120s`, `(st_dev, st_ino, st_mtime_ns)` match, and zero live writer before `unlink`, plus `O(1)` `check_git_index_lock_preflight()` warnings in `claim`, `checkpoint`, and `worktree`.
- **Customizable Consumer Release Playbook & `HEAD`-Pinned Formal QA (`modules/releases/releases.py`, `framework/eos_proof.py`, `framework/eos_config.py`, `ReleaseGateDriftMatrix.lean`):**
  - Added `release_playbook:` config (`minimal | standard | high_assurance`), `epic.py rel init-playbook --profile minimal|standard|high-assurance [--write]`, `epic.py rel gate-check [--strict-playbook] [--require-cross-model]`, and public `eos_proof.check_receipt_head_freshness()` enforcing clean tree, valid SHA-256 receipts, `receipt_git_head == HEAD`, and optional `Writer != Auditor` sign-off (zero `KNOWN_MODULES` churn; stays at `8`).
- **Full-Lifecycle Methodology Packs, `/eos-design`, Google Workspace Gemini & `--client gemini-cli` (`framework/eos_blueprints.py`, `framework/eos_templates/`, `framework/eos_init.py`, `framework/eos_clients.py`, `plugins/`):**
  - Added **13th native slash command `/eos-design`** across Antigravity, Portable Agent Plugin, Claude Code, Cursor, and OpenCode (anti-bloat `<30 LOC` triage, 4-mode classification, optional host `modern-web-guidance` detection, `>=2` role-matched cold critics).
  - Expanded pure-YAML catalog to **`20` card templates (`+10`)** and **`13` loop blueprints (`+8`)** covering Hot-Path Speedup (`profile-guided-speedup`, `build_profiler_hints()` in `eos init`), Verified Release (`verified-release`), Rigorous Design (`rigorous-design-loop`, `system-redesign-audit`), Golden Eval Regression Gates (`eval-driven-feature` + `examples/ci/eos-eval-regression-gate.yml`), Expand-Contract Migrations (`expand-contract-migration`), Read-Only SRE Ops & Blameless Postmortems (`incident-postmortem-loop` + `examples/integrations/sre-ops-round-automation.md`), and Periodic Hygiene & Living-Docs Sweeps (`hygiene-and-docs-sweep` + `examples/ci/eos-hygiene-docs-sweep.yml`).
  - Added Google Workspace Gemini (`workspace.google.com/gemini`) integration guide (`examples/integrations/google-workspace-gemini-eos.md`) and standalone `--client gemini-cli` preset (`~/.gemini/settings.json` + reversible `GEMINI.md` markers, `15` MCP presets / `13` client detection specs).
- **`$0` Readiness Score (`ready --score`), PR Proof `Merge Confidence` & Declarative `eos_factory.yaml` (`framework/epic.py`, `framework/eos_proof.py`, `framework/eos_factory.py`, `FactoryApplyPolicyMatrix.lean`):**
  - Added deterministic 5-factor `0–100` `score_card_readiness()` (`epic.py ready --score`, Dashboard micro-pills on unclaimed `todo` cards) and 1-line `compute_merge_confidence()` (`HIGH|MEDIUM|LOW`) in PR Proof comments, JSON, and Dashboard `#inspProofReadinessDetails > summary`.
  - Added pure-stdlib single-file `eos_factory.yaml` compiler (`eos factory export|plan|apply` + `lifecycle_packs:` presets) compiling atomically into `eos/eos_repo_config.yaml` with monotonic policy clamping under `~/.eos/master_policy.yaml`.

### Changed
- **Version, Packaging, 4 New Handbooks (`33 -> 37`), Full-File Assistant Knowledge & 14 `docs/i18n/` Sync:**
  - Synchronized `1.8.0` and `23`/`1`/`41`/`43` MCP tool counts across all 13 manifests (`framework/eos_version.py`, `eos_pkg/__init__.py`, `pyproject.toml`, `server.json`, `plugins/antigravity-eos/`, `plugins/agent-plugin/`, `plugins/claude-eos/`, `plugins/hermes-eos/`, `.claude-plugin/`, `.cursor-plugin/`, and `examples/integrations/hermes-plugin-catalog-eos.yaml`).
  - Authored 4 new operational handbooks ([`INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md`](docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), [`HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md`](docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md), [`RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md`](docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md), [`SRE_AND_INCIDENT_OPS_HANDBOOK.md`](docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)), applied the refreshed `README.md` top + `QUICKSTART.md` + `docs/FAQ.md` (`72` Q&A) + `SECURITY.md` + `instructions/` + `framework/EOS_ASSISTANT_KNOWLEDGE.md` + `$0` Assistant (`framework/eos_control.py`) + `specs/EOS_HOME.md` + all 14 `docs/i18n/` front-door translations, and reconciled `IDE-20-B` to `moved` (`EPIC_028_V17/S1-05`).

## 1.7.0 — 2026-12-09

Ships **EOS v1.7.0** (100% Free / AGPL-3.0) — **Opt-In Autopilot & Layer-1 Safety Kernel**: adds the opt-in **`eos dispatch`** multi-card supervisor (`modules/autopilot/`, off unless installed with `--with-module autopilot`), the **Layer-1 Immutable Autopilot Safety Kernel** (`framework/eos_autopilot_kernel.py`), **`<= 5s` Global Kill-Switch**, **Zero-Token Reactive Reflex Tree** (`framework/eos_reflex.py`), **Admitted Skill & Rule Library** (`framework/eos_skills.py`), **Native EOS ACP Adapter** (`framework/eos_acp.py`), **Out-of-Process Stdio JSON-RPC Middleware SPI**, **`42` MCP tools** (`23` readonly / `40` cos / `42` full), **`17` Doctor checks** (`DOC-01`..`DOC-17`), **`6` `$0` Sim-Lab scenarios**, **14-language RTL Autopilot Dashboard UI** (`1,892` keys/locale), **33 operational handbooks**, and **5 New Zero-`sorry` Lean 4 `decide` Matrices + `EOSAutopilotKillSwitch.tla`** (bringing EOS to **36 Lean 4 modules / 285 public theorems** [`258` public `decide`, `319` total, `0 sorry`, `0 axiom`] and **6 TLA+ models / 12 Fixed+Buggy configs**):

### Added
- **Layer-1 Immutable Autopilot Safety Kernel & Open Plugin SPI (`framework/eos_autopilot_kernel.py`, `epic.py autopilot status|budget|ledger`, `AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`):**
  - Enforces default-deny `allow:` / `deny:` capability lattices (`basic` and `engineer` profiles plus gitignored local profiles) monotonically clamped by `~/.eos/master_policy.yaml` (failing closed on `allow: []` and symlinked `.eos-local/`), `protected_paths`, `holdout.paths`, and `HUMAN_ONLY_CAPABILITIES`.
  - Adds Green (`<60%`, `allow_full`), Amber (`60–80%`, `downshift_worker`), Orange (`80–95%`, `freeze_new_launches`), and Red (`>=95%` or kill-switch/cap breach, `hard_halt`) budget pacing, symmetric Positive+Negative `ResultsLedger` (`.eos-local/results_ledger.json`, `0o600`, secret-scrubbed and private-stream filtered), strict short-term vs. long-term memory decoupling (`StartupContextMiddleware`), and out-of-process stdio JSON-RPC Composable Middleware SPI (`on_wakeup -> before_tool -> after_tool -> on_obstacle -> on_finish`) wrapped by non-removable Layer-1 bookends with scrubbed env, bounded streaming readers, and blocked `payload_patch` mutation of `command`, `capability`, or `target_paths`.
- **Zero-Token Local Reactive Reflex Tree (`framework/eos_reflex.py`, `epic.py reflex status|eval|reset`, `ReflexDispatchGateMatrix.lean`):**
  - Classifies repository, board, verification, and budget events locally at `$0.00` token cost and wakes LLMs strictly on `addressed` or `failed` events (routing `approval` events to Owner Inbox and suppressing `local_noop` noise at `$0`), gated by `evaluate_reflex_dispatch_gate()` (`board_paused`, `kill_switch_active`, `orange`/`red` budget band, cooldown, `hop_count >= max_reflex_hops`, `unverified_peer`, per-batch `slot_cap` decrement, and `master_policy.yaml` monotonic clamps).
- **Admitted Skill & Rule Library (`framework/eos_skills.py`, `epic.py skills list|observe|admit|verify|revoke`, `AdmittedSkillPromotionGateMatrix.lean`):**
  - Separates Stage-1 quarantined observations (`.eos-local/skill_observations.json`, `0o600`, fenced in `<untrusted_skill_observation>`) from Stage-3 SHA-256-pinned admitted skills (`.eos-local/admitted_skills.json`), hard-blocking Layer-1/protected-path mutations (including directory globs like `framework/**`), BiDi/ANSI traps, missing `epic.py verify` receipts, non-improving `eos bakeoff` deltas, and unapproved non-local skills.
- **Native EOS ACP Adapter (`framework/eos_acp.py`, `epic.py acp serve`):**
  - Added pure-stdlib JSON-RPC 2.0 `stdio` Agent Client Protocol server for Zed and ACP-compatible editors alongside MCP, enforcing least-privilege `--mode readonly|cos|full` session clamps, `--exclude-private` isolation, clean termination on oversized framing errors, and shared `eos_mcp` gates.
- **Opt-In `modules/autopilot/` Dispatcher & `<= 5s` Global Kill-Switch (`modules/autopilot/`, `framework/eos_board.py`, `framework/eos_device.py`, `epic.py dispatch`, `epic.py kill-switch status|trigger|clear`, `EOSAutopilotKillSwitch.tla`):**
  - Added optional `autopilot` module (`8` total `KNOWN_MODULES`, strictly dormant unless `--with-module autopilot`) dispatching ready cards into isolated `eos_worktree` checkouts with scrubbed `FORBIDDEN_CREDENTIAL_ENVS`, executable-basename checks in `validate_runner_argv` (`git push`, `git branch -D`, `git reset --hard`, `--no-verify`, `rm -rf`), live `on_spawn` `(pid, pgid)` registration in `.eos-board/presence.json`, and `eos rewind` archive-before-reset on failures.
  - Added `<= 5s` Global Kill-Switch (`trigger_kill_switch`, `SIGTERM -> grace_seconds -> SIGKILL` via `os.killpg` over fresh local `managed_by_autopilot` process groups + fail-closed `.eos-local/kill_switch.json` + board pause without nested locks).
- **MCP (`42` Tools), Doctor `DOC-17`, Sim-Lab Scenario 6 & 14-Language Autopilot Dashboard (`framework/eos_mcp.py`, `eos_doctor.py`, `eos_sim.py`, `eos_site.py`, `eos_control.py`, `framework/site_assets/`):**
  - Added `eos_autopilot_status`, `eos_reflex_status`, `eos_skills_status` (`read` tier), and `eos_kill_switch_trigger` (`cos_write`, `effect_class: "irreversible"`), bringing MCP to **`42` tools (`23` readonly / `40` cos / `42` full)**.
  - Added `DOC-17` Autopilot/Reflex/Skills/Kill-Switch health check, Sim-Lab Scenario 6 (`autopilot_safety_cycle`, `6/6` real-process scenarios at `$0`), and Dashboard **Modules → Autopilot** panel (`GET /api/autopilot/status`, `POST /api/autopilot/kill-switch`, `modules.autopilot` + `63` `autopilot.*` keys across all `14` UI locales + RTL, `1,892` keys/locale).
- **Self-Dogfooding PR Proof, `.gitattributes` & SuperPlane Integration Recipe (`.github/workflows/eos-pr-proof.yml`, `.gitattributes`, `examples/integrations/superplane-verified-by-eos.md`):**
  - Enabled `Verified by EOS` self-dogfooding PR checks on pull requests and `workflow_dispatch`, added `.gitattributes` (`specs/** linguist-documentation`), and added the SuperPlane 1.1 `.superplane/main.yml` `Verified by EOS` recipe.

### Changed
- **Universal Post-Verification Drift Invalidation Rule (`D-20261209-03`):**
  - Encoded across `docs/RELEASE_PLAYBOOK.md`, `AGENTS.md`, `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `.agents/skills/eos-workflow/SKILL.md`, `plugins/*/skills/eos-workflow/SKILL.md`, and `framework/EOS_ASSISTANT_KNOWLEDGE.md` that any code, workflow, config, policy, or UI change added after `epic.py verify`, a Cross-Seam Bug Hunt, or a Cross-Model `@verifier` PASS invalidates prior receipts and requires re-verification against final `HEAD`.
- **Version, Packaging, Overhauled Front Door, 33rd Handbook & 14 `docs/i18n/` Sync:**
  - Synchronized `1.7.0` and `23`/`40`/`42` MCP tool counts across all 13 manifests (`framework/eos_version.py`, `eos_pkg/__init__.py`, `pyproject.toml`, `server.json`, `plugins/antigravity-eos/`, `plugins/agent-plugin/`, `plugins/claude-eos/`, `plugins/hermes-eos/`, `.claude-plugin/`, `.cursor-plugin/`, and `examples/integrations/hermes-plugin-catalog-eos.yaml`).
  - Overhauled `README.md` above-the-fold layout (`Verified by EOS` badge, *Why EOS*, *Works with*, *Quick start (about 60 seconds)*, *How EOS compares with hosted software factories*), authored 33rd handbook [`docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md`](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md), updated `QUICKSTART.md`, `docs/ARCHITECTURE.md`, `docs/FAQ.md`, `SECURITY.md`, `modules/README.md`, `instructions/GET_STARTED_PROMPT.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `specs/EOS_HOME.md`, and all 14 `docs/i18n/` front-door translations.

## 1.6.0 — 2026-12-09

Ships **EOS v1.6.0** (100% Free / AGPL-3.0) — **Open-Source AI Software Factory Control Plane**: **Hybrid Anchor-and-Bridge Local Recall (`eos recall`)**, **Mechanical `wake_on:` Conditional Triggers (`DOC-16`)**, **Controllable Role-Stack Bake-Off Engine (`eos bakeoff`)**, **Multi-Repo `eos top --portfolio` & FinOps v2 (OTLP, OpenCode RO-SQLite & Devin `--acus`)**, **Wave-2 Native Clients (`zed`, `goose`, `amp`) + CI 40-Char SHA Pinning**, **Wheel-Packaged `$0` Digital-Twin Sim-Lab (`eos sim-lab`)**, **Holdout Scenarios, Typed Personas & Live `#epic` Factory Rooms**, **Typed MCP `effect_class` / `outcome_state` & `eos_recall_related` (`38` MCP tools: `20` readonly / `36` cos / `38` full)**, and **5 New Zero-`sorry` Lean 4 `decide` Matrices** (bringing EOS to **31 Lean 4 modules / 238 public theorems** [`214` public `decide`, `264` total, `0 sorry`, `0 axiom`], **5 TLA+ models / 10 Fixed+Buggy configs**, **14 `--client` presets**, **16 Doctor checks `DOC-01`..`DOC-16`**, **32 operational handbooks**, **61 FAQs**, and **14-language Dashboard UI** with `1,828` keys/locale + RTL):

### Added
- **Hybrid Anchor-and-Bridge Local Recall (`framework/eos_recall.py`, `epic.py recall`, `eos_recall_related`, `RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`):**
  - Added local-only SQLite FTS5 + 45-day recency decay (`--no-decay`) + bounded 2-hop graph traversal returning **5 grouped status sections** (**Shipped**, **Active**, **Waiting**, **Standing Decisions**, **Rejected / Negative Memory**) with 1-line bridge paths across `epic.py recall`, read-tier MCP `eos_recall_related`, Dashboard **Recall** drawer (`GET /api/recall`), and bounded `<untrusted_recall_hit>` context footers in `epic.py brief` (`<= 600` chars / `<= 8` lines).
  - Enforces dual-table FTS5 isolation (`fts_public` vs. `fts_private`) inside `0o600` symlink-guarded `.eos-local/recall_index.sqlite`, live `privacy_policy.yaml` re-evaluation, pre-BFS private vertex/edge stripping (preventing `A(pub) -> B(priv) -> C(pub)` leaks), zero static-export reads, and strictly opt-in Tier-2 loopback-only embeddings (`--semantic` via `.eos-local/recall.yaml`, zero HTTP redirects, `<= 5s` timeout, `<= 2 MiB` cap).
- **Mechanical `wake_on:` Conditional Triggers (`framework/eos_triggers.py`, `DOC-16`, `WakeOnTriggerGateMatrix.lean`):**
  - Added read-only evaluation of `wake_on:` card triggers (`date`, `epic_complete`, `card_done`, `git_tag`, `sentinel_ready`, `snoozed_until`, `mode: any|all`) surfacing `⚡` / `⏳` candidates via Doctor `DOC-16` and Dashboard `GET /api/wake-triggers` with 1-click **Wake to Todo** (`POST /api/card/wake`) and **Snooze 7d** (`POST /api/card/snooze`, using `replace_multiline_keys=frozenset({"wake_on"})`) — never auto-claiming or auto-transitioning cards without explicit human confirmation.
- **Controllable Role-Stack Bake-Off Engine & 1200×630 Scorecards (`framework/eos_bakeoff.py`, `epic.py bakeoff`, `BakeoffDispatchGateMatrix.lean`):**
  - Added zero-runner `eos bakeoff compare` (grading two existing worktrees/branches sharing `card_uid` and base SHA) and lean sequential `eos bakeoff run` (spawning two isolated worktrees from identical `--base-ref` with credential-scrubbed `build_bakeoff_runner_env()` and `PrivacyPolicyError` blocking private cards on external runners), generating privacy-scrubbed `1200×630` dark-mode SVG + Markdown scorecards under `.eos-local/bakeoffs/` (`0o600`) and previewable in Dashboard **FinOps** (`GET /api/bakeoffs`).
- **Multi-Repo `eos top --portfolio` & FinOps v2 (`framework/eos_top.py`, `framework/eos_finops.py`, `framework/eos_finops_parsers.py`, `OtlpReceiverGateMatrix.lean`):**
  - Added `epic.py top --portfolio` (`--repos ...`) multi-repo cockpit respecting `exclude_private` filters and `sanitize_terminal_text()`.
  - Added Antigravity Dual Opt-In OTLP ingestion (`epic.py usage otlp-listen` loopback-only `127.0.0.1`/`::1` HTTP `/v1/traces` & `/v1/metrics` with `compare_digest` bearer token, `application/json`, `512 KiB` / `500`-span / `60 rps` limits, and in-memory PII stripping + bounded `MAX_JSONL_LINE_BYTES` JSONL reader), OpenCode read-only SQLite ingestion (`?mode=ro` + `PRAGMA query_only=ON` + `enable_load_extension(False)` while keeping `.sqlite` blocked in `BINARY_LOG_SUFFIXES`), and Cognition Devin `--acus` (`acus >= 0`) recording.
- **Holdout Scenarios, Typed Personas & Live `#epic` Factory Rooms (`framework/eos_security.py`, `framework/eos_proof.py`, `framework/eos_orchestrator.py`, `framework/eos_site.py`, `framework/site_assets/`):**
  - Added `holdout:` (`paths`, `require_on_milestone`) config + `epic.py verify --holdout` (`Receipt Schema: v2` `Holdout Gate: PASS` + Skeptic/PR Proof tamper detection), and `personas:` (`can_edit_code: false` blocking code claims/edits via `PersonaPermissionError` and `fail_persona_violation` while allowing `docs/`/`specs/`/`*.md`/`*.txt`).
  - Added Discord-style `#epic` Factory Rooms (`#all` + `#EPIC_...` channels, 1-click `@agent` quick-reply chips, clickable inline card-ID badges, and writable `to_epic` composer) across all 14 UI languages (`1,828` keys/locale + RTL).
- **Wheel-Packaged `$0` Digital-Twin Sim-Lab (`framework/eos_sim.py`, `epic.py sim-lab`):**
  - Added 5 real-process digital-twin verification scenarios (`claim_contention`, `rewind_negative_memory`, `board_pause_and_budget`, `pr_proof_scope_creep`, `recall_triggers_and_bakeoff`) running inside isolated temporary Git repos in `< 15s` at `$0.00` token spend from both source checkouts and `pip`/`uvx` wheels, plus `--emit-template`.
- **Wave-2 Native Clients (`zed`, `goose`, `amp`), Typed MCP `effect_class` / `outcome_state`, CI 40-Char SHA Pinning & Dev-Only `pytest-xdist` (`framework/eos_clients.py`, `framework/eos_mcp.py`, `framework/eos_trust.py`, `scripts/install_plugin.py`, `scripts/check_eos_invariants.py`):**
  - Added native `zed`, `goose`, and `amp` presets across `eos mcp config` (`14` `--client` presets), `eos_clients.py` (`12` detection specs), `install_plugin.py`, and `eos_trust.py` trap scanners, plus lean recipes under `examples/integrations/` for Factory, Google Jules, Repomix, DeepWiki, LangGraph, Alook/Discord Software Factory, and The Harness / ACP.
  - Added `eos_recall_related` (`38` MCP tools: `20` readonly / `36` cos / `38` full), `annotations.effect_class` (`read`, `change`, `send`, `spend`, `irreversible`) in `tools/list`, and structured `outcome_state` (`done`, `refused`, `failed`, `cancelled`, `unknown`) in `tools/call`.
  - Added `check_ci_supply_chain_ratchet()` (40-char SHA pinning on third-party `uses:` across workflows/actions and `sha256sum -c` remote-download verification) and optional dev-only `pytest-xdist` in `requirements-dev.txt` (keeping `pyproject.toml` runtime `dependencies` strictly `PyYAML>=6.0` only).

### Changed
- **Version, Packaging, Handbooks, Assistant Knowledge & 14 `docs/i18n/` Sync:**
  - Synchronized version `1.6.0` and MCP tool counts (`20`/`36`/`38`) across all 13 manifests (`framework/eos_version.py`, `eos_pkg/__init__.py`, `pyproject.toml`, `server.json`, `plugins/antigravity-eos/`, `plugins/agent-plugin/`, `plugins/claude-eos/`, `plugins/hermes-eos/`, `.claude-plugin/`, `.cursor-plugin/`, and `examples/integrations/hermes-plugin-catalog-eos.yaml`).
  - Authored 32nd handbook [`docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md`](docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md), updated handbooks, `docs/FAQ.md` (`61` Q&A), `docs/ARCHITECTURE.md`, `SECURITY.md`, `docs/RELEASE_PLAYBOOK.md` (Gate 3B `epic.py sim-lab` + optional Tier-B pre-tag live smoke check), `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat Assistant (`framework/eos_control.py`), `specs/EOS_HOME.md`, `README.md`, `QUICKSTART.md`, and all 14 `docs/i18n/` front-door translations.

## 1.5.2 — 2026-12-09

Ships **EOS v1.5.2** (100% Free / AGPL-3.0) — **Comprehensive Multi-Plane Security Audit, Cross-Seam Privacy Hardening & Correctness Release** (verified to `0 P0, 0 P1, 0 P2` across 8 cold cross-model verification rounds):

### Security & Privacy Hardening
- **Unified End-to-End `exclude_private` Parity (`framework/eos_privacy.py`, `framework/streams.py`, `framework/eos_mcp.py`, `framework/eos_site.py`, `framework/eos_control.py`, `modules/github_bridge/`, `modules/trackers/`):**
  - Added shared `eos_privacy.is_epic_meta_private()` honoring `EPIC.md` `private: true` / `visibility: private` across `is_epic_in_private_stream()`, MCP tools/resources, `eos rewind`, `eos proof`, `github_bridge`, and `trackers`.
  - Enforced `evaluate_mcp_resource_gate()` across `eos_ready`, `eos_card_read`, `eos_search` (including `scope="board"`), `eos_get_card_dirty_diff`, `eos_board_snapshot`, `eos://board`, and `_tool_overview` `board_summary`.
  - Added `streams.sanitize_archive_entry_for_private()` and `redact_board_snapshot_for_private()` covering `presence`, `recently_completed`, `reservations`, `messages`, `moderation_queue` (`pending_moderation`-only counts), `human_attention_items` (`unread` parity), `control` (`reason`, `resume_message`, `checkins`, `paused_by`, `resumed_by`), `collect_chronology()`, and mixed vs. purely-private archives (with post-filter pagination on `/api/board/archive`).
  - Unified `_is_path_in_private_scope()` across `GET /api/doc`, `_card_access_forbidden_reason()`, and mutating card HTTP routes (`/reclaim`, `/edit`, `/comment`, `/reorder`, `/action`), plus canonical worktree path resolution and consistent `?repo=` routing (`404 unknown_repo`).
- **Multi-User Prompt-Injection Fencing & Sandbox Parity (`framework/eos_mcp.py`, `framework/eos_sandbox.py`, `framework/eos_security.py`, `framework/eos_trust.py`, `modules/trackers/observability.py`):**
  - Hardened `_fence_peer_meta_value()` (removing `<untrusted_` prefix bypass), checked `from_user`/`user_handle` before `agent`/`from_agent` across board/moderation/checkin/reservation records, fenced reservation `note`/`reason`, archive `reason`/`preview`, `control.checkins[*].summary`, and `_tool_overview` `pause_reason`, and exposed `visibility` on `eos_bug` schema and `exclude_private` on `eos_board_snapshot` schema.
  - Mounted `${localWorkspaceFolder}/.eos-local` `readonly` (with RW overlays for `sandbox-home` and `usage_ledger.json`) in `write_safe_devcontainer()`, matching `build_docker_run_args()`.
  - Hardened protected-path matching to case-insensitive + structural leading-literal-segment `is_broad_wildcard_pattern()` (blocking `**/.github/**`, `**/**`, `*/**`, `**/*.*`), lowercased Lean trap checks, boundary-checked external `.git` `gitdir:` pointers, guarded symlink targets across `eos_privacy`, `eos_diff`, `eos_rewind`, `eos_trust` (`OFFICIAL_SIGNERS`), and `scripts/install_global.py`, and added phone/address/Luhn credit-card scrubbing to `observability.scrub_observability_text()`.

### Fixed
- **Proof Gate, Orchestrator, Board, Worktrees, Doctor & CI Workflows (`framework/eos_proof.py`, `framework/eos_orchestrator.py`, `framework/eos_board.py`, `framework/eos_worktree.py`, `framework/eos_doctor.py`, `framework/epic.py`, `actions/eos-proof-check/action.yml`, `examples/ci/eos-pr-proof-fork-comment.yml`):**
  - Required `Owned Files SHA-256` unconditionally on 1-commit `HEAD` drift waiver (including deleted owned files), computed `HEAD~1..HEAD` / root diff when `check-pr` runs without `--base`, flagged missing `evidence:` files consistently across `eos_proof`, `github_bridge`, `eos_site`, and `eos_mcp`, surfaced `mutated_receipts` callouts in Proof Packet Markdown, resolved `merge-base` against `origin/<default_branch>` on zero-SHA direct pushes, and bounded ZIP download/decompression bytes in `eos-pr-proof-fork-comment.yml`.
  - Fixed `orchestrator_tick()` to remediate Skeptic findings across all epics (instead of breaking after the first), unified `Writer != Auditor` attribution/allowlist checks between `eos_orchestrator` and `eos_proof`, and enforced `parent -> project` monotonicity on `allow_unknown_model_family: false`.
  - Made lock-free board readers strictly non-mutating (`allow_repair=False`), added monotonic cursor + unknown-ID guards to `ack_human_attention()`, prevented empty `session_id` presence updates from overwriting keyed sessions (`:nosid`), prevented `gc_worktrees()` from running global `git worktree prune` when an active prunable worktree was skipped, added TLS re-entrancy refcounting to `epic_lock()`, fixed `doctor --no-global --strict` (`DOC-03`/`DOC-04` symmetry + `global_home`), and moved `DOC-09` out of `if check_epics:`.
- **Dashboard JS/RTL, TUI, Onboarding, Replay & FinOps (`framework/site_assets/app.js`, `eos-widget.js`, `framework/eos_init.py`, `framework/eos_top.py`, `framework/eos_replay.py`, `framework/eos_finops.py`):**
  - Invalidated `worktreesRepo`/`finopsRepo` caches on snapshot refresh/mutations, fixed RTL Kanban column resize drag direction and RTL widget Gantt tracks, escaped `target.epic_id` with `CSS.escape`, bounded `docCache` and hardened `sanitizeEmbedBaseUrl`/`buildEmbedSnippets`.
  - Upgraded `eos init` `build_verified_badge_snippet()` for `ssh://` ports and HTTPS userinfo remotes, hardened `eos top` C1/CSI escape handling and config watching, fixed `eos replay` newest-2000 board telemetry + ambiguous short card ID isolation, and added optional `cache_write_per_1m` (`1.25x` Claude fallback) in FinOps pricing.

## 1.5.1 — 2026-12-09

Ships **EOS v1.5.1** (100% Free / AGPL-3.0) — **Universal `Verified by EOS` Badges for Direct Pushes, GitHub Releases & `README.md`s**:

### Added
- **Direct-Push Proof Gate Support (`actions/eos-proof-check/action.yml`, `.github/workflows/eos-pr-proof-reusable.yml`, `examples/ci/eos-pr-proof.yml`):**
  - Extended `actions/eos-proof-check/action.yml` to verify `on: push` events cleanly using `env:`-bound `GH_EVENT_NAME`, `GH_EVENT_BEFORE` (falling back to `HEAD~1` on initial/zero-SHA pushes), and `GH_SHA` (`DOC-13` safe — zero inline `${{ github.event.* }}` shell interpolation).
  - Publishes the full **Verified by EOS** Proof Packet to `GITHUB_STEP_SUMMARY`, uploads the `eos-proof-packet` artifact, skips PR comment upserts cleanly, and fails closed on drifted owned files or unlinked commits.
  - Updated the 5-line template `examples/ci/eos-pr-proof.yml` to trigger on both `pull_request` and `push: branches: [main]`.
- **Automatic `Verified by EOS` Release Badge (`.github/workflows/release.yml`):**
  - Stamped every automated GitHub Release body built by `release.yml` with the **Verified by EOS** badge and verification footer.
- **Offline Copy-Ready Live `README.md` Badge in `eos init` (`framework/eos_init.py`):**
  - Added pure-stdlib offline `build_verified_badge_snippet(repo_root, workflow_file="eos-pr-proof.yml")` parsing HTTPS/SSH `origin` remotes (with `<owner>/<repo>` fallback), returned `"verified_badge_markdown"` from `run_repo_init()`, and printed the copy-ready `README badge:` snippet in `format_init_summary()`.

### Changed
- **Handbooks, Front-Door Docs, Assistant Knowledge & Manifest Sync:**
  - Updated `docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md` (new Direct Pushes, GitHub Releases & Live README Badges section), `docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`, `examples/ci/README.md`, `README.md`, `QUICKSTART.md`, all 14 `docs/i18n/` front-door translations, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat Assistant (`framework/eos_control.py`), and all 12 package/plugin manifests to `1.5.1`.

## 1.5.0 — 2026-12-09

Ships **EOS v1.5.0** (100% Free / AGPL-3.0) — **Power Fleet Pack: Native Git Worktrees & IDE Auto-Discovery**, **`eos rewind` Time-Travel Rollback & Secret-Safe Negative Memory**, **`eos top` Live Terminal Control Room & Empirical FinOps Leaderboard**, **Opt-In Signed Commit Verification & Count-Only Diffstats**, **Dashboard Upgrade/Reload Banners & Progress Map UX**, **Automated `.github/workflows/release.yml` + Floating `@v1` Tag & Universal `DOC-13` Self-Tag Audit**, and **4 New Zero-`sorry` Lean 4 Proof Modules + `EOSWorktreeRewind.tla`** (bringing EOS to **26 Lean 4 modules / 200 public machine-checked `decide` theorems** [`226` total], **5 TLA+ models / 10 Fixed+Buggy configs**, **37 Chief of Staff MCP tools** [`19` readonly / `35` cos / `37` full], **8 `eos://` MCP resources**, **15 Doctor checks `DOC-01`..`DOC-15`**, **31 operational handbooks**, and **56 FAQs**):

### Added
- **Native Git Worktrees & IDE Auto-Discovery (`framework/eos_worktree.py`, `framework/epic.py`, `DOC-08`, `WorktreeReleaseGateMatrix.lean`):**
  - Added pure-stdlib native worktree engine supporting `epic.py claim --worktree [<path>|auto]`, `epic.py worktree list|spawn|bind|check|gc`, IDE provider auto-discovery (**Antigravity** incl. `swarm-`, **Claude Code**, **Cursor**, **Devin**, **EOS**, **manual**) via `git worktree list --porcelain -z`, and automatic primary `_eos/` / `.eos-board/` routing via `git rev-parse --git-common-dir`.
  - Added symlink-safe `.eos-local/worktree_env_allowlist` bootstrapping, Git `< 2.38` (`cherry`/`patch-id`) + Git `>= 2.38` (`merge-tree --write-tree`) squash-merge verification in `evaluate_worktree_release_gate()` (`32` states -> `6` decisions), non-destructive `worktree gc` (`--dry-run` default, `--confirm` removes clean, merged, unlocked, inactive worktrees without `--force`), and expanded `DOC-08` split-brain `_eos/` & dirty-worktree detection.
- **Time-Travel Pre-Claim Refs, Archive-Before-Reset & Secret-Safe Negative Memory (`framework/eos_rewind.py`, `RewindGateMatrix.lean`):**
  - Added `refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>` snapshots and `0600` pre-claim untracked-file manifests on `claim`, plus `epic.py rewind <ID> --epic <DIR> [--reason ...] [--failure-category ...] [--keep-worktree|--reset-worktree] [--allow-primary-reset]`.
  - Enforces archive-before-reset (`evaluate_rewind_gate()`): archives bounded secret-redacted patches, diffs, verify log tails, retry signatures, and count-only diffstats to `.eos-local/attempts/<EPIC>/<CARD>/epoch_<N>.{json,patch}` (`0600`) before resetting, cleans only post-claim regular non-symlink files (never blind `git clean -fd`), clears stale `evidence_hashes`, logs `rework_rewind` in the FinOps ledger, and appends secret-safe `## Prior Attempt Summary (Do Not Repeat)` Negative Memory (kept strictly local for `visibility: private` cards).
- **Pure-Stdlib Terminal Control Room (`eos top`) & Empirical FinOps Leaderboard (`framework/eos_top.py`, `framework/eos_finops.py`, `framework/eos_finops_parsers.py`, `DOC-15`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`):**
  - Added zero-dependency `eos top` TUI (`curses` + VT100 fallback + `--once`, `--json`, `--plain`, `--no-color`, `--status-line`, `--readonly`) with `os.stat()`-gated `TopSnapshotCache`, mandatory `sanitize_terminal_text()` ANSI/OSC-52/BiDi defense, Lean 4–verified `evaluate_top_action_gate()`, and `[j/k]` select, `[R]` refresh, `[p]` Pause/Resume, `[r]` Reclaim, `[d]` Dirty Diff overlay, `[m]` 1-line directive message, `[l]` FinOps Leaderboard overlay, `[q]` Quit.
  - Added empirical FinOps attribution (`evaluate_finops_attribution_gate()` separating **Verified Done**, **Rework**, and **Unattributed** cost per model/tool), `epic.py usage record`, strictly opt-in bounded local JSONL ingestion (`epic.py usage ingest --tool claude|codex|all --since <hours> --dry-run`; never touches `.pb` or SQLite), `.eos-local/pricing.json` / `~/.eos/pricing.json` overrides with `api`/`subscription`/`local` billing modes, `epic.py usage leaderboard --share-card`, and Doctor `DOC-15` FinOps hygiene & pricing staleness checks.
- **Opt-In Signed Commit Verification & Count-Only Diffstats (`framework/eos_worktree.py`, `framework/eos_proof.py`, `framework/eos_rewind.py`, `framework/epic.py`):**
  - Added opt-in `security.require_signed_commits: false` and `pr_proof.require_signed_commits: false` (plus `check-pr --require-signed-commits`) using pure-stdlib `git verify-commit --raw` across `release --status done`, `validate --strict` (on `DECISIONS.md`/`EPIC.md`/`eos_repo_config.yaml`), and `check-pr --strict`.
  - Added 1-line secret-safe count-only diffstat summaries (`diffstat: N files changed, +A/-D`) to `epic.py reclaim` and `epic.py rewind` History entries without leaking filenames or raw diffs.
- **Expanded MCP Tools (`37` Total) & `eos://finops` Resource (`framework/eos_mcp.py`):**
  - Added `eos_list_worktrees`, `eos_worktree_status`, `eos_finops_leaderboard` (`read` tier), `eos_worktree_gc`, `eos_rewind_card` (`cos_write` tier), and read-only privacy-filtered `eos://finops` resource — bringing MCP to **`19` readonly / `35` cos / `37` full** tools and **`8` `eos://` resources**.
- **Dashboard Power Fleet UX, Upgrade/Asset Banners & Live Progress Map Polish (`framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/`):**
  - Added **Worktree Health & IDE Interop** (`Dry-Run GC Preview`), **Attempts & Negative Memory** + **Rewind Card** in the Card Inspector, **FinOps** Leaderboard tab + **Copy Anonymized Share Card**, local on-disk upgrade & asset-change **Restart Server** banner (`server_restart_required`, `assets_changed`), opt-in upstream release check (`GET /api/check-updates`, `updates.check_enabled: false` default), live **Active Epics Progress & Remaining Tasks** + **Live Swarm** worker strips, and enhanced `$0` Chat Assistant intents across all **14 UI languages** (`1,768` keys/locale + RTL).
- **Automated Release Pipeline, Floating `@v1` Tag & Universal `DOC-13` Self-Tag Check (`.github/workflows/release.yml`, `framework/eos_doctor.py`, `scripts/check_eos_invariants.py`):**
  - Added tag-triggered `.github/workflows/release.yml` automating GitHub Release creation from `CHANGELOG.md`, maintaining the floating `@v1` tag used by `novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1`, and posting/pinning Discussion `#5`, paired with universal offline `DOC-13` and CI checks.
- **4 New Lean 4 Proof Modules, `EOSWorktreeRewind.tla`, AST Ratchets & Stranger E2E Suite (`formal/`, `scripts/`, `tests/`):**
  - Added `WorktreeReleaseGateMatrix.lean` (`6`), `RewindGateMatrix.lean` (`6`), `TopControlGateMatrix.lean` (`8` public + `8` private), and `FinopsAttributionGateMatrix.lean` (`6`), plus `EOSWorktreeRewind.tla` (`Fixed` + `Buggy`), static AST ratchets (`check_v150_worktree_rewind_top_finops_ratchets`, `check_self_referenced_action_tags`), chaos fuzzers, and real-subprocess Zero-Mock Stranger CLI E2E coverage (`tests/test_stranger_cli_e2e.py`).
- **12-Command Native `/eos` Slash Command Pack (`plugins/antigravity-eos/skills/`, `plugins/claude-eos/commands/`, `plugins/agent-plugin/skills/`, `scripts/install_plugin.py`):**
  - Added 12 concise native slash commands (`/eos`, `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-audit`, `/eos-harden`) exposed as Antigravity & Portable Agent Plugin `SKILL.md` skills and installed non-destructively into `commands/` for Claude Code, Cursor, and OpenCode (respecting `--upgrade` zero-clobber semantics).

### Changed
- **Version, Packaging, Rules, Handbooks & Assistant Knowledge Sync (`framework/eos_version.py`, `pyproject.toml`, `server.json`, `plugins/`, `instructions/`, `docs/`):**
  - Synchronized version `1.5.0` and MCP counts (`19`/`35`/`37`) across `framework/eos_version.py`, `eos_pkg/__init__.py`, `pyproject.toml`, `server.json`, `plugins/antigravity-eos/`, `plugins/agent-plugin/`, `plugins/claude-eos/`, `plugins/hermes-eos/`, `.claude-plugin/`, `.cursor-plugin/`, and `examples/integrations/hermes-plugin-catalog-eos.yaml`.
  - Added Antigravity 2.39.0 `/fork` + hook fail-open guidance to `plugins/antigravity-eos/rules/AGENTS.md` and `eos-workflow/SKILL.md`, added the universal **Zero-Mock Consumer / Stranger E2E Verification** rule across `instructions/` and `EOS_BEST_PRACTICES_HANDBOOK.md`, added 3 new Power Fleet handbooks (`WORKTREE_AND_REWIND_HANDBOOK.md`, `TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md`, `POWER_WORKFLOWS_HANDBOOK.md`) plus 2 beginner-friendly trust handbooks (`PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md` and `CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md`, bringing the library to **31 operational handbooks**), added Gate 3B + automated `release.yml` verification to `docs/RELEASE_PLAYBOOK.md`, updated `docs/FAQ.md` (`56` Q&A), `docs/ARCHITECTURE.md`, `SECURITY.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat Assistant (`framework/eos_control.py`), `README.md`, `QUICKSTART.md`, and all 14 `docs/i18n/` front-door translations.

## 1.4.0 — 2026-12-09

Ships **EOS v1.4.0** (100% Free / AGPL-3.0) — **EOS Proof Packets & 5-Line `Verified by EOS` GitHub PR Gate**, **10-Second Onboarding (`uvx epic-operating-system init` / `eos init`) & Zero-CDN Animated Build Replays (`eos replay`)**, **Mechanical Cross-Model Adversarial Verification (`Writer != Auditor`)**, **Universal Coding-Agent Ecosystem Wave 1 + Privacy-Filtered MCP Resources + Offline Observability Intake**, and **5 New Zero-`sorry` Lean 4 Proof Modules** (bringing EOS to **22 Lean 4 modules / 174 public machine-checked `decide` theorems** [`192` total], **32 Chief of Staff MCP tools** [`16` readonly / `30` cos / `32` full], **7 `eos://` MCP resources**, **11 `--client` presets**, and **14 Doctor checks `DOC-01`..`DOC-14`**):

### Added
- **EOS Proof Packets & 5-Line `Verified by EOS` GitHub PR Gate (`framework/eos_proof.py`, `framework/epic.py`, `modules/github_bridge/`, `actions/eos-proof-check/`, `.github/workflows/eos-pr-proof-reusable.yml`, `examples/ci/eos-pr-proof*.yml`, `DOC-13`):**
  - Added pure stdlib + `PyYAML` zero-network PR Proof engine `evaluate_pr_proof_gate()` (8 verdicts across 256 states) backing core `epic.py check-pr --strict`, `epic.py gh check-pr --strict`, and read-tier MCP tool `eos_check_pr_proof` (`readonly` `15` -> `16`, `cos` `29` -> `30`, `full` `31` -> `32` tools).
  - Enforces blast-radius `owns_paths` checks with non-bypassable `security.protected_paths` protection, SHA-256 `verify-*.log` receipt verification, post-verify `Git HEAD` drift detection (plus `stale --tracked-only` CI parity), PR-mutated receipt rejection, and private stream/card/host-path scrubbing.
  - Added 5-line reusable GitHub workflow (`novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1`), composite action `actions/eos-proof-check/action.yml`, safe two-stage `workflow_run` fork-PR commenter (`examples/ci/eos-pr-proof-fork-comment.yml` with zero `pull_request_target` + head checkout and zero inline `${{ github.event.* }}` shell interpolation), Doctor `DOC-13` GitHub workflow security & shallow-clone (`fetch-depth: 0`) audit, and a 14-language Dashboard **PR Proof Readiness** panel.
- **10-Second Onboarding (`eos init`) & Zero-CDN Animated Build Replays (`eos replay`) (`framework/eos_init.py`, `framework/eos_clients.py`, `framework/eos_replay.py`, `eos_pkg/_instructions`, `DOC-14`):**
  - Added wheel-safe `eos init` (`uvx epic-operating-system init`, `--dry-run`, `--yes`, `--trial`, `--uninstall`, `--cross-model`, `--no-cross-model`) with default read-only repo X-Ray (docs, IDE configs, and rule lints only; source `TODO`/`FIXME` scanning strictly opt-in via `--scan-todos`), reversible `<!-- eos:start -->` / `<!-- eos:end -->` markers without clobbering existing rules, interactive `Writer != Auditor` opt-in, and Doctor `DOC-14` marker & ephemeral `uvx` `tool_path` hygiene checks.
  - Added single-file zero-CDN strict-CSP interactive HTML build movie + crisp 1200×630 summary SVG card exporter (`eos replay --out ... --svg-out ... --theme auto|light|dark [--include-cost]`) and Dashboard **Export Replay** modal (`GET /api/replay/download`, `POST /api/replay/export`), strictly omitting private cards/streams, `ops` streams, `.eos-local/`, and Git emails.
- **Mechanical Cross-Model Adversarial Verification (`Writer != Auditor`) (`framework/eos_orchestrator.py`, `framework/eos_config.py`, `framework/epic.py`, `framework/eos_proof.py`):**
  - Added opt-in `skeptic.require_different_model_family: false` default (1-line opt-in `true`, monotonically lockable in `~/.eos/master_policy.yaml` / Parent Policy), user-configurable `allowed_writer_models`, `allowed_auditor_models`, `recommended_auditor_model` / `recommended_pairings`, raw model ID preservation alongside normalized model families, stale `reviewer_model` clearing on card reopen, and non-blocking `Same-Model Self-Audit` notice in Proof Packets when disabled.
- **Universal Coding-Agent Ecosystem Wave 1, Privacy-Filtered MCP Resources & Offline Observability Intake (`framework/eos_clients.py`, `framework/eos_mcp.py`, `framework/eos_sandbox.py`, `scripts/install_plugin.py`, `modules/trackers/observability.py`):**
  - Added Wave 1 client presets (`opencode`, `cline`, `roo` across `eos mcp config` `11` `--client` presets, `eos init`, `scripts/install_plugin.py`, and `DOC-10`) plus informational `openhands-cloud` kernel-verified container detection in `framework/eos_sandbox.py`.
  - Fixed `eos://overview` private-stream & `repo_root` exposure and added `3` new privacy-filtered read-only `eos://` MCP resources (`eos://decisions`, `eos://proof-packets`, `eos://active-scope` — `7` total `eos://` resources).
  - Added zero-network `sentry`, `datadog`, and `ci-log` intake (`epic.py sync plan|import --provider sentry|datadog|ci-log`) producing quarantined `BUG-*` cards with stack-trace/DSN/cookie/header scrubbing and scrubbed `eos snapshot` pinning.
  - Added Dashboard `Active Epics` default auto-scope (for `>80` cards) and `Paused (On Hold)` badge (`hold: true`, preserving the 7 core card statuses) across all 14 UI languages.
- **5 New Zero-`sorry` Lean 4 Proof Modules, AST Ratchets & Seeded Chaos Fuzzing (`formal/lean/`, `scripts/`, `tests/`):**
  - Auto-exported `CrossModelAuditGateMatrix.lean` (`8` public + `2` bridge lemmas), `PrProofGateMatrix.lean` (`9` public + `4` bridge lemmas, `256` states), `InitSafetyGateMatrix.lean` (`7`), `ReplayExportFilterMatrix.lean` (`12` public + `3` bridge lemmas), and `McpResourcePrivacyMatrix.lean` (`7`), bringing EOS to **22 Lean 4 modules / 174 public machine-checked `decide` theorems** (`192` total theorems, `0 sorry`, `0 axiom`).
  - Added static AST & workflow-security ratchets in `scripts/check_eos_invariants.py` and deterministic seeded chaos fuzzing across all new v1.4.0 gates.

### Changed
- **Version, Packaging, Rules, Handbooks & Assistant Knowledge Sync (`framework/eos_version.py`, `pyproject.toml`, `server.json`, `plugins/`, `instructions/`, `.agents/skills/`, `docs/`):**
  - Synchronized version `1.4.0` across `framework/eos_version.py`, `eos_pkg/__init__.py`, `pyproject.toml`, `server.json` (`readonly` 16 / `cos` 30 / `full` 32), `plugins/antigravity-eos/`, `plugins/agent-plugin/`, `plugins/claude-eos/`, `plugins/hermes-eos/`, `.claude-plugin/`, `.cursor-plugin/`, and `examples/integrations/hermes-plugin-catalog-eos.yaml`.
  - Encoded the **Sentinel-Chained Program Orchestrator Default Rule** across `instructions/EOS_AGENT_RULES.md`, `eos-workflow/SKILL.md`, `docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md`, and `framework/EOS_ASSISTANT_KNOWLEDGE.md` (defaulting to keeping the planning chat on as strictly read-only `--role program-lead` unless the user picks a dedicated separate chat or skips).
  - Updated `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `$0` local EOS Chat Assistant (`framework/eos_control.py`), `README.md`, `QUICKSTART.md`, `SECURITY.md`, `docs/FAQ.md` (`50` Q&A), `docs/ARCHITECTURE.md`, `modules/README.md`, `modules/github_bridge/GITHUB_BRIDGE_RULES.md`, operational handbooks, and all 14 `docs/i18n/` front-door translations.

## 1.3.2 — 2026-12-08

Ships **EOS v1.3.2** — **Privacy Leak-Prevention Guardrails**, **Reclaimed Dirty Worktree Diff Viewer**, **First-Class Cognition Devin Integration**, **Atomic Card Promotion & Backlog Reconciliation**, **Dashboard UI Controls (14-Language i18n/RTL)**, and **3 New Zero-`sorry` Lean 4 Proof Modules** (bringing EOS to **17 Lean 4 modules / 131 public machine-checked `decide` theorems**, **31 Chief of Staff MCP tools**, and **12 Doctor checks `DOC-01`..`DOC-12`**):

### Added
- **Privacy Leak-Prevention Guardrails (`framework/eos_privacy.py`, `framework/epic.py`, `framework/eos_doctor.py`):**
  - Added pure stdlib + `PyYAML` zero-network privacy policy engine with declarative `privacy:` config (`force_private_categories`, `force_private_streams`, `force_private_tags`, `default_private_stream`) merged with gitignored `.eos-local/privacy_policy.yaml` (`0600`) and formalizable `evaluate_card_privacy_gate()` (`PrivacyPolicyError`).
  - Added CLI commands `epic.py check-privacy [--repo] [--strict] [--json]`, `epic.py privacy install-hook [--pre-commit] [--pre-push]`, and `epic.py privacy move <CARD> --to-stream <private-stream>`.
  - Added `DOC-11` in `framework/eos_doctor.py` flagging un-gitignored `private: true` streams and tracked or staged `visibility: private` cards.
- **Reclaimed Dirty Worktree Diff Viewer (`framework/eos_diff.py`, `framework/epic.py`, `framework/eos_mcp.py`, `framework/eos_site.py`):**
  - Added bounded (`25` files / `200` lines / `24 KB`), secret-redacted (`[SENSITIVE FILE — CONTENT REDACTED]`, `[REDACTED_SECRET]`) dirty worktree diff capture stored strictly in gitignored `.eos-local/reclaim-diffs/` (`0600`) via `epic.py diff <CARD>` and `epic.py reclaim --diff`.
  - Added read-tier MCP tool `eos_get_card_dirty_diff` (`readonly` `14` -> `15`, `cos` `27` -> `29`, `full` `29` -> `31` total tools) and local-only Dashboard endpoint `GET /api/card/dirty-diff` (strictly omitted from `site build` and `site export-public`).
- **First-Class Cognition Devin Integration (`framework/eos_sandbox.py`, `framework/eos_mcp.py`, `examples/integrations/devin-eos-integration.md`, `examples/collision-lab/devin_cross_agent_demo.py`):**
  - Added informational `"devin-cloud"` `cloud_agent_hints` detection for `DEVIN_SESSION_ID`, `DEVIN_WORKSPACE`, `DEVIN_ENV`, and `COGNITION_DEVIN` in `framework/eos_sandbox.py` while keeping `eos_trust.detect_sandbox_environment()` strictly locked to root-owned OS/kernel containment markers (`0` env-var spoofing).
  - Added `--client devin` preset to `epic.py mcp config`, copy-ready 16 KiB-safe `AGENTS.md`, Devin Playbook, Pre-Tool/Pre-Push lifecycle hooks, and Devin API/MCP bridge guide in `examples/integrations/devin-eos-integration.md`, plus an offline Devin Cloud + Claude Code + Antigravity zero-collision demo in `examples/collision-lab/devin_cross_agent_demo.py`.
- **Atomic Cross-Epic Card Promotion & Backlog Reconciliation (`framework/eos_backlog.py`, `framework/epic.py`, `framework/eos_mcp.py`, `framework/eos_doctor.py`):**
  - Added `epic.py promote <SRC_CARD> --from-epic <SRC> --to-epic <DEST> [--id] [--stage] [--gate] [--lane] [--note] [--dry-run] [--json]` and CoS-tier MCP tool `eos_promote_card`, atomically creating the active card with `promoted_from:` backlinks and closing the source backlog card (`status: moved`, `moved_to:`).
  - Added `epic.py stale --check-backlog` (and strict enforcement under `stale --strict`) plus `DOC-12` in `framework/eos_doctor.py` to detect unclosed promoted source cards, mismatched promotion backlinks, stale watchlist references, and shipped-backlog overlaps.
- **Dashboard Privacy & Dirty-Diff UI Controls (`framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/`):**
  - Added **Private** / **Tracked** visibility badges, **Privacy Risk Alert** banner, safe **Move to Private Stream** modal (`GET /api/privacy/streams`, `POST /api/card/move-to-private` with CSRF + writable gates), and a collapsible **Dirty Worktree Diff** drawer inside the Card Inspector (`GET /api/card/dirty-diff`), localized across all 14 UI languages including Arabic/Hebrew RTL and mobile layouts.
- **3 New Zero-`sorry` Lean 4 Proof Modules, AST Ratchets & Seeded Chaos Fuzzing (`formal/lean/`, `scripts/`, `tests/test_v140_chaos_fuzz.py`):**
  - Auto-exported `CardPrivacyGateMatrix.lean` (`8` theorems, `32` states), `DirtyDiffGateMatrix.lean` (`8` theorems, `32` states), and `BacklogPromotionGateMatrix.lean` (`8` theorems, `64` states), bringing EOS to **17 Lean 4 modules / 131 public machine-checked `decide` theorems** (`140` total theorems, `0 sorry`, `0 axiom`).
  - Added static AST ratchets in `scripts/check_eos_invariants.py` (`check_v140_zero_network_modules`, `check_v140_diff_leakage_ratchets`, `check_v140_devin_anti_spoof_ratchet`) and deterministic seeded chaos fuzzing in `tests/test_v140_chaos_fuzz.py`.

### Changed
- **Version, Packaging, Assistant Knowledge & Docs Sync (`framework/eos_version.py`, `pyproject.toml`, `server.json`, `plugins/`, `instructions/`, `docs/`):**
  - Synchronized version `1.3.2` across `framework/eos_version.py`, `eos_pkg/__init__.py`, `pyproject.toml`, `server.json` (`readonly` 15 / `cos` 29 / `full` 31), `plugins/antigravity-eos/`, `plugins/agent-plugin/`, `plugins/claude-eos/`, `plugins/hermes-eos/`, `.claude-plugin/`, `.cursor-plugin/`, and `examples/integrations/hermes-plugin-catalog-eos.yaml`.
  - Updated `framework/EOS_ASSISTANT_KNOWLEDGE.md`, built-in `$0` EOS Chat Assistant (`framework/eos_control.py`), agent rules/skills (`instructions/`, `.agents/skills/eos-workflow/SKILL.md`), `README.md`, `QUICKSTART.md`, `SECURITY.md`, `docs/FAQ.md`, `docs/ARCHITECTURE.md`, and operational handbooks (`CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md`, `CHIEF_OF_STAFF_MCP_HANDBOOK.md`, `IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`).

## 1.3.1 — 2026-12-08

Ships **EOS v1.3.1** — **Official PyPI Package (`epic-operating-system`) & Multi-Marketplace Compliance Polish** (preparing live submissions across **PyPI**, the **Official MCP Registry**, **Google Antigravity Marketplace**, **Nous Research Hermes Agent Catalog**, **Cursor Marketplace**, **Claude Official Directory**, and **Codex / `skills.sh`**):

### Added
- **Official PyPI Distribution (`pyproject.toml`, `eos_pkg/`, `.github/workflows/publish-pypi.yml`):**
  - Added PEP 621 / Hatchling packaging for **`epic-operating-system`** (`PyYAML>=6.0`, Python `>=3.10`) exposing console scripts `eos` (`eos_pkg:main`) and `eos-mcp` (`eos_pkg:main_mcp`, defaulting to `mcp serve --profile cos`).
  - Added pure-stdlib zero-trust launcher `eos_pkg/__init__.py` that strips untrusted `cwd` and `--repo` paths from `sys.path` before running the packaged `_framework/epic.py`, preserving the same import-isolation boundary as `scripts/install_global.py`.
  - Added `.github/workflows/publish-pypi.yml` (pinned action SHAs) building sdist + wheel, running `twine check`, smoke-testing `eos --version` and a live `eos-mcp --profile readonly` JSON-RPC `initialize` handshake inside an isolated venv outside the repo, and publishing via PyPI OIDC Trusted Publishing (`pypa/gh-action-pypi-publish`).
- **Configuration-Only Portable Agent Plugins v1.0.0 Bundle (`plugins/agent-plugin/`):**
  - Added `plugins/agent-plugin/plugin.json` (`https://agent-plugins.org/schemas/1.0.0/plugin.schema.json`), `mcp.json` (`https://agent-plugins.org/schemas/1.0.0/mcp.schema.json` using bare `"command": "eos"` per Hermes Agent's strict validator), `skills/eos-workflow/SKILL.md`, and `README.md` with explicit Rule 13 security/privacy disclosures.
- **Antigravity Marketplace Documentation (`plugins/antigravity-eos/README.md`):**
  - Added required `README.md` inside the Antigravity plugin bundle documenting prerequisites (`install_global.py` or `pip install epic-operating-system`), MCP profiles, bundled skill/rule/`PreInvocation` hook, and zero-telemetry local execution.

### Changed
- **Official MCP Registry Alignment (`server.json`, `README.md`):**
  - Updated `server.json` (`io.github.novaspivack/eos`) from `"registryType": "local"` to `"registryType": "pypi"` (`"identifier": "epic-operating-system"`, `"runtimeHint": "uvx"`) and added the invisible `<!-- mcp-name: io.github.novaspivack/eos -->` verification marker to `README.md` so `registry.modelcontextprotocol.io` (`mcp-publisher`) verifies package ownership cleanly.
- **Strict Marketplace Schema Compliance (`plugins/antigravity-eos/plugin.json`, `examples/integrations/hermes-plugin-catalog-eos.yaml`, `plugins/hermes-eos/plugin.yaml`, `.claude-plugin/`, `.cursor-plugin/`):**
  - Trimmed non-schema top-level fields from `plugins/antigravity-eos/plugin.json` so `agy plugin validate --strict` reports zero warnings while Antigravity auto-discovers `mcp_config.json`, `hooks.json`, `skills/`, and `rules/`.
  - Updated `examples/integrations/hermes-plugin-catalog-eos.yaml` to the exact live `NousResearch/hermes-agent/plugin-catalog/` schema (`sha`, `title`, `maintainer`, `docs_url`, `requires_hermes`, `readme`, `platforms`, `capabilities`, `subdir: plugins/agent-plugin`) and added `requires_hermes: ">=0.21.6"` to `plugins/hermes-eos/plugin.yaml`.
  - Synced `EOS_VERSION` (`1.3.1`), `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `framework/eos_control.py`, `.claude-plugin/`, `.cursor-plugin/`, `README.md`, `QUICKSTART.md`, and all 14 `docs/i18n/` front-door translations.

## 1.3.0 — 2026-12-08

Ships **EOS v1.3.0** — **Selective Tracker & CRM Working-Set Bridge**, **Conversation Forking Safety**, **Transcript Retry-Loop Stall Detection**, **Permanent Dynamic All-Language Dashboard UI Localization Ratchets**, and **3 New Zero-`sorry` Lean 4 Proof Modules** (bringing EOS to **14 Lean 4 modules / 107 public machine-checked `decide` theorems**, **7 official optional modules**, and **26 operational handbooks**):

### Added
- **Selective Working-Set Tracker & CRM Bridge (`modules/trackers/`, `framework/eos_config.py`, `scripts/install.py`):**
  - Added the 7th official optional zero-dependency module (`--with-module trackers`, registered in `KNOWN_MODULES` and `MODULE_POINTERS`, packaged by `scripts/install.py` and `scripts/install_global.py`) with **zero network module imports** (enforced by static AST ratchet banning `urllib`, `http`, `socket`, `ssl`, `requests`, `httpx`, and `aiohttp` across `modules/trackers/*.py`).
  - Added 6 offline-deterministic JSON normalizers supporting **Jira** (including recursive Atlassian Document Format ADF text extraction), **Linear** (GraphQL `nodes[]`/`issues[]`), **Trello** (cards + list status resolution), **Notion** (database `results[]` properties), **Salesforce/HubSpot CRM** (`records[]`), and **Generic JSON** (`items[]`/list/object).
  - Registered CLI subcommands `epic.py sync plan`, `epic.py sync import`, and `epic.py sync export-status` (`--provider`, `--epic`, `--from-file` | `--stdin`, `--limit` default `25` / max `100`, `--stage`, `--allow-pii-private`, `--dry-run`, `--cards`, `--json`).
  - Enforced 4 mandatory anti-bloat and zero-trust guardrails via `evaluate_tracker_import_gate()`: hard batch cap (`MAX_TRACKER_IMPORT_LIMIT = 100`, `deny_over_limit`), `<= 4096`-character thin-card projection (ignoring comment threads and binary attachments), `<untrusted_external>` prompt-injection fencing with nested closing-tag and reserved-heading neutralization + `created_by: external-sync` quarantine, idempotent deduplication via canonical `external_refs` / `<provider>:<external_id>` tags + `status_drift` detection, fail-closed PII/secret blocking (`deny_pii_or_secret` on tracked public streams; explicit `--allow-pii-private` required on untracked gitignored private streams, with `_discover_public_epics()` keeping private gitignored streams out of `site_snapshot()`), and compact SHA-256 `epic.py verify` receipt export (`export-status`).
- **Conversation Forking Safety (`framework/epic.py`, `framework/eos_board.py`, `instructions/`, `plugins/antigravity-eos/skills/eos-workflow/SKILL.md`):**
  - Added `ForkedSessionError(EosError)` (CLI exit code `2`) and pure formalizable `evaluate_forked_session_gate()` wired into `claim_card()` (re-claim / `--owns-paths` expansion), `release_card()`, and `reclaim_card()`, paired with `_detect_session_context()` (`--session-id` CLI override + `EOS_SESSION_ID` / IDE conversation session env detection) and `claimed_session_id` card front-matter tracking while staying 100% backward-compatible with legacy sessionless cards/callers.
  - Updated `framework/eos_board.py` to preserve distinct non-empty `session_id` presence entries in `.eos-board/presence.json` (with 12-char collision disambiguation) and display `sid:<short>` tags in `epic.py board presence` and peer banners.
  - Added explicit **Conversation Forking Discipline** rules covering *"Fork in Current Folder"* and *"Fork in New Git Worktree"* (`Antigravity v2.39.0` `/fork` and CLI `/fork`) across `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, and `plugins/antigravity-eos/skills/eos-workflow/SKILL.md`.
- **Transcript Retry-Loop Stall Detection (`framework/epic.py`, `framework/eos_config.py`, `framework/eos_board.py`):**
  - Added `reclaim.retry_loop_threshold` (default `5`, non-negative integer, `0` disables) in `load_reclaim_config()` and `update_team_governance()`.
  - Added `OSError`-guarded `_local_transcript_path()` and bounded `64 KB` (`65536`-byte) local JSONL tail inspector `detect_transcript_retry_loop()` supporting Antigravity, Claude Code, Codex, and generic tool/command JSONL schemas — normalizing `(tool, target/cmd, error_head)` signatures, resetting streaks on any successful call or distinct failure, skipping binary `.pb` files, and guarding `is_error: false` outputs.
  - Added pure formalizable `evaluate_retry_loop_stall_gate()` wired into `assess_card_liveness()`, overriding `transcript_fresh` even while `pid_alive` is `True` so thrashing retry-loop sessions are safely reclaimed (`blocked` if dirty working tree, `todo` if clean).
- **Permanent Dynamic All-Language Dashboard UI Localization Ratchet (`scripts/check_eos_invariants.py`, `framework/site_assets/i18n/*.json`, `framework/site_assets/app.js`):**
  - Added `check_dashboard_i18n_parity()` in `scripts/check_eos_invariants.py` reading `framework/site_assets/i18n/locales.json` dynamically (enforcing all 14 current languages and automatically every future language added later) plus verifying `modules.<name>` translation coverage for every entry in `KNOWN_MODULES`.
  - Added native 14-language labels for `modules.github_bridge` and `modules.trackers` across all 14 UI locale catalogs and mapped them in `MODULE_LABEL_KEYS` in `framework/site_assets/app.js`.
- **3 New Auto-Exported Zero-`sorry` Lean 4 Proof Modules & Seeded Chaos Fuzz Suite (`formal/lean/`, `scripts/export_eos_tables_to_lean.py`, `tests/test_v130_formal_and_chaos.py`):**
  - Added `TrackerImportGateMatrix.lean` (`9` theorems, `64` states), `ForkedSessionGateMatrix.lean` (`7` theorems, `64` states), and `RetryLoopStallGateMatrix.lean` (`5` theorems, `16` states), raising EOS to **14 Lean 4 modules / 107 public machine-checked `decide` theorems** (`116` total theorems, `0 sorry`, `0 axiom`, `lake build` 32 jobs).
  - Added `tests/test_v130_formal_and_chaos.py` fuzzing all 6 tracker providers, PII/secret injection, batch caps, prompt-injection neutralization, forked-session `claim`/`release`/`reclaim` collisions, randomized JSONL retry-loop transcripts, dynamic i18n parity, and end-to-end `install.py --with-module trackers`.
- **6-Ecosystem Marketplace Plugin Wrappers & Antigravity `PreInvocation` Live Directive Push Hook (`plugins/`, `.claude-plugin/`, `.cursor-plugin/`, `server.json`, `scripts/install_plugin.py`):**
  - Added Antigravity `PreInvocation` hook (`plugins/antigravity-eos/hooks.json` + pure-stdlib `plugins/antigravity-eos/hooks/eos_board_poll.py`, `<15ms`, fail-open `{}` on non-EOS workspaces, worktree-aware via `.git` `commondir`, per-conversation deduplication in `PLUGIN_DATA`), and preserved `+x` permissions in `scripts/install_plugin.py`.
  - Updated `plugins/antigravity-eos/plugin.json` with `$schema` and structured `author` object while keeping `version: "1.3.0"`.
  - Added Nous Research Hermes Agent catalog wrapper (`plugins/hermes-eos/plugin.yaml`, `__init__.py`, `README.md`, and `examples/integrations/hermes-plugin-catalog-eos.yaml`), Claude Code marketplace manifests (`.claude-plugin/marketplace.json`, `.claude-plugin/plugin.json`), Cursor / Grok Build manifest (`.cursor-plugin/plugin.json`), and Official MCP Registry `server.json` (`io.github.novaspivack/eos`, `stdio`, documenting `readonly` 14 / `cos` 27 / `full` 29 tools).
  - Added the 2-line `EOS Swarm & Chat Title Convention (EOS Repo Only)` note to `AGENTS.md`.

### Changed
- **Version, Assistant Knowledge & Plugin Manifest Sync (`framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `framework/eos_control.py`, `plugins/antigravity-eos/plugin.json`):**
  - Bumped `EOS_VERSION` to `1.3.0`, upgraded the built-in `$0` EOS Chat Assistant (`framework/eos_control.py`) with `v1.3.0` summary and ranked knowledge retrieval across tracker sync, conversation forking, and retry-loop stall detection, and synced `plugins/antigravity-eos/plugin.json` to `1.3.0`.

### Documentation
- **26th Operational Handbook & Copy-Ready Tracker Recipes (`docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md`, `examples/integrations/`):**
  - Added the 26th handbook covering System of Record vs. Agent Working Set, `--with-module trackers`, `epic.py sync plan|import|export-status`, all 6 providers, the 4 anti-bloat & zero-trust guardrails, outbound receipt flows, and Open-Core vs. hosted OAuth boundaries, plus copy-ready recipes `examples/integrations/jira-jql-eos-sync.yml` and `examples/integrations/trello-linear-salesforce-sync.md`.
- **Updated Local Metaswarm Handbook & Canonical Docs (`docs/handbooks/LOCAL_METASWARM_HANDBOOK.md`, `docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`, `README.md`, `QUICKSTART.md`, `docs/FAQ.md`, `docs/INSTALLATION.md`, `docs/handbooks/README.md`, `modules/README.md`, `docs/VERIFICATION.md`, `specs/EOS_HOME.md`):**
  - Added **Conversation Forking Safety** and **Transcript Retry-Loop Stall Detection** sections to `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md`, added the **6-Ecosystem Marketplace Bundles & Automatic Live Directive Hook** section to `docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`, added FAQs #41–#43 (`docs/FAQ.md`), and synchronized all canonical English docs and 7-language front-door translations under `docs/i18n/`.

### Verification
- Verified `tests/test_trackers_bridge_v130.py`, `tests/test_conversation_fork_safety_v130.py`, `tests/test_retry_loop_stall_v130.py`, `tests/test_v130_formal_and_chaos.py`, `tests/test_ide_plugins_v120.py`, `tests/test_eos_assistant.py`, `tests/test_readme_and_quickstart.py`, `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `lake --dir formal/lean build` (14 modules / 107 public theorems, `0 sorry`), `scripts/run_tlc.py` (4 TLA+ models / 8 configs), `epic.py check-rules --strict`, `epic.py stale --strict`, `epic.py doctor --strict`, and full `pytest -q`.

## 1.2.1 — 2026-12-08

Ships **EOS v1.2.1** — **Multi-Language Front-Door Docs**, bringing EOS's `README.md` and `QUICKSTART.md` to **8 languages** (canonical English plus **7 top global developer languages**) with zero clutter for English readers and automated SHA-256 source-sync enforcement in CI:

### Added
- **7-Language Front-Door Localization (`docs/i18n/`, `README.md`, `QUICKSTART.md`):**
  - Published complete, technically faithful translations of `README.md` and `QUICKSTART.md` in **简体中文 (`zh-CN`)**, **日本語 (`ja`)**, **한국어 (`ko`)**, **Español (`es`)**, **Português (`pt-BR`)**, **Deutsch (`de`)**, and **Français (`fr`)** (`14` localized Markdown files under `docs/i18n/`).
  - Added an unobtrusive 1-line `🌐 Languages` switcher near the top of canonical `README.md`, `QUICKSTART.md`, and every localized page, plus a localized pointer back to canonical English welcoming native-speaker PR improvements.
  - Preserved 100% verbatim runnable CLI commands, flags, YAML keys, file paths, Lean/TLA+ identifiers, and 1-prompt setup strings while keeping English `README.md`, `QUICKSTART.md`, and all 25 handbooks in `docs/handbooks/` as the single canonical source of truth.
- **Multi-IDE Plugin Staleness Detection (`DOC-10`) & 1-Command Plugin Upgrades (`scripts/install_plugin.py`, `scripts/install_global.py`, `framework/eos_doctor.py`):**
  - Stamped lightweight `.eos-plugin.json` version metadata for `claude`, `cursor`, and `codex` installs alongside Antigravity's `plugin.json`, and added `scripts/install_plugin.py --target all --upgrade` to refresh only already-installed IDE plugin targets without creating unused IDE directories.
  - Added **`DOC-10 (stale_ide_plugin)`** in `framework/eos_doctor.py` and expanded `scripts/install_global.py` auditing to detect outdated EOS plugin wrappers across **all 4 IDEs** (Antigravity, Claude Code, Cursor, Codex), plus opt-in `scripts/install_global.py --upgrade --upgrade-plugins` to upgrade `~/.eos/trusted/` and every installed IDE plugin in one command.
- **Automated Zero-Drift Front-Door i18n Ratchets (`scripts/check_eos_invariants.py`, `tests/test_readme_and_quickstart.py`):**
  - Every `docs/i18n/*.md` file carries a machine-checked `<!-- eos-i18n-source: README.md|QUICKSTART.md -->` and `<!-- eos-i18n-source-sha256: <sha256> -->` header matching the exact SHA-256 of canonical English `README.md` or `QUICKSTART.md`.
  - Added `check_i18n_frontdoor_sync()` in `scripts/check_eos_invariants.py` and `test_i18n_frontdoor_translations_sync_links_anchors_and_cli()` in `tests/test_readme_and_quickstart.py` verifying all 14 files exist, match canonical SHA-256 digests, resolve every relative link and `#anchor`, parse every fenced CLI command via `epic.build_parser()`, and contain zero unclosed code fences, BiDi Trojan Source chars, machine-local paths, or internal epic/card IDs.

### Changed
- **Version, Assistant Knowledge & Release Checklist Sync (`framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `framework/eos_control.py`, `plugins/antigravity-eos/plugin.json`, `AGENTS.md`, `docs/VERIFICATION.md`):**
  - Synchronized `EOS_VERSION` to `1.2.1` across the runtime, local `$0` EOS Chat Assistant, Antigravity plugin manifest, `AGENTS.md` Checklist B (adding `docs/i18n/` sync enforcement on every future release), and `docs/VERIFICATION.md`.

### Verification
- Verified `tests/test_readme_and_quickstart.py` (including all 14 `docs/i18n/` files), `scripts/check_eos_invariants.py` (`check_i18n_frontdoor_sync`), `scripts/export_eos_tables_to_lean.py --check`, `lake --dir formal/lean build` (11 Lean 4 modules / 86 theorems, `0 sorry`), `epic.py check-rules --strict`, `epic.py stale --strict`, `epic.py doctor --strict`, and full `pytest -q`.

## 1.2.0 — 2026-12-08

Ships **EOS v1.2.0** — **Universal Ecosystem Bridges**, connecting EOS cleanly to Zapier, IFTTT, n8n, Make, Slack, Discord, Telegram/WhatsApp mobile approval relays, Antigravity/Claude Code/Cursor/Codex IDE bundles, GitHub Issues & PRs, Linear/Jira, and OpenResearch (`orx`) scientific swarms while preserving 100% zero-dependency purity (`Python 3.10+` stdlib + `PyYAML`), offline-first operation, and zero-trust security — plus **2 new zero-`sorry` Lean 4 formal proof modules** (bringing EOS to **11 Lean 4 modules / 86 public `decide` theorems**):

### Added
- **Universal Signed Outbound Webhooks Engine (`framework/eos_webhooks.py`, `framework/epic.py`, `framework/eos_orchestrator.py`, `framework/eos_mcp.py`):**
  - Pure stdlib + `PyYAML` outbound webhook engine reading strictly local-only gitignored `.eos-local/webhooks.yaml` (or fallback `~/.eos/webhooks.yaml`, mode `0600`; refuses tracked/symlinked config files and performs **zero outbound network calls** when unconfigured).
  - Enforces load-bearing `evaluate_webhook_url_policy()` (`https://`-only, zero embedded credentials, literal + DNS IP blocking covering loopback, RFC1918 private, link-local / cloud metadata `169.254/16` & `fe80::/10`, multicast, unspecified, reserved, IPv4-mapped IPv6 `::ffff:127.0.0.1`, 6to4, Teredo, non-canonical IPv4, and `_SSRFGuardedRedirectHandler` unless `allow_private: true`).
  - Supports HMAC-SHA256 signing (`X-EOS-Signature-256: sha256=<hex>` from `secret_env`), URL path/query token redaction (`redact_webhook_url`), 5 payload formats (`generic`, `zapier`, `ifttt`, `slack`, `discord`), 10 event types (`needs_human_decision`, `budget_exceeded`, `circuit_breaker_tripped`, `paused`, `resumed`, `card_done`, `gate_closed`, `sentinel_ready`, `stale_evidence_detected`, `custom`), bounded timeouts, fail-safe error isolation, and `0600` redacted `.eos-local/webhook_log.jsonl`.
  - Added CLI commands `epic.py notify status [--repo] [--json]`, `epic.py notify test [--repo] [--target] [--dry-run] [--json]`, and `epic.py notify send --event <EVENT> [--epic] [--card] [--message] [--target] [--dry-run] [--json]`.
  - Wired non-blocking, fail-safe lifecycle hooks outside all lock contexts on `board pause`, `board resume`, `inbox add`, `sentinel set --status READY`, `CardBudgetExceededError`, and `orchestrator_tick(..., apply=True)` escalations / circuit-breaker trips.
  - Added read-tier MCP tool `eos_notify_status` (`readonly` 13 -> `14`, `cos` 26 -> `27`, `full` 28 -> `29` tools; zero network calls, zero secret leakage).
- **Official EOS Antigravity Plugin & Multi-IDE Installer (`plugins/antigravity-eos/`, `scripts/install_plugin.py`):**
  - Added self-contained official Antigravity plugin bundle (`plugin.json` v1.2.0, inline standalone SVG `assets/logo.svg`, stdio `cos` `mcp_config.json` via `~/.eos/bin/eos`, on-demand `skills/eos-workflow/SKILL.md`, and ultra-lean `check-rules --strict`-clean `rules/AGENTS.md`).
  - Added pure-stdlib multi-IDE installer `scripts/install_plugin.py --target antigravity|claude|cursor|codex [--prefix] [--dry-run] [--upgrade] [--json]` with non-clobbering install/upgrade semantics and `~/.eos/bin/eos` presence hints.
- **Inbound GitHub `repository_dispatch` Intake & Optional `github_bridge` Module (`examples/ci/eos-intake.yml`, `examples/ci/eos-github-bridge.yml`, `modules/github_bridge/`, `framework/eos_config.py`, `scripts/install.py`):**
  - Added zero-open-port `examples/ci/eos-intake.yml` (`repository_dispatch: [eos-intake]`, serialized `concurrency: cancel-in-progress: false`, least-privilege `permissions: { contents: write }`, safe `env:` JSON passing, `<untrusted_external_intake>` prompt-injection fencing with EOS reserved heading neutralization, `mode: card | inbox | snapshot`, `created_by: external-webhook` never auto-approved in `multi_user` mode).
  - Added 6th official optional zero-dependency module `modules/github_bridge/` (`--with-module github_bridge`, registered in `KNOWN_MODULES` and packaged in `~/.eos/trusted/modules/`), providing 100% offline-deterministic `epic.py gh import-issue` (idempotent dedup by issue URL + `<untrusted_external>` fencing), `epic.py gh format-pr-comment` (status, SHA-256 `evidence_hashes`, and `epic.py verify` receipts with `<!-- eos-pr-summary -->`), `epic.py gh sync-plan` (4-bucket read-only diff), `validate`, and `site_snapshot`.
  - Added copy-pasteable `examples/ci/eos-github-bridge.yml` with job-scoped concurrency (branch-serialized `issue-bridge`, per-PR `pr-summary`), job-scoped least-privilege permissions (`pr-summary` has `contents: read` + `pull-requests: write`), and `github-actions[bot]` comment ownership filtering.
- **Formal Verification Expansion, AST Ratchets & Doctor `DOC-09` (`formal/lean/`, `scripts/export_eos_tables_to_lean.py`, `scripts/check_eos_invariants.py`, `framework/eos_doctor.py`, `scripts/install_global.py`):**
  - Added **2 new auto-exported Lean 4 formal proof modules** (`0 sorry`, `0 axiom`, `lake build` 26 jobs), raising EOS to **11 Lean 4 modules / 86 public machine-checked `decide` theorems**:
    - `formal/lean/EOSFormal/WebhookSsrfMatrix.lean` (`140` states, `6` `decide` theorems over live `eos_webhooks.evaluate_webhook_url_policy`).
    - `formal/lean/EOSFormal/SkepticDoneGateMatrix.lean` (`32` states, `6` `decide` theorems over live `eos_orchestrator.evaluate_skeptic_done_gate`, formally proving `--skip-skeptic` Master-Policy locking and defect reopen invariants).
  - Added 3 new AST & secret-hygiene CI ratchets in `scripts/check_eos_invariants.py` (banning bare `urllib.request.urlopen()` in `eos_webhooks.py`, banning network module imports inside `modules/github_bridge/`, and banning any Git-tracked `webhooks.yaml`).
  - Added `DOC-09` in `framework/eos_doctor.py` flagging any Git-tracked `webhooks.yaml` (`error`) or loose `.eos-local/webhooks.yaml` permissions (`> 0600`, `warning`).
  - Added automatic read-only global IDE rule & Antigravity plugin version audit to `scripts/install_global.py` so stale global rule pins and outdated plugin copies are flagged automatically on every `--upgrade`.
- **Dual-Licensing & Contributor License Agreement (`CLA.md`, `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `README.md`):**
  - Preserved `LICENSE` as verbatim GNU AGPL-3.0 and added plain-English Individual & Corporate `CLA.md` with prominent links in `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md` required CLA checkbox, and `README.md#license`.

### Changed
- **Portfolio & Snapshot Placeholder Repo Labeling (`framework/eos_site.py`, `framework/streams.py`):** When a repository's `eos_repo_config.yaml` still uses a generic template placeholder `repo_id` (`example-project`, `your-repo`, `my-repo`), Multi-Repo Portfolio mode and Dashboard snapshots automatically display the checkout directory name (e.g., `eos` instead of `example-project`).
- **Onboarding Upgrade-Check Opt-In & Release Stewardship (`instructions/GET_STARTED_PROMPT.md`, `AGENTS.md`):** `GET_STARTED_PROMPT.md` now offers opting into zero-telemetry read-only `updates.check_enabled: true` (still strictly off by default), `AGENTS.md` codifies EOS's own Lean/TLA+/AST formal verification maintenance rule and standard `Sync Your Fork & Upgrade` release block, and `README.md` adds a `Watch -> Custom -> Releases` + Atom feed callout.

### Documentation
- **3 New Ecosystem Integration Handbooks (`22 -> 25` handbooks) & Copy-Ready Recipes (`examples/integrations/`):**
  - `docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md` — Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty, Two-Way Mobile Approval Relay (Telegram/Slack/WhatsApp via OpenClaw + MCP + Webhooks), and Linear/Jira bidirectional recipes.
  - `docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md` — Official Antigravity plugin + Claude Code / Cursor / Codex bundles (`scripts/install_plugin.py`) and GitHub Issues <-> EOS Cards & PR Verification Receipts (`--with-module github_bridge`).
  - `docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md` — Complementary layer boundary with `alphaXiv/OpenResearch` (`orx`), MCP bridge, `epic.py snapshot` pinning for automated stale-claim detection, and `modules/experiments` + `modules/lean` + `modules/theory` scientific swarms.
  - Added copy-ready recipes under `examples/integrations/` (`webhooks.example.yaml`, `n8n-eos-linear-sync.json`, `mobile-approval-relay.md`).
- **Cross-Doc Synchronization:** Updated `README.md`, `QUICKSTART.md`, `docs/handbooks/README.md` (25 handbooks), `docs/FAQ.md` (40 Q&A), `docs/INSTALLATION.md`, `modules/README.md` (6 modules), `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and `docs/VERIFICATION.md`.

### Verification
- Verified `tests/test_webhooks_v120.py`, `tests/test_ide_plugins_v120.py`, `tests/test_github_bridge_and_intake_v120.py`, `tests/test_notify_cli_and_hooks_v120.py`, `tests/test_v120_formal_and_fuzz.py` (`1,670+` chaos-fuzzed adversarial trials + `DOC-09` + global audit + portfolio UX), `tests/test_formal_lean.py` (`11` modules / `86` theorems, `lake build` 26 jobs, `0 sorry`), `scripts/run_tlc.py` (4 TLA+ models / 8 Fixed+Buggy configs PASS), `scripts/check_eos_invariants.py`, `tests/test_readme_and_quickstart.py`, and full `pytest -q`.

## 1.1.0 — 2026-12-07

Ships **EOS v1.1.0** — localizes the entire Dashboard and embed widget into **14 languages (with full RTL support)**, adds **Multi-Monitor Pop-Out & Dock-Back Tabs** with live cross-window sync, introduces **Direct-to-Live-Swarm Messaging**, **Zero-Token Reactive Wakeup**, and the optional **Interactive Program Orchestrator**, and publishes the **Agent Terminal Permissions & Grok Bot Guide** plus the **Autonomous Bot Fleet & Company Ops Handbook**:

### Added
- **14-Language Dashboard UI Localization & Full RTL Support (`framework/site_assets/i18n/`, `framework/eos_site.py`, `framework/site_assets/index.html`, `framework/site_assets/app.js`, `framework/site_assets/styles.css`, `framework/site_assets/eos-widget.js`):**
  - Added `locales.json` and 14 complete UTF-8 translation catalogs (`en`, `es`, `fr`, `de`, `pt`, `ja`, `zh`, `zh-TW`, `ar` [RTL], `ko`, `hi`, `it`, `nl`, `he` [RTL]) containing **1,525 keys each** with 100% `{placeholder}` parity, genuine `zh` vs. `zh-TW` regional distinction, and zero external CDNs or BiDi Trojan Source characters.
  - Added strictly allowlisted `GET /api/i18n/<locale>.json` delivery with `ETag` / `304` caching and path-traversal rejection in `eos_site.py`, `window.__EOS_I18N_META__` / `window.__EOS_I18N_EN__` boot injection in `site serve`, and full inline `window.__EOS_I18N_BUNDLES__` embedding in offline single-file `site build`.
  - Wired an early `<head>` locale boot script (`localStorage("eos-ui-locale")` + browser fallback), an always-available Settings Language Switcher (`#settingsBtn` / `#settingsLanguageSelect`) across `--writable`, read-only `site serve`, AND offline `site build`, full `[dir="rtl"]` layout rules with LTR isolation for technical IDs/code/paths, and localized chrome + RTL support inside `<eos-progress-map>` (`eos-widget.js`).
- **Multi-Monitor Pop-Out & Dock-Back Tabs (`framework/site_assets/index.html`, `framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Added **`↗ Pop Out`** (`#popoutTabBtn`) beside `Collapse All` to open any active standard or `Modules ▾` tab (`?popout=<tabId>`) in a slim `body.eos-popout` window (`#popoutHeaderBar`) with **`↙ Dock Back`** (`#dockBackBtn`), `.is-popped-out` tab badges, and `#popoutActiveBanner` (`Focus Window` / `Dock Back`).
  - Added loop-safe cross-window synchronization over `BroadcastChannel('eos-dashboard-sync')` with `localStorage` fallback (`eos-dashboard-sync-event`) syncing theme changes, 14-language locale switches, pop-out lifecycle, and card/board mutations across windows.
- **Direct-to-Live-Swarm Messaging (`framework/eos_board.py`, `framework/epic.py`):**
  - Added `--to-epic <EPIC_ID>`, `--allow-offline`, and `--json` to `epic.py board post`: normalizes `specs/<EPIC_ID>` paths, excludes the sender, prefers the live coordinator (or single active non-coordinator; `@all` scoped to the epic for multiple workers; keeps `paused` sessions reachable), and fails closed with offline guidance unless `--allow-offline` is passed.
- **Zero-Token Reactive Board Wakeup (`framework/eos_board.py`, `framework/epic.py`):**
  - Added `--wake-on-message` to `epic.py board watch`: pure-stdlib `os.stat()` polling (`st_mtime_ns`, `st_size`, `st_ino`) across `.eos-board/{messages.jsonl,control.json,cursors.json}` every `--interval` seconds (default `2.0s`, consuming `0` LLM tokens) returning exit `12` (`NEW_BOARD_MESSAGE`) when unread messages for `--agent`, `@all`, or `@owner` exist/arrive, exit `0` (`TIMEOUT`, default `--timeout 300`), or exit `11` (`STILL_PAUSED_TIMEOUT`).
- **Optional Interactive Program Orchestrator Rules (`--role program-lead`, `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`):**
  - Added `program-lead` to `VALID_PRESENCE_ROLES` and documented proactive 3-option offers for `>= 2` concurrent or Sentinel-chained swarms (never on single standalone swarms), Announce-on-Join (`@all`), First-Turn Dashboard + Multi-Repo Portfolio command output, Strict Non-Collision Contract, 3-Step Mid-Run Routing Ladder, Acknowledge-on-Pickup, **Pre-Push & Pre-Release Last-Minute Directives Check** (`board read --for <agent> --unread` immediately before every `git push`, release tag, or epic close), Symmetrical Bidirectional Chat <-> Dashboard Mirroring, Uncommitted-Work Handoff (`ready-to-commit`) & Dangling-Files Sweep, and attributed Multi-User / Multi-Device "Running State of Play" rollups.

### Changed
- **Packaging & Installer Coverage (`scripts/install.py`, `scripts/install_global.py`):** Bundled `framework/site_assets/i18n/locales.json` and all 14 `<locale>.json` catalogs into consumer `eos/site_assets/i18n/` and read-only `~/.eos/trusted/site_assets/i18n/` with SHA-256 tracking in `EOS_MANIFEST.json` and `OFFICIAL_MANIFEST.json`.
- **CI Concurrency Cancel-in-Progress & Quota Hygiene (`.github/workflows/ci.yml`, `examples/ci/eos-validate.yml`, `docs/INSTALLATION.md`):** Added top-level `concurrency` (`group: ${{ github.workflow }}-${{ github.ref }}`, `cancel-in-progress: true`) so superseded pushes cancel stale CI runs automatically, and surfaced the "Keep EOS CI Lightweight & Decoupled on Private Repos" `paths-ignore` guidance in `examples/ci/eos-validate.yml` and `docs/INSTALLATION.md`.

### Fixed
- **Solo Team Members Deduplication (`framework/eos_board.py`, `framework/site_assets/app.js`):** Aligned the solo identity fallback chain (`identity.json` / settings -> `team.leader` -> normalized `_current_user()` -> `'owner'`) via `_resolve_effective_local_identity()` / `load_local_identity()`, and added `normalizeHostname()` + deduplicated `collectTeamMembers()` merging placeholder `'owner'` with local-host presence into a single `You · ★ Leader` entry (`1 person · solo`).
- **Multiline Front-Matter `claim_epoch` Insertion (`framework/epic.py`):** Fixed `set_front_matter()` so inserting a field after a multiline YAML key (such as `owns_paths:` list items) advances past indented/list continuation lines before inserting instead of splitting the YAML block.

### Documentation
- **New Handbook (`docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md`):** Added the 21st operational handbook detailing `--role program-lead` workflows, non-collision rules, `--to-epic`, `--wake-on-message`, bidirectional mirroring, dangling-file sweeps, multi-device rollups, and a copy-ready universal launch prompt.
- **New Handbook (`docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md`):** Added the 22nd operational handbook ("Your bots can already talk; EOS makes them coordinate") covering 5 standalone Bot Fleet Blueprints across IDE coding swarms, always-on assistant/ops bots (ChatGPT/Codex, Claude/Cowork, Gemini/Antigravity, Grok Bot, OpenClaw, Dot, Duet), and scattered scheduled automations (`_eos/AUTOMATIONS.md`) on a private Git-backed EOS repo ("GitHub as a serverless, versioned company database"), distributed `pull -> claim -> commit -> push + board sync`, external DB/SaaS integration patterns (`epic.py snapshot`, external MCP/API gateways, optional modules/`board.transport`), founder guardrails, and lightweight CI.
- **New Permissions & Grok Bot Guide (`docs/AGENT_PERMISSIONS.md`):** Added defensive Allow/Deny terminal presets for Antigravity, Claude Code (`.claude/settings.json`), Codex CLI, Cursor / Grok Build, and Windsurf, an inline heredoc security warning, and Grok Bot local read-only CLI & stdio MCP (`--profile readonly`) setup.
- **Cross-Doc Synchronization (`README.md`, `QUICKSTART.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `docs/handbooks/`, `docs/INSTALLATION.md`, `docs/FAQ.md`):** Updated version references to `v1.1.0`, handbook counts (`20 -> 22`), Dashboard Tour, Metaswarms/Orchestrator links, CLI Cheat Sheet, and FAQ entries.

### Verification
- Verified `tests/test_i18n_v110.py` (14-locale 1,525-key parity, `{placeholder}` checks, HTTP `/api/i18n/` ETag/404 security, offline `site build` bundles, Node runtime i18n/pop-out/widget tests, installer & global manifest checks), `tests/test_direct_swarm_messaging_v110.py` (`--to-epic`, `--wake-on-message`, pop-out sync, solo dedup, multiline `claim_epoch`), `tests/test_readme_and_quickstart.py`, `tests/test_board_v062.py`, and `scripts/check_eos_invariants.py`.

## 1.0.11 — 2026-12-07

Ships **EOS v1.0.11** — closes three "fake `done`" loopholes so an agent can neither silently re-pin tampered evidence, quietly skip Skeptic QA, nor pass off a prose-only summary as a verified run:

### Security & Verification Hardening
- **Block Silent `done -> done` Hash Laundering (`framework/epic.py`):**
  - Re-running `epic.py status <ID> done` on a card that is already `done` now **preserves** all existing pinned `evidence_hashes` (and `completed_by`) instead of silently overwriting them — so editing or deleting an evidence file and re-marking the card `done` still fails `epic.py stale --strict` (exit `1`).
  - Deliberately refreshing pinned hashes on an already-`done` card now requires explicit `--rehash-evidence` (or `epic.py stale --backfill --rehash`), and both append an audible `[EVIDENCE REHASHED: ...]` entry to `## History`.
- **Lock `--skip-skeptic` Against Silent Bypass (`framework/epic.py`, `framework/eos_orchestrator.py`):**
  - When `skeptic.auto_on_done: true` is locked upstream by Master Policy (`~/.eos/master_policy.yaml`) or a Parent Policy (`upstream_locked_true`), passing `--skip-skeptic` is **refused fail-closed**: the card is immediately reopened to `todo` and `SkepticQaError` (`[skip_skeptic_denied]`) is raised.
  - When `skeptic.auto_on_done: true` is configured only at the repo level, `--skip-skeptic` remains an audited escape hatch — never silent — appending a visible `[SKEPTIC QA SKIPPED]` comment to `## Comments` and printing a `WARN:` notice to `stderr`.
- **Real Command-Receipt Runner (`epic.py verify`) & `skeptic.require_evidence_files` (`framework/epic.py`, `framework/eos_config.py`, `framework/eos_orchestrator.py`):**
  - Added `epic.py verify <ID> --epic <DIR> [--timeout <SEC>] [--out <NAME>] [--agent <ID>] [--json] -- <CMD...>` (strict `shell=False` execution, path-contained under `<epic>/evidence/`). Captures `Git HEAD`, exact command, UTC timestamps, duration, `Status: PASS|FAIL|TIMEOUT`, real `Exit Code`, and bounded `STDOUT`/`STDERR` tails into `<epic>/evidence/verify-<ID>.log`, attaches the receipt to `card.evidence:`, logs it in `## History`, and returns the command's real exit code.
  - Added monotonic `skeptic.require_evidence_files: true` *(default `false`, lockable via Master Policy)* so Skeptic QA rejects prose-only summaries lacking a real fresh hashed local `evidence:` artifact (`[missing_evidence_files]`).
  - Skeptic QA now also inspects any attached `EOS Verification Receipt` `.log` file and rejects non-zero exit codes (`[failed_verification_receipt]`).
  - Added `tests/test_v1011_anti_fake_done.py` covering anti-laundering on edited and deleted evidence, auditable `--rehash-evidence` & `stale --backfill --rehash`, Master-locked `--skip-skeptic` refusal vs. audited repo-level skip, `skeptic.require_evidence_files` monotonicity, and passing/failing `epic.py verify` receipts.

## 1.0.10 — 2026-12-07

Ships **EOS v1.0.10** — adds explicit, model-proof **Git Worktree Discipline** to EOS's shipped agent rules and adds **`DOC-08`** in `epic.py doctor` to catch unmerged or dirty linked worktrees lying around:

### Added & Improved
- **Explicit 5-Step Git Worktree Discipline & Zero-Unmerged-Checkpoint Rules (`instructions/EOS_AGENT_RULES.md` §8.4, `instructions/AGENTS.example.md`):**
  - Clarifies **when** to use `git worktree` (concurrent chats, cross-IDE parallel sessions, overlapping file scopes) vs. **when to skip** (serial solo work, or IDE-managed isolated workspaces like Antigravity `/swarm` `workspace: "share"`/`"branch"`, which must never be nested inside another manual worktree).
  - Documents exact step-by-step commands and prevents the 6 common agent worktree mistakes: always create worktrees in a sibling directory *outside* the repo root on a brand-new unique branch (never inside the repo tree and never checking out `main` twice), run all edits/tests/commits strictly inside the worktree path (`git -C`), expect gitignored `.env`/`.venv`/`node_modules` not to be copied, never edit `_eos/` or run `epic.py checkpoint` inside worker worktrees, verify `git merge-base --is-ancestor <branch> main` before marking cards `done` (`--clear-worktree`), and audit `git worktree list` / `git branch --no-merged main` so zero dangling unmerged checkpoints sit abandoned on disk.
  - Keeps `worktree.enabled: false` and `validate.worktree_check: false` explicit while documenting standard `git worktree` + `--worktree`/`--branch` card metadata.
- **Unmerged / Dirty Linked Worktree Detection (`DOC-08` in `framework/eos_doctor.py`):**
  - `epic.py doctor` (and `scripts/install.py --upgrade`) now inspects `git worktree list --porcelain` and warns via **`DOC-08 (unmerged_worktrees)`** whenever any linked worktree has commits not merged into `HEAD` or uncommitted dirty files — surfacing exact branch name, unmerged commit count, and dirty file count with actionable merge/handoff guidance.
  - Added regression test `test_doctor_doc08_detects_unmerged_and_dirty_linked_worktrees_and_rules_document_workflow` in `tests/test_doctor_and_upgrade_hygiene.py`.

## 1.0.9 — 2026-12-07

Ships **EOS v1.0.9** — closes the card-evidence content-hash gap reported by the community, adds opt-in solo Skeptic QA on `done` with independent-agent enforcement, adds a zero-network external input snapshot helper, and tightens documentation accuracy:

### Fixed
- **Card Evidence Content-Hash Freshness in `stale --strict` (`framework/epic.py`, `framework/streams.py`):**
  - Previously, `_check_card_evidence()` only verified that each card `evidence:` path existed on disk — editing a file listed in `evidence:` after marking a card `done` still passed `stale --strict` (content hashing only ran on `_eos/audit/claims.yaml` section bindings).
  - EOS now computes deterministic SHA-256 content digests (`evidence_hashes:` front-matter mapping) for every local `evidence:` file or directory whenever a card transitions to `done` (`epic.py release`, `epic.py status`, or `epic.py new --status done`), clearing them if the card is reopened (`todo`/`in_progress`).
  - `epic.py stale --strict` (and the Dashboard Audit view) now recomputes SHA-256 digests and flags **both** missing files and post-completion content edits (`modified evidence file (hash mismatch)`).
  - **Safe legacy upgrade path & closed-epic evolution:** Pre-`v1.0.9` `done` cards with `evidence:` paths but no `evidence_hashes:` continue passing `stale --strict` with a warning (and an info-only `DOC-07` hint in Post-Upgrade Doctor / `install.py --upgrade`) pointing to `epic.py stale --backfill [--rehash] [--dry-run] [--epic <DIR>]`; pass `--require-hashes` with `--strict` to fail CI on unhashed legacy cards. On explicitly closed epics (`EPIC.md` `status: complete|superseded`), epic-local `evidence/` artifacts and snapshots remain hash-locked forever while shared living repo files outside the epic (e.g. `README.md`, `CHANGELOG.md`, `src/`) can evolve in future epics without falsely breaking CI.
  - Also fixed `_audit_single_done_card()` in `framework/eos_orchestrator.py` to resolve epic-relative `evidence:` paths via shared `parse_evidence_ref()` / `resolve_evidence_path()`.

### Added
- **Solo Opt-In Skeptic QA on `done` & Independent-Agent / Cross-Model Enforcement (`framework/eos_config.py`, `framework/eos_orchestrator.py`, `framework/epic.py`, `framework/eos_mcp.py`):**
  - Added top-level `skeptic:` (and `orchestrator.skeptic:`) configuration via `load_skeptic_config()` / `validate_skeptic_config()`:
    - `skeptic.enabled: true` — enables `epic.py orchestrator skeptic` in `solo` mode without turning on the full Master Orchestrator.
    - `skeptic.auto_on_done: true` *(default `false`)* — runs Skeptic QA automatically whenever any card is marked `done` (`epic.py release --status done` or `epic.py status done`) in **both** `solo` and `multi_user` modes, reopening defective cards (`SkepticQaError`, exit `1`) when `reopen_on_defect: true` (override one-off with `--skip-skeptic`).
    - `skeptic.require_different_agent: true` *(default `false`, monotonically lockable via Master Policy)* — records `completed_by:` on `done` cards and flags `self_audit_not_allowed` whenever the skeptic auditor (`--by` / `--skeptic-by`) matches the worker agent that worked or completed the card.
    - `skeptic.preferred_model` & optional card front-matter `reviewer_model:` — surfaces the intended second model for independent/cross-model audits in Skeptic QA output and `epic.py brief`.
  - Added `--solo` flag on `epic.py orchestrator skeptic` and `allow_solo` parameter on MCP `eos_skeptic_audit` for zero-config on-demand solo audits.
- **External Non-Repo Input Snapshot Helper (`epic.py snapshot`):**
  - Added `epic.py snapshot <NAME> --epic <DIR> (--from-file <PATH> | --stdin) [--source <URI>] [--format raw|json|text|md] [--card <ID>] [--json]`.
  - Atomically pins external inputs (API responses, database extracts, model outputs) into `<epic>/evidence/snapshots/` alongside `.snapshot.json` provenance metadata (`sha256`, `previous_sha256`, `changed`, `source`, `captured_at`) with zero network calls inside EOS. Attaching a snapshot to a card's `evidence:` means any later snapshot refresh immediately triggers `stale --strict` on dependent `done` cards.

### Documentation & Tests
- Updated `docs/FAQ.md` (Q5, Q16, Q22), `docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md`, `docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md`, `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md`, `docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md`, `README.md`, `QUICKSTART.md`, and `framework/EOS_ASSISTANT_KNOWLEDGE.md` to document exact evidence-hashing semantics, clearly distinguish read-only `reclaim --check-stalls` from mutating `reclaim --sweep` / `reclaim <ID>`, and specify exactly when Skeptic QA runs in solo vs. multi-user modes.
- Added `tests/test_evidence_hashing_and_skeptic_v109.py` covering edited/deleted/unchanged file and directory evidence, legacy card warnings + `--require-hashes` + `--backfill` / `--rehash`, solo Skeptic QA defaults + `--solo` + `auto_on_done` + `require_different_agent` + Master Policy monotonicity, and external `snapshot` invalidation.

## 1.0.8 — 2026-12-07

Ships **EOS v1.0.8** — upgrades the Dashboard into a **Present-First live control center** with timezone-accurate recency ordering, **Kanban `Recently Added` & Custom Streams CRUD**, clean card-pill truncation, and a **Zero-Occlusion Floating EOS Chat** button:

### Added & Improved
- **Present-First Auto-Follow Focus & ET/UTC Recency Fix (`framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Replaced string timestamp stripping with `parseRecencyEpochMs()` — accurately parsing explicit `Z` / `[+-]HH:MM` offsets, DST-aware `ET` / `EST` / `EDT` (`America/New_York`), and local `YYYY-MM-DD HH:MM[:SS]` timestamps with zero 5-hour ET-vs-UTC inversion on either Eastern Time laptops or UTC CI runners.
  - Added unified `pickPresentEpic()` (`opts.requireCards`) and `pickHighestNumberEpicId()` so actively claimed (`in_progress`) non-ledger epics always take priority, standing ledgers stay excluded unless ledger-only, Progress Map & DAG skip `0`-card epics mid-init while Epics & Specs shows brand-new `0`-card epics immediately, and switching repositories in Portfolio mode resets auto-follow via `resetRepoFocusState()`.
  - Enabled auto-follow by default across Overview Progress Map, Dependency DAG, and Epics & Specs (pausing when you pick a specific epic manually and snapping back on **`● Active Epic`** / **`Recent Epic`** click), added a secondary **`Latest #`** jump pill whenever the highest-numbered epic differs from the active/recent epic, and audited all 7 tabs for newest-first defaults with scroll reset on tab change.
- **Progress Map Present-First Ordering & `Jump to Now` (`framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Ordered **Subway Map** and **Completion Grid** in `All Epics` mode with active epics first, newest/highest non-ledger epics descending, and standing ledgers grouped at the bottom (tagging the top present lane with `data-pm-present="true"`).
  - Ordered **Gantt Timeline** with active and most recently updated bars at the top and `Unscheduled (no timestamps)` at the bottom, and added a 1-click **`Jump to Now`** toolbar button (`#pmJumpNowBtn`) that smoothly scrolls to the centered `Now` hairline (`data-gantt-now="true"`) or present lane with an accessible focus flash.
- **Kanban Virtual `Recently Added` Column & Card Pill Truncation (`framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Prepended a virtual **`Recently Added`** column (`virtual:recently_added`) in `By Stream` mode sorted strictly newest-first across all streams (supporting `Columns ▾` show/hide/reorder and `Show more`, while safely disabling priority drag inside the virtual lane with a clear tooltip).
  - Added `max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap` on `.k-card .pill` and `.inspector-dialog .pill` plus full-text `title` tooltips on IDs, epics, awaiting badges, CRM metadata, and tags so long metadata pills never cause horizontal card overflow.
- **Custom Kanban Streams CRUD, Built-In Hide-Only Guard & Safe Reassign/Delete (`framework/eos_config.py`, `framework/streams.py`, `framework/eos_site.py`, `framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Added `POST /api/stream/create` and `POST /api/stream/delete` (and Multi-Repo Portfolio `/api/repos/<id>/stream/...` routes) protected by `_check_host`, `_check_csrf`, `ctx.writable` (including `forced_readonly`), `_resolve_local_actor` in `multi_user` mode, strict `is_relative_to(repo_root)` / symlink-escape containment, and non-nested single-epic locking.
  - Creating a custom stream via **`+ New Stream`** scaffolds a valid epic under `specs/STREAMS/<slug>/EPIC_001_<TAG>/_eos/` (or gitignored `.eos-local/streams/<slug>/...` when marked **Private**), isolated from the default `epics` stream, so **`+ Quick Add`** works immediately on the new stream.
  - Built-in streams (`BUILTIN_STREAM_IDS`, non-`custom` streams) and `virtual:recently_added` stay strictly protected as **Hide-only** (no Delete button in the UI; backend returns `HTTP 403 builtin_stream_protected`).
  - Deleting a non-empty custom stream requires explicit `confirm: true` and an explicit choice between **Reassign all cards** (moving cards into an eligible epic-backed target stream with automatic ID-collision renumbering, `depends_on` rewrite, History audit bullet, and `HTTP 409` protection if any card is actively claimed/`in_progress`) or **Remove from Dashboard only** (`archive_config_only`, preserving all files on disk). Empty custom streams preserve directories if user-created files exist.
- **Zero-Occlusion Floating EOS Chat Button (`framework/site_assets/index.html`, `framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Added a bottom-right floating **`EOS Chat`** button (`#chatFabBtn`, collapsing to icon-only on narrow `<720px` viewports) paired with `84px` bottom padding / `96px` scroll-padding on `.main`, `.kanban-col-body`, and `.epic-sidebar`, `bottom: 80px` toast clearance, pure CSS `body:has(...)` auto-hide whenever the chat drawer, any `<dialog>`, `Columns ▾`, or `Export ▾` is open, and persistent hide/show state (`eos_chat_fab_hidden`) via hover `×` or Dashboard **Settings**.

### Tests & Verification
- Added backend CRUD/security test suite (`tests/test_stream_crud_v108.py`) covering CSRF, Host, read-only, `multi_user` actor, traversal/slug validation, built-in protection (`403`), shared/private creation + `+ Quick Add`, stream isolation, empty-stream delete, non-empty reassign + collision renumbering + `409` active-card guard, and `archive_config_only`.
- Expanded frontend Node/VM regression tests (`tests/test_portfolio_and_ui_v10.py`) covering ET/UTC `parseRecencyEpochMs` under both local TZ and `TZ=UTC`, `pickPresentEpic`, `pickHighestNumberEpicId`, `resetRepoFocusState`, Subway/Grid/Gantt Present-First ordering & `Jump to Now`, `Recently Added` virtual column & `.k-card .pill` truncation, stream manager helpers/gating/modals, and Floating Chat FAB markup, non-occlusion CSS, & `eos_chat_fab_hidden` persistence.

## 1.0.7 — 2026-12-07

Ships **EOS v1.0.7** — introduces an **Agent-First 1-Line Quick Start** (`instructions/GET_STARTED_PROMPT.md`), a **100% Reversible Dry Run** playbook (`instructions/DRY_RUN_PROMPT.md`), a dedicated 7-category **CLI Cheat Sheet**, and a **Tool-Agnostic `/swarm` Handling Rule** so prompts work seamlessly across Antigravity, Claude Code, Codex, Cursor, Windsurf, and Gemini CLI:

### Added & Improved
- **Agent-First 1-Line Onboarding & Zero-Risk Reversible Dry Run (`instructions/DRY_RUN_PROMPT.md`, `instructions/GET_STARTED_PROMPT.md`, `README.md`, `QUICKSTART.md`):**
  - Added **`instructions/DRY_RUN_PROMPT.md`**: a 1-line prompt that clones the user's repo into an isolated sibling folder (`../<repo>-eos-trial`), wires the full working `eos/` runtime and repo-local agent rules inside that trial copy (never touching the original repo, `main` branch, remotes, or global IDE files), launches the live Dashboard on the user's real codebase, and offers clean 1-step **Promote** or **Discard** instructions.
  - Added **`instructions/GET_STARTED_PROMPT.md`**: a 1-line prompt featured as **Option A (Recommended)** at the top of `README.md` and `QUICKSTART.md`. Any coding agent reads EOS's docs, inspects the repo, runs `check-rules` / `doctor` to surface rule conflicts and setup issues with recommendations, asks for explicit approval, wraps appended rules in reversible `<!-- eos:start --> ... <!-- eos:end -->` markers, installs/configures/verifies cleanly, reminds the user to start/restart the Dashboard server in a fenced code block, and closes with an interactive 5-option next-steps menu.
  - Clarified manual setup (**Option B**): all installs copy the full EOS runtime (`plain` install for existing repos vs. `--with-starter` 4-card onboarding example vs. repeatable `--with-module <name>` vs. `scripts/install_global.py` for `~/.eos/bin/eos`), and synced the missing `.eos-board/` and `.eos-local/` entries into `instructions/ADOPT_EXISTING_REPO_PROMPT.md`.
- **Human-First Day-1 Workflow & Extensive CLI Cheat Sheet (`README.md`, `QUICKSTART.md`):**
  - Rewrote Section 3 ("Core Day-1 Workflow") around what humans actually do (install, adopt/plan with your agent, open the Dashboard, start your agent/subagents) and moved low-level commands into a comprehensive 7-category **CLI Cheat Sheet** validated end-to-end against live `epic.py` `argparse` in `tests/test_readme_and_quickstart.py`.
- **Tool-Agnostic `/swarm` Handling Rule (`instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `docs/`):**
  - Added an explicit rule to `instructions/EOS_AGENT_RULES.md` (and `AGENTS.example.md`) instructing non-Antigravity tools without a native `/swarm` slash command (Claude Code, Codex, Grok Build / Cursor, Windsurf, Cline, Gemini CLI) to treat `/swarm` prompts as a plain-English coordinator directive — delegating independent work to subagents if supported or running sequentially if not — without installing a conflicting `/swarm` skill that could shadow Antigravity's built-in command.
  - Swept unqualified `/swarm` wording across `README.md`, `QUICKSTART.md`, `instructions/AGENTS.example.md`, `docs/handbooks/README.md`, and `docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md`.

## 1.0.6 — 2026-12-06

Ships **EOS v1.0.6** — makes Dashboard auto-scoping and quick-jump buttons track the **most recently worked-on or finished epic** (`Recent Epic`), adds live status filter pills to the **Epics & Specs** sidebar, and adds persistent **Kanban column reordering & show/hide customization**:

### Fixed & Improved
- **True `Recent Epic` Selection Across All 4 Dashboard Views (`framework/site_assets/app.js`):**
  - Replaced the `open > 0` bias in `pickRecentEpicId()` (aliased by `pickLatestEpicId()`) with normalized recency ordering: actively claimed (`in_progress`) non-ledger epics first, followed by the most recently worked-on or finished non-ledger epic (`_normRecencyTs()` normalizing `YYYY-MM-DD HH:MM` and ISO `T` timestamps across `updated_at`, `last_checkpoint`, `completed_at`, and `claimed_at`), tie-breaking by `epic_num` descending.
  - Prevents older untouched backlog epics with leftover `todo` cards (e.g., an unstarted marketing or advisory backlog epic) from hijacking the default view ahead of an epic that was just finished out of numeric sequence, while keeping every epic dropdown sorted highest-epic-number first.
  - Relabeled the 1-click quick-jump buttons to **`Recent Epic`** (and **`Recent`** in the compact Epics sidebar) across **Overview → Live Progress Map** (`#pmQuickLatest`), **Kanban** (`#kQuickLatest`), **Epics & Specs** (`#epicQuickLatest`), and **Graphs → Dependency DAG** (`#dagQuickLatest`).
- **Epics & Specs Sidebar Status Filter Pills (`framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Added live status filter chips (**`All`**, **`Open`** [`active`/`attention`/`todo`], conditional **`Attention`** when blocked/stale epics exist, **`Complete`**, and **`Deferred`**) with dynamic counts inside `.epic-sidebar-controls`, wired into both live sidebar browsing and **Export ▾ → Tab JSON/Markdown**, plus tighter `.epic-sidebar-head` spacing so the `Recent` button and sort selector never crowd on narrow viewports.
- **Persistent Kanban Column Reordering & Show/Hide (`framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Added a **`Columns ▾`** popover (`#kColumnsBtn` / `#kColumnsMenu`) in the Kanban toolbar with show/hide checkboxes, `↑`/`↓` reorder buttons, **`Show All`**, and **`Reset Default`**, plus subtle hover-revealed `←`/`→`/`✕` column-header controls, header drag-to-reorder (isolated from card drag-to-prioritize), and a 1-click **Hidden columns** restore strip whenever any column is hidden.
  - Preferences persist cleanly in `localStorage` scoped per repository and Kanban mode (`By Stream` vs. `By Status`), with newly discovered streams/statuses appended automatically without dropping user customizations.
- **Plain-English EOS Assistant Header, Quieter Context Bar & Complete Tooltips (`framework/site_assets/index.html`, `framework/site_assets/app.js`):**
  - Renamed internal storage jargon in the EOS Assistant drawer header (**`Phases` → `History`**, **`+ Phase` → `New Chat`**), added clear plain-English tooltips to **`History`**, **`New Chat`**, **`Model`**, **`Close`**, and sibling topbar controls (`Portfolio`, `+ Quick Add`, `Export`, `EOS Chat`, `Settings`, `Refresh`), and hid the technical phase/token strip until multiple archived chats exist, an archive is open, or context approaches automatic rollover (`>= 70%`).
  - Expanded Node & HTML regression coverage in `tests/test_portfolio_and_ui_v10.py` for `pickRecentEpicId()`, `_normRecencyTs()`, `epicMatchesStatusFilter()`, `applyKanbanColumnPrefs()`, `moveKanbanColumnInOrder()`, `reorderKanbanColumns()`, and EOS Assistant plain-English labels/tooltips.

## 1.0.5 — 2026-12-06

Ships **EOS v1.0.5** — removes a false-positive `Untrusted · Forced Read-Only` banner in Multi-Repo Portfolio mode under `~/.eos/bin/eos` and adds smart `Latest Epic` selection plus 1-click **`Latest Epic`** jump buttons across all four epic-scoped Dashboard views:

### Fixed & Improved
- **Multi-Repo Portfolio Mode Under `~/.eos/bin/eos` (`framework/eos_site.py`):**
  - `_evaluate_repo_trust()` previously forced every repo in `--repos` Portfolio mode into `Untrusted · Forced Read-Only` whenever launched via `~/.eos/bin/eos` (`EOS_TRUSTED_RUNTIME=1`) unless `.eos-local/trust.json` already carried a cached `repo_verified_ok: true` stamp — even after live startup `verify_repo_security()` passed with `0` critical findings.
  - Scoped the cached `repo_verified_ok` pre-stamp requirement to `multi_user` / joined external repos (`is_mu` or `joined_multi_user`), so clean solo repos work seamlessly in Portfolio mode under `~/.eos/bin/eos` while still failing closed on any security trap, tampered/unverified vendored `EOS_MANIFEST.json`, explicit `untrusted` policy, or unverified multi-user repo.
  - Added regression test `test_portfolio_trusted_runtime_allows_clean_solo_repos_and_blocks_unverified_multi_user` in `tests/test_portfolio_and_ui_v10.py`.
- **Unified `Latest Epic` Auto-Selection & 1-Click Jump Buttons Across All Dashboard Views (`framework/site_assets/app.js`, `framework/site_assets/styles.css`):**
  - Added `isStandingLedgerEpic()` and `pickLatestEpicId()` so standing ledger epics (`CRM`, `WCH`, `IDE`, `NOT`, `PAP` — which keep permanent `todo` items open) no longer hijack auto-scoped defaults ahead of active or highest-numbered engineering epics (falling back to ledger epics only when a repository has exclusively ledger epics).
  - Sorted the Progress Map epic picker (`#pmEpicSel`) newest-first to match Kanban, Epics & Specs, and Dependency DAG, and added 1-click **`Latest Epic`** / **`Latest`** buttons with Light/Dark active styling (`.btn[aria-pressed="true"]`) across **Overview → Live Progress Map** (`#pmQuickLatest`), **Kanban** (`#kQuickLatest`), **Epics & Specs** (`#epicQuickLatest`), and **Graphs → Dependency DAG** (`#dagQuickLatest`).
  - Added Node-backed regression test `test_dashboard_latest_epic_picker_skips_standing_ledgers_and_buttons_present` in `tests/test_portfolio_and_ui_v10.py`.

## 1.0.4 — 2026-12-06

Ships **EOS v1.0.4** — complete readability & navigation overhaul across all 29 EOS docs, a copy-pasteable GitHub Actions CI template for consuming repos, and mechanical detection of forgotten/stale open cards (`DOC-06`):

### Added & Improved
- **Full Documentation Readability, TOC & CLI Verification Pass (`docs/`, `docs/handbooks/`, `QUICKSTART.md`, `SECURITY.md`, `modules/README.md`):**
  - Overhauled all 29 EOS reference guides and operational handbooks to follow `docs/DOCS_STYLE_GUIDE.md` — adding clickable Tables of Contents, plain-English progressive disclosure for newcomers alongside complete option/flag reference tables for power users, short scannable paragraphs, and copy-ready fenced code blocks.
  - Verified `1,091` local links, `548` internal/cross-file anchors, and `452` fenced `epic.py` / `~/.eos/bin/eos` CLI commands against live `argparse` (catching and fixing 9 flag-ordering / stale-count / universality defects across 10 docs).
- **Consumer GitHub Actions CI Workflow Template (`examples/ci/eos-validate.yml`, `examples/ci/README.md`):**
  - Added a drop-in GitHub Actions workflow template for consuming repos running `epic.py validate --strict`, `epic.py stale --strict`, and `epic.py check-rules --strict` with full Git history (`fetch-depth: 0`) on pull requests and pushes to `main`.
- **Forgotten / Stale Open Card Detection (`DOC-06` in `framework/eos_doctor.py` & Close-What-You-Ship Rule):**
  - `epic.py doctor` now scans all repo epics for earlier-stage `todo` cards left open behind completed later stages and `awaiting:` cards untouched for `>=7` days, surfacing them as `DOC-06` (`forgotten_cards`) with exact card IDs and remediation commands.
  - Added the **Close What You Ship (Zero Forgotten Gate or Out-of-Band Cards)** rule to `instructions/EOS_AGENT_RULES.md` and wired `epic.py doctor --no-global --strict` into `AGENTS.md`'s Release Process Checklist.

## 1.0.3 — 2026-12-06

Ships **EOS v1.0.3** — cross-repo `sys.executable` Doctor accuracy on Conda/venv repos and clearer Dashboard supply-chain skew guidance:

### Fixed & Improved
- **Target-Repo & Conda/Venv-Safe Post-Upgrade Doctor (`scripts/install.py`, `framework/eos_doctor.py`, `framework/epic.py`):**
  - `scripts/install.py --upgrade` and cross-repo `eos_doctor.run_doctor(..., check_epics=True)` now invoke the target repository's own upgraded `<destination>/eos/epic.py doctor` via `sys.executable` (preserving Conda/venv Python and validating against the target repo's own `eos/eos_repo_config.yaml` rather than EOS's source config), eliminating false `DOC-05` failures during upgrades.
  - Added optional `--from-version` flag to `epic.py doctor` and clear informational fallback when a target Python lacks `PyYAML`.
- **Actionable Manifest-Skew Guidance in Dashboard (`framework/site_assets/app.js`):**
  - Added a clear **Common benign cause** hint beneath `OFFICIAL_MANIFEST.json` digest-mismatch alerts in both the Overview banner and the **Inspect Trust & Sandbox** modal — explaining that an out-of-sync upgrade between a repo's `eos/` and `~/.eos/trusted/` can trigger the mismatch and showing the exact refresh commands for your own trusted repo, while keeping strict fail-closed protection and untrusted-repo verification guidance intact.
- **Immutable Releases Guardrail (`AGENTS.md`):**
  - Documented the immutable-release rule in the Release Process Checklist so post-release `framework/` fixes always cut a new patch version rather than re-tagging an existing version.

## 1.0.2 — 2026-12-06

Ships **EOS v1.0.2** — **Post-Upgrade Doctor**, universal per-machine upgrade hygiene checks, clean legacy pre-manifest migrations, and real-world scanner refinements:

### Added
- **Post-Upgrade Doctor & Universal Per-Machine Upgrade Notice (`framework/eos_doctor.py`, `epic.py doctor`):**
  - Automatically runs read-only diagnostics at the end of `scripts/install.py --upgrade` (printing the `from_version -> to_version` jump, a reminder to restart any running `epic.py site serve` browser server, and an optional recurring health-check automation tip) and as a standalone command: `epic.py doctor [--fix-gitignore] [--clean-junk] [--ack] [--no-global] [--no-epics] [--strict] [--json]`.
  - Audits `.gitignore` drift (with opt-in append-only `--fix-gitignore`), stale EOS version callouts & `RL-08` bloat in repo and global IDE rules, stale `~/.eos/trusted/` runtime, OS metadata junk / leftover files inside `eos/` (with opt-in `--clean-junk` for verified OS metadata files only), and legacy epic `validate --strict` compatibility.
  - Adds a gitignored per-machine watermark (`.eos-local/last_seen_eos_version.json`, `0600`) so any user or agent pulling an EOS upgrade via `git pull` or another terminal automatically sees a concise 2-line `⬆️ EOS POST-UPGRADE CHECK` banner (CLI stderr, MCP `eos_overview`, and Dashboard Overview) if actionable drift exists — and clean repos silently auto-advance with zero noise.
- **Clean Pre-Manifest Legacy Upgrade Migration (`scripts/install.py --migrate-legacy`):**
  - Distinguishes clean multi-version pre-manifest EOS installs (`eos/epic.py` + `eos/eos_repo_config.yaml` without `EOS_MANIFEST.json`, zero uncommitted edits) from custom local fork edits, and adds `--migrate-legacy` (still blocking uncommitted edits, active `in_progress` work cards, and tampered manifests) plus `--fix-gitignore`.

### Security & Scanner Fixes
- **OS Junk Separation (`framework/eos_trust.py`):** Classifies benign OS metadata files (`.DS_Store`, `Thumbs.db`, `desktop.ini`, `._*`) into informational `os_junk_files` instead of raising ambiguous supply-chain `Un-manifested file` warnings in `verify-repo --strict`, while flagging them cleanly in `epic.py doctor`.
- **Eliminated `.env` False-Positive `CRITICAL` on `AGENTS.md` (`framework/eos_security.py`):** Excludes safe template filenames (`.env.example`, `.env.sample`, `.env.template`, `.env.dist`, `.env.schema`) and requires shell read/exfiltration/command context (`cat`, `grep`, `source`, `curl`, `base64`, `< .env`, `open(".env")`, etc.) before flagging `CRITICAL` on instruction files, while keeping `.env` protected in `DEFAULT_PROTECTED_PATHS`.
- **Sandbox-Resilient Global Rules & Gitignore-Aware `RL-09` (`framework/eos_rules_lint.py`):** Catches `PermissionError` / `OSError` per global rule folder (`skipped_global_paths` + info note) instead of crashing `check-rules --include-global`, and skips gitignored paths (`git check-ignore --stdin`) plus backup directories (`backups/`, `backup/`, `.backups/`) when checking `RL-09` cross-epic duplicate spec filenames.
- **Legacy `S8..S99+` Stage Compatibility (`framework/epic.py`):** Aligns stage validation with `CARD_ID_RE` (`S[1-9][0-9]*`) so closed historical epics with `S8+` stages pass `validate --strict` with zero errors (emitting a non-blocking warning only on open `S8+` cards).

## 1.0.1 — 2026-12-06

Ships **EOS v1.0.1** — community-requested **Per-Card Budgets**, orphan-lock recovery FAQ clarity, and README polish:

### Added
- **Per-Card Budgets (`budget:` front matter + monotonic `max_*_per_card` ceilings):**
  - Adds optional card YAML front-matter `budget: { max_tokens, max_cost_usd, max_wall_minutes, on_exceed: pause_and_escalate|warn|block }` validated by `eos_device.validate_card_budget()` in `validate_card_schema()`.
  - Adds optional local/repo per-card ceilings (`max_tokens_per_card`, `max_cost_usd_per_card`, `max_wall_minutes_per_card`) in `.eos-local/device_profile.json` (and Dashboard Governance modal) and optional `quotas:` in `eos_repo_config.yaml`, resolved with strict **monotonic zero-trust monotonicity** (`resolve_effective_card_budget()`): a card or repo config can tighten a limit, never exceed a joiner's local ceiling, and `on_exceed: warn` on a peer card can never downgrade a breached local ceiling.
  - Adds `summarize_card_usage()`, `evaluate_card_budget()`, `check_card_budget()`, and `CardBudgetExceededError(QuotaExceededError)` in `framework/eos_device.py` — emitting `>= 80%` warnings and failing closed at `>= 100%` (with automatic deduplicated Owner Inbox escalation under `pause_and_escalate`, human-only `--override-quota` in local CLI, and never bypassable over MCP).
  - Wires enforcement into `epic.py claim`, `epic.py usage record [--card <ID>] [--epic <DIR>]`, `epic.py usage show --card <ID>`, MCP `eos_claim` / `eos_usage_record` / `eos_usage_show`, and Master Orchestrator `orchestrator_tick()` (`signals.budget_alerts` + Tier-3 `spend_quota_breach` escalations).
  - Surfaces a color-coded **Card Budget** progress bar (`green <80%`, `amber 80–99%`, `red >=100%`) in the Dashboard Card Inspector (zero extra pills on Kanban cards) and per-card ceiling inputs in the Identity & Team Governance modal.

### Documentation & Fixes
- Expanded `docs/FAQ.md` Q5 with explicit guidance on agents that forget to call `release` (fail-closed `epic.py release` / MCP `eos_release`, done-checklist discipline, 4-signal `reclaim`, and `StaleClaimEpochError`) and Q10 with Per-Card Budgets (`budget:`).
- Fixed two minor `README.md` typos (`944 edges` -> `947 edges` matching live Demo Project screenshot; `top-$k$` -> `top-k` for plain GitHub Markdown rendering).

## 1.0.0 — 2026-12-06

Ships **EOS v1.0.0** across seven coordinated release epics (`EPIC_008_BPL`, `EPIC_009_MOD`, `EPIC_010_LEN`, `EPIC_011_COM`, `EPIC_014_ORC`, `EPIC_012_UIV`, and `EPIC_013_V10`) — delivering Composable Modules, Pure-YAML Blueprints, Large-Scale Lean 4 Proof Swarms, AutoResearch Eval Ratchets, Community Swarm Portal, Metaswarm Master Orchestrator, Dashboard IA Overhaul with 3-Mode Live Progress Map & Multi-Repo Portfolio, and expanded Lean 4 / TLA+ / AST Formal Verification:

### Added
- **Composable Module Core, Pure-YAML Card Templates, Loop Blueprints & UI Highlight Decks (`EPIC_008_BPL`):**
  - Introduces the unified `KNOWN_MODULES = ("theory", "lean", "experiments", "releases", "ops")` registry (`eos_config.py`, `streams.py`, `epic.py`, `scripts/install.py`), `(resolved_dir, name)` hook caching for multi-repo isolation, `EOS_TRUSTED_RUNTIME=1` read-only `0444` module SHA-256 verification, typed `CARD_SCHEMA` validation, dynamic `EXTRA_STAGES`/`EXTRA_LEDGER_STAGES`, dynamic `register_cli`, and `snapshot["modules"][name]` projection.
  - Ships 10 built-in pure-YAML card templates (`epic.py template list`, `epic.py new <ID> --template <name> [--var k=v]`: `crucible`, `formal-verify`, `cold-eye-align`, `cross-seam-hunt`, `human-gate`, `visual-qa`, `ui-showcase-deck`, `autoresearch-run`, `lean-sorry-fill`, `lean-audit`) and 5 atomic multi-card loop blueprints (`epic.py blueprint list|show|apply [--dry-run]`: `hardened-epic`, `nested-program`, `autoresearch`, `lean-proof-campaign`, `research-discovery`).
  - Adds opt-in zero-CDN UI Highlight Decks (`framework/eos_showcase.py`, `epic.py showcase build`) with keyboard nav, click-to-zoom lightbox, filmstrip thumbnails, and Light/Dark parity.
- **Composable Optional Domain Modules (`EPIC_009_MOD`, `EPIC_010_LEN`):**
  - `modules/experiments/` (`--with-module experiments`, `EXP-*`): Generalized mechanical-oracle Karpathy AutoResearch ratchet (`epic.py exp evaluate | compare | leaderboard`) with `greedy` and top-$k$ `beam_keep`, append-only `_eos/experiments/ledger.jsonl`, locked `eval_script_sha256` verification, multi-user zero-trust claim gates, and safe non-destructive discard restoration.
  - `modules/lean/` (`--with-module lean`, `LN-*`): Large-scale Lean 4 proof swarms (`epic.py lean sync | audit | status | prune`), comment/raw-string/char-literal-safe lexical import & declaration DAG, 2-stage `lean-sorry-fill` → `lean-audit` card generation, frozen `*Defs.lean`/`*Stmt.lean`/`lean.locked_paths` human `D-*` locks, guillemet/csimp/cheat/vacuity/unused-premise & `#print axioms` auditor, non-destructive dead-branch pruner, and `_scan_lean_traps()` Lakefile RCE scanner in `eos_trust.py`.
  - `modules/releases/` (`--with-module releases`, `REL-*` / `INC-*`): Release engineering (`epic.py rel draft | gate-check | postmortem`), auto-changelog from `done` cards, strict pre-release gates, and blameless postmortems.
  - `modules/ops/` (`--with-module ops`, `CRM-*`): Structured CRM outreach cadence (`epic.py ops due | touch | pii-scan`), read-tier MCP `eos_ops_due` (private-excluding & PII-redacted in `readonly`), and hard PII/secret commit guard on tracked `CRM-*` cards.
- **Community Swarm Portal & Embeddable Zero-CDN Widgets (`EPIC_011_COM`):**
  - Adds opt-in zero-HTTP contributor applications (`community.applications_enabled: true`: `epic.py team apply | applications | accept-application | decline-application | leave`) with `<untrusted_application>` fencing, anti-DoS bounds, SSH `eos-apply` proof-of-possession + `ssh_key_fingerprint` invite binding, and non-leader self-service `team leave`.
  - Adds allowlist-only public status export (`epic.py site export-public --out <dir> [--with-embed]`) emitting zero-PII `public-status.json`, zero-CDN Shadow-DOM `eos-widget.js` (`<eos-progress-map>`, zero `innerHTML`), and CSP-hardened iframe-ready `embed.html`.
- **Metaswarm Master Orchestrator & Chief of Staff Expansion (`EPIC_014_ORC`):**
  - Adds tool-agnostic outer-loop control plane (`framework/eos_orchestrator.py`, `epic.py orchestrator status | policy | tick | adjudicate | skeptic`) — zero-overhead `enabled: false` default in `solo` mode, conservative `enabled: true` in `multi_user` mode — with monotonic `Master (~/.eos/master_policy.yaml) -> Parent -> Project` policy ceilings, recursive escalation trees (`max_escalation_depth`, cycle detection, Root Human bypass), deterministic worktree conflict adjudication, and Skeptic QA audits.
  - Expands `framework/eos_mcp.py` to `readonly` (`13` tools), `cos` (`26` tools), `full` (`28` tools), `4` resources, and `4` prompts (`cos_daily_briefing`, `cos_triage_queue`, `cos_metaswarm_watchdog`, `cos_adjudicate_conflict`), pairing cleanly with OpenClaw mobile/chat relays and email digests.
- **Dashboard IA Overhaul, 3-Mode Live Progress Map, Multi-Repo Portfolio & Desktop Alerts (`EPIC_012_UIV`):**
  - Streamlines `<nav class="tabs">` to **6 Core Tabs** (`Overview`, `Kanban`, `Epics & Specs`, `Graphs`, `Audit & Rules`, `Chronology`) + conditional `Board & Swarms` + unclipped **`Modules ▾`** dropdown (0 DOM nodes when empty) + per-tab `Collapse All / Expand All`.
  - Adds collapsible **3-Mode Live Visual Progress Map** (`Subway Map | Completion Grid | Gantt Timeline` × `Color by Status | Color by Agent / User`) + 1-click **`Embed`** dialog + Overview Sentinel alert pill.
  - Adds **Multi-Repo Portfolio** switcher & drawer (`epic.py site serve --repos ... --writable-repos ...`, frozen `MappingProxyType` registry, per-repo HMAC-SHA256 CSRF tokens, startup `verify_repo_security()` `untrusted_forced_readonly` lock).
  - Adds **Sentinels**, collapsible **Master Orchestrator**, **Rule Health (`check-rules`)** card, **`FYI · No Action Needed` vs. `Decision / Reply Needed`** inbox triage with 1-click `Mark Read` / `Mark All Read`, opt-in **`🔔 Alerts`** browser desktop notifications, leader-only **Community Applications Queue**, **`+ From Template` / Blueprint** picker, Cost/Time telemetry rollups, and `BUG-01` nested-subproject stream auto-discovery pruning.
- **v1.0.0 Formal Verification, Docs, Runbooks & Repo Hygiene (`EPIC_013_V10`):**
  - Expands Lean 4 formal proofs to **9 modules, 74 public machine-checked `decide` theorems (`0 sorry`, `0 axiom`, zero Mathlib, `lake build` 22 jobs, `export_eos_tables_to_lean.py --check` 0 drift)** adding `CommunityMembershipMatrix.lean` (`7` theorems, `288` states), `PublicExportFilterMatrix.lean` (`8` theorems, `216` states), `PortfolioHttpGateMatrix.lean` (`5` theorems, `144` states), `LeanProofAuditMatrix.lean` (`5` theorems, `48` states), and `OrchestratorAuthorityMatrix.lean` (`10` public theorems + `9` private bridge lemmas, `1,296` gate states).
  - Expands TLA+ / TLC to **4 concurrency models / 8 configs (4 Fixed PASS, 4 Buggy FAIL)** adding `EOSCommunityApplicationFlow.tla` (`401` states PASS / Buggy `RevokedNeverReplaysInvite` `200` states) and `EOSPortfolioCsrfIsolation.tla` (`270` states PASS / Buggy `NoCrossRepoCsrfMutation` `39` states).
  - Extends `scripts/check_eos_invariants.py` with `modules/` stdlib+PyYAML purity, zero `framework/ -> modules/` or cross-module imports, `spec_from_file_location` allowlist, mandatory `_check_host` / `_check_csrf` / `writable` AST gate on every `eos_site.py` `POST` route, zero `innerHTML`/CDN in `eos-widget.js` & `embed.html`, and `ops` PII/secret tracked-file gate.
  - Completes full-read audit across all core docs and 20 operational handbooks with 7 copy-ready Quick-Start Runbooks, adds pre-dispatch `epic.py claim`, Tool-Agnostic Ready-to-Paste Launch Prompts, and Proactive IDE-Agnostic Automation Recommendations + Read-Only Executive Chain Watcher rules in `instructions/EOS_AGENT_RULES.md` and `instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`, and refreshes `.github/PULL_REQUEST_TEMPLATE.md`.

### Security Hardening & Fixes
- Enforces fail-closed `403` multi-user actor matching (`_resolve_local_actor`), `405` read-only chat/settings guards, `403` global-settings blocking in joined/untrusted repos, strict loopback `Origin` hostname+port & `Sec-Fetch-Site` validation, `/api/doc` sensitive-path/symlink blocking, inline `</script>`/`</style>` breakout prevention, and OpenSSH wire-format key validation in `eos_site.py` and `eos_board.py`.

## 0.9.0 — 2026-12-05

Ships **EOS v0.9.0** (`EPIC_007_MCP` — Native Zero-Dependency Local MCP Server for Chief of Staff & Agentic Orchestrators):

### Added
- **Zero-Dependency Local MCP Server (`framework/eos_mcp.py`, `epic.py mcp serve | config`):**
  - Implements a pure Python 3.10+ stdlib + `PyYAML` Model Context Protocol (MCP) JSON-RPC 2.0 `stdio` server (`eos mcp serve [--repo <path>] [--profile readonly|cos|full] [--agent <name>]`) accepting both line-delimited JSON-RPC (`2025-03-26` / `2024-11-05`) and `Content-Length` framing while keeping `stdout` strictly JSON-RPC (`stderr` only for logs).
  - Adds `eos mcp config [--repo <path>] [--profile readonly|cos|full] [--client claude|antigravity|cursor|generic] [--agent <name>]` to emit ready-to-paste user client configuration pointing at the out-of-repo `~/.eos/bin/eos` launcher (never writing repo-local `.mcp.json`).
  - Exposes 21 strict typed-schema tools (`additionalProperties: false`, explicit `required` & `enum` bounds) across three least-privilege profiles (`readonly`, `cos` default, `full`), 4 read-only MCP resources (`eos://overview`, `eos://board`, `eos://trust`, `eos://usage`), and 2 Chief of Staff MCP prompts (`cos_daily_briefing`, `cos_triage_queue`).
- **Least-Privilege Profile Matrix & Formal Lean 4 Proof (`evaluate_mcp_tool_gate`, `formal/lean/EOSFormal/McpProfileMatrix.lean`):**
  - Enforces `evaluate_mcp_tool_gate(profile, tool_tier)` on every `tools/call` and exports the exhaustive decision matrix into zero-`sorry`, zero-`axiom` Lean 4 (`McpProfileMatrix.lean`) checked by `scripts/export_eos_tables_to_lean.py --check`.
  - Strictly excludes human-only security escapes (`trust approve --allow-protected-paths/--allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`) from both `tools/list` and `tools/call` (`deny_human_only`), preserves `<untrusted_peer_content>` fencing and `peer_cannot_authorize_execution: true` on peer messages/cards, and keeps `SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, and `QueuePrecedenceError` 100% enforced on `eos_claim`.

## 0.8.0 — 2026-12-05

Ships **EOS v0.8.0** (`EPIC_006_TRB` — Out-of-Repo Trusted Base, Supply-Chain Integrity, Hardened Invites, Joiner Container Sandbox & Anti-Freeloading Quotas):

### Added
- **Out-of-Repo Global Trusted CLI (`scripts/install_global.py`, `~/.eos/bin/eos`, `instructions/EOS_GLOBAL_SAFETY_RULE.md`):**
  - Installs a read-only (`0444`) verified runtime at `~/.eos/trusted/`, writes `~/.eos/trusted/OFFICIAL_MANIFEST.json`, and creates `~/.eos/bin/eos` (`0755`), which executes exclusively from `~/.eos/trusted/epic.py` without adding target repositories to `sys.path` or importing untrusted `<repo>/eos/*.py`.
  - Optionally installs `instructions/EOS_GLOBAL_SAFETY_RULE.md` (`eos-global-safety.md`) into the user's global agent rules directory so non-overridable safety ceilings load before repository-local rules.
- **Repository Supply-Chain & IDE/Git/MCP/Instruction Trap Scanner (`framework/eos_trust.py`, `epic.py verify-repo`):**
  - Validates `<repo>/eos/EOS_MANIFEST.json` SHA-256 digests, checks for unexpected executable files or symlinks under `eos/`, cross-verifies against `~/.eos/trusted/OFFICIAL_MANIFEST.json`, and supports optional `ssh-keygen -Y verify` over `EOS_MANIFEST.json.sig` + `OFFICIAL_SIGNERS`.
  - Scans `.git/config`, `.gitmodules`, `.gitattributes`, `.vscode/tasks.json`, `.devcontainer/devcontainer.json` (catching host `initializeCommand`, `privileged: true`, `docker.sock`, and `$HOME`/`~/.ssh` mounts), `.mcp.json` / `.cursor/mcp.json` / `.vscode/mcp.json`, and repository agent instructions (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.github/copilot-instructions.md`) for rule-override directives and invisible Unicode tag characters (`U+E0000..U+E007F`), failing closed with `TamperedRepoError` (exit `3` on critical findings or `--strict` warnings).
- **Mandatory-by-Default Joiner Container Sandbox, Kernel Thread/RAM Throttling & Cloud Nodes (`framework/eos_sandbox.py`, `examples/zero-trust-sandbox/`, `epic.py sandbox`):**
  - Preserves zero friction for `solo` mode and `team.leader`, while enforcing `SandboxRequiredError` for non-leader collaborators in `joined_multi_user` repositories unless a human explicitly opts out via `eos trust allow-unsandboxed --ack-host-risk` (reversible with `eos trust require-sandbox`; inspect via `eos trust status`).
  - Adds `eos sandbox status | init-devcontainer | shell | run` generating hardened `docker run` invocations and gitignored `.eos-local/devcontainer/` configs (`--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit=256`, `--network=none`, `--tmpfs /tmp:rw,noexec,nosuid,size=512m`, zero host `$HOME`/`~/.ssh`/`docker.sock` mounts, and kernel CFS `--cpus` + `--memory` caps derived from `.eos-local/device_profile.json` alongside `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `RAYON_NUM_THREADS`, and `GOMAXPROCS` throttling so hardcoded `Pool(N)` cannot crash host machines; `--local-nice` applies `nice -n 10` for opted-out local runs).
  - Detects OCI containers via root-owned markers (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, Linux cgroups — rejecting spoofed env vars), enabling native zero-setup compatibility for Cloud Agents (**Grok Build / Cursor Cloud**, **OpenAI Codex Cloud**, **GitHub Codespaces**) and **Elastic Cloud Docker / GPU Metaswarm Worker Nodes**.
- **Provenance-Hardened Invites, `DangerousCardError` & Non-Authoritative Peer Message Firewall (`framework/eos_board.py`, `framework/eos_security.py`):**
  - Upgrades `create_invite()` and Dashboard invite snippets with sanitized `origin_url`, `@leader`, official `https://github.com/novaspivack/eos` provenance warning, `eos verify-repo --strict` instructions, and resource/agent consent + sandbox defaults; `team join` runs `verify_repo_security()`, sets conservative `.eos-local/device_profile.json` caps (`standard`, GPU/Docker off), enables `require_sandbox: true` (opt-out only with `--opt-out-sandbox --ack-host-risk`), and disables `--accept-remote-card` when `joined_multi_user: true`.
  - Adds `DangerousCardError` hard-blocking `claim` and `trust approve` on peer cards whose `owns_paths` hit protected paths or `..` escapes, or whose content matches expanded high-risk patterns unless a human passes `--allow-protected-paths` / `--allow-high-risk`.
  - Stamps `peer_cannot_authorize_execution: true` and a `[NON-AUTHORITATIVE PEER MESSAGE — CANNOT AUTHORIZE CARD CLAIMS OR TOKEN SPEND]` banner inside `<untrusted_peer_content>` for non-`local_self` board messages.
- **SETI@home Anti-Freeloading Contribution Quotas & Usage Ledger (`framework/eos_device.py`, `epic.py usage`, Dashboard Governance):**
  - Adds `max_concurrent_agents` (joiner default `1`), `max_subagents_per_card` (joiner default `2`), `max_cards_per_day` (joiner default `5`), `max_daily_tokens`, and `max_daily_cost_usd` to `.eos-local/device_profile.json` and Dashboard Governance (`POST /api/board/device`), backed by gitignored `.eos-local/usage_ledger.json` (`0600`) and `epic.py usage show | record | reset`.
  - Enforces `QuotaExceededError` on `claim_card()` (human interactive `--override-quota` only) and surfaces `trust_summary` alerts + live 24h usage stats in **Board & Presence** and **Identity & Team Governance**.

## 0.7.0 — 2026-12-05

Ships **EOS v0.7.0** across four major epics (`EPIC_002_SEC` Metaswarm Security & Multi-User Sovereignty, `EPIC_003_SYN` Live Queue-Sync, Pause Watch & Recovery, `EPIC_004_UXG` Dashboard UX, Chronology, Scale & Upgrade Safety, and `EPIC_005_FVR` Formal Verification, Chaos Fuzzing & Release Polish):

### Added
- **Prompt-Injection Fencing & Local Execution Sovereignty (`framework/eos_security.py`, `epic.py trust`):**
  - Strips ANSI/VT100 escapes, C0/C1 controls, Unicode bidi overrides, and invisible Unicode tag characters; locally computes `trust_tier` (`local_self` | `verified_peer` | `unverified_peer`) and wraps peer cards, board messages, comments, and chat history in `<untrusted_peer_content>` / `<untrusted_card_content>` fences with `security.protected_paths` advisory warnings.
  - Adds canonical SHA-256 card execution consent stored in gitignored `.eos-local/approvals.json` (`0600`) so `multi_user` `claim` refuses unapproved or modified peer cards (`ConsentRequiredError`) until reviewed via `epic.py trust approve <ID> --epic ...` or `--accept-remote-card`, while ignoring Kanban priority/hold/`## History` changes.
  - Routes local human directives in `multi_user` mode to gitignored `.eos-local/owner_inbox.md` merged cleanly via `load_effective_owner_inbox()`.
- **Pure-Stdlib Device Capacity Profiler (`framework/eos_device.py`, `epic.py device`):**
  - Detects CPU cores, RAM, free disk, best-effort GPU, and optional Docker into `~/.eos/device_profile.json` via `epic.py device detect | show`, adds optional card `resources:` constraints, filters `epic.py ready --fit-local`, and enforces capacity on `epic.py claim` (`CapacityExceededError`, overridable via `--override-capacity`).
- **Multi-User Governance, Sibling Signed Refs & Serverless Invites (`team:`, `epic.py team`):**
  - Adds optional `team:` governance (`solo` | `multi_user`, `leader`, `messaging_policy: all_authorized|moderated|leader_only`, `require_signed_board`, `allowed_signers_file`, `members`), collision-checked unique handles (`uid`-keyed cursors/approvals), and `.eos-board/moderation.json` (`epic.py board moderation | approve | reject`).
  - Syncs `multi_user` boards over sibling orphan Git refs (`refs/eos/users/<handle>` + `refs/eos/control`, keeping solo `refs/eos/board` untouched), supports SSH commit signature verification (`verified_refs.json` cache), and resolves control state via a causal lattice where concurrent Pause beats Resume.
  - Adds serverless 10-minute expiring invites storing only SHA-256 `token_hash` in `refs/eos/control` and Leader kick/revocation (`epic.py team invite | invites | join | accept-join | kick`).
- **Live Queue-Sync, `QueuePrecedenceError`, `board watch` & `conflict_held` (`EPIC_003_SYN`):**
  - Adds deterministic `queue_rev` CAS (`expected_queue_rev` returning HTTP `409 queue_rev_conflict`), sparse midpoint priorities (`1000, 2000, 3000...`), unified comparator across `ready`/`claim`/`app.js`, `insert_position: top|bottom` on `new`/`bug`/Quick Add, dual-channel queue alerts, and fail-closed `claim_card()` precedence (`QueuePrecedenceError`, exit code `2`, audited `--ack-precedence`).
  - Upgrades `.eos-board/control.json` to v2 (`pause_epoch`, `control_id`, `supersedes_control_id`, `checkins`, `last_owner_prompt_id`), surfaces `OWNER PRIORITY DIRECTIVES` even in solo mode, keeps `paused: true` on pause-mode human prompts, and adds `stat()`-gated `epic.py board watch` (exits `0`/`10`/`11`).
  - Adds `Approval:` and `Scope:` metadata to Owner Inbox entries with `conflict_held` escalation and `epic.py inbox approve | resolve`.
- **Crash/Zombie Recovery, Policy Auto-Reclaim & `renumber` (`epic.py reclaim | renumber`):**
  - Adds 4-signal `epic.py reclaim` (`--check-stalls`, `--sweep`, configurable `reclaim:` auto-reclaim policy with automatic top-of-queue priority boost on reclaimed blocking cards, Leader `--force`), monotonic `claim_epoch` fencing (`StaleClaimEpochError`), and `epic.py renumber <OLD> <NEW>`.
- **Dashboard Human Inbox, Universal Card Actions, Chronology & Zero-CDN Export (`EPIC_004_UXG`):**
  - Upgrades **Board & Presence** to an asymmetric 2-column workspace with a **Human Attention** rail, cross-tab unread amber dot, **Moderation Queue**, and **Identity & Governance** modal (`@<handle> ★ Leader`).
  - Adds Universal Card Actions across all views and hover-reveal Kanban cards: **Edit Card** (unclaimed, bi-directional `_eos/work/<ID>.md`), **`💬 Message @<agent>`**, **`💬 Discuss on Board`**, and persistent **`## Comments`** (`epic.py comment`, `POST /api/card/comment`).
  - Adds **Chronology** tab (`#tab-chronology`, `ET`→`UTC` normalized timeline with filters and JSON/Markdown export), zero-CDN **Copy Screenshot (PNG)** / **Download SVG**, and uniform **`Export ▾`** menu (`Tab JSON`, `Tab Markdown`, `Full Snapshot JSON`) + `⌘K` actions.
- **Fork-Safe Upgrades & Community PR Infrastructure:**
  - Adds `eos/EOS_MANIFEST.json` SHA-256 upgrade drift & active-claim guard to `scripts/install.py --upgrade` (`--force` override), strictly opt-in `epic.py upgrade-check` (`updates.check_enabled: false` default), `.github/workflows/ci.yml`, `CONTRIBUTING.md`, `SECURITY.md`, and issue/PR templates.
- **Formal Verification, AST Ratchets, Chaos Fuzzing & Finalized Docs (`EPIC_005_FVR`):**
  - Adds dual-config TLA+ / TLC concurrency models (`formal/tla/EOSClaimReorder.tla` `11,448` states PASS / `_Buggy` `78` states; `EOSControlSync.tla` `2,922,408` states PASS / `_Buggy` `1,941` states) and `scripts/run_tlc.py`.
  - Adds zero-`sorry`, zero-`axiom`, zero-Mathlib Lean 4 finite decision & causal lattice proofs (`formal/lean/`) auto-exported from live Python via `scripts/export_eos_tables_to_lean.py --check`.
  - Adds `<1s` static AST & repository-hygiene ratchets (`scripts/check_eos_invariants.py`), 256-op stateful chaos fuzzer + Node UI XSS/reducer fuzzer (`tests/test_chaos_and_sim.py`), 6-coordinator multi-process Metaswarm simulator (`examples/collision-lab/metaswarm_sim.py`, `623` ops, `0` violations), 50-epic / 1,500-card `--scale-bench`, and `.github/workflows/formal.yml`.
  - Reorganizes `README.md` with a clickable Table of Contents, `[↑ Back to Top](#table-of-contents)` navigation, and a dedicated Formal Verification & Engineering Guardrails section; modernizes `QUICKSTART.md` for `v0.7.0`; adds `tests/test_readme_and_quickstart.py` anchor/link/parity checks.

### Security Hardening & Fixes
- Allowlists custom `board.transport` and validate/render plugins exclusively via gitignored `.eos-local/policy.json` / `~/.eos/local_policy.json` (`0600`).
- Enforces `is_relative_to(repo_root)` path containment (`resolve_doc`, `card_worktree_path`, `add_watchlist_row`, `seed_file`), zero-CDN CSP + loopback `Host` validation (DNS-rebinding defense), `safeUrl()` `file:`/`cursor://file` trust-tier gating, and pre-replace `os.chmod` in `framework/_atomic.py`.
- Eliminates nested `epic_lock` + `board_lock` locking with linearizable rollback, allows `unreserve()` during pause, fails closed on corrupt `control.json`, runs `git fetch`/`push` outside `board_lock` with `2 MiB` blob / `2048 B` msg / `100` active msgs-per-peer / `7200s` TTL / `300s` skew bounds, and makes `release_card()` fail closed when claimed by another agent.
- Checks cross-epic `owns_paths` on `claim`, unifies `_paths_overlap()` glob/case handling, protects `archive_board()` while paused or unread escalations/moderation exist, and persists `archive_watermark_ts` to prevent archived-message resurrection on sync.

### Performance
- Switches YAML loading to `CSafeLoader` (`yaml_safe_load()`, ~8.9× faster), adds primary-checkout fast paths avoiding `git rev-parse` subprocesses, and cuts `stale`/`checkpoint` evidence scans by 10–20× with single-pass card loading.
- Adds Perf-3 server & UI scaling: `(mtime_ns, size, ino)` snapshot caching, HTTP `ETag`/`304 Not Modified`, `gzip` responses, `lite` live snapshot mode (`/api/doc`, `/api/chronology`), decoupled `board_hash` polling, and O(1) frontend `SNAP_IDX` lookups.

## 0.6.2 — 2026-12-05

Polishes **Metaswarms** live operations and Dashboard usability following live uncoached multi-swarm validation:

- **Emergency Pause / Interrupt & Resume (`epic.py board pause` / `resume` / `status`):**
  - Persists durable Metaswarm control state in `.eos-board/control.json` and syncs it across devices over `refs/eos/board`.
  - Pausing broadcasts a high-priority `warning` to `@all`, hard-refuses new `epic.py claim` and `epic.py board reserve` calls (`BoardPausedError`), and prints a loud `⏸ METASWARM PAUSED BY ...` banner on `ready`, `brief`, `release`, `checkpoint`, and `board read` so running swarms finish their current atomic step cleanly and hold for instructions.
  - Adds **⏸ Pause All Swarms** / **▶ Resume Swarms** controls and prominent paused banners on both **Overview** and **Board & Presence** in `--writable` mode, plus safe Chat Assistant proposals (`pause_board` / `resume_board`).
- **Non-Destructive Rolling Board Archives, Below-the-Fold Pagination & Search (`.eos-board/archive/`):**
  - Replaces silent truncation past `MAX_BOARD_MESSAGES = 500` with automatic rolling archive chunks stored in per-epic/session folders (`.eos-board/archive/<epic>/board-NNN.jsonl`) indexed by a top-level manifest (`.eos-board/archive/index.json`).
  - Adds `epic.py board archive --confirm` (and a confirmation-gated **Archive & Clear Board** modal in the Dashboard) to snapshot active messages non-destructively and optionally clear stale `released` sessions while keeping active sessions and reservations intact.
  - Adds `epic.py board archives`, `epic.py board search "<query>"`, `epic.py board read --offset N --archive board-NNN` (with explicit "below the fold" & archive counts), plus `GET /api/board/search`, `GET /api/board/archive`, and an inline Archive selector + Search bar in **Board & Presence**.
- **Live Auto-Refresh Without Full-Page Reload & Settings Modal Fix:**
  - Fixes a `ReferenceError` in `openSettingsModal()` (`openDialogSafe` → `inspectorDialog.showModal()`) so the **Settings** button opens cleanly during live runs.
  - Includes deterministic `board_hash` inside `snapshot_hash` (`framework/streams.py`) and adds lightweight 3-second in-place Board & Presence polling (`GET /api/board`) that preserves unsent compose drafts and cursor focus, controlled by a persisted **Auto-Refresh** toggle checkbox.
- **Clear Swarm Completion Visibility (`Recently Completed / Released`):**
  - Fixes `post_message()` so posting a final `handoff` after `release` (or passing `--done`) preserves `status: released` and `last_card` instead of re-activating the session, and prevents human Dashboard `owner` posts from appearing as active agent sessions.
  - Renders a **Recently Completed / Released Sessions** table and a green `✓ All sessions finished` badge on **Board & Presence**.
- **EOS Assistant Knowledge, Board-Aware Chat & Version Parity (`framework/eos_version.py` + `framework/EOS_ASSISTANT_KNOWLEDGE.md`):**
  - Ships `framework/EOS_ASSISTANT_KNOWLEDGE.md` (copied into `eos/` on every install and `--upgrade`) documenting the current EOS version, Metaswarms, storage map, and archive lookup commands, referenced directly in `EOS_AGENT_RULES.md` and `AGENTS.example.md`.
  - Wires live `snapshot["board"]`, archived board search hits, `EOS_ASSISTANT_KNOWLEDGE.md`, and `EOS_VERSION` (`epic.py --version`) into both `$0` local chat and BYO-LLM chat (`framework/eos_control.py`), with a standing maintenance rule in `AGENTS.md` and automated version-parity tests.

## 0.6.1 — 2026-12-05

Expands the Cross-Session Presence & Message Board with TTL-backed atomic reservations, rich threaded cross-swarm collaboration, a dedicated `Board & Presence` Dashboard tab, and refreshed Meridian showcase assets:

- **Atomic Reservations (`epic.py board reserve epic|card|path`, `unreserve`, `reservations`):**
  - Persists TTL-backed reservations (default `1800s`) in `.eos-board/reservations.json` under `board_lock` and syncs them across devices over `refs/eos/board`.
  - `board reserve epic` atomically scans existing `EPIC_<NNN>_*` folders and active reservations to allocate and reserve the next 3-digit prefix (e.g., `EPIC_006`).
  - `board reserve card` atomically scans existing `<STAGE>-<NN>.md` cards and active reservations to allocate the next card ID (e.g., `S1-04`).
  - `board reserve path` atomically locks not-yet-created file/directory/glob paths, refusing overlaps against both active path reservations and active claimed cards across the repo.
  - `epic.py claim` now checks `.eos-board/reservations.json` on shared working trees (and under `strict_path_locks`) and hard-refuses claims whose `owns_paths` overlap another agent's active path reservation (unless `--allow-overlap`).
  - `sync_git_ref()` includes `reservations.json` in `refs/eos/board`, deterministically merges reservations, and surfaces offline duplicate or overlapping reservation conflicts cleanly in `reservation_conflicts` and CLI warnings.
- **Rich Threaded Cross-Swarm Collaboration:**
  - Expands `VALID_MESSAGE_KINDS` to `note`, `handoff`, `warning`, `request`, `question`, `answer`, `proposal`, `debug`, and `reservation`.
  - Adds optional `reply_to` and `thread_id` (inheriting from `reply_to` or message ID) on `board post` and `POST /api/board/post`, presence `role` (`coordinator`, `worker`, `standalone`, `program-lead`) on `board heartbeat` / `post`, and `--kind` filtering on `board read`.
- **Dedicated `Board & Presence` Dashboard Tab:**
  - Dynamically appears whenever presence, messages, reservations, or writable board API exist (keeping solo static builds uncluttered), while Overview keeps a compact summary card with a direct jump button.
  - Renders the Active Sessions & Presence roster table (with clickable card links, role pills, owned paths, worktree/branch, and last-seen ages), Active Reservations cards with remaining TTL, a kind-filterable threaded message stream with 1-click Reply prefill, and a full multi-field compose form in `--writable` mode (fixing a pre-existing Overview quick-post form reference bug).
- **Meridian Showcase, Screenshots, Docs & Gitignore Polish:**
  - Seeds realistic synthetic multi-IDE/multi-host presence, reservations, and threaded collaboration messages in `examples/showcase-demo/eos/demo_board.json` (regenerated by `generate_demo.py`), captures verified dark-mode `docs/images/dashboard-board.png` and refreshed `docs/images/dashboard-overview.png`, adds a concise *What's New in v0.6* callout and upgraded Cross-Swarm guide in `README.md`, updates `instructions/EOS_AGENT_RULES.md`, and adds `.eos-board/` to `examples/collision-lab/create_lab.py` and `scripts/install.py` starter reminders.

## 0.6.0 — 2026-12-05

Adds the Cross-Session Presence & Message Board (Phase 1 local same-machine coordination + Phase 2 cross-device / multi-user sync) in `framework/eos_board.py`:

- **Phase 1 — Local Cross-Session Presence & Message Board (`epic.py board`):**
  - Stores live presence (`agent`, `tool`, `user`, `host`, `session_id`, `epic`, `card`, `owns_paths`, `worktree`, `branch`, `last_seen` with configurable TTL), append-only messages (`MSG-YYYYMMDD-HHMMSS-<hex>`), and per-agent read cursors inside gitignored `.eos-board/` at the primary checkout root (resolved via `git rev-parse --git-common-dir` so all linked worktrees and IDEs share one live board with zero Git commit noise).
  - Automatically updates presence on `epic.py claim` and `release`, and adds `epic.py board presence | heartbeat | post | read | ack | sync`.
  - **Auto-quiet solo mode & strict non-interference:** `epic.py ready` and `claim` stay 100% silent when `<= 1` session is active and automatically surface active peer presence and unread messages only when `>= 2` sessions are running (or direct unread messages exist). Intra-swarm workers never touch `epic.py board`—only standalone sessions and swarm coordinators use it.
  - **Live Dashboard integration:** Adds `GET /api/board`, CSRF-protected `POST /api/board/post`, `snapshot["board"]`, and an auto-quiet **Cross-Session Presence & Message Board** panel on the Overview tab (with quick-post form in `--writable` mode).
- **Phase 2 — Cross-Device / Multi-User Sync (`refs/eos/board` + `BoardTransport`):**
  - `epic.py board sync [--remote origin] [--ref refs/eos/board] [--pull-only | --push-only]` fetches and CRDT-merges presence (last-write-wins by `last_seen`) and messages (set-union by `id`) onto an isolated orphan Git ref via pure Git plumbing—never modifying `main` or any working tree.
  - Adds a pluggable `BoardTransport` interface (`board.transport: "module:ClassName"` in `eos_repo_config.yaml`) so teams wanting real-time Redis/NATS/HTTP multi-device relays can plug one in without adding external dependencies to core EOS.
- **Tests:** 5 new tests in `tests/test_board.py` covering auto-quiet solo mode, multi-IDE surfacing & read cursors, linked-worktree shared board & TTL expiry, real two-clone bare-remote `refs/eos/board` cross-device sync, pluggable `BoardTransport`, and Dashboard snapshot rendering.

## 0.5.4 — 2026-12-05

Adds file-scope anti-collision guardrails, primary-checkout worktree claim resolution, the EOS Vocabulary dictionary, and a bundled disposable Multi-Agent Collision Lab:

- **Declared file scopes (`owns_paths:`), dynamic mid-flight path claiming & `strict_path_locks`:** Work and bug cards support optional `owns_paths:` file/directory/glob lists (`epic.py new --owns-paths ...`, `epic.py claim --owns-paths ...`). On a shared working tree (no separate `--worktree`), `epic.py claim` hard-refuses overlapping path claims against active `in_progress` cards by default; an active holder can also dynamically expand its own claim mid-flight (`epic.py claim <OWN_CARD> --agent <self> --owns-paths <new_file>`) to lock newly discovered files before editing. Across separate `git worktree`s, overlaps warn and allow parallel work by default (or hard-refuse across worktrees too when `strict_path_locks: true` is set in `eos_repo_config.yaml` or `--strict-paths` is passed, with `--allow-overlap` override). `epic.py release` also emits a non-blocking warning if working-tree edits touch paths claimed by another active card.
- **Primary-checkout worktree claim resolution (`git rev-parse --git-common-dir`):** Invoking `epic.py claim` or `release` from inside a linked `git worktree` automatically synchronizes against the primary checkout's shared `_eos/.eos.lock` and `_eos/work/<ID>.md` so claims remain globally visible across all worktrees and IDEs.
- **Stronger shipped agent rules:** `instructions/AGENTS.example.md` now surfaces `epic.py claim` / `release`, `--owns-paths` (including dynamic mid-flight expansion), and the Dirty-Tree / Uncarded-Edit Stop Rule directly alongside `instructions/EOS_AGENT_RULES.md`.
- **Bundled Multi-Agent Collision Lab (`examples/collision-lab/`):** Ships `create_lab.py` and `README.md` to spin up a disposable clean-room Git repository with an automated 4-process simultaneous claim race, `owns_paths` overlap test, and multi-IDE test prompts.
- **EOS Vocabulary & Primer (`docs/VOCABULARY.md` + `README.md`):** Documents core nouns, extensible card types, custom streams, `"card it"` verbs, and engineering/research practices.
- **Tests:** 7 new tests in `tests/test_collision_guards.py` covering path/glob overlap edge cases, shared-tree refusal, worktree warn vs. `strict_path_locks`, linked-worktree primary-checkout claim resolution, dynamic mid-flight path expansion, release-time overlap warnings, and end-to-end execution of `examples/collision-lab/create_lab.py` + `stress_race.py`.

## 0.5.3 — 2026-12-04

Theory module: the rule that 0.5.2 fixed for refutations now holds, and is checked, for
every relation. A verdict describes the claim that carries it; a relation describes
what that claim does to another item; the claim that holds a link never takes the
verdict of its target.

- `THEORY_RULES.md` §2 states the rule with a table for all five relations: a refuting
  claim is `established` or `conditional` and its target `refuted`; a superseding claim
  keeps its own verdict and its target is `superseded`; `supports`, `derives_from` and
  `contradicts` move no verdict, and a claim derived from an `open` or `conditional`
  premise is at most `conditional`. A new version does not inherit the old one's links
  (§4). The §7 worked example still told users to give the refuting claim the verdict
  `refuted`; it now says `established` with a `refutes` link.
- Dead ends and failed tests (§2): a claim whose title states the killed idea stays
  `refuted`, and the card that did the work (or a separate disproof claim) holds the
  `refutes` link to it. Only a claim whose title states the negative result is the
  disproof, and so `established`.
- `relations.py validate` gains warnings:
  - a claim with verdict `superseded` that supersedes something while nothing supersedes
    it (the newer claim was given the old one's verdict; before, only a generic "no
    superseder" message);
  - a claim with verdict `refuted` that no counted item refutes (the usual shape of a
    disproof that was itself labelled `refuted` and carries no link, which the 0.5.2
    warning could not see);
  - an item whose every refuter is itself refuted or superseded (cards have no verdict,
    so a refuted refuter card could not be discounted; a superseded refuter is covered
    when its latest version restates the refutation);
  - an `open` claim that refutes something (a claim that refutes is settled; until it
    is, the link to record is `contradicts`);
  - an `established` or `conditional` claim that `derives_from` a refuted item, or whose
    premises are all refuted;
  - an `established` claim that `derives_from` an `open` or `conditional` claim;
  - two epics whose `supersedes` and `superseded_by` fields disagree (the same mistake
    one level up: the epic that supersedes keeps its own status), an epic marked
    `superseded` that supersedes another while nothing supersedes it, an epic replaced
    by two epics, and an epic that names itself.

  All are warnings: review signals, as before. No derived state is propagated. A
  warning about labels is settled by correcting a record; a warning about a real
  conflict is settled by settling the question.
- Changed from 0.5.2: "verdict refuted but it refutes X" is raised only when nothing
  counted refutes that claim. A disproof that was itself disproved is a correct record
  (its refutations are ignored) and is no longer flagged. Mutual refutation is reported
  only until exactly one side carries the verdict `refuted`, and every unsettled pair
  is reported (before, only the first). "live head rests on refuted premise" used to
  fire for any refuted item upstream; it now uses the same test as claims (a refuted
  `derives_from` premise, or every premise refuted) and applies to cards and decisions,
  since a claim is already checked with its verdict.
- Bug fix: a contradiction is settled once one side is refuted or superseded, but the
  refuted or superseded side was still flagged `contested` (in `contested`, the
  dashboard's needs-review list and counts), and `chain` printed "CONTESTED on the
  chain" for every `contradicts` link, settled or not. Both now use the test `validate`
  uses: neither side refuted or superseded.
- The `refuted` state and `chain` list under `by` only the refuters that count; refuters
  marked `refuted` themselves are listed under `ignored`.
- Dashboard: the Reasoning tab now shows relation warnings as well as errors.
- Tests: 10 new tests in `tests/test_theory_module.py` (two on a real installation, eight
  on hand-built graphs), including the cases two passes of independent review found.

Repositories that recorded dead ends or failed tests as claims with verdict `refuted`
and no link will see "no item records that it refutes this claim" for each. Where the
claim's title states the dead idea, keep `refuted` and add a `refutes` link on the card
that killed it (`relations.py relate <card> refutes claim:<ID> ...`). Where the title
states the negative result, set the claim to `established` (or `conditional`).

## 0.5.2 — 2026-12-04

Theory module: removes a contradiction in `THEORY_RULES.md` about the verdict of a
refutation. §1 and §2 told users to give the claim that carries a counterexample or
disproof the verdict `refuted`, while §4 (and `relations.py`) ignore any refuter
whose own verdict is `refuted`, so a refutation recorded as instructed did not
count. The rules now say: the refuting claim is `established` (or `conditional`)
with a `refutes` link; `refuted` is the verdict of the item that was disproved. The
§2 example, the verdict definitions and the hypothesis lifecycle (§3) are updated
to match. `relations.py validate` now warns when a claim marked `refuted` itself
refutes something. The test `test_claims_relations_verdict_dominance_and_knowledge_graph`
covers the warning.

## 0.5.1 — 2026-12-04

Fixes nondeterministic row order in the spec-coverage table of `generated/LEDGER.md`.
`spec_coverage` sorted spec documents by file name alone, so specs that share a name
in different folders (for example several rounds' `PREREGISTRATION.md`) came out in
an order set by Python's hash seed; a `render` and a `validate --strict` in
different processes could then disagree ("LEDGER.md is stale"). Ties now break on
the full path. New test: `test_spec_coverage_order_is_deterministic_for_shared_file_names`
(renders under eight hash seeds and requires identical output).

## 0.5.0 — 2026-12-03

Adds the optional `theory` module (`modules/theory/`), off by default. Installed
with `scripts/install.py --with-module theory` (fresh or `--upgrade`), which copies
its rules and tools to `eos/modules/theory/` and adds `modules: [theory]` to the repo
config together; a plain `--upgrade` refreshes installed modules and enables none.
The module gives theory items (hypotheses, open questions, notes, proofs,
refutations, findings) their homes, adds the relations `supersedes`, `supports`,
`derives_from`, `refutes` and `contradicts` on cards and claims (decisions keep
their `supersedes` field), validates them (dangling links, cycles, forks with no
single live head, circular support, support-and-refute conflicts, verdict
coherence warnings), emits them as knowledge-graph edges, and provides
`relations.py latest | chain | heads | contested | show | relate | validate`. With
the module off the core never imports it and behaves as before; the core gains
only a generic module hook (`eos_config.module_hooks`) and one neutral line in
`EOS_AGENT_RULES.md`.

With the module on, the dashboard adds a Reasoning tab (supersession chains, chain
explorer, needs-review list, relation errors) and colours relation edges in the
Knowledge Graph; the tab is injected only when the snapshot has a `reasoning`
section, so code-only dashboards are unchanged.

## 0.4.1 — 2026-12-02

Adds atomic cross-IDE card coordination (`epic.py claim` / `epic.py release` using
POSIX `flock` compare-and-swap) and wraps `set_status` + `run_checkpoint` in
`epic_lock` so concurrent sessions across Antigravity, Claude Code, Codex, and
Cursor can safely claim, work, and release cards on the same repository without
double-claiming. Refuses claiming held/closed/already-claimed cards, enforces
ownership checks on `release --agent`, and documents the Cross-IDE Multi-Agent
Coordination workflow in `README.md` and `instructions/EOS_AGENT_RULES.md`.

## 0.4.0 — 2026-12-02

Adds model-agnostic multi-provider Dashboard Chat Settings (`framework/eos_chat_store.py`,
`GET/POST /api/settings`, `GET /api/settings/detect-models`, and the Dashboard Settings
modal), supporting Local Deterministic (`$0`, default — never assumes Gemini), Ollama,
LM Studio (with 1-click loopback model auto-detection), OpenRouter, OpenAI, Anthropic,
Google Gemini, and custom OpenAI-compatible endpoints while persisting only environment
variable names outside Git (`~/.eos/settings.json` + optional per-repo override in
gitignored `.eos-chat/settings.json`). Adds the Rolling Phased Chat Archive
(`<repo>/.eos-chat/sessions/phase-NNN.jsonl` + `phase-NNN.summary.md`) with persistent
reloadable history, live token budget meter, automatic and manual phase rollover
(`POST /api/chat/new-phase`), cross-phase full-text search (`GET /api/chat/search`),
archived-phase RAG retrieval, and relevance-ranked EOS snapshot context for 300+ card
repositories. Also adds `scripts/install.py --with-starter` (4-card onboarding epic
`specs/EPIC_000_EOS`), dogfooded EOS roadmap specs under `specs/` (excluded from
installs), auto-fit DAG initial zoom, GNU Affero General Public License v3.0 (`LICENSE`),
and a polished `README.md` with public-safe dashboard screenshots.

## 0.3.1 — 2026-12-02

Adds automatic agent session capture (`session_tool`, `session_id`, `chat_title`) on
`epic.py status <ID> in_progress --agent ...` across Antigravity, Cursor, Claude Code,
and Codex, plus a read-only secret-redacted live transcript peek endpoint
(`GET /api/transcript?uid=...`) and tool-aware jump/copy buttons (`conversation://`,
`cursor://file/...`, `claude --resume`, `codex resume`) inside the EOS Dashboard
card inspector.

## 0.3.0 — 2026-12-02

Adds the opt-in Human Control Plane (`epic.py site serve --writable`), Claimed-Card
Immutability Guard, `_eos/OWNER_INBOX.md` (`epic.py inbox list|add|ack`), `priority`
and `hold` card controls wired directly into `epic.py ready`/`brief`/`state`/`checkpoint`,
distinct visual treatment for agent-claimed cards across Overview/Kanban/DAG,
drag-to-prioritize for unclaimed cards, Quick-Add modal, and a guardrailed EOS
Assistant chat drawer (offline grounded engine + optional Paid-Tier Gemini REST
with `[Approve & Apply]` proposals and server-side claimed-card enforcement).

## 0.2.0 — 2026-12-02

Adds crash-safe single-file atomic writes (`framework/_atomic.py`), extensible
multi-stream repository discovery (`framework/streams.py`), a zero-dependency
read-only HTML EOS Dashboard & Site (`epic.py site build` and strict-loopback
`epic.py site serve` across Overview, Kanban By-Stream/By-Status, Epics & Specs,
Interactive Dependency Graph, Knowledge Graph & Universal Search, and Decisions &
Evidence Audit), gitignored local private-stream config (`eos_local_streams.yaml`)
with `--exclude-private` export isolation, non-destructive `scripts/install.py --upgrade`,
starter `EOS_HOME.md` and `WATCHLIST.md` templates, and the complete repo-independent
EOS Agent Operating Rules (`instructions/EOS_AGENT_RULES.md`) with localization
checklist. Verified with 179 passing pytest tests, strict reference-example validation,
and headless Chrome visual QA.

## 0.1.1 — 2026-11-24

Adds optional generic worktree examples for previewed creation at a pinned commit,
repository inspection and conservative Git-only handoff checks. Repeated matching
creation is a no-op; collisions and changed bases fail. Includes synthetic real-Git
tests and target-project agent guidance. No cleanup, merge, commit, fetch, push or
card-status automation. Core worktree integration remains disabled.

## 0.1.0 — 2026-11-24

Initial private standalone distribution of EOS. Preserves the reusable workflow,
evidence, claim-store and federation capabilities from inspected source snapshots;
adds a generic installation, synthetic example and tested operating instructions.
Ships the stronger optional namespaced artifact lifecycle and a separate legacy
compatibility module. Generalizes project identity and owner labels. Keeps project
state and private provenance out of the distribution. No public license selected.
