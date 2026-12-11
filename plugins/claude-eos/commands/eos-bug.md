---
description: File a BUG-* card, claim it, fix root cause + sweep sibling surfaces + add regression test, record epic.py verify receipt, and release.
---

# /eos-bug — File, Fix & Verify Bug Card

Bug description / repro: `$ARGUMENTS`

1. **File & claim `BUG-*` card** (1 `< 1s` call; `--epic` optional, never auto-picks a `status: complete` epic; cross-repo 1-liner `eos bug --repo <path> --title "..." --severity P0 --scope "..."`; quick drops get `fast_filed: true` until `epic.py triage <BUG_ID> --epic <EPIC_DIR> --acceptance "..."`):
   ```sh
   python3 eos/epic.py bug --epic <EPIC_DIR> --title "<bug summary>" --severity <P0|P1|P2|P3> --owns-paths <paths...> --scope "<repro, expected vs actual>"
   python3 eos/epic.py claim <BUG_ID> --agent <agent-id> --epic <EPIC_DIR> --owns-paths <paths...>
   ```
2. **Fix root cause & sweep:** Diagnose root cause (never mask errors), fix cleanly, sweep all sibling modules/surfaces for the same defect class, and add a focused regression test.
3. **Verify receipt, release & checkpoint:**
   ```sh
   python3 eos/epic.py verify <BUG_ID> --epic <EPIC_DIR> -- <regression-test-command>
   python3 eos/epic.py release <BUG_ID> --agent <agent-id> --status done --note "Root cause fixed + regression test verified" --epic <EPIC_DIR>
   python3 eos/epic.py checkpoint --epic <EPIC_DIR>
   ```
