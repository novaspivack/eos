---
id: BUG-01
title: "v1.10.0 site serve hangs on first GET after upgrade (sync check_post_upgrade_notice -> O(N^2) check_privacy scan)"
kind: bug
severity: P0
stage: BUG
lane: null
gate: null
status: done
priority: 1000
owner: null
completed_by: coordinator
skeptic_by: verifier
owns_paths: ["framework/eos_privacy.py", "framework/eos_doctor.py", "framework/streams.py", "framework/eos_site.py"]
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_034_P10/evidence/verify-BUG-01.log"]
evidence_hashes: {"specs/EPIC_034_P10/evidence/verify-BUG-01.log": "sha256:31cbc4c9f5217a6176ef4446e10afd7cb3566f24a2b0c48563e4f4b91cdad3c3"}
tags: [bug, v1.10.1, dashboard, perf, doctor, privacy]
created: "2026-12-11"
created_by: owner
updated: "2026-12-11"
---

# BUG-01 — v1.10.0 site serve hangs on first GET after upgrade (sync check_post_upgrade_notice -> O(N^2) check_privacy scan)

## Scope

Repro: Upgrade a multi-epic repo (e.g. 90+ epics) to EOS v1.10.0 and run 'epic.py site serve' before acknowledging the post-upgrade check. Expected: http://127.0.0.1:8765/ loads in <3s. Actual: Chrome spins indefinitely on a blank gray page (~9+ minutes), and 'epic.py doctor --ack' also blocks for minutes. Root cause: (1) eos_site.py -> streams.py:4290 calls eos_doctor.check_post_upgrade_notice() synchronously under build_lock on GET /; (2) when .eos-local/last_seen_eos_version.json != 1.10.0, check_post_upgrade_notice() runs run_doctor() -> eos_privacy.check_privacy(strict=True); (3) eos_privacy.py:933-974 _resolve_stream_for_epic() re-resolves _stream_paths() inside a nested per-epic loop (O(epics * files)). Fix for v1.10.1: (a) memoize _stream_paths() once per check_privacy() call; (b) never block GET / in site serve with synchronous run_doctor() (compute asynchronously / separate /api/doctor/notice endpoint); (c) let 'epic.py doctor --ack' stamp last_seen_eos_version.json fast without forcing a full slow scan.

## Acceptance

1. Memoize `_stream_paths()` once per `check_privacy()` call in `framework/eos_privacy.py` (`O(N^2)` -> `O(N)` on 90+ epic repos).
2. Never block `GET /` under `build_lock` in `framework/eos_site.py` / `framework/streams.py` with synchronous `eos_doctor.check_post_upgrade_notice()` / `run_doctor()` — compute asynchronously or via a non-blocking endpoint so `GET /` returns in `< 3s` even on 100-epic repos after upgrade.
3. Make `epic.py doctor --ack` stamp `.eos-local/last_seen_eos_version.json` fast without forcing a full slow scan.
4. Add performance + non-blocking regression tests (including a 30+ epic synthetic repo timing test).

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-11 17:23 ET — created (todo).
- 2026-12-11 19:44 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v1101_perf_and_hook_fixes.py`: PASS (exit 0, 10.486s), receipt specs/EPIC_034_P10/evidence/verify-BUG-01.log [sha256:31cbc4c9f521].
- 2026-12-11 19:44 ET — status todo → done; cleared agent (none was recorded). Verified in full 2775-test suite and Cold Cross-Model @verifier Round-2 PASS (0 P0, 0 P1, 0 P2) on 8123822.

## Remaining

<What is left; 'none' when done.>
