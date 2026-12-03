---
id: EPIC_008_AUT
title: "Tenant Isolation, RBAC & Signed Audit Ledger"
status: complete
scope: "Row-level tenant isolation, fine-grained RBAC scopes, API key rotation, and hash-chained audit logs."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["none"]
created: "2026-10-02"
---

# Tenant Isolation, RBAC & Signed Audit Ledger — Charter

## Goal and north star

Deliver production-grade tenant isolation, rbac & signed audit ledger with full deterministic test coverage.

## Scope and non-goals

- **In scope:** Row-level tenant isolation, fine-grained RBAC scopes, API key rotation, and hash-chained audit logs.
- **Not in scope:** Cross-region federation and v2 distributed observability (deferred to later epics).

## Standing rules

- Every transition and API change must preserve deterministic replay.
- All completed cards require local verification evidence under evidence/.

## Specs

- `008_001_AUT_RBAC`
- `008_002_AUT_AUDIT`
