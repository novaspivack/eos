---
id: EPIC_033_GOV
title: "EOS v1.9.4 — Stream Settings, Custom Card-ID Prefixes, Skeptic Governance, Fast-Delete, Budget Reclaim & No Auto-Push"
status: active
scope: "Implement PRIV-06-safe custom stream card-ID prefixes and full 12-surface bare-regex sweep, future-proof extensible Per-Stream Settings (eos_repo_config.yaml + .eos-local/eos_local_streams.yaml + 14-language Dashboard Settings -> Streams UI), stream-scoped Skeptic QA governance with default delivery_epics Master Policy scope and non-overridable code-touching guard, 3-tier explicit --override-skeptic (Human / opt-in Mandated Orchestrator / Worker+MCP fail-closed) with honest non-forged provenance, human 1-click reversible Trash + 10s Undo and P0 agent-trash/L0 stream-shadowing/PR-proof hardening, Per-Card Budget Breach -> Raise -> Reclaim lifecycle (IDE-33), No Auto-Push Policy Standard (IDE-34: push_on_release, RL-10, AutoPrGateMatrix.lean, eos guard), Lean 4 v4.14.0 proofs, Discussion #5 body refresh, full docs/handbooks/14-file docs/i18n sync, and Release Playbook Gates 0-6 for EOS v1.9.4."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-10"
---

# EOS `v1.9.4` — Stream Settings, Skeptic Governance & Patch Ergonomics — Charter

## Goal and north star

Ship **EOS `v1.9.4`** — a focused governance, security, and ergonomics patch built from the 3-lens Adversarial Crucible (Architecture, Red-Team Security, UX/Product) — so humans can configure every stream cleanly (`Settings → Streams`), create and close cards with custom stream prefixes without crashes or `PRIV-06` leaks, close low-stakes non-code cards or trash accidental cards without heavyweight ceremony while keeping code-delivery Skeptic QA, Master Policy locks, and SHA-verified PR Proof Packets strictly tamper-proof, close the post-budget-breach reclaim gap (`IDE-33`), and enforce the 3-tier No Auto-Push standard (`IDE-34`).

## Scope and non-goals

- **In scope:**
  - `PRIV-06`-safe custom stream card-ID prefix auto-registration (`^[A-Z][A-Z0-9]{1,7}$`, reserved blocklist, `EPIC.md` front-matter support, public vs private prefix partitioning) + full 12-surface bare-regex sweep across `epic.py`, `eos_mcp.py`, `eos_replay.py`, `eos_control.py`, `streams.py`, and config stat-sig caches.
  - Extensible Per-Stream Settings (`stream_settings` in `eos_repo_config.yaml` for tracked streams and `.eos-local/eos_local_streams.yaml` for private streams) + 14-language RTL Dashboard `Settings → Streams` UI + segmented Settings shell + swapped private-stream i18n copy fix.
  - Stream-scoped Skeptic governance (`master_policy.yaml` `skeptic.scope: delivery_epics` default; standing non-code streams default to `skip_non_code`; non-overridable `code_touching` guard; `**/eos_local_streams.yaml` L0 protection & anti-shadowing; privacy pin coverage with auto-refresh).
  - 3-tier explicit `--override-skeptic` + `--override-reason` (Human allowed by default with mandatory reason & immutable audit trail unless `lock_even_for_human: true`; Mandated Orchestrator opt-in with 4 mechanical proofs; Worker/MCP unconditionally denied & added to `HUMAN_ONLY_ESCAPE_TOOLS`; pre-mutation authorization; honest flat `skeptic_override_*` provenance without forging `skeptic_by`).
  - Human Fast-Delete (`🗑` Trash + 10s Undo toast + Dashboard `✅ Mark Done` & inline Override panel), `P0` agent-trash restriction + MCP actor scrubbing + `allow_broken_refs` removal, `done → dropped` proof cleanup, and `eos_proof.py` dropped-card & multi-card trashed-card hardening.
  - `IDE-33`: Per-Card Budget Breach → Raise → Reclaim lifecycle (auto-resolve `[Budget Escalation]` on clean reclaim, optional orchestrator unclaimed watchdog, FinOps handbook updates).
  - `IDE-34`: No Auto-Push Policy Standard (`no_push` / `push_on_release` / narrowed `push_on_complete`, `AutoPrGateMatrix.lean`, `RL-10` contradiction linter, advisory `eos guard`, rules/docs sync).
  - Lean 4 proofs (`SkepticDoneGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `AutoPrGateMatrix.lean`) verified directly on `leanprover/lean4:v4.14.0` (`0 sorry`, `0 axiom`), seeded chaos fuzzing, AST CI ratchets, Discussion `#5` marker-bounded body auto-refresh, 14-file `docs/i18n/` sync, and `docs/RELEASE_PLAYBOOK.md` Gates 0–6.
  - *Note:* Project Owner may add further scoped cards to `EPIC_033_GOV` before implementation begins.
- **Not in scope:** `v1.10.0` heavy architectural/editorial wave (`IDE-22`, `IDE-23`, `IDE-28`, `IDE-29-B`, `IDE-30-B`, `IDE-31`, `IDE-32`).

## Standing rules

Follow `AGENTS.md` (All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, `push_policy: no_push`), `docs/RELEASE_PLAYBOOK.md` (Gates 0–6), `framework/EOS_AGENT_RULES.md`, and `033_000_GOV_MASTER_ORCHESTRATION.md`. Keep all public epic files strictly free of private paths or private card IDs (`PRIV-06`). Verify all Lean 4 proofs on `leanprover/lean4:v4.14.0`. Enforce Post-Verification Drift Invalidation on final `HEAD`.

## Specs

- `033_000_GOV_MASTER_ORCHESTRATION.md` — Consolidated 3-lens Adversarial Crucible Blueprint, Round-2 resolutions, canonical contracts, and 4-stage wave plan.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages/gates in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and generated index/DAG in `generated/`.
