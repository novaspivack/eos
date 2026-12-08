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
| **`readonly`** | 14 | Read-only portfolio, epic, card, board, and doctor inspection |
| **`cos`** *(default)* | 27 | Chief of Staff triage, card creation/updates, board steering, and verification |
| **`full`** | 29 | Full local operator surface (human-only security escapes remain excluded) |

## Python Entrypoint

```python
from plugins.hermes_eos import get_mcp_server_config, register

cfg = get_mcp_server_config(profile="cos")
```

See [hermes-plugin-catalog-eos.yaml](../../examples/integrations/hermes-plugin-catalog-eos.yaml) for the catalog submission template.
