# SwarmCNS™ SRE & Incident Operations Handbook

This handbook explains how to run **strictly read-only multi-plane SRE & infrastructure health rounds** (`sre-ops-round`), quarantine net-new anomalies safely into `INC-*` / `BUG-*` / `INB-*` cards, verify fixes with regression tests, and close the loop with blameless postmortems (`incident-postmortem-loop`). It serves both DevOps engineers setting up automated monitoring sweeps and Metaswarm coordinators enforcing strict production-safety boundaries.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

Autonomous SRE triage saves hours of manual dashboard checking — **provided** the monitoring agent never mutates live production infrastructure without explicit human approval. SwarmCNS enforces a strict **Observe-Quarantine-Propose** boundary:

- **Observe (read-only across every plane):** Inspect CI workflows, error trackers (Sentry, Datadog), hosting deploys, edge DNS/workers, and synthetic health checks strictly read-only. Never redeploy, mutate environment variables/secrets/DNS, delete volumes/buckets, or silence/resolve production alerts autonomously.
- **Quarantine (commit-correlated & scrubbed):** Correlate every error spike, failed job, or latency anomaly against recent `main` commits since the last recorded **baseline `main` SHA cursor** in `_cns/AUTOMATIONS.md` and against open `INC-*`, `BUG-*`, or `INB-*` cards. Pin secret-scrubbed snapshots (`epic.py snapshot`) and route external error payloads through quarantined `INB-*` or `BUG-*` intake (`modules/trackers/observability.py` for `sentry`/`datadog`/`ci-log`).
- **Propose & Verify (repo-local fixes + human gates):** Fix repo-local code bugs with `epic.py verify` regression receipts, block releases automatically while `SEV0`/`SEV1` incidents remain open, escalate live infrastructure mutations under `## Decisions for you`, and close incidents with structured **blameless postmortems** (`epic.py rel postmortem`).

