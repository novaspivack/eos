# SwarmCNS™ Plugin for Nous Research Hermes Agent

Connect Nous Research Hermes Agent to **SwarmCNS** via the out-of-repo Global Trusted CLI (`~/.cns/bin/cns mcp serve --profile cos`).

## Prerequisites

Install the Global Trusted SwarmCNS CLI once before enabling the plugin:

```sh
python3 /path/to/cns/scripts/install_global.py
~/.cns/bin/cns --version
```

## MCP Profiles

| Profile | Tools | Capabilities |
| :--- | :---: | :--- |
| **`core`** *(cns-mcp default)* | 20 | Compact default coding & swarm surface (`8` read, `2` intake, `8` CoS write, `2` claim/release) |
| **`readonly`** | 40 | Read-only portfolio, epic, card, board, chain status, follow-on ledger, strategy digest, ambient, OpenAPI spec, recall, worktree, FinOps, autopilot, housekeep plan, reflex, skills, mandates, decisions, personas, teams, workflows, and doctor inspection |
| **`owner_readonly`** | 40 | Owner read-only surface (same 40 read-only inspection tools without mutations) |
| **`inbox_only`** | 2 | Blind intake drop & creator-scoped reply closure (`cns_intake_add`, `cns_intake_resolve`; zero read or execution access) |
| **`cos`** *(default)* | 81 | Chief of Staff triage, intake, carding, board steering, follow-on ledger triage, ambient conflict arbitration, governed OpenAPI calls, rewind, worktree GC, opt-in self-housekeeping, kill-switch, mandates, decisions, and verification |
| **`full`** | 83 | Full local operator surface (human-only constitutional security escapes remain excluded) |

## Python Entrypoint

```python
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("cns_hermes", Path("plugins/hermes-swarmcns/__init__.py"))
cns_hermes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cns_hermes)
cfg = cns_hermes.get_mcp_server_config(profile="cos")
```

See [hermes-plugin-catalog-swarmcns.yaml](../../examples/integrations/hermes-plugin-catalog-swarmcns.yaml) for the catalog submission template.
