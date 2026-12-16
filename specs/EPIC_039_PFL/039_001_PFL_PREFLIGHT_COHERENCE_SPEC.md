---
id: 039_001_PFL_PREFLIGHT_COHERENCE_SPEC
epic: EPIC_039_PFL
title: "Two-Tier Batch & Cross-Epic Preflight Coherence Gate Specification"
status: approved
version: "2.4.0"
---

# 039_001_PFL — Two-Tier Batch & Cross-Epic Preflight Coherence Gate

## 1. Purpose & Design Invariants
Before launching a multi-card batch or `/swarm` wave, SwarmCNS runs an offline, zero-dependency (`pure stdlib + PyYAML`, zero network, zero subprocesses in Tier 1) **Two-Tier Preflight Coherence Gate** (`framework/cns_preflight.py`) to catch hard structural hazards in `< 200 ms` on 100-epic repos without stalling unattended or overnight swarms on soft warnings.

## 2. Two-Tier Architecture
- **Tier 1 — Light Preflight (`mode: light`, default ON, `< 200 ms`, `$0`, zero subprocesses):**
  - Fast-path metadata read: uses SQLite `card_index` when warm or fast bounded 4 KiB front-matter scans (`os.scandir`, `O_NOFOLLOW`) over selected/active epics — never invokes `git` or `docker`.
  - **Hard Blockers (`severity: hard`):**
    1. `PRIVACY_PARTITION_ERROR`: privacy boundary violation or unreadable posture.
    2. `KILL_SWITCH_ACTIVE` / `BOARD_PAUSED`: `.cns-board/kill_switch.json` or paused control plane.
    3. `MISSING_PREREQUISITE`: a selected card lists a `depends_on` card that is neither `done` nor included in the selected batch.
    4. `CYCLIC_DEPENDENCY`: dependency cycle inside the selected batch.
    5. `OWNS_PATHS_COLLISION`: two selected cards (or a selected card and an `in_progress` card) claim overlapping `owns_paths` that are not declared in `shared_additive_paths`.
    6. `BLOCKED_OR_AWAITING`: a selected card is `blocked` or `awaiting: owner` / `quarantine: true`.
  - **Soft Warnings (`severity: warn`, never block in `block_on: hard_only`):**
    1. `CROSS_EPIC_MIX`: selected cards span `>= 2` distinct epics (recommends Tier 2 Deep Preflight).
    2. `OUT_OF_SEQUENCE_EPIC`: selected epic/stage jumps ahead of an earlier active dependent stage.
    3. `FAST_FILED_OR_THIN_AC`: selected card has `fast_filed: true` or placeholder `<What 'done' means...>` acceptance criteria.
    4. `UNVETTED_DRAFT`: selected card has `review_status: draft`.
    5. `SINGLE_EPIC_COHESIVE`: when all selected cards belong to one already-planned active epic with zero thin/unvetted cards, Tier 2 Deep is explicitly skipped (`recommend_deep: false`).
- **Tier 2 — Deep Preflight (`mode: deep` or `--deep-preflight`, default OFF):**
  - Runs Tier 1 plus cross-seam checks: `reads_paths` cross-card overlap map, stale receipt/evidence checks on upstream prerequisites, shared-hub file collision warnings, and suggested bridge/serialization order for cross-epic batches.

## 3. Non-Blocking Overnight Swarm Discipline & Config Schema
In `cns/cns_repo_config.yaml`:
```yaml
preflight:
  mode: light          # light (default) | off | deep
  block_on: hard_only  # hard_only (default) | warn_only
```
- `block_on: hard_only`: blocks (exit `2`) **only** on hard blockers; soft warnings exit `0` with structured `warnings[]` so overnight swarms never stall on minor notices.
- `block_on: warn_only`: strict mode (also blocks on soft warnings).
- CLI flags: `cns preflight [--cards ...] [--epics ...] [--specs ...] [--light|--deep|--deep-preflight] [--skip-preflight] [--force-preflight] [--receipt preflight_ok:<sha>] [--exclude-private] [--json]`.

## 4. Deterministic `preflight_ok:<sha>` Receipt Contract
- Computed as `preflight_ok:` + first 16 hex chars of SHA-256 over canonical sorted JSON (`separators=(",", ":")`) containing `{schema: 1, tier, privacy_partition: "public"|"full", target_uids: sorted, card_digests: sorted(uid -> mtime_ns/size/status), hard_codes: sorted}` — strictly excluding volatile timestamps or elapsed timings.
- Passing `--receipt preflight_ok:<sha>` (e.g., embedded in a `/swarm` launch prompt) validates against the live canonical digest; on match (and without `--force-preflight`), returns `allow_receipt_cached` immediately without re-running deep scans.

## 5. PRIV-06 Partitioning & MCP Exposure
- When `exclude_private=True` (including `readonly` / `cns_mcp_http` / `multi_user`), strip private epics/cards/streams **before** building graphs or computing `preflight_ok:<sha>`, and scrub any private identifiers from diagnostics.
- Read-only MCP tool: `cns_preflight_check` (`tier="read"`, `effect_class="read"`, `readOnlyHint=True`, `idempotentHint=True`, `openWorldHint=False`), **not** added to `CORE_PROFILE_TOOLS` (keeping `core=20` and total `85`: `readonly=42`, `owner_readonly=42`, `inbox_only=2`, `core=20`, `cos=83`, `full=85`).

## 6. Formal Lean 4 Gate (`#74` `PreflightCoherenceGateMatrix.lean`, 256 states)
Pure Python evaluator `evaluate_preflight_gate(privacy_partition_ok, preflight_enabled, skip_requested, force_requested, has_valid_receipt, has_hard_blocker, has_warning, block_on_warnings)`:
1. `!privacy_partition_ok` -> `deny_privacy_partition_error` (`allow=False`)
2. `!preflight_enabled` -> `allow_preflight_off` (`allow=True`)
3. `skip_requested` -> `allow_skipped` (`allow=True`)
4. `has_valid_receipt and not force_requested` -> `allow_receipt_cached` (`allow=True`)
5. `has_hard_blocker` -> `deny_hard_blocker` (`allow=False`)
6. `has_warning and block_on_warnings` -> `deny_warning_strict` (`allow=False`)
7. `has_warning` -> `allow_with_warnings` (`allow=True`)
8. else -> `allow_clean` (`allow=True`)
