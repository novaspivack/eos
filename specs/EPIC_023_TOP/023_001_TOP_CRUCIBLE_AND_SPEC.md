# 023_001_TOP — 4-Lens Crucible & Deep Technical Specification: `eos top` Live Terminal Control Room & Empirical Multi-Agent FinOps Leaderboard

> **Status:** Spec / Design Locked for `EPIC_023_TOP` · **Backlog Source:** `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-17.md` (`IDE-17` remains `status: deferred` until Project Owner explicitly promotes it) · **Commercial Boundary:** Explicitly undecided per `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-08.md:25-65`.

---

## Executive Self-Assessment

| Dimension | Rating / Estimate | Justification |
| :--- | :---: | :--- |
| **Feasibility** | **8.5 / 10** | Core EOS already has `stat()`-gated board watching (`framework/eos_board.py:4875-4950`), 4-signal liveness + retry-loop stall detection (`framework/epic.py:5937-6199`), secret-redacted dirty diffs (`framework/eos_diff.py:192-1015`), and `.eos-local/usage_ledger.json` (`framework/eos_device.py:876-1310`). The two genuinely hard parts are **(a)** cross-platform stdlib TUI robustness (Windows lacking native `curses` + `SIGWINCH` resizing + ANSI injection) and **(b)** honest telemetry attribution across heterogeneous CLI tools whose local session log formats evolve independently. Mitigated cleanly via VT100/plain-text fallback, strict control-char stripping, and explicit-first / opt-in-parser FinOps design. |
| **Virality** | **9.0 / 10** | Hits two high-signal developer pain points immediately: **(1)** an `htop`/`k9s`-style live side-pane showing 3–6 coding agents racing on a repo (huge screenshot/video appeal for tmux, Ghostty, iTerm2), and **(2)** empirical ground truth answering *"Which model actually ships verified code per dollar on MY repo?"* — turning EOS from "workflow overhead" into an indispensable money-saving & bragging-rights CLI tool. |
| **Effort** | **`M` (Medium)** | 8 cards across 3 waves (`S1-01..03`, `S2-01..02`, `S3-01..02`), ~1.5–2.5 engineering weeks with parallel swarm execution. |

---

## 4-Lens Crucible Analysis

We evaluated `IDE-17` through four independent adversarial lenses and resolved every tension directly in the architecture below.

### Lens 1 — Architecture & Systems Engineer
- **Zero-dependency constraint:** `pyproject.toml:40-42` permits ONLY Python 3.10+ stdlib and `PyYAML>=6.0`. Popular Python TUI frameworks (`textual`, `rich`, `urwid`, `blessed`) are strictly forbidden. `scripts/check_eos_invariants.py:5-7` enforces stdlib + PyYAML + sibling EOS module imports via AST inspection.
- **CPU & token budget:** Running a 1-second loop that invokes `git status` or `epic.py` subprocesses or re-parses 500 JSONL transcripts every tick would burn battery and lock files. Therefore `eos top` MUST use `os.stat()` signature caching (matching `eos_board.watch_board` at `framework/eos_board.py:4918-4923`) and only recompute expensive sections (git dirty checks, leaderboard rollups) when file `(st_mtime_ns, st_size, st_ino)` signatures change or on explicit operator keypress (`r` / `d` / `R`).
- **Ledger retention collision:** `framework/eos_device.py:54,965` currently prunes `.eos-local/usage_ledger.json` events older than `USAGE_LEDGER_RETENTION_SECONDS = 7 * 86400` on every `record_usage_event()`. A repo leaderboard loses all historical benchmark data after 7 days unless `eos_finops.py` maintains a durable, non-pruned `.eos-local/finops_rollup.json` archive (updated atomically under POSIX `flock` before pruning raw rolling events).
- **Zero-nested-lock invariant:** `scripts/check_eos_invariants.py:12-13` bans nested `epic_lock` + `board_lock`. `eos top` read paths are lock-free (`_load_control_readonly`, `_read_messages_readonly`, `load_usage_ledger`), and interactive mutations (`p`, `r`, `m`) delegate cleanly to `eos_board.pause_board`, `eos_board.resume_board`, `epic.reclaim_card`, and `eos_board.post_message` sequentially outside any outer lock.

### Lens 2 — Red-Team Security & Invariant Auditor (Strictly Defensive)
- **Attack Vector 1 — Terminal Escape / ANSI Injection:** Card titles, board messages, branch names, and transcript error previews can originate from external issue trackers (`modules/trackers/`), community applications, or remote agents. Rendering raw `\x1b[...` OSC/CSI sequences (e.g., OSC 52 clipboard overwrite, title spoofing, cursor hijack) directly to `curses` or ANSI stdout compromises the operator's terminal.
  - *Mitigation:* All untrusted strings MUST pass through `sanitize_terminal_text()` (stripping C0 `0x00..0x1f` except single-line space normalization, DEL `0x7f`, C1 `0x80..0x9f`, CSI/OSC/DCS sequences, and bidirectional override characters `U+202A..U+202E`, `U+2066..U+2069`, `U+E0000..U+E007F`).
