# SwarmCNS™ IDE Plugins & Two-Way GitHub Bridge Handbook

Install official SwarmCNS plugin and skill bundles across your favorite AI coding editors in one command, and connect GitHub Issues and Pull Requests directly to SwarmCNS cards, `Verified by SwarmCNS` Proof Packets, and SHA-256 verification receipts. This guide is for developers, team leads, and repository maintainers standardizing IDE setups and GitHub CI verification.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

This handbook covers two tightly paired capabilities that connect SwarmCNS to your coding tools and GitHub repositories:

- **Official SwarmCNS IDE Plugins & Marketplace Bundles:** A pure-Python, non-clobbering installer and six-ecosystem marketplace pack delivering SwarmCNS MCP wiring, lean pointer rules, and 17 `/cns*` slash commands (`18` skills total with `cns-workflow`) across Antigravity, Claude Code, Grok Build (Cursor), OpenAI Codex, OpenCode, Cline, Roo Code, Zed, Block Goose, Sourcegraph Amp, and Hermes Agent.
- **Two-Way GitHub Bridge & PR Proof Gate:** An optional, offline-deterministic GitHub module (`github_bridge`) plus reusable GitHub Actions workflows that turn labeled GitHub Issues into fenced SwarmCNS cards, detect open/closed drift, and publish `Verified by SwarmCNS` PR Proof Packets with SHA-256 verification receipts.

### What Problem It Solves

Configuring MCP servers, workflow skills, and always-on rules manually across multiple AI coding tools is error-prone and quickly bloats your context window. At the same time, copying GitHub Issue details by hand or reviewing AI-generated pull requests without verifiable test receipts slows down maintainers.

SwarmCNS solves both problems cleanly:

- **Zero-conflict IDE registration:** Plugins never overwrite your existing editor configuration, keep always-on pointer rules tiny, and automatically alert you when an installed IDE plugin lags behind your Global Trusted CLI.
- **Live directive awareness:** In Antigravity, an automatic sub-15ms hook surfaces urgent owner or peer board messages directly into active turns without polling.
- **Deterministic, injection-safe GitHub sync:** All `github_bridge` CLI commands operate purely offline on piped or file-based JSON payloads, neutralizing prompt injections and preventing duplicate cards or noisy PR comment spam.

### Who It Is For

- **Solo developers** switching between Antigravity, Claude Code, Cursor, Codex, or terminal editors who want one consistent `/cns` workflow everywhere.
- **Team leads and repository maintainers** standardizing onboarding, slash commands, and automated `Verified by SwarmCNS` pull-request gates across contributors.
- **CI and DevOps engineers** wiring labeled GitHub Issues and PR summary checks with least-privilege GitHub Actions permissions.

### Key Mental Model & Core Terms

Think of the IDE + GitHub integration as **three cleanly separated layers** connected to **offline-deterministic CI gates**:

- **Global Trusted CLI:** Your read-only (`0444`) SwarmCNS runtime installed at `~/.cns/bin/cns` and `~/.cns/trusted/`. IDE plugins point here rather than executing untrusted scripts inside cloned repositories.
- **Three-Layer Zero-Conflict Architecture:** Keeps per-repo SwarmCNS scripts, the Global Trusted CLI, and user-level IDE plugin files completely decoupled so upgrading one never breaks the others.
- **Native `/cns` Slash Command Pack:** Seventeen focused slash commands (plus the core `cns-workflow` skill for `18` bundled skills) that keep everyday non-SwarmCNS chats lightweight and load SwarmCNS discipline only when invoked.
- **`github_bridge` Module:** An opt-in, network-free domain module enabled per repository via `--with-module github_bridge` that maps GitHub Issues into `todo` cards and renders collapsible `<!-- eos-pr-summary -->` receipt tables.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Multi-IDE Developer** | Switches between Antigravity, Claude Code, Cursor, and Codex | Runs `install_plugin.py` per IDE to get uniform `/cns*` slash commands and MCP server wiring without clobbering existing config files |
| **Antigravity `/swarm` Coordinator** | Owner or peer posts a high-priority directive mid-run | The `PreInvocation` hook injects the unread directive automatically on the next turn (`<15ms`) with exact reply and acknowledgment commands |
| **Open-Source Maintainer** | Labels a GitHub Issue `eos` or `bug` | `cns-github-bridge.yml` converts the issue idempotently into a fenced SwarmCNS `BUG` or `S1` card without shell injection or duplicate cards |
| **Pull Request Reviewer** | Contributor opens or updates a PR referencing `S1-01` | `pr-summary` upserts one clean `<!-- eos-pr-summary -->` table citing card status, `epic.py verify` exit codes, and SHA-256 `evidence_hashes` |
| **Repository Security Lead** | Enforces scope and verification before merging to `main` | Adds the 5-line `cns-pr-proof.yml` workflow (`Verified by SwarmCNS`) and runs `epic.py doctor` (`DOC-10`, `DOC-13`) to audit plugin freshness and workflow safety |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Follow how a repository maintainer wires up IDE plugins and two-way GitHub sync from scratch:

