# SwarmCNS™ Inbox Triage, Push-on-Intake & Dual Email Bridge Handbook

Accept external ideas, bug reports, Slack/bot drops, and authenticated emails safely into SwarmCNS's quarantined **#1 Inbox** stream without exposing coding agents to prompt injection or polluting `OWNER_INBOX.md`. This handbook is written for both human operators triaging incoming work and automation builders wiring Gmail, Cloudflare Email Routing, or blind write-only MCP bots.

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

The **SwarmCNS Inbox & Dual Email Bridge** provides a strictly quarantined entry funnel—**Stream #1 `Inbox`** (labeled **Attention** in the Dashboard topbar)—for external messages arriving from email, webhooks, Slack/Discord bots, or Google Workspace assistants.

Every external drop lands as a quarantined `INB-*` card in private, gitignored storage and never enters active coding queues until a human explicitly reviews and promotes or routes it.

### What Problem It Solves

External messages are untrusted input until a human inspects them. Feeding raw emails or bot submissions straight into an engineering epic—or into `OWNER_INBOX.md`—creates two severe risks:

- **Prompt injection into coding workers:** Malicious or malformed HTML emails, tracking links, or crafted titles could trick an autonomous coding agent into executing unintended commands.
- **Priority-queue claim Denial-of-Service:** Mixing untrusted external drops with high-trust human directives in `OWNER_INBOX.md` would allow noisy bots to trigger `QueuePrecedenceError` and stall active engineering work.

SwarmCNS prevents both failure modes through **quarantine-first intake**, strict sender and cryptographic authentication, HTML/beacon sanitization, and blind write-only MCP access for external bots.

### Who It Is For

- **Human operators and founders** forwarding bugs, research ideas, or requests by email and triaging them cleanly each morning in the Dashboard.
- **Automation builders** connecting Gmail, Cloudflare Email Routing Workers, or Google Workspace Gemini flows with zero open local ports.
- **Security-conscious teams** wiring Slack/Discord intake bots through a blind write-only MCP profile that cannot read private state or mutate active work cards.

### Key Mental Model & Core Terms

Think of Stream #1 `Inbox` as a **locked mailroom airlock** outside your engineering workspace:

- **Quarantine-First Intake (`INB-*`):** Every external item is fenced inside `<untrusted_external>`, marked `hold: true` and `auto_dispatch: false`, and blocked from coding workers by a formally verified gate.
- **Dual Email Address Format:** Dedicated `+cns-inbox` and `+cns-inbox-<repo>` aliases keep personal/research mailboxes isolated from organization/work repositories.
- **Transport A vs. Transport B:** Pull authenticated emails locally with zero open ports (`cns intake sync-email`) or filter and sign custom-domain mail at the edge using the Cloudflare Email Routing Worker.
- **Push-on-Intake & `$0` Fallback:** New drops emit metadata-only board notices immediately for active agents and fall back to a zero-token `os.stat()` poll every 60 seconds.
- **Blind `inbox_only` MCP Profile:** An ultra-restricted MCP profile exposing only `cns_intake_add` so intake bots can drop mail into the airlock without seeing anything inside.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Builder | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Founder / Operator** | Spots an idea or bug while away from the terminal and emails `+cns-inbox` | Mail is authenticated against allowlist + DKIM/SPF/DMARC, sanitized, and waiting in Dashboard **#1 Inbox** (`✨ Triage`) |
| **Custom-Domain Team** | Wants `support+cns-inbox@company.com` routed into a private repo | Cloudflare Email Worker verifies sender allowlist, strips HTML/beacons, signs with HMAC-SHA256, and forwards cleanly |
| **Workspace / Slack Bot Integrator** | Needs an external bot to submit bug reports into SwarmCNS | Connects the bot with `--profile inbox_only`, granting blind write-only `cns_intake_add` with zero read or claim rights |
| **Active Coding Metaswarm** | An urgent external drop arrives mid-session | Metadata-only `<untrusted_intake_notice>` triggers `PreInvocation` on the next turn (or `--watch-inbox` exits `13`) at `$0` LLM token cost |
| **Morning Triage Reviewer** | Reviews overnight intake drops in `#1 Inbox` | Promotes real bugs with `--confirm`, routes non-code ideas to `ideas`, or drops duplicates into negative memory for `cns recall` |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Follow how an external email report travels safely from a sender's inbox into an approved engineering card:

