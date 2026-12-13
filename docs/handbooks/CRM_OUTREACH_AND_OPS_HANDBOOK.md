# SwarmCNS™ CRM & Business Operations Handbook

Run founder or team CRM, partner and investor outreach, follow-up queues, operational watchlists, and binding business commitments right inside Git with zero SaaS lock-in. This guide is written for founders, partnerships leads, Chief of Staff agents, and operations teams managing external relationships alongside engineering epics.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

> [!NOTE]
> **Looking for DevOps, cloud infrastructure health, or incident response?** See the [SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md). This handbook covers **CRM, partner/investor outreach, watchlists, and non-engineering business operations**.

Most startups and research teams scatter relationship and operational memory across spreadsheets, browser tabs, personal notes, and chat threads. When a follow-up slips or someone leaves a thread, nobody knows what was promised, who owns the next touchpoint, or which engineering epic a partner pilot depends on.

**SwarmCNS** treats relationships, outreach pipelines, watchlists, and business commitments as first-class Git-native records right alongside your work epics — either shared inside a private company/team repository (`privacy.repo_posture: private_team` + `visibility: repo_private`, which `site export-public` automatically strips) or isolated inside **gitignored private streams** (`cns/cns_local_streams.yaml`, `visibility: local_private`) on public/incubation repos or for founder-only/HR/PHI data. You do not need to write code: manage everything from the local **SwarmCNS Dashboard**, through natural-language **"card it"** requests to an AI Chief of Staff over **MCP**, or via concise CLI commands (`epic.py new --private --auto-id` captures a private card in `< 3s`).

> **New to SwarmCNS?** Read the [Quick Start](../../QUICKSTART.md), [Vocabulary](../VOCABULARY.md), and [User Guide](../USER_GUIDE.md). For non-code wikis and deferred idea vaults, see the [Knowledge Base and Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md).

- **Zero SaaS, zero database, `$0` runtime:** Core SwarmCNS runs on Python 3.10+ stdlib and `PyYAML` over plain Markdown and YAML files inside your Git repository, with no per-seat subscriptions or external sync daemons.
- **Cross-linked to real engineering work:** A partner pilot card (`CRM-01`) can link directly to an engineering milestone card (`EPIC_012_FED/S3-02`) and a pricing ruling (`D-20261106-01`), surfacing the business-to-engineering dependency in the Dashboard **Knowledge Graph**.
- **Zero-SaaS auditability:** Every touchpoint in `## History`, persistent note in `## Comments`, and commitment in `_cns/DECISIONS.md` carries Git history and timestamps; `epic.py validate --strict` verifies against `git HEAD` that past decisions were not rewritten.
- **Cleanly separated from engineering queues:** Standing ledger stages (`CRM`, `WCH`, `IDE`, `NOT`, `PAP`) validate strictly on `epic.py checkpoint` without cluttering engineering `epic.py ready` queues or DAG critical paths.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team or Role | Trigger Event | How SwarmCNS CRM & Business Ops Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Partnerships & BD Leads** | Negotiating a cloud marketplace listing or customer pilot | Tracks contact metadata, `pipeline_stage`, `next_due`, and links directly to engineering cards via `related:` | Engineering blockers and partner commitments stay visible in one **Knowledge Graph** |
| **Founders & Fundraising** | Running a seed or Series A investor pipeline | Stores confidential memos and outreach cards inside `.gitignore`d `cns_local_streams.yaml` (`private: true`) | Zero confidential contacts ever hit `git push`, while `epic.py ledger` sorts follow-ups by due date |
| **Chief of Staff Agents** | Morning executive triage across email, calendar, and epics | Queries `cns_ops_due` and `cos_daily_briefing` over native MCP (`--profile cos`) | Surfaces overdue touchpoints and `awaiting: owner` pricing questions automatically |
| **Product & Strategy Teams** | Monitoring competitors, standards, or vendors | Uses `markdown_table` streams (`WATCHLIST.md`) or `WCH` cards with explicit re-evaluation triggers | Lightweight tracking in Dashboard alongside active epics without SaaS subscriptions |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Managing the Northwind Cloud Partner Pilot (`CRM-01`)

