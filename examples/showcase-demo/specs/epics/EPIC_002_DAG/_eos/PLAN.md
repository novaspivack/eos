# Deterministic DAG Scheduler & Topological Planner — Plan

Stages, gates, and fixed milestones. Individual tasks live in `_eos/work/<ID>.md`.

## Stages

| Stage | Goal | Exit Gate |
| --- | --- | --- |
| S1 | Core schemas & foundational primitives | G-DAG-1 |
| S2 | Runtime integration & operational controls | G-DAG-2 |
| S3 | Verification, benchmarks & release sign-off | G-DAG-3 |

## Gates

| Gate | Exit Condition | Cards |
| --- | --- | --- |
| G-DAG-1 | All cards assigned to G-DAG-1 verified with passing evidence. | S1-01, S1-02, S1-03 |
| G-DAG-2 | All cards assigned to G-DAG-2 verified with passing evidence. | S2-01, S2-02, S2-03 |
| G-DAG-3 | All cards assigned to G-DAG-3 verified with passing evidence. | S3-01, S3-02, S3-03 |

## Fixed times

| Item | Time | Rule |
| --- | --- | --- |
| Release readiness review | **Done** | Sign-off by Maintainer Council |
