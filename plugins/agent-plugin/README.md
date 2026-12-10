# EOS (Epic Operating System) — Portable Agent Plugin (v1.0.0)

Configuration-only **Agent Plugins v1.0.0** package for **[EOS (Epic Operating System)](https://github.com/novaspivack/eos)** — compatible with **Nous Research Hermes Agent** and any Agent Plugins v1.0.0 harness.

Provides:
- **Stdio MCP Server (`mcp.json`):** Launches the user's locally installed `eos` CLI (`eos mcp serve --profile cos` — 58 Chief of Staff tools; `readonly` 25 tools, `owner_readonly` 25 tools, `inbox_only` 1 blind intake tool, and `full` 60 tools are also supported).
- **Workflow Skill (`skills/eos-workflow/SKILL.md`):** On-demand execution protocol for EOS state rehydration, atomic work-card claims, `epic.py verify` receipts, conversation forking safety, live board directives, and strict pre-push checks.
- **14-Command `/eos` Skill Pack (`skills/eos*/SKILL.md`):** Portable skills for `/eos`, `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-design`, `/eos-audit`, `/eos-harden`, and `/eos-govern`.

## Prerequisites

Install the `eos` CLI on your `PATH` once before enabling this plugin:

```bash
# Option A: Install from PyPI (recommended — puts `eos` directly on PATH)
pip install epic-operating-system
eos --version

# Option B: Global Trusted CLI from a local EOS checkout
python3 /path/to/eos/scripts/install_global.py
export PATH="$HOME/.eos/bin:$PATH"
eos --version
```

## MCP Profiles

| Profile | Tools | Capabilities |
| :--- | :---: | :--- |
| **`readonly`** | 25 | Read-only portfolio, epic, card, board, recall, worktree, FinOps, autopilot, reflex, skills, mandates, decisions, and doctor inspection |
| **`owner_readonly`** | 25 | Owner read-only surface (same 25 read-only inspection tools without mutations) |
| **`inbox_only`** | 1 | Blind write-only intake drop profile (`eos_intake_add` only; zero read or execution access) |
| **`cos`** *(default)* | 58 | Chief of Staff triage, intake, carding, board steering, rewind, worktree GC, kill-switch, mandates, decisions, archive/trash, email CoS, and verification |
| **`full`** | 60 | Full local operator surface (human-only constitutional security escapes remain excluded) |

## Disclosure (Hermes Catalog Rule 13)

- **Configuration-only package:** Contains `plugin.json`, `mcp.json`, `README.md`, `skills/eos-workflow/SKILL.md`, `skills/eos-govern/SKILL.md`, and the 14 `/eos*` skill directories (`skills/eos*/SKILL.md`) — zero bundled Python runtime code, zero pip dependencies installed by the plugin, zero background daemons, and zero self-updaters.
- **Local executable invocation:** When enabled, the host harness starts the user's locally installed `eos` binary over stdio (`eos mcp serve --profile cos`) to read and manage EOS Markdown state (`_eos/`, `.eos-board/`, `.eos-local/`) inside local Git repositories.
- **Zero network / zero telemetry / zero credential harvesting:** EOS performs zero outbound network requests, sends zero telemetry, and requires no API keys or OAuth credentials. All human-only security escapes remain blocked from MCP.

## Links

- **Repository:** https://github.com/novaspivack/eos
- **Quick Start:** https://github.com/novaspivack/eos/blob/main/QUICKSTART.md
- **Security Model:** https://github.com/novaspivack/eos/blob/main/SECURITY.md
- **License:** AGPL-3.0
