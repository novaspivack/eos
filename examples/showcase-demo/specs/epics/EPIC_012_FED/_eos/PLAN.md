# Multi-Region Federation & Mesh Routing — Plan

Stages, gates, and fixed milestones. Individual tasks live in `_eos/work/<ID>.md`.

## Stages

| Stage | Goal | Exit Gate |
| --- | --- | --- |
| S1 | Regional mesh discovery & residency routing | G-FED-1 |
| S2 | Standby replication, failover & bug fixes | G-FED-2 |
| S3 | Chaos failover soak & release cut | G-FED-3 |

## Gates

| Gate | Exit Condition | Cards |
| --- | --- | --- |
| G-FED-1 | Mesh membership & residency placement operational | S1-01, S1-02, S1-03, S1-04 |
| G-FED-2 | Cross-region replication & failover routing verified | S2-01, S2-02, S2-03, BUG-01 |
| G-FED-3 | Multi-region chaos certification & release | S3-01, S3-02 |

## Fixed times

| Item | Time | Rule |
| --- | --- | --- |
| 3-region staging cutover | 2026-12-08 | Requires G-FED-2 + zero open P0/P1 federation bugs |