1. **Private Stream Isolation:** A partnerships lead stores confidential partner details inside a gitignored directory (`internal/founder-private/CRM/EPIC_001_CRM`) registered in `cns/cns_local_streams.yaml` (`private: true`). When shared Dashboards are built with `--exclude-private`, partner emails stay strictly local.
2. **Carding & Cross-Linking (`CRM-01`):** She creates `CRM-01` (*"Northwind Cloud — Multi-Region Marketplace Listing"*) with `pipeline_stage: negotiating`, `cadence_days: 7`, `related: ["EPIC_012_FED/S3-02"]`, and `decisions: [D-20261106-01]` (the binding 90-day pilot terms recorded in `_cns/DECISIONS.md`).
3. **Engineering Visibility & Touchpoint Logging:** After a Tuesday sync, she logs the interaction via `epic.py ops touch CRM-01 --note "Synced on telemetry v2 sign-off"`. SwarmCNS automatically updates `last_touch` and advances `next_due` by `cadence_days` (`7` days).
4. **Chief of Staff Overdue Radar:** The next Monday, the Chief of Staff agent calls `epic.py ops due --days 7 --json` (or `cns_ops_due` over MCP), spots that `EPIC_012_FED/S3-02` just completed in the **Knowledge Graph**, and alerts the partnerships lead in the Dashboard **Modules → Ops** and **Direct to You (`@owner`)** inbox to send final pilot sign-off.
5. **Pricing Concession Escalation:** When Northwind asks for an extra discount, she sets `status: blocked --awaiting owner` on `CRM-01`, surfacing the decision cleanly in `STATE.md` and the Dashboard Human Attention rail until approved and logged as a new `D-*` ruling.

```text
@cos-agent -> @owner: Northwind Cloud pilot (CRM-01) is due today (`next_due: 2026-11-28`).
Linked engineering card EPIC_012_FED/S3-02 verified done; pilot terms governed by D-20261106-01.
Action needed: Approve 90-day pilot pricing concession (`awaiting: owner` on CRM-01).
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Gitignore Private Data & Register Local Streams

Keep confidential contacts, investor notes, and negotiation terms out of tracked Git history by adding private paths to `.gitignore` and declaring them in `cns/cns_local_streams.yaml` (`private: true` by default):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
internal/founder-private/
```

Create `cns/cns_local_streams.yaml` next to `cns/cns_repo_config.yaml`:

```yaml
streams:
  - id: founder-crm
    title: Confidential CRM & Investor Pipeline
    kind: epic_stream
    category: crm
    color: "#0d9488"
    private: true
    path: internal/founder-private/CRM/EPIC_001_CRM
    description: Private investor, advisor, and pilot outreach kept outside Git.
  - id: founder-notes
    title: Private Call Notes
    kind: markdown_dir
    category: notes
    private: true
    path: internal/founder-private/notes
    description: Sensitive meeting transcripts and negotiation memos.
```

### Step 2: Initialize a Dedicated CRM Epic

Initialize your CRM epic inside the gitignored path and copy the starter index template:

```sh
# Create a dedicated CRM epic inside a gitignored directory
python3 cns/epic.py init --epic internal/founder-private/CRM/EPIC_001_CRM --id EPIC_001_CRM --title "Founder & Team CRM"
cp cns/cns_templates/CRM_INDEX.md internal/founder-private/CRM/EPIC_001_CRM/README.md
```

### Step 3: Card Leads & Escalations (CLI, Dashboard, or CoS MCP)

Create cards and log touchpoints from the terminal, launch the writable visual Dashboard, or connect a Chief of Staff agent over MCP:

