---
id: EPIC_028_V17
title: "EOS v1.7.0 — Autopilot Safety Kernel, Zero-Token Reflex Tree, Admitted Skills, Native ACP Adapter, modules/autopilot & <=5s Kill-Switch"
status: complete
scope: "Deliver EOS v1.7.0 (100% Free / AGPL-3.0, zero LLM SDKs, zero network runtime deps in core): Layer-1 Autopilot Safety Kernel & budget pacing (framework/eos_autopilot_kernel.py), Zero-Token Local Reactive Reflex Tree (framework/eos_reflex.py), Admitted Skill & Rule Library (framework/eos_skills.py), Native EOS ACP Adapter (framework/eos_acp.py), opt-in modules/autopilot/ local dispatcher & <=5s Global Kill-Switch + Agent Registry, MCP/DOC-17/Sim-Lab Autopilot cycle, 14-language RTL Dashboard UI (incl. modules.autopilot), 5 new Lean 4 decide modules (31->36), EOSAutopilotKillSwitch.tla (6 TLA+ models / 12 configs), and canonical + 14-file docs/i18n/ release sync."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-09"
---

# EOS `v1.7.0` — Charter

## Goal and north star

Build EOS's formally verified **Autopilot Safety Kernel**, **Zero-Token Reactive Reflex Tree**, **Admitted Skill & Rule Library**, **Native EOS ACP Adapter**, and opt-in **`modules/autopilot/`** local dispatcher with `<= 5s` Global Kill-Switch while keeping core 100% pure-stdlib + PyYAML and preserving strict Layer-1 policy monotonicity (`master_policy.yaml` immutable to Autopilot, reflexes, plugins, and learned skills).

## Scope and non-goals

- **In scope:** `S1-01`..`S3-03` (`12` strictly disjoint cards across 3 waves) as defined in `028_000_V17_MASTER_ORCHESTRATION.md`.
- **Not in scope:** Third-party LLM SDKs or network runtime dependencies in `pyproject.toml`, arbitrary dynamic `importlib` plugin execution, autonomous `git push` or human-only escape flags, or hosted multi-VM cloud control plane/SSO/OEM features.

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, `docs/RELEASE_PLAYBOOK.md` Gates 0–6), `028_000_V17_MASTER_ORCHESTRATION.md`, and `_eos/DECISIONS.md`. Keep `git ls-files internal/` strictly empty.

## Specs

- `028_000_V17_MASTER_ORCHESTRATION.md` — Master orchestration, wave DAG, disjoint ownership map, and standing invariants.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
