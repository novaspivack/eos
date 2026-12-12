# Autopilot, Panels, Teams & Workflows Live Test Lab, Circuit-Breaker Audit & UX Discovery — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the seven fields below. Record a decision here before or with the chat reply that announces it. Never edit or remove an entry; to change one, append a new entry with `Supersedes: D-...` (`epic.py validate` checks this against git). The title names the decision (a date alone is not a title), and `decision` states it.

```markdown
## D-YYYYMMDD-NN — Short title that names the decision

- **date/time (ET):** YYYY-MM-DD HH:MM
- **by:** Project Owner | Orchestrator | <agent id>
- **decision:** What was decided, in full.
- **verbatim:** Project Owner's exact words, or `none recorded`.
- **rationale:** Why.
- **supersedes:** [] or D-YYYYMMDD-NN
- **amends:** [] or D-YYYYMMDD-NN (a partial correction; the earlier entry stays)
- **standing:** true when this is a freeze, an approved architecture, or a spending line that belongs under STANDING RULINGS OF PROJECT OWNER in STATE.md
- **reviewed_by_owner:** yes when Project Owner has explicitly accepted a delegated ruling that amends or supersedes a standing one
- **source:** Where it came from (chat time, spec section, evidence file).
```

Optional fields, written the same way: `amends`, `standing: true` (a freeze, an approved architecture, or a spending line) and `reviewed_by_owner: yes` (Project Owner has accepted a delegated change to a standing ruling). Before appending by hand, read the real last lines of the file and add after the final line; searching for the last `## D-` heading and inserting after its last matched field splits the previous entry and reads as an edit of a committed decision.

Open questions for a person are not entries here: put them on the card they block (`awaiting: owner` and a `question` line), where `STATE.md` shows them.


## D-20261212-01 — Unified single-repo lab with modular Autopilot and Orchestration benches

- **date/time (ET):** 2026-12-12 09:25
- **by:** Project Owner
- **decision:** Keep Autopilot tests (Suites 1–5) and Orchestration tests (Panels, Personas, Methodologies, Teams, Workflows — Suites 6–7) inside one unified shippable lab directory with independent `--bench autopilot`, `--bench orchestration`, and `--bench all` modes rather than two separate lab folders.
- **verbatim:** "Yeah, the single lab is fine."
- **rationale:** Eliminates harness/generator duplication while preserving standalone bench execution and enabling cross-seam `--bench all` integration testing (Autopilot dispatching Team Workflows with Dialectical Panels and read-only Personas).
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-12 09:25 ET

## D-20261212-02 — Approve Mode 1 deterministic plus capped Mode 2 live LLM trials in S2-01

- **date/time (ET):** 2026-12-12 09:25
- **by:** Project Owner
- **decision:** Run Mode 1 (`$0` deterministic) across all 7 suites first, and pre-authorize Mode 2 constrained live LLM trials under hard stopping conditions (`--budget-cap-usd <= 2.00` per suite, `<= $10.00` total, `--max-waves 2`, `--timeout 180s`, `--max-cards 3`) without requiring another mid-epic budget approval pause (pausing only if Mode 1 uncovers a P0 blocker).
- **verbatim:** "I also approve of mode 2 and timing."
- **rationale:** Enables real-world empirical validation of built-in runners, auth/env scrubbing, self-heal, research derivation, panels, teams, and workflows with strictly bounded token/USD spend.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-12 09:25 ET

## D-20261212-03 — Hold EPIC_038_APL execution until Owner go-ahead after v1.10.4

- **date/time (ET):** 2026-12-12 09:25
- **by:** Project Owner
- **decision:** Keep `EPIC_038_APL` slated on the board with all cards `todo` and unclaimed until `v1.10.4` (`EPIC_037_DDS`) finishes and Project Owner explicitly authorizes starting execution.
- **verbatim:** "We're just going to hold it until I'm ready to do it."
- **rationale:** Prevents interference with the in-flight `v1.10.4` patch release.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-12 09:25 ET

## D-20261212-04 — Name the unified shippable lab `examples/advanced-test-lab/` ("EOS Advanced Test Lab")

- **date/time (ET):** 2026-12-12 09:27
- **by:** Project Owner
- **decision:** Name the unified shippable test lab directory `examples/advanced-test-lab/` (display name: **EOS Advanced Test Lab**, pytest module `tests/test_advanced_test_lab.py`), paired alongside `examples/collision-lab/`.
- **verbatim:** "Maybe we just call it Advanced Test Lab. What do you think? ... That's approved. Lock it in."
- **rationale:** Accurately reflects all opt-in advanced EOS layers tested in the unified lab (Autopilot, Policy Studio/Constitution, Circuit Breakers, Hybrid Dialectical Panels, 13 Specialist Personas, 5 Named Teams, 4 Composable Workflows, and Methodologies) without implying Panels/Teams/Workflows are buried inside Autopilot.
- **supersedes:** []
- **amends:** D-20261212-01
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat 2026-12-12 09:27 ET
