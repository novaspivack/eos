# Terminal Control Room (`eos top`) & Empirical FinOps Handbook

Monitor active swarms, worktrees, stalls, and budgets in real time from any SSH terminal or tmux pane with zero dependencies—and measure true **cost per verified-done card**, **rework waste**, and **first-pass verification rates** across AI models and coding tools. This handbook documents `framework/eos_top.py`, `framework/eos_finops.py`, and `framework/eos_finops_parsers.py`.

## Table of Contents

1. [Overview: Terminal Control Room & Empirical FinOps](#overview-terminal-control-room--empirical-finops)
2. [Launching `eos top` (TUI, `--once --json`, and `--status-line`)](#launching-eos-top-tui---once---json-and---status-line)
3. [Interactive Controls, Confirmation Gates & ANSI Sanitization](#interactive-controls-confirmation-gates--ansi-sanitization)
4. [Recording & Opt-In Local Usage Ingestion (`eos usage`)](#recording--opt-in-local-usage-ingestion-eos-usage)
5. [Pricing Overrides, Billing Modes & `DOC-15` Hygiene](#pricing-overrides-billing-modes--doc-15-hygiene)
6. [Empirical FinOps Leaderboard & Privacy-Safe Share Cards](#empirical-finops-leaderboard--privacy-safe-share-cards)
7. [Related Documentation](#related-documentation)

---

## Overview: Terminal Control Room & Empirical FinOps

Web dashboards are ideal in a browser, but when you are working inside tmux, SSH, or a terminal IDE pane, you often want an instant `htop`-style control room. **`eos top`** provides that cockpit using **pure Python 3.10+ stdlib** (`curses` with a pure VT100 ANSI fallback, zero `textual`/`rich`/`urwid` dependencies) and **`os.stat()`-gated caching** that consumes zero LLM tokens while idle.

Alongside live telemetry, most token trackers only count raw tokens spent—ignoring whether an agent's work actually passed verification or had to be reclaimed and redone. **Empirical FinOps** attributes local usage events (`verified_done` vs. `rework_*` vs. `unattributed`) against real card outcomes so you can compare models and tools on **cost per verified card** and **first-pass verify rate**.

[↑ Back to Top](#table-of-contents)

---

## Launching `eos top` (TUI, `--once --json`, and `--status-line`)

Run `eos top` directly inside any EOS repository (or via `~/.eos/bin/eos top --repo <PATH>`):

```sh
# 1. Launch interactive live Terminal Control Room (default 1.0s stat-gated refresh)
python3 eos/epic.py top

# 2. Scope to one epic or run strictly read-only (disables pause/reclaim/directive mutations)
python3 eos/epic.py top --epic EPIC_001_APP --readonly

# 3. Scriptable non-TTY modes: single frame, JSON snapshot, or 1-line tmux/shell status bar
python3 eos/epic.py top --once --plain --no-color
python3 eos/epic.py top --once --json
python3 eos/epic.py top --status-line
```

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `--repo <PATH>` | `cwd` | Target repository root. |
| `--epic <ID>` | all epics | Filter fleet and queue display to one epic. |
| `--interval <SEC>` | `1.0` | Refresh cadence in seconds (`TopSnapshotCache` skips rebuilds when `os.stat()` signatures are unchanged). |
| `--once` | `false` | Render one frame and exit cleanly (ideal for CI logs or scripts). |
| `--json` | `false` | Emit a single structured JSON snapshot and exit. |
| `--plain` / `--no-color` | `false` | Disable `curses` and ANSI colors for dumb terminals or logs. |
| `--status-line` | `false` | Emit a compact single-line summary for shell prompts or tmux status bars. |
| `--agent <ID>` | auto | Actor handle used for interactive board directives or leader actions. |
| `--readonly` | `false` | Enforce read-only mode (all mutating shortcuts disabled). |

[↑ Back to Top](#table-of-contents)

---

## Interactive Controls, Confirmation Gates & ANSI Sanitization

Every interactive mutation in `eos top` passes through the Lean 4–verified **`evaluate_top_action_gate()`** policy (`TopControlGateMatrix.lean`), enforcing `--readonly`, Leader authority in `multi_user` mode, pause-state checks, and explicit confirmation prompts.

| Key | Action | Notes & Safety Gate |
| :--- | :--- | :--- |
| `j` / `k` or `↓` / `↑` | Select card / worker row | Navigates the active fleet list. |
| `R` | Force snapshot refresh | Bypasses `TopSnapshotCache` immediately. |
| `p` | Pause / Resume Metaswarm | Prompts confirmation; disabled under `--readonly` or non-Leader `multi_user`. |
| `r` | Reclaim stalled card | Only allowed when selected card is flagged stalled (`deny_card_not_stalled` otherwise). |
| `d` | Dirty Worktree Diff overlay | Shows bounded, secret-redacted local dirty worktree diff (`j`/`k`/Space/`Esc`/`q`/`d`). |
| `m` | Send 1-line directive | Prompts for a 1-line message (`m`) posted to `.eos-board/` for the selected agent/epic. |
| `l` | FinOps Leaderboard overlay | Displays empirical cost-per-verified-card and rework breakdown inside the TUI. |
| `q` | Quit | Restores terminal state cleanly. |

**Terminal escape-injection defense:** Untrusted peer messages, card titles, and diff lines pass through `sanitize_terminal_text()` (verified by static AST ratchets across every render path), stripping C0/C1 controls, DEL, ANSI CSI/OSC/DCS/APC/PM/SOS sequences (blocking OSC 52 clipboard hijacks and terminal title spoofing), Unicode BiDi overrides, and Unicode tag characters before drawing.

[↑ Back to Top](#table-of-contents)

---

## Recording & Opt-In Local Usage Ingestion (`eos usage`)

EOS keeps all token and cost records strictly local inside gitignored `.eos-local/usage_ledger.json` (`0600`)—never in tracked Git files and never transmitted over the network.

### 1. Explicit Usage Recording (`eos usage record`)

Agents, hooks, CI runners, or scripts can record token/cost telemetry explicitly against a card, tool, model, stage, and outcome:

```sh
# Record an explicit usage event tied to a card and model
python3 eos/epic.py usage record \
  --card S1-01 \
  --epic specs/EPIC_001_APP \
  --tool claude \
  --model claude-sonnet-4-5 \
  --input-tokens 8500 \
  --output-tokens 3200 \
  --cache-read-tokens 4000 \
  --wall-seconds 42 \
  --stage implement
```

### 2. Opt-In Bounded Local Session Ingestion (`eos usage ingest`)

Instead of manually entering numbers, you can opt in to scanning local **Claude Code** (`~/.claude/projects/**/*.jsonl`) and **OpenAI Codex** (`~/.codex/sessions/**/*.jsonl`) JSONL session logs:

```sh
# Preview what would be ingested without writing .eos-local/usage_ledger.json
python3 eos/epic.py usage ingest --tool all --since 24 --dry-run

# Ingest recent Claude Code & Codex session usage into the local ledger
python3 eos/epic.py usage ingest --tool all --since 48
```

**Strict safety boundaries on `usage ingest`:**

- **Strictly opt-in & read-only on logs:** Never runs automatically in the background and never modifies IDE session files.
- **Content-safe & bounded:** Parses token usage metadata only (never prompt/response prose), enforces file-size/line/count caps (`16 MiB` / `50,000` lines / `2,000` files), deduplicates via bounded cursor hashes (`512`), and **never touches binary `.pb` or SQLite files** (Antigravity `.pb` and OpenCode SQLite emit a structured `parse_warnings` note recommending `eos usage record` instead).

[↑ Back to Top](#table-of-contents)

---

## Pricing Overrides, Billing Modes & `DOC-15` Hygiene

Because model pricing changes frequently and many teams run on flat subscriptions or local GPUs, EOS never claims hardcoded fallback prices are authoritative billing truth:

1. **Resolution precedence:** Per-repo **`.eos-local/pricing.json`** (`0600`) → user-global **`~/.eos/pricing.json`** (`0600`) → explicit **`DEFAULT_PRICING_FALLBACK`** (tagged `cost_source: "estimated_fallback"`).
2. **Billing modes:** Set `"billing_mode"` per model to `"api"` (priced per 1M input/output/cache-read tokens), `"subscription"` (tracks tokens and verified cards without misleading API dollar totals), or `"local"` (`$0.00` local inference such as Ollama/LM Studio).
3. **Doctor `DOC-15` hygiene check:** `epic.py doctor` verifies that `.eos-local/usage_ledger.json` and `.eos-local/pricing.json` are never Git-tracked, remain gitignored with strict `0600` permissions, and warns when pricing tables exceed their `stale_after_days` window (default `90` days).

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

[↑ Back to Top](#table-of-contents)

---

## Empirical FinOps Leaderboard & Privacy-Safe Share Cards

`evaluate_finops_attribution_gate()` (`FinopsAttributionGateMatrix.lean`) classifies every usage record into **Verified Done**, **Rework** (`rework_reclaim`, `rework_verify_fail`, `rework_rewind`, `abandoned`), or **Unattributed**, and guards private epics fail-closed (`redact_private_from_share`).

```sh
# Print the empirical FinOps leaderboard for this repository
python3 eos/epic.py usage leaderboard

# Emit an anonymized, privacy-safe Markdown share card (excludes private epics and host paths)
python3 eos/epic.py usage leaderboard --share-card
```

### Where Empirical FinOps Appears

- **CLI:** `epic.py usage show [--card <ID>]` and `epic.py usage leaderboard [--share-card] [--json]`.
- **TUI (`eos top`):** Press `l` for the live leaderboard overlay.
- **Dashboard:** Open the **FinOps** tab (with **Copy Anonymized Share Card** button and cost breakdown), or ask the `$0` local EOS Chat Assistant *"Which model has the lowest rework cost?"*.
- **MCP (`readonly` profile):** Query **`eos_finops_leaderboard`** tool or **`eos://finops`** read-only privacy-filtered resource.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Native Git Worktrees & `eos rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — How `eos rewind` logs `rework_rewind` events and manages linked worktrees
- **[Power Workflows Handbook](POWER_WORKFLOWS_HANDBOOK.md)** — End-to-end recipes combining `eos init`, PR Proof Packets, worktrees, `eos rewind`, and `eos top`
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — `eos_finops_leaderboard`, `eos_usage_record`, and `eos://finops` MCP integration
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — `TopControlGateMatrix.lean` and `FinopsAttributionGateMatrix.lean`

[↑ Back to Top](#table-of-contents)
