# EOS IDE Plugins & Two-Way GitHub Bridge Handbook

Install official **EOS (Epic Operating System)** plugin and skill bundles across Antigravity, Claude Code, Grok Build (Cursor), OpenAI Codex, OpenCode, Cline, Roo Code, Zed, Block Goose, and Sourcegraph Amp in one command (plus lean recipes for Factory, Google Jules, Repomix, DeepWiki, LangGraph, Alook/Discord Software Factory, and The Harness / ACP), and connect GitHub Issues and Pull Requests directly to EOS cards, PR Proof Packets (`Verified by EOS`), and SHA-256 verification receipts. This guide is for developers, team leads, and repository maintainers standardizing IDE setup and GitHub CI integration.

## Table of Contents

1. [Official EOS IDE Bundles & Installer Overview](#1-official-eos-ide-bundles--installer-overview)
2. [Prerequisites: Installing the Global Trusted CLI](#2-prerequisites-installing-the-global-trusted-cli)
3. [Installing per IDE With the Plugin Installer](#3-installing-per-ide-with-the-plugin-installer)
4. [6-Ecosystem Marketplace Bundles & Automatic Live Directive Hook](#4-6-ecosystem-marketplace-bundles--automatic-live-directive-hook)
5. [Enabling the Optional GitHub Bridge Module](#5-enabling-the-optional-github-bridge-module)
6. [CLI Reference: `epic.py gh` Subcommands](#6-cli-reference-epicpy-gh-subcommands)
7. [Two-Way GitHub Actions Workflow (`eos-github-bridge.yml`)](#7-two-way-github-actions-workflow-eos-github-bridgeyml)
8. [Security, Concurrency & Idempotency Guarantees](#8-security-concurrency--idempotency-guarantees)
9. [Related Documentation](#9-related-documentation)

---

## 1. Official EOS IDE Bundles & Installer Overview

Configuring MCP servers, workflow skills, and always-on rules manually across multiple AI coding tools is error-prone and risks bloating your always-on context window. EOS ships a self-contained official plugin bundle under [plugins/antigravity-eos/](../../plugins/antigravity-eos/plugin.json) alongside a pure-stdlib installer ([scripts/install_plugin.py](../../scripts/install_plugin.py)) that writes clean, non-clobbering artifacts for all four major IDEs.

| Target IDE (`--target`) | Default Install Prefix | Artifacts Written | User Files Never Clobbered |
| :--- | :--- | :--- | :--- |
| **`antigravity`** | `~/.gemini/config` | Complete bundle under `<prefix>/plugins/eos/` (`plugin.json`, `hooks.json`, `hooks/eos_board_poll.py`, `assets/logo.svg`, `mcp_config.json`, `skills/eos-workflow/SKILL.md` + 14 `/eos*` skills, `rules/AGENTS.md`) | Existing `mcp_config.json` or custom user rules |
| **`claude`** | `~/.claude` | `eos-mcp.snippet.json`, `skills/eos-workflow/SKILL.md`, 14 `commands/eos*.md`, `eos-claude.snippet.md`, `.eos-plugin.json` | `~/.claude.json`, `~/.claude/settings.json`, `CLAUDE.md`, custom `commands/` |
| **`cursor`** | `~/.cursor` | `eos-mcp.snippet.json`, `rules/eos.mdc` (`alwaysApply: true`), `skills/eos-workflow/SKILL.md`, 14 `commands/eos*.md`, `.eos-plugin.json` | `~/.cursor/mcp.json`, existing `.mdc` rules, custom `commands/` |
| **`codex`** | `~/.codex` | `eos-mcp.snippet.toml`, `eos-mcp.snippet.json`, `skills/eos-workflow/SKILL.md`, `eos-agents.snippet.md`, `.eos-plugin.json` | `~/.codex/config.toml`, `~/.codex/AGENTS.md` |
| **`opencode`** | `~/.config/opencode` | `eos-mcp.snippet.json`, `skills/eos-workflow/SKILL.md`, 14 `commands/eos*.md`, `eos-opencode.snippet.md`, `.eos-plugin.json` | Existing `opencode.json`, `opencode.md`, custom `commands/` |
| **`cline`** | `~/.cline` | `eos-mcp.snippet.json`, `skills/eos-workflow/SKILL.md`, `eos-clinerules.snippet.md`, `.eos-plugin.json` | Existing `.clinerules` or MCP settings |
| **`roo`** | `~/.roo` | `eos-mcp.snippet.json`, `skills/eos-workflow/SKILL.md`, `eos-roo-rules.snippet.md`, `.eos-plugin.json` | Existing `.roo/rules/` or MCP settings |
| **`zed`** | `~/.config/zed` | `eos-mcp.snippet.json` (`context_servers.eos`), `skills/eos-workflow/SKILL.md`, `eos-zed.snippet.md`, `.eos-plugin.json` | Existing `settings.json`, `.rules` |
| **`goose`** | `~/.config/goose` | `eos-mcp.snippet.yaml` (`extensions.eos`), `eos-mcp.snippet.json`, `skills/eos-workflow/SKILL.md`, `eos-goose.snippet.md`, `.eos-plugin.json` | Existing `config.yaml`, `.goosehints` |
| **`amp`** | `~/.amp` | `eos-mcp.snippet.json` (`amp.mcpServers.eos`), `skills/eos-workflow/SKILL.md`, `eos-amp.snippet.md`, `.eos-plugin.json` | Existing `settings.json`, `AGENTS.md` |

The bundled `rules/AGENTS.md` pointer rule stays ultra-lean (4 short rules) and passes `epic.py check-rules --strict` cleanly, offloading detailed command steps into the on-demand `eos-workflow` skill and the 14-command `/eos` Slash Command Pack (`15` skills total) so everyday non-EOS chats stay fast.

### Native `/eos` Slash Command Pack (14 Commands, 15 Skills with `eos-workflow`)

`install_plugin.py` ships 14 focused slash commands (plus `eos-workflow` for `15` Antigravity/Agent-Plugin skills) — installed as `skills/<cmd>/SKILL.md` for Antigravity (and `plugins/agent-plugin/skills/`) and as `commands/<cmd>.md` (`$ARGUMENTS`-aware) for Claude Code (`~/.claude/commands/`), Cursor (`~/.cursor/commands/`), and OpenCode (`~/.config/opencode/commands/`):

| Command | Purpose |
| :--- | :--- |
| **`/eos`** | Smart EOS cockpit — onboard via `eos init` or rehydrate `specs/EOS_HOME.md`, Inbox, ready cards, and execute under EOS discipline |
| **`/eos-status`** | Read-only pulse — active epics `X/Y` done, remaining tasks, live worktrees (`worktree list`), Inbox, unread `.eos-board/` directives, blockers |
| **`/eos-next`** | Pick top ready card (`ready`), claim with `owns_paths`, implement cleanly, run `epic.py verify`, release, and checkpoint |
| **`/eos-card`** | Create a scoped work card (`depends_on`, `owns_paths`, `acceptance`, `stage`) or deferred idea card and regenerate `DAG.md` (`render`) |
| **`/eos-bug`** | File a `BUG-*` card, claim it, fix root cause + sweep sibling surfaces + add regression test, record `verify` receipt, and release |
| **`/eos-ship`** | Full pre-push verification gate (`check-pr --strict`, `stale --strict`, `check-privacy --strict`, `validate --strict`, `check-rules --strict`, `board read`) |
| **`/eos-rewind`** | Rewind a stuck/failed claimed card cleanly via `epic.py rewind`, archiving `.eos-local/attempts/` and secret-safe Negative Memory |
| **`/eos-top`** | Run `eos top --once --plain` and `eos usage leaderboard` and summarize live fleet + FinOps rankings in chat |
| **`/eos-plan`** | Turn a goal into a numbered `EPIC_<EEE>_<XXX>` with Master Orchestration, child specs, DAG-wired cards, and `validate --strict` |
| **`/eos-crucible`** | Multi-angle Adversarial Crucible — parallel read-only specialist review, Round-2 cross-examination, durable cards, and numbered decisions |
| **`/eos-audit`** | Cold read-only Cross-Seam Bug Hunt, Skeptic QA, and Cold-Eye/Align audit citing `path:line` (`P0`/`P1`/`P2`) |
| **`/eos-harden`** | Architectural Hardening & Formal Verification pass — single-owner state machines, AST ratchets, stdlib chaos fuzzing, Lean 4 / TLA+ |
| **`/eos-design`** | Rigorous multi-domain design loop (`visual_ui`, `product_workflow`, `system_api_data`, `redesign_audit`) with `>= 2` cold role-matched critics and optional `modern-web-guidance` |
| **`/eos-govern`** | Govern Layer `0.5` Constitution, 3-Choice Policy Studio (`eos/mandates.yaml`), `DEC-*` resolution/rollback, emergency cooloff/canary unlock, and `wait-human`/`archive`/`trash` lifecycle |

### Three-Layer Zero-Conflict Architecture

EOS separates project state, trusted execution, and IDE registration into three distinct layers so installing an IDE plugin and upgrading repositories directly never collide:

| Layer | Location | Purpose | Upgrade Command |
| :--- | :--- | :--- | :--- |
| **1. Per-Repo Runtime** | `<repo>/eos/` | Repo-local CLI, `eos/EOS_AGENT_RULES.md`, templates, and local Dashboard | `scripts/install.py --destination <repo> --upgrade` |
| **2. Global Trusted CLI** | `~/.eos/trusted/` & `~/.eos/bin/eos` | Read-only (`0444`) official runtime, Portfolio Dashboard, and live MCP server | `scripts/install_global.py --upgrade` |
| **3. IDE Plugin Wrapper** | `~/.gemini/config/plugins/eos/` or `~/.claude/`, `~/.cursor/`, `~/.codex/` | Registers `~/.eos/bin/eos mcp serve --profile cos`, on-demand `eos-workflow` skill, and pointer rule | `scripts/install_plugin.py --target all --upgrade` |

Because the plugin's MCP config launches `~/.eos/bin/eos` live and its pointer rule defers to each repository's own `eos/EOS_AGENT_RULES.md`, updating the repo or Global Trusted CLI before refreshing IDE plugins never breaks active work. Only the optional `eos-workflow` skill copy can drift behind — which **`DOC-10`** catches automatically.

[↑ Back to Top](#table-of-contents)

---

## 2. Prerequisites: Installing the Global Trusted CLI

The bundled `mcp_config.json` launches `~/.eos/bin/eos mcp serve --profile cos`. Installing the **Global Trusted CLI** first ensures your IDE connects to a verified, out-of-repo read-only runtime (`~/.eos/trusted/`, mode `0444`) rather than executing untrusted scripts inside cloned repositories:

```sh
# 1. Install or upgrade ~/.eos/bin/eos and ~/.eos/trusted/ from your official EOS checkout
python3 /path/to/eos/scripts/install_global.py

# 2. Or upgrade both the Global Trusted CLI and all already-installed IDE plugins together
python3 /path/to/eos/scripts/install_global.py --upgrade --upgrade-plugins

# 3. Confirm the Global Trusted CLI is active
~/.eos/bin/eos --version
```

If `~/.eos/bin/eos` is missing when you run `scripts/install_plugin.py`, the installer succeeds and prints a clear hint reminding you to run `scripts/install_global.py` before launching the MCP server.

[↑ Back to Top](#table-of-contents)

---

## 3. Installing per IDE With the Plugin Installer

Always preview with `--dry-run` first if you want to inspect exact target paths. `install_plugin.py` refuses to overwrite existing EOS plugin files unless you pass `--upgrade`.

### Antigravity

```sh
# 1. Preview Antigravity plugin installation
python3 scripts/install_plugin.py --target antigravity --dry-run

# 2. Install into ~/.gemini/config/plugins/eos/
python3 scripts/install_plugin.py --target antigravity

# 3. Upgrade an existing installation cleanly later
python3 scripts/install_plugin.py --target antigravity --upgrade
```

After installing, open Antigravity Customizations to inspect or toggle the `eos` plugin, including its three built-in starter prompts (`Check the active EOS epic status...`, `Claim the next ready EOS card...`, `Run EOS strict validation...`).

### Claude Code, Grok Build (Cursor), OpenAI Codex, OpenCode, Cline & Roo Code

```sh
# Install non-clobbering snippets for Claude Code, Cursor, Codex, OpenCode, Cline, Roo Code, Zed, Goose, or Amp
python3 scripts/install_plugin.py --target claude
python3 scripts/install_plugin.py --target cursor
python3 scripts/install_plugin.py --target codex
python3 scripts/install_plugin.py --target opencode
python3 scripts/install_plugin.py --target cline
python3 scripts/install_plugin.py --target roo
python3 scripts/install_plugin.py --target zed
python3 scripts/install_plugin.py --target goose
python3 scripts/install_plugin.py --target amp
```

Because `install_plugin.py` never edits your existing global config files automatically, finish wiring the MCP snippet in one quick copy-paste:

- **Claude Code:** Merge `eos-mcp.snippet.json` into `~/.claude.json` (or `~/.claude/settings.json` under `mcpServers`), and optionally import `eos-claude.snippet.md` into your Claude instructions.
- **Grok Build / Cursor:** Merge `eos-mcp.snippet.json` into `~/.cursor/mcp.json` under `mcpServers`; `rules/eos.mdc` and `skills/eos-workflow/SKILL.md` are active immediately.
- **OpenAI Codex:** Append `eos-mcp.snippet.toml` (`[mcp_servers.eos]`) to `~/.codex/config.toml`, and optionally merge `eos-agents.snippet.md` into `~/.codex/AGENTS.md`.
- **OpenCode / Cline / Roo Code:** Merge `eos-mcp.snippet.json` into your client's user MCP config (or run `eos init` in any repo to wire reversible `<!-- eos:start -->` markers into `opencode.md`, `.clinerules`, or `.roo/rules/eos.md`).

### Upgrading Installed IDE Plugins & Staleness Detection (`DOC-10`)

Each IDE plugin records its installed EOS version (`plugin.json` for Antigravity and `.eos-plugin.json` for Claude Code, Cursor, Codex, OpenCode, Cline, and Roo Code). Whenever you run `epic.py doctor` or `scripts/install_global.py`, check **`DOC-10`** (`stale_ide_plugin`) performs a read-only, sandbox-safe scan across all supported default IDE locations — including legacy un-stamped installs from earlier releases — and warns if any installed plugin lags behind the current EOS version.

Refresh every already-installed IDE plugin in a single command without ever creating directories for IDEs you do not use:

```sh
# 1. Preview which installed IDE plugins would be upgraded (never touches unused IDEs)
python3 /path/to/eos/scripts/install_plugin.py --target all --upgrade --dry-run

# 2. Upgrade every already-installed IDE plugin in place
python3 /path/to/eos/scripts/install_plugin.py --target all --upgrade

# 3. Or upgrade the Global Trusted CLI and all installed IDE plugins together
python3 /path/to/eos/scripts/install_global.py --upgrade --upgrade-plugins
```

Running `--target all` without `--upgrade` fails closed with exit code `2` so fresh installs always remain explicit per IDE.

### Installer CLI Options

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--target` | *(required)* | Target client: `antigravity`, `claude`, `cursor`, `codex`, `opencode`, `cline`, `roo`, `zed`, `goose`, `amp`, or `all` *(requires `--upgrade`)*. |
| `--prefix <DIR>` | Client user dir | Override target root directory instead of `~/.gemini/config`, `~/.claude`, `~/.cursor`, or `~/.codex` *(cannot be combined with `--target all`)*. |
| `--eos-home <DIR>` | `~/.eos` | Override Global Trusted EOS home directory when checking for `bin/eos`. |
| `--home-dir <DIR>` | `~` | Override user home directory when scanning installed plugins with `--target all`. |
| `--dry-run` | `false` | Preview every planned file write without modifying disk. |
| `--upgrade` | `false` | Replace existing EOS-managed plugin or snippet files cleanly. |
| `--json` | `false` | Emit machine-readable JSON status, planned file list, and `next_steps`. |

[↑ Back to Top](#table-of-contents)

---

## 4. 6-Ecosystem Marketplace Bundles & Automatic Live Directive Hook

In addition to the local `install_plugin.py` installer, EOS ships ready-to-install marketplace manifests across **six agent ecosystems**, all backed by the same out-of-repo Global Trusted CLI (`~/.eos/bin/eos mcp serve --profile cos`):

| Ecosystem | Manifest / Package Files | Install / Discovery Surface |
| :--- | :--- | :--- |
| **Antigravity Marketplace** | [plugins/antigravity-eos/plugin.json](../../plugins/antigravity-eos/plugin.json), [hooks.json](../../plugins/antigravity-eos/hooks.json), [hooks/eos_board_poll.py](../../plugins/antigravity-eos/hooks/eos_board_poll.py) | Local installer (`--target antigravity`) or Antigravity plugin marketplace (`$schema` + structured `author` + `PreInvocation` hook) |
| **Nous Research Hermes Agent** | [plugins/hermes-eos/plugin.yaml](../../plugins/hermes-eos/plugin.yaml), [__init__.py](../../plugins/hermes-eos/__init__.py), [hermes-plugin-catalog-eos.yaml](../../examples/integrations/hermes-plugin-catalog-eos.yaml) | Hermes community plugin catalog (`tier: community`, `category: automation`, pure-stdlib wrapper) |
| **Claude Code Marketplace** | [.claude-plugin/marketplace.json](../../.claude-plugin/marketplace.json), [.claude-plugin/plugin.json](../../.claude-plugin/plugin.json) | Claude Code `/plugin marketplace add novaspivack/eos` |
| **Cursor / Grok Build Marketplace** | [.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json) | Cursor / Grok Build plugin directory (`displayName`, `skills`, `mcpServers`) |
| **OpenAI Codex CLI & `skills.sh`** | `.agents/skills/eos-workflow/SKILL.md` | `npx skills add novaspivack/eos` and native Codex repository skill auto-discovery |
| **Official MCP Registry** | [server.json](../../server.json) | `io.github.novaspivack/eos` (`stdio` transport; `readonly` 23 tools / `inbox_only` 1 tool / `cos` 41 tools / `full` 43 tools, `8` `eos://` resources) |

*(Lean ecosystem integration recipes also live under [`examples/integrations/`](../../examples/integrations/README.md): [Factory & Google Jules](../../examples/integrations/factory-and-jules.md), [Repomix, DeepWiki & LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md), [Alook & Discord Software Factory](../../examples/integrations/alook-and-discord-factory.md), and [The Harness / Ghost Bot & ACP](../../examples/integrations/the-harness-and-acp.md).)*

```sh
# Claude Code marketplace registration (inside Claude Code)
/plugin marketplace add novaspivack/eos

# OpenAI Codex / skills.sh workflow skill install
npx skills add novaspivack/eos
```

### Automatic `PreInvocation` Live Directive Push (Antigravity)

When running multi-agent or cross-session Metaswarms, a coordinator can receive a high-priority owner or peer directive on `.eos-board/messages.jsonl` mid-session. The Antigravity plugin ships an automatic `PreInvocation` hook (`plugins/antigravity-eos/hooks.json` -> `hooks/eos_board_poll.py`) that runs on every turn:

- **Zero-overhead & fail-open:** Pure Python 3 stdlib only (no PyYAML, no network, no subprocesses, `<15ms`). Non-EOS workspaces or errors immediately return `{}` with exit code `0`.
- **Worktree-aware:** Resolves `.eos-board/messages.jsonl` directly or through `.git` (`gitdir:` -> `commondir`) so linked `git worktree` sessions see the primary checkout's board automatically.
- **Per-conversation deduplication:** Reads `.eos-board/cursors.json` for `coordinator` and tracks seen message IDs in `$PLUGIN_DATA` (bounded to the last 200 IDs per `conversationId`) so the same directive is never injected twice in one chat.
- **Actionable injection:** Surfaces unread `directive` or `high`/`critical` messages addressed to `coordinator`, `@all`, or active epics (`epic:...` / `EPIC_...`) via `injectSteps[].systemMessage`, with exact reply and `--up-to` acknowledgment commands:

```sh
# Reply to an injected directive and advance the coordinator cursor safely without swallowing newer messages
python3 eos/epic.py board post --from coordinator --kind answer --reply-to <MSG-ID> --message "<response>"
python3 eos/epic.py board ack --agent coordinator --up-to <MSG-ID>
```

[↑ Back to Top](#table-of-contents)

---

## 5. Enabling the Optional GitHub Bridge Module

Like all optional EOS domain modules, `github_bridge` is **off by default** so repositories that do not sync with GitHub Issues keep zero extra commands or validation rules. Enable it with `--with-module github_bridge`:

```sh
# 1. Install or upgrade EOS in your project with the optional github_bridge module
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module github_bridge

# 2. Verify repository health and strict module registration
python3 eos/epic.py doctor --no-global --strict
```

This copies [modules/github_bridge/](../../modules/github_bridge/bridge.py) into `eos/modules/github_bridge/`, adds `github_bridge` to `modules:` in `eos/eos_repo_config.yaml`, registers the `epic.py gh` subcommand family, adds duplicate-link checks to `epic.py validate`, and populates `snapshot["modules"]["github_bridge"]` in the Dashboard.

All `github_bridge` CLI commands are **100% offline-deterministic** (pure Python 3.10+ stdlib + `PyYAML` with zero network calls in core), accepting GitHub JSON payloads via `--from-file` or `--stdin` so both local tests and GitHub Actions workflows stay fast and predictable.

[↑ Back to Top](#table-of-contents)

---

## 6. CLI Reference: `epic.py gh` Subcommands

### 1. `epic.py gh import-issue` — Map a GitHub Issue Into an EOS Card

Deterministically converts a GitHub Issue JSON object into an EOS `todo` card with `external_refs`, sanitized `<untrusted_external>` fencing, `created_by: external-github-issue`, and automatic stage/severity inference:

- **Stage inference:** Labels matching `bug`, `bug:*`, `bug/*`, `type:bug`, or `kind/bug` default to `BUG`; all other issues default to `S1` unless `--stage` overrides it.
- **Severity inference:** Labels matching `p0`/`critical`/`blocker` → `P0`, `p1`/`high` → `P1`, `p2`/`medium` → `P2`, `p3`/`low` → `P3`.
- **Idempotent URL deduplication:** Re-importing an already-linked issue `html_url` updates tags, `external_refs`, and the fenced issue body without creating a duplicate card.

```sh
# Import an issue JSON file into specs/EPIC_001_APP (preview first with --dry-run)
python3 eos/epic.py gh import-issue --epic specs/EPIC_001_APP --from-file issue.json --dry-run --json
python3 eos/epic.py gh import-issue --epic specs/EPIC_001_APP --from-file issue.json --json

# Pipe directly from a GitHub API JSON response via --stdin
cat issue.json | python3 eos/epic.py gh import-issue --epic specs/EPIC_001_APP --stdin --stage BUG
```

### 2. `epic.py gh format-pr-comment` — Render PR Verification Receipts

Generates an idempotent Markdown summary table (`<!-- eos-pr-summary -->`) listing each referenced card's title, status, parsed `epic.py verify` receipt statuses (`PASS`/`FAIL` + exit code), and recorded SHA-256 `evidence_hashes`:

```sh
# Render a Markdown PR status and verification receipt table
python3 eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01,BUG-02
```

### 3. `epic.py gh sync-plan` — Read-Only Drift Diff

Compares a JSON array of GitHub Issues (or `{"issues": [...]}`) against existing epic cards without modifying any files, grouping issues into `to_create`, `already_linked`, `closed_in_eos_open_in_gh`, `closed_in_gh_open_in_eos`, and `skipped_closed_unlinked`:

```sh
# Inspect drift between exported GitHub Issues and EOS cards (read-only)
python3 eos/epic.py gh sync-plan --epic specs/EPIC_001_APP --from-file issues.json --json
```

### Subcommand & Option Summary

| Subcommand | Input Flags | Optional Flags | Mutates Disk? |
| :--- | :--- | :--- | :---: |
| `epic.py gh import-issue` | `--epic <DIR>`, (`--from-file <JSON>` \| `--stdin`) | `--stage <STAGE>`, `--dry-run`, `--json` | Yes *(unless `--dry-run`)* |
| `epic.py gh format-pr-comment` | `--epic <DIR>`, `--cards <ID1,ID2,...>` | `--json` | No |
| `epic.py gh sync-plan` | `--epic <DIR>`, (`--from-file <JSON>` \| `--stdin`) | `--json` | No |
| `epic.py gh check-pr` *(or core `epic.py check-pr`)* | `--base <REF>`, `--head <REF>` *(or `--diff-file` / `--stdin`)* | `--cards`, `--auto-discover`, `--strict`, `--strict-scope`, `--require-cross-model`, `--format md\|json\|check-run`, `--json-out` | No |

### 4. `epic.py check-pr` / `gh check-pr` & 5-Line `Verified by EOS` GitHub Proof Gate (PRs & Direct Pushes)

Verify every PR and direct push to `main` against linked EOS cards, `owns_paths` vs. non-bypassable `security.protected_paths`, SHA-256 `verify-*.log` receipts, post-verify `Git HEAD` drift, optional commit signatures (`require_signed_commits`), and optional `Writer != Auditor` sign-off (`framework/eos_proof.py`):

```sh
# Local Proof Gate (core check-pr works even without github_bridge enabled)
python3 eos/epic.py check-pr --strict
python3 eos/epic.py gh check-pr --epic specs/EPIC_001_APP --cards S1-01 --strict
```

In GitHub Actions, drop in the 5-line reusable workflow ([examples/ci/eos-pr-proof.yml](../../examples/ci/eos-pr-proof.yml) covering both `pull_request` and direct `push` to `main`, calling `novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1` and `actions/eos-proof-check/action.yml`) plus the safe two-stage `workflow_run` fork-PR commenter ([examples/ci/eos-pr-proof-fork-comment.yml](../../examples/ci/eos-pr-proof-fork-comment.yml)). `eos init` also prints a copy-ready live `README.md` `Verified by EOS` badge wired to your `eos-pr-proof.yml` workflow status. Doctor `DOC-13` audits `.github/workflows/*.yml` for shallow checkouts (`fetch-depth: 0` missing), unsafe `pull_request_target` + head checkouts, unresolved self-referenced tags, and inline `${{ github.event.* }}` shell interpolation.

[↑ Back to Top](#table-of-contents)

---

## 7. Two-Way GitHub Actions Workflow (`eos-github-bridge.yml`)

Wire `epic.py gh` directly into GitHub Actions using the shipped copy-ready template [examples/ci/eos-github-bridge.yml](../../examples/ci/eos-github-bridge.yml):

```sh
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-github-bridge.yml .github/workflows/eos-github-bridge.yml
git add .github/workflows/eos-github-bridge.yml
git commit -m "ci: enable EOS GitHub Issues and PR verification bridge"
git push origin main
```

### What Each Job Does

1. **`issue-bridge` (`issues: [labeled, closed]`):**
   - When an issue receives an allowed trigger label (`EOS_BRIDGE_LABELS`: `eos,bug,tracked-by-eos`), runs `epic.py gh import-issue --stdin --json` and commits/pushes the resulting card as `github-actions[bot]`.
   - When an issue closes, runs read-only `epic.py gh sync-plan` and prints any EOS cards still open for that issue in the GitHub Actions job summary (`GITHUB_STEP_SUMMARY`).
2. **`pr-summary` (`pull_request: [opened, synchronize, reopened]`):**
   - Scans the PR title, body, and head branch name for EOS card IDs matching `[A-Z][A-Z0-9]*-\d+`.
   - Calls `epic.py gh format-pr-comment` for every matching epic and creates or updates a single `github-actions[bot]` comment keyed by `<!-- eos-pr-summary -->` — never spamming multiple duplicate comments across commits.

[↑ Back to Top](#table-of-contents)

---

## 8. Security, Concurrency & Idempotency Guarantees

- **Strict job-scoped permissions:** `eos-github-bridge.yml` sets top-level `permissions: {}`. `issue-bridge` receives only `contents: write` and `issues: read`, while `pr-summary` receives only `contents: read` and `pull-requests: write` (never `contents: write` on pull requests).
- **Serialized concurrency (`cancel-in-progress: false`):** `issue-bridge` serializes per branch so simultaneous issue labels never collide on next card IDs or `git push`, and `pr-summary` serializes per PR number so concurrent pushes cleanly upsert one comment.
- **No shell injection from issue or PR text:** GitHub payloads flow strictly via `env:` (`toJson(github.event.issue)` / `toJson(github.event.pull_request)`), and imported issue bodies are sanitized and fenced inside `<untrusted_external source="github-issue" ...>` with EOS reserved headings neutralized.
- **Explicit duplicate guard in `epic.py validate`:** Enabling `github_bridge` causes `epic.py validate` to warn if two open EOS cards ever reference the same GitHub Issue URL.

[↑ Back to Top](#table-of-contents)

---

## 9. Related Documentation

- **[Webhooks, Automation Bridges & Mobile Relay Handbook](WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md)** — Outbound signed webhooks (`epic.py notify`), inbound `eos-intake`, Zapier/IFTTT/n8n, and mobile approval relays.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Complete 38-tool MCP matrix, profiles (`readonly`/`cos`/`full`), `8` `eos://` resources, `14` `--client` presets, and CoS prompts.
- **[Installation & Upgrade Guide](../INSTALLATION.md)** — Global Trusted CLI setup, `.gitignore` rules, and CI validation templates.
- **[Agent Terminal Permissions](../AGENT_PERMISSIONS.md)** — Defensive Allow/Deny presets for Antigravity, Claude Code, Codex, Grok Build, and Grok Bot.
- **[GitHub Actions CI Templates](../../examples/ci/README.md)** — Overview of `eos-validate.yml`, `eos-pr-proof.yml`, `eos-pr-proof-fork-comment.yml`, `eos-ci-bug-intake.yml`, `eos-intake.yml`, and `eos-github-bridge.yml` (with automated `.github/workflows/release.yml` maintaining the floating `@v1` tag for the 5-line PR Proof workflow).

[↑ Back to Top](#table-of-contents)
