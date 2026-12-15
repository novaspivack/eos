# 046_004_CHN — Formal Verification, AST Ratchets, Docs/i18n Sync & Release Playbook Gate 0–5B

## 1. Formal Verification Additions (Gate 1)

### A. Lean 4 Machine-Checked Gate Matrices (`0 sorry`, `0 axiom`)
Auto-exported from Python via `scripts/export_cns_tables_to_lean.py --write` and imported in `formal/lean/CnsFormal.lean`:
1. **Module `#68` — `formal/lean/CnsFormal/ChainLaunchGateMatrix.lean` (`512` states):**
   - Exhaustive truth table for `framework/cns_chain.evaluate_chain_launch_gate(...)` (returning a single canonical decision string across `upstream_state ∈ {ready, pending, blocked, awaiting_decision}` + 7 boolean guards including `kill_switch_or_frozen` and `approved_digest_valid`).
   - Proves with `decide`: kill-switch/freeze supremacy, unapproved/drifted digest denial, board-pause denial, upstream `BLOCKED` cascade halt, `awaiting_decision` human-decision hold, max-streams cap, concurrency cap, worktree-ready requirement, and adapter allowlist requirement.
2. **Module `#69` — `formal/lean/CnsFormal/FollowOnTriageGateMatrix.lean` (`512` states):**
   - Exhaustive truth table for `framework/cns_followon.evaluate_followon_triage_gate(...)` (returning a single canonical decision string across `kind ∈ {explicit, implied, bug, decision}` + 7 boolean guards).
   - Proves with `decide`: kill-switch supremacy, `decision` kind always escalates to human, untrusted source never auto-executes, protected-path overlap never auto-executes, and `visibility_private` never routes to public carding (`PRIV-06`).

### B. TLA+ Concurrency Model (`#13` — `formal/tla/CnsChainFollowOnLifecycle.tla`)
- Includes valid `Models:` header pointing to `framework/cns_chain.py` and `framework/cns_followon.py`.
- Models concurrent interactions between:
  - Sidecar `chain tick` launching up to `max_concurrent` streams (with `pending -> launching -> running` lock-released protocol),
  - Post-approval manifest drift detection,
  - Stream completion emitting a blocking `decision` follow-on vs. `BLOCKED` sentinel,
  - Human answering the decision from Chat or Dashboard (vs. an attempted MCP agent spoof) concurrently with sidecar ticks or global kill-switch trigger,
  - Autopilot vs. Chat/Dashboard concurrent `promote` race.
- `CnsChainFollowOnLifecycle_Fixed.cfg` MUST pass TLC verifying all invariants:
  - `NoLaunchAfterKillSwitch`
  - `NoLaunchOnBlockedUpstream`
  - `NoLaunchOnDriftedManifest`
  - `ConcurrencyCapRespected`
  - `DecisionUnblocksOnlyAfterHumanAnswer`
  - `NoAgentDecisionSpoof`
  - `SingleFollowOnResolution`
  - `NoDoublePromote`
- `CnsChainFollowOnLifecycle_Buggy.cfg` intentionally breaks guards and MUST fail TLC (proving invariants are load-bearing).

### C. Static AST, Lock, Packaging & Security Ratchets (`scripts/check_cns_invariants.py`)
- Add `chain_lock` and `followon_lock` to `lock_aliases` in `check_lock_ordering` (`scripts/check_cns_invariants.py:482-512`).
- Register `cns_chain.py` and `cns_followon.py` in:
  - `scripts/install.py::REQUIRED_PACKAGED_RUNTIME_ASSETS`
  - `framework/cns_trust.py::CORE_REQUIRED_EOS_FILES`
  - `_V191_NO_SILENT_EXCEPT_MODULES`
  - `_V190_NEVER_TRACKED_*` (`followons.json`, `followons_archive.jsonl`, `STRATEGY_BRIEF.md`, `(.cns-local, chains)`, `(.cns-board, chains)`)
- Add `check_v230_chain_followon_ratchets`:
  - Zero network imports (`urllib`, `http`, `socket`, `requests`) in `framework/cns_chain.py` and `framework/cns_followon.py` (`platform.node()`/`os.uname().nodename` only).
  - Zero `shell=True`, zero `os.system`, zero AppleScript (`osascript`), zero `framework/ -> modules/` imports.
  - HTTP POST guards (`_check_host`, `_check_csrf`, `ctx.writable`) verified on `/api/chains/control`, `/api/followons/add`, `/api/followons/resolve`, `/api/followons/promote`.
  - MCP `CORE_PROFILE_TOOLS` remains `== 20`, and `cns_chain_approve`, `cns_chain_start`, `cns_followon_resolve_decision_human` are present in BOTH `cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS` and `cns_extensions._FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS`.
  - Sidecar `chain` configs enforce `AbandonProcessGroup: True` (macOS) and `KillMode=process` (Linux).
  - Every `recommended_personas` slug in every built-in blueprint resolves in `framework/cns_templates/personas/`.
  - Brand-token ratchet remains `0` violations across all new code/specs/docs.
