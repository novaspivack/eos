---
id: EPIC_024_WKT
title: "First-Class Native Git Worktree Engine, IDE Worktree Interop & eos rewind Negative-Memory Time-Travel"
status: complete
scope: "Replace legacy disabled worktree stubs with a pure-stdlib native Git Worktree Engine (framework/eos_worktree.py), automatic IDE worktree interop (Antigravity/Claude Code/Cursor/Devin via git worktree list --porcelain and --git-common-dir), squash-merge-safe release gating, non-destructive worktree gc, and eos rewind Negative-Memory time-travel (framework/eos_rewind.py), backed by Lean 4 decide matrices, bounded TLA+ model, AST/safety ratchets, chaos fuzzing, 14-language Dashboard UI, and 8-language docs sync (designed from deferred IDE-18 for a future post-EPIC_020_GRD release)."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# First-Class Native Git Worktree Engine, IDE Worktree Interop & `eos rewind` — Charter

## Goal and north star

Eliminate parallel-agent Git index collisions, split-brain `_eos/` state drift, and infinite AI retry loops by delivering:
1. **First-Class Native Git Worktree Engine (`framework/eos_worktree.py`):** Zero-dependency worktree spawning (`claim --worktree`, `worktree {list,spawn,bind,check,gc}`), sibling-worktree boundary validation fixing the live `is_relative_to(repo_root)` containment bug, squash-merge-safe merge verification, and non-destructive `worktree gc --dry-run | --confirm`.
2. **Native IDE Worktree Interop:** Automatic discovery and binding of external IDE-created worktrees (Antigravity, Claude Code `--worktree`, Cursor, Devin, manual linked trees) via `git worktree list --porcelain` and `--git-common-dir` primary-checkout `_eos/` synchronization, plus upgraded `DOC-08` hygiene.
3. **Time-Travel Checkpoints & Negative Memory (`framework/eos_rewind.py` / `epic.py rewind <ID>`):** Automatic lightweight `refs/eos/pre-claim/...` checkpoint refs stamped on `claim`, **archive-before-reset** persistence of bounded secret-redacted patches & failure logs into `.eos-local/attempts/` (`0o600`), stale `verify` receipt invalidation, `rework_rewind` FinOps ledger recording, and secret-safe `## Prior Attempt Summary (Do Not Repeat)` Negative Memory injection.
4. **Formal & UI Rigor:** Two zero-`sorry` Lean 4 `decide` proof matrices (`WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`), bounded `EOSWorktreeRewind.tla` (`Fixed` + `Buggy`), AST/safety ratchets, chaos fuzzing, 14-language RTL-safe Dashboard Worktree & Rewind UI, and 8-language front-door docs sync.

## Scope and non-goals

- **In scope:** `S1-01` (`framework/eos_worktree.py` + unit tests), `S1-02` (`framework/eos_rewind.py` + unit tests), `S1-03` (`epic.py`, `eos_config.py`, `eos_doctor.py` `DOC-08`, `eos_mcp.py`, `eos_orchestrator.py`, `eos_repo_config.yaml` wiring + integration tests), `S2-01` (Lean 4 matrices, `EOSWorktreeRewind.tla`, AST/safety ratchets, chaos fuzz suite), `S2-02` (14-language RTL-safe Dashboard Worktree & Rewind UI + tests), `S3-01` (handbook, `examples/worktrees/README.md` update, Assistant Knowledge, `install.py` packaging, canonical docs), and `S3-02` (8-language `docs/i18n/` sync, Chrome QA, cold `@verifier`, full verification suite).
- **Not in scope:** Destructive `git reset --hard` or `git worktree remove --force` on unarchived dirty work; embedding raw diff hunks or secrets into Git-tracked `_eos/work/<ID>.md` files; modifying `framework/`, `docs/`, or `specs/EPIC_020_GRD/` during this scaffold wave; or bundling `EPIC_024_WKT` into `EPIC_020_GRD` (ships on a future post-`EPIC_020_GRD` release track TBD).
- **Interface with other epics:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-18.md` (`IDE-18` remains `status: deferred` until Project Owner runs `epic.py promote`); coordinates seams with `EPIC_020_GRD` (`eos_diff.py`, `eos_privacy.py`), `EPIC_021_PRF` (PR Proof Packet merge checks & receipt invalidation), `EPIC_022_ONB` (`eos init` & `eos replay`), `EPIC_023_TOP` (`eos top` & `rework_rewind` FinOps), `EPIC_025_ECO`, and `EPIC_026_AUT` (Autopilot worktree spawning & auto-rewind).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, zero-dependency Python 3.10+ stdlib + `PyYAML` core), `024_000_WKT_MASTER_ORCHESTRATION.md`, and `024_001_WKT_CRUCIBLE_AND_SPEC.md`. Preserve Archive-Before-Reset (`evaluate_rewind_gate`), `--git-common-dir` primary `_eos/` authority, zero network imports, zero `shell=True`, and zero secret/raw-diff leakage into tracked files.

## Specs

- `024_000_WKT_MASTER_ORCHESTRATION.md` — Master orchestration, 5-pillar synthesis, wave plan, cross-epic seams, and open Project Owner decisions.
- `024_001_WKT_CRUCIBLE_AND_SPEC.md` — 4-lens Crucible, hidden technical landmines, formal gate specs, and 5-pillar technical specification.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
