# EOS Proof Packets & 1-Line `Verified by EOS` GitHub PR Check — Decisions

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


## D-20261208-01 — Ship Full EPIC_021_PRF in EOS v1.4.0 (100% AGPL-3.0) with Pure Core `framework/eos_proof.py`

- **date/time (ET):** 2026-12-08 19:43
- **by:** Project Owner
- **decision:** Promote `IDE-15` and ship full `EPIC_021_PRF` in **EOS v1.4.0** (100% Free / AGPL-3.0): pure `framework/eos_proof.py` (`evaluate_pr_proof_gate()`, blast-radius `owns_paths` + `protected_paths`, receipt/`Git HEAD` drift, `DOC-13`), `epic.py gh check-pr --strict`, MCP `eos_check_pr_proof`, 5-line reusable GitHub Action / workflow + safe two-stage `workflow_run` fork-PR commenter, `PrProofGateMatrix.lean`, and 14-language RTL-safe Dashboard PR Proof Readiness panel. Protected-path creep fails by default; non-protected unowned edits warn unless `strict_scope: true`.
- **verbatim:** "Scope & Project Owner Rulings (All 100% Free / AGPL-3.0) ... EPIC_021_PRF (full): Pure `framework/eos_proof.py` (`evaluate_pr_proof_gate()`, blast-radius `owns_paths` + `protected_paths`, receipt/`Git HEAD` drift, `DOC-13`), `epic.py gh check-pr --strict`, MCP `eos_check_pr_proof`, 5-line reusable GitHub Action / workflow + safe two-stage `workflow_run` fork-PR commenter, `PrProofGateMatrix.lean`, and Dashboard PR Proof Readiness panel (14 languages + RTL)."
- **rationale:** Maximum viral developer adoption with zero SaaS tax, clean `framework/` vs. `modules/` separation, and zero `pull_request_target` RCE exposure.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner v1.4.0 Viral Growth Pack launch prompt (2026-12-08 19:28 ET).
