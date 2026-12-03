# Reliability, Chaos Testing & Bug Triage — Decisions

## D-20261111-01 — First-class Git-native bug cards with P0–P3 SLA

- **date/time (ET):** 2026-11-11 09:45
- **by:** Maintainer Council
- **decision:** Track all production and staging defects as kind: bug cards with severity P0–P3 directly in EOS.
- **verbatim:** none recorded
- **rationale:** Unifies bug triage, dependency blocking, and agent claiming inside one queue.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 013_001_REL_BUG_SLA §1

## D-20261119-02 — Mandatory 4-hour soak test before minor releases

- **date/time (ET):** 2026-11-19 15:10
- **by:** elena-kovacs
- **decision:** Gate every minor Meridian release on a 4-hour 5,000-workflow/min chaos soak run with bounded RSS.
- **verbatim:** none recorded
- **rationale:** Catches slow file-descriptor and connection-pool leaks missed by short CI runs.
- **supersedes:** []
- **source:** 013_002_REL_CHAOS_PLAYBOOK §2
