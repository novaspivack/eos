---
description: Read-only EOS pulse — active epics X/Y done, remaining tasks, live worktrees, Owner Inbox/decisions, unread board directives, and blockers.
---

# /eos-status — Read-Only EOS Pulse

Optional filter/scope: `$ARGUMENTS`

Strictly read-only — do not modify files or claim cards.

1. Read `specs/EOS_HOME.md` and each active epic's `_eos/STATE.md`.
2. Run:
   ```sh
   python3 eos/epic.py board status
   python3 eos/epic.py ready --epic <EPIC_DIR>
   python3 eos/epic.py inbox list --epic <EPIC_DIR>
   python3 eos/epic.py worktree list
   python3 eos/epic.py board presence
   python3 eos/epic.py board read --for coordinator --unread
   python3 eos/epic.py stale --check-backlog
   ```
3. Summarize concisely:
   - Active epics (`X/Y` done, gate, remaining tasks)
   - Live worktrees and `.eos-board/presence.json` fleet
   - Pending `OWNER_INBOX.md` items and open decisions
   - Unread `.eos-board/` directives, pause state, and `blocked` cards
