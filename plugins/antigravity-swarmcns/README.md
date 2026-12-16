# SwarmCNS™ — Antigravity Plugin

Official Google Antigravity plugin for **[SwarmCNS](https://github.com/swarmcns/swarmcns)** — Git-native execution memory, zero-trust multi-agent coordination, Chief of Staff MCP tools, verified work cards, and automatic live board directive delivery.

## What This Plugin Bundles

- **MCP Server (`mcp_config.json`):** Connects Antigravity to the local stdio SwarmCNS MCP server (`~/.cns/bin/cns mcp serve --profile cos` — 84 Chief of Staff tools; `core` 20 tools, `readonly` 43 tools, `owner_readonly` 43 tools, `inbox_only` 2 intake tools, and `full` 86 tools are also supported).
- **On-Demand Workflow Skill (`skills/cns-workflow/SKILL.md`):** Teaches agents the complete SwarmCNS lifecycle (state rehydration, atomic card claims, `cns verify` receipts, conversation forking safety, live board directives, and strict pre-push gates) without bloating always-on context.
- **17-Command `/cns` Slash Command Pack (`18` skills via `skills/cns*/SKILL.md`):** Exposes `/cns`, `/cns-status`, `/cns-next`, `/cns-card`, `/cns-bug`, `/cns-ship`, `/cns-rewind`, `/cns-top`, `/cns-plan`, `/cns-crucible`, `/cns-panel`, `/cns-flow`, `/cns-design`, `/cns-audit`, `/cns-harden`, `/cns-govern`, and `/cns-autopilot` directly in Antigravity's `/` slash menu (plus `cns-workflow`).
- **Lean Always-On Pointer Rule (`rules/AGENTS.md`):** Lightweight repository pointer for SwarmCNS-managed repos (`specs/CNS_HOME.md`, `_cns/` or `_eos/`, or `cns/epic.py`).
- **Automatic Live Directive Push, Card-Creation & Pre-Edit Overlap Guard Hooks (`hooks.json` + `hooks/cns_board_poll.py` + `hooks/cns_card_guard.py` + `hooks/cns_edit_guard.py`):** Pure Python stdlib `<15ms` hooks: `PreInvocation` (`cns_board_poll.py`) surfaces unread Owner Priority Directives and active ambient conflict broadcasts from `.cns-board/` (or legacy `.eos-board/`) on every turn (worktree-aware, per-conversation deduplicated, fail-open `{}` on non-SwarmCNS workspaces), `PreToolUse` (`cns_card_guard.py`) blocks raw hand-written `_cns/EPIC.md` or `_cns/work/*.md` files so new cards always route through `cns new` / `cns init`, and `PreToolUse` (`cns_edit_guard.py`) detects cross-chat overlapping file edits and enforces single-spokesperson conflict arbitration.

## Prerequisites

Install the SwarmCNS CLI once locally before enabling the MCP server:

```bash
# Option A: Global Trusted CLI (recommended for zero-trust external repos)
python3 /path/to/cns/scripts/install_global.py
~/.cns/bin/cns --version

# Option B: PyPI package (installs `cns` and `cns-mcp` on PATH)
pip install swarmcns
cns --version
```

## Security & Privacy Disclosure

- **100% Local Execution:** Runs only against local Git repositories via stdio. Zero outbound network calls, zero telemetry, zero API keys, and zero OAuth credentials required.
- **Least-Privilege MCP Surface:** Human-only security escapes (`--no-verify`, policy edits, destructive resets) are excluded from all MCP profiles.

## Links

- **Repository:** https://github.com/swarmcns/swarmcns
- **Quick Start:** https://github.com/swarmcns/swarmcns/blob/main/QUICKSTART.md
- **IDE Plugins Handbook:** https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md
- **License:** Apache-2.0 (see [plugins/LICENSE](../LICENSE))
