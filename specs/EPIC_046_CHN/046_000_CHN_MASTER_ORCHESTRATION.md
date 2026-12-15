# EPIC_046_CHN — Single-Orchestrator Background Swarm Chains, Durable Follow-On Ledger & SwarmCNS v2.3.0 Core

> **Target Release:** `SwarmCNS™ v2.3.0` (Minor release; requires explicit owner Go before Gate 6 push/tag/publish).
> **Live State:** Tracked exclusively in `_cns/EPIC.md`, `_cns/STATE.md`, `_cns/DECISIONS.md`, and `_cns/work/*.md` (never duplicated here).
> **Spec Status:** Hardened via Cold Read-Only 2-Critic Adversarial Spec Review (UX/Ergonomics + Security/Concurrency/Privacy/Governance — all 10 P0s, 9 P1s, and 5 P2s resolved inline below).

## 1. Executive Summary & Architectural Vision

`EPIC_046_CHN` introduces two flagship capabilities that turn SwarmCNS into a calm, single-cockpit control plane for multi-stream autonomous work, bundled with three focused core additions for `v2.3.0`:

1. **Single-Orchestrator Background Swarm Chains (`cns chain`):** Replace manual prompt copy-pasting and multi-chat sidebar clutter with declarative stream/wave chains managed from **one Orchestrator chat** (or CLI/Dashboard). By default (`mode: background`), each stream executes via a headless CLI runner (`claude` / `claude-code`, `codex`, `gemini`, `cursor-agent`, `opencode`, or `print_only`) using stdin prompting, mandatory edit-mode flags aligned with `modules/autopilot/runners.py`, and a pure-stdlib Python trampoline (zero shell) inside an isolated Git worktree (`framework/cns_worktree.py`). A `$0` local sidecar watcher (`framework/cns_service.py` with `AbandonProcessGroup: True` on macOS and `KillMode=process` on Linux) polls `framework/cns_sentinel.py` and launches ready streams. Separate Antigravity GUI chat auto-opening is strictly opt-in (`mode: chats`, via `framework/cns_control_loops.py` loopback), and closed GUI-only IDEs use honest `notify_only` (zero AppleScript/UI automation hacks).
2. **Durable Structured Follow-On Ledger (`cns followon`) with Chat ↔ Dashboard ↔ Autopilot Parity:** Close the dropped-follow-ons gap. Every background swarm, worker, chain stream, or release emits structured follow-ons (`explicit | implied | bug | decision`) into a durable `0o600` ledger (`.cns-board/followons.json`) linked to `source_epic`, `source_card`, `source_stream`, `source_swarm`, and `source_chain`. Runner-emitted follow-ons are strictly fenced and field-allowlisted (`untrusted_source=True`). Three consumers share one source of truth:
   - **Single Orchestrator Chat** (aggregated completions, follow-ons, and owner decisions in one place, plus Turn-1 counts in `cns_overview`),
   - **14-Locale Web Dashboard** (Chains & Follow-Ons cockpit wired into topbar Attention state with inline resolve/promote/defer/drop/cancel parity), and
   - **Autopilot v2** (`modules/autopilot/` bounded consumer gated by `cns_control_loops` authority, handling policy-allowed Tier-1/Tier-2 items and always escalating Tier-3 human decisions).
3. **5 Non-Engineering Vertical Starter Blueprints:** Opt-in pure-YAML starter packs (`solo-founder`, `research-desk`, `agency-multi-client`, `operations-triage`, `growth-and-content`) under `framework/cns_templates/blueprints/` using verified built-in personas and safe `custom: true` `stream_presets` — zero bloat for coding-only repositories.
4. **Optional Read-Only Strategy Digest (`cns digest --strategy`):** Pull-based `$0` deterministic daily/weekly executive memory rollup bounded by hard line/token ceilings and strict `PRIV-06` isolation — **strictly local-only (`0o600` `.cns-local/STRATEGY_BRIEF.md`, never tracked in Git)**, mechanically blocked from tracked paths on `public` and `private_may_publish` repositories so commercial strategy, enterprise product plans, CRM, partner/competitor notes, or internal thinking can never leak into a public repo.
5. **v2.3.0 Polish:** Clean remaining legacy brand wording in `framework/footers/portable.md:4` and `instructions/EPIC_DEVELOPMENT_DISCIPLINE.md:3,189`, harden `cns_digest._discover_epics()` + `_PRIVATE_VISIBILITIES`, and widen `FAST_SECONDS` (`3.0` → `8.0`) in `tests/test_v1101_perf_and_hook_fixes.py`.

---

## 2. Spec Catalog

