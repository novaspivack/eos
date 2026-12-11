---
name: eos-bug
description: File a BUG-* card, claim it, fix root cause + sweep sibling surfaces + add regression test, record epic.py verify receipt, and release.
license: AGPL-3.0
---

# /eos-bug — File, Fix & Verify Bug Card

File a first-class `BUG-*` card, claim it, fix the root cause, sweep sibling surfaces, add a regression test, verify, and close.

## 1. File & Claim `BUG-*` Card

```sh
python3 eos/epic.py bug --epic <EPIC_DIR> --title "<bug summary>" --severity <P0|P1|P2|P3> --owns-paths <paths...> --scope "<repro, expected vs actual>"
python3 eos/epic.py claim <BUG_ID> --agent <agent-id> --epic <EPIC_DIR> --owns-paths <paths...>
```

## 2. Fix Root Cause, Sweep Siblings & Add Regression Test

1. Diagnose the root cause (never mask errors or add silent fallbacks).
2. Fix the defect cleanly and sweep all sibling modules/surfaces for the same defect class.
3. Add a focused regression test covering the failure mode and edge cases.

## 3. Verify Receipt, Release & Checkpoint

```sh
python3 eos/epic.py verify <BUG_ID> --epic <EPIC_DIR> -- <regression-test-command>
python3 eos/epic.py release <BUG_ID> --agent <agent-id> --status done --note "Root cause fixed + regression test verified" --epic <EPIC_DIR>
python3 eos/epic.py checkpoint --epic <EPIC_DIR>
```
