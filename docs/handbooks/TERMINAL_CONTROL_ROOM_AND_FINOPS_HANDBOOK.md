# Terminal Control Room (`cns top`) & Empirical FinOps Handbook

Monitor active swarms, worktrees, stalls, and budgets in real time from any SSH terminal or `tmux` pane with zero dependencies—and measure true **cost per verified-done card**, **rework waste**, and **first-pass verification rates** across AI models and coding tools. This handbook covers `framework/cns_top.py`, `framework/cns_finops.py`, and `framework/cns_finops_parsers.py`.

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

SwarmCNS™ pairs a pure-Python terminal operations cockpit (`cns top`) with a strictly local, outcome-linked cost engine (**Empirical FinOps**):

- **Terminal Control Room (`cns top`):** An `htop`-style live terminal monitor built on pure Python 3.10+ stdlib (`curses` with a pure VT100 ANSI fallback, zero external UI packages) and `os.stat()`-gated caching that burns zero LLM tokens while idle.
- **Empirical FinOps (`cns usage`):** A local ledger and attribution engine that ties token, wall-time, and ACU usage directly to real card outcomes (`verified_done` vs. `rework_*` vs. `unattributed`).

### What Problem It Solves

Browser dashboards are ideal on a desktop monitor, yet engineers supervising builds over SSH, inside `tmux`, or in a terminal IDE pane need instant keyboard control without spinning up a web server. Meanwhile, ordinary AI cost dashboards only count *raw tokens spent*—hiding whether a cheaper model actually cost *more* after repeated failures, stalled claims, and manual rewinds.

### Who It Is For

- **Engineers and swarm coordinators** monitoring active workers, dirty worktrees, or multi-repo portfolios from a terminal.
- **Tech leads and solo builders** comparing AI models and coding tools on **cost per verified card** and **first-pass verification rate**.
- **Security-conscious teams** who want usage ledgers, pricing tables, and share cards to remain strictly local and fail-closed on private epics.

### Key Mental Model

Think of `cns top` and Empirical FinOps as a **flight deck plus a yield meter**:

- **`cns top` watches live execution safely:** Every interactive mutation (Pause/Resume, Reclaim, Directive) is gated by a Lean 4–verified action matrix, and every untrusted peer string or diff line is stripped of terminal escape injections before drawing.
- **Empirical FinOps measures shipped yield, not raw spend:** Usage events live strictly inside gitignored `0600` local files (`.cns-local/usage_ledger.json`) and score each model by how reliably it delivers verified `done` cards without rework.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **SSH / `tmux` Fleet Supervision** | Supervising a multi-agent build over SSH or inside a split terminal pane | `cns top` renders live fleet state with zero extra packages and zero idle LLM cost; `--status-line` feeds a 1-line `tmux` status bar |
| **Multi-Repo Portfolio Triage** | Monitoring several local SwarmCNS repositories at once | `cns top --portfolio` aggregates trust-verified repository health and lets you drill into an individual repo |
| **Unsticking Stalled Workers** | An agent hangs mid-card or leaves dirty edits behind | Press `d` for a secret-redacted dirty diff overlay, `r` to reclaim a stalled card, or `m` to post a 1-line board directive |
| **Measuring Model Rework Waste** | Deciding whether Model A or Model B delivers cheaper verified code | `cns usage ingest --tool all` + `cns usage leaderboard` ranks models by cost per verified card and first-pass verify rate |
| **Tracking Subscription & Local Models** | Running flat-rate coding subscriptions, Devin ACUs, or local Ollama/LM Studio models | Per-model `"billing_mode"` (`"api"`, `"subscription"`, `"local"`) and `--acus` track throughput accurately without fake dollar totals |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose an engineering lead runs a parallel build in `specs/EPIC_001_APP` across two tools and wants live supervision plus a cost comparison afterward:

