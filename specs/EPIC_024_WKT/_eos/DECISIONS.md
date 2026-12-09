# First-Class Native Git Worktree Engine, IDE Worktree Interop & `eos rewind` — Decisions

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

## D-20261208-01 — EOS v1.5.0 Power Fleet Pack Rulings, Scope & Folded Git-Native Enhancements

- **date/time (ET):** 2026-12-08 22:36
- **by:** Project Owner
- **decision:** Ship `EPIC_024_WKT` (promoted from `IDE-18`) together with `EPIC_023_TOP` as **EOS `v1.5.0`** (100% Free / AGPL-3.0). Include: (1) live sibling-worktree containment bugfix in `card_worktree_path` & `_validate_worktree_arg`; (2) Git `< 2.38` squash-merge fallback alongside `git merge-tree --write-tree`; (3) safe pre-claim untracked-file manifest on `eos rewind` (never blind `git clean`); (4) opt-in signed commit verification (`security.require_signed_commits: false` + `pr_proof.require_signed_commits: false`, pure-stdlib `git verify-commit`) failing closed when enabled on `release --status done`, `validate --strict` (`DECISIONS.md`/policy commits), and `eos_proof.py check-pr --strict`; (5) secret-safe count-only 1-line diffstat (`diffstat: N files changed, +X/-Y`) in `## History` on `reclaim` and `rewind` (zero filenames or hunks); and (6) tag-triggered `.github/workflows/release.yml` + `skip-existing: true` in `publish-pypi.yml`.
- **verbatim:** `Ship EOS v1.5.0 (100% Free / AGPL-3.0) end-to-end across EPIC_024_WKT and EPIC_023_TOP; fold opt-in signed commit verification, secret-safe 1-line diffstat on reclaim/rewind, and tag-triggered release.yml.`
- **rationale:** Unblocks safe parallel IDE worktrees and Negative Memory rewind while closing community-requested Git-native trust and release-automation gaps cleanly in one zero-dependency release.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Initial v1.5.0 swarm prompt + `.eos-board/` directives `MSG-20261209-033139-8ff3d2` and `MSG-20261209-033544-7a4d85`.
