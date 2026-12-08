---
id: IDE-07
title: "Direct-to-Live-Swarm Messaging Rule (Never Ask Humans to Paste Into Running Chats)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_016_I18/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, board, metaswarm, rules, ux, v1.0.12]
created: "2026-12-07"
created_by: owner
updated: "2026-12-07"
---

# IDE-07 — Direct-to-Live-Swarm Messaging Rule (Never Ask Humans to Paste Into Running Chats)

## Scope

Eliminate the UX friction where an agent or ops watcher asks the human to manually locate a running chat window and copy-paste an approval, directive, or update into an already-running swarm instead of delivering it directly through the EOS Cross-Session Board (`.eos-board/`):

1. **Explicit "Message Live Swarms Directly" rule (`instructions/EOS_AGENT_RULES.md` §8.6 & `instructions/AGENTS.example.md`):**
   - Before generating a "paste this into Chat X" prompt, agents **MUST** inspect `epic.py board presence` to check whether the target epic or swarm already has a live active session on `.eos-board/`.
   - **Already authorized / non-approval update (e.g., relaying an approved decision, handoff, or priority directive):** Post it **directly** via `epic.py board post --priority high --kind directive|handoff --to @<active-agent> --epic <EPIC_DIR> --message "..."` (and `epic.py inbox add` when durable epic-level queuing is appropriate) and report the posted `MSG-...` ID + live recipient — never ask the human to hunt down the chat and paste it manually.
   - **Needs human approval first (e.g., new bug fix, scope change, destructive cleanup, or ops action):** Present the proposed message/action under `## Decisions for you` and explicitly state: *"Once you approve, I will send this directly to the running `<EPIC>` swarm on the EOS message board (no copy-pasting needed)"* — then send it immediately upon approval and confirm delivery with the `MSG-...` ID.
   - **When a copy-paste prompt IS appropriate:** Only when starting a **brand-new** session, when no live session for the target epic is active on `epic.py board presence`, or when a hard boundary prevents direct board delivery (explicitly explaining why pasting is needed).
2. **Optional CLI ergonomics (`epic.py board post --to-epic <EPIC_ID>`):**
   - Consider adding a convenience routing flag (or helper) on `epic.py board post` that resolves active recipient handle(s) currently working `<EPIC_ID>` from `.eos-board/presence.json` so agents/watchers do not have to manually parse presence output to target a running swarm (failing cleanly or recommending `OWNER_INBOX.md` / fresh-session prompt if no session is live on that epic).
3. **Coordinator pickup clarity:**
   - Reinforce in `EOS_AGENT_RULES.md` that running swarm coordinators check `epic.py board read --unread` between waves (in addition to the automatic `📣 OWNER PRIORITY DIRECTIVES` banner surfaced on `ready`, `claim`, and `status`) so mid-run directives posted by peer sessions or ops watchers are picked up promptly with zero human copy-pasting.

## Acceptance

- `instructions/EOS_AGENT_RULES.md` and `instructions/AGENTS.example.md` contain the explicit **Message Live Swarms Directly** rule (check `board presence` first; send directly when authorized; promise direct board delivery upon approval rather than asking the human to copy-paste into a running chat; reserve copy-paste prompts for new/offline sessions).
- If `--to-epic <EPIC_ID>` (or equivalent auto-routing) is added to `epic.py board post`, unit tests verify active-recipient resolution, multi-agent targeting, and clean offline fallback.
- `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md`, `CHANGELOG.md`, `README.md`, and regression tests are synchronized and `pytest -q`, `check_eos_invariants.py`, `check-rules --strict`, and `validate --strict` exit `0`.

## Key facts

- Observed in real multi-swarm dogfooding: a peer session asked the human to manually paste an approved 1-liner into a running swarm chat even though the target swarm was live on `.eos-board/presence.json`; once prompted, the agent checked presence and delivered the directive + ops findings immediately via `epic.py board post` with zero git conflicts.
- `epic.py board post` with `--priority high` / `human_owner` already triggers the automatic `📣 OWNER PRIORITY DIRECTIVES` banner on the target swarm's next `ready`, `claim`, or `status` call — the gap is primarily an explicit agent-rule directive (plus optional `--to-epic` routing ergonomics).

## History

- 2026-12-07 21:11 ET — created (deferred) as a `v1.0.12` candidate.
- 2026-12-07 21:28 ET — status deferred → moved. Promoted into EPIC_016_I18/S1-01 for EOS v1.1.0 release

## Remaining

- Promote to active work when bundling the next `v1.0.12` patch release (alongside any other upcoming UX/coordination polish items).
