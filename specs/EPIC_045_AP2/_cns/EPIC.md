---
id: EPIC_045_AP2
title: "Autopilot v2.2 Hardening, Status Reporting, Remote CAS Leases & /cns-autopilot"
status: complete
scope: "Deliver the surgical bug fixes and follow-on Autopilot/Orchestration capabilities triaged from EPIC_038_APL empirical trials and 4-plane audits: cross-epic worktree/ledger isolation, runner edit flags, breaker/kill-switch hardening, periodic Status Record & cns_autopilot_report MCP, Remote Git CAS Lease integration, supervised /swarm bridge, and /cns-autopilot skill."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_cns/STATE.md"]
open_items: ["execution state: see _cns/STATE.md and the cards in _cns/work/ (open work is not restated here)"]
created: "2026-12-13"
---

# Autopilot v2.2 Hardening, Status Reporting, Remote CAS Leases & /cns-autopilot — Charter

<!-- Front matter above is the SwarmCNS front-matter contract: `epic.py validate` checks it. status: active | complete | superseded | investigation-record. Keep `tracked_by` pointing at `_cns/STATE.md` (or card ids) while the epic has open work, so the work-tracking map never reports it as a dropped ball. Execution progress lives in the cards, not in `open_items`. -->

## Goal and north star

Harden SwarmCNS Autopilot and multi-agent orchestration from verified deterministic test-lab readiness (`EPIC_038_APL`) to production-ready multi-epic, multi-user, and cross-IDE execution: eliminate cross-epic collisions and silent breaker gaps via immediate surgical patches (`v2.0.x` / `v2.1.x`), and deliver periodic `$0` Status Reporting, 4-Tier Escalation & Stop-and-Ask UX, Remote Git CAS Lease orchestration, formally verified `/swarm` wave supervision, and the `/cns-autopilot` 18th skill (`v2.2.0+`).

## Scope and non-goals

- In scope:
  - **Stage S1 (`BUG-001`..`BUG-006`, `v2.0.x`/`v2.1.x` Surgical Patches):** Cross-epic worktree directory & `card_uid` ledger scoping; silent `claim_card` exception reporting + `dispatch_multi_wave` single-card failure isolation + `REWOUND_TODO`/`HELD` cycle history fix; `cns_yaml_fallback` multi-line single-quoted strings; built-in runner edit flags + safe PATH + `allow_env` diagnostics; `technical_writer` evidence scope + `L1` vs `L3` autonomous persona envelope fix; `kill-switch clear` board-pause visibility + topbar pill visibility + doc count/brand cleanup.
  - **Stage S2 (`S2-01`..`S2-05`, `v2.2.0+` Feature Wave):** Periodic Status Reports + `AUTOPILOT_STATUS.md` + `cns_autopilot_report` MCP; 4-Tier Escalation Matrix + idle-stdout stall detector + persistent poison-card quarantine + consecutive failure fuse + session cost caps; Remote Git CAS Lease + `.cns-board/` wave sync + Option-1 epic-scoped multi-Autopilot + loopback LLM proxy; Lean 4 (`ControlLoopAuthorityGateMatrix.lean`) + TLA+ (`CnsSwarmAutopilotBridge.tla`) `/swarm` supervisor bridge; `/cns-autopilot` 18th skill + Autonomy Ladder + 14-locale Dashboard Status/Orchestration UI.
  - **Stage S3 (`S3-01`):** Full verification, Lean 4 / TLC formal gates, 14-locale i18n & browser QA, Cold-Eye/Align audits, and `v2.2.0` release readiness.
- Not in scope: Breaking changes to Zero-Tax solo `cns new`/`claim`/`release` defaults when Autopilot is disabled, or weakening `FORBIDDEN_CREDENTIAL_ENVS` child-process secret scrubbing.
- Interface with other epics: Originated from `EPIC_038_APL` empirical trials and 4-plane audits (`specs/EPIC_038_APL/evidence/AUTOPILOT_READINESS_VERDICT.md`).

## Standing rules

- Follow `AGENTS.md`: `SwarmCNS` / `CNS` / `cns_*` / `_cns/` branding only; zero local machine paths; zero hardcoded user-facing English in Dashboard UI (all 14 locales); keep `CNS_ASSISTANT_KNOWLEDGE.md` and `cns_control.py` synchronized with every CLI/MCP/skill/UI change; never weaken `FORBIDDEN_CREDENTIAL_ENVS` or `PRIV-06` boundaries.

## Specs

<!-- Specs of this epic, by id with suffix (SPEC_NNN_XXX). Cards cite them with `spec:`; mark each work section in a spec with an eos:work comment on or just under its heading (or list it in the spec's front matter `work_sections`) so `validate` can check every one has a card. -->

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, the index and dependency graph in `generated/`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). See `README.md` in this folder.
