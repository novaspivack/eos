---
id: BREAKERS_AND_REPORTING_AUDIT
epic: EPIC_038_APL
card: S2-02
specs:
  - 038_000_APL_MASTER_ORCHESTRATION.md
  - 038_002_APL_BREAKERS_REPORTING_COORDINATION_AND_UX_AUDIT.md
status: complete
created: "2026-12-13"
---

# Autopilot Circuit Breakers, Stuck-Loop Guards, Periodic Status Reporting & Stop-and-Ask UX Audit (`S2-02`)

**Executive Verdict:** SwarmCNS Autopilot possesses a strong Layer-1 safety kernel (`framework/cns_autopilot_kernel.py`), a fast process-group watchdog (`modules/autopilot/watchdog.py`), and formalizable finite gates (`framework/cns_v19_gates.py`, `framework/cns_control_loops.py`). However, a forensic code audit uncovered **six concrete breaker/state-machine defects**, **four missing operational guards**, and **zero periodic status reporting or durable Stop-and-Ask handoff surfaces**. Together, these gaps cause unattended multi-wave or service-tick runs to either abort healthy sibling work on a single card failure, fail silently on claim/journal errors, remain blocked after `kill-switch clear`, or repeatedly re-claim poison cards—while leaving operators blind without trawling raw logs.

This audit grounds every finding in exact `path:line` anchors, specifies the exact YAML/JSONL/Markdown/CLI/MCP contracts for `$0` status reporting, defines the **4-Tier Escalation Matrix**, and partitions remediation into **immediate surgical patches (`< ~150 LOC`)** versus a **dedicated follow-on epic (`v2.2.0+`)**.

---

## 1. Periodic Status Reports & Durable Status Record

### 1.1 Current Baseline & Code-Grounded Gaps

| Surface | Verified Codebase Anchor | Current Behavior & Gap |
| :--- | :--- | :--- |
| **CLI `dispatch` output** | `modules/autopilot/autopilot.py:3694-3714` | Prints a 1-line summary (`autopilot dispatch ...` / `autopilot multi-wave ...`) or raw JSON at process exit. Emits zero periodic digests during multi-wave or multi-hour execution. |
| **CLI `cns autopilot status`** | `framework/epic.py:24519-24594` | Reports point-in-time config, profile, kill-switch, `board_paused`, budget band, active presence count, and `ResultsLedger` win/loss totals. Has **zero** active run state (`paused_awaiting_human`, `stopped_breaker`), zero `why_stopped`, zero delta-since-last-report, and zero 1-command resume hint. |
| **MCP `cns_autopilot_status`** | `framework/cns_mcp.py:5904-6065`, `7965-7981` | Exposes capability profiles, budget band, kill-switch, agent registry, and `ResultsLedger` summary. Does not expose active journal phase, breaker trips, `why_stopped`, or a rendered status digest; answering *"What is the status?"* requires additional manual reads of `.cns-local/` and board files. |
| **Dashboard `site_snapshot`** | `modules/autopilot/autopilot.py:3600-3663` | Exposes `journal_active_count`, `budget`, `results_ledger`, `runners`, `autopilot_frozen`, `canary_active`, `cooloff_active`, `kill_switch_active`, and `board_paused`. Has zero reporting cadence config, zero status history log, and zero Stop-and-Ask handoff fields. |
| **Config Loader & Validator** | `framework/cns_config.py:3855-3978`, `4439-4508` | `load_autopilot_config()` and `validate_autopilot_config()` recognize `enabled`, `profile`, `max_workers`, `require_worktree_isolation`, `allow_spi_plugins`, `daily_cap_usd`, `allow`/`deny` capabilities, and `cognitive_methodologies`. Zero `autopilot.reporting` schema exists. |
| **Outbound Webhooks** | `framework/cns_webhooks.py:65-77` | `SUPPORTED_EVENTS` defines `needs_human_decision`, `human_permission_required`, `budget_exceeded`, `circuit_breaker_tripped`, `paused`, `resumed`, `card_done`, `gate_closed`, `sentinel_ready`, `stale_evidence_detected`, `custom`. Missing `autopilot_status_digest`, and `modules/autopilot/autopilot.py` has zero network calls (by design per `modules/autopilot/autopilot.py:3`), so webhook emission must be bridged cleanly in the CLI/service wrapper layer. |

---

### 1.2 Exact YAML Config Schema (`autopilot.reporting:` in `cns_repo_config.yaml`)

Add an optional `reporting:` mapping under `autopilot:` in `cns_repo_config.yaml`, parsed by `load_autopilot_reporting_config()` and validated by `validate_autopilot_reporting_config()` in `framework/cns_config.py`, with monotonic clamping from `master_policy.yaml`:

```yaml
autopilot:
  enabled: true
  reporting:
    on_blocker_or_question: true      # bool (default: true) — immediate report on Tier 2 quarantine, Tier 3 halt, DEC-*, or awaiting: human
    on_goal_complete: true            # bool (default: true) — report when target epic/multi-wave goal finishes cleanly
    on_task_complete: false           # bool (default: false) — opt-in per-card digest for short sprints
    schedule: daily                   # enum: off | hourly | daily | custom_minutes (default: daily for multi-wave/daemon, off for --once)
    custom_minutes: null              # int|null (5..10080) — required when schedule == custom_minutes; ignored otherwise
    post_to_board: false              # bool (default: false) — mirrors --post-status-to-board
    render_tracked_status_md: false   # bool (default: false) — opt-in PRIV-06-filtered _cns/generated/AUTOPILOT_STATUS.md
    webhook_digest: false             # bool (default: false) — emit signed autopilot_status_digest event via cns_webhooks outside modules/autopilot/
    history_limit: 200                # int (50..2000, default: 200) — bounded FIFO ring for autopilot_status_log.jsonl
```

