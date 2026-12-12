---
id: EPIC_036_P13
title: "EOS v1.10.3 — Fast 1-Command Upgrade, Repo-Scoped FinOps & Mandatory Live QA Gate"
status: complete
scope: "Make install.py --upgrade complete promptly with repo-scoped FinOps auto-ingest, add Claude/Codex repo scoping + 1-click Dashboard Import IDE Costs button + RFC-compliant 304 polling, and add mandatory Gate 5B Live Local E2E & Browser QA to RELEASE_PLAYBOOK.md."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: []
created: "2026-12-11"
---

# EOS v1.10.3 — Fast 1-Command Upgrade, Repo-Scoped FinOps & Mandatory Live QA Gate — Charter

## Goal and north star

Make repo upgrades a fast single command (`--no-epics` quick doctor + repo-scoped 7-day FinOps auto-ingest), prevent cross-repo Claude Code / Codex FinOps pollution, add a 1-click Dashboard **Import IDE Costs** button across all 14 UI locales, and make live local E2E + real-browser QA (**Gate 5B**) a permanent mandatory gate before every release push or tag.

## Scope and non-goals

- In scope: `scripts/install.py` (`--no-epics` quick doctor + automatic 7d repo-scoped FinOps refresh + `--no-ingest`), `framework/eos_finops_parsers.py` + `framework/eos_finops.py` + `framework/epic.py` (Claude/Codex repo scoping, `>16 KiB` Codex `session_meta` support, nested subagent dir extraction, `--all-repos`, `claude-haiku-5-5` starter pricing), `framework/eos_site.py` + `framework/site_assets/app.js` + all 14 `framework/site_assets/i18n/*.json` (`POST /api/finops/ingest`, 1-click **Import IDE Costs** button via `apiPostJson`, RFC-compliant `_send_304` + in-flight polling guards), and `docs/RELEASE_PLAYBOOK.md` mandatory **Gate 5B**.
- Not in scope: breaking schema changes or new MCP tools.
- Interface with other epics: builds directly on `EPIC_035_P12` (`v1.10.2`) batched FinOps ingestion.

## Standing rules

Follow `AGENTS.md`, `docs/RELEASE_PLAYBOOK.md` (Gates 0–6 including Gate 5B), and `framework/footers/portable.md`.

## Specs

4-card patch epic (`S1-01`..`S1-04`) tracked in `_eos/work/`.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, live state in `STATE.md`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). Stages, gates and fixed times go in `PLAN.md` (copy it from `framework/eos_templates/` when needed) and history in `LOG/`. Usage of the tool and the card schema: `framework/eos_templates/README.md`.
