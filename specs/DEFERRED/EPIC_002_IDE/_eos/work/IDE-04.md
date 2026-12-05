---
id: IDE-04
title: "File-scope overlap guards: owns_paths claim-time refusal, active-agent worktree guard, and release diff check"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_001_EOS/S3-03"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, concurrency, coordination]
created: "2026-12-05"
updated: "2026-12-05"
---

# IDE-04 — File-scope overlap guards: owns_paths claim-time refusal, active-agent worktree guard, and release diff check

## Scope

Add optional file-level and worktree-aware anti-collision guardrails on top of card-level POSIX `flock` claiming:
1. **Primary-checkout claim resolution (`git rev-parse --git-common-dir`):** Ensure `epic.py claim` / `release` invoked from inside a `git worktree` automatically resolves (or warns/redirects to) the shared primary checkout's `_eos/` so claims are always globally visible across all worktrees and IDEs.
2. **Declared file scopes (`owns_paths:`) & optional strict path-locking (`strict_path_locks`):** Allow cards to declare optional `owns_paths:` file/glob lists.
   - **Shared working tree (no `--worktree`):** Hard-refuse claiming a second card whose `owns_paths:` overlaps any currently claimed `in_progress` card (preventing simultaneous same-file clobbering on `main`).
   - **Isolated `git worktree`s (`--worktree` + `--branch`):** Configurable policy—default warns on overlap and allows parallel work (letting Git surface semantic conflicts cleanly at merge time), while `strict_path_locks: true` refuses overlaps even across worktrees when zero merge conflicts are desired upfront.
3. **Active-agent worktree guard:** Optional guard requiring `--worktree` + `--branch` (or strictly disjoint `owns_paths:`) whenever another card is already `in_progress` in the same repo.
4. **Release-time diff scope check (`git diff --name-only`):** On `epic.py release`, warn/flag if an agent modified files outside its declared `owns_paths:` or inside another active card's claimed paths.

## Acceptance

Revisit after Clean-Room Test 3 (uncoached multi-IDE runs across Claude Code, Codex, and Antigravity); design the exact config keys (`eos_repo_config.yaml`), CLI flags, and rule updates in `framework/epic.py` and `instructions/EOS_AGENT_RULES.md` with full concurrency/worktree tests.

## Key facts

- Card-level `epic.py claim` already serializes same-card races via POSIX `flock` CAS and blocks cross-agent hijacks.
- Live Test 2 (2026-12-05) confirmed that isolated worktrees + branches protect both agents' working trees and `_eos/` during contradictory same-function renames and surface exact Git merge conflicts, while also surfacing the need for `git-common-dir` primary-checkout claim resolution.

## History

- 2026-12-05 13:12 ET — created (deferred) following public feedback stress-testing concurrent same-function renames across multiple IDEs.
- 2026-12-05 13:39 ET — expanded with primary-checkout `git-common-dir` claim resolution and shared-tree vs. worktree `strict_path_locks` policy distinction from live Test 2 debrief.
- 2026-12-05 14:10 ET — status deferred → moved. Promoted to active EPIC_001_EOS/S3-03

## Remaining

- Evaluate live multi-IDE collision-lab results, then promote to an active `EPIC_001_EOS` card via `moved` if approved.
