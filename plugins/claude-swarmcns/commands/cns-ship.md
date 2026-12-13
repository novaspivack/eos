---
description: Run full SwarmCNS pre-push verification gate — check-pr, stale, check-privacy, validate, check-rules, unread board directives, and clean git status.
---

# /cns-ship — Pre-Push Verification Gate

Optional target epic/branch: `$ARGUMENTS`

Run every mandatory SwarmCNS pre-push gate (all must exit `0`) before pushing or tagging:

```sh
python3 cns/epic.py check-pr --strict
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py gc --shipped --dry-run --strict
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py validate --strict --epic <EPIC_DIR>
python3 cns/epic.py check-rules --strict
python3 cns/epic.py board read --for coordinator --unread
```
Verify clean Git & worktree hygiene:
```sh
git status
git ls-files
python3 cns/epic.py worktree list
```
Report PASS/FAIL for each gate and confirm zero untracked secrets, zero private-card leaks, zero unmerged worktrees, zero unclosed shipped cards (`cns gc --shipped --apply` if needed), and zero unhandled directives.
