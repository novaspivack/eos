---
id: IDE-16
title: "10-Second Onboarding (uvx/eos init Repo X-Ray) & Shareable eos replay Animated Build Movies"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_022_ONB/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, viral, onboarding, cli, replay, dashboard, subway-map, growth, ux]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-16 — 10-Second Onboarding (`eos init` Repo X-Ray) & Shareable `eos replay` Build Movies

## Scope

Pair **10-second zero-friction repository onboarding** with **shareable visual build replays** so developers go from first command to live Subway Map in seconds and can export visual proof of multi-agent runs:

1. **1-Command Repo X-Ray Onboarding (`uvx epic-operating-system init` / `eos init`):**
   - Single interactive (or `--yes` non-interactive) command that:
     - Auto-detects installed AI coding tools/IDEs on the machine (`Antigravity`, `Claude Code`, `Cursor`, `Codex`, `OpenCode`, `Cline`, `Windsurf`, `Devin`),
     - Safely initializes repo-local `eos/` (or links global `~/.eos/bin/eos`) and wraps pointer rules inside reversible `<!-- eos:start --> ... <!-- eos:end -->` markers without clobbering existing `AGENTS.md`/`CLAUDE.md`,
     - Optionally scans existing `TODO`/`FIXME` markers, roadmap docs, or a local GitHub issues export into an immediate starter Subway Map epic, and
     - Launches the local loopback Dashboard (`--open`) in under 10 seconds.
   - Includes a `--dry-run` / `--trial` mode mirroring `DRY_RUN_PROMPT.md` cleanly from the CLI.
2. **Shareable Time-Lapse Build Movies (`epic.py replay --epic <DIR> --out <FILE>`):**
   - Compiles an epic's Git commit timeline, card `## History` timestamps, `.eos-board/` events (claims, collisions prevented, retry loops caught, pauses), and verification receipts into:
     - A **single-file, zero-CDN interactive HTML animated Subway Map / Gantt time-lapse** (play/pause/scrub speed `1x`/`4x`/`10x`, zero private/PII data via strict allowlist filtering matching `export-public`), and
     - A **clean exportable summary card** (SVG/HTML snapshot ready for screenshots/docs: cards completed, participating agents/tools, collisions prevented, retry loops halted, verified SHA-256 receipts, wall time, and optional recorded cost).
   - Enforces the same fail-closed allowlist & secret/PII hygiene gate as `site export-public` (`PublicExportFilterMatrix.lean`) so replays never leak local paths, secrets, or private streams.

## Acceptance

- `eos init --dry-run` and `eos init --yes` tested across empty repos, existing repos with `AGENTS.md`/`CLAUDE.md`, and multi-IDE environments without ever overwriting user rules or mutating gitignored private data.
- `eos replay` generates a valid zero-CDN, XSS-safe single-file HTML replay passing strict secret/PII/path leak tests (`scripts/check_eos_invariants.py` + pytest).
- Dashboard UI replay controls and labels localized across all locales in `framework/site_assets/i18n/locales.json`.

## Key facts

- Low-friction `uvx` / `pipx` onboarding directly addresses first-impression drop-off from GitHub, Hacker News, and PyPI discovery.
- Shareable zero-CDN build replays turn completed multi-agent sprints into verifiable visual artifacts for engineering teams, demos, and open-source changelogs.

## History

- 2026-12-08 17:30 ET — created (deferred) during post-`v1.3.1` viral adoption & roadmap planning.
- 2026-12-08 19:43 ET — status deferred → moved. Promoted into EPIC_022_ONB/S1-01 (EOS v1.4.0 Viral Growth Pack, 100% AGPL-3.0).

## Remaining

- Prioritize into upcoming release epic (`EPIC_021_*`+) and write detailed UX/security spec.
