---
id: IDE-28
title: "Always-On Companion Node Protocol & Active-Standby Continuity (Runtime-Agnostic: OpenClaw, Railway, VPS, Spare Machine + Fencing Lease, Drain-Before-Takeback & TLA+/Lean Proofs)"
stage: IDE
lane: null
gate: null
status: deferred
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, always-on, companion-node, openclaw, railway, failover, travel-continuity, launchd, systemd, control-lease, tla-plus, lean4, v1.10.0]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-28 — Always-On Cloud Companion Node & Active-Standby Laptop-to-Cloud Continuity

## Scope

Solve the "my laptop is asleep / powered off / traveling / hit a power outage, so my 24/7 EOS autonomous ops, Autopilot, infra watchers, `mcp.epicos.dev` tunnel, and Email-to-CoS stopped" problem cleanly — **100% developer self-hosted / BYO hardware** (EOS never hosts user compute; developers pick any always-on target they own and pay for: **Railway**, Fly.io, a \$5–\$10/mo Linux VPS, or a spare home Mac Mini / Linux box) with **mathematically proven zero split-brain failover and safe recovery**:

1. **Active-Standby Control-Plane Lease with Fencing Tokens (`refs/eos/control-lease`):**
   - Single-owner Git-ref control-plane lease recording: `active_host`, monotonic `lease_epoch` (fencing token), `state` (`PRIMARY_ACTIVE`, `HANDOFF_DRAINING`, `COMPANION_ACTIVE`, `TAKEBACK_DRAINING`, `SAFE_STANDBY`), pinned `head_commit_sha`, UTC heartbeat timestamp, lease TTL (`failover_timeout_minutes`, default `15–20m` with `3`-missed-heartbeat hysteresis), and declared capability profile.
   - **Zero split-brain & zero race conditions (`ControlLeaseFailoverGateMatrix.lean`, `0 sorry`, + TLA+ `ControlLeaseFailover.tla` `Fixed`/`Buggy`):**
     - Every mutating action (card `claim`/`release`/`checkpoint`, Autopilot tick, outbound CoS email) checks `local_epoch == remote.lease_epoch` and `active_host == self` via Git compare-and-swap (`git push --force-with-lease` on `refs/eos/control-lease`).
     - **`head_commit_sha` pinning:** A newly active node refuses to dispatch until its local checkout matches or descends from the exact `head_commit_sha` recorded in `refs/eos/control-lease` (preventing stale-checkout races).
