---
id: BUG-05
title: "FinOps shows /bin/zsh.0000 Explicit, RELEASE stage, and antigravity/unknown with no Antigravity transcript cost ingestion"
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
owns_paths: ["framework/eos_finops.py", "framework/eos_finops_parsers.py", "framework/epic.py", "framework/site_assets/app.js", "framework/site_assets/i18n/locales.json"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_034_P10/evidence/verify-BUG-05.log"]
evidence_hashes: {"specs/EPIC_034_P10/evidence/verify-BUG-05.log": "sha256:3f8e3b3117d709501c9a7cf505fe34c9f0c8c0f984e327331a76f2e7de773746"}
tags: [bug, v1.10.1, finops, dashboard, cost, telemetry]
created: "2026-12-11"
created_by: owner
updated: "2026-12-11"
---

# BUG-05 — FinOps shows /bin/zsh.0000 Explicit, RELEASE stage, and antigravity/unknown with no Antigravity transcript cost ingestion

## Scope

Fix FinOps showing blank//bin/zsh.0000 costs, RELEASE stage, and antigravity/unknown across repos: (1) pass actual card stage (not literal release/reclaim) in _record_lifecycle_usage_marker and ignore legacy RELEASE/RECLAIM stage overrides in eos_finops.py when card stage is known; (2) stop stamping 0-token lifecycle markers as cost_source=explicit (/bin/zsh.0000) and surface unmetered telemetry honestly in FinOps leaderboard & UI (— / No telemetry + 1-line ingest hint) instead of fake /bin/zsh.0000 Explicit; (3) add Gemini 4 / Claude 5.5 / effort-suffix pricing resolution in DEFAULT_PRICING_FALLBACK and propagate known writer_model on release markers; (4) add bounded read-only Antigravity brain transcript.jsonl ingestion in eos_finops_parsers.py (model, input/output/cache tokens, repo-path matching, zero prompt text stored) so eos usage ingest captures real Antigravity costs.

## Acceptance

1. Stage Cycle Breakdown attributes verified cards to real card stages (S1/S2/BUG/etc.), never RELEASE/RECLAIM. 2. Zero-token lifecycle markers are marked unattributed/unmetered rather than explicit /bin/zsh.0000, and Dashboard FinOps displays unmetered state clearly with an actionable ingest hint (all 14 locales synced). 3. DEFAULT_PRICING_FALLBACK resolves current Gemini/Claude/GPT models including effort suffixes (-high/-medium/-low/-xhigh). 4. eos_finops_parsers.py ingests Antigravity ~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl read-only & metric-only with repo matching, deduplication, and regression tests.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-11 18:50 ET — created (todo).
- 2026-12-11 19:44 ET — status todo → in_progress; agent coordinator assigned. Claimed for execution
- 2026-12-11 19:45 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v1101_finops_multi_ide.py`: PASS (exit 0, 4.528s), receipt specs/EPIC_034_P10/evidence/verify-BUG-05.log [sha256:3f8e3b3117d7].
- 2026-12-11 19:45 ET — status in_progress → done; cleared agent coordinator (started 2026-12-11 19:44). Verified in full 2775-test suite and Cold Cross-Model @verifier Round-2 PASS (0 P0, 0 P1, 0 P2) on 8123822.

## Remaining

<What is left; 'none' when done.>
