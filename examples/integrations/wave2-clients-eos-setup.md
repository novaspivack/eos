# Zed, Block Goose & Sourcegraph Amp — Native EOS Setup Guide

Native setup recipes for **Zed**, **Block Goose**, and **Sourcegraph Amp** using **EOS (Epic Operating System)**'s native `--client` MCP config generator, `scripts/install_plugin.py --target` installer, and reversible repository rule markers — plus pointers for **Factory** and **Jules** generic-MCP setups.

## Table of Contents

1. [Client Support Matrix](#1-client-support-matrix)
2. [Shared Prerequisites: Global Trusted CLI](#2-shared-prerequisites-global-trusted-cli)
3. [Zed Native Setup (`--target zed` / `--client zed`)](#3-zed-native-setup---target-zed----client-zed)
4. [Block Goose Native Setup (`--target goose` / `--client goose`)](#4-block-goose-native-setup---target-goose----client-goose)
5. [Sourcegraph Amp Native Setup (`--target amp` / `--client amp`)](#5-sourcegraph-amp-native-setup---target-amp----client-amp)
6. [Factory Droid & Google Jules](#6-factory-droid--google-jules)

---

## 1. Client Support Matrix

| Client | `--client` & `--target` Preset | User MCP Config Target | Repo Rule Target | Recommended Profile |
| :--- | :--- | :--- | :--- | :--- |
| **Zed** | Native (`zed`) | `~/.config/zed/settings.json` (`context_servers.eos`) | `.rules` | `cos` or `full` |
| **Block Goose** | Native (`goose`) | `~/.config/goose/config.yaml` (`extensions.eos`) | `.goosehints` | `cos` or `readonly` |
| **Sourcegraph Amp** | Native (`amp`) | `~/.config/amp/settings.json` (`amp.mcpServers.eos`) | `AGENTS.md` | `cos` or `full` |
| **Factory Droid** | Generic (`--client generic`) | User Factory MCP JSON (`mcpServers.eos`) | `AGENTS.md` | `full` or `cos` |
| **Google Jules** | CLI + `AGENTS.md` | Cloud task CLI (`epic.py`) | `AGENTS.md` | `full` (via CLI) |

[↑ Back to Top](#table-of-contents)

---

## 2. Shared Prerequisites: Global Trusted CLI

Install the out-of-repo **Global Trusted CLI** (`~/.eos/bin/eos`) once so external clients execute verified read-only code from `~/.eos/trusted/`:

```sh
# Install ~/.eos/trusted/ (0444) and ~/.eos/bin/eos from your official eos clone
python3 /path/to/eos/scripts/install_global.py
```

[↑ Back to Top](#table-of-contents)

---

## 3. Zed Native Setup (`--target zed` / `--client zed`)

Install non-clobbering Zed snippets and skill files, wire `.rules` markers cleanly, and generate a Zed-native `context_servers.eos` snippet:

```sh
# 1. Preview and install non-clobbering Zed plugin files into ~/.config/zed/
python3 scripts/install_plugin.py --target zed --dry-run
python3 scripts/install_plugin.py --target zed --repo /path/to/your-repo

# 2. Print a ready-to-merge context_servers.eos JSON block for ~/.config/zed/settings.json
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client zed --agent zed-cos
```

> **Security note:** Keep `context_servers` in user-level `~/.config/zed/settings.json` rather than committing `.zed/settings.json` into a shared repository; `eos verify-repo --strict` flags repo-bundled `.zed/settings.json` MCP commands and hostile `.rules` instructions.

[↑ Back to Top](#table-of-contents)

---

## 4. Block Goose Native Setup (`--target goose` / `--client goose`)

Install non-clobbering Goose YAML/JSON extension snippets and wire `.goosehints` markers without touching existing `~/.config/goose/config.yaml`:

```sh
# 1. Preview and install Goose snippets + eos-workflow skill into ~/.config/goose/
python3 scripts/install_plugin.py --target goose --dry-run
python3 scripts/install_plugin.py --target goose --repo /path/to/your-repo

# 2. Generate the Goose extensions.eos JSON/YAML config parameters
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client goose --agent goose-cos
```

Merge `eos-mcp.snippet.yaml` into `~/.config/goose/config.yaml` under `extensions:`:

```yaml
extensions:
  eos:
    name: "eos"
    type: "stdio"
    enabled: true
    cmd: "~/.eos/bin/eos"
    args:
      - "--repo"
      - "/path/to/your-repo"
      - "mcp"
      - "serve"
      - "--profile"
      - "cos"
      - "--agent"
      - "goose-cos"
```

[↑ Back to Top](#table-of-contents)

---

## 5. Sourcegraph Amp Native Setup (`--target amp` / `--client amp`)

Install non-clobbering Amp snippets into `~/.config/amp/`, wire reversible `AGENTS.md` markers, and generate an `amp.mcpServers.eos` snippet:

```sh
# 1. Preview and install Amp snippets + eos-workflow skill into ~/.config/amp/
python3 scripts/install_plugin.py --target amp --dry-run
python3 scripts/install_plugin.py --target amp --repo /path/to/your-repo

# 2. Print amp.mcpServers.eos JSON for ~/.config/amp/settings.json
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client amp --agent amp-cos
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile full --client amp --agent amp-worker
```

Keep `amp.mcpServers` in user-level `~/.config/amp/settings.json` rather than committing `.amp/settings.json` into shared repositories.

[↑ Back to Top](#table-of-contents)

---

## 6. Factory Droid & Google Jules

For **Factory Droid** and **Google Jules** generic-MCP + GitHub PR Proof workflows, see [Factory Droid & Google Jules Integration Guide](factory-and-jules.md).

Human-only escapes (`trust approve`, `allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`) remain blocked across all profiles (`deny_human_only`) in every Wave 2 client.

[↑ Back to Top](#table-of-contents)
