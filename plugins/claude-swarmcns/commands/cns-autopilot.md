---
description: Inspect, report, dry-run, safely launch with pre-flight confirmation, or emergency-stop (<=5s) opt-in SwarmCNS Autopilot runs.
license: Apache-2.0
---

# /cns-autopilot — Bounded SwarmCNS Autopilot Control

Sub-action & options (optional): `$ARGUMENTS`

*(100% opt-in — zero overhead when Autopilot is not enabled; substitute `framework/epic.py` inside the SwarmCNS source repo.)*

Route by `$ARGUMENTS`:
- **Empty or `status` / `report`:** Read-only `$0` check (`autopilot status --json`, `autopilot report --since 24h --history 10 --json`, `autopilot budget --json`, `kill-switch status --json`, `autopilot ledger --limit 5 --json`, `board status`). Summarize run state, escalation tier, spend band, active agents, 4-part `why_stopped` handoff if halted, and exact next step.
- **`dry-run <epic>`:** Run `$0` preview (`ready --epic <EPIC_DIR> --score`, `dispatch --epic <EPIC_DIR> --dry-run --json`, `reflex eval --dry-run --json`) without mutating state.
- **`start <epic> [--profile basic|engineer] [--runner ...] [--max-waves N] [--budget-cap-usd X] [--report ...]`:** Run `dry-run` + `mandate show --json` first, present target epic, profile/runner, hard stopping bounds, reporting cadence, and `<= 5s` stop path, and **wait for explicit human confirmation** before invoking bounded `cns dispatch` (never bypass `freeze`, `canary`, `kill-switch`, or human-only `--allow-high-budget` / `--override-capacity` / `--override-skeptic` flags).
- **`stop`:** Run `python3 cns/epic.py kill-switch trigger --actor owner --reason "Stopped via /cns-autopilot stop" --grace-seconds 5.0 --json` and report exact human resume commands (`kill-switch clear --unpause-board` or `kill-switch clear` + `board resume`).
