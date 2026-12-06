---
id: BUG-01
title: "Stop zero-config _discover_epic_dirs from scanning nested EOS sub-projects and examples/ fixtures"
kind: bug
severity: P1
stage: BUG
lane: null
gate: null
status: done
priority: 1000
owner: null
session_tool: antigravity
session_id: "8ad30115-0483-4766-876d-6fc348a1ce16"
owns_paths: ["framework/streams.py", "tests/test_stream_autodiscovery.py"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: []
tags: [bug, dashboard, discovery]
created: "2026-12-06"
created_by: owner
updated: "2026-12-06"
---

# BUG-01 — Stop zero-config _discover_epic_dirs from scanning nested EOS sub-projects and examples/ fixtures

## Scope

Root cause: framework/streams.py:_discover_epic_dirs() walks repo_root without pruning nested EOS sub-projects (dirs containing their own eos/eos_repo_config.yaml, framework/eos_repo_config.yaml, or .git) or examples/ and fixtures/ directories. On the EOS repository root, zero-config site serve mixes all 17 synthetic demo epics from examples/showcase-demo/ and examples/EPIC_001_DEM/ into the real specs/ epics (showing 32 epics / 240 cards instead of 15 real epics). Fix: in _discover_epic_dirs() (auto-discovery only — explicit streams: configs still work for any path including examples/showcase-demo), prune traversal of nested sub-projects (own eos_repo_config.yaml or nested .git) and examples/ / fixtures/ / test_fixtures/ directories; add regression tests in tests/test_stream_autodiscovery.py verifying both (a) the repo root auto-discovers only specs/ epics and (b) explicit --repo examples/showcase-demo still loads all showcase epics cleanly.

## Acceptance

1. Zero-config `_discover_epic_dirs()` in `framework/streams.py` prunes any nested subdirectory that contains its own `eos/eos_repo_config.yaml`, `framework/eos_repo_config.yaml`, or `.git`, and prunes `examples/`, `fixtures/`, and `test_fixtures/` during auto-discovery (while explicit `streams:` paths and `--repo examples/showcase-demo` continue loading normally).
2. `site serve --repo .` (without `--streams-config`) shows only real `specs/` epics and zero demo epics from `examples/`.
3. `tests/test_stream_autodiscovery.py` passes covering nested sub-project isolation, `examples/` exclusion on auto-discover, and preserved `--repo examples/showcase-demo` + explicit `streams:` behavior.

## Key facts

Discovered live on `http://127.0.0.1:8765/` during v1.0.0 swarm run; inserted ahead of `S1-01` (which also edits `framework/streams.py`) so Wave 3 picks it up automatically before building the new Dashboard views.

## History

- 2026-12-06 10:02 ET — created (todo, P1) and wired ahead of S1-01.
- 2026-12-06 11:22 ET — status todo → in_progress; agent backend-portfolio assigned. Claimed for execution
- 2026-12-06 11:38 ET — status in_progress → done; cleared agent backend-portfolio (started 2026-12-06 11:22). Merged 2a29d5a: _discover_epic_dirs prunes nested sub-projects and examples/fixtures while preserving explicit streams and --repo examples/showcase-demo

## Remaining

Fix `_discover_epic_dirs()` in `framework/streams.py` and add regression tests in `tests/test_stream_autodiscovery.py`.