#### Validation & Monotonic `master_policy.yaml` Clamping Rules

1. **Enum & Range Checks (`validate_autopilot_reporting_config`):**
   - `on_blocker_or_question`, `on_goal_complete`, `on_task_complete`, `post_to_board`, `render_tracked_status_md`, `webhook_digest` must be `bool` if present.
   - `schedule` must be one of `("off", "hourly", "daily", "custom_minutes")`.
   - When `schedule == "custom_minutes"`, `custom_minutes` must be a non-bool `int` in `[5, 10080]` (`5 min` floor prevents noisy tight loops; `7 day` ceiling).
   - `history_limit` must be a non-bool `int` in `[50, 2000]` (aligns with `ResultsLedger` `MAX_LEDGER_ENTRIES_CAP = 2000` at `framework/cns_autopilot_kernel.py:204-205`).
2. **Monotonic Policy Clamping (`master_policy.yaml`):**
   - `master_policy.yaml` can force `on_blocker_or_question: true` (safety alerts cannot be silenced below policy), force `render_tracked_status_md: false` / `webhook_digest: false`, or clamp `custom_minutes` **upward** (`max(repo_minutes, policy_min_minutes)`) to suppress noisy reporting.
   - If `autopilot_v2` / `--once` single-pass mode runs without explicit `schedule` override, `effective_schedule` defaults to `"off"` for `--once` and `"daily"` for `--multi-wave` or `cns service` continuous loops.
3. **`$0` Deterministic Trigger Evaluation (Zero Extra LLM Calls):**
   - Trigger checks execute purely in Python at three deterministic boundaries: (a) `dispatch_epic()` / `dispatch_multi_wave()` wave boundaries (`modules/autopilot/autopilot.py:3387, 3462`), (b) `watchdog.py` `heartbeat_fn` ticks (`modules/autopilot/watchdog.py:389-395`) using wall-clock delta `now_ts - last_report_ts >= interval_seconds`, and (c) Tier 2 / Tier 3 breaker or `DEC-*` / `awaiting: human` transitions (`on_blocker_or_question`).

---

### 1.3 Durable Status Record Schema (`0o600` JSONL + `AUTOPILOT_STATUS.md` + `PRIV-06`)

#### A. Append-Only Structured Log: `.cns-local/autopilot_status_log.jsonl` (`0o600`)

- **Path & Security:** `cns_config.resolve_repo_state_dir(repo_root, ".cns-local", ".eos-local") / "autopilot_status_log.jsonl"`. Protected by symlink/boundary validation (`_assert_safe_boundary_file`, `O_NOFOLLOW`), dedicated non-nested file lock `.cns-local/autopilot_status.lock` (never nested inside `epic_lock` or `board_lock`), `0o600` permissions, secret/host-path scrubbing (`cns_autopilot_kernel.scrub_secrets` + `scrub_obj_secrets` at `framework/cns_autopilot_kernel.py:808-829`), and bounded FIFO eviction to `history_limit` lines on rewrite.
- **Line Schema (1 JSON object per line):**

```json
{
  "schema_version": 1,
  "seq": 42,
  "ts_utc": "2026-12-13T16:00:00Z",
  "ts_epoch": 1797177600.0,
  "trigger": "blocker_or_question",
  "run_id": "ap-session-8f3a1c2d",
  "epic_id": "EPIC_038_APL",
  "state": "stopped_breaker",
  "escalation_tier": 3,
  "runner": "codex",
  "profile": "engineer",
  "progress": {
    "cards_completed_session": 3,
    "cards_completed_since_last_report": 1,
    "cards_in_progress": 0,
    "cards_held_blocked": 1,
    "cards_remaining_ready": 4,
    "waves_executed": 2,
    "wave_current": 2
  },
  "budget": {
    "spend_band": "amber",
    "spent_usd_24h": 12.40,
    "cap_usd_24h": 20.00,
    "session_cost_usd": 1.85,
    "session_cap_usd": 5.00,
    "invocations_last_hour": 6,
    "wall_minutes_last_hour": 18.5
  },
  "breakers": {
    "kill_switch_active": false,
    "board_paused": false,
    "autopilot_frozen": false,
    "canary_active": false,
    "cooloff_active": false,
    "consecutive_failures": 3,
    "quarantined_cards": ["EPIC_038_APL/S2-09"]
  },
  "why_stopped": {
    "code": "consecutive_epic_failures_exceeded",
    "summary": "3 consecutive card runs failed verification with missing dependency error."
  },
  "what_succeeded": [
    "EPIC_038_APL/S1-01",
    "EPIC_038_APL/S1-02"
  ],
  "blockers": [
    {
      "card_uid": "EPIC_038_APL/S2-09",
      "kind": "quarantined_card",
      "decision_id": null,
      "reason": "repeat_failure_signature:sha256:9a1f...",
      "quarantine_until_human": true
    }
  ],
  "question_for_human": "Install missing test dependency or unquarantine S2-09 after fixing environment?",
  "resume_command": "cns dispatch --epic specs/EPIC_038_APL --multi-wave --max-waves 2 --runner codex --profile engineer",
  "is_private": false
}
```

#### B. Human-Readable Status Record (`AUTOPILOT_STATUS.md`) & `PRIV-06` Dual-Surface Split

To honor `PRIV-06` (`framework/cns_privacy.py`, `framework/cns_publish_audit.py:496, 1546`, `framework/cns_autopilot_kernel.py:2222-2351`):

