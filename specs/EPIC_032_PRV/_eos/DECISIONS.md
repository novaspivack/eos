# EOS v1.9.3 — Posture-Aware Defensive Privacy, Publication Audit & Fast-Path Carding — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the seven fields below. Record a decision here before or with the chat reply that announces it. Never edit or remove an entry; to change one, append a new entry with `Supersedes: D-...` (`epic.py validate` checks this against git).

```markdown
## D-YYYYMMDD-NN — Short title that names the decision

- **date/time (ET):** YYYY-MM-DD HH:MM
- **by:** Project Owner | Orchestrator | <agent id>
- **decision:** What was decided, in full.
- **verbatim:** Project Owner's exact words, or `none recorded`.
- **rationale:** Why.
- **supersedes:** [] or D-YYYYMMDD-NN
- **source:** Where it came from (chat time, spec section, evidence file).
```

## D-20261210-01 — Ship Posture-Aware Defensive Privacy, 5-Plane Publication Audit, Fast-Path Carding & Lightweight Context-Budget Ratchet as EOS v1.9.3

- **date/time (ET):** 2026-12-10 17:31
- **by:** Project Owner
- **decision:** Execute and ship EOS v1.9.3 (EPIC_032_PRV) implementing the 4 Repo Postures x 4 Storage Tiers x 4 Policy Layers architecture, out-of-band human pins and TOCTOU exceptions, Confidential-Split (PRIV-06), all 8 discovered v1.9.2 privacy-seam fixes, 1-command fast-path card creation with stdlib YAML resilience, 5-plane offline eos audit-public, Lean 4 VisibilityExceptionGateMatrix (384 states) + updated PublicExportFilterMatrix, seeded chaos fuzzing, lightweight always-on context-budget CI ratchet, 14-language Dashboard UI, full docs/handbooks/i18n sync, and Release Playbook Gates 0-6.
- **verbatim:** Execute and ship EOS v1.9.3 (EPIC_032_PRV) end-to-end through all mandatory docs/RELEASE_PLAYBOOK.md Gates 0-6
- **rationale:** Unifies privacy posture across all EOS repository archetypes without breaking private shared company CRM/Knowledge Factory workflows while eliminating card-creation friction and pre-publication history leak blindspots.
- **supersedes:** []
- **standing:** true
- **source:** Launch authorization (2026-12-10 17:31 ET) and 032_000_PRV_MASTER_ORCHESTRATION.md.