1. **Install the Global Trusted CLI and IDE plugins:** The maintainer installs `~/.cns/bin/cns` once via `install_global.py`, then runs `install_plugin.py --target antigravity` (and `--target cursor` for a teammate's editor). Both IDEs now share the same out-of-repo MCP server and 17 `/cns*` slash commands.
2. **Enable `github_bridge` and CI workflows:** In the repository, the maintainer enables `--with-module github_bridge` and copies `cns-github-bridge.yml` and `cns-pr-proof.yml` into `.github/workflows/`.
3. **Issue-to-card automation:** A user files GitHub Issue `#42` ("Fix webhook timeout on retry") and a maintainer applies the `bug` and `p1` labels. The `issue-bridge` job runs `epic.py gh import-issue --stdin`, infers stage `BUG` and severity `P1`, fences the body inside `<untrusted_external>`, and commits card `BUG-02` cleanly.
4. **Live mid-turn directive during fix:** While an agent is fixing `BUG-02` in Antigravity, the maintainer posts a `high`-priority steering note on `.cns-board/messages.jsonl`. On the next turn, the `PreInvocation` hook injects `<MSG-ID>` automatically; the agent replies via `board post` and advances its cursor via `board ack --up-to`.
5. **Verified PR Proof & Receipt Summary:** The agent verifies tests via `epic.py verify BUG-02`, runs `check-pr --strict` locally, and pushes the PR. GitHub Actions updates one single `<!-- eos-pr-summary -->` comment showing `PASS` and SHA-256 evidence hashes alongside the `Verified by SwarmCNS` check run.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Install the Global Trusted CLI (Prerequisite)

The bundled `mcp_config.json` launches `~/.cns/bin/cns mcp serve --profile cos`. Installing the **Global Trusted CLI** first ensures your IDE connects to a verified, out-of-repo read-only runtime (`~/.cns/trusted/`, mode `0444`) rather than executing untrusted scripts inside cloned repositories:

```sh
# 1. Install or upgrade ~/.cns/bin/cns and ~/.cns/trusted/ from your official SwarmCNS checkout
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Or upgrade both the Global Trusted CLI and all already-installed IDE plugins together
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 3. Confirm the Global Trusted CLI is active
~/.cns/bin/cns --version
```

If `~/.cns/bin/cns` is missing when you run `scripts/install_plugin.py`, the installer succeeds and prints a clear hint reminding you to run `scripts/install_global.py` before launching the MCP server.

### Step 2: Install Per IDE With `install_plugin.py`

Always preview with `--dry-run` first if you want to inspect exact target paths. `install_plugin.py` refuses to overwrite existing SwarmCNS plugin files unless you pass `--upgrade`.

```sh
# Antigravity: preview, install into ~/.gemini/config/plugins/cns/, or upgrade
python3 scripts/install_plugin.py --target antigravity --dry-run
python3 scripts/install_plugin.py --target antigravity
python3 scripts/install_plugin.py --target antigravity --upgrade
```

After installing for Antigravity, open Antigravity Customizations to inspect or toggle the `cns` plugin, including its three built-in starter prompts (`Check the active SwarmCNS epic status...`, `Claim the next ready SwarmCNS card...`, `Run SwarmCNS strict validation...`).

For other supported IDEs, install non-clobbering snippets and skills:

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

- **Claude Code:** Merge `cns-mcp.snippet.json` into `~/.claude.json` (or `~/.claude/settings.json` under `mcpServers`), and optionally import `cns-claude.snippet.md` into your Claude instructions.
- **Grok Build / Cursor:** Merge `cns-mcp.snippet.json` into `~/.cursor/mcp.json` under `mcpServers`; `rules/cns.mdc` and `skills/cns-workflow/SKILL.md` are active immediately.
- **OpenAI Codex:** Append `cns-mcp.snippet.toml` (`[mcp_servers.cns]`) to `~/.codex/config.toml`, and optionally merge `cns-agents.snippet.md` into `~/.codex/AGENTS.md`.
- **OpenCode / Cline / Roo Code:** Merge `cns-mcp.snippet.json` into your client's user MCP config (or run `cns init` in any repo to wire reversible `<!-- cns:start -->` markers into `opencode.md`, `.clinerules`, or `.roo/rules/cns.md`).

To refresh every already-installed IDE plugin in a single command without creating directories for IDEs you do not use:

```sh
# 1. Preview which installed IDE plugins would be upgraded (never touches unused IDEs)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade --dry-run

# 2. Upgrade every already-installed IDE plugin in place
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade

# 3. Or upgrade the Global Trusted CLI and all installed IDE plugins together
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins
```

### Step 3: Install via Agent Ecosystem Marketplaces (Optional)

In addition to `install_plugin.py`, you can install directly through marketplace commands in Claude Code or OpenAI Codex / `skills.sh`:

```sh
# Claude Code marketplace registration (inside Claude Code)
/plugin marketplace add swarmcns/swarmcns

# OpenAI Codex / skills.sh workflow skill install
npx skills add swarmcns/swarmcns
```

### Step 4: Enable the Optional GitHub Bridge Module

Like all optional SwarmCNS domain modules, `github_bridge` is **off by default** so repositories that do not sync with GitHub Issues keep zero extra commands or validation rules. Enable it with `--with-module github_bridge`:

```sh
# 1. Install or upgrade SwarmCNS in your project with the optional github_bridge module
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module github_bridge

# 2. Verify repository health and strict module registration
python3 cns/epic.py doctor --no-global --strict
```

Run `epic.py gh` commands locally against JSON exports or test PR proof checks before pushing:

```sh
# Import an issue JSON file into specs/EPIC_001_APP (preview first with --dry-run)
python3 cns/epic.py gh import-issue --epic specs/EPIC_001_APP --from-file issue.json --dry-run --json
python3 cns/epic.py gh import-issue --epic specs/EPIC_001_APP --from-file issue.json --json

# Pipe directly from a GitHub API JSON response via --stdin
cat issue.json | python3 cns/epic.py gh import-issue --epic specs/EPIC_001_APP --stdin --stage BUG

# Render a Markdown PR status and verification receipt table
python3 cns/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01,BUG-02

# Inspect drift between exported GitHub Issues and SwarmCNS cards (read-only)
python3 cns/epic.py gh sync-plan --epic specs/EPIC_001_APP --from-file issues.json --json

# Local Proof Gate (core check-pr works even without github_bridge enabled)
python3 cns/epic.py check-pr --strict
python3 cns/epic.py gh check-pr --epic specs/EPIC_001_APP --cards S1-01 --strict

# Turnkey issue-to-card + worktree + Draft PR Proof Packet (add --fork for outside contributors)
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --worktree auto --dry-run --json
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --contributor octocat --json
```

### Step 5: Add the GitHub Actions Bridge, Fork Coordinator & Proof Workflows

Wire `epic.py gh` directly into GitHub Actions using the shipped copy-ready template [examples/ci/cns-github-bridge.yml](../../examples/ci/cns-github-bridge.yml):

```sh
mkdir -p .github/workflows
cp /path/to/swarmcns/examples/ci/cns-github-bridge.yml .github/workflows/cns-github-bridge.yml
git add .github/workflows/cns-github-bridge.yml
git commit -m "ci: enable SwarmCNS GitHub Issues and PR verification bridge"
git push origin main
```

Pair it with the 5-line `Verified by SwarmCNS` reusable workflow ([examples/ci/cns-pr-proof.yml](../../examples/ci/cns-pr-proof.yml)), the safe fork-PR commenter ([examples/ci/cns-pr-proof-fork-comment.yml](../../examples/ci/cns-pr-proof-fork-comment.yml)), and the outside-contributor coordinator template ([examples/ci/cns-fork-coordinator.yml](../../examples/ci/cns-fork-coordinator.yml)):

```sh
# Optional: enable safe outside-contributor fork coordination (0 pull_request_target head checkout)
cp /path/to/swarmcns/examples/ci/cns-fork-coordinator.yml .github/workflows/cns-fork-coordinator.yml
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Official SwarmCNS IDE Bundles & Target Matrix

SwarmCNS ships a self-contained official plugin bundle under [plugins/antigravity-swarmcns/](../../plugins/antigravity-swarmcns/plugin.json) alongside a pure-stdlib installer ([scripts/install_plugin.py](../../scripts/install_plugin.py)) that writes clean, non-clobbering artifacts across all supported IDEs:

| Target IDE (`--target`) | Default Install Prefix | Artifacts Written | User Files Never Clobbered |
| :--- | :--- | :--- | :--- |
| **`antigravity`** | `~/.gemini/config` | Complete bundle under `<prefix>/plugins/cns/` (`plugin.json`, `hooks.json`, `hooks/cns_board_poll.py`, `hooks/cns_card_guard.py`, `assets/logo.svg`, `mcp_config.json`, `skills/cns-workflow/SKILL.md` + 17 `/cns*` skills = `18` skills, `rules/AGENTS.md`) | Existing `mcp_config.json` or custom user rules |
| **`claude`** | `~/.claude` | `cns-mcp.snippet.json`, `skills/cns-workflow/SKILL.md`, 17 `commands/cns*.md` (+ `cns-workflow.md`), `cns-claude.snippet.md`, `.cns-plugin.json` | `~/.claude.json`, `~/.claude/settings.json`, `CLAUDE.md`, custom `commands/` |
| **`cursor`** | `~/.cursor` | `cns-mcp.snippet.json`, `rules/cns.mdc` (`alwaysApply: true`), `skills/cns-workflow/SKILL.md`, 17 `commands/cns*.md`, `.cns-plugin.json` | `~/.cursor/mcp.json`, existing `.mdc` rules, custom `commands/` |
| **`codex`** | `~/.codex` | `cns-mcp.snippet.toml`, `cns-mcp.snippet.json`, `skills/cns-workflow/SKILL.md`, `cns-agents.snippet.md`, `.cns-plugin.json` | `~/.codex/config.toml`, `~/.codex/AGENTS.md` |
| **`opencode`** | `~/.config/opencode` | `cns-mcp.snippet.json`, `skills/cns-workflow/SKILL.md`, 17 `commands/cns*.md`, `cns-opencode.snippet.md`, `.cns-plugin.json` | Existing `opencode.json`, `opencode.md`, custom `commands/` |
| **`cline`** | `~/.cline` | `cns-mcp.snippet.json`, `skills/cns-workflow/SKILL.md`, `cns-cline.snippet.md`, `.cns-plugin.json` | Existing `.clinerules` or MCP settings |
| **`roo`** | `~/.roo` | `cns-mcp.snippet.json`, `skills/cns-workflow/SKILL.md`, `rules/cns.md`, `.cns-plugin.json` | Existing `.roo/rules/` or MCP settings |
| **`zed`** | `~/.config/zed` | `cns-mcp.snippet.json` (`context_servers.cns`), `skills/cns-workflow/SKILL.md`, `cns-zed.snippet.md`, `.cns-plugin.json` | Existing `settings.json`, `.rules` |
| **`goose`** | `~/.config/goose` | `cns-mcp.snippet.yaml` (`extensions.cns`), `cns-mcp.snippet.json`, `skills/cns-workflow/SKILL.md`, `cns-goose.snippet.md`, `.cns-plugin.json` | Existing `config.yaml`, `.goosehints` |
| **`amp`** | `~/.amp` | `cns-mcp.snippet.json` (`amp.mcpServers.cns`), `skills/cns-workflow/SKILL.md`, `cns-amp.snippet.md`, `.cns-plugin.json` | Existing `settings.json`, `AGENTS.md` |

The bundled `rules/AGENTS.md` pointer rule stays ultra-lean (4 short rules) and passes `epic.py check-rules --strict` cleanly, offloading detailed command steps into the on-demand `cns-workflow` skill and the 17-command `/cns` Slash Command Pack (`18` skills total) so everyday non-SwarmCNS chats stay fast.

### Native `/cns` Slash Command Pack (17 Commands, 18 Skills with `cns-workflow`)

`install_plugin.py` ships 17 focused slash commands (plus `cns-workflow` for `18` Antigravity/Agent-Plugin skills) — installed as `skills/<cmd>/SKILL.md` for Antigravity (and `plugins/agent-plugin/skills/`) and as `commands/<cmd>.md` (`$ARGUMENTS`-aware) for Claude Code (`~/.claude/commands/`), Cursor (`~/.cursor/commands/`), and OpenCode (`~/.config/opencode/commands/`):

| Command | Purpose |
| :--- | :--- |
| **`/cns`** | Smart SwarmCNS cockpit — onboard via `cns init` or rehydrate `specs/CNS_HOME.md`, Inbox, ready cards, and execute under SwarmCNS discipline |
| **`/cns-status`** | Read-only pulse — active epics `X/Y` done, remaining tasks, live worktrees (`worktree list`), Inbox, unread `.cns-board/` directives, blockers |
| **`/cns-next`** | Pick top ready card (`ready`), claim with `owns_paths`, implement cleanly, run `epic.py verify`, release, and checkpoint |
| **`/cns-card`** | Create a scoped work card (`depends_on`, `owns_paths`, `acceptance`, `stage`) or deferred idea card and regenerate `DAG.md` (`render`) |
| **`/cns-bug`** | File a `BUG-*` card, claim it, fix root cause + sweep sibling surfaces + add regression test, record `verify` receipt, and release |
| **`/cns-ship`** | Full pre-push verification gate (`check-pr --strict`, `stale --strict`, `check-privacy --strict`, `validate --strict`, `check-rules --strict`, `board read`) |
| **`/cns-rewind`** | Rewind a stuck/failed claimed card cleanly via `epic.py rewind`, archiving `.cns-local/attempts/` and secret-safe Negative Memory |
| **`/cns-top`** | Run `cns top --once --plain` and `cns usage leaderboard` and summarize live fleet + FinOps rankings in chat |
| **`/cns-plan`** | Turn a goal into a numbered `EPIC_<EEE>_<XXX>` with Master Orchestration, child specs, DAG-wired cards, and `validate --strict` |
| **`/cns-crucible`** | Multi-angle Adversarial Crucible — parallel read-only specialist review, Round-2 cross-examination, durable cards, and numbered decisions |
| **`/cns-panel`** | Multi-round Dialectical Panel (`3–10` moderated rounds, `>= 3` members, default `5`) with catalog, ad-hoc, and live human participant seats (`human_role`, `turn_mode`) |
| **`/cns-flow`** | Preview and apply opt-in composable & bounded-recursive workflows (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`) + named teams |
| **`/cns-audit`** | Cold read-only Cross-Seam Bug Hunt, Skeptic QA, and Cold-Eye/Align audit citing `path:line` (`P0`/`P1`/`P2`) |
| **`/cns-harden`** | Architectural Hardening & Formal Verification pass — single-owner state machines, AST ratchets, stdlib chaos fuzzing, Lean 4 / TLA+ |
| **`/cns-design`** | Rigorous multi-domain design loop (`visual_ui`, `product_workflow`, `system_api_data`, `redesign_audit`) with `>= 2` cold role-matched critics and optional `modern-web-guidance` |
| **`/cns-govern`** | Govern Layer `0.5` Constitution, 3-Choice Policy Studio (`cns/mandates.yaml`), `DEC-*` resolution/rollback, emergency cooloff/canary unlock, and `wait-human`/`archive`/`trash` lifecycle |
| **`/cns-autopilot`** | Inspect (`status`, `report`), preview (`dry-run`), safely launch with mandatory Pre-Flight Confirmation (`start`), or emergency-stop in `<= 5s` (`stop`) opt-in Autopilot runs |

