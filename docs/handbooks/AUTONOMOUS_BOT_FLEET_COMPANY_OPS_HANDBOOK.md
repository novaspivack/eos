# Running a Company or Autonomous Bot Fleet on a Private EOS Repo

**Your bots can already talk; EOS makes them coordinate.** This handbook explains how to unify all three layers of modern AI work — **interactive IDE coding swarms**, **always-on assistant and ops bots** (OpenAI/ChatGPT/Codex, Claude/Cowork, Gemini/Antigravity/OS assistants, Grok Bot, OpenClaw, Dot, Duet, and custom MCP bots), and **scattered scheduled tasks and chat automations** (ChatGPT scheduled tasks, Claude scheduled tasks, Antigravity automations/schedules, and GitHub Actions crons) — on a single private, vendor-independent **EOS (Epic Operating System)** Git repository.

## Table of Contents

1. [The Problem EOS Solves: Stopping Duplicate Actions Across Tools & Automations](#1-the-problem-eos-solves-stopping-duplicate-actions-across-tools--automations)
2. [Five Standalone Bot Fleet Blueprints (Start With Just One)](#2-five-standalone-bot-fleet-blueprints-start-with-just-one)
3. [Structuring Departmental Epics, Streams & `_eos/AUTOMATIONS.md`](#3-structuring-departmental-epics-streams--_eosautomationsmd)
4. [Distributed Multi-Machine Bot Sync Protocol](#4-distributed-multi-machine-bot-sync-protocol)
5. [Connecting Heterogeneous Bots & Automations Safely](#5-connecting-heterogeneous-bots--automations-safely)
6. [Connecting External Databases & SaaS (Postgres, MySQL, SQLite, Salesforce, Stripe)](#6-connecting-external-databases--saas-postgres-mysql-sqlite-salesforce-stripe)
7. [Founder Guardrails & Human-in-the-Loop Governance](#7-founder-guardrails--human-in-the-loop-governance)
8. [Keeping CI Lightweight on High-Frequency Ops Repos](#8-keeping-ci-lightweight-on-high-frequency-ops-repos)
9. [Related Documentation](#9-related-documentation)

---

## 1. The Problem EOS Solves: Stopping Duplicate Actions Across Tools & Automations

Picture an everyday race condition that happens the moment a founder or team runs more than one bot or scheduled automation:

- Your **email triage automation** and your **personal assistant bot** both draft and send replies to the same inbound thread two minutes apart.
- Your **prospecting swarm** and an **overnight scheduled outreach job** pitch the exact same customer twice with slightly different pricing.
- Two separate **monitoring bots** notice the same production alert and concurrently trigger conflicting external actions or duplicate incident escalations.

Even when bots inside a single vendor app can message each other directly (for example, Grok Bot DMs and group chats), **bot-to-bot chat is fire-and-forget texting** — and bots across different vendors (ChatGPT/Codex, Claude/Cowork, Gemini/Antigravity, Grok Bot, OpenClaw, Dot, Duet, and IDE swarms) do not share a message board, work ledger, schedule registry, or approval gate at all.

Think of **GitHub (or any private Git remote) as a serverless, versioned company database** and **EOS** as the vendor-independent coordination layer bridging all three layers:

1. **Interactive IDE coding swarms** (Antigravity, Claude Code, Codex, Grok Build / Cursor, Windsurf).
2. **Always-on assistant and ops bots** (Grok Bot, OpenClaw, Claude Cowork, Dot, Duet, OS assistants, custom MCP/cloud bots).
3. **Scattered scheduled tasks and chat automations** (ChatGPT scheduled tasks, Claude scheduled tasks, Antigravity automations/schedules, GitHub Actions crons) — inventoried in one central **`_eos/AUTOMATIONS.md`** registry instead of forgotten across five dashboards.

Here is what EOS adds mechanically — both **within one platform** and **across completely different vendors**:

- **Atomic `epic.py claim` + Git push-lock + `claim_epoch` fencing:** Before replying to an email, pitching a prospect, or firing an external action, a bot claims the card and pushes the 1-file lock. If a second bot or scheduled automation on another platform tries to claim the same target concurrently, Git's non-fast-forward push check and EOS's monotonic `claim_epoch` fail closed immediately — preventing duplicate actions before they happen.
- **Append-only `_eos/DECISIONS.md` audit trail:** Records who decided what and why (pricing, brand rules, outreach policies, architecture rulings) and verifies against Git history that past rulings are never silently rewritten.
- **SHA-256 evidence & verification gates (`epic.py verify` + `epic.py snapshot`):** Work only counts as `done` when real command receipts or hashed external snapshots exist, and `epic.py stale --strict` catches post-completion drift automatically.
- **Per-card budgets & human approval queues (`_eos/OWNER_INBOX.md`):** Caps runaway token/dollar/wall-time spend per card and routes high-impact external actions (spend, outbound campaigns, legal/prod changes) through one unified human approval queue.
- **Immediate commit-and-push discipline:** Because cloud bots and scheduled automations run on separate machines, **every record change** (card update, CRM touch, campaign note, decision, snapshot) **MUST be committed and pushed immediately** (`pull -> edit/claim -> commit -> push + board sync`) so every other bot sees the latest state right away with zero database servers to operate.

[↑ Back to Top](#table-of-contents)

---

## 2. Five Standalone Bot Fleet Blueprints (Start With Just One)

You do **not** need to run an entire company on Day 1. Pick **any single blueprint below** and run it inside one private Git repository — then compose additional blueprints over time as your fleet grows:

| # | Standalone Blueprint | Typical Agents & Automations | Core EOS Mechanics | Key Guardrail |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Personal Assistant Fleet & Chief of Staff** | Calendar/Email bot, Social bot, Research bot, Admin bot, scattered ChatGPT/Claude/Antigravity scheduled tasks + a Chief of Staff (`--role program-lead`) bot | One private EOS repo bridging all vendors; `_eos/AUTOMATIONS.md` tracks every recurring schedule; Chief of Staff delivers unified briefings and routes approvals via `_eos/OWNER_INBOX.md`. | Atomic `claim` prevents two personal bots from double-replying to the same email or double-booking the same slot. |
| **2** | **Go-To-Market, Sales & Prospecting Swarm** | Signal-hunter bots, prospectors, message-drafters, inbound responders, and pipeline handoff agents | `--with-module ops` `CRM-*` cards (`contact`, `org`, `pipeline_stage`, `next_due`) + atomic `claim` + `board reserve` on account/domain keys; `epic.py ops due` surfaces overdue follow-ups. | Two bots **never** pitch the same prospect twice; `awaiting: owner` gates every external outreach batch; hard PII guard blocks unredacted secrets/PII from tracked Git commits. |
| **3** | **Research, Markets & Topic Intelligence Radar** | Scheduled monitoring bots (`epic.py snapshot`), triage/analysis bots deciding what matters, evidence-grounded report writers, and user-notification bots | Standing `WCH` (watchlist), `NOT` (research notes), and `PAP` (literature/reports) streams; `epic.py snapshot` pins raw API/web/market extracts with SHA-256 hashes; `stale --strict` flags reports when underlying market data shifts. | Every claim in a briefing traces back to a SHA-256 pinned snapshot instead of hallucinated summaries. |
| **4** | **Infrastructure & SRE Ops Team** | Multi-plane monitoring bots (logs, cloud infra, error trackers, CI/CD) + safe remediation agents | Shared `INC-*` and `BUG-*` cards deduplicate noisy alerts across planes; bots handle authorized Tier-1/Tier-2 fixes with `epic.py verify` receipts. | Tier-3 destructive or production-mutating decisions escalate cleanly via **Root Human Escapes** and monotonic `~/.eos/master_policy.yaml` ceilings. |
| **5** | **Full Multi-Department Company Operations** | Composes Blueprints 1–4 alongside Engineering coding swarms (`S1`–`S7`) and Company Ideas (`IDE`) | Color-coded departmental streams in `eos_repo_config.yaml`, cross-department `related:`/`decisions:` links in the Dashboard **Knowledge Graph**, and a `--role program-lead` Program Orchestrator delivering attributed **State of Play** rollups. | One 1-click **Emergency Pause** halts every department across every vendor and machine simultaneously. |

[↑ Back to Top](#table-of-contents)

---

## 3. Structuring Departmental Epics, Streams & `_eos/AUTOMATIONS.md`

Model each workflow or department as its own stream or epic folder under `specs/` (wired via `streams:` in `eos/eos_repo_config.yaml`). Standing ledger stages (`CRM`, `WCH`, `IDE`, `NOT`, `PAP`) validate strictly on `epic.py checkpoint` without cluttering engineering `epic.py ready` queues.

| Stream / Department | Recommended Layout & Stream `kind` | Key Cards, Stages & EOS Safeguards |
| :--- | :--- | :--- |
| **Personal / Chief of Staff** | `specs/EPIC_001_COS` (`epic_stream`) + `_eos/AUTOMATIONS.md` | Daily briefings, inbox triage cards, and the central `_eos/AUTOMATIONS.md` registry cataloging every recurring ChatGPT, Claude, Antigravity, Grok Bot, or GitHub Actions schedule (owner, cadence, target epic, kill switch). |
| **GTM, Sales & CRM** | `specs/EPIC_002_CRM` (`epic_stream`) + `specs/EPIC_003_MKT` + `--with-module ops` | `CRM-*` cards (`contact`, `org`, `pipeline_stage`, `cadence_days`, `last_touch`, `next_due`) queried via `epic.py ops due`; hard PII-commit guard fails `validate --strict` on tracked secrets/PII, while gitignored `eos/eos_local_streams.yaml` keeps confidential deals off the remote. |
| **Research & Radar** | `specs/EPIC_004_WCH` (`epic_stream` or `WATCHLIST.md` `markdown_table`) + `specs/EPIC_005_NOT` | `WCH` market/topic watchlists, `NOT` standing digests, and `PAP` grounded reports (optionally pair with `--with-module theory` for hypothesis graphs). |
| **Infrastructure & SRE** | `specs/EPIC_006_OPS` (`epic_stream`) + `ops/runbooks/` (`markdown_dir`) + `--with-module releases` | `INC-*` incident deduplication, `BUG-*` escalations, SLA triage queues, and release-train gates (`epic.py rel gate-check`). |
| **Engineering** | `specs/EPIC_007_ENG` (`epics_dir`) | `S1`–`S7` delivery cards with disjoint `owns_paths:`, `depends_on:` DAGs, `epic.py verify` receipts, and SHA-256 `evidence_hashes:`. |
| **Ideas Backlog** | `specs/EPIC_099_IDE` (`epic_stream`) | `stage: IDE`, `status: deferred` parking lot; promote approved ideas cross-epic via `epic.py status IDE-01 moved --moved-to ...` so full provenance stays intact. |

### Enable the Ops Module and Initialize Streams

```sh
# 1. Install or upgrade EOS with the optional ops module for CRM cadence & PII guards
python3 /path/to/eos/scripts/install.py --destination /path/to/fleet-repo --upgrade --with-module ops

# 2. Initialize only the blueprints you need (use --light for compact ledger streams)
python3 eos/epic.py init --epic specs/EPIC_001_COS --id EPIC_001_COS --title "Personal Assistant & Chief of Staff" --light
python3 eos/epic.py init --epic specs/EPIC_002_CRM --id EPIC_002_CRM --title "Sales & Prospecting CRM" --light
python3 eos/epic.py init --epic specs/EPIC_004_WCH --id EPIC_004_WCH --title "Research & Market Radar" --light
python3 eos/epic.py init --epic specs/EPIC_006_OPS --id EPIC_006_OPS --title "Infrastructure & SRE Ops" --light
```

Configure `streams:` in `eos/eos_repo_config.yaml` so every blueprint renders as its own color-coded lane in the Dashboard **Kanban** and **Knowledge Graph** (and keep confidential personal/investor CRM in gitignored `eos/eos_local_streams.yaml` — see the [CRM, Outreach & Ops Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md#3-private-gitignored-streams-and-safe-sharing)):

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

[↑ Back to Top](#table-of-contents)

---

## 4. Distributed Multi-Machine Bot Sync Protocol

On a single workstation, EOS coordinates sessions instantaneously with POSIX `flock`. Across separate cloud runners, laptops, scheduled tasks, and multi-vendor bot hosts, **Git is the synchronization bus**. Follow this deterministic 5-step loop for every bot action so distributed agents never duplicate outreach, double-reply, or act on stale state.

1. **Pull latest state first (`git pull --rebase` + `board sync --pull-only`):** Fetch both tracked cards/decisions on `main` and live cross-bot presence, messages, and reservations from hidden orphan Git refs.
2. **Claim and push the 1-file lock (`epic.py claim` + `git push`):** Claim the card with explicit `--owns-paths` (and bump monotonic `claim_epoch`), then immediately commit and push just the claimed card file *before* taking any external action. Git's non-fast-forward rejection turns concurrent claims from two different platforms into an immediate conflict alert instead of a duplicate email or double-pitched prospect.
3. **Commit work deliverables or external snapshots immediately:** Commit drafted responses, CRM touch updates (`epic.py ops touch`), or external API/analytics/database snapshots (`epic.py snapshot`) as soon as they are produced.
4. **Release, checkpoint, and push to `main`:** Run `epic.py release`, `epic.py checkpoint`, and `git push` immediately so every other bot sees the completed work and updated SHA-256 evidence hashes.
5. **Sync the Cross-Session Board (`epic.py board sync`):** Push presence, handoff messages, reservations, and Pause/Resume state onto hidden orphan Git refs (`refs/eos/board` in `solo` mode, or SSH-signed per-bot `refs/eos/users/<bot>` + Leader `refs/eos/control` in `multi_user` mode) without polluting `main`'s commit log.

```sh
# 1. Pull latest state and remote board presence/reservations
git pull --rebase origin main
python3 eos/epic.py board sync --pull-only

# 2. Claim a card, then commit and push the 1-file lock BEFORE taking action
python3 eos/epic.py claim CRM-01 --epic specs/EPIC_002_CRM --agent gtm-prospector --owns-paths outreach/acme-draft.md
git add specs/EPIC_002_CRM/_eos/work/CRM-01.md
git commit -m "claim(gtm-prospector): lock EPIC_002_CRM/CRM-01"
git push origin main

# 3. Pin an external market, analytics, or CRM extract as hash-tracked evidence (optional)
python3 eos/epic.py snapshot weekly-signals --epic specs/EPIC_004_WCH --from-file /path/to/signals.json --format json --source "market-radar" --card WCH-01

# 4. Release, checkpoint, push deliverables, and sync board state
python3 eos/epic.py release CRM-01 --epic specs/EPIC_002_CRM --agent gtm-prospector --status done --note "Draft ready for owner approval"
python3 eos/epic.py checkpoint --epic specs/EPIC_002_CRM
git add specs/EPIC_002_CRM outreach/acme-draft.md
git commit -m "done(gtm-prospector): complete EPIC_002_CRM/CRM-01"
git push origin main
python3 eos/epic.py board sync --push-only
```

> [!IMPORTANT]
> **Never batch card state changes locally on cloud bots or scheduled jobs:** Because cloud containers and scheduled tasks may exit immediately after one turn, treat `commit + push + board sync` as part of every record mutation — not an end-of-day chore.

[↑ Back to Top](#table-of-contents)

---

## 5. Connecting Heterogeneous Bots & Automations Safely

Real founders and teams run heterogeneous tools side by side across completely different vendors. Wire each platform using least-privilege permissions, distinct per-bot identities, and the Global Trusted CLI (`~/.eos/bin/eos`):

| Ecosystem / Tool | Execution Model | Recommended EOS Connection Pattern |
| :--- | :--- | :--- |
| **OpenAI (ChatGPT Scheduled Tasks / Codex)** | Cloud scheduled tasks, Codex CLI, and Codex Cloud sandboxes | Track recurring ChatGPT tasks in `_eos/AUTOMATIONS.md`; wire Codex CLI/Cloud with `eos/EOS_AGENT_RULES.md`, [Agent Permissions presets](../AGENT_PERMISSIONS.md), and Section 4 `pull -> claim -> push`. |
| **Anthropic (Claude Code / Cowork / Scheduled Tasks)** | Desktop executive app, terminal coding agent, and scheduled tasks | Register `--client claude` in user-level MCP config (`--profile cos` for Cowork/Desktop; `--profile full` or direct `eos/epic.py` CLI with `.claude/settings.json` allowlists for Claude Code) and record recurring tasks in `_eos/AUTOMATIONS.md`. |
| **Google (Gemini / Antigravity / OS Assistants)** | Interactive IDE swarms, scheduled automations, and local desktop workflows | Use native `eos/EOS_AGENT_RULES.md`, [Agent Permissions presets](../AGENT_PERMISSIONS.md), `board post --to-epic`, `board watch --wake-on-message`, and `--role program-lead` supervision. |
| **Grok Bot** | Shared user cloud computer (with native bot-to-bot DMs & group chats) + optional desktop local execution | **Shared cloud-computer bonus:** Because a user's Grok Bots share one cloud computer, cloning one private EOS repo there lets all of them coordinate locally via `flock` immediately while syncing via `git push`/`pull` with bots on other platforms or local machines! For local workstation inspection, enable `Settings -> Computer` + Auto-review Allow rule in the desktop app — see [Connecting Grok Bot to Your Live EOS Board](../AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-eos-board). |
| **OpenClaw** | Always-on 24/7 Chief of Staff hub (Telegram, WhatsApp, Slack, Discord, web) | Register `~/.eos/bin/eos mcp config --repo <path> --profile cos --client openclaw` in `~/.openclaw/openclaw.json` for morning briefings, `"card it"` triage, and CRM due radar (`eos_ops_due`). |
| **Dot / Duet / Custom MCP & GitHub Actions Crons** | Custom MCP connectors, agent SDKs, webhook workers, and scheduled CI workflows | Generate generic `stdio` JSON via `--client generic` (`--profile readonly` or `cos`), or run a scoped bot clone executing Section 4's `pull -> claim -> push` loop with a dedicated SSH key. |

### Least-Privilege MCP Profiles & Per-Bot Identities

Always install the Global Trusted CLI (`scripts/install_global.py`) and register EOS MCP in **user-level** client config — never commit `.mcp.json` inside your repository:

1. **Choose the narrowest MCP profile (`readonly` vs. `cos` vs. `full`):**
   - **`readonly` (`13` tools):** Give this to observer bots, analytics/radar readers, and read-only briefings (includes PII-masked `eos_ops_due`).
   - **`cos` (`26` tools, default):** Give this to Chief of Staff and orchestration hubs (**OpenClaw**, **Claude Cowork**, **Dot**, **Duet**, personal coordinators) that create cards/bugs, post board updates, add Owner Inbox directives, and trigger checkpoints or emergency pauses.
   - **`full` (`28` tools):** Reserve for execution bots authorized to call `eos_claim` and `eos_release` (all zero-trust sandbox, quota, and dangerous-card gates remain enforced).
2. **Assign distinct per-bot identities and SSH signing keys:** Give every autonomous bot and scheduled job its own `--agent <bot-id>` handle (for example `cos-chief`, `gtm-prospector`, `radar-cron`, `sre-triage`). In `team.mode: multi_user`, enroll each bot in `team.members` with its own SSH key in `eos/allowed_signers` and isolated `refs/eos/users/<bot>` shard so compromised or misbehaving bots can be revoked instantly with `epic.py team kick <bot>`.

```sh
# 1. Install the Global Trusted CLI (~/.eos/bin/eos) once per bot host
python3 /path/to/eos/scripts/install_global.py

# 2. Print user-level MCP config for a Chief of Staff or read-only observer bot
~/.eos/bin/eos mcp config --repo /path/to/fleet-repo --profile cos --client openclaw --agent cos-chief
~/.eos/bin/eos mcp config --repo /path/to/fleet-repo --profile readonly --client generic --agent radar-observer
```

See the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) for the complete 28-tool matrix, MCP resources, and built-in briefing prompts.

[↑ Back to Top](#table-of-contents)

---

## 6. Connecting External Databases & SaaS (Postgres, MySQL, SQLite, Salesforce, Stripe)

**GitHub does not host persistent live databases**, and you should **never commit mutable binary SQLite files (`*.sqlite`, `*.db`)** into Git for multi-bot coordination — binary files cannot merge cleanly when two bots write concurrently and bloat repository history rapidly.

Instead, keep live transactional data in your existing database or SaaS system and connect it to EOS using one of three clean patterns:

| Integration Pattern | Status | How It Works | Best For | Tradeoffs & Guardrails |
| :--- | :--- | :--- | :--- | :--- |
| **Pattern 1 — Snapshot-to-Git Bridge** | **Works today** | A scheduled bot or GitHub Action queries Postgres, MySQL, Salesforce, or Stripe using scoped secrets, strips/redacts PII, and pins sanitized JSON or Markdown via `epic.py snapshot` + `git commit` + `git push`. | Weekly revenue metrics, cohort KPIs, market radar extracts, support ticket counts, CRM summaries, and audit evidence. | Bots get grounded data on `git pull` with **zero DB credentials** on worker hosts; `epic.py stale --strict` automatically flags `done` cards when source metrics change. Data freshness equals snapshot cadence. |
| **Pattern 2 — External MCP/API Gateways + EOS Control Plane** | **Works today** | Bots query live Postgres, Salesforce, Stripe, or support SaaS directly through their own dedicated MCP servers or REST APIs, while EOS coordinates card claims, `owns_paths`, append-only `DECISIONS.md`, approvals, and cross-bot handoffs. | Real-time customer support triage, live billing lookups, interactive sales enrichment, and production SRE ops. | Separates live data queries from workflow locks cleanly; keep DB/SaaS tokens in host secret stores (never in Git) and gate write-back mutations behind `DECISIONS.md` or human approval. |
| **Pattern 3 — Optional Enterprise Extensions** | **Extensible** | Author a custom optional EOS module (`modules/<name>/`) or implement an allowlisted custom `board.transport` adapter (Postgres, Redis, or HTTP relay) enabled per host in `.eos-local/policy.json` (`0600`). | Teams needing millisecond cross-cloud board locking or custom domain card schemas/Dashboard tabs without forking or bloating core EOS. | Unallowlisted `board.transport` specs fail closed (`BoardPolicyError`); custom modules must stay pure Python 3.10+ stdlib + `PyYAML` with zero cross-module imports. |

### Pattern 1 Example: Snapshot-to-Git Bridge

```sh
# 1. Query Postgres/API into a sanitized JSON file outside the repo (or pipe via --stdin)
#    Ensure PII fields are aggregated or redacted BEFORE pinning into Git!
python3 /path/to/fleet-repo/scripts/export_sanitized_kpis.py > /tmp/stripe_mrr_summary.json

# 2. Pin the sanitized extract into the epic with SHA-256 provenance and attach to a card
python3 eos/epic.py snapshot stripe-mrr --epic specs/EPIC_006_OPS --from-file /tmp/stripe_mrr_summary.json --format json --source "stripe-kpi-job" --card S1-02

# 3. Commit and push so every bot across every machine sees the exact same grounded snapshot
git add specs/EPIC_006_OPS/evidence/snapshots/
git commit -m "snapshot(ops-bot): pin weekly stripe-mrr summary"
git push origin main
```

See the [Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) and [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md#pluggable-boardtransport-sub-second-real-time-sync) for building Pattern 3 extensions safely.

[↑ Back to Top](#table-of-contents)

---

## 7. Founder Guardrails & Human-in-the-Loop Governance

Autonomous bots and scheduled tasks move fast — which means guardrails must live in mechanical files and host ceilings rather than hopeful prompt instructions. EOS gives founders five layered controls over a cross-vendor fleet:

1. **Append-only `_eos/DECISIONS.md` for policy & rules:** Encode pricing tiers, discount caps, brand voice rules, outreach etiquette, and compliance boundaries as numbered `D-YYYYMMDD-NN` rulings. `epic.py validate --strict` verifies against Git history that no bot silently edits or deletes a past ruling.
2. **Master Policy ceilings & Root Human Escapes:** Configure `~/.eos/master_policy.yaml` on your control host so monotonic policy precedence (`escalate_and_wait < decide_and_notify < auto_decide`) prevents any repo config from widening bot autonomy. Require explicit human approval (`awaiting: owner` / `_eos/OWNER_INBOX.md`) before external ad spend, outbound customer/investor emails, contract signatures, or live production publishing — and remember that **Root Human Escapes** (`trust allow-unsandboxed`, `--override-quota`, `team kick`, `--allow-high-risk`) are never exposed over MCP.
3. **Per-card & daily spend budgets:** Set daily caps in `.eos-local/device_profile.json` (or the Dashboard **Identity & Team Governance** modal) and add card-level `budget:` limits (`max_tokens`, `max_cost_usd`, `max_wall_minutes`, `on_exceed: pause_and_escalate`) so runaway research, outreach, or coding loops auto-pause and escalate at 100% rather than burning through API credits overnight.
4. **1-Click Emergency Pause:** Halt the entire fleet across every blueprint, vendor, and machine in one step from the CLI (`epic.py board pause --message "..."`), MCP (`eos_pause`), or the Dashboard **Pause** button. While paused, new card claims, path reservations, and agent card creation fail closed until the human Leader explicitly runs `board resume`.
5. **Live visibility in the 14-Language Dashboard & Program Orchestrator rollups:** Monitor every stream simultaneously in the **14-language EOS Dashboard** (including multi-monitor **`↗ Pop Out`** tabs, **`🔔 Alerts`** browser notifications, and Multi-Repo Portfolio mode), and pair multi-swarm runs with an optional **Interactive Program Orchestrator** (`--role program-lead`) delivering attributed **Running State of Play** rollups (`@bot | host | tool | epic | card`).

```sh
# Inspect monotonic Master -> Parent -> Project policy and 24h fleet spend
python3 eos/epic.py orchestrator policy --json
python3 eos/epic.py usage show --json

# Halt every bot across all streams immediately (1-click emergency brake)
python3 eos/epic.py board pause --message "Hold all outbound campaigns for pricing review" --by owner
python3 eos/epic.py board sync --push-only

# Serve the writable 14-language Dashboard locally (loopback 127.0.0.1 only)
python3 eos/epic.py site serve --writable --port 8765
```

[↑ Back to Top](#table-of-contents)

---

## 8. Keeping CI Lightweight on High-Frequency Ops Repos

An autonomous bot fleet and scheduled automations commit far more frequently than a human-only dev team — updating cards, logging CRM touches, pinning snapshots, and editing Markdown docs dozens of times a day. On private repositories with metered GitHub Actions minutes, running a full Docker build or end-to-end test suite on every bot commit burns minutes quickly.

Keep CI fast and inexpensive with two workflow rules:

- **Cancel superseded runs (`concurrency` + `cancel-in-progress: true`):** Included by default in [examples/ci/eos-validate.yml](../../examples/ci/eos-validate.yml) so rapid bot pushes immediately cancel stale in-flight validation runs.
- **Ignore non-code EOS paths on heavy app workflows (`paths-ignore`):** Add `paths-ignore` for `specs/**`, `docs/**`, and `**.md` on heavy build, container, and deploy workflows while keeping the lightweight ~15-second EOS validation workflow running on every push and PR.

```yaml
# Example: add concurrency + paths-ignore to your heavy build/deploy workflow
# (keep .github/workflows/eos-validate.yml running on EVERY push)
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

See [examples/ci/eos-validate.yml](../../examples/ci/eos-validate.yml), the [Installation Guide](../INSTALLATION.md#optional-automated-github-actions-ci), and [Saving Private-Repo CI Minutes During High-Velocity Swarms](EOS_BEST_PRACTICES_HANDBOOK.md#saving-private-repo-ci-minutes-during-high-velocity-swarms) for complete setup details.

[↑ Back to Top](#table-of-contents)

---

## 9. Related Documentation

- **[CRM, Outreach & Ops Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Custom streams, `CRM-*` schemas, `--with-module ops`, private `.gitignore`d pipelines, and PII guards.
- **[Knowledge Base & Non-Code Collaboration Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Zero-code repositories, Deferred Ideas, watchlists, Knowledge Graph, and Rolling Phased Chat.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Connect OpenClaw, Claude Cowork/Desktop, Antigravity, Cursor, Codex, VS Code, or custom MCP agents over `stdio`.
- **[Agent Terminal Permissions & Grok Bot Setup](../AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-eos-board)** — Defensive Allow/Deny presets and local Grok Bot board/MCP integration.
- **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Cross-device `board sync`, SSH-signed per-user refs, invites, moderation, and pluggable `BoardTransport`.
- **[Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)** — Hardened Docker/GPU worker nodes and cloud runner markers.
- **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** & **[Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md)** — Automated policy ceilings, Skeptic QA, and interactive `--role program-lead` supervision.
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** — Build optional domain modules (`modules/<name>/`) without bloating core EOS.
- **[Security Model](../../SECURITY.md)** — Zero-trust verification, prompt-injection fencing, and budget/quota guarantees.

[↑ Back to Top](#table-of-contents)
