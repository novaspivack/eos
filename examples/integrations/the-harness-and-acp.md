# The Harness / Ghost Bot & ACP Editors (Zed) — SwarmCNS™ Control Plane Guide

Connect autonomous agent runtimes such as **`EvolvingLMMs-Lab/the-harness` / Ghost Bot** and **ACP (Agent Client Protocol)** editors such as **Zed** to **SwarmCNS** as their **Git Software Factory Control Plane** — using native `--client zed` / `--target zed` presets, typed `effect_class` tool metadata, and structured `outcome_state` tool responses.

## Table of Contents

1. [SwarmCNS as a Git Software Factory Control Plane](#1-eos-as-a-git-software-factory-control-plane)
2. [Native Zed + ACP Setup (`--target zed` / `--client zed`)](#2-native-zed--acp-setup---target-zed----client-zed)
3. [Connecting `the-harness` / Ghost Bot Over `stdio` MCP](#3-connecting-the-harness--ghost-bot-over-stdio-mcp)
4. [Typed `effect_class` and `outcome_state` Contracts](#4-typed-effect_class-and-outcome_state-contracts)
5. [Doctor & Supply-Chain Verification](#5-doctor--supply-chain-verification)

---

## 1. SwarmCNS as a Git Software Factory Control Plane

Autonomous harnesses (`EvolvingLMMs-Lab/the-harness`, Ghost Bot) and ACP-compatible IDEs (Zed) already manage tool execution loops and editor sessions. SwarmCNS supplies the durable Git-native execution memory and safety control plane underneath them:

- **Durable execution state:** Epics, cards, append-only `DECISIONS.md`, and hybrid FTS5 `cns recall` memory stay in Git and gitignored `.cns-local/` rather than ephemeral chat context.
- **Least-privilege MCP profiles:** Separate read-only observers (`--profile readonly`), Chief of Staff schedulers (`--profile cos`), and code-claiming workers (`--profile full`).
- **Typed action metadata & outcomes:** Every SwarmCNS MCP tool declares an `effect_class` and returns a machine-readable `outcome_state` so autonomous harnesses never guess whether an action mutated state, was security-refused, or failed.

[↑ Back to Top](#table-of-contents)

---

## 2. Native Zed + ACP Setup (`--target zed` / `--client zed`)

Install the Global Trusted CLI once, then install non-clobbering Zed snippets (`cns-mcp.snippet.json`, `cns-zed.snippet.md`, `skills/cns-workflow/SKILL.md`, and `.cns-plugin.json`) into `~/.config/zed/`:

```sh
# 1. Install ~/.cns/trusted/ and ~/.cns/bin/cns (one-time)
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Preview and install the native Zed SwarmCNS plugin bundle (never clobbers settings.json)
python3 scripts/install_plugin.py --target zed --dry-run
python3 scripts/install_plugin.py --target zed

# 3. Optional: wire reversible <!-- cns:start --> markers into a repo's .rules file
python3 scripts/install_plugin.py --target zed --repo /path/to/your-repo
```

Generate a Zed-native `context_servers.eos` block (`command: {path, args}`) and merge it into your user-level `~/.config/zed/settings.json`:

```sh
# Print Zed-native context_servers.eos JSON for Chief of Staff or full worker mode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed --agent zed-cos
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile full --client zed --agent zed-acp-worker
```

Example `~/.config/zed/settings.json` entry:

```json
{
  "context_servers": {
    "cns": {
      "command": {
        "path": "~/.cns/bin/cns",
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
}
```

> **Security note:** Keep `context_servers` in user-level `~/.config/zed/settings.json`, not repo-committed `.zed/settings.json`. `cns verify-repo --strict` flags repository-bundled `.zed/settings.json` `context_servers` entries and hostile `.rules` instructions as supply-chain traps.

[↑ Back to Top](#table-of-contents)

---

## 3. Connecting `the-harness` / Ghost Bot Over `stdio` MCP

Configure `the-harness` or Ghost Bot to spawn `~/.cns/bin/cns` over `stdio` MCP (`--client generic`) with the narrowest profile needed for its role:

```sh
# 1. Generate a standard mcpServers.eos config block for Ghost Bot / the-harness
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile full --client generic --agent ghost-bot-1

# 2. Or test the stdio MCP server directly against a target repository
~/.cns/bin/cns --repo /path/to/your-repo mcp serve --profile cos --agent harness-cos
```

Recommended control-plane loop for autonomous harnesses:

1. Query `cns_ready` and `cns_recall_related` (or `cns://active-scope`) to pick an unblocked card with non-overlapping `owns_paths`.
2. Acquire an exclusive lock via `cns_claim` inside a dedicated linked worktree (`epic.py worktree spawn`).
3. Verify changes via `epic.py verify` (and `--holdout` where enabled) before calling `cns_check_pr_proof` and `cns_release`.

[↑ Back to Top](#table-of-contents)

---

## 4. Typed `effect_class` and `outcome_state` Contracts

Autonomous harnesses and ACP policy layers can enforce approval policies directly from SwarmCNS MCP's typed tool annotations and response envelopes:

| Field | Allowed Values | How Autonomous Harnesses Use It |
| :--- | :--- | :--- |
| **`effect_class`** | `read`, `change`, `send`, `spend`, `irreversible` | Auto-allow `read` tools (`cns_ready`, `cns_recall_related`, `cns_check_pr_proof`); gate `send` (`cns_board_post`) or `irreversible` operations per policy. |
| **`outcome_state`** | `done`, `refused`, `failed`, `cancelled`, `unknown` | Distinguish policy/zero-trust/profile blocks (`refused` — stop and escalate) from transient errors (`failed`) or clean completions (`done`). |

Human-only security escapes (`trust approve`, `allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`) remain hard-denied (`outcome_state == "refused"`, `deny_human_only`) regardless of client profile or harness policy.

[↑ Back to Top](#table-of-contents)

---

## 5. Doctor & Supply-Chain Verification

Verify installed plugin stamps, reversible `.rules` markers, and repository security hygiene after wiring Zed or an autonomous harness:

```sh
# Verify Zed plugin stamp, .rules markers, and repo supply-chain cleanliness
python3 cns/epic.py doctor --strict
~/.cns/bin/cns verify-repo --strict --repo /path/to/your-repo
```

[↑ Back to Top](#table-of-contents)
