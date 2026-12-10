---
id: IDE-27
title: "Cloudflare Turnstile Web Contact & Support Form (epicos.dev + Reusable examples/integrations/cloudflare-turnstile-contact-form/ Recipe)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_031_HRD/S2-05"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, cloudflare, turnstile, captcha, contact-form, support, inbox, security, v1.9.1]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-27 — Cloudflare Turnstile Web Contact & Support Form

## Scope

Ship a lightweight, reusable, anti-bot **Web Contact & Support Form** protected by **Cloudflare Turnstile** (free invisible/managed human verification, zero Google reCAPTCHA tracking) feeding directly into EOS's quarantined `#1 Inbox` (`source_visibility: private_email`, `trust_tier: untrusted_external`, `auto_dispatch: false`):

1. **Reusable Turnkey Template (`examples/integrations/cloudflare-turnstile-contact-form/`):**
   - Clean static HTML contact form (Name, Email, Category: Bug / Feature / Support / Security / Partnership, Message, Cloudflare Turnstile widget).
   - Cloudflare Worker backend performing server-side Turnstile `siteverify`, per-IP rate limiting, `<= 32 KiB` body cap, HTML/script stripping, HMAC-SHA256 signing, and routing into the same EOS `#1 Inbox` pipeline as `support@epicos.dev`.
2. **Dual-Door Human vs. Agent Guidance (`docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md`):**
   - Clearly document the 3 public/private intake doors: (1) GitHub Issues & Discussions (humans + coding agents), (2) `support@epicos.dev` (private email with SPF/DKIM/DMARC + edge rate limits + quarantine), and (3) Turnstile Web Contact Form (human web visitors, zero bot spam) — plus allowlisted `inbox@epicos.dev` / `inbox_only` MCP for trusted partner agents.

## Acceptance

- Promoted into `EPIC_031_HRD/S2-05` (`EOS v1.9.1`) with unit/contract tests for Turnstile `siteverify` pass/fail, rate limiting, and HMAC signing.

## Key facts

- Turnstile-protected static contact form + Cloudflare Worker feeding `#1 Inbox` (`untrusted_external`); promoted to `EPIC_031_HRD/S2-05`.

## History

- 2026-12-09 21:23 ET — created and promoted (`status: moved`, `moved_to: EPIC_031_HRD/S2-05`) into `EPIC_031_HRD` (`EOS v1.9.1`).

## Remaining

- Tracked in `EPIC_031_HRD/S2-05`.