### Three-Layer Zero-Conflict Architecture & Staleness Detection (`DOC-10`)

SwarmCNS separates project state, trusted execution, and IDE registration into three distinct layers so installing an IDE plugin and upgrading repositories directly never collide:

| Layer | Location | Purpose | Upgrade Command |
| :--- | :--- | :--- | :--- |
| **1. Per-Repo Runtime** | `<repo>/cns/` | Repo-local CLI, `cns/CNS_AGENT_RULES.md`, templates, and local Dashboard | `scripts/install.py --destination <repo> --upgrade` |
| **2. Global Trusted CLI** | `~/.cns/trusted/` & `~/.cns/bin/cns` | Read-only (`0444`) official runtime, Portfolio Dashboard, and live MCP server | `scripts/install_global.py --upgrade` |
| **3. IDE Plugin Wrapper** | `~/.gemini/config/plugins/cns/` or `~/.claude/`, `~/.cursor/`, `~/.codex/` | Registers `~/.cns/bin/cns mcp serve --profile cos`, on-demand `cns-workflow` skill, and pointer rule | `scripts/install_plugin.py --target all --upgrade` |

Because the plugin's MCP config launches `~/.cns/bin/cns` live and its pointer rule defers to each repository's own `cns/CNS_AGENT_RULES.md`, updating the repo or Global Trusted CLI before refreshing IDE plugins never breaks active work. Only the optional `cns-workflow` skill copy can drift behind — which **`DOC-10`** catches automatically.

