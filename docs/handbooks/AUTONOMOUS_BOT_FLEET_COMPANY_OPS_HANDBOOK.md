# Running a Company or Autonomous Bot Fleet on a Private SwarmCNS™ Repo

**Your bots can already talk; SwarmCNS makes them coordinate.** This handbook explains how to unify interactive IDE coding swarms, always-on assistant and business ops bots, and scattered scheduled tasks on a single private, vendor-independent **SwarmCNS** Git repository.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

Picture a race condition that strikes the moment a founder or team runs more than one bot or scheduled automation:

- Your **email triage automation** and your **personal assistant bot** both draft and send replies to the same inbound thread two minutes apart.
- Your **prospecting swarm** and an **overnight scheduled outreach job** pitch the exact same customer twice with slightly different pricing.
- Two separate **monitoring bots** notice the same alert and concurrently trigger conflicting external actions or duplicate escalations.

Even when bots inside a single vendor app can message each other directly (such as Grok Bot DMs and group chats), **bot-to-bot chat is fire-and-forget texting** — and bots across different vendors (OpenAI/ChatGPT/Codex, Anthropic/Claude/Cowork, Google/Gemini/Antigravity, Grok Bot, OpenClaw, Dot, Duet, and IDE swarms) do not share a work ledger, schedule registry, or approval gate.

**Core mental model — Git as a Serverless Company Database + SwarmCNS as the Coordination Layer:** Treat a private Git remote as a versioned, zero-ops database (`privacy.repo_posture: private_team` in `cns/cns_repo_config.yaml`, enabling shared `visibility: repo_private` operational streams while keeping personal PHI/HR, founder-only notes, and raw credentials strictly gitignored under `local_private`) and SwarmCNS as the coordination plane bridging all three layers of modern AI work:

1. **Interactive IDE coding swarms** (Antigravity, Claude Code, Codex, Grok Build / Cursor, Windsurf).
2. **Always-on assistant and ops bots** (Grok Bot, OpenClaw, Claude Cowork, Dot, Duet, OS assistants, custom MCP/cloud bots).
3. **Scattered scheduled tasks and chat automations** (ChatGPT scheduled tasks, Claude scheduled tasks, Antigravity automations/schedules, GitHub Actions crons) — inventoried centrally in **`_cns/AUTOMATIONS.md`** instead of forgotten across five dashboards.

