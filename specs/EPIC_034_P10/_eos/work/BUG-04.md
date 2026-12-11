---
id: BUG-04
title: "Default <1s fast-file across all streams, epic.py bug parity, cross-repo auto-route & fast_filed triage stamp"
kind: bug
severity: P1
stage: BUG
lane: null
gate: null
status: todo
owner: null
owns_paths: ["framework/epic.py", "framework/eos_backlog.py", "framework/eos_hygiene.py", "framework/site_assets/app.js", "framework/site_assets/i18n/locales.json", "plugins/antigravity-eos/rules/AGENTS.md", "plugins/antigravity-eos/skills/eos-bug/SKILL.md", "plugins/antigravity-eos/skills/eos-card/SKILL.md", "framework/EOS_AGENT_RULES.md"]
depends_on: []
decisions: []
spec: []
evidence: []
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

## Remaining

<What is left; 'none' when done.>