1. **Primary Local Status Record (gitignored `0o600`):** `.cns-local/AUTOPILOT_STATUS.md`
   - Always updated atomically (`_atomic_write_text_0600`) whenever a log entry is emitted.
   - Secret-scrubbed (`scrub_secrets`), allowed to summarize local/private epics for the local owner on their machine.
2. **Optional Tracked Status Record (opt-in `render_tracked_status_md: true`):** `<epic>/_cns/generated/AUTOPILOT_STATUS.md` (or `_cns/generated/AUTOPILOT_STATUS.md`)
   - **Strictly `PRIV-06`-filtered (`exclude_private=True`):** all records where `_is_private_record(...)` or `_is_private_text_hint(...)` (`framework/cns_autopilot_kernel.py:2277-2351`) returns `True` MUST be omitted or redacted via `_scrub_private_refs()` (`framework/cns_mcp.py:1566-1584`).
   - **Zero `OWNER_INBOX_LEAK`:** Must NEVER embed raw `OWNER_INBOX.md` body content into tracked Markdown (`framework/cns_publish_audit.py:496`); reference only entry IDs (e.g., `OI-20261213-160000-001`) and public `DEC-*` IDs.
   - Never emitted inside a `public` repo when the target epic belongs to a private stream.

**Canonical `AUTOPILOT_STATUS.md` Layout:**

```markdown
# Autopilot Status — <EPIC_OR_REPO>

- **State:** `stopped_breaker` (Tier 3 — Emergency Hard Halt)
- **Updated:** 2026-12-13T16:00:00Z (`trigger: blocker_or_question`, `run_id: ap-session-8f3a1c2d`)
- **Runner / Profile:** `codex` / `engineer` · **Budget:** `amber` ($12.40 / $20.00 daily; $1.85 / $5.00 session)

## Progress Since Last Report
- Completed this window: 1 card (`EPIC_038_APL/S1-02`) · Session total: 2 done, 1 held/blocked, 4 ready

## What Succeeded Before Stopping
- `EPIC_038_APL/S1-01` (verified + audited)
- `EPIC_038_APL/S1-02` (verified + audited)

## Why Stopped & Question For Human
- **Why stopped (`consecutive_epic_failures_exceeded`):** 3 consecutive card runs failed verification.
- **Quarantined / Blocked:** `EPIC_038_APL/S2-09` (`repeat_failure_signature`)
- **Question:** Fix the failing environment or resolve pending `DEC-*` before resuming.

## Resume Command
```bash
cns dispatch --epic specs/EPIC_038_APL --multi-wave --max-waves 2 --runner codex --profile engineer
```
```

#### C. Outbound Webhook Digest Bridge

Add `"autopilot_status_digest"` to `SUPPORTED_EVENTS` in `framework/cns_webhooks.py:65-77`. When `reporting.webhook_digest: true` (or `--post-status-to-board` / CLI dispatch wrapper runs), the CLI/service layer (never `modules/autopilot/autopilot.py` itself, preserving the zero-network AST invariant) calls `cns_webhooks.dispatch_event(repo_root, "autopilot_status_digest", payload)` with `exclude_private=True` scrubbing applied.

---

### 1.4 One-Call *"What is the status?"* Read Contract (CLI & MCP)

#### A. CLI: `cns autopilot report`

```bash
cns autopilot report [--epic <EPIC>] [--since 24h] [--history 10] [--post-status-to-board] [--exclude-private] [--repo <PATH>] [--json]
```

- **Flags:**
  - `--since <DURATION|ISO>`: relative window (`30m`, `24h`, `7d`) or UTC ISO-8601 timestamp (default `"24h"`).
  - `--history <N>`: max recent status log entries (`1..100`, default `10`).
  - `--epic <EPIC>`: optional epic ID/path filter.
  - `--post-status-to-board`: posts the secret-scrubbed, `PRIV-06`-filtered digest as a `kind="status"` message on `.cns-board/` (refuses if `--exclude-private` is omitted on a private stream in `multi_user` mode without local self).
  - `--exclude-private`: forces `PRIV-06` filtering (auto-enforced when `team.mode == "multi_user"`).
  - `--json`: emits deterministic machine-readable payload matching `cns_autopilot_report`.
- **Exit Codes:** `0` on valid read (regardless of whether Autopilot state is `idle`, `running`, `completed`, `paused_awaiting_human`, or `stopped_breaker`, matching `cns autopilot status` at `framework/epic.py:24594`); `1` only on corrupted storage or policy error.

#### B. MCP: `cns_autopilot_report`

- **Registration (`framework/cns_mcp.py`):** `name="cns_autopilot_report"`, `tier="read"`, `effect_class="read"`.
- **Privacy & Multi-User Hardening:** Must invoke `_resolve_mcp_exclude_private(server, args)` (`framework/cns_mcp.py:5905`), filter entries with `_is_autopilot_record_private(...)` + `_scrub_private_refs(...)` (`framework/cns_mcp.py:1496-1585`), sanitize paths with `_sanitize_repo_relative_path()`, and wrap peer-authored reasons/questions with `cns_security.fence_untrusted(..., kind="peer_content")` when `multi_user` trust tier is not `local_self` (matching `_tool_autopilot_status` at `framework/cns_mcp.py:5942-5973`).
- **Input JSON Schema:**

```json
{
  "type": "object",
  "properties": {
    "since": { "type": "string", "default": "24h", "description": "Window filter: 1h, 24h, 7d, or ISO-8601 timestamp." },
    "history": { "type": "integer", "minimum": 1, "maximum": 100, "default": 10 },
    "epic": { "type": "string", "description": "Optional epic ID or repo-relative path filter." },
    "include_markdown": { "type": "boolean", "default": true },
    "exclude_private": { "type": "boolean" }
  },
  "additionalProperties": false
}
```

