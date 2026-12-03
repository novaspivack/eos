---
id: BUG-01
title: "Fix stale DNS cache pinning traffic to drained eu-central edge"
kind: bug
severity: P1
stage: BUG
lane: mesh
gate: G-FED-2
status: done
owner: tomas-silva
depends_on: [S1-04]
decisions: [D-20261123-03]
spec: ["012_002_FED_FAILOVER_CONTRACT"]
evidence: ["evidence/S1_FEDERATION_VERIFY.md"]
tags: [bug, federation, dns]
related: ["EPIC_013_REL/BUG-05"]
created: "2026-11-14"
updated: "2026-11-28"
---

# BUG-01 — Fix stale DNS cache pinning traffic to drained eu-central edge

## Scope

Fix stale DNS cache pinning traffic to drained eu-central edge in accordance with `012_002_FED_FAILOVER_CONTRACT`.

## Acceptance

Passes regional failover integration tests with zero split-brain lease commits.

## Key facts

Gate `G-FED-2`; related links: EPIC_013_REL/BUG-05.

## History

- 2026-11-14 10:00 ET — created.
- 2026-11-28 11:20 ET — status `done`.

## Remaining

none
