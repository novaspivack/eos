# EOS Home

Short project handoff for humans and AI agents working on the `novaspivack/eos` repository.

## Active Roadmap — EOS `v1.0.0` (6 Epics, 28 Cards, Crucible-Reviewed & Validated)

Execution wave order (strictly acyclic):

- **Wave 1 (Foundation):**
  1. **`specs/EPIC_008_BPL`** (`specs/EPIC_008_BPL/008_000_BPL_MASTER_ORCHESTRATION.md`, 5 cards `S1-01..S2-02`) — *Templates, Nested-Loop Blueprints, Optional UI Highlight Decks & Module Core Foundation* (closes 7 Crucible security/module seams first in `S1-01`).
- **Wave 2 (Parallel after `EPIC_008_BPL` merges):**
  2. **`specs/EPIC_009_MOD`** (`specs/EPIC_009_MOD/009_000_MOD_MASTER_ORCHESTRATION.md`, 5 cards `S1-01..S2-02`) — *Composable Optional Modules (`experiments` + Karpathy AutoResearch Ratchet, `releases`, `ops` + PII Guard & Trusted Module Installer)*.
  3. **`specs/EPIC_010_LEN`** (`specs/EPIC_010_LEN/010_000_LEN_MASTER_ORCHESTRATION.md`, 5 cards `S1-01..S2-02`) — *Large-Scale Lean 4 Proof Swarm Module (`modules/lean/`: Interface-First DAG Partitioning, Anti-Vacuity/Axiom/Load-Bearing Auditor, Fast-Prover/Smart-Reviewer Pipeline & Lakefile RCE Scanner)*.
  4. **`specs/EPIC_011_COM`** (`specs/EPIC_011_COM/011_000_COM_MASTER_ORCHESTRATION.md`, 4 cards `S1-01..S2-02`) — *Community Swarm Applications & Public Progress Export API (`eos_community.py`, SSH Challenge Proof-of-Possession, Anti-DoS Caps, Allowlist-Only `site export-public`)*.
- **Wave 3 (After Wave 2 merges):**
  5. **`specs/EPIC_012_UIV`** (`specs/EPIC_012_UIV/012_000_UIV_MASTER_ORCHESTRATION.md`, 5 cards `S1-01..S2-02`) — *Dashboard IA Overhaul (6 Core Tabs + Dynamic Modules Dropdown), 3-Mode Live Visual Progress Map (`Subway Map` | `Completion Grid` | `Gantt Timeline`), Multi-Repo Portfolio, Sentinels/Rules/Applications/Template Picker, Cost/Time Rollup & `1440x900 @2x` Chrome Visual QA + UI Highlight Deck*.
- **Wave 4 (Final Release Gate after Wave 3 merges):**
  6. **`specs/EPIC_013_V10`** (`specs/EPIC_013_V10/013_000_V10_MASTER_ORCHESTRATION.md`, 4 cards `S1-01..S2-02`) — *Formal Verification (4 New Zero-`sorry` Lean 4 Matrices + 2 New TLA+ Models with Buggy/Fixed CFGs), Extended AST Ratchets, Independent Carbon Audit, `EOS_VERSION = "1.0.0"` Sync & Release*.

**Next authorized action:** Launch Wave 1 (`EPIC_008_BPL` starting at `S1-01`) via `/swarm` (single session or two Sentinel-chained sessions splitting after Wave 2 via `epic.py sentinel set v10-core-waves --status READY --ci-green`).

## Completed Roadmap Epics

1. **`specs/EPIC_007_MCP`** — *Zero-Dependency Local MCP Server for Chief of Staff & Agentic Orchestrators (`v0.9.0`)* (4/4 done).
2. **`specs/EPIC_006_TRB`** — *Trusted Base, Supply-Chain Verification, Hardened Invites, SETI@home Anti-Freeloading Quotas & Joiner Sandbox (`v0.8.0`)* (6/6 done).
3. **`specs/EPIC_002_SEC`** — *Metaswarm Security Hardening, Multi-User Trust, Lock-Free Sync & Device Capacity Guardrails* (7/7 done).
4. **`specs/EPIC_003_SYN`** — *Live Kanban Queue-Sync, Pause-Mode Check-Ins, Crash Recovery & Multi-User Directive Resolution* (6/6 done).
5. **`specs/EPIC_004_UXG`** — *Dashboard Human Inbox Rail, Chronology Timeline, ETag/Cache Scaling, Screenshot/JSON Export, Governance UI & Open-Source Polish* (7/7 done).
6. **`specs/EPIC_005_FVR`** — *Architectural Hardening, Formal Verification (TLA+ / Lean 4), Chaos Fuzzing, 50-Epic Scale Benchmarks & Final README/QUICKSTART Architecture Pass* (5/5 done).
7. **`specs/EPIC_001_EOS`** — Core EOS v0.1 → v0.6.2 (12/14 done; 2 optional future docs cards remaining).

## Local Dashboard & Validation

```bash
python3 framework/epic.py site serve --writable --port 8765
python3 -m pytest -q
python3 framework/epic.py stale --strict
```
