---
id: EPIC_027_V16
title: "EOS v1.6.0 — Hybrid Recall, Mechanical Wake Triggers, Role-Stack Bake-Offs, Portfolio/FinOps v2, Wave-2 Ecosystem & $0 Sim-Lab"
status: complete
scope: "Deliver EOS v1.6.0 (100% Free / AGPL-3.0, zero new runtime dependencies): dual-table FTS5 Hybrid Anchor-and-Bridge Recall (framework/eos_recall.py), local mechanical wake_on conditional triggers (framework/eos_triggers.py), dual-mode role-stack eos bakeoff compare+run & 1200x630 SVG scorecard (framework/eos_bakeoff.py + forked_from lineage), multi-repo eos top --portfolio + dual opt-in Antigravity OTLP (JSONL + 127.0.0.1 otlp-listen) + OpenCode RO-SQLite + Devin --acus, Wave-2 native clients (zed/goose/amp) & eos_trust traps + CI 40-char SHA pinning & dev-only pytest-xdist, wheel-packaged $0 real-process Sim-Lab (framework/eos_sim.py) + Skeptic consumer-E2E receipt anti-spoofing, 5 new Lean 4 decide modules (31 total), 14-language RTL Dashboard UI, and canonical + 14-file docs/i18n/ release sync."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-09"
---

# EOS `v1.6.0` — Charter

## Goal and north star

Ship **EOS `v1.6.0`** as a zero-dependency, formally verified minor release spanning six integrated capabilities:
1. **Hybrid Anchor-and-Bridge Recall (`framework/eos_recall.py`)** with dual-table FTS5 privacy partitioning, exponential recency decay, pre-BFS private edge stripping, MCP `eos_recall_related`, bounded `eos brief` auto-surfacing, and Dashboard Recall drawer.
2. **Local Mechanical `wake_on:` Triggers (`framework/eos_triggers.py`)** with strict mapping-only grammar, execution-hash binding, passive surfacing (`ready`, `checkpoint`, `doctor` `DOC-16`, `eos top`, Dashboard), and Owner Inbox `Wake to Todo` / `Snooze 7d`.
3. **Controllable Role-Stack `eos bakeoff` (`framework/eos_bakeoff.py`)** supporting both zero-runner `compare` and lean single-card `run` in isolated worktrees with privacy-scrubbed `1200x630` SVG + Markdown scorecards.
4. **Multi-Repo `eos top --portfolio` & FinOps Parsers v2** adding dual opt-in Antigravity OTLP (JSONL + loopback `otlp-listen`), isolated read-only SQLite OpenCode ingestion, and explicit Devin `--acus`.
5. **Ecosystem Wave 2 (`zed`, `goose`, `amp` + recipes) & CI Security Hygiene** pinning third-party GitHub Actions to 40-char SHAs, verifying remote script/tarball `sha256sum`, and accelerating CI via dev-only `pytest-xdist`.
6. **Wheel-Packaged `$0` Sim-Lab (`framework/eos_sim.py`) & Skeptic Consumer-E2E Anti-Spoofing** backed by 5 new Lean 4 `decide` modules (`26 -> 31`), extended AST ratchets, chaos fuzzing, 14-language RTL UI QA, and full Gate 0–6 release verification.

## Scope and non-goals

- **In scope:** Wave 1 (`S1-01`..`S1-05`), Wave 2 (`S2-01`..`S2-05`), and Wave 3 (`S3-01`..`S3-03`) strictly as defined in `027_000_V16_MASTER_ORCHESTRATION.md`.
- **Not in scope:** `EPIC_026_AUT` Part B (`modules/autopilot/` multi-card supervisor, 5s watchdog, budget-pacing loop, Open Plugin SPI — explicitly targeted for `v1.7.0`), third-party runtime dependencies in `pyproject.toml`, or hosted SaaS/SSO features.
- **Interface with other epics:** Re-targets `EPIC_026_AUT` Part B to `v1.7.0` in `specs/EOS_HOME.md`; builds directly on `EPIC_024_WKT` (`eos_worktree.py`, `eos_rewind.py`), `EPIC_023_TOP` (`eos_top.py`, `eos_finops*.py`), `EPIC_021_PRF` (`eos_proof.py`), and `EPIC_020_GRD` (`eos_privacy.py`, `eos_diff.py`).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, `docs/RELEASE_PLAYBOOK.md` Gates 0–6), `027_000_V16_MASTER_ORCHESTRATION.md`, and `_eos/DECISIONS.md`. Keep all private planning files strictly gitignored (`git ls-files internal/` empty).

## Specs

- `027_000_V16_MASTER_ORCHESTRATION.md` — Master orchestration, wave DAG, disjoint ownership map, and standing security/architectural invariants.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
