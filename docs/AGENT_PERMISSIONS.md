# Agent Terminal Permissions & Command Allowlists for SwarmCNS™

Configure safe terminal command allowlists and strict deny rules so **SwarmCNS** runs smoothly across AI coding tools without permission-prompt fatigue. This guide is for solo developers, swarm coordinators, and team leads running SwarmCNS in **Antigravity**, **Claude Code**, **Codex CLI**, **Cursor / Grok Build**, and **Windsurf**.

## Table of Contents

1. [Why Configure Terminal Permissions?](#why-configure-terminal-permissions)
2. [Safe Allow Prefixes (Board-Only vs. Full SwarmCNS CLI)](#safe-allow-prefixes-board-only-vs-full-swarmcns-cli)
3. [Battle-Tested Defensive Allow & Defensive Deny Starter Pack](#battle-tested-defensive-allow--defensive-deny-starter-pack)
4. [Security Warning: Inline Script Heredocs](#security-warning-inline-script-heredocs)
5. [Tool-Specific Setup Guides](#tool-specific-setup-guides)
6. [Connecting Grok Bot to Your Live SwarmCNS Board](#connecting-grok-bot-to-your-live-swarmcns-board)
7. [Verifying Commands Against SwarmCNS](#verifying-commands-against-swarmcns)

---

## Why Configure Terminal Permissions?

AI coding tools prompt before executing unfamiliar shell commands. In a multi-agent **Metaswarm**, coordinators run `claim`, `release`, `board post`, `board read`, `checkpoint`, and `git status` at every wave boundary — turning unconfigured terminals into constant approval popups.

A clean **allow + deny** configuration solves this safely: routine SwarmCNS, Git, and test commands run smoothly, while destructive shell utilities, history-rewriting Git flags, and SwarmCNS human-only security escapes remain blocked or always prompt.

[↑ Back to Top](#table-of-contents)

---

## Safe Allow Prefixes (Board-Only vs. Full SwarmCNS CLI)

Choose between a **Full SwarmCNS CLI** allowlist for coordinators and a **Narrow Board-Only** subset for minimal daily coordination. Always keep read-only Git inspection enabled alongside either tier.

### Full SwarmCNS CLI vs. Narrow Board-Only Tiers

| Tier | Recommended Prefix Rules | Best For |
| :--- | :--- | :--- |
| **Full SwarmCNS CLI (local repo)** | `python cns/epic.py`, `python3 cns/epic.py`, `<env>/bin/python cns/epic.py` | Swarm coordinators and solo developers running `ready`, `claim`, `release`, `checkpoint`, `validate`, and `board`. |
| **Global Trusted CLI (external / multi-user repos)** | `~/.cns/bin/cns` | Inspecting third-party checkouts or joined multi-user Metaswarms without running repo-local Python ([Security Model](../SECURITY.md)). |
| **Narrow Board-Only Subset** | `python3 cns/epic.py board`, `python3 cns/epic.py status`, `python3 cns/epic.py claim`, `python3 cns/epic.py release` | Least-privilege setups where you only want auto-approval for claiming cards and cross-session board coordination (pair with `python` or `<env>/bin/python` variants as needed). |
| **Read-Only Git Inspection** | `git status`, `git diff`, `git log` | Safe dirty-tree checks before editing or releasing work. |

Use your project's actual environment path for `<env>/bin/python` — for example `.venv/bin/python cns/epic.py` or your named Conda environment's Python binary — rather than bare system Python when `PyYAML` lives in an environment.

[↑ Back to Top](#table-of-contents)

---

## Battle-Tested Defensive Allow & Defensive Deny Starter Pack

Never enable broad Git write prefixes (such as `git push` or `git branch`) without pairing them with an explicit **Defensive Deny / Always-Prompt** list. Every major tool evaluates deny/ask rules with higher priority than allow rules, letting safe everyday workflows run while blocking irreversible history rewrites and SwarmCNS security bypasses.

### 1. Defensive Allow Prefixes

| Category | Safe Allow Prefixes | Notes |
| :--- | :--- | :--- |
| **SwarmCNS CLI (Full)** | `python cns/epic.py`, `python3 cns/epic.py`, `~/.cns/bin/cns`, `<env>/bin/python cns/epic.py` | Covers all SwarmCNS coordination, validation, and checkpoint workflows. |
| **SwarmCNS CLI (Narrow Board-Only)** | `cns/epic.py board`, `cns/epic.py status`, `cns/epic.py claim`, `cns/epic.py release` | Optional tighter alternative when replacing the full SwarmCNS CLI prefix above (prefix with `python`, `python3`, or `<env>/bin/python`). |
| **Safe Git Workflow** | `git status`, `git diff`, `git log`, `git show`, `git branch`, `git ls-files`, `git rev-parse`, `git fetch`, `git pull`, `git add`, `git commit`, `git tag`, `git push` | **Only** pair `git branch` and `git push` with the strict destructive Git Denies below. |
| **Optional Dev & Test Runners** | `pytest`, `ruff`, `mypy`, `npm`, `npx`, `lake` | Enable only the runners used by your repository. |

### 2. Defensive Deny / Always-Prompt List

| Hazard Class | Deny / Always-Prompt Rules | Why It Must Never Auto-Run |
| :--- | :--- | :--- |
| **Shell & Remote-Exec Hazards** | `rm -r`, `rm -rf`, `curl \| sh`, `wget \| sh` | Prevents recursive filesystem deletion and unverified remote script execution. |
| **Destructive & History-Rewriting Git Ops** | `git reset --hard`, `git clean`, `git checkout --`, `git restore`, `git rebase`, `git branch -D`, `git filter-repo` | Prevents wiping uncommitted sibling edits or rewriting shared branch history. |
| **Dangerous Git Push & Remote Deletes** | `git push --force`, `git push -f`, `git push --force-with-lease`, `git push --delete`, `git push origin --delete`, `git push origin --force`, `git push origin -f`, `git push --mirror` | Blocks force-pushes and remote branch/tag deletion even when `git push` is allowed. |
| **SwarmCNS Zero-Trust Human-Only Escapes** | `trust allow-unsandboxed`, `--opt-out-sandbox`, `--ack-host-risk`, `--override-quota`, `--allow-protected-paths`, `--allow-high-risk`, `--allow-unverified-repo`, `team kick`, `--skip-skeptic` | Keeps sandbox boundaries, repo verification, quota ceilings, member revocation, and Skeptic QA strictly under human terminal control. |

Check how your specific tool handles substring vs. prefix matching: some tools match exact command prefixes (`git push --force`), while others also need flag-level deny patterns for flags like `--opt-out-sandbox` or `--skip-skeptic` that can appear anywhere on an `epic.py` command line.

[↑ Back to Top](#table-of-contents)

---

## Security Warning: Inline Script Heredocs

**Never allowlist arbitrary inline script heredocs or shell wrappers** such as:

```text
python3 - <<'PY'
python - <<'PY'
bash -c
sh -c
```

Allowlisting `python3 - <<'PY'` (or any inline interpreter/shell wrapper) **completely bypasses shell-level `rm` and `git` deny lists**. A single inline script can call `shutil.rmtree(...)`, run `git push --force` via `subprocess`, or pass `--opt-out-sandbox` while appearing to the terminal gate as an approved `python3` invocation.

Instead, keep automation inside reviewed repository scripts or built-in `cns/epic.py` subcommands, and leave arbitrary `python3 -` heredocs on **Ask / Prompt**.

[↑ Back to Top](#table-of-contents)

---

## Tool-Specific Setup Guides

Apply the starter pack above using each coding tool's native permission mechanism. Keep commands unchained (one command per call without `&&`, `;`, or `$(...)`) so prefix matchers evaluate every rule cleanly.

### Antigravity

Configure **Terminal Command Auto Execution** in Antigravity settings with an explicit Allow List and Deny List:

1. Add the **Defensive Allow** prefixes (`python3 cns/epic.py`, `python cns/epic.py`, `~/.cns/bin/cns`, your `<env>/bin/python cns/epic.py`, safe `git` prefixes, and desired test runners).
2. Add the **Defensive Deny** rules (`rm -r`, `rm -rf`, `curl | sh`, `wget | sh`, all destructive `git` flags, and all SwarmCNS zero-trust human-only escapes).
3. Keep Antigravity's terminal sandbox enabled by default and do **not** allowlist inline `python3 - <<'PY'` heredocs.
4. Keep commands prefix-matchable: invoke `git push origin main` or `python3 cns/epic.py checkpoint` as standalone commands rather than chaining them with `&&` or shell substitutions.

### Claude Code (`.claude/settings.json`)

Claude Code reads project-level and user-level permissions from `.claude/settings.json` (or `.claude/settings.local.json` for local environment paths). Place shared SwarmCNS rules in `.claude/settings.json` using `Bash(<prefix>:*)` patterns, with `deny` and `ask` enforcing strict guardrails over `allow`:

```json
{
  "permissions": {
    "allow": [
      "Bash(python cns/epic.py:*)",
      "Bash(python3 cns/epic.py:*)",
      "Bash(~/.cns/bin/cns:*)",
      "Bash(git status:*)",
      "Bash(git diff:*)",
      "Bash(git log:*)",
      "Bash(git show:*)",
      "Bash(git branch:*)",
      "Bash(git ls-files:*)",
      "Bash(git rev-parse:*)",
      "Bash(git fetch:*)",
      "Bash(git pull:*)",
      "Bash(git add:*)",
      "Bash(git commit:*)",
      "Bash(git tag:*)",
      "Bash(git push:*)",
      "Bash(pytest:*)",
      "Bash(ruff:*)",
      "Bash(mypy:*)"
    ],
    "ask": [
      "Bash(*--opt-out-sandbox*)",
      "Bash(*--ack-host-risk*)",
      "Bash(*--override-quota*)",
      "Bash(*--allow-protected-paths*)",
      "Bash(*--allow-high-risk*)",
      "Bash(*--allow-unverified-repo*)",
      "Bash(*--skip-skeptic*)",
      "Bash(python* trust allow-unsandboxed:*)",
      "Bash(~/.cns/bin/cns trust allow-unsandboxed:*)",
      "Bash(python* team kick:*)",
      "Bash(~/.cns/bin/cns team kick:*)"
    ],
    "deny": [
      "Bash(rm -r:*)",
      "Bash(rm -rf:*)",
      "Bash(curl *|*sh*)",
      "Bash(wget *|*sh*)",
      "Bash(git reset --hard:*)",
      "Bash(git clean:*)",
      "Bash(git checkout --:*)",
      "Bash(git restore:*)",
      "Bash(git rebase:*)",
      "Bash(git branch -D:*)",
      "Bash(git filter-repo:*)",
      "Bash(git push --force:*)",
      "Bash(git push -f:*)",
      "Bash(git push --force-with-lease:*)",
      "Bash(git push --delete:*)",
      "Bash(git push origin --delete:*)",
      "Bash(git push origin --force:*)",
      "Bash(git push origin -f:*)",
      "Bash(git push --mirror:*)"
    ]
  }
}
```

If you prefer the **narrow board-only subset** instead of full `cns/epic.py`, replace the first two `allow` entries with `"Bash(python3 cns/epic.py board:*)"`, `"Bash(python3 cns/epic.py status:*)"`, `"Bash(python3 cns/epic.py claim:*)"`, and `"Bash(python3 cns/epic.py release:*)"` (and add your `<env>/bin/python` entry inside `.claude/settings.local.json`).

### Codex CLI

Codex CLI pairs sandboxed execution (`--ask-for-approval` / `approval_policy`) with Starlark execution policy rules (`.rules` files) using `prefix_rule`:

- **Allow safe prefixes:** Add `prefix_rule` entries with `decision="allow"` for `["python3", "cns/epic.py"]`, `["python", "cns/epic.py"]`, `["~/.cns/bin/cns"]` (or your resolved home path locally), read-only/safe `git` subcommands, and your test runners.
- **Block or prompt destructive commands:** Add `prefix_rule` entries with `decision="forbidden"` or `decision="prompt"` for `["rm", "-r"]`, `["rm", "-rf"]`, `["git", "reset", "--hard"]`, `["git", "clean"]`, `["git", "checkout", "--"]`, `["git", "restore"]`, `["git", "rebase"]`, `["git", "branch", "-D"]`, `["git", "filter-repo"]`, `["git", "push", "--force"]`, `["git", "push", "-f"]`, `["git", "push", "--force-with-lease"]`, `["git", "push", "--delete"]`, `["git", "push", "--mirror"]`, and SwarmCNS human-only escape subcommands (`trust allow-unsandboxed`, `team kick`).
- **Keep sandbox and flag scrutiny active:** Never use unrestricted bypass flags (`--dangerously-bypass-approvals-and-sandbox`) on untrusted or multi-user repositories, and keep `python3 -` heredocs at `prompt`.

### Cursor / Grok Build

In **Cursor / Grok Build**, open **Settings → Agents / Chat → Auto-Run (Command Allowlist & Denylist)**:

1. Keep **Auto-Run** scoped to an explicit **Command Allowlist** rather than unrestricted auto-run.
2. Add the **Defensive Allow** prefixes (`python3 cns/epic.py`, `python cns/epic.py`, `~/.cns/bin/cns`, `<env>/bin/python cns/epic.py`, safe `git` subcommands, and your test runners).
3. Populate the **Command Denylist** with every rule in the **Defensive Deny / Always-Prompt** table above (shell hazards, destructive Git commands/flags, and SwarmCNS human-only escapes).
4. Leave inline `python3 - <<'PY'` heredocs out of the allowlist so agents must prompt before running inline scripts.

### Windsurf

In **Windsurf**, open **Settings → Cascade → Terminal Command Auto-Execution**:

1. Populate **Auto-Execution Allow List** with the **Defensive Allow** prefixes (`python3 cns/epic.py`, `python cns/epic.py`, `~/.cns/bin/cns`, `<env>/bin/python cns/epic.py`, safe `git` commands, and test runners).
2. Populate **Auto-Execution Deny List** with every **Defensive Deny** pattern (`rm -r`, `rm -rf`, `curl | sh`, `wget | sh`, destructive `git` operations, force/delete pushes, and SwarmCNS human-only escape flags/subcommands).
3. Keep Cascade's terminal confirmation enabled for commands outside the allowlist, including inline script heredocs.

[↑ Back to Top](#table-of-contents)

---

## Connecting Grok Bot to Your Live SwarmCNS Board

Unlike local IDE agents, **Grok Bot** runs inside its own cloud computer by default, so it cannot inspect your workstation's local files, `_cns/` cards, or `.cns-board/` state out of the box. Choose **Option A** for live read-only access to a local SwarmCNS repository, or **Option B** when working strictly from public GitHub URLs.

### Option A — Recommended (Read-Only Local Access)

Pair the Grok Bot desktop app with a scoped read-only **Auto-review Allow** rule on your workstation:

1. **Enable local execution:** Install the Grok Bot desktop app on the machine holding your SwarmCNS repository, and verify local execution is enabled under **Settings → Computer**.
2. **Add a read-only Auto-review Allow rule:** Ask Grok Bot to create an Auto-review Allow rule (reviewable under **Settings → General → Auto-review rules**) allowing read-only SwarmCNS commands on `<path-to-repo>` (`board read`, `board presence`, `board status`, `ready`, and reading repository files) while still requiring explicit approval for any write, card claim, or status mutation.
3. **Query live local state via Board CLI or stdio MCP:** Once approved, Grok Bot can read your live repository state through either verified local method below.

#### (a) Board CLI (Read-Only Inspection)

Run SwarmCNS's read-only board and queue commands via the Global Trusted CLI against `<path-to-repo>`:

```sh
# Inspect live Cross-Session Board messages, active sessions, and pause state
~/.cns/bin/cns --repo <path-to-repo> board read
~/.cns/bin/cns --repo <path-to-repo> board presence
~/.cns/bin/cns --repo <path-to-repo> board status

# Inspect ready cards without mutating locks
~/.cns/bin/cns --repo <path-to-repo> ready --epic <EPIC_DIR>
```

#### (b) Built-In SwarmCNS MCP Server Over `stdio` (`--profile readonly` vs. Default `core`)

Start SwarmCNS's zero-dependency `stdio` MCP server locally on your machine with `--profile readonly` (`33` read-only tools, zero writes) while keeping mutations and card claims approval-gated — or use the compact **`core`** profile (`20` tools, the default for `cns-mcp` / `cns mcp serve` when `--profile` is omitted) alongside `owner_readonly` (`33`), `inbox_only` (`2`), `cos` (`68`), and `full` (`70`):

```sh
# Start the local read-only MCP stdio server on your workstation (33 read-only tools)
~/.cns/bin/cns --repo <path-to-repo> mcp serve --profile readonly

# Or start the compact default core MCP profile (20 tools: 10 read, 2 intake, 6 CoS write, 2 claim/release)
~/.cns/bin/cns --repo <path-to-repo> mcp serve --profile core
```

The `--profile readonly` server exposes all 33 read-only SwarmCNS tools (zero writes), whereas `--profile core` narrows the tool surface to `20` core tools (`10` read, `2` intake [`cns_intake_add`, `cns_intake_resolve`], `6` CoS write, and `2` execution claim/release tools; `HUMAN_ONLY_ESCAPE_TOOLS` stay blocked across every profile):

| Tool Category | Exposed Read-Only Tools (`readonly` Profile) |
| :--- | :--- |
| **Epics, Cards & Search** | `cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related` |
| **Board, Orchestrator & Autopilot** | `cns_board_snapshot`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_autopilot_status`, `cns_reflex_status`, `cns_skills_status` |
| **Worktrees, Proofs & FinOps** | `cns_list_worktrees`, `cns_worktree_status`, `cns_get_card_dirty_diff`, `cns_check_pr_proof`, `cns_finops_leaderboard` |
| **Security, Trust & Quotas** | `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_notify_status` |
| **Validation, Rules & Ops** | `cns_validate`, `cns_check_rules`, `cns_ops_due` |

*(See the [Chief of Staff MCP Handbook](handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md#6-choosing-a-profile-readonly-vs-owner_readonly-vs-inbox_only-vs-cos-vs-full) for parameter details and security guarantees.)*

### Option B — Public GitHub Sources Only (No Local Access)

When local execution is unavailable or you are inspecting a public repository without a local checkout, instruct Grok Bot to read the repository's live GitHub raw files and release metadata:

- **Live GitHub raw files:** `specs/CNS_HOME.md`, `CHANGELOG.md`, and `cns/CNS_ASSISTANT_KNOWLEDGE.md` (or `framework/CNS_ASSISTANT_KNOWLEDGE.md` inside SwarmCNS itself).
- **Latest release metadata:** The repository's GitHub Releases latest API endpoint (`https://api.github.com/repos/<owner>/<repo>/releases/latest`).

### Note on Custom Connectors (Common Pitfalls)

> **Important:** Do **not** configure Grok Bot's **Custom Connectors** to launch a local SwarmCNS MCP server:
>
> 1. **`Command` connectors run in the cloud, not on your machine:** Grok Bot's `Command` custom connector executes inside Grok Bot's cloud computer. Pointing it at a local `~/.cns/bin/cns mcp serve` path fails with `spawn ... ENOENT` (file not found).
> 2. **`Remote HTTPS` does not apply:** `cns mcp serve` speaks local `stdio` JSON-RPC 2.0 only and does not expose an HTTPS endpoint. Use **Option A** above instead.

[↑ Back to Top](#table-of-contents)

---

## Verifying Commands Against SwarmCNS

After configuring your permissions, run a quick read-only check inside your repository to confirm that allowed SwarmCNS commands execute cleanly without prompts:

```sh
# 1. Check board status and active Metaswarm sessions
python3 cns/epic.py board status
python3 cns/epic.py board presence

# 2. Verify ready queue and rule hygiene
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py check-rules --strict

# 3. For external or multi-user repos, verify via the Global Trusted CLI
~/.cns/bin/cns verify-repo --strict --repo .
```

### Further Reading

- [SwarmCNS Installation & Upgrade Guide](INSTALLATION.md)
- [Security Model](../SECURITY.md)
- [Local Metaswarm Handbook](handbooks/LOCAL_METASWARM_HANDBOOK.md)
- [Multi-User Metaswarm Admin Handbook](handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
