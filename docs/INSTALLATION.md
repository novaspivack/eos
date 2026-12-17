# SwarmCNS™ Installation & Upgrade Guide

This guide covers installing **SwarmCNS™ (`CNS`)** into a new or existing Git repository, connecting official IDE plugins and MCP clients, wiring your AI agent rules, enabling optional domain modules, and performing safe upgrades on macOS or Linux.

## Table of Contents

1. [Requirements](#requirements)
2. [10-Second PyPI / `uvx` Onboarding or 1-Prompt Setup](#10-second-pypi--uvx-onboarding-or-1-prompt-setup)
3. [Run Directly From the SwarmCNS Checkout](#run-directly-from-the-swarmcns-checkout)
4. [Install SwarmCNS Into Your Project (`install.py`)](#install-swarmcns-into-your-project-installpy)
5. [Wire Agent Instructions, Rules & Terminal Allowlists (Required)](#wire-agent-instructions-rules--terminal-allowlists-required)
6. [Official IDE Plugins vs. Repo Install (Zero Conflict)](#official-ide-plugins-vs-repo-install-zero-conflict)
7. [Supported MCP Clients & 1-Command Client Setup](#supported-mcp-clients--1-command-client-setup)
8. [Configure Repo Identity & Create Your First Epic](#configure-repo-identity--create-your-first-epic)
9. [Install the Global Trusted CLI (External Repos & Multi-User Teams)](#install-the-global-trusted-cli-external-repos--multi-user-teams)
10. [Safe Upgrades & Uninstall Policy](#safe-upgrades--uninstall-policy)
11. [Optional Modules, Blueprints & Composable Stacks](#optional-modules-blueprints--composable-stacks)
12. [Optional Automated GitHub Actions CI](#optional-automated-github-actions-ci)
13. [Optional Worktree Examples](#optional-worktree-examples)
14. [Optional Background Services & Chain Sidecar](#optional-background-services--chain-sidecar)

---

## Requirements

Before installing SwarmCNS, verify that your workstation meets these three prerequisites:

- **Git (required):** SwarmCNS is built specifically for Git repositories and should **not** be used without Git. Git enforces append-only decision history (`epic.py validate --strict` checks `_cns/DECISIONS.md` against `HEAD`), preserves rollback history, isolates private files via `.gitignore`, and powers cross-device board sync. Run `git init` before adopting SwarmCNS in a new folder.
- **Python 3.10+ and `PyYAML`:** `PyYAML` (`requirements.txt`) is the only runtime dependency (`pytest` in `requirements-dev.txt` is only for running SwarmCNS's own test suite). Use a virtual environment or named Conda environment, and never run Python with `-O` (schema checks rely on `assert` statements).
- **Local macOS or Linux POSIX filesystem:** Locking and lifecycle storage rely on POSIX `flock`, hard links, and `fsync`. Windows and shared network filesystems have not been certified.

A plain repository install creates no background daemon, global service, credentials, or external database.

[↑ Back to Top](#table-of-contents)

---

## 10-Second PyPI / `uvx` Onboarding or 1-Prompt Setup

Bootstrap any Git repo in 10 seconds with `uvx swarmcns init` (`cns init` — safe read-only repo X-Ray, reversible `<!-- cns:start -->` markers across 13 detected clients including `gemini-cli`, and `--uninstall`), or install `cns` and `cns-mcp` globally from PyPI (`pip install swarmcns`):

```sh
# 1. Preview what SwarmCNS would do to your repo (read-only X-Ray, changes nothing)
uvx swarmcns init --dry-run

# 2. Install the standalone CLI & MCP server from PyPI
pip install swarmcns

# 3. Initialize the repository interactively (defaults to --profile light; pass --profile full for cross-model QA + isolated worktrees)
cns init --repo .

# 4. Upgrade from Light to Full anytime (dry-run preview first; --apply saves a 0o600 backup and never deletes cards/history)
cns upgrade-profile full --dry-run
cns upgrade-profile full --apply

# Reversible: dial back to Light anytime, or dismiss/reset quiet CLI hints
cns upgrade-profile light --apply
cns hints list
cns hints dismiss cross_model_qa
```

**Light vs. Full Adoption Profiles:** `cns init` starts in **`light`** mode by default (zero-tax solo/core workflow — cards, claims, receipts, Dashboard, and `<200ms` Tier-1 preflight). When your team or swarm grows, switching to **`full`** is a single reversible command (`cns upgrade-profile full --apply`) that writes a `0o600` backup under `.cns-local/` and enables **Cross-Model Verification (`Writer != Auditor`)** plus **isolated git worktrees** without deleting or altering any existing `_cns/` cards, decisions, or receipts.

**Hard File-Scope Locks (`strict_path_locks`):** Overlapping `owns_paths` on the **same working tree always hard-refuse by default**. Across **separate `git worktree`s**, overlaps emit an advisory warning directly to the claiming agent (CLI `stderr`, `cns claim --json`, and MCP `cns_claim` JSON) so parallel branches can merge via Git — or set `strict_path_locks: true` in `cns/cns_repo_config.yaml` (or pass `--strict-paths`) to **hard-refuse overlapping claims across separate worktrees too**.

For automated 1-prompt onboarding or a 100% reversible trial on an isolated sibling copy, paste the **[Get Started Prompt](../instructions/GET_STARTED_PROMPT.md)** or **[Dry Run Prompt](../instructions/DRY_RUN_PROMPT.md)** into any coding agent inside your Git repository (see **[QUICKSTART.md](../QUICKSTART.md#1-option-a-automated-setup-with-your-coding-agent-recommended)**).

[↑ Back to Top](#table-of-contents)

---

## Run Directly From the SwarmCNS Checkout

If you want to kick the tires before copying SwarmCNS into your own repository, clone the official repository, run the test suite, and explore the synthetic 16-epic **Demo Project** directly inside your checkout (keep experimental state in your own repository rather than mutating [examples/EPIC_001_DEM](../examples/EPIC_001_DEM)):

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q

# Inspect the Demo Project or launch its interactive Dashboard (loopback 127.0.0.1 only)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

See [README.md](../README.md) and [QUICKSTART.md](../QUICKSTART.md) for the two-minute walkthrough.

[↑ Back to Top](#table-of-contents)

---

## Install SwarmCNS Into Your Project (`install.py`)

The installer copies SwarmCNS's lightweight self-contained runtime (`cns/`), the agent operating rulebook (`cns/CNS_AGENT_RULES.md`), and a starter rule template (`AGENTS.cns.example.md`) into your target repository. Passing `--with-starter` also scaffolds a 4-card onboarding epic (`specs/EPIC_000_CNS`: `S1-01` through `S2-02`) and `specs/CNS_HOME.md` so your Kanban board and DAG work immediately.

```sh
# Plain install — full SwarmCNS runtime, no sample cards (recommended for existing repos)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Starter install — adds a 4-card onboarding example epic (specs/EPIC_000_CNS + specs/CNS_HOME.md)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Optional domain modules (repeatable: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases
```

The installer checks destination paths up front and refuses to overwrite any existing file or symlink. It never replaces your project's `AGENTS.md` or existing SwarmCNS state, and never copies SwarmCNS's own top-level `specs/` or `examples/`. If an install is interrupted mid-way, inspect and clean up the partial state before retrying rather than running over it blindly.

Add SwarmCNS's generated and local-only paths to your project's `.gitignore` (or run `python3 cns/epic.py doctor --fix-gitignore`):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

[↑ Back to Top](#table-of-contents)

---

## Wire Agent Instructions, Rules & Terminal Allowlists (Required)

You don't manage SwarmCNS by typing low-level card commands by hand — your coding agents run `claim`, `release`, `comment`, and `validate` automatically once `cns/CNS_AGENT_RULES.md` is wired into your tool. SwarmCNS uses a clear **4-Layer Precedence Stack** (`Local Host Safety` → `SwarmCNS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`) and never overwrites existing rules ([Rules & Conflict Linter Handbook](handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)).

SwarmCNS ships four clean, repo-independent instruction files under [`instructions/`](../instructions/):

| File | Role | How to Use It |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](../instructions/CNS_AGENT_RULES.md)** | **Required** core SwarmCNS contract | Wire into every SwarmCNS repo; defines rehydration, cards, checkpoints, atomic locks, and Owner Inbox discipline. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **Optional** engineering playbook | Installed passively at zero context cost (`--skip-discipline` on `--upgrade` to omit); covers spec-first design, Crucibles, formal verification, and lean rule layering. |
| **[`instructions/AGENTS.example.md`](../instructions/AGENTS.example.md)** | Starter repo rule template | Merge into your `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc`. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Existing-repo onboarding prompt | Paste into your coding agent to adopt SwarmCNS cleanly without moving existing docs ([Adopting an Existing Repo Handbook](handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)). |

After installing into your project, complete these steps:

1. **Localize your repo variables:** Open `cns/CNS_AGENT_RULES.md` and complete **Section 1 (Localization Checklist)** with your repository values (`<PYTHON_BIN>`, `<CNS_DIR>` default `cns`, `<SPECS_ROOT>` default `specs`, `<APPROVAL_AUTHORITY>`, `<PRIVATE_DIR>`, `<PUSH_POLICY>`, `<SITE_OUT_DIR>` default `.cns-site`).
2. **Wire your coding tool's instruction file:** Merge the localized summary from `AGENTS.cns.example.md` (plus a pointer to `cns/CNS_AGENT_RULES.md`) into `<project>/AGENTS.md` (Antigravity / OpenAI Codex), `<project>/CLAUDE.md` (Claude Code), or `<project>/.cursor/rules/cns.mdc` (`alwaysApply: true`, Cursor / Grok Build). Keep `cns/CNS_AGENT_RULES.md` inside `cns/` so `--upgrade` refreshes standard rules safely.
3. **Audit for rule conflicts:**

```sh
# Audit repository rules & epic/spec naming (add --strict for CI, --include-global for personal IDE rules)
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

4. **Configure Terminal Allowlists (Recommended):** Set up safe **Allow + Deny** terminal presets across **Antigravity**, **Claude Code**, **Codex CLI**, **Cursor / Grok Build**, and **Windsurf** — plus optional read-only Grok Bot access — via [Agent Terminal Permissions & Command Allowlists](AGENT_PERMISSIONS.md).
5. **Open the live Dashboard & start agents:** Launch the local writable Dashboard (or Multi-Repo Portfolio mode) to inspect the Subway Map, drag-prioritize Kanban, and use the `$0` offline **Dashboard Chat** (with rolling phased history and optional `cns models` `12`-preset routing in `0o600` `.cns-local/models.json`):

```sh
# Single repository Dashboard (loopback 127.0.0.1 only)
python3 cns/epic.py site serve --writable --port 8765

# Multi-Repo Portfolio Dashboard (requires scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

[↑ Back to Top](#table-of-contents)

---

## Official IDE Plugins vs. Repo Install (Zero Conflict)

SwarmCNS has three separate, non-overlapping layers — so installing the IDE plugin and updating directly from the repository **never conflict**:

| Layer | Location | What It Gives You | How to Upgrade |
| :--- | :--- | :--- | :--- |
| **1. Per-Repo Runtime** | `<repo>/cns/` | Repo-local CLI, rules (`cns/CNS_AGENT_RULES.md`), templates, blueprints, and local Dashboard | `scripts/install.py --destination <repo> --upgrade` |
| **2. Global Trusted CLI** | `~/.cns/trusted/` & `~/.cns/bin/cns` | Multi-Repo Portfolio Dashboard, zero-trust verification of external repos, and the live MCP server binary | `scripts/install_global.py --upgrade` |
| **3. Official IDE Plugin** *(optional, recommended)* | `~/.gemini/config/plugins/cns/` (or `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/` incl. native `plugins/cns.ts` TS hooks, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.amp/`) | Registers SwarmCNS's `84`-tool (`cos`) **Chief of Staff MCP** server across every workspace automatically, installs native card-guard & live board hooks (Antigravity, Claude Code, and zero-dep OpenCode `plugins/cns.ts`), installs the **17 native `/cns*` slash commands** + **`18` skills** (zero always-on context bloat), and adds an 8-line pointer rule | `scripts/install_plugin.py --target all --upgrade` *(or add `--upgrade-plugins` to `install_global.py`)* |

- **Why install the plugin if you already install SwarmCNS per repo?** Repo installs give agents the local `cns/` files inside that project; the plugin automatically wires `~/.cns/bin/cns mcp serve --profile cos` into **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp, or Hermes** across *all* your repositories, pushes unread Antigravity board directives automatically before each turn, and loads deep SwarmCNS checklists on demand instead of consuming your always-on global rule budget.
- **6-ecosystem marketplace & registry support:** Alongside the local installer (`scripts/install_plugin.py`), SwarmCNS ships native manifests for **Antigravity**, **Claude Code** (`/plugin marketplace add swarmcns/swarmcns`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add swarmcns/swarmcns`), **Nous Research Hermes** ([plugins/hermes-swarmcns/README.md](../plugins/hermes-swarmcns/README.md)), and the **Official MCP Registry** ([server.json](../server.json)).
- **Safe plugin + CLI skew:** Nothing breaks if you update the repo/global CLI before refreshing the plugin — the plugin runs `~/.cns/bin/cns` live and defers to each repository's `cns/CNS_AGENT_RULES.md`. **`DOC-10`** in `epic.py doctor` automatically alerts you when an IDE plugin refresh is available ([IDE Plugins & GitHub Bridge Handbook](handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Install the Global Trusted CLI (~/.cns/bin/cns) once
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Install the IDE plugin for your tool (antigravity | claude | cursor | codex | opencode | cline | roo | zed | goose | amp)
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# OpenCode: installs native zero-dep TypeScript lifecycle hooks to ~/.config/opencode/plugins/cns.ts
# (pass --prefix /path/to/repo/.opencode for repo-local .opencode/plugins/cns.ts; audited by cns verify-repo & DOC-10)
python3 /path/to/swarmcns/scripts/install_plugin.py --target opencode

# 3. Later, refresh every already-installed IDE plugin in one command (never touches unused IDEs)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade

# 4. Optional always-on loopback Dashboard background service (macOS launchd / Linux systemd --user; off by default)
cns site service install --port 8765
cns site service status
```

[↑ Back to Top](#table-of-contents)

---

## Supported MCP Clients & 1-Command Client Setup

SwarmCNS ships a **zero-dependency Model Context Protocol (MCP) server** (`cns mcp serve` / `cns-mcp`) across `6` least-privilege profiles (`core` 20 tools by default, `readonly` 43, `owner_readonly` 43, `inbox_only` 2, `cos` 84, `full` 86) and `16` `--client` presets ([Chief of Staff MCP Handbook](handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [CLI Reference](CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers)):

| Category | Compatible Clients & Hubs | Config Preset / Target |
| :--- | :--- | :--- |
| **Always-On Chief of Staff Hubs** | **OpenClaw** *(drive SwarmCNS 24/7 via Telegram, WhatsApp, Slack, Discord, or web UI)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Desktop Executive Assistants** | **Claude Desktop / Claude Cowork**, **Antigravity** *(ops chat + `/schedule`)* | `--client claude` or `--client antigravity` (`mcpServers`) |
| **Agentic Coding IDEs & CLIs** | **Claude Code**, **Cognition Devin**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|cursor\|codex\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`~/.gemini/settings.json` for Gemini CLI; `servers` for VS Code; `[mcp_servers.cns]` in `~/.codex/config.toml` for Codex) |
| **Custom Agent Frameworks** | **LangGraph**, **CrewAI**, **Google ADK**, **OpenAI Agents SDK**, **PydanticAI** ([Agent Framework Interop Pack](../examples/integrations/agent-frameworks/README.md)) | `--client generic` (standard local `stdio` JSON-RPC 2.0, MCP `2025-06-18`) |

```sh
# Print ready-to-paste MCP config for any supported client
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# Blind write-only intake profile (2 tools: cns_intake_add + creator-scoped cns_intake_resolve)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
```

[↑ Back to Top](#table-of-contents)

---

## Configure Repo Identity & Create Your First Epic

Before creating real project records, set `repo_id` and `approval_authority` in `cns/cns_repo_config.yaml`. You can override the config location with `PORTABLE_EOS_CONFIG` and customize `cns/ENV_PREFIX` if multiple independent SwarmCNS installations share one environment.

If you did not use `--with-starter`, initialize your first epic, create your first card, and add a short `specs/CNS_HOME.md` linking to the active epic, owner, and next authorized action (never copy the reference example's state into a real project):

```sh
# Initialize a new epic and create its first card
python3 cns/epic.py init --epic specs/EPIC_001_DEM --id EPIC_001_DEM --title "Example project"
python3 cns/epic.py new S1-01 --epic specs/EPIC_001_DEM --title "Define acceptance" --stage S1
```

[↑ Back to Top](#table-of-contents)

---

## Install the Global Trusted CLI (External Repos & Multi-User Teams)

If you inspect third-party repositories or join a multi-user Metaswarm, install SwarmCNS's read-only (`0444`) Global Trusted CLI once from `swarmcns/swarmcns` so `~/.cns/bin/cns` never executes untrusted code inside an unverified checkout ([Security Model](../SECURITY.md)):

```sh
# Install ~/.cns/bin/cns and optional global safety rule
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# Verify any external repository before opening it in an AI IDE
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo
```

[↑ Back to Top](#table-of-contents)

---

## Safe Upgrades & Uninstall Policy

Run upgrades during a quiet window when no agents are actively mutating `_cns/`. Passing `--upgrade` checks `cns/CNS_MANIFEST.json` against local edits and active `in_progress` claims before updating files (pass `--force` only if an abandoned card is still `in_progress`), runs the fast `--no-epics` **Post-Upgrade Doctor**, and refreshes repo-scoped 7-day FinOps telemetry (`--no-ingest` to skip; run `python3 cns/epic.py doctor` anytime for full validation):

```sh
# 1. Pull the latest SwarmCNS release (or run `pip install -U swarmcns` for PyPI installs)
git -C /path/to/swarmcns pull

# 2. Upgrade framework code, templates, assets, and rules (includes quick doctor + FinOps refresh)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/project --upgrade

# 3. Refresh Global Trusted CLI (~/.cns/bin/cns) and any installed IDE plugins
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Restart your local Dashboard to load the upgraded UI (with 1-click "Import IDE Costs" in FinOps)
cd /path/to/project && python3 cns/epic.py site serve --writable

# Optional: also refresh AGENTS.cns.example.md (or add --no-ingest to skip FinOps refresh)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/project --upgrade --refresh-guide
```

| Updated by `--upgrade` | Strictly Preserved by `--upgrade` |
| :--- | :--- |
| `cns/*.py` core runtime & installed modules | `cns/cns_repo_config.yaml` and `cns/cns_local_streams.yaml` |
| `cns/templates/` and `cns/site_assets/` | `cns/ENV_PREFIX` and custom files in `cns/footers/` |
| `cns/CNS_AGENT_RULES.md` and `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` *(unless `--skip-discipline`)* | Existing `AGENTS.md`, `CLAUDE.md`, `AGENTS.cns.example.md` *(unless `--refresh-guide`)*, and all `_cns/` data |

**No automatic uninstall:** The installer deliberately omits an uninstall flag so removing SwarmCNS tooling can never accidentally delete `_cns/` records, decisions, or evidence (note: `cns init --uninstall` cleanly strips only the reversible `<!-- cns:start -->` client blocks).

### Legacy Layout Migration, Rollback & `EOS_*` Key Compatibility

Repositories initialized prior to `v2.0.0` (`eos/`, `_eos/`, `.eos-*`, `specs/EOS_HOME.md`) continue working immediately via automatic dual-read, or can be upgraded cleanly with `cns migrate`:

- **Dry-run by default:** Running `cns migrate` (or `cns migrate --dry-run`) previews every planned move without touching files, and `--apply` never overwrites an existing canonical target (collisions are preserved and reported).
- **Legacy `EOS_*` keys preserved:** `cns migrate` preserves legacy `EOS_*` environment variables, config keys, and card/frontmatter keys in place via SwarmCNS dual-read without rewriting them out from under existing scripts.
- **Standard Git rollback:** Commit or stash local changes before running `--apply`. If you ever want to roll back a layout migration, use standard Git (`git checkout` for uncommitted renames or `git revert` for a committed migration).

```sh
# 1. Commit or stash existing work before migrating
git status

# 2. Preview planned legacy -> SwarmCNS layout moves (dry-run by default)
cns migrate --dry-run

# 3. Apply non-destructive migration when ready
cns migrate --apply
```

```sh
# Roll back an uncommitted migration with standard Git
git checkout -- .
```

[↑ Back to Top](#table-of-contents)

---

## Optional Modules, Blueprints & Composable Stacks

Optional domain modules (`autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers`) are **off by default** and never copied during a plain install or upgrade ([modules/README.md](../modules/README.md)). Enable one only when needed:

```sh
# Fresh install or upgrade with optional modules
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/project --with-module theory --with-module lean
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/project --upgrade --with-module experiments
```

SwarmCNS also includes an opt-in pure-YAML orchestration catalog (`28` card templates, `9` mandate templates, `24` loop blueprints [`19` engineering + `5` vertical starter blueprints], `4` composable workflows, `5` named teams, `13` specialist personas, and `cns showcase build` UI highlight decks) — strictly Zero-Tax silent when unused ([Templates, Blueprints & Decks Handbook](handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Workflows, Teams, Personas & Panels Handbook](handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).

[↑ Back to Top](#table-of-contents)

---

## Optional Automated GitHub Actions CI

Copy SwarmCNS's drop-in validation workflow into your repository so pull requests and pushes to `main` verify epic schemas, append-only `DECISIONS.md` history, SHA-256 evidence freshness, and rule hygiene automatically:

```sh
mkdir -p .github/workflows
cp /path/to/swarmcns/examples/ci/cns-validate.yml .github/workflows/cns-validate.yml

# Optional: zero-port inbound repository_dispatch webhook intake & GitHub Issues/PR bridge
cp /path/to/swarmcns/examples/ci/cns-intake.yml .github/workflows/cns-intake.yml
cp /path/to/swarmcns/examples/ci/cns-github-bridge.yml .github/workflows/cns-github-bridge.yml
```

> [!TIP]
> **Keep SwarmCNS CI Lightweight & Decoupled on Private Repos:** [examples/ci/cns-validate.yml](../examples/ci/cns-validate.yml) enables `concurrency` (`cancel-in-progress: true`) so rapid swarm pushes cancel superseded runs automatically. Keep this ~15-second validation workflow running on every push and add `paths-ignore: ['specs/**', 'docs/**', '**.md']` to heavy app build workflows ([Best Practices Handbook](handbooks/CNS_BEST_PRACTICES_HANDBOOK.md#saving-private-repo-ci-minutes-during-high-velocity-swarms)).

[↑ Back to Top](#table-of-contents)

---

## Optional Worktree Examples

For linked Git worktree usage across IDEs, see the [Worktree & `cns rewind` Handbook](handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) and [examples/worktrees/README.md](../examples/worktrees/README.md). Keep legacy worktree config flags disabled unless opting into `epic.py claim --worktree` or `epic.py worktree` ([Architecture §2](ARCHITECTURE.md#2-atomic-persistence-concurrency--filesystem-boundaries)).

[↑ Back to Top](#table-of-contents)

---

## Optional Background Services & Chain Sidecar

SwarmCNS installs zero background daemons by default. When you want a `$0` local OS service (`launchd` on macOS, `systemd --user` on Linux, or Task Scheduler on Windows) to poll approved Single-Orchestrator Swarm Chains (`cns chain`) or run watchers/reflexes automatically, preview first and then opt in:

```sh
# Preview the $0 background chain sidecar without writing OS files (default)
cns chain setup --dry-run --repo /path/to/your-repo

# Install and activate the background chain sidecar
cns chain setup --apply --repo /path/to/your-repo

# Or manage individual OS services explicitly (watcher, reflex, dashboard, mcp_http, chain)
cns service install --services chain --repo /path/to/your-repo

# Check active services or uninstall cleanly anytime
cns service status
cns service uninstall --services chain
```

For multi-service setups, linger configuration, and process-group isolation details (`AbandonProcessGroup` / `KillMode=process`), see the **[Background Services & Auto-Start Handbook](handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)**.

[↑ Back to Top](#table-of-contents)
