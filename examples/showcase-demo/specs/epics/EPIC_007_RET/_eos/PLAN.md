# Retry Policies, Backoff & Dead-Letter Queues — Plan

Stages, gates, and fixed milestones. Individual tasks live in `_eos/work/<ID>.md`.

## Stages

| Stage | Goal | Exit Gate |
| --- | --- | --- |
| S1 | Core schemas & foundational primitives | G-RET-1 |
| S2 | Runtime integration & operational controls | G-RET-2 |
| S3 | Verification, benchmarks & release sign-off | G-RET-3 |

## Gates

| Gate | Exit Condition | Cards |
| --- | --- | --- |
| G-RET-1 | All cards assigned to G-RET-1 verified with passing evidence. | S1-01, S1-02, S1-03 |
| G-RET-2 | All cards assigned to G-RET-2 verified with passing evidence. | S2-01, S2-02 |
| G-RET-3 | All cards assigned to G-RET-3 verified with passing evidence. | S3-01, S3-02, S3-03 |

## Fixed times

| Item | Time | Rule |
| --- | --- | --- |
| Release readiness review | **Done** | Sign-off by Maintainer Council |
