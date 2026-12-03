# Tenant Isolation, RBAC & Signed Audit Ledger — Decisions

Append-only architectural rulings for `EPIC_008_AUT`.

## D-20261003-01 — PostgreSQL RLS enforced on every tenant-scoped table

- **date/time (ET):** 2026-10-03 11:10
- **by:** Maintainer Council
- **decision:** Enable FORCE ROW LEVEL SECURITY with session-scoped tenant context on all multi-tenant tables.
- **verbatim:** none recorded
- **rationale:** Provides defense-in-depth so a missed WHERE clause can never leak cross-tenant rows.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 008_001_AUT_RBAC §1

## D-20261005-02 — Ed25519 daily root-hash anchoring for audit ledger

- **date/time (ET):** 2026-10-05 11:22
- **by:** elena-kovacs
- **decision:** Sign daily Merkle roots of administrative audit events with rotatable Ed25519 keys.
- **verbatim:** none recorded
- **rationale:** Enables external compliance verification without third-party SaaS lock-in.
- **supersedes:** []
- **source:** 008_001_AUT_RBAC §1