1. **Authenticated email arrives:** You email a webhook retry anomaly to `you+cns-inbox-myrepo@example.com`.
2. **Gate evaluation & sanitization:** Running `cns intake sync-email` (or your Cloudflare Email Worker) verifies your address against `sender_allowlist`, checks `dkim=pass` plus `spf=pass`/`dmarc=pass`, strips HTML scripts and tracking pixels, hashes any attachments strictly as metadata, and caps the body at `<= 32 KiB`.
3. **Quarantined card & metadata-only board notice:** SwarmCNS writes `INB-20261209-001.md` into private gitignored storage stamped `trust_tier: untrusted_external` and `quarantine: true`. Coding agents cannot claim it. Simultaneously, SwarmCNS coalesces and posts a metadata-only `<untrusted_intake_notice>` (ID, source channel, sanitized `<= 120`-char title, zero raw body) to `.cns-board/messages.jsonl`.
4. **`$0` Reflex suggestion:** SwarmCNS's zero-token Reactive Reflex Tree inspects the notice in suggest-only mode and tags a `suggested_stream` alongside `cns recall` deduplication hints.
5. **Human review & explicit promotion:** You open Dashboard **#1 `Inbox`** (or run `cns intake triage`), inspect the fenced card, and run `intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --stage S1 --confirm`—moving verified work into `S1` only after human review.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Standardize Your Dual Email Address Format

Use plus-addressing so personal/research accounts and organization/work accounts stay strictly separated:

| Target | Recommended Address Format | Example |
| :--- | :--- | :--- |
| **Primary repository** | `<mailbox>+cns-inbox@<domain>` | `intake+cns-inbox@example.com` |
| **Multi-repo / named repo** | `<mailbox>+cns-inbox-<repo>@<domain>` | `intake+cns-inbox-eos@example.com` |

Keep separate domains or mailbox profiles for personal/research work vs. corporate/organization repositories, and pin both `account_profile` and `expected_recipient_alias` in your local bridge config.

### Step 2: Create Your Owner-Only Bridge Config (`.cns-local/inbox_bridge.yaml`)

Create a gitignored, owner-only (`0600`) configuration file at `.cns-local/inbox_bridge.yaml` (or `~/.cns/inbox_bridge.yaml`):

```yaml
account_profile: personal
expected_recipient_alias: "you+cns-inbox-myrepo@example.com"
sender_allowlist:
  - "you@example.com"
  - "trusted-bot@example.com"
require_dkim_and_spf_or_dmarc: true
max_body_bytes: 32768
hmac_secret_env: CNS_INTAKE_HMAC_SECRET
replay_window_seconds: 300
pull_command_argv: []
```

Lock file permissions to `0600` before running email sync:

```sh
chmod 600 .cns-local/inbox_bridge.yaml
```

### Step 3: Pull Authenticated Emails Locally (Transport A) or Wire Cloudflare (Transport B)

Transport A pulls emails locally from `.eml`, `.mbox`, JSON exports, `stdin`, or your configured `pull_command_argv` with zero open network ports:

```sh
# 1. Dry-run email intake gate evaluation without writing INB-* cards
python3 cns/epic.py intake sync-email --from-json /path/to/messages.json --dry-run --json

# 2. Ingest authenticated email drops into quarantined #1 Inbox
python3 cns/epic.py intake sync-email --from-json /path/to/messages.json --json

# 3. Also supports --from-eml, --from-mbox, --stdin, or configured pull_command_argv
python3 cns/epic.py intake sync-email --from-eml /path/to/message.eml --json
```

