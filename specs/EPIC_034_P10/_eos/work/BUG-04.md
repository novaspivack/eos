---
id: BUG-04
title: "Default <1s fast-file across all streams, epic.py bug parity, cross-repo auto-route & fast_filed triage stamp"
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
owns_paths: ["framework/epic.py", "framework/eos_backlog.py", "framework/eos_hygiene.py", "framework/site_assets/app.js", "framework/site_assets/i18n/locales.json", "plugins/antigravity-eos/rules/AGENTS.md", "plugins/antigravity-eos/skills/eos-bug/SKILL.md", "plugins/antigravity-eos/skills/eos-card/SKILL.md", "framework/EOS_AGENT_RULES.md"]
claim_epoch: 1
depends_on: []
decisions: []
spec: []
evidence: ["specs/EPIC_034_P10/evidence/verify-BUG-04.log"]
evidence_hashes: {"specs/EPIC_034_P10/evidence/verify-BUG-04.log": "sha256:e42a1a70d40bc8f8089c8a46d1853a7375dffa218fa1cadad6a09d6366a253c6"}
tags: [bug, v1.10.1, fast-path, cli, ux]
created: "2026-12-11"
created_by: owner
updated: "2026-12-11"
---

# BUG-04 — Default <1s fast-file across all streams, epic.py bug parity, cross-repo auto-route & fast_filed triage stamp

## Scope

Upgrade epic.py bug to full fast-path parity with epic.py card (optional --epic auto-routing to active epic or default triage inbox / --private stream without ever silently picking a status: complete epic unless explicitly passed, --repo, --private, --batch-json, --acceptance, --render-validate default ON, --json); make fast-file default across ALL streams on card/new/bug; stamp fast_filed: true (and source_repo: when cross-repo) on quick-dropped cards lacking full spec/acceptance and clear cleanly on promote or triage completion (--mark-triaged / acceptance filled); surface Fast-filed · Needs Triage in backlog hygiene, promote, /eos-plan, and Dashboard Card Inspector (all 14 locales); document 1-line cross-repo eos bug/card --repo commands in plugin rules/skills and EOS_AGENT_RULES.md.

## Acceptance

1. epic.py bug has full fast-path parity with card/new and never silently picks a complete epic when --epic is omitted. 2. card/new/bug default to <1s fast-file across all streams, stamping fast_filed: true (and source_repo: when cross-repo) when acceptance/spec are omitted and clearing on promote or triage completion. 3. backlog hygiene, promote, /eos-plan, and Dashboard Card Inspector (14 locales synced) surface fast_filed cards cleanly. 4. Universal 1-line cross-repo commands are documented within rule byte budgets and CLI/cross-repo regression tests pass.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-11 17:35 ET — created (todo).
- 2026-12-11 19:44 ET — status todo → in_progress; agent coordinator assigned. Claimed for execution
- 2026-12-11 19:44 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v1101_fast_file_and_bug_parity.py`: PASS (exit 0, 23.293s), receipt specs/EPIC_034_P10/evidence/verify-BUG-04.log [sha256:e42a1a70d40b].
- 2026-12-11 19:44 ET — status in_progress → done; cleared agent coordinator (started 2026-12-11 19:44). Verified in full 2775-test suite and Cold Cross-Model @verifier Round-2 PASS (0 P0, 0 P1, 0 P2) on 8123822.

## Remaining

<What is left; 'none' when done.>
