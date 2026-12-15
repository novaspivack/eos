# SwarmCNS™ Comparison Matrix: Software Factories, Agent Harnesses & Orchestration Frameworks

> **SwarmCNS is the agentic nervous system.**
> **A breakthrough cross-platform coordination layer for AI agents and swarms.**

How **SwarmCNS** compares with hosted and self-hosted **AI software factories**, native **coding agent harnesses**, **multi-agent orchestration frameworks**, and **traditional issue trackers**. Your coding models and IDEs are the **brains**; SwarmCNS connects the coding agents you already pay for across chats, IDEs, and machines in plain Git files — **not redundant** to existing IDE swarms or harnesses, it **supercharges** them underneath with shared memory, `$0` local reflexes, collision-proof signaling, and safety homeostasis (**zero cloud server**, zero database, and zero mandatory API keys). This guide is factual, fair, and practical — showing where each tool excels, where SwarmCNS differs architecturally, and when they work best **together**.

## Table of Contents

1. [The Core Architectural Difference](#1-the-core-architectural-difference)
2. [At-a-Glance Category Matrix](#2-at-a-glance-category-matrix)
3. [SwarmCNS vs. Hosted & Self-Hosted AI Software Factories](#3-swarmcns-vs-hosted--self-hosted-ai-software-factories)
4. [SwarmCNS vs. Native IDE & CLI Agent Harnesses](#4-swarmcns-vs-native-ide--cli-agent-harnesses)
5. [SwarmCNS vs. Git-Native & Programmatic Multi-Agent Frameworks](#5-swarmcns-vs-git-native--programmatic-multi-agent-frameworks)
6. [SwarmCNS vs. Traditional Issue Trackers (Linear, Jira, GitHub Issues)](#6-swarmcns-vs-traditional-issue-trackers-linear-jira-github-issues)
7. [Using SwarmCNS Together With Your Existing Stack](#7-using-swarmcns-together-with-your-existing-stack)
8. [When to Choose SwarmCNS — And When Not To](#8-when-to-choose-swarmcns--and-when-not-to)

---

## 1. The Core Architectural Difference

Most tools in the AI coding ecosystem fall into one of three layers:

1. **Agent Harnesses** (Claude Code, OpenAI Codex, Antigravity, Cursor, Aider, `the-harness`) wrap an LLM in a tool-calling loop to read files, edit code, and run commands.
2. **Hosted Software Factories** (SuperPlane, Factory.ai Droids, Cognition Devin, OpenHands Cloud) run coding agents for you on managed or self-hosted servers, turning backlog issues into pull requests asynchronously.
3. **Programmatic Orchestration Frameworks** (LangGraph, CrewAI) give developers Python/TypeScript SDKs to build custom stateful multi-agent graphs and products from scratch.

**SwarmCNS occupies a distinct layer: the Git-native, local-first control plane that supercharges the coding agents you already run.** Built-in IDE swarms (in Antigravity, Claude Code, Codex, and Cursor) are ephemeral, single-tool, chat-scoped workers. Instead of replacing them or forcing you onto a hosted cloud server, SwarmCNS stays lightweight by default (`new -> claim -> verify -> release -> checkpoint`) in plain Markdown and YAML inside your repository — giving *all* the agents and humans you already use one shared board, atomic card claims, file-scope locks, compaction-proof persistent memory, tamper-evident verify receipts, PR Proof gates, and formally verified guardrails, plus **100% opt-in** Single-Orchestrator Background Swarm Chains (`cns chain`), Durable Follow-On Ledger (`cns followon`), Specialist Personas (`13`), Named Agent Teams (`5` with human seats), Hybrid Dialectical Panels (`/cns-panel`), Composable Bounded-Recursive Workflows (`/cns-flow`), Plan/QA Gates, Remote Git CAS Leases, Per-Task Model Routing, and local Constitutional `cns dispatch` Autopilot.

[↑ Back to Top](#table-of-contents)

---

## 2. At-a-Glance Category Matrix

| Dimension | **SwarmCNS (`v2.3.2`)** | Hosted Software Factories *(SuperPlane, Factory.ai, Devin)* | Open-Source Agent Runtimes *(OpenHands, Gas Town/Beads)* | Native IDE / CLI Harnesses *(Claude Code, Codex, Cursor, Aider)* | Programmatic Frameworks *(LangGraph, CrewAI)* |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Primary Role** | Git-native control plane (lightweight core + opt-in chains, follow-on ledger, workflows/teams/panels, memory, proof & local Autopilot) | Turnkey server/cloud pipelines that run agents and open PRs | Agent execution runtimes / terminal factories you self-host | Interactive & background coding agent harnesses | SDKs for building custom multi-agent apps & state machines |
| **Runs Agents For You?** | **Optional** (`cns chain` background chains, `modules/autopilot` local `cns dispatch`, opt-in `cns models` router); coordinates any agent you run | **Yes** (managed cloud sandboxes or self-hosted runners) | **Yes** (Docker/VPC sandboxes or tmux/worktree loops) | **Yes** (each vendor's own model/runtime loop) | **Yes** (you write the agent graph & tool bindings in code) |
| **Works Across Different IDEs & Models Simultaneously?** | **Yes** (`84` MCP tools, `16` `--client` presets + ACP + CLI; mix Claude, Codex, Antigravity, Cursor, Gemini, OpenClaw in one repo) | Varies (several support BYO models/keys; locked to one orchestration plane) | Mostly model-agnostic; single harness topology | Single vendor harness (e.g. Claude-only or Cursor-only) | Model-agnostic inside code you author and maintain |
| **State Substrate** | Plain Git-versioned Markdown & YAML + local `0600` `O(N)` GraphRAG SQLite recall index (zero DB server) | Vendor database / SaaS control plane (some export YAML) | Docker runtime state or Git-backed Dolt SQL DB (Beads) | Ephemeral session transcripts + local JSON/task files | PostgreSQL / Redis / SQLite checkpointers you host |
| **Multi-Agent File-Scope Locks & Atomic Claims** | **Built-in** (`flock`, `claim_epoch`, `owns_paths`, `protected_paths`, `/fork` guard, plus optional Remote Git CAS Leases) | Task-level sandbox isolation (few offer shared-repo file locks) | Worktree isolation (Gas Town) / per-task container (OpenHands) | Built-in worktrees (Codex/Claude Teams); no cross-IDE lock | Up to the application developer |
| **Composable Workflows, Teams & Hybrid Panels** | **Built-in opt-in** (`24` blueprints [`19` engineering + `5` vertical], `13` contained personas, `5` named teams with human seats, `/cns-panel`, `/cns-flow` `max_depth <= 6` / `<= 40` cards) | Pipeline/workflow steps inside vendor cloud | Custom scripts / runtime loops | Ad-hoc prompt subagents | Authored manually in Python/TS graph code |
| **Cryptographic Verify Receipts & PR Proof Gate** | **Built-in** (`Owned Files SHA-256`, `HEAD`-drift & `approved_base_commit` check, Holdouts, `Writer != Auditor`, opt-in `plan_gate`/`qa_gate`, SLSA provenance) | CI/preview feedback loops & merge-risk checks | Test execution inside sandbox; no standardized proof packet | Agent runs tests in session; no tamper-evident PR receipt | Up to the application developer |
| **Formal Verification of Guardrails** | **72 Lean 4 modules** (`628` public / `808` total theorems, `0 sorry`) + **13 TLA+ models** (`26` configs) + AST & context-budget ratchets | Not documented | Not documented | Not documented | Not documented |
| **Governance, Constitution & Causal Rollback** | **Built-in opt-in Zero-Tax Governance** (`Layer 0.5` AI Constitution, 3-Choice Policy Studio, `8` dials, `plan_gate`/`qa_gate`, `cns rewind` + Causal `DEC-*` Rollback Sagas) | Workspace RBAC / PR close | Git branch reset / container discard | Git undo / session checkpoints (Aider auto-commits) | StateGraph time-travel checkpoints |
| **Price & License** | **100% Free** (Fair Source `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge; commercial license optional); zero API keys or usage markup | Freemium / seat + usage / enterprise pricing (SuperPlane Apache 2.0 core + `/ee`) | Free OSS (MIT/Apache); you pay model APIs + host infra | Subscriptions / metered tokens per vendor | OSS core (MIT) + optional paid cloud/platform tiers |
| **Data Residency** | **100% local & Git-native** (zero outbound network calls by default) | Cloud SaaS by default (VPC/self-host on higher tiers) | Self-hosted or cloud | Local CLI or vendor cloud VMs (Cursor Cloud / Codex Cloud) | Wherever you deploy your service |

[↑ Back to Top](#table-of-contents)

---

## 3. SwarmCNS vs. Hosted & Self-Hosted AI Software Factories

Hosted and self-hosted software factories excel when you want a managed server to pick up routine backlog tickets asynchronously and deliver pull requests without anyone running an IDE locally. SwarmCNS excels when you want **multi-agent safety, cross-tool coordination, local sovereignty, and tamper-evident proof** across complex work using the subscriptions you already own.

| Capability | **SwarmCNS (`v2.3.2`)** | **SuperPlane (`1.1`)** | **Factory.ai (Droids)** | **Cognition Devin** | **OpenHands** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Core Model** | Git-native control plane + opt-in local `cns dispatch` | Open-source automation engine with built-in agent runners | Multi-agent "Droids" & Missions (CLI, Desktop, CI, VPC) | Managed autonomous cloud AI software engineer | Open-source agent runtime & visual workspace (Docker/Cloud) |
| **License & Cost** | Fair Source (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge), `$0`, zero usage markup | Apache 2.0 core + Enterprise `/ee`; `$0`–`$20`/seat + usage | Commercial (Pro ~$20/mo + metered usage; Enterprise VPC) | Commercial (Pro ~$20/mo; Teams/Enterprise tiers) | MIT OSS (BYO keys/infra) + OpenHands Cloud |
| **Workflow as Code** | Plain `_cns/` cards + opt-in `cns_factory.yaml` + `4` composable starter workflows (`include_workflow:` + `loop_contract`) | `.superplane/main.yml` (export/plan/apply) | Mission specs, CLI/SDK & CI configs | Slack/Linear/GitHub ticket workflows | Python SDK, CLI & Agent Canvas |
| **Readiness / Risk Scoring** | `cns ready --score` + `$0` `backlog hygiene` + PR Proof `Merge Confidence` | Agent-readiness scoring + merge confidence | Automated CI guardrails & review loops | Task planning & interactive feedback | Sandbox test runs & evaluation harnesses |
| **Multi-Tool Interop** | Coordinates **16+ tools simultaneously** in one repo | BYO Codex/Claude/model APIs inside SuperPlane runners | Model-agnostic inside Factory Droid runtime | Devin runtime (integrates via GitHub/Linear/Slack) | Model-agnostic inside OpenHands runtime |
| **Multi-Agent Same-Repo Locking** | Atomic `claim_epoch`, `owns_paths`, `protected_paths`, worktrees + optional Remote Git CAS Leases + Contributor Fork Mode | Per-task sandbox isolation | Coordinated Missions across repos | Per-session cloud VM isolation | Per-task container isolation |
| **Verification & Audit Trail** | SHA-256 verify receipts, Holdout Scenarios, `Writer != Auditor`, opt-in `plan_gate`/`qa_gate`, SLSA provenance, Lean 4 + TLA+ | CI/preview QA feedback loops & required PR checks | Automated tests, lint, and CI verification | Cloud browser/shell tests + PR checks | Sandbox shell/test execution |
| **Best Fit** | Parallel local/hybrid multi-IDE teams, complex shared code, strict privacy & high-assurance proof | Turnkey cloud/self-hosted issue-to-PR automation with 400+ DevOps connectors | Enterprise cross-service migrations & air-gapped/VPC Droid pipelines | Hands-off async delegation of well-scoped tickets from Slack/Linear | Self-hosted, hackable open-source autonomous coding sandbox |

[↑ Back to Top](#table-of-contents)

---

## 4. SwarmCNS vs. Native IDE & CLI Agent Harnesses

Agent harnesses are the **workers** that actually read code, call LLMs, and edit files. SwarmCNS does not compete with them as an LLM editor — it sits directly beneath them as the shared operating system so multiple harnesses (or multiple sessions of the same harness) never collide or lose context.

| Capability | **SwarmCNS (`v2.3.2`)** | **Claude Code & Agent Teams** | **OpenAI Codex (CLI / Cloud)** | **Cursor & Background Agents** | **Aider** | **`the-harness`** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Primary Role** | Cross-harness coordination, memory, proof & safety layer | Anthropic CLI coding harness + native multi-session teams | OpenAI CLI/IDE/Cloud coding harness with worktrees | AI-first IDE + cloud VM background agents | Git-first terminal pair programmer | Lightweight open-source agent execution harness |
| **Works Across Vendors?** | **Yes** (unifies all 5 harnesses in one shared repo board) | Claude models/runtime | OpenAI models/runtime | Multi-model inside Cursor IDE/Cloud | Multi-model inside Aider CLI | Multi-model inside `the-harness` |
| **Cross-Session Memory** | Git-native `DECISIONS.md`, `STATE.md`, `cns recall` (FTS5+graph), `cns rewind` Negative Memory | Shared task lists + local JSON mailboxes + `CLAUDE.md` | `AGENTS.md` + task/worktree state | IDE rules/indexing + thread history | Tree-sitter repo map + Git commits | Session memory + harness state |
| **Cross-Model `Writer != Auditor`** | **Mechanical & CI-enforced** (`cns_proof` + `master_policy.yaml`) | Same-family by default | Same-family by default | Manual model switching | Manual | Manual / prompt-based |
| **Quarantined Intake & Two-Tier Support** | **Built-in** (Stream #1 `Inbox`, `inbox_only` MCP, `support@swarmcns.ai` back office, Owner Email-to-CoS) | No | No | Linear/GitHub delegation | No | No |
| **Local Dashboard & FinOps** | 14-language RTL Dashboard + `cns top` + multi-tool FinOps ledger | Terminal / IDE UI | CLI / Codex App UI | Cursor IDE / Web UI | Terminal | Terminal |

[↑ Back to Top](#table-of-contents)

---

## 5. SwarmCNS vs. Git-Native & Programmatic Multi-Agent Frameworks

| Capability | **SwarmCNS (`v2.3.2`)** | **Gas Town / Beads / Gas City** | **LangGraph** | **CrewAI** |
| :--- | :--- | :--- | :--- | :--- |
| **Category** | Git-native AI software factory control plane | Terminal/tmux dark factory + Dolt SQL task graph (`bd`) | Stateful graph orchestration SDK (`StateGraph`) | Role-based multi-agent Python framework (`Crews` & `Flows`) |
| **Setup & Runtime Footprint** | Pure Python 3.10+ stdlib + `PyYAML`; zero database, zero server | `tmux` + Dolt Git-versioned SQL database + CLI packs | Python/JS library + Postgres/Redis/SQLite checkpointers | Python framework + optional CrewAI Enterprise |
| **Target User** | Developers & teams coordinating real coding agents in Git repos | Power users running autonomous terminal agent colonies | Engineers building custom stateful AI apps & pipelines | Developers building role-based multi-agent workflows in Python |
| **Human-in-the-Loop Governance** | `Layer 0.5` AI Constitution, 3-Choice Policy Studio, `DEC-*` blocking + Causal Rollback, `<= 5s` kill-switch, 14-language Dashboard, formal Lean 4/TLA+ gates | "Mayor" PM prompt interface over tmux workers | Programmatic `interrupt()` checkpoints you wire into your app | Human-input hooks you wire into Python tasks |
| **Drop-In Repo Verification (`Verified by SwarmCNS`)** | **Built-in** (5-line GitHub Action + PR Proof Packets) | No standardized PR Proof Action | Build your own | Build your own |
| **Zero-Code & Business Ops Support** | Built-in optional modules (`theory`, `lean`, `experiments`, and `ops` for [CRM & Business Operations](handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)) | Code-focused task graph | General-purpose agent graph SDK | General-purpose agent workflow SDK |

[↑ Back to Top](#table-of-contents)

---

## 6. SwarmCNS vs. Traditional Issue Trackers (Linear, Jira, GitHub Issues)

Linear, Jira, and GitHub Issues are built for **human project tracking** in a cloud SaaS database. They do not enforce local file-scope locks, atomic claim epochs, worktree routing, `Owned Files SHA-256` verification receipts, or cross-model Skeptic QA.

SwarmCNS does not require you to abandon them: enable `--with-module trackers` or `--with-module github_bridge` to pull filtered active working sets from Jira, Linear, Trello, Notion, or GitHub Issues into quarantined thin SwarmCNS cards (`<= 4 KB`, fenced against prompt injection) and post compact SHA-256 verification summaries back automatically.

- **Learn more:** [Selective Tracker & CRM Bridge Handbook](handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [IDE Plugins & GitHub Bridge Handbook](handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)

---

## 7. Using SwarmCNS Together With Your Existing Stack

Because SwarmCNS is pure Git-native files plus local `stdio` MCP/ACP and a 5-line GitHub Action, it composes cleanly alongside every category above:

| If you already use... | How SwarmCNS pairs with it | Recipe / Handbook |
| :--- | :--- | :--- |
| **Claude Code, Codex, Antigravity, Cursor, Gemini CLI, Zed, Goose, Amp** | Connect all of them simultaneously via `cns mcp config --client <name>` so they share one board, file locks, memory, and FinOps ledger | [Chief of Staff MCP Handbook](handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **SuperPlane** | Add `Verified by SwarmCNS` (`swarmcns/swarmcns/actions/cns-proof-check@v2`) as a required PR merge check inside `.superplane/main.yml` | [SuperPlane Recipe](../examples/integrations/superplane-verified-by-cns.md) |
| **Cognition Devin / OpenHands / Factory.ai / Jules** | Dispatch cloud sandboxes on claimed SwarmCNS cards, ingest Devin `--acus` FinOps, and verify PRs with PR Proof Packets | [Cloud Workers & Sandbox Handbook](handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) |
| **LangGraph / CrewAI / OpenAI or Anthropic Agent SDKs** | Connect your custom agent graphs to SwarmCNS's board, memory, and verification gates via `cns mcp config --client generic` + `cns mcp serve` or `cns acp serve` | [Code Graph & LangGraph Recipe](../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) |
| **Jira, Linear, GitHub Issues, Sentry, Datadog** | Sync filtered working sets into quarantined SwarmCNS cards and post SHA-256 verification receipts back | [Tracker & CRM Bridge Handbook](handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) |

[↑ Back to Top](#table-of-contents)

---

## 8. When to Choose SwarmCNS — And When Not To

- **Choose SwarmCNS when:**
  - You run multiple AI coding agents or parallel chats (across one or several tools) on shared code and want **zero file collisions**, persistent Git-native memory, and tamper-evident proof.
  - You want **100% free, local-first, zero-database, zero-API-key** infrastructure with strict privacy and data sovereignty.
  - You want **mechanical guardrails** (Holdout Scenarios, `Writer != Auditor` cross-model sign-off, `<= 5s` Autopilot kill-switch, and Lean 4/TLA+-verified policy matrices) rather than prompt-only reminders.
- **Pair SwarmCNS with (or prefer) a hosted runner when:**
  - You want a managed cloud service to host container VMs, manage SSO/SCIM enterprise identity, and open PRs on routine backlog issues while your laptop is closed — in which case SwarmCNS's `Verified by SwarmCNS` PR Proof Action still layers seamlessly on top as your merge gate.

---

*See also: [README](../README.md) · [Platform Architecture Map](PLATFORM_ARCHITECTURE_MAP.md) · [Architecture & Limits](ARCHITECTURE.md) · [All 46 Handbooks](handbooks/README.md) · [FAQ (110 Q&A)](FAQ.md)*

[↑ Back to Top](#table-of-contents)
