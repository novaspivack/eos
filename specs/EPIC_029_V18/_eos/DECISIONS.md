# EOS `v1.8.0` (`EPIC_029_V18`) — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the required fields below.

## D-20261209-01 — Lock EOS v1.8.0 Scope Cut, Zero New Runtime Deps & Zero New KNOWN_MODULES

- **date/time (ET):** 2026-12-09 12:34
- **by:** Project Owner
- **decision:** Ship EOS `v1.8.0` (`EPIC_029_V18`, 13 disjoint cards, 100% Free / AGPL-3.0, pure stdlib + PyYAML, zero new `KNOWN_MODULES`) containing all 7 `INB-*` items (`INB-001`..`INB-007`: Quarantined `#1 Inbox` + Push-on-Intake + `$0` 60s `--watch-inbox` + Dual Email Bridge, `DOC-18` Stale Lockfiles, Customizable Consumer Release Playbook + Formal QA, Hot-Path Speedup/JIT-Rust methodology, `/eos-design` 13th slash command + multi-persona critics, 4 Full-Lifecycle Methodology Packs + Supporting Bundle Audit, and Google Workspace Gemini `workspace.google.com/gemini` + standalone `--client gemini-cli` preset) plus `CMP-01` #1 (`ready --score`), #2 (PR Proof 1-line `Merge Confidence`), and #3 (opt-in `eos_factory.yaml` compiler). Cleanly defer `CMP-01 #4` (Multi-Repo Cross-Link Cards & Inbound HTTP Webhooks / Cron Daemon) to `v1.9.0`.
- **verbatim:** "When it finishes, accept all its recommendations or decide on any, but I generally want to be ambitious, and then we'll approve. You can approve 1.8 when 1.7 finishes. Just roll right into it, build it, and launch it." / "We should support the Google Gemini agent, which is workspace.google.com/gemini. We should make sure that that is something we support in EOS, if possible."
- **rationale:** Completes EOS's 10-phase open-source software factory lifecycle while keeping local-first zero-port security, pure-stdlib portability, and strict single-owner lock invariants.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-09 12:24–12:39 ET & `v180_crucible` Blueprints.

## D-20261209-02 — Collision-Safe `eos intake` CLI & Blind Write-Only `inbox_only` MCP Profile

- **date/time (ET):** 2026-12-09 12:34
- **by:** Project Owner
- **decision:** Preserve `epic.py inbox` / `eos_inbox_add` 100% backward-compatibly for high-trust `OI-*` `OWNER_INBOX.md` directives. Ship `eos intake add|sync-email|triage` and MCP `eos_intake_add` (`42 -> 43` tools) exclusively for quarantined `INB-*` drops behind a strictly blind write-only `inbox_only` MCP profile (`inbox_intake` tier, denying `read`, `cos_write`, `execution_claim`, and `human_only_escape`).
- **verbatim:** "accept all its recommendations"
- **rationale:** Prevents untrusted external bots from writing `OWNER_INBOX.md` and causing claim-DoS via `QueuePrecedenceError`, while giving bots a safe blind write-only drop channel.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** `v180_crucible` Security Crucible Landmine #1.

## D-20261209-03 — Dashboard Topbar `Attention` Label Rename & Stream #1 `Inbox` Quarantine Ownership

- **date/time (ET):** 2026-12-09 12:34
- **by:** Project Owner
- **decision:** Keep DOM IDs `#topInboxBtn` and `#topInboxUnreadBadge` intact for backward compatibility, rename the visible `topbar.inbox` label across all 14 registered `i18n/*.json` locales to `Attention`, and pin built-in Stream #1 as `Inbox` (`kind: triage_inbox`, `auto_dispatch: false`, `deletable: false`, excluded from custom-stream reassign targets).
- **verbatim:** "bothare approved and it should be the first or second stream in the default order?" / "accept all its recommendations"
- **rationale:** Eliminates UI naming collision between Owner Attention notifications and the new quarantined triage intake stream while keeping all existing DOM IDs and API routes intact.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-09 12:03 ET & `v180_crucible` UX Crucible Landmine #5.

