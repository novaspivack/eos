---
description: Fast Plumbing, Smart Thinking — create 1-N scoped or private EOS cards (--private, --auto-id, --batch-json) with thoughtful scoping and Inbox promotion enrichment.
---

# /eos-card — Fast Plumbing, Smart Thinking

Card request / details: `$ARGUMENTS`

1. **Pick Mode & Visibility (`repo_posture`):**
   - **Mode 1 — Quick Inbox Capture:** When explicitly capturing raw links/sparks to analyze later, drop in 1 call with `--private --auto-id` and `"analyze & enrich later"` acceptance.
   - **Mode 2 — Thoughtful Scoped Card (default):** For epic work and substantive backlog/analysis cards, think first — inspect target `LEDGER.md`/`DAG.md` (or targeted `eos recall`) for duplicates/overlaps/related cards, wire `depends_on`/`owns_paths`/`tags`, and write crisp scope + verifiable Acceptance criteria before running ONE `--auto-id` call.
   - **Think First & Bias Toward Safe Action:** Carry forward prior spec/knowledge/decision context; just do it (~85% of cases) when clear/reversible; ask 1 concise question ONLY on genuine duplicate/conflict, ambiguous public placement, or underspecified active coding scope.
   - **Inbox-to-Stream Promotion Enrichment:** When promoting/moving out of Inbox (`INB-*` or raw quick-capture), assume it is raw — evaluate validity (keep/split/merge/drop), deeper spec/Crucible needs, relationships, and complete frontmatter + verifiable Acceptance + `PRIV-06` visibility split.
2. **Create Card(s) in One `< 3s` Call (auto-assigns ID, renders `LEDGER.md`/`DAG.md`/`STATE.md`, and validates):**
   ```sh
   python3 eos/epic.py new --private --auto-id --title "<concise title>" --scope "<scope>" --acceptance "<done check>" --json
   python3 eos/epic.py new --epic <EPIC_DIR> --auto-id --stage <STAGE> --title "<concise title>" --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope>" --acceptance "<done check>" --json
   python3 eos/epic.py new --private --auto-id --batch-json '[{"title":"Item A","scope":"..."}]' --json
   ```
