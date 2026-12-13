---
description: Fast Plumbing, Smart Thinking — create 1-N scoped or private SwarmCNS cards (--private, --auto-id, --batch-json) with thoughtful scoping and Inbox promotion enrichment.
---

# /cns-card — Fast Plumbing, Smart Thinking

Card request / details: `$ARGUMENTS`

1. **Pick Mode & Visibility (`repo_posture`):**
   - **Mode 1 — Instant Quick Capture (default for "card X to Y", URLs, ideas, competitors, inbox drops):** Card **immediately in 1 `< 1s` `epic.py new --auto-id` call FIRST** using existing conversation context (zero pre-card web searches), reply right away with the card link, then run optional **idempotent background enrichment** (e.g., `$0` `cns recall` `related:` "see also" linking or opt-in competitor/URL research per `stream_settings.<stream>.enrichment`) only if needed and not already done.
   - **Mode 2 — Thoughtful Scoped Card:** For active coding epic work and substantive specs, inspect target `LEDGER.md`/`DAG.md` (or `$0` `cns recall`) for duplicates/overlaps/`related:` cards, wire `depends_on`/`owns_paths`/`tags`, and write verifiable Acceptance criteria before running ONE `--auto-id` call.
   - **Never hand-write cards:** Always use `epic.py new` / MCP `cns_new_card` (`cns_card_guard.py` `PreToolUse` hook mechanically blocks raw writes to `_cns/work/*.md` / `_cns/EPIC.md`).
   - **Inbox-to-Stream Promotion Enrichment:** When promoting/moving out of Inbox (`INB-*` or raw quick-capture), assume it is raw — evaluate validity (keep/split/merge/drop), deeper spec/Crucible needs, relationships (`depends_on`, `related:`), and complete frontmatter + verifiable Acceptance + `PRIV-06` visibility split.
2. **Cross-repo 1-liners (default `< 1s` fast-file; `--epic` optional, never auto-picks a `status: complete` epic):** `cns card --repo <path> --title "..."` / `cns bug --repo <path> --title "..." --severity P0 --scope "..."`. Cards without `--acceptance`/`--spec` get `fast_filed: true` (**Fast-filed · Needs Triage**); clear with `epic.py triage <ID> --epic <EPIC_DIR> --acceptance "..."` or `epic.py promote`.
3. **Create Card(s) in One `< 3s` Call (auto-assigns ID, renders `LEDGER.md`/`DAG.md`/`STATE.md`, and validates):**
   ```sh
   python3 cns/epic.py new --private --auto-id --title "<concise title>" --scope "<scope>" --acceptance "<done check>" --json
   python3 cns/epic.py new --epic <EPIC_DIR> --auto-id --stage <STAGE> --title "<concise title>" --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope>" --acceptance "<done check>" --json
   python3 cns/epic.py new --private --auto-id --batch-json '[{"title":"Item A","scope":"..."}]' --json
   ```
