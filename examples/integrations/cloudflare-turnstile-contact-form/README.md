# Cloudflare Turnstile Web Contact & Support Form -> EOS Quarantined `#1 Inbox`

Turnkey, zero-tracker, anti-bot human contact and support form that verifies submissions with **Cloudflare Turnstile** at the edge and dispatches signed `eos-intake-web` events into EOS's quarantined **`#1 Inbox`** stream (`INB-YYYYMMDD-NNN.md`).

Complements GitHub Issues/Discussions and email intake (`support@epicos.dev`) for public sites such as `epicos.dev`.

## Architecture & Security Guarantees

1. **Accessible static form (`index.html`):**
   - WCAG-clean semantic HTML with light/dark `prefers-color-scheme` support, skip link, explicit `<label>` bindings, `aria-live` / `role="alert"` status feedback, and strict client validation.
   - Five fixed categories: `Bug Report`, `Feature Request`, `Support`, `Security Disclosure`, `Partnership`.
   - Zero third-party analytics, cookies, or tracking pixels beyond the official Cloudflare Turnstile script (`https://challenges.cloudflare.com/turnstile/v0/api.js`).
2. **Hardened Cloudflare Worker (`worker.js`):**
   - **Server-side Turnstile verification:** `POST`s `cf-turnstile-response` + `TURNSTILE_SECRET_KEY` + `CF-Connecting-IP` to `https://challenges.cloudflare.com/turnstile/v0/siteverify`, requires `success === true`, enforces optional `ALLOWED_HOSTNAMES`, and rejects missing, empty, or reused tokens.
   - **CORS & origin allowlist:** Rejects disallowed `Origin` headers when `ALLOWED_ORIGINS` is configured.
   - **Per-IP rate limiting:** Sliding-window limiter (`RATE_LIMIT_MAX_REQUESTS` per `RATE_LIMIT_WINDOW_SECONDS`), backed by `RATE_LIMIT_KV` when bound or a bounded per-isolate `Map` fallback.
   - **Sanitization & `<= 32 KiB` body cap:** Rejects HTTP payloads above `MAX_REQUEST_BYTES` (`64 KiB`, `413`), strips `<script>`, `<style>`, `<iframe>`, `<svg>`, `<img>` pixels, Markdown beacons, `data:` / `javascript:` URIs, C0/C1/ANSI/BiDi control characters, and caps `body` at `<= 32768` UTF-8 bytes.
   - **HMAC-SHA256 signing & repo guard:** Validates `GITHUB_PRIVATE_REPO` against `^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$` and `GITHUB_PRIVATE_REPO_CONFIRMED === "true"`, signs `${timestamp}.${nonce}.${payload}` (`X-EOS-Signature` / `X-EOS-Signature-256`, `X-EOS-Timestamp`, `X-EOS-Nonce`), and dispatches `event_type: "eos-intake-web"` with `channel: "web_turnstile"`, `source_visibility: "private_email"`, `trust_tier: "untrusted_external"`, and `auto_dispatch: false`.
3. **Quarantined CI ingestion (`examples/ci/eos-intake-web.yml`):**
   - Runs in your private EOS repository on `repository_dispatch` (`types: [eos-intake-web]`), verifies the HMAC-SHA256 envelope via `eos_intake.verify_cloudflare_hmac_envelope`, enforces nonce replay dedup, and invokes `epic.py intake add --source-channel web_turnstile` so coding workers can never auto-claim untrusted submissions.

## Turnkey Deployment Guide (`epicos.dev` / Custom Domain)

> **Project Owner approval required:** Do not create Cloudflare Turnstile widgets, deploy Workers, or alter DNS/Pages routes on `epicos.dev` without explicit Project Owner approval.

### 1. Create a Turnstile Widget

In the Cloudflare Dashboard (**Turnstile -> Add Widget**):

- **Hostnames:** `epicos.dev`, `www.epicos.dev` (or your domain)
- **Widget Mode:** Managed (recommended)
- Copy the **Site Key** into `data-sitekey` in [`index.html`](index.html), and keep the **Secret Key** for `wrangler secret put TURNSTILE_SECRET_KEY`.

### 2. Configure the Worker

Copy the example Wrangler config and edit `[vars]`:

```bash
cp examples/integrations/cloudflare-turnstile-contact-form/wrangler.toml.example wrangler.toml
```

Set `GITHUB_PRIVATE_REPO` to your verified-private EOS repository (`owner/private-repo`), set `GITHUB_PRIVATE_REPO_CONFIRMED = "true"`, and configure `ALLOWED_ORIGINS` and `ALLOWED_HOSTNAMES` for your domain.

Optionally create two KV namespaces for cross-POP rate limiting and single-use token replay protection:

```bash
wrangler kv namespace create RATE_LIMIT_KV
wrangler kv namespace create TURNSTILE_USED_TOKENS
```

Add the returned namespace IDs to `wrangler.toml`, then store the three secrets (shared `EOS_INTAKE_HMAC_SECRET` must match your GitHub repository secret):

```bash
wrangler secret put TURNSTILE_SECRET_KEY
wrangler secret put EOS_INTAKE_HMAC_SECRET
wrangler secret put GITHUB_DISPATCH_TOKEN
```

### 3. Deploy Worker & Static Form

Deploy the Worker and mount it on `/api/contact` (or set `data-endpoint` in `index.html` to your Worker route):

```bash
wrangler deploy
```

Host `index.html` on Cloudflare Pages (for example `https://epicos.dev/contact`) with the Worker routed on `epicos.dev/api/contact`.

### 4. Enable the Private Repo CI Receiver

Copy the companion GitHub Actions workflow into your private EOS repository and configure the `EOS_INTAKE_HMAC_SECRET` repository secret:

```bash
cp examples/ci/eos-intake-web.yml .github/workflows/eos-intake-web.yml
```
