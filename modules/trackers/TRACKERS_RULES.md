# EOS Optional Module `trackers`: Selective Working-Set Tracker, CRM & Observability Bridge

**Module:** `trackers` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/trackers/`
(`TRACKERS_RULES.md`, `__init__.py`, `bridge.py`, `observability.py`, `hooks.py`) and adds `trackers` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories that want deterministic, offline-testable working-set sync with external trackers, CRMs, or observability/CI failure feeds (`jira`, `linear`, `trello`, `notion`, `salesforce`, `hubspot`, `generic`, `sentry`, `datadog`, `ci-log`) without EOS ever storing third-party API keys or making network calls.

---

## 1. CLI Commands (`epic.py sync ...`)

All commands are **100% offline-deterministic** (zero network imports; JSON or CI log inputs are read strictly via `--from-file` or `--stdin`).

```sh
# Preview a Jira/Linear/Trello/Notion/Salesforce/Generic working-set JSON import without writing cards
python eos/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file issues.json --json
```

```sh
# Import up to 25 (max 100) filtered items as quarantined thin EOS cards
python eos/epic.py sync import --provider linear --epic specs/EPIC_001_APP --stdin --stage S1 < linear.json
```

```sh
# Import CRM records containing PII strictly into a private gitignored stream
python eos/epic.py sync import --provider salesforce --epic internal/founder-private/EPIC_002_CRM --from-file deals.json --allow-pii-private
```

```sh
# Import a Sentry issue/event JSON payload as a quarantined BUG-* card with a scrubbed pinned snapshot
python eos/epic.py sync import --provider sentry --epic specs/EPIC_001_APP --from-file sentry-issue.json
```

```sh
# Pipe a failing CI log directly into a quarantined BUG-* card (use --no-snapshot to skip pinning)
gh run view 12345 --log-failed | python eos/epic.py sync import --provider ci-log --epic specs/EPIC_001_APP --stdin
```

```sh
# Emit compact JSON, Markdown, Jira ADF, or Linear GraphQL status summary (--dry-run previews outbound payload)
python eos/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP --cards S1-01,BUG-01 --format jira-adf --dry-run
```

```sh
# Import HubSpot tickets/deals (including PII) strictly into a private gitignored stream
python eos/epic.py sync import --provider hubspot --epic internal/founder-private/EPIC_002_CRM --from-file hubspot-tickets.json --allow-pii-private
```

```sh
# Import a single Linear Issue webhook envelope safely
python eos/epic.py sync import --provider linear --epic specs/EPIC_001_APP --from-file linear-webhook.json
```

---

## 2. Anti-Bloat & Zero-Trust Guardrails

1. **Hard ingestion cap:** Default `--limit 25`, absolute ceiling `MAX_TRACKER_IMPORT_LIMIT = 100`. Batches exceeding the effective limit fail closed (`deny_over_limit`).
2. **Thin-card projection:** `## Scope` and `## Acceptance` are capped at `<= 4096` characters (`MAX_THIN_CARD_CHARS = 4096`); comment threads and binary attachments are dropped; EOS-reserved Markdown headings (`## Scope`, `## Acceptance`, `## Decisions`, `## Key facts`, `## History`, `## Remaining`) are neutralized inside untrusted text.
3. **Zero-trust quarantine:** All imported cards are stamped `created_by: external-sync`, wrapped in `<untrusted_external>...</untrusted_external>` (with nested closing tags escaped), linked via `external_refs` + `<provider>:<external_id>` tags, and never auto-approved in `multi_user` mode.
4. **Fail-closed PII & secret guard:** Emails, phone numbers, SSNs, postal street addresses, Luhn-valid credit cards, HTTP `Authorization`/`Cookie`/`Set-Cookie`/`X-API-Key` headers, DSN userinfo, DB URL credentials, Sentry/Datadog tokens, and modern API tokens/private keys are blocked (`deny_pii_or_secret`) unless targeting a non-tracked, private/gitignored stream with `--allow-pii-private`.
5. **Idempotent deduplication:** Re-importing matches existing cards by normalized `external_refs` URL or `<provider>:<external_id>` tag so duplicate cards are never created.

---

## 3. Observability & CI Failure Intake (`sentry`, `datadog`, `ci-log`)

1. **Auto-routed `BUG-*` cards with repro acceptance:** `sentry` (issues, events, webhooks), `datadog` (Error Tracking, Monitor, and Log alerts), and `ci-log` (structured CI JSON or raw pytest, Jest/Vitest, Go, Rust, and Python traceback logs) route by default to `stage: BUG`, `kind: bug`, `created_by: external-sync`, and populate `## Acceptance` with an actionable failing-reproduction-test requirement (`epic.py verify <CARD_ID> -- <test_cmd>`).
2. **Pre-render & pre-pin secret scrubbing (`modules/trackers/observability.py`):** Before card rendering or snapshot pinning, structured sensitive subtrees (`request.cookies`, `request.env`, `request.data`, `cookies`, `authorization`, `cookie`, `set-cookie`, `x-api-key`, `x-auth-token`, `user.email`, `user.ip_address`, `ip_address`) are stripped, and DSN userinfo, DB connection credentials, HTTP auth/cookie/API-key headers, Sentry/Datadog tokens, and host home paths are scrubbed.
3. **Scrubbed snapshot pinning (`--no-snapshot` opt-out):** `sync import` pins the **scrubbed** JSON or text snapshot via `epic.pin_external_snapshot()` into `<epic>/evidence/snapshots/` with a SHA-256 metadata manifest and attaches the snapshot path to `card.evidence` (never pinning raw unredacted secrets). Pass `--no-snapshot` to skip snapshot creation.