- **Attack Vector 2 — Secret & PII Leakage via `d` Diffs or `--share-card`:** Pressing `d` opens dirty worktree diffs; running `eos usage leaderboard --share-card` generates shareable Markdown/ASCII summaries. Both risk leaking `.env` secrets, local filesystem paths (`/Users/...` / `/home/...`), private stream names (`force_private_streams` from `framework/eos_privacy.py`), or proprietary card titles.
  - *Mitigation:* Keystroke `d` MUST route strictly through `framework/eos_diff.py:collect_card_dirty_diff()`, inheriting `evaluate_dirty_diff_gate()`, `is_path_inside_worktree_boundary()`, `is_sensitive_path()`, and `redact_diff_text()` (`framework/eos_diff.py:192-313`). `--share-card` MUST pass `eos_privacy.load_privacy_policy()`, strip local home paths, replace repo/card identifiers with anonymized slugs or aggregates unless `--include-repo-name` is explicitly requested, and NEVER emit raw `.eos-local/` file paths or prompts.
- **Attack Vector 3 — Unprivileged Pause/Reclaim Bypass in `multi_user` Mode:** A contributor/observer running `eos top` locally might try pressing `p` (Resume) or `r` (Force-Reclaim) to override a Leader pause.
  - *Mitigation:* `eos top` has zero direct file-write shortcuts for board control or cards. It enforces `evaluate_top_action_gate()` locally AND delegates to `eos_board.pause_board`/`resume_board` (`framework/eos_board.py:3218-3288`) and `epic.reclaim_card` (`framework/epic.py:6238-6252`), which enforce Leader-only resume and force-reclaim checks on disk.
- **Attack Vector 4 — Symlink / Path Traversal in Session Parsers:** If a spoofed `session_id` contains `../` or points to a symlinked transcript file outside `~/.claude`, `~/.codex`, `~/.gemini`, or `~/.config/opencode`, a parser could read arbitrary local files (e.g., `~/.ssh/id_ed25519`).
  - *Mitigation:* Reuse `epic._local_transcript_candidates` path validation (`not sid or "/" in sid or "\\" in sid or ".." in sid` at `framework/epic.py:5437`), reject symlinks escaping the allowed tool session roots (`os.path.realpath` containment check), skip binary `.pb` files (`epic.py:5476`), and bound reads to `max_tail_bytes` / `max_file_bytes` caps.
- **Attack Vector 5 — Stale Hardcoded Pricing Violating Ground-Truth Honesty:** Bundling static USD/token prices silently as "actual USD cost" misleads operators whenever vendors change pricing or users run on flat-rate subscriptions (Claude Max, ChatGPT Pro, Antigravity Ultra, local Ollama).
  - *Mitigation:* Explicit `cost_usd` passed to `eos usage record` is tagged `cost_source: "explicit"`. Rates inferred from local session logs are computed via user-configurable `.eos-local/pricing.json` (or `~/.eos/pricing.json`) tagged `cost_source: "user_pricing_table"`. Bundled rates are named `DEFAULT_PRICING_FALLBACK` (marked `stale_after_days: 90` with an `effective_date`), tagged `cost_source: "estimated_fallback"`, and emit a visible `WARN` / TUI badge + `eos doctor` `DOC-13` advisory. Flat-rate/subscription or local models can set `price_per_1m_*: 0.0` with `billing_mode: "subscription"` or `"local"`!

### Lens 3 — Developer UX & Virality Architect
- **Zero-config instant gratification:** If `eos top` opens to an empty table when no agents are currently running, first-time users bounce in 5 seconds.
  - *Resolution:* When `active_fleet == 0`, `eos top` renders recent completed sessions (`eos_board.list_completed_presence` from `framework/eos_board.py:1973-2000`), ready queue top 5 (`epic.py ready`), and a live compact FinOps summary strip so `eos top` is immediately informative on any EOS repo—even when idle!
- **Responsive narrow-pane layout:** Developers run `eos top` inside a 45–60 column `tmux` or `Ghostty` side pane next to their editor.
  - *Resolution:* Define 3 responsive width breakpoints (`compact < 65 cols`, `standard 65..110 cols`, `wide > 110 cols`) plus graceful minimum-size guard (`< 24x8` displays a non-crashing `"Terminal too small (min 24x8)"` banner instead of throwing `curses.error: addwstr() returned ERR`).
- **Two-click shareability:** `--share-card` outputs a crisp, emoji-free or ASCII-clean Markdown/ANSI card showing per-model **Verified Cost/Card**, **1st-Pass Verify %**, **Rework %**, and **Median Cycle Time** with an explicit sample-size disclaimer (`n=... cards`) so developers don't look foolish posting 1-card noise.

### Lens 4 — Go-To-Market & Distribution Strategist
- **Target audience hierarchy:** Broad terminal-native AI developers (Claude Code, Codex CLI, OpenCode, Cursor, Antigravity users running `tmux` / `Ghostty` / `iTerm2` / `Alacritty`) come **first** for maximum organic virality; Cognition Devin (`ACU` cost mapping + `devin-cloud` roster badge) is supported cleanly as a **secondary** adapter building on `EPIC_020_GRD` `S1-03`.
- **Distribution wedge:** Every AI coding agent leaderboard on X/HN today uses synthetic benchmarks (`SWE-bench`). `eos usage leaderboard` creates the **first empirical, repo-specific, verification-backed** leaderboard (`"Cost per VERIFIED done card on YOUR repo"`). No signup, no SaaS proxy, no API key required.
- **Commercial boundary discipline (`IDE-08`):** Keep single-repo `eos top` + local FinOps leaderboard frictionless under AGPL-3.0 (candidate open-core placement) while preserving clean JSON contracts for a future **undecided** Commercial Edition (`IDE-08` Cross-Org AI FinOps Warehouse, department chargebacks, SSO).

