# SwarmCNS™ External Bots & Automated Streams Handbook

Turn SwarmCNS™ into a personal or team automation hub where external AI assistants and bots—such as Grok, Dot, Duet, OpenClaw, Slack/Discord bots, or custom scripts—watch social feeds, bookmarks, email, and the web, route items into specialized streams, and close their own resolved items without ever gaining access to your executable code or private files.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Automation Recipes](#2-real-world-automation-recipes)
3. [3. Concrete Worked Example: Social Watcher + Personal Bookmark Repo](#3-concrete-worked-example-social-watcher--personal-bookmark-repo)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Tool & Security Reference for Bot Builders](#5-full-tool--security-reference-for-bot-builders)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

SwarmCNS™ is not just for coding—it is a **central nervous system for both coding and non-coding work**. Its Git-native streams, cards, declarative routing (`cns_routing.yaml`), and least-privilege MCP profiles let external bots hooked into X/Twitter, email, Slack, Discord, calendars, CRMs, RSS feeds, and web monitors read and write structured Markdown cards in one central place.

Because external bots, your local coding agents, and you all operate on the same Git-backed streams (public or `.gitignored` private), SwarmCNS becomes the shared hub where everything comes together: community management, sales and outreach inbounds, customer support, industry and competitor tracking, idea capture, and personal bookmark or research repositories.

### What Problem It Solves

Most external bots are either isolated silos (bookmarks stuck in one chat app, replies forgotten in another) or overly risky to connect directly to a code repository. SwarmCNS gives you a clean middle ground:

- **One durable Git-native home:** Social mentions, bookmarks, email threads, feature requests, bug reports, and sales inquiries all land as searchable, versioned cards in specialized streams.
- **Least-privilege bot tokens:** Connect untrusted or semi-trusted external bots via `inbox_only` MCP so each bot can drop cards (`cns_intake_add`) and mark **its own** cards replied/resolved (`cns_intake_resolve`) without reading your repo or touching anyone else's cards.
- **Zero prompt-injection execution risk:** External bot drops stay strictly fenced (`untrusted_external`), quarantined (`auto_dispatch: false`), and blocked from executable coding epics until a human promotes them.

### Who It Is For

- **Founders and solo builders** connecting social or personal AI assistants (Grok, Dot, Duet, OpenClaw, custom bots) to capture X/Twitter replies, bookmarks, bugs, feature requests, and sales leads.
- **Knowledge workers** building a personal Git repo for bookmarks, research notes, reading lists, and daily captures routed automatically into topic streams.
- **Community, support, and ops teams** wiring email, social, and webhook watchers into dedicated streams (`support`, `customer_inquiries`, `ideas`, `notes`, `crm`) with optional automated follow-up.

### Key Mental Model & Core Terms

Think of SwarmCNS as a **programmable mailroom with one-way airlocks**:

- **Streams (`cns_routing.yaml`):** Named lanes for different kinds of work or knowledge (`inbox`, `support`, `customer_inquiries`, `ideas`, `notes`, `bookmarks`, or custom streams).
- **Per-Bot `inbox_only` Tokens (`2` tools):** Each bot gets its own labeled bearer token (`cns mcp serve --transport http --profile inbox_only`). It can drop cards (`cns_intake_add`) and close **only its own** cards (`cns_intake_resolve`) with a note and reply link.
- **Read-Only Watchers (`owner_readonly` / `readonly`):** Separate read-only tokens or `$0` local watchers (`cns board watch --watch-inbox`, `cns notify` webhooks) let trusted assistants watch incoming cards and react to them safely.
- **Human Promotion Airlock:** External items can be routed directly into non-code streams (`notes`, `ideas`, `support`, `customer_inquiries`), but **never** into executable coding epics without explicit human promotion (`cns intake triage --action promote`).

### Step 6: Optional Non-Engineering Vertical Blueprints & Local-Only Strategy Digest

If you are running a solo founder workspace, research desk, agency, support/triage desk, or growth/editorial workflow, you can bootstrap dedicated streams and personas in one opt-in command without adding clutter to coding-only repos:

1. **Apply one of the 5 vertical starter blueprints (`24` blueprints total = `19` engineering + `5` vertical):**
   - `solo-founder` (`roadmap`, `inbox-triage`, `launch-ops`, `decisions`)
   - `research-desk` (`literature`, `evidence`, `critique`, `synthesis`)
   - `agency-multi-client` (`client-intake` strictly `visibility: local_private`, `deliverables`, `approvals`)
   - `operations-triage` (`sop-library`, `triage-queue`, `escalations`, `sla-audit`)
   - `growth-and-content` (`editorial-calendar`, `campaigns`, `community`, `review`)

```bash
cns blueprint list --category vertical
```

```bash
cns blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
```

2. **Generate a strictly local-only `$0` Strategy Digest (`cns digest --strategy`):** Pulls a bounded-token executive rollup (`--days`, `--max-lines`, `--max-tokens`) and writes `0o600` `.cns-local/STRATEGY_BRIEF.md` when `--write` is passed. On `public` and `private_may_publish` repositories, `cns_digest.py` mechanically refuses any tracked `--out` target per `PRIV-06` (read-only over MCP via `cns_strategy_digest`).

```bash
cns digest --strategy --days 7 --max-lines 120 --max-tokens 1500
```

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Automation Recipes

| Use Case | What Your Bot Watches | Target Stream(s) | Recommended Tools & MCP Profile |
| :--- | :--- | :--- | :--- |
| **Social Mention & Community Triage** | X/Twitter posts, replies, mentions, Reddit/Discord threads | `support`, `ideas`, `inbox` | `inbox_only` HTTP MCP (`cns_intake_add` -> reply on X -> `cns_intake_resolve` with `reply_url`) |
| **Sales, Outreach & Inbound CRM** | Social DMs, inbound emails, contact forms, partner leads, LinkedIn | `customer_inquiries`, `crm` | `inbox_only` MCP with `route: "inquiries"` or multi-address `inquiries@` Cloudflare Email Worker |
| **Customer Support Operations** | Support emails, bug reports, setup questions, status inquiries | `support`, `inbox` | Multi-address `support@` routing + `$0` Recall draft replies + `cns_intake_resolve` |
| **Industry, Competitor & News Tracking** | ArXiv papers, competitor launches, RSS/news alerts, social trends | `industry`, `competitors`, `research` | Scheduled external bots dropping tagged cards via `cns_intake_add` (`classify: true`) into private intel streams |
| **X Bookmarks to Personal Notes Repo** | Bookmarks, saved threads, articles, papers, podcasts | `notes`, `reading`, `research`, `ideas` | Dedicated personal repo (`cns init`) + `cns_routing.yaml` + `inbox_only` MCP (`classify: true` or explicit `route`) |
| **Non-Engineering Vertical Loops** | Solo founder ops, research desk, client agency, support triage, or growth/editorial workflows | Vertical `custom: true` `stream_presets` (`roadmap`, `literature`, `client-intake`, `triage-queue`, `campaigns`) | `cns blueprint apply <vertical> --apply-streams --enable-personas` + `cns digest --strategy` |
| **Email-Watching Personal Assistant** | Important emails, receipts, follow-ups, intros (via Gmail or assistant) | `inbox`, `notes`, `customer_inquiries` | `cns intake sync-email`, Cloudflare Email Worker (`cns intake render-worker`), or bot `cns_intake_add` |
| **Closed-Loop Card Watcher & Cross-Agent Hub** | Incoming cards arriving in `inbox`, `support`, or `ideas` streams | External bots act on cards while coding agents build promoted specs | `owner_readonly` / `core` MCP + `cns board watch --watch-inbox` (exit `13` at `$0`) or `cns notify` webhooks |

### Step 6: Optional Non-Engineering Vertical Blueprints & Local-Only Strategy Digest

If you are running a solo founder workspace, research desk, agency, support/triage desk, or growth/editorial workflow, you can bootstrap dedicated streams and personas in one opt-in command without adding clutter to coding-only repos:

1. **Apply one of the 5 vertical starter blueprints (`24` blueprints total = `19` engineering + `5` vertical):**
   - `solo-founder` (`roadmap`, `inbox-triage`, `launch-ops`, `decisions`)
   - `research-desk` (`literature`, `evidence`, `critique`, `synthesis`)
   - `agency-multi-client` (`client-intake` strictly `visibility: local_private`, `deliverables`, `approvals`)
   - `operations-triage` (`sop-library`, `triage-queue`, `escalations`, `sla-audit`)
   - `growth-and-content` (`editorial-calendar`, `campaigns`, `community`, `review`)

```bash
cns blueprint list --category vertical
```

```bash
cns blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
```

2. **Generate a strictly local-only `$0` Strategy Digest (`cns digest --strategy`):** Pulls a bounded-token executive rollup (`--days`, `--max-lines`, `--max-tokens`) and writes `0o600` `.cns-local/STRATEGY_BRIEF.md` when `--write` is passed. On `public` and `private_may_publish` repositories, `cns_digest.py` mechanically refuses any tracked `--out` target per `PRIV-06` (read-only over MCP via `cns_strategy_digest`).

```bash
cns digest --strategy --days 7 --max-lines 120 --max-tokens 1500
```

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete Worked Example: Social Watcher + Personal Bookmark Repo

### Scenario A: Social Bot Watching X Mentions & Closing Replied Items

1. A user on X asks a setup question or reports a bug mentioning your project.
2. Your social bot (connected with its own `inbox_only` bearer token labeled `social-bot`) calls `cns_intake_add`:
   - `title`: `"X mention: how to configure core MCP profile"`
   - `route`: `"support"` (or `classify: true` so SwarmCNS's `$0` Reflex rules route bugs/support vs. feature ideas vs. sales inquiries automatically)
   - `source_ref`: `"https://x.com/user/status/1234567890"`
3. SwarmCNS creates a quarantined private card `INB-20261213-001` in `.cns-local/streams/support/` stamped with the bot's cryptographic `created_by_identity`.
4. After the bot posts a helpful reply on X, it calls `cns_intake_resolve`:
   - `card_id`: `"INB-20261213-001"`
   - `note`: `"Replied on X with Quickstart MCP profile docs"`
   - `reply_url`: `"https://x.com/yourhandle/status/1234567899"`
   - `resolution`: `"replied"`
5. SwarmCNS verifies that the same authenticated token created `INB-20261213-001`, marks it `status: done`, records the reply link and history line, and leaves all other bots' and humans' cards untouched.

### Scenario B: Personal Bookmarks & Notes Repository

You do not need a software project to use SwarmCNS. Initialize a private personal repository (`~/my-notes`) strictly for bookmarks, reading notes, research ideas, and follow-ups:

1. Create `cns/cns_routing.yaml` with non-code streams (`notes`, `ideas`, `research`, `reading`) and `$0` Reflex rules matching keywords or tags (for example, `arxiv` -> `research`, `idea` -> `ideas`, default -> `notes`).
2. Connect your bookmarking bot (or browser/assistant flow) with an `inbox_only` token labeled `bookmark-bot`.
3. Whenever you bookmark a post on X or save a link, the bot sends `cns_intake_add` with `classify: true` (or `route: "notes"`), optional tags, and `source_ref` pointing to the post URL.
4. Browse, search (`cns recall` / `cns find`), and review everything cleanly in the local SwarmCNS Dashboard—100% local Markdown files you own forever.

### Step 6: Optional Non-Engineering Vertical Blueprints & Local-Only Strategy Digest

If you are running a solo founder workspace, research desk, agency, support/triage desk, or growth/editorial workflow, you can bootstrap dedicated streams and personas in one opt-in command without adding clutter to coding-only repos:

1. **Apply one of the 5 vertical starter blueprints (`24` blueprints total = `19` engineering + `5` vertical):**
   - `solo-founder` (`roadmap`, `inbox-triage`, `launch-ops`, `decisions`)
   - `research-desk` (`literature`, `evidence`, `critique`, `synthesis`)
   - `agency-multi-client` (`client-intake` strictly `visibility: local_private`, `deliverables`, `approvals`)
   - `operations-triage` (`sop-library`, `triage-queue`, `escalations`, `sla-audit`)
   - `growth-and-content` (`editorial-calendar`, `campaigns`, `community`, `review`)

```bash
cns blueprint list --category vertical
```

```bash
cns blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
```

2. **Generate a strictly local-only `$0` Strategy Digest (`cns digest --strategy`):** Pulls a bounded-token executive rollup (`--days`, `--max-lines`, `--max-tokens`) and writes `0o600` `.cns-local/STRATEGY_BRIEF.md` when `--write` is passed. On `public` and `private_may_publish` repositories, `cns_digest.py` mechanically refuses any tracked `--out` target per `PRIV-06` (read-only over MCP via `cns_strategy_digest`).

```bash
cns digest --strategy --days 7 --max-lines 120 --max-tokens 1500
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Initialize a Repo (Existing Project or Personal Notes Repo)

For an existing project, SwarmCNS is already installed. To spin up a dedicated personal repo for bookmarks and notes:

```bash
mkdir -p ~/personal-notes
cd ~/personal-notes
git init
cns init --repo .
```

### Step 2: Declare Target Streams & `$0` Routing Rules

Create `cns/cns_routing.yaml` (or gitignored `.cns-local/cns_routing.yaml` for private routes) to map bot routes, email addresses, and `$0` Reflex classification rules to non-code streams:

```yaml
routes:
  - id: support
    addresses: ["support@example.com"]
    mcp_routes: ["support", "social-support"]
    target_stream: support
    tags: ["support"]

  - id: inquiries
    addresses: ["inquiries@example.com"]
    mcp_routes: ["inquiries", "sales", "crm"]
    target_stream: customer_inquiries
    tags: ["sales"]

  - id: ideas
    addresses: ["ideas@example.com"]
    mcp_routes: ["ideas", "feature-request"]
    target_stream: ideas
    tags: ["feature-idea"]

  - id: notes
    addresses: ["notes@example.com"]
    mcp_routes: ["notes", "bookmarks"]
    target_stream: notes
    tags: ["bookmark"]

classifier:
  mode: reflex
  confidence_threshold: 0.70
  allow_llm_router: false
  reflex_rules:
    - id: r-sales
      target_stream: customer_inquiries
      confidence: 0.85
      keywords: ["pricing", "enterprise", "quote", "license"]
    - id: r-ideas
      target_stream: ideas
      confidence: 0.80
      keywords: ["feature request", "roadmap", "would love"]
```

Dry-run and verify your routes at `$0` before connecting any bot:

```bash
cns intake routes --repo .
```

```bash
cns intake routes --repo . --test-route bookmarks
```

```bash
cns intake routes --repo . --test-title "Enterprise pricing quote" --test-body "Need 50 seats"
```

### Step 3: Issue a Dedicated Least-Privilege Token Per Bot

Give each external bot its own labeled `inbox_only` bearer token so creator ownership stays isolated between bots:

```bash
cns mcp serve --repo . --transport http --profile inbox_only --host 127.0.0.1 --port 8768
```

Need to inspect or rotate tokens? Manage `0o600` SHA-256 tokens cleanly without exposing other profiles:

```bash
cns mcp config --repo . --profile inbox_only --client generic
```

*(If your bot runs remotely in the cloud, expose the loopback HTTP server exclusively through a zero-open-port authenticated tunnel such as Cloudflare Tunnel or Tailscale—never bind `--host 0.0.0.0`.)*

### Step 4: Drop and Close Items from Your Bot (or Local CLI)

From any connected `inbox_only` MCP bot, drop an item with `cns_intake_add`:

```json
{
  "name": "cns_intake_add",
  "arguments": {
    "title": "Bookmark: Formal verification patterns for multi-agent locks",
    "body": "Key insight: model lock order in TLA+ before writing code.",
    "route": "bookmarks",
    "source_ref": "https://x.com/example/status/1234567890",
    "tags": ["x-bookmark", "formal-methods"]
  }
}
```

Once the bot replies or completes its follow-up, close its own item with `cns_intake_resolve`:

```json
{
  "name": "cns_intake_resolve",
  "arguments": {
    "card_id": "INB-20261213-001",
    "note": "Replied on X with Quickstart link",
    "reply_url": "https://x.com/yourhandle/status/1234567899",
    "resolution": "replied"
  }
}
```

You (or an approved local automation rule on your Mac) can also resolve any intake item directly from the terminal:

```bash
cns intake resolve INB-20261213-001 --note "Replied on X" --reply-url "https://x.com/yourhandle/status/1234567899"
```

### Step 5: Watch Incoming Cards & Trigger Automated Follow-Ups (`$0`)

Want a separate watcher or assistant to react whenever new cards arrive without burning polling tokens?

1. **Zero-token terminal watcher (exits `13` on new intake drops):**

```bash
cns board watch --agent intake-watcher --watch-inbox --repo .
```

2. **Read-only inspection MCP for a trusted assistant (can read streams/cards, cannot mutate):**

```bash
cns mcp serve --repo . --transport http --profile owner_readonly --host 127.0.0.1 --port 8769
```

3. **Signed outbound webhooks for external pipelines (Slack, n8n, Zapier, custom bots):**

```bash
cns notify status --repo .
```

4. **Multi-address email ingestion (Cloudflare Email Worker):**

```bash
cns intake render-worker --repo . --out-dir ./cf-email-worker
```

### Step 6: Optional Non-Engineering Vertical Blueprints & Local-Only Strategy Digest

If you are running a solo founder workspace, research desk, agency, support/triage desk, or growth/editorial workflow, you can bootstrap dedicated streams and personas in one opt-in command without adding clutter to coding-only repos:

1. **Apply one of the 5 vertical starter blueprints (`24` blueprints total = `19` engineering + `5` vertical):**
   - `solo-founder` (`roadmap`, `inbox-triage`, `launch-ops`, `decisions`)
   - `research-desk` (`literature`, `evidence`, `critique`, `synthesis`)
   - `agency-multi-client` (`client-intake` strictly `visibility: local_private`, `deliverables`, `approvals`)
   - `operations-triage` (`sop-library`, `triage-queue`, `escalations`, `sla-audit`)
   - `growth-and-content` (`editorial-calendar`, `campaigns`, `community`, `review`)

```bash
cns blueprint list --category vertical
```

```bash
cns blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
```

2. **Generate a strictly local-only `$0` Strategy Digest (`cns digest --strategy`):** Pulls a bounded-token executive rollup (`--days`, `--max-lines`, `--max-tokens`) and writes `0o600` `.cns-local/STRATEGY_BRIEF.md` when `--write` is passed. On `public` and `private_may_publish` repositories, `cns_digest.py` mechanically refuses any tracked `--out` target per `PRIV-06` (read-only over MCP via `cns_strategy_digest`).

```bash
cns digest --strategy --days 7 --max-lines 120 --max-tokens 1500
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Tool & Security Reference for Bot Builders

### Tool Matrix Available to External Bots

| Tool / Command | MCP Profile(s) | What It Does | Hard Security Boundary |
| :--- | :--- | :--- | :--- |
| **`cns_intake_add`** | `inbox_only`, `core`, `cos`, `full` | Drops a sanitized, fenced `INB-*` card into `#1 Inbox` or a configured non-code stream | `auto_dispatch: false`, `quarantine: true`, `0o600` private storage; `IntakeRoutingGateMatrix.lean` (`96` states) blocks coding epics |
| **`cns_intake_resolve`** | `inbox_only`, `core`, `cos`, `full` | Marks a quarantined `INB-*` card `status: done` with `resolution` (`replied`/`resolved`/`duplicate`/`wontfix`), `note`, and optional `http(s)` `reply_url` | Under `inbox_only`, strictly fail-closed to cards matching the caller's cryptographic `created_by_identity` (or matching non-generic token label on pre-v2.1.0 MCP cards); rejects `javascript:`/`file:`/`data:` URLs; never touches `specs/` cards; zero deletions |
| **`cns intake resolve`** | Local CLI | Marks any quarantined `INB-*` card replied/resolved from your terminal or approved local automation rule | Same quarantine preservation, URL validation, and zero-deletion invariants |
| **`cns intake routes`** | Local CLI | Lists configured routes and dry-run simulates addresses, routes, or `$0` Reflex rules | Pure offline read/simulation (`$0`) |
| **`cns intake render-worker`** | Local CLI | Generates `worker.js` + `wrangler.toml` for multi-address Cloudflare Email Routing | Strips executable targets to `inbox`, enforces `32 KiB` body cap and HMAC-SHA256 signing |
| **`cns_overview` / `cns_search` / `cns_card_read` / `cns_strategy_digest`** | `readonly`, `owner_readonly`, `core`, `cos`, `full` | Lets trusted read-only watchers inspect incoming cards, streams, and bounded local strategy briefs | `readonly` redacts private streams; `owner_readonly` requires owner-authorized token; zero mutations |
| **`cns board watch --watch-inbox`** | Local CLI | Sleeps at `$0` LLM cost and wakes (`exit 13`) on new intake drops | Metadata-only `<untrusted_intake_notice>` payloads |

### Non-Bypassable Safety Guarantees

- **Per-token isolation:** Give every bot its own token label (for example `social-bot`, `bookmark-bot`, `email-bot`). Under `inbox_only`, Bot B can never close, overwrite, or read Bot A's items—even if Bot B passes `actor: "social-bot"`.
- **Generic labels fail closed on legacy cards:** Pre-v2.1.0 cards without `created_by_identity` can only be closed under `inbox_only` by a non-generic matching token label (generic labels like `default` or `mcp-http` are denied).
- **Zero executable promotion:** Neither `cns_intake_add` nor `cns_intake_resolve` can promote an untrusted drop into an active engineering epic. Promotion to code always requires explicit human review via Dashboard Triage or `cns intake triage --action promote --confirm`.

### Step 6: Optional Non-Engineering Vertical Blueprints & Local-Only Strategy Digest

If you are running a solo founder workspace, research desk, agency, support/triage desk, or growth/editorial workflow, you can bootstrap dedicated streams and personas in one opt-in command without adding clutter to coding-only repos:

1. **Apply one of the 5 vertical starter blueprints (`24` blueprints total = `19` engineering + `5` vertical):**
   - `solo-founder` (`roadmap`, `inbox-triage`, `launch-ops`, `decisions`)
   - `research-desk` (`literature`, `evidence`, `critique`, `synthesis`)
   - `agency-multi-client` (`client-intake` strictly `visibility: local_private`, `deliverables`, `approvals`)
   - `operations-triage` (`sop-library`, `triage-queue`, `escalations`, `sla-audit`)
   - `growth-and-content` (`editorial-calendar`, `campaigns`, `community`, `review`)

```bash
cns blueprint list --category vertical
```

```bash
cns blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
```

2. **Generate a strictly local-only `$0` Strategy Digest (`cns digest --strategy`):** Pulls a bounded-token executive rollup (`--days`, `--max-lines`, `--max-tokens`) and writes `0o600` `.cns-local/STRATEGY_BRIEF.md` when `--write` is passed. On `public` and `private_may_publish` repositories, `cns_digest.py` mechanically refuses any tracked `--out` target per `PRIV-06` (read-only over MCP via `cns_strategy_digest`).

```bash
cns digest --strategy --days 7 --max-lines 120 --max-tokens 1500
```

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Inbox Triage, Push-on-Intake & Dual Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)
- [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)
- [Community & Support Control Plane Handbook](COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md)
- [Webhooks & Automation Bridges Handbook](WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md)
- [Knowledge Base & Non-Code Collaboration Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)
- [Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)
