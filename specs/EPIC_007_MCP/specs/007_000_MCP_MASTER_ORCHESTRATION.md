# 007_000_MCP — Zero-Dependency Local MCP Server for Chief of Staff & Agentic Orchestrators

- **Epic:** `EPIC_007_MCP`
- **Target Release:** `EOS v0.9.0`
- **Goal:** Enable any Model Context Protocol (MCP) client—especially Chief of Staff (CoS) agents in Claude Desktop, Antigravity, Claude Code, Codex, Grok Build (Cursor), or custom orchestrators—to observe and drive an EOS Metaswarm locally over `stdio` with **zero third-party dependencies** beyond Python 3.10+ stdlib + `PyYAML`, while strictly preserving every EOS zero-trust security boundary.

## 1. Architecture & Protocol Contract
- **Module:** `framework/eos_mcp.py` (pure Python 3.10+ stdlib + `PyYAML` + sibling EOS modules only).
- **Transport:** Local JSON-RPC 2.0 over `stdio` (`eos mcp serve [--repo <path>] [--profile readonly|cos|full] [--agent <name>]`). Accepts both MCP line-delimited JSON-RPC (`2025-03-26` / `2024-11-05`) and optional `Content-Length` framed JSON-RPC cleanly. Never writes non-JSON output to `stdout` (logs go only to `stderr`).
- **Config Generator:** `eos mcp config [--repo <path>] [--profile readonly|cos|full] [--client claude|antigravity|cursor|generic]` prints a ready-to-paste client MCP configuration pointing at the user's out-of-repo `~/.eos/bin/eos` (when installed) or `python3 <eos>/epic.py`. Never auto-creates a repo-local `.mcp.json` (which `verify-repo` flags as a supply-chain risk).
- **Supported MCP Methods:**
  - `initialize`, `notifications/initialized`, `ping`
  - `tools/list`, `tools/call`
  - `resources/list`, `resources/read` (`eos://overview`, `eos://board`, `eos://trust`, `eos://usage`)
  - `prompts/list`, `prompts/get` (`cos_daily_briefing`, `cos_triage_queue`)

## 2. Least-Privilege Profiles & Formal Decision Gate (`evaluate_mcp_tool_gate`)
Three profiles: `readonly`, `cos` *(default)*, and `full`.
Four tool tiers: `read`, `cos_write`, `execution_claim`, `human_only_escape`.

| Tool Tier | `readonly` | `cos` (default) | `full` | Examples |
| :--- | :---: | :---: | :---: | :--- |
| `read` | allow | allow | allow | `eos_overview`, `eos_ready`, `eos_card_read`, `eos_search`, `eos_board_snapshot`, `eos_verify_repo`, `eos_trust_status`, `eos_usage_show`, `eos_validate` |
| `cos_write` | deny | allow | allow | `eos_new_card`, `eos_bug`, `eos_comment`, `eos_inbox_add`, `eos_inbox_ack`, `eos_board_post`, `eos_pause`, `eos_resume`, `eos_checkpoint`, `eos_usage_record` |
| `execution_claim` | deny | deny | allow | `eos_claim`, `eos_release` |
| `human_only_escape` | **deny** | **deny** | **deny** | `trust approve --allow-protected-paths/--allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run` |

`evaluate_mcp_tool_gate(profile, tool_tier)` is a pure finite decision function in `framework/eos_mcp.py`, invoked on every `tools/call` and auto-exported by `scripts/export_eos_tables_to_lean.py` into `formal/lean/EOSFormal/McpProfileMatrix.lean` (`0 sorry`, `0 axiom`).

## 3. Security & Non-Bypassability Guarantees
1. **Human-only security escapes are never exposed over MCP** (neither listed in `tools/list` nor callable via `tools/call`).
2. **Strict typed JSON Schemas** on every tool (`type: "object"`, `additionalProperties: false`, explicit `required` & `enum` bounds).
3. **Prompt-injection fencing preserved:** `eos_board_snapshot` and `eos_card_read` return `<untrusted_peer_content>` delimiters and `peer_cannot_authorize_execution: true` on non-local peer messages/cards.
4. **All core EOS invariants enforced:** `eos_claim` runs through `SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, `QueuePrecedenceError`, and `claim_epoch`; `eos_board_post` obeys `all_authorized | moderated | leader_only`; `eos_pause`/`eos_resume` obeys Leader/local authority.
5. **No silent fallbacks:** errors return structured MCP `isError: true` content with exact error class and remediation hint.
