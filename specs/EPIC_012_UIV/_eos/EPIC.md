---
id: EPIC_012_UIV
title: "Dashboard IA Overhaul, Live Subway/Grid/Gantt Map, Multi-Repo Portfolio & Visual QA"
status: active
scope: "Declutter tabs (6 core + dynamic Modules dropdown), add Overview 3-mode Live Visual Progress Map (Subway/Grid/Gantt), Multi-Repo Portfolio Switcher (--repos + per-repo CSRF), Sentinels/Rule Health/Applications/Template Picker/Cost Telemetry, and 2x Chrome visual QA."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-06"
---

# Dashboard IA Overhaul, Live Subway/Grid/Gantt Map, Multi-Repo Portfolio & Visual QA — Charter

<!-- Light EOS epic: EPIC.md, DECISIONS.md, STATE.md and work/ only. Add PLAN.md, LOG/ and generated/ (copy from framework/eos_templates/) when the epic grows gates or fixed times. The front matter above is the EOS front-matter contract: `epic.py validate` checks it; keep `tracked_by` pointing at `_eos/STATE.md` while the epic has open work. -->

## Goal and north star

<What this epic delivers and why, in a few lines.>

## Scope and non-goals

- In scope: <...>
- Not in scope: <...>
- Interface with other epics: <which epic owns what, how the two meet (a contract card, a shared table), or "none". Cards that move to or from another epic keep `moved_to` and are named in Key facts.>

## Standing rules

- Consumer runtime under `framework/` and `modules/` MUST stay strictly zero-dependency (Python 3.10+ stdlib + `PyYAML` only).
- Core `framework/` MUST never directly import any optional module under `modules/`, and modules MUST never import sibling modules.
- Preserve backwards compatibility for `solo` mode, `team.leader`, `examples/EPIC_001_DEM`, and all existing tests.
- Every UI change MUST be visually verified in headless Chrome (`1440x900 @2x`, Light & Dark modes) with zero external CDN URLs and zero console errors.
- Record actual verification results and untested limits in `docs/VERIFICATION.md`; never claim unverified capabilities.


## Specs

<!-- Specs of this epic, by id with suffix (SPEC_NNN_XXX). Cards cite them with `spec:`; mark each work section in a spec with an eos:work comment on or just under its heading (or list it in the spec's front matter `work_sections`) so `validate` can check every one has a card. -->

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, live state in `STATE.md`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). Stages, gates and fixed times go in `PLAN.md` (copy it from `framework/eos_templates/` when needed) and history in `LOG/`. Usage of the tool and the card schema: `framework/eos_templates/README.md`.
