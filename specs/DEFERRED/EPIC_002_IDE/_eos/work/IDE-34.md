---
id: IDE-34
title: "No Auto-Push Policy Standard (push_on_release Mode, RL-10 Contradiction Linter, EOS_AGENT_RULES Sync & Advisory eos guard Check)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_033_GOV/S1-03"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, git-safety, push-policy, rules-lint, guard, v1.10.0]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-34 — No Auto-Push Policy Standard (push_on_release Mode, RL-10 Contradiction Linter, EOS_AGENT_RULES Sync & Advisory eos guard Check)

## Scope

Productize the no-auto-push multi-agent safety discipline across EOS: (1) standardize 3-tier push_policy semantics (default no_push; new push_on_release for release-gated repos; narrowed push_on_complete meaning authorized epic/wave orchestrator at exit gate only, never leaf-agent auto-push) and ensure eos_remote_transport.py / AutoPrGateMatrix.lean fail closed on push_on_release; (2) add explicit Commit Freely, Push Only Under Authorized Gate guidance to instructions/EOS_AGENT_RULES.md, instructions/AGENTS.example.md, and handbooks (updating legacy push_on_complete examples); (3) add RL-10 in framework/eos_rules_lint.py flagging repo or global instruction prose directing agents to auto-push every verified unit when push_policy is no_push or push_on_release; (4) add an advisory eos_guard warning on git push when push_policy denies autonomous pushes.

## Acceptance

eos_repo_config.yaml supports no_push (default), push_on_release, and narrowed push_on_complete with Lean 4 AutoPrGateMatrix.lean verified fail-closed; RL-10 detects auto-push prose vs push_policy contradictions with positive/negative/valid-pass tests; EOS_AGENT_RULES.md, AGENTS.example.md, and handbooks reflect the policy cleanly; eos guard emits advisory warning on unapproved push under no_push/push_on_release.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-10 21:31 ET — created (deferred).
- 2026-12-10 22:01 ET — status deferred → moved. Promoted into EOS v1.9.4 Option A Governance & Ergonomics Patch (EPIC_033_GOV/S1-03 per D-20261210-01)

## Remaining

<What is left; 'none' when done.>
