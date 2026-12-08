---
id: EPIC_019_TRK
title: "EOS v1.3.0 — Selective Tracker/CRM Bridge (Jira/Linear/Trello/Notion/Salesforce) & Conversation Forking Safety"
status: complete
scope: "Ship EOS v1.3.0 with the 7th official optional module modules/trackers/ (Selective Working-Set Bridge for Jira, Linear, Trello, Notion, Salesforce, and Generic JSON with hard ingestion caps, thin-card projection, prompt-injection fencing, and fail-closed PII guards), mechanical session_id fencing for Conversation Forking (Antigravity v2.39.0 /fork), Transcript Retry-Loop Stall Detection (reclaim.retry_loop_threshold), 6-Ecosystem Marketplace Plugin Wrappers + Antigravity PreInvocation Live Directive Push Hook + race-free board ack --up-to, dynamic all-language Dashboard UI i18n ratchet, 3 new zero-sorry Lean 4 proof modules (14 total / 107 public theorems), 26th handbook, and 8-language flag-switcher front-door i18n sync."
supersedes: []
superseded_by: []
corrects: []
tracked_by: []
open_items: []
created: "2026-12-08"
---

# EOS v1.3.0 — Selective Tracker/CRM Bridge (Jira/Linear/Trello/Notion/Salesforce) & Conversation Forking Safety — Charter

<!-- Front matter above is the EOS front-matter contract: `epic.py validate` checks it. status: active | complete | superseded | investigation-record. Keep `tracked_by` pointing at `_eos/STATE.md` (or card ids) while the epic has open work, so the work-tracking map never reports it as a dropped ball. Execution progress lives in the cards, not in `open_items`. -->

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
