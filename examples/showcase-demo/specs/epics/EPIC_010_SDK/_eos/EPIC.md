---
id: EPIC_010_SDK
title: "Python & TypeScript Agent Authoring SDKs"
status: complete
scope: "Ergonomic decorator/builder APIs, typed tool schemas, local replay debugger, and zero-boilerplate streaming."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-10-25"
---

# Python & TypeScript Agent Authoring SDKs — Charter

## Goal and north star

Deliver production-grade python & typescript agent authoring sdks with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Ergonomic decorator/builder APIs, typed tool schemas, local replay debugger, and zero-boilerplate streaming.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `010_001_SDK_PYTHON`
- `010_002_SDK_TYPESCRIPT`
