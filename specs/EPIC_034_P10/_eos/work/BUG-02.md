---
id: BUG-02
title: "Antigravity PreToolUse hook eos_card_guard.py returns {} on allow, blocking all write_file calls"
kind: bug
severity: P1
stage: BUG
lane: null
gate: null
status: done
owner: null
completed_by: coordinator
skeptic_by: verifier
writer_tool: antigravity
cross_model_attestation: transcript_corroborated
session_tool: antigravity
session_id: "1755de18-b7be-421b-af5d-7c26fcacef5d"
owns_paths: ["plugins/antigravity-eos/hooks/eos_card_guard.py", "plugins/antigravity-eos/hooks/hooks.json"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_034_P10/evidence/verify-BUG-02.log"]
evidence_hashes: {"specs/EPIC_034_P10/evidence/verify-BUG-02.log": "sha256:12f6bc05138e70cf8adcd838392b2df65bd6e7ebc50d0e280daa8ff3b26f4f1c"}
tags: [bug, v1.10.1, plugin, hooks, antigravity]
created: "2026-12-11"
created_by: owner
updated: "2026-12-11"
---

# BUG-02 — Antigravity PreToolUse hook eos_card_guard.py returns {} on allow, blocking all write_file calls

## Scope

Repro: With EOS v1.10.0 Antigravity plugin installed (~/.gemini/config/plugins/eos/hooks/eos_card_guard.py), invoke write_file on any normal source file (e.g. apps/web/src/foo.ts, NOT _eos/EPIC.md or _eos/work/*.md). Expected: Hook allows non-_eos writes cleanly. Actual: Antigravity's PreToolUse hook runner treats an empty JSON object '{}' output on stdout as DENY (blocking EVERY write_file tool call across the workspace). Root cause: eos_card_guard.py prints '{}' on allow instead of the explicit Antigravity PreToolUse allow response (or empty stdout/exit 0 per Antigravity hook protocol). Fix for v1.10.1: Verify Antigravity PreToolUse allow contract, return explicit allow (or zero-output exit 0 if required), and add regression test covering allowed non-_eos write_file vs blocked _eos/work/*.md write_file.

## Acceptance

1. Fix `plugins/antigravity-eos/hooks/eos_card_guard.py` (and `plugins/antigravity-eos/hooks.json` if needed) so allowed writes on Antigravity payloads return the exact Antigravity `PreToolUse` allow response (`{"decision": "allow"}`, NOT `{}`), while still cleanly denying raw `write_file`/`write_to_file`/`create_file` to `_eos/EPIC.md` and `_eos/work/*.md` AND preserving Claude Code / Cursor hook compatibility.
2. Add strict regression tests covering Antigravity & Claude/Cursor payloads on both allowed normal files (and temp/test files / edit tools) and blocked `_eos/` card/epic paths.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-11 17:23 ET — created (todo).
- 2026-12-11 19:44 ET — status todo → in_progress; agent coordinator assigned. Claimed for execution
- 2026-12-11 19:44 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v1101_perf_and_hook_fixes.py -k guard`: PASS (exit 0, 2.381s), receipt specs/EPIC_034_P10/evidence/verify-BUG-02.log [sha256:12f6bc05138e].
- 2026-12-11 19:44 ET — status in_progress → done; cleared agent coordinator (started 2026-12-11 19:44). Verified in full 2775-test suite and Cold Cross-Model @verifier Round-2 PASS (0 P0, 0 P1, 0 P2) on 8123822.

## Remaining

<What is left; 'none' when done.>
