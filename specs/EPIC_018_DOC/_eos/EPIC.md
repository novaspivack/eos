---
id: EPIC_018_DOC
title: "EOS v1.2.1 — Multi-Language Front-Door Docs (7 Top Global Developer Languages)"
status: complete
scope: "Front-door localization of README.md and QUICKSTART.md into 7 top global developer languages under docs/i18n/ with automated SHA-256 sync and CI verification"
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# EOS v1.2.1 — Multi-Language Front-Door Docs (7 Top Global Developer Languages) — Charter

## Goal and north star

Make EOS immediately accessible to global developer communities by translating canonical `README.md` and `QUICKSTART.md` into **7 top non-English developer languages** (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) under `docs/i18n/` with an unobtrusive 1-line top language bar and automated SHA-256 source-sync, relative-link, `#anchor`, and CLI-command CI verification.

## Scope and non-goals

- **In scope:** 14 localized front-door files (`docs/i18n/README.<lang>.md` and `docs/i18n/QUICKSTART.<lang>.md`), 1-line top language bar in `README.md` and `QUICKSTART.md`, automated SHA-256 + link/anchor/CLI-parse CI ratchets (`scripts/check_eos_invariants.py`, `tests/test_readme_and_quickstart.py`), EOS `v1.2.1` Checklist A & B version/assistant/doc sync, cold `@verifier` audit, and release `v1.2.1`.
- **Not in scope:** Translating the 25 deep handbooks in `docs/handbooks/`, runtime code changes unrelated to version/assistant knowledge sync, or adding external dependencies.
- **Interface with other epics:** Promoted from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-09.md` (`moved_to: "EPIC_018_DOC/S1-01"`).

## Standing rules

- Follow `AGENTS.md` (including Checklist A, Checklist B, and `docs/DOCS_STYLE_GUIDE.md`) and `instructions/EOS_AGENT_RULES.md`.
- Every CLI command, flag, path, YAML key, Lean/TLA+ identifier, and 1-prompt URL in `docs/i18n/*.md` must stay verbatim and parse cleanly under `epic.build_parser()`.
- Zero machine-local paths, zero internal epic/card IDs (`EPIC_*`, `S*-*`, `IDE-*`), zero BiDi/Trojan Source characters.
- Workers NEVER edit `_eos/**` and NEVER push; coordinator owns merging, verification, card transitions, and pushes.

## Specs

- `specs/EPIC_018_DOC/018_000_DOC_MASTER_ORCHESTRATION.md`
