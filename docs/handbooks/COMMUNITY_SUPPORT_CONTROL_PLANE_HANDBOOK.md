# SwarmCNS™ Community & Support Control Plane Handbook (Two-Tier `support@swarmcns.ai`, Email-to-CoS, `launchd` & Loopback HTTP MCP)

Operate SwarmCNS's **Two-Tier Community & Support Control Plane** — pairing a **Public GitHub Front Door** with a **Private `support@swarmcns.ai` Back Office**, **Owner Email-to-CoS**, **physical outbound rate fuses**, **background watchers**, and a **hardened loopback Streamable-HTTP MCP server** with the `owner_readonly` profile. This handbook serves open-source maintainers, solo founders, and security-conscious operators managing public community threads alongside strictly private support emails.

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

SwarmCNS's **Community & Support Control Plane** lets an open-source repository or founder-led product receive public GitHub community traffic and private support emails (`support@swarmcns.ai`) inside one workflow—without leaking customer PII into Git history or letting an AI agent send unapproved external replies.

### What Problem It Solves

Running an open-source project creates two fundamentally different inbound streams that must never mix into one unguarded queue:

- **Public community feedback** (GitHub Issues, Discussions, and PR comments) should become visible engineering cards, yet remain fenced against prompt injection and bot spam.
- **Private support & security reports** (emails to `support@swarmcns.ai`) contain sender addresses, private stack traces, and vulnerability details that must stay strictly local and gitignored—even when you promote the underlying fix into a public bug card.
- **Founder away-from-desk steering** needs authenticated Owner Email-to-CoS commands and read-only remote MCP access over loopback HTTP without opening inbound firewall ports or exposing write escapes.

### Who It Is For

- **Open-source maintainers** who want a public GitHub issue/discussion front door paired with a private support back office (`support@swarmcns.ai`).
- **Solo founders** checking project health or dropping directives via authenticated Owner emails while away from their IDE.
- **Security engineers** enforcing zero-PII Git hygiene (`PRIV-05`), TOCTOU-bound human approval on outbound replies, and physical send rate limits.

### Key Mental Model & Non-Destructive Defaults

- **Quarantined intake by default:** Both GitHub community events and support emails enter gitignored local `#1 Inbox` (`INB-*`) cards marked `untrusted_external` with `auto_dispatch: false`.
- **Zero-PII `promoted_from` bridge:** Promoting a private support report into a public bug card stores only the opaque reference ID (`promoted_from: INB-20261209-001`) in Git—never emails, names, or message bodies.
- **Draft-only `$0` replies:** Agents can assemble grounded `$0` recall draft replies (`cns intake reply-draft`), but live sending requires a human running `cns intake reply-send` locally with the exact reviewed draft SHA-256 hash.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | How the Control Plane Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **OSS Maintainer Triaging Private Bug Email** | User emails a stack trace and customer domain to `support@swarmcns.ai` | Cloudflare Worker strips tracking pixels, signs with `HMAC-SHA256`, and lands a quarantined `INB-*` card locally | Maintainer promotes a clean `BUG-14` card (`promoted_from: INB-...`) with zero PII committed to Git |
| **Maintainer Closing the Loop ("Ship-to-Notify")** | Public fix `BUG-14` merges and ships | `cns intake reply-draft` resolves `promoted_from` back to the private `#1 Inbox` entry and drafts a `$0` recall reply | Maintainer reviews the draft and sends it via `cns intake reply-send --toctou-hash ... --human-approved` |
| **Community Repo Syncing GitHub Discussions** | Active Issues and Discussions accumulate on GitHub | `cns gh sync-community` polls `api.github.com` with conditional `ETag` / `If-Modified-Since` cursors | `304 Not Modified` polls consume zero rate-limit quota while bot spam is filtered and fenced |
| **Founder Traveling Without Laptop IDE** | Emails a status question from personal phone | `cns_email_cos.py` checks `SPF`+`DKIM`+`DMARC`, sender allowlist, and loop headers | Founder gets a read-only summary or queues an Owner Inbox directive safely |
| **Remote CoS Assistant Over Cloudflare Tunnel** | Always-on personal hub queries workstation repo | `cns mcp serve --transport http --profile owner_readonly` binds strictly to `127.0.0.1` with SHA-256 bearer tokens | Owner private streams are readable remotely while all write tools and human escapes stay disabled |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: From Private Support Email to Public Fix and Human-Approved Ship-to-Notify Reply

