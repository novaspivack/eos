---
id: IDE-26
title: "Reversible Card Archive & Trash Bin (Select-All + Human-Only Purge), Proactive/Reply Outbound Email Engine & Authenticated Owner Email-to-Chief-of-Staff Loop"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_030_V19/S3-02f"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, archive, trash, email, outbound-email, chief-of-staff, cos, inbox, dashboard, lean4, v1.9.1]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-26 — Reversible Card Archive & Trash Bin, Outbound Email Engine & Owner Email-to-CoS Loop

## Scope

Close four operational gaps surfaced during live `inbox@epicos.dev` dogfooding:

1. **Reversible Card Archive & Reversible Trash Bin (CLI, MCP & 14-Language Dashboard):**
   - **Archive:** Reversible `archive` / `unarchive` keeping completed/superseded cards out of active views while preserving full history.
   - **Trash:** Reversible soft-delete Trash bin (`trash` / `restore`) with Dashboard **Trash** view supporting **Select All**, **Restore Selected**, and **Explicit Human-Only Permanent Delete / Empty Trash** (unconditionally blocked for autonomous agents under `HUMAN_ONLY_CAPABILITIES`).
2. **Turnkey Local Email Watcher & Processing Confirmation (`eos intake init-local` + `watch-email`):**
   - Complete the local pull half of the `inbox@epicos.dev` / `+eos-inbox` bridge (`.eos-local/inbox_bridge.yaml` + opt-in local launchd/cron puller + Dashboard toast/Attention notification on new drops + duplicate detection).
3. **Proactive & Reply Outbound Email Engine (Multi-Backend, Policy/Human-Gated):**
   - Extend `v1.9.0`'s `INB-*` reply helper to support both replies AND proactive agent emails (status briefings, permission nudges, escalations to Owner; third-party emails strictly human-gated by default unless explicitly permitted within a bounded Decision-Mandate Agent scope + rate fuse + audit log + secret/PII scrubbing, supporting Cloudflare Email Sending / Resend / SMTP / Gmail).
4. **Always-Available Authenticated Owner Email-to-Chief-of-Staff (`CoS`) Loop:**
   - Enable the Owner to email their EOS Chief of Staff (strictly gated on SPF+DKIM+DMARC + exact `owner_emails` allowlist; untrusted senders ALWAYS quarantined to `#1 Inbox`!) for status reports, Q&A, or IDE-equivalent CoS actions and receive threaded email responses automatically.

## Acceptance

- Promoted directly into `EPIC_031_HRD/S2-07` (`EOS v1.9.1`) with Dashboard Archive/Trash UI (`S2-03`), formal Lean 4 proofs (`S4-01`), and end-to-end simulation/E2E (`S4-02`).

## Key facts

- Triggered directly by live dogfooding of `inbox@epicos.dev` on 2026-12-09 where Cloudflare Worker `eos-epicos-inbox-worker` accepted & forwarded the email to Gmail, while the local pull bridge wasn't configured yet and Archive/Trash, proactive email, and Email-to-CoS did not yet exist.

## History

- 2026-12-09 21:14 ET — created and immediately promoted (`status: moved`, `moved_to: EPIC_031_HRD/S2-07`) into `EPIC_031_HRD` (`EOS v1.9.1`).

## Remaining

- Tracked in `EPIC_031_HRD/S2-07`.
