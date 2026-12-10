# EOS Community & Support Control Plane Handbook (Two-Tier `support@epicos.dev`, Email-to-CoS, `launchd` & Loopback HTTP MCP)

This handbook explains how open-source maintainers and solo founders operate EOS's **Two-Tier Community & Support Control Plane** — pairing a **Public GitHub Front Door** (`github_bridge`) with a **Private `support@epicos.dev` Back Office** (`support_public_quarantined`), **Owner Email-to-CoS (`eos_email_cos.py`)**, **physical outbound rate fuses (`eos_remote_transport.py`)**, **macOS `launchd` background watchers**, and a **hardened loopback Streamable-HTTP MCP server (`eos_mcp_http.py`)** with the **`owner_readonly`** profile.

## Table of Contents

1. [Two-Tier Community & Support Architecture](#1-two-tier-community--support-architecture)
2. [Zero-False-Positive Privacy (`PRIV-05`) & Ship-to-Notify](#2-zero-false-positive-privacy-priv-05--ship-to-notify)
3. [Public GitHub Front Door (`gh sync-community` & `intake sync-github`)](#3-public-github-front-door-gh-sync-community--intake-sync-github)
4. [Private `support@epicos.dev` Back Office & Cloudflare Email Worker](#4-private-supportepicosdev-back-office--cloudflare-email-worker)
5. [Outbound Reply Gate, `$0` Recall Drafts & Physical Rate Fuses](#5-outbound-reply-gate-0-recall-drafts--physical-rate-fuses)
6. [Owner Email-to-CoS & `launchd` Always-On Background Watchers](#6-owner-email-to-cos--launchd-always-on-background-watchers)
7. [Hardened Loopback HTTP MCP (`owner_readonly`) & Zero-Open-Port Tunnel](#7-hardened-loopback-http-mcp-owner_readonly--zero-open-port-tunnel)
8. [Related Documentation](#8-related-documentation)

---

## 1. Two-Tier Community & Support Architecture

Running an open-source project creates two fundamentally different inbound streams that must never mix into one unguarded queue:

- **Tier 1 — Public GitHub Front Door (`github_bridge`):** Public Issues, Discussions, and PR comments synced idempotently via `eos gh sync-community` / `eos intake sync-github` using conditional `ETag` / `If-Modified-Since` polling (`eos_remote_transport.py`).
- **Tier 2 — Private Support Back Office (`support@epicos.dev`):** Sensitive bug reports, vulnerability disclosures, license inquiries, and private customer emails routed via `support_public_quarantined` into **gitignored** local `#1 Inbox` (`INB-*`) cards — never committed to Git and never surfaced in public exports.

| Surface | Visibility | Trust Tier | Default Transport |
| :--- | :--- | :--- | :--- |
| **GitHub Issues / Discussions** | Public | `untrusted_external` (bot-filtered, fenced) | `api.github.com` HTTPS allowlist + conditional `ETag` |
| **`support@epicos.dev` Support Emails** | **Strictly Private** (gitignored) | `untrusted_external` (`support_public_quarantined`) | Cloudflare Email Worker (`HMAC-SHA256`) or local `.eml`/`.mbox` |
| **Owner Email-to-CoS Commands** | **Strictly Private** (local only) | Authenticated Owner (`SPF`+`DKIM`+`DMARC`+allowlist) | Local pull / `launchd` watcher (`eos_email_cos.py`) |

[↑ Back to Top](#table-of-contents)

---

## 2. Zero-False-Positive Privacy (`PRIV-05`) & Ship-to-Notify

When promoting a private support email or community inquiry into a public engineering fix, EOS prevents accidental PII leaks through **two mechanical invariants**:

### `PRIV-05` Privacy Guardrails (`framework/eos_privacy.py`)

`epic.py check-privacy --strict` and Doctor **`DOC-19`** enforce `PRIV-05` across all Git-tracked and staged files — failing closed if private-department policies or raw contact metadata (`private_email`, `sender_email`, `reply_to`) appear inside tracked repository files while keeping normal public docs and code free of false positives.

### Ship-to-Notify Zero-PII Linkage (`promoted_from`)

When a maintainer promotes a private support card (`INB-20261209-001`) into a public engineering card (`BUG-14` or `S2-03`):

1. **Zero PII copied to Git:** The public card records **only** `promoted_from: INB-20261209-001` — never the sender's email, name, headers, or raw message body.
2. **Local Ship-to-Notify lookup:** When `BUG-14` finishes and ships, the maintainer's local machine resolves `promoted_from` back to the private `#1 Inbox` entry, checks `eos recall` for related context, and generates a local draft thank-you/resolution reply (`eos intake reply-draft`) awaiting explicit human approval before any send.

[↑ Back to Top](#table-of-contents)

---

## 3. Public GitHub Front Door (`gh sync-community` & `intake sync-github`)

Enable `--with-module github_bridge` to ingest GitHub Issues, Discussions, and PR comments cleanly without burning quota or risking injection:

- **Bot & Self-Comment Filtering:** Filters automated bot logins (`--bot-logins`) and preserves `<untrusted_external>` XML fencing on all community-authored text.
- **Conditional `ETag` Cursors:** Persists `ETag` and `If-Modified-Since` cursors inside `0o600` `.eos-local/remote_cursors.json` so `304 Not Modified` polls cost zero rate-limit quota.
- **Allowlisted HTTPS Only:** `eos_remote_transport.py` permits only `ALLOWED_REMOTE_HOSTS` (`api.github.com`, `api.cloudflare.com`, `api.resend.com`), validates resolved IPs against private/loopback/link-local/metadata ranges to block SSRF, rejects URL-embedded credentials, and strips secrets from all error messages.

```sh
# 1. Preview community GitHub sync from a saved webhook/API payload or live bridge
python3 eos/epic.py gh sync-community --owner-repo octocat/myrepo --dry-run --json

# 2. Ingest GitHub community events into quarantined #1 Inbox (or dry-run)
python3 eos/epic.py intake sync-github --repo-slug octocat/myrepo --max-items 25 --dry-run --json
```

[↑ Back to Top](#table-of-contents)

---

## 4. Private `support@epicos.dev` Back Office & Cloudflare Email Worker

To run a public open-source repo with a private support channel (`support@epicos.dev`) that never leaks to GitHub or forks:

1. **Bootstrap local & Cloudflare edge configs:** Run `eos intake init-local` to write gitignored `0o600` `.eos-local/inbox_bridge.yaml` (defaulting `support_mode: support_public_quarantined`) and `eos intake init-cloudflare` to generate your Cloudflare Email Routing Worker summary and verification checklist.
2. **Edge HTML & beacon stripping + HMAC:** The Cloudflare Worker ([examples/integrations/cloudflare-email-to-eos-inbox/](../../examples/integrations/cloudflare-email-to-eos-inbox/README.md)) strips HTML tracking pixels and signs payloads with `HMAC-SHA256` (`<= 300s` replay window).
3. **Quarantined local landing:** Verified support drops create private `INB-*` cards (`trust_tier: untrusted_external`, `auto_dispatch: false`) and emit metadata-only `<untrusted_intake_notice>` board pings — never exposing PII in Git or public portals.

```sh
# 1. Initialize local bridge config with support_public_quarantined isolation
python3 eos/epic.py intake init-local --owner-email owner@example.com --inbox-address support@epicos.dev --expected-repo-slug myorg/myrepo

# 2. Generate Cloudflare Email Routing setup plan for your support domain
python3 eos/epic.py intake init-cloudflare --domain epicos.dev --support support@epicos.dev --slug myorg/myrepo --json

# 3. Sync inbound .eml / .mbox / JSON support drops locally
python3 eos/epic.py intake sync-email --from-json support-batch.json --dry-run --json
```

[↑ Back to Top](#table-of-contents)

---

## 5. Outbound Reply Gate, `$0` Recall Drafts & Physical Rate Fuses

EOS **never sends autonomous outbound emails or public GitHub replies**. Every external reply passes through `evaluate_outbound_reply_gate()` (`OutboundReplyGateMatrix.lean`):

- **Draft-First `$0` Recall Replies:** `eos intake reply-draft <INB-ID>` searches local `eos recall` (with `exclude_private=True` on public channels!) to assemble a grounded draft response without calling any paid LLM API.
- **TOCTOU Hash Binding & Human Approval:** Live sends (`eos intake reply-send <DRAFT-ID> --toctou-hash <SHA256> --human-approved`) require a local human CLI invocation matching the exact reviewed draft hash. Both `eos_intake_reply_send` and `eos_github_reply_send` are unconditionally blocked across all 5 MCP profiles via `HUMAN_ONLY_ESCAPE_TOOLS`.
- **Physical Rate Fuses (`eos_remote_transport.py`):** Per-channel rate-limit and idempotency fuses stored in `0o600` `.eos-local/remote_fuse.json` plus an append-only `.eos-local/external_effects_ledger.jsonl` prevent burst spam or duplicate sends even if a script retries.

```sh
# 1. Draft a reply grounded in local recall (zero LLM cost, zero network send)
python3 eos/epic.py intake reply-draft INB-20261209-001 --json

# 2. Preview outbound reply gate without sending (--dry-run)
python3 eos/epic.py intake reply-send DRAFT-001 --toctou-hash <sha256> --human-approved --dry-run --json
```

[↑ Back to Top](#table-of-contents)

---

## 6. Owner Email-to-CoS & `launchd` Always-On Background Watchers

### Owner Email-to-CoS (`framework/eos_email_cos.py`)

Founders away from their IDE can email status checks or directives directly to their private CoS inbox (`OwnerEmailCosGateMatrix.lean`):

- **Triple Email Auth:** Enforces `SPF=pass`, `DKIM=pass`, `DMARC=pass`, sender allowlist (`owner_emails`), loop/auto-responder header detection (`Auto-Submitted`, `Precedence: bulk`), and SHA-256 deduplication.
- **Read-Only Default & Bounded Writes:** Replies summarize live repo status or queue Owner Inbox directives without ever executing `HUMAN_ONLY_ESCAPE_TOOLS` or leaking private cards into public channels.

### macOS `launchd` Background Services (`service install-launchd`)

Keep your email watcher and loopback HTTP MCP server alive automatically on macOS without third-party process managers:

```sh
# Preview macOS LaunchAgent plists (dry-run writes nothing to ~/Library/LaunchAgents)
python3 eos/epic.py service install-launchd --dry-run --port 8768 --json

# Preview email watcher LaunchAgent alongside optional Cloudflare Tunnel recipe
python3 eos/epic.py intake watch-email --install-launchd --dry-run --port 8768 --json
```

[↑ Back to Top](#table-of-contents)

---

## 7. Hardened Loopback HTTP MCP (`owner_readonly`) & Zero-Open-Port Tunnel

When connecting a remote personal assistant (such as an always-on Chief of Staff hub or mobile relay) to your workstation, use EOS's hardened **loopback Streamable-HTTP MCP server** (`framework/eos_mcp_http.py`, `McpHttpAuthGateMatrix.lean`) behind a zero-open-port **Cloudflare Tunnel**:

- **Strict Loopback Binding:** `is_loopback_bind_host()` unconditionally refuses `0.0.0.0`, `::`, LAN IPs, and non-loopback hosts — accepting only `127.0.0.1`, `::1`, or `localhost`.
- **Hashed `0o600` Bearer Tokens & Audit Log:** Tokens are stored strictly as SHA-256 digests + 12-char fingerprints in `0o600` `.eos-local/mcp_http_tokens.json` (verified with `hmac.compare_digest` and `O_NOFOLLOW`), guarded by per-token rolling rate limiting (`60 req/min` default, `HTTP 429`) and an append-only `.eos-local/mcp_http_audit.jsonl` log.
- **`owner_readonly` Profile (`25` tools):** Exposes all `25` read-tier tools plus authorized private-stream read access (`eos://` resources) for the authenticated owner — while **still enforcing zero writes and zero `HUMAN_ONLY_ESCAPE_TOOLS`**.

| MCP Profile | Tools | Private Streams | Intended Use |
| :--- | :--- | :--- | :--- |
| **`readonly`** | `25` (`read` tier) | Excluded (`exclude_private=True`) | Safe read-only dashboards, CI inspection, and public/shared assistants |
| **`owner_readonly`** | `25` (`read` tier) | Allowed (owner opt-in) | Personal owner remote read-only CoS over loopback HTTP + Cloudflare Tunnel |
| **`inbox_only`** | `1` (`eos_intake_add`) | Write-only quarantine | Blind external intake bots and email bridges |
| **`cos`** *(default)* | `51` (`read` + `inbox_intake` + `cos_write`) | Allowed (owner opt-in) | Interactive Chief of Staff steering, carding, Pause/Resume, and rollback previews |
| **`full`** | `53` (all non-escape tools) | Allowed (owner opt-in) | Trusted coding agents claiming and releasing cards (`HUMAN_ONLY_ESCAPE_TOOLS` still denied) |

```sh
# Serve hardened loopback Streamable-HTTP MCP with owner_readonly profile
python3 eos/epic.py mcp serve --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly --rate-limit 60
```

[↑ Back to Top](#table-of-contents)

---

## 8. Related Documentation

- **[Inbox Triage & Dual Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)** — Stream #1 `Inbox` (`INB-*`), Gmail plus-addressing, and `$0` `--watch-inbox` polling.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — All `60` MCP tools, `5` profiles, `8` `eos://` resources, and `16` client presets.
- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — Layer `0.5` AI Constitution, Policy Studio, Autopilot v2, and Causal Decision Rollback.
- **[Security Model](../../SECURITY.md)** — `support@epicos.dev` vulnerability contact, `PRIV-05`, and HTTP MCP defenses.

[↑ Back to Top](#table-of-contents)
