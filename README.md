<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — The Central Nervous System for AI Coding Agents](docs/images/swarmcns-cover.png)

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

Say *"card this in your CNS"* in any coding agent — **SwarmCNS™ (`CNS`)** (`pip install swarmcns`, CLI: `cns` / `swarmcns`) connects the AI coding agents you already pay for across chats, IDEs, and machines using plain Git files. Your coding models and IDEs are the **brains**; SwarmCNS is the **Central Nervous System** connecting them — delivering persistent **Memory**, live **Nerves & Senses**, `$0` **Safety Reflexes**, and opt-in **Higher-Order Orchestration** with zero cloud server, zero database, and zero mandatory API keys.

[Quick Start](QUICKSTART.md) · [Installation & Plugins](docs/INSTALLATION.md) · [CLI Reference](docs/CLI_REFERENCE.md) · [Dashboard Tour](docs/DASHBOARD_TOUR.md) · [Platform Map](docs/PLATFORM_ARCHITECTURE_MAP.md) · [Comparison Matrix](docs/COMPARISON_MATRIX.md) · [Handbooks (47 Guides)](docs/handbooks/README.md) · [FAQ (112 Q&A)](docs/FAQ.md) · [Security](SECURITY.md) · [Verification](docs/VERIFICATION.md)

**Follow us on X:** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Star, register & follow:** **[Star on GitHub](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)** ([Announcements Atom](https://updates.swarmcns.ai/feed.atom) · [Releases Atom](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions))

*Languages: 🇺🇸 **English** · 🇨🇳 [简体中文](docs/i18n/README.zh-CN.md) · 🇯🇵 [日本語](docs/i18n/README.ja.md) · 🇰🇷 [한국어](docs/i18n/README.ko.md) · 🇪🇸 [Español](docs/i18n/README.es.md) · 🇧🇷 [Português](docs/i18n/README.pt-BR.md) · 🇩🇪 [Deutsch](docs/i18n/README.de.md) · 🇫🇷 [Français](docs/i18n/README.fr.md)* *(Dashboard UI supports **14 languages** incl. Arabic & Hebrew RTL)*

*AI coding agents: read [`llms.txt`](llms.txt) for a complete 1-shot platform map.*

---

## Live Dashboard & Visual Tour

Launch the zero-CDN local Dashboard (`cns ui` or `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766` for the bundled 16-epic **Demo Project**):

![SwarmCNS Live Dashboard Overview](docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="docs/images/dashboard-kanban.png" alt="Kanban & Card Actions">
      <br><b>Kanban &amp; Card Actions</b> — Drag-to-prioritize queues, file-scope locks, and live card actions.
    </td>
    <td width="50%">
      <img src="docs/images/dashboard-board.png" alt="Cross-IDE Metaswarm Board & Presence">
      <br><b>Cross-IDE Metaswarm Board &amp; Presence</b> — Live multi-IDE sessions, reservations, and threaded handoffs.
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/images/dashboard-autopilot.png" alt="Opt-In Autopilot v2 & Kill Switch">
      <br><b>Opt-In Autopilot v2 &amp; Kill Switch</b> — Bounded autonomous waves, budget bands, and <code>&lt;= 5s</code> global stop.
    </td>
    <td width="50%">
      <img src="docs/images/dashboard-knowledge.png" alt="Knowledge Graph & GraphRAG Recall">
      <br><b>Knowledge Graph &amp; GraphRAG Recall</b> — Interactive 353-node graph linking decisions, specs, and code.
    </td>
  </tr>
</table>

See all 20+ screenshots and multi-window walkthroughs in the **[Dashboard Tour (`docs/DASHBOARD_TOUR.md`)](docs/DASHBOARD_TOUR.md)**.

---

## Why SwarmCNS Exists

Built-in IDE swarms inside Antigravity, Claude Code, Codex, and Cursor are ephemeral and trapped inside a single chat. Like a biological **Central Nervous System**, SwarmCNS connects every agent and tool through four layers: **Memory** (Git-native epics, cards, decisions, and local GraphRAG recall that survive chat resets), **Nerves & Senses** (Cross-IDE Metaswarm board, atomic locks, and external bots watching X, email, CRM, and support), **`$0` Safety Reflexes** (deterministic reflexes, Layer 0.5 AI Constitution, stall/loop breakers, poison quarantine, `<= 5s` kill switch, and `$0` self-housekeeping), and **Opt-In Higher-Order Orchestration** (Autopilot v2, Specialist Teams & Personas, Composable Workflows, Dialectical Panels / Crucibles, Pure-YAML Blueprints, and FinOps — lightweight core by default until you opt in).

Together, those layers eliminate the seven pain points of real multi-agent work:

- **Context rot & session amnesia:** Chat resets wipe decisions and history — SwarmCNS persists `DECISIONS.md`, GraphRAG `cns recall`, and `cns rewind` Negative Memory right in Git.
- **Colliding agents & branch/worktree drift:** Parallel sessions overwrite files and drift apart — atomic claims, same-worktree `owns_paths` hard-refusal (plus `strict_path_locks: true` / `--strict-paths` to hard-refuse overlaps across separate worktrees too), linked worktrees, and `ForkedSessionError` fencing block collisions before merge conflicts happen.
- **Unverified "fake done" claims:** Agents declare victory without re-running tests — SwarmCNS demands SHA-256 verification receipts, blind Holdouts, and `Writer != Auditor` cross-model review.
- **Runaway cost & silent stall loops:** Unsupervised agents burn tokens in dead loops — retry breakers, spend caps, poison quarantine, and stall watchdogs stop waste cold.
- **Cloud-DB & single-vendor IDE lock-in:** SaaS factories and single-IDE harnesses trap your state — SwarmCNS runs 100% in plain Git files with zero cloud server, zero database, and zero mandatory API keys.
- **Scattered external bots with no shared memory:** X, email, CRM, and support bots work blind — SwarmCNS routes them all into quarantined intake streams with structured handoffs.
- **Missing human-owned safety guardrails:** Agents lack hard boundaries — SwarmCNS enforces an agent-immutable `Layer 0.5` AI Constitution, `<= 5s` global kill switch, and fail-closed `PRIV-06` local privacy.

Compare SwarmCNS side-by-side with hosted factories, harnesses, and frameworks in the **[Comparison Matrix (`docs/COMPARISON_MATRIX.md`)](docs/COMPARISON_MATRIX.md)**.

---

## Breakthrough Capabilities

- **Cross-IDE Metaswarms & Ambient Discovery in Plain Git:** Connect Claude Code, Codex, Antigravity, Cursor (Grok Build), Gemini CLI, and OpenClaw on one repo simultaneously with **Ambient Cross-Chat Discovery**, pre-edit overlap negotiation, and single-spokesperson conflict arbitration (`cns ambient`) — zero cloud server, zero DB, zero API keys ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Formally Verified & Battle-Tested in Live Test Labs:** We threw 20–50 concurrent agents at it — deliberately injecting stalls, lock contention, poison cards, and mid-wave kill switches to try to break it — and it held up with **zero lost claims, zero corrupt state, `<= 5s` hard halts, and `<40ms` p95 latency** (`8/8` Autopilot Test Lab suites, `cns sim-lab`). Underneath sits real math, not prompt-level wishful thinking: **`78` zero-`sorry` Lean 4 proof modules (`863` theorems)**, **`13` TLA+ model-checked specs (`26` configs, `2.99M+` states)**, and `<1s` AST ratchets ([docs/VERIFICATION.md](docs/VERIFICATION.md)).
- **Single-Orchestrator Chains, Durable Follow-Ons & Opt-In Orchestration:** Start with zero ceremony in solo coding, or run multi-stream **Background Swarm Chains** (`cns chain`) and a zero-drop **Follow-On Ledger** (`cns followon`) across Chat, Dashboard, and **Autopilot v2** — alongside **`13` Specialist Personas**, **`5` Named Teams**, **Composable Workflows** (`/cns-flow`), **Dialectical Panels** (`/cns-panel`), **Pure-YAML Blueprints** (`24` loops: `19` engineering + `5` vertical / `28` templates), **Layer 0.5 AI Constitution**, Remote Git CAS leases, and `$0` **Self-Housekeeping** (`cns housekeep`) ([Autonomous Lifecycle Handbook](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).
- **Local GraphRAG Recall, `<100ms` Search & Local Strategy Brief:** Find past fixes, decisions, and contradictions instantly via local SQLite FTS5 + Personalized PageRank (`cns recall`), `cns find`, and pull-based local-only **Strategy Digests** (`cns digest --strategy`) ([Knowledge Factory Handbook](docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **External Bot, Multi-Stream & OpenAPI 3.x Hub Beyond Coding:** Route X bookmarks, email bridges, CRM, support alerts, and dry-run-by-default **Governed OpenAPI 3.x** specs (`cns openapi`) into isolated workflows via `cns_routing.yaml`, `cns_intake_add` / `cns_intake_resolve`, and signed webhooks ([External Bots Handbook](docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)).
- **14-Language Offline Dashboard, FinOps & Compact MCP/ACP Server:** Zero-CDN local UI (`2,731` UI keys × `14` locales incl. RTL Arabic/Hebrew, Subway Map, Chains & Follow-Ons cockpit, Knowledge Graph & coverage report, Ambient Peer Conflicts resolver, Upstream Drift Radar, Prompt Cache Hit % & opt-in Auto-Import IDE Costs), empirical cost-per-card FinOps, opt-in always-on `cns site service`, `cns_extensions` SPI, `cns acp serve`, and **`86` MCP tools** (`20`-tool `core` default) ([Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).
- **Zero-Trust Privacy (`PRIV-06`) & Fair Source Freedom:** Four repo privacy postures, joiner OCI sandboxing, and `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge — **100% free internally** from solo builders to enterprises ([SECURITY.md](SECURITY.md) · [docs/LICENSING.md](docs/LICENSING.md)).

---

## Quick Start (60 Seconds)

Requires **Git** and **Python 3.10+** (`PyYAML`) on macOS or Linux.

```sh
# 1. Install the SwarmCNS CLI & MCP server from PyPI
pip install swarmcns

# 2. Initialize your Git repo (safe reversible setup; defaults to --profile light, or pass --profile full)
cns init --repo .

# 3. Create, claim, verify with real tests, and release a work card
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. Open the live local Dashboard (loopback 127.0.0.1 only)
cns ui
```

Or paste the **[Get Started Prompt](instructions/GET_STARTED_PROMPT.md)** into any coding agent (or try an isolated copy first with the **[Dry Run Prompt](instructions/DRY_RUN_PROMPT.md)**). See **[QUICKSTART.md](QUICKSTART.md)** and **[docs/INSTALLATION.md](docs/INSTALLATION.md)** for full setup, plugin layers, and safe upgrades.

**Works with:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · and any MCP or ACP client.

---

## Ways to Use SwarmCNS

**Lightweight core by default** — start at Level 0 with `cns init --profile light` or plain Git cards (`new` → `claim` → `verify` → `release`), then opt into **Cross-Model Verification (`Writer != Auditor`)**, teams, workflows, panels, Autopilot, and self-housekeeping as your repo grows:

- **Solo Builder:** Zero-ceremony Git cards, persistent `DECISIONS.md`, linked worktrees, and `cns rewind` Negative Memory so solo coding never loses context across thread resets ([User Guide](docs/USER_GUIDE.md) · [Worktree & `cns rewind` Handbook](docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **Multi-IDE Metaswarm:** Run Antigravity `/swarm`, Claude Code, Codex, Grok Build (Cursor), Gemini CLI, and OpenClaw on the same repository simultaneously with atomic `owns_paths` locks, `.cns-board/` threaded handoffs, Sentinel wave chaining, and zero-trust joiner sandboxing ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Security Model](SECURITY.md)).
- **Teams, Workflows, Dialectical Panels & Blueprints (Opt-In):** Snap in `5` named teams (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`), `13` contained personas, bounded recursive workflows (`/cns-flow`), Hybrid Dialectical Panels (`/cns-panel`), and `24` Pure-YAML loop blueprints (`19` engineering + `5` vertical starter loops) ([Workflows, Teams, Personas & Panels Handbook](docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).
- **External Bot Hub (Beyond Coding!):** Route external bots, X bookmarks/community watchers, Gmail/Cloudflare email bridges, CRM pipelines, and support/sales alerts into quarantined streams via blind write-only `inbox_only` MCP (`cns_intake_add` / creator-scoped `cns_intake_resolve`) ([External Bots & Automated Streams Handbook](docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Inbox & Email Bridge Handbook](docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)).
- **Opt-In Autopilot v2 & `$0` Self-Housekeeping:** Enable `cns dispatch` (`/cns-autopilot`, `cns autopilot report`, `cns_autopilot_report`) across Autonomy Levels 0–5, governed by the **Layer 0.5 AI Constitution**, **3-Choice Policy Studio**, `$0` Reflexes, a `<= 5s` global kill switch, and `$0` **Self-Housekeeping** (`cns housekeep`). Try it safely at `$0` in the **[Advanced Test Lab](examples/advanced-test-lab/README.md)** (`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`) ([Autonomous Project Lifecycle Handbook](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).

### Choose Your Autonomy Level (Levels 0–5)

| Level | Mode | Primary Entry Point | Key Guardrails |
| :--- | :--- | :--- | :--- |
| **0–1** | **Solo Git Memory & Guided Queue** | `cns new` → `claim` → `verify` → `release`, `/cns-next` | Zero ceremony, POSIX `flock`, SHA-256 receipts |
| **2** | **Coordinated Swarms, Teams & Panels** | `/swarm`, `/cns-flow`, `/cns-panel`, `cns teams` | Disjoint `owns_paths` locks, `13` personas (`can_edit_code: false`), `awaiting: human` |
| **3–4** | **Autopilot Canary & Bounded Multi-Wave** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | Isolated worktrees, spend caps, `Writer != Auditor`, `<= 5s` kill switch |
| **5** | **Reflex-Driven Continuous Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` Constitution, `DEC-*` blocking, Causal Rollback, `L4` human wall |

---

## Platform Capabilities at a Glance

| Capability | What SwarmCNS Gives You | Deep Dive |
| :--- | :--- | :--- |
| **Formally Verified & Battle-Tested in Live Test Labs** | **78 Lean 4 modules** (`683` public / `863` total theorems, `0 sorry`), **13 TLA+ models** (`26` configs, `2.99M+` states), `<1s` AST ratchets, `$0` **Autopilot Test Lab** (`8/8` suites, `36/36` checks, `cns sim-lab`), and **20–50 Agent Scale Sim** (`0` double-claims, `0` corrupted cards, `0` lost messages, `p95 <= 36ms`). | [docs/VERIFICATION.md](docs/VERIFICATION.md) · [Formal Verification Handbook](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **Native MCP & ACP Server** | Zero-dependency `stdio` & loopback Streamable-HTTP MCP server exposing **`86` tools across `6` Lean 4–verified profiles** (`core` `20`-tool default, `readonly` `43`, `owner_readonly` `43`, `inbox_only` `2`, `cos` `84`, `full` `86`), `16` `--client` presets, agent framework recipes (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), and native `cns acp serve`. | [Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [MCP Profiles](docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **Official IDE Plugins & Upgrades** | Non-conflicting **3-layer install** across **10 IDE ecosystems** + **6 marketplace/registry manifests** (`17` `/cns*` slash commands, `18` skills, `0` always-on context bloat) and `<5s` safe `--upgrade`. | [docs/INSTALLATION.md](docs/INSTALLATION.md) · [IDE Plugins Handbook](docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **Local GraphRAG Recall & Fast Card Search** | Local `0o600` SQLite FTS5 + 2-hop graph recall (`cns recall`) and fast indexed card search (`cns find`) with `<100ms` lazy incremental refresh and strict `PRIV-06` privacy partitioning. | [Knowledge Factory Handbook](docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Recall Handbook](docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **Composable Modules, Blueprints & `cns_extensions` SPI** | Lightweight core by default (`PyYAML` + stdlib only), plus `8` opt-in domain modules (`autopilot`, `theory`, `lean`, `experiments`, `releases`, `ops`, `github_bridge`, `trackers`), `28` card templates, `24` loop blueprints (`19` engineering + `5` vertical), `13` personas, `5` teams, `4` workflows, and `47` Operational Handbooks. | [Platform Map](docs/PLATFORM_ARCHITECTURE_MAP.md) · [47 Handbooks](docs/handbooks/README.md) |

---

## What's New in `v2.5.2`

- **Stronger private-reference checks:** Every card relationship field is now checked for links to private cards and epics, exact private IDs are caught, and CI logs show a short `private-ref:` code instead of the private ID.
- **Safer privacy and audit gates:** Unreadable config files and truncated or shallow Git history now block instead of passing quietly, and the Git hooks check exactly what you commit and push.
- **Safer tooling:** Better secret scrubbing for `age` keys, stricter handling of unknown visibility values, and `ssh-keygen` is found only in trusted system locations, including NixOS and Linuxbrew ([`CHANGELOG.md#252--2026-12-18`](CHANGELOG.md#252--2026-12-18)).

### Recent Releases

- **Native OpenCode Lifecycle Hooks, FinOps Prompt Cache Hit % & Opt-In Always-On Dashboard Service (`v2.5.1`):** Adds a zero-dependency OpenCode plugin with card-guard and live `.cns-board/` directives, vendor-accurate cache hit ratios in `cns usage leaderboard --json` and the 14-locale Dashboard, a default-OFF **Auto-Import IDE Costs** toggle, and an opt-in loopback-only `cns site service` with auto-restart on upgrade ([`CHANGELOG.md#251--2026-12-17`](CHANGELOG.md#251--2026-12-17)).

- **Opt-In Zero-Noise Upstream Drift Radar & Graduated Auto-Maintenance (`v2.5.0`):** Watches zero-dependency external CLIs, MCP specifications, IDE integrations, and SDK adapters on an opt-in basis (off by default), filters out routine release noise so only breaking, protocol, or security drift opens deduplicated inbox alerts, protects consuming repositories behind strict core-boundary and Lean 4 (`78` modules / `683` public / `863` total theorems) gates across `report_only`, `approve_pr`, and opt-in `autopilot_patch` modes, adds weekly isolated Live-SDK Canary CI (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), adds read-only `cns_upstream_status` MCP tool (`86` total tools keeping `core=20`), adds 14-locale Dashboard Radar controls, and improves Ubuntu CI reliability ([`CHANGELOG.md#250--2026-12-16`](CHANGELOG.md#250--2026-12-16) · [Upstream Drift Radar Handbook](docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)).

- **Community Polish — MCP Claim Overlap Warnings, Prominent `strict_path_locks` & Export `source_id` Stamps (`v2.4.1`):** Surfaces cross-worktree and shared-additive overlap warnings directly in MCP `cns_claim` and CLI `cns claim --json` responses, highlights `strict_path_locks: true`, adds `PRIV-06`-safe `source_id` stamps across exported artifacts, and speeds up macOS CI ([`CHANGELOG.md#241--2026-12-16`](CHANGELOG.md#241--2026-12-16)).
- **Two-Tier Preflight Coherence Gate, Swarm Ergonomics, Light Adoption, Agent Interop & Devcontainer QA (`v2.4.0`):** Adds `<200ms` cross-epic preflight coherence checks (`cns preflight` / MCP `cns_preflight_check`, `85` MCP tools keeping `core=20`), Light-vs-Full onboarding (`cns init --profile light|full`, `cns upgrade-profile`, quiet dismissible `cns hints`), daily activity & provenance tools (`cns today`, `cns find --since`, `cns knowledge coverage`, recall provenance weighting, reclaim intent-vs-wreckage triage, `reads_paths` + opt-in `cns stale --rerun`, opt-in CoW worktree seeding, `shared_additive_paths` + merge-driver hooks, wake-on-release rebase guards), zero-dep recipes for **LangGraph, CrewAI, Google ADK, and OpenAI Agents SDK** ([examples/integrations/agent-frameworks/](examples/integrations/agent-frameworks/README.md)), ephemeral local Docker/Colima Devcontainer QA (`cns qa-gate devcontainer`), and `4` new Lean 4 matrices (`77` modules / `674` public / `854` total theorems, `0 sorry`) ([`CHANGELOG.md#240--2026-12-16`](CHANGELOG.md#240--2026-12-16)).
- **Utility-Confirmed Hebbian GraphRAG Traversal Hardening (`v2.3.3`):** Replaces retrieval-only bridge self-reinforcement with genuine co-activation and real-use confirmation across CLI (`cns brief`, `cns release`), MCP (`cns_card_read`), and live Dashboard (`GET /api/doc`), backed by `HebbianSignalGateMatrix.lean` (`#73`) ([`CHANGELOG.md#233--2026-12-16`](CHANGELOG.md#233--2026-12-16)).
- **Unified Next-Batch Audit, Draft-vs-Reviewed Working Notes & Dashboard Upgrade Banner (`v2.3.2`):** Run `cns next` (or `cns_next_batch` MCP) for a `$0` repo-wide triage batch across quarantined intake, fast-filed cards, open follow-ons, closeouts, drafts, and ready work (`tier1`/`tier2`/`tier3` Autopilot policy tiers), distinguish unreviewed agent working notes with `cns new --draft`, `cns review`, and `cns recall --reviewed-only`, and show an offline dismissible **What's New** banner and **Experiments** hardware platform filter across all 14 Dashboard locales (`2,634` keys) ([`CHANGELOG.md#232--2026-12-15`](CHANGELOG.md#232--2026-12-15)).
- **Idle/Planned vs. Running Clarity, Mechanical Follow-On Harvester & Mobile Polish (`v2.3.1`):** Tags ambient peers as `[running:<card>]`, `[editing:<paths>]`, or `[idle]` with `(R running, E editing)` counts, surfaces derived epic `execution_state` (`planned | idle | running | blocked | complete`) across CLI, `cns top`, and the 14-locale Dashboard, mechanically harvests interactive-chat `## Follow-on tasks` via a `$0` `Stop` hook + `<50ms` `PreInvocation` transcript sweeper + `cns release --followon`, and adds mobile Chat FAB bottom clearance on `#boardChainsFollowonsPanel` ([`CHANGELOG.md#231--2026-12-15`](CHANGELOG.md#231--2026-12-15)).
- **Single-Orchestrator Background Swarm Chains, Durable Follow-On Ledger & Hebbian GraphRAG (`v2.3.0`):** Run declarative multi-stream chains from one Orchestrator chat (`cns chain`), track zero-drop `cns followon` records across Chat, 14-locale Dashboard, and Autopilot v2, strengthen frequently traversed GraphRAG pathways with privacy-partitioned Hebbian learning + `0.20` decay floor (`cns recall`), start non-engineering repos with `5` vertical blueprints, pull local-only `$0` strategy briefs (`cns digest --strategy`), and verify with `70` Lean 4 modules / `13` TLA+ models ([`CHANGELOG.md#230--2026-12-14`](CHANGELOG.md#230--2026-12-14)).
- **Dogfooding Hardening, Atomic Auto-IDs, `cns_card_status` in `core` MCP & `cns status --reopen` (`v2.2.4`):** Concurrent `--auto-id` locking, privacy-only pin hashing for non-private streams, unified bare `--epic` resolution, `cns find --stream` v3 index, `cns_card_status` in `20`-tool `core` MCP, and `cns status <ID> todo --reopen` ([`CHANGELOG.md#224--2026-12-14`](CHANGELOG.md#224--2026-12-14)).
- **Ambient Cross-Chat Discovery & Governed OpenAPI 3.x Bridge (`v2.2.3`):** Zero-noise solo, automatic peer-overlap negotiation (`cns_edit_guard.py`), single-spokesperson escalation (`cns ambient`), 14-locale Dashboard conflict resolver, and dry-run-by-default REST spec bridge (`cns openapi`) ([`CHANGELOG.md#223--2026-12-14`](CHANGELOG.md#223--2026-12-14)).
- **Zero-Loss `README.md` Redesign & `llms.txt` (`v2.2.2`):** Crisp front door backed by `docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, merged `docs/INSTALLATION.md`, root [`llms.txt`](llms.txt), and 7-language `docs/i18n/README.*.md` sync ([`CHANGELOG.md#222--2026-12-13`](CHANGELOG.md#222--2026-12-13)).
- **Opt-In `$0` Self-Housekeeping & Autopilot v2.2 (`v2.2.0`–`v2.2.1`):** Boundary cleanup behind a `576`-state Lean 4 gate (`cns housekeep`), periodic `$0` digests (`cns autopilot report`), 4-Tier Escalation + stall watchdog, Remote Git CAS Leases, and Autonomy Levels 0–5 ([`CHANGELOG.md#221--2026-12-13`](CHANGELOG.md#221--2026-12-13)).
- **Stay Updated (`updates.swarmcns.ai`):** Subscribe to release announcements and Atom feeds at **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)** or read the full history in **[CHANGELOG.md](CHANGELOG.md)**.

---

## Essential CLI (6 Daily Commands)

| Command | Purpose |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | List cards whose dependencies are all satisfied |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | Atomically lock a card and declare owned file paths |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | Record a SHA-256 tamper-evident verification receipt |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | Release the lock and mark work complete |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | Search local GraphRAG memory or emit a local-only strategy brief |
| `cns chain status` / `cns followon list` / `cns doctor` | Inspect background swarm chains, follow-on ledger, or `DOC-01`..`DOC-21` health |
| `cns upstream status` / `cns upstream check --dry-run` | Inspect opt-in external ecosystem watches without noise |

```sh
# Daily agent loop in 4 commands (or run `cns ui` for the live Dashboard)
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# Single-orchestrator chains, durable follow-ons, local strategy brief & optional upstream radar
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

See every subcommand, Metaswarm board operation, sandbox check, and MCP server flag in the full **[CLI Reference (`docs/CLI_REFERENCE.md`)](docs/CLI_REFERENCE.md)**.

---

## Fair Source License, How It Was Built & Community

### Fair Source License (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge)

- **100% free for personal, academic, research, and internal company use:** Individuals, startups, and enterprises can freely use SwarmCNS (`FSL-1.1-Apache-2.0`, `Copyright (c) 2026 Nova Spivack`) inside personal or commercial repositories, automatically converting to **`Apache-2.0`** after 2 years ([LICENSE](LICENSE) · [Plain-English Licensing Guide (`docs/LICENSING.md`)](docs/LICENSING.md)).
- **`Apache-2.0` Edge Components:** Repo-touching CI Actions (`actions/cns-proof-check/`), IDE plugins (`plugins/`), skills, and CI templates (`examples/ci/`) are licensed under **`Apache-2.0`**. *(Historical releases `<= v1.10.x` published under `novaspivack/eos` remain `AGPL-3.0-only`; commercial OEM/hosted licenses are available via **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.)*
- **Operational Boundaries:** SwarmCNS is a local Git-native control plane — individual file writes are POSIX `flock` + `fsync` crash-atomic, multi-file checkpoints are coordinated single-writer updates, and the local Dashboard binds strictly to loopback (`127.0.0.1` / `localhost` / `::1`) and runs read-only unless `--writable` is passed ([Architecture](docs/ARCHITECTURE.md) · [Security Model](SECURITY.md)).

### How SwarmCNS Was Built & Multi-Agent Provenance

SwarmCNS grew out of writing roughly **15 million lines of agentic code** across Cursor, Claude Code, Codex, and Antigravity — then dogfooding SwarmCNS itself to coordinate multi-IDE Metaswarms on its own codebase. Created and maintained by **Nova Spivack**, SwarmCNS has been built collaboratively across:

1. **Antigravity** — Primary builder and multi-agent Metaswarm orchestrator across SwarmCNS `v0.1` through `v2.5.2`, driving the core Git-native CLI, MCP server, local Dashboard, optional modules, and formal verification suite.
2. **Claude Code** — Cross-IDE co-development, optional Theory & Reasoning module contributions, and multi-session testing.
3. **Codex** — Cross-IDE coordination testing, CLI refinement, and code reviews.
4. **Grok Build (formerly Cursor)** — Cross-IDE coordination testing, workspace integration, and UI iteration.

### Contributing, Security & Community

- **Contribute & Report Security Issues:** Pull requests are welcome under **[CONTRIBUTING.md](CONTRIBUTING.md)** and **[CLA.md](CLA.md)**; report security or private support issues to **[support@swarmcns.ai](mailto:support@swarmcns.ai)** ([SECURITY.md](SECURITY.md)).
- **Star, Register & Discuss:** **[Star this repo](https://github.com/swarmcns/swarmcns)** · **[Register at updates.swarmcns.ai](https://updates.swarmcns.ai)** · **[Join GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**.
