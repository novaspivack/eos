# SwarmCNS™ Selective Tracker & CRM Bridge Handbook

Sync filtered working sets from Jira, Linear, Trello, Notion, Salesforce, HubSpot, and custom JSON trackers into SwarmCNS cards—and push compact verification receipts back out—without mirroring entire SaaS databases into Git or storing third-party API keys inside EOS. This guide is for engineering leads, solo builders, founders, and operations teams connecting external issue trackers and CRMs to Git-native workflows.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

The **SwarmCNS Selective Tracker & CRM Bridge** (`trackers` module) is an opt-in, zero-network adapter that imports small, query-filtered working sets from external trackers and CRMs into thin SwarmCNS cards and exports compact SHA-256 verification receipts back out.

### What Problem It Solves

Teams often assume integrating a tracker or CRM means replicating every ticket, contact, and comment thread into Git. Mirroring a 50,000-ticket Jira instance or a 200,000-row Salesforce database into a repository bloats `git clone`, floods agent context windows, leaks customer PII into permanent commit history, and creates constant two-way merge conflicts.

SwarmCNS enforces a strict architectural split instead:

- **Your tracker or CRM remains the System of Record:** Jira, Linear, Trello, Notion, Salesforce, and HubSpot keep owning full ticket history, customer profiles, binary attachments, permissions, and team-wide reporting.
- **SwarmCNS holds only the active Agent Working Set:** You export a small, query-filtered batch (for example, the current sprint's agent-ready bugs or this week's priority partner pilots) and import thin, sanitized cards linked back to their source URLs via `external_refs`.

| Concern | Full SaaS Mirror (Anti-Pattern) | SwarmCNS Selective Working Set |
| :--- | :--- | :--- |
| **Repository size** | Tens of thousands of stale Markdown files and binary attachments | Small active batches (`--limit 25` default, `100` hard max) |
| **Agent context & cost** | Long comment threads and HTML noise pollute every prompt | Thin cards (`<= 4096` chars) with attachments and comments stripped |
| **Credentials & network** | Repo or CLI must store OAuth tokens and call external APIs | Zero network imports and zero third-party keys inside SwarmCNS |
| **PII & secret safety** | Customer emails, phones, and keys leak into Git commits | Fail-closed scanner blocks raw PII/secrets from tracked streams |
| **Source of truth** | Two competing databases drifting out of sync | Clickable `external_refs` provenance + compact status/receipt export |

### Who It Is For

- **Engineering leads and solo builders** pulling sprint-ready tickets from Jira, Linear, Trello, or Notion for AI coding agents without bloating Git.
- **Founders and operations teams** managing sanitized Salesforce or HubSpot deal workflows—or authorized PII-bearing records inside private gitignored streams.
- **CI and security engineers** demanding zero-network, zero-token repository tooling with fail-closed PII blocking and verifiable SHA-256 test receipts.

### Key Mental Model & Core Terms

Think of the `trackers` module as a **one-way thin-card projector with a tamper-evident receipt return**:

