# Opt-In `EOS Autopilot` (`eos dispatch`) & Mechanical Cross-Model Adversarial Verification (`Writer != Auditor`) — Decisions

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


## D-20261208-01 — Ship Part A Core Cross-Model Gate in v1.4.0 (100% AGPL-3.0, Default OFF, Configurable Pairings); Defer Part B Autopilot

- **date/time (ET):** 2026-12-08 19:43
- **by:** Project Owner
- **decision:** Ship `EPIC_026_AUT` Part A (`S1-01` + `CrossModelAuditGateMatrix.lean`) in **EOS v1.4.0** (100% Free / AGPL-3.0). Keep `skeptic.require_different_model_family: false` by default so single-provider developers have zero first-run friction, with 1-line opt-in `true`, user-configurable `allowed_writer_models`, `allowed_auditor_models`, and `recommended_auditor_model` / recommended pairings (e.g., Gemini <-> Claude / OpenAI <-> Claude), and optional non-blocking `Same-Model Self-Audit` notice in Proof Packets. Keep Part B (`modules/autopilot/`, `S1-02`..`S3-02`, split to `IDE-20-B`) deferred cleanly until after `EPIC_024_WKT`.
- **verbatim:** "Default OFF (`skeptic.require_different_model_family: false`) so single-provider devs have zero first-run friction, with user-configurable `allowed_writer_models`, `allowed_auditor_models`, and `recommended_auditor_model` / recommended pairings (e.g., Gemini <-> Claude / OpenAI <-> Claude), optional non-blocking `Same-Model Self-Audit` notice in Proof Packets, and 1-line opt-in `true`. Defer Part B (`modules/autopilot/`)."
- **rationale:** Unlocks immediate cross-model verification and PR Proof Packet sign-off without breaking solo/single-provider users or introducing parallel worktree risk before `EPIC_024_WKT`.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner v1.4.0 Viral Growth Pack launch prompt (2026-12-08 19:28 ET).
