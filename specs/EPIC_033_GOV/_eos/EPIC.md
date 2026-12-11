---
id: EPIC_033_GOV
title: "EOS v1.10.0 — Stream Settings, Skeptic Governance, Model Router, External Skills, Remote CAS, Plan/QA Gates & Optional SDLC Personas"
status: complete
scope: "Ship EOS v1.9.4 consolidating four Crucible-hardened pillars: (1) PRIV-06-safe custom card-ID prefixes, 12-surface bare-regex sweep, extensible Per-Stream Settings + 14-language Settings -> Streams UI, stream-scoped Skeptic governance (delivery_epics default), 3-tier pre-mutation --override-skeptic with non-forged provenance, human 1-click reversible Trash + 10s Undo, and P0 agent-trash / L0 local-streams / eos_proof.py hardening (IDE-35); (2) Per-Card Budget Breach -> Raise -> Reclaim (IDE-33) & No Auto-Push Policy Standard (IDE-34: push_on_release, RL-10, AutoPrGateMatrix.lean, eos guard); (3) Unified Optional Per-Task Model Router (framework/eos_llm_router.py) with OpenRouter + 11 providers, ordered fallback chains, anti-escalation & FinOps hard caps, SSRF/secret fixes, IDE-31 Autopilot Token-Burn Advisory, and Lean 4 #59 ModelRoutingBudgetGateMatrix.lean (IDE-29-B + IDE-31); (4) Approved External Skill Catalog Discovery & Human-Gated SHA-256 Admission (allow_mandated_agent_constrained: false default), Agent Skills spec frontmatter interop, companion-file trap scan, OSI license gate, and Lean 4 #60 ExternalSkillAdmissionGateMatrix.lean (IDE-23); plus high-leverage ecosystem integrations (Wave-2 transcript retry-loop parser parity + EPIC_026_AUT closeout, evaluator-optimizer blueprint, $0 contextual recall chunk headers, pure-stdlib rubric grader, zero-trust .claude/agents persona importer, MCP 2025-06-18 ToolAnnotations/structuredContent & multi-MCP guardrail), swapped private-stream copy fix, Discussion #5 body refresh, 14-language Dashboard UI & docs/i18n sync, and Release Playbook Gates 0-6."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-10"
---

# EOS `v1.10.0` — Stream Settings, Skeptic Governance, Model Router, External Skills, Remote CAS, Plan/QA Gates & Optional SDLC Personas — Charter

## Goal and north star

Ship **EOS `v1.10.0`** (promoted from `v1.9.4` per `D-20261211-04`; prior planned Heavy-Duty Crucible wave shifted to `v1.10.1`) — a major governance, routing, supply-chain security, formal-verification, and optional SDLC specialist-role release expanding Lean 4 machine-checked proofs to **`63` modules** (`leanprover/lean4:v4.14.0`, `0 sorry`, `0 axiom`) and TLA+ concurrency models to **`10` models (`20` configs)**.

## Scope and non-goals