Each IDE plugin records its installed SwarmCNS version (`plugin.json` for Antigravity and `.eos-plugin.json` for Claude Code, Cursor, Codex, OpenCode, Cline, and Roo Code). Whenever you run `epic.py doctor` or `scripts/install_global.py`, check **`DOC-10`** (`stale_ide_plugin`) performs a read-only, sandbox-safe scan across all supported default IDE locations — including legacy un-stamped installs from earlier releases — and warns if any installed plugin lags behind the current SwarmCNS version. Running `--target all` without `--upgrade` fails closed with exit code `2` so fresh installs always remain explicit per IDE.

### Installer CLI Options (`scripts/install_plugin.py`)

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--target` | *(required)* | Target client: `antigravity`, `claude`, `cursor`, `codex`, `opencode`, `cline`, `roo`, `zed`, `goose`, `amp`, or `all` *(requires `--upgrade`)*. |
| `--prefix <DIR>` | Client user dir | Override target root directory instead of `~/.gemini/config`, `~/.claude`, `~/.cursor`, or `~/.codex` *(cannot be combined with `--target all`)*. |
| `--cns-home <DIR>` | `~/.cns` | Override Global Trusted SwarmCNS home directory when checking for `bin/cns` *(legacy alias `--eos-home` also accepted)*. |
| `--home-dir <DIR>` | `~` | Override user home directory when scanning installed plugins with `--target all`. |
| `--dry-run` | `false` | Preview every planned file write without modifying disk. |
| `--upgrade` | `false` | Replace existing EOS-managed plugin or snippet files cleanly. |
| `--json` | `false` | Emit machine-readable JSON status, planned file list, and `next_steps`. |

### 6-Ecosystem Marketplace Bundles & Lean Integration Recipes

In addition to the local `install_plugin.py` installer, SwarmCNS ships ready-to-install marketplace manifests across **six agent ecosystems**, all backed by the same out-of-repo Global Trusted CLI (`~/.cns/bin/cns mcp serve --profile cos`):

| Ecosystem | Manifest / Package Files | Install / Discovery Surface |
| :--- | :--- | :--- |
| **Antigravity Marketplace** | [plugins/antigravity-swarmcns/plugin.json](../../plugins/antigravity-swarmcns/plugin.json), [hooks.json](../../plugins/antigravity-swarmcns/hooks.json), [hooks/cns_board_poll.py](../../plugins/antigravity-swarmcns/hooks/cns_board_poll.py), [hooks/cns_card_guard.py](../../plugins/antigravity-swarmcns/hooks/cns_card_guard.py) | Local installer (`--target antigravity`) or Antigravity plugin marketplace (`$schema` + structured `author` + `PreInvocation` & `PreToolUse` hooks) |
| **Nous Research Hermes Agent** | [plugins/hermes-swarmcns/plugin.yaml](../../plugins/hermes-swarmcns/plugin.yaml), [__init__.py](../../plugins/hermes-swarmcns/__init__.py), [hermes-plugin-catalog-swarmcns.yaml](../../examples/integrations/hermes-plugin-catalog-swarmcns.yaml) | Hermes community plugin catalog (`tier: community`, `category: automation`, pure-stdlib wrapper) |
| **Claude Code Marketplace** | [.claude-plugin/marketplace.json](../../.claude-plugin/marketplace.json), [.claude-plugin/plugin.json](../../.claude-plugin/plugin.json) | Claude Code `/plugin marketplace add swarmcns/swarmcns` |
| **Cursor / Grok Build Marketplace** | [.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json) | Cursor / Grok Build plugin directory (`displayName`, `skills`, `mcpServers`) |
| **OpenAI Codex CLI & `skills.sh`** | `.agents/skills/cns-workflow/SKILL.md` | `npx skills add swarmcns/swarmcns` and native Codex repository skill auto-discovery |
| **Official MCP Registry** | [server.json](../../server.json) | `ai.swarmcns/swarmcns` (`stdio` transport; `readonly` 43 tools / `owner_readonly` 43 tools / `inbox_only` 2 tools / `core` 20 tools / `cos` 84 tools / `full` 86 tools, `8` `cns://` resources) |

