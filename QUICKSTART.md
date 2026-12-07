# EOS Quick Start (2 Minutes — `v1.0.4`)

Get **EOS (Epic Operating System)** running in your Git repository in under two minutes with zero databases, zero API keys, and crash-safe multi-agent coordination. This guide is for both first-time evaluators trying the bundled showcase and engineers setting up any of EOS's seven workflows.

> **Prerequisite:** Your project must be a **Git repository** (`git init`) running **Python 3.10+** with `PyYAML` on macOS or Linux.

## Table of Contents

1. [Try the Bundled Showcase Locally](#1-try-the-bundled-showcase-locally)
2. [Install EOS Into Your Own Project](#2-install-eos-into-your-own-project)
3. [Core Day-1 Workflow](#3-core-day-1-workflow)
4. [Safe Upgrades & Existing-Repo Onboarding](#4-safe-upgrades--existing-repo-onboarding)
5. [Quick-Start Runbooks (All 7 Major Workflows)](#5-quick-start-runbooks-all-7-major-workflows)

---

## 1. Try the Bundled Showcase Locally

Before changing your own repository, you can run EOS's test suite and explore the synthetic 16-epic **Demo Project** directly inside the EOS checkout. The local Dashboard binds strictly to loopback (`127.0.0.1`) and stays read-only by default.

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

[↑ Back to Top](#table-of-contents)

---

## 2. Install EOS Into Your Own Project

The installer copies EOS's zero-dependency runtime (`eos/`) into your repository without ever overwriting your existing `AGENTS.md` or copying EOS's own `specs/` or `examples/`. Passing `--with-starter` scaffolds a 4-card onboarding epic (`specs/EPIC_000_EOS`) and a short front-door index (`specs/EOS_HOME.md`) so your Kanban board and DAG work immediately.

```sh
# Install EOS runtime + 4-card onboarding starter epic into your repository
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter
```

Add EOS's local generated directories and lockfiles to your repository's `.gitignore` so ephemeral board state never pollutes commits:

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

Next, follow **Section 1 (Localization Checklist)** inside `eos/EOS_AGENT_RULES.md` and merge `AGENTS.eos.example.md` into your tool's instruction file (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc`). See the [Installation Guide](docs/INSTALLATION.md) for full details on configuration and rule wiring.

[↑ Back to Top](#table-of-contents)

---

## 3. Core Day-1 Workflow

Once EOS is installed, agents and humans share one file-backed workflow: start the local Dashboard, claim ready cards with explicit file ownership, coordinate over the board, and validate evidence before finishing. Every command below runs offline against Git-tracked Markdown and YAML.

```sh
# 1. Launch the writable local Dashboard & Human Control Plane
python eos/epic.py site serve --writable --port 8765

# 2. Check ready cards, atomically claim work, post comments, and release when done
python eos/epic.py ready --epic specs/EPIC_000_EOS
python eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_000_EOS --owns-paths src/app.py
python eos/epic.py comment S1-01 --epic specs/EPIC_000_EOS --by antigravity-1 --message "API contract verified"
python eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_000_EOS

# 3. Coordinate across parallel sessions or trigger an emergency Pause / Resume
python eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python eos/epic.py board pause --message "Hold for schema review"
python eos/epic.py board resume --message "Schema approved"

# 4. Run strict schema validation and cross-epic evidence freshness checks
python eos/epic.py validate --strict --epic specs/EPIC_000_EOS
python eos/epic.py stale --strict
```

See the [User Guide](docs/USER_GUIDE.md) and [EOS Vocabulary](docs/VOCABULARY.md) for the complete day-to-day playbook.

[↑ Back to Top](#table-of-contents)

---

## 4. Safe Upgrades & Existing-Repo Onboarding

You can adopt EOS in a mature codebase without renaming existing PRDs, RFCs, ADRs, or `ROADMAP.md` files. After running a plain install, paste [instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md) into your coding agent so it maps active work into EOS epics cleanly ([Adopting an Existing Repo Handbook](docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).

To upgrade an existing installation during a quiet window (when no agent is actively mutating `_eos/`), run the upgrader:

```sh
# Safely upgrade framework code, assets, and rules while preserving repo state
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
```

The upgrader verifies `eos/EOS_MANIFEST.json` against local modifications and active `in_progress` claims (blocking unsafe overwrites unless `--force` is passed) and runs the read-only **Post-Upgrade Doctor** automatically.

| Updated by `--upgrade` | Strictly Preserved by `--upgrade` |
| :--- | :--- |
| Framework runtime (`eos/*.py`) and templates | `eos/eos_repo_config.yaml` and `eos/eos_local_streams.yaml` |
| Dashboard static assets (`eos/site_assets/`) | `eos/ENV_PREFIX` and custom `eos/footers/` |
| `eos/EOS_AGENT_RULES.md` and `eos/EPIC_DEVELOPMENT_DISCIPLINE.md` | Existing `AGENTS.md`, `CLAUDE.md`, and all `_eos/` cards/decisions |

[↑ Back to Top](#table-of-contents)

---

## 5. Quick-Start Runbooks (All 7 Major Workflows)

Pick the copy-ready runbook that matches how you work today. Every workflow runs offline on Git-versioned Markdown and YAML using only Python 3.10+ stdlib and `PyYAML`.

### Runbook 1 — Solo Coding (1 Repo, Zero Ceremony)

Solo mode runs with zero security ceremony, zero invites, and zero container overhead while still enforcing POSIX `flock` locks, append-only decisions, and hash-bound evidence freshness.

```sh
# 1. Install EOS + starter epic once
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. Run the local writable Dashboard (loopback 127.0.0.1 only)
python3 eos/epic.py site serve --writable --port 8765

# 3. Pick the next card, claim it, release when done, checkpoint, and verify freshness
python3 eos/epic.py ready --epic specs/EPIC_000_EOS
python3 eos/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_EOS
python3 eos/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_EOS
python3 eos/epic.py checkpoint --epic specs/EPIC_000_EOS
python3 eos/epic.py stale --strict
```

### Runbook 2 — Local Multi-IDE Swarm / Metaswarm (Same Machine, Zero Invites)

Run Antigravity `/swarm`, Claude Code, Codex, and Grok Build (Cursor) simultaneously against one repository with zero invites. Coordinators run `epic.py claim` on the primary checkout *before* dispatching isolated worker branches or worktrees so live locks and the Dashboard Subway Map update in real time ([Local Metaswarm Handbook](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

```sh
# 1. Atomically reserve not-yet-created paths, then claim cards before dispatching workers
python3 eos/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 eos/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. Coordinate across IDEs/chats, lint rule conflicts, or signal overnight wave sentinels
python3 eos/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 eos/epic.py check-rules --strict
python3 eos/epic.py sentinel set wave-1 --status READY --ci-green
```

### Runbook 3 — Distributed / Community Team Swarm + Embeddable Portal

Solo repositories and the `team.leader` keep zero friction. When joining an external `multi_user` Metaswarm or accepting outside community contributors, EOS verifies repository integrity from an out-of-repo read-only CLI (`~/.eos/bin/eos`), enforces container sandboxing, caps daily spend, and exports allowlist-only public status widgets ([Security Model](SECURITY.md) · [Community Swarm Portal Handbook](docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).

```sh
# 1. Install the Global Trusted CLI once from official novaspivack/eos (~/.eos/bin/eos)
python3 /path/to/eos/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verify any external checkout BEFORE opening it in an AI IDE
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# 3. Join via Leader invite (enables require_sandbox: true & conservative quotas) and work sandboxed
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/external-repo
~/.eos/bin/eos sandbox shell --repo /path/to/external-repo
~/.eos/bin/eos usage show --repo /path/to/external-repo

# 4. Community contributor applications (opt-in) and allowlist-only zero-PII embed portal
python3 eos/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 eos/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 eos/epic.py team applications --status pending
python3 eos/epic.py site export-public --out .eos-public --with-embed
```

Native **Cloud Agents** (Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) and **Elastic Cloud Docker / GPU Metaswarm Worker Nodes** are detected automatically via root-owned container markers ([Cloud Workers & Sandbox Handbook](docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Sandbox Examples](examples/zero-trust-sandbox/README.md)).

### Runbook 4 — Lean 4 Proof Swarm (`--with-module lean`)

Scale 5–100+ agents across a Lean 4 formalization campaign with frozen `*Defs.lean` and `*Stmt.lean` interfaces, 2-stage proof/audit cards, and automated `#print axioms` soundness checks ([Lean 4 Proof Swarms Handbook](docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [Modules Overview](modules/README.md)).

```sh
# Install the optional lean module, scaffold a campaign blueprint, and sync proof cards
python3 /path/to/eos/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 eos/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 eos/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 eos/epic.py lean status --epic specs/EPIC_001_PRV
python3 eos/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### Runbook 5 — Generalized AutoResearch / Eval Ratchet (`--with-module experiments`)

Run Karpathy-style mechanical-oracle optimization loops (`greedy` or top-$k$ `beam`) with a SHA-256 locked evaluation script, non-destructive discard restoration, and an append-only leaderboard in `_eos/experiments/ledger.jsonl` ([Experiments & AutoResearch Handbook](docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).

```sh
# Install the optional experiments module, apply the autoresearch blueprint, and run an eval wave
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 eos/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 eos/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 eos/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### Runbook 6 — Metaswarm Master Orchestrator / Chief of Staff & Alert Bridges

Connect **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Grok Build (Cursor)**, **VS Code / GitHub Copilot**, **Windsurf**, **Cline / Zed**, or custom MCP agents (**LangGraph**, **CrewAI**, **PydanticAI**) over local `stdio` JSON-RPC 2.0. Monitor multiple repositories in Portfolio mode and steer swarms with monotonic policy ceilings and real-time alerts ([Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Master Orchestrator Handbook](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Generate user-level MCP config (never commit a repo-local .mcp.json)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode

# 2. Outer-loop Master Orchestrator (watchdog tick, worktree conflict adjudication, Skeptic QA)
python3 eos/epic.py orchestrator status
python3 eos/epic.py orchestrator policy
python3 eos/epic.py orchestrator tick --json
python3 eos/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 eos/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. Multi-Repo Portfolio Dashboard + opt-in Browser Desktop Alerts (🔔 Alerts)
python3 eos/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| MCP Profile | Tool Count | Capabilities & Safety Boundaries |
| :--- | :--- | :--- |
| **`readonly`** | `13` tools | Status, ready queue, card reads, search, board snapshot, trust/usage checks, rule/sentinel/orchestrator ticks, and PII-redacted `eos_ops_due`. |
| **`cos`** *(default)* | `26` tools | Adds cards/bugs/comments, Owner Inbox directives, Board posts, Pause/Resume, sentinels, conflict adjudication, Skeptic QA, and checkpoints. |
| **`full`** | `28` tools | Adds `eos_claim` and `eos_release`; human-only security escapes never appear over MCP in any profile. |

- **Real-time alerts:** Click **`🔔 Alerts`** in the Dashboard header for browser desktop notifications on new decisions, sentinels, pauses, and 100% epic completions. Pair OpenClaw chat relays (Telegram, WhatsApp, Slack, Discord) or scheduled email digests with `cos_daily_briefing` and `eos_ops_due`.

### Runbook 7 — Demo Project + 30-Second Collision Lab & Formal Verification

Explore the 16-epic **Demo Project**, inspect built-in card templates and loop blueprints, stress-test live multi-IDE coordination in a 30-second **Collision Lab**, or run EOS's static AST and formal verification checks locally ([Verification Report](docs/VERIFICATION.md) · [Formal Verification Handbook](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)).

```sh
# 1. Tour the 16-epic Demo Project and inspect 10 card templates / 5 loop blueprints
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py blueprint list

# 2. Spin up a disposable multi-IDE Collision Lab and 6-process OS Metaswarm simulator
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json

# 3. Run <1s static AST ratchets and Lean/TLA+ formal sync checks in the EOS repo
python3 scripts/check_eos_invariants.py
python3 scripts/export_eos_tables_to_lean.py --check
```

**Next steps:** Browse the [FAQ (32 Q&A)](docs/FAQ.md), explore the [20 Operational Handbooks](docs/handbooks/README.md), or review the [Security Model](SECURITY.md) and [Architecture Guide](docs/ARCHITECTURE.md).

[↑ Back to Top](#table-of-contents)
