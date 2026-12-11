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
| **`readonly`** | 33 | Read-only portfolio, epic, card, board, recall, worktree, FinOps, autopilot, reflex, skills, mandates, decisions, personas, teams, workflows, and doctor inspection |
| **`owner_readonly`** | 33 | Owner read-only surface (same 33 read-only inspection tools without mutations) |
| **`inbox_only`** | 1 | Blind write-only intake drop profile (`eos_intake_add` only; zero read or execution access) |
| **`cos`** *(default)* | 67 | Chief of Staff triage, intake, carding, board steering, rewind, worktree GC, kill-switch, mandates, decisions, and verification |
| **`full`** | 69 | Full local operator surface (human-only constitutional security escapes remain excluded) |

## Python Entrypoint

```python
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("eos_hermes", Path("plugins/hermes-eos/__init__.py"))
eos_hermes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eos_hermes)
cfg = eos_hermes.get_mcp_server_config(profile="cos")
```

See [hermes-plugin-catalog-eos.yaml](../../examples/integrations/hermes-plugin-catalog-eos.yaml) for the catalog submission template.
