# SwarmCNS™ Quick Start (2 Minutes — `v2.5.2`)

> [!TIP]
> **🌐 Front-Door Languages (8):** 🇺🇸 **English** · 🇨🇳 [简体中文](docs/i18n/QUICKSTART.zh-CN.md) · 🇯🇵 [日本語](docs/i18n/QUICKSTART.ja.md) · 🇰🇷 [한국어](docs/i18n/QUICKSTART.ko.md) · 🇪🇸 [Español](docs/i18n/QUICKSTART.es.md) · 🇧🇷 [Português](docs/i18n/QUICKSTART.pt-BR.md) · 🇩🇪 [Deutsch](docs/i18n/QUICKSTART.de.md) · 🇫🇷 [Français](docs/i18n/QUICKSTART.fr.md)
>
> *These 8 pages are the multilingual front door for getting started quickly — the interactive **SwarmCNS Dashboard UI** itself supports **14 languages** (including Arabic & Hebrew RTL) via **Settings → Language**.*

> **SwarmCNS (CNS) is the Central Nervous System for AI agent swarms — like a CMS, for agents.**
> **Say *"card this in your CNS"* or run `cns` / `scns` / `swarmcns` (`cns ui` launches the live Dashboard) across any IDE or chat.**

**Supercharge the AI coding agents you already pay for in under two minutes — with zero cloud server, zero database, and zero mandatory API keys.** Your coding models and IDEs are the **brains**; **SwarmCNS (CNS)** (`pip install swarmcns`, CLI: `cns` / `scns` / `swarmcns`) connects them in plain Git files inside your repository, giving isolated agents across chats, IDEs, and machines shared memory, `$0` local reflexes, collision-proof coordination, and safety homeostasis. **Lightweight core by default — start with `cns init --profile light` or `full`, and add Cross-Model Verification (`Writer != Auditor`), personas, teams, composable workflows, panels, gates, and model routing only when you opt in.** This guide is for both first-time evaluators trying the bundled showcase and engineers setting up any of SwarmCNS's workflows (see [CHANGELOG.md](CHANGELOG.md#252--2026-12-18) for `v2.5.2` release notes).

