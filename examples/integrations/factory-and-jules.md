# Factory Droid & Google Jules — SwarmCNS™ Integration Guide

Connect **Factory Droid** and **Google Jules** to **SwarmCNS** using generic `stdio` MCP presets, lean `AGENTS.md` contracts, tamper-evident verification receipts, and GitHub PR Proof Gates — with zero third-party runtime dependencies.

## Table of Contents

1. [Overview & Recommended Modes](#1-overview--recommended-modes)
2. [Shared Prerequisites: Global Trusted CLI & `AGENTS.md`](#2-shared-prerequisites-global-trusted-cli--agentsmd)
3. [Factory Droid Generic-MCP + PR Proof Recipe](#3-factory-droid-generic-mcp--pr-proof-recipe)
4. [Google Jules Cloud Task + GitHub PR Proof Recipe](#4-google-jules-cloud-task--github-pr-proof-recipe)
5. [Security & Zero-Trust Boundaries](#5-security--zero-trust-boundaries)

---

## 1. Overview & Recommended Modes

Both Factory Droid and Google Jules integrate with SwarmCNS without requiring custom plugins:

| Agent Runtime | Primary Control Surface | Recommended Profile | PR Proof Verification |
| :--- | :--- | :--- | :--- |
| **Factory Droid** | `cns mcp config --client generic` + `AGENTS.md` | `full` (worker) or `cos` (triage) | `epic.py check-pr --strict --strict-scope` |
| **Google Jules** | `AGENTS.md` + `.agents/skills/cns-workflow/SKILL.md` + `epic.py` CLI | `full` via CLI inside task container | `epic.py check-pr --strict --require-cross-model` |

[↑ Back to Top](#table-of-contents)

---

## 2. Shared Prerequisites: Global Trusted CLI & `AGENTS.md`

Install the out-of-repo **Global Trusted CLI** (`~/.cns/bin/cns`) once so external agents execute read-only verified SwarmCNS code from `~/.cns/trusted/`:

```sh
# Install ~/.cns/trusted/ (0444) and ~/.cns/bin/cns from your official eos clone
python3 /path/to/swarmcns/scripts/install_global.py
```

Place this compact coordination block in your repository root `AGENTS.md` and delegate full workflow details to `.agents/skills/cns-workflow/SKILL.md`:

```markdown
<!-- cns:start -->
## SwarmCNS Coordination Contract (Required)

- **State & Pause Check:** Run `python3 cns/epic.py board status` and read `specs/CNS_HOME.md` before editing.
- **Atomic Claim Before Editing:** Claim one ready card with explicit `--owns-paths` before touching files (`python3 cns/epic.py claim S1-01 --agent worker-1 --epic specs/EPIC_001_APP --owns-paths app/main.py`).
- **Refusals Are Hard Stops:** If `claim` refuses (`CardClaimedError`, `QueuePrecedenceError`, `SandboxRequiredError`), stop or pick a disjoint card / `--worktree`. Never force-release another agent's card.
- **Verification Receipts:** Run tests through `python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` before releasing `--status done`.
- **Full Workflow Skill:** Follow `.agents/skills/cns-workflow/SKILL.md` and `cns/CNS_AGENT_RULES.md`.
<!-- cns:end -->
```

[↑ Back to Top](#table-of-contents)

---

## 3. Factory Droid Generic-MCP + PR Proof Recipe

Generate a standard `mcpServers.eos` `stdio` configuration for **Factory Droid** and register it in your user-level Factory MCP settings (outside tracked repository files):

```sh
# 1. Print a standard stdio MCP JSON block for Factory Droid
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile full --client generic --agent factory-droid-1

# 2. Optional: generate a read-only observer config for review/triage Droids
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile readonly --client generic --agent factory-reviewer
```

Before opening a pull request from a Factory Droid session, verify scope boundaries, SHA-256 receipts, and PR proof readiness locally:

```sh
# 1. Check board pause state and verify the repository supply chain
~/.cns/bin/cns verify-repo --strict --repo /path/to/your-repo
python3 cns/epic.py board status

# 2. Run tests through epic.py verify to capture a Receipt Schema v2 proof
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --agent factory-droid-1 -- pytest -q

# 3. Release card and validate GitHub PR Proof Gate against origin/main
python3 cns/epic.py release S1-01 --agent factory-droid-1 --status done --note "Factory Droid verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --epic specs/EPIC_001_APP --cards S1-01 --base origin/main --strict --strict-scope --format md
```

[↑ Back to Top](#table-of-contents)

---

## 4. Google Jules Cloud Task + GitHub PR Proof Recipe

**Google Jules** reads `AGENTS.md` at repository root and executes inside an isolated cloud task container. Wire Jules directly into the SwarmCNS claim, verify, release, and GitHub PR Proof workflow:

```sh
# 1. Inspect Metaswarm pause state and available ready cards
python3 cns/epic.py board status
python3 cns/epic.py ready --epic specs/EPIC_001_APP --json

# 2. Claim the assigned card atomically with explicit file ownership
python3 cns/epic.py claim S1-02 --agent jules-1 --epic specs/EPIC_001_APP --owns-paths app/service.py tests/test_service.py

# 3. Run real tests via epic.py verify (captures Receipt Schema v2 + SHA-256 digest)
python3 cns/epic.py verify S1-02 --epic specs/EPIC_001_APP --agent jules-1 -- pytest -q tests/test_service.py

# 4. Release the card and check GitHub PR Proof Gate readiness before opening the PR
python3 cns/epic.py release S1-02 --agent jules-1 --status done --note "Jules cloud verification passed" --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --epic specs/EPIC_001_APP --cards S1-02 --base origin/main --strict --strict-scope --require-cross-model --format json
```

In GitHub Actions, pair Jules PRs with SwarmCNS's PR Proof workflow (`cns/epic.py check-pr --auto-discover --strict --format check-run`) so every cloud-generated PR carries machine-verified `owns_paths`, `protected_paths`, and receipt-to-`HEAD` checks.

[↑ Back to Top](#table-of-contents)

---

## 5. Security & Zero-Trust Boundaries

- **Never commit repo-local MCP configs:** Keep Factory MCP configs in user-level settings rather than committing `.mcp.json`; `cns verify-repo --strict` blocks repo-bundled MCP servers as supply-chain traps.
- **No bare-metal sandbox bypass:** In `team.mode: multi_user`, `cns_trust.detect_sandbox_environment()` verifies kernel/root-owned container markers rather than environment variables.
- **Human-only escapes stay blocked:** `trust approve`, `allow-unsandboxed`, `--override-quota`, `team kick`, and `sandbox shell/run` return `deny_human_only` across every MCP profile.

[↑ Back to Top](#table-of-contents)
