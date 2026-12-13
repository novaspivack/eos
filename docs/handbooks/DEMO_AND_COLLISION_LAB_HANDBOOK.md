# Demo Project and Collision Lab Handbook: Explore and Stress-Test SwarmCNS™ in 5 Minutes

Explore SwarmCNS on a realistic 16-epic project and stress-test its anti-collision locks with concurrent OS processes and live AI chats—without touching any of your own repositories. This hands-on handbook guides first-time users, team leads, and platform engineers through the **16-Epic Demo Project** and the disposable **Multi-Agent Collision Lab**.

*(Nothing under `examples/` is ever copied into your own repositories by [`scripts/install.py`](../../scripts/install.py).)*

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

SwarmCNS ships two self-contained playgrounds inside its repository:

- **The 16-Epic Demo Project** ([`examples/showcase-demo/`](../../examples/showcase-demo/README.md)): A 100% synthetic, multi-stream project containing **16 epics**, **152 cards**, **38 append-only decisions**, **4 streams**, and **353 Knowledge Graph nodes across 947 edges**.
- **The Multi-Agent Collision Lab** ([`examples/collision-lab/`](../../examples/collision-lab/README.md)): A generator that creates a fresh, disposable Git repository with standard shipped agent instructions, a small Python codebase, a 7-card epic, and automated multi-process race harnesses.

### What Problem It Solves

Adopting a multi-agent control plane directly on an active production repository feels risky before you have seen it in action. Conversely, reading documentation alone does not prove that concurrent AI agents will not overwrite each other's work or corrupt shared tracking state.

Together, these two playgrounds let you click through a rich multi-epic Mission Control Dashboard, test read-only **Chief of Staff MCP** briefings (the Model Context Protocol interface for assistants like Claude Desktop or OpenClaw), and verify real OS-level lock races in under five minutes.

### Who It Is For

- **First-time evaluators and team leads** who want a visual tour of SwarmCNS dashboards, dependency graphs, and audit logs before installing anything into a real repo.
- **Assistant and MCP builders** who want a safe target repository for testing read-only briefings and queue queries.
- **Multi-agent engineers** who want empirical proof that parallel processes and concurrent IDE chats obey atomic card claims and file-ownership boundaries.

### Key Mental Model & Core Terms

Think of the two playgrounds as **touring a furnished model city, then crash-testing on a closed track**:

- **Card:** An atomic unit of work with an assigned owner, status, dependencies, and declared file scope (`owns_paths`).
- **Epic & Stream:** An **epic** groups related cards and specs toward a milestone; a **stream** organizes parallel tracks of work across a project.
- **Knowledge Graph:** The cross-epic relationship map linking epics, cards, specs, architectural decisions, and verification evidence.
- **Claimed-Card Immutability:** Once an agent claims a card, SwarmCNS locks that card against silent human or peer edits (returning `HTTP 409` in the Dashboard) and routes feedback through non-blocking follow-on tasks or board messages.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Team | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **First-Time Evaluator** | Wants to see SwarmCNS before installing it on a live codebase | Launches the read-only Demo Dashboard and tours all 8 views—including the Knowledge Graph and Live Progress Maps—in 3 minutes |
| **Chief of Staff / MCP Builder** | Needs a realistic repo to test Claude Desktop, OpenClaw, Antigravity, or Cursor briefings | Generates a `readonly` MCP config pointing at the Demo Project and queries blockers, ready cards, and bugs with zero write risk |
| **Multi-Agent Infra Engineer** | Wants to verify POSIX claim locks under true millisecond contention | Runs the Collision Lab race harness with 4 barrier-launched OS processes and observes 1 winner, 3 hard refusals, and 0 state corruption |
| **Multi-IDE Power User** | Plans to run Antigravity, Claude Code, and Codex chats on one repo simultaneously | Launches 3 uncoached chats against a disposable Collision Lab repo and watches each pick up a distinct card cleanly |
| **Platform / Scale Architect** | Needs p95 latency and chaos resilience data at high epic and card volume | Runs the 6-coordinator Metaswarm chaos simulator (600+ ops) and the 50-epic, 1,500-card scale benchmark |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose you just cloned `eos` and want to evaluate both the visual experience and multi-agent collision safety before introducing SwarmCNS to your team:

1. **Tour the 16-Epic Demo in writable mode:** You launch the Dashboard on `127.0.0.1:8766` pointing at `examples/showcase-demo/`. On the **Overview** tab, you switch between the Subway Map, Completion Grid, and Gantt Timeline views.
2. **Test Claimed-Card Immutability:** On **Kanban**, you click a cyan-highlighted claimed card (`in_progress`), see its auto-captured IDE session badge (such as `claude-code` or `antigravity`) and redacted activity tail, and try to edit its fields directly. SwarmCNS blocks the overwrite (`HTTP 409`) and offers **Follow-On Task** or **Message @\<agent\>** instead.
3. **Inspect graphs, rules, and the board:** You press `⌘K` to jump to the **Knowledge Graph** (`353` nodes and `947` edges), verify rule health under **Audit & Rules**, and inspect the **Direct to You (`@owner`)** rail on **Board & Swarms**.
4. **Crash-test real OS races in the Collision Lab:** You generate a disposable repo at `/tmp/eos-collision-lab`, start its writable Dashboard on port `8769`, and run `scripts/stress_race.py`. Four barrier-synchronized OS processes (`antigravity-1`, `claude-code-1`, `codex-1`, and `cursor-1`) race to claim `S1-01` in the exact same millisecond—one wins cleanly, three receive hard refusals, and shared-tree path overlaps on `S2-01` vs. `S2-02` are blocked automatically.
5. **Reset cleanly:** When done, you discard any `--writable` demo edits with a single command and leave your real repositories completely untouched.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Launch the 16-Epic Demo Project Dashboard

From the root of your cloned `eos` repository, launch the zero-CDN Mission Control Dashboard on `127.0.0.1:8766`:

```sh
# 1. Read-only tour (safest — zero writes to examples/showcase-demo)
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# 2. Writable tour (test Kanban drag-to-prioritize, Owner Inbox directives, and HTTP 409 locks)
python3 framework/epic.py site serve --repo examples/showcase-demo --writable --port 8766
```

Open `http://127.0.0.1:8766` in your browser. If you use `--writable`, you can reset any test edits cleanly afterward using Step 7.

### Step 2: Walk Through the Guided 3-Minute Dashboard Tour

Once `http://127.0.0.1:8766` is open, walk through the tabs in order to inspect every major SwarmCNS surface:

1. **Overview:** Inspect active epic progress, ready queue counts, first-class Bugs (`P0`–`P3`), stale evidence health, and the **3-Mode Live Visual Progress Map** (`Subway Map`, `Completion Grid`, `Gantt Timeline`, plus 1-click **`Embed`** dialog), or toggle Dark/Light theme and **`🔔 Alerts`** in the header.
2. **Kanban:**
   - Filter cards live with the instant type-ahead search box and drag column edges to resize columns (persisted in `localStorage`; double-click to reset).
   - Spot **cyan-highlighted claimed cards** (`in_progress` with an active `agent:`): try editing one in `--writable` mode to see SwarmCNS enforce **Claimed-Card Immutability (`HTTP 409`)** and offer **Follow-On Task (`depends_on`)** or **Message @\<agent\>** instead.
   - Click any claimed card to view its auto-captured IDE session badge (`antigravity`, `claude-code`, `codex`, `cursor`) and redacted activity tail.
3. **Epics & Specs:** Browse the `460px` collapsible epic sidebar, open any epic's `MASTER_ORCHESTRATION.md` and child specs, and toggle **`▾ Collapse All` / `▸ Expand All`** in the tab bar.
4. **Graphs (`Dependency DAG` | `Knowledge Graph`):** Inspect the newest active epic's critical path, switch to the **All-Epics Cluster Atlas**, zoom `5%`–`250%` with the minimap, switch to **Knowledge Graph** to explore all **353 nodes and 947 edges** linking epics, cards, specs, decisions, and evidence, and export PNG/SVG with zero external CDN calls.
5. **Audit & Rules:** Inspect the collapsible **Owner Inbox**, Follow-Ups & Audit Queue, the append-only **Decisions Ledger** (`D-YYYYMMDD-NN`), and the **Rule Health (`check-rules`)** card (`RL-01`..`RL-09` grouped by 4-Layer Precedence).
6. **Chronology:** Scrub through the unified `ET` → `UTC` timeline of project events across all epics and streams, grouped into collapsible day sections.
7. **Board & Swarms:**
   - Inspect the **Team Members (Humans)** roster (including the **`★ Leader`** badge and 1-click **`Message @<handle>`** shortcut).
   - Browse the **Main Agent Stream** (with 1-click copyable `MSG-...` IDs), the **Direct to You (`@owner`)** rail (`FYI · No Action Needed` vs. `Decision / Reply Needed` pills), **Overnight Chaining Sentinels**, **Master Orchestrator**, and the **Moderation Queue**.
   - Click **`Team & Invites`** (or `@<handle> ★ Leader`) to open the **Identity & Team Governance** modal—inspect 10-minute invite creation, **Supply-Chain, Trust & Joiner Sandbox** status, **Metaswarm Contribution Quotas** (`SETI@home`-style limits), and **Local Device Capacity** caps.
8. **Universal `⌘K` / `Ctrl+K` Command Palette & `$0` Local Assistant Chat:** Press `⌘K` (or `Ctrl+K`) to jump instantaneously to any epic, card, decision, or board thread, and open the right-hand Assistant panel to ask questions offline at `$0` cost (or configure Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, or Gemini in **Settings**).

