# Running a Company or Autonomous Bot Fleet on a Private EOS Repo

This handbook explains how to run an entire company or multi-bot autonomous fleet — across **Grok Bot**, **OpenClaw**, **Claude Cowork / Claude Code**, **Codex**, **Dot**, **Duet**, and custom MCP or cloud bots — on a private Git-backed **EOS (Epic Operating System)** repository. It is written for founders, operators, Chief of Staff agents, and automation teams coordinating both non-code and code operations (GTM, marketing, sales/CRM, research, support, operations, and engineering) with zero SaaS lock-in.

## Table of Contents

1. [Why a Private Git-Backed EOS Repo Works as a Company Nervous System](#1-why-a-private-git-backed-eos-repo-works-as-a-company-nervous-system)
2. [Structuring Departmental Epics & Streams](#2-structuring-departmental-epics--streams)
3. [Distributed Multi-Machine Bot Sync Protocol](#3-distributed-multi-machine-bot-sync-protocol)
4. [Connecting Cloud & Desktop Bots Safely](#4-connecting-cloud--desktop-bots-safely)
5. [Connecting External Databases & SaaS (Postgres, MySQL, SQLite, Salesforce, Stripe)](#5-connecting-external-databases--saas-postgres-mysql-sqlite-salesforce-stripe)
6. [Founder Guardrails & Human-in-the-Loop Governance](#6-founder-guardrails--human-in-the-loop-governance)
7. [Keeping CI Lightweight on High-Frequency Ops Repos](#7-keeping-ci-lightweight-on-high-frequency-ops-repos)
8. [Related Documentation](#8-related-documentation)

---

## 1. Why a Private Git-Backed EOS Repo Works as a Company Nervous System

Think of **GitHub (or any private Git remote) as a serverless, versioned company database**. Instead of splitting company memory across five SaaS tools, spreadsheets, and isolated chat histories, every department reads and writes plain Markdown and YAML records in one private repository.

Because cloud and multi-device bots live on separate machines — your laptop, Grok Bot's cloud computer, an OpenClaw host, Claude Cowork, Codex Cloud, Dot, Duet, or custom Docker workers — **every record change MUST be committed and pushed immediately**. Whether a bot updates a card status, logs a CRM touch, saves a campaign brief, records a decision, or pins an external snapshot, immediate `commit + push + board sync` ensures every other bot sees the latest state right away with zero database servers to run.

- **Serverless, zero-SaaS database:** Core EOS runs on pure Python 3.10+ stdlib and `PyYAML` over plain Git files. You pay zero per-seat SaaS fees and retain 100% ownership of your company history forever.
- **Full Git audit trail and instant rollback:** Every card update, pricing ruling, campaign edit, and operational handoff carries a Git author, timestamp, and diff, and `epic.py validate --strict` verifies against `git HEAD` that past `_eos/DECISIONS.md` entries were never altered.
- **Unified non-code and code execution:** Marketing campaigns, sales/CRM follow-ups, research digests, and support escalations live side by side with engineering epics, linking directly via `related:` and `decisions:` edges in the Dashboard **Knowledge Graph**.
- **Built for heterogeneous bot fleets:** Coding bots (`Claude Code`, `Codex`, `Antigravity`, `Grok Build`), Chief of Staff hubs (`OpenClaw`, `Claude Cowork`), and cloud or personal assistants (`Grok Bot`, `Dot`, `Duet`, custom MCP runners) all coordinate against one schema and lock protocol.

[↑ Back to Top](#table-of-contents)

---

## 2. Structuring Departmental Epics & Streams

Model each business function as its own dedicated EOS stream or epic folder under `specs/` (or domain folders wired via `streams:` in `eos/eos_repo_config.yaml`). Standing ledger stages (`CRM`, `WCH`, `IDE`, `NOT`, `PAP`) validate strictly on `epic.py checkpoint` without cluttering engineering `epic.py ready` queues.

| Department | Recommended Layout & Stream `kind` | Key Cards, Stages & EOS Safeguards |
| :--- | :--- | :--- |
| **GTM & Marketing** | `specs/EPIC_001_MKT` (`epics_dir` / `epic_stream`) + `marketing/notes/` (`markdown_dir`) | `S1`–`S7` launch cards for positioning, landing pages, campaigns, and launch checklists; lock brand and pricing rules in `_eos/DECISIONS.md`. |
| **Sales & Partnerships (CRM)** | `specs/EPIC_002_CRM` (`epic_stream`) + `--with-module ops` | `CRM-*` cards (`contact`, `org`, `pipeline_stage`, `cadence_days`, `last_touch`, `next_due`) queried via `epic.py ops due`; hard PII-commit guard fails `validate --strict` on tracked secrets/PII, while gitignored `eos/eos_local_streams.yaml` keeps confidential deals off the remote. |
| **Research & Watchlist** | `specs/EPIC_003_WCH` (`epic_stream` or `WATCHLIST.md` `markdown_table`) + `specs/EPIC_004_NOT` | `WCH` competitor/vendor watchlists, `NOT` standing research digests, and `PAP` literature trackers (optionally pair with `--with-module theory` for hypothesis graphs). |
| **Support & Operations** | `specs/EPIC_005_OPS` (`epic_stream`) + `ops/runbooks/` (`markdown_dir`) + `--with-module releases` | `BUG-*` customer escalations, `INC-*` incident postmortems, SLA triage queues, and release-train gates (`epic.py rel gate-check`). |
| **Engineering** | `specs/EPIC_006_ENG` (`epics_dir`) | `S1`–`S7` delivery cards with disjoint `owns_paths:`, `depends_on:` DAGs, `epic.py verify` command receipts, and SHA-256 `evidence_hashes:`. |
| **Company Ideas Backlog** | `specs/EPIC_099_IDE` (`epic_stream`) | `stage: IDE`, `status: deferred` parking lot; promote approved ideas cross-epic via `epic.py status IDE-01 moved --moved-to ...` so full provenance stays intact. |

### Enable the Ops Module and Initialize Departmental Streams

```sh
# 1. Install or upgrade EOS with the optional ops module for CRM cadence & PII guards
python3 /path/to/eos/scripts/install.py --destination /path/to/company-repo --upgrade --with-module ops

# 2. Initialize departmental epics (use --light for compact ledger streams)
python3 eos/epic.py init --epic specs/EPIC_001_MKT --id EPIC_001_MKT --title "GTM & Launch Operations"
python3 eos/epic.py init --epic specs/EPIC_002_CRM --id EPIC_002_CRM --title "Sales & Partnerships CRM" --light
python3 eos/epic.py init --epic specs/EPIC_005_OPS --id EPIC_005_OPS --title "Support & Operations" --light
python3 eos/epic.py init --epic specs/EPIC_099_IDE --id EPIC_099_IDE --title "Company Ideas Backlog" --light
```

Configure `streams:` in `eos/eos_repo_config.yaml` so every department renders as its own color-coded lane in the Dashboard **Kanban** and **Knowledge Graph** (and keep confidential founder/investor CRM in gitignored `eos/eos_local_streams.yaml` — see the [CRM, Outreach & Ops Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md#3-private-gitignored-streams-and-safe-sharing)):

```yaml
streams:
  - id: gtm
    title: GTM & Marketing
    kind: epic_stream
    category: marketing
    color: "#db2777"
    path: specs/EPIC_001_MKT
  - id: crm
    title: Sales & Partnerships CRM
    kind: epic_stream
    category: crm
    color: "#0d9488"
    path: specs/EPIC_002_CRM
  - id: watchlist
    title: Market & Competitor Watchlist
    kind: markdown_table
    category: watchlist
    color: "#d97706"
    path: WATCHLIST.md
  - id: ops
    title: Support & Operations
    kind: epic_stream
    category: epics
    color: "#2563eb"
    path: specs/EPIC_005_OPS
  - id: ideas
    title: Deferred Ideas
    kind: epic_stream
    category: ideas
    color: "#9333ea"
    path: specs/EPIC_099_IDE
```

[↑ Back to Top](#table-of-contents)

---

## 3. Distributed Multi-Machine Bot Sync Protocol

On a single workstation, EOS coordinates sessions instantaneously with POSIX `flock`. Across separate cloud runners, laptops, and bot containers, **Git is the synchronization bus**. Follow this deterministic 5-step loop for every bot action so distributed agents never overwrite each other or act on stale company state.

1. **Pull latest state first (`git pull --rebase` + `board sync --pull-only`):** Fetch both tracked cards/decisions on `main` and live cross-bot presence, messages, and reservations from hidden orphan Git refs.
2. **Claim and push the 1-file lock (`epic.py claim` + `git push`):** Claim the card with explicit `--owns-paths` and immediately commit and push just the claimed card file *before* starting work. Git's non-fast-forward check turns concurrent claims from two separate cloud machines into an immediate conflict alert instead of a silent double-execution.
3. **Commit work deliverables or external snapshots immediately:** Commit campaign drafts, CRM touch updates (`epic.py ops touch`), or external API/analytics/database snapshots (`epic.py snapshot`) as soon as they are produced.
4. **Release, checkpoint, and push to `main`:** Run `epic.py release`, `epic.py checkpoint`, and `git push` immediately so every other bot sees the completed work and updated SHA-256 evidence hashes.
5. **Sync the Cross-Session Board (`epic.py board sync`):** Push presence, handoff messages, reservations, and Pause/Resume state onto hidden orphan Git refs (`refs/eos/board` in `solo` mode, or SSH-signed per-bot `refs/eos/users/<bot>` + Leader `refs/eos/control` in `multi_user` mode) without polluting `main`'s commit log.

```sh
# 1. Pull latest company state and remote board presence/reservations
git pull --rebase origin main
python3 eos/epic.py board sync --pull-only

# 2. Claim a card, then commit and push the 1-file lock BEFORE starting work
python3 eos/epic.py claim S1-01 --epic specs/EPIC_001_MKT --agent mkt-bot --owns-paths marketing/launch-post.md
git add specs/EPIC_001_MKT/_eos/work/S1-01.md
git commit -m "claim(mkt-bot): lock EPIC_001_MKT/S1-01"
git push origin main

# 3. Pin an external analytics or API extract as hash-tracked evidence (optional)
python3 eos/epic.py snapshot weekly-funnel --epic specs/EPIC_001_MKT --from-file /path/to/funnel.json --format json --source "analytics-export" --card S1-01

# 4. Release, checkpoint, push deliverables, and sync board state
python3 eos/epic.py release S1-01 --epic specs/EPIC_001_MKT --agent mkt-bot --status done --note "Draft and metrics pinned"
python3 eos/epic.py checkpoint --epic specs/EPIC_001_MKT
git add specs/EPIC_001_MKT marketing/launch-post.md
git commit -m "done(mkt-bot): complete EPIC_001_MKT/S1-01"
git push origin main
python3 eos/epic.py board sync --push-only
```

> [!IMPORTANT]
> **Never batch card state changes locally on cloud bots:** Because cloud bots may shut down or spin up in fresh containers at any time, treat `commit + push + board sync` as part of every record mutation — not an end-of-day chore.

[↑ Back to Top](#table-of-contents)

---

## 4. Connecting Cloud & Desktop Bots Safely

Different AI tools run in different execution environments — some live inside your local terminal, while others run in remote cloud sandboxes or always-on messaging hubs. Wire each bot class using least-privilege permissions, per-bot identities, and the Global Trusted CLI (`~/.eos/bin/eos`).

| Bot / Platform | Execution Model | Recommended EOS Connection Pattern |
| :--- | :--- | :--- |
| **Grok Bot** | Cloud computer by default; optional desktop local execution | Install the Grok Bot desktop app on your repository host, enable `Settings -> Computer`, add a read-only **Auto-review Allow** rule, and connect via local Board CLI or `~/.eos/bin/eos --repo <path> mcp serve --profile readonly` — see [Connecting Grok Bot to Your Live EOS Board](../AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-eos-board). |
| **OpenClaw** | Always-on 24/7 Chief of Staff hub (Telegram, WhatsApp, Slack, Discord, web) | Register `~/.eos/bin/eos mcp config --repo <path> --profile cos --client openclaw` in `~/.openclaw/openclaw.json` for morning briefings, `"card it"` triage, and CRM due radar (`eos_ops_due`). |
| **Claude Cowork / Claude Desktop / Claude Code** | Desktop executive app or terminal coding agent | Register `--client claude` in user-level MCP config (`--profile cos` for Cowork/Desktop; `--profile full` or direct `eos/epic.py` CLI with `.claude/settings.json` allowlists for Claude Code). |
| **Codex / Antigravity / Grok Build (Cursor)** | Parallel coding IDEs and cloud agent runners | Wire `eos/EOS_AGENT_RULES.md` + [Agent Permissions presets](../AGENT_PERMISSIONS.md); run cloud runners (Codex Cloud, Cursor Cloud, Codespaces) inside verified container markers per [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md). |
| **Dot / Duet / Custom MCP & Cloud Bots** | Custom MCP connectors, LangGraph, CrewAI, Agent SDKs, or webhook workers | Generate generic `stdio` JSON via `--client generic` (`--profile readonly` or `cos`), or run a scoped bot clone executing the Section 3 `pull -> claim -> push` protocol with a dedicated SSH key. |

### Least-Privilege MCP Profiles & Per-Bot Identities

Always install the Global Trusted CLI (`scripts/install_global.py`) and register EOS MCP in **user-level** client config — never commit `.mcp.json` inside your repository:

1. **Choose the narrowest MCP profile (`readonly` vs. `cos` vs. `full`):**
   - **`readonly` (`13` tools):** Give this to observer bots, Grok Bot desktop inspection, analytics summaries, and read-only briefings (includes PII-masked `eos_ops_due`).
   - **`cos` (`26` tools, default):** Give this to executive hubs (**OpenClaw**, **Claude Cowork**, **Dot**, **Duet** coordinators) that create cards/bugs, post board updates, add Owner Inbox directives, and trigger checkpoints or emergency pauses.
   - **`full` (`28` tools):** Reserve for execution bots authorized to call `eos_claim` and `eos_release` (all zero-trust sandbox, quota, and dangerous-card gates remain enforced).
2. **Assign distinct per-bot identities and SSH signing keys:** Give every autonomous bot its own `--agent <bot-id>` handle (for example `grok-ops`, `openclaw-cos`, `codex-eng-1`). In `team.mode: multi_user`, enroll each bot in `team.members` with its own SSH key in `eos/allowed_signers` and isolated `refs/eos/users/<bot>` shard so compromised or misbehaving bots can be revoked instantly with `epic.py team kick <bot>`.

```sh
# 1. Install the Global Trusted CLI (~/.eos/bin/eos) once per bot host
python3 /path/to/eos/scripts/install_global.py

# 2. Print user-level MCP config for an OpenClaw Chief of Staff or read-only observer bot
~/.eos/bin/eos mcp config --repo /path/to/company-repo --profile cos --client openclaw --agent openclaw-cos
~/.eos/bin/eos mcp config --repo /path/to/company-repo --profile readonly --client generic --agent grok-observer
```

See the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) for the complete 28-tool matrix, MCP resources, and built-in briefing prompts.

[↑ Back to Top](#table-of-contents)

---

## 5. Connecting External Databases & SaaS (Postgres, MySQL, SQLite, Salesforce, Stripe)

**GitHub does not host persistent live databases**, and you should **never commit mutable binary SQLite files (`*.sqlite`, `*.db`)** into Git for multi-bot coordination — binary files cannot merge cleanly when two bots write concurrently and bloat repository history rapidly.

Instead, keep live transactional data in your existing database or SaaS system and connect it to EOS using one of three clean patterns:

| Integration Pattern | Status | How It Works | Best For | Tradeoffs & Guardrails |
| :--- | :--- | :--- | :--- | :--- |
| **Pattern 1 — Snapshot-to-Git Bridge** | **Works today** | A scheduled bot or GitHub Action queries Postgres, MySQL, Salesforce, or Stripe using scoped secrets, strips/redacts PII, and pins sanitized JSON or Markdown via `epic.py snapshot` + `git commit` + `git push`. | Weekly revenue metrics, cohort KPIs, support ticket counts, CRM sync summaries, and audit evidence. | Bots get grounded data on `git pull` with **zero DB credentials** on worker hosts; `epic.py stale --strict` automatically flags `done` cards when source metrics change. Data freshness equals snapshot cadence. |
| **Pattern 2 — External MCP/API Gateways + EOS Control Plane** | **Works today** | Bots query live Postgres, Salesforce, Stripe, or support SaaS directly through their own dedicated MCP servers or REST APIs, while EOS coordinates card claims, `owns_paths`, append-only `DECISIONS.md`, approvals, and cross-bot handoffs. | Real-time customer support triage, live billing lookups, interactive sales enrichment, and production ops. | Separates live data queries from workflow locks cleanly; keep DB/SaaS tokens in host secret stores (never in Git) and gate write-back mutations behind `DECISIONS.md` or human approval. |
| **Pattern 3 — Optional Enterprise Extensions** | **Extensible** | Author a custom optional EOS module (`modules/<name>/`) or implement an allowlisted custom `board.transport` adapter (Postgres, Redis, or HTTP relay) enabled per host in `.eos-local/policy.json` (`0600`). | Teams needing millisecond cross-cloud board locking or custom domain card schemas/Dashboard tabs without forking or bloating core EOS. | Unallowlisted `board.transport` specs fail closed (`BoardPolicyError`); custom modules must stay pure Python 3.10+ stdlib + `PyYAML` with zero cross-module imports. |

### Pattern 1 Example: Snapshot-to-Git Bridge

```sh
# 1. Query Postgres/API into a sanitized JSON file outside the repo (or pipe via --stdin)
#    Ensure PII fields are aggregated or redacted BEFORE pinning into Git!
python3 /path/to/company-repo/scripts/export_sanitized_kpis.py > /tmp/stripe_mrr_summary.json

# 2. Pin the sanitized extract into the epic with SHA-256 provenance and attach to a card
python3 eos/epic.py snapshot stripe-mrr --epic specs/EPIC_005_OPS --from-file /tmp/stripe_mrr_summary.json --format json --source "stripe-kpi-job" --card S1-02

# 3. Commit and push so every bot across every machine sees the exact same grounded snapshot
git add specs/EPIC_005_OPS/evidence/snapshots/
git commit -m "snapshot(ops-bot): pin weekly stripe-mrr summary"
git push origin main
```

See the [Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) and [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md#pluggable-boardtransport-sub-second-real-time-sync) for building Pattern 3 extensions safely.

[↑ Back to Top](#table-of-contents)

---

## 6. Founder Guardrails & Human-in-the-Loop Governance

Autonomous company bots move fast — which means guardrails must live in mechanical files and host ceilings rather than hopeful prompt instructions. EOS gives founders five layered controls over an autonomous fleet:

1. **Append-only `_eos/DECISIONS.md` for company policy:** Encode pricing tiers, discount caps, brand voice rules, legal disclaimers, and compliance boundaries as numbered `D-YYYYMMDD-NN` rulings. `epic.py validate --strict` verifies against Git history that no bot silently edits or deletes a past ruling.
2. **Master Policy ceilings & Root Human Escapes:** Configure `~/.eos/master_policy.yaml` on your control host so monotonic policy precedence (`escalate_and_wait < decide_and_notify < auto_decide`) prevents any repo config from widening bot autonomy. Require explicit human approval (`awaiting: owner` / `_eos/OWNER_INBOX.md`) before external ad spend, outbound customer/investor emails, contract signatures, or live production publishing — and remember that **Root Human Escapes** (`trust allow-unsandboxed`, `--override-quota`, `team kick`, `--allow-high-risk`) are never exposed over MCP.
3. **Per-card & daily SETI@home spend budgets:** Set daily caps in `.eos-local/device_profile.json` (or the Dashboard **Identity & Team Governance** modal) and add card-level `budget:` limits (`max_tokens`, `max_cost_usd`, `max_wall_minutes`, `on_exceed: pause_and_escalate`) so runaway research, outreach, or coding loops auto-pause and escalate at 100% rather than burning through API credits overnight.
4. **1-Click Emergency Pause:** Halt the entire fleet across every department and machine in one step from the CLI (`epic.py board pause --message "..."`), MCP (`eos_pause`), or the Dashboard **Pause** button. While paused, new card claims, path reservations, and agent card creation fail closed until the human Leader explicitly runs `board resume`.
5. **Live company visibility in Dashboard & Program Orchestrator rollups:** Monitor every department simultaneously in the **14-language EOS Dashboard** (including multi-monitor **`↗ Pop Out`** tabs, **`🔔 Alerts`** browser notifications, and Multi-Repo Portfolio mode), and pair multi-swarm runs with an optional **Interactive Program Orchestrator** (`--role program-lead`) delivering attributed **Running State of Play** rollups (`@bot | host | tool | epic | card`).

```sh
# Inspect monotonic Master -> Parent -> Project policy and 24h fleet spend
python3 eos/epic.py orchestrator policy --json
python3 eos/epic.py usage show --json

# Halt every bot across all departments immediately (1-click emergency brake)
python3 eos/epic.py board pause --message "Hold all outbound campaigns for Q2 pricing review" --by owner
python3 eos/epic.py board sync --push-only

# Serve the writable 14-language Dashboard locally (loopback 127.0.0.1 only)
python3 eos/epic.py site serve --writable --port 8765
```

[↑ Back to Top](#table-of-contents)

---

## 7. Keeping CI Lightweight on High-Frequency Ops Repos

An autonomous bot fleet commits far more frequently than a human-only dev team — updating cards, logging CRM touches, pinning snapshots, and editing Markdown docs dozens of times a day. On private repositories with metered GitHub Actions minutes, running a full Docker build or end-to-end test suite on every bot commit burns minutes quickly.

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

## 8. Related Documentation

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
