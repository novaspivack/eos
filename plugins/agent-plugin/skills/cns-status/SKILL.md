---
name: cns-status
description: Read-only SwarmCNS pulse — active epics X/Y done, remaining tasks, live worktrees, Owner Inbox/decisions, unread board directives, and blockers.
license: Apache-2.0
---

# /cns-status — Read-Only SwarmCNS Pulse

Inspect live SwarmCNS repository status without modifying any files or claiming cards.

## 1. Read Live State

1. Read `specs/CNS_HOME.md` and each active epic's `_cns/STATE.md`.
2. Run read-only SwarmCNS status commands:
   ```sh
   python3 cns/epic.py board status
   python3 cns/epic.py ready --epic <EPIC_DIR>
   python3 cns/epic.py inbox list --epic <EPIC_DIR>
   python3 cns/epic.py worktree list
   python3 cns/epic.py board presence
   python3 cns/epic.py board read --for coordinator --unread
   python3 cns/epic.py stale --check-backlog
   ```
   *(Use `~/.cns/bin/cns --repo <path> ...` for external/`multi_user` repos, or `framework/epic.py` inside the SwarmCNS source repo.)*

## 2. Report Concise Pulse

Summarize clearly in chat:
- **Active Epics:** `X/Y` done, current gate, and remaining ready/open tasks.
- **Live Worktrees & Fleet:** active sessions in `.cns-board/presence.json` and clean/dirty worktrees.
- **Inbox & Decisions:** pending `OWNER_INBOX.md` items or open `## Decisions for you`.
- **Board Directives & Blockers:** unread `.cns-board/` directives, pause state, and `blocked` cards.