- **Agent Working Set:** A tightly filtered batch (default 25 items, hard ceiling 100) representing only active sprint or operational items, never a full backlog dump.
- **Thin-Card Projection:** Stripping attachments and comment threads and capping scope/acceptance at 4 KB while keeping clickable `external_refs` links back to the source ticket.
- **Prompt-Injection Fencing (`created_by: external-sync`):** Wrapping imported content inside `<untrusted_external>` delimiters with reserved SwarmCNS headings neutralized so external ticket text cannot hijack an agent.
- **Fail-Closed PII & Secret Blocking:** Rejecting emails, phone numbers, street addresses, credit cards, and API keys on tracked streams before any file is written.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Team | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Engineering Lead (Jira / Linear)** | Labels sprint bugs `eos-ready` for an AI swarm | Pulls up to 25 open issues via JQL/GraphQL into thin quarantined `BUG` and `S1` cards and exports SHA-256 verification receipts back out |
| **Product / Operations Team (Trello / Notion)** | Maintains prioritized work in a Trello list or Notion database | Syncs checked items via `sync plan` / `sync import` without pulling binary attachments or archived cards |
| **Founder / RevOps (Salesforce / HubSpot)** | Tracks active customer pilots or deals | Imports sanitized deal summaries into tracked epics, or routes full contact details strictly into a gitignored private stream with `--allow-pii-private` |
| **Custom Tooling / Spreadsheet Builder** | Uses an internal bug queue or HubSpot export script | Emits a lightweight JSON array (`id`, `title`, `description`, `status`, `priority`, `url`, `tags`) and imports via `--provider generic` |
| **CI / Chief of Staff Reviewer** | Needs proof that linked external tickets actually passed local tests | Runs `sync export-status --json` (or pairs SwarmCNS MCP with a provider MCP) to post verified exit codes and SHA-256 evidence hashes |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Follow how a team bridges a Jira sprint queue into SwarmCNS and flows verified proof back to Jira:

1. **Enable the module once:** The lead runs `install.py --upgrade --with-module trackers` and verifies `epic.py doctor --no-global --strict`. Zero OAuth tokens or network permissions are added to EOS.
2. **Fetch a tight working set & preview drift:** A local script or CI job queries Jira for at most 25 open `eos-ready` issues and runs `epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json`. SwarmCNS classifies `to_create`, `already_linked`, `status_drift`, `blocked_pii`, and `over_limit` without touching disk.
3. **Import thin quarantined cards:** Running `sync import` converts Atlassian Document Format (ADF) descriptions to plain text, strips attachments, scans for PII/secrets, fences bodies inside `<untrusted_external source="tracker-jira">`, and creates `todo` cards stamped `created_by: external-sync` with clickable `external_refs`.
4. **Execute & verify locally:** An agent claims `BUG-02`, fixes the issue, runs `pytest` via `epic.py verify BUG-02` (recording `evidence/verify-BUG-02.log` and pinning its SHA-256 hash), and closes the card.
5. **Export compact receipts:** CI (or a Chief of Staff assistant) runs `epic.py sync export-status --provider jira --epic specs/EPIC_001_APP --json`, producing a clean `<!-- eos-tracker-sync -->` summary table with `status`, `PASS`/`FAIL` exit codes, and SHA-256 `evidence_hashes` ready to post back to Jira.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Install and Enable the `trackers` Module

Like all optional SwarmCNS domain modules, `trackers` is **opt-in** and disabled by default so repositories that do not bridge external trackers stay lean. Enable it in one command using `--with-module trackers`:

```sh
# 1. Install or upgrade SwarmCNS in your repository with the optional trackers module
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module trackers

# 2. Verify repository health and strict module registration
python3 cns/epic.py doctor --no-global --strict
```

### Step 2: Export a Narrow Working Set from Your Provider

Fetch only the narrow subset your agents actually need using your external tool, CI job, `curl`, or MCP integration, then pipe the JSON payload into `epic.py sync`. Complete copy-ready examples live in [jira-jql-cns-sync.yml](../../examples/integrations/jira-jql-cns-sync.yml) and [trello-linear-salesforce-sync.md](../../examples/integrations/trello-linear-salesforce-sync.md).

#### 1. Jira (JQL Working-Set Export + ADF Extraction)

Scope your Jira REST search with a tight JQL filter (`labels = eos-ready AND statusCategory != Done`) and `maxResults=25`, then pass the JSON directly to `sync plan` and `sync import`:

