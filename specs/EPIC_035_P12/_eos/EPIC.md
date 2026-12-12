---
id: EPIC_035_P12
title: "EOS v1.10.2 — O(N) Batched Usage Ingestion Hotfix"
status: complete
scope: "Replace O(N^2) per-event atomic rewrites of .eos-local/usage_ledger.json during eos usage ingest with O(N) single-lock batched writes (record_usage_events_batch), add --since-hours alias, bound parse warnings, harden unreadable-root discovery, and ship v1.10.2."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: []
created: "2026-12-11"
---

# EOS v1.10.2 — O(N) Batched Usage Ingestion Hotfix — Charter

## Goal and north star

Eliminate the `O(N²)` per-event rewrite bottleneck during `eos usage ingest --tool all` on multi-IDE session histories while improving CLI ergonomics (`--since-hours`), warning bounds, sandbox/unreadable-root resilience, and starter pricing coverage for `v1.10.2`.

## Scope and non-goals

- In scope: `eos_device.record_usage_events_batch()` (with direct `acus` support and batch `now_epoch` fallback), `eos_finops.load_archived_fingerprints()`, batched ingestion in `eos_finops_parsers.py` across Claude Code/Codex/OpenCode/OTLP/Antigravity, `_cap_warnings()` with exact `total_warnings`, `os.stat`/`os.walk(onerror=)` unreadable-root resilience, `--since-hours` alias on `epic.py usage ingest`, `gpt-6`/`codex-auto` starter pricing prefixes, regression tests, and `v1.10.2` release/docs/i18n sync.
- Not in scope: breaking schema changes, new MCP tools, or non-FinOps feature work.
- Interface with other epics: builds directly on `EPIC_034_P10` (`v1.10.1`) FinOps multi-IDE ingestion.

## Standing rules

Follow `AGENTS.md`, `docs/RELEASE_PLAYBOOK.md` (Gates 0–6), and `framework/footers/portable.md`.

## Specs

Single-card hotfix epic (`BUG-01`) tracked in `_eos/work/BUG-01.md`.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, live state in `STATE.md`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). Stages, gates and fixed times go in `PLAN.md` (copy it from `framework/eos_templates/` when needed) and history in `LOG/`. Usage of the tool and the card schema: `framework/eos_templates/README.md`.
