# Autopilot v2.2 Hardening, Status Reporting, Remote CAS Leases & /cns-autopilot — Plan

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file. Sequencing is dependency order (`depends_on` on the cards) unless a fixed time below says otherwise.

## Stages

- **Stage S1 — Surgical Patch Fixes (`BUG-001`..`BUG-006`, `v2.0.x` / `v2.1.x`):** Small `< ~150 LOC` fixes for cross-epic worktree & `card_uid` collisions, `claim_card` / `dispatch_multi_wave` / `JOURNAL_PHASES` breaker bugs, `cns_yaml_fallback` multi-line quoted scalars, runner non-interactive edit flags, `technical_writer` + `L1`/`L3` persona envelope friction, and `kill-switch clear` / topbar pill / doc drift cleanup. Entry: Triage verdict `AUTOPILOT_READINESS_VERDICT.md` approved. Exit: Gate `G1-PATCHES-VERIFIED`.
- **Stage S2 — Dedicated `v2.2.0` Feature Capabilities (`S2-01`..`S2-05`):** Periodic Status Reports & `cns_autopilot_report` MCP; 4-Tier Escalation Matrix, idle-stdout detector, persistent quarantine, consecutive failure fuse & session cost caps; Remote Git CAS Lease + `.cns-board/` wave sync + Option-1 epic-scoped multi-Autopilot + loopback LLM proxy; Lean 4 & TLA+ `/swarm` authority gate + supervisor bridge; `/cns-autopilot` 18th skill, Autonomy Ladder docs, and 14-locale Dashboard Status/Orchestration UI. Entry: `G1-PATCHES-VERIFIED` (or parallel after Project Owner go-ahead on `AUTOPILOT_READINESS_VERDICT.md` decisions). Exit: Gate `G2-AP2-IMPLEMENTED`.
- **Stage S3 — Full Verification, Formal Proofs & Release Gate (`S3-01`):** End-to-end deterministic + scale + capped live verification, Lean 4 `lake build` (`0 sorry`) & TLC (`Fixed`/`Buggy`), 14-locale i18n & Light/Dark/RTL browser QA, `check_cns_invariants.py`, `audit-public`, and Cold-Eye/Align `@verifier` (`0 P0/P1/P2`). Entry: `G2-AP2-IMPLEMENTED`. Exit: Gate `G3-AP2-VERIFIED`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| **G1-PATCHES-VERIFIED** | All `BUG-001`..`BUG-006` surgical fixes implemented, covered by targeted pytest + `examples/advanced-test-lab/run_lab.py` (including stock Python without PyYAML), and verified clean with zero regressions. | `BUG-001`, `BUG-002`, `BUG-003`, `BUG-004`, `BUG-005`, `BUG-006` |
| **G2-AP2-IMPLEMENTED** | All 5 `v2.2.0` feature streams (`S2-01`..`S2-05`) implemented across CLI, MCP, watchdog, remote leases, formal specs, IDE plugins, Dashboard 14-locale UI, and living docs/knowledge base. | `S2-01`, `S2-02`, `S2-03`, `S2-04`, `S2-05` |
| **G3-AP2-VERIFIED** | Full pytest suite, Lean 4 `lake build`, TLC model checks, `scripts/check_cns_invariants.py`, `epic.py validate --strict`, `audit-public`, and Cold-Eye Read-Only `@verifier` pass (`0 P0/P1/P2`). | `S3-01` |

## Streams (optional)

| Stream | Scope (cards or stages) | Entry | Exit |
|---|---|---|---|
| **patch-fixes** | `BUG-001`..`BUG-006` | Triage approved | `G1-PATCHES-VERIFIED` |
| **reporting-and-breakers** | `S2-01`, `S2-02` | `G1-PATCHES-VERIFIED` | `G2-AP2-IMPLEMENTED` |
| **multi-user-and-swarm** | `S2-03`, `S2-04` | `G1-PATCHES-VERIFIED` | `G2-AP2-IMPLEMENTED` |
| **ux-and-discoverability** | `S2-05` | `G1-PATCHES-VERIFIED` | `G2-AP2-IMPLEMENTED` |
| **release-assurance** | `S3-01` | `G2-AP2-IMPLEMENTED` | `G3-AP2-VERIFIED` |

## Fixed times (the only times in this plan)

<!-- External deadlines and fixed commitments (submission windows, review dates, public-release dates Project Owner has approved). `epic.py state` lists the upcoming dated rows in STATE.md; put the date in the Time column ("Mon Oct 12, 09:30 ET" or "2026-10-12"). Mark a row finished by writing **Done** in its Time cell (it then drops out of the generated "Next fixed times" list) and keep it for the record. Fixed times for this epic are rows here, not prose elsewhere. -->

| Item | Time | Rule |
|---|---|---|