```sh
# 1. Create a CRM outreach card with structured metadata
python3 cns/epic.py new CRM-10 \
  --epic internal/founder-private/CRM/EPIC_001_CRM \
  --title "Acme Ventures — Seed Follow-Up" \
  --stage CRM \
  --entity-type investor \
  --contact "Alex Rivera <alex@acme-vc.example>" \
  --org "Acme Ventures" \
  --account "founder@company.example" \
  --pipeline-stage awaiting_reply \
  --last-touch 2026-11-20 \
  --next-due 2026-11-27 \
  --tags seed enterprise \
  --related EPIC_002_APP/S1-03 \
  --external-refs "https://mail.example/thread/991" \
  --scope "Sent technical memo and demo link; follow up in 7 days if no reply."

# 2. Log a touchpoint comment without changing claim locks
python3 cns/epic.py comment CRM-10 \
  --epic internal/founder-private/CRM/EPIC_001_CRM \
  --by founder \
  --message "Replied asking for SOC-2 timeline; scheduled call for Tuesday."

# 3. Escalate a pricing or contract question to the decision maker
python3 cns/epic.py status CRM-10 blocked \
  --epic internal/founder-private/CRM/EPIC_001_CRM \
  --awaiting owner \
  --question "Approve 90-day pilot discount for Acme pilot?" \
  --note "Partner requested pilot pricing concession"
```

### Step 4: Enable the Optional `ops` Module (`--with-module ops`)

Add automated `cadence_days` advancement, `ops due` radar, and strict PII-commit guards on Git-tracked cards:

```sh
# 1. Enable the optional ops module
python3 scripts/install.py --destination /path/to/repo --upgrade --with-module ops

# 2. Record a touchpoint today and advance next_due = today + cadence_days automatically
python3 cns/epic.py ops touch CRM-10 --epic internal/founder-private/CRM/EPIC_001_CRM --note "Sent follow-up"

# 3. Chief of Staff morning radar (overdue + due within 7 days)
python3 cns/epic.py ops due --days 7 --json

# 4. Hard PII-commit guard across Git-tracked / non-gitignored CRM-* cards
python3 cns/epic.py ops pii-scan --strict
```

### Step 5: Query Due Queues & Exclude Private Streams When Sharing

Use `epic.py ledger` for focused sorting and pass `--exclude-private` whenever generating collaborator-safe Dashboards or CI checks:

