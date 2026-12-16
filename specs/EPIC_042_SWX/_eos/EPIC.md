---
id: EPIC_042_SWX
title: "Swarm Execution Ergonomics, Post-Merge Re-Verification, Scale & Provenance"
status: complete
scope: "Deliver community-requested workflow and scale improvements: eos today / find --since, rebase/merge-safe wake-on-release, reclaim snapshot provenance, post-merge re-verify & reads_paths + opt-in stale --rerun, opt-in CoW worktree seeding, shared hub-file merge hooks, recall source provenance, and cross-model checker discoverability."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-12"
---

# Swarm Execution Ergonomics, Post-Merge Re-Verification, Scale & Provenance — Charter

<!-- Light EOS epic: EPIC.md, DECISIONS.md, STATE.md and work/ only. Add PLAN.md, LOG/ and generated/ (copy from framework/eos_templates/) when the epic grows gates or fixed times. The front matter above is the EOS front-matter contract: `epic.py validate` checks it; keep `tracked_by` pointing at `_eos/STATE.md` while the epic has open work. -->

## Goal and north star

<What this epic delivers and why, in a few lines.>

## Scope and non-goals

- In scope: <...>
- Not in scope: <...>
- Interface with other epics: <which epic owns what, how the two meet (a contract card, a shared table), or "none". Cards that move to or from another epic keep `moved_to` and are named in Key facts.>

## Standing rules

<!-- Rules specific to THIS epic, quoted verbatim in every agent brief (`epic.py brief`). Point to a workspace rule by name instead of restating it. Delete this comment and write the rules; until then every brief warns that there are none. Repository-wide rules belong in AGENTS.md and the configurable safety footer `framework/footers/portable.md`. No authorization is inferred from a template. -->

## Specs

<!-- Specs of this epic, by id with suffix (SPEC_NNN_XXX). Cards cite them with `spec:`; mark each work section in a spec with an eos:work comment on or just under its heading (or list it in the spec's front matter `work_sections`) so `validate` can check every one has a card. -->

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, live state in `STATE.md`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). Stages, gates and fixed times go in `PLAN.md` (copy it from `framework/eos_templates/` when needed) and history in `LOG/`. Usage of the tool and the card schema: `framework/eos_templates/README.md`.
