---
name: eos-next
description: Pick top ready EOS card, claim with owns_paths, implement cleanly, run epic.py verify receipt, release, and checkpoint.
license: AGPL-3.0
---

# /eos-next — Execute Next Ready Card

Pick the highest-priority ready card, claim it atomically, implement, verify, release, and checkpoint.

## 1. Select & Claim

1. Inspect queue precedence and top ready card:
   ```sh
   python3 eos/epic.py ready --epic <EPIC_DIR>
   python3 eos/epic.py brief <CARD_ID> --epic <EPIC_DIR>
   ```
2. Claim atomically on the primary checkout before editing (respecting `owns_paths`; add `--worktree auto` when isolating in a linked worktree):
   ```sh
   python3 eos/epic.py claim <CARD_ID> --agent <agent-id> --epic <EPIC_DIR> --owns-paths <paths...>
   ```

## 2. Implement & Verify

1. Edit only files covered by the card's `owns_paths` and `_eos/DECISIONS.md` contracts (never edit past decisions in place).
2. Run real verification via `epic.py verify` to record a SHA-256 receipt in `<EPIC_DIR>/evidence/verify-<CARD_ID>.log`:
   ```sh
   python3 eos/epic.py verify <CARD_ID> --epic <EPIC_DIR> -- <test-command>
   ```

## 3. Release & Checkpoint

If running in a linked worktree, merge and verify ancestry first; then release and checkpoint:
```sh
python3 eos/epic.py release <CARD_ID> --agent <agent-id> --status done --note "Verified" --epic <EPIC_DIR>
python3 eos/epic.py checkpoint --epic <EPIC_DIR>
```
Stage only explicit files you modified (`git add <file1> <file2>`).
