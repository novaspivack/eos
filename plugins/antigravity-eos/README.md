# EOS (Epic Operating System) — Antigravity Plugin

Official Google Antigravity plugin for **[EOS (Epic Operating System)](https://github.com/novaspivack/eos)** — Git-native execution memory, zero-trust multi-agent coordination, Chief of Staff MCP tools, verified work cards, and automatic live board directive delivery.

## What This Plugin Bundles

- **MCP Server (`mcp_config.json`):** Connects Antigravity to the local stdio EOS MCP server (`~/.eos/bin/eos mcp serve --profile cos` — 67 Chief of Staff tools; `readonly` 33 tools, `owner_readonly` 33 tools, `inbox_only` 1 blind intake tool, and `full` 69 tools are also supported).
- **On-Demand Workflow Skill (`skills/eos-workflow/SKILL.md`):** Teaches agents the complete EOS lifecycle (state rehydration, atomic card claims, `epic.py verify` receipts, conversation forking safety, live board directives, and strict pre-push gates) without bloating always-on context.
- **16-Command `/eos` Slash Command Pack (`17` skills via `skills/eos*/SKILL.md`):** Exposes `/eos`, `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-panel`, `/eos-flow`, `/eos-design`, `/eos-audit`, `/eos-harden`, and `/eos-govern` directly in Antigravity's `/` slash menu (plus `eos-workflow`).
- **Lean Always-On Pointer Rule (`rules/AGENTS.md`):** Lightweight repository pointer for EOS-managed repos (`specs/EOS_HOME.md`, `_eos/`, or `eos/epic.py`).
- **Automatic Live Directive Push & Card-Creation Guard Hooks (`hooks.json` + `hooks/eos_board_poll.py` + `hooks/eos_card_guard.py`):** Pure Python stdlib `<15ms` hooks: `PreInvocation` (`eos_board_poll.py`) surfaces unread Owner Priority Directives from `.eos-board/messages.jsonl` on every turn (worktree-aware, per-conversation deduplicated, fail-open `{}` on non-EOS workspaces), and `PreToolUse` (`eos_card_guard.py`) blocks raw hand-written `_eos/EPIC.md` or `_eos/work/*.md` files so new cards always route through `epic.py new` / `epic.py init` (while allowing targeted edits and test/temp paths).

## Prerequisites

Install the EOS CLI once locally before enabling the MCP server:

```bash
# Option A: Global Trusted CLI (recommended for zero-trust external repos)
python3 /path/to/eos/scripts/install_global.py
~/.eos/bin/eos --version

# Option B: PyPI package (installs `eos` and `eos-mcp` on PATH)
pip install epic-operating-system
eos --version
```

## Security & Privacy Disclosure

- **100% Local Execution:** Runs only against local Git repositories via stdio. Zero outbound network calls, zero telemetry, zero API keys, and zero OAuth credentials required.
- **Least-Privilege MCP Surface:** Human-only security escapes (`--no-verify`, policy edits, destructive resets) are excluded from all MCP profiles.

## Links

- **Repository:** https://github.com/novaspivack/eos
- **Quick Start:** https://github.com/novaspivack/eos/blob/main/QUICKSTART.md
- **IDE Plugins Handbook:** https://github.com/novaspivack/eos/blob/main/docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md
- **License:** AGPL-3.0
