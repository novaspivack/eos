---
description: Create a scoped EOS work card (depends_on, owns_paths, acceptance, stage) or deferred idea card and regenerate _eos/generated/DAG.md.
---

# /eos-card — Create Scoped EOS Work Card

Card request / details: `$ARGUMENTS`

1. Inspect `specs/EOS_HOME.md` and `<EPIC_DIR>/_eos/generated/DAG.md` to pick the target epic (or backlog/deferred epic for ideas) and next `<STAGE>-<NN>` ID.
2. Create the card with explicit `stage`, `depends_on`, `owns_paths`, and verifiable `## Acceptance` criteria (or `--status deferred` for deferred ideas, or `--template <NAME>` from `epic.py template list`):
   ```sh
   python3 eos/epic.py new <CARD_ID> --epic <EPIC_DIR> --title "<concise title>" --stage <STAGE> --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope and acceptance>"
   ```
3. Regenerate `_eos/generated/DAG.md` and validate:
   ```sh
   python3 eos/epic.py render --epic <EPIC_DIR>
   python3 eos/epic.py validate --strict --epic <EPIC_DIR>
   ```
