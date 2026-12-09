# 10-Second Onboarding (uvx/eos init Repo X-Ray) & Shareable eos replay Animated Build Movies — Decisions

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


## D-20261208-01 — Ship Scoped EPIC_022_ONB in EOS v1.4.0 (100% AGPL-3.0, Safe X-Ray Defaults & Wheel-Safe Bundling)

- **date/time (ET):** 2026-12-08 19:43
- **by:** Project Owner
- **decision:** Promote `IDE-16` and ship `EPIC_022_ONB` in **EOS v1.4.0** (100% Free / AGPL-3.0) with shared wheel-safe `framework/eos_clients.py` + `pyproject.toml` bundling `"instructions" = "eos_pkg/_instructions"`, `framework/eos_init.py` (`uvx epic-operating-system init`, reversible `<!-- eos:start -->` markers, default X-Ray = docs/IDEs/lint only with `--scan-todos` strictly opt-in, interactive opt-in prompt for Cross-Model `Writer != Auditor`), `DOC-14`, `framework/eos_replay.py` (crisp SVG summary card + single-file zero-CDN step-through HTML replay, strict CSP, zero `innerHTML`), `InitSafetyGateMatrix.lean` + `ReplayExportFilterMatrix.lean`, and 14-language RTL-safe Dashboard Replay modal (`GET /api/replay/download` read-only + `POST /api/replay/export` `ctx.writable`).
- **verbatim:** "Shared wheel-safe `framework/eos_clients.py` + `pyproject.toml` bundling `\"instructions\" = \"eos_pkg/_instructions\"`, `framework/eos_init.py` (`uvx epic-operating-system init`, reversible `<!-- eos:start -->` markers, default X-Ray = docs/IDEs/lint only with `--scan-todos` strictly opt-in, interactive opt-in prompt for Cross-Model `Writer != Auditor`), `DOC-14`, `framework/eos_replay.py` (crisp SVG summary card + single-file zero-CDN step-through HTML replay, strict CSP, zero `innerHTML`), `InitSafetyGateMatrix.lean` + `ReplayExportFilterMatrix.lean`, and Dashboard Replay modal (`GET /api/replay/download` read-only + `POST /api/replay/export` `ctx.writable`, 14 languages + RTL)."
- **rationale:** Fast, zero-surprise 10-second onboarding with wheel-safe packaging and fail-closed zero-PII/XSS replay exports.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner v1.4.0 Viral Growth Pack launch prompt (2026-12-08 19:28 ET).