| Spec ID | File | Scope |
| :--- | :--- | :--- |
| `046_001_CHN` | [specs/046_001_CHN_SINGLE_ORCHESTRATOR_CHAINS.md](specs/046_001_CHN_SINGLE_ORCHESTRATOR_CHAINS.md) | `framework/cns_chain.py`, pure-stdlib trampoline, `cns_service.py` (`chain` service), `cns_worktree.py` chain worktree helper, `cns_board.py` kill-switch chain PGID support, `examples/chains/` |
| `046_002_CHN` | [specs/046_002_CHN_FOLLOWON_LEDGER_AND_PARITY.md](specs/046_002_CHN_FOLLOWON_LEDGER_AND_PARITY.md) | `framework/cns_followon.py`, `cns followon` CLI, untrusted-harvester allowlisting, Chat ↔ Dashboard ↔ Autopilot v2 parity, MCP tools & human-only walls, HTTP API, 14-locale Dashboard UI & Attention badge |
| `046_003_CHN` | [specs/046_003_CHN_VERTICAL_BLUEPRINTS_AND_STRATEGY_DIGEST.md](specs/046_003_CHN_VERTICAL_BLUEPRINTS_AND_STRATEGY_DIGEST.md) | 5 non-engineering starter blueprints (`cns blueprint list/apply --apply-streams`), `cns digest --strategy` rollup + MCP read tool, and v2.3.0 wording/CI-margin polish |
| `046_004_CHN` | [specs/046_004_CHN_FORMAL_DOCS_AND_RELEASE_GATE.md](specs/046_004_CHN_FORMAL_DOCS_AND_RELEASE_GATE.md) | Lean 4 (`#68` `ChainLaunchGateMatrix`, `#69` `FollowOnTriageGateMatrix`), TLA+ (`#13` `CnsChainFollowOnLifecycle.tla`), AST/packaging/never-tracked ratchets, chaos fuzzing, handbooks, 14-locale UI & `docs/i18n/`, Gate 0–5B readiness |

---

## 3. Cross-Subsystem Integration Map & Invariants

| Boundary | Rule / Contract |
| :--- | :--- |
| **Zero-Dependency Core** | `framework/cns_chain.py` and `framework/cns_followon.py` use Python 3.10+ stdlib + PyYAML (`cns_config`) + sibling `framework/` modules only. **Zero `urllib`/`http`/`socket` imports** (host name uses `platform.node()`/`os.uname().nodename`; Antigravity loopback RPC delegates to `cns_control_loops.invoke_antigravity_conversation_service`). **Zero `framework/ -> modules/` imports.** **Zero `shell=True`.** |
| **Zero Interprocedural Lock Deadlocks** | Never nest `epic_lock`, `board_lock`, `chain_lock`, `followon_lock`, or `worktree_lineage_lock` in any order (all registered in `scripts/check_cns_invariants.py::lock_aliases`). Release `chain_lock` before worktree/spawn/sentinel/board/followon/killpg calls; `cns_followon` NEVER mutates chain state or holds `followon_lock` across `epic_lock`/`board_lock` (`cns chain tick` reads follow-ons outside `chain_lock`). |
| **PRIV-06 Privacy Isolation** | Local chain runtime state & approved manifest snapshots live in `0o600` `.cns-local/chains/` (never tracked in Git). Follow-on ledger `.cns-board/followons.json` is `0o600` (gitignored) with monotonic `visibility` (`public | repo_private | local_private`) and `exclude_private=True` default across public exports (`_FORBIDDEN_PUBLIC_KEYS`), strategy digests, and non-owner MCP (`_resolve_mcp_exclude_private()`). Private chains/follow-ons suppress or opaque-redact `.cns-board/messages.jsonl` posts so `cns board sync` never leaks private data to remote Git refs. |
| **MCP `core` 20-Tool Budget & Human-Only Walls** | `CORE_PROFILE_TOOLS` stays **strictly at 20 tools** (zero growth); `cns_overview` surfaces compact `active_chains_count`, `open_followons_count`, and `open_decisions_count`. `cns_chain_approve`, `cns_chain_start`, and resolving `kind == "decision"` or chain-unblocking follow-ons over MCP are **unconditionally denied** (`HUMAN_ONLY_ESCAPE_TOOLS` + `cns_extensions._FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS` + `_reject_reserved_human_handle()`). |
| **HTTP POST Security Parity** | Every mutating route in `framework/cns_site.py` (`/api/chains/control`, `/api/followons/add`, `/api/followons/resolve`, `/api/followons/promote`) enforces `_check_host`, `_check_csrf`, `ctx.writable` (including `forced_readonly`), and `?repo=` multi-repo isolation. |
| **Kill-Switch & Human Supremacy** | Chain launches are dry-run by default and execute strictly from a `0o600` digest-pinned `.cns-local/chains/<id>.approved.json` snapshot. `cns_board.get_kill_switch_state(repo_root)` + `cns_mandates.is_autopilot_frozen()` halt ticks, and `cns_board.trigger_kill_switch()` + `cns chain cancel` terminate active trampoline PGIDs (verified via `.pidlock` + local host + non-self/parent PGID) within `<= 5s`. Chains NEVER run `git push`, `force_push`, `rm -rf`, or autonomous deletions. |
| **14-Locale Dashboard i18n** | Zero hardcoded user-facing English in `framework/site_assets/app.js` or `index.html`. Every new string ships native translations in all 14 locales in `framework/site_assets/i18n/locales.json` with RTL safety (`ar`, `he`). |
| **Packaging & Brand Hygiene** | Register `cns_chain.py` and `cns_followon.py` in `scripts/install.py::REQUIRED_PACKAGED_RUNTIME_ASSETS`, `framework/cns_trust.py::CORE_REQUIRED_EOS_FILES`, `_V191_NO_SILENT_EXCEPT_MODULES`, and `_V190_NEVER_TRACKED_*`. Zero legacy brand names in new code, specs, docs, cards, or UI. |