**Boundary with Business & Company Operations:** This handbook covers **DevOps, infrastructure, and SRE incident operations**. For business CRM pipelines, partner outreach, and multi-department company bot fleets, see [CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md) and the [Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team / Role | Trigger | Practical Outcome with SRE Ops & `releases` |
| :--- | :--- | :--- |
| **On-Call SRE / Platform Engineer** | Scheduled twice-daily sweep (`0 11,17 * * *`) across CI, Sentry, deploy logs, and edge health | Correlates anomalies against `main` commits since the cursor SHA in `_cns/AUTOMATIONS.md` without re-filing duplicate alerts |
| **Release Manager** | A `SEV0`/`SEV1` webhook outage hits while preparing a tagged release | Open `INC-*` (`SEV1`) mechanically blocks `epic.py rel gate-check` until the fix is verified and the postmortem fields are recorded |
| **Security-Conscious Ops Team** | External Sentry/Datadog JSON payloads contain raw DSNs, cookies, or auth headers | `epic.py sync import` scrubs DSNs, headers, tokens, and PII and wraps untrusted payloads in `<untrusted_external>` |
| **Multi-Session Metaswarm Coordinator** | Rotating SRE checks across chat sessions without running duplicate pollers | Single-session lease + cursor block in `_cns/AUTOMATIONS.md` enables clean handoff (`handed_off` -> `active`) |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose a scheduled morning `sre-ops-round` detects an elevated HTTP `502` rate on `/api/webhooks` since yesterday's recorded baseline `main` SHA:

1. **Read-only inspection & commit correlation:** The SRE agent inspects CI runs, Sentry errors, deploy status, and edge logs strictly read-only. Seeing no open `INC-*` or `BUG-*` card for `/api/webhooks` 502s, it correlates the error spike to a timeout refactor merged three commits after the `_cns/AUTOMATIONS.md` baseline SHA.
2. **Quarantine with scrubbed intake:** The agent imports the Sentry alert via `epic.py sync import --epic specs/EPIC_002_OPS --provider sentry --from-file alert.json` (stripping DSNs and tokens automatically) and scaffolds the `incident-postmortem-loop` cards (`INC-01` at `incident_severity: SEV1` and `BUG-01`).
3. **Fix repo-local bug & prove with `verify` receipt:** A coding agent claims `BUG-01`, fixes the upstream timeout handler, adds `tests/test_regression.py`, and generates a cryptographic verification receipt via `epic.py verify BUG-01 --epic specs/EPIC_002_REL -- python3 -m pytest -q tests/test_regression.py`.
4. **Escalate live infra actions & close postmortem loop:** Because rolling back a production env var or triggering a production redeploy requires live infrastructure mutation, the agent surfaces that choice under `## Decisions for you` (never mutating prod itself). Once resolved, the team renders `docs/postmortems/INC-01.md` via `epic.py rel postmortem INC-01`, verifies `epic.py rel gate-check` passes, and updates the baseline `main` SHA cursor in `_cns/AUTOMATIONS.md`.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Record the `_cns/AUTOMATIONS.md` Cursor & Poller Lease

Copy [`examples/integrations/sre-ops-round-automation.md`](../../examples/integrations/sre-ops-round-automation.md) into your ops epic's `_cns/AUTOMATIONS.md` so scheduled rounds (`0 11,17 * * *`) track the baseline `main` SHA and avoid concurrent duplicate pollers:

```markdown
# Recurring SRE Ops Cursor
- **Schedule:** `0 11,17 * * *` (Eastern Time)
- **Last Baseline `main` SHA:** `<40-char-sha>`
- **Last Clean Health Snapshot:** `specs/EPIC_002_OPS/evidence/sre-health.json`
- **Active Poller Lease:** single session only (check `cns board read` before scheduling)
```

### Step 2: Scaffold an SRE Ops Round or Full Postmortem Loop

Instantiate either a single read-only health round card or the full observe-to-postmortem loop:

```sh
# 1. Scaffold a single read-only multi-plane SRE ops health card
python3 cns/epic.py new S2-01 --epic specs/EPIC_002_OPS --template sre-ops-round --var environment="staging+prod"

# 2. Or scaffold the full SRE Ops -> Quarantine -> Fix -> Blameless Postmortem loop
python3 cns/epic.py blueprint apply incident-postmortem-loop --epic specs/EPIC_002_OPS --var environment="production" --var incident_title="Webhook worker 502 spike"
```

### Step 3: Sweep Read-Only & Quarantine Net-New Anomalies

During each round:
1. Read live CI, error-tracker, deploy, and edge telemetry **strictly read-only**.
2. Compare against the previous baseline commit SHA and open `INC-*`/`BUG-*`/`INB-*` cards.
3. Quarantine net-new actionable issues into scoped cards via scrubbed intake (never paste raw error payloads directly into cards):

```sh
# 1. Import Sentry/Datadog/CI alerts with automatic DSN/token/PII scrubbing (requires --with-module trackers)
python3 cns/epic.py sync import --epic specs/EPIC_002_OPS --provider sentry --from-file alert.json

# 2. Drop an external alert into quarantined #1 Inbox (INB-*, auto_dispatch: false, visibility: private)
python3 cns/epic.py intake add --title "Webhook worker 502 spike" --source-channel cli

# 3. Open a confirmed release-blocking incident card (requires --with-module releases)
python3 cns/epic.py new INC-01 --stage INC --epic specs/EPIC_002_REL
```

### Step 4: Fix Repo-Local Defects, Escalate Infra Mutations, and Close Postmortem

Verify repo-local code fixes with cryptographic `epic.py verify` receipts, escalate any live infra mutation under `## Decisions for you` (or `epic.py wait-human`), render the blameless postmortem, and confirm release gates are clear:

```sh
# 1. Verify the fix and regression test with a cryptographic verification receipt
python3 cns/epic.py verify BUG-01 --epic specs/EPIC_002_REL -- python3 -m pytest -q tests/test_regression.py

# 2. Render a structured blameless postmortem from INC-01 (requires root_cause_card or action_items)
python3 cns/epic.py rel postmortem INC-01 --epic specs/EPIC_002_REL --out docs/postmortems/INC-01.md

# 3. Verify release gates are clear again
python3 cns/epic.py rel gate-check --epic specs/EPIC_002_REL
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Read-Only Ops Boundary (`Observe-Quarantine-Propose`)

- **Strictly read-only multi-plane inspection:** Inspect CI runs, error trackers (Sentry/Datadog), hosting deploys, edge DNS/workers, and synthetic health checks read-only. Never redeploy, change environment variables/secrets/DNS, delete volumes/buckets, or silence/resolve production alerts autonomously.
- **Commit correlation & dedup:** Correlate every newly observed error spike, failed job, or latency anomaly against recent `main` commits since your last recorded baseline SHA and against open `INC-*`, `BUG-*`, or `INB-*` cards before creating new cards.
- **Secret-scrubbed provenance:** Pin scrubbed snapshots (`epic.py snapshot`) and route untrusted external error payloads through quarantined `INB-*` or `BUG-*` intake (`modules/trackers/observability.py` for `sentry`/`datadog`/`ci-log`).

### Incident Quarantine & Intake (`INC-*` / `BUG-*` / `INB-*`)

Route telemetry safely by channel without risking raw secret leaks or unreviewed auto-dispatch:

| Source | Recommended Command | Safety Guarantees |
| :--- | :--- | :--- |
| **Sentry / Datadog / CI logs** | `python3 cns/epic.py sync import --epic specs/EPIC_002_OPS --provider sentry --from-file alert.json` | Requires `--with-module trackers`; scrubs DSNs, auth headers, cookies, tokens, and PII; wraps in `<untrusted_external>` |
| **External alert / Ops drop** | `python3 cns/epic.py intake add --title "..." --source-channel cli` | Lands in quarantined `#1 Inbox` (`INB-*`, `auto_dispatch: false`, `visibility: private`) |
| **Confirmed incident (`releases`)** | `python3 cns/epic.py new INC-01 --stage INC --epic specs/EPIC_002_REL` | Requires `--with-module releases`; `SEV0`/`SEV1` incidents mechanically block `epic.py rel gate-check` |

### Blameless Postmortem Enforcement & Sample `INC-01.md`

`epic.py validate --strict` enforces that every `done` `INC-*` card records either `root_cause_card` or non-empty `action_items` so preventive follow-ons are never dropped:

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
| Duplicate alerts filed across consecutive rounds | Missing `main` SHA cursor or no check against open `INC-*`/`BUG-*` | Update `_cns/AUTOMATIONS.md` cursor SHA and check open cards before creating new ones |
| Raw token/DSN rejected by `check-privacy` | Unscrubbed external error payload pasted into card body | Always import via `epic.py sync import` or `epic.py snapshot` so scrubbing runs first |
| `rel gate-check` denies release after fix merges | Open `SEV0`/`SEV1` `INC-*` card or missing `root_cause_card`/`action_items` | Link `root_cause_card` / `action_items`, mark `INC-*` done, render postmortem, and re-run `rel gate-check` |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Releases & Postmortems Handbook](RELEASES_AND_POSTMORTEMS_HANDBOOK.md)** — `REL-*`, `INC-*`, `rel init-playbook`, `rel gate-check`, and `rel postmortem`.
- **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Recovering stale `.git/*.lock` files (`DOC-18 --fix-stale-locks`), stalled claims, and tampered repos.
- **[Selective Tracker & CRM Bridge Handbook](TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)** — Offline `sentry`/`datadog`/`ci-log` bug intake.
- **[Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)** & **[CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Business operations, CRM pipelines, and cross-department bot fleets (distinct from DevOps/SRE rounds).
- **[Recurring SRE Ops Automation Template](../../examples/integrations/sre-ops-round-automation.md)** · **[Hygiene & Docs Sweep CI](../../examples/ci/cns-hygiene-docs-sweep.yml)**

[↑ Back to Top](#table-of-contents)
