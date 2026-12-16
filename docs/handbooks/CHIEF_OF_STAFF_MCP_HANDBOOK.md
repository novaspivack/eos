# Chief of Staff & MCP Integration Handbook

Connect an executive Chief of Staff agent or multi-repo orchestrator directly to your SwarmCNS™ repositories over the Model Context Protocol (MCP)—with zero Node.js, Docker, or external SDK dependencies. This handbook guides solo builders, Team Leaders, and platform operators connecting Claude Desktop, OpenClaw, Antigravity, Cursor, Codex, Gemini CLI, Cognition Devin, VS Code, or custom frameworks.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

An SwarmCNS **Chief of Staff (CoS)** agent is an executive coordinator that sits **above** your active coding sessions. It connects over the **Model Context Protocol (MCP)**—an open standard that lets AI assistants invoke structured tools and read live project feeds—via SwarmCNS's built-in `stdio` and loopback HTTP server written purely in Python standard library plus PyYAML.

### What Problem It Solves

Coding agents work deep inside feature branches, tests, and individual files. When you manage multiple epics, parallel tools, or several repositories at once, switching into every terminal just to check blockers, file a bug, or nudge a coordinator breaks focus—and giving an executive assistant raw shell access or letting it touch untracked YAML risks corrupting active claims.

SwarmCNS MCP gives your assistant safe, structured visibility and steering capabilities without competing with coding swarms for implementation cards:

- **Morning and end-of-day briefings:** Summarizes active epics, ready queues, blockers, Metaswarm presence, repository trust state, and 24-hour usage across repos.
- **Clean triage ("card it"):** Turns ideas, follow-ups, decisions, and bugs into structured cards without breaking active claim locks.
- **Non-blocking steering:** Drops directives into the Owner Inbox, messages coordinators on the Cross-Session Board, triggers checkpoints, and invokes emergency pauses or resumes.
- **Always-on mobile and chat reach:** Pairs cleanly with OpenClaw so you can check progress or receive escalations from Telegram, WhatsApp, Slack, Discord, or the OpenClaw web UI.

### Who It Is For

- **Solo developers** using Claude Desktop, Antigravity, Cursor, Codex, or Gemini CLI who want an executive assistant overseeing their repositories.
- **Founders and Team Leaders** supervising multi-repo portfolios or remote teams from desktop or mobile chat.
- **Security-conscious engineering teams** who need least-privilege profiles, prompt-injection fencing, and strict separation between read-only monitors, blind intake bots, executive coordinators, and coding workers.

### Key Mental Model & Core Terms

Think of SwarmCNS MCP as **six role-based security badges over one trusted local dispatcher**:

- **Global Trusted CLI:** A read-only, out-of-repo installation of SwarmCNS (`~/.cns/bin/cns`) that executes verified code from your home directory rather than trusting scripts inside whatever repository you inspect.
- **Least-Privilege Profiles:** Six access levels—ranging from read-only briefings, blind intake drop-boxes (`cns_intake_add` + creator-scoped `cns_intake_resolve`), and the compact 20-tool default `core` profile up to full Chief of Staff orchestration (`cos`) and workspace execution (`full`)—so an assistant only receives the authority and context budget its role requires.
- **MCP Resources & Prompts:** Built-in read-only data feeds and ready-made briefing workflows so assistants do not have to guess raw CLI flags.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Client | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Solo Builder (Claude Desktop / Antigravity / Gemini CLI)** | Wants a morning status briefing and fast bug/idea triage across repos | Connects with the Chief of Staff profile to inspect ready queues, log bugs, and steer active coding chats without claiming work cards |
| **Away-from-Desk Founder (OpenClaw / Remote Relay)** | Needs 24/7 escalations on Telegram, WhatsApp, Slack, or Discord | Runs scheduled briefings and watchdog checks over OpenClaw, or uses owner read-only HTTP MCP behind a tunnel while keeping outbound sends human-gated |
| **Multi-Repo Tech Lead** | Supervises web, API, and research repositories from a single assistant | Registers one named server per repository—Chief of Staff access on owned repos, read-only access on external repos—with private streams hidden on demand |
| **Automated Email / Webhook Intake Bot** | Forwards customer requests or support alerts into the backlog | Connects with the blind intake-only profile so it can drop quarantined items into Inbox without reading private repo state or mutating cards |
| **External Auditor or Grok Bot** | Reviews repository health, PR Proof readiness, or FinOps metrics | Connects with read-only access on a local host to inspect trust status, worktree health, and proof packets with zero mutation capability |
| **Execution Agent (Devin / Cursor / Codex / LangGraph)** | Needs to claim and release cards programmatically via MCP | Connects with the full profile inside an authorized workspace while still bound by zero-trust claim, quota, and sandbox gates |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Follow how a founder uses a Chief of Staff agent across an ordinary workday:

1. **One-time trusted setup:** You install the Global Trusted CLI into your home directory and generate user-level MCP configs for Claude Desktop and Antigravity using a single CLI generator—leaving zero `.mcp.json` clutter inside your repositories.
2. **Morning briefing across three repos:** You open Claude Desktop and run the built-in daily briefing prompt. Your Chief of Staff queries your web app and API repos under the `cos` profile and your research notes under `readonly`, returning ready queues, two pending Owner Inbox items, active board messages, and 24-hour token usage while keeping private CRM streams excluded from shared summaries.
3. **Mid-day quarantined intake and non-blocking steering:** A support relay connected under the `inbox_only` profile drops a billing rounding bug into Stream #1 Inbox. Your Chief of Staff reads the quarantined item, creates a structured `BUG` card without touching active agent locks, posts a steering note to the active coordinator on the Cross-Session Board, and triggers a checkpoint.
4. **End-of-day watchdog and alerts:** Before stepping away, you turn on browser Desktop Alerts in the Dashboard and let your OpenClaw or Antigravity watchdog check PR Proof readiness and FinOps rework metrics on schedule—notifying you only when a Sentinel flips to blocked or a human decision is required.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Install the Global Trusted CLI

