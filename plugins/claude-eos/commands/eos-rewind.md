---
description: Rewind a stuck or failed claimed EOS card cleanly via epic.py rewind, archiving patches and writing secret-safe Negative Memory.
---

# /eos-rewind — Archive-Before-Reset Card Rollback

Target card / reason: `$ARGUMENTS`

1. **Inspect current state:**
   ```sh
   python3 eos/epic.py worktree list
   python3 eos/epic.py diff <CARD_ID> --epic <EPIC_DIR>
   ```
2. **Rewind cleanly** (archives bounded patches/diffs/verify tails to `.eos-local/attempts/<EPIC>/<CARD>/epoch_<N>.{json,patch}`, resets to `refs/eos/pre-claim/...`, clears stale `evidence_hashes`, logs `rework_rewind`, and appends secret-redacted `## Prior Attempt Summary (Do Not Repeat)` Negative Memory — never uses `git clean -fd`):
   ```sh
   python3 eos/epic.py rewind <CARD_ID> --epic <EPIC_DIR> --reason "<concise failure summary>" --failure-category <test_failure|timeout|manual_rewind>
   ```
3. Report the archived epoch path, reset status (`todo`), and key Negative Memory guardrails.
