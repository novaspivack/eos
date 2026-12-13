---
name: cns-rewind
description: Rewind a stuck or failed claimed SwarmCNS card cleanly via epic.py rewind, archiving patches and writing secret-safe Negative Memory.
license: Apache-2.0
---

# /cns-rewind — Archive-Before-Reset Card Rollback

Safely roll back a stuck or failed claimed card while preserving attempt artifacts and secret-redacted Negative Memory.

## 1. Inspect Current Card & Worktree State

```sh
python3 cns/epic.py worktree list
python3 cns/epic.py diff <CARD_ID> --epic <EPIC_DIR>
```

## 2. Rewind Cleanly (Never Use Blind `git clean`)

```sh
python3 cns/epic.py rewind <CARD_ID> --epic <EPIC_DIR> --reason "<concise failure summary>" --failure-category <test_failure|timeout|manual_rewind>
```
What `epic.py rewind` guarantees:
- Archives bounded patches, diffs, verify log tails, and count-only diffstats to `.cns-local/attempts/<EPIC>/<CARD>/epoch_<N>.{json,patch}` (`0600`) **before** resetting.
- Resets only to `refs/eos/pre-claim/...` and cleans only post-claim non-symlink files (never blind `git clean -fd`).
- Clears stale `evidence_hashes`, records `rework_rewind` in the FinOps ledger, and appends secret-redacted `## Prior Attempt Summary (Do Not Repeat)` Negative Memory (local-only for `visibility: private` cards).

## 3. Report Next Step

Report the archived epoch path, reset card status (`todo`), and key Negative Memory guardrails before re-claiming.
