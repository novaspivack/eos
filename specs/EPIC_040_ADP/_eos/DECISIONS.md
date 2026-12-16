# Progressive Adoption Assessment: Light Path vs. Full/Advanced Path — Decisions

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

## D-20261216-01 — Approve Light-vs-Full profile adoption and quiet JIT hints for SwarmCNS v2.4.0

- **date/time (ET):** 2026-12-16 06:46
- **by:** Project Owner
- **decision:** Approve shipping `cns init --profile light|full`, reversible `cns upgrade-profile <light|full> [--dry-run|--apply]`, and quiet, dismissible anti-nagging JIT discovery hints (coordinated with `EPIC_042_SWX/S1-08` cross-model discoverability) as part of SwarmCNS `v2.4.0`, keeping `README.md` concise and Light Path zero-tax by default.
- **verbatim:** Design via an upfront Adversarial Crucible, build, formally verify, visually QA, and ship SwarmCNS v2.4.0 end-to-end ... covering EPIC_040_ADP (4 cards: S1-01..S1-04) — Light-vs-Full adoption (cns init --profile light|full + reversible upgrade) and quiet, dismissible anti-nagging JIT discovery hints coordinated with S1-08.
- **rationale:** Eliminates onboarding friction and banner stacking while preserving the streamlined v2.2.2 README and zero-ceremony Light Path default.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Wave 0 Adversarial Crucible & v2.4.0 release authorization (specs/EPIC_040_ADP/040_001..040_003).

