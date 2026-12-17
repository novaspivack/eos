# SwarmCNS™ Native OpenCode Lifecycle Hooks Plugin (`cns.ts`)

Zero-dependency TypeScript lifecycle hooks plugin for [OpenCode](https://opencode.ai) using only Node/Bun built-ins (`node:fs`, `node:path`, `node:os`).

## What It Provides

1. **`tool.execute.before` Card-Guard:** Mechanically blocks raw file creation/overwrites (`write`, `write_file`, `create_file`, etc.), raw patch creation/move/deletion, and mutating shell writes (`>`, `>>`, `>|`, `&>`, `tee`, `sed -i`, `rm`, `dd of=`, etc.) targeting `_cns/EPIC.md`, `_cns/work/<ID>.md`, or legacy `_eos/` equivalents, while allowing targeted edits to existing compliant cards, all legitimate `cns` / `epic.py` CLI invocations, and normal repository edits.
2. **Live `.cns-board/` Directive & Follow-On Radar (`experimental.chat.system.transform`):** Injects unread SwarmCNS cross-session board directives and open follow-on counts directly into OpenCode sessions with bounded, symlink-safe reads (failing open silently in non-SwarmCNS repos).

## Installation

Install globally into `~/.config/opencode/plugins/cns.ts` (recommended):

```bash
python3 scripts/install_plugin.py --target opencode
```

Or install into a single repository's `.opencode/plugins/cns.ts`:

```bash
python3 scripts/install_plugin.py --target opencode --prefix /path/to/repo/.opencode
```

Upgrade an existing installation non-destructively:

```bash
python3 scripts/install_plugin.py --target opencode --upgrade
```

OpenCode automatically discovers plugins inside `~/.config/opencode/plugins/` and `<repo>/.opencode/plugins/` on startup.
