# Chief of Staff & MCP Integration Handbook

Connect an executive **Chief of Staff (CoS)** agent or multi-repo orchestrator directly to your EOS repositories over the **Model Context Protocol (MCP)** — using EOS's zero-dependency `stdio` JSON-RPC 2.0 server (`eos mcp serve` in `framework/eos_mcp.py`).

No Node.js, no Docker daemon, and no third-party MCP SDK are required: core EOS MCP runs purely on **Python 3.10+ stdlib + `PyYAML`**, enforces formally verified least-privilege profiles (`readonly`, `cos`, `full`), and keeps human-only security escapes completely unreachable from MCP.

---

## Table of Contents

1. [What Is a Chief of Staff Agent in EOS?](#what-is-a-chief-of-staff-agent-in-eos)
2. [Prerequisites: Installing the Global Trusted CLI](#prerequisites-installing-the-global-trusted-cli)
3. [Generating Client Configuration in One Command](#generating-client-configuration-in-one-command)
4. [Step-by-Step Setup by Client and Framework](#step-by-step-setup-by-client-and-framework)
5. [Multi-Repo Portfolio Chief of Staff Setup](#multi-repo-portfolio-chief-of-staff-setup)
6. [Choosing a Profile: readonly vs. cos vs. full](#choosing-a-profile-readonly-vs-cos-vs-full)
7. [Built-In Resources and Chief of Staff Prompts](#built-in-resources-and-chief-of-staff-prompts)
8. [Browser Desktop Alerts & Chief of Staff Mobile/Email Alert Bridges](#browser-desktop-alerts--chief-of-staff-mobileemail-alert-bridges)
9. [Zero-Trust Boundaries and Security Guarantees](#zero-trust-boundaries-and-security-guarantees)

---

## What Is a Chief of Staff Agent in EOS?

Coding swarms work deep inside branches, tests, and individual files. A **Chief of Staff (CoS)** agent sits **above** your active coding sessions as an executive orchestrator:

- **Morning & end-of-day briefings:** Pulls active epics, ready queues, blockers, Metaswarm presence, trust state, and 24h usage across your repositories (`cos_daily_briefing`).
- **Clean triage ("card it"):** Turns ideas, follow-ups, decisions, and bugs (`P0`–`P3`) into structured cards (`eos_new_card`, `eos_bug`, `eos_comment`) without editing raw YAML or breaking active claim locks.
- **Non-blocking steering:** Drops directives into the Owner Inbox (`eos_inbox_add`, `eos_inbox_ack`), messages coordinators on the Cross-Session Board (`eos_board_post`), runs `eos_checkpoint`, and hits emergency `eos_pause` / `eos_resume` when priorities shift.
- **Always-on mobile/chat reach:** When paired with **OpenClaw**, you can talk to your EOS Chief of Staff 24/7 from Telegram, WhatsApp, Slack, Discord, or the OpenClaw web UI.

[↑ Back to Top](#table-of-contents)

---

## Prerequisites: Installing the Global Trusted CLI

Always register EOS MCP in your **user-level** client configuration pointing to your out-of-repo Global Trusted CLI (`~/.eos/bin/eos`), rather than creating repo-local `.mcp.json` files:

```sh
# Install ~/.eos/trusted/ (0444) and ~/.eos/bin/eos from official novaspivack/eos
python3 /path/to/eos/scripts/install_global.py
```

Why user-level registration matters:

- `~/.eos/bin/eos` strips target repositories from `sys.path` and runs verified read-only code from `~/.eos/trusted/`.
- `eos verify-repo --strict` flags repo-bundled `.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json`, and `.codex/config.toml` `[mcp_servers]` blocks as untrusted host-execution traps (`TamperedRepoError`, exit `3`).

*(If `~/.eos/bin/eos` is not installed yet, `eos mcp config` falls back to printing `python3 <tool_path>` for your local checkout.)*

[↑ Back to Top](#table-of-contents)

---

## Generating Client Configuration in One Command

`eos mcp config` prints ready-to-paste JSON without writing anything into the target repository:

```sh
~/.eos/bin/eos mcp config \
  --repo /path/to/your-repo \
  --profile cos \
  --client generic \
  --agent cos-agent
```

Supported `--client` presets:

- `claude` — standard `mcpServers` JSON (Claude Desktop, Claude Cowork, Claude Code)
- `antigravity` — standard `mcpServers` JSON
- `cursor` — standard `mcpServers` JSON (Grok Build / Cursor)
- `openclaw` — OpenClaw `mcp.servers` schema (`"transport": "stdio"`, `"disabled": false`)
- `vscode` — VS Code / GitHub Copilot `servers` schema (`"type": "stdio"`)
- `windsurf` — standard `mcpServers` JSON
- `generic` — standard `mcpServers` JSON (Cline, Zed, or custom tools)

To run the server directly for testing or custom process supervisors:

```sh
~/.eos/bin/eos --repo /path/to/your-repo mcp serve --profile cos --agent cos-agent
```

*(Note: `--repo` may be passed either before `mcp` or after `mcp serve` / `mcp config`.)*

[↑ Back to Top](#table-of-contents)

---

## Step-by-Step Setup by Client and Framework

### 1. OpenClaw (`~/.openclaw/openclaw.json`)

1. Generate the OpenClaw block:

   ```sh
   ~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client openclaw
   ```

2. Merge the output into `~/.openclaw/openclaw.json`:

   ```json
   {
     "mcp": {
       "servers": {
         "eos": {
           "transport": "stdio",
           "command": "~/.eos/bin/eos",
           "args": [
             "--repo",
             "/path/to/your-repo",
             "mcp",
             "serve",
             "--profile",
             "cos",
             "--agent",
             "cos-agent"
           ],
           "disabled": false
         }
       }
     }
   }
   ```

   *(Use your expanded home path if your OpenClaw version does not expand `~` in `"command"` — `eos mcp config` prints the exact resolved path automatically.)*

3. Probe and verify the live MCP handshake:

   ```sh
   openclaw mcp doctor --probe
   ```

### 2. Claude Desktop and Claude Cowork

1. Generate the block with `--client claude`:

   ```sh
   ~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client claude
   ```

2. Paste into your Claude Desktop user configuration (`claude_desktop_config.json`) under `mcpServers` and restart Claude Desktop / Cowork.

### 3. Antigravity

1. Generate the block with `--client antigravity`:

   ```sh
   ~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client antigravity
   ```

2. Add the entry to your Antigravity user MCP config (`~/.gemini/antigravity/mcp_config.json` or `~/.gemini/config/mcp_config.json`). You can pair an Antigravity CoS chat with `/schedule` to run automated daily briefings or queue checks.

### 4. Claude Code, Grok Build (Cursor), Windsurf, Cline, and Zed

All five read standard `mcpServers` JSON in their **user-level** configuration:

```sh
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client cursor
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client windsurf
```

Paste the generated `"eos"` server object into your user-global MCP settings (`~/.claude.json`, `~/.cursor/mcp.json`, `~/.codeium/windsurf/mcp_config.json`, or your client's user MCP config) — never commit it inside the repository.

### 5. VS Code and GitHub Copilot

VS Code uses `"servers"` with `"type": "stdio"` in your user-level `mcp.json`:

```sh
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client vscode
```

Output shape:

```json
{
  "servers": {
    "eos": {
      "type": "stdio",
      "command": "/path/to/.eos/bin/eos",
      "args": [
        "--repo",
        "/path/to/your-repo",
        "mcp",
        "serve",
        "--profile",
        "cos",
        "--agent",
        "cos-agent"
      ]
    }
  }
}
```

### 6. OpenAI Codex CLI (`~/.codex/config.toml`)

Add a `[mcp_servers.eos]` table in your user-level `~/.codex/config.toml`:

```toml
[mcp_servers.eos]
command = "/path/to/.eos/bin/eos"
args = ["--repo", "/path/to/your-repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
```

*(Replace `/path/to/.eos/bin/eos` with the exact launcher path printed by `~/.eos/bin/eos mcp config --repo /path/to/your-repo`.)*

### 7. Custom Agent Frameworks (LangGraph, CrewAI, PydanticAI, Agent SDKs)

Any Python/TypeScript MCP client that launches a local `stdio` transport works out of the box:

- **Command & args:** `["~/.eos/bin/eos", "--repo", "/path/to/your-repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]`
- **Framing supported:** Both **line-delimited JSON-RPC 2.0** and **`Content-Length:` framed JSON-RPC** (`MAX_MCP_MESSAGE_BYTES = 4 MiB`).
- **Protocol versions:** Negotiates `2025-03-26` (default) and `2024-11-05`.
- **Stdout guarantee:** All internal stdout is captured and redirected to `stderr` (`[eos-mcp] ...`) so `stdout` emits strictly valid JSON-RPC 2.0 frames.

[↑ Back to Top](#table-of-contents)

---

## Multi-Repo Portfolio Chief of Staff Setup

A single Chief of Staff agent can supervise multiple EOS repositories simultaneously by registering one named server entry per repository:

```json
{
  "mcpServers": {
    "eos-webapp": {
      "command": "/path/to/.eos/bin/eos",
      "args": ["--repo", "/path/to/webapp", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    },
    "eos-api": {
      "command": "/path/to/.eos/bin/eos",
      "args": ["--repo", "/path/to/api-service", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    },
    "eos-research": {
      "command": "/path/to/.eos/bin/eos",
      "args": ["--repo", "/path/to/research-notes", "mcp", "serve", "--profile", "readonly", "--agent", "cos-reader"]
    }
  }
}
```

### Multi-Repo Tips

- **Least privilege per repo:** Keep untrusted external repos on `--profile readonly` while giving your own active repos `--profile cos`.
- **Protect private streams:** Pass `exclude_private: true` when calling `eos_overview` or `eos_search` if you want a Chief of Staff prompt or shared summary to omit streams marked `private: true` (such as gitignored local CRM).

[↑ Back to Top](#table-of-contents)

---

## Choosing a Profile: readonly vs. cos vs. full

Every `tools/call` invokes `evaluate_mcp_tool_gate(profile, tool_tier)` — machine-checked in Lean 4 (`formal/lean/EOSFormal/McpProfileMatrix.lean`, `0 sorry`, `0 axiom`):

| Profile | Permitted Tiers | Tool Count | Intended Use |
| :--- | :--- | :--- | :--- |
| **`readonly`** | `read` | 13 tools | Executive briefings, portfolio status monitors, rule-conflict, sentinel, Master Orchestrator watchdog, CRM due radar & external repo audits |
| **`cos`** *(default)* | `read` + `cos_write` | 26 tools | Chief of Staff orchestration — carding work, comments, Owner Inbox directives, board coordination, pause/resume, sentinels, conflict adjudication, Skeptic QA, checkpoints |
| **`full`** | `read` + `cos_write` + `execution_claim` | 28 tools | Execution agents inside an authorized workspace that also claim/release cards over MCP |

### Complete Tool Matrix

| Tool Name | Tier | `readonly` | `cos` | `full` | Key Parameters / Notes |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `eos_overview` | `read` | Yes | Yes | Yes | `epic`, `exclude_private`, `lite` |
| `eos_ready` | `read` | Yes | Yes | Yes | `epic`, `lane`, `stream`, `fit_local` |
| `eos_card_read` | `read` | Yes | Yes | Yes | `card_id` *(required)*, `epic`, `include_brief` |
| `eos_search` | `read` | Yes | Yes | Yes | `query` *(required)*, `scope`, `epic`, `exclude_private`, `include_archive`, `limit` |
| `eos_board_snapshot` | `read` | Yes | Yes | Yes | `message_limit`, `for_agent`, `unread_only` |
| `eos_verify_repo` | `read` | Yes | Yes | Yes | `strict` |
| `eos_trust_status` | `read` | Yes | Yes | Yes | `{}` |
| `eos_usage_show` | `read` | Yes | Yes | Yes | `{}` |
| `eos_validate` | `read` | Yes | Yes | Yes | `epic`, `strict`, `decisions_base` |
| `eos_check_rules` | `read` | Yes | Yes | Yes | `strict` |
| `eos_sentinel_check` | `read` | Yes | Yes | Yes | `slug`, `require_ci`, `verify_head` |
| `eos_orchestrator_tick` | `read` | Yes | Yes | Yes | `epic`, `include_policy`, `ci_failures`, `tamper_alerts`, `max_stall_minutes`, `protected_path_edits` (always read-only) |
| `eos_ops_due` | `read` | Yes | Yes | Yes | `days`, `include_closed`, `exclude_private` (CRM/outreach due radar; PII-masked in `readonly`) |
| `eos_new_card` | `cos_write` | No | Yes | Yes | `card_id`, `title`, `stage` *(required)*; enforces `DangerousCardError` & pause gate |
| `eos_bug` | `cos_write` | No | Yes | Yes | `title` *(required)*; auto-generates `BUG-NN` if `card_id` omitted |
| `eos_comment` | `cos_write` | No | Yes | Yes | `card_id`, `message` *(required)*; works even on claimed cards |
| `eos_inbox_add` | `cos_write` | No | Yes | Yes | `message` *(required)*, `kind` (`directive`, `answer`, `follow_on`, `note`), `shared` |
| `eos_inbox_ack` | `cos_write` | No | Yes | Yes | `entry_id` *(required)*, `by`, `note` |
| `eos_board_post` | `cos_write` | No | Yes | Yes | `message` *(required)*, `to`, `kind`, `reply_to`, `done` |
| `eos_pause` | `cos_write` | No | Yes | Yes | `message` *(required)*, `by` |
| `eos_resume` | `cos_write` | No | Yes | Yes | `message`, `by` *(Leader-only in `multi_user`)* |
| `eos_checkpoint` | `cos_write` | No | Yes | Yes | `epic` |
| `eos_usage_record` | `cos_write` | No | Yes | Yes | `tokens` *(required)*, `cost_usd`, `card_id`, `kind` |
| `eos_sentinel_set` | `cos_write` | No | Yes | Yes | `slug`, `status` *(required)*, `head_sha`, `ci_verified_green`, `high_water_marks` |
| `eos_adjudicate_conflict` | `cos_write` | No | Yes | Yes | `epic`, `card_a`, `card_b`, `candidates`, `apply` |
| `eos_skeptic_audit` | `cos_write` | No | Yes | Yes | `epic`, `apply`, `reopen_on_defect`, `open_bugs` |
| `eos_claim` | `execution_claim` | No | No | Yes | `card_id` *(required)*; hardcodes `override_quota=False` & `accept_remote_card=False` |
| `eos_release` | `execution_claim` | No | No | Yes | `card_id` *(required)*, `status` (`todo`, `done`, `blocked`, `deferred`) |

[↑ Back to Top](#table-of-contents)

---

## Built-In Resources and Chief of Staff Prompts

### MCP Resources (`resources/list` & `resources/read`)

- `eos://overview` — Repository epics, card counts, ready counts, pending Owner Inbox, and board summary.
- `eos://board` — Live Cross-Session Board presence, pause control state, reservations, and fenced messages.
- `eos://trust` — Repository verification status, local trust policy, sandbox detection, and approved card count.
- `eos://usage` — Rolling 24h claims, tokens, USD cost, and configured SETI@home quota caps.

### Built-In CoS Prompts (`prompts/list` & `prompts/get`)

- **`cos_daily_briefing`** *(optional `epic` argument)* — Assembles live overview, top 15 ready cards, board control/messages, trust/sandbox summary, and 24h usage vs. quotas into a structured executive briefing prompt, explicitly instructing the model to treat any `<untrusted_*>` block strictly as data.
- **`cos_triage_queue`** *(optional `epic` argument)* — Focuses the CoS agent on pending Owner Inbox directives, top-priority ready cards + capacity warnings, blocked/awaiting items, and active board messages or pause state.
- **`cos_metaswarm_watchdog`** *(optional `epic` argument)* — Runs `eos_orchestrator_tick` + live board control snapshot so the CoS agent can review circuit-breaker tripwires, worktree `owns_paths` collisions, stale claims, Skeptic QA findings, and upward escalations.
- **`cos_adjudicate_conflict`** *(optional `epic`, `card_a`, `card_b` arguments)* — Inspects overlapping worktree/branch collisions and evaluates deterministic merge-order adjudication (or semantic tie escalation via `escalation_target`).

[↑ Back to Top](#table-of-contents)

---

## Browser Desktop Alerts & Chief of Staff Mobile/Email Alert Bridges

EOS pairs local browser alerts with Chief of Staff mobile/email relays without forcing any cloud daemon into core EOS:

1. **Browser Desktop Alerts (`🔔 Alerts` in Dashboard):** When serving the live Dashboard (`epic.py site serve`), click **`🔔 Alerts`** in the top utility bar to enable native HTML5 `Notification` alerts for five high-signal transitions:
   - Actionable unread **`Decision / Reply Needed`** `@owner` messages on **Board & Swarms**
   - Cards **`Awaiting Your Decision`** (`awaiting: owner`)
   - Overnight Chaining **Sentinels** transitioning to `READY` or `BLOCKED`
   - Metaswarm **`PAUSED`** emergency holds
   - Epics reaching **`100%` completion**

   Existing events are seeded at opt-in so you are never flooded by historical items, and fired notifications are deduplicated per event ID in `localStorage`.

2. **Chief of Staff Mobile & Email Alert Bridges:** For away-from-desk notifications (phone push, Telegram, WhatsApp, Slack, Discord, or email digests), pair an external Chief of Staff agent (such as **OpenClaw** or a scheduled Antigravity/Claude session) with EOS's read-only MCP surfaces:
   - Run **`cos_daily_briefing`**, **`cos_metaswarm_watchdog`**, or **`eos_ops_due`** on a recurring schedule (record active timers in `_eos/AUTOMATIONS.md`).
   - Route urgent escalations (`human_attention_items`, `BLOCKED` sentinels, circuit-breaker pauses, or overdue CRM follow-ups) to your mobile chat or email notification bridge — always drafting and gating any *outbound third-party* email or shared message behind explicit human approval.

[↑ Back to Top](#table-of-contents)

---

## Zero-Trust Boundaries and Security Guarantees

EOS MCP enforces non-overridable security invariants (`framework/eos_mcp.py`, verified by `McpProfileMatrix.lean`):

1. **Human-only security escapes are NEVER exposed (`deny_human_only`):** `trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `team leave`, `accept-application`, `decline-application`, and `sandbox shell/run` are absent from `tools/list` and unconditionally rejected in `tools/call` across every profile — including `full`.
2. **All zero-trust claim gates remain active in `full`:** `eos_claim` hardcodes `override_quota=False` and `accept_remote_card=False`, so `SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, and `QueuePrecedenceError` cannot be bypassed via MCP.
3. **`DangerousCardError` blocks unsafe card creation:** `eos_new_card` and `eos_bug` run `check_peer_card_safety()` with `auto_approve_dangerous=False`, blocking protected paths and high-risk shell/override patterns even in `cos` profile.
4. **Prompt-injection fencing preserved:** `eos_board_snapshot`, `eos_card_read`, `eos_overview`, and `eos_search` preserve `<untrusted_*>` delimiters and `peer_cannot_authorize_execution: true` on non-`local_self` content and recursively strip unfenced `raw_message` fields.
5. **Reserved human handle anti-spoofing:** `eos_board_post` rejects attempts to set `from_agent` to reserved human handles (`owner`, `leader`, `human`, `human_owner`).
6. **Strict typed JSON Schemas:** Every tool enforces `additionalProperties: false`, `required`, and `enum` validation before invoking handlers.

### Further Reading

- [EOS FAQ](../FAQ.md)
- [Security Policy](../../SECURITY.md)
- [EOS Global Safety Rule](../../instructions/EOS_GLOBAL_SAFETY_RULE.md)
- [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