- **Output Contract:** Returns `{ok, profile, exclude_private, gate_verdict, state, escalation_tier, summary_one_liner, active_run, progress_since_last_report, budget, breakers, blockers, why_stopped, what_succeeded, question_for_human, resume_command, history, status_markdown, status_md_path, log_path}` so any IDE chat answers *"What is the status of Autopilot?"* in **1 tool call**.

---

## 2. Circuit Breakers, Stuck-Loop Guards & 4-Tier Escalation Matrix

### 2.1 Existing Circuit Breakers Inventory (Verified)

| Breaker / Guard | Codebase Anchor | Enforced Invariant |
| :--- | :--- | :--- |
| **8-Precondition + Quarantine + Topology Dispatch Gate** | `framework/cns_autopilot_kernel.py:1075-1143`, `modules/autopilot/autopilot.py:2928-2947` | Denies launch unless `module_enabled`, `kill_switch_active=False`, `board_paused=False`, `budget_allows_launch`, `worktree_isolated`, `within_concurrency_cap`, `card_ready_unclaimed`, `profile_allows_card`, `check_card_inbox_quarantine` (`kernel:974-1072`), and `evaluate_control_loop_authority_gate` (`cns_control_loops.py:211-269`) pass. |
| **Spend Bands, Reservations & Hourly Rate Caps** | `framework/cns_autopilot_kernel.py:866-936`, `4569-4721`, `4724-4824`; `modules/autopilot/autopilot.py:219-363` | Reserves `$0.50` (`DEFAULT_RUN_RESERVATION_USD`, `kernel:212`) per slot under `autopilot_dispatch_lock`; enforces `12` invocations/hr and `90` wall min/hr (`kernel:213-214`); downshifts workers to `1` in `amber`, freezes new launches in `orange`, hard-halts in `red`. |
| **Global `<= 5s` Kill-Switch & Targeted PGID Sweep** | `framework/cns_board.py:4343-4625`, `4703-4805`; `modules/autopilot/autopilot.py:126-158` | Fails closed on corrupt/symlinked `kill_switch.json`, pauses board, sends `SIGTERM -> grace -> SIGKILL` to managed PGIDs and journal-active PIDs. |
| **Process-Group Watchdog & `25ms` Halt Poll** | `modules/autopilot/watchdog.py:245-464`, `118-179`, `212-242`; `modules/autopilot/autopilot.py:1864-1895` | Polls every `25ms` (`watchdog.py:41`) for kill-switch, board pause, `autopilot_frozen`, `mandate_epoch` drift, `rollback_fence_active`, live `hard_halt` budget, and wall deadline; kills child PGID + `CNS_RUN_TOKEN` descendants + runs `200ms` mtime quiet check. |
| **4-Phase Crash Journal & No Exit-0 Phantom Wins** | `framework/cns_autopilot_kernel.py:228-243`, `4847-5021`; `modules/autopilot/autopilot.py:738-851`, `2072-2079` | Blocks direct `CLAIMED`/`RUNNING -> DONE`/`PR_OPENED` (`NoUnverifiedExit0Win`); reconciles dead `owner_pid`/`child_pid` journal rows on startup. |
| **Diff Scope, Read-Only Persona & Diff-Size Breakers** | `modules/autopilot/autopilot.py:854-901`, `2081-2096`, `2133-2211` | Rejects `empty_diff`, `protected_paths`/`holdout` writes, out-of-`owns_paths` diffs, code writes by `can_edit_code=false` personas, and diffs exceeding `max_card_files=25` / `max_card_loc=1500` (`HELD` + `status="blocked"` + rewind). |
| **3A Self-Heal Oscillation & 3-Wave Churn Gates** | `framework/cns_v19_gates.py:85-117`; `framework/cns_autopilot_kernel.py:5038-5280`; `modules/autopilot/autopilot.py:2238-2367` | Normalizes failure signatures (`_normalize_retry_loop_text`), enforces monotonic test progress, detects inverse-patch flip-flops and 3-wave non-win churn in `.cns-local/wave_history.json`, caps per-card retries (`2`) and 24h epic retries (`10`). |
| **Cyclic Deadlock Detector** | `framework/cns_control_loops.py:827-1028`; `modules/autopilot/autopilot.py:2915-2926`, `3123-3125` | Detects `reflex -> autopilot -> fail -> rewind` loops (`max_cycles=2` in `3600s` window). *(See §2.2.4 for critical wiring defect.)* |
| **Canary, Cooloff, Freeze, Fence & Auto-PR Rate Fuse** | `framework/cns_mandates.py:1521-1763`; `modules/autopilot/autopilot.py:173-187`, `1254-1458`, `3410-3445` | Clamps Canary (`max_workers=1, max_waves=1`), Cooloff (`auto_pr=off, max_waves=1`), `arbiter_cascade_limit`, and Draft-only Auto-PR gate (`cns_v19_gates.py:137-164`). |

---

### 2.2 Forensic Audit of Broken & Missing Breakers

#### 1. Single-Card Failure Aborting All Remaining Waves in `dispatch_multi_wave()` (CRITICAL BUG)
- **Exact Anchors:** `modules/autopilot/autopilot.py:3388`, `3467-3468`.
- **Root Cause:** `dispatch_epic()` sets `base_summary["ok"] = bool(results) and all(bool(r.get("ok")) for r in results)` (`line 3388`). Then `dispatch_multi_wave()` breaks immediately on any non-ok wave:
  ```python
  if not dispatched_cards:
      break
  if not wave_res.get("ok"):
      break
  ```
