---
name: cns-autopilot
description: Inspect, report, dry-run, safely launch with pre-flight bounds, or emergency-stop (<=5s) opt-in SwarmCNS Autopilot runs.
license: Apache-2.0
---

# /cns-autopilot — Bounded SwarmCNS Autopilot Control

*(100% opt-in — preserves Zero-Tax default when Autopilot is unconfigured. Substitute `framework/epic.py` inside the SwarmCNS source repo, or `~/.cns/bin/cns --repo <path>` for external/`multi_user` repos.)*

Parse the requested sub-action (`status`, `report`, `dry-run <epic>`, `start <epic> [flags]`, `stop`, or interactive overview if empty).

## 1. `status` & `report` (Read-Only, `$0`)

Run without mutating state:
```sh
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot report --since 24h --history 10 --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py kill-switch status --json
python3 cns/epic.py autopilot ledger --limit 5 --json
python3 cns/epic.py board status
```
Summarize run state (`idle` / `running` / `paused_awaiting_human` / `stopped_breaker` / `kill_switch_active`), escalation tier (`Tier 0..3`), budget band (`green`/`amber`/`orange`/`red`) + USD spend, active workers, recent `ResultsLedger` wins/losses, any 4-part `why_stopped` / `what_succeeded` / `question_for_human` / `resume_command` handoff, and the exact next command.

## 2. `dry-run <epic>` (Read-Only, `$0`)

Preview eligibility, capability bounds, and gates without dispatching:
```sh
python3 cns/epic.py ready --epic <EPIC_DIR> --score
python3 cns/epic.py dispatch --epic <EPIC_DIR> --dry-run --json
python3 cns/epic.py reflex eval --dry-run --json
```
Report eligible cards, shielded `awaiting:`/`INB-*`/`DEC-*` cards, effective profile/dials, and `gate_reason`. Mention `python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json` for a `$0` clean-room trial.

## 3. `start <epic> [--profile basic|engineer] [--runner ...] [--max-waves N] [--budget-cap-usd X] [--report ...]`

**Mandatory Pre-Flight Safety Confirmation (NEVER skip or auto-launch):**
1. Run `autopilot status --json`, `kill-switch status --json`, `mandate show --json`, and `dispatch --epic <EPIC_DIR> --dry-run --json`.
2. If `modules/autopilot/` is not installed, print `python3 /path/to/swarmcns/scripts/install.py --destination . --upgrade --with-module autopilot` and stop.
3. Never auto-bypass `freeze`, `canary` wave-1 lock, `kill-switch`, or human-only flags (`--allow-high-budget`, `--override-capacity`, `--override-skeptic`). If frozen, canary-locked, or kill-switched, print the exact human terminal command and stop.
4. Present a **Pre-Flight Summary** and **wait for explicit user confirmation** before executing:
   - Target epic & eligible card count
   - Capability profile (`basic` default) & `--runner` (note Smart 3-Tier Routing: `$0` reflex + local/cost-optimized models for continuous loops)
   - Hard stopping bounds (`--max-waves`, `--budget-cap-usd`, `--timeout`, `--once`)
   - Reporting cadence (`autopilot.reporting`) & `<= 5s` stop command (`/cns-autopilot stop`)
5. Only after explicit confirmation, run bounded `cns dispatch` and report final `ResultsLedger` / `why_stopped` state.

## 4. `stop` (Emergency `<= 5s` Halt)

Trigger deterministic halt, pause board, and archive dirty worktrees cleanly:
```sh
python3 cns/epic.py kill-switch trigger --actor owner --reason "Stopped via /cns-autopilot stop" --grace-seconds 5.0 --json
```
Report stopped processes, archived attempts, and exact human resume commands (`kill-switch clear --unpause-board` or `kill-switch clear` + `board resume`).
