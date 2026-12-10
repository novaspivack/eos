---
description: Run cold read-only Cross-Seam Bug Hunt, Skeptic QA, and Cold-Eye/Align audit against specs, DECISIONS.md, and code citing path:line (P0/P1/P2).
---

# /eos-audit — Cold Read-Only Cross-Seam & Align Audit

Target epic/module/scope: `$ARGUMENTS`

Strictly read-only — do not edit product files during the audit.

1. **Rehydrate ground truth:** Read owning specs, append-only `_eos/DECISIONS.md`, tracked docs (`README.md`, `docs/`), and live entrypoints (CLI, MCP, API, UI, installers).
2. **Run mechanical & cross-seam checks:**
   ```sh
   python3 eos/epic.py orchestrator skeptic --solo --epic <EPIC_DIR>
   python3 eos/epic.py stale --strict --check-backlog
   python3 eos/epic.py check-privacy --strict
   ```
   Audit seams for contract drift, stale caches, auth/CSRF/path-containment gaps, silent fallbacks, spec-vs-code alignment (**Align**), and fresh-stranger usability (**Cold-Eye**).
3. **Report & triage strictly (`[AUTO-FIX]` / `[ASK]`):** Cite `path:line` for every finding grouped by `P0` / `P1` / `P2` with impact and recommended fix (or report **`0 P0, 0 P1, 0 P2 — PASS`**), tagging mechanical unambiguous fixes `[AUTO-FIX]` and tradeoffs/deletions `[ASK]` under `## Decisions for you`.