---

## Pillar 1 — What We Already Have (Exact Grounded Codebase Inventory)

| Existing Capability | Exact Location (`path:line`) | What It Does Today | Exact Gap for `EPIC_023_TOP` |
| :--- | :--- | :--- | :--- |
| **Usage Ledger (`usage_ledger.json`)** | `framework/eos_device.py:53-55,196-198,876-978` | Stores `{kind, card_uid, tokens, cost_usd, actor, ts, ts_epoch}` in gitignored `.eos-local/usage_ledger.json` with `0o600` atomic writes & POSIX `flock`. | **Prunes events > 7 days (`USAGE_LEDGER_RETENTION_SECONDS = 7 * 86400`)**; lacks `tool`, `model`, `model_family`, `input_tokens`, `output_tokens`, `cache_tokens`, `cost_source`, `session_id`, `attempt_outcome` (`verified_done` vs `rework`). |
| **Rolling 24h & Card Budget Engine** | `framework/eos_device.py:980-1310`, `framework/epic.py:9908-9925,11952-12101` | `summarize_rolling_24h_usage()`, `evaluate_card_budget()`, `eos usage show|record|reset`. | No `eos usage leaderboard`, no `eos usage ingest`, no `--tool`/`--model`/`--stage` flags on `record`, no pricing table resolver. |
| **Card & Epic Telemetry Rollup** | `framework/streams.py:1833-1917,2516-2650`, `framework/eos_site.py:2216-2236` | Aggregates card YAML `telemetry` + `.eos-local/usage_ledger.json` into `telemetry_by_card`, `telemetry_by_epic`, `usage_24h`. | Totals only (`tokens`, `cost_usd`, `wall_clock_seconds`); does not separate verified-done vs rework cost, does not group by `model`/`tool`, and Dashboard (`framework/site_assets/app.js:605-611,8289-8293`) has no FinOps Leaderboard tab. |
| **Live Presence & Completed Roster** | `framework/eos_board.py:1943-2000` | `list_presence()` and `list_completed_presence()` read `.eos-board/presence.json` (`agent`, `role`, `status`, `last_seen`, `age_seconds`, `is_active`). | Not rendered in a live interactive terminal UI; no combined fleet+liveness+budget+worktree row view. |
| **`stat()`-Gated Watch & Pause Controls** | `framework/eos_board.py:879-915,3205-3310,4875-4950` | `watch_board()` uses `_file_stat_sig()` lock-free `stat()` gating with zero subprocesses in loop; `pause_board()` / `resume_board()` enforce role authority. | `watch_board()` is headless exit-code polling for agents, not an interactive operator TUI (`p`/`r`/`d`/`m`/`l`/`q`). |
| **4-Signal Liveness, Retry-Loop & Reclaim** | `framework/epic.py:331-342,5429-5509,5822-6255` | `_local_transcript_candidates()` (Antigravity, Claude Code, Codex), `detect_transcript_retry_loop()` (64 KB JSONL tail), `assess_card_liveness()`, `reclaim_card()`. | Transcript path finder inspects mtime and tool errors only — does not extract token usage/model fields and does not support OpenCode or Devin ACUs. |
| **Bounded Redacted Dirty Diff (`EPIC_020_GRD`)** | `framework/eos_diff.py:192-313,738-1015` | `collect_card_dirty_diff()`, `evaluate_dirty_diff_gate()`, `is_path_inside_worktree_boundary()`, `is_sensitive_path()`, `redact_diff_text()`. | Ready to wire directly to `eos top` `d` keystroke; needs pure-text ANSI-sanitized rendering adapter in `eos_top.py`. |
| **Privacy Gate (`EPIC_020_GRD`)** | `framework/eos_privacy.py:106-135,241-320` | `evaluate_card_privacy_gate()`, `load_privacy_policy()`, `check_privacy()`. | Needs integration into `eos_finops.py` so private streams/cards and `.eos-local/` data never leak into `--share-card` or static exports. |
| **Dashboard Tabs & 14-Lang i18n** | `framework/site_assets/index.html:153-176`, `framework/site_assets/i18n/locales.json:1-100`, `scripts/check_eos_invariants.py:1194-1320` | 6 core tabs + 14 locales (incl. RTL `ar`, `he`) enforced dynamically by `check_dashboard_i18n_parity`. | Needs FinOps Leaderboard UI keys across all 14 locales + RTL CSS verification. |

---

## Pillar 2 — What It Would Take to Build It (Files, Technical Realities & Landmines)

### 2.1 Files to Create & Modify

