---
name: cns-top
description: Capture live SwarmCNS fleet snapshot (cns top --once) and FinOps leaderboard (cns usage leaderboard) and summarize in chat.
license: Apache-2.0
---

# /cns-top — Live Fleet & FinOps Control Room

Inspect live multi-agent fleet telemetry and empirical FinOps cost-per-verified-card rankings.

## 1. Capture Snapshot & FinOps Leaderboard

Run the pure-stdlib terminal cockpit snapshot and leaderboard:
```sh
python3 cns/epic.py top --once --plain
python3 cns/epic.py usage leaderboard
```
*(Or `cns top --once --plain` and `cns usage leaderboard` if `eos` is on `PATH`; pass `--json` when structured parsing is helpful, or `--share-card` for a public-safe summary.)*

## 2. Summarize in Chat

Present a concise summary:
- **Live Fleet:** active epics, claimed cards, worktrees, and any unread `.cns-board/` alerts or pauses.
- **FinOps Leaderboard:** total **Verified Done** vs. **Rework** vs. **Unattributed** cost, and per-model/tool `cost_per_verified_card_usd` + first-pass verify rate.
