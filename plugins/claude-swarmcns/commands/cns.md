---
description: Smart SwarmCNS cockpit — onboard new repos with cns init or rehydrate specs/CNS_HOME.md, active epics, Inbox, ready cards, and execute under SwarmCNS discipline.
---

# /cns — Smart SwarmCNS Cockpit

User goal / context (optional): `$ARGUMENTS`

1. **Detect SwarmCNS state:** Check whether `specs/CNS_HOME.md` and `cns/epic.py` (or `framework/epic.py` inside the SwarmCNS source repo) exist.
   - If missing: preview non-destructive onboarding with `cns init --dry-run` (or `uvx swarmcns init --dry-run`) and confirm before running `cns init`.
2. **Rehydrate live state:** Read `specs/CNS_HOME.md`, the active epic's `_cns/STATE.md`, `_cns/OWNER_INBOX.md`, and append-only `_cns/DECISIONS.md`. Run:
   ```sh
   python3 cns/epic.py board status
   python3 cns/epic.py board presence
   python3 cns/epic.py ready --epic <EPIC_DIR>
   python3 cns/epic.py worktree list
   ```
   *(Substitute `framework/epic.py` inside SwarmCNS itself, or `~/.cns/bin/cns --repo <path> ...` for external/`multi_user` repos.)*
3. **Act or summarize:**
   - If `$ARGUMENTS` is empty: summarize active epics (`X/Y` done), top ready cards, pending Inbox/decisions, unread `.cns-board/` directives, and active worktrees.
   - If `$ARGUMENTS` specifies a goal: claim the matching card (`epic.py claim` with `--owns-paths`) before editing, implement cleanly, run `epic.py verify`, release (`epic.py release`), and checkpoint (`epic.py checkpoint`).
4. **Companion slash commands:** Use `/cns-status`, `/cns-next`, `/cns-card`, `/cns-bug`, `/cns-ship`, `/cns-rewind`, `/cns-top`, `/cns-plan`, `/cns-crucible`, `/cns-panel`, `/cns-flow`, `/cns-design`, `/cns-audit`, `/cns-harden`, and `/cns-govern` for focused SwarmCNS workflows.
