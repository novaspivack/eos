# SwarmCNS operating guide

One home per record: EPIC.md for scope, DECISIONS.md for append-only decisions,
PLAN.md for stages/gates, STATE.md for handoff, work/ for work cards, LOG/ for history.
Generated views may be rebuilt; they are not authority. Run `framework/epic.py checkpoint`
with `--epic` at handoff. Use the project AGENTS.md and generic safety footer.

## LOG format

Use dated files with chronological entries: `**HH:MM what changed (owner).**`, then
concrete evidence and next action. Preserve old history; do not silently rewrite decisions.
