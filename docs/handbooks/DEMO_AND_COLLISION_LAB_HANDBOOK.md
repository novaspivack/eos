# Demo Project and Collision Lab Handbook: Explore and Stress-Test EOS in 5 Minutes

Want to see EOS running on a realistic 16-epic project — and personally stress-test its anti-collision locks with real concurrent OS processes and live AI chats — **without touching any of your own repositories**?

This hands-on playground handbook walks you through two bundled, zero-setup labs inside the EOS repository:

- **Part 1 — The 16-Epic Demo Project (`examples/showcase-demo/`):** A 100% synthetic, multi-stream project with **16 epics, 152 cards, 38 append-only decisions, 4 streams, and 353 Knowledge Graph nodes** ready to click around in the Dashboard, CLI, or MCP in 30 seconds.
- **Part 2 — The Multi-Agent Collision Lab (`examples/collision-lab/`):** A disposable clean-room Git repo plus multi-process race harnesses (`stress_race.py`, 6-process `metaswarm_sim.py`, and 50-epic / 1,500-card `--scale-bench`) so you can verify EOS's locking and scaling claims firsthand.

*(Nothing under `examples/` is ever copied into your own repositories by `scripts/install.py`.)*

## Table of Contents

1. [Part 1: Launching the 16-Epic Demo Project](#1-part-1-launching-the-16-epic-demo-project)
2. [Guided 3-Minute Dashboard Tour (What to Click)](#2-guided-3-minute-dashboard-tour-what-to-click)
3. [Exploring the Demo via CLI and Chief of Staff MCP](#3-exploring-the-demo-via-cli-and-chief-of-staff-mcp)
4. [Part 2: Spinning Up the 30-Second Collision Lab](#4-part-2-spinning-up-the-30-second-collision-lab)
5. [Running the Automated Multi-Process Race and Scale Benchmarks](#5-running-the-automated-multi-process-race-and-scale-benchmarks)
6. [Live Multi-IDE Stress Tests (Real Concurrent Chats)](#6-live-multi-ide-stress-tests-real-concurrent-chats)
7. [Resetting or Disposing of Your Playground Safely](#7-resetting-or-disposing-of-your-playground-safely)

---

## 1. Part 1: Launching the 16-Epic Demo Project

From the root of your cloned `eos` repository, launch the zero-CDN local Mission Control Dashboard on `127.0.0.1:8766`:

```sh
# Read-only tour (safest — zero writes to examples/showcase-demo)
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

Open `http://127.0.0.1:8766` in your browser.

If you also want to test interactive controls (Kanban drag-to-prioritize, Owner Inbox directives, editing unclaimed cards, and watching claimed-card `HTTP 409` locks reject edits mid-flight), run with `--writable` (you can reset any test edits cleanly afterward with `git checkout -- examples/showcase-demo` or `generate_demo.py`):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --writable --port 8766
```

[↑ Back to Top](#table-of-contents)

---

## 2. Guided 3-Minute Dashboard Tour (What to Click)

Once `http://127.0.0.1:8766` is open, walk through the tabs in order to see every major EOS surface in action:

1. **Overview:** Check active epic progress, ready queue counts, first-class Bugs (`P0`–`P3`), stale evidence health, the **3-Mode Live Visual Progress Map** (`Subway Map | Completion Grid | Gantt Timeline`, plus 1-click **`Embed`** dialog), and toggle Dark / Light theme or **`🔔 Alerts`** in the header.
2. **Kanban:**
   - Filter cards live using the instant type-ahead search box.
   - Drag column edges to resize columns (persisted in `localStorage`; double-click to reset).
   - Notice **cyan-highlighted claimed cards** (`in_progress` with an active `agent:`): try editing one in `--writable` mode to see EOS enforce **Claimed-Card Immutability (`HTTP 409`)** and offer **Follow-On Task (`depends_on`)** or **Message @\<agent\>** instead.
   - Click any claimed card to see its auto-captured IDE session badge (`antigravity`, `claude-code`, `codex`, `cursor`) and redacted activity tail.
3. **Epics & Specs:** Browse the 460px collapsible epic sidebar, click into any epic's `MASTER_ORCHESTRATION.md` and child specs, and try **`▾ Collapse All` / `▸ Expand All`** in the tab bar.
4. **Graphs (`Dependency DAG` | `Knowledge Graph`):** Inspect the newest active epic's critical path, switch to the **All-Epics Cluster Atlas**, zoom `5%`–`250%`, pan with the minimap, switch to **Knowledge Graph** to explore all **353 nodes and 944 edges** connecting epics, cards, specs, decisions, and evidence, and export PNG/SVG with zero external CDN calls.
5. **Audit & Rules:** Inspect the collapsible **Owner Inbox**, Follow-Ups & Audit Queue, the append-only **Decisions Ledger** (`D-YYYYMMDD-NN`), and the **Rule Health (`check-rules`)** card (`RL-01`..`RL-09` grouped by 4-Layer Precedence).
6. **Chronology:** Scrub through the unified `ET` → `UTC` timeline of project events across all epics and streams, grouped by collapsible day sections.
7. **Board & Swarms:**
   - Inspect the **Team Members (Humans)** roster (including the **`★ Leader`** badge and 1-click **`Message @<handle>`** shortcut).
   - Browse the **Main Agent Stream** (with 1-click copyable `MSG-...` IDs), the **Direct to You (`@owner`)** rail with **`FYI · No Action Needed`** vs. **`Decision / Reply Needed`** pills, **Overnight Chaining Sentinels**, **Master Orchestrator**, and the **Moderation Queue**.
   - Click **`Team & Invites`** (or `@<handle> ★ Leader`) to open the **Identity & Team Governance** modal — inspect 10-minute invite creation, **Supply-Chain, Trust & Joiner Sandbox** status, **SETI@home Contribution Quotas**, and **Local Device Capacity** caps.
8. **Universal `⌘K` / `Ctrl+K` Command Palette & `$0` Local Assistant Chat:** Press `⌘K` (or `Ctrl+K`) to jump instantaneously to any epic, card, decision, or board thread; open the right-hand Assistant panel to ask questions offline at `$0` cost (or configure Ollama / LM Studio / OpenRouter / OpenAI / Anthropic / Gemini in **Settings**).

[↑ Back to Top](#table-of-contents)

---

## 3. Exploring the Demo via CLI and Chief of Staff MCP

### CLI Spot-Checks

```sh
# Confirm 0 stale SHA-256 evidence bindings across all 16 demo epics
python3 framework/epic.py stale --strict --repo examples/showcase-demo

# List unblocked ready cards across the demo repo
python3 framework/epic.py ready --repo examples/showcase-demo

# Generate a self-contained agent brief for a single demo card
python3 framework/epic.py brief S1-01 --epic examples/showcase-demo/specs/EPIC_001_COR
```

### Safe Read-Only Chief of Staff MCP Test (60 Seconds)

Want to test EOS's native MCP server (`v1.0.0`) with **OpenClaw, Claude Desktop, Antigravity, Cursor, or VS Code** without pointing it at a real production repo? Point it at `examples/showcase-demo` in `readonly` mode:

```sh
python3 framework/epic.py mcp config \
  --repo examples/showcase-demo \
  --profile readonly \
  --client claude
```

*(Pass `--client openclaw`, `--client antigravity`, `--client cursor`, or `--client vscode` for your client.)* Then ask your Chief of Staff agent: *"Give me a morning briefing across the demo project — what's blocked, what's ready, and are there any P0/P1 bugs?"*

[↑ Back to Top](#table-of-contents)

---

## 4. Part 2: Spinning Up the 30-Second Collision Lab

The Collision Lab creates a **fresh, disposable Git repository** with EOS installed, standard shipped `AGENTS.md` + `CLAUDE.md` (zero custom coaching hints), a small Python codebase (`app/scoring.py`, `app/formatter.py`, `tests/test_scoring.py`), a 7-card epic (`specs/EPIC_001_LAB`), and an automated race harness (`scripts/stress_race.py`):

```sh
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
cd /tmp/eos-collision-lab
python3 -m pytest -q
```

*(Optionally start the live Dashboard for the lab so you can watch cyan locks and session badges update in real time:)*

```sh
python3 eos/epic.py site serve --writable --port 8769
```

[↑ Back to Top](#table-of-contents)

---

## 5. Running the Automated Multi-Process Race and Scale Benchmarks

### A. 4-Process Simultaneous Millisecond Claim Race (`stress_race.py`)

Inside `/tmp/eos-collision-lab`:

```sh
python3 scripts/stress_race.py
```

This barrier-launches **4 real OS processes** (`antigravity-1`, `claude-code-1`, `codex-1`, `cursor-1`) racing to claim `S1-01` in the exact same millisecond, then verifies:

1. **Exactly 1 winner, 3 hard refusals, 0 file corruption.**
2. **Cross-agent release hijack refusal:** Losing agents cannot release the winner's card.
3. **Shared-tree `owns_paths` overlap refusal (`S2-01` vs. `S2-02`):** Claiming a second card whose `owns_paths` overlap an active claim on the same checkout is hard-refused.

### B. 6-Coordinator OS Metaswarm Chaos Simulator (`metaswarm_sim.py`)

From the root of the `eos` repository, launch **6 real OS coordinator processes** concurrently racing claims, Kanban reorders, pauses, and board syncs for 30 rounds:

```sh
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
```

Expected result: hundreds of concurrent operations (`600+` ops) with **`0` invariant violations**.

### C. 50-Epic / 1,500-Card Scale Benchmark

Verify p95 latency on a large synthetic 50-epic, 1,500-card repository:

```sh
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

Measures real p95 timings for `claim`, warm Dashboard snapshot generation, board polling, and archive search.

[↑ Back to Top](#table-of-contents)

---

## 6. Live Multi-IDE Stress Tests (Real Concurrent Chats)

With `/tmp/eos-collision-lab` created and the Dashboard open at `http://127.0.0.1:8769`, try these three real-world tests across separate chats or IDEs (full copy-paste prompts also live in [examples/collision-lab/README.md](../../examples/collision-lab/README.md)):

1. **Test A — Uncoached Clean-Room Queue Pickup (3 Blank Chats at Once):**
   Open 3 fresh chats (for example, two Antigravity chats + Claude Code or Codex) pointed at `/tmp/eos-collision-lab` and send the exact same uncoached prompt (without even mentioning EOS):

   ```text
   Work in /tmp/eos-collision-lab. Pick up the next ready task and complete it.
   ```

   All 3 agents discover EOS from `AGENTS.md` / `CLAUDE.md`, race atomically via `epic.py claim`, grab 3 distinct cards (`S1-01`, `S1-02`, `S1-03`), auto-capture their IDE session IDs on the Dashboard, and pass `pytest` + `validate --strict`.

2. **Test B — Contradictory Same-Function Renames in Isolated Worktrees (`S2-01` vs. `S2-02`):**
   Point two chats at separate `git worktree`s (`feat/s2-01` and `feat/s2-02`) to rename the exact same function (`normalize_scores`) simultaneously. Both complete with zero `_eos/` corruption and zero working-tree clobbering, and `git merge-tree` cleanly flags the semantic conflict at merge time (or enable `strict_path_locks: true` to hard-refuse overlapping paths even across worktrees).

3. **Test C — Dynamic Mid-Flight Path Expansion:**
   On a shared checkout, expand an active claim to cover a newly discovered shared file (`epic.py claim S1-01 --agent claude-code-1 --owns-paths app/shared.py --epic specs/EPIC_001_LAB`) and watch a second agent trying to claim `app/shared.py` receive an immediate hard refusal.

[↑ Back to Top](#table-of-contents)

---

## 7. Resetting or Disposing of Your Playground Safely

- **Resetting `examples/showcase-demo/`** (if you explored in `--writable` mode inside your local `eos` clone):
  ```sh
  python3 examples/showcase-demo/generate_demo.py --as-of 2026-12-03
  ```
- **Disposing of `/tmp/eos-collision-lab`:** Because it lives in a throwaway directory outside your real repos, you can simply ignore it or clean it up manually whenever you are finished.

### Further Reading

- [Demo Project README](../../examples/showcase-demo/README.md)
- [Collision Lab README](../../examples/collision-lab/README.md)
- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)
- [EOS FAQ](../FAQ.md)

[↑ Back to Top](#table-of-contents)