1. **Private support drop lands in `#1 Inbox`:** A developer emails `support@swarmcns.ai` about a symlink edge case on Windows. Your Cloudflare Email Worker strips HTML tracking beacons, signs the payload with `HMAC-SHA256`, and drops a quarantined local card `INB-20261209-001` (`trust_tier: untrusted_external`, `auto_dispatch: false`). A metadata-only `<untrusted_intake_notice>` ping appears on the Cross-Session Board without copying any sender PII.
2. **Zero-PII promotion to public engineering card:** You promote `INB-20261209-001` into a public engineering card `BUG-14` (`promoted_from: INB-20261209-001`). Running `epic.py check-privacy --strict` passes cleanly (`PRIV-05`) because neither the sender's address nor raw email body exists in Git-tracked files.
3. **Fix ships and Ship-to-Notify drafts a `$0` reply:** Once `BUG-14` is verified and merged, you run `cns intake reply-draft BUG-14 --json`. SwarmCNS resolves `promoted_from` locally, pulls public fix references via `cns recall` (`exclude_private=True`), and writes draft `DRF-20261209-001` with a canonical `toctou_hash` to `0o600` `.cns-local/intake_reply_drafts.json`—without calling any paid LLM or sending anything externally.
4. **TOCTOU-bound human send:** After reviewing the draft text, you run `cns intake reply-send DRF-20261209-001 --toctou-hash <sha256> --human-approved`, passing physical rate fuses and logging an entry in `.cns-local/external_effects_ledger.jsonl`.

```text
[intake] support@swarmcns.ai -> INB-20261209-001 (quarantined, gitignored)
[promote] INB-20261209-001 -> BUG-14 (promoted_from only; PRIV-05 clean)
[reply-draft] BUG-14 -> DRF-20261209-001 (toctou_hash=sha256:..., recall_citations=2, cost=$0.00)
[reply-send] DRF-20261209-001 -> sent (rate_fuse=ok, ledger=.cns-local/external_effects_ledger.jsonl)
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Initialize Local Bridge Isolation & Cloudflare Email Routing

Bootstrap your gitignored `0o600` bridge configuration (`support_mode: support_public_quarantined`) and generate the Cloudflare Email Routing checklist:

```sh
# 1. Initialize local bridge config with support_public_quarantined isolation
python3 cns/epic.py intake init-local --owner-email owner@example.com --inbox-address support@swarmcns.ai --expected-repo-slug myorg/myrepo

# 2. Generate Cloudflare Email Routing setup plan for your support domain
python3 cns/epic.py intake init-cloudflare --domain swarmcns.ai --support support@swarmcns.ai --slug myorg/myrepo --json

# 3. Preview syncing inbound .eml / .mbox / JSON support drops locally
python3 cns/epic.py intake sync-email --from-json support-batch.json --dry-run --json
```

### Step 2: Sync the Public GitHub Front Door

Enable `--with-module github_bridge` when installing or upgrading SwarmCNS, then preview GitHub community ingestion without burning rate-limit quota:

```sh
# 1. Preview community GitHub sync from a saved webhook/API payload or live bridge
python3 cns/epic.py gh sync-community --owner-repo octocat/myrepo --dry-run --json

# 2. Ingest GitHub community events into quarantined #1 Inbox (or dry-run)
python3 cns/epic.py intake sync-github --repo-slug octocat/myrepo --max-items 25 --dry-run --json
```

### Step 3: Draft `$0` Recall Replies and Gate Live Sends

Assemble a recall-grounded reply draft locally, inspect the output (`draft_id`, `toctou_hash`, `body`, `recall_citations`), and preview or approve sending from your local terminal:

```sh
# 1. Draft a reply grounded in local recall (zero LLM cost, zero network send)
python3 cns/epic.py intake reply-draft INB-20261209-001 --json

