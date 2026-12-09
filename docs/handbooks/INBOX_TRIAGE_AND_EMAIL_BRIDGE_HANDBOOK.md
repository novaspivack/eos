# EOS Inbox Triage, Push-on-Intake & Dual Email Bridge Handbook

This handbook explains how to accept external ideas, bug reports, Slack/bot drops, and authenticated emails safely into EOS's quarantined **#1 Inbox** stream (`INB-*`) without exposing coding agents to prompt injection or polluting `OWNER_INBOX.md`. It is written for both human operators triaging incoming work and automation builders wiring Gmail, Cloudflare Email Routing, or blind write-only MCP bots.

## Table of Contents

1. [Overview & Security Model](#1-overview--security-model)
2. [Official Dual Email Address Format](#2-official-dual-email-address-format)
3. [Local Bridge Configuration (`.eos-local/inbox_bridge.yaml`)](#3-local-bridge-configuration-eos-localinbox_bridgeyaml)
4. [Transport A: Local Email Pull (`eos intake sync-email`)](#4-transport-a-local-email-pull-eos-intake-sync-email)
5. [Transport B: Cloudflare Email Routing Worker](#5-transport-b-cloudflare-email-routing-worker)
6. [Push-on-Intake `.eos-board/` Notice & `$0` 60s `--watch-inbox` Fallback](#6-push-on-intake-eos-board-notice--0-60s---watch-inbox-fallback)
7. [Blind Write-Only `inbox_only` MCP Profile & `$0` Reflex Triage](#7-blind-write-only-inbox_only-mcp-profile--0-reflex-triage)
8. [Human Triage Transitions (`promote`, `route`, `drop`)](#8-human-triage-transitions-promote-route-drop)
9. [Related Documentation](#9-related-documentation)

---

## 1. Overview & Security Model

External messages—emails, webhook payloads, Slack relays, or automated intake bots—are untrusted input until a human reviews them. EOS keeps them strictly isolated from active engineering work through **quarantine-first intake**:

- **Stream #1 `Inbox` (`kind: triage_inbox`, `auto_dispatch: false`, `deletable: false`):** Pinned at index `0` of the Dashboard Kanban rail. The topbar `#topInboxBtn` button is visibly labeled **Attention** across all 14 locales so **Inbox** unambiguously owns untriaged external drops.
- **Hard quarantine across all execution paths:** Every `INB-YYYYMMDD-NNN.md` card carries `status: todo`, `hold: true`, `hold_reason: "quarantine:triage_inbox"`, `quarantine: true`, `auto_dispatch: false`, `visibility: private`, and `trust_tier: untrusted_external`. `evaluate_inbox_quarantine_gate()` (verified by `InboxQuarantineGateMatrix.lean`) blocks coding workers across `ready_cards`, `claim_card`, `eos_reflex`, and `autopilot` from claiming or auto-dispatching quarantined drops.
- **Collision-safe separation from `OWNER_INBOX.md`:** High-trust human directives (`OI-*`) continue to use `epic.py inbox` and MCP `eos_inbox_add`. External drops exclusively use `eos intake add|sync-email|triage` and MCP `eos_intake_add` so external bots can never cause `QueuePrecedenceError` claim-DoS.
- **Symlink-free private storage:** Intake cards resolve to a gitignored private location (default `internal/private/INBOX/_eos/work/` on public repos or `.eos-local/streams/inbox/_eos/work/`), enforced by `enforce_card_write_privacy()` before write.

[↑ Back to Top](#table-of-contents)

---

## 2. Official Dual Email Address Format

Standardize dedicated intake aliases using plus-addressing so personal/research accounts and organization/work accounts stay strictly separated:

| Target | Recommended Address Format | Example |
| :--- | :--- | :--- |
| **Primary repository** | `<mailbox>+eos-inbox@<domain>` | `intake+eos-inbox@example.com` |
| **Multi-repo / named repo** | `<mailbox>+eos-inbox-<repo>@<domain>` | `intake+eos-inbox-eos@example.com` |

- **Account isolation rule:** Keep separate domains or mailbox profiles for personal/research work vs. corporate/organization repositories, and pin both `account_profile` and `expected_recipient_alias` in your local bridge config.

[↑ Back to Top](#table-of-contents)

---

## 3. Local Bridge Configuration (`.eos-local/inbox_bridge.yaml`)

Create a gitignored, owner-only (`0600`) configuration file at `.eos-local/inbox_bridge.yaml` (or `~/.eos/inbox_bridge.yaml`):

```yaml
account_profile: personal
expected_recipient_alias: "you+eos-inbox-myrepo@example.com"
sender_allowlist:
  - "you@example.com"
  - "trusted-bot@example.com"
require_dkim_and_spf_or_dmarc: true
max_body_bytes: 32768
hmac_secret_env: EOS_INTAKE_HMAC_SECRET
replay_window_seconds: 300
pull_command_argv: []
```

Lock file permissions to `0600` before running email sync:

```sh
chmod 600 .eos-local/inbox_bridge.yaml
```

| Field | Security Guarantee |
| :--- | :--- |
| `sender_allowlist` | Fail-closed when empty; only allowlisted senders may ingest. |
| `require_dkim_and_spf_or_dmarc` | Requires `Authentication-Results` with `dkim=pass` AND (`spf=pass` OR `dmarc=pass`). |
| `max_body_bytes` | Truncates/caps sanitized body text at `<= 32 KiB` (`32768` bytes). |
| `replay_window_seconds` | Enforces `<= 300s` HMAC timestamp replay bounds plus `.eos-local/inbox_dedup.json` (`4096` bounded FIFO IDs). |
| `pull_command_argv` | Executed strictly with `shell=False` and validated by `validate_command_argv_safety()`. |

[↑ Back to Top](#table-of-contents)

---

## 4. Transport A: Local Email Pull (`eos intake sync-email`)

Transport A pulls emails locally from `.eml`, `.mbox`, JSON exports, `stdin`, or your configured `pull_command_argv` with zero open network ports:

```sh
# 1. Dry-run email intake gate evaluation without writing INB-* cards
python3 eos/epic.py intake sync-email --from-json /path/to/messages.json --dry-run --json

# 2. Ingest authenticated email drops into quarantined #1 Inbox
python3 eos/epic.py intake sync-email --from-json /path/to/messages.json --json

# 3. Also supports --from-eml, --from-mbox, --stdin, or configured pull_command_argv
python3 eos/epic.py intake sync-email --from-eml /path/to/message.eml --json
```

Every ingested message passes `evaluate_email_intake_gate()` (proven by `EmailIntakeGateMatrix.lean`), strips `<script>`, `<style>`, tracking pixels, `data:` URIs, and Markdown image beacons, hashes binary attachments strictly as metadata (`{filename, content_type, size_bytes, sha256}`), and fences content in `<untrusted_external source="email_gmail">`.

[↑ Back to Top](#table-of-contents)

---

## 5. Transport B: Cloudflare Email Routing Worker

For custom domains (`<mailbox>+eos-inbox@<domain>`), deploy the turnkey Cloudflare Email Routing Worker in [`examples/integrations/cloudflare-email-to-eos-inbox/`](../../examples/integrations/cloudflare-email-to-eos-inbox/README.md):

1. Enforces `ALLOWED_SENDERS` at the Cloudflare edge (fail-closed if empty).
2. Strips HTML/scripts/beacons and caps body payloads at `<= 32 KiB`.
3. Signs payloads with HMAC-SHA256 (`X-EOS-Signature-256`, `X-EOS-Timestamp`, `X-EOS-Nonce`) and routes either to your Gmail `+eos-inbox` mailbox or to a private companion GitHub repository via zero-port `repository_dispatch`.

See [`examples/integrations/inbox-email-pull-automation.md`](../../examples/integrations/inbox-email-pull-automation.md) for the full Cloudflare + Gmail + `_eos/AUTOMATIONS.md` cron recipe.

[↑ Back to Top](#table-of-contents)

---

## 6. Push-on-Intake `.eos-board/` Notice & `$0` 60s `--watch-inbox` Fallback

Active agent streams learn about new Inbox drops promptly at `$0` LLM token cost through two complementary layers:

1. **Instant Push-on-Intake (`.eos-board/`):** Every `eos intake add`, `eos intake sync-email`, or MCP `eos_intake_add` call posts a strictly **metadata-only** fenced `<untrusted_intake_notice>` onto `.eos-board/messages.jsonl` (`card_id`, `source_channel`, sanitized `<= 120` char title, optional `suggested_stream` — **zero raw body text**), coalesced per 10-second window so active IDE hooks (`PreInvocation`) surface it on the next turn.
2. **`$0` 60s `--watch-inbox` Fallback:** Pure-stdlib `os.stat()` polling checks the Inbox `_eos/work/` directory every `60s` (`--inbox-poll-seconds 60`, floor `>= 5s`, zero subprocesses inside the poll loop) and exits with code **`13`** (`NEW_INBOX_DROP`) when out-of-band `INB-*.md` drops appear:

```sh
# Watch both unread board messages (exit 12) and new Inbox drops every 60s (exit 13)
python3 eos/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

[↑ Back to Top](#table-of-contents)

---

## 7. Blind Write-Only `inbox_only` MCP Profile & `$0` Reflex Triage

Connect untrusted external bots (email bridges, Workspace Gemini flows, Slack/Discord intake bots) using the strictly blind write-only **`inbox_only`** MCP profile:

```sh
# Print MCP config for a blind write-only intake bot (exposes ONLY eos_intake_add)
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile inbox_only --client gemini-cli --agent intake-bot
```

| MCP Profile | Allowed Tools | Capabilities |
| :--- | :---: | :--- |
| `readonly` | `23` | Read-only inspection; zero mutations |
| `inbox_only` | `1` | Blind write-only `eos_intake_add` (`inbox_intake` tier); denies `read`, `cos_write`, `execution_claim`, `human_only_escape` |
| `cos` | `41` | Chief of Staff triage, intake, carding, board steering, verification |
| `full` | `43` | Full local operator surface (human-only escapes excluded) |

**`$0` Reflex Triage:** When new drops arrive, EOS's `$0` Reactive Reflex Tree defaults strictly to **suggest-only** (`suggested_stream:` tag + `ready --score` + `eos recall` deduplication hint). Optional `auto_route_allowlisted_intel: true` routing is restricted exclusively to sender-allowlisted, non-code `auto_dispatch: false` ledger streams (`Competitors` / `Watchlist`).

[↑ Back to Top](#table-of-contents)

---

## 8. Human Triage Transitions (`promote`, `route`, `drop`)

Review quarantined drops either in the **Dashboard #1 `Inbox`** column (hover `✨ Triage` or Inspector drawer) or via CLI:

```sh
# 1. Create a manual quarantined drop via CLI
python3 eos/epic.py intake add --title "Investigate webhook retry spike" --body "Observed 502s on relay" --json

# 2. Promote into an active engineering epic (requires explicit --confirm for untrusted_external drops)
python3 eos/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --stage S1 --confirm --json

# 3. Or route into a non-epic stream (preserves trust_tier: untrusted_external)
python3 eos/epic.py intake triage INB-20261209-001 --action route --to-stream ideas --json

# 4. Or drop with rationale (recorded in ## History and negative memory for eos recall)
python3 eos/epic.py intake triage INB-20261209-001 --action drop --reason "Duplicate of S1-04" --json
```

[↑ Back to Top](#table-of-contents)

---

## 9. Related Documentation

- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** · **[Autopilot & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)**
- **[Email-to-Inbox Automation Guide](../../examples/integrations/inbox-email-pull-automation.md)** · **[Google Workspace Gemini Guide](../../examples/integrations/google-workspace-gemini-eos.md)**
- **[Cloudflare Email Worker](../../examples/integrations/cloudflare-email-to-eos-inbox/README.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
