# SwarmCNS™ Installation & Upgrade Guide

This guide covers installing **SwarmCNS** into a new or existing Git repository, wiring your AI agent rules, enabling optional domain modules, and performing safe upgrades. It is written for developers and team leads setting up SwarmCNS locally on macOS or Linux.

## Table of Contents

1. [Requirements](#requirements)
2. [Run Directly From the SwarmCNS Checkout](#run-directly-from-the-swarmcns-checkout)
3. [Install SwarmCNS Into Your Project](#install-swarmcns-into-your-project)
4. [Wire Agent Instructions (Required)](#wire-agent-instructions-required)
5. [Configure Repo Identity & Create Your First Epic](#configure-repo-identity--create-your-first-epic)
6. [Install the Global Trusted CLI (External Repos & Multi-User Teams)](#install-the-global-trusted-cli-external-repos--multi-user-teams)
7. [Upgrade Safely & Uninstall Policy](#upgrade-safely--uninstall-policy)
8. [Optional Modules](#optional-modules)
9. [Optional Automated GitHub Actions CI](#optional-automated-github-actions-ci)
10. [Optional Worktree Examples](#optional-worktree-examples)

---

## Requirements

Before installing SwarmCNS, verify that your workstation meets these three prerequisites:

- **Git (required):** SwarmCNS is built specifically for Git repositories and should **not** be used without Git. Git enforces append-only decision history (`epic.py validate --strict` checks `_cns/DECISIONS.md` against `HEAD`), preserves rollback history, isolates private files via `.gitignore`, and powers cross-device board sync. Run `git init` before adopting SwarmCNS in a new folder.
- **Python 3.10+ and `PyYAML`:** `PyYAML` (`requirements.txt`) is the only runtime dependency (`pytest` in `requirements-dev.txt` is only for running SwarmCNS's own test suite). Use a virtual environment or named Conda environment, and never run Python with `-O` (schema checks rely on `assert` statements).
- **Local macOS or Linux POSIX filesystem:** Locking and lifecycle storage rely on POSIX `flock`, hard links, and `fsync`. Windows and shared network filesystems have not been certified.

The verified installation path uses a source checkout rather than a published package registry. A plain repository install creates no background daemon, global service, credentials, or external database.

[↑ Back to Top](#table-of-contents)

---

## Run Directly From the SwarmCNS Checkout

If you want to evaluate SwarmCNS before copying it into your own repository, clone the official repository and run tools directly from the checkout. Keep any experimental state in your own repository or a disposable copy rather than mutating the shipped reference example ([examples/EPIC_001_DEM](../examples/EPIC_001_DEM)).

```sh
# Create an environment and verify tests inside the SwarmCNS checkout
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q

# Launch the Demo Project Dashboard locally (loopback 127.0.0.1 only)
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

See [README.md](../README.md) and [QUICKSTART.md](../QUICKSTART.md) for the two-minute walkthrough.

[↑ Back to Top](#table-of-contents)

---

## Install SwarmCNS Into Your Project

The installer copies SwarmCNS's lightweight runtime (`cns/`), the agent operating rulebook (`cns/CNS_AGENT_RULES.md`), and a starter rule template (`AGENTS.cns.example.md`) into your target repository. Passing `--with-starter` also scaffolds a 4-card onboarding epic (`specs/EPIC_000_CNS`: `S1-01` through `S2-02`) and `specs/CNS_HOME.md` so your Kanban board and DAG work immediately.

```sh
# Fresh install with the 4-card starter epic (recommended for new projects)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/project --with-starter

# Fresh install without starter epic (recommended when adopting an existing repo)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/project
```

The installer checks destination paths up front and refuses to overwrite any existing file or symlink. It never replaces your project's `AGENTS.md` or existing SwarmCNS state, and never copies SwarmCNS's own top-level `specs/` or `examples/`. If an install is interrupted mid-way, inspect and clean up the partial state before retrying rather than running over it blindly.

Add SwarmCNS's generated and local-only paths to your project's `.gitignore`:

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

## Wire Agent Instructions (Required)

SwarmCNS only stays accurate when your AI coding agents follow its operating contract. After installing into your project, complete these steps:

1. **Localize your repo variables:** Open `cns/CNS_AGENT_RULES.md` and complete **Section 1 (Localization Checklist)** with your repository values.
2. **Merge the starter rule summary:** Add the localized summary from `AGENTS.cns.example.md` (plus a pointer to `cns/CNS_AGENT_RULES.md`) into your coding tool's instruction file.
3. **Keep the rulebook file intact:** Keep `cns/CNS_AGENT_RULES.md` inside `cns/` so future `--upgrade` runs refresh standard rules without touching your `AGENTS.md`.
4. **Keep the optional engineering playbook available:** Fresh installs and upgrades also place `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` on disk (a passive spec-first numbering, Crucible, resilience, and rule-layering guide with zero always-on context cost; pass `--skip-discipline` on `--upgrade` only if you wish to omit it). Your repo's `AGENTS.md`, `docs/000.*`, and global rules always take precedence.
5. **Onboard an existing repo (if applicable):** If your project already has PRDs, RFCs, ADRs, or a `ROADMAP.md`, paste [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../instructions/ADOPT_EXISTING_REPO_PROMPT.md) into your coding agent to adopt SwarmCNS without renaming existing docs ([Adopting an Existing Repo Handbook](handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).

### Localization Placeholders (`cns/CNS_AGENT_RULES.md`)

| Placeholder | Meaning |
| :--- | :--- |
| `<PYTHON_BIN>` | Python interpreter path (e.g., `python3` or your Conda/venv Python). |
| `<CNS_DIR>` | Relative path to installed SwarmCNS runtime (default `eos`). |
| `<SPECS_ROOT>` | Directory holding epics and specs (default `specs`). |
| `<APPROVAL_AUTHORITY>` | Label for human approval authority matching `cns_repo_config.yaml`. |
| `<PRIVATE_DIR>` | Optional gitignored directory for private streams or confidential notes. |
| `<PUSH_POLICY>` | Repository policy governing whether agents may `git push` automatically. |
| `<SITE_OUT_DIR>` | Output folder for static Dashboard builds (default `.cns-site`). |

### Where Each AI Tool Reads Instructions

| AI Tool / IDE | Target Instruction File |
| :--- | :--- |
| **Antigravity / OpenAI Codex** | `<project>/AGENTS.md` |
| **Claude Code** | `<project>/CLAUDE.md` |
| **Grok Build (formerly Cursor)** | `<project>/.cursor/rules/eos.mdc` (`alwaysApply: true`) |

### Configure Terminal Allowlists (Recommended)

Once your agent rules are wired, configure a safe **Allow + Deny** terminal preset in your coding tool so `cns/epic.py`, `~/.cns/bin/cns`, and routine `git` checks run smoothly without constant approval popups — while keeping destructive `rm`/`git` flags, inline script heredocs, and SwarmCNS human-only security escapes blocked.

> **Ready-to-paste presets:** See [Agent Terminal Permissions & Command Allowlists](AGENT_PERMISSIONS.md) for copy-ready configurations across **Antigravity**, **Claude Code**, **Codex CLI**, **Cursor / Grok Build**, and **Windsurf** — plus instructions for [connecting Grok Bot to your live SwarmCNS board](AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-swarmcns-board).

[↑ Back to Top](#table-of-contents)

---

## Configure Repo Identity & Create Your First Epic

Before creating real project records, set `repo_id` and `approval_authority` in `cns/cns_repo_config.yaml`. These identify the repository and expected approval label (they are configuration metadata, not an authentication system).

You can override the config location with the `PORTABLE_EOS_CONFIG` environment variable, and you can customize `cns/ENV_PREFIX` if multiple independent SwarmCNS installations share one environment.

If you did not use `--with-starter`, initialize your first epic with a matching directory and epic ID, create your first card, and add a short `specs/CNS_HOME.md` linking to the active epic, owner, next authorized action, holds, and source-owned records (never copy the reference example's state into a real project):

```sh
# Initialize a new epic and create its first card
python3 cns/epic.py init --epic specs/EPIC_001_DEM --id EPIC_001_DEM --title "Example project"
python3 cns/epic.py new S1-01 --epic specs/EPIC_001_DEM --title "Define acceptance" --stage S1
```

[↑ Back to Top](#table-of-contents)

---

## Install the Global Trusted CLI (External Repos & Multi-User Teams)

If you plan to inspect third-party repositories or join a multi-user Metaswarm, install SwarmCNS's read-only (`0444`) Global Trusted CLI once from the official `swarmcns/swarmcns` checkout. Running `~/.cns/bin/cns` avoids executing untrusted Python inside an unverified checkout ([Security Model](../SECURITY.md)).

```sh
# Install ~/.cns/bin/cns and optional global safety rule (also audits stale global IDE rules/plugins on --upgrade)
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# Optional: install the official SwarmCNS Antigravity plugin or Claude/Cursor/Codex snippets
python3 scripts/install_plugin.py --target antigravity

# Verify any external repository before opening it in an AI IDE
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo
```

[↑ Back to Top](#table-of-contents)

---

## Upgrade Safely & Uninstall Policy

Run upgrades during a quiet window when no agents are actively mutating `_cns/`. Passing `--upgrade` checks `cns/CNS_MANIFEST.json` against local edits and active `in_progress` claims before updating files (pass `--force` only if an abandoned card is still `in_progress`), runs the fast `--no-epics` **Post-Upgrade Doctor** to flag `.gitignore` drift, stale rules, OS junk, or privacy findings without hanging on large multi-epic repos, and automatically refreshes repo-scoped 7-day FinOps telemetry (`--no-ingest` to skip; run `python3 cns/epic.py doctor` anytime for full epic-by-epic validation).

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

**No automatic uninstall:** The installer deliberately omits an uninstall flag so removing SwarmCNS tooling can never accidentally delete `_cns/` records, decisions, or evidence. Public licensing and package-registry distribution remain separate choices.

[↑ Back to Top](#table-of-contents)

---

## Optional Modules

Optional domain modules (`theory`, `lean`, `experiments`, `releases`, `ops`, `github_bridge`, and `trackers`) are **off by default** and never copied during a plain install or upgrade. Enable one only when your repository needs it ([modules/README.md](../modules/README.md)):

```sh
# Fresh install with an optional module
python3 scripts/install.py --destination /path/to/project --with-module theory

# Add optional modules to an existing installation
python3 scripts/install.py --destination /path/to/project --upgrade --with-module lean --with-module trackers
```

Passing `--with-module` copies the module's rules and tools into `cns/modules/<name>/`, appends `<name>` to the `modules:` list in `cns/cns_repo_config.yaml` (leaving every other line untouched), and prints the rule pointer for your agent instructions. Subsequent plain `--upgrade` runs refresh already-installed modules automatically.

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
> **Keep SwarmCNS CI Lightweight & Decoupled on Private Repos:** [examples/ci/cns-validate.yml](../examples/ci/cns-validate.yml) enables `concurrency` (`cancel-in-progress: true`) so rapid swarm or bot pushes cancel superseded runs automatically. Keep this fast ~15-second SwarmCNS validation workflow running on every push, and add `paths-ignore: ['specs/**', 'docs/**', '**.md']` to separate heavy application build or deploy workflows so frequent SwarmCNS card and doc commits do not burn private GitHub Actions minutes ([SwarmCNS Best Practices Handbook](handbooks/CNS_BEST_PRACTICES_HANDBOOK.md#saving-private-repo-ci-minutes-during-high-velocity-swarms)).

[↑ Back to Top](#table-of-contents)

---

## Optional Worktree Examples

The [worktree walkthrough](../examples/worktrees/README.md) is a standalone Git 2.36+ helper example rather than part of the default `cns/` installation, and can be run directly from the SwarmCNS checkout.

Keep both worktree configuration flags set to `false` in your config: the core's full worktree adapter remains unavailable. The example helper does not alter those settings, modify existing cards, or change the source checkout's branch — follow its preview and exact-base confirmation steps before creating any linked worktree.

[↑ Back to Top](#table-of-contents)
