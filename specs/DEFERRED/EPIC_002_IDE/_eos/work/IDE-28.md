---
id: IDE-28
title: "Always-On Cloud Companion Node & Active-Standby Laptop-to-Cloud Continuity (refs/eos/control-lease, eos node handoff | takeback & 24/7 Headless CoS/Watcher)"
stage: IDE
lane: null
gate: null
status: deferred
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, always-on, cloud-node, failover, travel-continuity, launchd, systemd, control-lease, v1.10.0]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-28 — Always-On Cloud Companion Node & Active-Standby Laptop-to-Cloud Continuity

## Scope

Solve the "my laptop is asleep / powered off / traveling / hit a power outage, so my 24/7 EOS autonomous ops, Autopilot, infra watchers, `mcp.epicos.dev` tunnel, and Email-to-CoS stopped" problem cleanly — **100% developer self-hosted / BYO hardware** (EOS never hosts user compute; developers pick any always-on target they own and pay for: **Railway**, Fly.io, a \$5–\$10/mo Linux VPS, or a spare home Mac Mini / Linux box) with **mathematically proven zero split-brain failover and safe recovery**:

1. **Active-Standby Control-Plane Lease (`refs/eos/control-lease`):**
   - Single-owner Git-ref control-plane lease recording active host (`macbook-pro` vs `companion-node`), monotonic `lease_epoch`, UTC heartbeat timestamp, lease TTL (`failover_timeout_minutes`, default `20m`), and allowed companion capability profile (e.g., `cloud_ops_watchdog`, `email_cos`, `mcp_owner_readonly`, bounded Autopilot).
   - **Zero split-brain guarantee (`ControlLeaseFailoverGateMatrix.lean`, `0 sorry`, + TLA+ `Fixed`/`Buggy` model):** Never allow both Primary and Companion nodes to run active Autopilot/CoS writers simultaneously on the same repository! Every write checks `lease_epoch` with Git compare-and-swap (`git push --force-with-lease` on `refs/eos/control-lease`).
2. **1-Command Planned Handoff & Takeback (`eos node handoff --to companion` / `eos node takeback`):**
   - **Planned travel (`eos node handoff --to companion`):** Cleanly checkpoints local state, commits/pushes verified work (or warns loudly if dirty uncommitted worktrees exist), advances `lease_epoch` to hand active authority to the Companion Node, and puts local daemons into passive standby.
   - **Clean return (`eos node takeback`):** Pauses Companion Node into passive standby, fetches & pulls all Companion commits, state, `#1 Inbox` items, and board messages, reconciles any local uncommitted worktrees via the Dirty Worktree Diff Viewer (`IDE-13`), advances `lease_epoch` back to Primary, and resumes local daemons with zero silent conflicts.
