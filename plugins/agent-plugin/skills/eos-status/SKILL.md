---
name: eos-status
description: Read-only EOS pulse — active epics X/Y done, remaining tasks, live worktrees, Owner Inbox/decisions, unread board directives, and blockers.
license: AGPL-3.0
---

# /eos-status — Read-Only EOS Pulse

Inspect live EOS repository status without modifying any files or claiming cards.

## 1. Read Live State

1. Read `specs/EOS_HOME.md` and each active epic's `_eos/STATE.md`.
2. Run read-only EOS status commands:
   ```sh
   python3 eos/epic.py board status
   python3 eos/epic.py ready --epic <EPIC_DIR>
   python3 eos/epic.py inbox list --epic <EPIC_DIR>
   python3 eos/epic.py worktree list
   python3 eos/epic.py board presence
   python3 eos/epic.py board read --for coordinator --unread
   python3 eos/epic.py stale --check-backlog
   ```
   *(Use `~/.eos/bin/eos --repo <path> ...` for external/`multi_user` repos, or `framework/epic.py` inside the EOS source repo.)*

## 2. Report Concise Pulse

Summarize clearly in chat:
- **Active Epics:** `X/Y` done, current gate, and remaining ready/open tasks.
- **Live Worktrees & Fleet:** active sessions in `.eos-board/presence.json` and clean/dirty worktrees.
- **Inbox & Decisions:** pending `OWNER_INBOX.md` items or open `## Decisions for you`.
- **Board Directives & Blockers:** unread `.eos-board/` directives, pause state, and `blocked` cards.
