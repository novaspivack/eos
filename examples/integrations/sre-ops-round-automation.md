# Recurring SRE & Ops Health Round Automation (`_eos/AUTOMATIONS.md` Template)

Copy this template into your epic's `_eos/AUTOMATIONS.md` (or repo-level `AUTOMATIONS.md`) to schedule recurring **read-only** multi-plane SRE health rounds (`sre-ops-round`) and keep schedules cleanly portable across chat sessions.

---

## Active Schedules

| Name | Schedule (Cron) | Account / Target | Source Chat ID | Task ID | Status | Baseline / Cursor | Purpose & Hard Guardrails |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `sre-ops-round` | `0 11,17 * * *` | `<repo-name> / staging+prod` | `<conversation-id>` | `<task-id>` | `active` | `<last-main-sha>` | Read-only sweep across CI, error tracking, hosting, and edge health; quarantine net-new defects into `INC-*`/`BUG-*` cards; NEVER mutate prod or close alerts without explicit owner approval |

---

## Exact Prompts for Re-Registration in a New Chat

### `sre-ops-round`
- **Cron:** `0 11,17 * * *` (`IsDaemon: true`)
- **Prompt:**
  > Run a read-only `sre-ops-round` sweep for `<repo-name>` across CI workflows, error tracking, runtime logs/deploys, and edge health:
  > 1. Inspect every plane strictly **read-only** (never redeploy, mutate env vars/secrets/DNS, delete resources, or resolve alerts autonomously).
  > 2. Correlate any new error spike, failed CI job, or latency anomaly against recent `main` commits since the last recorded baseline SHA and against open `INC-*`/`BUG-*` cards to avoid duplicates.
  > 3. Quarantine net-new actionable issues into scoped `INC-*`/`BUG-*` cards with secret-scrubbed snapshots (`python3 eos/epic.py snapshot` / `python3 eos/epic.py intake add --title ... --source sre-ops-round`) and update the baseline cursor.
  > 4. Summarize findings under `## SRE Ops Summary` and surface any action requiring live infra mutation or human judgment under `## Decisions for you`.

---

## Clean Chat-to-Chat Handoff Protocol

1. **In the retiring chat:** Cancel the active cron task (`manage_task(action="kill", taskId=...)`) and mark its row `handed_off`.
2. **In the new chat:** Read `_eos/AUTOMATIONS.md`, re-register `sre-ops-round` with the exact prompt and latest baseline SHA, and update `Source Chat ID`, `Task ID`, and `Status: active`.
3. **Never run duplicate SRE polling schedules concurrently** across two chats on the same repository.
