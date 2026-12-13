---
description: Capture live SwarmCNS fleet snapshot (cns top --once) and FinOps leaderboard (cns usage leaderboard) and summarize in chat.
---

# /cns-top — Live Fleet & FinOps Control Room

Optional filter/flag: `$ARGUMENTS`

1. Run the pure-stdlib terminal cockpit snapshot and FinOps leaderboard:
   ```sh
   python3 cns/epic.py top --once --plain
   python3 cns/epic.py usage leaderboard
   ```
   *(Or `cns top --once --plain` and `cns usage leaderboard` if `eos` is on `PATH`; pass `--json` for structured parsing or `--share-card` for a public-safe summary.)*
2. Summarize concisely in chat:
   - Live active epics, claimed cards/worktrees, and unread `.cns-board/` alerts or pauses
   - FinOps Verified Done vs. Rework vs. Unattributed cost and per-model/tool `cost_per_verified_card_usd` rankings
