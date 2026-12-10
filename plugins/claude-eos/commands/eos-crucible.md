---
description: Run EOS multi-angle Adversarial Crucible — parallel read-only specialist review, Round-2 cross-examination, durable cards, and numbered decisions.
---

# /eos-crucible — Multi-Angle Adversarial Crucible

Target design/epic/question: `$ARGUMENTS`

1. **Round 1 — Parallel read-only specialist review** grounded in live repository code/docs (strictly citing `path:line`):
   - **Architecture & Systems:** state ownership, coupling, failure modes, scaling, integration seams.
   - **Red-Team Security (defensive static/design analysis only):** trust boundaries, auth/CSRF, path containment, prompt-injection fencing, secret/PII hygiene.
   - **UX, Product & Governance (`/office-hours` premise check):** user friction, premise validity (is this solving the real bottleneck or over-building?), progressive disclosure, backwards compatibility, EOS rule/policy alignment.
2. **Round 2 — Cross-examination:** Resolve contradictions across lenses and trace integration ripples across `specs/`, `_eos/DECISIONS.md`, and sibling surfaces.
3. **Persist & escalate:** Record resolved contracts in specs / append-only `_eos/DECISIONS.md`, create scoped work cards (`epic.py new ... --template crucible`) + `epic.py render --epic <EPIC_DIR>`, and list genuine unresolved human tradeoffs under a numbered `## Decisions for you` section with recommendations.
