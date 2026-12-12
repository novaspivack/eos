---
id: 038_002_APL
epic: EPIC_038_APL
title: "Circuit Breakers, Periodic Status Reporting, Multi-User/Swarm Coordination & Discoverability Audit"
status: ready_not_started
created: "2026-12-12"
---

# `038_002_APL` — Circuit Breakers, Status Reporting, Multi-User/Swarm Coordination & Discoverability Audit

This child spec governs the four deep-thinking design & audit workstreams (`S2-02`, `S2-03`, `S2-04`, and `S3-01`) that pair with the empirical lab trials (`S2-01`) to determine exactly what should ship as a **quick patch (`v1.10.x`)** vs. a **follow-on feature epic (`v1.11.0+`)**.

---

## 1. Periodic Status Reports & Durable Status Record (`S2-02`)

### Problem Statement
Long-running Autopilot sessions (hours or days) face a classic UX dilemma:
- Reporting on every micro-step is noisy and annoying.
- Staying silent leaves the user blind and forces expensive re-reads of raw JSONL logs when the user asks *"What's the status?"*.

### Required Design Specification (Output of `S2-02`)
Design a lightweight, `$0`-generated **Autopilot Status Reporting & Digest Subsystem**:

1. **Configurable Cadence & Event Triggers (`autopilot.reporting:` in `eos_repo_config.yaml`):**
   - Event triggers (independent booleans, sensible defaults):
     - `on_blocker_or_question: true` *(default ON — always alert immediately on emergency stop, blocking `DEC-*`, or `wait-human`)*
     - `on_goal_complete: true` *(default ON — report when an epic/milestone/goal completes)*
     - `on_task_complete: false` *(opt-in for short sprints; off by default for multi-day runs)*
   - Periodic schedule (`schedule: off | hourly | daily | custom_minutes` — default `daily` for multi-day runs, `off` for `--once`):
     - Driven deterministically by wall-clock elapsed delta at wave boundaries / heartbeat ticks (zero extra LLM calls!).
2. **Durable Human-Readable Status Record:**
   - Append-only structured history: `.eos-local/autopilot_status_log.jsonl` (`0o600`, secret-scrubbed, bounded FIFO ring).
   - Live rendered summary: `.eos-local/AUTOPILOT_STATUS.md` (and/or `_eos/generated/AUTOPILOT_STATUS.md` for non-private facts, strictly respecting `PRIV-06`) showing:
     - Active run state (`running`, `paused_awaiting_human`, `stopped_breaker`, `idle`, `completed`)
     - Progress since last report (cards completed, cards in progress, cards held/blocked, spend/budget band)
     - Current blocker/question (if any) and exact 1-command resume action
   - Instant *"What's the status?"* read path:
     - CLI: `epic.py autopilot report [--since 24h] [--history 10] [--json]`
     - MCP: `eos_autopilot_report` (read-only, `exclude_private`-safe) so any IDE chat can answer *"What's the status of Autopilot?"* in 1 tool call with zero log trawling
     - Optional `.eos-board/` digest post (`--post-status-to-board`) + signed webhook event (`autopilot_status_digest`) for Slack/Discord/email notification bridges.

---

## 2. Circuit Breakers, Stuck-Loop Edge Cases & Non-Annoying Stop-and-Ask UX (`S2-02`)

### Audit Scope
Inspect `modules/autopilot/autopilot.py`, `watchdog.py`, `framework/eos_autopilot_kernel.py`, `framework/eos_control_loops.py`, and `S2-01` empirical results to design a **4-Tier Escalation Matrix** that keeps Autopilot genuinely autonomous during healthy runs while guaranteeing hard stops in emergencies:

