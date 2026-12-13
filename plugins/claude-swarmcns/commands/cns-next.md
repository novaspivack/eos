---
description: Pick top ready SwarmCNS card, claim with owns_paths, implement cleanly, run epic.py verify receipt, release, and checkpoint.
---

# /cns-next — Execute Next Ready Card

Optional target card/epic: `$ARGUMENTS`

1. **Select & inspect:**
   ```sh
   python3 cns/epic.py ready --epic <EPIC_DIR>
   python3 cns/epic.py brief <CARD_ID> --epic <EPIC_DIR>
   ```
2. **Claim atomically before editing** (add `--worktree auto` when isolating in a linked worktree):
   ```sh
   python3 cns/epic.py claim <CARD_ID> --agent <agent-id> --epic <EPIC_DIR> --owns-paths <paths...>
   ```
3. **Implement & verify:** Edit only files within `owns_paths`, respect append-only `_cns/DECISIONS.md`, and run real verification:
   ```sh
   python3 cns/epic.py verify <CARD_ID> --epic <EPIC_DIR> -- <test-command>
   ```
4. **Release & checkpoint:** If in a linked worktree, merge and verify ancestry first; then release, checkpoint, and stage only explicit paths (`git add <file1> <file2>`):
   ```sh
   python3 cns/epic.py release <CARD_ID> --agent <agent-id> --status done --note "Verified" --epic <EPIC_DIR>
   python3 cns/epic.py checkpoint --epic <EPIC_DIR>
   ```
