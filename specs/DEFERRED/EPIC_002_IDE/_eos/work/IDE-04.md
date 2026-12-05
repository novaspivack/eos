---
id: IDE-04
title: "File-scope overlap guards: owns_paths claim-time refusal, active-agent worktree guard, and release diff check"
stage: IDE
lane: null
gate: null
status: deferred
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

Add optional file-level anti-collision guardrails on top of card-level POSIX `flock` claiming:
1. Optional `owns_paths:` (file/glob list) on work cards; `epic.py claim` checks all currently claimed `in_progress` cards across the repo and refuses overlapping file scopes at claim time unless explicit `--allow-overlap --worktree <PATH>` is passed.
2. Optional active-agent worktree guard requiring `--worktree` + `--branch` (or strictly disjoint `owns_paths:`) whenever another card is already `in_progress` in the same repo.
3. Optional release-time diff scope check (`git diff --name-only`) warning/flagging when an agent modified files outside its declared `owns_paths:` or inside another active card's claimed paths.

## Acceptance

Revisit after live multi-IDE collision lab testing (Claude Code + Codex + Antigravity); decide which of the three guardrails to add to `framework/epic.py` and `instructions/EOS_AGENT_RULES.md` with full unit/concurrency tests.

## Key facts

- Card-level `epic.py claim` already serializes same-card races via POSIX `flock` CAS and blocks cross-agent hijacks.
- Two separate ready cards without `depends_on` that touch the same file currently rely on isolated `git worktree`s + Git merge conflict detection rather than claim-time path overlap refusal.

## History

- 2026-12-05 13:12 ET — created (deferred) following public feedback stress-testing concurrent same-function renames across multiple IDEs.

## Remaining

- Evaluate live multi-IDE collision-lab results, then promote to an active `EPIC_001_EOS` card via `moved` if approved.
