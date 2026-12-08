# EOS v1.4.0 — Privacy Leak-Prevention Guardrails, Reclaimed Dirty Diff Viewer & First-Class Cognition Devin Integration — Decisions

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

## D-20261208-01 — Keep EOS_VERSION at 1.3.1 (Not v1.4.0) and Hold Push/Release for Potential Bundled Release

- **date/time (ET):** 2026-12-08 17:55
- **by:** Project Owner
- **decision:** Execute `EPIC_020_GRD` engineering, Dashboard UI (14-language i18n + RTL), 3 new zero-`sorry` Lean 4 proof modules (`17` total), AST ratchets, seeded chaos fuzzing, packaging, handbooks, rules, Assistant Knowledge, canonical + 7-language `docs/i18n/` sync, cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), and full local verification suite completely on local `main`, **without** bumping `EOS_VERSION` to `1.4.0` (keep `EOS_VERSION = "1.3.1"` across version files and record `EPIC_020_GRD` entries under `## Unreleased` in `CHANGELOG.md`), and **do not push, tag, or publish** external releases (GitHub Release, PyPI, Official MCP Registry, Discussion `#5`) until Project Owner decides the target release version / bundling plan.
- **verbatim:** `(no this should not be v1.4.0 actually)` and `do not push this yet - this might get bundled into a larger release`
- **rationale:** `EPIC_020_GRD` may be bundled with additional upcoming work into a larger release rather than shipping standalone as `v1.4.0`; holding the version bump and git push preserves immutable `v1.3.1` manifest integrity and avoids premature release tags.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Swarm launch prompt (2026-12-08 17:53 ET).
