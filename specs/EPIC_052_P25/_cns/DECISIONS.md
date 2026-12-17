# SwarmCNS v2.5.1: OpenCode Hooks, FinOps Cache Hit % & Auto-Attribution, Auto-Import & Dashboard Service — Decisions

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

## D-20261217-01 — OpenCode card-guard targeted-edit parity with cns_card_guard.py

- **date/time (ET):** 2026-12-17 10:15
- **by:** Orchestrator
- **decision:** In `plugins/opencode-swarmcns/cns.ts` (`tool.execute.before`), unconditionally block file-creation/overwrite tools (`write`, `write_file`, `write_to_file`, `create_file`, `createfile`) and mutating shell writes targeting `_cns/EPIC.md` or `_cns/work/<ID>.md` (and legacy `_eos/`), while allowing targeted edit/patch tools (`edit`, `patch`, `multiedit`, `str_replace`, `apply_patch`) strictly on existing compliant cards (blocking creation/deletion/move or edits to non-existent cards).
- **verbatim:** none recorded
- **rationale:** Matches `plugins/antigravity-swarmcns/hooks/cns_card_guard.py` and `plugins/agent-plugin/skills/cns-card/SKILL.md` across all IDE ecosystems so agents can enrich Scope/Acceptance/Key facts on existing CLI-created cards without friction while raw hand-written card creation remains mechanically blocked.
- **supersedes:** []
- **amends:** []
- **standing:** false
- **reviewed_by_owner:** no
- **source:** Cold Cross-Model `@verifier` Round-1 P2-2 finding on `EPIC_052_P25` (`052_000_P25 §1`).
