# EOS SRE & Incident Operations Handbook

This handbook explains how to run **read-only multi-plane SRE & ops health rounds** (`sre-ops-round`), quarantine net-new anomalies safely into `INC-*` / `BUG-*` cards, verify fixes with regressions, and close the loop with blameless postmortems (`incident-postmortem-loop`).

## Table of Contents

1. [Overview & Read-Only Ops Boundary](#1-overview--read-only-ops-boundary)
2. [Running an SRE Ops Round (`sre-ops-round`)](#2-running-an-sre-ops-round-sre-ops-round)
3. [Incident Quarantine & Intake (`INC-*` / `BUG-*` / `INB-*`)](#3-incident-quarantine--intake-inc---bug---inb-)
4. [Blameless Postmortem Loop (`incident-postmortem-loop`)](#4-blameless-postmortem-loop-incident-postmortem-loop)
5. [Recurring Schedule Template (`_eos/AUTOMATIONS.md`) & Escalation Matrix](#5-recurring-schedule-template-_eosautomationsmd--escalation-matrix)
6. [Related Documentation](#6-related-documentation)

---

## 1. Overview & Read-Only Ops Boundary

Autonomous SRE triage saves hours of manual dashboard checking, **provided** the monitoring agent never mutates live production infrastructure without explicit human approval. EOS enforces a strict **Observe-Quarantine-Propose** boundary:

- **Strictly read-only multi-plane inspection:** Inspect CI runs, error trackers (e.g., Sentry/Datadog), hosting deploys, edge DNS/workers, and synthetic health checks **read-only**. Never redeploy, change environment variables/secrets/DNS, delete volumes/buckets, or silence/resolve production alerts autonomously.
- **Commit correlation & dedup:** Correlate every newly observed error spike, failed job, or latency anomaly against recent `main` commits since your last recorded baseline SHA and against open `INC-*`, `BUG-*`, or `INB-*` cards before creating new cards.
- **Secret-scrubbed provenance:** Pin scrubbed snapshots (`epic.py snapshot`) and route untrusted external error payloads through quarantined `INB-*` or `BUG-*` intake (`modules/trackers/observability.py` for `sentry`/`datadog`/`ci-log`).

[↑ Back to Top](#table-of-contents)

---

## 2. Running an SRE Ops Round (`sre-ops-round`)

Instantiate a single SRE health round card or the full incident-to-postmortem loop:

```sh
# 1. Scaffold a single read-only multi-plane SRE ops health card
python3 eos/epic.py new S2-01 --epic specs/EPIC_002_OPS --template sre-ops-round --var environment="staging+prod"

# 2. Or scaffold the full SRE Ops -> Quarantine -> Fix -> Blameless Postmortem loop
python3 eos/epic.py blueprint apply incident-postmortem-loop --epic specs/EPIC_002_OPS --var environment="production" --var incident_title="Webhook worker 502 spike"
```

During each round:
1. Read live CI/error/deploy/edge telemetry strictly read-only.
2. Compare against the previous baseline commit SHA and open cards.
3. Quarantine net-new actionable issues into `INC-*` or `BUG-*` cards (or drop external alerts into `#1 Inbox` via `eos intake add`).
4. Surface any remediation requiring live infrastructure changes under `## Decisions for you`.

[↑ Back to Top](#table-of-contents)

---

## 3. Incident Quarantine & Intake (`INC-*` / `BUG-*` / `INB-*`)

Route telemetry safely by channel without risking raw secret leaks or unreviewed auto-dispatch:

| Source | Recommended Command | Safety Guarantees |
| :--- | :--- | :--- |
| **Sentry / Datadog / CI logs** | `python3 eos/epic.py sync import --provider sentry --from-file alert.json` | Requires `--with-module trackers`; scrubs DSNs, auth headers, cookies, tokens, and PII; wraps in `<untrusted_external>` |
| **External alert / Ops drop** | `python3 eos/epic.py intake add --title "..." --source-channel cli` | Lands in quarantined `#1 Inbox` (`INB-*`, `auto_dispatch: false`, `visibility: private`) |
| **Confirmed incident (`releases`)** | `python3 eos/epic.py new INC-01 --stage INC --epic specs/EPIC_002_REL` | Requires `--with-module releases`; `SEV0`/`SEV1` incidents mechanically block `epic.py rel gate-check` |

[↑ Back to Top](#table-of-contents)

---

## 4. Blameless Postmortem Loop (`incident-postmortem-loop`)

Closing the loop ensures production incidents turn into durable regression tests and preventive checks rather than forgotten chat threads:

```sh
# 1. Verify the fix and regression test with a cryptographic verification receipt
python3 eos/epic.py verify BUG-01 --epic specs/EPIC_002_REL -- python3 -m pytest -q tests/test_regression.py

# 2. Render a structured blameless postmortem from INC-01 (requires root_cause_card or action_items)
python3 eos/epic.py rel postmortem INC-01 --epic specs/EPIC_002_REL --out docs/postmortems/INC-01.md

# 3. Verify release gates are clear again
python3 eos/epic.py rel gate-check --epic specs/EPIC_002_REL
```

`epic.py validate --strict` enforces that every `done` `INC-*` card records either `root_cause_card` or non-empty `action_items` so preventive follow-ons are never dropped.

[↑ Back to Top](#table-of-contents)

---

## 5. Recurring Schedule Template (`_eos/AUTOMATIONS.md`) & Escalation Matrix

Use the copy-ready schedule template in [`examples/integrations/sre-ops-round-automation.md`](../../examples/integrations/sre-ops-round-automation.md) to track scheduled SRE rounds (`0 11,17 * * *`), record the baseline `main` SHA cursor, and hand off recurring schedules cleanly between chat sessions without duplicate concurrent pollers.

### Minimal `_eos/AUTOMATIONS.md` Cursor Block

```markdown
# Recurring SRE Ops Cursor
- **Schedule:** `0 11,17 * * *` (Eastern Time)
- **Last Baseline `main` SHA:** `<40-char-sha>`
- **Last Clean Health Snapshot:** `specs/EPIC_002_OPS/evidence/sre-health.json`
- **Active Poller Lease:** single session only (check `eos board read` before scheduling)
```

### Example Quarantined Incident Card (`INC-01.md`)

```yaml
---
id: INC-01
title: "Investigate elevated 502 rate on /api/webhooks"
stage: INC
status: todo
incident_severity: SEV1
root_cause_card: ""
action_items:
  - "Correlate 502 timestamps against commits since baseline SHA"
  - "Add regression test for upstream timeout handling"
---
```

### Observe-vs-Escalate Decision Matrix

| Finding / Action | Allowed Autonomously? | Required Path |
| :--- | :--- | :--- |
| Read CI logs, Sentry/Datadog JSON exports, deploy status | **Yes (read-only)** | Pin via `epic.py snapshot` or `epic.py sync import` |
| File `INC-*` / `BUG-*` card or fix code + add regression test | **Yes (repo-local)** | Claim card, fix, run `epic.py verify`, release |
| Production redeploy, DNS/worker edit, secret/env mutation, alert silence | **No (human gate)** | Surface under `## Decisions for you` or `epic.py wait-human` |

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| Duplicate alerts filed across consecutive rounds | Missing `main` SHA cursor or no check against open `INC-*`/`BUG-*` | Update `_eos/AUTOMATIONS.md` cursor SHA and check open cards before creating new ones |
| Raw token/DSN rejected by `check-privacy` | Unscrubbed external error payload pasted into card body | Always import via `epic.py sync import` or `epic.py snapshot` so scrubbing runs first |

[↑ Back to Top](#table-of-contents)

---

## 6. Related Documentation

- **[Releases & Postmortems Handbook](RELEASES_AND_POSTMORTEMS_HANDBOOK.md)** — `REL-*`, `INC-*`, `rel init-playbook`, `rel gate-check`, and `rel postmortem`.
- **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Recovering stale `.git/*.lock` files (`DOC-18 --fix-stale-locks`), stalled claims, and tampered repos.
- **[Selective Tracker & CRM Bridge Handbook](TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)** — Offline `sentry`/`datadog`/`ci-log` bug intake.
- **[Recurring SRE Ops Automation Template](../../examples/integrations/sre-ops-round-automation.md)** · **[Hygiene & Docs Sweep CI](../../examples/ci/eos-hygiene-docs-sweep.yml)**

[↑ Back to Top](#table-of-contents)