1. **Monitor live from the terminal:** The lead opens `python3 cns/epic.py top` in a `tmux` split pane. When `worker-2` stalls on `S1-04`, `cns top` highlights the stall row. The lead presses `d` to inspect the secret-redacted dirty worktree diff, confirms the worker drifted into the wrong module, and presses `r` to reclaim `S1-04` cleanly (passing the Lean 4 `evaluate_top_action_gate()` stall check), then presses `m` to post a 1-line guidance directive to `.cns-board/`.
2. **Ingest local session usage:** Once the sprint finishes, the lead previews local session logs with `python3 cns/epic.py usage ingest --tool all --since 48 --dry-run` and commits them locally into `.cns-local/usage_ledger.json` (`0600`).
3. **Compare verified yield and share safely:** Pressing `l` inside `cns top` (or running `python3 cns/epic.py usage leaderboard --share-card`) shows that `claude-sonnet-4-5` landed 4 verified cards on the first pass, while the reclaimed `S1-04` attempt is categorized cleanly under `rework_reclaim`. The anonymized share card strips all private epics and host paths before posting to the team channel.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Launch `cns top` (Live TUI, Snapshot, or `tmux` Status Line)

Run `cns top` directly inside any SwarmCNS repository (or via `~/.cns/bin/cns top --repo <PATH>`):

```sh
# 1. Launch interactive live Terminal Control Room (default 1.0s stat-gated refresh)
python3 cns/epic.py top

# 2. Scope to one epic or run strictly read-only (disables pause/reclaim/directive mutations)
python3 cns/epic.py top --epic EPIC_001_APP --readonly

# 3. Monitor multiple local repositories in portfolio mode
python3 cns/epic.py top --portfolio

# 4. Scriptable non-TTY modes: single frame, JSON snapshot, or 1-line tmux/shell status bar
python3 cns/epic.py top --once --plain --no-color
python3 cns/epic.py top --once --json
python3 cns/epic.py top --status-line
```

### Step 2: Record or Opt In to Local Session Ingestion (`cns usage`)

Record usage explicitly from hooks/scripts, or opt in to scanning local **Claude Code** (`~/.claude/projects/**/*.jsonl`) and **OpenAI Codex** (`~/.codex/sessions/**/*.jsonl`) JSONL session logs (plus optional Devin `--acus` or loopback `otlp-listen`):

```sh
# 1. Record an explicit usage event tied to a card and model
python3 cns/epic.py usage record \
  --card S1-01 \
  --epic specs/EPIC_001_APP \
  --tool claude \
  --model claude-sonnet-4-5 \
  --input-tokens 8500 \
  --output-tokens 3200 \
  --cache-read-tokens 4000 \
  --wall-seconds 42 \
  --stage implement

# 2. Preview what local session logs would be ingested without writing .cns-local/usage_ledger.json
python3 cns/epic.py usage ingest --tool all --since 24 --dry-run

# 3. Ingest recent Claude Code, Codex, Antigravity & OpenCode session usage into the local ledger
python3 cns/epic.py usage ingest --tool all --since 48
```

### Step 3: Configure Local Pricing Overrides *(Optional)*

Create `.cns-local/pricing.json` (`0600`) for per-repo pricing or `~/.cns/pricing.json` (`0600`) for user-global defaults, specifying `"api"`, `"subscription"`, or `"local"` billing modes:

```json
{
  "effective_date": "2026-12-09",
  "stale_after_days": 90,
  "models": {
    "claude-sonnet-4-5": {
      "input_per_1m": 3.0,
      "output_per_1m": 15.0,
      "cache_read_per_1m": 0.3,
      "billing_mode": "api"
    },
    "qwen3-coder-local": {
      "input_per_1m": 0.0,
      "output_per_1m": 0.0,
      "billing_mode": "local"
    }
  }
}
```

### Step 4: Inspect the Empirical FinOps Leaderboard & Verify `DOC-15`

View cost per verified card and rework rates, generate an anonymized share card, and run Doctor to verify local-only ledger/pricing hygiene:

```sh
# 1. Print the empirical FinOps leaderboard for this repository
python3 cns/epic.py usage leaderboard

# 2. Emit an anonymized, privacy-safe Markdown share card (excludes private epics and host paths)
python3 cns/epic.py usage leaderboard --share-card

# 3. Verify .cns-local/usage_ledger.json & pricing.json hygiene (DOC-15)
python3 cns/epic.py doctor --no-global --strict
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### `cns top` CLI Flags

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `--repo <PATH>` | `cwd` | Target repository root. |
| `--epic <ID>` | all epics | Filter fleet and queue display to one epic. |
| `--interval <SEC>` | `1.0` | Refresh cadence in seconds (`TopSnapshotCache` skips rebuilds when `os.stat()` signatures are unchanged). |
| `--once` | `false` | Render one frame and exit cleanly (ideal for CI logs or scripts). |
| `--json` | `false` | Emit a single structured JSON snapshot and exit. |
| `--plain` / `--no-color` | `false` | Disable `curses` and ANSI colors for dumb terminals or logs. |
| `--status-line` | `false` | Emit a compact single-line summary for shell prompts or `tmux` status bars. |
| `--portfolio` | `false` | Monitor multiple local repositories in portfolio mode (`--repos <PATH...>` to specify explicitly). |
| `--agent <ID>` | auto | Actor handle used for interactive board directives or leader actions. |
| `--readonly` | `false` | Enforce read-only mode (all mutating shortcuts disabled). |

### Interactive Controls, Confirmation Gates & ANSI Sanitization

Every interactive mutation in `cns top` passes through the Lean 4–verified **`evaluate_top_action_gate()`** policy (`TopControlGateMatrix.lean`), enforcing `--readonly`, Leader authority in `multi_user` mode, pause-state checks, and explicit confirmation prompts.

| Key | Action | Notes & Safety Gate |
| :--- | :--- | :--- |
| `j` / `k` or `↓` / `↑` | Select card / worker row | Navigates the active fleet list. |
| `R` | Force snapshot refresh | Bypasses `TopSnapshotCache` immediately. |
| `p` | Pause / Resume Metaswarm | Prompts confirmation; disabled under `--readonly` or non-Leader `multi_user`. |
| `r` | Reclaim stalled card | Only allowed when selected card is flagged stalled (`deny_card_not_stalled` otherwise). |
| `d` | Dirty Worktree Diff overlay | Shows bounded, secret-redacted local dirty worktree diff (`j`/`k`/Space/`Esc`/`q`/`d`). |
| `m` | Send 1-line directive | Prompts for a 1-line message (`m`) posted to `.cns-board/` for the selected agent/epic. |
| `l` | FinOps Leaderboard overlay | Displays empirical cost-per-verified-card and rework breakdown inside the TUI. |
| `q` | Quit | Restores terminal state cleanly. |

**Terminal escape-injection defense:** Untrusted peer messages, card titles, and diff lines pass through `sanitize_terminal_text()` (verified by static AST ratchets across every render path), stripping C0/C1 controls, DEL, ANSI CSI/OSC/DCS/APC/PM/SOS sequences (blocking OSC 52 clipboard hijacks and terminal title spoofing), Unicode BiDi overrides, and Unicode tag characters before drawing.

### Usage Storage & Ingestion Safety Boundaries (`cns usage`)

SwarmCNS keeps all token and cost records strictly local inside gitignored `.cns-local/usage_ledger.json` (`0600`)—never in tracked Git files and never transmitted over the network.

- **Strictly opt-in & read-only on logs:** `cns usage ingest` never runs automatically in the background and never modifies IDE session files.
- **Content-safe & bounded:** Parses token usage metadata only (never prompt/response prose), enforces file-size/line/count caps (`16 MiB` / `50,000` lines / `2,000` files), deduplicates via bounded cursor hashes (`512`), and **never touches binary `.pb` files** (they emit a structured `parse_warnings` note recommending `cns usage record` instead) and opens SQLite only through the isolated read-only OpenCode helper.
- **Every IDE, one command:** `--tool all` covers Claude Code (`~/.claude/projects`), Codex (`~/.codex/sessions`), Antigravity (native `transcript.jsonl` under `~/.gemini/antigravity/brain`, plus OTLP JSONL), and OpenCode (read-only SQLite). Antigravity transcripts are read for metrics only (`model`, token counts, timestamp, conversation ID) and are scoped to this repository by path mention or a known card/presence session ID. Other tools (Cursor, Windsurf, Cline, Roo, Devin) use `cns usage record`.
- **Honest when there is no telemetry:** Lifecycle markers written by `release`/`reclaim` carry the card's real stage and are tagged `unattributed` with zero tokens. When a row has no token, cost, or ACU data at all, the Dashboard and leaderboard show `—` and `No telemetry` instead of a fake `$0.0000 Explicit` (`has_cost_telemetry: false`, `unmetered_cards`).
- **ACUs & Loopback OTLP:** `cns usage record` accepts `--acus <N>` for Devin ACU accounting, and `cns usage otlp-listen` provides an opt-in loopback-only (`127.0.0.1`/`::1`) OTLP HTTP/JSON receiver.

### Pricing Precedence, Billing Modes & `DOC-15` Hygiene

Because model pricing changes frequently and many teams run on flat subscriptions or local GPUs, SwarmCNS never claims hardcoded fallback prices are authoritative billing truth:

1. **Resolution precedence:** Per-repo **`.cns-local/pricing.json`** (`0600`) → user-global **`~/.cns/pricing.json`** (`0600`) → explicit **`DEFAULT_PRICING_FALLBACK`** (tagged `cost_source: "estimated_fallback"`, including built-in starter fallback rates for DeepSeek, xAI, Groq, Mistral, OpenRouter slugs, and GPT-4.1 models).
2. **Billing modes:** Set `"billing_mode"` per model to `"api"` (priced per 1M input/output/cache-read tokens), `"subscription"` (tracks tokens and verified cards without misleading API dollar totals), or `"local"` (`$0.00` local inference such as Ollama/LM Studio).
3. **Doctor `DOC-15` hygiene check:** `epic.py doctor` verifies that `.cns-local/usage_ledger.json` and `.cns-local/pricing.json` are never Git-tracked, remain gitignored with strict `0600` permissions, and warns when pricing tables exceed their `stale_after_days` window (default `90` days).

### Empirical FinOps Attribution & Multi-Surface Access

`evaluate_finops_attribution_gate()` (`FinopsAttributionGateMatrix.lean`) classifies every usage record into **Verified Done**, **Rework** (`rework_reclaim`, `rework_verify_fail`, `rework_rewind`, `abandoned`), or **Unattributed**, and guards private epics fail-closed (`redact_private_from_share`).

- **CLI:** `epic.py usage show [--card <ID>]` and `epic.py usage leaderboard [--share-card] [--json]`.
- **TUI (`cns top`):** Press `l` for the live leaderboard overlay.
- **Dashboard:** Open the **FinOps** tab (with **Copy Anonymized Share Card** button and cost breakdown), or ask the `$0` local SwarmCNS Chat Assistant *"Which model has the lowest rework cost?"*.
- **MCP (`readonly` profile):** Query the **`cns_finops_leaderboard`** tool or **`cns://finops`** read-only privacy-filtered resource.

