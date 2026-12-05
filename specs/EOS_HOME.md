# EOS Home

Short project handoff for humans and AI agents working on the `novaspivack/eos` repository.

## Active Roadmap Epics (v0.7 Series — Crucible-Validated)

1. **`specs/EPIC_002_SEC`** — *Metaswarm Security Hardening, Multi-User Trust & Device Capacity Guardrails* (7 cards: `S1-01..S1-02`, `S2-01..S2-03`, `S3-01..S3-02`) — **Execute first** (P0 security + zero-nested-lock foundation).
2. **`specs/EPIC_003_SYN`** — *Live Kanban Queue-Sync, Pause-Mode Check-Ins & Multi-User Directive Resolution* (4 cards: `S1-01..S1-02`, `S2-01..S2-02`) — **Execute second** (depends on `EPIC_002_SEC/S1-02`).
3. **`specs/EPIC_004_UXG`** — *Dashboard Human Inbox Rail, Chronology Timeline, Screenshot/JSON Export, Governance UI & Open-Source Polish* (6 cards: `S1-01..S1-02`, `S2-01..S2-02`, `S3-01..S3-02`) — **Execute third**.
4. **`specs/EPIC_005_FVR`** — *Architectural Hardening, Formal Verification (TLA+ / Lean 4), Chaos Fuzzing & Multi-Swarm Simulation* (4 cards: `S1-01..S1-02`, `S2-01..S2-02`) — **Execute fourth** (optional formal proofs, AST ratchets, 6-coordinator simulator & formal CI job; zero runtime deps added to installed `eos/`).

## Completed Baseline Epic

- **`specs/EPIC_001_EOS`** — Core EOS v0.1 → v0.6.2 (12/14 done; 2 optional future docs cards remaining).

## Local Dashboard & Validation

```bash
python3 framework/epic.py site serve --writable --port 8765
python3 -m pytest -q
python3 framework/epic.py stale --strict
```
