---
name: cns-audit
description: Run cold read-only Cross-Seam Bug Hunt, Skeptic QA, and Cold-Eye/Align audit against specs, DECISIONS.md, and code citing path:line (P0/P1/P2).
license: Apache-2.0
---

# /cns-audit — Cold Read-Only Cross-Seam & Align Audit

Perform a zero-edit, cold read-only audit of code, specs, and verification evidence before closing an epic or shipping.

## 1. Rehydrate Ground Truth

Read:
- Owning specs and acceptance criteria in `<EPIC_DIR>/`.
- Append-only `<EPIC_DIR>/_cns/DECISIONS.md`.
- Tracked user docs (`README.md`, `docs/`), CLI/API/MCP entrypoints, and test files.

## 2. Run Mechanical & Cross-Seam Checks

```sh
python3 cns/epic.py orchestrator skeptic --solo --epic <EPIC_DIR>
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py check-privacy --strict
```
Audit subsystem seams (CLI <-> core <-> MCP <-> Dashboard API <-> Frontend JS <-> exporters/installers):
- Contract drift, stale caches, missing auth/CSRF/path-containment guards, silent fallbacks, and unverified evidence.
- Spec-vs-code alignment (**Align**) and fresh-stranger usability from tracked docs (**Cold-Eye**).

## 3. Report & Triage Findings Strictly (`P0` / `P1` / `P2` + `[AUTO-FIX]` / `[ASK]`)

List every finding citing exact `path:line`, impact, and recommended fix (or state **`0 P0, 0 P1, 0 P2 — PASS`**), and classify remediation items cleanly for diff review:
- **`[AUTO-FIX]`:** Mechanical, deterministic, strictly scoped defect fixes with zero product ambiguity (missing privacy/auth guard, stale cache invalidation, broken anchor/manifest).
- **`[ASK]`:** High-impact tradeoffs, schema/behavior changes, or destructive/deletion choices escalated under `## Decisions for you`.