For custom domains (`<mailbox>+cns-inbox@<domain>`), deploy the turnkey Cloudflare Email Routing Worker in [`examples/integrations/cloudflare-email-to-cns-inbox/`](../../examples/integrations/cloudflare-email-to-cns-inbox/README.md), and see [`examples/integrations/inbox-email-pull-automation.md`](../../examples/integrations/inbox-email-pull-automation.md) for the full Cloudflare + Gmail + `_cns/AUTOMATIONS.md` cron recipe.

### Step 4: Connect Blind Intake Bots (`inbox_only`) & `$0` Inbox Watchers

Connect untrusted external bots (email bridges, Workspace Gemini flows, Slack/Discord intake bots) using the strictly blind write-only **`inbox_only`** MCP profile:

```sh
# Print MCP config for a blind write-only intake bot (exposes ONLY cns_intake_add)
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile inbox_only --client gemini-cli --agent intake-bot
```

To wake an idle watcher process on both unread board messages and out-of-band `INB-*.md` drops at `$0` LLM cost:

```sh
# Watch both unread board messages (exit 12) and new Inbox drops every 60s (exit 13)
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

### Step 5: Triage Quarantined Drops (`promote`, `route`, `drop`)

Review quarantined drops either in the **Dashboard #1 `Inbox`** column (hover `✨ Triage` or Inspector drawer) or via CLI (and capture intentional local quick-drops in `< 3s` with `epic.py new --private --auto-id`):

> [!IMPORTANT]
> **Inbox-to-Stream Promotion Enrichment Rule:** Whenever promoting or moving a card out of Inbox (`INB-*` or a quick-captured private card) into a working epic, backlog, or specialized stream, assume the inbox card is raw and had minimal upfront thought — **NEVER** blindly rubber-stamp it into a working epic. Before or during promotion, always evaluate: (1) **validity and quality** (keep, split into focused cards, merge with an existing duplicate, or drop with rationale), (2) **whether deeper analysis/research/spec/Crucible is needed first**, (3) **relationships to existing cards/epics** (`depends_on`, overlaps, and `related` via the target `LEDGER.md`/`DAG.md` or targeted `cns recall`), and (4) **complete scoped frontmatter + crisp verifiable `## Acceptance` criteria + `PRIV-06` visibility/Confidential-Split check** (`public_ref:` one-way `Private -> Public` only).

```sh
# 1. Create a manual quarantined drop via CLI
python3 cns/epic.py intake add --title "Investigate webhook retry spike" --body "Observed 502s on relay" --json

# 2. Promote into an active engineering epic (requires explicit --confirm for untrusted_external drops)
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --stage S1 --confirm --json

# 3. Or route into a non-epic stream (preserves trust_tier: untrusted_external)
python3 cns/epic.py intake triage INB-20261209-001 --action route --to-stream ideas --json

# 4. Or drop with rationale (recorded in ## History and negative memory for cns recall)
python3 cns/epic.py intake triage INB-20261209-001 --action drop --reason "Duplicate of S1-04" --json
```

### Step 6: Configure Declarative Multi-Address & Multi-Stream Routing (`cns_routing.yaml`)

When external messages arrive at role-based addresses (`support@example.com`, `inquiries@example.com`, `ideas@example.com`, `notes@example.com`) or named MCP routes, configure declarative routing rules in `cns/cns_routing.yaml` (or gitignored `.cns-local/cns_routing.yaml`):

```yaml
version: 1
default_stream: inbox
routes:
  - id: support
    target_stream: support
    target_stream_kind: non_code_stream
    addresses: ["support@example.com"]
    allow_public_senders: true
    priority: 10
  - id: ideas
    target_stream: ideas
    target_stream_kind: non_code_stream
    addresses: ["ideas@example.com"]
    priority: 20
classifier:
  mode: reflex
  confidence_threshold: 0.70
  allow_llm_router: false
```

Inspect active routes, dry-run simulate classification, or render a turnkey multi-address Cloudflare Email Worker (`worker.js` + `wrangler.toml`):