- **Failure Impact:** If Wave 1 runs Card A (passes) and Card B (fails verification or hits `diff_size_exceeded` -> `HELD`), `wave_res["ok"]` is `False`, aborting Waves 2..N for all unrelated healthy cards in the DAG.
- **Required Fix:** Differentiate **Tier 2 card-scoped failures** (quarantine/hold the failing card, continue waves if independent ready candidates remain and consecutive-failure fuse is clear) from **Tier 3 fatal wave/repo halts** (`kill_switch_active`, `board_paused`, `autopilot_frozen`, `rollback_fence_active`, `hard_cap_breached`, `spend_band == "red"`, `consecutive_failures >= max_consecutive_failures`, or session caps reached).
- **Classification:** **Small Surgical Patch (`< ~45 LOC`)**.

#### 2. Silent `claim_card` Exception Swallow & Orphaned Worktree/Card Window (CRITICAL BUG)
- **Exact Anchors:** `modules/autopilot/autopilot.py:3204-3255`, `3387-3389`.
- **Root Cause:** Inside the sequential claim loop (`3190-3274`), a single broad `try: ... except Exception:` (`3204-3255`) wraps `epic_mod.claim_card(...)` (`3205-3215`), `epic_mod.load_cards(ep)` (`3216`), `epic_mod.card_worktree_path(...)` (`3225`), and `cns_autopilot_kernel.create_journal_entry(...)` (`3226-3241`). On *any* exception, lines `3242-3255` reconcile the budget reservation with `attempt_outcome="released_claim_race", record_usage=False`, and `continue` silently.
- **Compound Landmines Found:**
  1. **Orphaned Claim + Worktree Leak:** If `claim_card` (`3205`) succeeds (marking the card `in_progress` and creating a sibling Git worktree) and `create_journal_entry` (`3226`) throws (e.g., disk full, lock permission error, or policy error), `except Exception:` skips creating the journal row and never calls `epic_mod.release_card` or `archive_and_rewind_failed_run`. The card remains stuck `in_progress` with no journal entry, invisible to `reconcile_autopilot_crash_journal()`!
  2. **Zero Diagnostic Signal:** `base_summary` (`3387-3389`) has no `claim_errors` field. When all claims fail, `dispatch_epic()` returns `ok=False`, `gate_allowed=True`, `gate_reason="allow_dispatch"`, and `dispatched=[]`, hiding why nothing ran.
  3. **Misclassification of Non-Race Errors:** Worktree creation failures, corrupt YAML, or permission errors are labeled `"released_claim_race"` and retried indefinitely.
- **Classification:** **Small Surgical Patch (`< ~65 LOC`)** — narrow `try` boundaries (compensating `release_card` + rewind if `claim_card` succeeded before journal creation failed), distinguish benign claim races from real errors, record `claim_errors` in `base_summary`, and trigger Tier 2/Tier 3 escalation on repeated claim errors.

#### 3. `kill-switch clear` Leaving `.cns-board/control.json` Paused (HIGH-FRICTION BUG)
- **Exact Anchors:** `framework/cns_board.py:4393-4424` (`trigger_kill_switch`), `framework/cns_board.py:4851-4892` (`clear_kill_switch`), `framework/epic.py:24434-24447` (`kill-switch clear` CLI), `modules/autopilot/autopilot.py:2758, 2930` (`is_board_paused`).
- **Root Cause:** `trigger_kill_switch()` performs a **two-part lock**: it sets `kill_switch.json` `active: True` AND calls `pause_board(...)` (`4394-4400`, with emergency fallback setting `ctrl["paused"] = True` and `reason = "KILL-SWITCH: ..."` at `4404-4421`). However, `clear_kill_switch()` (`4851-4892`) **only** resets `kill_switch.json` (`active: False`) and never touches `.cns-board/control.json`. `epic.py kill-switch clear` (`24446`) prints `KILL-SWITCH CLEARED` without warning that the board is still paused, so the next `cns dispatch` immediately fails with `deny_board_paused` (`framework/cns_autopilot_kernel.py:1105-1106`).
- **Required Fix:**
  - Inspect `get_control_state(root)` in `clear_kill_switch()` and return `board_paused` + `board_pause_reason` in its payload.
  - Add `--unpause-board` on `cns kill-switch clear` (calling `cns_board.resume_board()` when `ctrl["paused"]` is True, or auto-resuming when `--unpause-board` is passed and `ctrl["reason"]` starts with `"KILL-SWITCH:"` while respecting `multi_user` Leader RBAC at `cns_board.py:4127-4130`).
  - When `board_paused` remains `True`, print an explicit warning and the exact 1-line `cns board resume` command.
- **Classification:** **Small Surgical Patch (`< ~50 LOC`)**.

#### 4. Cross-Invocation Poison-Card Infinite Re-Claim Loop & `JOURNAL_PHASES` Mismatch (CRITICAL BUG + MISSING QUARANTINE)
- **Exact Anchors:**
  - `modules/autopilot/autopilot.py:2644-2655` (rewinds failed card back to `status="todo"`)
  - `framework/cns_autopilot_kernel.py:228-243` (`JOURNAL_PHASES`)
  - `framework/cns_control_loops.py:860-928` (`collect_dispatch_cycle_history`), `932-1028` (`detect_cyclic_dispatch_deadlock`)
  - `modules/autopilot/autopilot.py:421-458` (`_select_ready_candidates`), `2907-2947` (`dispatch_epic` gate), `3123-3125` (secondary candidate filter)