*(Lean ecosystem integration recipes also live under [`examples/integrations/`](../../examples/integrations/README.md): [Agent Framework Interop Pack (LangGraph, CrewAI, Google ADK, OpenAI Agents SDK)](../../examples/integrations/agent-frameworks/README.md), [Local Docker/Colima Devcontainer QA Harness](../../examples/integrations/devcontainer-qa/README.md), [Factory & Google Jules](../../examples/integrations/factory-and-jules.md), [Repomix, DeepWiki & LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md), [Alook & Discord Software Factory](../../examples/integrations/alook-and-discord-factory.md), and [The Harness / Ghost Bot & ACP](../../examples/integrations/the-harness-and-acp.md).)*

### Automatic `PreInvocation` Live Directive Push (Antigravity)

When running multi-agent or cross-session Metaswarms, a coordinator can receive a high-priority owner or peer directive on `.cns-board/messages.jsonl` mid-session. The Antigravity plugin ships an automatic `PreInvocation` hook (`plugins/antigravity-swarmcns/hooks.json` -> `hooks/cns_board_poll.py`) that runs on every turn:

- **Zero-overhead & fail-open:** Pure Python 3 stdlib only (no PyYAML, no network, no subprocesses, `<15ms`). Non-EOS workspaces or errors immediately return `{}` with exit code `0`.
- **Worktree-aware:** Resolves `.cns-board/messages.jsonl` directly or through `.git` (`gitdir:` -> `commondir`) so linked `git worktree` sessions see the primary checkout's board automatically.
- **Per-conversation deduplication:** Reads `.cns-board/cursors.json` for `coordinator` and tracks seen message IDs in `$PLUGIN_DATA` (bounded to the last 200 IDs per `conversationId`) so the same directive is never injected twice in one chat.
- **Actionable injection:** Surfaces unread `directive` or `high`/`critical` messages addressed to `coordinator`, `@all`, or active epics (`epic:...` / `EPIC_...`) via `injectSteps[].systemMessage`, with exact reply and `--up-to` acknowledgment commands:

