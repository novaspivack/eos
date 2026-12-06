---
id: EPIC_012_FED
title: "Multi-Region Federation & Mesh Routing"
status: active
scope: "Geo-aware workflow routing, regional failover leases, cross-region artifact replication, and mesh health probes."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and _eos/work/ cards"]
created: "2026-11-14"
---

# Multi-Region Federation & Mesh Routing — Charter

## Goal and north star

Run Demo Project agent workflows seamlessly across us-east, eu-central, and ap-northeast regions with sub-30s failover.

## Scope and non-goals

- **In scope:** Control-plane mesh gossip, regional placement constraints, artifact replication, and active-passive failover.
- **Not in scope:** Active-active multi-primary writes on the same workflow run (single-owner region pinning remains mandatory).

## Standing rules

- Each active workflow run has exactly one home region at any instant.
- Cross-region artifact sync respects tenant data-residency pins (EU/US).

## Specs

- `012_001_FED_MESH_PROTOCOL`
- `012_002_FED_FAILOVER_CONTRACT`