- **Three Interlocking Defects Found:**
  1. **Journal Phase String Mismatch (`cns_control_loops.py:878-897` vs `cns_autopilot_kernel.py:228-243`):** `JOURNAL_PHASES` defines terminal failure/rewind states as `("REWOUND_TODO", "HELD")`. Yet `collect_dispatch_cycle_history()` checks `j_phase in ("FAILED", "ABORTED", "TIMED_OUT", "CRASHED", "ERROR")` (`line 880`) and `elif j_phase == "ROLLED_BACK"` (`line 889`) — strings that `transition_journal_phase` (`cns_autopilot_kernel.py:4917-4919`) explicitly **forbids**! Thus, `autopilot_journal.json` never emits `"fail"` or `"rewind"` events when `retries_used == 0`, forcing deadlock detection to depend solely on `.cns-local/attempts/.../epoch_*.json` (`cns_control_loops.py:899-927`), which `rewind_worktree` (`framework/cns_rewind.py:1764-1777`) skips whenever `ref_exists` is False.
  2. **`candidates[0]` Poisoning Starves Entire Epic (`autopilot.py:2907-2947` vs `3123-3125`):** `_select_ready_candidates()` (`421-458`) does not skip cards in cyclic deadlock or cooldown. Line `2907` takes `candidates[0][1].id`, runs `detect_cyclic_dispatch_deadlock()` on `candidates[0]` (`2916-2926`), and passes `cyclic_loop_detected=True` into `evaluate_autopilot_dispatch_gate()` (`2945`). That aborts the **entire** `dispatch_epic()` call (`3021-3023`, `deny_control_loop:halt_cyclic_deadlock`), making the per-candidate filter at lines `3123-3125` dead code whenever `candidates[0]` is poisoned!
  3. **Missing Cross-Invocation Cooldown/Quarantine:** A card that fails without `self_heal` (e.g., broken test or runner exit 1) rewinds to `status="todo"` (`autopilot.py:2647`). If `cns service` or a cron loop ticks every 5–30 minutes (or `window_seconds=3600` expires), run #2 immediately re-claims the exact same poison card indefinitely.
- **Required Fix Split:**
  - **Patch (`< ~40 LOC`):** Fix `cns_control_loops.py:880-897` to recognize `"REWOUND_TODO"` and `"HELD"`, and move cyclic-deadlock filtering into `_select_ready_candidates()` (unless `--card <id>` explicitly targets that card) so a single deadlocked card cannot starve healthy siblings.
  - **Follow-On Epic (`v2.2.0+`):** Add persistent `.cns-local/card_quarantine.json` (`0o600`, cooldown backoff `15m -> 60m -> quarantine_until_human`, cleared only by human `cns autopilot unquarantine` or card edit/epoch change) so poison cards cannot be infinitely re-claimed across cron ticks.

#### 5. Missing Mid-Turn Silent Idle-Stdout & Repetitive-Output Stall Detector (MISSING BREAKER)
- **Exact Anchors:** `modules/autopilot/watchdog.py:48-68` (`_drain_stream`), `349-415` (`run_with_watchdog`), `modules/autopilot/runners.py:310-341` (`timeout_seconds=600.0`).
- **Root Cause:** `_drain_stream()` (`watchdog.py:48-68`) passively appends raw bytes into `stdout_chunks` / `stderr_chunks` without recording `last_output_monotonic` or tracking repeated line signatures. `run_with_watchdog()` (`383-415`) only enforces total wall-clock `deadline` (`300s` default at `autopilot.py:73`; `600s` for `claude-code`, `codex`, `antigravity`, `opencode` at `runners.py:310-341`).
- **Failure Impact:** A runner blocked on an interactive prompt, hung on a socket, or emitting an identical spinner/retry error line in a tight loop consumes the full `600s` timeout before termination.
- **Design (`v2.2.0+`):**
  - Add `idle_timeout_seconds` (default `120s`, `0` to disable, per-runner override in `runners.py`) and `repeat_output_threshold` (default `25` identical normalized lines in a 60s sliding window).
  - Track `last_activity_ts` inside `_drain_stream()` (protected by a `threading.Lock`) AND cross-check `_sample_worktree_mtime()` (`watchdog.py:182-209`) when `idle_timeout_seconds` nears expiry so silent CPU/disk-active builds/tests are **not** false-killed!
  - Emit structured `halt_reason="idle_stdout_stall"` or `"repetitive_output_loop"` and route through normal `SIGTERM -> 5s -> SIGKILL` cleanup.

#### 6. Missing Consecutive Epic-Wide Failure Fuse (`max_consecutive_failures`) (MISSING BREAKER)
- **Exact Anchors:** `modules/autopilot/autopilot.py:3387-3483` (`dispatch_epic`, `dispatch_multi_wave`), `framework/cns_mandates.py:1622` (`consecutive_rollback_cooloff_threshold`), `framework/cns_config.py:5212-5297` (`load_autopilot_v2_config`).
- **Root Cause:** `consecutive_rollback_cooloff_threshold=2` (`cns_mandates.py:1622`) only tracks human-initiated rollback events (`kind="rollback"` in `trust_cooloff.json`), NOT consecutive autonomous card failures. Neither `dispatch_multi_wave()` nor `ResultsLedger` enforces a cross-card consecutive failure fuse.
- **Failure Impact:** A broken shared environment (e.g., missing dependency, down test DB, stripped credential needed by runner) causes Autopilot to fail across 10–12 distinct cards consecutively until the hourly rate cap (`12/hr`) or daily USD cap trips.
- **Design (`v2.2.0+`):** Add `max_consecutive_failures` (default `3`, range `1..20`, monotonically clamped in `master_policy.yaml`) persisted in `.cns-local/autopilot_fuse_state.json` (`0o600`, reset on any verified `win` or explicit human resume). Tripping this fuse triggers **Tier 3 Emergency Hard Halt** (`why_stopped: consecutive_epic_failures_exceeded`).

