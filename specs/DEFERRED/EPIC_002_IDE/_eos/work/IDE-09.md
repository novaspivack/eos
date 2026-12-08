---
id: IDE-09
title: "Multi-Language Front-Door Docs (README + QUICKSTART in Top Global Developer Languages with SHA-256 Sync Guard)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_018_DOC/S1-01"
owner: coordinator
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, i18n, docs, readme, growth, community]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-09 — Multi-Language Front-Door Docs (`README` + `QUICKSTART` in Top Global Developer Languages with SHA-256 Sync Guard)

## Scope

Expand EOS's international developer reach cleanly via the **80/20 front-door localization pattern** (without duplicating all 25 deep handbooks into 250 drifting files):

1. **Front-door scope only (`README.md` + `QUICKSTART.md`):**
   - Keep English `README.md`, `QUICKSTART.md`, and all 25 handbooks in `docs/handbooks/` as the single canonical source of truth.
   - Publish translated front-door copies under `docs/i18n/README.<lang>.md` and `docs/i18n/QUICKSTART.<lang>.md`.
2. **Recommended Tier-1 Global Developer Languages (7 non-English locales, aligned with EOS Dashboard's 14-language UI):**
   - **`简体中文` (`zh-CN`)** — Largest non-English GitHub & AI-agent developer community.
   - **`日本語` (`ja`)** — Large AI coding, MCP, and indie-dev community on GitHub & X.
   - **`한국어` (`ko`)** — Fast-growing AI engineering & startup developer ecosystem.
   - **`Español` (`es`)** — Latin America + Spain developer communities.
   - **`Português (BR)` (`pt-BR`)** — Top-5 global GitHub developer growth market.
   - **`Deutsch` (`de`)** & **`Français` (`fr`)** — Core European enterprise & open-source hubs.
   - *(Optional Tier-2 expansion later: `繁體中文` `zh-TW`, `हिन्दी` `hi`, `العربية` `ar`.)*
3. **Unobtrusive Front-Door UX:**
   - Single compact 1-line language bar near the top of `README.md` (`English · 简体中文 · 日本語 · 한국어 · Español · Português · Deutsch · Français`) so English readers experience zero clutter while international visitors switch in 1 click.
   - Top note on each localized README pointing back to canonical English `README.md` and welcoming native-speaker PR improvements.
4. **Automated Zero-Drift Sync:**
   - Stamp `<!-- eos-i18n-source-sha256: <sha> -->` at the top of each translated file and add a CI / Checklist B check verifying translations stay synchronized with canonical English `README.md` / `QUICKSTART.md` on every release (refreshed cleanly in one pass with Flash/Helium).

## Acceptance

- Revisit trigger: maintainer approves promoting into a `v1.2.1` or `v1.3.0` epic.
- All links, `#anchors`, and CLI code blocks in `docs/i18n/*.md` verified by `tests/test_readme_and_quickstart.py` and `scripts/check_eos_invariants.py`.

## Key facts

- EOS Dashboard UI and `<eos-progress-map>` embed widget already ship in 14 languages + RTL (`v1.1.0`); front-door README/QUICKSTART localization completes the international onboarding funnel.

## History

- 2026-12-08 02:09 ET — created (deferred) per owner request during EOS `v1.2.0` release wrap-up.
- 2026-12-08 07:23 ET — promoted into `specs/EPIC_018_DOC` (`EOS v1.2.1` Multi-Language Front-Door Docs release) per owner authorization.

## Remaining

None.
