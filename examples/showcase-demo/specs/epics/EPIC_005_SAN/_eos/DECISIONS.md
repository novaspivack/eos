# Sandboxed Tool Execution & Resource Quotas — Decisions

Append-only architectural rulings for `EPIC_005_SAN`.

## D-20260827-01 — Deny-by-default egress inside all tool sandboxes

- **date/time (ET):** 2026-08-27 11:10
- **by:** Maintainer Council
- **decision:** Block all outbound network connections from tool sandboxes unless explicitly allowlisted per tool.
- **verbatim:** none recorded
- **rationale:** Prevents prompt-injected agent steps from exfiltrating workspace tokens or internal metadata.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 005_001_SAN_ISOLATION §1

## D-20260829-02 — Structured secret-scrubbing filter on stdout/stderr artifacts

- **date/time (ET):** 2026-08-29 11:22
- **by:** Maintainer Council
- **decision:** Pass every captured tool stream through deterministic secret-pattern redaction before persistence.
- **verbatim:** none recorded
- **rationale:** Ensures API keys never land in event logs, traces, or shared memory buses.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 005_001_SAN_ISOLATION §1
