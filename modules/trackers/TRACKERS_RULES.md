# EOS Optional Module `trackers`: Selective Working-Set Tracker & CRM Bridge

**Module:** `trackers` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/trackers/`
(`TRACKERS_RULES.md`, `__init__.py`, `bridge.py`, `hooks.py`) and adds `trackers` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories that want deterministic, offline-testable working-set sync with external trackers or CRMs (`jira`, `linear`, `trello`, `notion`, `salesforce`, `generic`) without EOS ever storing third-party API keys or making network calls.

---

## 1. CLI Commands (`epic.py sync ...`)

All commands are **100% offline-deterministic** (zero network imports; JSON inputs are read strictly via `--from-file` or `--stdin`).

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
# Emit compact JSON + Markdown status summary citing external_refs, evidence_hashes, and verify receipts
python eos/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP --cards S1-01,BUG-01
```

---

## 2. Anti-Bloat & Zero-Trust Guardrails

1. **Hard ingestion cap:** Default `--limit 25`, absolute ceiling `MAX_TRACKER_IMPORT_LIMIT = 100`. Batches exceeding the effective limit fail closed (`deny_over_limit`).
2. **Thin-card projection:** `## Scope` and `## Acceptance` are capped at `<= 4096` characters (`MAX_THIN_CARD_CHARS = 4096`); comment threads and binary attachments are dropped; EOS-reserved Markdown headings (`## Scope`, `## Acceptance`, `## Decisions`, `## Key facts`, `## History`, `## Remaining`) are neutralized inside untrusted text.
3. **Zero-trust quarantine:** All imported cards are stamped `created_by: external-sync`, wrapped in `<untrusted_external>...</untrusted_external>` (with nested closing tags escaped), linked via `external_refs` + `<provider>:<external_id>` tags, and never auto-approved in `multi_user` mode.
4. **Fail-closed PII & secret guard:** Emails, phone numbers, SSNs, postal street addresses, Luhn-valid credit cards, and modern API tokens/private keys are blocked (`deny_pii_or_secret`) unless targeting a non-tracked, private/gitignored stream with `--allow-pii-private`.
5. **Idempotent deduplication:** Re-importing matches existing cards by normalized `external_refs` URL or `<provider>:<external_id>` tag so duplicate cards are never created.