#### 7. Missing Session-Scoped Caps & Hardcoded `cost_usd=0.0` Ledger Telemetry (MISSING BREAKER)
- **Exact Anchors:** `modules/autopilot/autopilot.py:3717-3743` (`register_cli`), `2692-2730` (`dispatch_epic`), `3392-3402` (`dispatch_multi_wave`), `2599-2600` & `2666-2667` (`ledger.record_outcome(..., cost_usd=0.0)`), `framework/cns_autopilot_kernel.py:4764-4775` (`reconcile_budget_reservation`).
- **Root Cause:**
  1. `cns dispatch` only supports `--budget-cap-usd` (a rolling **24h daily** cap at `autopilot.py:291-295`), `--max-waves`, `--max-workers`, and per-card `--timeout`. There are zero session-scoped `--max-cost-usd`, `--max-cards`, or `--max-wall-minutes` caps across a `dispatch --multi-wave` invocation.
  2. `autopilot.py:2599, 2666` hardcodes `cost_usd=0.0` when writing `ResultsLedger`, and `reported_cost_usd` (`2725, 3300, 3670-3686`) is never wired from CLI or runner output parsing—forcing `reconcile_budget_reservation()` (`kernel:4773-4775`) to always charge the `$0.50` `estimated_floor`.
- **Design (`v2.2.0+`):** Add session accumulator (`session_cost_usd`, `session_cards_dispatched`, `session_start_monotonic`) enforced in `dispatch_multi_wave()` + `dispatch_epic()` before slot reservation (`--max-cost-usd`, `--max-cards`, `--max-wall-minutes`), plus optional runner JSON/stderr cost parser feeding `reconcile_budget_reservation(actual_cost_usd=...)` and `ResultsLedger.record_outcome(cost_usd=...)`.

---

### 2.3 4-Tier Escalation Matrix & Structured Stop-and-Ask UX

Autopilot must stay silent and autonomous when healthy, warn visibly without interrupting when degrading gracefully, isolate single-card poison without killing independent siblings, and hard-halt immediately with an actionable Stop-and-Ask handoff on systemic emergencies.

| Tier | Trigger Conditions | Automated Action | Card / Journal / Ledger State | User Interruption & Surfaces |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 0 — Auto-Continue** | Normal card `DONE`/`PR_OPENED`; clean `3A` self-heal with monotonic test progress (`failed_new <= failed_prev`, `passed_new >= passed_prev`); bounded `--kind consult` resolved within `consult_wait_seconds`. | Advance DAG to next ready card / next wave; reset `consecutive_failures = 0`. | Journal `DONE`/`PR_OPENED`; `ResultsLedger` `win`; `wave_history.json` updated. | **None** (batched into configured `schedule` or `on_task_complete` / `on_goal_complete` digest). |
| **Tier 1 — Warn & Continue** | Budget band enters `amber` (`>= 60%`); non-blocking lint warning; single-card verify slowness (`> 70%` timeout); single non-fatal claim race (`CardAlreadyClaimed`). | Downshift `max_workers` to `1` (`autopilot.py:2783-2784`); append warning to status log; continue advancing DAG. | Card continues or next ready card claimed; warning recorded in `.cns-local/autopilot_status_log.jsonl`. | **None** (surfaced in next scheduled digest & `AUTOPILOT_STATUS.md`). |
| **Tier 2 — Quarantine Card & Continue Siblings** | Single card hits: `max_self_heal_retries` (`2`), `repeat_failure_signature`, `inverse_patch_detected`, `three_wave_churn`, `non_monotonic_regression`, `empty_diff`, `diff_size_exceeded`, `owns_paths` scope violation, `readonly_persona` violation, `idle_stdout_stall` / `repetitive_output_loop` (first trip), cross-model verifier rejection, or blocking `DEC-*` / `awaiting: human` on that branch. | Archive dirty work & rewind worktree (`archive_and_rewind_failed_run`); **quarantine ONLY that card** (`status: blocked` or `quarantine_until_human` / exponential cooldown); increment `consecutive_failures`; **continue unrelated ready siblings & remaining waves** (`dispatch_multi_wave` fix). | Journal `HELD` (or `REWOUND_TODO` with quarantine record); `ResultsLedger` `loss`; structured card blocker appended. | **Targeted non-fatal alert** (Owner Inbox item via `append_owner_inbox` + status log `trigger: blocker_or_question` if `on_blocker_or_question: true`). |
| **Tier 3 — Emergency Hard Halt (Stop-and-Ask)** | `kill-switch` triggered; `board_paused`; `autopilot_frozen`; `rollback_fence_active`; `mandate_epoch` mismatch; `protected_paths` / `holdout` / security violation; budget `orange` (new launches) or `red` / daily or hourly or `--max-cost-usd` cap; `--max-cards` / `--max-wall-minutes` cap; `consecutive_failures >= max_consecutive_failures` (`3`); cyclic deadlock across epic; or unrecoverable crash journal / claim error storm. | Terminate active managed worker PGIDs (`SIGTERM -> 5s -> SIGKILL`); archive & rewind all active dirty worktrees; set run state `stopped_breaker` (or `paused_awaiting_human` on cap/DEC stop); emit **4-part Stop-and-Ask Handoff**; halt remaining waves. | Active journal entries reconciled (`HELD`/`REWOUND_TODO`); `ResultsLedger` updated; status log + `AUTOPILOT_STATUS.md` updated atomically. | **Immediate Alert** to all configured surfaces: `.cns-local/AUTOPILOT_STATUS.md` (+ optional `PRIV-06`-safe `_cns/generated/`), `.cns-board/` high-priority escalation, `_cns/OWNER_INBOX.md` (`epic.py:11528`), and optional `autopilot_status_digest` / `circuit_breaker_tripped` webhook. |

