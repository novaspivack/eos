# SwarmCNS™ Handbooks & Operational Runbooks

Step-by-step, copy-pasteable operational playbooks for **SwarmCNS** — **the agentic nervous system**, a breakthrough cross-platform coordination layer for AI agents and swarms covering solo workflows, local multi-IDE Metaswarms, distributed team governance, Chief of Staff MCP setups, cloud worker sandboxes, formal verification, crash recovery, and domain factories. Designed for both **builders new to multi-agent Git workflows** and **deeply technical engineers** looking for exact CLI commands and reference specs.

> Every handbook below follows SwarmCNS's **Standard 5-Part Architecture**: **1. Executive Summary** → **2. Real-World Use Cases** → **3. Concrete High-Level Worked Example** → **4. Step-by-Step Setup & Implementation Guide** → **5. Full Technical Specification & Reference Details** (100% technical depth preserved).

## Table of Contents

1. [7 Copy-Ready Quick-Start Runbooks](#7-copy-ready-quick-start-runbooks)
2. [All 47 Handbooks by Domain](#all-47-handbooks-by-domain)
3. [Quick Reference Map](#quick-reference-map)

---

## 7 Copy-Ready Quick-Start Runbooks

Each runbook below gives you a minimal end-to-end command sequence for a common SwarmCNS workflow. Read the linked handbook underneath each block for architectural background, options tables, and edge cases.

### 1. Solo Coding (Single Repo, Zero Overhead)

Start here when working alone with one AI coding agent on one repository. SwarmCNS initializes a 4-card onboarding epic, enforces atomic card claims and file ownership, and serves a local loopback Dashboard.

```sh
# 1. Install SwarmCNS into your repository with the starter epic
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --with-starter

# 2. Check ready work, recall related history, and claim a card with declared file ownership
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py recall "auth" --limit 8
python3 cns/epic.py claim S1-01 --agent solo-dev --epic specs/EPIC_000_CNS --owns-paths src/app.py

# 3. Release after tests pass, verify PR Proof Gate, checkpoint state, and open the local Dashboard
python3 cns/epic.py check-pr --strict
python3 cns/epic.py release S1-01 --agent solo-dev --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py site serve --writable --port 8765
```

- **Full guides:** [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md) · [SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md) · [User Guide](../USER_GUIDE.md)

### 2. Local Multi-IDE Swarm & Metaswarm (1 Machine, Zero Invites)

Use this workflow when running multiple chats or coding tools (for example, Antigravity `/swarm` plus Claude Code, Codex, or Cursor) concurrently on one machine. Coordinators claim cards on the primary checkout before spawning parallel worktrees, coordinate via the Cross-Session Board, and hand off overnight waves via Sentinels.

```sh
# 1. Coordinator claims cards BEFORE dispatching worker branches/worktrees
python3 cns/epic.py claim S1-01 --agent ag-coord --epic specs/EPIC_001_APP --owns-paths src/auth/ --worktree ../wt-s1-01 --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-1 --epic specs/EPIC_001_APP --owns-paths src/billing/ --worktree ../wt-s1-02 --branch feat/s1-02

# 2. Coordinate across sessions, release, checkpoint on main, and signal downstream waves
python3 cns/epic.py board post --from ag-coord --to @claude-1 --kind note --card S1-01 --message "Auth token schema locked"
python3 cns/epic.py release S1-01 --agent ag-coord --status done --clear-worktree --epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green --broadcast
```

- **Dashboard:** Open **Overview** (for the 3-mode Live Visual Progress Map) and **Board & Swarms**, and enable **`🔔 Alerts`** in the header for desktop notifications.
- **Full guides:** [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md) · [Worktree & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md) · [Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Agent Terminal Permissions](../AGENT_PERMISSIONS.md)

### 3. Distributed / Community Team Swarm + Embeddable Portal

Use this workflow when collaborating across multiple machines or onboarding external contributors safely. The Team Leader issues 10-minute expiring invites over hidden Git sibling refs, joiners verify and run inside hardened OCI sandboxes via the out-of-repo Global Trusted CLI, and maintainers publish a zero-PII static portal.

```sh
# Leader: issue a 10-minute invite and push hidden control refs
python3 cns/epic.py team invite --github bob-dev --role member --handle bob
python3 cns/epic.py board sync --push-only

# Joiner: verify strictly out-of-repo first, then join & run inside a hardened OCI sandbox
~/.cns/bin/cns verify-repo --strict --repo target-repo
~/.cns/bin/cns board sync --pull-only --repo target-repo
~/.cns/bin/cns team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo
~/.cns/bin/cns sandbox run --repo target-repo -- python3 -m pytest -q

# Maintainer: export zero-PII static portal + <cns-progress-map> embed bundle
python3 cns/epic.py site export-public --out ./public-site --with-embed --json
```

- **Full guides:** [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Community Swarm Portal Handbook](COMMUNITY_SWARM_PORTAL_HANDBOOK.md)

### 4. Lean 4 Proof Swarm (`--with-module lean`)

Coordinate 5–100+ parallel agents proving Lean 4 theorems against locked definitions and statement files. SwarmCNS decomposes subgoals into a disjoint leaf DAG, prunes dead branches, and audits `#print axioms` and anti-vacuity before checkpointing.

```sh
# 1. Enable the lean module and verify repository integrity
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module lean
python3 cns/epic.py verify-repo --strict

# 2. Sync theorem goals, inspect ready leaves, prune dead branches, and run strict Lean audit
python3 cns/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem
python3 cns/epic.py ready --epic specs/EPIC_001_LEN
python3 cns/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem
python3 cns/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --lake --strict
python3 cns/epic.py checkpoint --epic specs/EPIC_001_LEN
```

- **Full guide:** [Large-Scale Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)

### 5. Generalized AutoResearch / Eval Ratchet (`--with-module experiments`)

Run autonomous Karpathy-style optimization loops across ML training, Lean `sorry` burn-down, or symbolic benchmarks. SwarmCNS instantiates a multi-card loop blueprint, evaluates waves under a mechanical oracle with `greedy` or `beam` frontiers, restores discarded edits automatically, and logs an append-only leaderboard.

```sh
# 1. Enable the experiments module and instantiate the AutoResearch blueprint
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss --var metric_direction=min

# 2. Evaluate a wave with beam width 3 (auto-restoring regressions) and inspect the leaderboard
python3 cns/epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --strategy beam --beam-width 3 --restore-discard
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP --json
```

- **Full guide:** [Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)

### 6. Metaswarm Master Orchestrator / Chief of Staff

Connect an executive assistant (such as OpenClaw, Claude Desktop, Antigravity, Cursor, or VS Code) over SwarmCNS's native MCP server, and run the outer-loop Master Orchestrator to supervise multi-worktree teams. Personal safety ceilings always monotonically cap repository configs, and Root Human Escapes stay strictly blocked from agents.

```sh
# 1. Install the Global Trusted CLI & print Chief of Staff MCP config (readonly | cos | full)
python3 /path/to/swarmcns/scripts/install_global.py
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client claude

# 2. Inspect monotonic Master -> Parent -> Project policy & run outer-loop watchdog / QA
python3 cns/epic.py orchestrator policy --json
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --json
python3 cns/epic.py orchestrator skeptic --json
```

- **Full guides:** [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Terminal Control Room & FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)

### 7. Demo + Collision Lab (5-Minute Verification)

Explore SwarmCNS visually before adopting it on a live repo, or stress-test parallel coordination mechanics locally. Launch the bundled 16-epic Demo Project Dashboard or spin up a disposable Collision Lab to run real multi-process claim races and the 50-epic scale benchmark.

```sh
# Launch the 16-epic, 152-card, 4-stream Demo Dashboard (loopback 127.0.0.1:8766)
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Spin up a disposable Collision Lab & run multi-process claim races + 50-epic scale benchmark
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 /tmp/eos-collision-lab/scripts/stress_race.py
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 framework/epic.py sim-lab --json
```

- **Full guide:** [Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)

---

## All 47 Handbooks by Domain

### Metaswarms, Multi-User Admin & Chief of Staff

1. **[Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)** — Run multiple chats and AI coding tools (Antigravity, Claude Code, Codex, Cursor) concurrently on one device with zero invites, file-scope locks, worktrees, Conversation Forking Safety, Transcript Retry-Loop Stall Detection, and Sentinel chaining.
2. **[Native Git Worktrees, IDE Interop & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Run `claim --worktree` and `epic.py worktree`, auto-discover Antigravity/Claude Code/Cursor/Devin worktrees, route `_cns/` cleanly via `--git-common-dir`, run squash-merge release gates and safe `worktree gc`, roll back failed attempts with `cns rewind` Negative Memory, and enable opt-in signed commits.
3. **[Terminal Control Room (`cns top`) & Empirical FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)** — Supervise live fleets in the pure-stdlib `cns top` TUI (`--once --json`, `--status-line`, `[p]`/`[r]`/`[d]`/`[m]`/`[l]`, `--portfolio`), ingest Claude Code / Codex / OpenCode / OTLP telemetry (`cns usage ingest`, `otlp-listen`), record Devin `--acus`, override pricing, audit `DOC-15`, and compare models on cost per verified card.
4. **[Power Workflows Handbook (`v1.5.0`)](POWER_WORKFLOWS_HANDBOOK.md)** — End-to-end recipes combining 10-second `cns init`, parallel worktrees & Antigravity 2.39 `/fork`, `cns rewind` Negative Memory, 5-line `Verified by SwarmCNS` GitHub PR gates, `cns top` + FinOps Leaderboard, and zero-CDN `cns replay` build movies.
5. **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Sync your own second device via hidden Git sibling refs, administer teams (invites, joins, kicks), moderate peer traffic, enforce Pause/Resume, and recover stalled claims.
6. **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Connect OpenClaw, Claude Desktop/Cowork, Antigravity, Cognition Devin (`--client devin`), Gemini CLI (`--client gemini-cli`), Codex (`--client codex`), OpenCode, Cline, Roo Code, Zed, Goose, Amp (`16` `--client` presets), VS Code/Copilot, Cursor, or custom MCP agents to one or many SwarmCNS repos using least-privilege profiles (`35`/`35`/`2`/`20`/`71`/`73` tools across `readonly`/`owner_readonly`/`inbox_only`/`core`/`cos`/`full`, MCP `2025-06-18` `ToolAnnotations` + `structuredContent`, multi-MCP `filesystem`/`git` guardrails), loopback Streamable-HTTP MCP (`cns mcp serve --transport http`), and `8` privacy-filtered `cns://` resources.
7. **[Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)** — Run Cognition Devin (`devin-cloud`), OpenHands (`openhands-cloud`), Cursor Cloud, Codex Cloud, GitHub Codespaces, and elastic Docker/GPU worker nodes inside hardened OCI sandboxes with kernel CFS throttling and SETI@home quotas.
8. **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** — Configure the tool-agnostic outer-loop control plane, monotonic policy ceilings, recursive escalation trees terminating at the Root Human, worktree conflict adjudication, and Skeptic QA (including opt-in Cross-Model `Writer != Auditor` verification).
9. **[Program Orchestrator Handbook](PROGRAM_ORCHESTRATOR_HANDBOOK.md)** — Run an optional interactive `--role program-lead` supervisory session across `>= 2` concurrent or Sentinel-chained swarms (defaulting to keeping the planning chat on as strictly read-only `--role program-lead` when delivering 2+ Sentinel-chained `/swarm` prompts) with strict non-collision, `--to-epic` steering, zero-token `board watch --wake-on-message`, and bidirectional Chat <-> Dashboard mirroring.
10. **[Community Swarm Portal Handbook](COMMUNITY_SWARM_PORTAL_HANDBOOK.md)** — Accept outside contributors with SSH proof-of-possession, export allowlist-only zero-PII public progress JSON, and embed zero-CDN widgets (`cns-widget.js` and `embed.html`).

### Ecosystem Bridges, Trackers, IDE Plugins & Scientific Interop

11. **[Webhooks & Automation Bridges Handbook](WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md)** — Connect SwarmCNS to Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty, Linear, Jira, and Two-Way Mobile Approval Relays via local-only SSRF-hardened signed webhooks (`epic.py notify`) and zero-port GitHub `repository_dispatch` intake.
12. **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Install the official SwarmCNS Antigravity plugin and Claude Code / Cursor / Codex / OpenCode / Cline / Roo Code / Zed / Goose / Amp bundles (`scripts/install_plugin.py`, including `17` native `/cns*` slash commands with `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-design`, & `/cns-govern` across `18` skills), enforce 5-line `Verified by SwarmCNS` GitHub PR Proof checks (`epic.py check-pr` / `gh check-pr` + `Merge Confidence`), and sync GitHub Issues & PR summaries (`--with-module github_bridge`).
13. **[Selective Tracker & CRM Bridge Handbook](TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)** — Sync filtered working sets from Jira (including ADF), Linear, Trello, Notion, Salesforce/HubSpot CRM, Generic JSON, and zero-network `sentry`/`datadog`/`ci-log` observability exports via `epic.py sync` (`--with-module trackers`) with `--limit 25`/`100` caps, `<= 4 KB` thin cards, `<untrusted_external>` fencing, secret scrubbing, fail-closed PII blocking, and SHA-256 verification receipts.
14. **[OpenResearch & Scientific Swarms Handbook](OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md)** — Pair `alphaXiv/OpenResearch` (`orx`) and arXiv/Zenodo literature pipelines with SwarmCNS via MCP (`cos`/`readonly`), `epic.py snapshot` pinning for automated stale-claim detection, and `experiments`/`lean`/`theory` modules.

### Engineering Discipline, Formal Verification & Operations

15. **[SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** — Scope epics and specs cleanly, run Adversarial Crucible rounds, execute cross-model audits, Zero-Mock Stranger E2E verification, fast-path `cns new --private --auto-id` / `--batch-json` carding, and human review gates, and hand off phases cleanly.
16. **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — Understand and apply SwarmCNS's 4-layer Verification Pyramid (AST CI ratchets, stateful chaos fuzzing, zero-`sorry` Lean 4 decision matrices, and surgical TLA+ concurrency models).
17. **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Fast symptom-to-fix playbook for crashed agents or sleeping laptops (`reclaim`), queue precedence, tampered repos, sandbox gates, quota limits, emergency Pause/Resume, and stale evidence.
18. **[Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md)** — Onboard an active codebase with existing PRDs, RFCs, ADRs, and roadmaps into SwarmCNS without renaming files, plus posture-aware `.gitignore` privacy (`repo_posture`, `cns audit-public`) and safe framework upgrades.
19. **[Rules Deep Dive & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md)** — Master the 4-Layer Precedence System, protect multi-user Metaswarms against conflicting personal rules, coexist with external agentic memory, and run the heuristic linter.
20. **[Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md)** — Tour the bundled 16-epic Demo Project, test read-only MCP safely, and run the 4-process / 6-coordinator Collision Lab, the `$0` 8-suite Advanced Test Lab (`examples/advanced-test-lab/`), and the 20–50 agent swarm scale & chaos harness.
21. **[Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Instantiate `28` pure-YAML card templates (including `breakthrough-spike` and `dialectical-panel`), `9` governance mandate templates, `19` atomic nested-loop blueprints (including `product-onramp`, `breakthrough-discovery`, `dialectical-panel`, `evaluator-optimizer`, Knowledge Curator Loop, Hot-Path Speedup, Rigorous Design, Eval Regression Gate, Expand-Contract Migrations, SRE Ops/Postmortem, and Hygiene/Docs Sweep), `4` composable & bounded-recursive starter workflows (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`), `5` named agent teams (`core_delivery`, `product_discovery`, `program_governance`, `research_lab`, `design_studio`), `13` optional specialist personas, and optional zero-CDN UI Highlight Decks.
22. **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** — Author, type, stage, project into snapshots, and SHA-256 package your own optional SwarmCNS modules.
23. **[Releases & Postmortems Handbook](RELEASES_AND_POSTMORTEMS_HANDBOOK.md)** — Use `--with-module releases` for customizable release playbooks (`rel init-playbook`), `HEAD`-pinned formal QA (`rel gate-check`), release train cards, auto-changelogs, and blameless postmortems. See also **[SwarmCNS Release Playbook (Gates 0–6)](../RELEASE_PLAYBOOK.md)**.

### Research, Lean 4, AutoResearch, CRM & Non-Code Knowledge Management

24. **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — Use `--with-module theory` to track hypotheses, typed reasoning relations, `undermined` or `stale_premise` review signals, and SHA-256 bound proofs and simulations.
25. **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — Use `--with-module experiments` for Karpathy-style mechanical-oracle AutoResearch ratchets across ML, Lean, math, and physics with `greedy` and top-$k$ `beam` frontiers.
26. **[Large-Scale Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Use `--with-module lean` for 5–100+ agent Lean 4 formalization campaigns with frozen interface files, disjoint leaf DAGs, `#print axioms` auditing, dead-branch pruning, and Lakefile RCE scanning.
27. **[CRM & Business Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Run CRM pipelines, partner/investor outreach, watchlists, and non-engineering business operations (`--with-module ops`) using custom streams, `"card it"` workflows, `private_team` (`repo_private`) vs. gitignored `local_private` streams, `PRIV-06` one-way splits, and hard PII-commit guards (distinct from [SRE & Incident Operations](SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
28. **[Knowledge Base & Non-Code Collaboration Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Run SwarmCNS on zero-code repositories for Deferred Ideas promotion, reading lists, watchlists, Knowledge Graph exploration, and Rolling Phased Chat.
29. **[Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)** — Run a company or multi-bot autonomous fleet (Grok Bot, OpenClaw, Claude Cowork/Code, Codex, Dot, Duet) across code and non-code departments on a `private_team` Git-backed SwarmCNS repo with `repo_private` + `local_private` layering, `cns audit-public`, external DB/SaaS integration patterns, and lightweight CI.

### PR Proof, Trust & Cross-Model Verification

30. **[PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)** — Beginner-friendly walkthrough for `Verified by SwarmCNS` PR Proof Packets, `Owned Files SHA-256` integrity, the 1-commit workflow (no false `HEAD` drift), 5-line `@v1` GitHub Action, optional signed commits, safe two-stage `workflow_run` fork-PR comments, `DOC-13` hygiene, and build-time Lean 4 proofs (with zero Lean install required by users).
31. **[Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)** — Beginner-friendly guide to mechanical `Writer != Auditor` verification across model families, zero-friction solo defaults vs. 1-line team opt-in and `~/.cns/master_policy.yaml` `locked_true` enforcement, allowlists & pairings, PR Proof Packet integration, and pairing with `/cns-crucible`, `/cns-audit`, `/cns-harden`, and Zero-Mock Stranger E2E verification.
32. **[Hybrid Recall, `wake_on:` Triggers, Role-Stack Bake-Offs & Sim-Lab Handbook](RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)** — Search past shipped work & standing decisions with dual-table FTS5 `cns recall`, wire read-only `wake_on:` triggers (`DOC-16`), benchmark role stacks with `cns bakeoff` (`1200x630` SVG Scorecards), enforce Holdout Scenarios & Typed Personas (`can_edit_code: false`), collaborate in live `#epic` Factory Rooms, run `cns top --portfolio` + OTLP/OpenCode/Devin FinOps, and verify workflows with `$0` `cns sim-lab`.
33. **[Autopilot Safety Kernel, Reactive Reflexes, Admitted Skills & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)** — Configure Layer-1 monotonic capability profiles (`basic`/`engineer`), Green/Amber/Orange/Red budget pacing, symmetric Positive+Negative `ResultsLedger`, out-of-process stdio JSON-RPC SPI plugins, `$0` reactive reflexes (`cns reflex`), SHA-256-pinned admitted skills (`cns skills`), native ACP (`cns acp serve`), opt-in `modules/autopilot/` (`cns dispatch`), and the `<= 5s` Global Kill-Switch (`cns kill-switch` + `DOC-17`).

### Quarantined Intake, Hot-Path Speedup, Design & SRE Ops (`v1.8.0` / `v1.9.3`)

34. **[Inbox Triage, Push-on-Intake & Dual Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)** — Route emails (`<mailbox>+cns-inbox[-<repo>]@<domain>` + Cloudflare Email Worker), Workspace Gemini flows, and blind write-only `inbox_only` MCP bots into quarantined Stream #1 `Inbox` (`INB-*`) with metadata-only Push-on-Intake `.cns-board/` notices, `$0` 60s `--watch-inbox` fallback polling, and the **Inbox-to-Stream Promotion Enrichment Rule**.
35. **[Hot-Path Profiling & Language-Agnostic Speedup Handbook](HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md)** — Run measure-first Tier 0/1/2 optimization loops using `cns init` multi-language profiler hints (`cProfile`, `cargo-flamegraph`, `pprof`, `--cpu-prof`, `perf`) and quantitative `perf-rust-jit-eval` native criteria.
36. **[Rigorous Design Methodology (`/cns-design`) Handbook](RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md)** — Run `/cns-design` (anti-bloat `<30 LOC` triage, 4-mode classification, optional host design skills, `>=2` role-matched cold critics, live Visual QA, and `rigorous-design-loop` / `system-redesign-audit` blueprints).
37. **[SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md)** — Run strictly read-only multi-plane SRE health rounds (`sre-ops-round`), quarantine net-new anomalies into `INC-*`/`BUG-*` cards, and close blameless postmortem loops (`incident-postmortem-loop`).

### Autonomous Lifecycle, Control Plane, Safety Guards & Background Services (`v1.9.0`–`v1.9.1`)

38. **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — Run opt-in Autopilot v2 (`3A–3D` self-healing, 4-phase journal, guarded Draft Auto-PR), 3-Choice Policy Studio (`cns/mandates.yaml`, `9` mandate templates, `8` dials, Shadow mode, `50`-epoch ring, TTL steering), Default SwarmCNS AI Constitution (`Layer 0.5`, Articles I–V), Causal Decision Rollback (`DEC-*`, Human-Commit Guard, diamond preservation), `L0..L4` self-improvement envelope, closed-loop authority (`cns_control_loops.py`), policy-sandboxed methodologies (`cns_methodologies.py`), `wait-human`/`resume-human`, and reversible `archive`/`trash`/`restore` (`DOC-19`, Non-Autopilot Zero-Tax default).
39. **[Community & Support Control Plane Handbook](COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md)** — Operate the Two-Tier Community & Support Control Plane (Public GitHub Front Door via `github_bridge` + Private `support@swarmcns.ai` Back Office via `support_public_quarantined`), `PRIV-05` privacy guards, Ship-to-Notify zero-PII `promoted_from` linkage, `$0` recall draft replies, physical rate fuses, Owner Email-to-CoS, macOS `launchd` watchers (`service install-launchd`), and hardened loopback HTTP MCP (`owner_readonly`).
40. **[Git-Native Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md)** — Turn scattered team know-how into Git-versioned `KFL`/`DEC` knowledge cards (*Skills*, *Domain Knowledge*, *Data Access*) linked to the code and decisions they govern, with non-destructive doc-rot review reminders (`valid_until`/`ttl_days` — SwarmCNS never deletes knowledge), `governs` / `impact()` checks, `O(N)` GraphRAG `cns recall`, and cycle/privacy-checked Cross-Repo Dependency Links (`cns_cross_repo.py`).
41. **[Background Services & Auto-Start Handbook](BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)** — Opt-in cross-platform non-root background services (`cns service render|install|status|uninstall`) for macOS `launchd`, Linux `systemd --user`, and Windows Task Scheduler, sleep/wake catch-up matrix, log inspection, and strict `[y/N]` consent in `cns init`.
42. **[Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)** — Configure optional per-task LLM profiles (`12` provider presets including `$0` local, Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI, Groq, Mistral, and custom OpenAI-compatible) in `0o600` `.eos-local/models.json` (env-var refs only), ordered fallback chains, anti-escalation cost guards, OpenRouter-aware cross-model verification, hard daily/per-card USD caps with automatic `$0` fallback, and SSRF protection.
43. **[Breakthrough Discovery & Roadblock-Breaking Handbook](BREAKTHROUGH_DISCOVERY_HANDBOOK.md)** — Break stalled engineering roadblocks, gnarly Heisenbugs, Lean 4 proof walls, and open research questions using 8 complementary strategies (First-Principles Discovery Cycle, Blind Parallel Divergent Generation, Inversion/TRIZ, Morphological Matrix & Cross-Domain Transfer, Anomaly-First Counterexamples, Scientific Differential Debugging, Genuine Innovation/Novelty via deeper unification & higher abstraction, and Hybrid Multi-Round Dialectical Panels with live human participant seats), with automatic `$0` stuck-card/rewind recommendations (`epic.py methodology recommend`).

### Composable Orchestration, Quality Gates, Remote Leases & Fork Mode (`v1.10.0`)

44. **[Composable Workflows, Named Teams, Specialist Personas & Hybrid Panels Handbook](WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)** — Opt into four progressive orchestration layers without adding overhead to SwarmCNS's lightweight core: `13` read-only/doc-scoped specialist personas (`is_safe_non_code_path()` containment, `product-onramp`, bounded `docs/REPO_MAP.md`), `5` named agent teams with first-class `human` / `human:<handle>` seats (`awaiting: human` Autopilot shield), Hybrid Dialectical Panels (`6` archetypes, `8` `panel_format` modes, `3` seat sources including live human Moderator/Member turns, `/cns-panel`), and pure-YAML composable workflows (`include_workflow:`, `max_depth <= 6`, `<= 40` cards, `research-to-spec` / `full-sdlc-delivery` / `iterative-refinement-loop` / `design-to-delivery`, `epic.py loop evaluate`, `epic.py methodology recommend`, `/cns-flow`).
45. **[Quality Gates, Remote Leases, Fork Mode & Hygiene Handbook](QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)** — Opt into symmetric `plan_gate` & `qa_gate` (globally OFF by default, monotonic per-spec/surface/card escalation, SHA-256-bound QA playbooks, pluggable methodologies, Gherkin AC, human-only `human_review`, exit codes `3/4/5`), read-only network-denied `epic.py sandbox reviewer`, `approved_base_commit` monotonic PR proofs + SLSA provenance, cross-machine Remote Git CAS Leases (`epic.py lease`), turnkey `epic.py gh work-issue` + `cns-fork-coordinator.yml`, `PreToolUse` Card Guard + stream enrichment/`--auto-link`, `$0` `backlog hygiene`, dry-run `bulk`, `$0` `digest`, and `related_repos` + offline-first `deps check`.
46. **[External Bots & Automated Streams Handbook](EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)** — Connect external AI assistants and bots (Grok, Dot, Duet, OpenClaw, Slack/Discord bots, custom scripts) to SwarmCNS via `inbox_only` / `owner_readonly` / `core` MCP and multi-stream routing (`cns_routing.yaml`) to monitor X/social posts, bookmarks, email, support, sales/CRM inbounds, and industry intel—and close their own replied items cleanly with `cns_intake_resolve` / `cns intake resolve`.
47. **[Upstream Drift Radar & Graduated Auto-Maintenance Handbook](UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)** — Opt into zero-noise `$0` monitoring (`cns upstream init|check|ack|status|sweep`, read-only MCP `cns_upstream_status`) for external CLIs, MCP/ACP/OpenAPI protocols, and zero-dep SDK adapters (complementing Dependabot/Renovate) with hard consuming-repo core-boundary protection (`Lean 4 #78`), deduplicated `#1 Inbox` carding, graduated remediation (`report_only` / `approve_pr` / `autopilot_patch`), a `$0` sidecar, weekly isolated Live-SDK Canary CI (`upstream-canary.yml`), and 14-locale Dashboard Settings & Overview Radar controls.

[↑ Back to Top](#table-of-contents)

---

## Quick Reference Map

| If you want to... | Start here |
| :--- | :--- |
| Run multiple parallel agent chats (e.g., Antigravity `/swarm` + Claude Code / Codex / Cursor) on one laptop | [LOCAL_METASWARM_HANDBOOK.md](LOCAL_METASWARM_HANDBOOK.md) |
| Run native linked Git worktrees across IDEs or roll back failed attempts with `cns rewind` | [WORKTREE_AND_REWIND_HANDBOOK.md](WORKTREE_AND_REWIND_HANDBOOK.md) |
| Supervise fleets from `cns top` or compare model cost per verified card & rework waste | [TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) |
| Follow end-to-end `v1.5.0` recipes (`cns init`, worktrees, `cns rewind`, PR proof, `cns top`) | [POWER_WORKFLOWS_HANDBOOK.md](POWER_WORKFLOWS_HANDBOOK.md) |
| Sync two of your own devices or onboard teammates securely | [MULTI_USER_METASWARM_ADMIN_HANDBOOK.md](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) |
| Connect an OpenClaw, Claude Desktop, Cognition Devin, or Antigravity Chief of Staff agent | [CHIEF_OF_STAFF_MCP_HANDBOOK.md](CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| Run Cloud Agents (Cognition Devin, Cursor Cloud, Codex Cloud) or elastic Docker/GPU worker nodes | [CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) |
| Run a Master Orchestrator watchdog, policy engine, or recursive swarm tree | [METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) |
| Supervise 2+ concurrent or Sentinel-chained swarms interactively (`--role program-lead`) | [PROGRAM_ORCHESTRATOR_HANDBOOK.md](PROGRAM_ORCHESTRATOR_HANDBOOK.md) |
| Accept community swarm applications or embed a public live progress map | [COMMUNITY_SWARM_PORTAL_HANDBOOK.md](COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| Run Crucibles, human review gates, and end-to-end delivery waves | [CNS_BEST_PRACTICES_HANDBOOK.md](CNS_BEST_PRACTICES_HANDBOOK.md) |
| Add TLA+, Lean 4, fuzzing, and AST ratchets to your epics | [FORMAL_VERIFICATION_HANDBOOK.md](FORMAL_VERIFICATION_HANDBOOK.md) |
| Fix a stalled card, collision error, or security verification failure | [INCIDENT_AND_RECOVERY_RUNBOOK.md](INCIDENT_AND_RECOVERY_RUNBOOK.md) |
| Migrate an existing codebase into SwarmCNS without breaking docs | [ADOPTING_EXISTING_REPO_HANDBOOK.md](ADOPTING_EXISTING_REPO_HANDBOOK.md) |
| Audit repo or personal rules for SwarmCNS conflicts (`epic.py check-rules`) | [RULES_AND_CONFLICT_LINTER_HANDBOOK.md](RULES_AND_CONFLICT_LINTER_HANDBOOK.md) |
| Tour the 16-epic Demo Project, run the Advanced Test Lab, or stress-test 20–50 agent scale & collision harnesses | [DEMO_AND_COLLISION_LAB_HANDBOOK.md](DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| Instantiate card templates, nested-loop blueprints, or UI Highlight Decks | [TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) |
| Build or package a custom optional SwarmCNS module (`modules/<name>/`) | [CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) |
| Manage releases, auto-changelogs, pre-release gates, and postmortems | [RELEASES_AND_POSTMORTEMS_HANDBOOK.md](RELEASES_AND_POSTMORTEMS_HANDBOOK.md) |
| Run a math, physics, or theoretical research programme | [RESEARCH_AND_THEORY_HANDBOOK.md](RESEARCH_AND_THEORY_HANDBOOK.md) |
| Run Karpathy-style AutoResearch mechanical-oracle optimization swarms | [EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) |
| Run a 5–100+ agent Lean 4 formalization swarm with soundness auditing | [LEAN_PROOF_SWARMS_HANDBOOK.md](LEAN_PROOF_SWARMS_HANDBOOK.md) |
| Track CRM pipelines, partner/investor outreach, and business operations in Git (distinct from DevOps/SRE) | [CRM & Business Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md) |
| Maintain a Git-native knowledge base, notes, or Deferred Ideas library | [KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) |
| Run a company or multi-bot autonomous fleet (Grok Bot, OpenClaw, Cowork, Dot, Duet) on a private SwarmCNS repo | [AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |
| Connect Zapier, IFTTT, n8n, Make, Slack, Discord, PagerDuty, Linear, Jira, or a Mobile Approval Relay | [WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md](WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) |
| Install the official SwarmCNS Antigravity plugin or Claude/Cursor/Codex bundles, or sync GitHub Issues & PRs | [IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| Sync filtered working sets from Jira, Linear, Trello, Notion, Salesforce/HubSpot CRM, or custom JSON (`--with-module trackers`) | [TRACKER_AND_CRM_BRIDGE_HANDBOOK.md](TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) |
| Pair `alphaXiv/OpenResearch` (`orx`) and arXiv/Zenodo literature pipelines with SwarmCNS evidence pinning | [OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md](OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| Set up `Verified by SwarmCNS` PR Proof Packets, `Owned Files SHA-256`, signed commits, or safe fork-PR CI | [PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) |
| Enforce `Writer != Auditor` cross-model verification, pairings, or `~/.cns/master_policy.yaml` locks | [CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) |
| Run `cns recall`, `wake_on:` triggers, `cns bakeoff` scorecards, Holdouts, Typed Personas, `#epic` Rooms, or `$0` `sim-lab` | [RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md](RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| Run opt-in `cns dispatch`, budget pacing, `<= 5s` kill-switch, `$0` reflexes, `cns skills`, or `cns acp serve` | [AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) |
| Triage external drops, wire Gmail/Cloudflare Email Bridge, or connect `inbox_only` / Workspace Gemini bots | [INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) |
| Profile CPU/latency hot paths across Python/Rust/Go/TS/JVM/C++ with `profile-guided-speedup` | [HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md](HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) |
| Run `/cns-design` multi-critic reviews for UI, workflow, API, or redesign tasks | [RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md](RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) |
| Run read-only multi-plane SRE health rounds, quarantine incidents, and write blameless postmortems | [SRE_AND_INCIDENT_OPS_HANDBOOK.md](SRE_AND_INCIDENT_OPS_HANDBOOK.md) |
| Configure Autopilot v2 (`3A–3D`), Policy Studio, Layer `0.5` AI Constitution, Causal Decision Rollback, `wait-human`, or reversible archive/trash | [AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) |
| Run the Two-Tier GitHub + `support@swarmcns.ai` Support Control Plane, Owner Email-to-CoS, `launchd`, or loopback HTTP MCP (`owner_readonly`) | [COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md](COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) |
| Build a Git-native Knowledge Factory (`KFL`/`DEC`), `O(N)` GraphRAG `cns recall`, or Cross-Repo Dependency Links | [KNOWLEDGE_FACTORY_HANDBOOK.md](KNOWLEDGE_FACTORY_HANDBOOK.md) |
| Install opt-in background services (`cns service`) on macOS `launchd`, Linux `systemd`, or Windows Task Scheduler | [BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md](BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) |
| Route optional per-task LLM calls (OpenRouter, Ollama, Anthropic, OpenAI, Gemini) with fallback chains & USD caps | [MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) |
| Break hard roadblocks, stalled rewinds, or invent genuinely new designs (`breakthrough-discovery`, `breakthrough-spike`) | [BREAKTHROUGH_DISCOVERY_HANDBOOK.md](BREAKTHROUGH_DISCOVERY_HANDBOOK.md) |
| Opt into `13` specialist personas, `5` named teams with human seats, Hybrid Dialectical Panels (`/cns-panel`), or composable workflows (`/cns-flow`) | [WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md](WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) |
| Opt into `plan_gate`/`qa_gate`, `sandbox reviewer`, Remote CAS Leases, Fork Mode (`gh work-issue`), `$0` `backlog hygiene`/`digest`, `bulk`, or `deps check` | [QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md](QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) |
| Connect external bots (Grok, Dot, Duet, OpenClaw, social/bookmark/email watchers) to automated coding & non-coding streams (`cns_intake_add`/`cns_intake_resolve`) | [EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md](EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) |
| Opt into `$0` Upstream Drift Radar (`cns upstream`), graduated Draft PR maintenance, or weekly Live-SDK Canary CI | [UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md](UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md) |

---

*See also: [README](../../README.md) · [Quick Start](../../QUICKSTART.md) · [CLI Reference](../CLI_REFERENCE.md) · [Dashboard Tour](../DASHBOARD_TOUR.md) · [Installation](../INSTALLATION.md) · [llms.txt](../../llms.txt) · [Release Playbook](../RELEASE_PLAYBOOK.md) · [Platform Architecture Map](../PLATFORM_ARCHITECTURE_MAP.md) · [Comparison Matrix](../COMPARISON_MATRIX.md) · [FAQ](../FAQ.md) · [Vocabulary](../VOCABULARY.md) · [User Guide](../USER_GUIDE.md) · [Architecture](../ARCHITECTURE.md) · [Security Model](../../SECURITY.md) · [Verification](../VERIFICATION.md)*

[↑ Back to Top](#table-of-contents)
