---
id: IDE-10
title: "Selective Working-Set Tracker & CRM Bridge (Jira, Linear, Trello, Notion, Salesforce, Generic JSON) with Hard Caps & PII Guard"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_019_TRK/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, trackers, jira, linear, trello, salesforce-adapter, crm-bridge, module, v1.2.2, v1.3.0]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-10 — Selective Working-Set Tracker & CRM Bridge (`Jira`, `Linear`, `Trello`, `Notion`, `Salesforce`, Generic JSON) with Hard Caps & PII Guard

## Scope

Allow EOS teams to pull a **small, explicitly filtered active Working Set** of epics, specs, bug reports, or CRM action items from third-party SaaS trackers (`Jira`, `Linear`, `Trello`, `Notion`, `Salesforce`, `HubSpot`, or generic JSON) and push crisp status + SHA-256 verification summaries back — **without ever mirroring an entire enterprise database into Git or adding vendor SDKs to EOS core**:

1. **Clear Boundary — System of Record vs. Agent Working Set:**
   - Third-party SaaS tools remain the System of Record (thousands of tickets, noisy discussion history, full customer PII).
   - EOS imports **only** an explicitly scoped working set (e.g., Jira JQL `labels = "eos-agent"`, one Trello list `"Ready for Agents"`, one Linear label/cycle, or one sanitized Salesforce campaign view).
2. **4 Mandatory Anti-Bloat & Zero-Trust Guardrails:**
   - **Hard ingestion cap:** Default `--limit 25` (hard ceiling `100`); fail-closed rejection on unbounded bulk dumps.
   - **Thin-card projection (no discussion bloat):** Extract only `title`, `status`, `priority`, concise `scope` / `acceptance` (strictly truncated to `<= 4 KB`), and a clickable back-link in `external_refs:`. Never dump comment threads, attachments, or historical chatter into `_eos/work/` — agents follow `external_refs` (or query provider MCP on demand) only when needed.
   - **Prompt-injection fencing & local consent:** Wrap all imported external prose in `<untrusted_external>` and stamp `created_by: external-sync` (never auto-approved for execution in `multi_user` mode, matching `modules/github_bridge/`).
   - **Fail-closed PII & secret guard:** Reuse `modules/ops` PII/secret scanners on CRM/Salesforce imports so raw emails, phones, SSNs, or street addresses never commit into tracked public cards (use opaque record IDs + redacted metadata, or gitignored private streams).
3. **Offline-First Normalized Module (`modules/trackers/`, pure Python 3.10+ stdlib + `PyYAML`, zero network calls in core):**
   - `epic.py sync plan --provider jira|linear|trello|notion|salesforce|generic --epic <DIR> (--from-file <JSON> | --stdin) [--limit 25] [--json]` — read-only diff (`to_create`, `already_linked`, `status_drift`, `over_limit_rejected`).
   - `epic.py sync import --provider <...> --epic <DIR> (--from-file <JSON> | --stdin) [--stage S1|BUG|CRM] [--limit 25] [--dry-run] [--json]` — idempotent dedup by `external_refs`, thin-card projection, `<untrusted_external>` fencing, PII check.
   - `epic.py sync export-status --provider <...> --epic <DIR> [--cards <IDs>] [--json]` — emits compact status + SHA-256 `evidence_hashes` + `epic.py verify` receipt summaries for GitHub Actions, Zapier/n8n/Make, or MCP tools to write back without EOS holding vendor credentials.
4. **Open-Core Split:** Offline JSON/MCP/webhook working-set bridge ships in free AGPL EOS (`v1.2.2` / `v1.3.0`); always-on hosted live OAuth connectors remain part of deferred `IDE-08` (EOS Cloud / Enterprise).

## Acceptance

- Pure stdlib + `PyYAML` `modules/trackers/` passes `scripts/check_eos_invariants.py` (zero network imports in module, zero cross-module imports).
- Unit tests verify all 6 provider adapters (`jira`, `linear`, `trello`, `notion`, `salesforce`, `generic`), hard `--limit` fail-closed rejection, `<= 4 KB` truncation, idempotent `external_refs` dedup, `<untrusted_external>` fencing, and fail-closed PII blocking on CRM imports.
- Optional Lean 4 decision table for ingestion/PII/limit gate + handbook recipes + `docs/i18n/` front-door sync per `AGENTS.md` Checklists A & B.

## Key facts

- Builds directly on the proven zero-network offline-JSON module pattern shipped in `v1.2.0` (`modules/github_bridge/`).

## History

- 2026-12-08 08:39 ET — created (deferred) as a `v1.2.2` / `v1.3.0` candidate per owner request.
- 2026-12-08 09:03 ET — status deferred → moved. Promoted into EPIC_019_TRK/S1-01 for EOS v1.3.0 release

## Remaining

- Promote to an active epic (`EPIC_019_...`) when ready to build the next feature release.
