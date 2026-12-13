---
id: EPIC_045_AP2
title: "Autopilot v2.2 Hardening, Status Reporting, Remote CAS Leases & /cns-autopilot"
status: active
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

<What this epic delivers and why, in a few lines. The measure that says it worked.>

## Scope and non-goals

- In scope: <...>
- Not in scope: <...>
- Interface with other epics: <which epic owns what, how the two meet (a contract card, a shared table), or "none". Cards that move to or from another epic keep `moved_to` and are named in Key facts.>

## Standing rules

<!-- Rules specific to THIS epic, quoted verbatim in every agent brief (`epic.py brief`). Point to a workspace rule by name instead of restating it. Delete this comment and write the rules; until then every brief warns that there are none. Repository-wide rules belong in AGENTS.md and the configurable safety footer `framework/footers/portable.md`. No authorization is inferred from a template. -->

## Specs

<!-- Specs of this epic, by id with suffix (SPEC_NNN_XXX). Cards cite them with `spec:`; mark each work section in a spec with an eos:work comment on or just under its heading (or list it in the spec's front matter `work_sections`) so `validate` can check every one has a card. -->

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, the index and dependency graph in `generated/`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). See `README.md` in this folder.