**Boundary with CRM & SRE handbooks:** This handbook focuses on **multi-bot, multi-department company coordination** across heterogeneous platforms, external SaaS/database bridges, and founder governance. For detailed single-stream CRM schemas and private gitignored outreach pipelines, see [CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md); for strictly read-only DevOps/infrastructure health sweeps and incident postmortems, see the [SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

You do **not** need to run an entire company on Day 1. Pick **any single standalone blueprint below** inside one private Git repository and compose additional departments as your fleet grows:

| # | Standalone Blueprint | Typical Agents & Automations | Core SwarmCNS Mechanics | Key Guardrail |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Personal Assistant Fleet & Chief of Staff** | Calendar/Email bot, Social bot, Research bot, Admin bot, scattered ChatGPT/Claude/Antigravity scheduled tasks + a Chief of Staff (`--role program-lead`) bot | One private SwarmCNS repo bridging all vendors; `_cns/AUTOMATIONS.md` tracks every recurring schedule; Chief of Staff delivers unified briefings and routes approvals via `_cns/OWNER_INBOX.md`. | Atomic `claim` prevents two personal bots from double-replying to the same email or double-booking the same slot. |
| **2** | **Go-To-Market, Sales & Prospecting Swarm** | Signal-hunter bots, prospectors, message-drafters, inbound responders, and pipeline handoff agents | `--with-module ops` `CRM-*` cards (`contact`, `org`, `pipeline_stage`, `next_due`) + atomic `claim` + `board reserve` on account/domain keys; `epic.py ops due` surfaces overdue follow-ups. | Two bots **never** pitch the same prospect twice; `awaiting: owner` gates every external outreach batch; hard PII guard blocks unredacted secrets/PII from tracked Git commits. |
| **3** | **Research, Markets & Topic Intelligence Radar** | Scheduled monitoring bots (`epic.py snapshot`), triage/analysis bots deciding what matters, evidence-grounded report writers, and user-notification bots | Standing `WCH` (watchlist), `NOT` (research notes), and `PAP` (literature/reports) streams; `epic.py snapshot` pins raw API/web/market extracts with SHA-256 hashes; `stale --strict` flags reports when underlying market data shifts. | Every claim in a briefing traces back to a SHA-256 pinned snapshot instead of hallucinated summaries. |
| **4** | **Infrastructure & SRE Ops Team** | Multi-plane monitoring bots (logs, cloud infra, error trackers, CI/CD) + safe remediation agents (see [SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md)) | Shared `INC-*` and `BUG-*` cards deduplicate noisy alerts across planes; bots handle authorized Tier-1/Tier-2 fixes with `epic.py verify` receipts. | Tier-3 destructive or production-mutating decisions escalate cleanly via **Root Human Escapes** and monotonic `~/.cns/master_policy.yaml` ceilings. |
| **5** | **Full Multi-Department Company Operations** | Composes Blueprints 1–4 alongside Engineering coding swarms (`S1`–`S7`) and Company Ideas (`IDE`) | Color-coded departmental streams in `cns_repo_config.yaml`, cross-department `related:`/`decisions:` links in the Dashboard **Knowledge Graph**, and a `--role program-lead` Program Orchestrator delivering attributed **State of Play** rollups. | One 1-click **Emergency Pause** halts every department across every vendor and machine simultaneously. |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Imagine a startup running three tools side by side on a single private fleet repo: **OpenClaw** as the 24/7 Chief of Staff (`cos` MCP profile), a **Codex / Grok Bot** prospecting agent (`gtm-prospector`), and an **Antigravity** scheduled market-radar job (`radar-cron`).

1. **Pull latest state & orphan board refs:** At 8:00 AM, `gtm-prospector` pulls `main` (`git pull --rebase origin main`) and runs `epic.py board sync --pull-only` to see live reservations and pause state across all other hosts.
2. **Push the 1-file claim lock BEFORE taking action:** `gtm-prospector` runs `epic.py claim CRM-01 --epic specs/EPIC_002_CRM --agent gtm-prospector --owns-paths outreach/acme-draft.md`, commits **only** `CRM-01.md`, and pushes immediately. When an overnight scheduled task tries to claim `CRM-01` two minutes later, Git's non-fast-forward push rejection and SwarmCNS's `claim_epoch` fail closed immediately — zero duplicate pitch.
3. **Ground work in SHA-256 snapshots:** Meanwhile, `radar-cron` exports a sanitized weekly market extract into `WCH-01` via `epic.py snapshot weekly-signals ... --card WCH-01` and pushes it, giving `gtm-prospector` verified pricing context with zero raw API credentials on the prospecting host.
4. **Release for owner review & notify OpenClaw:** `gtm-prospector` finishes the draft, runs `epic.py release CRM-01 ... --status done`, checkpoints `EPIC_002_CRM`, pushes to `main`, and pushes board state (`epic.py board sync --push-only`).
5. **Founder reviews in Dashboard or hits Emergency Pause:** OpenClaw surfaces the pending outreach batch in the morning briefing (`cns_ops_due`). If the founder spots a pricing change needed first, clicking **Pause** in the 14-language SwarmCNS Dashboard (or running `epic.py board pause`) immediately freezes new claims across every blueprint, vendor, and machine until resumed.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Enable `--with-module ops` & Initialize Departmental Streams

Install the `ops` module for CRM cadence and PII guards, initialize only the streams your fleet uses (`--light` for compact ledger streams), pin `privacy.repo_posture: private_team` for shared private company streams (with `visibility: repo_private` on shared internal cards, while keeping founder-confidential deals, HR/PHI, and credentials in gitignored `cns/cns_local_streams.yaml` as `local_private` — see [CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md#3-private-team-sharing-private_team-vs-gitignored-local-streams-local_private)), and configure color-coded `streams:` in `cns/cns_repo_config.yaml`:

```yaml
# cns/cns_repo_config.yaml (for a private company/team repository)
privacy:
  repo_posture: private_team  # allows public + repo_private in private Git; export-public strips repo_private
```

```sh
# 1. Install or upgrade SwarmCNS with the optional ops module for CRM cadence & PII guards
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/fleet-repo --upgrade --with-module ops

# 2. Initialize only the blueprints you need (use --light for compact ledger streams)
python3 cns/epic.py init --epic specs/EPIC_001_COS --id EPIC_001_COS --title "Personal Assistant & Chief of Staff" --light
python3 cns/epic.py init --epic specs/EPIC_002_CRM --id EPIC_002_CRM --title "Sales & Prospecting CRM" --light
python3 cns/epic.py init --epic specs/EPIC_004_WCH --id EPIC_004_WCH --title "Research & Market Radar" --light
python3 cns/epic.py init --epic specs/EPIC_006_OPS --id EPIC_006_OPS --title "Infrastructure & SRE Ops" --light
```

```yaml
streams:
  - id: cos
    title: Chief of Staff & Personal Ops
    kind: epic_stream
    category: ops
    color: "#0284c7"
    path: specs/EPIC_001_COS
  - id: crm
    title: Sales & Prospecting CRM
    kind: epic_stream
    category: crm
    color: "#0d9488"
    path: specs/EPIC_002_CRM
  - id: radar
    title: Research & Market Radar
    kind: epic_stream
    category: watchlist
    color: "#d97706"
    path: specs/EPIC_004_WCH
  - id: sre
    title: Infrastructure & SRE Ops
    kind: epic_stream
    category: epics
    color: "#dc2626"
    path: specs/EPIC_006_OPS
```

### Step 2: Install the Global Trusted CLI & Register Least-Privilege MCP Profiles

Install `~/.cns/bin/cns` once per bot host and generate user-level MCP configuration (never commit `.mcp.json` inside your repository):

```sh
# 1. Install the Global Trusted CLI (~/.cns/bin/cns) once per bot host
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Print user-level MCP config for a Chief of Staff or read-only observer bot
~/.cns/bin/cns mcp config --repo /path/to/fleet-repo --profile cos --client openclaw --agent cos-chief
~/.cns/bin/cns mcp config --repo /path/to/fleet-repo --profile readonly --client generic --agent radar-observer
```

### Step 3: Execute the 5-Step Distributed Multi-Machine Bot Sync Loop

Across separate cloud runners, laptops, scheduled jobs, and multi-vendor bot hosts, **Git is the synchronization bus**. Run this 5-step loop for every bot action:

```sh
# 1. Pull latest state and remote board presence/reservations
git pull --rebase origin main
python3 cns/epic.py board sync --pull-only

# 2. Claim a card, then commit and push the 1-file lock BEFORE taking action
python3 cns/epic.py claim CRM-01 --epic specs/EPIC_002_CRM --agent gtm-prospector --owns-paths outreach/acme-draft.md
git add specs/EPIC_002_CRM/_cns/work/CRM-01.md
git commit -m "claim(gtm-prospector): lock EPIC_002_CRM/CRM-01"
git push origin main

# 3. Pin an external market, analytics, or CRM extract as hash-tracked evidence (optional)
python3 cns/epic.py snapshot weekly-signals --epic specs/EPIC_004_WCH --from-file /path/to/signals.json --format json --source "market-radar" --card WCH-01

# 4. Release, checkpoint, push deliverables, and sync board state
python3 cns/epic.py release CRM-01 --epic specs/EPIC_002_CRM --agent gtm-prospector --status done --note "Draft ready for owner approval"
python3 cns/epic.py checkpoint --epic specs/EPIC_002_CRM
git add specs/EPIC_002_CRM outreach/acme-draft.md
git commit -m "done(gtm-prospector): complete EPIC_002_CRM/CRM-01"
git push origin main
python3 cns/epic.py board sync --push-only
```

> [!IMPORTANT]
> **Never batch card state changes locally on cloud bots or scheduled jobs:** Because cloud containers and scheduled tasks may exit immediately after one turn, treat `commit + push + board sync` as part of every record mutation — not an end-of-day chore.

### Step 4: Pin External Databases & SaaS via Sanitized Snapshots

Never commit mutable binary SQLite files (`*.sqlite`, `*.db`) or raw PII into Git. Export aggregated/redacted summaries and pin them with SHA-256 provenance:

```sh
# 1. Query Postgres/API into a sanitized JSON file outside the repo (ensure PII is aggregated/redacted first)
python3 /path/to/fleet-repo/scripts/export_sanitized_kpis.py > /tmp/stripe_mrr_summary.json

# 2. Pin the sanitized extract into the epic with SHA-256 provenance and attach to a card
python3 cns/epic.py snapshot stripe-mrr --epic specs/EPIC_006_OPS --from-file /tmp/stripe_mrr_summary.json --format json --source "stripe-kpi-job" --card S1-02

# 3. Commit and push so every bot across every machine sees the exact same grounded snapshot
git add specs/EPIC_006_OPS/evidence/snapshots/
git commit -m "snapshot(ops-bot): pin weekly stripe-mrr summary"
git push origin main
```

### Step 5: Monitor Policy Ceilings, Spend, and the 14-Language Dashboard

Inspect monotonic policy precedence, 24h fleet usage, trigger Emergency Pause when needed, and launch the local Dashboard:

```sh
# Inspect monotonic Master -> Parent -> Project policy and 24h fleet spend
python3 cns/epic.py orchestrator policy --json
python3 cns/epic.py usage show --json

# Halt every bot across all streams immediately (1-click emergency brake)
python3 cns/epic.py board pause --message "Hold all outbound campaigns for pricing review" --by owner
python3 cns/epic.py board sync --push-only

# Serve the writable 14-language Dashboard locally (loopback 127.0.0.1 only)
python3 cns/epic.py site serve --writable --port 8765
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Mechanical Coordination Guarantees Across Vendors

- **Atomic `epic.py claim` + Git push-lock + `claim_epoch` fencing:** Before replying to an email, pitching a prospect, or firing an external action, a bot claims the card and pushes the 1-file lock. Concurrent claims from another platform trigger Git's non-fast-forward push check and SwarmCNS's monotonic `claim_epoch` fail-closed guard.
- **Append-only `_cns/DECISIONS.md` audit trail:** Records pricing, brand rules, outreach policies, and architecture rulings (`D-YYYYMMDD-NN`) and verifies against Git history that past rulings are never silently rewritten.
- **SHA-256 evidence & verification gates (`epic.py verify` + `epic.py snapshot`):** Work only counts as `done` when real command receipts or hashed external snapshots exist, and `epic.py stale --strict` catches post-completion drift automatically.
- **Per-card budgets & human approval queues (`_cns/OWNER_INBOX.md`):** Caps runaway token/dollar/wall-time spend per card and routes high-impact external actions (spend, outbound campaigns, legal/prod changes) through one unified approval queue.
- **Immediate commit-and-push discipline:** Every record change (`pull -> edit/claim -> commit -> push + board sync`) pushes immediately so cloud bots and scheduled jobs see live state with zero database servers.

### Departmental Epics, Streams & `_cns/AUTOMATIONS.md`

Model each workflow or department as its own stream or epic folder under `specs/` (wired via `streams:` in `cns/cns_repo_config.yaml`). Standing ledger stages (`CRM`, `WCH`, `IDE`, `NOT`, `PAP`) validate strictly on `epic.py checkpoint` without cluttering engineering `epic.py ready` queues:

| Stream / Department | Recommended Layout & Stream `kind` | Key Cards, Stages & SwarmCNS Safeguards |
| :--- | :--- | :--- |
| **Personal / Chief of Staff** | `specs/EPIC_001_COS` (`epic_stream`) + `_cns/AUTOMATIONS.md` | Daily briefings, inbox triage cards, and the central `_cns/AUTOMATIONS.md` registry cataloging every recurring ChatGPT, Claude, Antigravity, Grok Bot, or GitHub Actions schedule (owner, cadence, target epic, kill switch). |
| **GTM, Sales & CRM** | `specs/EPIC_002_CRM` (`epic_stream`) + `specs/EPIC_003_MKT` + `--with-module ops` | `CRM-*` cards (`contact`, `org`, `pipeline_stage`, `cadence_days`, `last_touch`, `next_due`) queried via `epic.py ops due`; with `privacy.repo_posture: private_team`, shared team CRM cards use `visibility: repo_private` inside your private Git repo (automatically stripped by `export-public` and checked by `cns audit-public`), while gitignored `cns/cns_local_streams.yaml` (`local_private`) keeps founder-confidential deals off the remote and `hard_never_commit` blocks raw secrets/SSNs/PANs across all postures. |
| **Research & Radar** | `specs/EPIC_004_WCH` (`epic_stream` or `WATCHLIST.md` `markdown_table`) + `specs/EPIC_005_NOT` | `WCH` market/topic watchlists, `NOT` standing digests, and `PAP` grounded reports (optionally pair with `--with-module theory` for hypothesis graphs). |
| **Infrastructure & SRE** | `specs/EPIC_006_OPS` (`epic_stream`) + `ops/runbooks/` (`markdown_dir`) + `--with-module releases` | `INC-*` incident deduplication, `BUG-*` escalations, SLA triage queues, and release-train gates (`epic.py rel gate-check`; see [SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md)). |
| **Engineering** | `specs/EPIC_007_ENG` (`epics_dir`) | `S1`–`S7` delivery cards with disjoint `owns_paths:`, `depends_on:` DAGs, `epic.py verify` receipts, and SHA-256 `evidence_hashes:`. |
| **Ideas Backlog** | `specs/EPIC_099_IDE` (`epic_stream`) | `stage: IDE`, `status: deferred` parking lot; promote approved ideas cross-epic via `epic.py status IDE-01 moved --moved-to ...` so full provenance stays intact. |

### Connecting Heterogeneous Bots & Least-Privilege MCP Profiles

| Ecosystem / Tool | Execution Model | Recommended SwarmCNS Connection Pattern |
| :--- | :--- | :--- |
| **OpenAI (ChatGPT Scheduled Tasks / Codex)** | Cloud scheduled tasks, Codex CLI, and Codex Cloud sandboxes | Track recurring ChatGPT tasks in `_cns/AUTOMATIONS.md`; wire Codex CLI/Cloud with `cns/CNS_AGENT_RULES.md`, [Agent Permissions presets](../AGENT_PERMISSIONS.md), and Step 3 `pull -> claim -> push`. |
| **Anthropic (Claude Code / Cowork / Scheduled Tasks)** | Desktop executive app, terminal coding agent, and scheduled tasks | Register `--client claude` in user-level MCP config (`--profile cos` for Cowork/Desktop; `--profile full` or direct `cns/epic.py` CLI with `.claude/settings.json` allowlists for Claude Code) and record recurring tasks in `_cns/AUTOMATIONS.md`. |
| **Google (Gemini / Antigravity / OS Assistants)** | Interactive IDE swarms, scheduled automations, and local desktop workflows | Use native `cns/CNS_AGENT_RULES.md`, [Agent Permissions presets](../AGENT_PERMISSIONS.md), `board post --to-epic`, `board watch --wake-on-message`, and `--role program-lead` supervision. |
| **Grok Bot** | Shared user cloud computer (with native bot-to-bot DMs & group chats) + optional desktop local execution | **Shared cloud-computer bonus:** Because a user's Grok Bots share one cloud computer, cloning one private SwarmCNS repo there lets all of them coordinate locally via `flock` immediately while syncing via `git push`/`pull` with bots on other platforms or local machines! For local workstation inspection, enable `Settings -> Computer` + Auto-review Allow rule in the desktop app — see [Connecting Grok Bot to Your Live SwarmCNS Board](../AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-swarmcns-board). |
| **OpenClaw** | Always-on 24/7 Chief of Staff hub (Telegram, WhatsApp, Slack, Discord, web) | Register `~/.cns/bin/cns mcp config --repo <path> --profile cos --client openclaw` in `~/.openclaw/openclaw.json` for morning briefings, `"card it"` triage, and CRM due radar (`cns_ops_due`). |
| **Dot / Duet / Custom MCP & GitHub Actions Crons** | Custom MCP connectors, agent SDKs, webhook workers, and scheduled CI workflows | Generate generic `stdio` JSON via `--client generic` (`--profile readonly` or `cos`), or run a scoped bot clone executing Step 3's `pull -> claim -> push` loop with a dedicated SSH key. |

**Least-Privilege MCP Profiles & Per-Bot Identities:**

- **`readonly` (`35` tools):** Observer bots, analytics/radar readers, and read-only briefings (includes PII-masked `cns_ops_due`, `cns_autopilot_report`, and `cns_housekeep_plan`).
- **`owner_readonly` (`35` tools):** Remote personal assistants over authenticated loopback HTTP MCP (`cns mcp serve --transport http`) with owner-authorized private-stream read access and zero writes.
- **`inbox_only` (`2` tools):** Blind external alert/triage intake (`cns_intake_add` + creator-scoped `cns_intake_resolve`).
- **`core` (`20` tools, default):** Compact high-signal coding/swarm surface (`CORE_PROFILE_TOOLS`).
- **`cos` (`71` tools):** Chief of Staff and orchestration hubs (**OpenClaw**, **Claude Cowork**, **Dot**, **Duet**, personal coordinators) that create cards/bugs, post board updates, add Owner Inbox directives, and trigger checkpoints, opt-in `$0` self-housekeeping (`cns_housekeep_run`), or emergency pauses.
- **`full` (`73` tools):** Reserved for execution bots authorized to call `cns_claim` and `cns_release` (all zero-trust sandbox, quota, and dangerous-card gates remain enforced).
- **Per-bot identities & SSH signing keys:** Give every autonomous bot and scheduled job its own `--agent <bot-id>` handle (e.g., `cos-chief`, `gtm-prospector`, `radar-cron`, `sre-triage`). In `team.mode: multi_user`, enroll each bot in `team.members` with its own SSH key in `cns/allowed_signers` and isolated `refs/eos/users/<bot>` shard (`refs/eos/board` in `solo` mode; `refs/eos/control` for Leader) so compromised or misbehaving bots can be revoked instantly with `epic.py team kick <bot>`.

See the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) for the complete 73-tool matrix, MCP resources, and built-in briefing prompts.

### Connecting External Databases & SaaS (Postgres, MySQL, SQLite, Salesforce, Stripe)

**GitHub does not host persistent live databases**, and you should **never commit mutable binary SQLite files (`*.sqlite`, `*.db`)** into Git for multi-bot coordination — binary files cannot merge cleanly when two bots write concurrently and bloat repository history rapidly. Connect live transactional systems using one of three patterns:

| Integration Pattern | Status | How It Works | Best For | Tradeoffs & Guardrails |
| :--- | :--- | :--- | :--- | :--- |
| **Pattern 1 — Snapshot-to-Git Bridge** | **Works today** | A scheduled bot or GitHub Action queries Postgres, MySQL, Salesforce, or Stripe using scoped secrets, strips/redacts PII, and pins sanitized JSON or Markdown via `epic.py snapshot` + `git commit` + `git push`. | Weekly revenue metrics, cohort KPIs, market radar extracts, support ticket counts, CRM summaries, and audit evidence. | Bots get grounded data on `git pull` with **zero DB credentials** on worker hosts; `epic.py stale --strict` automatically flags `done` cards when source metrics change. Data freshness equals snapshot cadence. |
| **Pattern 2 — External MCP/API Gateways + SwarmCNS Control Plane** | **Works today** | Bots query live Postgres, Salesforce, Stripe, or support SaaS directly through their own dedicated MCP servers or REST APIs, while SwarmCNS coordinates card claims, `owns_paths`, append-only `DECISIONS.md`, approvals, and cross-bot handoffs. | Real-time customer support triage, live billing lookups, interactive sales enrichment, and production SRE ops. | Separates live data queries from workflow locks cleanly; keep DB/SaaS tokens in host secret stores (never in Git) and gate write-back mutations behind `DECISIONS.md` or human approval. |
| **Pattern 3 — Optional Enterprise Extensions** | **Extensible** | Author a custom optional SwarmCNS module (`modules/<name>/`) or implement an allowlisted custom `board.transport` adapter (Postgres, Redis, or HTTP relay) enabled per host in `.cns-local/policy.json` (`0600`). | Teams needing millisecond cross-cloud board locking or custom domain card schemas/Dashboard tabs without forking or bloating core EOS. | Unallowlisted `board.transport` specs fail closed (`BoardPolicyError`); custom modules must stay pure Python 3.10+ stdlib + `PyYAML` with zero cross-module imports. |

See the [Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) and [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md#pluggable-boardtransport-sub-second-real-time-sync) for building Pattern 3 extensions safely.

### Founder Guardrails & Human-in-the-Loop Governance

1. **Append-only `_cns/DECISIONS.md` for policy & rules:** Encode pricing tiers, discount caps, brand voice rules, outreach etiquette, and compliance boundaries as numbered `D-YYYYMMDD-NN` rulings (`epic.py validate --strict` checks Git history against silent edits).
2. **Master Policy ceilings & Root Human Escapes:** Configure `~/.cns/master_policy.yaml` on your control host so monotonic policy precedence (`escalate_and_wait < decide_and_notify < auto_decide`) prevents any repo config from widening bot autonomy. Require explicit human approval (`awaiting: owner` / `_cns/OWNER_INBOX.md`) before external ad spend, outbound customer/investor emails, contract signatures, or live production publishing — **Root Human Escapes** (`trust allow-unsandboxed`, `--override-quota`, `team kick`, `--allow-high-risk`) are never exposed over MCP.
3. **Per-card & daily spend budgets:** Set daily caps in `.cns-local/device_profile.json` (or Dashboard **Identity & Team Governance**) and add card-level `budget:` limits (`max_tokens`, `max_cost_usd`, `max_wall_minutes`, `on_exceed: pause_and_escalate`) so runaway loops auto-pause and escalate at 100%.
4. **1-Click Emergency Pause:** Halt every blueprint, vendor, and machine simultaneously via `epic.py board pause`, `cns_pause`, or the Dashboard **Pause** button until the Leader runs `board resume`.
5. **14-Language Dashboard & Program Orchestrator rollups:** Monitor every stream simultaneously in the **14-language SwarmCNS Dashboard** (including multi-monitor **`↗ Pop Out`** tabs, **`🔔 Alerts`** notifications, and Multi-Repo Portfolio mode), paired with an optional **Interactive Program Orchestrator** (`--role program-lead`) delivering attributed **Running State of Play** rollups (`@bot | host | tool | epic | card`).

### Keeping CI Lightweight on High-Frequency Ops Repos

Autonomous bot fleets and scheduled automations commit dozens of times per day. On private repositories with metered GitHub Actions minutes, keep CI fast and inexpensive with two workflow rules:

- **Cancel superseded runs (`concurrency` + `cancel-in-progress: true`):** Included by default in [examples/ci/cns-validate.yml](../../examples/ci/cns-validate.yml) so rapid bot pushes cancel stale in-flight runs immediately.
- **Ignore non-code SwarmCNS paths on heavy app workflows (`paths-ignore`):** Add `paths-ignore` for `specs/**`, `docs/**`, and `**.md` on heavy build, container, and deploy workflows while keeping the lightweight ~15-second SwarmCNS validation workflow running on every push and PR.

```yaml
# Example: add concurrency + paths-ignore to your heavy build/deploy workflow
# (keep .github/workflows/cns-validate.yml running on EVERY push)
on:
  pull_request:
    paths-ignore:
      - 'specs/**'
      - 'docs/**'
      - '**.md'
  push:
    branches: [main]
    paths-ignore:
      - 'specs/**'
      - 'docs/**'
      - '**.md'

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

See [examples/ci/cns-validate.yml](../../examples/ci/cns-validate.yml), the [Installation Guide](../INSTALLATION.md#optional-automated-github-actions-ci), and [Saving Private-Repo CI Minutes During High-Velocity Swarms](CNS_BEST_PRACTICES_HANDBOOK.md#saving-private-repo-ci-minutes-during-high-velocity-swarms) for complete setup details.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Custom streams, `CRM-*` schemas, `--with-module ops`, private `.gitignore`d pipelines, and PII guards.
- **[SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md)** — Strictly read-only multi-plane DevOps/SRE health rounds, `INC-*`/`BUG-*` quarantine, and blameless postmortems.
- **[Knowledge Base & Non-Code Collaboration Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Zero-code repositories, Deferred Ideas, watchlists, Knowledge Graph, and Rolling Phased Chat.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Connect OpenClaw, Claude Cowork/Desktop, Antigravity, Cursor, Codex, VS Code, or custom MCP agents over `stdio` or loopback HTTP.
- **[Agent Terminal Permissions & Grok Bot Setup](../AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-swarmcns-board)** — Defensive Allow/Deny presets and local Grok Bot board/MCP integration.
- **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Cross-device `board sync`, SSH-signed per-user refs, invites, moderation, and pluggable `BoardTransport`.
- **[Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)** — Hardened Docker/GPU worker nodes and cloud runner markers.
- **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** & **[Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md)** — Automated policy ceilings, Skeptic QA, and interactive `--role program-lead` supervision.
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** — Build optional domain modules (`modules/<name>/`) without bloating core EOS.
- **[Security Model](../../SECURITY.md)** — Zero-trust verification, prompt-injection fencing, and budget/quota guarantees.

[↑ Back to Top](#table-of-contents)
