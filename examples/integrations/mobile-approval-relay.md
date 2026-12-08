# Two-Way Mobile Approval Relay Recipe (Telegram / Slack / WhatsApp)

Connect your phone to EOS escalations, budget alerts, and Emergency Pause/Resume using **OpenClaw** + **EOS MCP (`cos` profile)** + **EOS Outbound Signed Webhooks** — without bypassing `~/.eos/master_policy.yaml` or exposing Root Human Escapes over MCP.

## Architecture

1. **EOS -> Phone (Push Alert):** `inbox add`, `CardBudgetExceededError`, `board pause`, `sentinel set --status READY`, or `orchestrator tick` fires a signed `X-EOS-Signature-256` webhook (`needs_human_decision`, `budget_exceeded`, `circuit_breaker_tripped`, `paused`, `sentinel_ready`) to your relay or Slack/Telegram bridge.
2. **Phone -> EOS (Attributed Response):** Your authorized mobile chat in OpenClaw reads context with `eos_overview` / `eos_card_read` / `eos_board_snapshot` and replies via `eos_inbox_ack`, `eos_inbox_add`, `eos_comment`, `eos_pause`, or `eos_resume` under your attributed human handle.

## 1. Install the Global Trusted CLI & Register OpenClaw MCP

```sh
# 1. Install ~/.eos/bin/eos on the host running OpenClaw
python3 /path/to/eos/scripts/install_global.py

# 2. Generate the OpenClaw MCP block (cos profile)
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client openclaw --agent cos-mobile
```

Paste the output into `~/.openclaw/openclaw.json` and verify the handshake:

```sh
openclaw mcp doctor --probe
```

## 2. Configure Outbound Signed Alerts (`.eos-local/webhooks.yaml`)

Create `.eos-local/webhooks.yaml` (`chmod 600`, strictly gitignored):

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
    secret_env: EOS_WEBHOOK_SECRET_MOBILE
    enabled: true
```

Export the HMAC secret on the EOS host and dry-run test before going live:

```sh
export EOS_WEBHOOK_SECRET_MOBILE="<random-32-byte-hex-secret>"
python3 eos/epic.py notify status
python3 eos/epic.py notify test --target mobile-relay --dry-run --json
```

## 3. Relay Commands & Strict Policy Ceilings

| Phone Reply Intent | OpenClaw MCP Action | Hard Security Boundary |
| :--- | :--- | :--- |
| **"Pause the swarm now"** | Calls `eos_pause` with your reason | Halts all new claims and path reservations across agents immediately. |
| **"Resume work"** | Calls `eos_resume` | In `multi_user` mode, only the configured Leader handle may resume. |
| **"Acknowledge inbox item I-0012"** | Calls `eos_inbox_ack` with `by` and `note` | Records attributed decision in `_eos/OWNER_INBOX.md`; never auto-edits `DECISIONS.md`. |
| **"Add directive to card S1-03"** | Calls `eos_inbox_add` (`kind: directive`) or `eos_comment` | Attributed cleanly; never grants `--allow-high-risk` or `--override-quota`. |
| **"Approve dangerous card / kick user"** | **Blocked over MCP** | Root Human Escapes (`trust approve`, `--override-quota`, `team kick`) require a local terminal session. |

Verify `X-EOS-Signature-256` on every inbound webhook in your relay before forwarding to Telegram, Slack, or WhatsApp, and restrict your OpenClaw channel allowlist to your verified sender ID.
