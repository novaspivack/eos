---
name: eos-card
description: Fast Plumbing, Smart Thinking — 1-call EOS card creation (--private, --auto-id, --batch-json) with thoughtful scoping and Inbox promotion enrichment.
license: AGPL-3.0
---

# /eos-card — Fast Plumbing, Smart Thinking

Eliminate mechanical wheel-spinning (Python-env hunting, repo-wide test greps, multi-call ID/render/validate loops) with ONE `< 3s` `epic.py new --auto-id` call, while keeping real engineering thought sharp.

## 1. Pick Mode & Visibility (`repo_posture`)

- **Mode 1 — Quick Inbox Capture:** Use when explicitly capturing raw links/sparks to analyze later: 1-call private drop (`--private --auto-id`) with a clear summary and `"analyze & enrich later"` acceptance.
- **Mode 2 — Thoughtful Scoped Card (default):** For epic work and substantive backlog/analysis cards, think first: inspect target `LEDGER.md`/`DAG.md` (or targeted `eos recall`) for duplicates/overlaps/related cards, wire accurate `depends_on`/`owns_paths`/`tags`, and write crisp scope + verifiable Acceptance criteria before running ONE `--auto-id` call.
- **Visibility:** Use `--private` for confidential, personal, internal-ops, or ambiguous items on `public` / `private_may_publish` repos (`local_private`); use `--epic <EPIC_DIR>` only for intentionally public cards (or `repo_private` cards on `private_team` / `local_only` repos). Custom streams declare `card_id_prefix` in `eos_repo_config.yaml` (public) or `.eos-local/eos_local_streams.yaml` (private; never cite private prefixes in public cards per `PRIV-06`).

## 2. Think First & Bias Toward Safe Action

- **Carry forward prior thinking:** Link existing spec refs, knowledge cards, decisions, and related cards rather than dropping context or re-asking resolved points.
- **Just do it (~85% of cases):** When intent is clear or reversible (e.g., parking a raw/sensitive item in private Inbox and noting 1-click promotion if public was intended), create immediately.
- **Ask 1 concise question (with recommendation) ONLY** on genuine duplicate/conflict, ambiguous public placement on a public/incubation repo, or underspecified scope for an active coding epic where guessing wrong would misdirect a worker.

## 3. Inbox-to-Stream Promotion Enrichment

When promoting or moving a card out of Inbox (`INB-*` or raw quick-capture) into a working epic, backlog, or stream, assume it is raw and **NEVER** blindly rubber-stamp it. Evaluate: (1) validity/quality (keep, split, merge duplicate, or drop with rationale), (2) whether analysis/spec/Crucible is needed first, (3) relationships via `LEDGER.md`/`DAG.md` or `eos recall`, and (4) complete scoped frontmatter + verifiable Acceptance + `PRIV-06` visibility split.

## 4. Create Card(s) in One Command

```sh
python3 eos/epic.py new --private --auto-id --title "<concise title>" --scope "<scope>" --acceptance "<done check>" --json
python3 eos/epic.py new --epic <EPIC_DIR> --auto-id --stage S1 --title "<concise title>" --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope>" --acceptance "<done check>" --json
python3 eos/epic.py new --private --auto-id --batch-json '[{"title":"Item A","scope":"..."},{"title":"Item B","scope":"..."}]' --json
```

Return clickable `file://` links to created card path(s), assigned ID(s), visibility, and validation status.
