<!-- mcp-name: ai.swarmcns/swarmcns -->
# SwarmCNS™ (CNS): Fair Source, Git-native Central Nervous System for AI agents

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

> **SwarmCNS (CNS) is the Central Nervous System for AI agent swarms.**
> **Think of a CNS like a CMS, but for AI agents — your shared coordination layer, memory, and safety reflexes in plain Git.**

Say *"card this in your CNS"* or *"add this to your CNS"* in any coding agent — **SwarmCNS** (`pip install swarmcns`, CLI: `cns` / `swarmcns`) is the 100% free, Git-native control plane that connects the coding agents you already pay for across chats, IDEs, and machines in plain Git files, turning isolated tools into a memory-persistent, collision-proof, formally verified engineering swarm with zero cloud server, zero database, and zero API keys.

[Quick Start](QUICKSTART.md) · [Platform Map](docs/PLATFORM_ARCHITECTURE_MAP.md) · [Comparison Matrix](docs/COMPARISON_MATRIX.md) · [CLI Cheat Sheet](#cli-cheat-sheet) · [FAQ (106 Q&A)](docs/FAQ.md) · [Handbooks (46 Guides)](docs/handbooks/README.md) · [Security Model](SECURITY.md) · [Verification](docs/VERIFICATION.md) · [Releases](https://github.com/swarmcns/swarmcns/releases) · [Register & Mailing List](https://updates.swarmcns.ai)

![SwarmCNS (CNS) — The Central Nervous System for AI Coding Agents](docs/images/swarmcns-cover.png)

- **Cross-IDE Metaswarms:** Coordinate separate chats, tools, and laptops (Claude Code, OpenAI Codex, Antigravity, Cursor, Gemini CLI, OpenClaw) on the same repository through atomic card claims, declared file-scope locks, and a Git-synced board — with zero cloud server and zero API keys.
- **Proof Over Optimism:** Tasks only close with tamper-evident SHA-256 verification receipts, optional blind Holdout Scenarios, and mechanical cross-model review (`Writer != Auditor`), backed by formal Lean 4 and TLA+ invariants.
- **Constitutional Autonomy:** Stay zero-ceremony in solo coding, or opt into Autopilot v2 governed by an agent-immutable Default AI Constitution (`Layer 0.5`), `$0` deterministic reflexes, and a `<= 5s` global kill switch.

> **Lightweight core by default — all personas, teams, composable workflows, panels, gates, and model routing are 100% opt-in.** Everyday solo or small-swarm coding needs zero extra setup beyond plain Git cards (`new` → `claim` → `verify` → `release`).

**Works with:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI (incl. Google Workspace Gemini) · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · and any MCP or ACP client or agent framework (LangGraph, CrewAI, PydanticAI, OpenAI / Anthropic Agent SDKs). See [Supported MCP Clients](#supported-mcp-clients--orchestrators).

**How SwarmCNS compares:** Unlike hosted software factories or single-vendor harnesses, SwarmCNS never replaces your coding agents or forces your state into a cloud database — read the side-by-side **[SwarmCNS Comparison Matrix (`docs/COMPARISON_MATRIX.md`)](docs/COMPARISON_MATRIX.md)**.

**Follow us on X:** **[@swarmcns](https://x.com/swarmcns)** — official X account · **[@novaspivack](https://x.com/novaspivack)** — creator of SwarmCNS

**Star, register & follow:** If SwarmCNS helps your workflow, **[⭐ star this repo](https://github.com/swarmcns/swarmcns)**, **[register & join the mailing list](https://updates.swarmcns.ai)** for release alerts and announcements (or subscribe to the [Announcements Atom feed](https://updates.swarmcns.ai/feed.atom) / [Releases Atom feed](https://github.com/swarmcns/swarmcns/releases.atom)), and join [Discussions](https://github.com/swarmcns/swarmcns/discussions).

*Also available in: [简体中文](docs/i18n/README.zh-CN.md) · [日本語](docs/i18n/README.ja.md) · [한국어](docs/i18n/README.ko.md) · [Español](docs/i18n/README.es.md) · [Português](docs/i18n/README.pt-BR.md) · [Deutsch](docs/i18n/README.de.md) · [Français](docs/i18n/README.fr.md)* *(and the **SwarmCNS Dashboard UI** supports **14 languages** including Arabic & Hebrew RTL)*

---

## Why SwarmCNS Exists

Anyone building real software or research projects with AI coding agents (**Antigravity, Claude Code, Codex, Grok Build (formerly Cursor)**) quickly hits five walls:

- **Context rot & session amnesia:** Long chats compact or reset, and agents forget architectural decisions, open bugs, or why a constraint existed yesterday.
- **Status drift:** Plans live in one Markdown file, checkboxes in another, and chat summaries in a third — until nobody knows what is actually done, blocked, or safe to work on next.
- **Unverified "done" claims:** Agents declare victory when code changed after tests ran or without independent checks.
- **Multi-agent & human collisions:** Parallel sessions overwrite the same files, or a human reprioritizes work while an agent is mid-edit.
- **Siloed chats & tool lock-in:** Separate chats, different IDEs, and external PM SaaS tools have no shared way to negotiate file ownership, pause cleanly, or keep state inside Git.

SwarmCNS emerged directly from writing roughly **15 million lines of agentic code** across Cursor, Claude Code, Codex, and Antigravity ([read the origin story](#how-swarmcns-was-built)). Your coding models and IDEs are the **brains**; SwarmCNS is the **Git-native nervous system** connecting them — providing shared memory (`DECISIONS.md`, GraphRAG `cns recall`, `cns rewind` Negative Memory), `$0` local reflexes before waking an LLM, coordination and signaling (`.cns-board/`, atomic locks, file-scope reservations), and safety homeostasis (constitutional guardrails, budget pacing, `<= 5s` kill switch, tamper-evident verification receipts).

### Why SwarmCNS Supercharges Built-In IDE Swarms (Not Redundant)

Built-in swarms inside Antigravity, Claude Code, Codex, and Cursor are great at spinning up parallel subagents inside one chat — yet those workers remain ephemeral, single-tool, and scoped to a single session. SwarmCNS sits underneath as the shared Git-native control plane that makes every built-in swarm dramatically more reliable:

- **Cross-IDE Metaswarms:** Turn isolated single-IDE swarms into a coordinated **Metaswarm** where Antigravity, Claude Code, Codex, and Cursor share live presence, file-scope locks, and threaded board messages on one repo.
- **Compaction-Proof Git Memory + `cns rewind` Negative Memory:** Decisions, plans, and card state survive chat resets in Git, while failed attempts are archived cleanly and recorded as Negative Memory so the next agent never repeats the same dead end.
- **Collision-Proof Worktrees + Tamper-Evident PR Proof Packets:** Overlapping file edits are blocked before merge conflicts happen, and every shipped PR carries SHA-256 verification receipts linked to the exact `HEAD` commit.
- **Optional Constitutional Autopilot:** When you want continuous unattended execution, opt into policy-bounded Autopilot with `$0` deterministic reflexes, Causal Decision Rollback, and a `<= 5s` kill switch.

---

## Quick Start (60 Seconds)

Needs **Git** and **Python 3.10+** (`PyYAML`) on macOS or Linux. Zero cloud server, zero database, and zero API keys required.

```sh
# 1. Preview what SwarmCNS would do to your repo (read-only X-Ray, changes nothing)
uvx swarmcns init --dry-run

# 2. Install the CLI from PyPI
pip install swarmcns
```

Then paste one line into **any** coding agent (Claude Code, Codex, Antigravity, Cursor, Windsurf, or Gemini CLI) inside your Git repository:

```text
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md
```

Want a 100% reversible trial on an isolated sibling copy first? Use the **[Dry Run Prompt](instructions/DRY_RUN_PROMPT.md)**. Need manual CLI flags, starter epics, optional modules, or IDE plugin setup? See **[QUICKSTART.md](QUICKSTART.md)** or jump to **[Full Setup, Official IDE Plugins & Safe Upgrades](#full-setup-official-ide-plugins--safe-upgrades)**.

---

## Table of Contents

> **Full Platform Architecture Tree (`1.` – `11.3`):** Looking for one complete, numbered hierarchical map of every SwarmCNS subsystem, integration, guardrail, optional module, methodology, and handbook? Jump straight to the **[SwarmCNS Platform Architecture & Capabilities Map (`docs/PLATFORM_ARCHITECTURE_MAP.md`)](docs/PLATFORM_ARCHITECTURE_MAP.md)**.

1. [Ways to Use SwarmCNS](#ways-to-use-swarmcns)
   - [1. Day-to-Day Coding in a Single IDE](#1-day-to-day-coding-in-a-single-ide)
   - [2. Day-to-Day Coding Across Multiple IDEs Simultaneously](#2-day-to-day-coding-across-multiple-ides-simultaneously)
   - [3. Metaswarms (Swarms of Swarms Across Chats, IDEs & Machines)](#3-metaswarms-swarms-of-swarms-across-chats-ides--machines)
   - [4. Optional Intelligent Constitutional Autopilot](#4-optional-intelligent-constitutional-autopilot)
   - [5. Domain Factories & Specialized Use Cases](#5-domain-factories--specialized-use-cases)
2. [What's New in `v2.2.1`](#whats-new-in-v221)
3. [Full Setup, Official IDE Plugins & Safe Upgrades](#full-setup-official-ide-plugins--safe-upgrades)
4. [Core Vocabulary & Operating Model](#core-vocabulary--operating-model)
5. [Metaswarms, Multi-IDE & Multi-User Security](#metaswarms-multi-ide--multi-user-security)
6. [Native MCP Server, Master Orchestrator & Alert Bridges](#native-mcp-server-master-orchestrator--alert-bridges)
7. [Dashboard Tour & Live Interactive Showcase](#dashboard-tour--live-interactive-showcase)
8. [Formal Verification & Engineering Guardrails](#formal-verification--engineering-guardrails)
9. [Agent Instructions, Operating Rules & Dashboard Chat](#agent-instructions-operating-rules--dashboard-chat)
10. [Composable Optional Modules & Pure-YAML Blueprints](#composable-optional-modules--pure-yaml-blueprints)
11. [CLI Cheat Sheet](#cli-cheat-sheet)
12. [Documentation & Examples](#documentation--examples)
13. [Operational Boundaries](#operational-boundaries)
14. [How SwarmCNS Was Built](#how-swarmcns-was-built)
15. [Contributing, Security & Multi-Agent Credits](#contributing-security--multi-agent-credits)
16. [License](#license)

---

## Ways to Use SwarmCNS

Start at whichever level fits today's work — every tier uses the same plain-file Git state underneath, with zero extra ceremony when working solo.

### Choose Your Autonomy Level (Levels 0–5)

Start at **Level 0** for everyday coding — every higher level is 100% opt-in and preserves full Git safety, file locks, and verification receipts underneath.

| Level | Mode | Who Drives Execution | Best For | Primary Command / Entry Point | Safety Guardrails |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **Solo Git Memory** | You + 1 coding chat | Day-to-day features, bug fixes, and preserving decisions across chat resets | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Zero ceremony, POSIX `flock`, SHA-256 verification receipts |
| **1** | **Guided Next-Card Loop** | 1 coding agent pulling from your prioritized queue | Working steadily through a small backlog with human review per card | `/cns-next` | Precedence checks, `owns_paths` collision lock, strict `verify` |
| **2** | **Coordinated Swarms, Teams, Panels & Workflows** | Parallel chats/IDEs (`/swarm`) + optional `13` Specialist Personas, `5` Named Teams & Hybrid Dialectical Panels | Multi-file features, cross-IDE teamwork, architectural debates, and repeatable SDLC or R&D pipelines | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Disjoint `owns_paths` locks, read-only personas (`can_edit_code: false`), `awaiting: human` shields |
| **3** | **Autopilot Canary** *(First Unattended Step)* | Opt-in local Autopilot running **1 card at a time** | Trying unattended execution safely on a scoped task or in the `$0` Test Lab | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Isolated Git worktree, Canary wave-1 lock, `basic` profile, `<= 5s` kill-switch |
| **4** | **Bounded Multi-Wave Autopilot** | Autopilot v2 (`3A–3D`) advancing a multi-card DAG within hard caps | Overnight sprints with bounded self-healing and Draft PRs ready for morning review | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red spend caps, monotonic `3A` self-heal, Cross-Model `@verifier`, Draft-only Auto-PR |
| **5** | **Reflex-Driven Continuous Autopilot** | `$0` local Reflex rules waking workers only on actionable events | Continuous Inbox triage, CI repair, or multi-day autonomous factories | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` Constitution, 3-Choice Policy Studio, `DEC-*` blocking, Causal Rollback, `L4` human-only wall |

**4-Layer Opt-In Orchestration Stack:** Whenever Level 2+ needs structure, compose **`13` Specialist Personas** (`cns personas catalog`), **`5` Named Teams** with `human:<handle>` seats (`cns teams list`), **Hybrid Dialectical Panels** (`/cns-panel`), and **Bounded Composable Workflows** (`/cns-flow`, `cns workflow list`) — strictly Zero-Tax silent when unused ([Workflows, Teams, Personas & Panels Handbook](docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).

**Try Levels 3–5 safely in 60 seconds (`$0` tokens):** Run SwarmCNS's clean-room Advanced Test Lab in a disposable temporary Git repo before touching your real project:

```sh
# Run all deterministic Autopilot, Breaker, Panel, Team & Workflow suites ($0 tokens)
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

### 1. Day-to-Day Coding in a Single IDE

Even with a single developer and one IDE (**Antigravity, Claude Code, Codex, or Cursor**), SwarmCNS replaces fragile chat memory with spec-driven cards, atomic claims, linked Git worktrees, and `cns rewind` Negative Memory. As your codebase grows, architectural decisions, past fixes (`cns recall`), and verification receipts compound in Git instead of evaporating when a thread compacts — and if you open two or three parallel chats inside that same IDE, SwarmCNS locks declared `owns_paths` so parallel sessions never clobber each other's files ([User Guide](docs/USER_GUIDE.md) · [Worktree & `cns rewind` Handbook](docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).

### 2. Day-to-Day Coding Across Multiple IDEs Simultaneously

Run **Antigravity, Claude Code, Codex, and Cursor** side by side on the same repository on one machine with zero invites or servers. Each session claims its own card with `owns_paths` locks, coordinates contracts over the local Cross-Session Board (`.cns-board/`), stays protected against forked-session collisions (`ForkedSessionError`), and surfaces live progress on the local loopback Dashboard ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

### 3. Metaswarms (Swarms of Swarms Across Chats, IDEs & Machines)

A **Metaswarm** coordinates multiple independent swarms across separate IDE chats, CLI sessions, teammates' laptops, or cloud worker containers into one coherent team. Built-in **Swarm Chaining Sentinels** let multi-wave overnight runs wait cleanly until upstream commits pass CI, while the optional **Program Orchestrator** (`--role program-lead`) and **Master Orchestrator** supervise multi-worktree execution. For external contributors and multi-device sync, SwarmCNS enforces out-of-repo supply-chain verification (`~/.cns/bin/cns verify-repo`), hardened OCI sandboxes, and zero-PII public portals (**Community Team Swarm**).

Two independent Antigravity `/swarm` sessions (`S4-01` and `S4-02`) launched with zero mention of the message board in either prompt — both discovered each other via `AGENTS.md`, locked their file scopes, negotiated their shared contract over 5 threaded messages, passed 107/107 combined tests, and landed sequential commits cleanly:

![Live 2-Swarm Metaswarm Negotiation on SwarmCNS Board](docs/images/metaswarm-live-negotiation.jpg)

### 4. Optional Intelligent Constitutional Autopilot

Plain headless loops blindly burn tokens and trust exit code `0`. SwarmCNS's opt-in **Autopilot v2** (`--with-module autopilot`) pairs bounded `cns dispatch` execution with an agent-immutable **Default SwarmCNS AI Constitution (`Layer 0.5`)**, **8 tunable autonomy dials** in the **3-Choice Policy Studio** (from tightly constrained to creative goal-seeking), **`$0` deterministic Reflexes**, a **`<= 5s` global kill switch**, and **Causal Decision Rollback** that halts on human commits and preserves diamond dependencies ([Autonomous Project Lifecycle Handbook](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Autopilot, Reflexes, Skills & ACP Handbook](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

> [!TIP]
> **Smart 3-Tier Model Routing (Keep Continuous Runs Fast & Affordable):** Always your choice — to keep unattended Autopilot runs fast and cost-efficient without sacrificing architectural or review rigor:
> 1. **`$0` Deterministic Layer:** Use `cns reflex` and `wake_on:` triggers for polling, inbox filtering, and event triage (`$0` LLM tokens).
> 2. **Local or Cost-Optimized Hosted Models for Continuous Loops:** Consider routing long unattended Autopilot loops to locally hosted models (**Ollama**, **LM Studio**, **vLLM**) or cost-optimized hosted models (**DeepSeek**, **OpenRouter** Flash/mini) rather than expensive frontier models.
> 3. **Frontier Models for High-Leverage Judgment:** Reserve frontier models for architecture (`/cns-design`), complex multi-file debugging, and independent cross-model `@verifier` audits (`Writer != Auditor`).

### 5. Domain Factories & Specialized Use Cases

Because SwarmCNS's core is plain Git-native cards, streams, and mechanical verification gates, the same engine powers specialized workflows via optional zero-dependency modules and blueprints:

- **Software Factory:** Turn quarantined `#1 Inbox` drops (`cns intake`, email bridges, Turnstile forms, Jira/Linear/GitHub sync) into reviewed, tested PRs with `Verified by SwarmCNS` Proof Packets and Merge Confidence ([Inbox & Email Bridge Handbook](docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [PR Proof Packets Handbook](docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Knowledge Factory:** Turn scattered team know-how into Git-versioned `KFL`/`DEC` knowledge cards (*Skills*, *Domain Knowledge*, *Data Access*) linked to the code and decisions they govern, searchable via `O(N)` GraphRAG `cns recall`. **SwarmCNS never deletes, purges, or silently expires knowledge** — expiration dates (`valid_until`, `ttl_days`) are strictly non-destructive doc-rot review reminders ([Git-Native Knowledge Factory Handbook](docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Theoretical Research:** Track hypotheses, derivations, refutations, and `stale_premise` alerts across math, physics, and research programmes ([Research & Theory Handbook](docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **Lean 4 Proof Swarm:** Coordinate 5–100+ parallel agents proving Lean 4 theorems against frozen definitions and disjoint leaf proof files with automated `#print axioms` checks ([Lean 4 Proof Swarms Handbook](docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **CRM & Business Operations:** Manage partner/investor pipelines, outreach cadences, and watchlists in gitignored private streams with hard PII-commit guards — distinct from DevOps/SRE ([CRM & Business Operations Handbook](docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **AutoResearch / Eval Ratchet:** Run Karpathy-style mechanical-oracle optimization loops (`greedy` or top-$k$ `beam`) with locked evaluation scripts and append-only leaderboards ([Experiments & AutoResearch Handbook](docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **Master Orchestrator / Chief of Staff & External Bot Fleet:** Connect OpenClaw, Claude Desktop/Cowork, Antigravity, Cursor, Gemini CLI, or external social/bookmark/email bots over least-privilege MCP (`73` tools, `6` profiles defaulting to compact `core` with `20` tools; `inbox_only` `2` tools with `cns_intake_add` & creator-scoped `cns_intake_resolve`; `--profile cos` `71` / `--profile full` `73`) to supervise multi-repo engineering, community/sales/support streams, and personal knowledge repos ([Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [External Bots & Automated Streams Handbook](docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Autonomous Bot Fleet Handbook](docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)).
- **SRE & Incident Operations:** Run strictly read-only multi-plane health sweeps, quarantine anomalies into `INC-*`/`BUG-*` cards, and close blameless postmortem loops ([SRE & Incident Operations Handbook](docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
- **Demo Project, Advanced Test Lab & Collision Lab:** Explore the 16-epic bundled showcase, run the `$0` 8-suite Advanced Test Lab & 20–50 agent chaos scale benchmark, or stress-test live multi-IDE coordination locally in 30 seconds ([Demo Project & Collision Lab Handbook](docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) · [Advanced Test Lab](examples/advanced-test-lab/README.md)).

[↑ Back to Top](#table-of-contents)

---

## What's New in `v2.2.1`

**`v2.2.1`: Opt-In `$0` Self-Housekeeping (`cns housekeep`), First-Class Supervised Swarm Presence, SPDX License `DOC-02`/`DOC-03` Fix, Lock-Order AST Ratchet Parity, Localized Cadence Pill & Discussion `#8` Release Routing** *([`CHANGELOG.md#221--2026-12-13`](CHANGELOG.md#221--2026-12-13) · [Installation Guide](docs/INSTALLATION.md) · [Verification](docs/VERIFICATION.md))*:

> **Lightweight core by default — all personas, teams, composable workflows, panels, gates, self-housekeeping, and model routing are 100% opt-in.**

- **Opt-In `$0` Self-Housekeeping (`cns housekeep --dry-run`):** When enabled (`housekeeping.enabled: true`), SwarmCNS runs a zero-thrash, zero-deletion cleanup pass at safe boundaries (`post_checkpoint`, `post_gc`, `post_wave`) or periodically — auto-closing shipped epics, pruning expired board reservations, warming stale Recall/search indexes, filing deduplicated intake cards (`Tier 2`), and escalating policy/doctor issues to the owner (`Tier 3`) behind a **`576`-state Lean 4 action gate** (`HousekeepActionGateMatrix.lean`, bringing formal verification to `65` Lean 4 modules / `569` public theorems) and two MCP tools (`cns_housekeep_plan`, `cns_housekeep_run`, expanding MCP to `35/35/2/20/71/73`) ([`CHANGELOG.md#221--2026-12-13`](CHANGELOG.md#221--2026-12-13)).
- **First-Class Supervised Presence & Lock-Order AST Ratchets:** Promotes `autopilot` into `VALID_PRESENCE_ROLES` and adds native `supervisor_run_id`, `supervised_by_autopilot`, `wave_card_ids`, and `max_workers` preservation in `cns_board.record_presence()`, simplifying the Antigravity `/swarm` Wave Bridge to a single atomic write while registering `autopilot_quarantine_lock` and `autopilot_fuse_lock` in the static lock-order ratchet ([`CHANGELOG.md#221--2026-12-13`](CHANGELOG.md#221--2026-12-13)).
- **SPDX License `DOC-02`/`DOC-03` Fix, Localized Cadence Pill & Discussion `#8` Routing:** Prevents Fair Source and SPDX license tokens (`FSL-1.1-Apache-2.0`, `Apache-2.0`, `GPL-2.0`, etc.) from triggering false stale-version warnings in `cns doctor`, localizes the Dashboard Reporting Cadence pill across all 14 locales, and updates release announcements to pinned Discussion `#8` ([`CHANGELOG.md#221--2026-12-13`](CHANGELOG.md#221--2026-12-13)).

### Recent Releases (`v1.9.3`–`v2.2.0`)

- **`v2.2.0` — Autopilot v2.2 Unattended Reliability, Multi-User Remote Leases, Epic-Scoped Concurrency, Antigravity `/swarm` Wave Bridge, `/cns-autopilot` & Zero-Tax Orchestration UI ([`CHANGELOG.md#220--2026-12-13`](CHANGELOG.md#220--2026-12-13)):** Periodic `$0` status digests (`cns autopilot report`, `cns_autopilot_report` MCP `34/34/2/20/69/71`, `autopilot_status_digest` webhook), 4-Tier Escalation Matrix + 4-part Stop-and-Ask Handoff, mid-turn stall watchdog, poison quarantine (`cns autopilot unquarantine`) & consecutive failure fuse, session cost/card/time caps + real runner cost parsing, multi-user Remote Git CAS Leases + wave-boundary board sync, epic-scoped multi-Autopilot (`--allow-shared-epic`), opt-in `--llm-proxy` (`127.0.0.1` + `CNS_RUN_TOKEN`), upgraded **`1,600`-state** `ControlLoopAuthorityGateMatrix.lean` (`64` Lean 4 modules / `561` public / `725` total, `0 sorry`) + `CnsSwarmAutopilotBridge.tla` (`11` TLA+ models / `22/22` configs), opt-in `antigravity-swarm` Wave Supervisor Bridge, `/cns-autopilot` (`18`th skill / `17`th slash command) & Autonomy Levels 0–5, 14-locale Autopilot & Zero-Tax Orchestration UI, and six core reliability fixes.

- **`v2.1.0`:** Multi-stream MCP/email intake routing (`cns_routing.py`, `IntakeRoutingGateMatrix.lean` `96` states) + multi-address Cloudflare Email Worker generator, non-destructive shipped-card GC (`DOC-21`, `cns gc --shipped`), compact `20`-tool default `core` MCP profile + creator-scoped `cns_intake_resolve`, Core Extension Hook SPI (`cns_extensions.py`), opt-in zero-telemetry Registration & Mailing List portal (`https://updates.swarmcns.ai`), `install.py --upgrade` & `cns doctor --fix` hardening, and the shippable 7+1 `$0` Advanced Test Lab & 20–50 agent chaos scale benchmarks ([`CHANGELOG.md#210--2026-12-13`](CHANGELOG.md#210--2026-12-13)).

- **`v2.0.1`:** Unified strict PR receipt integrity, diff-level test-weakening heuristic, opt-in local claim-scope hook, honest unmetered/unpriced FinOps CLI output, alternating `A/B/A/B` retry-loop detection, monotonic Owner Inbox `Acked At` anchor, structured `StaleClaimEpochError` & 4-signal liveness diagnostics, and the coral-on-navy neural splat brand refresh ([`CHANGELOG.md#201--2026-12-13`](CHANGELOG.md#201--2026-12-13)).

- **`v2.0.0`:** Rebrand from EOS to **SwarmCNS™ (`CNS`)** (`swarmcns.ai`, `github.com/swarmcns/swarmcns`, PyPI `swarmcns`, `ai.swarmcns/swarmcns`), Fair Source (`FSL-1.1-Apache-2.0`) Core + `Apache-2.0` Edge licensing (`docs/LICENSING.md`), canonical `cns/` defaults + `DOC-20` (`cns doctor --fix-legacy-paths` / `cns migrate`), and zero-breakage dual-read compatibility for legacy `_eos/` repos ([`CHANGELOG.md#200--2026-12-12`](CHANGELOG.md#200--2026-12-12)).

- **`v1.10.4`:** Design Direction Sprint blueprint and `design-to-delivery` workflow, read-only `product_designer` persona and `design_studio` team, quieter Dashboard auto-refresh, FinOps polish, and shorter Safe Upgrades docs ([`CHANGELOG.md#1104--2026-12-12`](CHANGELOG.md#1104--2026-12-12)).

- **`v1.10.3`:** Fast `< 5s` single-command `install.py --upgrade` with repo-scoped FinOps auto-ingest, repo-scoped Claude Code and Codex session logs, a 1-click Dashboard **Import IDE Costs** button across all 14 UI locales, RFC-compliant `304` polling, and mandatory live browser QA before every push ([`CHANGELOG.md#1103--2026-12-11`](CHANGELOG.md#1103--2026-12-11)).
- **`v1.10.2`:** Single-lock `O(N)` batched FinOps usage ingestion, bounded parse warnings, unreadable-directory resilience, `--since-hours` alias, and `gpt-6` / `codex-auto` starter pricing ([`CHANGELOG.md#1102--2026-12-11`](CHANGELOG.md#1102--2026-12-11)).
- **`v1.10.1`:** Sub-3s `site serve`, fast `check_privacy` and `doctor --ack`, `< 100ms` SQLite card search, `< 1s` fast-file & `bug` parity, passive auto-sentinels, Antigravity `PreToolUse` fix, multi-IDE FinOps transcript ingestion, and `Acked At` watchdog anchors ([`CHANGELOG.md#1101--2026-12-11`](CHANGELOG.md#1101--2026-12-11)).
- **`v1.10.0`:** Named Agent Teams (`4`), `12` specialist personas, composable workflows (`/cns-flow`), Hybrid Dialectical Panels (`/cns-panel`), per-task Model Routing (`cns models`), remote Git CAS leases, approved-base PR proofs, Contributor Fork Mode, opt-in Plan/QA gates, and `69` MCP tools backed by `63` Lean 4 modules and `10` TLA+ models ([`CHANGELOG.md#1100--2026-12-11`](CHANGELOG.md#1100--2026-12-11)).
- **`v1.9.3`:** Posture-aware defensive privacy (`public`/`private_may_publish`/`private_team`/`local_only`), offline 5-plane `cns audit-public`, `< 3s` fast-path carding + pure-stdlib `cns_yaml_fallback.py`, context-budget CI ratchet, and 14-language Settings Privacy UI ([`CHANGELOG.md#193--2026-12-10`](CHANGELOG.md#193--2026-12-10)).

<details>
<summary><b>What's new in `v1.10.0`, `v1.9.3`, `v1.9.2`, `v1.9.1`, `v1.9.0`, and earlier releases</b></summary>

- **`v1.10.0` — Named Agent Teams, `12` Specialist Personas, Composable Workflows (`/cns-flow`), Hybrid Dialectical Panels (`/cns-panel`), Model Routing (`cns models`), Stream Governance, Remote CAS Leases & Opt-In Plan/QA Gates ([`CHANGELOG.md#1100--2026-12-11`](CHANGELOG.md#1100--2026-12-11) · [Workflows, Teams, Personas & Panels](docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Quality Gates, Remote Leases & Fork Mode](docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)):** `4` opt-in Named Agent Teams + `12` opt-in Specialist Personas (`cns personas`/`teams`), `3` composable starter workflows (`cns workflow`/`loop evaluate`, `/cns-flow`), Hybrid Dialectical Panels with live human seats (`cns panel`, `/cns-panel`), `breakthrough-discovery`, Autopilot persona/model/methodology routing + `--kind consult` + Gherkin AC + `docs_sync`, `$0` `backlog hygiene` & dry-run `bulk`, `PreToolUse` card guard, `cns models` (`12` presets + OpenRouter), opt-in `skills.trusted_catalogs`, stream-scoped Skeptic + 3-tier `--override-skeptic` + 10s Trash Undo, `$0` `wait-card`, Remote Git CAS leases (`cns lease`), Approved-Base Monotonic PR Proofs + SLSA PyPI attestations, `gh work-issue` + Fork Mode, opt-in `plan-gate`/`qa-gate`, `cns sandbox reviewer`, `$0` `cns digest`, `cns deps check`, `69` MCP tools (`33/33/1/67/69`, `2025-06-18`), `16` slash commands / `17` skills, `63` Lean 4 modules (`550` public theorems), and `10` TLA+ models (`20` configs).

- **`v1.9.3` — Posture-Aware Defensive Privacy, 5-Plane `cns audit-public`, `< 3s` Fast-Path Carding & Context-Budget CI Ratchet ([`CHANGELOG.md#193--2026-12-10`](CHANGELOG.md#193--2026-12-10) · [Security Model](SECURITY.md)):** Four repository postures (`public`, `private_may_publish`, `private_team`, `local_only`), out-of-band human pins, human-only TOCTOU exceptions (`VisibilityExceptionGateMatrix.lean`), `PRIV-06` one-way `Private -> Public` splits, offline 5-plane `cns audit-public`, `< 3s` `cns new --private --auto-id` with pure-stdlib YAML fallback, always-on context-budget CI ratchets, and `58` Lean 4 modules / `480` public theorems.

- **`v1.9.2` — Editorial & Positioning Overhaul, Standard 5-Part Handbook Architecture Across All 41 Guides & Smart Model Routing Guidance ([`CHANGELOG.md#192--2026-12-10`](CHANGELOG.md#192--2026-12-10) · [Docs Style Guide](docs/DOCS_STYLE_GUIDE.md)):** Breakthrough **agentic nervous system** & **"Supercharger, Not Redundant"** positioning, TOC moved up, 5 plain-English *Ways to Use SwarmCNS*, inline 2-swarm proof, uniform 5-part architecture across all `41` handbooks, Knowledge Factory non-destructive doc-rot clarity, `CRM & Business Operations` reframing, Smart 3-Tier Model Routing advisory, and 14-file `docs/i18n/` SHA-256 sync.

- **`v1.9.1` — Full-Stack Security & Control Hardening, Destructive-Command Guard (`cns guard`), Always-On Auto-Sentinels, Cross-Platform Background Services & Turnstile Intake ([`CHANGELOG.md#191--2026-12-10`](CHANGELOG.md#191--2026-12-10) · [Background Services Handbook](docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)):** Added pure-Python `cns guard check-cmd` + `/freeze` backed by Lean 4 module #57 (`DestructiveGuardGateMatrix.lean`), passive `cns skills context-bill`, mechanical `review_contract` gates, and `garrytan/gstack` MIT interop; automatic per-epic `.cns-board/sentinels/` maintenance; cross-platform non-root `cns service` (`launchd`, `systemd --user`, Windows Task Scheduler); Cloudflare Turnstile Web Contact Form; DeepSeek, xAI/Grok, Groq, and Mistral LLM presets (`local` + `11` presets); `--client codex` (`16` MCP presets); `60` MCP tools (`25/25/1/58/60`, MCP `2025-06-18`); `2×+` faster cold snapshot indexing; and `24` cross-seam security/control fixes (`57` Lean 4 modules / `471` theorems, `9` TLA+ models, `41` handbooks, `84` FAQs, `2,178` UI keys × 14 locales, `12`-scenario Sim-Lab).

- **`v1.9.0` — Autonomous Project Lifecycle, Default AI Constitution (`Layer 0.5`), Two-Tier Support (`support@swarmcns.ai`) & Git-Native Knowledge Factory ([`CHANGELOG.md#190--2026-12-09`](CHANGELOG.md#190--2026-12-09)):** Non-Autopilot Zero-Tax default, agent-immutable 5-Article Default SwarmCNS AI Constitution (`Layer 0.5`), 3-Choice Policy Studio (`9` templates, `8` dials, Shadow Mode), Autopilot v2 (`3A–3D`), Causal Decision Rollback, Two-Tier Support (`support@swarmcns.ai`) + Loopback HTTP MCP (`owner_readonly`), Git-Native Knowledge Factory (`KFL`/`DEC`), `O(N)` GraphRAG `cns recall`, Cross-Repo Links, `wait-human`, reversible Archive/Trash, `DOC-19`, and `/cns-govern`.

- **`v1.8.0` — Inbox-to-Ship AI Factory, Email Intake Bridge, Rigorous `/cns-design` & Release Playbook Automation ([`CHANGELOG.md#180--2026-12-09`](CHANGELOG.md#180--2026-12-09)):** Quarantined Stream #1 `Inbox` (`cns intake`) + blind `inbox_only` MCP + Dual Email Bridge, Doctor `DOC-18` (`--fix-stale-locks`), customizable Release Playbooks (`rel init-playbook`/`gate-check`), `/cns-design`, `ready --score`, PR Proof `Merge Confidence`, `cns_factory.yaml`, and standalone `--client gemini-cli`.

- **`v1.7.0` — Opt-In Autopilot & Layer-1 Safety Kernel ([`CHANGELOG.md#170--2026-12-09`](CHANGELOG.md#170--2026-12-09) · [Autopilot & ACP Handbook](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)):** Opt-in `cns dispatch` Autopilot (`modules/autopilot/`), Layer-1 immutable `allow:`/`deny:` capability lattices, Green/Amber/Orange/Red budget pacing, `<= 5s` global kill-switch (`os.killpg` + board pause), `$0.00` `cns reflex` reactive tree, SHA-256-pinned `cns skills`, native `cns acp serve` JSON-RPC 2.0 adapter, and SuperPlane × `Verified by SwarmCNS` integration.

- **`v1.6.0` — Open-Source AI Software Factory Control Plane ([`CHANGELOG.md#160--2026-12-09`](CHANGELOG.md#160--2026-12-09)):** Hybrid local `cns recall` (dual-table FTS5 + 45-day decay + 2-hop graph bridges), read-only `wake_on:` conditional triggers (`DOC-16`), dual role-stack `cns bakeoff` (`1200×630` SVG scorecards), Holdout Scenarios (`verify --holdout`), Typed Personas (`can_edit_code: false`), Live `#epic` Factory Rooms, wheel-packaged `$0` `cns sim-lab`, `cns top --portfolio`, OTLP/OpenCode/Devin FinOps, and `zed`/`goose`/`amp` presets.

- **`v1.5.0`–`v1.5.2` — Security Audit, Universal `Verified by SwarmCNS` Badges & Power Fleet Pack ([`CHANGELOG.md#152--2026-12-09`](CHANGELOG.md#152--2026-12-09)):** End-to-end `exclude_private` parity, direct-push and release `Verified by SwarmCNS` badges, native Git worktrees (`claim --worktree`), `cns rewind` Negative Memory, `cns top` Terminal Control Room, Empirical FinOps leaderboards, and native `/cns*` slash commands.

- **`v1.0.0`–`v1.4.0` — PR Proof Packets, `cns init`, `cns replay`, Cross-Model Gate, Trackers & 14-Language RTL UI ([`CHANGELOG.md#140--2026-12-09`](CHANGELOG.md#140--2026-12-09)):** 5-line `Verified by SwarmCNS` PR Proof action, 10-second `uvx swarmcns init`, zero-CDN `cns replay` build movies, opt-in `Writer != Auditor`, PyPI package + marketplace bundles, Jira/Linear/Trello/Notion/Salesforce/Sentry sync, `/fork` safety (`ForkedSessionError`), and 14-language RTL Dashboard.

Full technical details and release history: **[CHANGELOG.md](CHANGELOG.md)** · **[Latest Release](https://github.com/swarmcns/swarmcns/releases/latest)**

</details>

[↑ Back to Top](#table-of-contents)

---

## Full Setup, Official IDE Plugins & Safe Upgrades

For automated 1-prompt onboarding or a zero-risk trial copy, use **[Option A in QUICKSTART.md](QUICKSTART.md#1-option-a-automated-setup-with-your-coding-agent-recommended)** ([GET_STARTED_PROMPT.md](instructions/GET_STARTED_PROMPT.md) · [DRY_RUN_PROMPT.md](instructions/DRY_RUN_PROMPT.md)). Below is the complete manual setup, Day-1 workflow, plugin architecture, and upgrade path.

### Option B: Manual Setup (Step-by-Step CLI)

#### 1. Install SwarmCNS Into Your Project (10-Second `cns init` or PyPI / `install.py`)

Bootstrap any Git repo in 10 seconds with `uvx swarmcns init` (`cns init` — safe read-only repo X-Ray, reversible `<!-- cns:start -->` markers across 13 detected clients including `gemini-cli`, and `--uninstall`), install `cns` and `cns-mcp` globally from PyPI (`pip install swarmcns`), or copy the full self-contained SwarmCNS runtime into a repository without ever overwriting your `AGENTS.md`:

```sh
# 10-second onboarding (preview read-only X-Ray first, or install standalone CLI from PyPI)
uvx swarmcns init --dry-run
pip install swarmcns
```

```sh
# Plain install — full SwarmCNS runtime, no sample cards (recommended for existing repos)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Starter install — adds a 4-card onboarding example epic (specs/EPIC_000_CNS + specs/CNS_HOME.md)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Optional domain modules (repeatable: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# Optional Global Trusted CLI (~/.cns/bin/cns) & IDE plugin bundle (antigravity | claude | cursor | codex | opencode | cline | roo | zed | goose | amp | gemini)
python3 /path/to/swarmcns/scripts/install_global.py
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

Add SwarmCNS's local generated files to your `.gitignore` (or run `python3 cns/epic.py doctor --fix-gitignore`):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

#### 2. Core Day-1 Workflow (Once Installed)

You don't manage SwarmCNS by typing low-level card commands by hand — your coding agents run `claim`, `release`, `comment`, and `validate` automatically once `cns/CNS_AGENT_RULES.md` is wired into your tool (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc`):

1. **Adopt an existing repo — or plan a new project with your agent:**
   - **Existing codebase:** Paste **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md)** into your coding agent so it reads your existing PRDs, roadmap, and code and maps active work into SwarmCNS epics without renaming existing docs ([Adopting an Existing Repo Handbook](docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **New project:** Tell your coding agent what you are building and have it write your first epic, specs, and work cards — invoking a **Crucible** (parallel specialist security/architecture/UX review) or SwarmCNS's built-in `hardened-epic` blueprint whenever a design carries high stakes ([Best Practices & Crucibles Handbook](docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
2. **Open the live Dashboard:** Launch the local writable Dashboard (or Multi-Repo Portfolio mode via `~/.cns/bin/cns` after running `scripts/install_global.py`) to inspect the Subway Map, drag-prioritize your Kanban queue, and approve open decisions:

```sh
# Single repository Dashboard (loopback 127.0.0.1 only)
python3 cns/epic.py site serve --writable --port 8765

# Multi-Repo Portfolio Dashboard (requires scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **Start your coding agent or parallel agents:** Tell your coding agent — or start a parallel multi-agent task (such as Claude Code / Codex / Cursor subagents, Antigravity `/swarm`, or a multi-IDE Metaswarm) — to pick up ready work from `specs/CNS_HOME.md`. SwarmCNS handles atomic card locks, declared file scopes, append-only decisions, hash-bound evidence, and strict validation automatically behind the scenes.

> Want to see the exact CLI commands your agents run under the hood — or run power-user checks, pause/resume controls, security scans, and module commands yourself? Jump to the **[CLI Cheat Sheet](#cli-cheat-sheet)**.

### Try SwarmCNS Directly in This Checkout (Demo Project)

Want to kick the tires before touching your own repository? Run the test suite and explore the synthetic 16-epic **Demo Project** directly inside your SwarmCNS checkout:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Inspect the Demo Project or launch its interactive Dashboard (loopback 127.0.0.1 only)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### Safe Upgrades

Upgrading an existing repo takes seconds: SwarmCNS preserves your repo config, custom footers, and `AGENTS.md`, blocks unsafe overwrites over active claims (pass `--force` only if an abandoned card is still `in_progress`), runs the fast `--no-epics` **Post-Upgrade Doctor**, and automatically refreshes repo-scoped 7-day FinOps telemetry (`--no-ingest` to skip) ([Installation Guide](docs/INSTALLATION.md)):

```sh
# 1. Pull the latest SwarmCNS release (or run `pip install -U swarmcns` if installed from PyPI)
git -C /path/to/swarmcns pull

# 2. Upgrade your repository in one fast command (quick doctor + repo-scoped FinOps refresh included)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Refresh the Global Trusted CLI (~/.cns/bin/cns) and any installed IDE plugins
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Restart your local Dashboard to load the upgraded UI (with 1-click "Import IDE Costs" in FinOps)
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

### Official IDE Plugins vs. Repo Install (Zero Conflict)

SwarmCNS has three separate, non-overlapping layers — so installing the IDE plugin and updating directly from the repository **never conflict**:

| Layer | Location | What It Gives You | How to Upgrade |
| :--- | :--- | :--- | :--- |
| **1. Per-Repo Runtime** | `<repo>/cns/` | Repo-local CLI, rules (`cns/CNS_AGENT_RULES.md`), templates, blueprints, and local Dashboard | `scripts/install.py --destination <repo> --upgrade` |
| **2. Global Trusted CLI** | `~/.cns/trusted/` & `~/.cns/bin/cns` | Multi-Repo Portfolio Dashboard, zero-trust verification of external repos, and the live MCP server binary | `scripts/install_global.py --upgrade` |
| **3. Official IDE Plugin** *(optional, recommended)* | `~/.gemini/config/plugins/cns/` (or `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.amp/`) | Registers SwarmCNS's 71-tool (`cos`) **Chief of Staff MCP** server across every workspace automatically, installs the **17 native `/cns*` slash commands** (including `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-design`, and `/cns-govern`) + **`18` skills** (zero always-on context bloat), and adds an 8-line pointer rule | `scripts/install_plugin.py --target all --upgrade` *(or add `--upgrade-plugins` to `install_global.py`)* |

- **Why install the plugin if you already install SwarmCNS per repo?** Repo installs give agents the local `cns/` files inside that project; the plugin automatically wires `~/.cns/bin/cns mcp serve --profile cos` into **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp, or Hermes** across *all* your repositories, pushes unread Antigravity board directives automatically before each turn, and loads deep SwarmCNS checklists on demand instead of consuming your always-on global rule budget.
- **6-ecosystem marketplace & registry support:** Alongside the local installer (`scripts/install_plugin.py`), SwarmCNS ships native manifests for **Antigravity**, **Claude Code** (`/plugin marketplace add swarmcns/swarmcns`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add swarmcns/swarmcns`), **Nous Research Hermes** ([plugins/hermes-swarmcns/README.md](plugins/hermes-swarmcns/README.md)), and the **Official MCP Registry** ([server.json](server.json)).
- **What if you update the repo/global CLI before refreshing the plugin?** Nothing breaks — the plugin's MCP config runs `~/.cns/bin/cns` live and its 8-line pointer rule defers straight to each repository's own `cns/CNS_AGENT_RULES.md`. Only the optional `cns-workflow` skill copy can lag, and **`DOC-10`** in `epic.py doctor` (plus `install_global.py --upgrade`) automatically alerts you across installed IDEs when a refresh is available ([IDE Plugins & GitHub Bridge Handbook](docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Install the Global Trusted CLI (~/.cns/bin/cns) once
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Install the IDE plugin for your tool (antigravity | claude | cursor | codex)
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# 3. Later, refresh every already-installed IDE plugin in one command (never touches unused IDEs)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade
```

### Choose Your Workflow (8 Quick-Start Runbooks)

Full copy-pasteable commands live in **[QUICKSTART.md](QUICKSTART.md)** and the **[46 Operational Handbooks](docs/handbooks/README.md)**:

1. **Solo Coding:** Run one coding agent with persistent specs, atomic cards, hash-bound evidence, and a live local Dashboard ([User Guide](docs/USER_GUIDE.md)).
2. **Local Multi-IDE Swarm:** Run Antigravity `/swarm`, Claude Code, Codex, and Cursor together on the same repo without file collisions ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **Community Team Swarm & Public Portal:** Invite teammates or outside contributors with zero-trust verification, sandboxed execution, and embeddable public progress widgets ([Community Swarm Portal Handbook](docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Lean 4 Proof Swarm:** Coordinate parallel agents proving theorems across locked definitions and disjoint leaf proof files with automated axiom checks ([Lean 4 Proof Swarms Handbook](docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / Eval Ratchet:** Run autonomous benchmark or optimization loops with locked evaluation scripts and an append-only leaderboard ([Experiments & AutoResearch Handbook](docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **Master Orchestrator / Chief of Staff:** Connect an always-on executive assistant (OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code) over native MCP to monitor, triage, and steer multiple repos ([Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Master Orchestrator Handbook](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **Demo Project & Collision Lab:** Explore the bundled 16-epic **Demo Project** or stress-test live multi-IDE coordination in a 30-second disposable **Collision Lab** ([Demo & Collision Lab Handbook](docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).
8. **Safe Autopilot Trial (`/cns-autopilot` & `$0` Test Lab):** Preview with `/cns-autopilot dry-run <epic>`, inspect status digests (`cns autopilot report`), or run the `$0` Advanced Test Lab before launching bounded Canary waves ([Autopilot & ACP Handbook](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

[↑ Back to Top](#table-of-contents)

---

## Core Vocabulary & Operating Model

SwarmCNS uses a small shared vocabulary for both humans and agents (see **[docs/VOCABULARY.md](docs/VOCABULARY.md)** for the complete dictionary and prompt phrasebook):

- **Epic:** A cohesive initiative, feature wave, or research track with its own charter, dependency graph, and append-only decision log.
- **Spec:** Design truth (*what* to build or verify). Specs stay clean and never duplicate live status checkboxes.
- **Card:** The single source of truth for live state — status, dependencies, active agent lock, declared file scope, history, comments, and hash-bound evidence.
- **Stream:** Any named lane of cards shown in the Dashboard — engineering epics, bugs, deferred ideas, watchlists, research notes, or gitignored private CRM/ops tracks.
- **Swarm:** A coordinator and its subagents running inside one chat on one machine.
- **Metaswarm:** A swarm of swarms spanning multiple chats, coding tools, teammates' laptops, or cloud worker containers — all coordinated through one shared SwarmCNS state.
- **"Card it":** Turn any idea, bug, decision, or follow-up into a durable card so nothing gets lost in chat history.
- **Named Rigor Practices:** Invoke structured workflows on demand — **Crucibles** (parallel specialist reviews), **Cold-Eye & Align** audits, **Cross-Seam Bug Hunts**, and **Architectural Hardening** ([Best Practices Handbook](docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).

### What Makes SwarmCNS Different

| Capability | Why It Matters | Deep Dive |
| :--- | :--- | :--- |
| **Zero Database, Zero Lock-In** | Pure Python 3.10+ stdlib + `PyYAML`. Everything lives in plain Git files right next to your code. | [Architecture](docs/ARCHITECTURE.md) |
| **Model-Agnostic, Zero API Tax** | Core SwarmCNS never calls an LLM or needs API keys — your existing coding agents operate directly on SwarmCNS files. | [FAQ](docs/FAQ.md) |
| **Live Multi-IDE & Cross-Device Metaswarms** | Separate chats, different AI tools, and teammates' machines coordinate live via atomic locks, file scopes, and a Git-synced board — with no cloud backend. | [Local Metaswarm](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **Zero-Trust Security & Joiner Sandboxing** | Zero friction on your own solo repo; when joining someone else's repo, SwarmCNS scans for hidden traps, enforces container sandboxing, and caps your daily compute/token spend. | [Security Model](SECURITY.md) |
| **Native MCP Server & Master Orchestrator** | Connect Claude Desktop, OpenClaw, Antigravity, Cursor, Codex, or VS Code as a Chief of Staff across one or many repos — with least-privilege tool profiles and human-only safety escapes. | [Chief of Staff MCP](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **Claimed-Card Immutability & Crash Safety** | Actively claimed cards lock mid-flight so humans and parallel agents cannot clobber running work, backed by atomic file writes and single-lock concurrency safety. | [User Guide](docs/USER_GUIDE.md) |
| **Visual Dashboard & Live Progress Map** | Single-file, zero-CDN local Dashboard featuring an interactive Subway Map, Completion Grid, Gantt Timeline, Kanban board, Knowledge Graph, Rule Health, and Multi-Repo Portfolio switcher. | [Dashboard Tour](#dashboard-tour--live-interactive-showcase) |
| **Formally Verified Guardrails** | Core concurrency and security rules are machine-checked with TLA+, Lean 4, fast AST ratchets, and multi-process chaos simulations — with zero extra runtime dependencies. | [Formal Verification](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ Back to Top](#table-of-contents)

---

## Metaswarms, Multi-IDE & Multi-User Security

Because SwarmCNS lives in plain Git files, you can run **Antigravity, Claude Code, Codex, and Grok Build (formerly Cursor)** on the same repository at the same time — across separate chats in one app, across different IDEs on one laptop, or across teammates' machines and cloud worker nodes.

```sh
# 1. Atomically reserve an epic number or not-yet-created file path
python cns/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Claim cards atomically with declared file scopes
python cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Coordinate across chats or IDEs with threaded messages
python cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python cns/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python cns/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Sync presence and messages across laptops without touching main
python cns/epic.py board sync

# 5. Release cleanly when finished
python cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### How Parallel Coordination Stays Safe

- **Quiet solo mode, instant multi-agent awareness:** Single-agent runs stay completely silent; as soon as two or more sessions or swarms are active, SwarmCNS surfaces live presence, reservations, and threaded messages automatically ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Hard file-scope protection:** Agents declare the files they own when claiming a card, so overlapping claims are refused up front before merge conflicts happen.
- **Queue discipline & stale-lock fencing:** Agents cannot jump ahead of higher-priority work or approved owner directives, and displaced sessions cannot accidentally overwrite a newer claim.
- **Conversation Forking Safety (`ForkedSessionError`):** Mechanical session fencing stops forked IDE or CLI chats from colliding with or releasing the parent conversation's active card ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)).
- **Instant Pause & crash recovery:** Hit **Pause** once to halt all active swarms across chats and laptops until you resume; if a laptop sleeps, an agent dies mid-task, or a session gets stuck in a failing tool retry loop, SwarmCNS inspects 4 liveness signals and reclaims stalled locks safely ([Incident & Recovery Runbook](docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **Direct-to-live-swarm steering & Program Orchestrator:** Route mid-run directives straight to the active swarm for an epic (`epic.py board post --to-epic`), wake supervisors on new messages with zero LLM tokens (`epic.py board watch --wake-on-message`), and mirror updates between chat and the Dashboard via the optional interactive Program Orchestrator ([Program Orchestrator Handbook](docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **Safe terminal allowlists & Grok Bot access:** Configure battle-tested Allow/Deny terminal presets for Antigravity, Claude Code, Codex CLI, Cursor / Grok Build, and Windsurf — or connect Grok Bot read-only to your live SwarmCNS board — in the [Agent Permissions Guide](docs/AGENT_PERMISSIONS.md).
- **Try it in 30 seconds:** Spin up a disposable multi-IDE stress-test repo in [examples/collision-lab/README.md](examples/collision-lab/README.md).

### Multi-User Teams & Local Sovereignty

- **You always stay in control of your machine:** Local policies, approvals, and hardware limits live outside Git on your own disk — no remote teammate or peer agent can override your local safety rules ([Security Model](SECURITY.md)).
- **Prompt-injection fencing & explicit card consent:** Peer-authored cards and messages are stripped of hidden terminal/Unicode tricks, clearly fenced as untrusted data, and require your local approval before execution in multi-user mode.
- **User-controlled hardware & budget caps:** Every contributor decides how much CPU, RAM, disk, GPU, or daily token/dollar budget they want to offer to a shared Metaswarm — directly from the Dashboard or CLI ([Multi-User Admin Handbook](docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Serverless team governance:** Manage roles, 10-minute single-use invites, SSH-signed per-user Git refs, moderation queues, and member revocation with zero central server.

### Zero-Trust Supply Chain & Joiner Sandboxing

Solo repos and the Team Leader on their own repo run with zero extra friction. When you join an external or shared Metaswarm, SwarmCNS protects your host machine, secrets, and token budget automatically:

```sh
# 1. Install the out-of-repo Global Trusted CLI once from official swarmcns/swarmcns
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verify any external repo BEFORE opening it in an AI IDE or joining its Metaswarm
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Join via Leader invite (sets conservative caps + container sandbox) and work safely inside
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo

# 4. Check rolling 24h contribution usage & budgets
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

- **Never execute code from an untrusted repo:** Run `~/.cns/bin/cns` from your read-only global install so SwarmCNS verifies the repo's manifest hashes and scans Git hooks, IDE tasks, DevContainers, MCP configs, and rule files for hidden traps before you open it ([Security Model](SECURITY.md)).
- **Container sandboxing on by default for joiners:** Collaborator tasks run inside hardened, resource-throttled Docker/DevContainer sandboxes (with native detection for Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces, and cloud GPU pods) unless a human explicitly opts out ([Cloud Workers & Sandbox Handbook](docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Sandbox Examples](examples/zero-trust-sandbox/README.md)).
- **Built-in anti-freeloading & per-card budgets:** Enforce rolling 24-hour caps on concurrent agents, cards, tokens, and dollar spend alongside per-card budgets so a shared swarm can never burn through your account unexpectedly.

[↑ Back to Top](#table-of-contents)

---

## Native MCP Server, Master Orchestrator & Alert Bridges

SwarmCNS ships a **zero-dependency Model Context Protocol (MCP) server** (`cns mcp serve`) paired with an optional **Metaswarm Master Orchestrator**. Connect any MCP-capable desktop assistant, coding IDE, or custom agent framework (see the client matrix below) as your **Chief of Staff (CoS)** across one or many repos, with no Node or third-party SDK required.

- **Real-time desktop, webhook & mobile alerts:** Turn on **`🔔 Alerts`** in the Dashboard header for browser desktop notifications, configure local-only signed outbound webhooks (`epic.py notify`) for Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty, or pair OpenClaw's Telegram/WhatsApp/Slack/Discord relays with SwarmCNS MCP for two-way mobile approvals ([Webhooks & Automation Bridges Handbook](docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### Supported MCP Clients & Orchestrators

| Category | Compatible Clients & Hubs | Config Preset / Target |
| :--- | :--- | :--- |
| **Always-On Chief of Staff Hubs** | **OpenClaw** *(drive SwarmCNS 24/7 via Telegram, WhatsApp, Slack, Discord, or web UI)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Desktop Executive Assistants** | **Claude Desktop / Claude Cowork**, **Antigravity** *(ops chat + `/schedule`)* | `--client claude` or `--client antigravity` (`mcpServers`) |
| **Agentic Coding IDEs & CLIs** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|cursor\|codex\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`~/.gemini/settings.json` for Gemini CLI; `servers` for VS Code; `[mcp_servers.cns]` in `~/.codex/config.toml` for Codex) |
| **Custom Agent Frameworks** | **LangGraph**, **CrewAI**, **PydanticAI**, **OpenAI / Anthropic Agent SDKs**, internal orchestrators | `--client generic` (standard local `stdio` JSON-RPC 2.0) |

> [!TIP]
> **Multi-Repo Chief of Staff Control Plane:** Register multiple named MCP entries in the same client (e.g., `cns-app`, `cns-api`, `cns-research`) so one executive assistant can track status, file bugs, and coordinate swarms across your entire portfolio from one chat.

### What Your Chief of Staff & Master Orchestrator Can Do

- **Instant situational awareness:** Read live epic progress, blockers, active sessions, trust status, and spend across repos in one call.
- **"Card it" from any chat:** File bugs, follow-ups, ideas, or new work cards without touching raw YAML.
- **Steer swarms safely:** Drop Owner Inbox directives, message active coordinators, or pause/resume the entire Metaswarm without clobbering locks.
- **Outer-loop Master Orchestrator:** Opt in (`solo`) or run automatically (`multi_user`) for hierarchical policy ceilings, recursive escalation trees that always terminate at the human owner, automated conflict adjudication, and Skeptic QA audits ([Metaswarm Master Orchestrator Handbook](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### 1-Command Client Setup

```sh
# Standard mcpServers JSON (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos

# Cognition Devin, Gemini CLI, Codex, OpenCode, Cline, Roo Code, Zed, Goose, or Amp
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client amp

# Dedicated blind write-only intake profile (1 tool: cns_intake_add, 0 read/resource surface)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers with transport: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (user mcp.json -> servers with type: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

Paste the generated block into your user-level MCP client config:

```json
{
  "mcpServers": {
    "cns": {
      "command": "~/.cns/bin/cns",
      "args": ["--repo", "/path/to/repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

### Least-Privilege Profiles & Safety Boundaries

Every MCP tool call passes through a Lean 4–verified profile gate ([Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

| Profile | Permitted Tool Tiers | Intended Role |
| :--- | :--- | :--- |
| **`core`** *(cns-mcp default)* | `read` (`10`) + `inbox_write` (`2`) + `cos_write` (`6`) + `execution_claim` (`2`) | Compact default MCP surface (`20` tools via `CORE_PROFILE_TOOLS`: status/ready/read/search/recall/board/validate/proof/verify/trust, `cns_intake_add`/`cns_intake_resolve`, card/bug/comment/inbox/board/checkpoint, and `cns_claim`/`cns_release`; pass `--profile cos` for `71` or `--profile full` for `73` tools) |
| **`readonly`** | `read` (`cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_autopilot_status`, `cns_autopilot_report`, `cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`, `cns_reflex_status`, `cns_models_status`, `cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_cross_repo_status`, `cns_mandate_check_change`, `cns_board_snapshot`, `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_validate`, `cns_check_rules`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_ops_due`, `cns_notify_status`, `cns_get_card_dirty_diff`, `cns_check_pr_proof`, `cns_list_worktrees`, `cns_worktree_status`, `cns_finops_leaderboard`) plus `8` privacy-filtered `cns://` resources | Status dashboards, one-call Autopilot digests (`cns_autopilot_report`), `O(N)` GraphRAG recall (`cns_recall_related`), backlog hygiene, bulk & self-housekeeping dry-run previews (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), personas/teams/workflows inspection (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), model router inspection (`cns_models_status`), cross-repo status (`cns_cross_repo_status`), `L0..L4` policy checks (`cns_mandate_check_change`), Autopilot/Reflex/Skills/catalog inspection, PR Proof Readiness, linked worktree inspection, FinOps leaderboard, dirty worktree diff inspection, webhook status, rule/sentinel/orchestrator watchdogs, and read-only audits (`35` tools) |
| **`owner_readonly`** | `read` (same `35` read-tier tools) plus owner-authorized private-stream access & `8` `cns://` resources | Remote personal assistants over hardened loopback HTTP MCP (`cns mcp serve --transport http`) + zero-open-port Cloudflare Tunnel (`35` tools; zero writes) |
| **`inbox_only`** | `inbox_write` (`cns_intake_add`, creator-scoped `cns_intake_resolve`; zero `cns://` resources) | Blind external intake & creator-scoped reply closure (Cloudflare Email Worker, `support@swarmcns.ai` back office, social/community bots, Google Workspace Gemini, webhook relays) — zero repo-read surface (`2` tools) |
| **`cos`** *(plugin preset)* | `read` + `cos_write` + `inbox_write` (`36` orchestration & intake write tools) | Chief of Staff orchestration — carding work, blind intake & closure, quarantined skill proposals, atomic backlog promotion, opt-in `$0` self-housekeeping (`cns_housekeep_run`), worktree GC, archive/rewind/trash, inbox directives, board messages, pause/resume, `<= 5s` kill-switch, policy proposals, `DEC-*` resolution, `wait-human`, `$0` reply drafts, Owner Email-to-CoS, sentinels, conflict adjudication, and Skeptic QA (`71` tools) |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim` (`cns_claim`, `cns_release`) | Execution agents inside an authorized workspace (`73` tools; MCP `2025-06-18` `ToolAnnotations` with `openWorldHint` + `structuredContent`, typed `effect_class` + `outcome_state`, and all safety, constitutional, and quota gates enforced) |

- **User-registered & hardened loopback HTTP:** Always register SwarmCNS MCP in your personal client config pointing at `~/.cns/bin/cns` — never auto-run `.mcp.json` from an untrusted repository (`cns doctor` / `cns guard` warn when sibling `.mcp.json` co-mounts root-write `filesystem`/`git` servers alongside `/freeze` or read-only personas). For remote personal assistants, run `cns mcp serve --transport http` (strict loopback binding + `0o600` SHA-256 bearer tokens + `60 req/min` rate limits).
- **Human-only constitutional & security escapes stay off-limits:** Destructive trash purges, policy activations, mandate steers, human decision resolutions/rollbacks, Skeptic overrides, external skill admissions, live outbound email/GitHub sends, sandbox opt-outs, quota overrides, dangerous-card approvals, and team kicks are omitted from `tools/list` and unconditionally denied across all `6` profiles (see [Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

[↑ Back to Top](#table-of-contents)

---

## Dashboard Tour & Live Interactive Showcase

*All screenshots below come from the bundled synthetic **Demo Project** (`examples/showcase-demo/` — 16 epics, 152 cards, 38 decisions, and 353 Knowledge Graph nodes across 947 edges). Nothing in `examples/` is ever copied into your repo.*

- **14-Language Localization & Full RTL:** Switch the Dashboard between English, Spanish, French, German, Portuguese, Japanese, Simplified & Traditional Chinese, Arabic (RTL), Korean, Hindi, Italian, Dutch, and Hebrew (RTL) from **Settings** across writable, read-only, and offline static builds — including localized `<cns-progress-map>` public embed widgets.
- **Multi-Monitor Pop-Out & Dock-Back Tabs:** Click **`↗ Pop Out`** beside **Collapse All** to float any active tab (including **Modules**) into its own slim window with **`↙ Dock Back`** and live cross-window synchronization for themes, languages, and card or board updates.

Launch the full interactive showcase locally in one command (see **[Demo Project & Collision Lab Handbook](docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Add `--writable` to try the Human Control Plane, drag-to-prioritize Kanban, and live card actions.)*

### Overview & 3-Mode Live Progress Map
![SwarmCNS Dashboard Overview — Dark Mode](docs/images/dashboard-overview.png)

<details>
<summary>Preview Overview in Light Mode, Completion Grid, Gantt Timeline, 1-Click Embed Dialog &amp; Standalone Embed</summary>

![SwarmCNS Dashboard Overview — Light Mode](docs/images/dashboard-overview-light.png)
![SwarmCNS Dashboard Progress Map — Completion Grid](docs/images/dashboard-progress-grid.png)
![SwarmCNS Dashboard Progress Map — Gantt Timeline](docs/images/dashboard-progress-gantt.png)
![SwarmCNS Dashboard 1-Click Embed Dialog](docs/images/dashboard-embed-dialog.png)
![SwarmCNS Standalone Embed Widget](docs/images/dashboard-embed-standalone.png)

</details>

### Multi-Repo Portfolio Switcher & Dynamic `Modules ▾` Menu
<details>
<summary>Preview Multi-Repo Portfolio Drawer &amp; Modules Dropdown</summary>

![SwarmCNS Dashboard Multi-Repo Portfolio](docs/images/dashboard-portfolio.png)
![SwarmCNS Dashboard Modules Dropdown](docs/images/dashboard-modules-dropdown.png)

</details>

### Kanban Board & Universal Card Actions
![SwarmCNS Dashboard Kanban](docs/images/dashboard-kanban.png)

<details>
<summary>Preview Universal Card Detail Drawer (Message @agent, Discuss on Board, Comments &amp; Force Release)</summary>

![SwarmCNS Dashboard Card Detail Drawer](docs/images/dashboard-card-actions.png)

</details>

### Epics & Specs Reader
![SwarmCNS Dashboard Epics and Specs](docs/images/dashboard-epics.png)

### Graphs — Dependency DAG
![SwarmCNS Dashboard Dependency Graph — Latest Epic](docs/images/dashboard-dag-latest.png)

![SwarmCNS Dashboard Dependency Graph — All Epics Cluster Atlas](docs/images/dashboard-dag.png)

### Graphs — Knowledge Graph & Universal Search (353 Nodes · 947 Edges)
![SwarmCNS Dashboard Knowledge Graph](docs/images/dashboard-knowledge.png)

### Audit & Rules — Decisions, Evidence Audit & 4-Layer Rule Health
![SwarmCNS Dashboard Decisions and Audit — Dark Mode](docs/images/dashboard-audit.png)

<details>
<summary>Preview Decisions &amp; Audit in Light Mode</summary>

![SwarmCNS Dashboard Decisions and Audit — Light Mode](docs/images/dashboard-audit-light.png)

</details>

### Chronology Timeline
![SwarmCNS Dashboard Chronology Timeline](docs/images/dashboard-chronology.png)

### Board & Swarms — Live Presence, Sentinels, Master Orchestrator & Inbox
![SwarmCNS Dashboard Board and Swarms](docs/images/dashboard-board.png)

### Human Inbox & Message Reader Tray
![SwarmCNS Dashboard Human Inbox Reader Tray](docs/images/dashboard-inbox-tray.png)

### Team Governance, Supply-Chain Trust & Hardware/Budget Caps
From **Identity & Team Governance**, the Team Leader can issue 10-minute single-use invite links, approve joiners, manage messaging and stall-reclaim policies, and inspect live supply-chain trust status. Every collaborator can also cap their own local CPU, RAM, GPU, and daily/per-card token and dollar budgets in one click ([Multi-User Admin Handbook](docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![SwarmCNS Dashboard Identity and Team Governance](docs/images/dashboard-governance.png)

<details>
<summary>Preview Local Device Capacity Limits &amp; Contribution Quotas</summary>

![SwarmCNS Dashboard Local Device Capacity](docs/images/dashboard-device-capacity.png)

</details>

### Settings, Stream Governance & Optional Model Routing (`cns models`)
Use SwarmCNS's built-in `$0` offline local mode, or configure optional per-task routing across Ollama, LM Studio (with 1-click model detection), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral, or a Custom OpenAI-Compatible endpoint (`12` presets) using environment variable names only — never raw API keys ([Model Routing & API Keys Handbook](docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [User Guide](docs/USER_GUIDE.md)). Manage per-stream prefixes (`card_id_prefix`) and Quality Checks (`skeptic_policy`) in **Settings → Streams**.

![SwarmCNS Dashboard Settings and Model Configuration](docs/images/dashboard-settings.png)

<details>
<summary>Preview Zero-CDN Export Menu (PNG Screenshot, JSON, Markdown &amp; PDF)</summary>

![SwarmCNS Dashboard Export Menu](docs/images/dashboard-export-menu.png)

</details>

### Instant `⌘K` / `Ctrl+K` Command Palette
![SwarmCNS Dashboard Command Palette](docs/images/dashboard-cmd-palette.png)

[↑ Back to Top](#table-of-contents)

---

## Formal Verification & Engineering Guardrails

**Installed consumer `cns/` copies stay strictly zero-dependency (Python 3.10+ stdlib + `PyYAML` only).** Inside the SwarmCNS source repo, critical locks, concurrency protocols, and security boundaries are machine-checked across four layers in CI ([Formal CI Workflow](.github/workflows/formal.yml) · [Formal Verification Handbook](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Verification Record](docs/VERIFICATION.md#formal-proof--benchmark-inventory)):

- **TLA+ Concurrency Models:** Eleven exhaustive TLC models (`2,992,474` passing states across `22/22` Fixed+Buggy configs) prove deadlock-free locking, atomic card claims, pause/resume causal dominance, invite revocation, cross-repo CSRF isolation, worktree rewind epochs, kill-switch and self-heal loops, stale-lock recovery, policy-epoch blocking, remote CAS leases, and Autopilot `/swarm` supervision ownership. Each passing spec pairs with an intentionally broken counterexample confirming the invariants catch real concurrency races.
- **Lean 4 Decision-Matrix Proofs:** Live Python security, governance, and authorization tables auto-export into **65 Lean 4 modules with `569` public theorems** (`480` `decide`, `165` private, `734` total, `0 sorry`, `0 axiom`, zero Mathlib) and are checked for drift on every PR.
- **Static AST & Security Ratchets:** Sub-second stdlib checks enforce zero-dependency purity, module isolation, safe serialization, HTTP host/CSRF/SSRF guards, privacy and secret-leak protection, constitutional immutability, CI supply-chain pinning, and 14-language UI (`2,472` keys × `14` locales) and formal-model sync.
- **Seeded Chaos Fuzzing, Eval Gates & Live Race E2E:** Deterministic trace and UI reducer fuzzers, quantitative evaluation regression gates, a live 6-process OS collision simulator (`623` concurrent operations with zero violations), a 12-agent worktree stress lab, an 8-suite `$0` Advanced Test Lab, and 20–50 agent POSIX `flock` + `--chaos` scale benchmarks verify real disk and browser behavior end to end.

### Test Lab & Swarm Scale Benchmarks

Reproducible offline benchmarks in [examples/advanced-test-lab/README.md](examples/advanced-test-lab/README.md) (full telemetry in [docs/VERIFICATION.md](docs/VERIFICATION.md)):

| Benchmark | Scale & Cost | Key Verified Result |
| :--- | :--- | :--- |
| **Advanced Test Lab (`--bench all`)** | `8/8` suites (`36/36` checks), `$0.00`, `~47–51s` | Autopilot `3A` self-heal, theoretical derivation, autonomy dials, 6 circuit breakers (`<= 5s` kill-switch), multi-user races, Hybrid Dialectical Panels, 13 Personas, 5 Teams, and 4 Composable Workflows |
| **Swarm Scale & Chaos Sim (20 Agents)** | `20` concurrent OS processes (`~17–24s`, `24–26 claim ops/s`) | `0` double-claims, `0` corrupted cards, `0` lost `.cns-board/` messages |
| **Swarm Scale & Chaos Sim (50 Agents)** | `50` concurrent OS processes (`~25–34s`, `27–34 claim ops/s`) | `720` board messages, `138` stale-epoch/overlap rejections, `0` double-claims, `0` corrupted cards, `0` lost messages, full chaos recovery (`validate --strict` PASS) |

```sh
# Reproduce the 8-suite $0 Advanced Test Lab and 50-agent chaos scale benchmark
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

<details>
<summary><b>View Detailed Formal Proof &amp; Benchmark Inventory (TLA+ States, 65 Lean 4 Modules &amp; Chaos Suites)</b></summary>

Full details live in [docs/VERIFICATION.md](docs/VERIFICATION.md#formal-proof--benchmark-inventory) and the [Formal Verification Handbook](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md).

#### TLA+ / TLC Concurrency Models ([`formal/tla/`](formal/tla/) · [`scripts/run_tlc.py`](scripts/run_tlc.py))

| Model | Verified Result (`11` Models / `22` Configs, `2,992,474` Fixed States) |
| :--- | :--- |
| `CnsClaimReorder.tla` | `11,448` states **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`); `_Buggy` catches `NoNestedLockDeadlock` in `22` states |
| `CnsControlSync.tla` | `2,922,408` states **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`); `_Buggy` catches `PauseBeatsConcurrentResume` in `1,824` states |
| `CnsCommunityApplicationFlow.tla` | `401` states **PASS**; `_Buggy` catches `RevokedNeverReplaysInvite` in `192` states |
| `CnsPortfolioCsrfIsolation.tla` | `270` states **PASS**; `_Buggy` catches `NoCrossRepoCsrfMutation` in `39` states |
| `CnsRemoteCasLease.tla` | `4,568` states **PASS**; `_Buggy` violates `InvSingleActiveFencedWriter` in `24` states |
| `CnsSwarmAutopilotBridge.tla` | `136` states **PASS**; `_Buggy` catches `InvSingleActiveOwnerPerEpic` on 1-swarm collision |
| `CnsWorktreeRewind.tla`, `CnsAutopilotKillSwitch.tla`, `CnsStaleLockRace.tla`, `CnsAutopilotSelfHealLoop.tla`, `CnsPolicyEpochDecisionBlock.tla` | All `5` Fixed configs **PASS** with failing `_Buggy` counterexamples |

#### Lean 4 Finite Decision Matrices ([`formal/lean/`](formal/lean/) · [`scripts/export_cns_tables_to_lean.py`](scripts/export_cns_tables_to_lean.py))

Auto-exported from live Python tables (`0` drift) with `569` public theorems (`480` `decide`, `165` private, `734` total, `0 sorry`, `0 axiom`, zero Mathlib):

- **Governance, Authority & Trust (`13`):** `GovernanceMatrix.lean`, `ControlLattice.lean`, `ZeroTrustClaimMatrix.lean`, `McpProfileMatrix.lean` (`30` states incl. `core` & `owner_readonly`), `McpHttpAuthGateMatrix.lean`, `McpResourcePrivacyMatrix.lean`, `CommunityMembershipMatrix.lean`, `OrchestratorAuthorityMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean` (`1,600` states), `MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`, `DecisionBlockGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`
- **Privacy, Export & Guardrails (`12`):** `PublicExportFilterMatrix.lean`, `PortfolioHttpGateMatrix.lean`, `CardPrivacyGateMatrix.lean`, `VisibilityExceptionGateMatrix.lean`, `ReplayExportFilterMatrix.lean`, `RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`, `WebhookSsrfMatrix.lean`, `DestructiveGuardGateMatrix.lean`, `DirtyDiffGateMatrix.lean`, `InitSafetyGateMatrix.lean`, `LeanProofAuditMatrix.lean`
- **Card Lifecycle, Leases & Git/CI Gates (`18`):** `SkepticDoneGateMatrix.lean`, `ForkedSessionGateMatrix.lean`, `RetryLoopStallGateMatrix.lean`, `BacklogPromotionGateMatrix.lean`, `CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`, `WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `StaleLockRemediationGateMatrix.lean`, `ReleaseGateDriftMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CrossRepoLinkGateMatrix.lean`, `KnowledgeCurationGateMatrix.lean`, `RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`, `PlanAndQaGateMatrix.lean`, `AutoPrGateMatrix.lean`
- **Autopilot, Reflexes, Intake, Routing, Housekeeping & Skills (`22`):** `AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `SelfHealRetryGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `SkillPolicySandboxGateMatrix.lean`, `ExternalSkillAdmissionGateMatrix.lean`, `ModelRoutingBudgetGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `BakeoffDispatchGateMatrix.lean`, `WakeOnTriggerGateMatrix.lean`, `InboxQuarantineGateMatrix.lean`, `EmailIntakeGateMatrix.lean`, `IntakeRoutingGateMatrix.lean` (`96` states), `HousekeepActionGateMatrix.lean` (`576` states), `OutboundReplyGateMatrix.lean`, `FactoryApplyPolicyMatrix.lean`, `TrackerImportGateMatrix.lean`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `OtlpReceiverGateMatrix.lean`

#### Static AST Ratchets & Seeded Chaos / Stress Suites

- **Static AST & Hygiene Ratchets ([`scripts/check_cns_invariants.py`](scripts/check_cns_invariants.py)):** `<1s` checks enforcing stdlib+PyYAML purity, module isolation, `importlib` allowlists, banned APIs and LLM SDKs, lock-order safety, HTTP `POST` host/CSRF/writable guards, SSRF-safe transport and loopback-only OTLP/embedding/HTTP-MCP gates, constitutional `Layer 0.5` & `HUMAN_ONLY_ESCAPE_TOOLS` walls, `PRIV-05`/`PRIV-06` & `ops` PII checks, CI 40-char SHA pinning, always-on context budgets, 14-language Dashboard UI localization parity, zero-CDN/XSS asset hygiene, and TLA+/Lean sync.
- **Chaos Fuzzers, Eval Gates & Simulators:** [`tests/test_chaos_and_sim.py`](tests/test_chaos_and_sim.py), [`tests/test_v191_eval_regression_gate.py`](tests/test_v191_eval_regression_gate.py), [`tests/test_v191_hardening_chaos.py`](tests/test_v191_hardening_chaos.py), [`tests/test_v191_stress_sim_and_wheel_e2e.py`](tests/test_v191_stress_sim_and_wheel_e2e.py), [`tests/test_v120_formal_and_fuzz.py`](tests/test_v120_formal_and_fuzz.py), [`tests/test_v130_formal_and_chaos.py`](tests/test_v130_formal_and_chaos.py), [`tests/test_v140_chaos_fuzz.py`](tests/test_v140_chaos_fuzz.py), [`tests/test_worktree_rewind_chaos.py`](tests/test_worktree_rewind_chaos.py), [`tests/test_top_finops_chaos.py`](tests/test_top_finops_chaos.py), [`tests/test_v160_formal_and_chaos.py`](tests/test_v160_formal_and_chaos.py), [`tests/test_v170_formal_and_chaos.py`](tests/test_v170_formal_and_chaos.py), [`tests/test_v18_chaos_fuzz.py`](tests/test_v18_chaos_fuzz.py), and [`examples/collision-lab/metaswarm_sim.py`](examples/collision-lab/metaswarm_sim.py) (`623` concurrent multi-process ops with `0` violations, 12-agent worktree stress lab, `12`-scenario `$0` Sim-Lab, isolated-venv wheel Stranger E2E, and 50-epic / 1,500-card `--scale-bench`).

</details>

Run the verification suite locally (see [docs/VERIFICATION.md](docs/VERIFICATION.md)):

```sh
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Back to Top](#table-of-contents)

---

## Agent Instructions, Operating Rules & Dashboard Chat

Installing the Python CLI alone isn't enough — SwarmCNS is a **shared contract between humans and coding agents**. Without clear rules loaded into your agent's instructions, agents fall back to chat memory, skip checkpoints, or collide on edits.

SwarmCNS ships four clean, repo-independent instruction files under [`instructions/`](instructions/):

| File | Role | How to Use It |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](instructions/CNS_AGENT_RULES.md)** | **Required** core SwarmCNS contract | Wire into every SwarmCNS repo; defines rehydration, cards, checkpoints, atomic locks, and Owner Inbox discipline. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **Optional** engineering playbook | Installed passively at zero context cost; covers spec-first design, Crucibles, formal verification, and lean rule layering. |
| **[`instructions/AGENTS.example.md`](instructions/AGENTS.example.md)** | Starter repo rule template | Merge into your `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc`. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Existing-repo onboarding prompt | Paste into your coding agent to adopt SwarmCNS cleanly without moving existing docs. |

### Rule Precedence & Conflict Linter (`epic.py check-rules`)

SwarmCNS never overwrites your existing `AGENTS.md`, `CLAUDE.md`, or personal IDE rules. It uses a clear **4-Layer Precedence Stack** (`Local Host Safety` → `SwarmCNS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`) and ships a read-only linter to catch conflicting rules, oversized always-on files, or duplicate spec names before they cause drift ([Rules & Conflict Linter Handbook](docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)):

```sh
# Audit repository rules & epic/spec naming (add --strict for CI, --include-global for personal IDE rules)
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

### Dashboard Chat & Rolling Memory

- **Works offline for `$0` out of the box:** Local mode answers questions and drafts `[Approve & Apply]` proposals directly from live SwarmCNS state with zero API keys.
- **Bring your own model (`cns models`):** Keep `$0` local mode or configure named profiles across Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral, or Custom OpenAI-Compatible (`12` presets) in `0o600` `.cns-local/models.json` using environment-variable names only, with fallback chains and daily USD caps ([Model Routing Handbook](docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **Rolling phased history:** Long conversations stay fast and searchable by sealing completed phases into compact local handoff summaries ([User Guide](docs/USER_GUIDE.md)).

[↑ Back to Top](#table-of-contents)

---

## Composable Optional Modules & Pure-YAML Blueprints

SwarmCNS works out of the box for normal software projects with zero optional modules enabled. When you need specialized workflows, snap in any of eight zero-dependency optional modules (all **off by default** and SHA-256 verified):

- **`autopilot`** — Run local, bounded `cns dispatch` Autopilot execution over ready cards in isolated sibling Git worktrees with `<= 5s` watchdog termination and budget pacing ([Autopilot, Reflexes, Skills & ACP Handbook](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — Track hypotheses, proofs, refutations, and stale premises across theoretical research repos ([Research & Theory Handbook](docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — Coordinate 5–100+ agents proving Lean 4 theorems with locked definitions, disjoint leaf proof files, and automated axiom auditing ([Lean 4 Proof Swarms Handbook](docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — Run Karpathy-style AutoResearch optimization loops with locked evaluation scripts, greedy/beam strategies, and an append-only leaderboard ([Experiments & AutoResearch Handbook](docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — Manage release trains, automated changelogs, severity gates, and blameless postmortems ([Releases & Postmortems Handbook](docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Run CRM pipelines, partner/investor outreach, and non-engineering business operations in private gitignored streams with hard PII-commit guards ([CRM & Business Operations Handbook](docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — Sync labeled GitHub Issues into SwarmCNS cards idempotently and post PR verification summary comments backed by SHA-256 evidence hashes and `epic.py verify` receipts ([IDE Plugins & GitHub Bridge Handbook](docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Sync filtered active working sets from Jira (including ADF), Linear, Trello, Notion, Salesforce/HubSpot CRM, and Generic JSON into thin, fenced, PII-guarded SwarmCNS cards and export compact verification receipts ([Tracker & CRM Bridge Handbook](docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

SwarmCNS also ships an opt-in catalog of templates, workflows, teams, personas, and visual showcase tools — accessible from both the CLI and the Dashboard **`+ Quick Add`** menu ([Templates, Blueprints & Decks Handbook](docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](modules/README.md)):

| Catalog | Included Opt-In Building Blocks |
| :--- | :--- |
| **Templates & Blueprints** | `28` reusable card templates, `9` governance mandate templates, and `19` multi-card loop blueprints |
| **Composable Workflows (`4`)** | `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, and `design-to-delivery` |
| **Named Teams (`5`) & Personas (`13`)** | `core_delivery`, `product_discovery`, `program_governance`, `research_lab`, and `design_studio` paired with `13` specialist personas |
| **Visual Showcase** | Optional zero-CDN **UI Highlight Deck** builder (`cns showcase build`) |

```sh
# Install or upgrade with optional modules
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Apply a multi-card loop blueprint or query theory relations
python cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python cns/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ Back to Top](#table-of-contents)

---

## CLI Cheat Sheet

Your coding agents run most of the card lifecycle commands below automatically once wired to `cns/CNS_AGENT_RULES.md`. Use this reference whenever you want to launch Dashboards, inspect or steer work directly, run health/security checks, manage Metaswarms, or script automations.

### Dashboard, Multi-Repo Portfolio & Public Export

```sh
# Launch read-only or writable local Dashboard (strictly loopback 127.0.0.1)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# Serve multiple repositories in one Multi-Repo Portfolio switcher
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Build a static single-file HTML snapshot, zero-CDN build replay + SVG card, or allowlist-only Public Progress Portal
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### Epic & Card Lifecycle (What Agents Run Automatically)

```sh
# Bootstrap a new epic, recall related history, or inspect what is ready right now
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py find --status open --epics --json
python3 cns/epic.py find "auth token" --status open --severity P0 --json
python3 cns/epic.py bug --repo /path/to/repo --title "Fix crash on reload" --severity P0 --scope "Repro steps" --json
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Create work cards, first-class bugs, or renumber offline duplicate IDs
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Atomically claim with declared file ownership (optionally spawning a sibling worktree), comment, rewind, release, promote backlog items, and checkpoint
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### Templates, Blueprints & Owner Inbox

```sh
# Browse and apply built-in card templates (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Browse and stamp atomic multi-card loop blueprints (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Opt into composable workflows, named agent teams, dialectical panels with human seats, bounded loops & $0 methodology recommendations
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# Queue, triage, or acknowledge human directives & external intake (_cns/OWNER_INBOX.md + Stream #1 Inbox)
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 cns/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 cns/epic.py intake sync-email --dry-run --stdin
python3 cns/epic.py intake routes --json
python3 cns/epic.py intake render-worker --domain example.com
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

### Metaswarm Board, Reservations, Pause / Resume & Crash Recovery

```sh
# Check live presence, read/search board threads, and post cross-IDE or direct-to-epic messages
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

# Atomically reserve not-yet-created epic numbers, card IDs, or file paths
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Emergency Pause / Resume, reactive pause wait, non-destructive board archive & Git sync
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# Inspect stalled locks (read-only), view bounded dirty worktree diffs, or sweep crashed locks (use `doctor --fix-stale-locks` for stale .git/*.lock)
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Health Checks, Validation, Rule Linting & Upgrades

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, read-only by default; opt-in --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack), non-destructive Shipped GC, and opt-in Self-Housekeeping
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Release Playbook automation (when modules/releases is installed)
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# Policy Studio, Layer 0.5 AI Constitution, Blocking Decisions, Knowledge Factory, Wait-Human & Reversible Archive
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"

# Destructive-command guard, edit freeze, skill context-bill & cross-platform background services
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused fix"
python3 cns/epic.py guard unfreeze
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py service render --json

# Strict epic validation, PR Proof Gate, opt-in Plan/QA gates, receipts, evidence freshness, backlog reconciliation, privacy checks, dependency hygiene & rule linter
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py stale --backfill
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy posture --json
python3 cns/epic.py audit-public --strict --json
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
python3 cns/epic.py new --private --auto-id --title "Capture note" --scope "Draft" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene --json
python3 cns/epic.py bulk --all-epics --json
python3 cns/epic.py personas catalog --json
python3 cns/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 cns/epic.py check-rules --strict

# 10-second repo onboarding, install/upgrade, or refresh your global trusted CLI (~/.cns/trusted/)
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### Zero-Trust Security, Device Budgets, Sandbox & Team Governance

```sh
# Verify any external repo from your read-only Global Trusted CLI BEFORE opening it in an AI IDE
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# Inspect trust policy, device hardware profile, live Terminal Control Room, FinOps leaderboard & ingestion, and Docker sandbox
~/.cns/bin/cns trust status --repo /path/to/external-repo
~/.cns/bin/cns device detect
python3 cns/epic.py top --once --json
python3 cns/epic.py top --portfolio --once --plain
~/.cns/bin/cns usage show --repo /path/to/your-repo
~/.cns/bin/cns usage show --card S1-01 --repo /path/to/your-repo
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 cns/epic.py usage leaderboard --share-card
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns sandbox status --repo /path/to/external-repo
~/.cns/bin/cns sandbox reviewer --dry-run --repo /path/to/external-repo

# Optional remote Git CAS leases (disabled by default; enable via leases.remote_enabled: true)
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# Multi-user invites, contributor applications, and member management
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Native MCP Server, Master Orchestrator & Optional Modules

```sh
# Print least-privilege MCP config for Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, OpenClaw, or VS Code, or serve stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Master Orchestrator outer loop (status, policy ceiling, watchdog tick, adjudication, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Optional modules (when enabled via --with-module), Autopilot/Reflex/Skills/ACP, signed webhooks, IDE plugins & UI highlight decks
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot report --since 24h --history 10 --json
python3 cns/epic.py autopilot unquarantine --all --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py reflex eval --dry-run --json
python3 cns/epic.py skills list --json
python3 cns/epic.py skills catalog list --json
python3 cns/epic.py models status --json
python3 cns/epic.py personas list --json
python3 cns/epic.py kill-switch status --json
python3 cns/epic.py acp serve --mode readonly --exclude-private
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 cns/epic.py notify status
python3 cns/epic.py notify test --dry-run
python3 cns/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --dry-run
python3 cns/epic.py gh check-pr --strict
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json
python3 cns/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity --dry-run
python3 cns/epic.py lean status --epic specs/EPIC_001_LEN
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 cns/epic.py ops due --days 14
python3 cns/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
```

[↑ Back to Top](#table-of-contents)

---

## Documentation & Examples

- **[docs/FAQ.md](docs/FAQ.md)** — Frequently Asked Questions (`106` Q&A) covering setup, multi-IDE coordination, privacy postures, Autopilot governance, MCP profiles, model routing, troubleshooting, and Fair Source licensing.
- **[docs/handbooks/README.md](docs/handbooks/README.md)** — **46 Step-by-Step Operational Handbooks:**

| Area | Operational Handbooks |
| :--- | :--- |
| **Coordination, Lifecycle, Autopilot & Memory** | [Workflows, Teams, Personas & Dialectical Panels](docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Quality Gates, Remote Leases & Contributor Fork Mode](docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [Breakthrough Discovery & Dialectical Panels](docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [Model Routing & API Keys](docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Autonomous Project Lifecycle](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Community & Support Control Plane](docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Background Services & Auto-Start](docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Git-Native Knowledge Factory](docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Local Metaswarm](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Inbox Triage & Dual Email Bridge](docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Autopilot Safety Kernel, Reflexes, Skills & ACP](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Hybrid Recall, `wake_on:` Triggers, Bake-Offs & Sim-Lab](docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Worktree & `cns rewind`](docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [Terminal Control Room & FinOps](docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [Power Workflows (`v1.5.0`)](docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Program Orchestrator](docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Multi-User Admin](docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Master Orchestrator](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Chief of Staff MCP](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Cloud Workers & Sandbox](docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Community Swarm Portal](docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| **Ecosystem Bridges, Trackers & Plugins** | [Webhooks & Automation Bridges](docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [IDE Plugins & GitHub Bridge](docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [Tracker & CRM Bridge](docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch & Scientific Swarms](docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| **Engineering, Design, SRE & Quality** | [PR Proof Packets & Trust](docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Cross-Model Verification & Skeptic](docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [Rigorous Design Methodology (`/cns-design`)](docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [Hot-Path Profiling & Speedup](docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE & Incident Ops](docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [Best Practices & Crucibles](docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md) · [Formal Verification](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incident & Recovery](docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Adopting an Existing Repo](docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Rules & Conflict Linter](docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Demo Project & Collision Lab](docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| **Templates, Modules & Domains** | [Templates, Blueprints & Decks](docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Custom Modules](docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Releases & Postmortems](docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [Research & Theory](docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Experiments & AutoResearch](docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean 4 Proof Swarms](docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM & Business Operations](docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Knowledge Base & Non-Code Repos](docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [Autonomous Bot Fleet & Company Ops](docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |

- **Core Reference Docs:** [QUICKSTART.md](QUICKSTART.md) · [Platform Architecture Map](docs/PLATFORM_ARCHITECTURE_MAP.md) · [Comparison Matrix](docs/COMPARISON_MATRIX.md) · [Agent Permissions & Grok Bot](docs/AGENT_PERMISSIONS.md) · [Dry Run Prompt](instructions/DRY_RUN_PROMPT.md) · [Get Started Prompt](instructions/GET_STARTED_PROMPT.md) · [Vocabulary](docs/VOCABULARY.md) · [Installation](docs/INSTALLATION.md) · [User Guide](docs/USER_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) · [Security Model](SECURITY.md) · [Verification](docs/VERIFICATION.md) · [Docs Style Guide](docs/DOCS_STYLE_GUIDE.md) · [Plain-English Licensing Guide](docs/LICENSING.md) · [CLA](CLA.md) · [CHANGELOG.md](CHANGELOG.md) (`v0.1.0` → `v2.2.1`)
- **Examples & Playgrounds:**
  - *Playgrounds, Sandboxes & CI:* [Demo Project](examples/showcase-demo/README.md) · [Advanced Test Lab](examples/advanced-test-lab/README.md) · [Collision Lab](examples/collision-lab/README.md) · [Zero-Trust Sandbox](examples/zero-trust-sandbox/README.md) · [Worktrees](examples/worktrees/README.md) · [Modules](modules/README.md) · [GitHub Actions CI Templates](examples/ci/README.md) · [Formal CI Workflow](.github/workflows/formal.yml)
  - *IDE, Code-Graph & Automation Recipes:* [Cloudflare Turnstile Contact Form](examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × Verified by SwarmCNS](examples/integrations/superplane-verified-by-cns.md) · [Devin Integration Guide](examples/integrations/devin-cns-integration.md) · [OpenCode](examples/integrations/opencode-cns-integration.md) · [OpenHands](examples/integrations/openhands-cns-integration.md) · [Cline & Roo Code](examples/integrations/cline-roo-cns-integration.md) · [Factory & Jules](examples/integrations/factory-and-jules.md) · [Repomix, DeepWiki & LangGraph](examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook & Discord Factory](examples/integrations/alook-and-discord-factory.md) · [The Harness & ACP](examples/integrations/the-harness-and-acp.md) · [Sentry & CI Bug Intake](examples/integrations/sentry-ci-bug-intake.md) · [Code-Graph Bridges](examples/integrations/code-graph-cns-bridges.md) · [More Clients (Wave 2 Recipes)](examples/integrations/wave2-clients-cns-setup.md) · [Tracker Sync Recipes](examples/integrations/trello-linear-salesforce-sync.md) · [Integration Recipes](examples/integrations/mobile-approval-relay.md)

[↑ Back to Top](#table-of-contents)

---

## Operational Boundaries

SwarmCNS is a local Git-native workflow, evidence, and coordination tool — not a hosted multi-tenant SaaS or distributed job scheduler. Individual state writes are crash-atomic under POSIX file locks, while multi-file checkpoints remain coordinated single-writer updates. The local Dashboard binds strictly to loopback (`127.0.0.1` / `localhost` / `::1`) and runs read-only by default unless you pass `--writable` for the CSRF-protected Human Control Plane ([Architecture](docs/ARCHITECTURE.md) · [Security Model](SECURITY.md)).

[↑ Back to Top](#table-of-contents)

---

## How SwarmCNS Was Built

SwarmCNS wasn't designed on a whiteboard — it came out of about a year of intensive, hands-on agentic coding, writing roughly **15 million lines of code** across **Cursor, Claude Code, Codex**, and **Antigravity** on enterprise applications, consumer apps, and personal research projects. Along the way, I ran head-first into every wall that teams hit with AI coding agents: context rot, forgotten decisions, stale "done" claims, lost threads across sessions, and parallel agents stepping on each other's work.

I first built the SwarmCNS carding system to keep spec-driven development disciplined across long agent sessions, and then formalized those patterns into this standalone SwarmCNS repository. Once the core repo existed, I began **using SwarmCNS to build and improve SwarmCNS itself**. That dogfooding loop is where SwarmCNS's Git-driven Metaswarm capabilities were born — turning separate swarms running in separate chats inside Antigravity (alongside cross-IDE sessions in Claude Code, Codex, and Cursor) into coordinated teams sharing live locks, append-only decisions, hash-bound evidence, and automated review gates on the same codebase.

[↑ Back to Top](#table-of-contents)

---

## Contributing, Security & Multi-Agent Credits

Have an idea, feature request, or bug report? Join [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions), open a report in [GitHub Issues](https://github.com/swarmcns/swarmcns/issues), or email private support/security inquiries to **[support@swarmcns.ai](mailto:support@swarmcns.ai)** (routed into SwarmCNS's private `support_public_quarantined` back office). Community PRs are warmly welcomed — see **[CONTRIBUTING.md](CONTRIBUTING.md)** and **[SECURITY.md](SECURITY.md)**.

### Multi-Agent Provenance

SwarmCNS is created and maintained by **Nova Spivack**, and is actively **dogfooded** using SwarmCNS itself across multi-agent and cross-IDE workflows. Alongside human architecture, design, and review by Nova Spivack, SwarmCNS has been built collaboratively across multiple AI coding agents and IDEs:

1. **Antigravity** — Primary builder and multi-agent Metaswarm orchestrator across SwarmCNS `v0.1` through `v2.2.1`, driving the core Git-native CLI, MCP server, local Dashboard, optional modules, and formal verification suite.
2. **Claude Code** — Cross-IDE co-development, optional Theory & Reasoning module contributions, and multi-session testing.
3. **Codex** — Cross-IDE coordination testing, CLI refinement, and code reviews.
4. **Grok Build (formerly Cursor)** — Cross-IDE coordination testing, workspace integration, and UI iteration.

[↑ Back to Top](#table-of-contents)

---

## License

SwarmCNS core is **Fair Source (`FSL-1.1-Apache-2.0`)** (`Copyright (c) 2026 Nova Spivack`) — free for unlimited internal commercial and personal use, automatically converting to **`Apache-2.0`** after 2 years (see [fsl.software](https://fsl.software), [fair.io](https://fair.io), and the **[Plain-English Licensing Guide (`docs/LICENSING.md`)](docs/LICENSING.md)**).

We plan to build optional commercial and premium products on top of the Fair Source core in the future while keeping the core free for personal, research, and internal enterprise use.

- **Free unlimited internal commercial & personal use:** Individuals, researchers, startups, and enterprises can freely install and use SwarmCNS as a development/workflow tool inside personal or commercial repositories.
- **`Apache-2.0` Edge Components:** Repo-touching CI Actions (`actions/cns-proof-check/`), IDE plugins (`plugins/`), skills, and CI templates (`examples/ci/`) are licensed under **`Apache-2.0`**.
- **Historical Releases (`<= v1.10.x`):** Releases `<= v1.10.x` published under the legacy name (`novaspivack/eos`) remain irrevocably **`AGPL-3.0-only`**.
- **Commercial Licenses:** Separate commercial licenses (for OEM embedding, proprietary derivatives, competing commercial/premium offerings, or hosted commercial services during the 2-year FSL window) are available from Nova Spivack — contact **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.
- **External Contributions (`CLA.md`):** External pull requests require agreeing to the plain-English **[Contributor License Agreement (`CLA.md`)](CLA.md)**. See **[CONTRIBUTING.md](CONTRIBUTING.md)** for details.

[↑ Back to Top](#table-of-contents)
