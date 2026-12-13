# SwarmCNS™ Webhooks, Automation Bridges & Mobile Relay Handbook

Connect **SwarmCNS** to external automation platforms, incident tools, issue trackers, and mobile chat relays with zero background daemons and zero open ports on your workstation. This handbook covers outbound signed webhooks, inbound GitHub `repository_dispatch` intake, Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty, two-way mobile approvals, and Linear/Jira syncing.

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

SwarmCNS provides a zero-daemon, zero-open-port automation bridge built purely on Python 3.10+ stdlib and `PyYAML`. Outbound notifications push signed JSON payloads from local commands (`epic.py notify` and core event hooks), while inbound events land safely in your repository via GitHub Actions `repository_dispatch`.

### What Problem It Solves

Connecting local AI coding workflows to SaaS tools usually fails in one of two dangerous ways:

- **Exposed local ports:** Running an HTTP listener or tunnel on your laptop opens an unauthenticated attack surface directly onto your working tree.
- **Leaked credentials:** Saving Slack, Discord, Zapier, or webhook secrets inside tracked repository configs commits live tokens straight into Git history.

SwarmCNS avoids both traps completely. Outbound secrets stay strictly inside gitignored `0600` files and environment variables, inbound webhooks pass through GitHub Actions (`cns-intake.yml`) with untrusted-content fencing, and when no local webhook config exists, SwarmCNS makes **zero network calls** and adds zero latency to core commands.

### Who It Is For

- **Solo founders and on-call leads** who want mobile alerts and safe two-way approvals from Telegram, Slack, or WhatsApp while away from their desk.
- **Engineering teams** syncing issues and status comments with Linear, Jira, Slack, Discord, or PagerDuty.
- **Automation builders** connecting Zapier, IFTTT, n8n, or Make to SwarmCNS without writing custom server daemons.

### Key Mental Model

| Direction | Mechanism | Where Secrets Live | Key Safety Boundary |
| :--- | :--- | :--- | :--- |
| **SwarmCNS → External** | `epic.py notify` and core event hooks | Local `.cns-local/webhooks.yaml` or `~/.cns/webhooks.yaml` + env vars | Refuses Git-tracked configs, blocks SSRF/private IPs by default, signs with `X-SwarmCNS-Signature-256`. |
| **External → SwarmCNS** | GitHub `repository_dispatch` (`cns-intake`) | GitHub token in external tool + Actions workflow | Fences payload in `<untrusted_external_intake>`, stamps `created_by: external-webhook`, never auto-approves execution. |
| **Mobile Two-Way** | OpenClaw + MCP (`cos`) + Outbound Webhooks | Host environment + OpenClaw channel allowlist | Preserves `~/.cns/master_policy.yaml` ceilings; Root Human Escapes remain terminal-only. |

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role or Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Founder / On-Call Lead Away from Desk** | `inbox add`, `CardBudgetExceededError`, `circuit_breaker_tripped`, or `sentinel set --status READY` fires | Outbound signed webhook wakes Telegram/Slack/WhatsApp via OpenClaw; owner inspects state and approves or pauses over `cos` MCP |
| **Product Team Using Linear or Jira** | An issue receives the `eos` or `agent-ready` label | n8n or Zapier sends a GitHub `repository_dispatch` (`cns-intake`) that creates a fenced `todo` card; `card_done` / `gate_closed` posts status back |
| **Ops Team Watching Swarm Health** | A card hits budget caps or a circuit breaker trips | Generic webhook maps into PagerDuty Events API v2 (`dedup_key`) or posts a Slack Block Kit alert without blocking SwarmCNS commands |
| **Community / Customer Bug Intake** | A Typeform or support form captures a bug report | Inbound `repository_dispatch` opens a quarantined `BUG` card stamped `created_by: external-webhook` |
| **Air-Gapped or Zero-Network Repos** | Neither `.cns-local/webhooks.yaml` nor `~/.cns/webhooks.yaml` is present | SwarmCNS performs zero network calls and adds zero overhead to any CLI command |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose an engineering lead wires **Slack alerts**, **Linear issue intake**, and a **Telegram Mobile Approval Relay** onto `specs/EPIC_001_APP`:

