# Context Graph & Shared Memory Bus — Decisions

Append-only architectural rulings for `EPIC_006_MEM`.

## D-20260909-01 — Content-addressed immutable artifact blobs on memory bus

- **date/time (ET):** 2026-09-09 11:10
- **by:** Maintainer Council
- **decision:** Store large agent artifacts by SHA-256 digest and pass lightweight typed references across DAG steps.
- **verbatim:** none recorded
- **rationale:** Prevents context-window bloat and keeps workflow event logs fast and compact.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 006_001_MEM_BUS §1

## D-20260911-02 — Explicit namespace ACLs on cross-agent memory reads

- **date/time (ET):** 2026-09-11 11:22
- **by:** mira-chen
- **decision:** Require every agent step to declare readable memory namespaces in its workflow manifest.
- **verbatim:** none recorded
- **rationale:** Guarantees deterministic replay and enforces least-privilege context sharing.
- **supersedes:** []
- **source:** 006_001_MEM_BUS §1