---

## 4. Parallel Execution Architecture (Phase 2)

After Phase 1 design sign-off, Phase 2 executes cleanly with disjoint `owns_paths`:

- **Wave 1 (Parallel Core Implementation — 3 `Gemini 4 Hydrogen (High)` workers in `share` workspaces):**
  - `S1-01` (Worker A): `framework/cns_chain.py`, `framework/cns_service.py`, `framework/cns_worktree.py` (chain worktree helper), `framework/cns_board.py` (kill-switch chain PGID support), `examples/chains/`, chain unit/trampoline/adapter/kill-switch tests.
  - `S1-02` (Worker B): `framework/cns_followon.py`, `modules/autopilot/autopilot.py` (follow-on consumer gated by `cns_control_loops`), follow-on unit/parity/privacy/autopilot tests.
  - `S1-03` (Worker C): 5 vertical blueprints in `framework/cns_templates/blueprints/`, `framework/cns_blueprints.py` (`stream_presets` with `custom: true` + `recommended_personas` + strict symlink guard), `framework/cns_digest.py` (`build_strategy_digest` + `_discover_epics` `EPIC.md` hardening + `repo_private` filtering), `framework/footers/portable.md`, `instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`, `tests/test_v1101_perf_and_hook_fixes.py`, blueprint + strategy digest tests.
- **Wave 2 (CLI, MCP, Dashboard & 14-Locale UI Integration — 2 parallel workers + coordinator merge):**
  - `S2-01`: `framework/epic.py`, `framework/cns_mcp.py`, `framework/cns_extensions.py` (`HUMAN_ONLY_ESCAPE_TOOLS` parity), CLI + MCP integration tests.
  - `S2-02`: `framework/cns_site.py`, `framework/site_assets/app.js`, `framework/site_assets/index.html`, `framework/site_assets/styles.css`, `framework/site_assets/i18n/*.json` (14 locales), Dashboard API + Attention badge + i18n tests.
- **Wave 3 (Formal Verification, AST Ratchets, Docs, i18n & Release Playbook Gates 1–5B):**
  - `S3-01`: Lean 4 (`ChainLaunchGateMatrix.lean` `#68`, `FollowOnTriageGateMatrix.lean` `#69`), TLA+ (`CnsChainFollowOnLifecycle.tla` `#13` Fixed+Buggy), `scripts/export_cns_tables_to_lean.py`, `scripts/check_cns_invariants.py` ratchets, seeded chaos fuzzing.
  - `S3-02`: Version sync (`2.3.0`), `scripts/install.py` + `cns_trust.py` asset sync, full-file `CNS_ASSISTANT_KNOWLEDGE.md` + `$0` Chat Assistant sync, handbooks, `README.md`/`QUICKSTART.md`/`CHANGELOG.md`/`ARCHITECTURE.md`/`PLATFORM_ARCHITECTURE_MAP.md`, 14 `docs/i18n/` files, Antigravity plugin rules/skills, `docs/VERIFICATION.md`.
  - `S3-03`: Zero-Mock Stranger E2E (`tests/test_stranger_cli_e2e.py`), Cross-Seam Bug Hunt, Cold Read-Only `@verifier` (`Gemini 4 Neon (High)`, `0 P0 / 0 P1 / 0 P2`), Gate 3 live Desktop/RTL/Mobile visual QA + showcase deck, Gate 5 + Gate 5B live local E2E & real-browser check.
  - **Pause at Gate 5B** for explicit owner Go before Gate 6 push/tag/publish.
