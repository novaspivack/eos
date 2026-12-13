# Two-Way Mobile Approval Relay Recipe (Telegram / Slack / WhatsApp)

Connect your phone to SwarmCNS™ escalations, budget alerts, and Emergency Pause/Resume using **OpenClaw** + **SwarmCNS MCP (`cos` profile)** + **SwarmCNS Outbound Signed Webhooks** — without bypassing `~/.cns/master_policy.yaml` or exposing Root Human Escapes over MCP.

## Architecture

1. **SwarmCNS -> Phone (Push Alert):** `inbox add`, `CardBudgetExceededError`, `board pause`, `sentinel set --status READY`, or `orchestrator tick` fires a signed `X-SwarmCNS-Signature-256` webhook (`needs_human_decision`, `budget_exceeded`, `circuit_breaker_tripped`, `paused`, `sentinel_ready`) to your relay or Slack/Telegram bridge.
2. **Phone -> SwarmCNS (Attributed Response):** Your authorized mobile chat in OpenClaw reads context with `cns_overview` / `cns_card_read` / `cns_board_snapshot` and replies via `cns_inbox_ack`, `cns_inbox_add`, `cns_comment`, `cns_pause`, or `cns_resume` under your attributed human handle.

## 1. Install the Global Trusted CLI & Register OpenClaw MCP

```sh
# 1. Install ~/.cns/bin/cns on the host running OpenClaw
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Generate the OpenClaw MCP block (cos profile)
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client openclaw --agent cos-mobile
```

Paste the output into `~/.openclaw/openclaw.json` and verify the handshake:

```sh
openclaw mcp doctor --probe
```

## 2. Configure Outbound Signed Alerts (`.cns-local/webhooks.yaml`)

Create `.cns-local/webhooks.yaml` (`chmod 600`, strictly gitignored):

```yaml
schema_version: 1
enabled: true
timeout_seconds: 10
allow_private_urls: false

targets:
  - id: mobile-relay
    url: https://relay.example.com/eos/mobile-alert
    format: generic
    events:
      - needs_human_decision
      - budget_exceeded
      - circuit_breaker_tripped
      - paused
      - sentinel_ready
    secret_env: CNS_WEBHOOK_SECRET_MOBILE
    enabled: true
```

Export the HMAC secret on the SwarmCNS host and dry-run test before going live:

```sh
export CNS_WEBHOOK_SECRET_MOBILE="<random-32-byte-hex-secret>"
python3 cns/epic.py notify status
python3 cns/epic.py notify test --target mobile-relay --dry-run --json
```

## 3. Relay Commands & Strict Policy Ceilings

| Phone Reply Intent | OpenClaw MCP Action | Hard Security Boundary |
| :--- | :--- | :--- |
| **"Pause the swarm now"** | Calls `cns_pause` with your reason | Halts all new claims and path reservations across agents immediately. |
| **"Resume work"** | Calls `cns_resume` | In `multi_user` mode, only the configured Leader handle may resume. |
| **"Acknowledge inbox item I-0012"** | Calls `cns_inbox_ack` with `by` and `note` | Records attributed decision in `_cns/OWNER_INBOX.md`; never auto-edits `DECISIONS.md`. |
| **"Add directive to card S1-03"** | Calls `cns_inbox_add` (`kind: directive`) or `cns_comment` | Attributed cleanly; never grants `--allow-high-risk` or `--override-quota`. |
| **"Approve dangerous card / kick user"** | **Blocked over MCP** | Root Human Escapes (`trust approve`, `--override-quota`, `team kick`) require a local terminal session. |

Verify `X-SwarmCNS-Signature-256` on every inbound webhook in your relay before forwarding to Telegram, Slack, or WhatsApp, and restrict your OpenClaw channel allowlist to your verified sender ID.