| Tier | Condition Examples | Autopilot Action | User Interruption? |
| :--- | :--- | :--- | :--- |
| **Tier 0 — Auto-Continue** | Normal card completion, clean `3A` self-heal with monotonic test progress (`failed_new < failed_prev`), bounded `--kind consult` resolved | Log to `ResultsLedger` + status log; keep advancing DAG | **None** (batched into configured cadence) |
| **Tier 1 — Warn & Continue** | Budget enters `amber` (`60%`), non-blocking lint warning, single-card verify slowness | Downshift workers to `1`; append warning to Status Record; keep advancing | **None** (visible in next status digest) |
| **Tier 2 — Quarantine Card & Continue Siblings** | Single card hits `max_self_heal_retries`, identical failure signature, empty diff, `owns_paths` scope violation, or blocking `DEC-*` on ONE branch | Rewind/hold **only that card** (`status: blocked` or `held` + `quarantine_until_human` so next cron tick cannot infinitely re-claim it), post structured Owner Inbox card, **continue unrelated ready cards** instead of aborting the whole wave (`autopilot.py:3460` fix candidate!) | **Targeted Owner Inbox alert** (non-fatal to independent work) |
| **Tier 3 — Emergency Hard Halt (Stop-and-Ask)** | Budget `orange`/`red` or session `--max-cost-usd` cap, `kill-switch`, `protected_paths` / security violation, cyclic deadlock (`reflex→autopilot→fail→rewind`), consecutive multi-card failure fuse (e.g., `>= 3` consecutive card failures across an epic), `mandate_epoch` mismatch, or unrecoverable crash journal | Halt entire Autopilot run cleanly, archive dirty worktrees, write structured **Stop-and-Ask Handoff** to Status Record + `.eos-board/` + `_eos/OWNER_INBOX.md`: *(1) Exact `why_stopped` reason, (2) What succeeded before stopping, (3) Exact question/decision needed from the human, (4) Exact 1-line command to resume* | **Immediate Alert** |

### Specific Missing Breakers to Evaluate
1. **Mid-turn silent stall / repetitive-output breaker:** Detect runners that produce zero output (or identical repeated lines) for `idle_timeout_seconds` (e.g., `120s`) without waiting for full `timeout_seconds` (`600s`).
2. **Cross-invocation poison-card cooldown/quarantine:** Ensure a card that fails & rewinds to `todo` in run #1 is NOT immediately re-claimed in an infinite loop by run #2 (e.g., `eos service` cron tick every 5m).
3. **Consecutive epic-wide failure fuse:** Stop if `N` distinct cards fail consecutively (`max_consecutive_failures`, default `3`), catching broken repo environments (missing dependency, broken CI DB, expired auth token) before burning budget across 20 cards.
4. **Session-scoped caps:** `--max-cost-usd`, `--max-cards`, `--max-wall-minutes` in addition to daily/hourly caps.

---

## 3. Multi-User, Multi-Chat & Antigravity `/swarm` vs. Cross-IDE Audit (`S2-03`)

### Question A — Multiple Human Users Running Autopilot on the Same Repo (`team.mode: multi_user`)
- Audit how User A's local Autopilot and User B's local Autopilot coordinate via Git + `.eos-board/` (`refs/eos/users/<handle>`).
- **Key Gap Identified:** `modules/autopilot/autopilot.py` currently has **zero** integration with `framework/eos_leases.py` (Remote Git CAS Leases shipped in `v1.10.0`). Without remote CAS lease acquisition prior to local worktree dispatch in `multi_user` mode, two remote users' Autopilots could claim the same card simultaneously before pushing!
- Produce an exact design for optional `require_remote_lease` in `multi_user` mode + automatic `.eos-board/` presence/message sync on wave boundaries.

### Question B — Multiple Concurrent Autopilots in Separate Chats / Same IDE
- Audit what happens today when 2 local `eos dispatch` processes run concurrently in one checkout:
  - Does `reconcile_autopilot_crash_journal()` (`autopilot.py:734, 2733`) safely skip entries owned by another *live* `owner_pid`, or can Dispatcher #2 mistakenly rewind Dispatcher #1's active journal entry?
  - How should concurrency policy work? Compare:
    - **Option 1 (Epic-Scoped Multi-Autopilot — Recommended):** Allow multiple concurrent Autopilots on the **same repo** when targeting **disjoint `--epic` scopes** (with per-epic lock/lease + shared global `master_policy.yaml` budget & worker ceiling), while refusing two uncoordinated Autopilots on the **same epic** unless `--allow-shared-epic` is passed.
    - **Option 2 (Strict Single Autopilot per Repo):** Lock `.eos-local/autopilot_daemon.lock` repo-wide so only 1 Autopilot dispatcher can run per repo at a time.

