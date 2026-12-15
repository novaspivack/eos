---
id: EPIC_047_POL
title: "SwarmCNS v2.3.1 — Operational Clarity, Mechanical Follow-On Harvesting & Mobile Polish"
status: complete
scope: "Ship SwarmCNS v2.3.1 patch release: distinguish idle/planned epics and idle ambient peers from actively running swarms; add mechanical interactive-chat follow-on harvester (Stop hook + PreInvocation incremental transcript sweeper + cns release --followon); add mobile FAB bottom padding on #boardChainsFollowonsPanel; sync docs, 14 locales, manifests, and Gates 0-6 verification."
supersedes: []
superseded_by: []
corrects: []
tracked_by: []
open_items: []
created: "2026-12-15"
---

# SwarmCNS v2.3.1 — Operational Clarity, Mechanical Follow-On Harvesting & Mobile Polish — Charter

<!-- Front matter above is the SwarmCNS front-matter contract: `epic.py validate` checks it. status: active | complete | superseded | investigation-record. Keep `tracked_by` pointing at `_cns/STATE.md` (or card ids) while the epic has open work, so the work-tracking map never reports it as a dropped ball. Execution progress lives in the cards, not in `open_items`. -->

## Goal and north star

Eliminate false "running sibling swarm" warnings from idle planning chats or newly scaffolded epics, mechanically capture interactive-chat follow-ons with zero dropped balls, and ensure unobstructed mobile Dashboard FAB clearance in SwarmCNS `v2.3.1`.

## Scope and non-goals

- In scope: `S47-01` peer activity classification (`running | editing | idle`) and derived epic `execution_state` (`planned | idle | running | blocked | complete`); `S47-02` mechanical interactive-chat follow-on harvester (`cns_followon_harvest.py` `Stop` hook, `<50ms` `PreInvocation` transcript sweeper, `cns release --followon` & `cns_release` MCP `followons`); `S47-03` mobile `5.5rem` bottom padding on `#boardChainsFollowonsPanel`; `S47-04` `v2.3.1` version, 14-locale, docs, rules, and Gates 0–6 verification.
- Not in scope: External worker repositories outside this repository and breaking `EPIC.md` front-matter schema changes.
- Interface with other epics: Builds directly on `EPIC_046_CHN` (`v2.3.0`) follow-on ledger and ambient peer radar.

## Standing rules

- Follow `AGENTS.md`, `docs/RELEASE_PLAYBOOK.md` Gates 0–6, `PRIV-06` privacy isolation, 14-locale UI parity, and `CORE_PROFILE_TOOLS == 20`.

## Specs

<!-- Specs of this epic, by id with suffix (SPEC_NNN_XXX). Cards cite them with `spec:`; mark each work section in a spec with an eos:work comment on or just under its heading (or list it in the spec's front matter `work_sections`) so `validate` can check every one has a card. -->

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, the index and dependency graph in `generated/`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). See `README.md` in this folder.
