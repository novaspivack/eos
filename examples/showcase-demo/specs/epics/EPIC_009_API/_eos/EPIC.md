---
id: EPIC_009_API
title: "Control Plane REST, gRPC & Streaming Gateway"
status: complete
scope: "Versioned REST/gRPC control plane, Server-Sent Events run streaming, OpenAPI 3.1 contract, and rate limits."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-10-14"
---

# Control Plane REST, gRPC & Streaming Gateway — Charter

## Goal and north star

Deliver production-grade control plane rest, grpc & streaming gateway with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Versioned REST/gRPC control plane, Server-Sent Events run streaming, OpenAPI 3.1 contract, and rate limits.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `009_001_API_GATEWAY`
- `009_002_API_STREAMING`