#### Mandatory 4-Part Stop-and-Ask Handoff Contract (Tier 2 Blocker & Tier 3 Halt)

Every Tier 3 emergency halt (and every Tier 2 human-quarantine alert) MUST populate these four deterministic fields in `autopilot_status_log.jsonl`, `AUTOPILOT_STATUS.md`, `.cns-board/` posts, and `_cns/OWNER_INBOX.md` (`append_owner_inbox` at `framework/epic.py:11528`):

1. **`why_stopped`:** Exact machine code + scrubbed 1-sentence cause (e.g., `consecutive_epic_failures_exceeded: 3 consecutive card runs failed verification`).
2. **`what_succeeded`:** Exact list of card UIDs completed cleanly before halting, so the human knows nothing completed was lost.
3. **`question_for_human`:** Exact minimal decision/action needed (e.g., *"Resolve `DEC-014` or fix missing dependency in test env, then unquarantine `S2-09`"*).
4. **`resume_command`:** Exact copy-pasteable 1-line `cns ...` command (e.g., `cns dispatch --epic specs/EPIC_038_APL --multi-wave --max-waves 2 --runner codex --profile engineer`, or `cns kill-switch clear --unpause-board` if halted by kill-switch).

---

## 3. Remediation Triage: Surgical Patches (`< ~150 LOC`) vs. Follow-On Epic (`v2.2.0+`)

| Item | Target Files & Anchors | Est. Scope | Classification | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **P1: `dispatch_multi_wave()` single-card failure isolation** | `modules/autopilot/autopilot.py:3388, 3467-3468` | ~35 LOC | **Surgical Patch (`v2.1.x`)** | Zero schema change; distinguishes card-scoped failure from repo/wave-wide halt (`kill_switch`, `board_paused`, `autopilot_frozen`, `hard_cap_breached`, `red` band). |
| **P2: Narrow `claim_card` exception handling & surface `claim_errors`** | `modules/autopilot/autopilot.py:3204-3255, 3387-3389` | ~55 LOC | **Surgical Patch (`v2.1.x`)** | Prevents orphaned `in_progress` cards/worktrees when `create_journal_entry` fails after `claim_card`, and stops masking real I/O errors as `released_claim_race`. |
| **P3: `kill-switch clear` board-pause visibility & `--unpause-board`** | `framework/cns_board.py:4851-4892`, `framework/epic.py:19567-19571, 24434-24447` | ~45 LOC | **Surgical Patch (`v2.1.x`)** | Returns `board_paused` state, prints explicit `cns board resume` warning, and supports opt-in `--unpause-board` (respecting multi-user Leader RBAC). |
| **P4: Fix `JOURNAL_PHASES` mismatch & `candidates[0]` cyclic-deadlock starvation** | `framework/cns_control_loops.py:878-897`, `modules/autopilot/autopilot.py:421-458, 2907-2947` | ~40 LOC | **Surgical Patch (`v2.1.x`)** | Recognizes `"REWOUND_TODO"`/`"HELD"` in `collect_dispatch_cycle_history()` and filters deadlocked cards per-candidate before `candidates[0]` poisons the whole epic gate. |
| **E1: Periodic Status Reporting, Status Log, `AUTOPILOT_STATUS.md`, `cns autopilot report`, `cns_autopilot_report` MCP & webhook** | `framework/cns_config.py`, `framework/cns_autopilot_kernel.py`, `modules/autopilot/autopilot.py`, `framework/epic.py`, `framework/cns_mcp.py`, `framework/cns_webhooks.py`, `framework/cns_site.py`, `framework/site_assets/` (14 locales) | ~450–650 LOC | **Follow-On Epic (`v2.2.0+`)** | Adds new YAML config schema, `0o600` JSONL log + `PRIV-06` Markdown renderer, new MCP read tool, webhook event, Dashboard UI widgets + 14-locale i18n, and `CNS_ASSISTANT_KNOWLEDGE.md` sync. |
| **E2: Mid-turn silent idle-stdout & repetitive-output stall breaker** | `modules/autopilot/watchdog.py`, `modules/autopilot/runners.py`, `framework/cns_config.py` | ~180 LOC | **Follow-On Epic (`v2.2.0+`)** | Requires thread-safe stream activity tracking + worktree mtime cross-check + per-runner `idle_timeout_seconds` & `repeat_output_threshold` config validation. |
| **E3: Cross-invocation poison-card persistent quarantine (`card_quarantine.json`) & consecutive epic-wide failure fuse** | `framework/cns_autopilot_kernel.py`, `modules/autopilot/autopilot.py`, `framework/cns_v19_gates.py`, `formal/lean/CnsFormal/`, `framework/epic.py` | ~280 LOC | **Follow-On Epic (`v2.2.0+`)** | Adds persistent cooldown/quarantine state, `max_consecutive_failures` fuse, CLI unquarantine command, and Lean 4 gate table updates if gate inputs expand. |
| **E4: Session-scoped caps (`--max-cost-usd`, `--max-cards`, `--max-wall-minutes`) & runner cost parsing** | `modules/autopilot/autopilot.py`, `modules/autopilot/runners.py`, `framework/cns_autopilot_kernel.py` | ~220 LOC | **Follow-On Epic (`v2.2.0+`)** | Adds session accumulator across multi-wave loops, CLI flags, runner telemetry parsing to replace hardcoded `cost_usd=0.0`, and 4-part Stop-and-Ask handoff emission. |
