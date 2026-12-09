# Deferred Wave 2 Clients — Thin Generic EOS Setup Recipes

Community setup recipes for **Factory**, **Jules**, **Amp**, **Goose**, and **Zed** using **EOS (Epic Operating System)**'s standard generic `stdio` MCP preset (`--client generic`) and lean `AGENTS.md` rules.

> **Honest Status Notice:** Dedicated `--client` config printers in `eos mcp config` and dedicated `--target` installers in `scripts/install_plugin.py` for **Factory**, **Jules**, **Amp**, **Goose**, and **Zed** are **deferred**. Today, EOS provides native Wave 1 presets for `opencode`, `cline`, and `roo` (alongside `antigravity`, `claude`, `cursor`, `codex`, `devin`, `openclaw`, `vscode`, and `windsurf`). Use the generic `stdio` MCP and `AGENTS.md` recipes below to connect these five Wave 2 clients cleanly right now.

## Table of Contents

1. [Wave 2 Support Summary](#1-wave-2-support-summary)
2. [Shared Prerequisites: Global Trusted CLI & Lean `AGENTS.md`](#2-shared-prerequisites-global-trusted-cli--lean-agentsmd)
3. [Factory Setup](#3-factory-setup)
4. [Jules Setup](#4-jules-setup)
5. [Amp Setup](#5-amp-setup)
6. [Goose Setup](#6-goose-setup)
7. [Zed Setup](#7-zed-setup)

---

## 1. Wave 2 Support Summary

| Client | Dedicated Installer / `--client` Preset | Recommended Integration Path Today | Recommended Profile |
| :--- | :--- | :--- | :--- |
| **Factory** | Deferred | `--client generic` (`mcpServers.eos`) + `AGENTS.md` | `full` or `cos` |
| **Jules** | Deferred | `AGENTS.md` + `.agents/skills/eos-workflow/SKILL.md` + `epic.py` CLI | `full` (via CLI) |
| **Amp** | Deferred | `--client generic` (`mcpServers.eos`) + `AGENTS.md` | `cos` or `full` |
| **Goose** | Deferred | Generic `stdio` command (`~/.eos/bin/eos ... mcp serve`) + `AGENTS.md` | `cos` or `readonly` |
| **Zed** | Deferred | Zed `context_servers` `stdio` entry + `AGENTS.md` | `cos` or `readonly` |

[↑ Back to Top](#table-of-contents)

---

## 2. Shared Prerequisites: Global Trusted CLI & Lean `AGENTS.md`

Install the out-of-repo **Global Trusted CLI** (`~/.eos/bin/eos`) once so external clients execute verified read-only code from `~/.eos/trusted/`:

```sh
# Install ~/.eos/trusted/ (0444) and ~/.eos/bin/eos from your official eos clone
python3 /path/to/eos/scripts/install_global.py
```

Add this compact coordination block to your repository's root `AGENTS.md` (and keep full workflow steps in [`.agents/skills/eos-workflow/SKILL.md`](../../.agents/skills/eos-workflow/SKILL.md)):

```markdown
<!-- eos:start -->
## EOS Coordination Contract (Required)

- **State & Pause Check:** Run `python3 eos/epic.py board status` and read `specs/EOS_HOME.md` before editing.
- **Atomic Claim Before Editing:** Claim one ready card with explicit `--owns-paths` before touching files (`python3 eos/epic.py claim S1-01 --agent worker-1 --epic specs/EPIC_001_APP --owns-paths app/main.py`).
- **Refusals Are Hard Stops:** If `claim` refuses (`CardClaimedError`, `QueuePrecedenceError`, `SandboxRequiredError`), stop or pick a disjoint card / `--worktree`. Never force-release another agent's card.
- **Verification Receipts:** Run tests through `python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` before releasing `--status done`.
- **Full Workflow Skill:** Follow `.agents/skills/eos-workflow/SKILL.md` and `eos/EOS_AGENT_RULES.md`.
<!-- eos:end -->
```

[↑ Back to Top](#table-of-contents)

---

## 3. Factory Setup

Use `--client generic` to print a standard `mcpServers.eos` JSON block and register it in your user-level Factory MCP config (outside tracked repo files):

```sh
# Print standard stdio MCP JSON for Factory
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile full --client generic --agent factory-1
```

Paste the emitted `mcpServers.eos` block (`command` + `args`) into Factory's user MCP configuration and ensure `AGENTS.md` is present at the repository root.

[↑ Back to Top](#table-of-contents)

---

## 4. Jules Setup

Jules reads repository instructions from `AGENTS.md` and executes commands inside an isolated cloud task environment. Use `AGENTS.md` + `.agents/skills/eos-workflow/SKILL.md` together with the standard `epic.py` claim, verify, and release commands:

```sh
# 1. Inspect pause state and ready cards
python3 eos/epic.py board status
python3 eos/epic.py ready --epic specs/EPIC_001_APP --json

# 2. Claim a card atomically with explicit file ownership
python3 eos/epic.py claim S1-01 --agent jules-1 --epic specs/EPIC_001_APP --owns-paths app/module.py

# 3. Verify tests with a SHA-256 receipt and release cleanly
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --agent jules-1 -- pytest -q
python3 eos/epic.py release S1-01 --agent jules-1 --status done --note "Verified tests and SHA-256 receipt" --epic specs/EPIC_001_APP
```

*(If running Jules inside a container with `multi_user` sandbox rules enabled, use `eos mcp config --client generic` only in user/runtime settings rather than committing repo-local `.mcp.json` files.)*

[↑ Back to Top](#table-of-contents)

---

## 5. Amp Setup

Generate a generic `mcpServers.eos` `stdio` configuration for **Amp** and merge it into your user-level Amp MCP settings:

```sh
# Print standard stdio MCP JSON for Amp (Chief of Staff or full worker)
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client generic --agent amp-cos
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile full --client generic --agent amp-worker
```

Amp also reads root `AGENTS.md` automatically, so the shared coordination contract above works out of the box.

[↑ Back to Top](#table-of-contents)

---

## 6. Goose Setup

Configure **Goose** with a `stdio` MCP extension invoking `~/.eos/bin/eos` directly (or inspect the command arguments via `--client generic`):

```sh
# 1. Inspect the exact command and args to register as a Goose stdio extension
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client generic --agent goose-cos

# 2. Test launching the EOS MCP stdio server directly
~/.eos/bin/eos --repo /path/to/your-repo mcp serve --profile cos --agent goose-cos
```

In your Goose profile (`~/.config/goose/config.yaml`), register the extension using `cmd: ~/.eos/bin/eos` and `args: ["--repo", "/path/to/your-repo", "mcp", "serve", "--profile", "cos", "--agent", "goose-cos"]`.

[↑ Back to Top](#table-of-contents)

---

## 7. Zed Setup

Zed configures MCP servers under `context_servers` in user settings (`~/.config/zed/settings.json`). Run `--client generic` to print the exact command and arguments, then map them into Zed's `context_servers` block:

```sh
# Print the EOS stdio command and args for reference
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client generic --agent zed-cos
```

Example `~/.config/zed/settings.json` snippet:

```json
{
  "context_servers": {
    "eos": {
      "source": "custom",
      "command": "~/.eos/bin/eos",
      "args": [
        "--repo",
        "/path/to/your-repo",
        "mcp",
        "serve",
        "--profile",
        "cos",
        "--agent",
        "zed-cos"
      ]
    }
  }
}
```

Root human-only escapes (`trust approve`, `allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`) remain blocked across all profiles (`deny_human_only`) in every Wave 2 client.

[↑ Back to Top](#table-of-contents)