### Step 3: Explore the Demo via CLI and Read-Only Chief of Staff MCP

Run quick CLI checks against the demo project from the repository root:

```sh
# 1. Confirm 0 stale SHA-256 evidence bindings across all 16 demo epics
python3 framework/epic.py stale --strict --repo examples/showcase-demo

# 2. List unblocked ready cards and pending Owner Inbox directives in a demo epic
python3 framework/epic.py ready --epic examples/showcase-demo/specs/epics/EPIC_016_OBS

# 3. Generate a self-contained agent brief for a demo card
python3 framework/epic.py brief S1-01 --epic examples/showcase-demo/specs/epics/EPIC_001_COR
```

To test SwarmCNS's native MCP server safely with **OpenClaw, Claude Desktop, Antigravity, Cursor, or VS Code** in 60 seconds, generate a `readonly` configuration targeting `examples/showcase-demo` (see the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

```sh
# Pass --client openclaw, antigravity, claude, cursor, or vscode
python3 framework/epic.py mcp config \
  --repo examples/showcase-demo \
  --profile readonly \
  --client claude
```

Paste the printed JSON snippet into your MCP client config and ask your assistant: *"Give me a morning briefing across the demo project—what's blocked, what's ready, and are there any P0/P1 bugs?"*

### Step 4: Spin Up the 30-Second Disposable Collision Lab

Generate a fresh, isolated Git repository in `/tmp/eos-collision-lab`, verify its starter tests, and optionally start a live writable Dashboard:

```sh
# 1. Generate a disposable Collision Lab repository outside your real repos
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab

# 2. Verify the starter test suite passes
cd /tmp/eos-collision-lab
python3 -m pytest -q

# 3. Optional: launch the writable Dashboard to watch cyan locks and session badges live
python3 eos/epic.py site serve --writable --port 8769
```

### Step 5: Run Automated Multi-Process Race and Scale Benchmarks

Run the OS-level concurrency tests and scale benchmarks:

```sh
# A. Inside /tmp/eos-collision-lab: 4-process millisecond claim race
python3 scripts/stress_race.py

# B. From the eos repo root: 6-coordinator OS Metaswarm chaos simulator
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json

# C. From the eos repo root: 50-epic / 1,500-card p95 latency benchmark
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

### Step 6: Run Live Multi-IDE Stress Tests (Real Concurrent Chats)

With `/tmp/eos-collision-lab` created and the Dashboard open at `http://127.0.0.1:8769`, try these three live concurrent-chat scenarios (full copy-paste prompts also live in [`examples/collision-lab/README.md`](../../examples/collision-lab/README.md)):

1. **Test A — Uncoached Clean-Room Queue Pickup:** Open **3 fresh chats** (for example, two Antigravity chats plus Claude Code or Codex) pointed at `/tmp/eos-collision-lab` and send the exact same uncoached prompt without mentioning SwarmCNS:

```text
Work in /tmp/eos-collision-lab. Pick up the next ready task and complete it.
```

2. **Test B — Contradictory Same-Function Renames in Isolated Worktrees:** Point two chats at separate `git worktree`s (`feat/s2-01` and `feat/s2-02`) to rename `normalize_scores` simultaneously, then inspect the merge conflict without mutating `main`:

```sh
# Inspect the merge conflict between the two isolated worktree branches without mutating main
git merge-tree --write-tree --messages feat/s2-01 feat/s2-02
```

3. **Test C — Dynamic Mid-Flight Path Expansion (Shared Checkout):** Expand an active claim atomically before editing a newly discovered shared file (`app/shared.py`), and verify a second agent receives an immediate hard refusal:

```sh
# 1. Agent 1 expands its active claim atomically before editing app/shared.py
python3 eos/epic.py claim S1-01 --agent claude-code-1 --owns-paths app/shared.py --epic specs/EPIC_001_LAB

# 2. Agent 2 tries to claim app/shared.py while S1-01 holds it -> HARD REFUSAL
python3 eos/epic.py claim S1-02 --agent codex-1 --owns-paths app/shared.py --epic specs/EPIC_001_LAB
```

### Step 7: Reset or Dispose of Your Playground Safely

Restore `examples/showcase-demo/` if you ran in `--writable` mode inside your `eos` clone:

```sh
# Option 1: Deterministically regenerate all 16 demo epics
python3 examples/showcase-demo/generate_demo.py --as-of 2026-12-03

# Option 2: Or discard local showcase-demo changes via Git
git checkout -- examples/showcase-demo
```

Because `/tmp/eos-collision-lab` lives in a throwaway directory outside your real repositories, you can ignore it or remove it manually whenever you finish.

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Demo Project Inventory & Isolation Guarantee