## D-20261209-04 — Hard Quarantine, Fenced Metadata-Only Push-on-Intake Board Notice & `$0` 60s `--watch-inbox` Fallback

- **date/time (ET):** 2026-12-09 12:34
- **by:** Project Owner
- **decision:** Enforce `evaluate_inbox_quarantine_gate()` across `ready_cards`, `claim_card`, `eos_reflex`, `eos_autopilot_kernel`, and `modules/autopilot/autopilot.py`, and fail closed in `eos_reflex._resolve_card_trust_tier()` so `INB-*`/`triage_inbox`/`source_channel`/`<untrusted_*>` cards never default to `local_self`. Every `INB-*` creation posts a strictly metadata-only fenced `<untrusted_intake_notice>` onto `.eos-board/` (ZERO raw body text, 10s batch coalescing) for instant `PreInvocation` hook pickup, backed by `$0` `board watch --wake-on-message --watch-inbox` (`EXIT_NEW_INBOX_DROP = 13`, 60s `os.stat()` fallback, zero subprocesses in loop).
- **verbatim:** "When something's added to the inbox, notify the relevant stream on the board, but streams, as a fallback, should check every minute for anything relevant to them."
- **rationale:** Ensures active streams notice new intake drops promptly with `$0` token overhead while preventing cross-chat prompt injection through `.eos-board/messages.jsonl`.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-09 12:34 ET & `v180_crucible` Security Crucible Landmines #2–#4.

## D-20261209-05 — Suggest-Only `$0` Reflex Triage Default & Zero-Drift `eos_factory.yaml` Compiler

- **date/time (ET):** 2026-12-09 12:34
- **by:** Project Owner
- **decision:** Default `$0` Reflex inbox triage to suggest-only (`suggested_stream:` tag, `ready --score`, `eos recall` dedup hint), with opt-in `auto_route_allowlisted_intel: true` strictly restricted to sender-allowlisted, non-code `auto_dispatch: false` ledger streams. Ship `eos_factory.yaml` strictly as an atomic compiler (`eos factory export|plan|apply` + `lifecycle_packs:` presets) into `eos/eos_repo_config.yaml`, subordinate to `~/.eos/master_policy.yaml`, `HUMAN_ONLY_CAPABILITIES`, `DEFAULT_PROTECTED_PATHS`, and `FORBIDDEN_RULE_KEYS`.
- **verbatim:** "accept all its recommendations"
- **rationale:** Prevents unreviewed external content from self-routing into executable code streams and prevents dual-config drift at runtime.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** `v180_crucible` Blueprint Decisions #4–#5.

## D-20261209-06 — Official Dual Email-to-Inbox Address Format (`<mailbox>+eos-inbox[-<repo>]@<domain>`) & Google Workspace Gemini / `gemini-cli` Support

- **date/time (ET):** 2026-12-09 12:39
- **by:** Project Owner
- **decision:** Standardize `<mailbox>+eos-inbox@<domain>` (primary repo) and `<mailbox>+eos-inbox-<repo>@<domain>` (multi-repo) as the official Gmail plus-addressing convention alongside custom Cloudflare Email Routing (`examples/integrations/cloudflare-email-to-eos-inbox/`), and ship first-class Google Workspace Gemini (`workspace.google.com/gemini`) integration guidance (`examples/integrations/google-workspace-gemini-eos.md`) plus standalone `--client gemini-cli` (`~/.gemini/settings.json` + reversible `GEMINI.md` markers, `14 -> 15` presets).
- **verbatim:** "Okay, that should be the recommended format that we give to people for their own emails and repos in the handbook and in the rule for sending things to the inbox." / "We should support the Google Gemini agent, which is workspace.google.com/gemini."
- **rationale:** Enables Grokbot, Google Workspace Gemini Studio flows, and Gemini CLI agents to drop structured items safely into EOS's quarantined Inbox with zero open ports.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-09 12:08–12:39 ET & `INB-001`, `INB-007`.
