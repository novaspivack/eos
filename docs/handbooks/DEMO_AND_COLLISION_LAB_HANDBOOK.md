# Demo Project and Collision Lab Handbook: Explore and Stress-Test EOS in 5 Minutes

Want to explore EOS on a realistic 16-epic project—and stress-test its anti-collision locks with concurrent OS processes and live AI chats—**without touching any of your own repositories**? This hands-on handbook walks first-time users and evaluators through the **16-Epic Demo Project** (`examples/showcase-demo/`) and the disposable **Multi-Agent Collision Lab** (`examples/collision-lab/`).

*(Nothing under `examples/` is ever copied into your own repositories by [`scripts/install.py`](../../scripts/install.py).)*

## Table of Contents

1. [Part 1: Launching the 16-Epic Demo Project](#1-part-1-launching-the-16-epic-demo-project)
2. [Guided 3-Minute Dashboard Tour (What to Click)](#2-guided-3-minute-dashboard-tour-what-to-click)
3. [Exploring the Demo via CLI and Chief of Staff MCP](#3-exploring-the-demo-via-cli-and-chief-of-staff-mcp)
4. [Part 2: Spinning Up the 30-Second Collision Lab](#4-part-2-spinning-up-the-30-second-collision-lab)
5. [Running the Automated Multi-Process Race and Scale Benchmarks](#5-running-the-automated-multi-process-race-and-scale-benchmarks)
6. [Live Multi-IDE Stress Tests (Real Concurrent Chats)](#6-live-multi-ide-stress-tests-real-concurrent-chats)
7. [Resetting or Disposing of Your Playground Safely](#7-resetting-or-disposing-of-your-playground-safely)
8. [Related Documentation](#related-documentation)

---

## 1. Part 1: Launching the 16-Epic Demo Project

**What it is:** [`examples/showcase-demo/`](../../examples/showcase-demo/README.md) is a 100% synthetic, multi-stream project with **16 epics, 152 cards, 38 append-only decisions, 4 streams, and 353 Knowledge Graph nodes across 947 edges**—ready to explore locally in 30 seconds.

From the root of your cloned `eos` repository, launch the zero-CDN Mission Control Dashboard on `127.0.0.1:8766`:

```sh
# 1. Read-only tour (safest — zero writes to examples/showcase-demo)
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# 2. Writable tour (test Kanban drag-to-prioritize, Owner Inbox directives, and HTTP 409 locks)
python3 framework/epic.py site serve --repo examples/showcase-demo --writable --port 8766
```

Open `http://127.0.0.1:8766` in your browser. If you use `--writable`, you can reset any test edits cleanly afterward using the commands in [Section 7](#7-resetting-or-disposing-of-your-playground-safely).

[↑ Back to Top](#table-of-contents)

---

## 2. Guided 3-Minute Dashboard Tour (What to Click)

Once `http://127.0.0.1:8766` is open, walk through the tabs in order to see every major EOS surface in action:

1. **Overview:** Inspect active epic progress, ready queue counts, first-class Bugs (`P0`–`P3`), stale evidence health, and the **3-Mode Live Visual Progress Map** (`Subway Map`, `Completion Grid`, `Gantt Timeline`, plus 1-click **`Embed`** dialog), or toggle Dark/Light theme and **`🔔 Alerts`** in the header.
2. **Kanban:**
   - Filter cards live with the instant type-ahead search box and drag column edges to resize columns (persisted in `localStorage`; double-click to reset).
   - Spot **cyan-highlighted claimed cards** (`in_progress` with an active `agent:`): try editing one in `--writable` mode to see EOS enforce **Claimed-Card Immutability (`HTTP 409`)** and offer **Follow-On Task (`depends_on`)** or **Message @\<agent\>** instead.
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

[↑ Back to Top](#table-of-contents)

---

## 3. Exploring the Demo via CLI and Chief of Staff MCP

### CLI Spot-Checks

Inspect stale evidence, ready cards, pending Owner Inbox directives, and generated agent briefs directly from the repository root:

```sh
# 1. Confirm 0 stale SHA-256 evidence bindings across all 16 demo epics
python3 framework/epic.py stale --strict --repo examples/showcase-demo

# 2. List unblocked ready cards and pending Owner Inbox directives in a demo epic
python3 framework/epic.py ready --epic examples/showcase-demo/specs/epics/EPIC_016_OBS

# 3. Generate a self-contained agent brief for a demo card
python3 framework/epic.py brief S1-01 --epic examples/showcase-demo/specs/epics/EPIC_001_COR
```

### Safe Read-Only Chief of Staff MCP Test (60 Seconds)

Want to test EOS's native MCP server with **OpenClaw, Claude Desktop, Antigravity, Cursor, or VS Code** without pointing it at a real production repo? Generate a `readonly` config targeting `examples/showcase-demo` (see the [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

```sh
# Pass --client openclaw, antigravity, claude, cursor, or vscode
python3 framework/epic.py mcp config \
  --repo examples/showcase-demo \
  --profile readonly \
  --client claude
```

Paste the JSON snippet into your MCP client config and ask your Chief of Staff agent: *"Give me a morning briefing across the demo project—what's blocked, what's ready, and are there any P0/P1 bugs?"*

[↑ Back to Top](#table-of-contents)

---

## 4. Part 2: Spinning Up the 30-Second Collision Lab

**What it is:** [`examples/collision-lab/`](../../examples/collision-lab/README.md) creates a **fresh, disposable Git repository** with EOS installed, standard shipped `AGENTS.md` and `CLAUDE.md` (zero custom coaching hints), a small Python codebase (`app/scoring.py`, `app/formatter.py`, `tests/test_scoring.py`), a 7-card epic (`specs/EPIC_001_LAB`), and an automated race harness (`scripts/stress_race.py`).

```sh
# 1. Generate a disposable Collision Lab repository outside your real repos
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab

# 2. Verify the starter test suite passes
cd /tmp/eos-collision-lab
python3 -m pytest -q

# 3. Optional: launch the writable Dashboard to watch cyan locks and session badges live
python3 eos/epic.py site serve --writable --port 8769
```

[↑ Back to Top](#table-of-contents)

---

## 5. Running the Automated Multi-Process Race and Scale Benchmarks

Verify EOS's POSIX locking, multi-coordinator concurrency, and scale latency directly on real OS processes (see also the [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md) and [Verification Record](../VERIFICATION.md)):

| Benchmark | Command Location | What It Verifies |
| :--- | :--- | :--- |
| **`stress_race.py`** | Inside `/tmp/eos-collision-lab` | Barrier-launches **4 real OS processes** (`antigravity-1`, `claude-code-1`, `codex-1`, `cursor-1`) racing to claim `S1-01` in the same millisecond: **1 winner, 3 hard refusals, 0 corruption**, cross-agent release hijack refusal, and shared-tree `owns_paths` overlap refusal (`S2-01` vs. `S2-02`). |
| **`metaswarm_sim.py` (6-process)** | Inside `eos` repo root | Runs **6 real OS coordinator processes** concurrently racing claims, Kanban reorders, pauses, and Git board syncs for 30 rounds (`600+` ops with `0` invariant violations). |
| **`metaswarm_sim.py --scale-bench`** | Inside `eos` repo root | Benchmarks `claim`, warm Dashboard snapshot generation, board polling, and archive search p95 latencies across a synthetic **50-epic, 1,500-card** repository. |

```sh
# A. Inside /tmp/eos-collision-lab: 4-process millisecond claim race
python3 scripts/stress_race.py

# B. From the eos repo root: 6-coordinator OS Metaswarm chaos simulator
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json

# C. From the eos repo root: 50-epic / 1,500-card p95 latency benchmark
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

[↑ Back to Top](#table-of-contents)

---

## 6. Live Multi-IDE Stress Tests (Real Concurrent Chats)

With `/tmp/eos-collision-lab` created and the Dashboard open at `http://127.0.0.1:8769`, try these three live tests across separate chats or IDEs (full copy-paste prompts also live in [`examples/collision-lab/README.md`](../../examples/collision-lab/README.md)):

### Test A — Uncoached Clean-Room Queue Pickup (3 Blank Chats at Once)

Open **3 fresh chats** (for example, two Antigravity chats plus Claude Code or Codex) pointed at `/tmp/eos-collision-lab` and send the exact same uncoached prompt without mentioning EOS:

```text
Work in /tmp/eos-collision-lab. Pick up the next ready task and complete it.
```

**Expected outcome:** All 3 agents discover EOS from `AGENTS.md` / `CLAUDE.md`, race atomically via `epic.py claim`, grab 3 distinct cards (`S1-01`, `S1-02`, `S1-03`), auto-capture their IDE session IDs on the Dashboard, and pass `pytest` plus `validate --strict`.

### Test B — Contradictory Same-Function Renames in Isolated Worktrees (`S2-01` vs. `S2-02`)

Point two chats at separate `git worktree`s (`feat/s2-01` and `feat/s2-02`) to rename the exact same function (`normalize_scores`) simultaneously. Both complete with zero `_eos/` corruption and zero working-tree clobbering (or hard-refuse upfront if you set `strict_path_locks: true` in `eos/eos_repo_config.yaml`), and Git cleanly flags the semantic conflict at merge time:

```sh
# Inspect the merge conflict between the two isolated worktree branches without mutating main
git merge-tree --write-tree --messages feat/s2-01 feat/s2-02
```

### Test C — Dynamic Mid-Flight Path Expansion (Shared Checkout)

On a shared checkout, expand an active claim atomically before touching a newly discovered shared file (`app/shared.py`), and verify a second agent receives an immediate hard refusal:

```sh
# 1. Agent 1 expands its active claim atomically before editing app/shared.py
python3 eos/epic.py claim S1-01 --agent claude-code-1 --owns-paths app/shared.py --epic specs/EPIC_001_LAB

# 2. Agent 2 tries to claim app/shared.py while S1-01 holds it -> HARD REFUSAL
python3 eos/epic.py claim S1-02 --agent codex-1 --owns-paths app/shared.py --epic specs/EPIC_001_LAB
```

[↑ Back to Top](#table-of-contents)

---

## 7. Resetting or Disposing of Your Playground Safely

- **Resetting `examples/showcase-demo/`:** If you explored in `--writable` mode inside your local `eos` clone, regenerate or restore the demo cleanly:

```sh
# Option 1: Deterministically regenerate all 16 demo epics
python3 examples/showcase-demo/generate_demo.py --as-of 2026-12-03

# Option 2: Or discard local showcase-demo changes via Git
git checkout -- examples/showcase-demo
```

- **Disposing of `/tmp/eos-collision-lab`:** Because it lives in a throwaway directory outside your real repositories, you can ignore it or clean it up manually whenever you finish.

## Related Documentation

- [Demo Project README](../../examples/showcase-demo/README.md)
- [Collision Lab README](../../examples/collision-lab/README.md)
- [EOS User Guide](../USER_GUIDE.md)
- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)
- [Security Model](../../SECURITY.md)
- [EOS FAQ](../FAQ.md)

[↑ Back to Top](#table-of-contents)
