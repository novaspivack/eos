# EOS v1.3.0 — Selective Tracker/CRM Bridge (Jira/Linear/Trello/Notion/Salesforce) & Conversation Forking Safety — Decisions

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

## D-20261208-01 — Fold Transcript Retry-Loop Stall Detection into EPIC_019_TRK (EOS v1.3.0)

- **date/time (ET):** 2026-12-08 09:31
- **by:** Project Owner
- **decision:** Fold Transcript Retry-Loop Stall Detection (`S1-03`: bounded local JSONL tail inspection detecting N consecutive identical failing tool/command calls, pure formalizable `evaluate_retry_loop_stall_gate`, configurable `reclaim.retry_loop_threshold` defaulting to 5, wired into `assess_card_liveness()` + `sweep_stale_claims()`, plus Lean 4 proof module `RetryLoopStallGateMatrix.lean` and chaos tests in `S2-01`) directly into `EPIC_019_TRK` and ship it in `EOS v1.3.0`.
- **verbatim:** "If this is a feature that we should add, fold it into this epic, and then tell me that we're doing that. The reply can say that we're going to build that now."
- **rationale:** Community feedback highlighted a real blind spot in mtime-only transcript liveness: an agent thrashing in a failing tool-call retry loop keeps updating its transcript mtime and looks healthy until optional budget/wall-time ceilings fire. Detecting consecutive identical failing calls locally in bounded stdlib Python closes that gap with zero dependencies and zero false positives on healthy multi-step progress.
- **supersedes:** []
- **source:** Live user amendment during `EPIC_019_TRK` Wave 1 (2026-12-08 09:29 ET).

## D-20261208-02 — Permanent Dashboard UI All-Language Localization Rule & Dynamic Ratchet

- **date/time (ET):** 2026-12-08 09:36
- **by:** Project Owner
- **decision:** Codify a permanent standing rule in `AGENTS.md` requiring every new or modified Dashboard UI feature, Settings control, and `KNOWN_MODULES` display label to support every locale registered in `framework/site_assets/i18n/locales.json` (currently 14 languages, automatically expanding whenever new languages are added), enforce it dynamically via `check_dashboard_i18n_parity()` in `scripts/check_eos_invariants.py`, and backfill missing `modules.github_bridge` + new `modules.trackers` translations across all 14 catalogs in `S2-01`.
- **verbatim:** "all new features that are added to the UI (including to settings) have to support all 14 languages... And later on, if we add more than 14 languages, it has to do those too."
- **rationale:** Audit found zero unlocalized edits to `app.js`/`index.html` since `v1.1.0`, but surfaced two gaps: `modules.github_bridge` (`v1.2.0`) and `modules.trackers` (`v1.3.0`) lacked native labels across the 14 Dashboard JSON catalogs, and `AGENTS.md` + `check_eos_invariants.py` enforced only the 7 front-door doc locales rather than dynamically checking every registered Dashboard UI locale.
- **standing:** true
- **supersedes:** []
- **source:** Live user amendment during `EPIC_019_TRK` Wave 1 (2026-12-08 09:34 ET).

## D-20261208-03 — Fold 6-Ecosystem Marketplace Plugin Wrappers & Swarm Title Convention into EOS v1.3.0

- **date/time (ET):** 2026-12-08 10:28
- **by:** Project Owner
- **decision:** Fold thin, zero-dep, public-safe Marketplace plugin manifests/wrappers for all 6 major AI IDE & agent ecosystems (Antigravity Marketplace, Nous Research Hermes Agent Catalog, Claude Code Plugin Marketplace, Cursor / Grok Build Marketplace, Codex CLI / `skills.sh`, and Official MCP Registry `server.json`) plus the 2-line EOS-repo-only swarm title convention in `AGENTS.md` into `EPIC_019_TRK` (`S3-03`) before pushing `EOS v1.3.0`, re-syncing `docs/i18n/README.*.md` SHA-256 right after.
- **verbatim:** "Did you see that we just added something to the release to add wrappers around the plugins?" (referencing `.eos-board/` directives `MSG-20261208-152411-437c2e` and `MSG-20261208-141431-326fde`).
- **rationale:** Caught cleanly pre-push via EOS Direct-to-Live-Swarm Messaging; gives Nova ready-to-submit, test-verified manifests for all 6 plugin ecosystems immediately upon tagging `v1.3.0`.
- **supersedes:** []
- **source:** Cross-session board directives `MSG-20261208-152411-437c2e` and `MSG-20261208-141431-326fde` (2026-12-08 10:24 ET).
