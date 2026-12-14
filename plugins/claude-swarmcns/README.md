# SwarmCNS™ — Claude Code Plugin

**SwarmCNS** is a Git-native add-on that helps agents coordinate with zero collisions, zero clobbering, and no dropped balls. It also enables "Metaswarm" coordination between separate concurrent agents running in different chats and even different IDEs — all using Git as the transport layer with no servers needed and no platform lock-in.

## Prerequisites

Install the `cns` CLI once locally before enabling the MCP server:

```bash
# Option A: Install from PyPI (puts `cns` and `cns-mcp` on PATH)
pip install swarmcns
cns --version

# Option B: Global Trusted CLI from a local SwarmCNS checkout
python3 /path/to/cns/scripts/install_global.py
export PATH="$HOME/.cns/bin:$PATH"
cns --version
```

## Included Components & Optional Local MCP Server

- **Workflow Skill (`skills/cns-workflow/SKILL.md`):** On-demand guide for SwarmCNS state rehydration, atomic work-card claims, `cns verify` receipts, conversation forking safety, live board directives, and strict pre-push checks.
- **17 Native Slash Commands (`commands/cns*.md`, plus `cns-workflow.md`):** `/cns`, `/cns-status`, `/cns-next`, `/cns-card`, `/cns-bug`, `/cns-ship`, `/cns-rewind`, `/cns-top`, `/cns-plan`, `/cns-crucible`, `/cns-panel`, `/cns-flow`, `/cns-design`, `/cns-audit`, `/cns-harden`, `/cns-govern`, and `/cns-autopilot` with `$ARGUMENTS` support.
- **Optional Local Stdio MCP Server:** Claude Code users who want the 76 Chief of Staff MCP tools (`core` 20, `readonly` 37, `owner_readonly` 37, `inbox_only` 2, `cos` 76, `full` 78) can register the local stdio server in one command (or install via `/plugin marketplace add swarmcns/swarmcns`):

```bash
claude mcp add cns -- cns mcp serve --profile cos
```

## Security & Privacy

100% local execution against local Git repositories over stdio. Zero network calls, zero telemetry, zero API keys, and zero OAuth credentials. Human-only security escapes remain excluded from MCP.

- **Repository:** https://github.com/swarmcns/swarmcns
- **Documentation:** https://github.com/swarmcns/swarmcns/tree/main/docs
- **License:** Apache-2.0 (see [plugins/LICENSE](../LICENSE))
