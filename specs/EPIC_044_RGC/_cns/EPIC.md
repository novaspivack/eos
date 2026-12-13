---
id: EPIC_044_RGC
title: "Configurable Multi-Stream MCP/Email Routing, Shipped-Card GC (DOC-21) & Core Extension Hook Boundary"
status: complete
scope: "Ship three foundational SwarmCNS v2.1.0 Core capabilities: (1) Configurable multi-address & multi-stream MCP and Email intake routing (multiple specialized inboxes + direct non-code stream routing for support, inquiries, ideas, notes, custom streams + opt-in local AI/Reflex routing agent with confidence threshold and quarantine fallback + Cloudflare Worker generator + 14-locale Dashboard Settings UI + Lean 4 safety matrix); (2) Mechanical Shipped-Card Closeout & Garbage Collection (DOC-21 doctor check, cns gc --shipped --dry-run/--apply, Release Playbook & CNS_AGENT_RULES zero-unclosed-shipped-cards gate); (3) Clean Core Extension Hook Boundary (cns_extensions entry points / hook SPI) so private commercial layers plug cleanly into CLI, MCP, Dashboard, and intake pipelines via pip install swarmcns with zero forking."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_cns/STATE.md"]
open_items: ["execution state: see _cns/STATE.md and the cards in _cns/work/ (open work is not restated here)"]
created: "2026-12-13"
---

# Configurable Multi-Stream MCP/Email Routing, Shipped-Card GC (DOC-21) & Core Extension Hook Boundary — Charter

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