### Question C — Autopilot + Antigravity `/swarm` vs. Non-Swarm IDEs
- Map the full runner/orchestration capability matrix:
  1. **Antigravity IDE (`/swarm`):** Can Autopilot spawn or supervise one or more `/swarm` waves (e.g., via Antigravity Conversations HTTP API / sentinel chain / board protocol), and how should `evaluate_control_loop_authority_gate()` distinguish *Autopilot supervising a `/swarm`* from *uncoordinated Autopilot colliding with a manual `/swarm`* (currently `multi_swarm` unconditionally denies `actor="autopilot"`)?
  2. **Other IDEs & Headless CLIs (Claude Code, Codex, OpenCode, Cursor, Zed/ACP, local Ollama/vLLM):** Specify exact working argv flags, permission modes, credential/auth handling (without weakening `FORBIDDEN_CREDENTIAL_ENVS` leak protection!), and how multi-worker parallelism works natively via EOS's `ThreadPoolExecutor` + isolated sibling `eos_worktree`s even in IDEs that lack `/swarm`.

---

## 4. Discoverability, `/eos-autopilot` Slash Command & Docs/Handbooks Audit (`S2-04`)

Audit every user-facing entry point to ensure users actually discover and trust Autopilot, Panels, Teams, and Workflows:

1. **New `/eos-autopilot` Slash Command & Skill (`plugins/antigravity-eos/skills/eos-autopilot/SKILL.md` + cross-IDE mirrors):**
   - Mirror the ergonomics of `/swarm`, `/eos-flow`, `/eos-panel`, and `/eos-govern`:
     - `/eos-autopilot status` → instant human-readable Status Record + budget band + active workers
     - `/eos-autopilot dry-run <epic>` → safe `$0` gate preview showing which cards, personas, models, and dials apply
     - `/eos-autopilot start <epic> [--profile basic|engineer] [--max-waves 2] [--budget-cap-usd 5] [--report daily|on-task|on-blocker]` → interactive pre-flight confirmation (autonomy level, runner, stopping conditions, reporting cadence) before launching
     - `/eos-autopilot stop` → instant `<= 5s` kill-switch / freeze
   - Works cleanly in Antigravity, Claude Code, Codex, Cursor, and OpenCode.
2. **Front-Door Docs (`README.md`, `QUICKSTART.md`, `docs/handbooks/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`):**
   - Add a scannable **"Choose Your Autonomy Level"** table (Level 0 Solo → Level 1 `/eos-next` → Level 2 `/swarm` + Teams/Panels/Workflows → Level 3 Autopilot Canary → Level 4 Bounded Multi-Wave Autopilot → Level 5 Reflex-Driven Continuous Autopilot).
   - Add a 60-second **Try Autopilot Safely (`examples/advanced-test-lab/`)** link alongside `examples/collision-lab/`.
   - Audit Dashboard **Modules → Autopilot** panel to verify whether status reports, reporting cadence settings, and `why_stopped` handoffs are visible in all 14 locales.

---

## 5. Triage Rubric: Quick Patch (`v1.10.x`) vs. Dedicated Feature Epic (`v1.11.0+`) (`S3-01`)

`S3-01` consolidates `S2-01`..`S2-04` into `specs/EPIC_038_APL/evidence/AUTOPILOT_READINESS_VERDICT.md` and cards every finding using strict criteria:

- **Immediate Patch Candidates (`v1.10.x`):** Small (`< ~150 LOC`), zero-schema-break bug fixes uncovered during live trials (e.g., broken default runner flags, crash-journal multi-PID race bug, `dispatch_multi_wave` stopping healthy sibling cards, doc typos/missing quickstart commands).
- **Dedicated Follow-On Epic (`EPIC_039_*` / `v1.11.0`):** Larger capabilities requiring formal Lean 4 / TLA+ gate updates, 14-language Dashboard UI localization, MCP schema additions, and handbook updates (e.g., Periodic Status Reporting + Status Record + `eos_autopilot_report` MCP, `/eos-autopilot` 18th skill, Remote CAS Lease Autopilot integration, idle-stall breaker, Antigravity `/swarm` supervisor bridge).
- **Zero Dropped Balls:** Every P0/P1/P2 finding is carded (`epic.py new`) with explicit `spec:`, `owns_paths:`, and acceptance criteria before `S3-01` closes.