- **In scope:**
  - **Pillar 1 (Stream Settings, Custom Prefixes, Skeptic Governance & Fast-Delete — `IDE-35`):** `PRIV-06`-safe custom card-ID prefixes + 12-surface bare-regex sweep; extensible `stream_settings` (`eos_repo_config.yaml` / `.eos-local/eos_local_streams.yaml`, L0 lockdown & anti-shadowing); stream-scoped Skeptic (`master_policy.yaml` `skeptic.scope: delivery_epics` default + non-overridable `code_touching` guard); 3-tier pre-mutation `--override-skeptic` (Human default-allowed with mandatory reason & non-forged `skeptic_override_*` provenance unless `lock_even_for_human: true`; Mandated Orchestrator opt-in with 4 proofs; Worker/MCP denied); 1-click reversible Trash + 10s Undo + Dashboard `✅ Mark Done` / Override panel; `P0` agent-trash & `eos_proof.py` hardening; swapped private-stream i18n copy fix.
  - **Pillar 2 (FinOps Reclaim & Git Push Discipline — `IDE-33` + `IDE-34`):** Auto-resolve `[Budget Escalation]` on clean reclaim + optional unclaimed-card watchdog + FinOps handbook; 3-tier `push_policy` (`no_push` / `push_on_release` / narrowed `push_on_complete`), `AutoPrGateMatrix.lean`, `RL-10` contradiction linter, advisory `eos guard`.
  - **Pillar 3 (Unified Optional Per-Task Model Router & Autopilot Advisory — `IDE-29-B` + `IDE-31`):** Pure-stdlib `framework/eos_llm_router.py` (`$0` local default, decoupled from `IDE-28` Companion Node) unifying OpenRouter + 11 providers, named profiles, per-task routing, ordered fallback chains with anti-escalation & circuit breaker, `MAX_TOKENS` fail-loud, SSRF/redirect hardening + `x-goog-api-key` strip + `gsk_`/`xai-` secret patterns, hard USD caps downgrading to `$0`, OpenRouter-aware cross-model verifier family enforcement, `IDE-31` `eos init`/Autopilot/Policy Studio advisory touchpoints, 14-language `Settings → Models & AI` UI, `MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md`, and Lean 4 `#59` `ModelRoutingBudgetGateMatrix.lean` (256 states).
  - **Pillar 4 (Approved External Skill Catalog & Agent Skills Spec Interop — `IDE-23`):** Zero-network core + SSRF-guarded `eos_remote_transport.py` pinned 40-char SHA GitHub/Git catalog pipeline (`skills.trusted_catalogs` OFF by default, `allow_mandated_agent_constrained: false` default — Human Owner approves unless explicitly opted in), mandatory per-skill OSI license gate (hard-banning proprietary/source-available skills), hardened trap scanner (Unicode variation selectors, Constitution Articles III–V, companion `scripts/`/`references/` scan, `allowed-tools` cross-check), `license: AGPL-3.0` on EOS's 15 bundled skills, `origin`-aware `verify_admitted_skills()`, 14-language Dashboard `Audit → Governance` External Skill Proposals UI, and Lean 4 `#60` `ExternalSkillAdmissionGateMatrix.lean` (192 states).
  - **Pillar 5 (High-Leverage Ecosystem Interop & Backlog Cleanup):** Wave-2 Transcript Retry-Loop Parser Parity (`opencode`, `openhands`, `cline`, `roo`, `goose` from `EPIC_025_ECO/S2-01`) + stale `EPIC_026_AUT` closeout; pure-YAML `evaluator-optimizer.yaml` blueprint + `$0` deterministic Contextual Recall chunk headers (`eos_recall.py`) + pure-stdlib Declarative Rubric Grader; zero-trust `.claude/agents/*.md` persona importer wired to live `eos_llm_router` profiles; MCP `2025-06-18` complete `ToolAnnotations` (`openWorldHint: false` on offline tools) + `structuredContent` + multi-MCP `filesystem`/`git` guardrail audit; Discussion `#5` marker-bounded body refresh; full 14-file `docs/i18n/` sync & Release Playbook Gates 0–6.
  - *Note:* Execution remains held until Project Owner finishes adding any further items and gives launch approval.
- **Not in scope:** `v1.10.1` Heavy-Duty Crucible wave (`IDE-28` Always-On Companion Node, `IDE-22` macOS Apple Foundation Models Swift bridge, `IDE-30-B` Full Quantitative Context-Window Audit, `IDE-32` CMO Phase 3, commercial `IDE-08`).

## Standing rules

Follow `AGENTS.md` (All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, `push_policy: no_push`), `docs/RELEASE_PLAYBOOK.md` (Gates 0–6), `framework/EOS_AGENT_RULES.md` (keeping additions razor-compact under the `75,000 B` CI ceiling), and `033_000_GOV_MASTER_ORCHESTRATION.md`. Keep all public epic files strictly free of private paths or private card IDs (`PRIV-06`). Verify all 60 Lean 4 modules directly on `leanprover/lean4:v4.14.0`. Enforce Post-Verification Drift Invalidation on final `HEAD`.

## Specs

- `033_000_GOV_MASTER_ORCHESTRATION.md` — Consolidated 4-Crucible Blueprint, Round-2 resolutions, canonical contracts, and 4-stage wave plan.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages/gates in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and generated index/DAG in `generated/`.
