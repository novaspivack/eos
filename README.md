# EOS — Epic Operating System

[![CI](https://github.com/novaspivack/eos/actions/workflows/ci.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/novaspivack/eos)](https://github.com/novaspivack/eos/releases/latest)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](requirements.txt)

**A Git-native operating system for AI coding agents and humans.**  
*End context rot, agent amnesia, and multi-agent clobbering — with zero databases, zero vendor lock-in, and real mechanical guardrails.*  
[Quick Start](QUICKSTART.md) · [**FAQ (32 Q&A)**](docs/FAQ.md) · [**Handbooks (20 Guides)**](docs/handbooks/README.md) · [Vocabulary](docs/VOCABULARY.md) · [Security Model](SECURITY.md) · [Verification](docs/VERIFICATION.md)

![EOS — Epic Operating System](docs/images/eos-cover.png)

> [!NOTE]
> **What's New (`v0.9.0` → `v1.0.3`)**
> - **Post-Upgrade Doctor, Legacy Migration & Scanner Hardening (`v1.0.2` – `v1.0.3`):** Automatic read-only **Post-Upgrade Doctor** (`epic.py doctor [--fix-gitignore] [--clean-junk] [--ack]` + auto-run via `sys.executable` against the target repo's own `eos/eos_repo_config.yaml` on `install.py --upgrade` with Dashboard restart reminder & optional health-automation tip), universal per-machine upgrade notice (`.eos-local/last_seen_eos_version.json` across CLI, MCP `eos_overview`, and Dashboard Overview), clean pre-manifest `--migrate-legacy` upgrades, clearer Dashboard remediation guidance for out-of-sync `OFFICIAL_MANIFEST.json` upgrades, OS junk separation (`.DS_Store`) in `verify-repo`, zero false-positive `.env` alerts on defensive `AGENTS.md` docs, sandbox-safe `check-rules --include-global` + gitignore-aware `RL-09`, and `S8+` legacy closed-epic stage compatibility.
> - **Per-Card Token, Cost & Wall-Time Budgets (`v1.0.1`):** Optional card YAML `budget: { max_tokens, max_cost_usd, max_wall_minutes, on_exceed: pause_and_escalate|warn|block }` plus monotonic local/repo per-card caps (`max_tokens_per_card`, `max_cost_usd_per_card`, `max_wall_minutes_per_card`) enforced across `epic.py claim`, `epic.py usage record`, `epic.py usage show --card <ID>`, MCP (`eos_claim` / `eos_usage_record`, non-bypassable), Master Orchestrator `tick` (`spend_quota_breach`), and a live Card Inspector budget progress bar (`>=80%` amber warning, `>=100%` fail-closed + automatic Owner Inbox escalation).
> - **Dashboard IA Overhaul, 3-Mode Live Progress Map & Multi-Repo Portfolio (`v1.0.0`):** Streamlined **6 Core Tabs** (`Overview`, `Kanban`, `Epics & Specs`, `Graphs`, `Audit & Rules`, `Chronology`) + conditional `Board & Swarms` + unclipped **`Modules ▾`** dropdown; collapsible **3-Mode Live Visual Progress Map** (`Subway Map | Completion Grid | Gantt Timeline` × `Color by Status | Color by Agent / User`) + 1-click **`Embed`** dialog; **Multi-Repo Portfolio** (`--repos ... --writable-repos ...`) with frozen `MappingProxyType` routing, per-repo HMAC-SHA256 CSRF tokens, and trust-enforced read-only isolation; plus **`🔔 Alerts`** browser desktop notifications, `FYI` vs. `Decision / Reply Needed` inbox triage, Cost/Time telemetry rollups, and `+ Quick Add` Template/Blueprint picker.
> - **Composable Modules, Pure-YAML Blueprints & UI Highlight Decks (`v1.0.0`):** Five zero-dep optional modules (`theory`, `lean` for 5–100+ agent Lean 4 proof swarms, `experiments` for Karpathy-style AutoResearch eval ratchets, `releases` for `REL-*`/`INC-*` release gates & postmortems, `ops` for CRM outreach & hard PII-commit guards), **10 built-in card templates**, **5 atomic multi-card loop blueprints** (`hardened-epic`, `nested-program`, `autoresearch`, `lean-proof-campaign`, `research-discovery`), and zero-CDN **UI Highlight Decks** (`epic.py showcase build`).
> - **Community Swarm Portal & Metaswarm Master Orchestrator (`v1.0.0`):** Opt-in zero-HTTP contributor applications (`epic.py team apply | accept-application | leave`) with SSH proof-of-possession, allowlist-only zero-PII public export (`epic.py site export-public --with-embed`) + Shadow-DOM `<eos-progress-map>` widget, and tool-agnostic **Master Orchestrator** (`epic.py orchestrator tick | adjudicate | skeptic`) with monotonic `Master -> Parent -> Project` ceilings, recursive escalation trees, and expanded Chief of Staff MCP (`13` / `26` / `28` tools + mobile/email alert bridges).
> - **Machine-Checked Formal Verification (`v1.0.0`):** Expanded to **9 zero-`sorry` Lean 4 modules / 74 public `decide` theorems**, **4 TLA+ / TLC concurrency models (8 configs: 4 Fixed PASS, 4 Buggy FAIL)**, extended `<1s` static AST & HTTP `POST`/XSS/`ops`-PII ratchets (`scripts/check_eos_invariants.py`), and 6-process chaos simulation. See [CHANGELOG.md](CHANGELOG.md).

---

## Table of Contents

1. [Why EOS Exists](#why-eos-exists)
2. [Quick Start (2 Minutes)](#quick-start-2-minutes)
3. [Core Vocabulary & Operating Model](#core-vocabulary--operating-model)
4. [Metaswarms, Multi-IDE & Multi-User Security](#metaswarms-multi-ide--multi-user-security)
5. [Native MCP Server, Master Orchestrator & Alert Bridges](#native-mcp-server-master-orchestrator--alert-bridges)
6. [Dashboard Tour & Live Interactive Showcase](#dashboard-tour--live-interactive-showcase)
7. [Formal Verification & Engineering Guardrails](#formal-verification--engineering-guardrails)
8. [Agent Instructions, Operating Rules & Dashboard Chat](#agent-instructions-operating-rules--dashboard-chat)
9. [Composable Optional Modules & Pure-YAML Blueprints](#composable-optional-modules--pure-yaml-blueprints)
10. [Documentation & Examples](#documentation--examples)
11. [Operational Boundaries](#operational-boundaries)
12. [How EOS Was Built](#how-eos-was-built)
13. [Contributing, Security & Multi-Agent Credits](#contributing-security--multi-agent-credits)
14. [License](#license)

---

## Why EOS Exists

Anyone building real software or research projects with AI coding agents (**Antigravity, Claude Code, Codex, Grok Build (formerly Cursor)**, or multi-agent swarms) quickly hits the same walls:

- **Context rot & session amnesia:** Long chats compact or reset, and agents forget architectural decisions, open bugs, or why a constraint existed yesterday.
- **Status drift:** Plans live in one Markdown file, checkboxes in another, and chat summaries in a third — until nobody knows what is actually done, blocked, or safe to work on next.
- **Unverified "done" claims:** Agents mark tasks complete when code changed later or tests were never re-run.
- **Multi-agent & human collisions:** A human reprioritizes or edits a task while a swarm worker is actively modifying it, or parallel agents overwrite the same tracker file.
- **Isolated chats & siloed swarms (why Metaswarms matter):** Even inside a single coding app — or across different tools and teammates' machines — independent chats and agent swarms have no native way to talk to one another, negotiate file ownership, pause cleanly, or execute locally as one coordinated team without clobbering each other's work.
- **Heavyweight tool tax:** External PM tools, cloud databases, and SaaS sync daemons break offline workflows, add latency, and trap your project's state outside Git.

**EOS solves this by turning Git-versioned Markdown & YAML files inside your repository into a strict, self-verifying nervous system.**

[↑ Back to Top](#table-of-contents)

---

## Quick Start (2 Minutes)

> Want the standalone step-by-step walkthrough? See **[QUICKSTART.md](QUICKSTART.md)**.

### Requirements

- **Git (required):** EOS is **designed exclusively for Git repositories** — do not use EOS without Git. Git provides the immutable audit trail behind append-only decision checks (`epic.py validate --strict` diffs `_eos/DECISIONS.md` against `HEAD`), rollback safety for all card/spec edits, `.gitignore` isolation for private/local streams, and branch/worktree coordination across IDEs and teammates.
- **Python 3.10+** + `PyYAML` on macOS or Linux (local POSIX filesystem for `flock`).

### 1. Try EOS Directly in This Checkout

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Inspect the Demo Project or launch its interactive Dashboard (loopback 127.0.0.1 only)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### 2. Install Into Your Own Project (`--with-starter`)

```sh
# Fresh install + 4-card onboarding epic (specs/EPIC_000_EOS + specs/EOS_HOME.md)
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter
```

This copies **only** the runtime framework (`eos/`), the repo-independent agent operating rulebook (`eos/EOS_AGENT_RULES.md`), the optional engineering playbook (`eos/EPIC_DEVELOPMENT_DISCIPLINE.md`), the assistant knowledge base (`eos/EOS_ASSISTANT_KNOWLEDGE.md`), `eos/EOS_MANIFEST.json`, and a starter template (`AGENTS.eos.example.md`) — never your existing `AGENTS.md`, and **never** EOS's own `specs/` roadmap or `examples/` showcase demos.

Add local generated artifacts to your project's `.gitignore`:

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

### 3. Core Day-1 Workflow (Dashboard, Claim/Release, Comments & Metaswarm Board)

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

### 4. Onboard an Existing Repo or Safely Upgrade

- **Existing repository:** Already have PRDs, RFCs, ADRs, `ROADMAP.md`, or GitHub Issues? Install EOS, then paste **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md)** into your coding agent to scaffold epics non-destructively without renaming existing docs.
- **Safe upgrades (quiet window):** Run `python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade`. `--upgrade` checks `EOS_MANIFEST.json` against local edits and active `in_progress` claims (pass `--force` to override), atomically updates framework code/rules, and **strictly preserves** `eos/eos_repo_config.yaml`, `eos/eos_local_streams.yaml`, `eos/ENV_PREFIX`, custom `eos/footers/`, and `AGENTS.md`.

### 5. Quick-Start Runbooks (7 Major Workflows)

Copy-ready runbooks covering every core EOS mode (full step-by-step commands in **[QUICKSTART.md](QUICKSTART.md)**):

1. **Solo Coding:** `scripts/install.py --with-starter` → `epic.py site serve --writable` → `ready` / `claim` / `release` / `checkpoint` / `stale --strict`.
2. **Local Multi-IDE Swarm:** Run Antigravity `/swarm`, Claude Code, Codex, and Cursor concurrently on one checkout — `/swarm` coordinators run `epic.py claim <ID>` on the primary checkout *before* dispatching isolated worker branches/worktrees so live locks and Dashboard Subway Map trains update in real time (`board reserve`, `board post`, `check-rules --strict`, `sentinel set`).
3. **Distributed / Community Team Swarm + Embeddable Portal:** Install `~/.eos/bin/eos` (`scripts/install_global.py`), `verify-repo --strict`, `team join` + `sandbox shell` + `usage show`, opt-in SSH proof-of-possession applications (`team apply` / `accept-application` / `leave`), and allowlist-only zero-PII export (`epic.py site export-public --with-embed`) with Shadow-DOM `<eos-progress-map>`.
4. **Lean 4 Proof Swarm (`--with-module lean`):** `blueprint apply lean-proof-campaign` → `epic.py lean sync` (disjoint `LN-*` DAG with frozen `*Defs.lean`/`*Stmt.lean` locks) → `epic.py lean status` → `epic.py lean audit --strict` (`#print axioms` + anti-vacuity).
5. **Generalized AutoResearch / Eval Ratchet (`--with-module experiments`):** `blueprint apply autoresearch` → `epic.py exp evaluate --epic specs/EPIC_001_EXP --wave 1 --strategy beam --beam-width 3` (locked `eval_script_sha256`, append-only `_eos/experiments/ledger.jsonl`) → `epic.py exp leaderboard`.
6. **Metaswarm Master Orchestrator / Chief of Staff:** `~/.eos/bin/eos mcp config --profile cos --client openclaw|claude|antigravity|cursor|vscode`, `epic.py orchestrator tick | adjudicate | skeptic`, Multi-Repo Portfolio (`epic.py site serve --repos ... --writable-repos ...`), plus **`🔔 Alerts`** browser desktop notifications and OpenClaw mobile/email alert bridges (`cos_daily_briefing`, `eos_ops_due`).
7. **Demo + Collision Lab:** Tour the 16-epic **Demo Project** (`epic.py site serve --repo examples/showcase-demo`), spin up a 30-second multi-IDE Collision Lab (`examples/collision-lab/create_lab.py`), and run the 6-process OS Metaswarm simulator (`examples/collision-lab/metaswarm_sim.py`).

[↑ Back to Top](#table-of-contents)

---

## Core Vocabulary & Operating Model

EOS uses a compact vocabulary shared by humans and AI agents:

- **Epic (`EPIC_<EEE>_<XXX>`):** A cohesive initiative, phase, research track, or standing backlog with its own charter (`_eos/EPIC.md`), dependency graph, and append-only decision log (`_eos/DECISIONS.md`).
- **Spec (`specs/*.md` or existing PRDs/RFCs/ADRs):** Detailed design truth (*what* to build or test). Specs never duplicate live status checkboxes.
- **Card (`_eos/work/<ID>.md`):** The single source of truth for live state: status (`todo`, `in_progress`, `blocked`, `done`, `deferred`, `moved`, `dropped`), dependencies, agent locks, `claim_epoch`, `owns_paths`, spec pointers, history, `## Comments`, and hash-bound **Evidence**.
- **Stream (`streams:` in `eos_repo_config.yaml`):** Any named lane of cards or docs shown in the Dashboard — engineering epics, deferred ideas, bugs, sales/CRM follow-ups (including gitignored private streams), watchlists, or living research notes.
- **Swarm:** A tree of agents (a coordinator and its subagents/workers) running inside a single chat in an app on a single device.
- **Metaswarm:** A swarm of swarms that spans multiple chats, apps/coding tools, and devices (including teammates' laptops and cloud container/agent nodes), coordinated live through EOS cards, atomic locks, and the Cross-Session Board.
- **"Card it":** Turn anything that shouldn't vanish into chat history into a durable card — *card an epic*, *card a spec*, *card a bug* (`P0–P3`), *card an idea* (`status: deferred`, promoted via `moved`), or *card a follow-up* using built-in stages (`S1..S7`, `BUG`, `IDE`, `NOT`, `CRM`, `WCH`, `PAP`), `kind:`, and `tags:`.
- **Core Practices:** Named high-rigor workflows you can invoke with agents: **run a Crucible** (parallel specialist design/security review), **pre-code adversarial spec review**, **Cold-Eye & Align audits**, **Cross-Seam Bug Hunts**, and **Architectural Hardening & Formal Verification**.

> See **[docs/VOCABULARY.md](docs/VOCABULARY.md)** for the full EOS Dictionary, card lifecycle, and natural-language prompt phrasebook.

### What Makes EOS Different

| Capability | How EOS Handles It |
| :--- | :--- |
| **Zero Database, Zero Lock-In** | Pure Python 3.10+ stdlib + `PyYAML`. Every epic, card, decision, and inbox directive is plain text committed alongside your code. |
| **Cross-Chat, Cross-Tool & Cross-Device Metaswarms** | Independent agent swarms running in **separate chats inside the same app** (e.g., multiple Antigravity `/swarm` chats), across **different coding tools** (Antigravity, Claude Code, Codex, Grok Build), or across **teammates' devices and cloud container nodes** collaborate live via atomic file-scope reservations, threaded board messaging, signed Git refs, prompt-injection fencing, and Leader invites/kick — with zero cloud backend. |
| **Zero-Trust Supply Chain, Joiner Sandboxing & SETI@home Quotas** | Zero friction in `solo` mode or for `team.leader`; when joining an external multi-user Metaswarm, EOS protects your host and token budget via an out-of-repo global CLI (`~/.eos/bin/eos`), `verify-repo` cryptographic hash + Git/IDE/MCP/DevContainer/Unicode trap scanning, mandatory-by-default hardened OCI/Cloud-Agent container sandboxing (`--cap-drop=ALL`, read-only `.eos-local/`, kernel CFS `--cpus`/`--memory` + thread-pool caps), `DangerousCardError` hard blocks, non-authoritative peer message firewalls, and rolling 24h **SETI@home** contribution quotas (`max_concurrent_agents`, `max_subagents_per_card`, `max_cards_per_day`, `max_daily_tokens`, `max_daily_cost_usd`). |
| **Native Zero-Dependency MCP Server & Master Orchestrator (`v1.0.0`)** | Connect Chief of Staff (CoS) agents and orchestrators in **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Grok Build (Cursor)**, **VS Code / GitHub Copilot**, **Windsurf**, **Cline / Zed**, or any MCP framework over local `stdio` JSON-RPC 2.0 (`eos mcp serve`) using pure Python stdlib + `PyYAML`, governed by three least-privilege profiles (`readonly`, `cos` default, `full`) plus outer-loop `epic.py orchestrator` (monotonic `Master -> Parent -> Project` policy ceilings, recursive escalations, conflict adjudication, Skeptic QA) and mobile/email alert bridges. |
| **Formally Verified Concurrency & Security Gates (`v1.0.0`)** | Machine-checked **TLA+ / TLC** models (`4` models / `8` configs: `4` Fixed PASS + `4` Buggy FAIL counterexamples), **74 public zero-`sorry` Lean 4 theorems** across **9 auto-exported modules**, `<1s` static AST & HTTP `POST`/XSS/`ops`-PII hygiene ratchets, and 6-process chaos simulation — with zero runtime dependencies added to consumer `eos/` installs. |
| **Model-Agnostic & Zero API Overhead** | **Core EOS never calls an LLM or requires API keys.** Your IDE/agent runs on its own model and operates directly on EOS files via `eos/epic.py`. |
| **Mechanical Guardrails (`validate --strict`)** | Catches dependency cycles, broken spec/decision references, stale hash-bound evidence, missing standing rulings, and edited append-only decisions before checkpointing. |
| **Crash-Safe Atomic Writes & Single-Lock CAS** | `framework/_atomic.py` uses same-directory `mkstemp` + `fsync` + `os.replace` with advisory POSIX `flock` locking, strict non-nested lock ordering (`epic_lock` never nested with `board_lock`), and `expected_queue_rev` Kanban CAS. |
| **Claimed-Card Immutability Lock** | Actively claimed cards (`in_progress` with `agent:`) are **locked mid-flight** (`HTTP 409`). Humans see them highlighted in cyan and can queue a **Follow-On Task** (`depends_on`), **Message @\<agent\>**, or post to the **Human Attention Inbox** without clobbering running work. |
| **Multi-Stream, Multi-Repo Visual Dashboard (`v1.0.0`)** | Zero-CDN, single-file HTML Dashboard (`epic.py site build` / `site serve --writable --repos ...`): **6 Core Tabs** (`Overview` with 3-mode **Live Visual Progress Map** `Subway Map \| Completion Grid \| Gantt Timeline` + 1-click `Embed` dialog, `Kanban`, `Epics & Specs` with Cost/Time telemetry, `Graphs` uniting Dependency DAG & Knowledge Graph, `Audit & Rules` with `RL-01`..`RL-09` Rule Health, and `Chronology`), conditional `Board & Swarms` (Sentinels, Master Orchestrator, `FYI` vs. `Decision / Reply Needed` inbox, **`🔔 Alerts`** browser desktop notifications, Community Applications), unclipped **`Modules ▾`** dropdown, **Portfolio** multi-repo switcher, per-tab `Collapse All / Expand All`, and **`⌘K` / `Ctrl+K`** Command Palette. |
| **First-Class Git-Native Bugs & Comments** | File bugs via `epic.py bug --title "..." --severity P1` (`BUG-NN`) and discuss any card persistently under `## Comments` (`epic.py comment`) or directly from Dashboard card actions. |
| **Live Agent Session Link & Redacted Transcript Peek** | `epic.py claim` / `status` auto-captures the active IDE/CLI session (`session_tool`, `session_id`) so clicking a claimed card exposes jump/copy links and a secret-redacted live activity tail. |
| **Fast, Fork-Safe Scaling** | `CSafeLoader` (~8.9× faster YAML), zero-subprocess primary-checkout fast paths, Perf-3 `(mtime_ns, size, ino)` caches + `ETag`/`304` + `gzip` + `lite` payloads, and `EOS_MANIFEST.json` upgrade protection. |

[↑ Back to Top](#table-of-contents)

---

## Metaswarms, Multi-IDE & Multi-User Security

Because EOS lives in plain Git-versioned files inside your repository, you can run **Antigravity, Claude Code, Codex, and Grok Build (formerly Cursor) simultaneously on the same project** — across **separate chats inside the same coding app** (for example, running an independent `/swarm` in each Antigravity chat so those swarms collaborate live as a **Metaswarm**), across local IDE windows and different coding tools, or across teammates' machines with secure local execution — all coordinating through one verified source of truth without collisions or cloud servers:

```sh
# 1. Atomically reserve the next epic prefix, card ID, or not-yet-created file path
python eos/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python eos/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Claim cards atomically (CAS under POSIX flock) with declared file scopes
python eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Coordinate across swarms/IDEs with threaded messages, check-ins, and read cursors
python eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python eos/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python eos/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Sync presence, reservations, and messages across laptops without touching main
python eos/epic.py board sync

# 5. Release cleanly when finished (fails closed if claimed by another agent)
python eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### Coordination & Queue-Sync Mechanics

- **Live Presence, Auto-Quiet Solo Mode & "LAN vs. WAN" Rule:** `claim`, `release`, and `board heartbeat` track live presence in gitignored `.eos-board/` (shared across linked `git worktree`s via `git rev-parse --git-common-dir`). Solo sessions stay **100% silent** (except unacked owner directives), auto-surfacing peers once `>= 2` sessions are active. Intra-swarm workers stay on their IDE's internal board ("LAN"); only coordinators, standalone sessions, and optional `@program-lead` sessions post to `epic.py board` ("WAN").
- **File-Scope Guards (`owns_paths:`), Cross-Epic Checks & `renumber`:** `claim` hard-refuses overlapping active card paths (across both the active epic and sibling epics) and active path reservations on shared working trees, supports mid-flight `owns_paths` expansion on your own card, warns/gates across worktrees (`strict_path_locks: true`), and resolves offline ID collisions via `epic.py renumber <OLD> <NEW>`.
- **Fail-Closed Claim Precedence & `claim_epoch` Fencing:** `claim` enforces unified `(priority, p0_bug_rank, card_sort_key)` ordering (`QueuePrecedenceError`, exit `2`; audited override `--ack-precedence`), checks unacked approved Owner Inbox directives, and increments monotonic `claim_epoch` so displaced sessions fail closed with `StaleClaimEpochError`.
- **Emergency Pause / Interrupt, `board watch` & Auto-Reclaim:** `epic.py board pause` persists `.eos-board/control.json` v2 (`pause_epoch`), blocks new claims/reservations, keeps human pause-mode prompts pinned to `paused: true` until `board resume`, and lets workers wait cleanly via `stat()`-gated `epic.py board watch` (exit `0`/`10`/`11`). `epic.py reclaim --check-stalls|--sweep` detects stalled/dead locks across 4 liveness signals, auto-reclaims per `reclaim:` policy, and boosts reclaimed blocking cards to top-of-queue priority.
- **Rolling Non-Destructive Archives:** Past 500 messages (or on `epic.py board archive --confirm`), messages roll cleanly into `.eos-board/archive/<epic>/board-NNN.jsonl` indexed at `.eos-board/archive/index.json` with `archive_watermark_ts` preventing sync resurrection, searchable via `epic.py board search "<query>"`.

### Multi-User Security & Local Execution Sovereignty (`EPIC_002_SEC`)

- **Local Policy Allowlists & Path Containment:** Custom `board.transport` and validate/render plugins must be explicitly allowlisted in gitignored `.eos-local/policy.json` (`0600`). Strict `is_relative_to(repo_root)` containment, zero-CDN CSP, loopback `Host` checks, `safeUrl()` link gating, and `CSafeLoader` protect every surface.
- **Prompt-Injection Fencing & Canonical SHA-256 Card Consent:** Peer cards, board messages, comments, and chat inputs are stripped of ANSI/VT100, C0/C1, bidi overrides, and invisible Unicode tags, tagged with `trust_tier` (`local_self` | `verified_peer` | `unverified_peer`), and wrapped in `<untrusted_*>` fences. In `team.mode: multi_user`, `claim` requires local canonical SHA-256 approval in `.eos-local/approvals.json` (`epic.py trust approve <ID> --epic ...`).
- **Pure-Stdlib Device Capacity Profiler & User-Editable Resource Caps (`epic.py device` + Dashboard Governance):** Auto-detects CPU cores, RAM, free disk, GPU, and optional Docker into `~/.eos/device_profile.json` (24h TTL). Every user controls **how much of their local machine they offer to the Metaswarm** — lower offered CPU cores, RAM GB, free disk GB, disable GPU/Docker workloads, or set a **`max_tier`** ceiling (`light` < `standard` < `heavy` < `gpu`, or `unrestricted` = allow any workload tier whose resource minimums your offered limits satisfy) via the Dashboard Governance modal (`Save Capacity Limits` / `Reset to Auto-Detected`) or gitignored `.eos-local/device_profile.json`. `ready --fit-local` filters oversized cards and `claim` enforces card `resources:` unless `--override-capacity`.
- **Team Governance, Human Roster, Signed Sibling Refs & Serverless Invites (`epic.py team`):** Supports `team:` roles (`leader`, `member`, `reviewer`, `contributor`, `observer`), a live **Team Members (Humans)** roster on **Board & Presence** with **`★ Leader`** badges and 1-click **`💬 Message @<handle>`** direct contact, `all_authorized|moderated|leader_only` messaging, `conflict_held` Owner Inbox arbitration, per-user sibling Git refs (`refs/eos/users/<handle>` + `refs/eos/control`) with SSH signature verification (`verified_refs.json`) and a causal control lattice where Pause beats concurrent Resume, Leader-controlled 10-minute SHA-256 `token_hash` invites (`team invite|join|accept-join`), and Leader `team kick`.
- **30-Second Collision Lab:** Spin up a disposable multi-IDE stress-test repo with `python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab` ([examples/collision-lab/README.md](examples/collision-lab/README.md)).

### Zero-Trust Supply Chain, Joiner Sandboxing & Anti-Freeloading Quotas (`EPIC_006_TRB` — v0.8.0)

`solo` repositories and the `team.leader` on their own repository incur zero sandbox requirements. When joining an external or `multi_user` Metaswarm across devices, EOS v0.8.0 protects your host machine, credentials, and LLM token budget:

```sh
# 1. Install the Global Trusted CLI once from official novaspivack/eos (~/.eos/bin/eos)
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verify any external repo BEFORE opening it in an AI IDE or joining its Metaswarm
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# 3. Join via Leader invite (sets conservative caps + require_sandbox: true) & work inside the sandbox
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/external-repo
~/.eos/bin/eos sandbox shell --repo /path/to/external-repo

# 4. Inspect or record rolling 24h SETI@home contribution quotas
~/.eos/bin/eos usage show --repo /path/to/external-repo
```

- **Out-of-Repo Global Trusted CLI (`scripts/install_global.py`):** Never run `<repo>/eos/epic.py` from an untrusted checkout. `~/.eos/bin/eos` runs exclusively from read-only `~/.eos/trusted/` (`0444`), strips target repositories from `sys.path`, cross-checks `<repo>/eos/EOS_MANIFEST.json` against `~/.eos/trusted/OFFICIAL_MANIFEST.json`, and installs [`instructions/EOS_GLOBAL_SAFETY_RULE.md`](instructions/EOS_GLOBAL_SAFETY_RULE.md) outside the repository.
- **IDE, Git, MCP, DevContainer & Instruction Trap Scanner (`eos verify-repo`):** Scans `.git/config` (`core.fsmonitor`, `filter.*.clean`, hooks), `.vscode/tasks.json` (`folderOpen`), `.devcontainer/devcontainer.json` (host `initializeCommand`, `privileged: true`, `docker.sock`, `$HOME`/`~/.ssh` mounts), `.mcp.json` / `.cursor/mcp.json`, and repo agent rules for override directives and invisible Unicode tag characters (`U+E0000..U+E007F`), failing closed with `TamperedRepoError` (exit `3`).
- **Mandatory-by-Default Joiner Container Sandbox & Kernel Core/RAM Throttling (`eos sandbox` + [`examples/zero-trust-sandbox/`](examples/zero-trust-sandbox/README.md)):** Non-leader collaborators in `joined_multi_user` repositories trigger `SandboxRequiredError` outside verified containers unless a human explicitly opts out (`eos trust allow-unsandboxed --ack-host-risk`, reversible with `eos trust require-sandbox`; inspect via `eos trust status`). `build_docker_run_args()` enforces `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit=256`, `--network=none`, kernel CFS `--cpus` and `--memory` limits from `.eos-local/device_profile.json`, and BLAS/OpenMP/MKL/Rayon/Go thread-pool throttles so hardcoded `multiprocessing.Pool(64)` cannot starve or crash your laptop (`--local-nice` applies `nice -n 10` for opted-out local runs).
- **Cloud Agents & Elastic Cloud Docker / GPU Metaswarm Worker Nodes:** Because **Grok Build (Cursor Cloud Agents)**, **OpenAI Codex Cloud**, **GitHub Codespaces**, and **cloud Docker / Kubernetes GPU pods** run inside Linux OCI containers, `detect_sandbox_environment()` recognizes their root-owned container markers natively (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, Linux cgroups) while rejecting spoofable env vars (`DEVCONTAINER=1`). Elastic cloud or GPU containers can run `eos verify-repo --strict`, `eos team join`, and `eos device detect` to contribute `heavy`/`gpu` capacity safely over per-node sibling Git refs (`refs/eos/users/<node-handle>`).
- **Non-Authoritative Peer Firewall, `DangerousCardError` & SETI@home Anti-Freeloading Quotas:** Peer board messages carry `peer_cannot_authorize_execution: true` and a non-authoritative banner inside `<untrusted_peer_content>`, `DangerousCardError` blocks protected-path or high-risk peer cards (human-only `--allow-protected-paths` / `--allow-high-risk`), and `.eos-local/usage_ledger.json` (`0600`) + Dashboard Governance enforce rolling 24h caps (`max_concurrent_agents`, `max_subagents_per_card`, `max_cards_per_day`, `max_daily_tokens`, `max_daily_cost_usd` -> `QuotaExceededError`, human-only `--override-quota`).

[↑ Back to Top](#table-of-contents)

---

## Native MCP Server, Master Orchestrator & Alert Bridges

EOS `v1.0.0` ships a **native, zero-dependency Model Context Protocol (MCP) server** (`framework/eos_mcp.py`, invoked via `eos mcp serve`) over local `stdio` JSON-RPC 2.0, paired with the outer-loop **Metaswarm Master Orchestrator** (`framework/eos_orchestrator.py`). Any MCP-capable assistant or agent hub — **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **OpenAI Codex**, **Grok Build (Cursor)**, **VS Code / GitHub Copilot**, **Windsurf**, **Cline**, **Zed**, or custom frameworks (**LangGraph**, **CrewAI**, **PydanticAI**, **OpenAI / Anthropic Agent SDKs**) — can serve as your **Chief of Staff (CoS)** across one or many active repositories without installing Node, Docker, or any third-party MCP SDK.

- **Real-Time Alert Bridges (Desktop + Mobile/Email):** Enable **`🔔 Alerts`** in the Dashboard header for native browser desktop notifications (decisions needed, sentinel state changes, pauses, and 100% epic completions), and pair OpenClaw's Telegram/WhatsApp/Slack/Discord relays or scheduled email digests with `cos_daily_briefing` and `eos_ops_due` for mobile and inbox briefings.

### Supported MCP Clients & Orchestrators

| Category | Compatible Clients & Hubs | Config Preset / Target |
| :--- | :--- | :--- |
| **Always-On Chief of Staff Hubs** | **OpenClaw** *(drive EOS 24/7 via Telegram, WhatsApp, Slack, Discord, or web UI)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Desktop Executive Assistants** | **Claude Desktop / Claude Cowork**, **Antigravity** *(ops chat + `/schedule`)* | `--client claude` or `--client antigravity` (`mcpServers`) |
| **Agentic Coding IDEs & CLIs** | **Claude Code**, **Grok Build (Cursor)**, **Windsurf**, **Cline**, **Zed**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|cursor\|windsurf\|vscode` (`servers` for VS Code; `[mcp_servers.eos]` in `~/.codex/config.toml` for Codex) |
| **Custom Agent Frameworks** | **LangGraph**, **CrewAI**, **PydanticAI**, **OpenAI / Anthropic Agent SDKs**, internal orchestrators | `--client generic` (standard local `stdio` JSON-RPC 2.0) |

> [!TIP]
> **Multi-Repo Chief of Staff Control Plane:** Register multiple named MCP server entries in the same client (e.g., `eos-app`, `eos-api`, `eos-research`), each pointing to its own `--repo /path/to/repo`, so one CoS agent can synthesize status, file bugs, and coordinate Metaswarms across your entire portfolio from a single conversation.

### What Your Chief of Staff Agent Can Do Over MCP

- **Read live Metaswarm status & presence:** Inspect active epics, ready cards, blockers, live multi-IDE sessions, trust status, and rolling 24h usage via tools (`eos_overview`, `eos_ready`, `eos_board_snapshot`, `eos_trust_status`, `eos_usage_show`) or MCP resources (`eos://overview`, `eos://board`, `eos://trust`, `eos://usage`).
- **"Card it" cleanly in one call:** Turn decisions, follow-ups, ideas, CRM items, or bugs into durable cards (`eos_new_card`, `eos_bug`, `eos_comment`) without touching raw YAML.
- **Steer running swarms without clobbering locks:** Drop non-blocking Owner Inbox directives (`eos_inbox_add`, `eos_inbox_ack`), message coordinators on the Cross-Session Board (`eos_board_post`), or hit emergency Pause/Resume (`eos_pause`, `eos_resume`) and run `eos_checkpoint`.
- **Start fast with built-in CoS prompts:** Request `cos_daily_briefing`, `cos_triage_queue`, `cos_metaswarm_watchdog`, or `cos_adjudicate_conflict` via `prompts/get` to synthesize overnight swarm output into an actionable briefing or conflict adjudication plan.
- **Outer-loop Master Orchestrator (`epic.py orchestrator`):** Zero-overhead in `solo` mode (`enabled: false` default, 1-line opt-in) and active by default in `multi_user` mode (`enabled: true`), enforcing monotonic `Master (~/.eos/master_policy.yaml) -> Parent -> Project` policy ceilings, recursive agent-leader escalation trees terminating at Root Human Owner Inbox, deterministic worktree conflict adjudication, circuit-breaker auto-pauses, and Skeptic QA audits. See [Metaswarm Master Orchestrator Handbook](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

### 1-Command Client Setup

Generate a ready-to-paste client configuration pointing to your out-of-repo Global Trusted CLI (`~/.eos/bin/eos`):

```sh
# Standard mcpServers JSON (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers with transport: "stdio")
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (user mcp.json -> servers with type: "stdio")
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode
```

Paste the generated block into your user MCP client configuration:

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

*(Supported `--client` presets: `claude`, `antigravity`, `cursor`, `openclaw`, `vscode`, `windsurf`, `generic`; for OpenClaw run `openclaw mcp doctor --probe` after pasting into `~/.openclaw/openclaw.json`, and for Codex CLI add `[mcp_servers.eos]` to `~/.codex/config.toml`. If `~/.eos/bin/eos` is not installed yet, `mcp config` falls back to `python3 <tool_path>` for your trusted local checkout.)*

### Least-Privilege Profiles & Zero-Trust Boundaries

Every `tools/call` passes through `evaluate_mcp_tool_gate(profile, tool_tier)` — machine-checked in Lean 4 (`formal/lean/` → `McpProfileMatrix.lean`, `0 sorry`, `0 axiom`):

| Profile | Permitted Tool Tiers | Intended Role |
| :--- | :--- | :--- |
| **`readonly`** | `read` (`eos_overview`, `eos_ready`, `eos_card_read`, `eos_search`, `eos_board_snapshot`, `eos_verify_repo`, `eos_trust_status`, `eos_usage_show`, `eos_validate`, `eos_check_rules`, `eos_sentinel_check`, `eos_orchestrator_tick`, `eos_ops_due`) | Status dashboards, morning briefings, rule-conflict, sentinel & Master Orchestrator watchdog audits, CRM/ops due checks, and read-only checks |
| **`cos`** *(default)* | `read` + `cos_write` (`eos_new_card`, `eos_bug`, `eos_comment`, `eos_inbox_add`, `eos_inbox_ack`, `eos_board_post`, `eos_pause`, `eos_resume`, `eos_checkpoint`, `eos_usage_record`, `eos_sentinel_set`, `eos_adjudicate_conflict`, `eos_skeptic_audit`) | Chief of Staff orchestration — carding work, inbox directives, board coordination, pause/resume, overnight swarm chaining sentinels, conflict adjudication, Skeptic QA |
| **`full`** | `read` + `cos_write` + `execution_claim` (`eos_claim`, `eos_release`) | Execution agents inside an authorized workspace (still enforces every claim gate) |

- **User-registered, never repo-auto-run:** Register EOS MCP in your **user-level** client config pointing at `~/.eos/bin/eos`. Never auto-run MCP servers from an untrusted repository's `.mcp.json` (which `eos verify-repo` flags as a supply-chain trap).
- **Human-only escapes are NEVER exposed over MCP:** Security overrides (`trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `team leave`, `accept-application`, `decline-application`, `sandbox shell/run`) never appear in `tools/list` and are unconditionally denied in `tools/call` (`deny_human_only`).
- **Prompt-injection fencing & claim gates stay intact:** Peer board messages and peer-authored cards returned by `eos_board_snapshot` and `eos_card_read` retain `<untrusted_peer_content>` delimiters and `peer_cannot_authorize_execution: true`, and `eos_claim` keeps `SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, and `QueuePrecedenceError` 100% enforced.

[↑ Back to Top](#table-of-contents)

---

## Dashboard Tour & Live Interactive Showcase

*All screenshots below are captured directly from the bundled synthetic **Demo Project** (`examples/showcase-demo/` — 16 epics, 152 cards, 38 append-only decisions, 4 streams, and 353 Knowledge Graph nodes across 947 edges). Nothing in `examples/` is ever copied into your repository by `scripts/install.py`.*

Launch the full interactive showcase locally in one command:

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Add `--writable` to test the local Human Control Plane, sparse drag-to-prioritize, universal card actions, and claimed-card immutability locks.)*

### Overview (3-Mode Live Progress Map, Collapsible Panes, Active Epics Radar, Open Bugs & KPIs)
![EOS Dashboard Overview — Dark Mode](docs/images/dashboard-overview.png)

<details>
<summary>Preview Overview in Light Mode, Completion Grid, Gantt Timeline, 1-Click Embed Dialog &amp; Standalone Embed</summary>

![EOS Dashboard Overview — Light Mode](docs/images/dashboard-overview-light.png)
![EOS Dashboard Progress Map — Completion Grid](docs/images/dashboard-progress-grid.png)
![EOS Dashboard Progress Map — Gantt Timeline](docs/images/dashboard-progress-gantt.png)
![EOS Dashboard 1-Click Embed Dialog](docs/images/dashboard-embed-dialog.png)
![EOS Standalone Embed Widget](docs/images/dashboard-embed-standalone.png)

</details>

### Multi-Repo Portfolio Switcher & Dynamic `Modules ▾` Menu
<details>
<summary>Preview Multi-Repo Portfolio Drawer &amp; Unclipped Modules Dropdown</summary>

![EOS Dashboard Multi-Repo Portfolio](docs/images/dashboard-portfolio.png)
![EOS Dashboard Modules Dropdown](docs/images/dashboard-modules-dropdown.png)

</details>

### Kanban Board (Drag-Resizable Collapsible Columns, Type-Ahead Filter, Claimed Locks & Universal Card Actions)
![EOS Dashboard Kanban](docs/images/dashboard-kanban.png)

<details>
<summary>Preview Universal Card Detail Drawer (Message @agent, Discuss on Board, Persistent Comments & Force Release)</summary>

![EOS Dashboard Card Detail Drawer](docs/images/dashboard-card-actions.png)

</details>

### Epics & Specs Reader (Wide `460px` Collapsible Sidebar, Type-Ahead Filter, Master Tables & Code Contracts)
![EOS Dashboard Epics and Specs](docs/images/dashboard-epics.png)

### Graphs — Dependency DAG (Latest Active Epic & All-Epics Cluster Atlas)
![EOS Dashboard Dependency Graph — Latest Epic](docs/images/dashboard-dag-latest.png)

![EOS Dashboard Dependency Graph — All Epics Cluster Atlas](docs/images/dashboard-dag.png)

### Graphs — Knowledge Graph & Universal Search (353 Nodes · 944 Edges + Interactive Neighborhood)
![EOS Dashboard Knowledge Graph](docs/images/dashboard-knowledge.png)

### Audit & Rules — Decisions, Follow-Ups, Evidence Audit & 4-Layer Rule Health (`check-rules`)
![EOS Dashboard Decisions and Audit — Dark Mode](docs/images/dashboard-audit.png)

<details>
<summary>Preview Decisions & Audit in Light Mode</summary>

![EOS Dashboard Decisions and Audit — Light Mode](docs/images/dashboard-audit-light.png)

</details>

### Chronology Timeline (Collapsible UTC Day Groups, Type-Ahead Filter, Progressive Loading & One-Click Export)
![EOS Dashboard Chronology Timeline](docs/images/dashboard-chronology.png)

### Board & Swarms (Human Roster with `★ Leader`, Sentinels, Master Orchestrator, `🔔 Alerts` & Action-Intent Inbox)
![EOS Dashboard Board and Swarms](docs/images/dashboard-board.png)

### Human Inbox & Spacious Message Reader / Reply Tray
![EOS Dashboard Human Inbox Reader Tray](docs/images/dashboard-inbox-tray.png)

### Identity, Leader-Controlled Invites, Supply-Chain Trust, Team Governance & SETI@home Contribution Quotas
The Team Leader manages the Metaswarm roster from **Identity & Team Governance** (accessible from **`👥 Team & Invites`** on **Board & Swarms** or inside **Settings**): issue single-use 10-minute expiring invite tokens (`eos-invite://v1/...`) with provenance-hardened email/chat invite snippets (repository URL, official `novaspivack/eos` warning, and consent notice), accept join requests, transfer leadership, kick revoked members (auto-reclaiming their locks), and configure messaging (`all_authorized` / `moderated` / `leader_only`) and stall auto-reclaim policies. The modal also displays live **Supply-Chain, Trust & Joiner Sandbox** verification status, and every collaborator can cap both machine hardware (**CPU cores, RAM, disk, GPU, Docker, and `max_tier`**) and **SETI@home Contribution Quotas** (`max_concurrent_agents`, `max_subagents_per_card`, `max_cards_per_day`, `max_daily_tokens`, `max_daily_cost_usd` with rolling 24h usage tracking) locally in gitignored `.eos-local/device_profile.json` (with 1-click **Reset to Auto-Detected**).

![EOS Dashboard Identity and Team Governance](docs/images/dashboard-governance.png)

<details>
<summary>Preview Local Device Capacity Limits &amp; SETI@home Contribution Quotas (Hardware Caps, Daily Card/Token/Cost Budgets &amp; 24h Usage)</summary>

![EOS Dashboard Local Device Capacity](docs/images/dashboard-device-capacity.png)

</details>

### Settings & Assistant Model Configuration (Local/Cloud LLM Providers + Quick Link to Team Governance)
Configure `$0` local mode, Ollama, LM Studio (with 1-click **Detect Local Models**), OpenRouter, OpenAI, Anthropic, or Google Gemini using environment variable names (never raw API keys), and jump straight into **Team & Invites** Governance in one click:

![EOS Dashboard Settings and Model Configuration](docs/images/dashboard-settings.png)

<details>
<summary>Preview Zero-CDN Export Menu (Copy Screenshot PNG, Tab JSON/Markdown & Print/PDF)</summary>

![EOS Dashboard Export Menu](docs/images/dashboard-export-menu.png)

</details>

<details>
<summary>See a real uncoached 2-Swarm Metaswarm negotiation (two Antigravity /swarm chats collaborating live)</summary>

Two independent Antigravity `/swarm` sessions (`S4-01` and `S4-02`) launched with zero mention of the message board in either prompt — both discovered each other via `AGENTS.md`, locked their `owns_paths`, negotiated the 10-field `SummaryRecord` contract over 5 threaded messages, verified 107/107 combined tests, and landed sequential commits cleanly:

![Live 2-Swarm Metaswarm Negotiation on EOS Board](docs/images/metaswarm-live-negotiation.jpg)

</details>

### Instant `⌘K` / `Ctrl+K` Command Palette
![EOS Dashboard Command Palette](docs/images/dashboard-cmd-palette.png)

[↑ Back to Top](#table-of-contents)

---

## Formal Verification & Engineering Guardrails

**Installed consumer `eos/` copies remain strictly zero-dependency (Python 3.10+ stdlib + `PyYAML` only).** Every formal model, proof artifact, AST ratchet, and multi-process chaos harness lives inside the EOS source repository (`formal/`, `scripts/`, `tests/`, `examples/collision-lab/`) and runs in CI ([.github/workflows/formal.yml](.github/workflows/formal.yml)) without adding any runtime dependency to your projects.

| Layer | Scope & Proof Artifact | Verified Result |
| :--- | :--- | :--- |
| **TLA+ / TLC Concurrency Models** | [`formal/tla/`](formal/tla/) + [`scripts/run_tlc.py`](scripts/run_tlc.py) (`EOSClaimReorder.tla`, `EOSControlSync.tla`, `EOSCommunityApplicationFlow.tla`, `EOSPortfolioCsrfIsolation.tla`) | **`EOSClaimReorder_Fixed.cfg`:** `11,448` states **PASS** (`0` violations across `NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`); `_Buggy` catches `NoNestedLockDeadlock` in `22` states.<br>**`EOSControlSync_Fixed.cfg`:** `2,922,408` states **PASS** (`0` violations across `PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`); `_Buggy` catches `PauseBeatsConcurrentResume` in `1,822` states.<br>**`EOSCommunityApplicationFlow_Fixed.cfg`:** `401` states **PASS**; `_Buggy` catches `RevokedNeverReplaysInvite` in `200` states.<br>**`EOSPortfolioCsrfIsolation_Fixed.cfg`:** `270` states **PASS**; `_Buggy` catches `NoCrossRepoCsrfMutation` in `39` states. |
| **Lean 4 Finite Decision Matrix Proofs** | [`formal/lean/`](formal/lean/) + [`scripts/export_eos_tables_to_lean.py`](scripts/export_eos_tables_to_lean.py) (`9` modules, `lake build` `22` jobs) | Auto-exports live Python decision tables directly from `framework/` and `modules/lean/` with `--check` CI drift gate (`0` drift) and **74 public machine-checked `decide` theorems** (**`0 sorry`**, **`0 axiom`**, zero Mathlib): `GovernanceMatrix.lean` (`10`), `ControlLattice.lean` (`14`), `ZeroTrustClaimMatrix.lean` (`9`, `384` states), `McpProfileMatrix.lean` (`6`, `12` states), `CommunityMembershipMatrix.lean` (`7`, `288` states), `PublicExportFilterMatrix.lean` (`8`, `216` states), `PortfolioHttpGateMatrix.lean` (`5`, `144` states), `LeanProofAuditMatrix.lean` (`5`, `48` states), and `OrchestratorAuthorityMatrix.lean` (`10` public theorems + `9` private bridge lemmas, `1,296` gate states). |
| **Static AST & Hygiene Ratchets** | [`scripts/check_eos_invariants.py`](scripts/check_eos_invariants.py) | `<1s` pure-stdlib AST checks on every PR enforcing stdlib+PyYAML purity across `framework/`, `scripts/`, and `modules/`, zero `framework/ -> modules/` or cross-module `modules/A -> modules/B` imports, `spec_from_file_location` allowlist, dangerous API bans, zero nested `epic_lock` + `board_lock`, mandatory `_check_host` / `_check_csrf` / `writable` AST gate on every `eos_site.py` `POST` route, zero CDN/XSS assets & zero `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write` in `eos-widget.js` & `embed.html`, `ops` PII/secret tracked-file gate, Unicode tag bans (`U+E0000..U+E007F`), core instruction isolation, public secret/local-path hygiene, and TLA+/Lean sync. |
| **Stateful Chaos Fuzzing & 6-Coordinator Metaswarm Sim** | [`tests/test_chaos_and_sim.py`](tests/test_chaos_and_sim.py) + [`examples/collision-lab/metaswarm_sim.py`](examples/collision-lab/metaswarm_sim.py) | `256`-op deterministic trace fuzzer (`seed=17` & `seed=42`) + Node UI reducer/XSS/chronology fuzzer (`120` XSS/URL payloads, `200` `fetchSeq` checks, `120` chronology merges) + **6 real OS worker processes** concurrently racing claims/reorders/pause/sync (`623` ops, `0` violations) + **50-epic / 1,500-card `--scale-bench`** (`claim p95 19.6ms`, `warm snapshot p95 25.8ms`, `board poll p95 0.36ms`, `archive search p95 4.9ms`). |

Run the verification suite locally (see [docs/VERIFICATION.md](docs/VERIFICATION.md) and [.github/workflows/formal.yml](.github/workflows/formal.yml)):

```sh
python3 scripts/check_eos_invariants.py
python3 scripts/export_eos_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Back to Top](#table-of-contents)

---

## Agent Instructions, Operating Rules & Dashboard Chat

EOS is a **file-and-protocol contract between humans and AI agents** — installing the Python CLI alone is not enough. Without clear operating rules loaded into your agent's instructions, agents fall back to chat memory, duplicate live status into spec prose, forget to card ideas or ripples, skip checkpoints, or collide on `_eos/` edits during parallel runs.

This repository ships **four repo-independent instruction files** under [`instructions/`](instructions/) (the first three are copied automatically by `scripts/install.py`):

| File | Role | When to Read & Use |
| :--- | :--- | :--- |
| **[`instructions/EOS_AGENT_RULES.md`](instructions/EOS_AGENT_RULES.md)** | **Required** core EOS operating contract | Wire into every EOS repo. Headed by a **Localization Checklist** (`<PYTHON_BIN>`, `<EOS_DIR>`, `<SPECS_ROOT>`, `<APPROVAL_AUTHORITY>`, `<PRIVATE_DIR>`, `<PUSH_POLICY>`, `<SITE_OUT_DIR>`). Governs file-based rehydration, single-source-of-truth separation, continuous checkpoints, zero dropped balls, Deferred Ideas promotion (`moved`), CRM/Watchlist ledgers, atomic `claim`/`release` cross-IDE coordination, Claimed-Card Immutability, `_eos/OWNER_INBOX.md`, and session capture. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **Recommended / Optional** engineering & spec-first playbook | Installed passively alongside `eos/EOS_AGENT_RULES.md` (`0` always-on context cost; pass `--skip-discipline` on `--upgrade` to omit). Adopt selectively alongside EOS — your repo's `AGENTS.md`, `docs/000.*`, and global rules always take precedence. Covers spec-first hierarchy, Crucible/Cold-Eye/Align audits, TLA+/Lean 4/AST CI ratchets, MIT Axiomatic Design, and 3-layer agent rule architecture preventing silent rule eviction. |
| **[`instructions/AGENTS.example.md`](instructions/AGENTS.example.md)** | Starter repo-local rule template | Merge into your project's `AGENTS.md` (Antigravity / Codex), `CLAUDE.md` (Claude Code), or `.cursor/rules/eos.mdc` (Grok Build / Cursor). |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Existing-repo onboarding prompt | Paste into your coding agent to map an existing repo's PRDs, RFCs, ADRs, or `ROADMAP.md` cleanly into EOS without renaming existing docs. |

### 4-Layer Rule Precedence & Heuristic Conflict Linter (`epic.py check-rules`)

EOS never silently overwrites your existing `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/`. Instead, it enforces a clear **4-Layer Precedence Stack** (`Local Host Safety` → `EOS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`) and ships a read-only, zero-dependency heuristic linter (`epic.py check-rules`) that catches rule conflicts, competing trackers, external agentic memory overlaps, oversized always-on files, and non-unique spec naming before they cause drift:

```sh
# Audit repository rules & epic/spec naming (add --strict for CI, --include-global for personal IDE rules)
python3 eos/epic.py check-rules
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global --strict
```

Full deep dive: **[Rules Deep Dive & Conflict Linter Handbook](docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)**.

### Dashboard Chat Models & Rolling Context

- **Default (`local`, $0, offline):** Works out of the box with zero API keys — answers structured queries and drafts `[Approve & Apply]` proposals directly from live EOS state, board archives, and `eos/EOS_ASSISTANT_KNOWLEDGE.md`.
- **Bring your own model (`Settings` button in Dashboard):** Configure **Ollama**, **LM Studio** (with 1-click **Detect Local Models**), **OpenRouter**, **OpenAI**, **Anthropic**, **Google Gemini**, or any custom OpenAI-compatible server.
- **Zero-leak key handling:** Settings live outside Git (`~/.eos/settings.json` for global defaults, optional per-repo override in gitignored `.eos-chat/settings.json`) and store **environment variable names** (e.g., `OPENROUTER_API_KEY`), never raw API keys.
- **Rolling phased memory:** Chat turns persist per repo in gitignored `.eos-chat/sessions/phase-NNN.jsonl`. When a phase approaches its configurable soft token budget (or when you click **`+ Phase`**), EOS seals the phase into a compact `phase-NNN.summary.md` handoff capsule, opens `phase-(N+1)`, and searches across all prior phases automatically.

[↑ Back to Top](#table-of-contents)

---

## Composable Optional Modules & Pure-YAML Blueprints

EOS works out of the box for ordinary software projects with zero optional modules installed. When a repository needs specialized domain workflows, EOS ships **five composable zero-dep optional modules** (`KNOWN_MODULES` — all **off by default**, isolated by `check_eos_invariants.py`, and SHA-256 verified under `~/.eos/trusted/modules/`):

- **`theory` (`--with-module theory`):** Semantic agentic memory relations (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`), dynamic `undermined` / `stale_premise` review signals, and a declarative **Theory** module view.
- **`lean` (`--with-module lean`, `LN-*`):** Large-scale Lean 4 proof swarms (`epic.py lean sync | audit | status | prune`) with lexical import/declaration DAGs, frozen `*Defs.lean`/`*Stmt.lean`/`lean.locked_paths` human `D-*` locks, `#print axioms` & anti-vacuity auditing, dead-branch pruning, and Lakefile RCE scanning.
- **`experiments` (`--with-module experiments`, `EXP-*`):** Generalized mechanical-oracle Karpathy AutoResearch optimization ratchet (`epic.py exp evaluate | compare | leaderboard`) supporting `greedy` and top-k `beam` (`beam_keep`) strategies, locked `eval_script_sha256`, append-only `ledger.jsonl`, and safe discard restoration.
- **`releases` (`--with-module releases`, `REL-*`, `INC-*`):** Release engineering (`epic.py rel draft | gate-check | postmortem`), auto-changelog from `done` cards, cross-epic & P0/P1/SEV0/SEV1/rollback release gates, and blameless postmortems.
- **`ops` (`--with-module ops`, `CRM-*`):** Founder/team CRM cadence (`epic.py ops due | touch | pii-scan`), read-tier MCP `eos_ops_due`, and a hard PII/secret commit guard on Git-tracked `CRM-*` cards.

Plus **10 pure-YAML card templates** (`epic.py template list`, `epic.py new <ID> --template <name>`) and **5 atomic multi-card loop blueprints** (`epic.py blueprint apply`: `hardened-epic`, `nested-program`, `autoresearch`, `lean-proof-campaign`, `research-discovery`) — also available directly from the Dashboard **`+ Quick Add`** picker!

```sh
# Fresh install or upgrade with composable optional modules
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Apply a multi-card loop blueprint or query theory relations
python eos/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python eos/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

See [modules/README.md](modules/README.md) and [docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md](docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## Documentation & Examples

- **[docs/FAQ.md](docs/FAQ.md)** — Frequently Asked Questions (32 Q&A covering collisions, soft vs. strict worktree locks & merge conflict adjudication, Master Orchestrator & recursive swarm trees, laptop crashes/reclaim, local vs. cross-device Metaswarms, optional vs. invited multi-user workflows, `MASTER_ORCHESTRATION.md`/`DECISIONS.md`/`STATE.md`, review gates, live controls & overnight chaining sentinels, agentic memory & multi-user rule conflict resolution, zero-trust security, Chief of Staff MCP, public status widgets, cost & licensing)
- **[docs/handbooks/README.md](docs/handbooks/README.md)** — **Operational Handbooks & Runbooks (20 step-by-step guides):**
  - [Local Metaswarm](docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Multi-User Metaswarm Admin](docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Metaswarm Master Orchestrator](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Chief of Staff MCP](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Cloud Workers & Sandbox](docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Community Swarm Portal](docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)
  - [EOS Best Practices & Crucibles](docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md) · [Formal Verification (TLA+ / Lean 4)](docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incident & Recovery Runbook](docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Adopting an Existing Repo](docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Rules & Conflict Linter Deep Dive](docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Demo Project & Collision Lab](docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)
  - [Templates, Blueprints & UI Highlight Decks](docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Custom Modules Development](docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Releases & Postmortems](docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)
  - [Research & Theory Module](docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Experiments & AutoResearch](docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean 4 Proof Swarms](docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM, Outreach & Ops](docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Knowledge Base & Non-Code Repos](docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)
- [QUICKSTART.md](QUICKSTART.md) — 2-minute standalone CLI & Dashboard walkthrough
- [docs/VOCABULARY.md](docs/VOCABULARY.md) — EOS Dictionary & Primer: nouns, card types, custom streams, `"card it"` verbs, and practices
- [docs/INSTALLATION.md](docs/INSTALLATION.md) — Fresh install, `--with-starter`, rule wiring, and safe `--upgrade`
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) — Cards, decisions, evidence hashes, multi-stream Dashboard, Control Plane, and Rolling Chat
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System design, data files, and operational boundaries
- [docs/VERIFICATION.md](docs/VERIFICATION.md) — Test suite, formal verification (TLA+/Lean 4), AST ratchets, chaos fuzzer & scale benchmarks
- [instructions/EOS_AGENT_RULES.md](instructions/EOS_AGENT_RULES.md) — Required agent operating contract & localization checklist
- [instructions/EPIC_DEVELOPMENT_DISCIPLINE.md](instructions/EPIC_DEVELOPMENT_DISCIPLINE.md) — Spec-first discipline, formal verification toolchain, MIT Axiomatic Design & 3-layer rules
- [instructions/ADOPT_EXISTING_REPO_PROMPT.md](instructions/ADOPT_EXISTING_REPO_PROMPT.md) — 3-phase prompt for adopting EOS in an existing repo
- [modules/README.md](modules/README.md) — Optional modules (off by default; [`theory`](modules/theory/THEORY_RULES.md) for theoretical reasoning)
- [examples/showcase-demo/README.md](examples/showcase-demo/README.md) — 16-epic synthetic Demo Project showcase & deterministic generator
- [examples/collision-lab/README.md](examples/collision-lab/README.md) — Disposable multi-IDE collision lab & multi-process Metaswarm simulator
- [examples/zero-trust-sandbox/README.md](examples/zero-trust-sandbox/README.md) — Zero-trust container sandbox image, kernel CFS throttling & cloud GPU worker node guide
- [examples/worktrees/README.md](examples/worktrees/README.md) — Optional isolated worktree examples
- [.github/workflows/formal.yml](.github/workflows/formal.yml) — Formal Verification & Metaswarm Chaos CI workflow
- [CHANGELOG.md](CHANGELOG.md) — Release history (`v0.1.0` → `v1.0.2`)

[↑ Back to Top](#table-of-contents)

---

## Operational Boundaries

EOS is a local workflow, evidence, and coordination tool — not a distributed job scheduler or hosted multi-tenant service. Individual `epic.py` file writes are crash-atomic (`tempfile` + `fsync` + `os.replace`) with advisory POSIX `flock` locking and strict non-nested lock ordering (`epic_lock` and `board_lock` never nest), while multi-file checkpoints remain coordinated single-writer updates. The local EOS Dashboard (`epic.py site serve`) binds strictly to loopback (`127.0.0.1` / `localhost` / `::1`) with DNS-rebinding `Host` validation; it is read-only by default, and `--writable` opts into the CSRF-protected (`X-EOS-CSRF` + loopback `Origin`) local Human Control Plane.

[↑ Back to Top](#table-of-contents)

---

## How EOS Was Built

EOS wasn't designed on a whiteboard — it came out of about a year of intensive, hands-on agentic coding, writing roughly **15 million lines of code** across **Cursor, Claude Code, Codex**, and **Antigravity** on enterprise applications, consumer apps, and personal research projects. Along the way, I ran head-first into every wall that teams hit with AI coding agents: context rot, forgotten decisions, stale "done" claims, lost threads across sessions, and parallel agents stepping on each other's work.

I first built the EOS carding system to keep spec-driven development disciplined across long agent sessions, and then formalized those patterns into this standalone EOS repository. Once the core repo existed, I began **using EOS to build and improve EOS itself**. That dogfooding loop is where EOS's Git-driven Metaswarm capabilities were born — turning separate swarms running in separate chats inside Antigravity (alongside cross-IDE sessions in Claude Code, Codex, and Cursor) into coordinated teams sharing live locks, append-only decisions, hash-bound evidence, and automated review gates on the same codebase.

[↑ Back to Top](#table-of-contents)

---

## Contributing, Security & Multi-Agent Credits

Have an idea, feature request, or bug report? Join [GitHub Discussions](https://github.com/novaspivack/eos/discussions) or open a report in [GitHub Issues](https://github.com/novaspivack/eos/issues). Community PRs are warmly welcomed — see **[CONTRIBUTING.md](CONTRIBUTING.md)** (lightweight CLA / dual-license contribution grant and attribution guidelines) and **[SECURITY.md](SECURITY.md)** (security model and vulnerability disclosure policy).

### Multi-Agent Provenance

EOS is created and maintained by **Nova Spivack**, and is actively **dogfooded** using EOS itself across multi-agent and cross-IDE workflows. Alongside human architecture, design, and review by Nova Spivack, EOS has been built collaboratively across multiple AI coding agents and IDEs:

1. **Antigravity** — Primary builder & multi-agent Metaswarm orchestrator across EOS v0.1 → v1.0.2 (core engine, Dashboard IA & 3-Mode Progress Map, security hardening, queue-sync, formal verification, zero-trust joiner sandboxing, per-card budgets, post-upgrade doctor, composable modules, Community Portal, Master Orchestrator, and native MCP server).
2. **Claude Code** — Cross-IDE co-development, optional Theory & Reasoning module contributions, and multi-session testing.
3. **Codex** — Cross-IDE coordination testing, CLI refinement, and code reviews.
4. **Grok Build (formerly Cursor)** — Cross-IDE coordination testing, workspace integration, and UI iteration.

[↑ Back to Top](#table-of-contents)

---

## License

EOS is open source under the **[GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)** (`Copyright (c) 2026 Nova Spivack`).

- **Free for personal and commercial projects:** Individuals, researchers, startups, and enterprises can freely install and use EOS as a development/workflow tool inside personal or commercial repositories — running `eos/epic.py` to manage your repo does **not** make your own application code AGPL.
- **Copyleft protection against closed forks & hosted SaaS:** Anyone who distributes a modified version of EOS or operates a modified network/SaaS version of EOS must release the full source code of their modifications under AGPL-3.0.
- **Commercial dual licensing:** Separate commercial licenses (for non-AGPL enterprise terms, proprietary derivatives, or commercial hosted offerings) are available from the copyright holder.

[↑ Back to Top](#table-of-contents)
