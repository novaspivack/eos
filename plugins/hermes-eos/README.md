# EOS Plugin for Nous Research Hermes Agent

Connect Nous Research Hermes Agent to **EOS (Epic Operating System)** via the out-of-repo Global Trusted CLI (`~/.eos/bin/eos mcp serve --profile cos`).

## Prerequisites

Install the Global Trusted EOS CLI once before enabling the plugin:

```sh
python3 /path/to/eos/scripts/install_global.py
~/.eos/bin/eos --version
```

## MCP Profiles

| Profile | Tools | Capabilities |
| :--- | :---: | :--- |
| **`readonly`** | 23 | Read-only portfolio, epic, card, board, recall, worktree, FinOps, autopilot, reflex, skills, and doctor inspection |
| **`inbox_only`** | 1 | Blind write-only intake drop profile (`eos_intake_add` only; zero read or execution access) |
| **`cos`** *(default)* | 41 | Chief of Staff triage, intake, carding, board steering, rewind, worktree GC, kill-switch, and verification |
| **`full`** | 43 | Full local operator surface (human-only security escapes remain excluded) |

## Python Entrypoint

```python
from plugins.hermes_eos import get_mcp_server_config, register

cfg = get_mcp_server_config(profile="cos")
```

See [hermes-plugin-catalog-eos.yaml](../../examples/integrations/hermes-plugin-catalog-eos.yaml) for the catalog submission template.
