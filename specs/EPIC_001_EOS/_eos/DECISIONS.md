# EOS Core Roadmap & Open-Source Release Prep — Decisions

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

## D-20261202-01 — Model-agnostic zero-overhead core with opt-in multi-provider dashboard chat

- **date/time (ET):** 2026-12-02 19:30
- **by:** Project Owner
- **decision:** Core EOS never calls an LLM or requires API keys; agents in Antigravity, Cursor, Claude Code, or Codex operate directly on files via `epic.py`. The optional Dashboard Assistant defaults to `$0` local deterministic grounding and supports Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, and Gemini via gitignored settings.
- **verbatim:** We can't assume everybody has Gemini; users should assign whatever local or API model they want without forcing overhead.
- **rationale:** Prevents vendor lock-in, preserves zero-dependency installation, and avoids duplicate billing when users already run inside an AI IDE.
- **supersedes:** []
- **standing:** true
- **source:** 001_000_EOS_MASTER_ORCHESTRATION.md

## D-20261202-02 — License EOS under GNU AGPLv3 with owner dual-licensing rights and zero-pollution dogfooding

- **date/time (ET):** 2026-12-02 20:13
- **by:** Project Owner
- **decision:** License EOS under the GNU Affero General Public License v3.0 (`AGPL-3.0`) so EOS is true OSI-approved open source that commercial teams can freely use on their repositories while preventing closed-source commercial forks or secret hosted SaaS wrappers, and preserving the copyright holder's right to offer commercial dual-licensed or hosted editions. Dogfood EOS's own roadmap in top-level `specs/` (never copied by `scripts/install.py`) and offer an opt-in 4-card starter epic via `--with-starter`.
- **verbatim:** Actually, I think the AGPL sounds right because I could always sell a version of it, right?
- **rationale:** Enables commercial teams to adopt EOS with zero friction (as a standalone dev tool), forces any distributed or hosted derivative to share source under AGPL-3.0, preserves full commercial dual-licensing rights for the sole copyright holder, and keeps target repositories clean on install.
- **supersedes:** []
- **standing:** true
- **source:** LICENSE
