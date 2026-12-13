---
name: cns-crucible
description: Run SwarmCNS multi-angle Adversarial Crucible — parallel read-only specialist review, Round-2 cross-examination, durable cards, and numbered decisions.
license: Apache-2.0
---

# /cns-crucible — Multi-Angle Adversarial Crucible

Stress-test an architecture, design, security boundary, or major epic before locking implementation.

## 1. Round 1 — Parallel Read-Only Specialist Review

Run 3 focused read-only lenses grounded in live repository files (strictly citing `path:line`):
1. **Architecture & Systems:** state ownership, coupling, failure modes, scaling, and integration seams.
2. **Red-Team Security (Strictly Defensive):** trust boundaries, auth/CSRF, path containment, prompt-injection fencing, and secret/PII exposure (static analysis only; never generate live exploits).
3. **UX, Product & Governance (`/office-hours` premise check):** user friction, premise validity (is this solving the real bottleneck or over-building?), progressive disclosure, backwards compatibility, and SwarmCNS rule/policy alignment.

## 2. Round 2 — Cross-Examination

Synthesize disagreements across the 3 lenses, eliminate contradictions, and check ripple impacts against `specs/`, `_cns/DECISIONS.md`, and sibling surfaces.

## 3. Persist Durable Spec, Cards & Decisions

- Record resolved contracts in the owning spec / `_cns/DECISIONS.md` (append-only) and create scoped work cards (`epic.py new ... --template crucible` or follow-on cards) + `epic.py render --epic <EPIC_DIR>`.
- Surface only true unresolved human judgment calls in a numbered `## Decisions for you` section with clear recommendations.
