# 027_000_V16 — Master Orchestration: EOS `v1.6.0` Memory, Conditional Triggers, Role-Stack Bake-Offs, Portfolio/FinOps v2, Wave-2 Ecosystem & `$0` Sim-Lab

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate live checkboxes here).
> **Release Scope:** Minor release **`v1.6.0`** (100% Free / AGPL-3.0 OSS, zero third-party runtime dependencies, zero LLM SDKs). `EPIC_026_AUT` Part B (`modules/autopilot/` multi-card supervisor, 5s watchdog, budget-pacing loop, Open Plugin SPI) stays targeted for **`v1.7.0`**.

## Goal

Ship **EOS `v1.6.0`** across six cohesive, pure-stdlib pillars grounded on `v1.5.2`:

1. **Hybrid Anchor-and-Bridge Recall (`framework/eos_recall.py`):** Dual-table SQLite FTS5 (`fts_public` / `fts_private`) in gitignored `.eos-local/recall_index.sqlite` (`0o600`), exponential recency decay (45-day half-life; `standing: true` decisions & active cards exempt; `--no-decay`), bounded 2-hop bidirectional bridge search with pre-BFS private vertex/edge stripping, optional Tier-2 loopback-only local embeddings (OFF by default), CLI `eos recall`, MCP `eos_recall_related`, bounded `eos brief` auto-surfacing (`<= 3` anchors, `<= 1` bridge, `<= 600` chars / `<= 8` lines, `<untrusted_recall_hit>` fencing), and Dashboard Recall drawer.
2. **Local Mechanical `wake_on:` Conditional Triggers (`framework/eos_triggers.py`):** Strict mapping-only `wake_on:` frontmatter on `deferred`/`hold: true` cards (`mode`, `snoozed_until`, `date`, `epic_complete`, `card_done`, `git_tag`, `sentinel_ready`), read-only evaluation surfaced passively on `ready`, `checkpoint`, `doctor` (`DOC-16`), `eos top`, and Dashboard Owner Inbox (`Wake to Todo` / `Snooze 7d`), with `canonical_card_execution_hash()` binding normalized `wake_on` (excluding `snoozed_until`).
3. **Controllable Role-Stack `eos bakeoff` (`framework/eos_bakeoff.py`):** Dual mode — zero-runner `eos bakeoff compare` (sharing `card_uid` and `forked_from_commit` base SHA) + lean sequential single-card `eos bakeoff run` in isolated `eos_worktree` worktrees — graded on `eos verify`, Cross-Model Skeptic defects, blast radius, wall time/rewinds, and empirical cost, producing a privacy-scrubbed `1200x630` SVG + Markdown Scorecard, plus optional `forked_from` worktree lineage in `framework/eos_worktree.py`.
4. **Multi-Repo `eos top --portfolio` & FinOps Parsers v2 (`framework/eos_top.py`, `framework/eos_finops.py`, `framework/eos_finops_parsers.py`):** Cross-repo terminal fleet visibility with `eos_trust.verify_repo_security()` inspection and 1-keystroke jump, dual opt-in Antigravity `2.39.0+` OTLP ingestion (JSONL file + `127.0.0.1` `eos usage otlp-listen` with per-boot `0o600` bearer token and strict metric-only allowlist projection), isolated read-only SQLite helper for OpenCode (preserving `BINARY_LOG_SUFFIXES`), and explicit Devin `--acus` support.
5. **Ecosystem Wave 2 & CI Security Hygiene:** Native `--client`/`--target` presets and `eos_trust.py` supply-chain trap rules for `zed`, `goose`, and `amp`; lean recipes in `examples/integrations/` for Factory, Jules, Repomix, DeepWiki, and LangGraph; 40-char immutable SHA pinning + `sha256sum` verification across workflows and composite actions; and dev-only `pytest-xdist` CI parallelization (`requirements-dev.txt` + `.github/workflows/ci.yml`).
6. **Wheel-Packaged `$0` Real-Process Sim-Lab (`framework/eos_sim.py`) & Skeptic Consumer-E2E Anti-Spoofing:** Sub-15-second `$0` real-Git/worktree/flock/board process simulation (`epic.py sim-lab`, `scripts/eos_bench_sim.py`, `examples/sim-lab/`), plus upgraded `Receipt Schema: v2` + `.eos-local/verify_receipts.jsonl` mirror + milestone anti-spoofing and `mocked_only_verification` checks in `framework/eos_orchestrator.py`.

