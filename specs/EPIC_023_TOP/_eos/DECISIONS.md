# `eos top` Live Terminal Control Room & Empirical Multi-Agent FinOps Leaderboard — Decisions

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

## D-20261208-01 — EOS v1.5.0 Power Fleet Pack Scope Trim & Rulings

- **date/time (ET):** 2026-12-08 22:36
- **by:** Project Owner
- **decision:** Ship `EPIC_023_TOP` (promoted from `IDE-17`) together with `EPIC_024_WKT` as **EOS `v1.5.0`** (100% Free / AGPL-3.0). Honor scope trims: (1) limit `framework/eos_finops_parsers.py` v1 strictly to **Claude Code + Codex JSONL + explicit `eos usage record`** (defer OpenCode SQLite and Antigravity `.pb` parsers); (2) keep `eos usage ingest` strictly opt-in; (3) in `framework/eos_top.py`, keep 1-keystroke `p`/`r`/`d`/`l`/`q` controls and drop any inline multi-line curses text editor for `m` in favor of a simple 1-line prompt or CLI handoff.
- **verbatim:** `Limit framework/eos_finops_parsers.py v1 strictly to Claude Code + Codex JSONL + explicit eos usage record (defer OpenCode SQLite & Antigravity .pb). Drop inline curses multi-line text editor for m, using simple 1-line prompt or CLI handoff.`
- **rationale:** Keeps v1.5.0 FinOps parsers and pure-stdlib TUI razor-sharp, deterministic, and low-risk with zero external dependencies.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Initial v1.5.0 swarm prompt.