3. **Unplanned Power Outage / Sudden Crash Failover & Safe Mid-Flight Work Preservation:**
   - **Outage detection:** If Primary misses heartbeats past `failover_timeout_minutes` (plus a flapping guard so brief Wi-Fi drops don't thrash leases), Companion acquires `lease_epoch + 1` via compare-and-swap on `refs/eos/control-lease` and alerts the owner (email / webhook / `#1 Inbox`).
   - **Mid-flight local card safety (zero clobbering of uncommitted SSD edits):**
     - Any card that was `in_progress` on the dead Primary laptop **may have uncommitted work stranded on the Primary SSD** that the Companion cannot see.
     - Therefore, on unplanned failover, the Companion **NEVER** silently overwrites or resets the dead Primary's in-flight cards on `main`. Default behavior: mark those specific stranded cards `blocked` (`reason: primary_node_offline_uncommitted_state_unknown`) and notify the owner — OR, if the owner explicitly configured `failover_in_flight_policy: isolate_branch`, re-run on an isolated `failover/<card-id>` branch so nothing on `main` collides when power returns.
     - Meanwhile, **all independent ready cards**, infrastructure/Sentry/CI watchers, `mcp.epicos.dev` (`owner_readonly` MCP), Email-to-CoS, and Autopilot **continue uninterrupted 24/7** on the Companion Node (with `S3-02d` desktop-vs-cloud preflight automatically routing any desktop-only/GUI cards to `wait-human` instead of failing).
   - **Boot-time split-brain fencing when power returns:**
     - When the Primary Mac/PC boots back up after an outage, its OS background service (`launchd` / `systemd` / Task Scheduler) **MUST check `refs/eos/control-lease` BEFORE starting local Autopilot or CoS**.
     - Seeing `active_host == companion-node` with a higher `lease_epoch`, Primary starts in **Safe Passive Standby** (zero dual-writers!), shows a clear Dashboard/CLI banner (`Companion Node took over at <timestamp>; run 'eos node takeback' to sync & reclaim`), and lets the owner inspect any stranded local dirty worktrees via Dirty Worktree Diff before choosing **Commit/Merge**, **Archive Patch**, or **Discard** (never autonomous deletion).
4. **Deep Edge-Case & Failure-Mode Matrix (Must Be Designed, Modeled & Tested):**
   - **Flapping Wi-Fi / transient network partition:** Require consecutive missed heartbeats + cooldown hysteresis before failover; if Primary was merely offline with local work, stale `lease_epoch` rejects any accidental push when Wi-Fi returns and forces clean `eos node takeback` reconciliation.
   - **Clock skew between Primary and Companion:** Never rely on raw wall-clock comparisons for ownership — monotonic `lease_epoch` + Git remote CAS is the sole source of truth; timestamps are advisory/TTL hints only.
   - **Partial push / interrupted merge right as power died:** On `takeback`, verify working tree + `.git/index.lock` + worktree integrity (`eos doctor` + `eos rewind` archive-before-reset) before reconciling.
   - **Credential & secret blast-radius isolation:** Companion Node receives only explicitly scoped `0600` env vars (least-privilege GitHub token, read-only/bounded infra keys, LLM key); desktop-only credentials (local Keychain, logged-in Chrome, prod deploy tokens) stay strictly on Primary and fail closed to `wait-human` on Companion.
   - **Multiple Companion candidates / arbitrary BYO machine:** Any developer-designated host (Railway container, Fly machine, Linux VPS, or second Mac/PC) can enroll via `eos node enroll` — strictly 1 active owner at any epoch.
5. **Turnkey BYO Deployment Pack (`examples/integrations/eos-cloud-companion/`):**
   - Minimal pure-Python `Dockerfile`, **`railway.toml` one-click Railway deployment template** (for developers already using Railway), `systemd` unit for Linux VPS / homelab, `launchd` plist for spare Mac Mini, Cloudflare Tunnel (`mcp.epicos.dev`) config, and `0600` `.env.example`.

## Acceptance

- Formally proved `evaluate_control_lease_failover_gate()` (`0 sorry`, `0 axiom`) + TLA+ split-brain failover model (`Fixed` PASS, `Buggy` fails) covering planned handoff, unplanned outage failover, flapping Wi-Fi, and boot-time fencing.
- End-to-end simulation of (a) planned `handoff` -> cloud active -> `takeback`, and (b) abrupt simulated power outage with dirty local worktree -> Companion failover -> independent cards continue -> Primary reboots into Safe Passive Standby -> `eos node takeback` + Dirty Worktree Diff reconciliation with zero split-brain writes or lost work.
- Turnkey BYO templates (`Dockerfile`, `railway.toml`, `systemd`, `launchd`) + `docs/handbooks/CLOUD_COMPANION_NODE_HANDBOOK.md`.

## History

- 2026-12-09 21:23 ET — created (deferred, candidate for `v1.10.0`) per Project Owner insight on 24/7 always-on continuity when a developer's laptop sleeps or shuts down during travel.
- 2026-12-09 21:31 ET — enriched with BYO self-hosted design (Railway / VPS / spare home machine — never EOS-hosted), sudden power-outage mid-flight work preservation, boot-time split-brain fencing, and full edge-case/failure-mode matrix.

## Remaining

- Run Crucible & promote into `v1.10.0` once `v1.9.0` and `v1.9.1` ship.