> **Prerequisite:** Your project must be a **Git repository** (`git init`) running **Python 3.10+** with `PyYAML` on macOS or Linux.
>
> **Stay updated (opt-in, zero telemetry):** [Register your install & join the mailing list](https://updates.swarmcns.ai) (or subscribe to the [Announcements Atom feed](https://updates.swarmcns.ai/feed.atom)). You can also access registration anytime in the Dashboard under **Settings → General**.

## Table of Contents

1. [Option A: Automated Setup With Your Coding Agent (Recommended)](#1-option-a-automated-setup-with-your-coding-agent-recommended)
2. [Option B: Manual Setup & Install Options](#2-option-b-manual-setup--install-options)
3. [Core Day-1 Workflow](#3-core-day-1-workflow)
4. [Try the Bundled Showcase & Safe Upgrades](#4-try-the-bundled-showcase--safe-upgrades)
5. [Quick-Start Runbooks (All 8 Major Workflows)](#5-quick-start-runbooks-all-8-major-workflows)
6. [CLI Cheat Sheet](#6-cli-cheat-sheet)

---

## 1. Option A: Automated Setup With Your Coding Agent (Recommended)

Choose your comfort level — from a **100% reversible dry run** on an isolated copy of your repo to a full setup in a **new** or **existing** repository. Open **any** AI coding agent (**Antigravity, Claude Code, Codex, Grok Build (formerly Cursor), Windsurf, or Gemini CLI**) inside your Git repository and paste one line:

### Zero-Risk Dry Run on Your Own Repo *(100% Reversible)*

Clones your repo into an isolated sibling folder (`../<repo>-eos-trial`), wires the full working `cns/` runtime and repo-local agent rules inside that trial copy, launches the live Dashboard on *your* real codebase, and **never modifies your original repo, `main` branch, or global IDE files** (full playbook: **[instructions/DRY_RUN_PROMPT.md](instructions/DRY_RUN_PROMPT.md)**):

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

When you finish exploring, either promote the trial into your real repo in one step or delete `../<repo>-eos-trial` to leave zero trace.

### Install Into Your Repo *(New Repo, Existing Repo, or Upgrade)*

Reads **[instructions/GET_STARTED_PROMPT.md](instructions/GET_STARTED_PROMPT.md)**, audits rule conflicts (`check-rules` / `doctor`) before changing a single file, asks for your approval on the tailored setup plan, wraps appended rules inside reversible `<!-- cns:start --> ... <!-- cns:end -->` markers (clean single-commit install), verifies everything, reminds you to start/restart your Dashboard server, and ends with an interactive 5-option next-steps menu:

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ Back to Top](#table-of-contents)

---

## 2. Option B: Manual Setup & Install Options

Every install copies the **full SwarmCNS runtime** (`cns/`), agent rules (`CNS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`), templates, blueprints, and Dashboard assets without ever overwriting your existing `AGENTS.md` or copying SwarmCNS's own `specs/` or `examples/`:

| Install Command | What It Installs | Best For |
| :--- | :--- | :--- |
| Plain install (`--destination <repo>`) | Full SwarmCNS runtime, rules, templates, blueprints, and Dashboard (no sample cards) | Existing repos or teams ready to scaffold real epics |
| `10-second cns init` (`uvx swarmcns init [--profile light\|full]`) | Safe read-only repo X-Ray (`--scan-todos` opt-in, multi-language profiler hints), `--profile light` (minimal core; reversible `cns upgrade-profile`) or `--profile full`, reversible `<!-- cns:start -->` markers across 13 detected clients (including Gemini CLI), strict `[y/N]` opt-in background service consent, `--trial`, `--uninstall` | Fastest zero-config onboarding from PyPI / `uvx` |
| Starter install (`--with-starter`) | Full SwarmCNS runtime + a 4-card sample onboarding epic (`specs/EPIC_000_CNS`) and starter `specs/CNS_HOME.md` | First-time exploration or brand-new sandbox repos |
| Domain modules (`--with-module <name>`) | Repeatable opt-in modules: `autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers` | Specialized Autopilot dispatch, research, GitHub Issues/PR sync, Jira/Linear/Trello/Notion/CRM/Sentry/CI working sets, proof, release, or ops workflows |
| Global Trusted CLI (`scripts/install_global.py`) | Read-only `~/.cns/trusted/` + `~/.cns/bin/cns` launcher | Multi-Repo Portfolio mode & zero-trust verification of external repos |
| PyPI CLI Package (`pip install swarmcns`) | Standalone `cns` and `cns-mcp` (defaulting to compact `core` 20-tool profile; pass `--profile cos` or `full`) commands on `PATH` with zero-trust import isolation | Instant CLI, MCP server (`uvx` / `cns-mcp`), `$0` `cns sim-lab`, and Hermes / MCP Registry clients |
| IDE Plugin Bundle (`scripts/install_plugin.py`) | Antigravity plugin (`~/.gemini/config/plugins/cns/`), native zero-dep OpenCode TS hooks (`plugins/cns.ts`), or Claude/Cursor/Codex/Cline/Roo/Zed/Goose/Amp snippets (`--target all --upgrade` refreshes installed IDEs) | 1-command MCP (`cos` `84` tools / `core` `20` tools), lifecycle card-guard & live board hooks (Antigravity, Claude Code, OpenCode), `17` native `/cns*` slash commands + `18` skills & lean pointer rule |

```sh
# 10-second onboarding via uvx (preview read-only X-Ray first with --dry-run; --profile light for minimal core)
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# Upgrade a light profile to full later (dry-run by default; --apply saves a 0o600 backup)
cns upgrade-profile full --apply

# Plain install — full SwarmCNS runtime, no sample epic (recommended for existing repos)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Starter install — full SwarmCNS runtime + 4-card onboarding example epic (specs/EPIC_000_CNS)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Optional domain modules (repeatable)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# Optional Global Trusted CLI (~/.cns/bin/cns) for Portfolio mode & external repo verification
python3 /path/to/swarmcns/scripts/install_global.py
```

Add SwarmCNS's local generated directories and lockfiles to your repository's `.gitignore` (or run `python3 cns/epic.py doctor --fix-gitignore`) so ephemeral board state never pollutes commits:

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

Next, follow **Section 1 (Localization Checklist)** inside `cns/CNS_AGENT_RULES.md` and merge `AGENTS.cns.example.md` into your tool's instruction file (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc`), then run `python3 cns/epic.py check-rules --strict` to verify zero rule conflicts. Configure smooth Allow/Deny terminal presets (and optional local Grok Bot access) via [Agent Permissions](docs/AGENT_PERMISSIONS.md), and see the [Installation Guide](docs/INSTALLATION.md) for full configuration details.

[↑ Back to Top](#table-of-contents)

---

## 3. Core Day-1 Workflow

You don't need to type low-level `claim`, `comment`, or `release` commands by hand — your coding agents run those automatically once `CNS_AGENT_RULES.md` is wired into your tool. A human's real Day-1 loop is just four steps:

1. **Install SwarmCNS & wire your agent rules:** Use **Option A (1 Prompt)** above, or run the manual installer in Section 2, add the `.gitignore` lines, point your tool's instruction file (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc`) at `cns/CNS_AGENT_RULES.md`, and optionally configure terminal allowlists via the [Agent Permissions Guide](docs/AGENT_PERMISSIONS.md). *(Overlap locks: overlapping `owns_paths` on the same working tree **hard-refuse by default**; across separate `git worktree`s they emit an advisory warning in both CLI `stderr`/`--json` and MCP `cns_claim` JSON — set `strict_path_locks: true` in `cns/cns_repo_config.yaml` or pass `--strict-paths` to hard-refuse overlaps across separate worktrees too.)*
2. **Adopt an existing repo — or plan a new project with your agent:**
   - **Existing repository:** Paste [instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md) into your coding agent so it reads your existing PRDs, roadmap, and codebase and organizes active work into SwarmCNS epics cleanly without renaming existing docs ([Adopting an Existing Repo Handbook](docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **New project:** Describe what you are building and have your coding agent write your first epic, specs, and work cards — invoking a **Crucible** (parallel specialist architecture/security review) or SwarmCNS's built-in `hardened-epic` blueprint whenever a design carries high stakes ([Best Practices & Crucibles Handbook](docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
3. **Open the live Dashboard:** Launch the local writable Dashboard (or Multi-Repo Portfolio mode via `~/.cns/bin/cns` after running `scripts/install_global.py`) to review your plan, drag-prioritize the Kanban queue, switch between **14 languages (including full RTL for Arabic and Hebrew)** in **Settings**, pop any tab out into a multi-monitor window with **`↗ Pop Out`**, and approve open decisions:

```sh
# Single repository Dashboard (loopback 127.0.0.1 only)
python3 cns/epic.py site serve --writable --port 8765

# Multi-Repo Portfolio Dashboard (requires scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **Start your coding agent or parallel agents:** Tell your coding agent — or start a parallel multi-agent task (such as Claude Code / Codex / Cursor subagents, Antigravity `/swarm`, or a multi-IDE Metaswarm) — to execute ready work from `specs/CNS_HOME.md`. Your agents automatically claim cards, declare file scopes, post board updates, hash evidence, and run strict validation behind the scenes — and you can search past work anytime with `cns recall` or smoke-test the engine with `$0` `cns sim-lab`.

Want to inspect the exact CLI commands your agents run — or invoke power-user controls directly? Jump to **[6. CLI Cheat Sheet](#6-cli-cheat-sheet)** below, or read the [User Guide](docs/USER_GUIDE.md) and [SwarmCNS Vocabulary](docs/VOCABULARY.md).

[↑ Back to Top](#table-of-contents)

---

## 4. Try the Bundled Showcase & Safe Upgrades

Before changing your own repository, you can run SwarmCNS's test suite and explore the synthetic 16-epic **Demo Project** directly inside your SwarmCNS checkout. The local Dashboard binds strictly to loopback (`127.0.0.1`) and stays read-only by default:

```sh
# 1. Create a virtual environment and run the offline test suite
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. Verify Demo Project evidence freshness and launch the read-only Dashboard
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Optional: launch with the writable Human Control Plane enabled
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

Adding `--writable` unlocks drag-to-prioritize Kanban ordering, universal card actions, and claimed-card immutability locks (`HTTP 409`). For a click-by-click tour plus the 30-second multi-IDE Collision Lab, see the [Demo Project & Collision Lab Handbook](docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).

To upgrade an existing installation during a quiet window (when no agent is actively mutating `_cns/`), pull the latest SwarmCNS and run the fast single-command upgrader:

```sh
# 1. Pull the latest SwarmCNS release (or `pip install -U swarmcns` if installed from PyPI)
git -C /path/to/swarmcns pull

# 2. Upgrade framework code, assets, rules, quick doctor & repo-scoped 7-day FinOps telemetry
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Refresh the Global Trusted CLI and installed IDE plugins
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Restart your local Dashboard to pick up the upgraded UI & 1-click "Import IDE Costs" button
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

The upgrader verifies `cns/CNS_MANIFEST.json` against local modifications and active `in_progress` claims (blocking unsafe overwrites unless `--force` is passed), runs the fast `--no-epics` **Post-Upgrade Doctor**, and refreshes repo-scoped FinOps usage telemetry automatically (`--no-ingest` to skip; run `python3 cns/epic.py doctor` anytime for full epic-by-epic validation).

| Updated by `--upgrade` | Strictly Preserved by `--upgrade` |
| :--- | :--- |
| Framework runtime (`cns/*.py`) and templates | `cns/cns_repo_config.yaml` and `cns/cns_local_streams.yaml` |
| Dashboard static assets (`cns/site_assets/`) | `cns/ENV_PREFIX` and custom `cns/footers/` |
| `cns/CNS_AGENT_RULES.md` and `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | Existing `AGENTS.md`, `CLAUDE.md`, and all `_cns/` cards/decisions |

[↑ Back to Top](#table-of-contents)

---

## 5. Quick-Start Runbooks (All 8 Major Workflows)

Pick the copy-ready runbook that matches how you work today. Every workflow runs offline on Git-versioned Markdown and YAML using only Python 3.10+ stdlib and `PyYAML`.

### Choose Your Autonomy Level (Levels 0–5)

| Level | Mode | Primary Command / Entry Point | Safety Guardrails |
| :--- | :--- | :--- | :--- |
| **0** | **Solo Git Memory** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Zero ceremony, POSIX `flock`, SHA-256 verification receipts |
| **1** | **Guided Next-Card Loop** | `/cns-next` | Precedence checks, `owns_paths` lock, strict `verify` |
| **2** | **Swarms, Teams, Panels & Workflows** | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Disjoint `owns_paths` locks, `can_edit_code: false` personas, `awaiting: human` shields |
| **3** | **Autopilot Canary** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Isolated Git worktree, Canary wave-1 lock, `basic` profile, `<= 5s` kill-switch |
| **4** | **Bounded Multi-Wave Autopilot** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red spend caps, monotonic `3A` self-heal, Cross-Model `@verifier` |
| **5** | **Reflex Continuous Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` Constitution, 3-Choice Policy Studio, `DEC-*` blocking, Causal Rollback |

### Runbook 1 — Solo Coding (1 Repo, Zero Ceremony)

Solo mode runs with zero security ceremony, zero invites, and zero container overhead while still enforcing POSIX `flock` locks, append-only decisions, and hash-bound evidence freshness.

```sh
# 1. Install SwarmCNS + starter epic once
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. Run the local writable Dashboard (loopback 127.0.0.1 only)
python3 cns/epic.py site serve --writable --port 8765

# 3. Pick the next card, claim it, release when done, checkpoint, and verify freshness
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### Runbook 2 — Local Multi-IDE Swarm / Metaswarm (Same Machine, Zero Invites)

Run Antigravity `/swarm`, Claude Code, Codex, and Grok Build (Cursor) simultaneously against one repository with zero invites. Coordinators run `epic.py claim` on the primary checkout *before* dispatching isolated worker branches or worktrees so live locks and the Dashboard Subway Map update in real time, and optional Interactive Program Orchestrators (`--role program-lead`) can steer live swarms directly by epic with zero-token reactive wakeup ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Program Orchestrator Handbook](docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Atomically reserve not-yet-created paths, then claim cards before dispatching workers
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. Coordinate across IDEs/chats, steer live epics directly, watch reactively, or signal sentinels
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### Runbook 3 — Distributed / Community Team Swarm + Embeddable Portal

Solo repositories and the `team.leader` keep zero friction. When joining an external `multi_user` Metaswarm or accepting outside community contributors, SwarmCNS verifies repository integrity from an out-of-repo read-only CLI (`~/.cns/bin/cns`), enforces container sandboxing, caps daily spend, and exports allowlist-only public status widgets ([Security Model](SECURITY.md) · [Community Swarm Portal Handbook](docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).

```sh
# 1. Install the Global Trusted CLI once from official swarmcns/swarmcns (~/.cns/bin/cns)
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verify any external checkout BEFORE opening it in an AI IDE
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Join via Leader invite (enables require_sandbox: true & conservative quotas) and work sandboxed
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. Community contributor applications (opt-in) and allowlist-only zero-PII embed portal
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

Native **Cloud Agents** (Cognition Devin, OpenHands, Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) and **Elastic Cloud Docker / GPU Metaswarm Worker Nodes** are detected automatically via root-owned container markers ([Cloud Workers & Sandbox Handbook](docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Sandbox Examples](examples/zero-trust-sandbox/README.md)).

### Runbook 4 — Lean 4 Proof Swarm (`--with-module lean`)

Scale 5–100+ agents across a Lean 4 formalization campaign with frozen `*Defs.lean` and `*Stmt.lean` interfaces, 2-stage proof/audit cards, and automated `#print axioms` soundness checks ([Lean 4 Proof Swarms Handbook](docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [Modules Overview](modules/README.md)).

```sh
# Install the optional lean module, scaffold a campaign blueprint, and sync proof cards
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### Runbook 5 — Generalized AutoResearch / Eval Ratchet (`--with-module experiments`)

Run Karpathy-style mechanical-oracle optimization loops (`greedy` or top-$k$ `beam`) with a SHA-256 locked evaluation script, non-destructive discard restoration, and an append-only leaderboard in `_cns/experiments/ledger.jsonl` ([Experiments & AutoResearch Handbook](docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).

```sh
# Install the optional experiments module, apply the autoresearch blueprint, and run an eval wave
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### Runbook 6 — Metaswarm Master Orchestrator / Chief of Staff & Alert Bridges

Connect **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp**, or custom MCP agents (**Factory**, **Jules**, **LangGraph**, **CrewAI**, **Google ADK**, **OpenAI Agents SDK**, **PydanticAI** — see [Agent Framework Recipes](examples/integrations/agent-frameworks/README.md)) over local `stdio` JSON-RPC 2.0 (`16` `--client` presets). Monitor multiple repositories in Portfolio mode and steer swarms with monotonic policy ceilings and real-time alerts ([Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Master Orchestrator Handbook](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Generate user-level MCP config (never commit a repo-local .mcp.json)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. Outer-loop Master Orchestrator (watchdog tick, worktree conflict adjudication, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. Multi-Repo Portfolio Dashboard + opt-in Browser Desktop Alerts (🔔 Alerts)
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| MCP Profile | Tool Count | Capabilities & Safety Boundaries |
| :--- | :--- | :--- |
| **`core`** *(cns-mcp default)* | `20` tools | Compact default `cns-mcp` profile (`8` read + `2` intake [`cns_intake_add`, `cns_intake_resolve`] + `8` CoS write [`cns_card_status`, `cns_card_archive`] + `2` claim/release); pass `--profile cos` or `--profile full` for the complete toolset. |
| **`readonly`** | `43` tools | Status, cross-epic preflight coherence (`cns_preflight_check`), next-batch triage (`cns_next_batch`), background chain status (`cns_chain_status`), follow-on ledger (`cns_followon_list`), local strategy digest (`cns_strategy_digest`), ambient peer inspection (`cns_ambient_status`), OpenAPI spec listing (`cns_openapi_list`), upstream drift radar (`cns_upstream_status`), one-call Autopilot digests (`cns_autopilot_report`), ready queue, card reads, `O(N)` GraphRAG recall (`cns_recall_related`), backlog hygiene, bulk & self-housekeeping dry-run previews (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), personas/teams/workflows inspection (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), model router & skill catalog status (`cns_models_status`, `cns_skills_catalog_search`), cross-repo status (`cns_cross_repo_status`), `L0..L4` check (`cns_mandate_check_change`), Autopilot/Reflex/Skills status, PR Proof Gate (`cns_check_pr_proof`), linked worktree inspection, FinOps leaderboard, dirty worktree diffs, search, board snapshot, trust/usage checks, rule/sentinel/orchestrator ticks, webhook status, PII-redacted `cns_ops_due`, and `8` privacy-filtered `cns://` resources. |
| **`owner_readonly`** | `43` tools | Same `43` read-only tools plus owner-authorized private-stream read access for remote personal assistants over loopback HTTP MCP (`cns mcp serve --transport http`). |
| **`inbox_only`** | `2` tools | Blind intake drop (`cns_intake_add`) plus strictly creator-scoped reply closure (`cns_intake_resolve`) for external email bridges, `support@swarmcns.ai` back office, Workspace Gemini flows, and social/Slack/Discord bots; denies all `read`, `cos_write`, `execution_claim`, and `resources/list` access. |
| **`cos`** *(plugin preset)* | `84` tools | Adds quarantined intake & closure (`cns_intake_add`, `cns_intake_resolve`), follow-on creation & triage (`cns_followon_add`, `cns_followon_resolve`), card status transitions (`cns_card_status`), ambient conflict Answer-Anywhere resolution (`cns_ambient_conflict_resolve`), governed OpenAPI calls (`cns_openapi_call`), quarantined external skill proposals (`cns_skills_propose_external`), cards/bugs/comments, atomic backlog promotion (`cns_promote_card`), opt-in `$0` self-housekeeping (`cns_housekeep_run`), worktree GC (`cns_worktree_gc`), archive-before-reset rewind (`cns_rewind_card`), reversible card archive/trash (`cns_card_archive`/`unarchive`/`trash`/`restore`), `<= 5s` global kill-switch (`cns_kill_switch_trigger`), policy proposals, `DEC-*` resolution, `wait-human`, `$0` reply drafts & email actions, Owner Inbox directives, Board posts, Pause/Resume, sentinels, conflict adjudication, Skeptic QA, and checkpoints. |
| **`full`** | `86` tools | Adds `cns_claim` and `cns_release`; typed `effect_class` & `outcome_state` metadata with all safety, constitutional, and quota gates enforced and `HUMAN_ONLY_ESCAPE_TOOLS` denied across all `6` profiles. |

- **Strict Non-Autopilot Zero-Tax Default + Opt-In Governance:** SwarmCNS adds zero governance friction or `DOC-19` noise until you opt in with `/cns-govern` or `cns/mandates.yaml` (backed by the agent-immutable `Layer 0.5` Default SwarmCNS AI Constitution, 9 mandate templates, 8 monotonic dials, and Causal Decision Rollback). See the [Autonomous Project Lifecycle Handbook](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md).

> [!TIP]
> **Smart 3-Tier Model Routing (Before Enabling Continuous Autopilot):** Always your choice — to keep continuous unattended runs fast and affordable without sacrificing architecture or verification quality, pair three tiers:
> 1. **`$0` Deterministic Layer:** Use `cns reflex` and `wake_on:` triggers for polling, triage, and event filtering (`$0` LLM tokens).
> 2. **Local or Cost-Optimized Hosted Models for Continuous Loops:** Consider routing long unattended `cns dispatch` Autopilot loops to locally hosted models (**Ollama**, **LM Studio**, **vLLM**) or low-cost hosted models (**DeepSeek**, **OpenRouter** Flash/mini) rather than expensive frontier models.
> 3. **Frontier Models for High-Leverage Judgment:** Reserve frontier models for architecture (`/cns-design`), complex multi-file debugging, and independent cross-model `@verifier` audits (`Writer != Auditor`). See [Autopilot, Reflexes, Skills & ACP Handbook](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md).

- **Real-time alerts:** Click **`🔔 Alerts`** in the Dashboard header for browser desktop notifications on new decisions, sentinels, pauses, and 100% epic completions. Pair OpenClaw chat relays (Telegram, WhatsApp, Slack, Discord) or scheduled email digests with `cos_daily_briefing` and `cns_ops_due`.

### Runbook 7 — Demo Project, Advanced Test Lab & 30-Second Collision Lab

Explore the 16-epic **Demo Project**, inspect built-in card templates and loop blueprints, run the `$0` 8-suite **Advanced Test Lab** & 20–50 agent scale benchmark ([examples/advanced-test-lab/](examples/advanced-test-lab/README.md)), stress-test live multi-IDE coordination in a 30-second **Collision Lab**, or run SwarmCNS's static AST and formal verification checks locally ([Verification Report](docs/VERIFICATION.md) · [Formal Verification Handbook](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)).

```sh
# 1. Tour the 16-epic Demo Project and inspect 28 card templates / 9 mandate templates / 24 loop blueprints (19 engineering + 5 vertical) / 4 starter workflows / 5 teams / 13 optional personas
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. Spin up a disposable multi-IDE Collision Lab, 6-process Metaswarm simulator, or $0 Advanced Test Lab + 50-agent scale harness
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. Run <1s static AST ratchets and Lean/TLA+ formal sync checks in the SwarmCNS repo
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### Runbook 8 — Safe Autopilot Trial (`/cns-autopilot`, Status Digests & `$0` Test Lab)

Try **Levels 3–5** safely at `$0` first, inspect status digests with `cns autopilot report`, or launch `/cns-autopilot` with mandatory Pre-Flight Confirmation ([Autopilot & ACP Handbook](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Autonomous Project Lifecycle Handbook](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)):

```sh
# 1. Try all deterministic Autopilot, Breaker, Panel, Team & Workflow suites safely at $0
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. Preview Autopilot eligibility, capability bounds, and status digest in your repo ($0)
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. Opt into 4-Layer Orchestration when needed (13 personas, 5 teams, panels, composable workflows)
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**Next steps:** Browse the [FAQ](docs/FAQ.md) (`112` Q&A), explore the [47 Operational Handbooks](docs/handbooks/README.md) (including [Upstream Drift Radar & Auto-Maintenance](docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md), [External Bots & Automated Streams](docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md), [Workflows, Teams, Personas & Dialectical Panels](docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md), [Quality Gates, Remote Leases & Contributor Fork Mode](docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md), [Breakthrough Discovery & Dialectical Panels](docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md), [Model Routing & API Keys](docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md), [Autonomous Project Lifecycle](docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md), [Community & Support Control Plane](docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md), [Background Services & Auto-Start](docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md), [Git-Native Knowledge Factory](docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md), [Inbox Triage & Email Bridge](docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), [Hot-Path Profiling & Speedup](docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md), [Rigorous Design (`/cns-design`)](docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md), [SRE & Incident Ops](docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md), [Autopilot, Reflexes, Skills & ACP](docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md), [Hybrid Recall, `wake_on:` Triggers, Bake-Offs & Sim-Lab](docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md), [PR Proof Packets & Trust](docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md), [Cross-Model Verification & Skeptic](docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md), [Worktree & `cns rewind`](docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md), [Terminal Control Room & FinOps](docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md), [Power Workflows (`v1.5.0`)](docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md), [Tracker & CRM Bridge](docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md), [CRM & Business Operations](docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md), and [Autonomous Bot Fleet & Company Ops](docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)), or review [Agent Terminal Permissions](docs/AGENT_PERMISSIONS.md), the [Security Model](SECURITY.md) (private support: `support@swarmcns.ai`), and [Architecture Guide](docs/ARCHITECTURE.md). Optionally opt into `cns upstream init` (default OFF) to watch external CLIs, MCP specs, and SDK adapters without noise.

[↑ Back to Top](#table-of-contents)

---

## 6. CLI Cheat Sheet

Your coding agents run most of the card lifecycle commands below automatically once wired to `cns/CNS_AGENT_RULES.md`. Keep this section handy whenever you want to launch Dashboards, steer work directly, run health/security checks, coordinate Metaswarms, or script automations.

### Dashboard, Multi-Repo Portfolio & Public Export

```sh
# Launch read-only or writable local Dashboard (strictly loopback 127.0.0.1)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# Serve multiple repositories in one Multi-Repo Portfolio switcher
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Build a static single-file HTML snapshot, zero-CDN build replay + SVG card, or allowlist-only Public Progress Portal
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### Epic & Card Lifecycle (What Agents Run Automatically)

```sh
# Bootstrap a new epic, recall related history, or inspect what is ready right now
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Create work cards, `< 3s` fast-path private cards, first-class bugs, or renumber offline duplicate IDs
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Atomically claim with declared file ownership (optionally spawning a sibling worktree), comment, rewind, release, promote backlog items, and checkpoint
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### Templates, Blueprints & Owner Inbox

```sh
# Browse and apply built-in card templates (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Browse and stamp atomic multi-card loop blueprints (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, solo-founder, research-desk, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Queue or acknowledge human directives in _cns/OWNER_INBOX.md
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# Drop, email-sync, or triage quarantined INB-* items in Stream #1 Inbox
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# Export, plan, or apply declarative cns_factory.yaml config
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
```

### Metaswarm Board, Reservations, Pause / Resume & Crash Recovery

```sh
# Check live presence, read/search board threads, and post cross-IDE or direct-to-epic messages
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# Atomically reserve not-yet-created epic numbers, card IDs, or file paths
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Emergency Pause / Resume, reactive pause wait, non-destructive board archive & Git sync
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# Single-orchestrator background swarm chains & durable follow-on ledger
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# Inspect stalled locks (read-only), view bounded dirty worktree diffs, or sweep/reclaim crashed locks
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Health Checks, Validation, Rule Linting & Upgrades

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, read-only by default; opt-in --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack), non-destructive Shipped GC, and opt-in Self-Housekeeping
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Strict epic validation, PR Proof Gate, opt-in Plan/QA gates, receipts, evidence freshness, backlog reconciliation, privacy checks, dependency hygiene & rule linter
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py plan-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py preflight --epic specs/EPIC_001_APP --json
python3 cns/epic.py today --json
python3 cns/epic.py find --since 24h
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate devcontainer S1-01 --epic specs/EPIC_001_APP --image python:3.12-slim -- pytest -q
python3 cns/epic.py knowledge coverage --json
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py digest --strategy --days 7 --max-lines 120 --max-tokens 1500
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py stale --backfill
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy posture --json
python3 cns/epic.py audit-public --strict --json
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
python3 cns/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 cns/epic.py check-rules --strict

# 10-second repo onboarding, install/upgrade, or refresh your global trusted CLI (~/.cns/trusted/)
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### Zero-Trust Security, Device Budgets, Sandbox & Team Governance

```sh
# Verify any external repo from your read-only Global Trusted CLI BEFORE opening it in an AI IDE
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# Inspect trust policy, device hardware profile, live Terminal Control Room, FinOps leaderboard & ingestion, and Docker sandbox
~/.cns/bin/cns trust status --repo /path/to/external-repo
~/.cns/bin/cns device detect
python3 cns/epic.py top --once --json
python3 cns/epic.py top --portfolio --once --plain
~/.cns/bin/cns usage show --repo /path/to/your-repo
~/.cns/bin/cns usage show --card S1-01 --repo /path/to/your-repo
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 cns/epic.py usage leaderboard --share-card
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns sandbox status --repo /path/to/external-repo
~/.cns/bin/cns sandbox reviewer --dry-run --repo /path/to/external-repo
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py lease acquire S1-01 --epic specs/EPIC_001_APP --holder agent-1

# Multi-user invites, contributor applications, and member management
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Native MCP Server, Master Orchestrator & Optional Modules

```sh
# Print least-privilege MCP config for Claude, Antigravity, Cursor, Codex, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw, or VS Code, or serve stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Master Orchestrator outer loop (status, policy ceiling, watchdog tick, adjudication, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Optional modules (when enabled via --with-module), Autopilot/Reflex/Skills/ACP, signed webhooks, IDE plugins & UI highlight decks
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot report --since 24h --history 10 --json
python3 cns/epic.py autopilot unquarantine --all --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py reflex eval --dry-run --json
python3 cns/epic.py skills list --json
python3 cns/epic.py kill-switch status --json
python3 cns/epic.py acp serve --mode readonly --exclude-private
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 cns/epic.py notify status
python3 cns/epic.py notify test --dry-run
python3 cns/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --dry-run
python3 cns/epic.py gh check-pr --strict
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json
python3 cns/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity --dry-run
python3 cns/epic.py lean status --epic specs/EPIC_001_LEN
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused debugging"
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py skills catalog list
python3 cns/epic.py models status --json
python3 cns/epic.py personas list
python3 cns/epic.py personas catalog
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"
python3 cns/epic.py service render --json
python3 cns/epic.py ops due --days 14
python3 cns/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
python3 cns/epic.py upstream init --dry-run
python3 cns/epic.py upstream status --json
python3 cns/epic.py upstream check --dry-run --json
```

[↑ Back to Top](#table-of-contents)