```sh
# 1. List configured multi-address and MCP intake routes
python3 cns/epic.py intake routes --json

# 2. Dry-run simulate an inbound email address and subject through Reflex + Routing Gate
python3 cns/epic.py intake routes --test-address "ideas@example.com" --test-title "Feature idea: dark mode" --json

# 3. Render a multi-address Cloudflare Email Routing Worker + wrangler.toml
python3 cns/epic.py intake render-worker --domain example.com --repo-slug myrepo --out-dir /path/to/worker-out
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Stream #1 Quarantine Security Model

- **Stream #1 `Inbox` (`kind: triage_inbox`, `auto_dispatch: false`, `deletable: false`):** Pinned at index `0` of the Dashboard Kanban rail. The topbar `#topInboxBtn` button is visibly labeled **Attention** across all 14 locales so **Inbox** unambiguously owns untriaged external drops.
- **Hard quarantine across all execution paths:** Every `INB-YYYYMMDD-NNN.md` card carries `status: todo`, `hold: true`, `hold_reason: "quarantine:triage_inbox"`, `quarantine: true`, `auto_dispatch: false`, `visibility: private`, and `trust_tier: untrusted_external`. `evaluate_inbox_quarantine_gate()` (verified by `InboxQuarantineGateMatrix.lean`) blocks coding workers across `ready_cards`, `claim_card`, `cns_reflex`, and `autopilot` from claiming or auto-dispatching quarantined drops.
- **Collision-safe separation from `OWNER_INBOX.md`:** High-trust human directives (`OI-*`) continue to use `epic.py inbox` and MCP `cns_inbox_add`. External drops exclusively use `cns intake add|sync-email|triage` and MCP `cns_intake_add` so external bots can never cause `QueuePrecedenceError` claim-DoS.
- **Symlink-free private storage:** Intake cards resolve to a gitignored private location (default `internal/private/INBOX/_cns/work/` on public repos or `.cns-local/streams/inbox/_cns/work/`), enforced by `enforce_card_write_privacy()` before write.

### Bridge Configuration Guarantees & Email Gate Internals

| Field | Security Guarantee |
| :--- | :--- |
| `sender_allowlist` | Fail-closed when empty; only allowlisted senders may ingest. |
| `require_dkim_and_spf_or_dmarc` | Requires `Authentication-Results` with `dkim=pass` AND (`spf=pass` OR `dmarc=pass`). |
| `max_body_bytes` | Truncates/caps sanitized body text at `<= 32 KiB` (`32768` bytes). |
| `replay_window_seconds` | Enforces `<= 300s` HMAC timestamp replay bounds plus `.cns-local/inbox_dedup.json` (`4096` bounded FIFO IDs). |
| `pull_command_argv` | Executed strictly with `shell=False` and validated by `validate_command_argv_safety()`. |

Every ingested message passes `evaluate_email_intake_gate()` (proven by `EmailIntakeGateMatrix.lean`), strips `<script>`, `<style>`, tracking pixels, `data:` URIs, and Markdown image beacons, hashes binary attachments strictly as metadata (`{filename, content_type, size_bytes, sha256}`), and fences content in `<untrusted_external source="email_gmail">`.

### Transport B: Cloudflare Email Routing Worker Edge Guarantees

1. Enforces `ALLOWED_SENDERS` at the Cloudflare edge (fail-closed if empty).
2. Strips HTML/scripts/beacons and caps body payloads at `<= 32 KiB`.
3. Signs payloads with HMAC-SHA256 (`X-SwarmCNS-Signature-256`, `X-SwarmCNS-Timestamp`, `X-SwarmCNS-Nonce`) and routes either to your Gmail `+cns-inbox` mailbox or to a private companion GitHub repository via zero-port `repository_dispatch`.

### Push-on-Intake `.cns-board/` Notice & `$0` 60s `--watch-inbox` Fallback

Active agent streams learn about new Inbox drops promptly at `$0` LLM token cost through two complementary layers:

1. **Instant Push-on-Intake (`.cns-board/`):** Every `cns intake add`, `cns intake sync-email`, or MCP `cns_intake_add` call posts a strictly **metadata-only** fenced `<untrusted_intake_notice>` onto `.cns-board/messages.jsonl` (`card_id`, `source_channel`, sanitized `<= 120` char title, optional `suggested_stream` — **zero raw body text**), coalesced per 10-second window so active IDE hooks (`PreInvocation`) surface it on the next turn.
2. **`$0` 60s `--watch-inbox` Fallback:** Pure-stdlib `os.stat()` polling checks the Inbox `_cns/work/` directory every `60s` (`--inbox-poll-seconds 60`, floor `>= 5s`, zero subprocesses inside the poll loop) and exits with code **`13`** (`NEW_INBOX_DROP`) when out-of-band `INB-*.md` drops appear (compared to exit code **`12`** for unread board messages).

### Declarative Multi-Stream Routing, `$0` Reflex & Opt-In LLM Router (`framework/cns_routing.py`)

`framework/cns_routing.py` resolves inbound items across shared `cns/cns_routing.yaml`, gitignored `.cns-local/cns_routing.yaml`, and `.cns-local/inbox_bridge.yaml` without ever executing untrusted content:

- **96-State Formally Verified Routing Gate (`IntakeRoutingGateMatrix.lean`):** Every route resolution passes through `evaluate_intake_routing_gate(target_stream_kind, trust_tier, has_human_promotion, confidence_meets_threshold, explicit_route_matched)`. External and untrusted drops **never** enter `executable_code` without `has_human_promotion = true` (`quarantine_executable_unpromoted`), and low-confidence drops without an explicit route match always fail closed to quarantine (`quarantine_low_confidence`).
- **`$0` Deterministic Reflex + Opt-In LLM Router:** Mode defaults to `$0` `reflex` (keyword, sender-pattern, header, and ReDoS-checked regex scoring against non-code candidate streams). Enabling `classifier.allow_llm_router: true` (mode `llm_router` or `reflex_then_llm`) calls `cns_llm_router` strictly under `surface="inbox_triage"` and `is_quarantined=True` so untrusted intake never escalates model tiers or bypasses budget caps.
- **Turnkey Multi-Address Cloudflare Worker (`cns intake render-worker`):** Generates a multi-route `worker.js` and `wrangler.toml` enforcing per-route sender allowlists/blocklists, `<= 32 KiB` HTML-stripped payloads, and HMAC-SHA256 signatures across Gmail forwarding or private GitHub `repository_dispatch`.

### MCP Profile Matrix & `$0` Reflex Triage Boundaries

| MCP Profile | Allowed Tools | Capabilities |
| :--- | :---: | :--- |
| `readonly` | `33` | Read-only inspection; zero mutations |
| `owner_readonly` | `33` | Owner read-only inspection (including `cns://` private-stream reads over authenticated loopback HTTP MCP); zero mutations |
| `inbox_only` | `2` | Blind write-only `cns_intake_add` + creator-scoped `cns_intake_resolve` (`inbox_intake` tier); denies `read`, `cos_write`, `execution_claim`, `human_only_escape` |
| `core` *(default)* | `20` | Compact high-signal coding/swarm surface (`10` read + `2` intake + `6` CoS write + `2` claim/release) |
| `cos` | `68` | Chief of Staff triage, intake, carding, board steering, verification |
| `full` | `70` | Full local operator surface (`HUMAN_ONLY_ESCAPE_TOOLS` denied across all 6 profiles) |

**`$0` Reflex Triage:** When new drops arrive, SwarmCNS's `$0` Reactive Reflex Tree defaults strictly to **suggest-only** (`suggested_stream:` tag + `ready --score` + `cns recall` deduplication hint). Optional `auto_route_allowlisted_intel: true` routing is restricted exclusively to sender-allowlisted, non-code `auto_dispatch: false` ledger streams (`Competitors` / `Watchlist`).

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** · **[Autopilot & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)**
- **[Email-to-Inbox Automation Guide](../../examples/integrations/inbox-email-pull-automation.md)** · **[Google Workspace Gemini Guide](../../examples/integrations/google-workspace-gemini-cns.md)**
- **[Cloudflare Email Worker](../../examples/integrations/cloudflare-email-to-cns-inbox/README.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
