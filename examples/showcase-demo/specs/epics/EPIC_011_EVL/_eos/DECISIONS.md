# Evaluation Harness & Replay Benchmarks — Decisions

Append-only architectural rulings for `EPIC_011_EVL`.

## D-20261106-01 — Block release promotion on >5% latency or accuracy regression

- **date/time (ET):** 2026-11-06 11:10
- **by:** Maintainer Council
- **decision:** Require CI benchmark runs to pass bootstrapped confidence bounds against the baseline ledger.
- **verbatim:** none recorded
- **rationale:** Catches silent prompt, planner, or serialization regressions before release.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 011_001_EVL_HARNESS §1

## D-20261108-02 — Record reproducible seed & model snapshot metadata on every eval

- **date/time (ET):** 2026-11-08 11:22
- **by:** priya-nair
- **decision:** Persist dataset digest, harness SHA, and provider version alongside every evaluation report.
- **verbatim:** none recorded
- **rationale:** Makes historical benchmark comparisons auditable months later.
- **supersedes:** []
- **source:** 011_001_EVL_HARNESS §1
