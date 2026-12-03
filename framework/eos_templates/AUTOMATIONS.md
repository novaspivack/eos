# Active Chat Automations & Scheduled Watches (`AUTOMATIONS.md`)

**Purpose:** Agent conversation timers / recurring cron schedules are bound to the specific chat session that created them and do **NOT** automatically port over when starting a new chat. Record every active standing schedule here so moving to a fresh chat is a clean, lossless 2-step handoff.

---

## Active Schedules

| Name | Schedule (Cron) | Account / Target | Source Chat ID | Task ID | Status | Baseline / Cursor | Purpose & Hard Guardrails |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `<watch-name>` | `0 11,17 * * *` | `<account@example.com>` | `<conversation-id>` | `<task-id>` | `active` | `<baseline-id-or-date>` | `<What it watches + NEVER send/mutate without explicit owner approval>` |

---

## Exact Prompts for Re-Registration in a New Chat

### `<watch-name>`
- **Cron:** `0 11,17 * * *` (`IsDaemon: true`)
- **Prompt:**
  > `<Exact prompt text to pass when re-registering this schedule in a fresh chat>`

---

## Clean Chat-to-Chat Handoff Protocol

When retiring an old chat and moving to a fresh chat:
1. **In the old chat:** Cancel each active schedule listed above (`manage_task(action="kill", taskId=...)`) and update its row here to `handed_off` (or let the new chat record the new `Source Chat ID` and `Task ID`).
2. **In the new chat:** Read this file + `CRM_INDEX.md` (and run `epic.py ledger --epic <CRM_PATH>`), re-register each desired schedule with its exact prompt & baseline cursor, and update `Source Chat ID` + `Task ID` + `Status: active`.
3. **Never run the same polling schedule in two chats concurrently** (prevents duplicate notifications or conflicting state updates).
