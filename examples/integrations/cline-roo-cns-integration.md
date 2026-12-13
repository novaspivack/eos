# SwarmCNS™ + Cline & Roo Code Integration Guide

Connect **Cline** and **Roo Code** to **SwarmCNS** using dedicated installer targets, reversible rule markers, and least-privilege MCP presets — preserving all existing user rules and MCP servers without clobbering.

## Table of Contents

1. [Cline vs. Roo Code Configuration Overview](#1-cline-vs-roo-code-configuration-overview)
2. [Install SwarmCNS Snippets and Skills (`--target cline` / `--target roo`)](#2-install-eos-snippets-and-skills---target-cline----target-roo)
3. [Reversible SwarmCNS Rule Markers](#3-reversible-eos-rule-markers)
4. [Configure MCP Settings (`--client cline` and `--client roo`)](#4-configure-mcp-settings---client-cline-and---client-roo)
5. [Doctor Verification (`DOC-10` and `DOC-14`)](#5-doctor-verification-doc-10-and-doc-14)

---

## 1. Cline vs. Roo Code Configuration Overview

Both Cline and Roo Code use standard `mcpServers.eos` `stdio` JSON blocks, while differing in their default home directories and repository rule locations:

| Client | Default Install Prefix | User MCP Settings File | Repo Rule Target | Rule Mode |
| :--- | :--- | :--- | :--- | :--- |
| **Cline** | `~/.cline` | `~/.cline/cline_mcp_settings.json` | `.clinerules` | Marker block inside existing `.clinerules` |
| **Roo Code** | `~/.roo` | `~/.roo/mcp_settings.json` | `.roo/rules/cns.md` | Dedicated SwarmCNS rule file with reversible markers |

Before generating configs, install the out-of-repo **Global Trusted CLI** (`~/.cns/bin/cns`) once:

```sh
# Install ~/.cns/trusted/ (0444) and ~/.cns/bin/cns from your official eos clone
python3 /path/to/swarmcns/scripts/install_global.py
```

[↑ Back to Top](#table-of-contents)

---

## 2. Install SwarmCNS Snippets and Skills (`--target cline` / `--target roo`)

Use `scripts/install_plugin.py` to write non-clobbering MCP snippets, the `cns-workflow` skill, rule snippets, and `.cns-plugin.json` version stamps into `~/.cline` or `~/.roo`.

### Cline Installation

```sh
# 1. Preview Cline files without touching disk
python3 scripts/install_plugin.py --target cline --dry-run

# 2. Install snippets and skill into ~/.cline/
python3 scripts/install_plugin.py --target cline

# 3. Also insert reversible <!-- cns:start --> markers into a repo's .clinerules
python3 scripts/install_plugin.py --target cline --repo /path/to/your-repo

# 4. Upgrade an existing Cline SwarmCNS install cleanly
python3 scripts/install_plugin.py --target cline --upgrade
```

### Roo Code Installation

```sh
# 1. Preview Roo Code files without touching disk
python3 scripts/install_plugin.py --target roo --dry-run

# 2. Install snippets, dedicated rules/cns.md, and skill into ~/.roo/
python3 scripts/install_plugin.py --target roo

# 3. Also write .roo/rules/cns.md into a target repository
python3 scripts/install_plugin.py --target roo --repo /path/to/your-repo

# 4. Upgrade all already-installed IDE plugins at once without touching unused IDEs
python3 scripts/install_plugin.py --target all --upgrade
```

`install_plugin.py` **never** overwrites your existing `cline_mcp_settings.json`, `mcp_settings.json`, or unrelated `.clinerules` / `.roo/rules/` content.

[↑ Back to Top](#table-of-contents)

---

## 3. Reversible SwarmCNS Rule Markers

Passing `--repo /path/to/your-repo` wires SwarmCNS guidance into `.clinerules` (for Cline) or `.roo/rules/cns.md` (for Roo Code) wrapped in `<!-- cns:start -->` and `<!-- cns:end -->` markers:

```markdown
<!-- cns:start -->
## SwarmCNS Coordination Contract (Required)

- **State & Pause Check:** Run `python3 cns/epic.py board status` and read `specs/CNS_HOME.md` before editing.
- **Atomic Claim Before Editing:** Claim one ready card with explicit `--owns-paths` before touching files.
- **Verification Receipts:** Run tests through `python3 cns/epic.py verify <CARD> --epic <EPIC_DIR> -- <cmd>` before `release --status done`.
- **Full Workflow Skill:** Follow `.agents/skills/cns-workflow/SKILL.md` and `cns/CNS_AGENT_RULES.md`.
<!-- cns:end -->
```

How SwarmCNS protects your existing rules:

- **Byte-for-byte preservation:** Any custom instructions before `<!-- cns:start -->` or after `<!-- cns:end -->` remain completely untouched during updates or removal.
- **Fail-closed marker validation:** If markers are unpaired, reversed, duplicated, or nested, `apply_marker_rule()` refuses to modify the file (`MarkerRuleError`) and `epic.py doctor` flags it under `DOC-14` (`malformed_eos_markers`).

[↑ Back to Top](#table-of-contents)

---

## 4. Configure MCP Settings (`--client cline` and `--client roo`)

Generate ready-to-paste `stdio` JSON blocks using `cns mcp config` and merge `mcpServers.eos` into your **user-level** Cline or Roo MCP settings file.

> **Security note:** Keep MCP server definitions in user-level settings (`~/.cline/cline_mcp_settings.json` or `~/.roo/mcp_settings.json`), never in repo-local `.cline/mcp.json` or `.roo/mcp.json`, which `cns verify-repo --strict` flags as untrusted repository execution traps.

### Cline MCP Commands (`--client cline`)

```sh
# Read-only observer config for Cline
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile readonly --client cline --agent cline-readonly

# Chief of Staff config for Cline (triage, cards, Owner Inbox, board)
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client cline --agent cline-cos

# Full worker config for Cline (adds atomic claim, release, and usage logging)
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile full --client cline --agent cline-worker
```

### Roo Code MCP Commands (`--client roo`)

```sh
# Read-only observer config for Roo Code
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile readonly --client roo --agent roo-readonly

# Chief of Staff config for Roo Code
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client roo --agent roo-cos

# Full worker config for Roo Code
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile full --client roo --agent roo-worker
```

Example JSON emitted by `--client cline` or `--client roo`:

```json
{
  "mcpServers": {
    "cns": {
      "command": "~/.cns/bin/cns",
      "args": [
        "--repo",
        "/path/to/your-repo",
        "mcp",
        "serve",
        "--profile",
        "full",
        "--agent",
        "cline-worker"
      ]
    }
  }
}
```

Root human-only escapes (`trust approve`, `allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`) remain blocked across **all** profiles (`deny_human_only`). See the [Chief of Staff & MCP Integration Handbook](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) for the complete tool reference.

[↑ Back to Top](#table-of-contents)

---

## 5. Doctor Verification (`DOC-10` and `DOC-14`)

Run `epic.py doctor` to verify both user-level plugin version stamps (`DOC-10`) and clean marker pairing in `.clinerules` and `.roo/rules/cns.md` (`DOC-14`):

```sh
# Run full repository + global plugin hygiene audit
python3 cns/epic.py doctor --strict

# Audit rule conflicts and naming hygiene
python3 cns/epic.py check-rules --strict
```

[↑ Back to Top](#table-of-contents)