# 2. Preview outbound reply gate without sending (--dry-run)
python3 cns/epic.py intake reply-send DRF-20261209-001 --toctou-hash <sha256> --human-approved --dry-run --json
```

Example `reply-draft --json` output structure:

```json
{
  "ok": true,
  "draft": {
    "draft_id": "DRF-20261209-001",
    "card_id": "BUG-14",
    "promoted_from": "INB-20261209-001",
    "channel": "email",
    "visibility": "private",
    "toctou_hash": "sha256:...",
    "recall_citations": [],
    "status": "draft"
  }
}
```

### Step 4: Start Background Watchers & Loopback HTTP MCP (`owner_readonly`)

On macOS, preview `launchd` agents with `service install-launchd` (for Linux `systemd --user` or Windows Task Scheduler, use cross-platform `cns service install` documented in the [Background Services & Auto-Start Handbook](BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)), and launch the hardened loopback HTTP MCP server:

```sh
# 1. Preview macOS LaunchAgent plists (dry-run writes nothing to ~/Library/LaunchAgents)
python3 cns/epic.py service install-launchd --dry-run --port 8768 --json

# 2. Preview email watcher LaunchAgent alongside optional Cloudflare Tunnel recipe
python3 cns/epic.py intake watch-email --install-launchd --dry-run --port 8768 --json

# 3. Serve hardened loopback Streamable-HTTP MCP with owner_readonly profile
python3 cns/epic.py mcp serve --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly --rate-limit 60
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Two-Tier Community & Support Architecture

SwarmCNS separates public community collaboration from private support handling across three distinct trust tiers:

| Surface | Visibility | Trust Tier | Default Transport |
| :--- | :--- | :--- | :--- |
| **GitHub Issues / Discussions** | Public | `untrusted_external` (bot-filtered, fenced) | `api.github.com` HTTPS allowlist + conditional `ETag` |
| **`support@swarmcns.ai` Support Emails** | **Strictly Private** (gitignored) | `untrusted_external` (`support_public_quarantined`) | Cloudflare Email Worker (`HMAC-SHA256`) or local `.eml`/`.mbox` |
| **Owner Email-to-CoS Commands** | **Strictly Private** (local only) | Authenticated Owner (`SPF`+`DKIM`+`DMARC`+allowlist) | Local pull / `launchd` watcher (`cns_email_cos.py`) |

- **Tier 1 — Public GitHub Front Door (`github_bridge`):** Public Issues, Discussions, and PR comments synced idempotently via `cns gh sync-community` / `cns intake sync-github` using conditional `ETag` / `If-Modified-Since` polling (`cns_remote_transport.py`).
- **Tier 2 — Private Support Back Office (`support@swarmcns.ai`):** Sensitive bug reports, vulnerability disclosures, license inquiries, and private customer emails routed via `support_public_quarantined` into **gitignored** local `#1 Inbox` (`INB-*`) cards — never committed to Git and never surfaced in public exports.

### Zero-False-Positive Privacy (`PRIV-05`) & Ship-to-Notify

When promoting a private support email or community inquiry into a public engineering fix, SwarmCNS prevents accidental PII leaks through **two mechanical invariants**:

#### `PRIV-05` Privacy Guardrails (`framework/cns_privacy.py`)

`epic.py check-privacy --strict` and Doctor **`DOC-19`** enforce `PRIV-05` across all Git-tracked and staged files — failing closed if private-department policies or raw contact metadata (`private_email`, `sender_email`, `reply_to`) appear inside tracked repository files while keeping normal public docs and code free of false positives.

#### Ship-to-Notify Zero-PII Linkage (`promoted_from`)

When a maintainer promotes a private support card (`INB-20261209-001`) into a public engineering card (`BUG-14` or `S2-03`):