```sh
# Reply to an injected directive and advance the coordinator cursor safely without swallowing newer messages
python3 cns/epic.py board post --from coordinator --kind answer --reply-to <MSG-ID> --message "<response>"
python3 cns/epic.py board ack --agent coordinator --up-to <MSG-ID>
```

### `github_bridge` Module Internals & `epic.py gh` Subcommands

Enabling `github_bridge` copies [modules/github_bridge/](../../modules/github_bridge/bridge.py) into `cns/modules/github_bridge/`, adds `github_bridge` to `modules:` in `cns/cns_repo_config.yaml`, registers the `epic.py gh` subcommand family, adds duplicate-link checks to `epic.py validate`, and populates `snapshot["modules"]["github_bridge"]` in the Dashboard. All `github_bridge` CLI commands are **100% offline-deterministic** (pure Python 3.10+ stdlib + `PyYAML` with zero network calls in core), accepting GitHub JSON payloads via `--from-file` or `--stdin`.

1. **`epic.py gh import-issue` — Map a GitHub Issue Into an SwarmCNS Card:** Deterministically converts a GitHub Issue JSON object into an SwarmCNS `todo` card with `external_refs`, sanitized `<untrusted_external>` fencing, `created_by: external-github-issue`, and automatic stage/severity inference:
   - **Stage inference:** Labels matching `bug`, `bug:*`, `bug/*`, `type:bug`, or `kind/bug` default to `BUG`; all other issues default to `S1` unless `--stage` overrides it.
   - **Severity inference:** Labels matching `p0`/`critical`/`blocker` → `P0`, `p1`/`high` → `P1`, `p2`/`medium` → `P2`, `p3`/`low` → `P3`.
   - **Idempotent URL deduplication:** Re-importing an already-linked issue `html_url` updates tags, `external_refs`, and the fenced issue body without creating a duplicate card.
