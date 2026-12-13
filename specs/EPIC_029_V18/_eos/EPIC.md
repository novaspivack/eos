---
id: EPIC_029_V18
title: "EOS v1.8.0 — Quarantined Triage Inbox, Dual Email Bridge, Push+Watch Notify, DOC-18 Stale Locks, Release Playbook & Formal QA, Full-Lifecycle Packs, /eos-design, Google Workspace Gemini & Factory-as-Code"
status: complete
scope: "Deliver EOS v1.8.0 (100% Free / AGPL-3.0, pure stdlib + PyYAML, zero new KNOWN_MODULES): First-class #1 Inbox triage stream + blind write-only inbox_only MCP profile (eos_intake_add) + Push-on-Intake fenced .eos-board/ notice + zero-token 60s --watch-inbox fallback + Dual Email-to-Inbox Bridge (Gmail + Cloudflare Email Worker), DOC-18 stale Git lockfile & workspace friction self-healing, customizable Consumer Release Playbook + HEAD-pinned Formal QA, /eos-design 13th slash command + 10 new YAML templates (10->20) + 8 loop blueprints (5->13) covering Hot-Path Speedup, Rigorous Design, Eval Regression Gate, Expand-Contract Migrations, SRE Ops/Postmortem, and Hygiene/Docs Sweep, Google Workspace Gemini recipe + standalone --client gemini-cli preset, zero-token ready --score, PR Proof 1-line Merge Confidence, opt-in eos_factory.yaml compiler, 5 new Lean 4 decide modules (36->41) + 20-state McpProfileMatrix, EOSStaleLockRace.tla (6->7), 4 new handbooks (33->37), and 14-language RTL Dashboard + 14-file docs/i18n/ sync."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-09"
---

# EOS `v1.8.0` — Charter

## Goal and north star

Complete EOS's 10-phase open-source software factory lifecycle — adding a quarantined `#1 Inbox` with Push-on-Intake `.eos-board/` notices, `$0` 60s fallback watch, and Dual Zero-Server Email Bridge; `DOC-18` stale Git lockfile self-healing; customizable consumer Release Playbook & `HEAD`-pinned Formal QA; `/eos-design` + 10 new card templates & 8 loop blueprints; Google Workspace Gemini / `gemini-cli` support; `$0` readiness scoring, PR Proof Merge Confidence, and declarative `eos_factory.yaml` — all 100% pure-stdlib + PyYAML and formally verified (`41` Lean 4 modules, `7` TLA+ models / `14` configs).

## Scope and non-goals

- **In scope:** `S1-01`..`S3-04` (`13` strictly disjoint cards across 3 waves) as defined in `029_000_V18_MASTER_ORCHESTRATION.md`.
- **Not in scope:** Multi-repo cross-link write-locking & inbound HTTP webhook / cron daemon (`CMP-01 #4`, cleanly deferred to `v1.9.0`), third-party runtime dependencies beyond PyYAML, LLM SDKs, hosted cloud/enterprise tiers, or new `KNOWN_MODULES`.
- **Interface with other epics:** Reconciles deferred `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-20-B.md` (shipped in `v1.7.0`) to `moved` during `S3-03`.

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, `docs/RELEASE_PLAYBOOK.md` Gates 0–6), `029_000_V18_MASTER_ORCHESTRATION.md`, and `_eos/DECISIONS.md`. Keep `git ls-files internal/` strictly empty. Any code, workflow, config, policy, or UI change after verification invalidates prior receipts and must be re-audited against final `HEAD`.

## Specs

- `029_000_V18_MASTER_ORCHESTRATION.md` — Master orchestration, wave DAG, disjoint ownership map, and standing invariants.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
