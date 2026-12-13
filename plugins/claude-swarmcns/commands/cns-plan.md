---
description: Turn a goal into a numbered SwarmCNS Epic (EPIC_<EEE>_<XXX>) with Master Orchestration, child specs, DAG-wired cards, and validate --strict.
---

# /cns-plan — Plan Numbered SwarmCNS Epic & DAG

Goal to plan: `$ARGUMENTS`

1. **Premise interrogation (`/office-hours`) & unique ID:** For ambiguous or greenfield goals, challenge premises briefly (user pain, simplest wedge, skip cost) before locking specs, then inspect `specs/` and `specs/COMPLETE/` to select the next unused `EPIC_<EEE>_<XXX>` directory and unique 3-char `<XXX>` suffix.
2. **Bootstrap epic & specs:**
   ```sh
   python3 cns/epic.py init-epic --epic specs/EPIC_<EEE>_<XXX> --id EPIC_<EEE>_<XXX> --title "<title>" --scope "<1-line scope>"
   ```
   Author `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md` and numbered child spec(s) `<EEE>_<NNN>_<XXX>_<NAME>.md`.
3. **Create DAG-wired cards:** Add compact cards with `depends_on`, disjoint `owns_paths`, and explicit `## Acceptance` criteria (or apply a blueprint via `epic.py blueprint apply`). First triage any `fast_filed: true` cards (**Fast-filed · Needs Triage**, listed by `epic.py backlog hygiene`) for root cause, Acceptance, and `owns_paths` (`epic.py triage <ID> --epic <EPIC_DIR> --acceptance "..."`) before locking them in:
   ```sh
   python3 cns/epic.py new <CARD_ID> --epic specs/EPIC_<EEE>_<XXX> --title "<title>" --stage <STAGE> --depends-on <IDS...> --owns-paths <PATHS...> --scope "<scope + acceptance>"
   ```
4. **Render & validate:**
   ```sh
   python3 cns/epic.py render --epic specs/EPIC_<EEE>_<XXX>
   python3 cns/epic.py validate --strict --epic specs/EPIC_<EEE>_<XXX>
   ```
   Update `specs/CNS_HOME.md` with the new epic pointer and summarize the DAG and first ready cards.