```sh
# 1. Query overdue and upcoming CRM records
python3 cns/epic.py ledger --epic internal/founder-private/CRM/EPIC_001_CRM --due-before 2026-12-01

# 2. Build a collaborator-safe static Dashboard excluding private streams
python3 cns/epic.py site build --out .cns-site-shared --exclude-private

# 3. Run CI evidence freshness checks skipping local private streams
python3 cns/epic.py stale --strict --exclude-private --tracked-only
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### How Custom Streams Work in SwarmCNS

A **stream** is any named lane of epics, cards, Markdown tables, or note folders configured under `streams:` in `cns/cns_repo_config.yaml` and processed by [`framework/streams.py`](../../framework/streams.py) and [`framework/cns_config.py`](../../framework/cns_config.py). Streams let you view engineering epics, partner outreach, bug triage, and watchlists side by side in one Dashboard.

#### Supported Stream Kinds

| `kind` | What It Reads | Typical Use |
| :--- | :--- | :--- |
| `epics_dir` | Discovers all `EPIC_<EEE>_<XXX>` folders under `path` (or `paths`) up to `max_depth` (default `4`) | Core engineering, launch, or operations epics |
| `epic_stream` | One dedicated epic folder (`path` holding `_cns/EPIC.md`) shown as its own Dashboard lane | Partner/investor CRM (`EPIC_014_CRM`), Deferred Ideas (`EPIC_015_IDE`), Bug Triage (`EPIC_013_REL`), Marketing (`_MKT`), Advisory (`_TIM`) |
| `markdown_table` | Parses GFM tables in a single Markdown file (`path`), extracting status, tags, URLs, card refs, and decision IDs | Lightweight competitor, vendor, press-target, or standards watchlists |
| `markdown_dir` | Indexes `*.md` files (customizable with `glob:`) inside a directory (`path`), reading optional YAML front matter (`title`, `tags`, `status`, `owner`) | Meeting notes, partner call dossiers, SOPs, or press kits |
| `knowledge_index` | Reads a sharded `CURRENT.json` inventory generated by `knowledge.py inventory` (up to `max_nodes`, default `400`) | Large document or code cross-reference indices |

#### Stream Configuration Keys

| Key | Type & Default | Purpose |
| :--- | :--- | :--- |
| `id` | `str` (required) | Unique stream identifier and default slug |
| `title` | `str` (required) | Human-readable Dashboard column or lane title |
| `kind` | `str` (required) | One of `epics_dir`, `epic_stream`, `markdown_table`, `markdown_dir`, `knowledge_index` (plus auto-discovered `epics_list`) |
| `category` | `str` | Palette grouping in `STREAM_PALETTE` (`epics`, `ideas`, `crm`, `watchlist`, `notes`, `advisory`, `marketing`, `knowledge`, `other`) |
| `color` | `str` (optional) | Custom accent hex color (for example `"#0d9488"`) |
| `path` / `paths` | `str` / `list[str]` | Repo-relative file or folder path (`paths:` list for `epics_dir` or `epics_list`) |
| `description` | `str` (optional) | Short summary displayed in the Dashboard |
| `private` | `bool` (default `false` in repo config) | Marks confidential streams so `--exclude-private` filters them out |
| `max_depth` | `int` (default `4`) | Directory walk depth for `epics_dir` |
| `glob` | `str` (default `"*.md"`) | Filename pattern for `markdown_dir` |
| `max_nodes` | `int` (default `400`) | Node cap for `knowledge_index` |

If you omit `streams:` completely (and do not set `site.auto_discover: false`), `streams.py` automatically discovers epics (`_cns/EPIC.md`), categorizes suffix folders (`_CRM`, `_IDE`, `_WCH`, `_NOT`, `_MKT`, `_TIM`), marks `private` / `founder-private` paths as `private: true`, and indexes `notes/` or `WATCHLIST.md` when present.

### 3. Private Team Sharing (`private_team`) vs. Gitignored Local Streams (`local_private`)

SwarmCNS supports **4 repository privacy postures** (`privacy.repo_posture` in `cns/cns_repo_config.yaml`, human-pinned out-of-band via `epic.py privacy posture --set <posture>`):

- **Shared company/team private repo (`repo_posture: private_team`):** Teams operating a private company repository can collaborate on shared CRM, outreach, and ops cards using `visibility: repo_private` (alias `tracked`). `repo_private` cards stay tracked in your private Git repo for teammates and bots, while `epic.py site export-public` and `epic.py replay` strip all `repo_private` streams automatically (and `epic.py audit-public --strict` verifies zero leaks before ever making a repo public). Keep founder-only deals, personal PHI/HR, and raw credentials in `.gitignore`d `local_private` storage (`cns/cns_local_streams.yaml`).
- **Public OSS or may-publish repo (`repo_posture: public` or `private_may_publish` — fail-safe default when a Git remote exists):** `repo_private` tracked cards are blocked; keep all confidential investor notes, customer emails, or partner deal terms in **`.gitignore`d `local_private` directories** registered via `cns/cns_local_streams.yaml` (every stream there defaults to `private: true` automatically). Per `PRIV-06` Confidential-Split, private cards may point outward via `public_ref: <PUBLIC_EPIC>/<PUBLIC_CARD>` (`related: ["EPIC_012_FED/S3-02"]`), while public cards never reference private paths or IDs.

```sh
# 1. Build a collaborator-safe static Dashboard excluding private streams
python3 cns/epic.py site build --out .cns-site-shared --exclude-private

# 2. Serve a collaborator-safe live Dashboard excluding private streams
python3 cns/epic.py site serve --port 8765 --exclude-private