2. **Exact Handoff, Brief-Outage Hysteresis & Drain-Before-Takeback Protocol (`eos node handoff` / `eos node takeback`):**
   - **Brief outage (< `failover_timeout_minutes`, e.g., 5-min Wi-Fi drop or reboot):** Companion sees the lease TTL has NOT expired and stays strictly in Passive Standby. When Primary returns 5 minutes later, Primary still owns `lease_epoch` — zero thrashing, zero unnecessary handoffs.
   - **Planned handoff (`eos node handoff --to companion`):** Primary stops claiming new work, finishes/checkpoints in-flight cards (or warns loudly on dirty worktrees), pushes commits, records `head_commit_sha`, advances `lease_epoch`, transitions cleanly to `COMPANION_ACTIVE`, and drops Primary into Passive Standby.
   - **Primary returns AFTER Companion already took over (Drain-Before-Takeback — never yanking active work mid-edit!):**
     1. Primary boots/reconnects, checks `refs/eos/control-lease`, sees `COMPANION_ACTIVE` at higher `lease_epoch`, and immediately enters **Safe Passive Standby** (zero dual-writers!).
     2. Primary posts a `takeback_requested` intent (either automatically if `auto_takeback: on_primary_return` is explicitly enabled, or when owner runs `eos node takeback` — safe manual default so owner sees what happened first).
     3. Companion sees `takeback_requested` at its next poll/checkpoint boundary, transitions to `TAKEBACK_DRAINING`, **stops claiming new cards**, cleanly finishes or checkpoints its active card (`wip/companion/<card>` if mid-task), pushes `head_commit_sha`, and transitions to `SAFE_STANDBY`.
     4. Only after Companion confirms `SAFE_STANDBY` + pushed `head_commit_sha` does Primary fast-forward pull (`git fetch && git pull --ff-only`), advance `lease_epoch`, reconcile any local uncommitted work via Dirty Worktree Diff (`IDE-13`), and resume `PRIMARY_ACTIVE`.
     5. **Dead-Companion escape hatch:** If the Companion itself dies mid-handback, once TTL expires Primary can run `eos node takeback --force-expired` via CAS (marking the Companion's unfinished card `blocked` for review).
   - **Continuous passive sync:** While Passive, the standby node runs read-only `git fetch` on a lightweight cadence (never mutating working files or pushing) so its clone stays warm and within seconds of `HEAD`.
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
   - **Companion Context Snapshot (`eos node snapshot`) — Full Parity With Local IDE Behavior:**
     - A headless Companion Node cannot behave like the developer's local IDE (Antigravity, Claude Code, Codex, Cursor) if it only has the tracked Git repo. EOS therefore defines a versioned, encrypted **Companion Context Snapshot** capturing every non-secret layer EOS and its agents rely on:
       1. **Global IDE/Agent Rules:** Auto-discovered (with explicit opt-in manifest) from `~/.gemini/config/rules/`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.cursor/rules/`, etc. — so the Companion obeys the exact same safety boundaries, communication rules, formatting rules, approval gates, and persona constraints as local IDE chats.
       2. **Project-Local (Including Gitignored) Rules & Policies:** `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules/`, `eos/EOS_AGENT_RULES.md`, `eos/eos_repo_config.yaml`, and `.eos-local/policy*.yaml`.
       3. **Global & Local User Skills (`S3-02c`):** Local skill directories (`~/.gemini/config/skills/`, `~/.gemini/config/plugins/*/skills/`, `~/.claude/skills/`, `~/.agents/skills/`, `~/.cursor/skills/`, `.agents/skills/`) — subject to the same Layer-1 policy sandbox on the Companion.
       4. **Global EOS Config & Ceilings (`~/.eos/`):** `~/.eos/settings.json` (model/provider/context/locale preferences), `~/.eos/policy.yaml` (tightening budget/wall-clock ceilings), and `~/.eos/registry.json` (multi-repo map).
       5. **Gitignored Repo-Local EOS State:** `internal/private/INBOX/`, `.eos-board/`, `.eos-chat/sessions/`, and non-secret `.eos-local/` configs (schedules, routes, inbox bridge metadata).
       6. **Capability & Tool-Surface Manifest (`companion_capabilities.yaml`):** Explicit map of which MCP servers/CLIs/accounts are available on Companion vs. **Primary-Only** (macOS Keychain, logged-in Chrome, local GUI, hardware-passphrase SSH) so Companion routes Primary-Only work cleanly to `wait-human` instead of failing or improvising.
     - **Secret-Scanner Ratchet + Drift Detection (`context_snapshot_sha`):** `eos node snapshot build --preview` lists every file to be synced, **refuses to bundle any detected API key/token/private key** (secrets stay strictly in out-of-band runtime `.env` / platform secret stores), supports `.eos-local/companion_sync.yaml` allow/exclude filters (e.g., excluding Mac-only or personal-only files), encrypts the bundle end-to-end (`companion-context.bundle.enc`), and pins `context_snapshot_sha` in `refs/eos/control-lease` so `eos status` and `eos node handoff` automatically detect and sync rule/skill drift whenever the user edits rules locally.
   - **Credential, `.env` & Gitignored Private-State Security Architecture (Zero Image Baking, Zero Git Secret Leaks, Explicit Blast-Radius Warning):**
     - **Explicit Pre-Enroll Security Disclosure (`eos node enroll`):** Because a Companion Node needs scoped `.env` credentials AND the encrypted Companion Context Snapshot (rules, skills, private `#1 Inbox` cards, `.eos-local/`, `.eos-board/`, `.eos-chat/`), `eos node enroll` displays a clear, unskippable warning detailing every sensitive category that will reside on that Companion host and recommends **dedicated least-privilege, independently revocable tokens** (keeping desktop-only Keychain/Chrome/prod-admin keys strictly on Primary, failing closed to `wait-human` on Companion).
     - **Hardened Secret-Free Docker Container:** Ship a clean, secret-free Docker image (non-root user, `--read-only` root FS, `--cap-drop=ALL`). **NEVER bake `.env`, rules snapshots, or private keys into Docker image layers** and **NEVER commit secrets or private bundles to public Git remotes**. Inject secrets strictly at runtime via platform secret managers (Railway Variables, Fly Secrets, Docker secrets, or `0600` runtime bind-mount). Include a startup `eos doctor --companion-security` check that fails closed if secrets are detected in the image layers or tracked Git files (`check-privacy --strict` enforced on every push).
   - **Multiple Companion candidates / arbitrary BYO machine:** Any developer-designated host (Railway container, Fly machine, Linux VPS, or second Mac/PC) can enroll via `eos node enroll` — strictly 1 active owner at any epoch.
5. **Runtime-Agnostic Companion Node Contract & Turnkey BYO Adapters (`examples/integrations/eos-companion/`):**
   - **Open Companion Hook Protocol (`eos_companion.yaml` + CLI/MCP/Webhook hooks):** Any capable machine or agent runtime can act as a Companion Node by implementing the standard lease/heartbeat/capability contract (`eos node enroll | heartbeat | status | handoff | takeback | tick`) and declaring its exact supported capabilities (`inbox_triage`, `email_cos`, `infra_watchdog`, `mcp_readonly`, `bounded_code_exec`) so EOS only dispatches tasks that runtime can actually execute (`capability_match` gate):
     - **OpenClaw Companion Adapter:** Ready-to-use OpenClaw skill + cron/MCP hooks so developers already running an always-on OpenClaw instance can register it as their EOS Companion Node (with capability scoping matching whether that OpenClaw host has Git/shell write access or read/triage-only access).
     - **Railway (`railway.toml`):** One-click deploy template for developers already on Railway.
     - **Docker / Fly.io / Render / Linux VPS:** Minimal pure-Python `Dockerfile` + `systemd` unit + Cloudflare Tunnel (`mcp.epicos.dev`) + `0600` `.env.example`.
     - **Spare Local Machine (Home Mac Mini / Linux Box / Second Laptop):** Turnkey `launchd` / `systemd` / Windows Task Scheduler enrollment via `eos node enroll` + `eos service install`.

6. **Companion Model & Compute Modes (When No Local IDE Is Running — 3 ToS-Clean Tiers + Hard Spend Caps):**
   - Because a headless Companion Node does NOT have an interactive desktop IDE (Antigravity, Claude Code, Codex, Cursor) hosting its models, EOS explicitly supports **3 clean, ToS-compliant execution tiers** (and **strictly refuses** to scrape, proxy, or forward consumer IDE OAuth sessions onto remote servers):
     - **Tier A — `$0` Deterministic Watchdog Mode (Default when no API key is set, and automatic safe fallback on budget cap):** Pure-Python `$0` rules/reflexes — serves `mcp.epicos.dev` (`owner_readonly`), ingests `inbox@epicos.dev` / `support@epicos.dev` into `#1 Inbox`, watches CI/Sentry/Railway health, sends alerts, answers deterministic `/slash` Email-to-CoS queries (`status`, `ready`, `doctor`), and queues LLM-heavy cards for Primary's return.
     - **Tier B — Billed API Key Mode (Powered by `IDE-29` Unified Model Router — `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `XAI_API_KEY`, `GROQ_API_KEY`, `MISTRAL_API_KEY`, Vertex AI) + Mandatory Hard FinOps Caps:** User supplies runtime-only billed API key(s) (injected via Railway Variables / Fly Secrets / `0600` mount) with per-task model routing (e.g., cheap/fast OpenRouter or DeepSeek for Email-to-CoS & inbox triage, optional stronger model for bounded code cards, distinct family for verifier). **Enforces mandatory `companion_budget` ceilings (`max_usd_per_day`, `max_usd_per_card`, `max_wall_minutes`)** that fail closed to Tier A (`$0` Watchdog) and alert the owner on breach so unattended failover can never cause a runaway API bill.
     - **Tier C — Local Model (`$0` API) or BYO Headless Agent Runtime (OpenClaw / Ollama / vLLM / Headless CLI):** On a spare Mac Mini / home GPU server, connect to a local OpenAI-compatible endpoint (Ollama, LM Studio, vLLM) at `$0` marginal cost; or delegate to an already-configured BYO agent runtime (e.g., OpenClaw or API-key-backed headless CLI) under EOS's FinOps ledger and capability gates.

## Acceptance

- Formally proved `evaluate_control_lease_failover_gate()` (`0 sorry`, `0 axiom`) + TLA+ `ControlLeaseFailover.tla` (`Fixed` PASS, `Buggy` fails) proving `MutualExclusion`, `NoLostCommits` (`head_commit_sha` monotonicity), `DrainBeforeTakeback`, and `NoLivelock` across brief 5-min drops, unplanned power outages, flapping Wi-Fi, and dead-companion recovery.
- End-to-end simulation of (a) brief 5-min outage (zero thrash), (b) planned `handoff` -> companion active -> `takeback`, and (c) abrupt simulated power outage with dirty local worktree -> Companion failover -> Primary returns while Companion is mid-card -> Safe Passive Standby + Drain-Before-Takeback -> `eos node takeback` + Dirty Worktree Diff reconciliation with zero split-brain writes or lost work.
- Turnkey BYO Companion adapters (`OpenClaw`, `Railway`, `Docker/Fly/VPS`, `spare Mac/Linux/Windows`) + `docs/handbooks/CLOUD_COMPANION_NODE_HANDBOOK.md`.

## Key facts

- BYO always-on Companion Node active-standby failover (`refs/eos/control-lease` CAS, Drain-Before-Takeback, encrypted Context Snapshot, 3 ToS-clean model tiers); deferred candidate for `v1.10.0`.

## History

- 2026-12-09 21:23 ET — created (deferred, candidate for `v1.10.0`) per Project Owner insight on 24/7 always-on continuity when a developer's laptop sleeps or shuts down during travel.
- 2026-12-09 21:31 ET — enriched with BYO self-hosted design (Railway / VPS / spare home machine — never EOS-hosted), sudden power-outage mid-flight work preservation, boot-time split-brain fencing, and full edge-case/failure-mode matrix.
- 2026-12-09 21:34 ET — upgraded to runtime-agnostic Companion Node Hook Protocol (OpenClaw, Railway, Docker/Fly/VPS, spare machines, custom agent harnesses) + explicit 6-state Fencing, Hysteresis (brief-outage anti-thrash), Drain-Before-Takeback, and `head_commit_sha`-pinned sync design.
- 2026-12-09 21:35 ET — added explicit `.env` & gitignored private-state security architecture: unskippable `eos node enroll` blast-radius disclosure, secret-free hardened Docker container (runtime env/secret injection only — never baked into image layers or Git), startup `eos doctor --companion-security` fail-closed check, and end-to-end encrypted sync for gitignored EOS state (`internal/private/INBOX/`, `.eos-board/`, `.eos-local/`).
- 2026-12-09 21:37 ET — added full 6-layer **Companion Context Snapshot (`eos node snapshot`)** spec: global IDE rules (`~/.gemini/config/rules/`, `~/.claude/`, `~/.codex/`, `~/.cursor/`), project-local/gitignored rules, global & local skills, `~/.eos/` settings/ceilings/registry, gitignored EOS state, and Primary-Only vs. Companion capability manifest — with secret-scanner ratchet, allow/exclude filters, end-to-end encryption, and `context_snapshot_sha` drift detection.
- 2026-12-09 21:38 ET — added **3 ToS-Clean Companion Model & Compute Modes** (`$0` Deterministic Watchdog default, Billed API Key with mandatory hard daily/card USD caps + auto-fallback to `$0` Watchdog, and Local Ollama/vLLM or BYO OpenClaw/headless-CLI runtime; zero consumer IDE OAuth proxying).

## Remaining

- Run Crucible & promote into `v1.10.1` (re-targeted from `v1.10.0` after `EPIC_033_GOV` promoted to `v1.10.0`).