| Action | File Path | Responsibility |
| :--- | :--- | :--- |
| **CREATE** | `framework/eos_finops.py` | FinOps data model, `.eos-local/finops_rollup.json` durable archive, `usage_ledger.json` v2 additive fields, pricing table loader (`DEFAULT_PRICING_FALLBACK` + overrides), attribution & rework classifier, leaderboard rollup calculator, `--share-card` sanitizer, and `evaluate_finops_attribution_gate()`. |
| **CREATE** | `framework/eos_finops_parsers.py` | Strictly opt-in, read-only, bounded-tail local session-log parsers (`claude`, `codex`, `opencode`, `antigravity`, `devin`) with cursor deduplication and schema-drift warnings. |
| **CREATE** | `framework/eos_top.py` | Zero-dep stdlib `curses` + VT100 ANSI + `--once` plain-text/JSON Terminal Control Room, `stat()`-gated refresh loop, `sanitize_terminal_text()`, `evaluate_top_action_gate()`, and safe `p`/`r`/`d`/`m`/`l`/`q` action handlers. |
| **MODIFY** | `framework/eos_device.py` | Extend `record_usage_event()` with optional `tool`, `model`, `model_family`, `input_tokens`, `output_tokens`, `cache_tokens`, `cost_source`, `session_id`, `attempt_outcome`; invoke `eos_finops.archive_pruned_events()` before 7-day prune. |
| **MODIFY** | `framework/epic.py` | Add `top` subparser (`--repo`, `--epic`, `--interval`, `--once`, `--json`, `--plain`, `--no-color`, `--agent`) and extend `usage` subcommands (`record --tool --model ...`, `ingest`, `leaderboard`); record `attempt_outcome` markers on `release` / `reclaim` / `verify`. |
| **MODIFY** | `framework/eos_doctor.py` | Add `DOC-13` check: verify `.eos-local/{finops_rollup.json,pricing.json,ingest_state.json}` are gitignored and `0o600`, and warn if `DEFAULT_PRICING_FALLBACK` is > 90 days old without a local override. |
| **MODIFY** | `framework/eos_mcp.py` | Add read-tier `eos_finops_leaderboard` MCP tool (and optional `eos://finops` resource URI) respecting `evaluate_mcp_tool_gate` and privacy filtering. |
| **MODIFY** | `framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/{index.html,app.js,styles.css,i18n/*.json}` | Add Dashboard FinOps Leaderboard sub-view/panel + live local-only `GET /api/finops/leaderboard` (excluded from static/public HTML exports), local `$0` chat intents in `eos_control.py`, and 14-language + RTL UI parity. |
| **MODIFY** | `scripts/export_eos_tables_to_lean.py`, `formal/lean/EOSFormal.lean`, **CREATE** `formal/lean/EOSFormal/{TopControlGateMatrix,FinopsAttributionGateMatrix}.lean` | Auto-export and prove `evaluate_top_action_gate()` and `evaluate_finops_attribution_gate()` (`0 sorry`, `0 axiom`). |
| **MODIFY** | `scripts/check_eos_invariants.py` | Add AST & hygiene ratchets for `eos_top.py` / `eos_finops.py` / `eos_finops_parsers.py` (stdlib-only, control-char sanitization, `.eos-local/` leak ban, HTTP gate on `/api/finops/*`). |
| **CREATE** | `tests/test_finops_ledger.py`, `tests/test_finops_parsers.py`, `tests/test_eos_top.py`, `tests/test_dashboard_finops.py`, `tests/test_top_finops_chaos.py` | Full unit, CLI, MCP, Dashboard, 14-lang i18n, and seeded chaos fuzz coverage. |
| **MODIFY / CREATE** | `docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `docs/FAQ.md`, `docs/VERIFICATION.md`, `docs/i18n/*`, `framework/EOS_ASSISTANT_KNOWLEDGE.md` | Canonical + 8-language docs and assistant knowledge sync. |

### 2.2 Brutal Honesty on Zero-Dep TUI & Local Session Parsers

1. **`curses` cross-platform reality:**
   - **macOS & Linux:** Python ships `curses` linked against `ncurses`/`ncursesw`, works cleanly in `tmux`, `Ghostty`, `iTerm2`, `Kitty`, `Alacritty`, `WezTerm`, and SSH sessions.
   - **Windows:** Standard CPython on Windows does **NOT** include `_curses` (requires third-party `windows-curses`, which violates EOS's zero-dep rule).
   - **Non-TTY / CI / Agents:** Piped stdout or agent shells cannot run raw-mode `curses`.
   - **Design:** `eos_top.py` detects `curses` importability AND `sys.stdout.isatty()` AND `--plain`/`--once`. On Windows without `curses`, it falls back cleanly to a pure-stdlib VT100 ANSI screen loop (`os.system("")` is banned by `check_eos_invariants.py`, so use `ctypes.windll.kernel32.SetConsoleMode` safely on `nt` only, or plain-text `--once` snapshots!). Never crash on `ImportError: No module named '_curses'`.

2. **Brutal honesty on local CLI session-log formats:**
   - **Claude Code (`~/.claude/projects/*/*.jsonl`):** Currently stores JSONL with assistant message `usage` (`input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `model`), *but* schema keys vary across Claude Code versions and subagent sidecar files (`agent-*.jsonl`).
   - **OpenAI Codex CLI (`~/.codex/sessions/**/*.jsonl`):** Has shifted directory layouts (date-nested `YYYY/MM/DD/rollout-*.jsonl` vs flat `<sid>.jsonl` checked at `epic.py:5461`) and event types (`token_count`, `response.completed`).
   - **OpenCode / Antigravity / Devin:**
     - **OpenCode:** Local SQLite/JSON session storage paths vary by XDG config (`~/.local/share/opencode/`); SQLite reads risk lock contention with active OpenCode writes unless opened read-only URI (`?mode=ro`).
     - **Antigravity:** Conversation logs live in protobuf `~/.gemini/antigravity/conversations/<sid>.pb` (`epic.py:5445` explicitly skips `.pb`!) and `.system_generated/logs/transcript.jsonl` (`epic.py:5441`), which may or may not include billing token counts depending on runtime surface.
     - **Devin (`devin-cloud`):** Cloud ACUs are billed server-side via Cognition APIs (`api.devin.ai`); local EOS core (`zero network calls`) **cannot** fetch Devin ACUs directly. Devin ACUs enter EOS only via explicit `epic.py usage record --tool devin --tokens 0 --cost-usd <acu_usd>` (or external webhook/integration recipe pushing into `.eos-local/`).
   - **Conclusion:** Local session parsers MUST be **opt-in, best-effort adapters (`eos usage ingest`)**, never the sole source of truth! Explicit `eos usage record` (and MCP/hook instrumentation) is primary ground truth; parsed entries carry `cost_source: "session_estimated"` (or `"estimated_fallback"` if pricing wasn't user-configured), emit structured `parse_warnings` on unknown schemas without crashing, and never fabricate numbers when token fields are absent.

### 2.3 Hidden Technical Landmines & Mitigations

| Landmine | Failure Mode | Concrete Mitigation |
| :--- | :--- | :--- |
| **Terminal Resize (`SIGWINCH`) & Tiny Panes** | `curses.addstr()` raises `curses.error` when writing past `COLS`/`LINES`, crashing `eos top`. | Catch `curses.error` at cell write helper (`_safe_addstr`), handle `curses.KEY_RESIZE` + `shutil.get_terminal_size()`, enforce `min(width, cols - 1)` clipping, and switch cleanly to `"Terminal too small"` notice below `24x8`. |
| **ANSI / OSC Escape Injection** | Malicious card title or board message (`\x1b]52;c;...\x07`) hijacks clipboard or spoofs TUI prompts. | Mandatory `sanitize_terminal_text()` on all dynamic strings before rendering; enforced by AST/unit/chaos tests. |
| **Stale Hardcoded Pricing Table** | Vendor price cuts or new models make hardcoded USD/1M token numbers silently wrong. | Keep `DEFAULT_PRICING_FALLBACK` minimal, explicitly dated, and overridden cleanly by `.eos-local/pricing.json` / `~/.eos/pricing.json`; surface `estimated_fallback` badge + age warning (`> 90d`) in TUI, CLI, and `eos doctor` `DOC-13`. |
| **Multi-Agent Attribution Ambiguity** | Agent A starts `S1-01` (claude), gets reclaimed, Agent B finishes `S1-01` (codex), Agent C runs Skeptic QA (gemini). Who gets credit and cost? | Track per-session attribution windows in `usage_ledger.json` (`session_id`, `actor`, `tool`, `model`, `attempt_outcome`); attribute **Verified-Done Cost** to the completing session/model, **Rework Cost** to prior reclaimed/failed/rewound attempts on that card, and **QA Audit Cost** separately (`role: auditor`), with multi-writer splits labeled `"shared"` if unresolvable. |
| **Accidental `.eos-local/` Telemetry Leaks** | Developer commits `.eos-local/finops_rollup.json` or pastes `--share-card` with private repo/card names or `/Users/<name>/`. | `eos doctor` `DOC-13` + `eos_privacy.check_privacy()` verify `.eos-local/` is gitignored; `--share-card` defaults to `--anonymize` (strips paths, hashes/anonymizes repo & card titles, excludes private-policy streams). |
| **Terminal Restore on Crash/Ctrl-C** | Uncaught exception leaves terminal in `cbreak`/`noecho` raw state. | Wrap `curses` setup in `curses.wrapper()` (or explicit `try/finally` restoring `termios` attributes + `\x1b[?25h\x1b[?1049l` alt-screen exit). |

---

## Pillar 3 — How We'd Make It Work (End-to-End Architecture)

### 3.1 `framework/eos_finops.py` — Empirical FinOps Data Model

1. **Additive Ledger Schema (`.eos-local/usage_ledger.json` v1 -> v2):**
   Preserve 100% backward compatibility with `framework/eos_device.py:953-961`:
   ```json
   {
     "kind": "usage",
     "card_uid": "EPIC_023_TOP/S1-01",
     "tokens": 42500,
     "input_tokens": 35000,
     "output_tokens": 6000,
     "cache_read_tokens": 1500,
     "cost_usd": 0.195,
     "cost_source": "explicit",
     "actor": "claude-s1",
     "tool": "claude",
     "model": "claude-sonnet-4-5",
     "model_family": "anthropic",
     "stage": "S1",
     "session_id": "sess-abc123",
     "claim_epoch": 1,
     "attempt_outcome": "active",
     "source_fingerprint": "sha256:...",
     "ts": "2026-12-08T23:10:00Z",
     "ts_epoch": 1796771400.0
   }
   ```
   - `cost_source` enum: `"explicit"` | `"user_pricing_table"` | `"estimated_fallback"` | `"unattributed"`.
   - `attempt_outcome` enum: `"active"` | `"verified_done"` | `"rework_reclaim"` | `"rework_verify_fail"` | `"rework_rewind"` | `"abandoned"`.
   - `source_fingerprint` prevents double-counting when `eos usage ingest` re-scans a transcript file.

2. **Durable Rollup Archive (`.eos-local/finops_rollup.json`):**
   - Because `eos_device.record_usage_event()` prunes events > 7 days old (`eos_device.py:54,965`), `eos_device.py` calls `eos_finops.archive_pruned_events(repo_root, pruned_events)` under `_usage_ledger_lock` before dropping old events.
   - `finops_rollup.json` (`0o600`) stores per-card (`EPIC_ID/CARD_ID`) and per-`(tool, model, model_family)` lifetime counters:
     - `verified_done_cost_usd` & `verified_done_tokens` (cards that reached `done` with valid `eos verify` receipt),
     - `rework_cost_usd` & `rework_tokens` (events from reclaimed, verify-failed, reopened, or rewound attempts),
     - `unattributed_or_estimated_cost_usd` (events where `cost_source != "explicit"` or `card_uid == ""`),
     - `first_pass_verify_hits` / `first_pass_verify_total` (did the first `verify` on the card pass without prior `reclaim`, `verify` failure, or `rewind`?),
     - `retry_loop_stalls` / `total_claims`,
     - `cycle_times_by_stage` (list/summary of `claimed_at -> done` durations in seconds, computing deterministic median cycle time).

3. **User-Configurable Pricing Table (`.eos-local/pricing.json` / `~/.eos/pricing.json`):**
   - Precedence: `<repo>/.eos-local/pricing.json` -> `~/.eos/pricing.json` -> `DEFAULT_PRICING_FALLBACK` (explicitly dated, minimal starter rates, `stale_after_days: 90`).
   - Supports per-model `{input_per_1m, output_per_1m, cache_read_per_1m, billing_mode: "api" | "subscription" | "local"}` and per-tool flat-unit mapping (e.g., `devin_acu_usd`).
   - When `billing_mode` is `"subscription"` or `"local"`, USD cost stays `$0.00` while token & cycle-time efficiency remain accurately tracked!

4. **Pure Formalizable Policy Gate (`evaluate_finops_attribution_gate`):**
   Deterministically maps `(has_card_uid, card_verified_done, is_rework_attempt, cost_source_known, is_private_card, is_public_share)` -> `("attribute_verified_explicit" | "attribute_verified_estimated" | "attribute_rework" | "bucket_unattributed" | "redact_private_from_share")`, exported to Lean 4 (`FinopsAttributionGateMatrix.lean`) with zero-`sorry` `decide` proofs.

### 3.2 `framework/eos_finops_parsers.py` — Opt-In Best-Effort Session Parsers

- **Explicit opt-in (`eos usage ingest [--tool claude|codex|opencode|antigravity|devin|all] [--since 24h]`):**
  - Resolves candidate files via bounded globs inside validated home tool directories (`~/.claude/projects`, `~/.codex/sessions`, `~/.gemini/antigravity/brain`, `~/.local/share/opencode`), rejecting symlinks pointing outside allowed roots.
  - Maintains `.eos-local/ingest_state.json` (`{file_path: {inode, offset, mtime_ns, cursor_hashes}}`) so re-runs are O(new bytes) and idempotent.
  - Parses JSONL lines resiliently (`json.loads` per line with bounded line cap, ignoring partial trailing lines on active writes), matches `session_id` against `.eos-board/presence.json` and card frontmatter (`session_id` / `claimed_session_id` / `History`) to map sessions -> `card_uid`. Unmatched sessions go into `card_uid: ""` (`bucket_unattributed`) rather than guessing!
  - Emits structured `warnings` (e.g., `"codex rollout format lacked token_usage on 3 events; skipped without fabrication"`) — zero silent masking.

### 3.3 `framework/eos_top.py` — `stat()`-Gated Live Terminal Control Room

1. **Modes & CLI Contract:**
   - `epic.py top [--repo PATH] [--epic EPIC] [--interval 1.0] [--once] [--json] [--plain] [--no-color] [--agent HANDLE]`
   - `--once --json` emits the exact structured snapshot used by the TUI (enabling deterministic automated tests, CI checks, and `tmux` status-bar scripts).
   - Interactive mode uses `curses` on POSIX TTYs, VT100 ANSI loop when `curses` is unavailable (e.g. Windows), and falls back to `--once` plain text if stdout is not a TTY.

2. **`stat()`-Gated Refresh Loop (Zero LLM Tokens, Low CPU):**
   - Polls every `--interval` (clamped `>= 0.25s`, default `1.0s`; wakes immediately on keypress via `curses.halfdelay` / `select.select`).
   - Checks `os.stat()` `(st_mtime_ns, st_size, st_ino)` on:
     - `.eos-board/control.json`, `.eos-board/presence.json`, `.eos-board/messages.jsonl` (tail stat)
     - `.eos-local/usage_ledger.json`, `.eos-local/finops_rollup.json`
     - Active epic `_eos/STATE.md` / `_eos/work/` directory mtimes
   - Rebuilds snapshot sections ONLY whose underlying file signatures changed (plus a periodic liveness refresh every `max(5.0, interval * 5)` seconds for `pid_alive` and `age_seconds` wall-clock counters, zero subprocesses unless a card worktree dirty-state re-check is requested or a card's git index mtime changed).

3. **Screen Layout (Responsive `htop`/`k9s` Control Room):**
   - **Header Strip:** Repo name, active EOS version, `METASWARM PAUSED` banner (red/amber reverse-video if `control.paused`) or `RUNNING`, rolling 24h tokens/cost + quota bar, active pricing mode badge (`explicit` / `override` / `fallback!`).
   - **Queue & Subway Progress Strip:** `todo` / `ready` / `in_progress` / `blocked` / `done` counts + stage progress bar (`S1 [████░░] 4/6`).
   - **Active Fleet Roster (Selectable Cursor Row):** Columns (`wide`): `AGENT | TOOL/MODEL | EPIC/CARD | BRANCH/WKT | OWNS | ELAPSED | COST | HEALTH`. Health badges: `OK`, `WARN 80%`, `RETRY-LOOP (5x)`, `PID-DEAD`, `DIRTY-STALL`, `PAUSED`. When idle (`0` active), displays recently completed sessions + top ready queue cards.
   - **Live Board & Escalation Feed:** Latest unread directives, check-ins, and `OWNER_INBOX` pending items (sanitized via `sanitize_terminal_text()`).
   - **Footer Keystroke Bar:** `[p] Pause/Resume  [r] Reclaim  [d] Dirty Diff  [m] Message  [l] Leaderboard  [q] Quit` (plus `↑/↓` or `j/k` selection).

4. **1-Keystroke Safe Controls & `evaluate_top_action_gate()`:**
   Every keystroke runs through pure `evaluate_top_action_gate(action, is_readonly, is_multi_user, actor_role, board_paused, has_selected_card, selected_card_stalled, confirmed)` (exported to Lean 4 `TopControlGateMatrix.lean`):
   - `p` (**Emergency Pause / Resume**): Opens inline confirmation (`Pause all swarms? Reason: [...]`) -> `eos_board.pause_board()`. If already paused, calls `eos_board.resume_board()` (multi-user enforces Leader-only).
   - `r` (**Inspect / Reclaim Stalled Card**): Shows 4-signal `assess_card_liveness()` summary for selected card; requires confirmation (`--force` disallowed for non-Leader in `multi_user` mode) -> `epic.reclaim_card()`.
   - `d` (**Secret-Redacted Dirty Diff**): Calls `eos_diff.collect_card_dirty_diff()` -> renders scrollable, sanitized, `<untrusted_diff>`-fenced diff overlay inside the TUI (zero writes to Git-tracked cards!).
   - `m` (**Direct-to-Epic Directive**): Opens inline prompt -> `eos_board.post_message(..., to=f"@{epic}" or "@all", kind="directive")`.
   - `l` (**FinOps Leaderboard Overlay**): Toggles full-pane Cost-per-Verified-Card, Rework Cost, 1st-Pass Verify %, Retry-Loop %, and Median Cycle Time table by model/tool.
   - `q` (**Quit**): Restores terminal cleanly and exits `0`.

### 3.4 Dashboard FinOps Leaderboard Tab (`S2-01`)

- Extends `framework/eos_site.py` (local live API `GET /api/finops/leaderboard` gated by `is_local_live`, strictly omitted from static/public HTML exports via `PublicExportFilterMatrix`), `framework/site_assets/index.html` + `app.js` + `styles.css`, and **all 14 locales** in `framework/site_assets/i18n/*.json` (including RTL `ar` and `he`).
- Columns: `Model / Tool`, `Verified Cards`, `Cost / Verified Card`, `Rework Cost`, `1st-Pass Verify %`, `Retry-Loop %`, `Median Cycle Time`, `Source Badge` (`Explicit` / `Estimated` / `Fallback`).
- Local `$0` Chat Assistant (`framework/eos_control.py`) recognizes queries like `"finops leaderboard"`, `"which model is cheapest"`, `"cost per card"`, and `"eos top"` using live snapshot data.

---

## Pillar 4 — How We'd Release It

### 4.1 Release Track & Bundling Options (Post-`EPIC_020_GRD`)
Per Project Owner direction (`board #4`):
- **`EPIC_020_GRD` ships separately on its own release (as `v1.3.1`).**
- **`EPIC_021_PRF` through `EPIC_026_AUT` (including `EPIC_023_TOP`) target a future release AFTER `EPIC_020_GRD`** — target version and bundling are **TBD** pending Project Owner decision, NEVER bundled into `EPIC_020_GRD`.
- **Candidate release-bundling options for `EPIC_023_TOP`:**
  1. **Option A — Bundled "Developer Virality & Autonomy" Milestone (`v1.4.0` or `v1.5.0`):** Bundle `EPIC_023_TOP` (`eos top` + FinOps) with `EPIC_021_PRF` (Proof Packets) and `EPIC_022_ONB` (`eos init` + `eos replay`) into one flagship release — maximizing launch narrative ("10s Onboarding -> Live `eos top` Control Room -> `Verified by EOS` PR Proof Packet").
  2. **Option B — Phased Minor Releases (`v1.4.0` -> `v1.5.0`):** Ship `EPIC_021_PRF` + `EPIC_022_ONB` first (`v1.4.0`), then follow immediately with `EPIC_023_TOP` + `EPIC_024_WKT` (`v1.5.0`) so `eos top` launches natively with first-class worktree columns and `eos rewind` rework attribution already wired.
  3. **Option C — Standalone Release:** Ship `EPIC_023_TOP` alone as a fast minor release right after `EPIC_020_GRD` if terminal monitoring & FinOps demand leads.

### 4.2 Packaging & Upgrade Path
- **PyPI (`epic-operating-system`):** `eos_pkg/__init__.py` already resolves `framework/` cleanly (`pyproject.toml:51-53`). `eos top` and `eos usage leaderboard` work immediately via `uvx epic-operating-system top` or `pip install -U epic-operating-system`.
- **Repo & Global Installers (`scripts/install.py --upgrade`, `scripts/install_global.py --upgrade`):** Package `eos_top.py`, `eos_finops.py`, `eos_finops_parsers.py`, and updated `site_assets/` inside `EOS_MANIFEST.json` and `OFFICIAL_MANIFEST.json`.
- **Doctor Migration (`DOC-13`):** `eos doctor` verifies `.eos-local/` gitignore rules cover `finops_rollup.json`, `pricing.json`, and `ingest_state.json`, and checks file mode `0o600`.

### 4.3 Open-Source (AGPL-3.0) vs. Commercial Edition (`IDE-08`) Boundary — **UNDECIDED**

> **Important:** No commercial vs. open-source boundary has been decided yet (`specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-08.md:25-65`). Below are the candidate options for Project Owner decision:

| Option | AGPL-3.0 Open-Source Scope | Commercial Edition (`IDE-08`) Scope | Pros & Cons |
| :--- | :--- | :--- | :--- |
| **Option 1 (Candidate Baseline in `IDE-08:30,40-41`)** | Single-repo `eos top` TUI + local `.eos-local/` FinOps Leaderboard + `--share-card` | Cross-Org Multi-Repo AI FinOps & ROI Warehouse, team/dept chargebacks, central SSO/policy ceilings, org budget circuit breakers | **Pro:** Maximum bottom-up developer virality (`uvx eos top` & viral cost benchmarks) while preserving clean enterprise SaaS/OEM monetization. **Con:** Single-team startups get full local FinOps free. |
| **Option 2 (Gated Advanced FinOps)** | `eos top` TUI + basic 24h token/cost display (`usage show`) | Empirical model-vs-model FinOps Leaderboard, session parsers, and rework analytics | **Pro:** Stronger individual-pro upgrade trigger. **Con:** Weakens viral "which model ships verified code per dollar" grassroots sharing — risks lower top-of-funnel adoption. |
| **Option 3 (100% AGPL-3.0 Single-Org, Hosted Cloud Only)** | All single-repo & local multi-agent features incl. FinOps Leaderboard | Hosted EOS Cloud Control Plane, managed remote MCP, compliance packs (SOC 2 / HIPAA / EU AI Act), OEM rights | **Pro:** Simplest community messaging ("zero paywalled CLI flags"). **Con:** Relies purely on hosted infra, compliance, and OEM for revenue. |

*Engineering implication:* Regardless of which boundary Project Owner picks later, `EPIC_023_TOP` keeps all FinOps outputs in clean, versioned JSON schemas so future `IDE-08` aggregation requires zero core rewrite.

---

## Pillar 5 — How We Get People to Use It & Integrate It

Priority order: **broad terminal-native developer virality first** (Claude Code, Codex CLI, OpenCode, Cursor, Antigravity users), **Devin second**.

### 5.1 The Two Killer Viral Hooks
1. **The Side-Pane Control Room Screenshot / GIF (`tmux` / `Ghostty` / `iTerm2`):**
   - 1-command experience: `eos top` in a 50-column right pane while 2–4 agents edit code in adjacent panes.
   - Visually unmistakable value in 2 seconds: live agents, branch/worktree, `RETRY-LOOP (5x)` alert catching a burning agent in real time, and 1-keystroke `p` pause or `d` secret-redacted diff review without leaving the terminal.
2. **The Empirical Model-ROI Benchmark Hook (`eos usage leaderboard --share-card`):**
   - Developers constantly argue on X, Hacker News, and Reddit (`r/LocalLLaMA`, `r/ClaudeAI`, `r/ExperiencedDevs`) about whether Opus/Sonnet/GPT/Gemini/open-weights actually saves money once you count **failed tests and rework**.
   - `eos usage leaderboard --share-card` produces a copy-pasteable, privacy-scrubbed Markdown/ASCII table: *"Cost per VERIFIED done card on my repo (not toy benchmarks)"* — complete with sample size `n`, first-pass verify %, rework %, and cycle time.

### 5.2 Distribution & Integration Playbook
1. **Zero-Friction Integration Inside Existing Workflows:**
   - **With `EPIC_022_ONB` (`eos init`):** Print a 2-line tip after onboarding: `"Split a pane and run: eos top"`.
   - **With `tmux` / `Ghostty` / `iTerm2`:** Ship copy-pasteable keybindings and a 1-line `tmux` status-bar hook (`eos top --once --json | jq ...` or built-in `--status-line` compact formatter) in `docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md`.
   - **With Claude Code / Codex / OpenCode / Antigravity Hooks:** Document optional post-turn hook one-liners calling `eos usage record` (or `eos usage ingest`) automatically without requiring manual entry.
   - **With Devin (`EPIC_020_GRD` `S1-03`, secondary):** Document how external Devin Playbook completion webhooks map ACU spend into `eos usage record --tool devin --model devin-acu --cost-usd ...` so teams can compare Devin ACUs head-to-head against local CLI agents on the same leaderboard.
2. **Community Launch Channels:**
   - **Show HN:** *"Show HN: `eos top` — `htop` for multi-agent coding fleets + cost-per-verified-card FinOps (pure Python stdlib)"* with a 20-second terminal recording showing retry-loop stall detection + pause + dirty diff + leaderboard.
   - **Reddit (`r/LocalLLaMA`, `r/ClaudeAI`, `r/codex`, `r/commandline`, `r/ExperiencedDevs`):** Empirical comparisons of local open-weights models vs frontier API models measured by **Verified-Done Cost** and **First-Pass QA Rate** (highlighting zero-cost local `billing_mode: "local"` efficiency).
   - **X / DevTools Video Clips:** Side-by-side `Ghostty` split: agents working on left, `eos top` catching a stuck retry loop and reclaiming safely on right.
