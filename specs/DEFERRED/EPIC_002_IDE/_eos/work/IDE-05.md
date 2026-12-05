---
id: IDE-05
title: "Bundle portable multi-agent anti-collision stress-test lab under examples/collision-lab/"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_001_EOS/S3-04"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, examples, testing, coordination]
created: "2026-12-05"
updated: "2026-12-05"
---

# IDE-05 — Bundle portable multi-agent anti-collision stress-test lab under examples/collision-lab/

## Scope

Ship a self-contained, reproducible multi-agent stress-test lab under `examples/collision-lab/` (never copied into target repos by `scripts/install.py`) so anyone evaluating EOS can test cross-IDE coordination in 60 seconds:
- Disposable repo generator + tiny Python codebase with unit tests.
- Barrier-synchronized 4-process millisecond-simultaneous `epic.py claim` race & hijack-refusal harness (`stress_race.py`).
- Live multi-IDE test guide with ready-to-paste prompts for Antigravity, Claude Code, Codex, and Grok Build (Cursor) covering same-card races, contradictory same-function renames in isolated `git worktree`s, DAG `depends_on` serialization, and Dashboard `HTTP 409` mid-flight locks.

## Acceptance

Revisit right after live multi-IDE testing completes; package cleanly under `examples/collision-lab/`, wire into `README.md`, and add an automated test in `tests/`.

## Key facts

- `examples/` is excluded from `scripts/install.py`, keeping target repositories clean.

## History

- 2026-12-05 13:12 ET — created (deferred) so users can reproduce EOS anti-collision behavior directly from the public repository.
- 2026-12-05 14:10 ET — status deferred → moved. Promoted to active EPIC_001_EOS/S3-04

## Remaining

- Incorporate lessons learned from the live multi-IDE run, then promote via `moved` to an active `EPIC_001_EOS` card.
