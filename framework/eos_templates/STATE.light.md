# {{TITLE}}: live state

Last checkpoint: **{{DATE}} {{TIME}} ET** (`_eos/` created, light). `epic.py checkpoint` rewrites this stamp with the current ET time after render and `validate --strict` succeed.

Read this file, then the cards for the work at hand (`work/<ID>.md`), then the decisions they cite (`DECISIONS.md`); `EPIC.md` for scope and standing rules.

## STANDING RULINGS OF PROJECT OWNER

<!-- A freeze, an approved architecture, or a spending line Project Owner ruled. A lane or a delegated ruling that contradicts one needs Project Owner's explicit yes. List each as `- **D-YYYYMMDD-NN**: what it freezes or approves.` Write "none yet" when there are none. `epic.py validate` warns when a decision marked `standing: true` is missing here. -->

## Rulings made under delegation, for your review

<!-- Orchestrator rulings made while a broad delegation is active that change an architecture, a design Project Owner approved, or spend above a stated line. Project Owner reviews this list. Write "none" when there are none. `epic.py checkpoint` is the cadence that keeps this file current. -->

## Orchestrator notes

<!-- The narrative only a person can write: what changed since the last checkpoint, why this epic was bootstrapped or resumed (and, when cards were moved in from another epic, the source epic and the decision), anything an agent resuming cold must know. Pointers by card id and D-id, not detail. -->

## Running agents

<!-- Which agent is on which card is generated below under "In progress" from each card's front matter (`epic.py status <ID> in_progress --agent <id> --worktree <path> --branch <branch>`); when an agent finishes, `epic.py status <ID> <status> --clear-agent` takes it off the list (its id stays in the card's History; `epic.py agents <ID>` lists every agent that worked the card). Write here only what the cards cannot hold. Write "none" when nothing is running. -->

## PROD

<!-- What PROD runs now, what has been done there and verified, and the next PROD actions by card id. Write "not applicable" if the epic does not touch PROD. -->

## Generated from the cards (`epic.py state`)

<!-- eos:auto:start -->
<!-- eos:auto:end -->

## Open questions for Project Owner

<!-- Questions that block a card are on the card (`awaiting: owner` plus a `question` line) and listed under "Awaiting Project Owner" above. List here only the rest, each by D-id or card id. Write "none" when there are none. -->

## Next dispatches and deploys

<!-- What to dispatch next (the ready-now list is in the generated section) and the next deploys. Pointers by card id. -->
