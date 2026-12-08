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

## D-20261208-02 — Ship EPIC_020_GRD as Patch Release EOS v1.3.2 After Live Visual UI Inspection

- **date/time (ET):** 2026-12-08 18:25
- **by:** Project Owner
- **decision:** Ship `EPIC_020_GRD` as patch release **`v1.3.2`** (`EOS_VERSION = "1.3.2"`, following already-tagged and published immutable `v1.3.1` on GitHub/PyPI/Official MCP Registry). Adopt standing SemVer policy: always ship patch `.releases` (`1.3.x`) unless a release is truly major. Complete a thorough live visual UI inspection of all new Dashboard features (Private/Tracked badges, safe Move-to-Private, collapsible local-only Dirty Worktree Diff drawer, redaction, RTL, mobile) and fix any issues BEFORE pushing to `origin/main`, confirming green GitHub Actions CI, tagging `v1.3.2`, publishing the GitHub Release (Latest) + PyPI + Official MCP Registry, updating & pinning Discussion `#5`, and upgrading the local workstation.
- **verbatim:** `Okay, actually, I think we should push this out as a .release, 1.1.3.1, and we should always make .releases unless it's a truly major release, FYI. When you finish and you build everything and everything's ready, we could follow our push playbook to get it out the door, which would include the README and anything else: the posting into the discussion, pinning it in the discussion, all of that. We could just get it pushed. This is a small release, so I'm good with it if we want to get it out there. But before you do that, I definitely want a visual inspection of the UI and the new features to make sure that everything looks good and works right, and that there aren't any big problems with any of that.` / `1.3.1`
- **rationale:** `v1.3.1` is already tagged and immutable on GitHub, PyPI, Official MCP Registry, and `~/.eos/trusted/OFFICIAL_MANIFEST.json`, so the next patch `.release` is `v1.3.2`; live browser QA guarantees visual and functional polish prior to release.
- **supersedes:** D-20261208-01
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner live redirect (2026-12-08 18:24 ET).
