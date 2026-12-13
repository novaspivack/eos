---
name: cns-card
description: Fast Plumbing, Smart Thinking — 1-call SwarmCNS card creation (--private, --auto-id, --batch-json) with thoughtful scoping and Inbox promotion enrichment.
license: Apache-2.0
---

# /cns-card — Fast Plumbing, Smart Thinking

Eliminate mechanical wheel-spinning (Python-env hunting, repo-wide test greps, multi-call ID/render/validate loops) with ONE `< 3s` `epic.py new --auto-id` call, while keeping real engineering thought sharp.

## 1. Pick Mode & Visibility (`repo_posture`)

- **Mode 1 — Instant Quick Inbox Capture (default for "card X to Y", URLs, ideas, competitors, inbox drops):** Card **immediately in 1 `< 1s` `epic.py new --auto-id` (or MCP `cns_new_card`) call FIRST** using only current conversation context — **zero pre-card web searches or repo-wide reads**. Reply right away with the clickable `file://` card link, then trigger optional **background enrichment** (see §3) only when policy/stream/card needs it and it hasn't been done already.
- **Mode 2 — Thoughtful Scoped Card:** For active coding epic work and substantive engineering specs, inspect target `LEDGER.md`/`DAG.md` (or `$0` `eos recall`) for duplicates/overlaps/`related:` ("see also") links, wire accurate `depends_on`/`owns_paths`/`tags`, and write verifiable Acceptance criteria before running ONE `--auto-id` call.
- **Mechanical Guard:** Never hand-write `_cns/work/<ID>.md` or `_cns/EPIC.md` via raw file writes (`PreToolUse` hook `cns_card_guard.py` mechanically blocks raw writes). Always create via `epic.py new` / `cns_new_card` / `epic.py init` and use `edit_file` only for targeted updates to existing cards.
- **Visibility:** Use `--private` for confidential, personal, internal-ops, or ambiguous items on `public` / `private_may_publish` repos (`local_private`); use `--epic <EPIC_DIR>` only for intentionally public cards (or `repo_private` cards on `private_team` / `local_only` repos). Custom streams declare `card_id_prefix` in `cns_repo_config.yaml` (public) or `.cns-local/cns_local_streams.yaml` (private; never cite private prefixes in public cards per `PRIV-06`).

## 2. Think First & Bias Toward Safe Action

- **Carry forward prior thinking:** Link existing spec refs, knowledge cards, decisions, and `related:` ("see also") cards rather than dropping context or re-asking resolved points.
- **Just do it (~85% of cases):** When intent is clear or reversible (e.g., parking a raw/sensitive item in private Inbox or watchlist and noting 1-click promotion if public was intended), create immediately.
- **Ask 1 concise question (with recommendation) ONLY** on genuine duplicate/conflict, ambiguous public placement on a public/incubation repo, or underspecified scope for an active coding epic where guessing wrong would misdirect a worker.

## 3. Policy-Driven Background Enrichment & Inbox-to-Stream Promotion

- **Optional, Idempotent Background Enrichment (never block initial carding):** Controlled per stream via `stream_settings.<stream>.enrichment` (`mode: off | local_links | background_agent`, filtered by `trigger_for_creators: [owner, user]` vs `agent` and `trigger_for_stages` / `entity_types`, and strictly **skipped if already enriched** — e.g. `enriched_at` set, `spec:` teardown report already exists, or `--no-enrich` passed):
  - `local_links` (`$0` offline): runs `eos recall` (respecting `PRIV-06`) to wire `related:` ("see also") links and flag duplicates without spending tokens.
  - `background_agent` (opt-in, e.g., `COMPETITORS` / URL watchlist): after replying immediately with the created card link, spawns an async background pass to fetch/research the URL, write a teardown report, and enrich `Key facts` + `related:` via `edit_file` + `epic.py render`.
- **Inbox-to-Stream Promotion Enrichment:** When promoting or moving a card out of Inbox (`INB-*` or raw quick-capture) into a working epic, backlog, or stream, assume it is raw and **NEVER** blindly rubber-stamp it. Evaluate: (1) validity/quality (keep, split, merge duplicate, or drop with rationale), (2) whether analysis/spec/Crucible is needed first, (3) relationships (`depends_on`, `related:` via `LEDGER.md`/`DAG.md` or `eos recall`), and (4) complete scoped frontmatter + verifiable Acceptance + `PRIV-06` visibility split.

## 4. Create Card(s) in One Command

```sh
python3 cns/epic.py new --private --auto-id --title "<concise title>" --scope "<scope>" --acceptance "<done check>" --json
python3 cns/epic.py new --epic <EPIC_DIR> --auto-id --stage S1 --title "<concise title>" --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope>" --acceptance "<done check>" --json
python3 cns/epic.py new --private --auto-id --batch-json '[{"title":"Item A","scope":"..."},{"title":"Item B","scope":"..."}]' --json
```

Cross-repo 1-liners (default `< 1s` fast-file on every stream; `--epic` optional, never auto-picks a `status: complete` epic):

```sh
cns card --repo <path> --title "..."
cns bug --repo <path> --title "..." --severity P0 --scope "..."
```

Cards lacking `--acceptance`/`--spec` get `fast_filed: true` (+ `source_repo:` cross-repo) = **Fast-filed · Needs Triage**; clear it with `epic.py triage <ID> --epic <EPIC_DIR> --acceptance "..."` (or `--mark-triaged`) or `epic.py promote`.

Return clickable `file://` links to created card path(s), assigned ID(s), visibility, and validation status.
