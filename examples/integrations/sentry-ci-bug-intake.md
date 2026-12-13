# Sentry, Datadog & CI Log Bug-Intake Guide

Turn failing CI runs, **Sentry** alerts, and **Datadog** error/monitor payloads into quarantined, secret-scrubbed SwarmCNS™ `BUG-*` cards with pinned snapshots and reproduction acceptance checklists — with **zero network calls** or third-party keys inside SwarmCNS core.

## Table of Contents

1. [Prerequisites: Enable the `trackers` Module](#1-prerequisites-enable-the-trackers-module)
2. [One-Command GitHub Actions CI Failure Intake (`--provider ci-log`)](#2-one-command-github-actions-ci-failure-intake---provider-ci-log)
3. [Sentry & Datadog JSON Intake](#3-sentry--datadog-json-intake)
4. [Quarantine, Scrubbing, and Auto-Repro Acceptance](#4-quarantine-scrubbing-and-auto-repro-acceptance)
5. [Automated GitHub Actions CI Bug-Intake Workflow](#5-automated-github-actions-ci-bug-intake-workflow)

---

## 1. Prerequisites: Enable the `trackers` Module

Observability and CI log intake lives in the optional `trackers` module (`modules/trackers/observability.py`). Enable it once in your repository:

```sh
# Install or upgrade SwarmCNS with the optional trackers module
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module trackers

# Verify repository hygiene
python3 cns/epic.py doctor --no-global --strict
```

See the [Selective Tracker & CRM Bridge Handbook](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) for general tracker bridge options and batch caps (`--limit 25` default, `100` hard max).

[↑ Back to Top](#table-of-contents)

---

## 2. One-Command GitHub Actions CI Failure Intake (`--provider ci-log`)

Pipe the failed logs from your latest GitHub Actions run straight into `epic.py sync import --provider ci-log` to extract failure signatures (`pytest`, Jest/Vitest, Go, Rust, Python tracebacks, `##[error]`), scrub secrets, pin a scrubbed snapshot, and create a quarantined `BUG-*` card:

```sh
# 1. One-command intake from the most recent failed GitHub Actions run (auto-picks or pass run ID)
gh run view --log-failed | python3 cns/epic.py sync import --provider ci-log --epic specs/EPIC_001_APP --stdin

# 2. Preview failure classification first without writing any files
gh run view --log-failed | python3 cns/epic.py sync plan --provider ci-log --epic specs/EPIC_001_APP --stdin
```

You can also pass structured CI JSON payloads (for example `run_id`, `workflow`, `job`, `branch`, `sha`, `html_url`, `conclusion`, `log_excerpt`) via `--from-file` or `--stdin`:

```json
{
  "run_id": "98123456",
  "workflow": "CI",
  "job": "unit-tests",
  "branch": "main",
  "sha": "abc1234",
  "conclusion": "failure",
  "html_url": "https://github.com/acme/demo/actions/runs/98123456",
  "log_excerpt": "FAILED tests/test_auth.py::test_token_refresh - AssertionError: 401 != 200"
}
```

```sh
# Import structured CI JSON (skipping snapshot pinning if desired with --no-snapshot)
python3 cns/epic.py sync import --provider ci-log --epic specs/EPIC_001_APP --from-file /tmp/ci-failure.json --json
```

Raw CI text intake hashes the scrubbed failure signature into a deterministic `sig-<12-hex>` ID, so re-importing the same failure updates the existing `BUG-*` card idempotently instead of creating duplicates.

[↑ Back to Top](#table-of-contents)

---

## 3. Sentry & Datadog JSON Intake

Export a filtered batch of open Sentry issues/webhooks or Datadog Error Tracking / Monitor alerts to JSON and import them cleanly offline.

### Sentry Example (`sentry-issue.json`)

```json
{
  "action": "created",
  "data": {
    "issue": {
      "id": "99001",
      "shortId": "PAY-108",
      "title": "RuntimeError: Payment gateway timeout",
      "culprit": "payment.charge.execute",
      "level": "fatal",
      "status": "unresolved",
      "permalink": "https://sentry.io/organizations/acme/issues/99001/",
      "tags": [["release", "v2.4.1"], ["region", "us-east"]]
    }
  }
}
```

```sh
# 1. Read-only drift preview
python3 cns/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file /tmp/sentry-issue.json

# 2. Import into quarantined BUG-* card + pin scrubbed snapshot
python3 cns/epic.py sync import --provider sentry --epic specs/EPIC_001_APP --from-file /tmp/sentry-issue.json --json
```

### Datadog Example (`datadog-alerts.json`)

```json
{
  "data": [
    {
      "id": "dd-err-701",
      "type": "error_tracking_issue",
      "attributes": {
        "status": "OPEN",
        "priority": "high",
        "service": "checkout-api",
        "env": "prod",
        "error": {
          "kind": "ZeroDivisionError",
          "message": "division by zero during tax calculation"
        },
        "tags": ["team:billing", "env:prod"]
      },
      "links": {
        "self": "https://app.datadoghq.com/error-tracking/issue/dd-err-701"
      }
    }
  ]
}
```

```sh
# 1. Import Datadog alerts as quarantined BUG-* cards
python3 cns/epic.py sync import --provider datadog --epic specs/EPIC_001_APP --from-file /tmp/datadog-alerts.json --json

# 2. Export compact Markdown or JSON status with verification receipt links back out
python3 cns/epic.py sync export-status --provider datadog --epic specs/EPIC_001_APP --json
```

[↑ Back to Top](#table-of-contents)

---

## 4. Quarantine, Scrubbing, and Auto-Repro Acceptance

Every `sentry`, `datadog`, and `ci-log` import enforces four layered defenses before writing any card or snapshot to disk:

| Defense Layer | Enforced Behavior |
| :--- | :--- |
| **Aggressive secret & PII scrubbing** | Strips `request.cookies`, `request.env`, `request.data`, `cookies`, `authorization`, `cookie`/`set-cookie`, `x-api-key`, `x-auth-token`, `x-sentry-auth`, `dd-api-key`, `dd-application-key`, `user.email`, and `user.ip_address`; redacts HTTP/HTTPS DSNs (`[REDACTED_DSN]`), DB URLs (`[REDACTED_CREDENTIALS]`), Bearer/Sentry/Datadog tokens, host home paths (`/Users/...`, `/home/...`), emails, IPs, and SSNs. |
| **Prompt-injection quarantine** | Wraps external titles, stack traces (capped at last `10` frames), and log excerpts inside `<untrusted_external source="tracker-...">` tags, escapes embedded closing tags, neutralizes reserved SwarmCNS headings, caps scope at `4096` chars, and stamps `created_by: external-sync`. |
| **Scrubbed snapshot pinning** | Automatically pins the scrubbed payload into `<epic>/evidence/snapshots/` via `pin_external_snapshot()` and attaches its SHA-256 digest to `evidence:` (pass `--no-snapshot` to omit). You can also pin extra redacted logs manually with `cns snapshot`. |
| **Auto-repro `## Acceptance`** | Routes items to stage `BUG` (`BUG-01`, `kind: bug`, `P0`–`P3`) and populates `## Acceptance` requiring a failing reproduction test verified via `epic.py verify BUG-01 -- <test_cmd>`. |

To attach an additional manual artifact (such as a redacted curl trace or thread dump) to an imported bug card:

```sh
# Pin an extra scrubbed JSON or text artifact and attach it to BUG-01
python3 cns/epic.py snapshot bug-repro-trace --epic specs/EPIC_001_APP --from-file /tmp/redacted-trace.json --format json --source sentry --card BUG-01
```

If an unredacted secret or PII pattern still survives normalization on a public or tracked stream, `sync import` fails closed with `deny_pii_or_secret` (use `--allow-pii-private` only when targeting a private gitignored stream).

[↑ Back to Top](#table-of-contents)

---

## 5. Automated GitHub Actions CI Bug-Intake Workflow

Copy [`examples/ci/cns-ci-bug-intake.yml`](../ci/cns-ci-bug-intake.yml) to `.github/workflows/cns-ci-bug-intake.yml` to automatically turn failed same-repository workflow runs into quarantined `BUG-*` cards:

```sh
mkdir -p .github/workflows
cp /path/to/swarmcns/examples/ci/cns-ci-bug-intake.yml .github/workflows/cns-ci-bug-intake.yml
```

The template runs safely on `workflow_run` (`completed`, failing conclusion, same repository only) and `workflow_dispatch`, passes all metadata strictly through `env:` (zero inline `${{ github.event.* }}` interpolation inside `run:` scripts), avoids `pull_request_target` entirely, and checks out with `fetch-depth: 0`. See [`examples/ci/README.md`](../ci/README.md) for all shipped workflow templates.

[↑ Back to Top](#table-of-contents)
