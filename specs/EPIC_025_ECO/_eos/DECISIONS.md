# Universal Coding-Agent Ecosystem Expansion — Decisions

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


## D-20261208-01 — Ship EPIC_025_ECO Wave 1 + Live `eos://overview` Privacy Fix in v1.4.0 (100% AGPL-3.0); Defer Wave 2 to Recipes Only

- **date/time (ET):** 2026-12-08 19:43
- **by:** Project Owner
- **decision:** Promote `IDE-19` and ship `EPIC_025_ECO` Wave 1 in **EOS v1.4.0** (100% Free / AGPL-3.0): fix live `eos://overview` privacy leak in `framework/eos_mcp.py` (`exclude_private=False` & host `repo_root`), add privacy-filtered `eos://decisions`, `eos://proof-packets`, `eos://active-scope` + `McpResourcePrivacyMatrix.lean`, ship Wave 1 targets (`OpenCode`, `Cline`, `Roo`, `OpenHands` cloud hint) + zero-network Sentry/Datadog/CI log -> quarantined `BUG-*` card intake (`modules/trackers/observability.py`). Defer Wave 2 (`Factory`, `Jules`, `Amp`, `Goose`, `Zed`, card `S2-01`) to thin `examples/integrations/` recipes only (no full CLI config printers/parsers). Also encode the Sentinel-Chained Program Orchestrator rule (live board directive `MSG-20261209-003029-194b49`) into rules/skills/handbooks/Assistant Knowledge during the v1.4.0 docs pass.
- **verbatim:** "Priority bugfix: Fix live `eos://overview` privacy leak in `framework/eos_mcp.py:2864` (`exclude_private=False` & host `repo_root` at `:704`) + add privacy-filtered `eos://decisions`, `eos://proof-packets`, `eos://active-scope` + `McpResourcePrivacyMatrix.lean`. Ship Wave 1 targets (`OpenCode`, `Cline`, `Roo`, `OpenHands` cloud hint) + zero-network Sentry/Datadog/CI log -> quarantined `BUG-*` card intake (`modules/trackers/observability.py`). Defer Wave 2 (`Factory`, `Jules`, `Amp`, `Goose`, `Zed`) to thin `examples/integrations/` recipes only (do not build full CLI config printers/parsers for them)."
- **rationale:** Closes a live privacy leak immediately and delivers high-momentum OSS agent adapters + CI/Sentry bug intake cleanly without long-tail CLI maintenance bloat.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner v1.4.0 Viral Growth Pack launch prompt (2026-12-08 19:28 ET) & `MSG-20261209-003029-194b49`.
