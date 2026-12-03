# Reliability, Chaos Testing & Bug Triage — Plan

Stages, gates, and fixed milestones. Individual tasks live in `_eos/work/<ID>.md`.

## Stages

| Stage | Goal | Exit Gate |
| --- | --- | --- |
| BUG | First-class defect triage & hotfixes | G-REL-2 |
| S1 | Chaos harness & regression instrumentation | G-REL-1 |
| S2 | Release soak certification | G-REL-2 |

## Gates

| Gate | Exit Condition | Cards |
| --- | --- | --- |
| G-REL-1 | Historical P0/P1 defects resolved with regression tests | BUG-01, BUG-02, BUG-03, S1-01 |
| G-REL-2 | Active P0/P1 bug queue cleared & soak harness green | BUG-04, BUG-05, BUG-06, BUG-07, S1-02, S2-01 |

## Fixed times

| Item | Time | Rule |
| --- | --- | --- |
| Release readiness review | **Done** | Sign-off by Maintainer Council |
