---
id: 042_001_SWX_V240_CONTRACTS_AND_CRUCIBLE
epic: EPIC_042_SWX
title: "SwarmCNS v2.4.0 Wave 0 Crucible Design Lock & Contracts"
status: approved
version: "2.4.0"
---

# 042_001_SWX — Wave 0 Crucible Design Lock & Module Contracts

## 1. Cross-Pillar Architectural & Security Invariants
- **Strict Pure-Stdlib Core (`PyYAML` only):** Zero third-party SDK imports in `framework/` or `modules/`; Agent Framework Interop examples (`S1-10`) live strictly under `examples/integrations/agent-frameworks/` with offline stdlib smoke tests.
- **Lock Ordering:** Zero nested locks across `epic_lock`, `board_lock`, `recall_index_lock`, `worktree_lineage_lock`, or any new lock (enforced by `scripts/check_cns_invariants.py`).
- **Brand & License Hygiene:** Use `cns` / `cns_*` / `_cns/` in all new code/docs/tests (dual-reading legacy `_eos/` only inside compatibility shims). Zero private roadmap IDs or enterprise-only adapters (no Azure DevOps or GitLab CI anywhere in public code/docs/tests).
- **MCP Surface (`85` tools total, `core=20`):** Adding `cns_preflight_check` (read-only, excluded from `CORE_PROFILE_TOOLS`) yields `readonly=42`, `owner_readonly=42`, `inbox_only=2`, `core=20`, `cos=83`, `full=85`.

## 2. Pillar Contracts
- **`BUG-01` & `BUG-02`:** Widen CI xdist timing margins (`test_ap2_escalation_breakers.py` `idle_timeout_seconds` & `test_advanced_test_lab.py` macOS ceiling `150s -> 240s`).
- **`BUG-03`:** Deterministic noise-filter patterns in `framework/cns_followon.py` dropping informational status bullets (`No workspace git changes: ...`) and meta-choice bullets (`Pending your choice above: ...`).
- **`S1-01` & `S1-07` (`framework/cns_recall.py`, `framework/epic.py`):** Bump `CARD_INDEX_SCHEMA_VERSION = "4"` (and recall `SCHEMA_VERSION`), storing `author`, `updated_epoch`, `provenance_tier` (`verified_by_receipt` `1.25`/`1.30`, `human_reviewed` `1.15`, `unverified_claim` `1.0`, `draft_note` `0.75`), `has_receipt`, `receipt_sha_valid`, `claimed_by`, `held`, `awaiting`, `reads_paths_json`, `owns_paths_json`, `depends_on_json`, `fast_filed`, `acceptance_present`. Add `find --since <24h|7d|YYYY-MM-DD> --touched-today` and `cns today` (`< 100 ms`, `PRIV-06` safe).
- **`S1-09` (`framework/knowledge.py`, `framework/epic.py`, `framework/streams.py`):** Output provenance coverage metric (`coverage_pct`, `linked_count`, `outputs_total`, `stale_links`, `excluded_drafts`, ranked `unlinked_tail`), `PRIV-06` partitioned (`exclude_private`), exposed via `cns knowledge coverage` / `cns knowledge check --coverage` and Dashboard Knowledge panel.
- **`S1-02` (`framework/cns_board.py`, `framework/epic.py`):** Check caller worktree `.git` op markers (`rebase-merge`, `rebase-apply`, `MERGE_HEAD`, `REBASE_HEAD`, `CHERRY_PICK_HEAD`, `BISECT_LOG`) via `os.lstat` before emitting wake-on-release / `wait-card`; defer wake without advancing `baseline_event_seq` until op clears (or timeout cleanly with `active_git_op` metadata; `--ignore-git-op` opt-out).
- **`S1-03` (`framework/cns_diff.py`, `framework/epic.py`, `framework/cns_site.py`, `framework/site_assets/app.js`):** Snapshot schema `v2` (backward-compatible with `v1`) recording `provenance` (`previous_owner`, `reclaimed_by`, `reclaim_reason`, `liveness_status`, `head_sha`, `last_verify_passed`, `last_verify_head`, `seconds_since_last_commit`, `snapshot_sha256`) + `triage` (`pending|kept|discarded`, pinning `kept` against pruning). CSRF-protected writable `POST /api/card/dirty-diff/triage` + Card Inspector provenance strip & Keep/Discard buttons across all 14 locales.
- **`S1-04` (`framework/cns_proof.py`, `framework/epic.py`, `framework/streams.py`):** Optional `reads_paths` card front-matter list hashed into `Reads Files SHA-256` on `verify`, triggering staleness on drift; post-merge integration re-verify writing HEAD-pinned receipt on merged `main`; opt-in human-only CLI `cns stale --rerun` (default OFF, never in MCP/autopilot/site, verifying receipt integrity + trust + strict test-runner argv allowlist + max-commands/timeout/budget caps + re-pinning strictly on exit 0 & holdout OK).
- **`S1-05` (`framework/cns_worktree.py`, `framework/cns_config.py`):** Opt-in `worktree.clone_mode: standard|cow` (default `standard`) & `worktree.seed_from: []` using APFS `cp -c --` / Linux `cp --reflink=auto --` (`shell=False`) with per-file `shutil.copy2(..., follow_symlinks=False)` fallback, rejecting untrusted tracked config, active git ops, lexical traversal/flags, symlinks at any depth, and secret/env files (`.env*`, `*.pem`, `*.key`, `.ssh`, `.aws`, `.git`, `.cns-local`).
- **`S1-06` (`framework/cns_board.py`, `framework/cns_orchestrator.py`, `framework/cns_config.py`):** `shared_additive_paths` declarations (forbidding broad wildcards and protected/system paths) allowing concurrent claims with structured warnings; pluggable coordinator merge-driver hook executing direct allowlisted `argv` (`shell=False`, never `git -c merge.*.driver=`, bounded timeout, clean fallback to standard `git merge` / `.gitattributes` `merge=union`).
- **`S1-10` (`examples/integrations/agent-frameworks/`):** Zero-core-dependency guides, runnable adapters, and offline stdlib smoke tests for LangGraph, CrewAI, Google ADK, and OpenAI Agents SDK via `cns mcp serve` (`2025-06-18`) and Autopilot worktree runners.
- **`S1-11` (`framework/cns_sandbox.py`, `framework/cns_plan_gate.py`, `examples/integrations/devcontainer-qa/`):** Ephemeral Docker/Colima Devcontainer QA harness (`--cap-drop=ALL`, `--security-opt=no-new-privileges`, non-root `--user`, zero `--privileged`, zero docker/colima socket mounts, loopback-only `127.0.0.1` ports, scrubbed env, CPU/mem/pids/timeout caps, guaranteed `--name`/`--label`/`--cidfile` cleanup & `reap_orphan_containers`, untrusted `devcontainer.json` lifecycle refusal, Colima 3s probe with actionable `colima start` hint) + generic opt-in `deploy_preview` / `rollback_verified` receipt hooks.

## 3. Lean 4 Formal Verification Modules (`#74`–`#77`, `256` states each, `0 sorry`)
- `#74` `PreflightCoherenceGateMatrix.lean` -> `cns_preflight.evaluate_preflight_gate`
- `#75` `WorktreeCowSeedGateMatrix.lean` -> `cns_worktree.evaluate_worktree_cow_seed_gate`
- `#76` `StaleRerunGateMatrix.lean` -> `cns_proof.evaluate_stale_rerun_gate`
- `#77` `DevcontainerQaGateMatrix.lean` -> `cns_sandbox.evaluate_devcontainer_qa_gate`
