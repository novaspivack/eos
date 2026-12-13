---
description: Read-only SwarmCNS pulse — active epics X/Y done, remaining tasks, live worktrees, Owner Inbox/decisions, unread board directives, and blockers.
---

# /cns-status — Read-Only SwarmCNS Pulse

Optional filter/scope: `$ARGUMENTS`

Strictly read-only — do not modify files or claim cards.

1. Read `specs/CNS_HOME.md` and each active epic's `_cns/STATE.md`.
2. Run:
   ```sh
   python3 cns/epic.py board status
   python3 cns/epic.py ready --epic <EPIC_DIR>
   python3 cns/epic.py inbox list --epic <EPIC_DIR>
   python3 cns/epic.py worktree list
   python3 cns/epic.py board presence
   python3 cns/epic.py board read --for coordinator --unread
   python3 cns/epic.py stale --check-backlog
   ```
3. Summarize concisely:
   - Active epics (`X/Y` done, gate, remaining tasks)
   - Live worktrees and `.cns-board/presence.json` fleet
   - Pending `OWNER_INBOX.md` items and open decisions
   - Unread `.cns-board/` directives, pause state, and `blocked` cards
