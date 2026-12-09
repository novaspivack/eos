---
description: Capture live EOS fleet snapshot (eos top --once) and FinOps leaderboard (eos usage leaderboard) and summarize in chat.
---

# /eos-top — Live Fleet & FinOps Control Room

Optional filter/flag: `$ARGUMENTS`

1. Run the pure-stdlib terminal cockpit snapshot and FinOps leaderboard:
   ```sh
   python3 eos/epic.py top --once --plain
   python3 eos/epic.py usage leaderboard
   ```
   *(Or `eos top --once --plain` and `eos usage leaderboard` if `eos` is on `PATH`; pass `--json` for structured parsing or `--share-card` for a public-safe summary.)*
2. Summarize concisely in chat:
   - Live active epics, claimed cards/worktrees, and unread `.eos-board/` alerts or pauses
   - FinOps Verified Done vs. Rework vs. Unattributed cost and per-model/tool `cost_per_verified_card_usd` rankings
