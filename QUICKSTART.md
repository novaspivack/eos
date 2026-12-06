# EOS Quick Start (2 Minutes — `v1.0.1`)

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

## 5. Quick-Start Runbooks (All 7 Major Workflows)

Pick the copy-ready runbook that matches how you work today — every workflow runs offline on Git-versioned Markdown & YAML with Python 3.10+ stdlib + `PyYAML` only.

### Runbook 1 — Solo Coding (1 Repo, Zero Ceremony)

```sh
# Install EOS + starter epic once
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter

# Run the local writable Dashboard (loopback 127.0.0.1 only)
python3 eos/epic.py site serve --writable --port 8765

# Pick next card, work, checkpoint, and verify evidence freshness
python3 eos/epic.py ready --epic specs/EPIC_000_EOS
python3 eos/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_EOS
python3 eos/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_EOS
python3 eos/epic.py checkpoint --epic specs/EPIC_000_EOS
python3 eos/epic.py stale --strict
```

### Runbook 2 — Local Multi-IDE Swarm / Metaswarm (Same Machine, Zero Invites)

Run Antigravity `/swarm`, Claude Code, Codex, and Cursor simultaneously against one repo — `/swarm` coordinators run `epic.py claim` on the primary checkout *before* dispatching isolated worker branches/worktrees so live locks and Dashboard Subway Map trains update in real time:

```sh
# 1. Atomically reserve IDs or not-yet-created paths, then claim before dispatching workers
python3 eos/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 eos/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. Coordinate across IDEs/chats, check rule conflicts, or chain multi-wave overnight runs
python3 eos/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 eos/epic.py check-rules --strict
python3 eos/epic.py sentinel set wave-1 --status READY --ci-green
```

### Runbook 3 — Distributed / Community Team Swarm + Embeddable Portal

`solo` repositories and `team.leader` keep zero friction. When joining an external `multi_user` Metaswarm or opening community contributions:

```sh
# 1. Install the Global Trusted CLI once from official novaspivack/eos (~/.eos/bin/eos)
python3 /path/to/eos/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verify any external checkout BEFORE opening it in an AI IDE
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# 3. Join via Leader invite (enables require_sandbox: true & conservative local quotas) & work sandboxed
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/external-repo
~/.eos/bin/eos sandbox shell --repo /path/to/external-repo
~/.eos/bin/eos usage show --repo /path/to/external-repo

# 4. Community contributor applications (opt-in) & allowlist-only zero-PII embed portal
python3 eos/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 eos/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 eos/epic.py team applications --status pending
python3 eos/epic.py site export-public --out .eos-public --with-embed
```

Native **Cloud Agents** (Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) and **Elastic Cloud Docker / GPU Metaswarm Worker Nodes** are recognized automatically via root-owned container markers. See [examples/zero-trust-sandbox/README.md](examples/zero-trust-sandbox/README.md), [docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md](docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md), and [SECURITY.md](SECURITY.md).

### Runbook 4 — Lean 4 Proof Swarm (`--with-module lean`)

Scale 5–100+ agents across a Lean 4 formalization campaign with frozen `*Defs.lean` / `*Stmt.lean` interfaces and `#print axioms` soundness auditing:

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 eos/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 eos/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 eos/epic.py lean status --epic specs/EPIC_001_PRV
python3 eos/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### Runbook 5 — Generalized AutoResearch / Eval Ratchet (`--with-module experiments`)

Run Karpathy-style mechanical-oracle optimization loops (`greedy` or top-$k$ `beam`) with locked `eval_script_sha256` and append-only `_eos/experiments/ledger.jsonl`:

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 eos/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 eos/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 eos/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### Runbook 6 — Metaswarm Master Orchestrator / Chief of Staff & Alert Bridges

Connect **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Grok Build (Cursor)**, **VS Code / GitHub Copilot**, **Windsurf**, **Cline / Zed**, or custom MCP agents (**LangGraph, CrewAI, PydanticAI**) over local `stdio` JSON-RPC 2.0, monitor multiple repos in Portfolio mode, and enable real-time alerts:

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

- **Profiles:** `readonly` (`13` tools), `cos` *(default — `26` tools: cards/bugs/comments, Owner Inbox, Board, Pause/Resume, sentinels, conflict adjudication, Skeptic QA, checkpoints)*, or `full` (`28` tools: adds `eos_claim` / `eos_release`). Human-only security escapes never appear over MCP.
- **Alert Bridges:** Click **`🔔 Alerts`** in the Dashboard header for browser desktop notifications on decisions, sentinels, pauses, and 100% epic completions, and pair OpenClaw mobile/chat relays (Telegram, WhatsApp, Slack, Discord) or email digests with `cos_daily_briefing` / `eos_ops_due`. See [docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) and [docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

### Runbook 7 — Demo Project + 30-Second Collision Lab & Formal Verification

```sh
# Tour the 16-epic Demo Project & inspect 10 card templates / 5 loop blueprints
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py blueprint list

# Spin up a disposable multi-IDE Collision Lab & 6-process OS Metaswarm simulator
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json

# Run <1s static AST ratchets & Lean/TLA+ formal checks in the EOS repo
python3 scripts/check_eos_invariants.py
python3 scripts/export_eos_tables_to_lean.py --check
```

See [docs/FAQ.md](docs/FAQ.md), [docs/handbooks/README.md](docs/handbooks/README.md), [docs/INSTALLATION.md](docs/INSTALLATION.md), [docs/USER_GUIDE.md](docs/USER_GUIDE.md), and [docs/VERIFICATION.md](docs/VERIFICATION.md) for full details.
