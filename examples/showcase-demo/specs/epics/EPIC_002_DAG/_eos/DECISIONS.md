# Deterministic DAG Scheduler & Topological Planner — Decisions

Append-only architectural rulings for `EPIC_002_DAG`.

## D-20260719-01 — Lexicographic deterministic tie-breaking for ready steps

- **date/time (ET):** 2026-07-19 11:10
- **by:** Maintainer Council
- **decision:** Break equal-priority DAG scheduling ties strictly by (critical_depth DESC, step_id ASC).
- **verbatim:** none recorded
- **rationale:** Guarantees identical replay order across Linux and macOS workers.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 002_001_DAG_PLANNER §1

## D-20260721-02 — Reject dynamic cycle injection at compile time

- **date/time (ET):** 2026-07-21 11:22
- **by:** devon-okafor
- **decision:** Validate graph acyclicity before committing any workflow plan revision.
- **verbatim:** none recorded
- **rationale:** Prevents runaway runtime deadlocks in nested agent subgraphs.
- **supersedes:** []
- **source:** 002_001_DAG_PLANNER §1