# 3. Run CI evidence freshness checks skipping local private streams
python3 cns/epic.py stale --strict --exclude-private --tracked-only
```

> [!WARNING]
> **Privacy boundary detail:** `exclude_private: true` filters `epic.py site`, `epic.py stale`, `cns_overview`, and `cns_search` snapshot results. Direct single-card tools (`cns_card_read`, `epic.py brief`) read the exact `--epic` path passed to them, so always combine `private: true` with `.gitignore` isolation on disk when sharing repositories.

### CRM, Outreach, and Watchlist Card Schemas

SwarmCNS ships built-in structured fields in [`framework/epic.py`](../../framework/epic.py) specifically designed for CRM, outreach, follow-up queues, and watchlists — validated strictly by `epic.py checkpoint` without custom plugins.

| Field | Used For | Example |
| :--- | :--- | :--- |
| `stage` | `CRM` (active outreach/relationships), `WCH` (watched companies/competitors/vendors), or `S1`–`S7` (active GTM/launch execution) | `CRM` |
| `entity_type` | Category of entity (`investor`, `partner`, `vendor`, `advisor`, `competitor`, `press`, `customer`, `cloud_provider`) | `cloud_provider` |
| `contact` | Primary person and email/handle | `"Hannah Park <hannah@northwind.example>"` |
| `org` | Company, fund, publication, or organization | `"Northwind Cloud"` |
| `account` | Which outbound email/calendar inbox owns the thread | `"partnerships@northwind-oss.example"` |
| `pipeline_stage` | Funnel state (`watching`, `researching`, `drafted`, `awaiting_reply`, `call_scheduled`, `evaluating`, `negotiating`, `won`, `archived`) | `negotiating` |
| `last_touch` | Date/time of last outbound or inbound touch (`YYYY-MM-DD` or `YYYY-MM-DD HH:MM`) | `"2026-11-21"` |
| `next_due` | Next scheduled follow-up (`YYYY-MM-DD` or `YYYY-MM-DD HH:MM`); items due within 7 days or overdue surface in Dashboard `overdue_ledger` | `"2026-11-28"` |
| `awaiting` & `question` | Marks a card `status: blocked` waiting on a human ruling or sign-off (surfaces in `STATE.md` and Dashboard Human Attention rail) | `awaiting: owner` |
| `priority` | Integer queue ordering (lower number = higher priority) | `10` |
| `tags` | Searchable YAML tags for filtering across pipelines | `[cloud, federation, marketplace]` |
| `related` | Cross-epic or cross-ledger links | `["EPIC_012_FED/S3-02"]` |
| `decisions` | Business, pricing, or legal rulings cited (`D-YYYYMMDD-NN`) | `[D-20261106-01]` |
| `external_refs` | External URLs, thread permalinks, or issue links | `["https://northwind-cloud.example/pilot"]` |

For operational watchlists (competitors, external APIs, AI models, standards, or press outlets without active outreach), use either `stage: WCH` cards or a single Markdown table configured as a `markdown_table` stream starting from [`framework/cns_templates/WATCHLIST.md`](../../framework/cns_templates/WATCHLIST.md).

### Three Ways to Card It: Dashboard & Chief of Staff MCP

In [`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md) and [`docs/VOCABULARY.md`](../VOCABULARY.md), **"card it"** means converting any chat note, email thread, meeting action item, or operational risk into a durable SwarmCNS record.

#### Via the Local Visual Dashboard (`--writable`)

Start the writable local Control Plane (bound strictly to `127.0.0.1` with CSRF protection):

```sh
# Launch the writable local SwarmCNS Dashboard on loopback 127.0.0.1:8765
python3 cns/epic.py site serve --port 8765 --writable
```

Non-coders can operate the entire workflow directly from the browser:

- **`+ Quick Add` (or `⌘K` / `Ctrl+K`):** Create a `New Bug Report (BUG-NN)`, `New Deferred Idea Card`, `New Epic Work Card`, `Queue Owner Inbox Directive`, or **`Add Watchlist Row`** (shown whenever a `markdown_table` stream is configured).
- **Kanban & Card Drawer:** Drag unclaimed `todo` cards to reorder `priority:`, click **Hold** (`hold: true`), post persistent `## Comments`, queue a **Follow-On Task** (`depends_on`), or answer `Awaiting Owner` prompts directly.
- **Dashboard Assistant Chat (`SwarmCNS Chat`):** Ask in plain English (*"Which partner follow-ups are overdue?"*, *"Summarize blocked CRM items"*) using `$0` offline local mode or your configured BYO-LLM; every proposed write requires clicking **`[Approve & Apply]`**.