### Budget Reclaim Lifecycle & `$0` Watcher Hygiene

- **Budget-breach -> Owner Inbox -> Reclaim loop:** When a card pauses or exhausts its budget, SwarmCNS opens a single deduplicated `[Budget Escalation]` entry in Owner Inbox (`_cns/OWNER_INBOX.md`). Raising the card/project budget and running `epic.py reclaim <ID>` automatically resolves that `[Budget Escalation]` entry once the card reclaims cleanly (with an optional `orchestrator tick` watchdog highlighting unclaimed raised-budget or unblocked cards when Autopilot is off).
- **Zero-token wait & watcher hygiene:** Parked agents waiting on a sibling card or downstream `depends_on` edge should run `$0` `epic.py wait-card <ID>` or `epic.py board watch --wake-on-release` (listening to `.cns-board/events.jsonl`) instead of LLM polling loops, and scheduled monitors belong in fresh, empty lightweight chats rather than heavy planning threads.
- **Unified Model Router (`cns models`):** See the [Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) for hard `max_usd_per_day` / `max_usd_per_card` caps that downgrade cleanly to `$0` deterministic mode and alert Owner Inbox.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)** — Per-task `cns models` routing, anti-escalation guards, and hard daily/per-card USD caps
- **[Native Git Worktrees & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — How `cns rewind` logs `rework_rewind` events and manages linked worktrees
- **[Power Workflows Handbook](POWER_WORKFLOWS_HANDBOOK.md)** — End-to-end recipes combining `cns init`, PR Proof Packets, worktrees, `cns rewind`, and `cns top`
- **[Hybrid Recall, `wake_on:` Triggers, Role-Stack Bake-Offs & Sim-Lab Handbook](RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)** — `cns top --portfolio` and OTLP/OpenCode/Devin FinOps details
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — `cns_finops_leaderboard`, `cns_usage_record`, and `cns://finops` MCP integration
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — `TopControlGateMatrix.lean` and `FinopsAttributionGateMatrix.lean`

[↑ Back to Top](#table-of-contents)
