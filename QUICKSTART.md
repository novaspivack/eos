# EOS Quick Start (2 Minutes — `v0.9.0`)

Get **EOS (Epic Operating System)** running in your Git repository in under two minutes — with zero databases, zero API keys, and crash-safe multi-agent coordination.

> **Prerequisite:** Your project must be a **Git repository** (`git init`) with **Python 3.10+** and `PyYAML` on macOS or Linux.

---

## 1. Try the Bundled Showcase Locally (No Changes to Your Repo)

Run tests and explore the synthetic 16-epic **Demo Project** Dashboard on loopback (`127.0.0.1`):

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Inspect the Demo Project or launch its interactive Dashboard (loopback 127.0.0.1 only)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Add `--writable` to explore drag-to-prioritize, universal card actions, and claimed-card immutability locks. For a full click-by-click tour plus the 30-second multi-IDE Collision Lab, see [docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md](docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).)*

---

## 2. Install EOS Into Your Own Project (`--with-starter`)

From your EOS checkout, install the zero-dependency runtime (`eos/`) plus a 4-card onboarding epic (`specs/EPIC_000_EOS` and `specs/EOS_HOME.md`):

```sh
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter
```

This never overwrites your existing `AGENTS.md` and never copies EOS's own `specs/` or `examples/`. Add local generated files to your repo's `.gitignore`:

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

Then wire `eos/EOS_AGENT_RULES.md` (Section 1 Localization Checklist) and `AGENTS.eos.example.md` into your tool's instructions (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc`).

---

## 3. Core Day-1 Workflow (Dashboard, Claim/Release, Comments & Metaswarms)

Inside your target repository:

```sh
# Launch the writable local Dashboard & Human Control Plane
python eos/epic.py site serve --writable --port 8765

# Atomic claim, comment, and release across concurrent IDEs/agents
python eos/epic.py ready --epic specs/EPIC_000_EOS
python eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_000_EOS --owns-paths src/app.py
python eos/epic.py comment S1-01 --epic specs/EPIC_000_EOS --by antigravity-1 --message "API contract verified"
python eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_000_EOS

# Metaswarm board coordination & emergency Pause / Resume
python eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python eos/epic.py board pause --message "Hold for schema review"
python eos/epic.py board resume --message "Schema approved"

# Strict validation & cross-epic evidence freshness check
python eos/epic.py validate --strict --epic specs/EPIC_000_EOS
python eos/epic.py stale --strict
```

---

## 4. Safe Upgrades & Existing-Repo Onboarding

- **Already have PRDs, RFCs, ADRs, or `ROADMAP.md`?** Install EOS, then paste [instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md) into your coding agent to map existing docs into EOS without renaming them.
- **Upgrade an existing install (during a quiet window):**

```sh
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
```

`--upgrade` checks `eos/EOS_MANIFEST.json` against local edits and active `in_progress` claims (pass `--force` to override) while strictly preserving `eos/eos_repo_config.yaml`, `eos/eos_local_streams.yaml`, `eos/ENV_PREFIX`, custom `eos/footers/`, and `AGENTS.md`.

---

## 5. Multi-User Metaswarm Zero-Trust Setup & Cloud Nodes (`v0.8.0`)

`solo` repositories and the `team.leader` keep zero extra friction. When joining an external `multi_user` Metaswarm or attaching a Cloud Agent / elastic GPU container node:

```sh
# 1. Install the Global Trusted CLI once from official novaspivack/eos (~/.eos/bin/eos)
python3 /path/to/eos/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verify any external checkout BEFORE opening it in an AI IDE
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# 3. Join safely (enables require_sandbox: true & conservative local quotas) and work inside the sandbox
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/external-repo
~/.eos/bin/eos sandbox shell --repo /path/to/external-repo

# 4. Inspect or record rolling 24h SETI@home contribution quotas
~/.eos/bin/eos usage show --repo /path/to/external-repo
```

- Native **Cloud Agents** (Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) and **Elastic Cloud Docker / GPU Metaswarm Worker Nodes** are recognized automatically via root-owned container markers. See [examples/zero-trust-sandbox/README.md](examples/zero-trust-sandbox/README.md) and [SECURITY.md](SECURITY.md).

---

## 6. Connect a Chief of Staff Agent via MCP (`eos mcp serve` — `v0.9.0`)

Connect **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Grok Build (Cursor)**, **VS Code / GitHub Copilot**, **Windsurf**, **Cline / Zed**, or any MCP agent framework (**LangGraph, CrewAI, PydanticAI**) to one or more EOS repos over local `stdio` JSON-RPC 2.0 with zero new dependencies:

```sh
# Print a ready-to-paste client config using the default least-privilege 'cos' profile
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos

# OpenClaw (~/.openclaw/openclaw.json) or VS Code / GitHub Copilot formats
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode
```

Paste the generated block into your **user** MCP client config (never commit a repo-local `.mcp.json`):

```json
{
  "mcpServers": {
    "eos": {
      "command": "~/.eos/bin/eos",
      "args": ["--repo", "/path/to/repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

- **Profiles:** `readonly` (status/search/verify/watchdog tick only), `cos` *(default — carding tasks/bugs/comments, Owner Inbox directives, Board posts, pause/resume, sentinels, conflict adjudication, Skeptic QA, checkpoints)*, or `full` (adds `eos_claim` / `eos_release` with all zero-trust gates enforced). Human-only security escapes (`trust allow-unsandboxed`, `--allow-protected-paths`, `--override-quota`, `team kick`, `team leave`, `accept-application`, `decline-application`) are never exposed over MCP.
- **Outer-loop Master Orchestrator:** Run `python3 eos/epic.py orchestrator status | policy | tick | adjudicate | skeptic` (zero-overhead `enabled: false` default in `solo` mode; `enabled: true` by default in `multi_user` mode, bounded monotonically by `~/.eos/master_policy.yaml`). See [docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

See [docs/FAQ.md](docs/FAQ.md), [docs/handbooks/README.md](docs/handbooks/README.md), [docs/INSTALLATION.md](docs/INSTALLATION.md), [docs/USER_GUIDE.md](docs/USER_GUIDE.md), and [docs/VERIFICATION.md](docs/VERIFICATION.md) for full details.
