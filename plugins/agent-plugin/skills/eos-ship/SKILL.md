---
name: eos-ship
description: Run full EOS pre-push verification gate — check-pr, stale, check-privacy, validate, check-rules, unread board directives, and clean git status.
license: AGPL-3.0
---

# /eos-ship — Pre-Push Verification Gate

Run every mandatory EOS pre-push gate and verify clean Git state before pushing or tagging.

## 1. Run Strict EOS Gates (All Must Exit `0`)

```sh
python3 eos/epic.py check-pr --strict
python3 eos/epic.py stale --strict --check-backlog
python3 eos/epic.py check-privacy --strict
python3 eos/epic.py validate --strict --epic <EPIC_DIR>
python3 eos/epic.py check-rules --strict
python3 eos/epic.py board read --for coordinator --unread
```
*(Substitute `framework/epic.py` inside the EOS source repo, or `~/.eos/bin/eos --repo <path> ...` for external/`multi_user` repos. If `--epic` is omitted on `validate` or multiple epics are active, validate each active epic.)*

## 2. Verify Clean Git & Worktree Hygiene

```sh
git status
git ls-files
python3 eos/epic.py worktree list
```
Confirm:
- Zero untracked secrets, private cards, or `.eos-local/` files in `git ls-files`.
- Zero unmerged worktrees or uncommitted edits left behind.
- Zero unaddressed high-priority `.eos-board/` directives.

## 3. Report Readiness

Output a concise PASS/FAIL summary table for each gate and stop if any gate fails.
