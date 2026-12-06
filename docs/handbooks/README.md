# EOS Handbooks & Operational Runbooks (`v1.0.0`)

Step-by-step, copy-pasteable operational playbooks for running **EOS (Epic Operating System) `v1.0.0`** across solo workflows, local multi-IDE Metaswarms, distributed community teams, Chief of Staff MCP setups, Lean 4 proof campaigns, AutoResearch ratchets, Master Orchestrators, formal verification, crash recovery, CRM/outreach, and non-code Git-native knowledge bases.

## Table of Contents

1. [7 Copy-Ready Quick-Start Runbooks](#7-copy-ready-quick-start-runbooks)
2. [All 20 Handbooks by Domain](#all-20-handbooks-by-domain)
3. [Quick Reference Map](#quick-reference-map)

---

## 7 Copy-Ready Quick-Start Runbooks

### 1. Solo Coding (Single Repo, Zero Overhead)

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --with-starter
python3 eos/epic.py ready --epic specs/EPIC_000_EOS
python3 eos/epic.py claim S1-01 --agent solo-dev --epic specs/EPIC_000_EOS --owns-paths src/app.py
# ...implement, test, verify...
python3 eos/epic.py release S1-01 --agent solo-dev --status done --note "Tests green" --epic specs/EPIC_000_EOS
python3 eos/epic.py checkpoint --epic specs/EPIC_000_EOS
python3 eos/epic.py site serve --writable --port 8765
```

- **Full guide:** [Adopting an Existing Repo](ADOPTING_EXISTING_REPO_HANDBOOK.md) & [EOS Best Practices](EOS_BEST_PRACTICES_HANDBOOK.md).

### 2. Local Multi-IDE Swarm & Metaswarm (1 Machine, Zero Invites)

```sh
# Coordinator claims BEFORE dispatching worker branches/worktrees (live locks + Subway Map trains)
python3 eos/epic.py claim S1-01 --agent ag-coord --epic specs/EPIC_001_APP --owns-paths src/auth/ --worktree ../wt-s1-01 --branch feat/s1-01
python3 eos/epic.py claim S1-02 --agent claude-1 --epic specs/EPIC_001_APP --owns-paths src/billing/ --worktree ../wt-s1-02 --branch feat/s1-02

# Cross-session handoff & overnight sentinel chaining
python3 eos/epic.py board post --from ag-coord --to @claude-1 --kind note --card S1-01 --message "Auth token schema locked"
python3 eos/epic.py release S1-01 --agent ag-coord --status done --clear-worktree --epic specs/EPIC_001_APP
python3 eos/epic.py checkpoint --epic specs/EPIC_001_APP
python3 eos/epic.py sentinel set wave-1 --status READY --ci-green --broadcast
```

- **Dashboard:** Open **Overview** (3-mode Progress Map) + **Board & Swarms**, and click **`🔔 Alerts`** for opt-in browser desktop notifications.
- **Full guide:** [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md).

### 3. Distributed / Community Team Swarm + Embeddable Portal

```sh
# Leader: issue 10-min invite (or accept SSH PoP application) and push hidden refs
python3 eos/epic.py team invite --github bob-dev --role member --handle bob
python3 eos/epic.py board sync --push-only

# Joiner: verify strictly out-of-repo first, then join & work inside hardened OCI sandbox
~/.eos/bin/eos verify-repo --strict --repo target-repo
~/.eos/bin/eos board sync --pull-only --repo target-repo
~/.eos/bin/eos team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo
~/.eos/bin/eos sandbox run --repo target-repo -- python3 -m pytest -q

# Public zero-PII static portal + <eos-progress-map> embed bundle
python3 eos/epic.py site export-public --out ./public-site --with-embed --json
```

- **Full guides:** [Multi-User Metaswarm Admin](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md), [Cloud Workers & Sandbox](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md), and [Community Swarm Portal](COMMUNITY_SWARM_PORTAL_HANDBOOK.md).

### 4. Lean 4 Proof Swarm (`--with-module lean`)

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --upgrade --with-module lean
python3 eos/epic.py verify-repo --strict
python3 eos/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem
python3 eos/epic.py ready --epic specs/EPIC_001_LEN
python3 eos/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem
python3 eos/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --lake --strict
python3 eos/epic.py checkpoint --epic specs/EPIC_001_LEN
```

- **Full guide:** [Large-Scale Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md).

### 5. Generalized AutoResearch / Eval Ratchet (`--with-module experiments`)

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 eos/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var target=train.py --var eval_cmd="python3 eval.py"
python3 eos/epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --strategy beam --beam-width 3 --restore-discard
python3 eos/epic.py exp leaderboard --epic specs/EPIC_001_EXP --json
```

- **Full guide:** [Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md).

### 6. Metaswarm Master Orchestrator / Chief of Staff

```sh
# Install Global Trusted CLI & generate Chief of Staff MCP config (readonly | cos | full)
python3 /path/to/eos/scripts/install_global.py
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client claude

# Inspect monotonic Master -> Parent -> Project policy & run outer-loop watchdog / QA
python3 eos/epic.py orchestrator policy --json
python3 eos/epic.py orchestrator tick --json
python3 eos/epic.py orchestrator adjudicate --json
python3 eos/epic.py orchestrator skeptic --json
```

- **Full guides:** [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) and [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

### 7. Demo + Collision Lab (5-Minute Verification)

```sh
# Launch 16-epic, 152-card, 4-stream Demo Dashboard (127.0.0.1:8766)
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Spin up disposable Collision Lab & run real multi-process claim races + 50-epic scale bench
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 /tmp/eos-collision-lab/scripts/stress_race.py
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

- **Full guide:** [Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md).

[↑ Back to Table of Contents](#table-of-contents)

---

## All 20 Handbooks by Domain

**Metaswarms, Multi-User Admin & Chief of Staff**

1. [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md) — Running multiple chats and AI coding tools (Antigravity, Claude Code, Codex, Cursor) concurrently on one device with zero invites and zero collisions.
2. [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) — Syncing your own second device via hidden Git sibling refs, administering teams (`team invite` / `join` / `kick`), moderation, Pause/Resume, and 4-signal `reclaim`.
3. [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) — Connecting OpenClaw, Claude Desktop/Cowork, Antigravity, VS Code/Copilot, Cursor, Codex, or custom MCP agents to one or many EOS repos (`--profile readonly|cos|full`).
4. [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) — Running Cursor Cloud, Codex Cloud, GitHub Codespaces, and elastic Docker/GPU worker nodes with hardened OCI sandboxes, CFS throttling, and SETI@home quotas.
5. [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) — Tool-agnostic outer-loop control plane, monotonic Master->Parent->Project policy ceilings, recursive agent-leader escalation trees terminating at Root Human, deterministic worktree conflict adjudication, and skeptical QA (`epic.py orchestrator`).
6. [Community Swarm Portal Handbook](COMMUNITY_SWARM_PORTAL_HANDBOOK.md) — Contributor application intake with SSH proof-of-possession, Leader accept/decline & member `team leave`, allowlist-only zero-PII public progress JSON, and zero-CDN embeddable widgets (`eos-widget.js` + `embed.html`).

**Engineering Discipline, Formal Verification & Operations**

7. [EOS Best Practices Handbook](EOS_BEST_PRACTICES_HANDBOOK.md) — Scoping epics and specs, running Adversarial Crucible rounds (with copy-paste card templates), cross-model audits, human-in-the-loop review gates, and clean phase handoffs.
8. [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md) — Plain-English guide to EOS's 4-layer Verification Pyramid (AST CI ratchets, stateful chaos fuzzing, zero-`sorry` Lean 4 decision matrices, and surgical TLA+ / TLC concurrency models) plus when and how to run a formal verification round in every epic.
9. [Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md) — Fast symptom-to-fix playbook for sleeping laptops/crashed agents (`reclaim`), `QueuePrecedenceError`, `TamperedRepoError`, `SandboxRequiredError`, `QuotaExceededError`, emergency Pause/Resume, and stale evidence.
10. [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md) — Onboarding an active codebase with PRDs, RFCs, ADRs, and `ROADMAP.md` into EOS without renaming files, plus public-repo `.gitignore` hygiene and safe `--upgrade` maintenance.
11. [Rules Deep Dive & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md) — The 4-Layer Precedence System, defending multi-user Metaswarms against conflicting personal rules, coexisting with external agentic memory, and running the heuristic linter (`epic.py check-rules`).
12. [Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md) — Guided 5-minute walkthrough for launching and touring the bundled 16-epic Demo Project (`examples/showcase-demo`), testing read-only MCP safely, and running the 4-process / 6-coordinator Collision Lab and 50-epic scale benchmark (`examples/collision-lab`).
13. [Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) — Pure-YAML card templates (`epic.py new --template`), 5 atomic nested-loop blueprints (`epic.py blueprint apply`), and optional zero-CDN UI Highlight Decks (`epic.py showcase build`).
14. [Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) — Authoring, typing (`CARD_SCHEMA`), staging (`EXTRA_STAGES`), projecting (`snapshot["modules"][name]`), and zero-trust SHA-256 packaging of optional EOS modules.
15. [Releases & Postmortems Handbook](RELEASES_AND_POSTMORTEMS_HANDBOOK.md) — Using `--with-module releases` (`REL-*` & `INC-*` cards, `epic.py rel draft|gate-check|postmortem`, auto-changelogs, P0/P1 & rollback gates).

**Research, Lean 4, AutoResearch, CRM & Non-Code Knowledge Management**

16. [Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md) — Using the optional `--with-module theory` module (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`), tracking `undermined`/`stale_premise` signals, and binding proofs and simulations to SHA-256 evidence hashes.
17. [Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) — Using `--with-module experiments` for Karpathy-style mechanical-oracle AutoResearch ratchets (ML, Lean `sorry` burn-down, extremal math, symbolic physics) with `greedy` and top-$k$ `beam` frontiers and append-only `ledger.jsonl`.
18. [Large-Scale Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md) — Using `--with-module lean` for 5–100+ agent Lean 4 formalization campaigns: frozen `*Defs.lean`/`*Stmt.lean` interfaces, disjoint leaf DAGs, anti-vacuity & `#print axioms` auditing, dead-branch pruning, and Lakefile RCE scanning.
19. [CRM, Outreach & Ops Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md) — Using custom streams, `"card it"` workflows, `--with-module ops` (`ops due|touch|pii-scan`, MCP `eos_ops_due`, hard PII-commit guard), private gitignored streams (`private: true`), and follow-up queues.
20. [Knowledge Base & Non-Code Collaboration Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) — Using EOS for repositories with zero code: Deferred Ideas promotion, reading lists, bookmarks, tool watchlists, notes, Knowledge Graph visualization, Rolling Phased Chat, and solo or group knowledge bases over Git.

---

## Quick Reference Map

| If you want to... | Start here |
| :--- | :--- |
| Run two `/swarm` chats or mix Antigravity + Claude Code on one laptop | [LOCAL_METASWARM_HANDBOOK.md](LOCAL_METASWARM_HANDBOOK.md) |
| Sync two of your own devices or onboard teammates securely | [MULTI_USER_METASWARM_ADMIN_HANDBOOK.md](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) |
| Connect an OpenClaw / Claude Desktop / Antigravity Chief of Staff agent | [CHIEF_OF_STAFF_MCP_HANDBOOK.md](CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| Run Crucibles, human review gates, and end-to-end delivery waves | [EOS_BEST_PRACTICES_HANDBOOK.md](EOS_BEST_PRACTICES_HANDBOOK.md) |
| Add TLA+, Lean 4, fuzzing, and AST ratchets to your epics | [FORMAL_VERIFICATION_HANDBOOK.md](FORMAL_VERIFICATION_HANDBOOK.md) |
| Fix a stalled card, collision error, or security verification failure | [INCIDENT_AND_RECOVERY_RUNBOOK.md](INCIDENT_AND_RECOVERY_RUNBOOK.md) |
| Migrate an existing codebase into EOS without breaking docs | [ADOPTING_EXISTING_REPO_HANDBOOK.md](ADOPTING_EXISTING_REPO_HANDBOOK.md) |
| Audit repo or personal rules for EOS conflicts (`epic.py check-rules`) | [RULES_AND_CONFLICT_LINTER_HANDBOOK.md](RULES_AND_CONFLICT_LINTER_HANDBOOK.md) |
| Tour the 16-epic Demo Project or stress-test the Collision Lab | [DEMO_AND_COLLISION_LAB_HANDBOOK.md](DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| Instantiate card templates, nested-loop blueprints, or UI Highlight Decks | [TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) |
| Build or package a custom optional EOS module (`modules/<name>/`) | [CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) |
| Run a Master Orchestrator watchdog, policy engine, or recursive swarm tree | [METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) |
| Accept community swarm applications or embed a public live progress map | [COMMUNITY_SWARM_PORTAL_HANDBOOK.md](COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| Run Karpathy-style AutoResearch mechanical-oracle optimization swarms | [EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) |
| Run a 5–100+ agent Lean 4 formalization swarm with soundness auditing | [LEAN_PROOF_SWARMS_HANDBOOK.md](LEAN_PROOF_SWARMS_HANDBOOK.md) |
| Manage releases, auto-changelogs, pre-release gates, and postmortems | [RELEASES_AND_POSTMORTEMS_HANDBOOK.md](RELEASES_AND_POSTMORTEMS_HANDBOOK.md) |
| Run Cloud Agents or elastic Docker/GPU worker nodes | [CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) |
| Run a math, physics, or theoretical research programme | [RESEARCH_AND_THEORY_HANDBOOK.md](RESEARCH_AND_THEORY_HANDBOOK.md) |
| Track CRM leads, outreach, partnerships, and follow-ups in Git | [CRM_OUTREACH_AND_OPS_HANDBOOK.md](CRM_OUTREACH_AND_OPS_HANDBOOK.md) |
| Maintain a Git-native knowledge base, notes, or Deferred Ideas library | [KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) |

---

*See also: [README.md](../../README.md) · [QUICKSTART.md](../../QUICKSTART.md) · [FAQ.md](../FAQ.md) · [VOCABULARY.md](../VOCABULARY.md) · [USER_GUIDE.md](../USER_GUIDE.md) · [ARCHITECTURE.md](../ARCHITECTURE.md) · [SECURITY.md](../../SECURITY.md)*
