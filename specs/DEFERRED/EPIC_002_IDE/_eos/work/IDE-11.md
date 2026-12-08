---
id: IDE-11
title: "Conversation Forking Safety (Antigravity v2.39.0 /fork): session_id Fencing on Claim/Release & Forked-Worktree Rules"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_019_TRK/S1-02"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, antigravity, fork, concurrency, safety, worktree, rules, v1.2.2, v1.3.0]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-11 — Conversation Forking Safety (Antigravity `v2.39.0` `/fork`): `session_id` Fencing on `claim`/`release` & Forked-Worktree Rules

## Scope

Protect EOS repositories against split-brain collisions when developers use **Conversation Forking** (introduced in Antigravity `v2.39.0` — *"Fork in Current Folder"* and *"Fork in New Git Worktree"*, plus CLI `/fork`):

1. **Root Risk:** Conversation forking branches the transcript into a new conversation ID without cloning running OS worker processes — *however*, the forked chat inherits the parent chat's entire LLM memory, including the belief that it is `--agent <parent-handle>` and still owns cards claimed before the fork. Because `epic.py` resolves `_eos/` and `.eos-board/` onto the primary checkout via `git rev-parse --git-common-dir` (even from a newly forked Git worktree), a forked chat reusing the parent's `--agent` handle could accidentally edit, `release`, or launch a duplicate `/swarm` over the parent chat's live cards.
2. **Mechanical `session_id` Fencing (`framework/epic.py` & `framework/eos_board.py`):**
   - `epic.py claim` already records `session_id:` on claimed cards (and in `.eos-board/presence.json`).
   - Enforce optional/automatic `session_id` verification on `claim` (re-claim/expand) and `release`: when a card has a live non-empty `session_id` AND the caller supplies a **different** non-empty `--session-id` (or environment session ID) while reusing the **same** `--agent` name, fail closed with `ForkedSessionError` (exit code `2`) advising the forked chat to pick a distinct `--agent` handle or wait for / coordinate with the parent session (explicit human/reclaim override via `epic.py reclaim`).
   - Add a Lean 4 / property-fuzz check covering `(agent_match, session_id_present, session_id_match)` fail-closed semantics.
3. **Fork-Aware Agent Rules (`instructions/EOS_AGENT_RULES.md` §8.4 / §8.6 & `instructions/AGENTS.example.md`):**
   - Document explicit rules for forked conversations (*"Fork in Current Folder"* vs. *"Fork in New Git Worktree"*):
     - Immediately run `epic.py board presence`, `git status`, and `git worktree list` to verify live ownership before touching code or `_eos/`.
     - Never assume inherited ownership of cards claimed before the fork, never `release` a parent chat's live card, and never launch a duplicate `/swarm` on an epic that already has an active coordinator on `.eos-board/presence.json`.
     - Always adopt a distinct `--agent` handle (e.g., `<tool>-fork-<short>`) and register the forked worktree via `--worktree` / `--branch` if doing independent code work (remembering `DOC-08` flags unmerged forked worktrees).

## Acceptance

- `epic.py claim` and `epic.py release` fail closed when a different `session_id` collides on the same `--agent` handle of an active card, with clear remediation messaging and unit + property tests.
- `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, and `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md` document Antigravity `v2.39.0` Conversation Forking safety cleanly (passing `epic.py check-rules --strict`).
- All EOS invariants (`scripts/check_eos_invariants.py`), Lean export sync, and `pytest -q` pass cleanly.

## Key facts

- Antigravity `v2.39.0` (Dec 8, 2026) adds Conversation Forking ("Fork in Current Folder" and "Fork in New Git Worktree") alongside Personal Gemini API keys.
- EOS's existing `git-common-dir` resolution + `DOC-08` unmerged-worktree Doctor check already guard worktree hygiene; `session_id` fencing closes the remaining forked-transcript identity-reuse gap.

## History

- 2026-12-08 08:39 ET — created (deferred) as a `v1.2.2` / `v1.3.0` candidate per owner request.
- 2026-12-08 09:04 ET — status deferred → moved. Promoted into EPIC_019_TRK/S1-02 for EOS v1.3.0 release

## Remaining

- Promote alongside `IDE-10` (or ship as a focused `v1.2.2` hardening patch) when ready.