2. **`epic.py gh format-pr-comment` — Render PR Verification Receipts:** Generates an idempotent Markdown summary table (`<!-- eos-pr-summary -->`) listing each referenced card's title, status, parsed `epic.py verify` receipt statuses (`PASS`/`FAIL` + exit code), and recorded SHA-256 `evidence_hashes`.
3. **`epic.py gh sync-plan` — Read-Only Drift Diff:** Compares a JSON array of GitHub Issues (or `{"issues": [...]}`) against existing epic cards without modifying any files, grouping issues into `to_create`, `already_linked`, `closed_in_eos_open_in_gh`, `closed_in_gh_open_in_eos`, and `skipped_closed_unlinked`.
4. **`epic.py check-pr` / `gh check-pr` & 5-Line `Verified by SwarmCNS` GitHub Proof Gate (PRs & Direct Pushes):** Verify every PR and direct push to `main` against linked SwarmCNS cards, `owns_paths` vs. non-bypassable `security.protected_paths`, SHA-256 `verify-*.log` receipts, post-verify `Git HEAD` drift, optional commit signatures (`require_signed_commits`), and optional `Writer != Auditor` sign-off (`framework/cns_proof.py`). In GitHub Actions, drop in the 5-line reusable workflow ([examples/ci/cns-pr-proof.yml](../../examples/ci/cns-pr-proof.yml) covering both `pull_request` and direct `push` to `main`, calling `swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v2` and `actions/cns-proof-check/action.yml`) plus the safe two-stage `workflow_run` fork-PR commenter ([examples/ci/cns-pr-proof-fork-comment.yml](../../examples/ci/cns-pr-proof-fork-comment.yml)). `cns init` also prints a copy-ready live `README.md` `Verified by SwarmCNS` badge wired to your `cns-pr-proof.yml` workflow status. Doctor `DOC-13` audits `.github/workflows/*.yml` for shallow checkouts (`fetch-depth: 0` missing), unsafe `pull_request_target` + head checkouts, unresolved self-referenced tags, and inline `${{ github.event.* }}` shell interpolation.

5. **`epic.py gh work-issue` & Outside-Contributor Fork Mode (`examples/ci/cns-fork-coordinator.yml`, `ForkContributorClaimGateMatrix.lean`):** Turnkey command `epic.py gh work-issue <N>` imports an issue (from `--issue-json` or live GitHub API when `--owner-repo` is passed), claims the generated card with optional `--worktree`, and emits a ready-to-paste Draft PR Proof Packet body (`--draft-pr-body-out`). Passing `--fork` enforces `evaluate_fork_contributor_claim_gate()` (proved across `128` states in `ForkContributorClaimGateMatrix.lean`): requiring maintainer approval labels (`eos:approved`/`eos:ready`), capping active claims per contributor (`--max-claims`), and blocking protected-path claims from untrusted forks. The accompanying [`cns-fork-coordinator.yml`](../../examples/ci/cns-fork-coordinator.yml) template runs Stage 1b `pull_request_target` strictly on the trusted default branch—never checking out `pull_request.head`—and relies on `workflow_run` for sanitized fork PR comments.
6. **Optional Remote Git CAS Leases (`framework/cns_remote_leases.py`, `epic.py lease`, `RemoteCasLeaseGateMatrix.lean`, `CnsRemoteCasLease.tla`):** Disabled by default (`leases.remote_enabled: false`) so local-first workflows need zero remote pushes. Multi-machine teams that opt in can coordinate exclusive card leases under `refs/eos/leases/<epic>/<card>` via atomic `git push --force-with-lease` with strictly monotonic positive `fencing_token` counters, holder+token validation on `renew`/`release`/`verify`, and human-only `revoke` (`--actor-kind human --reason "..."`).

```sh
# Acquire, verify, renew, release, or human-revoke an optional remote Git CAS lease
python3 cns/epic.py lease acquire S1-01 --epic specs/EPIC_001_APP --holder worker-mac-1 --ttl 1800
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py lease verify S1-01 --epic specs/EPIC_001_APP --holder worker-mac-1 --fencing-token 1
python3 cns/epic.py lease release S1-01 --epic specs/EPIC_001_APP --holder worker-mac-1 --fencing-token 1
python3 cns/epic.py lease revoke S1-01 --epic specs/EPIC_001_APP --actor owner --actor-kind human --reason "Stale remote worker"
```