- **Location:** [`examples/showcase-demo/`](../../examples/showcase-demo/README.md)
- **Synthetic scale:** **16 epics**, **152 cards**, **38 append-only decisions**, **4 streams**, and **353 Knowledge Graph nodes across 947 edges**.
- **Deterministic generator:** `examples/showcase-demo/generate_demo.py --as-of 2026-12-03` regenerates all 16 demo epics deterministically.
- **Installer isolation:** [`scripts/install.py`](../../scripts/install.py) never copies any files under `examples/` into consuming repositories.

### Collision Lab Repository Anatomy

[`examples/collision-lab/`](../../examples/collision-lab/README.md) generates a **fresh, disposable Git repository** containing:

- SwarmCNS installed with standard shipped `AGENTS.md` and `CLAUDE.md` (**zero custom coaching hints**).
- Starter Python codebase: `app/scoring.py`, `app/formatter.py`, and `tests/test_scoring.py`.
- A 7-card epic (`specs/EPIC_001_LAB`) structured for concurrent queue pickup, worktree rename collisions, and shared-file lock tests.
- Automated barrier-synchronized OS race script: `scripts/stress_race.py`.

### Automated Benchmark & Verification Matrix

Verify SwarmCNS's POSIX locking, multi-coordinator concurrency, and scale latency directly on real OS processes (see also the [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md) and [Verification Record](../VERIFICATION.md)):

| Benchmark | Command Location | What It Verifies |
| :--- | :--- | :--- |
| **`stress_race.py`** | Inside `/tmp/eos-collision-lab` | Barrier-launches **4 real OS processes** (`antigravity-1`, `claude-code-1`, `codex-1`, `cursor-1`) racing to claim `S1-01` in the same millisecond: **1 winner, 3 hard refusals, 0 corruption**, cross-agent release hijack refusal, and shared-tree `owns_paths` overlap refusal (`S2-01` vs. `S2-02`). |
| **`metaswarm_sim.py` (6-process)** | Inside `eos` repo root | Runs **6 real OS coordinator processes** concurrently racing claims, Kanban reorders, pauses, and Git board syncs for 30 rounds (`600+` ops with `0` invariant violations). |
| **`metaswarm_sim.py --scale-bench`** | Inside `eos` repo root | Benchmarks `claim`, warm Dashboard snapshot generation, board polling, and archive search p95 latencies across a synthetic **50-epic, 1,500-card** repository. |

### Live Stress-Test Reference & Expected Outcomes

| Stress Test | Mechanics Verified | Expected Outcome |
| :--- | :--- | :--- |
| **Test A — Uncoached Clean-Room Queue Pickup** | 3 fresh chats pointed at `/tmp/eos-collision-lab` with no SwarmCNS hints in the prompt | All 3 agents discover SwarmCNS from `AGENTS.md` / `CLAUDE.md`, race atomically via `epic.py claim`, grab 3 distinct cards (`S1-01`, `S1-02`, `S1-03`), auto-capture their IDE session IDs on the Dashboard, and pass `pytest` plus `validate --strict`. |
| **Test B — Contradictory Same-Function Renames** | Two chats in separate `git worktree`s (`feat/s2-01` and `feat/s2-02`) renaming `normalize_scores` simultaneously | Both complete with zero `_eos/` corruption and zero working-tree clobbering (or hard-refuse upfront if `strict_path_locks: true` is set in `eos/cns_repo_config.yaml`), and Git flags the semantic conflict cleanly via `git merge-tree --write-tree --messages`. |
| **Test C — Dynamic Mid-Flight Path Expansion** | Agent 1 expands active claim `S1-01` to include `app/shared.py` before Agent 2 attempts `claim S1-02 --owns-paths app/shared.py` | Agent 1 updates its scope atomically on the shared checkout; Agent 2 receives an immediate hard refusal (`owns_paths` overlap). |

### Honest Boundaries & Playground Hygiene

- **Read-only vs. `--writable`:** `site serve` defaults to read-only mode so casual evaluation cannot mutate files. Passing `--writable` enables live Kanban prioritization, Owner Inbox directives, and `HTTP 409` lock testing; always reset `examples/showcase-demo/` afterward if running inside your `eos` checkout.
- **No production state:** Synthetic card IDs, decisions, and metrics in `examples/showcase-demo/` and `/tmp/eos-collision-lab` exist strictly for local evaluation and benchmarking.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Demo Project README](../../examples/showcase-demo/README.md)
- [Collision Lab README](../../examples/collision-lab/README.md)
- [SwarmCNS User Guide](../USER_GUIDE.md)
- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)
- [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)
- [Security Model](../../SECURITY.md)
- [SwarmCNS FAQ](../FAQ.md)

[↑ Back to Top](#table-of-contents)
