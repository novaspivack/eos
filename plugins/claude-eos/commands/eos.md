---
description: Smart EOS cockpit — onboard new repos with eos init or rehydrate specs/EOS_HOME.md, active epics, Inbox, ready cards, and execute under EOS discipline.
---

# /eos — Smart EOS Cockpit

User goal / context (optional): `$ARGUMENTS`

1. **Detect EOS state:** Check whether `specs/EOS_HOME.md` and `eos/epic.py` (or `framework/epic.py` inside the EOS source repo) exist.
   - If missing: preview non-destructive onboarding with `eos init --dry-run` (or `uvx epic-operating-system init --dry-run`) and confirm before running `eos init`.
2. **Rehydrate live state:** Read `specs/EOS_HOME.md`, the active epic's `_eos/STATE.md`, `_eos/OWNER_INBOX.md`, and append-only `_eos/DECISIONS.md`. Run:
   ```sh
   python3 eos/epic.py board status
   python3 eos/epic.py board presence
   python3 eos/epic.py ready --epic <EPIC_DIR>
   python3 eos/epic.py worktree list
   ```
   *(Substitute `framework/epic.py` inside EOS itself, or `~/.eos/bin/eos --repo <path> ...` for external/`multi_user` repos.)*
3. **Act or summarize:**
   - If `$ARGUMENTS` is empty: summarize active epics (`X/Y` done), top ready cards, pending Inbox/decisions, unread `.eos-board/` directives, and active worktrees.
   - If `$ARGUMENTS` specifies a goal: claim the matching card (`epic.py claim` with `--owns-paths`) before editing, implement cleanly, run `epic.py verify`, release (`epic.py release`), and checkpoint (`epic.py checkpoint`).
4. **Companion slash commands:** Use `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-panel`, `/eos-flow`, `/eos-design`, `/eos-audit`, `/eos-harden`, and `/eos-govern` for focused EOS workflows.
