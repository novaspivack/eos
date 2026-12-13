# Cloudflare Email Routing -> SwarmCNS™ Quarantined Inbox Bridge

Zero-server, zero-open-port bridge that routes vetted emails from your custom domain into SwarmCNS's quarantined **#1 Inbox** stream (`INB-YYYYMMDD-NNN.md`).

## Official Address Convention

Use the standardized plus-addressing convention across both Gmail and Cloudflare Email Routing:

- **Primary repository:** `<mailbox>+cns-inbox@<domain>` (for example `intake+cns-inbox@yourdomain.com`)
- **Multi-repo routing:** `<mailbox>+cns-inbox-<repo>@<domain>` (for example `intake+cns-inbox-eos@yourdomain.com`)
- **Two-Tier Public Support Front Door (`support_public_quarantined`):** Set `SUPPORT_PUBLIC_MODE = "support_public_quarantined"` and `SUPPORT_ADDRESSES = "support@yourdomain.com"` to quarantine public `support@<domain>` emails into private `#1 Inbox` with `source_visibility: private_email` and `trust_tier: untrusted_external` (while requiring HMAC-SHA256 + `300s` replay window and SPF/DKIM/DMARC verification via `X-SwarmCNS-Auth-Results`).

Keep separate domains or mailbox profiles for personal/research vs. organization/work repositories.

## Security Guarantees

1. **Edge sender allowlist & Two-Tier quarantine:** `ALLOWED_SENDERS` is fail-closed when empty for private `+cns-inbox` aliases; `SUPPORT_PUBLIC_MODE = "support_public_quarantined"` accepts `SUPPORT_ADDRESSES` strictly into quarantined private `#1 Inbox` (`source_visibility: private_email`, `trust_tier: untrusted_external`).
2. **Authentication gate:** Local sync enforces `Authentication-Results` / `X-SwarmCNS-Auth-Results` (`dkim=pass` AND (`spf=pass` OR `dmarc=pass`)).
3. **HTML & beacon stripping:** Drops `<script>`, `<style>`, `<img>` tracking pixels, `data:` URIs, and Markdown image beacons (`![...](...)`), capping body text at `<= 32 KiB`.
4. **Metadata-only attachments:** Binary attachments are hashed (`{filename, content_type, size_bytes, sha256}`) and never written to disk.
5. **HMAC-SHA256 + 300s replay window:** `github_dispatch` mode signs payloads with `X-SwarmCNS-Signature-256`, `X-SwarmCNS-Timestamp`, and `X-SwarmCNS-Nonce` (verified via constant-time comparison and `.eos-local/inbox_dedup.json`).
6. **Quarantine-only ingest:** Every dropped email becomes a `visibility: private`, `trust_tier: untrusted_external`, `quarantine: true`, `auto_dispatch: false` `INB-*` card that coding workers cannot auto-claim.

## Setup Steps

1. Copy the example config:

```bash
cp examples/integrations/cloudflare-email-to-cns-inbox/wrangler.toml.example wrangler.toml
```

2. Set secrets (for `github_dispatch` mode):

```bash
wrangler secret put CNS_INTAKE_HMAC_SECRET
wrangler secret put GITHUB_DISPATCH_TOKEN
```

3. Deploy the Email Routing worker:

```bash
wrangler deploy
```

4. In the Cloudflare Dashboard, route `<mailbox>+cns-inbox@<domain>` (or catch-all rules matching `+cns-inbox`) to the `eos-email-to-inbox-bridge` Worker.

5. Create your local `0o600` bridge config at `.eos-local/inbox_bridge.yaml` (gitignored):

```yaml
account_profile: personal
expected_recipient_alias: you+cns-inbox@yourdomain.com
support_mode: support_public_quarantined
support_addresses:
  - support@yourdomain.com
sender_allowlist:
  - agent@example.com
require_dkim_and_spf_or_dmarc: true
max_body_bytes: 32768
hmac_secret_env: CNS_INTAKE_HMAC_SECRET
replay_window_seconds: 300
```

6. Lock permissions to `0o600` and sync locally:

```bash
chmod 600 .eos-local/inbox_bridge.yaml
python3 framework/epic.py intake sync-email --from-json /path/to/messages.json
```
