---
id: EPIC_023_TOP
title: "eos top Live Terminal Control Room (htop/k9s) & Empirical Multi-Agent FinOps Leaderboard"
status: complete
scope: "Deliver a zero-dependency pure-stdlib Terminal Control Room (epic.py top / eos top) with stat()-gated reads and safe 1-keystroke controls (p/r/d/m/l/q), plus an Empirical Multi-Agent FinOps & Cost-Per-Verified-Card Leaderboard (epic.py usage leaderboard, durable finops_rollup.json, opt-in local session parsers, user-overridable pricing table, Dashboard UI with 14-language RTL-safe i18n, Lean 4 formal gates, AST/ANSI/privacy ratchets, and chaos fuzzing)."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# `eos top` Live Terminal Control Room & Empirical Multi-Agent FinOps Leaderboard — Charter

## Goal and north star

Give terminal-first developers and engineering leads real-time fleet visibility and empirical ground-truth cost-per-verified-card analytics across every coding agent operating on a repository (`Antigravity`, `Claude Code`, `Codex`, `OpenCode`, `Cursor`, `Devin`), backed by zero-dependency pure Python stdlib (`curses` + VT100 ANSI + `--once --json`), `stat()`-gated zero-token refresh loops, Lean 4 formal gate proofs, 14-language Dashboard UI localization, and strict `.eos-local/` privacy/secret hygiene.

## Scope and non-goals

- **In scope:**
  - `framework/eos_finops.py` (additive `.eos-local/usage_ledger.json` v2 schema, durable `.eos-local/finops_rollup.json` archive preserving data beyond 7-day rolling prune, Verified-Done vs. Rework vs. Unattributed/Estimated separation, first-pass `eos verify` rate, retry-loop incidence, median stage cycle time, user-configurable `.eos-local/pricing.json` / `~/.eos/pricing.json` with explicit `DEFAULT_PRICING_FALLBACK` warning, `--share-card` privacy sanitizer, and `evaluate_finops_attribution_gate()`).
  - `framework/eos_finops_parsers.py` (strictly opt-in, bounded-tail, read-only session log ingestion for Claude Code, Codex, OpenCode, Antigravity, and Devin ACU mapping with cursor deduplication and schema-drift warnings).
  - `framework/eos_top.py` (pure-stdlib `curses` + VT100 ANSI fallback + `--once --json` / plain-text TUI, `stat()`-gated refresh, `SIGWINCH` resize handling, strict ANSI/CSI sanitization, `evaluate_top_action_gate()`, and safe `p`/`r`/`d`/`m`/`l`/`q` controls delegating to `eos_board`, `epic.reclaim_card`, and `eos_diff.collect_card_dirty_diff`).
  - CLI (`epic.py top`, `epic.py usage record/ingest/leaderboard`), MCP (`eos_finops_leaderboard`), `eos doctor` (`DOC-13`), Dashboard FinOps Leaderboard tab + 14-language RTL-safe i18n + local `$0` chat assistant updates (`eos_control.py`), 2 Lean 4 `decide` modules, AST/ANSI/privacy ratchets in `scripts/check_eos_invariants.py`, chaos fuzz suite, and canonical + 8-language docs.
- **Not in scope:**
  - Third-party TUI libraries (`textual`, `rich`, `urwid`, `windows-curses`), runtime network pricing/billing API calls inside `framework/`, silent hardcoded external pricing without fallback warnings, or writing raw `.eos-local/` telemetry/diffs into Git-tracked files or static HTML exports.
  - Bundling into `EPIC_020_GRD` (ships separately on its own release); `EPIC_023_TOP` targets a future release after `EPIC_020_GRD` (version TBD by Project Owner).
  - Commercial/Enterprise Cross-Org FinOps Warehouse (`IDE-08`, remains deferred; open-core vs. commercial boundary undecided pending Project Owner decision).
- **Backlog provenance:** Scoped from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-17.md` (`IDE-17` remains `status: deferred` until Project Owner explicitly promotes it).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, zero-dependency stdlib + PyYAML core), `023_000_TOP_MASTER_ORCHESTRATION.md`, and `023_001_TOP_CRUCIBLE_AND_SPEC.md`. Never import third-party packages in `framework/`; never leak `.eos-local/` telemetry or private stream names into Git-tracked files or static exports; strip untrusted terminal control sequences before rendering; keep `evaluate_top_action_gate()` and `evaluate_finops_attribution_gate()` exported and proved in Lean 4 (`0 sorry`).

## Specs

- `023_000_TOP_MASTER_ORCHESTRATION.md` — Master orchestration, 5-pillar synthesis, cross-epic seams, and wave plan.
- `023_001_TOP_CRUCIBLE_AND_SPEC.md` — Full 4-lens Crucible findings, red-team threat model, data schemas, and technical specification.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
