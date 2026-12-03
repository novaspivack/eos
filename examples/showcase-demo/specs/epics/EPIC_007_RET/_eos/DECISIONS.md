# Retry Policies, Backoff & Dead-Letter Queues — Decisions

Append-only architectural rulings for `EPIC_007_RET`.

## D-20260921-01 — Full-jitter exponential backoff as universal default

- **date/time (ET):** 2026-09-21 11:10
- **by:** Maintainer Council
- **decision:** Default all transient step retries to full-jitter exponential backoff capped at 5 minutes.
- **verbatim:** none recorded
- **rationale:** Prevents retry storms against upstream model providers and databases during brownouts.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 007_001_RET_BACKOFF §1

## D-20260923-02 — Separate poison-pill schema errors from retryable faults

- **date/time (ET):** 2026-09-23 11:22
- **by:** tomas-silva
- **decision:** Route deterministic validation and 4xx contract failures directly to DLQ without wasting retries.
- **verbatim:** none recorded
- **rationale:** Preserves budget and surfaces schema regressions immediately.
- **supersedes:** []
- **source:** 007_001_RET_BACKOFF §1