Always register SwarmCNS MCP in your **user-level** client configuration pointing to your out-of-repo **Global Trusted CLI** (`~/.cns/bin/cns`), rather than creating repo-local `.mcp.json` files:

```sh
# Install ~/.cns/trusted/ (0444) and ~/.cns/bin/cns from official swarmcns/swarmcns
python3 /path/to/swarmcns/scripts/install_global.py
```

Why user-level registration matters:

- **Isolated trusted runtime:** `~/.cns/bin/cns` strips target repositories from `sys.path` and runs verified read-only code from `~/.cns/trusted/`.
- **Supply-chain protection:** `cns verify-repo --strict` flags repo-bundled MCP configs (`.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json`, and `[mcp_servers]` blocks in `.codex/config.toml`) as untrusted host-execution traps (`TamperedRepoError`, exit `3`).

*(If `~/.cns/bin/cns` is not installed yet, `cns mcp config` falls back to printing `python3 <tool_path>` for your local checkout.)*

### Step 2: Generate Client Configuration in One Command

`cns mcp config` prints ready-to-paste configuration JSON (or TOML for Codex) without writing any files into the target repository. When `--profile` is omitted, `cns-mcp` and `cns mcp serve` default to the compact **20-tool `core` profile** (`CORE_PROFILE_TOOLS`), while `--profile cos` (`84` tools) and `--profile full` (`86` tools) remain explicit opt-ins:

```sh
# 1. Default compact 20-tool core profile (lowest LLM context footprint)
cns-mcp --repo /path/to/your-repo

# 2. Generate standard MCP JSON for a repository using the Chief of Staff (cos) profile
~/.cns/bin/cns mcp config \
  --repo /path/to/your-repo \
  --profile cos \
  --client generic \
  --agent cos-agent

# 3. Generate full-execution MCP JSON (adds cns_claim and cns_release)
~/.cns/bin/cns mcp config \
  --repo /path/to/your-repo \
  --profile full \
  --client generic \
  --agent exec-agent
```

Choose the `--client` preset that matches your assistant or IDE:

| `--client` Preset | Output Schema | Target Clients |
| :--- | :--- | :--- |
| `claude` | `mcpServers` | Claude Desktop, Claude Cowork, Claude Code |
| `antigravity` | `mcpServers` | Antigravity |
| `cursor` | `mcpServers` | Grok Build / Cursor |
| `codex` | `[mcp_servers.cns]` (TOML) | OpenAI Codex CLI (`~/.codex/config.toml`) |
| `devin` | `mcpServers` (`"type": "stdio"`) | Cognition Devin (Devin Cloud, Desktop, CLI, Outposts) |
| `opencode` | `mcp` (`"type": "local"`, `"command": [...]`) | OpenCode |
| `cline` | `mcpServers` (`"disabled": false`) | Cline |
| `roo` | `mcpServers` (`"disabled": false`) | Roo Code |
| `windsurf` | `mcpServers` | Windsurf |
| `zed` | `context_servers` (`command` + `args`) | Zed |
| `goose` | `extensions` (`type: "stdio"`, `cmd`, `args`) | Block Goose |
| `amp` | `amp.mcpServers` | Sourcegraph Amp |
| `openclaw` | `mcp.servers` (`"transport": "stdio"`, `"disabled": false`) | OpenClaw |
| `vscode` | `servers` (`"type": "stdio"`) | VS Code / GitHub Copilot |
| `gemini-cli` | `mcpServers` (`~/.gemini/settings.json`) | Standalone Gemini CLI (pairs with reversible `GEMINI.md` markers) |
| `generic` | `mcpServers` | Repomix, DeepWiki, Factory, Jules, LangGraph, and custom `stdio` MCP tools |

To launch the server directly for manual testing or custom process supervisors:

```sh
# Start the stdio MCP server directly (--repo works before or after mcp; defaults to --profile core)
~/.cns/bin/cns --repo /path/to/your-repo mcp serve --agent core-agent

# Or pass an explicit profile such as cos (84 tools) or full (86 tools)
~/.cns/bin/cns --repo /path/to/your-repo mcp serve --profile cos --agent cos-agent
```

### Step 3: Apply Configuration by Client or Framework

#### 1. OpenClaw (`~/.openclaw/openclaw.json`)

Generate the OpenClaw server block, paste it into `~/.openclaw/openclaw.json`, and run `openclaw mcp doctor --probe` to verify the handshake:

```sh
# 1. Print OpenClaw MCP server config
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client openclaw
```

