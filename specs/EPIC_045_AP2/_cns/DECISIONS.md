# Autopilot v2.2 Hardening, Status Reporting, Remote CAS Leases & /cns-autopilot — Decisions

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

## D-20261213-01 — Bucket A Patch Cadence (`v2.1.1`) Before `v2.2.0`

- **date/time (ET):** 2026-12-13 13:10
- **by:** Project Owner
- **decision:** Ship `EPIC_045_AP2` Stage `S1` (`BUG-001`..`BUG-006`) as an immediate `v2.1.1` surgical patch release before starting `v2.2.0` Stage `S2` (`S2-01`..`S2-05`).
- **verbatim:** "automate all the decisions that you just told me that you recommend. Do them all."
- **rationale:** Unblocks multi-epic worktrees, stock-Python test-lab runs, non-code persona dispatch, and `codex`/`claude-code` live execution immediately with minimal risk.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** `specs/EPIC_038_APL/evidence/AUTOPILOT_READINESS_VERDICT.md` §4 Decision 1 & Gate 5 chat approval (2026-12-13 13:10 ET).

## D-20261213-02 — Option 1 Epic-Scoped Multi-Autopilot Concurrency (`S2-03`)

- **date/time (ET):** 2026-12-13 13:10
- **by:** Project Owner
- **decision:** Allow concurrent `cns dispatch --epic <E>` sessions on disjoint epics while blocking same-epic duplicates via `autopilot_<epic_slug>.lock` (`--allow-shared-epic` opt-in) and reserving `max_workers` slots atomically in `budget_reservations.json`.
- **verbatim:** "automate all the decisions that you just told me that you recommend. Do them all."
- **rationale:** Avoids artificial 1-per-repo serialization while eliminating `presence.json` TOCTOU races and same-epic worker collisions.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** `specs/EPIC_038_APL/evidence/AUTOPILOT_READINESS_VERDICT.md` §4 Decision 2 & Gate 5 chat approval (2026-12-13 13:10 ET).

## D-20261213-03 — Multi-User Remote Lease Default Policy (`S2-03`)

- **date/time (ET):** 2026-12-13 13:10
- **by:** Project Owner
- **decision:** Keep `leases.remote_enabled: false` and `leases.require_remote_lease: false` in `solo` mode, and enable `require_remote_lease: true` + `board_sync_on_wave: true` by default whenever `team.mode == "multi_user"` (clamped monotonically in `master_policy.yaml`).
- **verbatim:** "automate all the decisions that you just told me that you recommend. Do them all."
- **rationale:** Preserves zero-latency solo ergonomics while ensuring multi-user Autopilot never collides across clones.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** `specs/EPIC_038_APL/evidence/AUTOPILOT_READINESS_VERDICT.md` §4 Decision 3 & Gate 5 chat approval (2026-12-13 13:10 ET).

## D-20261213-04 — Persona `L1`/`L3` Governance Envelope Boundary (`BUG-005`)

- **date/time (ET):** 2026-12-13 13:10
- **by:** Project Owner
- **decision:** Keep `_cns/**`, `_eos/**`, `mandates.yaml`, `constitution.yaml`, and `0*.md` epic specs strictly `L3_spec_and_backlog`-locked, while allowing `L1`/`L2` cards with explicit `owns_paths` and matching non-code `persona.allowed_write_paths` (`docs/**`, `README.md`, `QUICKSTART.md`, `specs/**/evidence/**`, `specs/**/reports/**`) to claim and pass `check-pr` cleanly.
- **verbatim:** "automate all the decisions that you just told me that you recommend. Do them all."
- **rationale:** Unblocks the 9 non-code personas (`technical_writer`, `product_designer`, etc.) without relaxing governance or epic-spec immutability.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** `specs/EPIC_038_APL/evidence/AUTOPILOT_READINESS_VERDICT.md` §4 Decision 4 & Gate 5 chat approval (2026-12-13 13:10 ET).

## D-20261213-05 — Opt-In Parent-Process Loopback Token-Isolated LLM Proxy (`S2-03`)

- **date/time (ET):** 2026-12-13 13:10
- **by:** Project Owner
- **decision:** Keep `FORBIDDEN_CREDENTIAL_ENVS` strict (never leak raw `OPENAI_API_KEY`/`ANTHROPIC_API_KEY` into worker environments) and approve the opt-in parent-process loopback proxy (`127.0.0.1` + ephemeral `CNS_RUN_TOKEN`) for users who rely on hosted API keys rather than `$HOME`-persisted CLI subscriptions or local Ollama.
- **verbatim:** "automate all the decisions that you just told me that you recommend. Do them all."
- **rationale:** Preserves Layer-1 zero-key worker isolation while enabling hosted API-key runners safely.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** `specs/EPIC_038_APL/evidence/AUTOPILOT_READINESS_VERDICT.md` §4 Decision 5 & Gate 5 chat approval (2026-12-13 13:10 ET).

## D-20261213-06 — Roll Stage S1 & Stage S2 Directly Into SwarmCNS v2.2.0

- **date/time (ET):** 2026-12-13 14:15
- **by:** Project Owner
- **decision:** Ship `SwarmCNS v2.1.0` from `fdbc535`, then roll `EPIC_045_AP2` Stage `S1` (`BUG-001`..`BUG-006`) and Stage `S2` (`S2-01`..`S2-05`) directly into `SwarmCNS v2.2.0` rather than cutting an intermediate `v2.1.1` tag.
- **verbatim:** "Can you ship those V2.2 features now, or do you want to do that after we release? Just roll right into it and ship it."
- **rationale:** Delivers both the critical Autopilot patch fixes and the full v2.2.0 reporting, breaker, multi-user lease, `/swarm` bridge, and `/cns-autopilot` UX upgrade together cleanly with a single full verification and release pass.
- **supersedes:** [D-20261213-01]
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner chat directive (2026-12-13 14:15 ET).
