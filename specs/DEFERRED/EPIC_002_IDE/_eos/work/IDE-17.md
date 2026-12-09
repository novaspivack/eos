---
id: IDE-17
title: "eos top Live Terminal Control Room (htop/k9s for Agent Fleets) & Empirical Multi-Agent FinOps Leaderboard"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_023_TOP/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, viral, tui, terminal, monitoring, finops, telemetry, dashboard, metaswarm]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-17 — `eos top` Live Terminal Control Room & Empirical Multi-Agent FinOps Leaderboard

## Scope

Give terminal-first developers and engineering leads real-time live fleet visibility and ground-truth cost-per-verified-card analytics across every coding agent operating on a repository:

1. **Zero-Dependency Terminal Control Room (`epic.py top [--repo ...] [--interval 1.0]`):**
   - Pure Python stdlib (`curses` / ANSI fallback, zero external dependencies) live TUI inspired by `htop` / `k9s` displaying:
     - **Active Fleet Roster:** every live session across Antigravity, Claude Code, Codex, OpenCode, Cursor, and Devin (`agent`, `tool`, `epic`, `card`, `worktree`/`branch`, `owns_paths`, elapsed time, liveness & retry-loop health badge),
     - **Queue & Subway Progress Strip:** `ready` / `in_progress` / `blocked` / `done` counts plus active budget burn meters,
     - **Live Board & Escalation Feed:** unread directives, check-ins, and owner escalations, and
     - **1-Keystroke Safe Controls:** `p` (Emergency Pause / Resume with confirmation), `r` (inspect/reclaim stalled card), `d` (open bounded secret-redacted dirty diff from `IDE-13`), `m` (post direct-to-epic directive), `q` (quit).
   - Uses `stat()`-gated reads (zero LLM tokens, negligible CPU) and honors strict local-actor & pause safety invariants.
2. **Empirical Multi-Agent FinOps & Cost-Per-Verified-Card Leaderboard (`epic.py usage leaderboard` + Dashboard Tab):**
   - Extends `.eos-local/usage_ledger.json` and optional local CLI session parsers (Claude Code, Codex, OpenCode, Antigravity, Devin ACUs) to attribute token/USD/wall-time usage cleanly per card, tool, and model family.
   - Computes empirical repository metrics:
     - **Cost per verified `done` card** (excluding failed/reopened attempts or broken out separately as rework cost),
     - **First-pass Skeptic QA / `eos verify` pass rate** by agent/model,
     - **Retry-loop & stall incidence rate** by agent/model, and
     - **Median cycle time** per stage (`S1`, `S2`, `BUG`, etc.).
   - All new Dashboard labels localized across all locales in `framework/site_assets/i18n/locales.json`; raw local telemetry stays strictly in gitignored `.eos-local/` (never leaked into public exports).

## Acceptance

- `epic.py top --once --json` (and non-TTY plain-text fallback) plus interactive `curses` TUI tested cleanly across macOS and Linux terminals without third-party packages.
- `epic.py usage leaderboard [--json]` computes deterministic cost-per-verified-card, rework, and pass-rate rollups with unit tests and zero PII/secret leakage.
- Full all-language i18n parity for Dashboard FinOps views and `scripts/check_eos_invariants.py` purity pass.

## Key facts

- Complements the browser-based Dashboard for terminal-native engineers running tmux/Ghostty/iTerm2 multi-agent sessions.
- Empirical repo-specific FinOps answers which agent/model actually ships verified code per dollar on a team's real codebase.

## History

- 2026-12-08 17:30 ET — created (deferred) during post-`v1.3.1` viral adoption & roadmap planning.
- 2026-12-08 22:36 ET — status deferred → moved. Promoted into EPIC_023_TOP/S1-01 (EOS v1.5.0 Power Fleet Pack, 100% Free / AGPL-3.0).

## Remaining

- Prioritize into upcoming release epic (`EPIC_021_*`+) and decide which org-wide multi-repo FinOps rollups belong in open-source vs. Commercial Edition (`IDE-08`).