1. **Inbound issue intake (`Linear → GitHub Dispatch → SwarmCNS`):** A product manager tags Linear issue `ENG-412` (*"Fix webhook retry backoff"*) with `agent-ready`. An n8n workflow forwards the payload to GitHub `repository_dispatch` (`event_type: "cns-intake"`, `mode: "card"`). GitHub Actions runs `.github/workflows/cns-intake.yml`, fences the issue body inside `<untrusted_external_intake>`, stamps `created_by: external-webhook`, and commits a new `todo` card cleanly with zero open workstation ports.
2. **Automatic alert on escalation (`SwarmCNS → Mobile Relay`):** While running an overnight wave, `orchestrator tick` hits a decision gate and creates inbox item `I-0012`. SwarmCNS automatically fires `needs_human_decision` in non-blocking mode with an `X-SwarmCNS-Signature-256` HMAC signature, keeping URL tokens redacted in `.cns-local/webhook_log.jsonl`.
3. **Two-way approval from phone:** The lead's relay verifies `X-SwarmCNS-Signature-256` and forwards the prompt to Telegram. The lead asks OpenClaw `"Summarize open inbox item I-0012 and the latest verification status"` (calling read-only `cns_overview` / `cns_card_read`), then replies `"Approve I-0012"`, invoking `cns_inbox_ack` under the lead's human identity while host `~/.cns/master_policy.yaml` ceilings remain strictly intact.
4. **Milestone sync back to Linear & Discord:** Once `S2-04` clears Gate G2, `epic.py notify send --event gate_closed --epic specs/EPIC_001_APP --card S2-04 --message "Gate G2 verified green"` posts to Discord and triggers n8n to comment the verified milestone back onto Linear.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Create Your Local-Only Outbound Webhook Config

Copy [webhooks.example.yaml](../../examples/integrations/webhooks.example.yaml) into gitignored `.cns-local/` (or `~/.cns/webhooks.yaml` for user-wide defaults), lock permissions to `0600`, and export your signing secret:

```sh
# 1. Create a local-only, gitignored webhook config for this repository
mkdir -p .cns-local
cp examples/integrations/webhooks.example.yaml .cns-local/webhooks.yaml
chmod 600 .cns-local/webhooks.yaml

# 2. Export optional HMAC-SHA256 signing secrets in your shell environment
export CNS_WEBHOOK_SECRET_RELAY="replace-with-random-32-byte-secret"
```

### Step 2: Inspect Status, Dry-Run Payloads & Test Outbound Delivery

Verify target configuration without network calls, preview payloads with `--dry-run`, and dispatch a test ping or milestone event:

```sh
# 1. Inspect configured targets (URLs redacted) and recent delivery counts without network calls
python3 cns/epic.py notify status --json

# 2. Preview formatted payload without sending an HTTP request
python3 cns/epic.py notify test --target zapier-alerts --dry-run --json

# 3. Send a live test ping to one configured target
python3 cns/epic.py notify test --target slack-ops-channel

# 4. Dispatch a specific event linked to an epic and card
python3 cns/epic.py notify send \
  --event gate_closed \
  --epic specs/EPIC_001_APP \
  --card S2-04 \
  --message "Gate G2 verified green"
```

### Step 3: Install the Inbound GitHub `repository_dispatch` Workflow

Copy [examples/ci/cns-intake.yml](../../examples/ci/cns-intake.yml) onto your repository's default branch so external automation tools can submit cards, inbox items, or snapshots safely through GitHub Actions:

```sh
# 1. Copy the inbound intake workflow into your repository
mkdir -p .github/workflows
cp /path/to/swarmcns/examples/ci/cns-intake.yml .github/workflows/cns-intake.yml

# 2. Commit and push on your default branch
git add .github/workflows/cns-intake.yml
git commit -m "ci: add SwarmCNS inbound repository_dispatch intake workflow"
git push origin main
```

### Step 4: Test Inbound Dispatch Delivery

Test inbound card creation from any HTTP client or automation script using a fine-grained GitHub token with `Contents: Read and write` scope:

```sh
# Trigger an inbound SwarmCNS card creation via GitHub repository_dispatch
curl -X POST \
  -H "Accept: application/vnd.github+json" \
  -H "Authorization: Bearer <your-github-token>" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/<owner>/<repo>/dispatches \
  -d '{
    "event_type": "cns-intake",
    "client_payload": {
      "mode": "card",
      "source": "typeform",
      "title": "Investigate checkout webhook timeout",
      "body": "Customer report from intake form #482",
      "stage": "BUG",
      "severity": "P1",
      "tags": ["customer-report"]
    }
  }'
```

