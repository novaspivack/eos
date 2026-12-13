---
name: cns
description: Smart SwarmCNS cockpit — onboard new repos with cns init or rehydrate specs/CNS_HOME.md, active epics, Inbox, ready cards, and execute under SwarmCNS discipline.
license: Apache-2.0
---

# /cns — Smart SwarmCNS Cockpit

Run SwarmCNS state detection and either onboard the repository or execute under SwarmCNS discipline.

## 1. Detect Repository SwarmCNS State

Check whether `specs/CNS_HOME.md` and `cns/epic.py` (or `framework/epic.py` inside the SwarmCNS source repo) exist in the workspace.

- **If not initialized:** Preview non-destructive onboarding first and confirm before writing:
  ```sh
  cns init --dry-run
  ```
  *(Or `uvx swarmcns init --dry-run` if `eos` is not yet on `PATH`; apply with `cns init` once confirmed.)*

## 2. Rehydrate Live State (When Initialized)

Read live Markdown state before acting (never rely on chat memory):

1. Check pause/board state and unread directives:
   ```sh
   python3 cns/epic.py board status
   python3 cns/epic.py board presence
   ```
   *(Substitute `framework/epic.py` inside SwarmCNS itself, or `~/.cns/bin/cns --repo <path> ...` for external/`multi_user` repos.)*
2. Read `specs/CNS_HOME.md`, the active epic's `_cns/STATE.md`, `_cns/OWNER_INBOX.md`, and append-only `_cns/DECISIONS.md`.
3. Inspect ready cards and worktrees:
   ```sh
   python3 cns/epic.py ready --epic <EPIC_DIR>
   python3 cns/epic.py worktree list
   ```

## 3. Execute or Report

- **If no goal was supplied:** Summarize active epics (`X/Y` done), top ready cards, pending Inbox/decisions, unread `.cns-board/` directives, and active worktrees.
- **If a goal was supplied:** Claim the matching card (`epic.py claim` with `--owns-paths`) before editing, implement cleanly, run `epic.py verify <ID> --epic <EPIC_DIR> -- <cmd>`, release (`epic.py release`), and checkpoint (`epic.py checkpoint`).

## 4. Companion Slash Commands

Use `/cns-status`, `/cns-next`, `/cns-card`, `/cns-bug`, `/cns-ship`, `/cns-rewind`, `/cns-top`, `/cns-plan`, `/cns-crucible`, `/cns-panel`, `/cns-flow`, `/cns-design`, `/cns-audit`, `/cns-harden`, and `/cns-govern` for focused SwarmCNS workflows.
