---
id: BUG-01
title: "O(N^2) per-event usage_ledger.json rewrite during eos usage ingest"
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
writer_tool: antigravity
cross_model_attestation: transcript_corroborated
session_tool: antigravity
session_id: "1755de18-b7be-421b-af5d-7c26fcacef5d"
owns_paths: ["framework/eos_device.py", "framework/eos_finops.py", "framework/eos_finops_parsers.py", "framework/epic.py", "tests/test_v1102_batched_usage_ingest.py"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_035_P12/evidence/verify-BUG-01.log"]
evidence_hashes: {"specs/EPIC_035_P12/evidence/verify-BUG-01.log": "sha256:8fcfb1bae336a9d4b67d20b8fddda29aab7a18b1d338e0f7381e19d65835be57"}
tags: [bug, v1.10.2, finops, perf]
created: "2026-12-11"
created_by: owner
updated: "2026-12-11"
---

# BUG-01 — O(N^2) per-event usage_ledger.json rewrite during eos usage ingest

## Scope

Replace O(N^2) per-event load/serialize/atomic-write of .eos-local/usage_ledger.json (and per-event finops_rollup.json fingerprint reads) inside ingest_local_sessions() with O(N) single-lock record_usage_events_batch(), add --since-hours CLI alias on epic.py usage ingest, skip stale files by mtime before reading when cutoff_epoch is set, and add a high-volume benchmark + regression test.

## Acceptance

1. eos_device.record_usage_events_batch() writes usage_ledger.json and archives pruned events in a single locked pass with O(1) fingerprint set lookup. 2. eos_finops_parsers.ingest_local_sessions() batches all ingested events across claude, codex, antigravity, and opencode (1 ledger write per run, 0 writes on dry-run or 0 events). 3. epic.py usage ingest accepts both --since and --since-hours, and skips files older than cutoff_epoch by mtime. 4. Regression & 2000-event timing test proves <2s execution and identical dedup/rollup/0600 behavior.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-11 20:52 ET — created (todo).
- 2026-12-11 21:04 ET — status todo → in_progress; agent coordinator assigned. Claimed for execution
- 2026-12-11 21:25 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v1102_batched_usage_ingest.py tests/test_v1101_finops_multi_ide.py tests/test_finops_ledger.py tests/test_finops_parsers.py tests/test_finops_otlp_v160.py tests/test_device_capacity.py tests/test_readme_and_quickstart.py`: PASS (exit 0, 17.46s), receipt specs/EPIC_035_P12/evidence/verify-BUG-01.log [sha256:8fcfb1bae336].
- 2026-12-11 21:25 ET — status in_progress → done; cleared agent coordinator (started 2026-12-11 21:04). Shipped O(N) batched usage ledger ingestion (record_usage_events_batch), direct batch acus preservation, bounded _cap_warnings with exact total_warnings, os.stat+os.walk(onerror=) unreadable-root resilience, --since-hours CLI alias, and gpt-6/codex-auto starter fallback pricing. Cold cross-model @verifier-p12 (gemini-4-neon-high) Round-2 VERDICT: PASS (0 P0, 0 P1, 0 P2) on 4db52da.

## Remaining

<What is left; 'none' when done.>
