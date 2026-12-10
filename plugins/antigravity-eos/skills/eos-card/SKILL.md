---
name: eos-card
description: Fast-path creation of 1-N scoped EOS work cards or private cards with auto-ID, auto-render, and validation in one CLI call.
---

# /eos-card — Fast-Path EOS Card Creation

File 1 to N cards in **one CLI invocation** (`< 3s`) with automatic ID assignment, rendering, and validation.

**Strict Fast-Path Scope Guard:** When asked to card items, do **not** run unrelated historical card sweeps, repo-wide test greps, or unsolicited web research. Only check the target epic or private stream if needed.

## 1. Pick Visibility by Repo Posture

- Use `--private` for confidential, personal, internal-ops, or ambiguous items on `public` / `private_may_publish` repos (auto-routes to the verified `.gitignored` private stream and sets `local_private` visibility).
- Omit `--private` and pass `--epic <EPIC_DIR>` only for intentionally public cards (or shared internal cards on a `private_team` / `local_only` repo).

## 2. Create Card(s) in One Command

Single private card (no `--epic`, ID, or `--stage` needed):

```sh
python3 eos/epic.py new --private --auto-id --title "<concise title>" --scope "<scope>" --acceptance "<done check>" --json
```

Single epic-scoped card (auto-assigns next ID, renders `LEDGER.md`/`DAG.md`/`STATE.md`, and validates):

```sh
python3 eos/epic.py new --epic <EPIC_DIR> --auto-id --stage S1 --title "<concise title>" --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope>" --acceptance "<done check>" --json
```

Batch create 2+ cards in one call (`--batch-json` accepts a file path or inline JSON array):

```sh
python3 eos/epic.py new --private --auto-id --batch-json '[{"title":"Item A","scope":"..."},{"title":"Item B","scope":"..."}]' --json
```

## 3. Report Result

Return clickable `file://` links to the created card path(s), assigned ID(s), visibility, and validation status.
