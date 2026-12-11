---
id: EPIC_032_PRV
title: "EOS v1.9.3 — Posture-Aware Defensive Privacy, 5-Plane Publication Audit, Fast-Path Carding & Context-Budget Ratchet"
status: complete
scope: "Implement 4 Repo Postures x 4 Storage Tiers x 4 Policy Layers with out-of-band human pins and TOCTOU exceptions, Confidential-Split (PRIV-06), all 8 discovered v1.9.2 privacy-seam fixes, 1-command fast-path card creation with stdlib YAML fallback, 5-plane offline eos audit-public, Lean 4 VisibilityExceptionGateMatrix (384 states) + updated PublicExportFilterMatrix, seeded chaos fuzzing, lightweight always-on context-budget CI ratchet, 14-language Dashboard Settings UI, full docs/handbooks/14-file docs/i18n sync, and Release Playbook Gates 0-6 for EOS v1.9.3."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-10"
---

# EOS `v1.9.3` — Posture-Aware Defensive Privacy, Publication Audit & Fast-Path Carding — Charter

## Goal and north star

Ship **EOS `v1.9.3`** so EOS cleanly and safely serves every repository archetype — public OSS with `.gitignored` private back-offices, private incubation repos that may publish later, private team/company CRM & Knowledge Factory repos, and local-only workspaces — with zero false-positive workflow breakage, zero secret/private-reference leaks (`PRIV-06`), offline 5-plane pre-publication auditing (`eos audit-public`), machine-checked Lean 4 privacy invariants (`0 sorry`, `0 axiom`), `< 3s` zero-friction card creation, and an always-on context-budget CI ratchet.

## Scope and non-goals

- **In scope:** 4 repo visibility postures (`public`, `private_may_publish`, `private_team`, `local_only`), 4 storage tiers, stream-owned `visibility:`, 4-layer policy precedence + out-of-band `~/.eos/repo_privacy_ledger.json` & `~/.eos/privacy_exceptions.json`, Confidential-Split (`PRIV-06`), all 8 discovered `v1.9.2` privacy-seam fixes, 1-command fast-path `eos new --private --auto-id --batch-json` + stdlib YAML fallback + lean `eos-card` skill, offline 5-plane `eos audit-public`, Lean 4 `VisibilityExceptionGateMatrix.lean` (384 states) + updated `PublicExportFilterMatrix.lean`, seeded chaos fuzzing, lightweight always-on context-budget CI ratchet, 14-language Dashboard UI & RTL, full docs/handbooks/i18n sync, and `docs/RELEASE_PLAYBOOK.md` Gates 0–6.
- **Not in scope:** Automatic destructive Git history rewriting (`git-filter-repo` is strictly human-executed dry-run guidance only) or deep multi-layer context-window refactoring beyond the lightweight always-on context-budget CI ratchet.

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`), `docs/RELEASE_PLAYBOOK.md` (Gates 0–6), `framework/EOS_AGENT_RULES.md`, and `032_000_PRV_MASTER_ORCHESTRATION.md`. Keep all public epic files strictly free of private paths or private card IDs (`PRIV-06`). Enforce Post-Verification Drift Invalidation on final `HEAD`.

## Specs

- `032_000_PRV_MASTER_ORCHESTRATION.md` — Master orchestration, 4×4×4 architecture, canonical shared API contracts, and 4-stage wave plan.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages/gates in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and generated index/DAG in `generated/`.
