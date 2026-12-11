---
name: eos-top
description: Capture live EOS fleet snapshot (eos top --once) and FinOps leaderboard (eos usage leaderboard) and summarize in chat.
license: AGPL-3.0
---

# /eos-top — Live Fleet & FinOps Control Room

Inspect live multi-agent fleet telemetry and empirical FinOps cost-per-verified-card rankings.

## 1. Capture Snapshot & FinOps Leaderboard

Run the pure-stdlib terminal cockpit snapshot and leaderboard:
```sh
python3 eos/epic.py top --once --plain
python3 eos/epic.py usage leaderboard
```
*(Or `eos top --once --plain` and `eos usage leaderboard` if `eos` is on `PATH`; pass `--json` when structured parsing is helpful, or `--share-card` for a public-safe summary.)*

## 2. Summarize in Chat

Present a concise summary:
- **Live Fleet:** active epics, claimed cards, worktrees, and any unread `.eos-board/` alerts or pauses.
- **FinOps Leaderboard:** total **Verified Done** vs. **Rework** vs. **Unattributed** cost, and per-model/tool `cost_per_verified_card_usd` + first-pass verify rate.
