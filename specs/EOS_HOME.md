# EOS Home

Short project handoff for humans and AI agents working on the `novaspivack/eos` repository.

## Active Epic

- None currently active (`v0.9.0` shipped cleanly).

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