### Step 5: Connect Your Automation Platform or Mobile Relay

Follow the platform recipes in [Section 5](#platform-setup-recipes-zapier-ifttt-n8n-make-slack-discord-pagerduty) below—or import [n8n-cns-linear-sync.json](../../examples/integrations/n8n-cns-linear-sync.json) and [mobile-approval-relay.md](../../examples/integrations/mobile-approval-relay.md) to go live in minutes.

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Outbound Webhook Configuration & Resolution (`framework/cns_webhooks.py`)

SwarmCNS resolves webhook configuration in strict order: `.cns-local/webhooks.yaml` (`repo_local`) first, `~/.cns/webhooks.yaml` (`user_global`) second, and disabled empty defaults otherwise. Any Git-tracked webhook file, symlinked path, or repo-local config outside `.cns-local/` is rejected with `WebhookConfigError`.

| Top-Level / Target Key | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `schema_version` | integer | `1` | Webhook config schema version. |
| `enabled` | boolean | `true` *(if targets non-empty)* | Master switch to enable or mute all outbound targets locally. |
| `timeout_seconds` | float | `10` | Per-request HTTPS timeout in seconds (clamped to `0.5`–`30.0`). |
| `allow_private_urls` | boolean | `false` | Opt-in to allow loopback/RFC1918 targets; keep `false` for public SaaS endpoints. |
| `targets[].id` | string | `target-N` | Unique identifier used by `--target` and delivery logs. |
| `targets[].url` | string | *(required)* | Destination `https://` endpoint URL. |
| `targets[].format` | string | `generic` | Payload formatter: `generic`, `zapier`, `ifttt`, `slack`, or `discord`. |
| `targets[].events` | list | `["*"]` | Subscribed event names, or `["*"]` / `["all"]` for every event. |
| `targets[].secret_env` | string | `null` | Environment variable name holding the HMAC-SHA256 signing secret. |
| `targets[].enabled` | boolean | `true` | Enable or mute an individual target without deleting it. |

Over MCP, the read-only `cns_notify_status` tool is available across the `readonly`, `cos`, and `full` profiles so Chief of Staff assistants can inspect redacted target status and recent delivery counts with zero secret exposure.

### Supported Events, Automatic Core Hooks & Payload Formats

SwarmCNS supports ten canonical event names. Six core workflows emit events automatically in non-blocking, fail-safe mode—meaning an unreachable webhook endpoint never aborts `board pause`, `inbox add`, or `orchestrator tick`:

| Event Name | Automatic Trigger in Core SwarmCNS | Typical Use |
| :--- | :--- | :--- |
| `needs_human_decision` | `epic.py inbox add`, `orchestrator tick` escalations | Wake the human owner on Slack, Telegram, Zapier, or PagerDuty. |
| `budget_exceeded` | `CardBudgetExceededError` when a card hits token/cost/wall-time caps | Alert on runaway spend and pause autonomous retries. |
| `circuit_breaker_tripped` | `orchestrator tick` circuit-breaker trip | Trigger an incident page or mobile alert immediately. |
| `paused` | `epic.py board pause` | Broadcast an emergency fleet halt across channels. |
| `resumed` | `epic.py board resume` | Confirm Leader resumption across teams and bots. |
| `sentinel_ready` | `epic.py sentinel set --status READY` | Trigger downstream overnight waves or mobile "wave ready" pings. |
| `card_done` | `epic.py notify send --event card_done` | Sync completed card milestones back to Linear, Jira, or Discord. |
| `gate_closed` | `epic.py notify send --event gate_closed` | Announce stage-gate completion to release channels. |
| `stale_evidence_detected` | `epic.py notify send --event stale_evidence_detected` | Flag invalidated evidence in CI or research channels. |
| `custom` | `epic.py notify test` or `epic.py notify send --event custom` | Smoke-test endpoints or emit custom workflow triggers. |

| Format | JSON Shape Emitted by SwarmCNS |
| :--- | :--- |
| `generic` | `{schema_version, event, repo_id, epic, card, actor, summary, timestamp, metadata}` |
| `zapier` | Flat top-level object `{schema_version, source, event, repo_id, epic, card, actor, summary, timestamp, metadata_json}` |
| `ifttt` | `{value1: "[SwarmCNS] <event>", value2: "<summary or event>", value3: "<repo>/<epic>/<card>"}` |
| `slack` | Block Kit payload `{text, blocks}` with `section` summary and `context` metadata |
| `discord` | `{content}` Markdown message capped safely at 2,000 characters |

### Inbound Intake Modes (`client_payload.mode`) & Guarantees

Every POST to GitHub's `/repos/<owner>/<repo>/dispatches` endpoint with `"event_type": "cns-intake"` runs one of three modes inside `client_payload`:

| `mode` | Required `client_payload` Fields | Optional Fields | What SwarmCNS Writes |
| :--- | :--- | :--- | :--- |
| **`card`** *(default)* | `title` | `epic`, `body` / `summary`, `stage`, `kind`, `severity`, `external_refs`, `tags`, `source` | Creates a `todo` card stamped with `created_by: external-webhook` and `<untrusted_external_intake>` fencing. |
| **`inbox`** | `message` *(or `body` / `title`)* | `epic`, `kind`, `card`, `source` | Appends a shared entry to `_cns/OWNER_INBOX.md` via `epic.py inbox add --author external-webhook --shared`. |
| **`snapshot`** | `name` | `epic`, `data`, `format` (`json` / `text`), `card`, `source` | Pins sanitized payload data into `<epic>/evidence/snapshots/` with SHA-256 provenance via `epic.py snapshot`. |

**Security & Concurrency Guarantees:**

- **Serialized queue (`cancel-in-progress: false`):** Concurrent webhook dispatches queue cleanly per branch instead of dropping events or colliding on next card IDs.
- **No shell injection:** GitHub passes `github.event.client_payload` solely through the `CNS_INTAKE_PAYLOAD` environment variable (`toJson(...)`), never via inline shell string interpolation.
- **Prompt-injection fencing & non-approval:** All untrusted text is stripped of control/bidi/tag characters, reserved SwarmCNS headings (`## Scope`, `## Acceptance`, etc.) are neutralized to `###`, and created cards carry `created_by: external-webhook`—never auto-approved for execution in `multi_user` mode.

### Platform Setup Recipes (Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty)

Every recipe below uses standard `HTTPS` webhooks and requires zero extra Python packages inside SwarmCNS:

- **Zapier (Catch Hook Outbound + `repository_dispatch` Inbound):**
  1. **Outbound (SwarmCNS → Zapier):** Create a Zap with trigger **Webhooks by Zapier → Catch Hook**, copy the `https://hooks.zapier.com/hooks/catch/...` URL into `.cns-local/webhooks.yaml` with `format: zapier`, and test with `epic.py notify test --target zapier-alerts`. Zapier automatically parses flat top-level fields (`event`, `repo_id`, `epic`, `card`, `actor`, `summary`, `timestamp`, `metadata_json`).
  2. **Inbound (Zapier → SwarmCNS):** Add an action **Webhooks by Zapier → Custom Request** (`POST` to `https://api.github.com/repos/<owner>/<repo>/dispatches`) with headers `Accept: application/vnd.github+json` and `Authorization: Bearer <token>`, and JSON body `{"event_type": "cns-intake", "client_payload": {...}}`.
- **IFTTT (Maker Webhooks):**
  1. **Outbound (SwarmCNS → IFTTT):** Create an applet with trigger **Webhooks → Receive a web request** (event name `cns_alert`), then pair it with **Notifications**, **SMS**, or **Slack**. Set `format: ifttt` in `.cns-local/webhooks.yaml`. SwarmCNS maps `value1` to `[SwarmCNS] <event>`, `value2` to `<summary>`, and `value3` to `<repo>/<epic>/<card>`.
  2. **Inbound (IFTTT → SwarmCNS):** Use an IFTTT **Webhooks → Make a web request** action targeting `https://api.github.com/repos/<owner>/<repo>/dispatches` (`POST`, `application/json`) with your `cns-intake` payload. *(Because GitHub requires an `Authorization` header, configure custom headers in IFTTT Pro or route through a tiny serverless relay if using free IFTTT.)*
- **n8n (Self-Hosted or Cloud):**
  1. **Import the ready blueprint:** Import [n8n-cns-linear-sync.json](../../examples/integrations/n8n-cns-linear-sync.json) into n8n for ready-to-run **Webhook** triggers, `X-SwarmCNS-Signature-256` HMAC-SHA256 verification, and GitHub `repository_dispatch` nodes.
  2. **Verify signatures before acting:** Set `CNS_WEBHOOK_SECRET_RELAY` in your n8n environment and enable raw-body capture on the Webhook node so `crypto.timingSafeEqual` verifies the exact UTF-8 request bytes.
- **Make (Integromat):**
  1. **Outbound (SwarmCNS → Make):** Add a **Webhooks → Custom webhook** trigger module, copy its HTTPS URL into `.cns-local/webhooks.yaml` with `format: generic`, and run `epic.py notify test` once so Make auto-determines the JSON schema (`event`, `repo_id`, `epic`, `card`, `actor`, `summary`, `timestamp`, `metadata`).
  2. **Inbound (Make → SwarmCNS):** Add an **HTTP → Make a request** module (`POST` to `https://api.github.com/repos/<owner>/<repo>/dispatches`) with Bearer auth and your `cns-intake` JSON body.
- **Slack:**
  1. **Channel notifications (SwarmCNS → Slack):** Create a Slack App Incoming Webhook for your ops channel, paste the URL into `.cns-local/webhooks.yaml` with `format: slack`, and subscribe to `needs_human_decision`, `budget_exceeded`, `circuit_breaker_tripped`, `paused`, `resumed`, `gate_closed`, and `sentinel_ready`.
  2. **Two-way slash or DM approvals:** Pair Slack with **OpenClaw** and SwarmCNS MCP (`cos` profile) using the mobile relay architecture below so replies in Slack execute attributed `cns_inbox_ack`, `cns_pause`, or `cns_resume` calls.
- **Discord:**
  1. **Swarm activity feed (SwarmCNS → Discord):** Create a channel webhook under **Server Settings → Integrations → Webhooks**, add it to `.cns-local/webhooks.yaml` with `format: discord`, and subscribe to `card_done`, `gate_closed`, `sentinel_ready`, and `stale_evidence_detected`.
  2. **Built-in truncation safety:** SwarmCNS automatically caps `content` at 2,000 characters so long summaries never fail Discord API validation.
- **PagerDuty:**
  1. **Trigger critical pages via n8n, Zapier, or a webhook transformer:** Subscribe a `format: generic` target in `.cns-local/webhooks.yaml` to `circuit_breaker_tripped`, `budget_exceeded`, and `paused`.
  2. **Map to PagerDuty Events API v2:** In your n8n or Zapier step, transform the SwarmCNS payload into a PagerDuty Events API v2 `enqueue` call (`routing_key`, `event_action: "trigger"`, `dedup_key: "<repo_id>:<epic>:<card>:<event>"`, `payload.severity: "critical"`). Deduplicating on `<repo_id>:<epic>:<card>:<event>` keeps repeated retries from paging twice.

### Two-Way Mobile Approval Relay & Linear/Jira Bridges

Combine **SwarmCNS Outbound Webhooks** (push alerts), **OpenClaw** (Telegram, WhatsApp, Slack, Discord), and **SwarmCNS MCP** (`--profile cos`) using [examples/integrations/mobile-approval-relay.md](../../examples/integrations/mobile-approval-relay.md) and the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md):