#### Via a Chief of Staff Agent Over Native MCP (`cns mcp serve`)

SwarmCNS includes a zero-dependency `stdio` MCP server (`framework/cns_mcp.py`) compatible with **OpenClaw** (24/7 via Telegram, WhatsApp, Slack, or Discord), **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **OpenAI Codex**, **Grok Build (Cursor)**, **VS Code**, **Windsurf**, and custom frameworks. Generate your user-level client config once (never commit repo `.mcp.json` files):

```sh
# Generate least-privilege Chief of Staff MCP configs for Claude Desktop or OpenClaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client claude
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
```

With `--profile cos`, your Chief of Staff agent gets structured tools across your repositories:

- **Search & inspect:** Query cards, decisions, Owner Inbox, and board history (`cns_search` with `scope` and optional `exclude_private: true`), or read full cards and queues (`cns_card_read`, `cns_overview`, `cns_ready`).
- **Capture & coordinate:** Create cards or comments (`cns_new_card`, `cns_bug`, `cns_comment`), add Owner Inbox directives (`cns_inbox_add`), post cross-session board updates (`cns_board_post`), and run checkpoints (`cns_checkpoint`).
- **Executive briefings:** Invoke built-in CoS prompts (`cos_daily_briefing`, `cos_triage_queue`).

> [!NOTE]
> **MCP schema note:** `cns_new_card` supports `tags`, `related`, `decisions`, `priority`, and `scope` across all standard and ledger stages, but does not currently expose dedicated `--contact`, `--org`, `--pipeline-stage`, or `--next-due` JSON parameters. Include those fields in `scope` and `tags` when carding via CoS MCP, or update them via `epic.py new` / `epic.py ops touch`.

### Querying Follow-Up Queues, `ops` Module & Automations

Use `epic.py ledger` to pull a due-date-sorted queue of standing ledger cards (`CRM`, `WCH`, `IDE`, `NOT`, `PAP`) that highlights overdue follow-ups and open questions:

```sh
# 1. Full active CRM/watchlist queue sorted by next_due
python3 cns/epic.py ledger --epic examples/showcase-demo/specs/crm/EPIC_014_CRM

# 2. Only items due on or before a target date
python3 cns/epic.py ledger --epic path/to/EPIC_CRM --due-before 2026-12-01

# 3. Filter by pipeline stage, entity type, tag, or awaiting ruling
python3 cns/epic.py ledger --epic path/to/EPIC_CRM --pipeline-stage negotiating
python3 cns/epic.py ledger --epic path/to/EPIC_CRM --entity-type investor
python3 cns/epic.py ledger --epic path/to/EPIC_CRM --tag marketplace
python3 cns/epic.py ledger --epic path/to/EPIC_CRM --awaiting-only

# 4. Filter by cross-epic link or include closed/dropped records
python3 cns/epic.py ledger --epic path/to/EPIC_CRM --related EPIC_012_FED
python3 cns/epic.py ledger --epic path/to/EPIC_CRM --stage WCH --include-closed
```

- **Priority ordering:** Set `--priority <INT>` on `epic.py new` (lower integer = higher priority), pass `--insert-position top|bottom`, or drag unclaimed `todo` cards in the Dashboard Kanban view.
- **Pause without deleting:** Set `hold: true` from the Dashboard (or drop an Owner Inbox entry via `epic.py inbox add`) when an outreach track or ops task should wait.
- **Automated follow-up cadences & PII-commit guard (`modules/ops/`):** Enabling `modules: [ops]` adds typed `cadence_days: int` and `pii_redacted: bool` schema fields, `epic.py ops due | touch | pii-scan`, and MCP tool `cns_ops_due`. Any Git-tracked or non-gitignored `CRM-*` card containing unredacted emails, phone numbers, SSNs, postal addresses, or secret tokens fails `epic.py validate` unless moved to a `.gitignore`d private stream or scrubbed with `pii_redacted: true`.
- **Recurring follow-up timers (`_cns/AUTOMATIONS.md`):** If you run a scheduled morning CRM/inbox briefing via an AI agent cron or timer, record the timer name, source session ID, cursor, and exact prompt in `_cns/AUTOMATIONS.md` (template: [`framework/cns_templates/AUTOMATIONS.md`](../../framework/cns_templates/AUTOMATIONS.md)) so handoffs never lose or duplicate scheduled nudges.

