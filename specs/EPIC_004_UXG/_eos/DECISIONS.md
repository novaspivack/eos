# Dashboard Human Inbox Rail, Chronology Timeline, Screenshot/JSON Export, Governance UI & Open-Source Polish — Decisions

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

## D-20261205-01 — Require lightweight CLA / dual-license contribution grant for external PRs

- **date/time (ET):** 2026-12-05 16:08
- **by:** Project Owner
- **decision:** Welcome external community PRs on `novaspivack/eos` via `CONTRIBUTING.md` and `.github/PULL_REQUEST_TEMPLATE.md` while requiring a lightweight CLA (e.g., CLA Assistant) or explicit dual-license contribution grant so commercial dual-licensing rights alongside AGPL-3.0 are preserved cleanly.
- **verbatim:** All your other suggestions are approved.
- **rationale:** `README.md` and `PROVENANCE.md` reserve commercial dual-licensing alongside AGPL-3.0; a lightweight contribution grant preserves licensing flexibility without blocking open-source contributions.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat decision 2026-12-05 16:08 ET (Crucible C03).

## D-20261205-02 — Preserve public Git history and credit multi-agent builders starting with Antigravity

- **date/time (ET):** 2026-12-05 16:08
- **by:** Project Owner
- **decision:** Keep public `main` Git history intact (no force-push rewrite of Dec 3–4 `Co-Authored-By:` trailers) and add a prominent "Credits & Multi-Agent Provenance" section in `README.md` crediting Nova Spivack and listing Antigravity first (primary builder), followed by Claude Code, Codex, and Grok Build (formerly Cursor), plus uniform commit-attribution guidance in `CONTRIBUTING.md`.
- **verbatim:** All your other suggestions are approved.
- **rationale:** Avoids breaking existing clones/forks while accurately representing EOS's dogfooded multi-IDE development history.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat decision 2026-12-05 16:08 ET (Crucible C03).

## D-20261205-03 — Keep EOS repo `specs/` tracked and public with CI secret/hygiene guard

- **date/time (ET):** 2026-12-05 16:27
- **by:** Project Owner
- **decision:** Keep `specs/` in `novaspivack/eos` tracked and public as a live dogfooding showcase (never copied by `scripts/install.py` into consumer repos), protected by an automated secret/credential and private-leak check in `scripts/check_eos_invariants.py`. Any personal or confidential scratch notes must remain strictly in gitignored local files.
- **verbatim:** Decision approved.
- **rationale:** Audited 100% clean of confidential references; public roadmap dogfooding demonstrates EOS in production while an automated CI hygiene check prevents accidental leaks in future cards.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Chat decision 2026-12-05 16:27 ET.
