# EOS (Epic Operating System) — Claude Code Plugin

**EOS (Epic Operating System)** is a Git-native add-on that helps agents coordinate with zero collisions, zero clobbering, and no dropped balls. It also enables "Metaswarm" coordination between separate concurrent agents running in different chats and even different IDEs — all using Git as the transport layer with no servers needed and no platform lock-in.

## Prerequisites

Install the `eos` CLI once locally before enabling the MCP server:

```bash
# Option A: Install from PyPI (puts `eos` and `eos-mcp` on PATH)
pip install epic-operating-system
eos --version

# Option B: Global Trusted CLI from a local EOS checkout
python3 /path/to/eos/scripts/install_global.py
export PATH="$HOME/.eos/bin:$PATH"
eos --version
```

## Included Components & Optional Local MCP Server

- **Workflow Skill (`skills/eos-workflow/SKILL.md`):** On-demand guide for EOS state rehydration, atomic work-card claims, `epic.py verify` receipts, conversation forking safety, live board directives, and strict pre-push checks.
- **16 Native Slash Commands (`commands/eos*.md`, plus `eos-workflow.md`):** `/eos`, `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-panel`, `/eos-flow`, `/eos-design`, `/eos-audit`, `/eos-harden`, and `/eos-govern` with `$ARGUMENTS` support.
- **Optional Local Stdio MCP Server:** Claude Code users who want the 67 Chief of Staff MCP tools (`readonly` 33, `owner_readonly` 33, `inbox_only` 1, `cos` 67, `full` 69) can register the local stdio server in one command (or install via `/plugin marketplace add novaspivack/eos`):

```bash
claude mcp add eos -- eos mcp serve --profile cos
```

## Security & Privacy

100% local execution against local Git repositories over stdio. Zero network calls, zero telemetry, zero API keys, and zero OAuth credentials. Human-only security escapes remain excluded from MCP.

- **Repository:** https://github.com/novaspivack/eos
- **Documentation:** https://github.com/novaspivack/eos/tree/main/docs
- **License:** AGPL-3.0
