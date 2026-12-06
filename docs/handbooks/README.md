# EOS Handbooks & Operational Runbooks

Step-by-step, copy-pasteable operational playbooks for running **EOS (Epic Operating System)** across single-device Metaswarms, multi-user teams, Chief of Staff MCP setups, formal verification, crash recovery, scientific research, CRM/outreach, and non-code Git-native knowledge bases.

## Table of Contents

**Metaswarms, Multi-User Admin & Chief of Staff**

1. [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md) — Running multiple chats and AI coding tools (Antigravity, Claude Code, Codex, Cursor) concurrently on one device with zero invites and zero collisions.
2. [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) — Syncing your own second device via hidden Git sibling refs, administering teams (`team invite` / `join` / `kick`), moderation, Pause/Resume, and 4-signal `reclaim`.
3. [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) — Connecting OpenClaw, Claude Desktop/Cowork, Antigravity, VS Code/Copilot, Cursor, Codex, or custom MCP agents to one or many EOS repos (`--profile readonly|cos|full`).
4. [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) — Running Cursor Cloud, Codex Cloud, GitHub Codespaces, and elastic Docker/GPU worker nodes with hardened OCI sandboxes, CFS throttling, and SETI@home quotas.

**Engineering Discipline, Formal Verification & Operations**

5. [EOS Best Practices Handbook](EOS_BEST_PRACTICES_HANDBOOK.md) — Scoping epics and specs, running Adversarial Crucible rounds (with copy-paste card templates), cross-model audits, human-in-the-loop review gates, and clean phase handoffs.
6. [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md) — Plain-English guide to EOS's 4-layer Verification Pyramid (AST CI ratchets, stateful chaos fuzzing, zero-`sorry` Lean 4 decision matrices, and surgical TLA+ / TLC concurrency models) plus when and how to run a formal verification round in every epic.
7. [Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md) — Fast symptom-to-fix playbook for sleeping laptops/crashed agents (`reclaim`), `QueuePrecedenceError`, `TamperedRepoError`, `SandboxRequiredError`, `QuotaExceededError`, emergency Pause/Resume, and stale evidence.
8. [Adopting an Existing Repo Handbook](ADOPTING_EXISTING_REPO_HANDBOOK.md) — Onboarding an active codebase with PRDs, RFCs, ADRs, and `ROADMAP.md` into EOS without renaming files, plus public-repo `.gitignore` hygiene and safe `--upgrade` maintenance.
9. [Rules Deep Dive & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md) — The 4-Layer Precedence System, defending multi-user Metaswarms against conflicting personal rules, coexisting with external agentic memory, and running the heuristic linter (`epic.py check-rules`).
10. [Demo Project & Collision Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md) — Guided 5-minute walkthrough for launching and touring the bundled 16-epic Demo Project (`examples/showcase-demo`), testing read-only MCP safely, and running the 4-process / 6-coordinator Collision Lab and 50-epic scale benchmark (`examples/collision-lab`).
11. [Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) — Pure-YAML card templates (`epic.py new --template`), 5 atomic nested-loop blueprints (`epic.py blueprint apply`), and optional zero-CDN UI Highlight Decks (`epic.py showcase build`).
12. [Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) — Authoring, typing (`CARD_SCHEMA`), staging (`EXTRA_STAGES`), projecting (`snapshot["modules"][name]`), and zero-trust SHA-256 packaging of optional EOS modules.

**Research, Theory, CRM & Non-Code Knowledge Management**

13. [Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md) — Using the optional `--with-module theory` module (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`), tracking `undermined`/`stale_premise` signals, and binding proofs and simulations to SHA-256 evidence hashes.
14. [CRM, Outreach & Ops Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md) — Using custom streams, `"card it"` workflows, private gitignored streams (`private: true`), follow-up queues, and Decision ledgers to run lightweight, zero-SaaS CRM, outreach, and operations in Git.
15. [Knowledge Base & Non-Code Collaboration Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) — Using EOS for repositories with zero code: Deferred Ideas promotion, reading lists, bookmarks, tool watchlists, notes, Knowledge Graph visualization, Rolling Phased Chat, and solo or group knowledge bases over Git.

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
| Run Cloud Agents or elastic Docker/GPU worker nodes | [CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) |
| Run a math, physics, or theoretical research programme | [RESEARCH_AND_THEORY_HANDBOOK.md](RESEARCH_AND_THEORY_HANDBOOK.md) |
| Track CRM leads, outreach, partnerships, and follow-ups in Git | [CRM_OUTREACH_AND_OPS_HANDBOOK.md](CRM_OUTREACH_AND_OPS_HANDBOOK.md) |
| Maintain a Git-native knowledge base, notes, or Deferred Ideas library | [KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) |

---

*See also: [README.md](../../README.md) · [QUICKSTART.md](../../QUICKSTART.md) · [FAQ.md](../FAQ.md) · [VOCABULARY.md](../VOCABULARY.md) · [USER_GUIDE.md](../USER_GUIDE.md) · [ARCHITECTURE.md](../ARCHITECTURE.md) · [SECURITY.md](../../SECURITY.md)*