### Decision Ledgers for Business and Ops Commitments

Verbal agreements in Slack, Zoom, or email are the easiest commitments to forget — and the hardest to audit later. Record every binding business, pricing, partnership, vendor, legal, or operational policy choice in `_cns/DECISIONS.md`:

```markdown
## D-20261106-01 — Standardize Design-Partner Pilot Terms

- **Date/Time (ET):** 2026-11-06 11:15
- **By:** Project Owner
- **Decision:** Limit design-partner marketplace pilots to 90 days with mutual non-exclusive opt-in and standard telemetry schema v2.
- **Rationale:** Keeps engineering support bounded while gathering production feedback ahead of GA.
- **Supersedes:** none
- **Source:** Partner council review
```

1. **Append-only enforcement:** `epic.py validate --strict` diffs `_cns/DECISIONS.md` against `git HEAD` and fails if any existing decision block was edited or deleted. To revise a term later, append a new `D-YYYYMMDD-NN` entry with `Supersedes: D-20261106-01`.
2. **Bi-directional traceability:** Cite the decision ID in every dependent card (`decisions: [D-20261106-01]`). The Dashboard **Audit & Rules** and **Graphs → Knowledge Graph** tabs display `cited_by` links from every partner, legal, and engineering card back to the exact ruling (and with `modules: [ops]`, **Modules ▾ → Ops** shows due items and PII scan health).

### Showcase Demo Walkthrough & Copy-Paste Templates

SwarmCNS includes a working synthetic multi-stream demo in [`examples/showcase-demo/`](../../examples/showcase-demo/README.md) with 16 epics, 152 cards, 38 decisions, and 4 configured streams. Launch it locally to inspect a live CRM and Ops setup:

```sh
# Serve the synthetic 16-epic Demo Project on loopback 127.0.0.1:8766
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

Look at [`examples/showcase-demo/eos/cns_repo_config.yaml`](../../examples/showcase-demo/eos/cns_repo_config.yaml) to see how four distinct streams are wired together:

```yaml
site:
  title: Demo Project
  auto_discover: false
streams:
  - id: epics
    title: Active & Completed Epics
    kind: epics_dir
    category: epics
    color: "#2563eb"
    path: specs/epics
    description: Core architecture, scheduler, storage, SDKs, federation, and observability v2 epics.
  - id: bugs
    title: Reliability & Bug Triage
    kind: epic_stream
    category: watchlist
    color: "#dc2626"
    path: specs/reliability/EPIC_013_REL
    description: First-class P0–P2 bug triage, chaos resilience runs, and post-incident hardening.
  - id: crm
    title: Partner & Ecosystem CRM
    kind: epic_stream
    category: crm
    color: "#0d9488"
    path: specs/crm/EPIC_014_CRM
    description: Fictional cloud, telemetry, and design-partner outreach ledger with follow-up dates.
  - id: ideas
    title: Deferred Ideas Backlog
    kind: epic_stream
    category: ideas
    color: "#9333ea"
    path: specs/deferred/EPIC_015_IDE
    description: Tagged post-milestone proposals, research spikes, and promoted-idea pointers.