1. **Zero PII copied to Git:** The public card records **only** `promoted_from: INB-20261209-001` — never the sender's email, name, headers, or raw message body.
2. **Local Ship-to-Notify lookup:** When `BUG-14` finishes and ships, the maintainer's local machine resolves `promoted_from` back to the private `#1 Inbox` entry, checks `cns recall` for related context, and generates a local draft thank-you/resolution reply (`cns intake reply-draft`) awaiting explicit human approval before any send.

### Public GitHub Front Door & Remote Transport Hardening

Enabling `--with-module github_bridge` ingests GitHub Issues, Discussions, and PR comments with three built-in defenses:

- **Bot & Self-Comment Filtering:** Filters automated bot logins (`--bot-logins`) and preserves `<untrusted_external>` XML fencing on all community-authored text.
- **Conditional `ETag` Cursors:** Persists `ETag` and `If-Modified-Since` cursors inside `0o600` `.cns-local/remote_cursors.json` so `304 Not Modified` polls cost zero rate-limit quota.
- **Allowlisted HTTPS Only:** `cns_remote_transport.py` permits only `ALLOWED_REMOTE_HOSTS` (`api.github.com`, `api.cloudflare.com`, `api.resend.com`), validates resolved IPs against private/loopback/link-local/metadata ranges to block SSRF, rejects URL-embedded credentials, and strips secrets from all error messages.

### Private `support@swarmcns.ai` Back Office & Cloudflare Email Worker

To run a public open-source repo with a private support channel (`support@swarmcns.ai`) that never leaks to GitHub or forks:

1. **Bootstrap local & Cloudflare edge configs:** Run `cns intake init-local` to write gitignored `0o600` `.cns-local/inbox_bridge.yaml` (defaulting `support_mode: support_public_quarantined`) and `cns intake init-cloudflare` to generate your Cloudflare Email Routing Worker summary and verification checklist.
2. **Edge HTML & beacon stripping + HMAC:** The Cloudflare Worker ([examples/integrations/cloudflare-email-to-cns-inbox/](../../examples/integrations/cloudflare-email-to-cns-inbox/README.md)) strips HTML tracking pixels and signs payloads with `HMAC-SHA256` (`<= 300s` replay window).
3. **Quarantined local landing:** Verified support drops create private `INB-*` cards (`trust_tier: untrusted_external`, `auto_dispatch: false`) and emit metadata-only `<untrusted_intake_notice>` board pings — never exposing PII in Git or public portals.

### Outbound Reply Gate, `$0` Recall Drafts & Physical Rate Fuses

SwarmCNS **never sends autonomous outbound emails or public GitHub replies**. Every external reply passes through `evaluate_outbound_reply_gate()` (`OutboundReplyGateMatrix.lean`):

- **Draft-First `$0` Recall Replies:** `cns intake reply-draft <INB-ID>` searches local `cns recall` (with `exclude_private=True` on public channels) to assemble a grounded draft response in `0o600` `.cns-local/intake_reply_drafts.json` without calling any paid LLM API.
- **TOCTOU Hash Binding & Human Approval:** Live sends (`cns intake reply-send <DRAFT-ID> --toctou-hash <SHA256> --human-approved`) require a local human CLI invocation matching the exact reviewed draft hash. Both `cns_intake_reply_send` and `cns_github_reply_send` are unconditionally blocked across all 5 MCP profiles via `HUMAN_ONLY_ESCAPE_TOOLS`.
- **Physical Rate Fuses (`cns_remote_transport.py`):** Per-channel rate-limit and idempotency fuses stored in `0o600` `.cns-local/remote_fuse.json` plus an append-only `.cns-local/external_effects_ledger.jsonl` prevent burst spam or duplicate sends even if a script retries.

### Owner Email-to-CoS & Background Watchers

#### Owner Email-to-CoS (`framework/cns_email_cos.py`)

Founders away from their IDE can email status checks or directives directly to their private CoS inbox (`OwnerEmailCosGateMatrix.lean`):