- Add deterministic stdlib-only seeded chaos fuzz suite (`tests/test_v230_chain_followon_chaos.py`) covering hostile chain IDs, path traversals, symlinks, manifest TOCTOU tampering post-approval, untrusted runner follow-on forging attempts, secret redaction, concurrent lock contention, PID-lock reuse immunity, and kill-switch race permutations.

---

## 2. Documentation, Assistant Knowledge, Plugin & 14-Locale Sync (Gate 4)

All version manifests synced to `2.3.0`:
- `framework/cns_version.py`, `swarmcns_pkg/__init__.py`, `pyproject.toml`, `server.json`, all plugin manifests (`plugins/antigravity-swarmcns/plugin.json`, `plugins/agent-plugin/plugin.json`, `plugins/claude-swarmcns/.claude-plugin/plugin.json`, `plugins/hermes-swarmcns/plugin.yaml`, `plugins/hermes-swarmcns/__init__.py`, `.claude-plugin/marketplace.json`, `.claude-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `examples/integrations/hermes-plugin-catalog-swarmcns.yaml`), and `scripts/install.py` / `install_global.py` / `install_plugin.py` runtime asset lists.

Canonical docs & handbooks (following `docs/DOCS_STYLE_GUIDE.md` strictly — short plain English in `README.md`, runnable fenced code blocks everywhere, exact counts recomputed from source):
- `CHANGELOG.md` (`## 2.3.0 — 2026-12-14`)
- `README.md` + `QUICKSTART.md` + all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files with exact SHA-256 sync
- `docs/INSTALLATION.md`, `docs/CLI_REFERENCE.md`, `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/FAQ.md`, `docs/VOCABULARY.md`, `docs/COMPARISON_MATRIX.md`
- Handbooks updated cleanly:
  - `docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md` (`chain` sidecar setup with `AbandonProcessGroup` / `KillMode=process`)
  - `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md` (Single-Orchestrator `cns chain` + `cns followon` workflow + 3-tier IDE matrix)
  - `docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md` (5 non-engineering vertical starter blueprints + `cns digest --strategy`)
  - `docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md` (Autopilot v2 follow-on consumer & tier bounds)
- Full-file audit of `framework/CNS_ASSISTANT_KNOWLEDGE.md` + `$0` Chat Assistant (`framework/cns_control.py` + `tests/test_cns_assistant.py`)
- `plugins/antigravity-swarmcns/` rules/skills synced for `cns chain` & `cns followon`
- `specs/CNS_HOME.md` and `docs/VERIFICATION.md`

---

## 3. Verification Gates (Gates 1–5B)

1. **Gate 1:** `export_cns_tables_to_lean.py --check`, `lake --dir formal/lean build`, `scripts/run_tlc.py`, `scripts/check_cns_invariants.py`, seeded chaos fuzz tests.
2. **Gate 2:** Cross-Seam Bug Hunt across CLI ↔ MCP ↔ HTTP API ↔ Dashboard JS ↔ Autopilot ↔ Service ↔ Worktree ↔ Board Kill-Switch ↔ Digest ↔ Packaging, followed by Cold Read-Only `@verifier` (`Gemini 4 Neon (High)`) reaching `0 P0 / 0 P1 / 0 P2`.
3. **Gate 3:** Live Browser Visual QA on Desktop `1440×900`, RTL (`ar`/`he`) `1440×900`, and Mobile `390×844` exercising the new Swarm Chains & Follow-On Ledger cockpit + topbar Attention badge, with screenshots directly inspected and archived under gitignored `internal/screenshots/`.
4. **Gate 3B:** Zero-Mock Stranger Real-CLI E2E (`tests/test_stranger_cli_e2e.py`) including literal `cns chain` (`print_only` trampoline), `cns followon`, vertical `cns blueprint apply --apply-streams`, and `cns digest --strategy --write` subprocess checks + `epic.py sim-lab --json`.
5. **Gate 5 & 5B:** Full `pytest -q`, `check-rules --strict`, `check-privacy --strict`, `audit-public`, `stale --strict`, `gc --shipped --dry-run --strict`, `doctor --no-global --strict`, `validate --strict --epic examples/EPIC_001_DEM`, literal `install.py --upgrade` timing (`< 10s`), live Dashboard real-browser verification (`0` console errors, `0` failed requests), and unread board check.
6. **STOP at Gate 5B:** Present complete verification evidence and wait for explicit owner Go before Gate 6 (`git push`, CI, tag `v2.3.0`, publish).
