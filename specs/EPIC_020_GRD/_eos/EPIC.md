---
id: EPIC_020_GRD
title: "EOS v1.3.2 — Privacy Leak-Prevention Guardrails, Reclaimed Dirty Diff Viewer, First-Class Cognition Devin Integration & Atomic Card Promotion"
status: complete
scope: "Ship EOS v1.4.0 with strictly private stream leak-prevention guardrails (IDE-12), live bounded secret-redacted reclaimed dirty worktree diff viewer across Dashboard/CLI/MCP (IDE-13), first-class Cognition Devin integration (IDE-14), atomic card promotion & cross-epic backlog reconciliation gate (S1-04), 3 new zero-sorry Lean 4 proof modules, full 14-language Dashboard UI localization, and 8-language front-door docs sync."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# EOS v1.4.0 — Privacy Leak-Prevention Guardrails, Reclaimed Dirty Diff Viewer & First-Class Cognition Devin Integration — Charter

## Goal and north star

Ship **EOS `v1.4.0`** raising EOS's safety, triage ergonomics, and multi-vendor cloud-agent interoperability by delivering:
1. Fail-closed private-stream leak-prevention guardrails (`IDE-12`),
2. Live, bounded, secret-redacted reclaimed dirty worktree diff inspection on Dashboard, CLI, and MCP (`IDE-13`), and
3. Turnkey Cognition Devin integration (`IDE-14`), and
4. Atomic card promotion (`epic.py promote` + `promoted_from:` backlink) and cross-epic backlog reconciliation (`S1-04`) preventing shipped backlog cards and watchlist rows from rotting,
all verified with zero-`sorry` Lean 4 proofs, AST CI ratchets, chaos fuzzing, 14-language Dashboard localization, and cold cross-model `@verifier` sign-off.

## Scope and non-goals

- **In scope:** `IDE-12` (privacy policy gate, `check-privacy`, optional git hook installer, Dashboard private lock badges & physical Move-to-Private), `IDE-13` (live bounded secret-redacted dirty worktree diff engine, local-only Dashboard card drawer panel, CLI `epic.py diff` / `reclaim --diff`, MCP `eos_get_card_dirty_diff` with `<untrusted_diff>` fencing), `IDE-14` (`devin-cloud` sandbox hint, `--client devin` MCP preset, Playbook/Hooks/Bidirectional dispatch guide, cross-agent zero-collision demo), `S1-04` (atomic `epic.py promote`, `promoted_from:` backlink, cross-epic backlog & watchlist reconciliation in `stale`/`validate`/`doctor`), 3 Lean 4 proof modules, AST ratchets, chaos fuzzing, canonical + 7-language `docs/i18n/` sync, and `v1.4.0` release.
- **Not in scope:** Commercial hosted control plane (`IDE-08`, remains deferred), raw diff embedding into Git-tracked `_eos/work/<ID>.md` or static HTML exports, destructive auto-resets of dirty worktrees, or adding network HTTP clients/third-party credentials into `framework/`.
- **Interface with other epics:** Promoted from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-12.md`, `IDE-13.md`, and `IDE-14.md` (marked `moved` pointing to `EPIC_020_GRD/S1-01`, `S1-02`, and `S1-03`).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, zero-dependency stdlib + PyYAML core), `framework/EOS_AGENT_RULES.md`, and `020_000_GRD_MASTER_ORCHESTRATION.md`. Never write raw dirty diffs or uncommitted secrets into Git-tracked card files or public/static exports; never weaken `eos_trust.detect_sandbox_environment()` kernel containment checks; claim cards with `epic.py claim` before editing and verify with `epic.py verify`.

## Specs

- `020_000_GRD_MASTER_ORCHESTRATION.md` — Master orchestration, wave plan, and standing invariants.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