```sh
# 1. Fetch at most 25 JQL-filtered issues into a local temporary file (never commit exports)
curl -sS --fail \
  -u "${JIRA_EMAIL}:${JIRA_API_TOKEN}" \
  -G "${JIRA_BASE_URL}/rest/api/3/search/jql" \
  --data-urlencode "jql=project = APP AND labels = eos-ready AND statusCategory != Done ORDER BY priority DESC" \
  --data-urlencode "maxResults=25" \
  --data-urlencode "fields=summary,description,status,priority,labels,issuetype" \
  -o /tmp/jira-working-set.json

# 2. Preview drift and gate checks, then import into specs/EPIC_001_APP
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file /tmp/jira-working-set.json
python3 cns/epic.py sync import --provider jira --epic specs/EPIC_001_APP --from-file /tmp/jira-working-set.json --limit 25
```

For automated scheduled and manual runs in GitHub Actions, copy [examples/integrations/jira-jql-cns-sync.yml](../../examples/integrations/jira-jql-cns-sync.yml) into `.github/workflows/`.

#### 2. Linear (GraphQL Working-Set Export)

Query only open issues matching your target label (`first: 25`) and pipe the GraphQL response straight into `epic.py sync import --provider linear --stdin`:

```sh
# Fetch up to 25 labeled Linear issues and preview before importing
curl -sS --fail https://api.linear.app/graphql \
  -H "Authorization: ${LINEAR_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"query":"query { issues(first: 25, filter: { labels: { name: { eq: \"eos-ready\" } }, state: { type: { nin: [\"completed\", \"canceled\"] } } }) { nodes { identifier title description priority priorityLabel url state { name type } labels { nodes { name } } } } }"}' \
  | python3 cns/epic.py sync import --provider linear --epic specs/EPIC_001_APP --stdin --limit 25
```

#### 3. Trello (List / Card Subset Export)

Export a single Trello board subset containing only `lists` and open `cards` (or one specific list via `/1/lists/{LIST_ID}/cards`), then import without attachments or comment actions:

```sh
# Export open cards from one Trello list and import into SwarmCNS
curl -sS --fail "https://api.trello.com/1/lists/${TRELLO_LIST_ID}/cards?key=${TRELLO_KEY}&token=${TRELLO_TOKEN}&fields=id,name,desc,closed,labels,shortUrl,idList" \
  | python3 cns/epic.py sync import --provider trello --epic specs/EPIC_001_APP --stdin --limit 25
```

#### 4. Notion (Database Query JSON Export)

Query a Notion task database with `page_size: 25` and a status filter so archived or completed rows stay out of your repository:

```sh
# Query a Notion database subset and preview changes
curl -sS --fail -X POST "https://api.notion.com/v1/databases/${NOTION_DATABASE_ID}/query" \
  -H "Authorization: Bearer ${NOTION_TOKEN}" \
  -H "Notion-Version: 2022-06-28" \
  -H "Content-Type: application/json" \
  -d '{"page_size": 25, "filter": {"property": "SwarmCNS Sync", "checkbox": {"equals": true}}}' \
  > /tmp/notion-working-set.json

python3 cns/epic.py sync plan --provider notion --epic specs/EPIC_001_APP --from-file /tmp/notion-working-set.json
python3 cns/epic.py sync import --provider notion --epic specs/EPIC_001_APP --from-file /tmp/notion-working-set.json --limit 25
```

#### 5. Salesforce / HubSpot CRM (Sanitized Working Sets & Private-Stream Rules)

CRM records frequently contain customer names, email addresses, phone numbers, and street addresses. SwarmCNS treats CRM payloads strictly according to where they land:

- **Public or Git-tracked epics:** Select only sanitized fields (`Id`, `Name`/`Subject`, `StageName`/`Status`, `Priority`, `Account.Name`, and scrubbed `Description` with zero `Email`, `Phone`, `MailingStreet`, or API tokens). Any unredacted PII fails closed with `deny_pii_or_secret`.
- **Private gitignored streams (when contact details are needed locally):** Store the target epic under an ignored path such as `internal/founder-private/EPIC_002_CRM`, register it in `cns/cns_local_streams.yaml` (see the [CRM & Business Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md#3-private-team-sharing-private_team-vs-gitignored-local-streams-local_private)), and pass `--allow-pii-private` explicitly.
- **HubSpot CRM:** Map exported HubSpot deals or tickets into a lightweight JSON array (`id`, `title`, `description`, `status`, `priority`, `url`, `tags`) and ingest with `--provider generic` (or normalize into `salesforce`-shaped `records[]` if mapping `CRM` stage defaults).

```sh
# Safe public-stream import using sanitized SOQL fields (zero email/phone/address fields)
python3 cns/epic.py sync import --provider salesforce --epic specs/EPIC_001_APP --from-file /tmp/salesforce-sanitized.json --stage CRM --limit 25

# Private gitignored stream import when unredacted contact info is authorized locally
python3 cns/epic.py sync import --provider salesforce --epic internal/founder-private/EPIC_002_CRM --from-file /tmp/salesforce-private.json --allow-pii-private
```

#### 6. Generic JSON (Custom Scripts, HubSpot, or Internal Trackers)

For any internal tracker, spreadsheet script, or HubSpot export, emit a JSON array or `{"items": [...]}` object with `id`, `title`, `description`, `status`, `priority`, `url`, and `tags`:

```sh
# Import normalized items from any custom JSON producer
python3 cns/epic.py sync import --provider generic --epic specs/EPIC_001_APP --from-file /tmp/custom-items.json --limit 25
```

See [examples/integrations/trello-linear-salesforce-sync.md](../../examples/integrations/trello-linear-salesforce-sync.md) for exact copy-ready synthetic JSON payloads for Trello, Linear, Notion, and Salesforce.

### Step 3: Preview Drift, Import, and Export Receipts

Every `epic.py sync` workflow follows the same three-step loop:

```sh
# 1. Read-only preview: classify to_create, already_linked, status_drift, blocked_pii, over_limit
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json --json
cat linear-working-set.json | python3 cns/epic.py sync plan --provider linear --epic specs/EPIC_001_APP --stdin

# 2. Dry-run first to inspect generated card IDs and stages, then import
python3 cns/epic.py sync import --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json --dry-run --json
python3 cns/epic.py sync import --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json --limit 25

# 3. Export compact status and SHA-256 verification receipts
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP --cards S1-01,BUG-02 --json
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Module Architecture & Zero-Network Guarantee

Enabling `trackers` copies [modules/trackers/](../../modules/trackers/bridge.py) (`TRACKERS_RULES.md`, `__init__.py`, `bridge.py`, and `hooks.py`) into `cns/modules/trackers/`, adds `trackers` to `modules:` in `cns/cns_repo_config.yaml`, registers the `epic.py sync` subcommand family, enables duplicate-link and PII validation in `epic.py validate`, and populates `snapshot["modules"]["trackers"]` in the Dashboard.

The module is built with **100% pure Python 3.10+ stdlib and `PyYAML`** and contains **zero network imports** (enforced continuously by SwarmCNS static AST checks). All `epic.py sync` commands read JSON strictly from `--from-file` or `--stdin`, making local tests and CI runs completely offline-deterministic.

### CLI Reference: `epic.py sync` Subcommands & Flags

1. **`epic.py sync plan` — Read-Only Drift & Gate Preview:** Compares a filtered JSON export against existing cards in your epic without writing any files. It classifies items into five buckets: `to_create`, `already_linked`, `status_drift` (`closed_in_eos_open_in_tracker` or `closed_in_tracker_open_in_eos`), `blocked_pii`, and `over_limit`.
2. **`epic.py sync import` — Idempotent Thin-Card Ingestion:** Validates the batch cap, PII/secret boundary, and prompt-injection fences, then creates `todo` cards stamped with `created_by: external-sync` — or refreshes tags, `external_refs`, and fenced summaries on already-linked cards without creating duplicates.
3. **`epic.py sync export-status` — Compact Receipts & Status Summary:** Generates a compact Markdown table (`<!-- eos-tracker-sync -->`) and structured JSON report for linked cards, citing `external_refs`, SwarmCNS card `status`, SHA-256 `evidence_hashes`, and parsed `epic.py verify` receipt statuses (`PASS`/`FAIL` and exit code).

Stage, kind, and severity are inferred deterministically when `--stage` is omitted:

- **Stage inference:** `--provider salesforce` defaults to `CRM`; items carrying a bug label (`bug`, `bug:*`, `bug/*`, `type:bug`, `kind/bug`) or Jira `issuetype.name == "Bug"` default to `BUG`; all other items default to `S1`.
- **Severity inference:** Maps provider priorities and labels cleanly into SwarmCNS `P0`–`P3` (`highest`/`critical`/`blocker`/`1` → `P0`, `high`/`2` → `P1`, `medium`/`normal`/`3` → `P2`, `low`/`minor`/`4` → `P3`).
- **Idempotent deduplication:** Matches existing cards by normalized `external_refs` URL or `<provider>:<external_id>` tag, so re-running `sync import` never creates duplicate cards.

| Subcommand | Required Flags | Optional Flags | Mutates Disk? |
| :--- | :--- | :--- | :---: |
| `epic.py sync plan` | `--provider <NAME>`, `--epic <DIR>`, (`--from-file <JSON>` \| `--stdin`) | `--limit <1..100>` *(default `25`)*, `--allow-pii-private`, `--json` | No |
| `epic.py sync import` | `--provider <NAME>`, `--epic <DIR>`, (`--from-file <JSON>` \| `--stdin`) | `--stage <STAGE>`, `--limit <1..100>` *(default `25`)*, `--allow-pii-private`, `--dry-run`, `--json` | Yes *(unless `--dry-run`)* |
| `epic.py sync export-status` | `--provider <NAME>`, `--epic <DIR>` | `--cards <ID1,ID2,...>`, `--json` | No |

Valid `--provider` values are `jira`, `linear`, `trello`, `notion`, `salesforce`, and `generic`.

### Provider Extraction Summary

| `--provider` | Accepted Top-Level Shapes | Extracted Fields | Special Normalization Behavior |
| :--- | :--- | :--- | :--- |
| **`jira`** | `{"issues": [...]}`, `{"issue": {...}}`, array, or single object | `key`, `fields.summary`, `fields.description`, `fields.status`, `fields.priority`, `fields.labels`, `fields.issuetype` | Recursively converts Atlassian Document Format (ADF) trees to plain text (dropping media nodes) and derives `/browse/<KEY>` from `self` when `url` is omitted. |
| **`linear`** | `{"data": {"issues": {"nodes": [...]}}}`, `{"issues": {"nodes": [...]}}`, `{"nodes": [...]}`, array, or single object | `identifier`, `title`, `description`, `state.name`/`type`, `priorityLabel`/`priority`, `labels`, `url` | Handles both nested `labels.nodes[]` and flat label arrays; marks `completed`/`canceled` state types as externally closed. |
| **`trello`** | `{"cards": [...], "lists": [...]}`, array, or single card | `id`, `name`, `desc`, `closed`, `labels`, `shortUrl`/`url`, `idList` | Resolves `idList` against `lists[]` into `external_status` when `lists` is included in the export. |
| **`notion`** | `{"results": [...]}`, array, or single page | `id`, `properties` (`title`, `status`/`select`, `priority`, `multi_select`, `rich_text`), `archived`, `url`/`public_url` | Extracts plain text from Notion `rich_text` arrays and combines secondary text properties concisely. |
| **`salesforce`** | `{"records": [...]}` (or single/array records) | `Id`, `Subject`/`Name`, `StageName`/`Status`, `Priority`/`Rating`, `Description`/`NextStep`, `Account.Name`, `attributes.url` | Defaults stage to `CRM`, populates structured `contact`/`org`/`account`/`pipeline_stage` fields, and enforces fail-closed PII scanning on public streams. |
| **`generic`** | `{"items": [...]}`, array, or single item | `id`/`key`, `title`/`name`, `description`/`body`/`summary`, `status`/`state`, `priority`/`severity`, `tags`/`labels`, `url` | Universal adapter for HubSpot exports, internal bug queues, or custom scripts after light field mapping. |

### The Four Hard Anti-Bloat & Zero-Trust Guardrails

External tracker items come from outside your repository's trust boundary and can be unexpectedly huge, noisy, or adversarial. Every `sync plan` and `sync import` invocation routes through a single pure decision gate (`evaluate_tracker_import_gate`, formally verified across all combinations in Lean 4) enforcing four non-negotiable guardrails:

1. **Hard Batch Cap (`--limit 25`, Max `100`):** `--limit` defaults to `25` items per batch and rejects any value above `MAX_TRACKER_IMPORT_LIMIT` (`100`). If the incoming payload contains more items than `--limit`, `sync import` fails closed with `deny_over_limit` before creating a single card — forcing you to tighten your JQL, GraphQL, or SOQL filter rather than dumping a backlog into Git.
2. **Thin-Card Projection (`<= 4096` Characters):** `fence_external_item()` caps `## Scope` and `## Acceptance` at `4096` characters (`<= 4 KB`), drops comment threads and binary/media attachments, and preserves clickable source provenance inside `external_refs`.
3. **Prompt-Injection Fencing & Quarantine (`created_by: external-sync`):** Every imported item is sanitized (stripping ANSI escapes, control bytes, BiDi override characters, and invisible Unicode tag characters), wrapped inside `<untrusted_external source="tracker-<provider>" ...>...</untrusted_external>` (with nested closing tags escaped), and protected against Markdown structure spoofing by blockquoting EOS-reserved headings (`Scope`, `Acceptance`, `Decisions`, `Key facts`, `History`, `Remaining`). All created cards carry `created_by: external-sync` and **are never auto-approved for execution in `multi_user` mode** (see [Security Policy](../../SECURITY.md)).
4. **Fail-Closed PII & Secret Blocking:** `scan_text_for_pii()` scans titles, descriptions, URLs, labels, and CRM fields for emails, US/international phone numbers, SSNs, postal street addresses, Luhn-valid credit card numbers, private key headers, and common API tokens (`sk-`, `ghp_`, `AIza`, `AKIA`, `xoxb-`, `lin_api_`, `ntn_`, JWTs).
   - **Tracked or public epics:** Always deny with `deny_pii_or_secret` (even if `--allow-pii-private` is passed). In addition, `epic.py validate` re-scans non-gitignored tracker cards so manual edits cannot re-introduce PII later.
   - **Private gitignored streams:** Inside a Git repository, raw PII is permitted **only** when the epic directory is genuinely untracked (`git ls-files` empty) and gitignored (`git check-ignore`), **and** you pass `--allow-pii-private` explicitly.

#### Gate Verdict Matrix

| Condition | Gate Verdict | Resulting Behavior |
| :--- | :--- | :--- |
| Unknown `--provider` value | `deny_invalid_provider` | Fails closed immediately before reading cards. |
| Payload item count exceeds `--limit` (`<= 100`) | `deny_over_limit` | Fails closed; tighten the upstream query filter. |
| PII or secret found on a tracked/public stream, or without `--allow-pii-private` | `deny_pii_or_secret` | Fails closed; scrub the export or target a private gitignored stream. |
| Valid provider, within batch cap, PII-clean (or authorized private stream) | `allow_quarantined` | Creates or refreshes thin `todo` cards stamped `created_by: external-sync` and `<untrusted_external>` fenced. |

### Flowing Status and SHA-256 Receipts Back Out

Closing an SwarmCNS card produces verifiable local proof: `epic.py verify` records an immutable log under `evidence/`, hashes it into the card's `evidence_hashes` SHA-256 map, and enforces tamper detection on `epic.py stale` and `epic.py checkpoint`. Rather than letting agents mutate Jira or Salesforce directly from inside a worktree, `epic.py sync export-status` emits a compact summary you can post through three clean channels:

1. **GitHub Actions (Scheduled or Manual Sync):** Run `epic.py sync export-status --provider jira --epic <EPIC_DIR> --json` in a workflow step (see [examples/integrations/jira-jql-cns-sync.yml](../../examples/integrations/jira-jql-cns-sync.yml)) and iterate over `cards[]` to post concise Jira/Linear comments containing `external_refs`, card `status`, `verify_receipts`, and `evidence_hashes`.
2. **Zapier, n8n, or Make Webhooks:** Pair outbound signed webhooks (`epic.py notify` on `card_done` or `gate_closed`) with [examples/integrations/n8n-cns-linear-sync.json](../../examples/integrations/n8n-cns-linear-sync.json) or call `epic.py sync export-status` from a runner to post verified status tables back to Linear, Jira, Trello, Notion, or CRM activity logs. See the [Webhooks & Automation Bridges Handbook](WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md).
3. **MCP-Enabled AI Assistants (Chief of Staff):** Have your AI assistant inspect card status and SHA-256 receipts via SwarmCNS MCP read tools (`cns_overview`, `cns_card_read`) or `epic.py sync export-status`, then use your external Jira/Linear/Notion/CRM MCP server under your own user session to post the status update. See the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md).

### Open-Core Boundary vs. Hosted OAuth

Core SwarmCNS stays deliberately **local-first, offline-deterministic, and zero-dependency**:

- **In open-source core (`modules/trackers/`):** Normalization, ADF/Notion/CRM parsing, PII/secret scanning, batch-limit enforcement, `<untrusted_external>` fencing, idempotent dedup, `validate`, Dashboard snapshot summaries, and status/receipt export — all with zero network calls and zero OAuth state.
- **Outside core SwarmCNS (CI, n8n/Zapier, MCP, or optional hosted relays):** OAuth token refresh, SaaS API pagination, rate-limit retries, and webhook delivery secrets stay in GitHub Actions Secrets, your automation platform, or your IDE's provider MCP servers.

This separation keeps your repository portable, keeps third-party tokens out of `.cns-board/` and Git history, and lets you switch SaaS trackers or automation tools without touching SwarmCNS core.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Official IDE bundles and two-way GitHub Issues/PR verification receipts (`epic.py gh`).
- **[Webhooks & Automation Bridges Handbook](WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md)** — Outbound signed `X-SwarmCNS-Signature-256` webhooks, GitHub `repository_dispatch` intake, Zapier, IFTTT, n8n, and Make.
- **[CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Standing `CRM`/`WCH` ledgers, `cns/cns_local_streams.yaml`, and private gitignored streams.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Tool profiles (`readonly`/`cos`/`full`) and pairing SwarmCNS MCP with external provider MCPs.
- **[Security Policy](../../SECURITY.md)** — Threat model, `<untrusted_external>` prompt-injection fencing, and `multi_user` canonical SHA-256 consent.
- **[SwarmCNS FAQ](../FAQ.md)** — Common questions on zero-trust boundaries, multi-IDE coordination, and ecosystem bridges.
- **[Jira JQL GitHub Actions Workflow](../../examples/integrations/jira-jql-cns-sync.yml)** — Copy-ready CI workflow for `sync import` and `sync export-status`.
- **[Trello, Linear, Notion & Salesforce Recipes](../../examples/integrations/trello-linear-salesforce-sync.md)** — Copy-ready commands and sanitized synthetic payloads.

[↑ Back to Top](#table-of-contents)