| Subcommand | Input Flags | Optional Flags | Mutates Disk? |
| :--- | :--- | :--- | :---: |
| `epic.py gh import-issue` | `--epic <DIR>`, (`--from-file <JSON>` \| `--stdin`) | `--stage <STAGE>`, `--dry-run`, `--json` | Yes *(unless `--dry-run`)* |
| `epic.py gh work-issue` | `<ISSUE_NUM>` | `--epic <DIR>`, `--fork`, `--contributor`, `--worktree`, `--issue-json`, `--owner-repo`, `--draft-pr-body-out`, `--dry-run`, `--json` | Yes *(unless `--dry-run`)* |
| `epic.py gh format-pr-comment` | `--epic <DIR>`, `--cards <ID1,ID2,...>` | `--json` | No |
| `epic.py gh sync-plan` | `--epic <DIR>`, (`--from-file <JSON>` \| `--stdin`) | `--json` | No |
| `epic.py gh check-pr` *(or core `epic.py check-pr`)* | `--base <REF>`, `--head <REF>` *(or `--diff-file` / `--stdin`)* | `--cards`, `--auto-discover`, `--strict`, `--strict-scope`, `--require-cross-model`, `--format md\|json\|check-run`, `--json-out` | No |
| `epic.py lease` (`acquire`\|`renew`\|`release`\|`revoke`\|`status`\|`verify`) | `<CARD_ID>` | `--epic <DIR>`, `--holder`, `--fencing-token`, `--ttl`, `--remote`, `--actor`, `--actor-kind`, `--reason`, `--json` | Remote ref only |

### Two-Way GitHub Actions Workflow Jobs, Security & Concurrency

#### Workflow Jobs (`cns-github-bridge.yml`)

1. **`issue-bridge` (`issues: [labeled, closed]`):**
   - When an issue receives an allowed trigger label (`CNS_BRIDGE_LABELS`: `eos,bug,tracked-by-eos`), runs `epic.py gh import-issue --stdin --json` and commits/pushes the resulting card as `github-actions[bot]`.
   - When an issue closes, runs read-only `epic.py gh sync-plan` and prints any SwarmCNS cards still open for that issue in the GitHub Actions job summary (`GITHUB_STEP_SUMMARY`).
2. **`pr-summary` (`pull_request: [opened, synchronize, reopened]`):**
   - Scans the PR title, body, and head branch name for SwarmCNS card IDs matching `[A-Z][A-Z0-9]*-\d+`.
   - Calls `epic.py gh format-pr-comment` for every matching epic and creates or updates a single `github-actions[bot]` comment keyed by `<!-- eos-pr-summary -->` — never spamming multiple duplicate comments across commits.

#### Security, Concurrency & Idempotency Guarantees

- **Strict job-scoped permissions:** `cns-github-bridge.yml` sets top-level `permissions: {}`. `issue-bridge` receives only `contents: write` and `issues: read`, while `pr-summary` receives only `contents: read` and `pull-requests: write` (never `contents: write` on pull requests).
- **Serialized concurrency (`cancel-in-progress: false`):** `issue-bridge` serializes per branch so simultaneous issue labels never collide on next card IDs or `git push`, and `pr-summary` serializes per PR number so concurrent pushes cleanly upsert one comment.
- **No shell injection from issue or PR text:** GitHub payloads flow strictly via `env:` (`toJson(github.event.issue)` / `toJson(github.event.pull_request)`), and imported issue bodies are sanitized and fenced inside `<untrusted_external source="github-issue" ...>` with SwarmCNS reserved headings neutralized.
- **Explicit duplicate guard in `epic.py validate`:** Enabling `github_bridge` causes `epic.py validate` to warn if two open SwarmCNS cards ever reference the same GitHub Issue URL.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Webhooks, Automation Bridges & Mobile Relay Handbook](WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md)** — Outbound signed webhooks (`epic.py notify`), inbound `cns-intake`, Zapier/IFTTT/n8n, and mobile approval relays.
- **[Quality Gates, Remote Leases & Fork Mode Handbook](QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)** — Turnkey `epic.py gh work-issue`, `cns-fork-coordinator.yml`, `PreToolUse` card guard (`cns_card_guard.py`), and `plan_gate`/`qa_gate`.
- **[Composable Workflows, Teams, Personas & Panels Handbook](WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)** — `/cns-panel`, `/cns-flow`, `13` opt-in specialist personas, and `5` named agent teams.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — Complete MCP tool matrix, profiles (`readonly`/`cos`/`full`), `8` `cns://` resources, `--client` presets, and CoS prompts.
- **[Installation & Upgrade Guide](../INSTALLATION.md)** — Global Trusted CLI setup, `.gitignore` rules, and CI validation templates.
- **[Agent Terminal Permissions](../AGENT_PERMISSIONS.md)** — Defensive Allow/Deny presets for Antigravity, Claude Code, Codex, Grok Build, and Grok Bot.
- **[GitHub Actions CI Templates](../../examples/ci/README.md)** — Overview of `cns-validate.yml`, `cns-pr-proof.yml`, `cns-pr-proof-fork-comment.yml`, `cns-ci-bug-intake.yml`, `cns-intake.yml`, and `cns-github-bridge.yml` (with automated `.github/workflows/release.yml` maintaining the floating `@v1` tag for the 5-line PR Proof workflow).

[↑ Back to Top](#table-of-contents)
