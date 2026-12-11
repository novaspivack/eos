---
id: IDE-23
title: "Approved External Skill Catalog Discovery & Human-Gated SHA-256 Admission (Allowlisted Sources like anthropics/skills, Trap-Scan & Policy Sandbox)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_033_GOV/S1-05"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, skills, security, supply-chain, sha256, sandbox, catalog, post-v1.9.1]
created: "2026-12-09"
created_by: owner
updated: "2026-12-10"
---

# IDE-23 — Approved External Skill Catalog Discovery & Human-Gated SHA-256 Admission

## Scope

Extend Tier-1 Local IDE/User/Repo Skill Discovery (shipping in `EPIC_031_HRD` / `v1.9.1`) with an optional, strictly zero-trust **Tier-2 External Skill Catalog Pipeline** allowing agents to discover skills from explicitly user/org-approved libraries (e.g., `anthropics/skills`, `skills.sh`, or private org Git skill catalogs) without ever introducing supply-chain RCE or prompt-injection risks:

1. **Explicit Trusted Source Allowlist (Off by Default):**
   - Configured solely by humans in `eos_repo_config.yaml` or `~/.eos/master_policy.yaml` (`skills.trusted_catalogs: [...]`); agents can NEVER add or broaden trusted skill sources.
   - Zero network calls in core `framework/` — catalog fetches run strictly via explicit opt-in CLI/remote-transport (`eos_remote_transport` SSRF-guarded, pinned to exact Git commit SHAs, never floating branches).
2. **Quarantine → Trap-Scan → Policy Sandbox → Human / Mandated-Agent Admission:**
   - When an agent needs a missing capability (e.g., slide-deck generation, specialized domain workflow), it cannot silently fetch and execute an external skill. Instead it submits a **Quarantined Skill Proposal** (`epic.py skills propose`) recording source URL, exact commit SHA, `eos_skills.scan_skill_content()` trap-scan verdict, and `evaluate_skill_policy_sandbox_gate()` policy-conflict analysis (`allow_direct` | `allow_constrained` | `escalate_to_mandated_agent` | `escalate_to_human` | `deny_trap_or_constitution_violation`).
   - Only after explicit approval (human owner for non-delegable policy/external installs, or authorized Decision-Mandate Agent strictly within its approved mandate envelope) does EOS admit and **SHA-256-pin** the skill in `.eos-local/admitted_skills.json`.
   - `verify_admitted_skills()` re-hashes and re-scans every admitted skill before use, failing closed on any tamper or upstream drift.
3. **Dashboard Approval UI & 14-Language Localization:**
   - Surface quarantined external skill proposals in the Dashboard Approval / Governance panel with source SHA, trap-scan badge, conflicting-policy diff, and `[Approve Direct]` / `[Approve Constrained]` / `[Reject]` controls across all 14 locales.

## Acceptance

- Pure formalizable external-skill admission gate proved in Lean 4 (`0 sorry`, `0 axiom`): unapproved sources, unpinned refs, scan traps, and Constitution/Layer-1 conflicts unconditionally deny.
- Zero auto-install or auto-execution of external skills without explicit approval and SHA-256 pinning.
- Full unit, chaos, SSRF, and 14-language UI tests pass cleanly.

## Key facts

- Builds directly on `framework/eos_skills.py` (`v1.7.0`) and Tier-1 Policy-Sandboxed Local Skill Discovery (`EPIC_031_HRD` / `v1.9.1`).
- Kept cleanly deferred for post-`v1.9.1` so external catalog fetching receives a dedicated security crucible without rushing `v1.9.1`.

## History

- 2026-12-09 20:42 ET — created (deferred, post-`v1.9.1`) per owner guidance on safe approved external skill catalogs with policy sandboxing and human/mandated-agent approval.
- 2026-12-10 22:36 ET — status deferred → moved. Promoted into EOS v1.9.4 (EPIC_033_GOV/S1-05, S2-02, S3-02 per D-20261210-04, D-20261210-05)

## Remaining

- Run dedicated security crucible and promote into a post-`v1.9.1` epic once `EPIC_031_HRD` (`v1.9.1`) ships.
