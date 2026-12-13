# Trello, Linear, Notion & Salesforce CRM Working-Set Recipes

Copy-ready CLI commands and minimal synthetic JSON payloads for the optional `trackers` module (`--with-module trackers`). All examples below are **100% offline-testable** using synthetic data with zero real credentials or PII. See the [Selective Tracker & CRM Bridge Handbook](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) for full guardrails and option tables.

## Table of Contents

1. [Trello (List / Card Subset)](#1-trello-list--card-subset)
2. [Linear (GraphQL Working Set)](#2-linear-graphql-working-set)
3. [Notion (Database Query Export)](#3-notion-database-query-export)
4. [Salesforce CRM (Sanitized Public vs. Private Stream)](#4-salesforce-crm-sanitized-public-vs-private-stream)

---

## 1. Trello (List / Card Subset)

Save a filtered Trello list/cards payload as `/tmp/trello-working-set.json` (omitting comments and attachments):

```json
{
  "lists": [
    { "id": "list-ready-01", "name": "Agent Ready" }
  ],
  "cards": [
    {
      "id": "card-64f101",
      "name": "Add rate-limit retry header on /v1/events",
      "desc": "Return Retry-After header when upstream burst cap triggers.",
      "closed": false,
      "idList": "list-ready-01",
      "labels": [{ "name": "bug" }, { "name": "p1" }],
      "shortUrl": "https://trello.com/c/example1"
    }
  ]
}
```

Preview, import into `specs/EPIC_001_APP`, and export verification receipts:

```sh
# 1. Read-only drift preview
python3 cns/epic.py sync plan --provider trello --epic specs/EPIC_001_APP --from-file /tmp/trello-working-set.json

# 2. Import thin quarantined card (automatically routes bug label -> BUG stage, P1)
python3 cns/epic.py sync import --provider trello --epic specs/EPIC_001_APP --from-file /tmp/trello-working-set.json --limit 25

# 3. Export compact status and SHA-256 verification receipts
python3 cns/epic.py sync export-status --provider trello --epic specs/EPIC_001_APP --json
```

---

## 2. Linear (GraphQL Working Set)

Pipe a filtered Linear GraphQL query (`first: 25`, scoped by label and open state) or save it to `/tmp/linear-working-set.json`:

```json
{
  "data": {
    "issues": {
      "nodes": [
        {
          "identifier": "APP-412",
          "title": "Harden webhook signature timestamp window",
          "description": "Reject replay timestamps older than 300 seconds.",
          "priority": 2,
          "priorityLabel": "High",
          "url": "https://linear.app/example/issue/APP-412",
          "state": { "name": "Todo", "type": "unstarted" },
          "labels": { "nodes": [{ "name": "security" }] }
        }
      ]
    }
  }
}
```

Fetch live or import from file:

```sh
# Option A: Fetch filtered GraphQL working set and pipe straight via --stdin
curl -sS --fail https://api.linear.app/graphql \
  -H "Authorization: ${LINEAR_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"query":"query { issues(first: 25, filter: { labels: { name: { eq: \"eos-ready\" } }, state: { type: { nin: [\"completed\", \"canceled\"] } } }) { nodes { identifier title description priority priorityLabel url state { name type } labels { nodes { name } } } } }"}' \
  | python3 cns/epic.py sync import --provider linear --epic specs/EPIC_001_APP --stdin --limit 25

# Option B: Preview and import from a saved JSON file
python3 cns/epic.py sync plan --provider linear --epic specs/EPIC_001_APP --from-file /tmp/linear-working-set.json
python3 cns/epic.py sync import --provider linear --epic specs/EPIC_001_APP --from-file /tmp/linear-working-set.json --limit 25
```

---

## 3. Notion (Database Query Export)

Export a filtered Notion database query (`page_size: 25`) to `/tmp/notion-working-set.json`:

```json
{
  "results": [
    {
      "id": "11111111-2222-3333-4444-555555555555",
      "url": "https://www.notion.so/example/Sync-Spec-11111111222233334444555555555555",
      "archived": false,
      "properties": {
        "Name": {
          "type": "title",
          "title": [{ "plain_text": "Document onboarding checklist for SDK v2" }]
        },
        "Status": {
          "type": "status",
          "status": { "name": "In Progress" }
        },
        "Priority": {
          "type": "select",
          "select": { "name": "Medium" }
        },
        "Tags": {
          "type": "multi_select",
          "multi_select": [{ "name": "docs" }, { "name": "sdk" }]
        },
        "Summary": {
          "type": "rich_text",
          "rich_text": [{ "plain_text": "Cover quickstart flags and sandbox verification." }]
        }
      }
    }
  ]
}
```

Preview and import into SwarmCNS™:

```sh
# 1. Preview changes
python3 cns/epic.py sync plan --provider notion --epic specs/EPIC_001_APP --from-file /tmp/notion-working-set.json

# 2. Import thin card (neutralizes reserved headings and fences untrusted text)
python3 cns/epic.py sync import --provider notion --epic specs/EPIC_001_APP --from-file /tmp/notion-working-set.json --limit 25
```

---

## 4. Salesforce CRM (Sanitized Public vs. Private Stream)

Choose between **sanitized public-safe exports** (for tracked epics) and **private gitignored streams** (when real contact fields are required locally).

### Option A: Sanitized Public Stream (Zero PII)

Strip `Email`, `Phone`, `MailingStreet`, and `SSN__c` before exporting `/tmp/salesforce-sanitized.json`:

```json
{
  "records": [
    {
      "Id": "006000000000001AAA",
      "Name": "Acme Corp — Q1 Sandbox Pilot",
      "StageName": "Qualification",
      "Priority": "High",
      "IsClosed": false,
      "Description": "Evaluate read-only MCP integration with 15-seat engineering team.",
      "Account": { "Name": "Acme Corp" },
      "ContactName": "A. Rivera (Partner Lead)",
      "InstanceUrl": "https://example.my.salesforce.com",
      "attributes": { "url": "/services/data/v60.0/sobjects/Opportunity/006000000000001AAA" }
    }
  ]
}
```

Import safely into a tracked epic (`CRM` stage is selected automatically for `salesforce`):

```sh
# 1. Verify zero PII blocks with sync plan
python3 cns/epic.py sync plan --provider salesforce --epic specs/EPIC_001_APP --from-file /tmp/salesforce-sanitized.json

# 2. Import sanitized CRM working set
python3 cns/epic.py sync import --provider salesforce --epic specs/EPIC_001_APP --from-file /tmp/salesforce-sanitized.json --limit 25
```

### Option B: Private Gitignored Stream (`--allow-pii-private`)

If your working set includes contact emails or phone numbers (for example, `"Email": "lead@partner.example.com"`), SwarmCNS **blocks import into any Git-tracked epic** (`deny_pii_or_secret`). Target an untracked, gitignored path such as `internal/founder-private/EPIC_002_CRM` and pass `--allow-pii-private`:

```sh
# Import PII-bearing CRM records strictly into a private gitignored stream
python3 cns/epic.py sync import --provider salesforce --epic internal/founder-private/EPIC_002_CRM --from-file /tmp/salesforce-private.json --allow-pii-private --limit 25
```