```json
{
  "mcp": {
    "servers": {
      "cns": {
        "transport": "stdio",
        "command": "~/.cns/bin/cns",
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

*(Use your expanded home path if your OpenClaw version does not expand `~` in `"command"` — `cns mcp config` prints the exact resolved path automatically.)*

```sh
# 2. Verify the live OpenClaw MCP probe
openclaw mcp doctor --probe
```

#### 2. Claude Desktop and Claude Cowork

Generate the config with `--client claude`, paste it under `mcpServers` in `claude_desktop_config.json`, and restart Claude Desktop or Cowork:

```sh
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client claude
```

#### 3. Antigravity

Generate the config with `--client antigravity` and add it to your Antigravity user MCP config (`~/.gemini/antigravity/mcp_config.json` or `~/.gemini/config/mcp_config.json`). You can pair an Antigravity CoS chat with `/schedule` to run automated daily briefings or queue checks:

```sh
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
```

#### 4. Claude Code, Grok Build (Cursor), OpenCode, Cline, Roo Code, Windsurf, and Zed

Use dedicated presets `--client opencode`, `--client cline`, and `--client roo` (or `--client cursor` / `--client windsurf` / `--client generic` for standard `mcpServers` JSON in user-level settings) — never commit it inside the repository:

```sh
# Generate user-global MCP configs for Cursor, Windsurf, OpenCode, Cline, or Roo Code
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client cursor
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client cline
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client roo
```

#### 5. VS Code and GitHub Copilot

VS Code uses `"servers"` with `"type": "stdio"` in your user-level `mcp.json`:

```sh
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client vscode
```

```json
{
  "servers": {
    "cns": {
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

#### 6. OpenAI Codex CLI (`~/.codex/config.toml`)

Add a `[mcp_servers.cns]` table in your user-level `~/.codex/config.toml` (replacing `/path/to/.eos/bin/eos` with the exact launcher path printed by `cns mcp config`):

```toml
[mcp_servers.cns]
command = "/path/to/.eos/bin/eos"
args = ["--repo", "/path/to/your-repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
```

#### 7. Custom Agent Frameworks (LangGraph, CrewAI, PydanticAI, Agent SDKs)

Any Python or TypeScript MCP client that launches a local `stdio` transport works out of the box with `["~/.cns/bin/cns", "--repo", "/path/to/your-repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]`. See Part 5 for framing, protocol negotiation, and HTTP transport details.

#### 8. Grok Bot (Cloud Computer + Local Desktop App)

**Grok Bot** runs inside its own cloud computer rather than on your local workstation, so its `Command` custom connector fails with `spawn ... ENOENT` on local paths and `Remote HTTPS` does not apply to SwarmCNS's local `stdio` server.

Instead, install the Grok Bot desktop app on your repository host, enable local execution (`Settings -> Computer`), add a read-only **Auto-review Allow** rule, and connect via either the local Board CLI or `~/.cns/bin/cns --repo <path-to-repo> mcp serve --profile readonly`. See the complete walkthrough in [Connecting Grok Bot to Your Live SwarmCNS Board](../AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-swarmcns-board). For multi-bot company operations across Grok Bot, OpenClaw, Claude Cowork/Code, Codex, Dot, Duet, and external SaaS/database snapshots, see the [Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md).

#### 9. Cognition Devin (Devin Desktop, CLI, Outposts & Devin Cloud)

Use `--client devin` to generate a ready-to-paste `stdio` JSON block (`mcpServers.eos` with `"type": "stdio"`) for Devin Desktop, Devin CLI (`~/.config/devin/mcp.json`), Devin Outposts, or Devin Cloud VM setup scripts — never committing a repo-local `.mcp.json`:

```sh
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin --agent devin-cos
```

See the full Playbook, 16 KiB-safe `AGENTS.md` snippet, Pre-Tool/Pre-Push hooks, and Devin API/MCP external dispatch patterns in [`examples/integrations/devin-cns-integration.md`](../../examples/integrations/devin-cns-integration.md).

### Step 4: Configure a Multi-Repo Portfolio Chief of Staff

A single Chief of Staff agent can supervise your entire portfolio at once. Register one uniquely named server entry per repository in your user-level MCP configuration:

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

- **Least privilege per repo:** Keep untrusted or external repositories on `--profile readonly` while giving your own active repositories `--profile cos`.
- **Protect private streams:** Pass `exclude_private: true` when calling `cns_overview` or `cns_search` if you want a briefing or shared summary to omit streams marked `private: true` (such as gitignored local CRM).

### Step 5: Enable Browser Desktop Alerts & Mobile/Email Alert Bridges

SwarmCNS pairs local browser desktop notifications with Chief of Staff mobile and email relays without requiring any cloud daemon inside core SwarmCNS:

- **Browser Desktop Alerts (`🔔 Alerts` in Dashboard):** When serving the live Dashboard (`epic.py site serve`), click **`🔔 Alerts`** in the top utility bar to enable native HTML5 `Notification` alerts for five transitions: (1) actionable unread `Decision / Reply Needed` `@owner` messages on **Board & Swarms**, (2) cards `Awaiting Your Decision` (`awaiting: owner`), (3) Overnight Chaining Sentinels flipping to `READY` or `BLOCKED`, (4) Metaswarm `PAUSED` holds, and (5) `100%` epic completions. Existing backlog items are seeded at opt-in so you are never flooded, and fired event IDs are deduplicated in `localStorage`.
- **Chief of Staff Mobile & Email Alert Bridges:** For away-from-desk alerts (phone push, Telegram, WhatsApp, Slack, Discord, or email digests), run **`cos_daily_briefing`**, **`cos_metaswarm_watchdog`**, or **`cns_ops_due`** on a recurring schedule (OpenClaw cron or Antigravity `/schedule`, recorded in `_cns/AUTOMATIONS.md`). Route urgent escalations (`human_attention_items`, `BLOCKED` sentinels, circuit-breaker pauses, or overdue follow-ups) to your relay — always gating any *outbound third-party* email or shared message behind explicit human approval.

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### 1. Server Runtime & Transport Specifications

`cns mcp serve` (`framework/cns_mcp.py`) runs purely on **Python 3.10+ stdlib + `PyYAML`** with zero external runtime dependencies:

- **Command & args:** `["~/.cns/bin/cns", "--repo", "/path/to/your-repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]`
- **Framing supported:** Both **line-delimited JSON-RPC 2.0** and **`Content-Length:` framed JSON-RPC** (`MAX_MCP_MESSAGE_BYTES = 4 MiB`).
- **Protocol versions:** Negotiates `2025-06-18` (default), `2025-03-26`, and `2024-11-05` (with `Mcp-Session-Id` + SSE `GET /mcp` + JSON-RPC batch arrays over `--transport http`). On `protocolVersion >= "2025-06-18"`, `tools/list` emits complete `ToolAnnotations` (`title`, `readOnlyHint`, `destructiveHint`, `idempotentHint`, and `openWorldHint: false` on `73` offline tools / `true` on `5` outbound tools: `cns_skills_catalog_search`, `cns_skills_propose_external`, `cns_email_send_outbound`, `cns_email_process_owner`, `cns_openapi_call`), and `tools/call` emits `structuredContent` alongside backward-compatible `content[0].text`.
- **Stdout guarantee:** All internal stdout is captured and redirected to `stderr` (`[cns-mcp] ...`) so `stdout` emits strictly valid JSON-RPC 2.0 frames.

### 2. Built-In MCP Resources (`8` Privacy-Filtered URIs)

SwarmCNS exposes **8 privacy-filtered read-only MCP resources** (`resources/list` & `resources/read`, formally verified in `McpResourcePrivacyMatrix.lean`):

| Resource URI | What It Exposes (Privacy-Filtered, Host Paths Scrubbed) |
| :--- | :--- |
| `cns://overview` | Public repository epics, card counts, ready counts, pending Owner Inbox items, and board summary (omits private streams and `repo_root`) |
| `cns://board` | Live Cross-Session Board presence, pause control state, reservations, and fenced messages |
| `cns://trust` | Repository verification status, local trust policy, sandbox detection, and approved card count |
| `cns://usage` | Rolling 24-hour claims, tokens, USD cost, and configured SETI@home quota caps |
| `cns://decisions` | Sanitized append-only `DECISIONS.md` ledger entries across public epics |
| `cns://proof-packets` | Sanitized PR Proof readiness & verification receipts (private epics redacted) |
| `cns://active-scope` | Claimed cards, declared `owns_paths`, and active path reservations |
| `cns://finops` | Sanitized empirical FinOps cost-per-verified-card leaderboard & rework summary (private epics excluded) |

### 3. Built-In Chief of Staff Prompts (`prompts/list` & `prompts/get`)

| Prompt Name | Optional Arguments | Purpose |
| :--- | :--- | :--- |
| **`cos_daily_briefing`** | `epic` | Assembles live overview, top 15 ready cards, board control/messages, trust/sandbox summary, and 24h usage vs. quotas into a briefing prompt that treats `<untrusted_*>` blocks strictly as data |
| **`cos_triage_queue`** | `epic` | Focuses the CoS agent on pending Owner Inbox directives, top-priority ready cards plus capacity warnings, blocked/awaiting items, and active board messages or pause state |
| **`cos_metaswarm_watchdog`** | `epic` | Runs `cns_orchestrator_tick` plus a live board control snapshot so the CoS can review circuit breakers, worktree `owns_paths` collisions, stale claims, Skeptic QA findings, and upward escalations |
| **`cos_adjudicate_conflict`** | `epic`, `card_a`, `card_b` | Inspects overlapping worktree/branch collisions and evaluates deterministic merge-order adjudication (or semantic tie escalation via `escalation_target`) |

### 4. Zero-Trust Boundaries and Security Guarantees

SwarmCNS MCP enforces non-overridable security invariants (`framework/cns_mcp.py`, machine-checked in `McpProfileMatrix.lean`):

| Security Guarantee | Enforcement Mechanism |
| :--- | :--- |
| **Human-only escapes never exposed (`deny_human_only`)** | `cns_trash_purge`, `cns_policy_activate`, `cns_mandate_steer`, `cns_decision_resolve_human`, `cns_decision_rollback`, `cns_override_skeptic`, `cns_skip_skeptic`, `cns_skeptic_override`, `cns_skeptic_skip`, `cns_skill_admit_external`, `cns_skill_trusted_catalog_edit`, `cns_skill_waiver_decide_human`, `cns_chain_approve`, `cns_chain_start`, `cns_followon_resolve_decision_human`, live outbound sends (`cns_intake_reply_send`, `cns_github_reply_send`, `cns_email_send`), `trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `team leave`, `accept-application`, `decline-application`, and `sandbox shell`/`run` are absent from `tools/list` and rejected across all 6 profiles (including `core` and `full`). |
| **Zero-trust claim gates stay active in `full`** | `cns_claim` hardcodes `override_quota=False` and `accept_remote_card=False`, so `SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, and `QueuePrecedenceError` cannot be bypassed over MCP. |
| **Unsafe card creation blocked** | `cns_new_card` and `cns_bug` invoke `check_peer_card_safety()` with `auto_approve_dangerous=False`, blocking protected paths and high-risk payloads even in the `cos` profile. |
| **Prompt-injection fencing preserved** | `cns_board_snapshot`, `cns_card_read`, `cns_overview`, and `cns_search` retain `<untrusted_*>` delimiters and `peer_cannot_authorize_execution: true` on non-`local_self` content and recursively strip unfenced `raw_message` fields. |
| **Reserved human handle anti-spoofing** | `cns_board_post` rejects attempts to set `from_agent` to reserved human handles (`owner`, `leader`, `human`, `human_owner`). |
| **Strict typed JSON Schemas** | Every MCP tool enforces `additionalProperties: false`, `required`, and `enum` validation before invoking handlers. |
| **Typed `effect_class` & `outcome_state`** | Every tool exposes `annotations.effect_class` (`read`, `change`, `send`, `spend`, `irreversible`) in `tools/list`, and every `tools/call` result emits a structured `outcome_state` (`done`, `refused`, `failed`, `cancelled`, `unknown`). |

### 6. Choosing a Profile: readonly vs. owner_readonly vs. inbox_only vs. cos vs. full

SwarmCNS splits MCP access into six least-privilege profiles (with the compact 20-tool **`core`** profile as the default when `--profile` is omitted) so monitoring agents cannot mutate state, external drop bots remain strictly scoped to blind intake drops and closing their own replied items, everyday coding agents load minimal schema tokens (`core`), and orchestration agents (`cos`) cannot steal work cards from coding swarms. Every `tools/call` invokes `evaluate_mcp_tool_gate(profile, tool_tier)` — machine-checked in Lean 4 (`formal/lean/CnsFormal/McpProfileMatrix.lean`, 30 states, `0 sorry`, `0 axiom`):

| Profile | Permitted Tiers | Tool Count | Intended Use |
| :--- | :--- | :---: | :--- |
| **`readonly`** | `read` | `43` tools | Executive briefings, upstream drift radar (`cns_upstream_status`), preflight coherence (`cns_preflight_check`), next-batch triage (`cns_next_batch`), background chain status (`cns_chain_status`), follow-on ledger (`cns_followon_list`), local strategy digest (`cns_strategy_digest`), ambient peer/conflict inspection (`cns_ambient_status`), OpenAPI spec/operation discovery (`cns_openapi_list`), one-call Autopilot status digests (`cns_autopilot_report`), self-housekeeping dry-run plan (`cns_housekeep_plan`), hybrid recall (`cns_recall_related`), model router inspection (`cns_models_status`), Autopilot/Reflex/Skills inspection (`cns_autopilot_status`, `cns_reflex_status`, `cns_skills_status`, `cns_skills_catalog_search`), cross-repo status (`cns_cross_repo_status`), `L0..L4` mandate check (`cns_mandate_check_change`), PR Proof Readiness, linked worktree inspection, empirical FinOps leaderboard, portfolio status monitors, bounded dirty worktree diffs, rule-conflict, sentinel, Master Orchestrator watchdog, CRM due radar, webhook status, and external repo audits |
| **`owner_readonly`** | `read` (incl. owner private streams) | `43` tools | Authenticated remote personal assistants over loopback Streamable-HTTP MCP (`cns mcp serve --transport http`) + zero-open-port Cloudflare Tunnel |
| **`inbox_only`** | `inbox_intake` | `2` tools | Blind external intake & creator-scoped closeout (`cns_intake_add`, `cns_intake_resolve`) — drops quarantined `INB-*` items into Stream #1 `Inbox` and lets the same authenticated bot/token close its own replied items with a note & `http(s)` `reply_url`, while denying all reads, `cos_write`, `execution_claim`, and `human_only_escape` |
| **`core`** *(default)* | `CORE_PROFILE_TOOLS` (`read` + `inbox_intake` + `cos_write` + `execution_claim`) | `20` tools | Compact everyday coding and swarm surface (`cns-mcp` / `cns mcp serve` default): `8` read (`cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_board_snapshot`, `cns_validate`, `cns_verify_repo`), `2` intake (`cns_intake_add`, `cns_intake_resolve`), `8` CoS write (`cns_new_card`, `cns_bug`, `cns_comment`, `cns_card_status`, `cns_card_archive`, `cns_inbox_add`, `cns_board_post`, `cns_checkpoint`), and `2` claim/release (`cns_claim`, `cns_release`) |
| **`cos`** | `read` + `inbox_intake` + `cos_write` | `84` tools | Full Chief of Staff orchestration — carding work, card status transitions (`cns_card_status`), follow-on ledger capture & resolution (`cns_followon_add`, `cns_followon_resolve`), ambient conflict resolution (`cns_ambient_conflict_resolve`), governed OpenAPI preview/execution (`cns_openapi_call`), quarantined intake drops & resolution, external skill proposal quarantine (`cns_skills_propose_external`), atomic card promotion, opt-in `$0` self-housekeeping (`cns_housekeep_run`), safe worktree GC & `cns rewind`, reversible card `archive`/`unarchive`/`trash`/`restore`, Owner Email-to-CoS (`cns_email_*`), comments, Owner Inbox directives, board coordination, Pause/Resume, sentinels, conflict adjudication, Skeptic QA, `<= 5s` global kill-switch (`cns_kill_switch_trigger`), policy proposals, `DEC-*` resolution, `wait-human`, `$0` reply drafts, and checkpoints |
| **`full`** | `read` + `inbox_intake` + `cos_write` + `execution_claim` | `86` tools | Full operator surface adding `cns_claim` and `cns_release` alongside every `cos` tool |

#### Extending MCP Tools Safely via `cns_extensions` SPI (`framework/cns_extensions.py`)

External packages depending on `swarmcns` can register domain-specific MCP tools via the `EXTENSION_API_VERSION = "1.0"` Service Provider Interface (`importlib.metadata.entry_points(group="cns_extensions")`, hook `register_mcp_tools(server)`):

- **Zero overhead when unused:** Discovery returns empty in `O(1)` when no extensions are installed.
- **Zero-trust & `repo_posture` gate:** `evaluate_extension_trust()` rejects in-repo code, untrusted extensions, unsandboxed multi-user non-leader callers, and unallowlisted extensions under `public` posture.
- **Non-bypassable escape walls:** Extension tools can never use any `HUMAN_ONLY_ESCAPE_TOOLS` name, declare tier `human_only_escape`, or shadow built-in SwarmCNS tools.

#### Multi-MCP Composition Guardrail (`check_mcp_sibling_configs`)

When running SwarmCNS alongside other MCP servers in a repository `.mcp.json` (or sibling IDE MCP config), never co-mount root-write `filesystem` or `git` MCP servers alongside `/freeze` or read-only personas (`can_edit_code: false`). Both `cns doctor` (`DOC-19`) and `cns guard` run `check_mcp_sibling_configs()` automatically: it stays silent when no repo `.mcp.json` exists and emits actionable warnings when an unrestricted sibling `filesystem`/`git` server could bypass SwarmCNS edit fences. Prefer scoped read-only mounts or SwarmCNS's own least-privilege MCP profiles (`core` / `readonly` / `cos`).

#### Complete Tool Matrix (`86` Tools)

| Tool Name | Tier | `readonly` | `owner_readonly` | `inbox_only` | `cos` | `full` | Key Parameters / Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `cns_overview` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `exclude_private`, `lite` |
| `cns_ready` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `lane`, `stream`, `fit_local` |
| `cns_card_read` | `read` | Yes | Yes | No | Yes | Yes | `card_id` *(required)*, `epic`, `include_brief` |
| `cns_search` | `read` | Yes | Yes | No | Yes | Yes | `query` *(required)*, `scope`, `epic`, `exclude_private`, `include_archive`, `limit` |
| `cns_board_snapshot` | `read` | Yes | Yes | No | Yes | Yes | `message_limit`, `for_agent`, `unread_only` |
| `cns_verify_repo` | `read` | Yes | Yes | No | Yes | Yes | `strict` |
| `cns_trust_status` | `read` | Yes | Yes | No | Yes | Yes | `{}` |
| `cns_usage_show` | `read` | Yes | Yes | No | Yes | Yes | `{}` |
| `cns_validate` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `strict`, `decisions_base` |
| `cns_check_rules` | `read` | Yes | Yes | No | Yes | Yes | `strict` |
| `cns_sentinel_check` | `read` | Yes | Yes | No | Yes | Yes | `slug`, `require_ci`, `verify_head` |
| `cns_orchestrator_tick` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `include_policy`, `ci_failures`, `tamper_alerts`, `max_stall_minutes`, `protected_path_edits` (always read-only) |
| `cns_ops_due` | `read` | Yes | Yes | No | Yes | Yes | `days`, `include_closed`, `exclude_private` (CRM/outreach due radar; PII-masked in `readonly`) |
| `cns_notify_status` | `read` | Yes | Yes | No | Yes | Yes | `{}` (redacted local webhook target & delivery status; zero network calls) |
| `cns_get_card_dirty_diff` | `read` | Yes | Yes | No | Yes | Yes | `card_id` *(required)*, `epic` (bounded, secret-redacted local dirty worktree diff) |
| `cns_check_pr_proof` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `cards`, `diff_paths`, `diff_file`, `base`, `head`, `auto_discover`, `strict`, `strict_scope`, `require_cross_model`, `require_head_match`, `allow_unlinked_prs`, `include_markdown` |
| `cns_list_worktrees` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `target_branch` (IDE-aware worktree auto-discovery & split-brain `_cns/` check) |
| `cns_worktree_status` | `read` | Yes | Yes | No | Yes | Yes | `card_id`, `epic`, `target_branch`, `worktree` (cleanliness & squash-merge gate status) |
| `cns_finops_leaderboard` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `card`, `share_card`, `anonymize`, `exclude_private` (empirical cost per verified card & rework) |
| `cns_recall_related` | `read` | Yes | Yes | No | Yes | Yes | `query` *(required)*, `epic`, `no_decay`, `semantic`, `limit`, `exclude_private` (dual-table FTS5 + 2-hop bridge recall) |
| `cns_autopilot_status` | `read` | Yes | Yes | No | Yes | Yes | `profile`, `exclude_private`, `limit`, `include_inactive` (clamped profile, Green/Amber/Orange/Red budget band, kill-switch, agents, `ResultsLedger`) |
| `cns_autopilot_report` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `since`, `history`, `exclude_private` (one-call `$0` status digest, 4-tier escalation state, and 4-part Stop-and-Ask summary) |
| `cns_reflex_status` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `exclude_private`, `include_events` (`$0` reflex rules, bounded state, dry-run wakeup recommendations) |
| `cns_models_status` | `read` | Yes | Yes | No | Yes | Yes | `surface`, `exclude_private` (effective per-task LLM router profiles, fallbacks, USD caps, and circuit breakers; never echoes raw keys) |
| `cns_skills_status` | `read` | Yes | Yes | No | Yes | Yes | `exclude_private`, `limit` (`<untrusted_skill_observation>`-fenced observations + SHA-256-verified admitted skills) |
| `cns_skills_catalog_search` | `read` | Yes | Yes | No | Yes | Yes | `query`, `catalog_id`, `repo`, `limit`, `exclude_private` (`openWorldHint: true`; searches SHA-pinned `skills.trusted_catalogs` when enabled) |
| `cns_cross_repo_status` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `exclude_private` (Cross-Repo Dependency Links health & cycle/privacy status) |
| `cns_mandate_check_change` | `read` | Yes | Yes | No | Yes | Yes | `paths`, `tier`, `layer` (`L0..L4` Self-Improvement Envelope path check) |
| `cns_backlog_hygiene` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `stale_days`, `check_gherkin`, `include_private` (`$0` backlog hygiene scan) |
| `cns_bulk_preview` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `status`, `tag`, `add_tag` (dry-run bulk mutation preview) |
| `cns_personas_catalog` | `read` | Yes | Yes | No | Yes | Yes | `persona` (opt-in specialist personas catalog) |
| `cns_teams_list` | `read` | Yes | Yes | No | Yes | Yes | `team` (named agent teams & human seat catalog) |
| `cns_workflows_list` | `read` | Yes | Yes | No | Yes | Yes | `{}` (composable starter workflows catalog) |
| `cns_workflow_plan` | `read` | Yes | Yes | No | Yes | Yes | `workflow`, `epic` (dry-run expanded workflow DAG preview) |
| `cns_housekeep_plan` | `read` | Yes | Yes | No | Yes | Yes | `mode`, `trigger`, `respect_cooldown`, `exclude_private` (dry-run `$0` self-housekeeping plan across Tier 1/2/3; strictly read-only) |
| `cns_ambient_status` | `read` | Yes | Yes | No | Yes | Yes | `session_id`, `exclude_private` (live cross-chat ambient sessions, path leases, escalated conflicts, and bounded peer radar) |
| `cns_openapi_list` | `read` | Yes | Yes | No | Yes | Yes | `spec`, `query`, `method`, `exclude_private` (list registered OpenAPI 3.x / Swagger 2.0 specs or inspect operations without exposing auth secrets) |
| `cns_chain_status` | `read` | Yes | Yes | No | Yes | Yes | `chain_id`, `include_history`, `exclude_private` (read single-orchestrator background swarm chain state, sidecar lease, and round history) |
| `cns_followon_list` | `read` | Yes | Yes | No | Yes | Yes | `status`, `kind`, `epic`, `exclude_private`, `limit` (inspect `.cns-board/followons.json` durable follow-on items) |
| `cns_strategy_digest` | `read` | Yes | Yes | No | Yes | Yes | `horizon_days`, `write_brief`, `exclude_private` (generate or inspect strictly local `0o600` `.cns-local/STRATEGY_BRIEF.md` digest) |
| `cns_preflight_check` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `deep`, `cards`, `exclude_private` (Two-Tier `<200ms` cross-epic preflight coherence check) |
| `cns_next_batch` | `read` | Yes | Yes | No | Yes | Yes | `epic`, `tiers`, `limit`, `exclude_private` (`$0` unified next-batch triage across intake, follow-ons, drafts & ready work) |
| `cns_upstream_status` | `read` | Yes | Yes | No | Yes | Yes | `exclude_private` (strictly read-only opt-in Upstream Drift Radar status; never writes or triggers outbound requests) |
| `cns_intake_add` | `inbox_intake` | No | No | Yes | Yes | Yes | `title` *(required)*, `body`, `sender`, `source_ref`, `route`, `target_stream`, `suggested_stream`, `target_epic_hint`, `tags`, `attachments` (blind write-only quarantined `INB-*` drop in Stream #1 `Inbox` or routed non-code stream) |
| `cns_intake_resolve` | `inbox_intake` | No | No | Yes | Yes | Yes | `card_id` *(required)*, `note` *(required)*, `reply_url` (`http(s)`), `epic`, `resolution` (marks quarantined `INB-*` replied/done with zero deletions; fail-closed creator-identity match under `inbox_only`) |
| `cns_new_card` | `cos_write` | No | No | No | Yes | Yes | `card_id`, `title`, `stage` *(required)*; enforces `DangerousCardError` & pause gate |
| `cns_bug` | `cos_write` | No | No | No | Yes | Yes | `title` *(required)*; auto-generates `BUG-NN` if `card_id` omitted |
| `cns_comment` | `cos_write` | No | No | No | Yes | Yes | `card_id`, `message` *(required)*; works even on claimed cards |
| `cns_card_status` | `cos_write` | No | No | No | Yes | Yes | `card_id`, `status`, `note` *(required)*; `epic`, `reopen`, `clear_agent`, `awaiting`, `question` |
| `cns_inbox_add` | `cos_write` | No | No | No | Yes | Yes | `message` *(required)*, `kind` (`directive`, `answer`, `follow_on`, `note`), `shared` |
| `cns_inbox_ack` | `cos_write` | No | No | No | Yes | Yes | `entry_id` *(required)*, `by`, `note` |
| `cns_board_post` | `cos_write` | No | No | No | Yes | Yes | `message` *(required)*, `to`, `kind`, `reply_to`, `done` |
| `cns_pause` | `cos_write` | No | No | No | Yes | Yes | `message` *(required)*, `by` |
| `cns_resume` | `cos_write` | No | No | No | Yes | Yes | `message`, `by` *(Leader-only in `multi_user`)* |
| `cns_checkpoint` | `cos_write` | No | No | No | Yes | Yes | `epic` |
| `cns_usage_record` | `cos_write` | No | No | No | Yes | Yes | `tokens` *(required)*, `cost_usd`, `card_id`, `kind` |
| `cns_sentinel_set` | `cos_write` | No | No | No | Yes | Yes | `slug`, `status` *(required)*, `head_sha`, `ci_verified_green`, `high_water_marks` |
| `cns_adjudicate_conflict` | `cos_write` | No | No | No | Yes | Yes | `epic`, `card_a`, `card_b`, `candidates`, `apply` |
| `cns_skeptic_audit` | `cos_write` | No | No | No | Yes | Yes | `epic`, `apply`, `reopen_on_defect`, `open_bugs` |
| `cns_promote_card` | `cos_write` | No | No | No | Yes | Yes | `src_card_id`, `from_epic`, `to_epic` *(required)*; `new_id`, `stage`, `gate`, `lane`, `note`, `dry_run` |
| `cns_worktree_gc` | `cos_write` | No | No | No | Yes | Yes | `confirm`, `target_branch` (`--dry-run` default; removes clean, merged, unlocked, inactive trees only when `confirm: true`) |
| `cns_rewind_card` | `cos_write` | No | No | No | Yes | Yes | `card_id` *(required)*; `epic`, `reason`, `failure_category`, `keep_worktree`, `expected_claim_epoch`, `verify_log_path` |
| `cns_kill_switch_trigger` | `cos_write` | No | No | No | Yes | Yes | `reason` *(required)*; `actor`, `grace_seconds`, `terminate_processes` (`effect_class: "irreversible"`, `<= 5s` global kill-switch + board pause) |
| `cns_intake_reply_draft` | `cos_write` | No | No | No | Yes | Yes | `card_id` *(required)*, `epic`, `message` (creates `$0` recall draft reply gated behind human TOCTOU send) |
| `cns_mandate_propose_amendment` | `cos_write` | No | No | No | Yes | Yes | `title`, `layer`, `patch`, `rationale` (L2 proposal only; cannot self-activate) |
| `cns_mandate_decide` | `cos_write` | No | No | No | Yes | Yes | `proposal_id`, `action`, `actor`, `reason` |
| `cns_mandate_cosign` | `cos_write` | No | No | No | Yes | Yes | `proposal_id`, `actor`, `model_family` |
| `cns_decision_resolve` | `cos_write` | No | No | No | Yes | Yes | `decision_id`, `resolution`, `save_rule` |
| `cns_reflex_tick` | `cos_write` | No | No | No | Yes | Yes | `epic`, `dry_run` (`$0` bounded reflex evaluation & non-destructive local actions) |
| `cns_knowledge_flag` | `cos_write` | No | No | No | Yes | Yes | `epic`, `subject`, `knowledge_kind`, `reason` (flags Knowledge Factory staleness/curation) |
| `cns_request_human_permission` | `cos_write` | No | No | No | Yes | Yes | `card_id`, `epic`, `kind`, `reason`, `threshold_minutes` (`wait-human` clock pause) |
| `cns_card_archive` | `cos_write` | No | No | No | Yes | Yes | `card_id` *(required)*, `epic`, `actor`, `reason` (reversible `_cns/archive/`) |
| `cns_card_unarchive` | `cos_write` | No | No | No | Yes | Yes | `card_id` *(required)*, `epic`, `actor` |
| `cns_card_trash` | `cos_write` | No | No | No | Yes | Yes | `card_id` *(required)*, `epic`, `actor`, `reason` (reversible `_cns/trash/`; `purge` stays human-only) |
| `cns_card_restore` | `cos_write` | No | No | No | Yes | Yes | `card_id` *(required)*, `epic`, `actor` |
| `cns_email_draft_outbound` | `cos_write` | No | No | No | Yes | Yes | `to`, `subject`, `body`, `thread_id` (drafts outbound email under rate/privacy guards) |
| `cns_email_send_outbound` | `cos_write` | No | No | No | Yes | Yes | `draft_id`, `toctou_hash`, `confirm` (enforces human-approved TOCTOU digest + physical rate fuse) |
| `cns_email_process_owner` | `cos_write` | No | No | No | Yes | Yes | `messages` / `mbox` (`openWorldHint: true`; authenticated Owner Email-to-CoS Q&A/directive processing) |
| `cns_skills_propose_external` | `cos_write` | No | No | No | Yes | Yes | `skill_path` *(required)*, `catalog_id`, `repo`, `commit_sha`, `exclude_private` (`openWorldHint: true`; fetches pinned bundle into quarantined `EXTPROP-*`, never admits) |
| `cns_housekeep_run` | `cos_write` | No | No | No | Yes | Yes | `apply` *(default `false`)*, `mode`, `trigger`, `respect_cooldown`, `exclude_private` (opt-in `$0` self-housekeeping under 576-state gate, cooldown & zero deletions) |
| `cns_ambient_conflict_resolve` | `cos_write` | No | No | No | Yes | Yes | `conflict_id`, `answer` *(required)*; `answered_by`, `session_id`, `create_decision`, `exclude_private` (Answer-Anywhere conflict resolution clearing peer holds) |
| `cns_openapi_call` | `cos_write` | No | No | No | Yes | Yes | `spec`, `operation_id` *(required)*; `path_params`, `query_params`, `header_params`, `json_body`, `execute` *(default `false`)* (`openWorldHint: true`; dry-run default or live call behind SSRF, env-var auth & human gate) |
| `cns_followon_add` | `cos_write` | No | No | No | Yes | Yes | `title` *(required)*; `kind`, `epic`, `priority`, `notes`, `exclude_private` (append a durable follow-on item to `.cns-board/followons.json`) |
| `cns_followon_resolve` | `cos_write` | No | No | No | Yes | Yes | `followon_id` *(required)*; `status`, `resolution_note`, `exclude_private` (resolve/defer non-decision follow-ons; `decision` items require human CLI/Dashboard resolution) |
| `cns_claim` | `execution_claim` | No | No | No | No | Yes | `card_id` *(required)*; hardcodes `override_quota=False` & `accept_remote_card=False` |
| `cns_release` | `execution_claim` | No | No | No | No | Yes | `card_id` *(required)*, `status` (`todo`, `done`, `blocked`, `deferred`) |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [SwarmCNS User Guide](../USER_GUIDE.md)
- [SwarmCNS FAQ](../FAQ.md)
- [SwarmCNS Vocabulary](../VOCABULARY.md)
- [Agent Terminal Permissions & Grok Bot Setup](../AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-swarmcns-board)
- [Security Policy](../../SECURITY.md)
- [SwarmCNS Global Safety Rule](../../instructions/CNS_GLOBAL_SAFETY_RULE.md)
- [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)
- [Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
