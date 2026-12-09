---
name: eos-card
description: Create a scoped EOS work card (depends_on, owns_paths, acceptance, stage) or deferred idea card and regenerate _eos/generated/DAG.md.
---

# /eos-card — Create Scoped EOS Work Card

Create a properly structured EOS work card (or deferred idea card) and regenerate the epic DAG.

## 1. Determine Target & Scope

- Inspect `specs/EOS_HOME.md` and `<EPIC_DIR>/_eos/generated/DAG.md` to pick the owning epic (or backlog/deferred epic for ideas) and next sequential `<STAGE>-<NN>` ID.
- Define explicit `stage`, `depends_on`, `owns_paths`, and verifiable `## Acceptance` criteria before writing.

## 2. Create Card

```sh
python3 eos/epic.py new <CARD_ID> --epic <EPIC_DIR> --title "<concise title>" --stage <STAGE> --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope and acceptance>"
```
- For deferred ideas, pass `--status deferred` (and add a pointer in `specs/EOS_HOME.md` if needed).
- Optionally use a built-in template from `python3 eos/epic.py template list` via `--template <NAME> --var key=value`.
- Ensure the resulting `_eos/work/<CARD_ID>.md` contains crisp `## Acceptance` criteria.

## 3. Regenerate DAG & Validate

```sh
python3 eos/epic.py render --epic <EPIC_DIR>
python3 eos/epic.py validate --strict --epic <EPIC_DIR>
```
Report the new card path, `depends_on`, `owns_paths`, and validation result.
