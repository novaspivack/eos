---
name: eos
description: Smart EOS cockpit — onboard new repos with eos init or rehydrate specs/EOS_HOME.md, active epics, Inbox, ready cards, and execute under EOS discipline.
license: AGPL-3.0
---

# /eos — Smart EOS Cockpit

Run EOS state detection and either onboard the repository or execute under EOS discipline.

## 1. Detect Repository EOS State

Check whether `specs/EOS_HOME.md` and `eos/epic.py` (or `framework/epic.py` inside the EOS source repo) exist in the workspace.

- **If not initialized:** Preview non-destructive onboarding first and confirm before writing:
  ```sh
  eos init --dry-run
  ```
  *(Or `uvx epic-operating-system init --dry-run` if `eos` is not yet on `PATH`; apply with `eos init` once confirmed.)*

## 2. Rehydrate Live State (When Initialized)

Read live Markdown state before acting (never rely on chat memory):

1. Check pause/board state and unread directives:
   ```sh
   python3 eos/epic.py board status
   python3 eos/epic.py board presence
   ```
   *(Substitute `framework/epic.py` inside EOS itself, or `~/.eos/bin/eos --repo <path> ...` for external/`multi_user` repos.)*
2. Read `specs/EOS_HOME.md`, the active epic's `_eos/STATE.md`, `_eos/OWNER_INBOX.md`, and append-only `_eos/DECISIONS.md`.
3. Inspect ready cards and worktrees:
   ```sh
   python3 eos/epic.py ready --epic <EPIC_DIR>
   python3 eos/epic.py worktree list
   ```

## 3. Execute or Report

- **If no goal was supplied:** Summarize active epics (`X/Y` done), top ready cards, pending Inbox/decisions, unread `.eos-board/` directives, and active worktrees.
- **If a goal was supplied:** Claim the matching card (`epic.py claim` with `--owns-paths`) before editing, implement cleanly, run `epic.py verify <ID> --epic <EPIC_DIR> -- <cmd>`, release (`epic.py release`), and checkpoint (`epic.py checkpoint`).

## 4. Companion Slash Commands

Use `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-panel`, `/eos-flow`, `/eos-design`, `/eos-audit`, `/eos-harden`, and `/eos-govern` for focused EOS workflows.