---

## Wave & Disjoint Ownership Plan (13 Cards, 3 Waves)

| Wave | Cards | Parallelism | Focus | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1** | `S1-01`..`S1-05` | 2 sub-waves (`3 + 2`) | Pure-stdlib core engines (`eos_recall`, `eos_triggers`, `eos_finops*` v2, `eos_bakeoff` + `eos_worktree` lineage) + CI SHA pinning & dev-only `pytest-xdist` | `G1` |
| **Wave 2** | `S2-01`..`S2-05` | 2 sub-waves (`3 + 2`) | CLI + Skeptic E2E anti-spoofing, MCP (`20/36/38`) + `eos top --portfolio` + `DOC-15`/`DOC-16`, wheel-packaged `$0` Sim-Lab (`eos_sim`), Wave-2 clients + `eos_trust` manifest/traps, and Dashboard multi-repo APIs + 14-language RTL UI | `G2` |
| **Wave 3** | `S3-01` -> `S3-02` -> `S3-03` | Sequential + cold `@verifier` | 5 Lean 4 `decide` modules (`26 -> 31`) + extended AST/lock/CI ratchets + chaos fuzzing -> `v1.6.0` manifests, 32nd handbook, Assistant Knowledge, 14 `docs/i18n/` -> Cold `@verifier` (`0 P0/P1/P2`), Live Chrome Visual QA deck, `$0` Sim-Lab & Gate 5–6 Release | `G3` |

---

## Standing Architectural & Security Invariants

1. **Dual-Table FTS5 Privacy & Pre-BFS Filtering:** `fts_public` and `fts_private` are strictly partitioned; private vertices and edges are stripped before BFS construction so zero private vocabulary, IDF distortion, or transitive hops leak; static builders (`eos_site.py`, `eos_replay.py`) never read `.eos-local/recall_index.sqlite`.
2. **Non-Execution Sovereignty for `wake_on:`:** `evaluate_wake_on()` is 100% read-only; fired triggers never auto-claim or inject into `ready_cards()` without human confirmation; `wake_on:` edits use `replace_multiline_keys=frozenset({"wake_on"})`; `canonical_card_execution_hash()` binds normalized `wake_on` excluding `snoozed_until`.
3. **Fail-Closed Bake-Off & OTLP Isolation:** Private cards never dispatch to external bake-off runners; worktree isolation is mandatory; `git push` and auto-merge are hard-denied; OTLP receiver binds strictly to loopback (`127.0.0.1`/`::1`) with `0o600` per-boot bearer token, `application/json` only, `<= 512 KiB`, and in-memory metric-only allowlist stripping all prompt/tool-arg/email fields.
4. **Zero-Dependency Core & Strict Lock Ordering:** All core modules remain Python 3.9+/3.10+ stdlib + `PyYAML` only (`from __future__ import annotations`); `recall_index_lock`, `ingest_state_lock`, and `otlp_lock` never nest with `epic_lock` or `board_lock`; `.sqlite`/`.db` stay blocked in `BINARY_LOG_SUFFIXES` while OpenCode uses an isolated read-only SQLite URI helper.
5. **Formal Verification, Localization & Release Playbook:** 5 new auto-exported Lean 4 `decide` matrices (`31` modules total, `0 sorry`, `0 axiom`), extended AST/CI ratchets, seeded chaos fuzzing, 100% 14-language Dashboard UI localization (including RTL `ar`/`he`), 14-file `docs/i18n/` SHA-256 parity, and `docs/RELEASE_PLAYBOOK.md` Gates 0–6 in strict order.
