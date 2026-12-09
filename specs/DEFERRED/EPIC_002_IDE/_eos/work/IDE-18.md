---
id: IDE-18
title: "First-Class Native Git Worktree Engine, IDE Worktree Interop (Antigravity/Claude/Cursor/Devin) & eos rewind Negative-Memory Time-Travel"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_024_WKT/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, worktree, antigravity, rewind, rollback, concurrency, reliability, next-release]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-18 — First-Class Native Git Worktree Engine, IDE Worktree Interop & `eos rewind`

## Scope

Replace EOS's legacy disabled worktree stub (`worktree.enabled: false` / legacy `worktree_common` references in `framework/epic.py`) with a **first-class, zero-dependency Git Worktree Engine** that natively interoperates with IDE-managed worktrees (including Antigravity's native worktree integration, Claude Code `--worktree`, Cursor, and Devin Bots) and adds safe card-level rollback with structured "Negative Memory":

1. **Native Pure-Stdlib Worktree Lifecycle (`framework/eos_worktree.py` + `epic.py worktree`):**
   - Replace legacy missing `worktree_common` / `worktree_cap_check` hooks with a clean, portable, pure-stdlib Git worktree module supporting:
     - `epic.py claim <ID> --worktree` (or `epic.py worktree spawn <ID>`): creates a sibling worktree outside `repo_root` on a unique branch, records `worktree` and `branch` on the card, and supports an explicit opt-in `.eos-local/worktree_env_allowlist` for safe non-tracked local dev dependencies.
     - **Native IDE Worktree Interop:** automatically detects and binds externally created worktrees (Antigravity native worktrees, Claude Code `--worktree`, Cursor, Devin Bots) via `git worktree list --porcelain`, ensuring primary-checkout lock coordination (`--git-common-dir`), `DOC-08` unmerged-worktree hygiene, and zero double-worktree conflicts.
     - **Fail-Closed Merge Gate on Release:** `epic.py release <ID> --status done` mechanically verifies `git merge-base --is-ancestor <branch> <target>` (or clean PR ref) and warns/blocks on uncommitted worktree files before allowing completion.
     - **Safe Non-Destructive Cleanup (`epic.py worktree gc --dry-run | --confirm`):** lists only fully merged, clean, closed-card worktrees; never deletes dirty or unmerged worktrees.
2. **Time-Travel Checkpoints & "Negative Memory" Rewind (`epic.py rewind <ID>`):**
   - Automatically stamps a lightweight Git ref (`refs/eos/pre-claim/<CARD_ID>/<claim_epoch>`) at `claim` time.
   - When an attempt stalls, fails verification, or exceeds budget, `epic.py rewind <ID>` (paired with `IDE-13` dirty diff inspection):
     - Archives a bounded, secret-redacted summary of the failed diff + failing test/verify log into gitignored `.eos-local/attempts/` (never silently deleting user work),
     - Appends a compact structured **`## Prior Attempt Summary (Do Not Repeat)`** note onto the card (or `.eos-local` brief injection) so the next agent inherits concrete **Negative Memory** (*what approach was tried and why it failed*) instead of repeating the same dead-end loop, and
     - Resets the card cleanly to `todo`.

## Acceptance

- Legacy disabled `worktree_common` / `worktree_cap_check` stubs cleanly replaced or retired with full test coverage (`tests/test_worktree_lifecycle.py`) and updated `docs/ARCHITECTURE.md` / `docs/VERIFICATION.md`.
- Pure policy gate `evaluate_worktree_release_gate()` exported to Lean 4 (`decide`, `0 sorry`, `0 axiom`) verifying fail-closed merge-ancestor and dirty-tree invariants.
- Verified interoperability tests simulating Antigravity, Claude Code, and manual linked worktrees sharing a single primary checkout lock (`--git-common-dir`).
- `eos rewind` preserves failed attempt patches non-destructively, never runs `git reset --hard` on unarchived dirty work, and injects secret-redacted Negative Memory cleanly.

## Key facts

- Currently `worktree.enabled: false` and `validate.worktree_check: false` remain disabled in `framework/eos_repo_config.yaml` because original source-project helpers (`worktree_common.py`, `worktree_cap_check.py`) were intentionally omitted when EOS was extracted into a universal framework (`examples/worktrees/README.md`).
- As IDEs (Antigravity, Claude Code, Cursor, Devin) ship native worktree management, first-class EOS worktree interop becomes essential to prevent split-brain state and orphaned unmerged branches.

## History

- 2026-12-08 17:30 ET — created (deferred) during post-`v1.3.1` roadmap planning, incorporating native Antigravity/IDE worktree interop and `eos rewind` negative memory.
- 2026-12-08 22:36 ET — status deferred → moved. Promoted into EPIC_024_WKT/S1-01 (EOS v1.5.0 Power Fleet Pack, 100% Free / AGPL-3.0).

## Remaining

- Audit Antigravity's newly released native worktree layout/conventions before finalizing the `EPIC_021_*` implementation spec.
