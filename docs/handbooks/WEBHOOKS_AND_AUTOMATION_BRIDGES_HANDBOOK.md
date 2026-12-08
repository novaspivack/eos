# EOS Webhooks, Automation Bridges & Mobile Relay Handbook

Connect **EOS (Epic Operating System)** to external automation platforms, incident tools, issue trackers, and mobile chat relays with zero background daemons and zero open ports on your workstation. This handbook covers outbound signed webhooks, inbound GitHub `repository_dispatch` intake, Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty, two-way mobile approvals, and Linear/Jira syncing.

## Table of Contents

1. [How EOS Bridges External Automation Safely](#1-how-eos-bridges-external-automation-safely)
2. [Outbound Signed Webhooks (`epic.py notify`)](#2-outbound-signed-webhooks-epicpy-notify)
3. [Inbound Webhook Intake via GitHub Dispatch](#3-inbound-webhook-intake-via-github-dispatch)
4. [Platform Setup Recipes (Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty)](#4-platform-setup-recipes-zapier-ifttt-n8n-make-slack-discord-pagerduty)
5. [Two-Way Mobile Approval Relay (Telegram, Slack & WhatsApp)](#5-two-way-mobile-approval-relay-telegram-slack--whatsapp)
6. [Linear & Jira Two-Way Bridge Recipes](#6-linear--jira-two-way-bridge-recipes)
7. [Security, SSRF & Signature Verification Reference](#7-security-ssrf--signature-verification-reference)
8. [Related Documentation](#8-related-documentation)

---

## 1. How EOS Bridges External Automation Safely

Most automation tools connect to SaaS platforms easily, yet fail in two dangerous ways when wired into local AI coding workflows: they either expose an unauthenticated local HTTP port on your laptop, or they commit webhook tokens and API secrets straight into Git.

EOS avoids both pitfalls with a strictly split, zero-dependency architecture built in pure Python 3.10+ stdlib and `PyYAML`:

- **Outbound push (`framework/eos_webhooks.py`):** Local commands and orchestrator ticks send signed `HTTPS` JSON payloads to configured automation endpoints while keeping secrets strictly in gitignored files and environment variables.
- **Inbound push (`examples/ci/eos-intake.yml`):** External platforms trigger GitHub's `repository_dispatch` API, so GitHub Actions sanitizes, fences, and commits incoming cards, inbox notes, or snapshots to your repository with zero open local ports.
- **Zero-network default:** When `.eos-local/webhooks.yaml` and `~/.eos/webhooks.yaml` are absent, EOS makes zero network calls and adds zero latency to core commands.

| Direction | Mechanism | Where Secrets Live | Key Safety Boundary |
| :--- | :--- | :--- | :--- |
| **EOS → External** | `epic.py notify` and core event hooks | Local `.eos-local/webhooks.yaml` or `~/.eos/webhooks.yaml` + env vars | Refuses Git-tracked configs, blocks SSRF/private IPs by default, signs with `X-EOS-Signature-256`. |
| **External → EOS** | GitHub `repository_dispatch` (`eos-intake`) | GitHub token in external tool + Actions workflow | Fences payload in `<untrusted_external_intake>`, stamps `created_by: external-webhook`, never auto-approves execution. |
| **Mobile Two-Way** | OpenClaw + MCP (`cos`) + Outbound Webhooks | Host environment + OpenClaw channel allowlist | Preserves `~/.eos/master_policy.yaml` ceilings; Root Human Escapes remain terminal-only. |

[↑ Back to Top](#table-of-contents)

---

## 2. Outbound Signed Webhooks (`epic.py notify`)

Outbound webhooks let EOS notify your phone, team chat, or workflow router whenever human attention is needed, a budget cap trips, a Metaswarm pauses, or an overnight Sentinel flips to `READY`.

### Local-Only Configuration

Copy the shipped template [webhooks.example.yaml](../../examples/integrations/webhooks.example.yaml) into your repository's strictly gitignored `.eos-local/` directory (or `~/.eos/webhooks.yaml` for user-wide defaults) and lock down file permissions:

```sh
# 1. Create a local-only, gitignored webhook config for this repository
mkdir -p .eos-local
cp examples/integrations/webhooks.example.yaml .eos-local/webhooks.yaml
chmod 600 .eos-local/webhooks.yaml

# 2. Export optional HMAC-SHA256 signing secrets in your shell environment
export EOS_WEBHOOK_SECRET_RELAY="replace-with-random-32-byte-secret"
```

EOS resolves webhook configuration in strict order: `.eos-local/webhooks.yaml` (`repo_local`) first, `~/.eos/webhooks.yaml` (`user_global`) second, and disabled empty defaults otherwise. Any Git-tracked webhook file, symlinked path, or repo-local config outside `.eos-local/` is rejected with `WebhookConfigError`.

### Configuration Schema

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

### Supported Events & Automatic Core Hooks

EOS supports ten canonical event names. Six core workflows emit events automatically in non-blocking, fail-safe mode — meaning an unreachable webhook endpoint never aborts `board pause`, `inbox add`, or `orchestrator tick`:

| Event Name | Automatic Trigger in Core EOS | Typical Use |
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

### Payload Formats

| Format | JSON Shape Emitted by EOS |
| :--- | :--- |
| `generic` | `{schema_version, event, repo_id, epic, card, actor, summary, timestamp, metadata}` |
| `zapier` | Flat top-level object `{schema_version, source, event, repo_id, epic, card, actor, summary, timestamp, metadata_json}` |
| `ifttt` | `{value1: "[EOS] <event>", value2: "<summary or event>", value3: "<repo>/<epic>/<card>"}` |
| `slack` | Block Kit payload `{text, blocks}` with `section` summary and `context` metadata |
| `discord` | `{content}` Markdown message capped safely at 2,000 characters |

### CLI Reference & MCP Inspection

Inspect status with zero network calls, preview payloads with `--dry-run`, or send manual events using `epic.py notify`:

```sh
# 1. Inspect configured targets (URLs redacted) and recent delivery counts without network calls
python3 eos/epic.py notify status --json

# 2. Preview formatted payload without sending an HTTP request
python3 eos/epic.py notify test --target zapier-alerts --dry-run --json

# 3. Send a live test ping to one configured target
python3 eos/epic.py notify test --target slack-ops-channel

# 4. Dispatch a specific event linked to an epic and card
python3 eos/epic.py notify send \
  --event gate_closed \
  --epic specs/EPIC_001_APP \
  --card S2-04 \
  --message "Gate G2 verified green"
```

Over MCP, the read-only `eos_notify_status` tool is available across the `readonly`, `cos`, and `full` profiles so Chief of Staff assistants can inspect redacted target status and recent delivery counts with zero secret exposure.

[↑ Back to Top](#table-of-contents)

---

## 3. Inbound Webhook Intake via GitHub Dispatch

Instead of running an HTTP listener on your workstation or exposing local ports with a tunnel, EOS routes external webhooks through GitHub's native `repository_dispatch` API using [examples/ci/eos-intake.yml](../../examples/ci/eos-intake.yml).

### Install the Intake Workflow

Copy the workflow template into your repository and commit it on your default branch:

```sh
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-intake.yml .github/workflows/eos-intake.yml
git add .github/workflows/eos-intake.yml
git commit -m "ci: add EOS inbound repository_dispatch intake workflow"
git push origin main
```

### Supported Intake Modes (`client_payload.mode`)

Every POST to GitHub's `/repos/<owner>/<repo>/dispatches` endpoint with `"event_type": "eos-intake"` runs one of three modes inside `client_payload`:

| `mode` | Required `client_payload` Fields | Optional Fields | What EOS Writes |
| :--- | :--- | :--- | :--- |
| **`card`** *(default)* | `title` | `epic`, `body` / `summary`, `stage`, `kind`, `severity`, `external_refs`, `tags`, `source` | Creates a `todo` card stamped with `created_by: external-webhook` and `<untrusted_external_intake>` fencing. |
| **`inbox`** | `message` *(or `body` / `title`)* | `epic`, `kind`, `card`, `source` | Appends a shared entry to `_eos/OWNER_INBOX.md` via `epic.py inbox add --author external-webhook --shared`. |
| **`snapshot`** | `name` | `epic`, `data`, `format` (`json` / `text`), `card`, `source` | Pins sanitized payload data into `<epic>/evidence/snapshots/` with SHA-256 provenance via `epic.py snapshot`. |

### Security & Concurrency Guarantees

- **Serialized queue (`cancel-in-progress: false`):** Concurrent webhook dispatches queue cleanly per branch instead of dropping events or colliding on next card IDs.
- **No shell injection:** GitHub passes `github.event.client_payload` solely through the `EOS_INTAKE_PAYLOAD` environment variable (`toJson(...)`), never via inline shell string interpolation.
- **Prompt-injection fencing & non-approval:** All untrusted text is stripped of control/bidi/tag characters, reserved EOS headings (`## Scope`, `## Acceptance`, etc.) are neutralized to `###`, and created cards carry `created_by: external-webhook` — never auto-approved for execution in `multi_user` mode.

Test the inbound pipeline directly from any HTTP client or CI script using a fine-grained GitHub token with `Contents: Read and write` scope:

```sh
# Trigger an inbound EOS card creation via GitHub repository_dispatch
curl -X POST \
  -H "Accept: application/vnd.github+json" \
  -H "Authorization: Bearer <your-github-token>" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/<owner>/<repo>/dispatches \
  -d '{
    "event_type": "eos-intake",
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

[↑ Back to Top](#table-of-contents)

---

## 4. Platform Setup Recipes (Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty)

Pick the recipe matching your automation tool. Every recipe below uses standard `HTTPS` webhooks and requires zero extra Python packages inside EOS.

### Zapier (Catch Hook Outbound + `repository_dispatch` Inbound)

1. **Outbound (EOS → Zapier):** Create a Zap with trigger **Webhooks by Zapier → Catch Hook**, copy the `https://hooks.zapier.com/hooks/catch/...` URL into `.eos-local/webhooks.yaml` with `format: zapier`, and test with `epic.py notify test --target zapier-alerts`. Zapier automatically parses flat top-level fields (`event`, `repo_id`, `epic`, `card`, `actor`, `summary`, `timestamp`, `metadata_json`).
2. **Inbound (Zapier → EOS):** Add an action **Webhooks by Zapier → Custom Request** (`POST` to `https://api.github.com/repos/<owner>/<repo>/dispatches`) with headers `Accept: application/vnd.github+json` and `Authorization: Bearer <token>`, and JSON body `{"event_type": "eos-intake", "client_payload": {...}}`.

### IFTTT (Maker Webhooks)

1. **Outbound (EOS → IFTTT):** Create an applet with trigger **Webhooks → Receive a web request** (event name `eos_alert`), then pair it with **Notifications**, **SMS**, or **Slack**. Set `format: ifttt` in `.eos-local/webhooks.yaml`. EOS maps `value1` to `[EOS] <event>`, `value2` to `<summary>`, and `value3` to `<repo>/<epic>/<card>`.
2. **Inbound (IFTTT → EOS):** Use an IFTTT **Webhooks → Make a web request** action targeting `https://api.github.com/repos/<owner>/<repo>/dispatches` (`POST`, `application/json`) with your `eos-intake` payload. *(Because GitHub requires an `Authorization` header, configure custom headers in IFTTT Pro or route through a tiny serverless relay if using free IFTTT.)*

### n8n (Self-Hosted or Cloud)

1. **Import the ready blueprint:** Import [n8n-eos-linear-sync.json](../../examples/integrations/n8n-eos-linear-sync.json) into n8n for ready-to-run **Webhook** triggers, `X-EOS-Signature-256` HMAC-SHA256 verification, and GitHub `repository_dispatch` nodes.
2. **Verify signatures before acting:** Set `EOS_WEBHOOK_SECRET_RELAY` in your n8n environment and enable raw-body capture on the Webhook node so `crypto.timingSafeEqual` verifies the exact UTF-8 request bytes.

### Make (Integromat)

1. **Outbound (EOS → Make):** Add a **Webhooks → Custom webhook** trigger module, copy its HTTPS URL into `.eos-local/webhooks.yaml` with `format: generic`, and run `epic.py notify test` once so Make auto-determines the JSON schema (`event`, `repo_id`, `epic`, `card`, `actor`, `summary`, `timestamp`, `metadata`).
2. **Inbound (Make → EOS):** Add an **HTTP → Make a request** module (`POST` to `https://api.github.com/repos/<owner>/<repo>/dispatches`) with Bearer auth and your `eos-intake` JSON body.

### Slack

1. **Channel notifications (EOS → Slack):** Create a Slack App Incoming Webhook for your ops channel, paste the URL into `.eos-local/webhooks.yaml` with `format: slack`, and subscribe to `needs_human_decision`, `budget_exceeded`, `circuit_breaker_tripped`, `paused`, `resumed`, `gate_closed`, and `sentinel_ready`.
2. **Two-way slash or DM approvals:** Pair Slack with **OpenClaw** and EOS MCP (`cos` profile) using Section 5 below so replies in Slack execute attributed `eos_inbox_ack`, `eos_pause`, or `eos_resume` calls.

### Discord

1. **Swarm activity feed (EOS → Discord):** Create a channel webhook under **Server Settings → Integrations → Webhooks**, add it to `.eos-local/webhooks.yaml` with `format: discord`, and subscribe to `card_done`, `gate_closed`, `sentinel_ready`, and `stale_evidence_detected`.
2. **Built-in truncation safety:** EOS automatically caps `content` at 2,000 characters so long summaries never fail Discord API validation.

### PagerDuty

1. **Trigger critical pages via n8n, Zapier, or a webhook transformer:** Subscribe a `format: generic` target in `.eos-local/webhooks.yaml` to `circuit_breaker_tripped`, `budget_exceeded`, and `paused`.
2. **Map to PagerDuty Events API v2:** In your n8n or Zapier step, transform the EOS payload into a PagerDuty Events API v2 `enqueue` call (`routing_key`, `event_action: "trigger"`, `dedup_key: "<repo_id>:<epic>:<card>:<event>"`, `payload.severity: "critical"`). Deduplicating on `<repo_id>:<epic>:<card>:<event>` keeps repeated retries from paging twice.

[↑ Back to Top](#table-of-contents)

---

## 5. Two-Way Mobile Approval Relay (Telegram, Slack & WhatsApp)

Founders and on-call leads often need to answer a blocking decision or hit Emergency Pause away from their keyboard. You can build a safe two-way mobile relay in minutes by combining **EOS Outbound Webhooks** (push alerts), **OpenClaw** (Telegram, WhatsApp, Slack, Discord), and **EOS MCP** (`--profile cos`).

See the copy-ready recipe in [examples/integrations/mobile-approval-relay.md](../../examples/integrations/mobile-approval-relay.md) and the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md).

### End-to-End Flow

1. **Push from EOS to phone:** When `inbox add`, `CardBudgetExceededError`, `board pause`, `sentinel set --status READY`, or `orchestrator tick` fires, `.eos-local/webhooks.yaml` posts a signed `X-EOS-Signature-256` payload to your relay, which forwards a concise card/decision prompt to Telegram, Slack, or WhatsApp.
2. **Inspect from phone:** You reply in your authorized OpenClaw chat (`"Summarize open inbox item I-0012 and the latest verification status"`). OpenClaw calls read-only MCP tools (`eos_overview`, `eos_card_read`, `eos_board_snapshot`).
3. **Act with strict attribution:** When you reply `"Approve I-0012"` or `"Pause all agents"`, OpenClaw invokes `eos_inbox_ack`, `eos_inbox_add`, `eos_comment`, `eos_pause`, or `eos_resume` under your configured human identity.

### Non-Negotiable Security Ceilings on Mobile Relays

| Safeguard | How EOS Enforces It |
| :--- | :--- |
| **Monotonic Master Policy ceilings** | `~/.eos/master_policy.yaml` on the host caps every repository (`escalate_and_wait < decide_and_notify < auto_decide`), so mobile prompts can never widen agent autonomy. |
| **Root Human Escapes stay terminal-only** | `trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, and `team kick` are absent from MCP `tools/list` and rejected across all MCP profiles. |
| **Leader-only `eos_resume` in `multi_user`** | In team repositories, only the configured Leader handle can resume a paused Metaswarm (`eos_resume`). |
| **Sender allowlisting & HMAC verification** | Lock OpenClaw to your verified Telegram/WhatsApp/Slack user ID and verify `X-EOS-Signature-256` before forwarding inbound webhook alerts. |

[↑ Back to Top](#table-of-contents)

---

## 6. Linear & Jira Two-Way Bridge Recipes

Rather than bundling Linear or Jira SDKs and OAuth clients inside core EOS, EOS integrates cleanly with both trackers through the **n8n / Zapier + `repository_dispatch` + Outbound Webhook** pattern. Use the importable workflow blueprint in [examples/integrations/n8n-eos-linear-sync.json](../../examples/integrations/n8n-eos-linear-sync.json).

### Flow 1: Linear or Jira Issue → EOS Card

1. **Configure a webhook in Linear or Jira:** Trigger on Issue Created / Issue Updated (filtered to a label such as `eos` or `agent-ready`) pointing at your n8n or Zapier webhook URL.
2. **Normalize into `eos-intake`:** Map the issue title, description, priority (`P0`–`P3`), `BUG` vs `S1` stage, and canonical issue URL (`external_refs`) into a GitHub `repository_dispatch` payload (`event_type: "eos-intake"`, `mode: "card"`).
3. **Safe landing in EOS:** `.github/workflows/eos-intake.yml` fences the issue body inside `<untrusted_external_intake>`, stamps `created_by: external-webhook`, and opens a `todo` card ready for human or coordinator triage.

### Flow 2: EOS Card / Gate Update → Linear or Jira Comment

1. **Tag EOS outbound metadata or card references:** Include `linear_issue_id` or `jira_issue_key` in event metadata (or map via your automation store from the card's `external_refs`).
2. **Verify signature and post comment:** n8n's `2a`–`2e` nodes verify `X-EOS-Signature-256`, route by tracker target, and post a status comment to Linear's GraphQL API (`commentCreate`) or Jira's REST v3 comments endpoint whenever `card_done`, `gate_closed`, `needs_human_decision`, or `paused` fires.

[↑ Back to Top](#table-of-contents)

---

## 7. Security, SSRF & Signature Verification Reference

Every outbound webhook call passes through `framework/eos_webhooks.py`'s SSRF and secret-hygiene gates:

- **HTTPS-only & SSRF IP blocking:** `validate_webhook_url()` rejects `http://`, `file://`, `ftp://`, `gopher://`, embedded `user:pass@` URLs, localhost names, cloud metadata hosts (`169.254.169.254`, `metadata.google.internal`), loopback, RFC1918 private, link-local, multicast, unspecified, CGNAT, reserved, and IPv4-mapped IPv6 addresses — including re-validating every HTTP 3xx redirect (up to 3 hops). Set `allow_private_urls: true` locally only when targeting an intentional private LAN/VPN relay.
- **URL token redaction:** Both `epic.py notify status` and `.eos-local/webhook_log.jsonl` (`0600`) strip path tokens, query parameters, and fragments (`https://hooks.slack.com/<redacted>`), so Slack/Discord/IFTTT webhook secrets never leak into logs.
- **HMAC-SHA256 verification:** When `secret_env` is configured, EOS computes `X-EOS-Signature-256: sha256=<hex>` over the exact UTF-8 JSON request body bytes. Verify it in Python using constant-time comparison:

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

## 8. Related Documentation

- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Official Antigravity plugin, multi-IDE installer, and two-way GitHub Issues/PR verification receipts.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Connect OpenClaw, Claude, Antigravity, Cursor, Codex, and custom MCP agents over `stdio`.
- **[Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)** — Unify multi-vendor bots, `_eos/AUTOMATIONS.md`, and distributed Git lock protocols.
- **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** — Monotonic `~/.eos/master_policy.yaml` ceilings, Root Human Escapes, and circuit breakers.
- **[Security Policy](../../SECURITY.md)** — Threat model, prompt-injection fencing, and zero-trust verification boundaries.
- **[Copy-Ready Integration Templates](../../examples/integrations/webhooks.example.yaml)** — Starter `webhooks.example.yaml`, [n8n-eos-linear-sync.json](../../examples/integrations/n8n-eos-linear-sync.json), and [mobile-approval-relay.md](../../examples/integrations/mobile-approval-relay.md).

[↑ Back to Top](#table-of-contents)