- **Triple Email Auth:** Enforces `SPF=pass`, `DKIM=pass`, `DMARC=pass`, sender allowlist (`owner_emails`), loop/auto-responder header detection (`Auto-Submitted`, `Precedence: bulk`), and SHA-256 deduplication.
- **Read-Only Default & Bounded Writes:** Replies summarize live repo status or queue Owner Inbox directives without ever executing `HUMAN_ONLY_ESCAPE_TOOLS` or leaking private cards into public channels.

#### Background Service Watchers

On macOS, `cns service install-launchd` and `cns intake watch-email --install-launchd` configure non-root `launchd` agents under `~/Library/LaunchAgents/`. Note that `service install-launchd` is macOS-specific; on Linux (`systemd --user`) and Windows (Task Scheduler XML), use the cross-platform `cns service render|install|status|uninstall` workflow.

### Hardened Loopback HTTP MCP (`owner_readonly`) & Zero-Open-Port Tunnel

When connecting a remote personal assistant (such as an always-on Chief of Staff hub or mobile relay) to your workstation, use SwarmCNS's hardened **loopback Streamable-HTTP MCP server** (`framework/cns_mcp_http.py`, `McpHttpAuthGateMatrix.lean`) behind a zero-open-port **Cloudflare Tunnel**:

- **Strict Loopback Binding:** `is_loopback_bind_host()` unconditionally refuses `0.0.0.0`, `::`, LAN IPs, and non-loopback hosts — accepting only `127.0.0.1`, `::1`, or `localhost`.
- **Hashed `0o600` Bearer Tokens & Audit Log:** Tokens are stored strictly as SHA-256 digests + 12-char fingerprints in `0o600` `.cns-local/mcp_http_tokens.json` (verified with `hmac.compare_digest` and `O_NOFOLLOW`), guarded by per-token rolling rate limiting (`60 req/min` default, `HTTP 429`) and an append-only `.cns-local/mcp_http_audit.jsonl` log.
- **`owner_readonly` Profile (`33` tools):** Exposes all `33` read-tier tools plus authorized private-stream read access (`cns://` resources) for the authenticated owner — while **still enforcing zero writes and zero `HUMAN_ONLY_ESCAPE_TOOLS`**.

| MCP Profile | Tools | Private Streams | Intended Use |
| :--- | :--- | :--- | :--- |
| **`readonly`** | `33` (`read` tier) | Excluded (`exclude_private=True`) | Safe read-only dashboards, CI inspection, and public/shared assistants |
| **`owner_readonly`** | `33` (`read` tier) | Allowed (owner opt-in) | Personal owner remote read-only CoS over loopback HTTP + Cloudflare Tunnel |
| **`inbox_only`** | `2` (`cns_intake_add` + creator-scoped `cns_intake_resolve`) | Write-only quarantine | Blind external intake bots and email bridges |
| **`core`** *(default)* | `20` (`CORE_PROFILE_TOOLS`) | Allowed (owner opt-in) | Compact high-signal coding/swarm surface (`10` read + `2` intake + `6` CoS write + `2` claim/release) |
| **`cos`** | `68` (`read` + `inbox_intake` + `cos_write`) | Allowed (owner opt-in) | Interactive Chief of Staff steering, carding, Pause/Resume, and rollback previews |
| **`full`** | `70` (all non-escape tools) | Allowed (owner opt-in) | Trusted coding agents claiming and releasing cards (`HUMAN_ONLY_ESCAPE_TOOLS` still denied) |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Inbox Triage & Dual Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) — Stream #1 `Inbox` (`INB-*`), Gmail plus-addressing, and `$0` `--watch-inbox` polling
- [Background Services & Auto-Start Handbook](BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) — Cross-platform `cns service` (`launchd`, `systemd --user`, Windows Task Scheduler) and sleep/wake catch-up
- [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) — All `70` MCP tools, `6` profiles, `8` `cns://` resources, and `16` client presets
- [Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) — Layer `0.5` AI Constitution, Policy Studio, Autopilot v2, and Causal Decision Rollback
- [Security Model](../../SECURITY.md) — `support@swarmcns.ai` vulnerability contact, `PRIV-05`, and HTTP MCP defenses

[↑ Back to Top](#table-of-contents)
