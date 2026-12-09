---
description: Run full EOS pre-push verification gate — check-pr, stale, check-privacy, validate, check-rules, unread board directives, and clean git status.
---

# /eos-ship — Pre-Push Verification Gate

Optional target epic/branch: `$ARGUMENTS`

Run every mandatory EOS pre-push gate (all must exit `0`) before pushing or tagging:

```sh
python3 eos/epic.py check-pr --strict
python3 eos/epic.py stale --strict --check-backlog
python3 eos/epic.py check-privacy --strict
python3 eos/epic.py validate --strict --epic <EPIC_DIR>
python3 eos/epic.py check-rules --strict
python3 eos/epic.py board read --for coordinator --unread
```
Verify clean Git & worktree hygiene:
```sh
git status
git ls-files
python3 eos/epic.py worktree list
```
Report PASS/FAIL for each gate and confirm zero untracked secrets, zero private-card leaks, zero unmerged worktrees, and zero unhandled directives.
