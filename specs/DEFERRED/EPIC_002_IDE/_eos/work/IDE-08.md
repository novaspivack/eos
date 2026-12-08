---
id: IDE-08
title: "EOS Cloud & Enterprise Commercial Edition (Hosted Control Plane, Org Governance, Compliance Audit Packs, AI FinOps & Managed Connectors)"
stage: IDE
lane: null
gate: null
status: deferred
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, commercial, enterprise, cloud, governance, compliance, finops]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-08 — EOS Cloud & Enterprise Commercial Edition (Hosted Control Plane, Org Governance, Compliance Audit Packs, AI FinOps & Managed Connectors)

## Scope

Future commercial & enterprise product horizon built cleanly alongside the 100% free, zero-dependency **AGPL-3.0** local/Git EOS core (paired with dual-licensing and `CLA.md`):

### Candidate Open-Core Boundary (Proposed — Not Yet Decided)

> **Status: Undecided / Candidate Option.** No final commercial vs. open-source boundary has been locked yet. The split below is a candidate baseline for future Project Owner decision (final placement of individual capabilities across `IDE-12`–`IDE-20` remains open):

- **Candidate Free & Open-Source Layer (AGPL-3.0 — Developer DX & Viral Distribution):**
  - Core local/Git EOS engine, single-repo Dashboard (14 languages + RTL), `epic.py verify` SHA-256 receipts, `stale --strict`, local `stdio` MCP server, formal Lean 4 / TLA+ safety kernel, plus candidate open-source placement for single-repo developer/viral capabilities (`IDE-12`–`IDE-20`: local privacy/dirty-diff guardrails, 10-second `eos init` & single-repo `eos replay`, `eos top` local TUI & single-repo FinOps, native local worktrees & `eos rewind`, single-repo `Verified by EOS` GitHub PR Proof Packets, open IDE/CLI/cloud-agent adapters, and opt-in local `eos dispatch` / Cross-Model Skeptic gate).
  - *Candidate rationale:* Maximizes organic developer adoption and viral distribution while AGPL-3.0 prevents proprietary cloud forks; specific features may still be placed in the commercial tier if decided later.
- **Candidate Commercial & Enterprise Layer (Paid SaaS, Self-Hosted Enterprise License, or OEM Rights):**
  1. **Hosted Real-Time EOS Cloud Control Plane & Distributed Multi-VM Locking:**
     - Always-on hosted EOS Dashboard & multi-repo Portfolio Control Plane (100s–1,000s of repos, org-wide live Subway Map, zero localhost setup) with sub-second distributed cloud locking across 50–500+ concurrent cloud VMs, bots, and developers.
     - Hosted 1-tap mobile, Slack, and Microsoft Teams Tier-3 approval inbox and managed zero-port webhook intake endpoints.
  2. **Org-Wide Governance, Policy Enforcement & Identity:**
     - Enterprise SSO / SAML / OIDC / Okta / SCIM identity provisioning, centrally pushed Master Policy ceilings (`~/.eos/master_policy.yaml` equivalents) across developer laptops and CI runners, mandatory org-wide `Verified by EOS` branch-protection policies, and centralized RBAC / instant key revocation.
  3. **Regulated AI Compliance & Cryptographic Audit Packs:**
     - Exportable, tamper-evident compliance packs with long-term retention for **SOC 2, ISO 27001, HIPAA, DoD/defense, and the EU AI Act** binding cryptographic evidence hashes, `epic.py verify` receipts, cross-model skeptic attestations, append-only decisions, and attributed human approval trails.
  4. **Cross-Org AI FinOps & ROI Warehouse:**
     - Organization-wide cost-per-verified-card, token, rework, and model-ROI warehouse across Gemini, Claude, OpenAI, Grok, Devin ACUs, and local models with department-level budget caps, chargebacks, and automated circuit breakers.
  5. **Managed Remote HTTP/SSE MCP Gateway, OAuth Connectors & Ephemeral Cloud Sandboxes:**
     - Org-scoped remote HTTP/SSE MCP gateway tied to enterprise SSO/RBAC, managed OAuth connectors for Jira Enterprise, Linear, Salesforce, ServiceNow, Datadog, Sentry, and Snowflake, plus zero-setup ephemeral cloud OCI sandboxes.
  6. **Commercial OEM & Platform Embedding Licenses:**
     - Non-AGPL commercial OEM licenses (or exclusive commercial rights agreements) enabling AI coding platforms, cloud agent vendors, and enterprise DevOps vendors to embed or host modified EOS runtimes inside proprietary commercial products.

## Acceptance

- Revisit trigger: commercial/enterprise demand, inbound licensing/OEM inquiries, or dedicated commercial-platform roadmap kickoff.
- Final open-source (AGPL-3.0) vs. commercial boundary requires an explicit Project Owner decision (`DECISIONS.md`) before commercial packaging begins; the AGPL-3.0 local, offline-first, zero-dependency Git core remains free and self-contained.

## Key facts

- Dual-licensing foundation (`LICENSE` verbatim GNU AGPL-3.0 + `CLA.md` + `CONTRIBUTING.md` + `.github/PULL_REQUEST_TEMPLATE.md`) established in EOS `v1.2.0`.
- Open-core vs. commercial packaging boundary across `IDE-12`–`IDE-20` is currently a **candidate proposal (undecided)** pending Project Owner ruling after design crucibles.

## History

- 2026-12-08 01:53 ET — created (deferred) per founder directive `MSG-20261208-055422-b2f8f7`.
- 2026-12-08 18:13 ET — updated with a **candidate (undecided)** Open-Core AGPL-3.0 vs. Commercial/Enterprise & OEM boundary proposal across `IDE-12`–`IDE-20` for future Project Owner decision.

## Remaining

- Project Owner decision required on the final open-source (AGPL-3.0) vs. commercial boundary once `IDE-15`–`IDE-20` design crucibles complete.
- Deferred until commercial/enterprise product roadmap is prioritized.
