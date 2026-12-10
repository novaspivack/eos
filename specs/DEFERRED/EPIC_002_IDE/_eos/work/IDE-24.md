---
id: IDE-24
title: "Human-in-the-Loop Interactive Permission/Login Wait (epic.py wait-human), Wall-Clock Pause, Reminder Nudges & Desktop-vs-Cloud Capability Preflight"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_030_V19/S3-02d"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, human-in-the-loop, permissions, ide-sandbox, cloud-vm, webhooks, reflex, dashboard, lean4, v1.9.1]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-24 — Human-in-the-Loop Interactive Permission/Login Wait & Desktop-vs-Cloud Preflight

## Scope

Eliminate silent permission-timeout degradation, false stale-claim reclaims during human waits, wall-clock budget penalties while waiting on humans, and desktop-IDE vs. headless-cloud capability mismatches:

1. **First-Class `epic.py wait-human` & Anti-Silent-Degradation Protocol:** Transition blocked cards to `status: blocked` + `awaiting: owner` + `awaiting_kind: permission|login|external_access|manual_action` (with MCP `eos_request_human_permission`), strictly blocking dependent cards while allowing unrelated DAG work to continue.
2. **False-Stall Exemption & Wall-Clock Pause (`human_wait_paused`):** Exempt `waiting_for_human` cards from stale-claim auto-reclaim in `assess_card_liveness()` and exclude human-wait intervals from `max_wall_minutes` budget checks.
3. **Active Multi-Channel Escalation & Deduplicated Reminder Nudge:** Write `OWNER_INBOX.md`, surface Dashboard `Attention` (`🔐 Permission / Login Needed` + 1-Click **"Granted — Resume Card"** across all 14 locales), emit `human_permission_required` outbound webhook, and fire one deduplicated `$0` Reflex reminder after configurable threshold (default `10–15m`).
4. **Execution Environment & Capability Preflight (`local_ide | cloud_vm | headless_ci`):** Declare optional `requires_capabilities` on cards so headless cloud VMs fail fast / route cleanly before wasting tokens on desktop-only browser logins or local Keychain prompts.

## Acceptance

- Promoted directly into `EPIC_031_HRD/S2-05` (`EOS v1.9.1`) with formal Lean 4 proofs (`S4-01`), stress simulation (`S4-02`), and 14-language Dashboard UI (`S2-03`).

## Key facts

- Promoted immediately into `EPIC_031_HRD` (`v1.9.1`) per Project Owner ruling so these failure modes are solved and put through Pass 2 hardening & shakeout in `v1.9.1`.

## History

- 2026-12-09 20:46 ET — created and immediately promoted (`status: moved`, `moved_to: EPIC_031_HRD/S2-05`) into `EPIC_031_HRD` (`EOS v1.9.1`).

## Remaining

- Tracked in `EPIC_031_HRD/S2-05`.