```

#### Copy-Paste CRM Card Template

Based directly on [`examples/showcase-demo/specs/crm/EPIC_014_CRM/_eos/work/CRM-01.md`](../../examples/showcase-demo/specs/crm/EPIC_014_CRM/_eos/work/CRM-01.md):

```markdown
---
id: CRM-01
title: "Northwind Cloud — Multi-Region Marketplace Listing"
stage: CRM
lane: ecosystem
gate: G-CRM-1
status: todo
owner: partnerships-lead
depends_on: []
decisions: [D-20261106-01]
spec: ["014_001_CRM_PARTNER_PROGRAM"]
evidence: []
tags: [cloud, federation, marketplace]
related: ["EPIC_012_FED/S3-02"]
entity_type: cloud_provider
contact: "Hannah Park <hannah@northwind.example>"
org: "Northwind Cloud"
account: "partnerships@company.example"
pipeline_stage: negotiating
last_touch: "2026-11-21"
next_due: "2026-11-28"
external_refs: ["https://northwind-cloud.example/pilot"]
created: "2026-11-03"
updated: "2026-11-21"
---

# CRM-01 — Northwind Cloud — Multi-Region Marketplace Listing

## Scope

Coordinate marketplace listing and telemetry sign-off with Northwind Cloud (`negotiating`).

## Acceptance

Complete technical sign-off, document integration notes, and update next follow-up date.

## Key facts

Org: Northwind Cloud; last touch: 2026-11-21; next due: 2026-11-28.

## History

- 2026-11-03 09:00 ET — opened partner record.
- 2026-11-21 14:00 ET — synced on integration milestones (negotiating).

## Remaining

Follow up with Northwind Cloud by 2026-11-28.
```

#### Copy-Paste Watchlist Table Template

Based on [`framework/cns_templates/WATCHLIST.md`](../../framework/cns_templates/WATCHLIST.md):

```markdown
# External Standards, Vendors & Ecosystem Watchlist

| Item | Category | URL / Repo | Status / Verdict | What We Own Natively | What to Watch For | Trigger to Re-Evaluate | Linked Card / Spec |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Example Tool** | Infrastructure | https://example.org/ | **Watch** | Native module X | Streaming batch API | Volume > 10k req/s | `IDE-04` |
```

### Honest Operational Boundaries

- **SwarmCNS is a record and coordination system, not an outbound mailer:** SwarmCNS never sends emails, syncs IMAP/Gmail directly, or schedules external calendar invites on its own. Pair it with your email/calendar client or a Chief of Staff agent (with explicit human approval before any outbound message).
- **Git-tracked means collaborator-visible:** Any file committed to Git is visible to everyone with repository read access. On `public` or `private_may_publish` repos, always place confidential CRM, compensation, investor, or press-embargo files in a **`.gitignore`d `local_private` directory** registered via `cns/cns_local_streams.yaml`; on `private_team` repos, use `visibility: repo_private` only for team-shared CRM/ops while keeping founder-only/HR/PHI records in `local_private`, pass `--exclude-private` when building shared Dashboard artifacts, and run `epic.py audit-public --strict` before ever flipping a private repo public.
- **Single-epic CLI ledger queries:** `epic.py ledger` queries one `--epic` at a time for focused sorting; use the Dashboard or `cns_search` to inspect across all streams simultaneously.
- **Card limits per epic:** `epic.py validate` warns if a single epic exceeds `500` cards (`SIZE_WARN_CARDS`) or `400` decisions (`SIZE_WARN_DECISIONS`) — split large multi-year CRMs by year or pipeline (such as `EPIC_001_CRM`, `EPIC_002_CRM`) rather than deleting closed records.
- **Git + POSIX required:** Append-only decision verification requires Git; atomic `flock` locking requires macOS or Linux on a local POSIX filesystem.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md)** — DevOps, cloud infrastructure health, and incident response (distinct from business CRM & outreach).
- **[Optional Modules Overview](../../modules/README.md)** · **[Ops Module Rules](../../modules/ops/OPS_RULES.md)**
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Connecting OpenClaw, Claude Desktop, or Antigravity as a 24/7 Chief of Staff over MCP.
- **[Knowledge Base & Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Running non-code wikis, watchlists, and deferred idea vaults.
- **[Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md)** — Touring the 16-epic Demo Project.
- **[CRM Index Template](../../framework/cns_templates/CRM_INDEX.md)** · **[User Guide](../USER_GUIDE.md)** · **[Vocabulary](../VOCABULARY.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
