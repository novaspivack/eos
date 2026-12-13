# SwarmCNS™ + OpenCode Integration Guide

Connect **OpenCode** to **SwarmCNS** so OpenCode agents share atomic file-scope locks, tamper-evident verification receipts, and Chief of Staff MCP tools alongside **Antigravity**, **Claude Code**, **Codex**, and **Cursor** — without clobbering your existing `opencode.json`, `opencode.md`, or `AGENTS.md`.

## Table of Contents

1. [Prerequisites: Global Trusted CLI](#1-prerequisites-global-trusted-cli)
2. [Install the OpenCode SwarmCNS Bundle](#2-install-the-opencode-eos-bundle)
3. [Configure OpenCode MCP (`--client opencode`)](#3-configure-opencode-mcp---client-opencode)
4. [Non-Clobbering `opencode.md` and `AGENTS.md` Rules](#4-non-clobbering-opencodemd-and-agentsmd-rules)
5. [Daily OpenCode Execution Loop](#5-daily-opencode-execution-loop)
6. [Verify Hygiene and Doctor Checks](#6-verify-hygiene-and-doctor-checks)

---

## 1. Prerequisites: Global Trusted CLI

Install the out-of-repo **Global Trusted CLI** (`~/.cns/bin/cns`) once so OpenCode launches SwarmCNS's read-only verified runtime rather than executing code from an untrusted repository checkout.

```sh
# Install ~/.cns/trusted/ (0444) and ~/.cns/bin/cns from your official eos clone
python3 /path/to/swarmcns/scripts/install_global.py
```

[↑ Back to Top](#table-of-contents)

---

## 2. Install the OpenCode SwarmCNS Bundle

Use `scripts/install_plugin.py --target opencode` to install non-clobbering SwarmCNS snippets and the `cns-workflow` skill under `~/.config/opencode/` (override with `--prefix` if needed).

```sh
# 1. Preview planned OpenCode writes without modifying disk
python3 scripts/install_plugin.py --target opencode --dry-run

# 2. Install SwarmCNS snippets and skills into ~/.config/opencode/
python3 scripts/install_plugin.py --target opencode

# 3. Install and also wire reversible <!-- cns:start --> markers into a repo's opencode.md
python3 scripts/install_plugin.py --target opencode --repo /path/to/your-repo

# 4. Upgrade an existing OpenCode SwarmCNS install later (never touches unused IDE dirs)
python3 scripts/install_plugin.py --target opencode --upgrade
```

`install_plugin.py --target opencode` writes only dedicated SwarmCNS files and **never** overwrites your existing `opencode.json` or `opencode.md`:

| Generated File (under `~/.config/opencode/`) | Purpose |
| :--- | :--- |
| `cns-mcp.snippet.json` | Ready-to-merge OpenCode `"mcp": {"eos": ...}` JSON snippet using `"type": "local"`. |
| `skills/cns-workflow/SKILL.md` | On-demand SwarmCNS claim, verify, release, and Cross-Session Board workflow skill. |
| `cns-opencode.snippet.md` | Lean SwarmCNS coordination contract snippet for manual inclusion. |
| `.cns-plugin.json` | Version stamp checked by `epic.py doctor` (`DOC-10`) and `--target all --upgrade`. |

[↑ Back to Top](#table-of-contents)

---

## 3. Configure OpenCode MCP (`--client opencode`)

Generate an OpenCode-native MCP JSON block with `cns mcp config --client opencode` and merge the `mcp.eos` entry into your user-level `~/.config/opencode/opencode.json`.

> **Important:** Keep SwarmCNS MCP registration in your **user-level** `~/.config/opencode/opencode.json` rather than committing a repo-local `opencode.json` with `mcp` entries. `cns verify-repo --strict` flags repo-bundled MCP server configs as untrusted supply-chain traps.

Choose the least-privilege `--profile` that matches the OpenCode session's role:

```sh
# Read-only observer profile (status, board, decisions, proof packets; zero writes)
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile readonly --client opencode --agent opencode-readonly

# Chief of Staff profile (briefings, triage, cards, Owner Inbox, pause/resume; no code claims)
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode --agent opencode-cos

# Full worker profile (all CoS tools plus atomic claim, verify-check, release, and usage logging)
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile full --client opencode --agent opencode-worker
```

Example snippet emitted for OpenCode (`~/.config/opencode/opencode.json`):

```json
{
  "mcp": {
    "cns": {
      "type": "local",
      "command": [
        "~/.cns/bin/cns",
        "--repo",
        "/path/to/your-repo",
        "mcp",
        "serve",
        "--profile",
        "cos",
        "--agent",
        "opencode-cos"
      ],
      "enabled": true
    }
  }
}
```

| Profile | Allowed Capabilities | Blocked Escapes (`deny_human_only`) |
| :--- | :--- | :--- |
| `readonly` | Read epics, cards, board snapshots, decisions, proof packets, and active scope. | All writes, claims, and human-only escapes. |
| `cos` | Read tools plus create cards, post board messages, manage Owner Inbox, and pause/resume. | Execution claims (`claim` / `release`) and human-only escapes. |
| `full` | All `cos` tools plus atomic `claim`, `release`, `usage record`, and `board reserve`. | `trust approve`, `allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`. |

See the [Chief of Staff & MCP Integration Handbook](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) for the complete MCP tool matrix.

[↑ Back to Top](#table-of-contents)

---

## 4. Non-Clobbering `opencode.md` and `AGENTS.md` Rules

When you pass `--repo /path/to/your-repo` to `scripts/install_plugin.py --target opencode`, SwarmCNS wraps its pointer block inside reversible `<!-- cns:start -->` and `<!-- cns:end -->` markers inside `opencode.md` while preserving all surrounding user prose byte-for-byte.

If your repository shares one root `AGENTS.md` across OpenCode, Codex, and other tools, keep this compact block near the top:

```markdown
<!-- cns:start -->
## SwarmCNS Coordination Contract (Required)

- **State & Pause Check:** Run `python3 cns/epic.py board status` and read `specs/CNS_HOME.md` before editing.
- **Atomic Claim Before Editing:** Claim one ready card with explicit `--owns-paths` before touching files (`python3 cns/epic.py claim S1-01 --agent opencode-1 --epic specs/EPIC_001_APP --owns-paths app/main.py`).
- **Refusals Are Hard Stops:** If `claim` refuses (`CardClaimedError`, `QueuePrecedenceError`, `SandboxRequiredError`), stop or pick a disjoint card / `--worktree`. Never force-release another agent's card.
- **Verification Receipts:** Run tests through `python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` before releasing `--status done`.
- **Full Workflow Skill:** Follow `.agents/skills/cns-workflow/SKILL.md` and `cns/CNS_AGENT_RULES.md`.
<!-- cns:end -->
```

Re-running `install_plugin.py --target opencode --repo /path/to/your-repo` updates only the text between `<!-- cns:start -->` and `<!-- cns:end -->` and fails closed if markers were corrupted (`MarkerRuleError`).

[↑ Back to Top](#table-of-contents)

---

## 5. Daily OpenCode Execution Loop

Run this standard sequence inside an OpenCode coding session so file ownership, verification receipts, and Cross-Session Board messages stay synchronized with peer IDEs:

```sh
# 1. Check board pause state and ready cards matching this machine
python3 cns/epic.py board status
python3 cns/epic.py ready --epic specs/EPIC_001_APP --fit-local --json

# 2. Claim a card atomically with explicit file ownership
python3 cns/epic.py claim S1-01 --agent opencode-1 --epic specs/EPIC_001_APP --owns-paths app/service.py tests/test_service.py

# 3. Run real tests via epic.py verify to bind a SHA-256 verification receipt
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --agent opencode-1 -- pytest -q tests/test_service.py

# 4. Confirm zero stale evidence and release cleanly
python3 cns/epic.py stale --strict
python3 cns/epic.py release S1-01 --agent opencode-1 --status done --note "Verified tests and SHA-256 receipt" --epic specs/EPIC_001_APP
```

[↑ Back to Top](#table-of-contents)

---

## 6. Verify Hygiene and Doctor Checks

Run `doctor` and `check-rules` after wiring OpenCode to confirm valid marker pairing, clean `.gitignore` coverage, and up-to-date plugin stamps:

```sh
# Check repo rule markers, gitignore hygiene, and installed plugin staleness
python3 cns/epic.py doctor --strict
python3 cns/epic.py check-rules --strict
```

[↑ Back to Top](#table-of-contents)