1. **Push from SwarmCNS to phone:** When `inbox add`, `CardBudgetExceededError`, `board pause`, `sentinel set --status READY`, or `orchestrator tick` fires, `.cns-local/webhooks.yaml` posts a signed `X-SwarmCNS-Signature-256` payload to your relay, which forwards a concise card/decision prompt to Telegram, Slack, or WhatsApp.
2. **Inspect from phone:** Reply in your authorized OpenClaw chat (`"Summarize open inbox item I-0012 and the latest verification status"`). OpenClaw calls read-only MCP tools (`cns_overview`, `cns_card_read`, `cns_board_snapshot`).
3. **Act with strict attribution:** Replying `"Approve I-0012"` or `"Pause all agents"` invokes `cns_inbox_ack`, `cns_inbox_add`, `cns_comment`, `cns_pause`, or `cns_resume` under your configured human identity.

| Safeguard | How SwarmCNS Enforces It |
| :--- | :--- |
| **Monotonic Master Policy ceilings** | `~/.cns/master_policy.yaml` on the host caps every repository (`escalate_and_wait < decide_and_notify < auto_decide`), so mobile prompts can never widen agent autonomy. |
| **Root Human Escapes stay terminal-only** | `trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, and `team kick` are absent from MCP `tools/list` and rejected across all MCP profiles. |
| **Leader-only `cns_resume` in `multi_user`** | In team repositories, only the configured Leader handle can resume a paused Metaswarm (`cns_resume`). |
| **Sender allowlisting & HMAC verification** | Lock OpenClaw to your verified Telegram/WhatsApp/Slack user ID and verify `X-SwarmCNS-Signature-256` before forwarding inbound webhook alerts. |

**Linear & Jira Two-Way Bridge (via [n8n-cns-linear-sync.json](../../examples/integrations/n8n-cns-linear-sync.json)):**

- **Flow 1 (Linear or Jira Issue → SwarmCNS Card):** Trigger on Issue Created / Issue Updated (filtered to a label such as `eos` or `agent-ready`), map title, description, priority (`P0`–`P3`), `BUG` vs `S1` stage, and `external_refs` into `repository_dispatch` (`event_type: "cns-intake"`, `mode: "card"`). `.github/workflows/cns-intake.yml` fences the body in `<untrusted_external_intake>` and stamps `created_by: external-webhook`.
- **Flow 2 (SwarmCNS Card / Gate Update → Linear or Jira Comment):** Include `linear_issue_id` or `jira_issue_key` in event metadata (or map via your automation store from `external_refs`). n8n's `2a`–`2e` nodes verify `X-SwarmCNS-Signature-256` and post status updates to Linear's GraphQL API (`commentCreate`) or Jira's REST v3 comments endpoint on `card_done`, `gate_closed`, `needs_human_decision`, or `paused`.

### Security, SSRF & Signature Verification Reference

Every outbound webhook call passes through `framework/cns_webhooks.py`'s SSRF and secret-hygiene gates:

- **HTTPS-only & SSRF IP blocking:** `validate_webhook_url()` rejects `http://`, `file://`, `ftp://`, `gopher://`, embedded `user:pass@` URLs, localhost names, cloud metadata hosts (`169.254.169.254`, `metadata.google.internal`), loopback, RFC1918 private, link-local, multicast, unspecified, CGNAT, reserved, and IPv4-mapped IPv6 addresses—including re-validating every HTTP 3xx redirect (up to 3 hops). Set `allow_private_urls: true` locally only when targeting an intentional private LAN/VPN relay.
- **URL token redaction:** Both `epic.py notify status` and `.cns-local/webhook_log.jsonl` (`0600`) strip path tokens, query parameters, and fragments (`https://hooks.slack.com/<redacted>`), so Slack/Discord/IFTTT webhook secrets never leak into logs.
- **HMAC-SHA256 verification:** When `secret_env` is configured, SwarmCNS computes `X-SwarmCNS-Signature-256: sha256=<hex>` over the exact UTF-8 JSON request body bytes. Verify it in Python using constant-time comparison:

```python
import hashlib
import hmac

def verify_eos_signature(raw_body: bytes, secret: str, header_value: str) -> bool:
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, header_value.strip())
```

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Official Antigravity plugin, multi-IDE installer, and two-way GitHub Issues/PR verification receipts
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Connect OpenClaw, Claude, Antigravity, Cursor, Codex, and custom MCP agents over `stdio`
- **[Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)** — Unify multi-vendor bots, `_cns/AUTOMATIONS.md`, and distributed Git lock protocols
- **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** — Monotonic `~/.cns/master_policy.yaml` ceilings, Root Human Escapes, and circuit breakers
- **[Security Policy](../../SECURITY.md)** — Threat model, prompt-injection fencing, and zero-trust verification boundaries
- **[Copy-Ready Integration Templates](../../examples/integrations/webhooks.example.yaml)** — Starter `webhooks.example.yaml`, [n8n-cns-linear-sync.json](../../examples/integrations/n8n-cns-linear-sync.json), and [mobile-approval-relay.md](../../examples/integrations/mobile-approval-relay.md)

[↑ Back to Top](#table-of-contents)
