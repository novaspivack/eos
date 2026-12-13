---
name: cns-ship
description: Run full SwarmCNS pre-push verification gate — check-pr, stale, check-privacy, validate, check-rules, unread board directives, and clean git status.
license: Apache-2.0
---

# /cns-ship — Pre-Push Verification Gate

Run every mandatory SwarmCNS pre-push gate and verify clean Git state before pushing or tagging.

## 1. Run Strict SwarmCNS Gates (All Must Exit `0`)

```sh
python3 cns/epic.py check-pr --strict
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py gc --shipped --dry-run --strict
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py validate --strict --epic <EPIC_DIR>
python3 cns/epic.py check-rules --strict
python3 cns/epic.py board read --for coordinator --unread
```
*(Substitute `framework/epic.py` inside the SwarmCNS source repo, or `~/.cns/bin/cns --repo <path> ...` for external/`multi_user` repos. If `--epic` is omitted on `validate` or multiple epics are active, validate each active epic.)*

## 2. Verify Clean Git & Worktree Hygiene

```sh
git status
git ls-files
python3 cns/epic.py worktree list
```
Confirm:
- Zero untracked secrets, private cards, or `.cns-local/` files in `git ls-files`.
- Zero unmerged worktrees or uncommitted edits left behind.
- Zero unaddressed high-priority `.cns-board/` directives.
- Zero unclosed shipped epics, release-gate cards, or linked shipped cards (run `python3 cns/epic.py gc --shipped --apply` if needed; never deletes files).

## 3. Report Readiness

Output a concise PASS/FAIL summary table for each gate and stop if any gate fails.
