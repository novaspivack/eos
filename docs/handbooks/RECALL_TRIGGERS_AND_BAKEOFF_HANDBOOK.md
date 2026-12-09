# Hybrid Recall, `wake_on:` Triggers, Role-Stack Bake-Offs & Sim-Lab Handbook

Find past shipped work, standing decisions, and negative memory across your repository in milliseconds (`eos recall`), defer cards cleanly with read-only conditional triggers (`wake_on:`), compare two role-stacks from the same base commit (`eos bakeoff`), isolate holdout test suites and read-only agent personas, collaborate inside live `#epic` Factory Rooms, monitor multi-repo portfolios (`eos top --portfolio`), ingest OTLP/OpenCode/Devin FinOps telemetry, and run EOS's built-in `$0` Digital-Twin Simulation Lab (`eos sim-lab`). This handbook covers the core engines shipped in EOS `v1.6.0` (`framework/eos_recall.py`, `framework/eos_triggers.py`, `framework/eos_bakeoff.py`, `framework/eos_sim.py`, `framework/eos_top.py`, `framework/eos_finops_parsers.py`, `framework/eos_security.py`, and `framework/eos_proof.py`).

## Table of Contents

1. [Hybrid Anchor-and-Bridge Local Recall (`eos recall`)](#1-hybrid-anchor-and-bridge-local-recall-eos-recall)
2. [Mechanical `wake_on:` Conditional Triggers (`DOC-16`)](#2-mechanical-wake_on-conditional-triggers-doc-16)
3. [Role-Stack Bake-Off Engine & 1200×630 Scorecards (`eos bakeoff`)](#3-role-stack-bake-off-engine--1200x630-scorecards-eos-bakeoff)
4. [Holdout Scenarios, Typed Personas & Live `#epic` Factory Rooms](#4-holdout-scenarios-typed-personas--live-epic-factory-rooms)
5. [Multi-Repo `eos top --portfolio` & FinOps v2 (OTLP, OpenCode & Devin)](#5-multi-repo-eos-top---portfolio--finops-v2-otlp-opencode--devin)
6. [Wheel-Packaged `$0` Digital-Twin Sim-Lab (`eos sim-lab`)](#6-wheel-packaged-0-digital-twin-sim-lab-eos-sim-lab)
7. [Related Documentation](#7-related-documentation)

---

## 1. Hybrid Anchor-and-Bridge Local Recall (`eos recall`)

As repositories grow across dozens of epics, decisions, and card attempts, grep alone misses why a choice was made or which rejected path already failed. **`eos recall`** (`framework/eos_recall.py`) combines SQLite FTS5 full-text search, exponential recency decay, and bounded 2-hop graph traversal across cards, decisions, and negative memory — with zero third-party vector databases and zero network calls by default.

### How Recall Works

- **5 grouped output sections:** Hits are organized into **Shipped**, **Active**, **Waiting**, **Standing Decisions**, and **Rejected / Negative Memory**, plus 1-line **2-hop bridge paths** connecting related cards and `DECISIONS.md` entries.
- **45-day recency decay (`--no-decay` to disable):** Recent shipped work and active decisions rank higher by default unless you pass `--no-decay` for historical forensics.
- **Dual-table FTS5 privacy isolation:** Public and private records are indexed in separate FTS5 tables (`fts_public` vs. `fts_private`) inside gitignored `.eos-local/recall_index.sqlite` (`0o600`, symlink-guarded, `O_NOFOLLOW`), with pre-BFS private vertex stripping so `A(pub) -> B(priv) -> C(pub)` never leaks private BM25 IDF weights or snippets when `exclude_private=True`.
- **Opt-in loopback-only Tier-2 embeddings (`--semantic`):** Disabled by default; when configured in `.eos-local/recall.yaml` against a loopback endpoint (`127.0.0.1` / `::1`), `evaluate_recall_embedding_endpoint_gate()` enforces zero HTTP redirects, `<= 5.0s` timeout, `<= 2 MiB` body cap, and skips private documents on non-loopback targets.
- **CLI, MCP, Dashboard & Card Briefs:** Available from CLI (`epic.py recall`), read-tier MCP (`eos_recall_related`), Dashboard **Recall** drawer (`GET /api/recall`), and bounded `<untrusted_recall_hit>` context footers inside `epic.py brief` (`<= 600` chars / `<= 8` lines). Static exports (`site build`, `site export-public`, `eos replay`) never read or embed `recall_index.sqlite`.

```sh
# 1. Search past shipped work, standing decisions, and negative memory
python3 eos/epic.py recall "auth token" --limit 12

# 2. Disable 45-day decay and exclude private streams
python3 eos/epic.py recall "auth token" --no-decay --exclude-private --json

# 3. Enable opt-in Tier-2 local loopback embeddings (from .eos-local/recall.yaml)
python3 eos/epic.py recall "auth token" --semantic
```

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `--epic <ID\|PATH>` | All epics | Filter recall hits to a single epic |
| `--no-decay` | `false` | Disable 45-day exponential recency decay |
| `--semantic` | `false` | Enable opt-in loopback embeddings from `.eos-local/recall.yaml` |
| `--limit <N>` | `12` | Maximum anchor hits returned |
| `--exclude-private` | `false` | Restrict queries strictly to `fts_public` |
| `--json` | `false` | Emit structured JSON groups and bridge paths |

[↑ Back to Top](#table-of-contents)

---

## 2. Mechanical `wake_on:` Conditional Triggers (`DOC-16`)

Deferred or held cards often wait on concrete events — a calendar date, another epic completing, a Git release tag, or a Swarm Chaining Sentinel turning `READY`. **`wake_on:`** (`framework/eos_triggers.py`) evaluates those conditions mechanically and **strictly read-only**: fired triggers surface as `⚡` wake candidates for human confirmation and **never** auto-transition or auto-claim cards behind your back.

### Supported Trigger Keys

Add an optional `wake_on:` mapping to any `status: deferred` or `hold: true` card front matter:

```yaml
wake_on:
  mode: any           # "any" (OR) or "all" (AND)
  date: "2026-12-15"  # YYYY-MM-DD (America/New_York)
  epic_complete: EPIC_001_APP
  card_done: EPIC_001_APP/S1-02
  git_tag: v1.6.0
  sentinel_ready: wave-1
  snoozed_until: "2026-12-20"
```

| Key | Valid Values | Behavior |
| :--- | :--- | :--- |
| `mode` | `any` \| `all` | Combine multiple conditions with OR (`any`) or AND (`all`) |
| `date` | `YYYY-MM-DD` | Fires when local Eastern Time date `>=` target date |
| `epic_complete` | `EPIC_...` | Fires when all cards in the target epic reach closed status |
| `card_done` | `<CARD>` or `<EPIC>/<CARD>` | Fires when the referenced card reaches `done` |
| `git_tag` | Tag name | Fires when the local Git repository resolves the tag (`refs/tags/<tag>`) |
| `sentinel_ready` | Sentinel slug | Fires when `.eos-board/sentinels/<slug>.json` is `READY` |
| `snoozed_until` | `YYYY-MM-DD` | Suppresses wake surfacing until after the snooze date |

### Safety & Dashboard Triage (`DOC-16`)

- **Non-execution sovereignty:** `evaluate_wake_on_gate()` (verified across `32` states in `WakeOnTriggerGateMatrix.lean`) ensures invalid schemas fail closed, active non-waiting cards noop, snoozed triggers defer, and `allow_human_wake` requires explicit human action.
- **Doctor `DOC-16` & Dashboard chips:** `epic.py doctor` runs `DOC-16` to catch malformed `wake_on:` blocks or stale triggers on active cards, while the Dashboard renders `⏳` (waiting) / `⚡` (ready to wake) chips and 1-click **Wake to Todo** (`POST /api/card/wake`), **Snooze 7d** (`POST /api/card/snooze`), and **Clear Trigger** actions.

```sh
# Audit wake_on: schema health and list ready-to-wake candidates (read-only)
python3 eos/epic.py doctor --no-global
```

[↑ Back to Top](#table-of-contents)

---

## 3. Role-Stack Bake-Off Engine & 1200×630 Scorecards (`eos bakeoff`)

When choosing between two models, prompts, or tool stacks on the same real task, gut feelings are unreliable. **`eos bakeoff`** (`framework/eos_bakeoff.py`) grades two isolated worktrees launched from the exact same base commit on correctness, blast radius, retry/rewind waste, wall-clock duration, and empirical FinOps cost — and exports a privacy-scrubbed `1200x630` dark-mode SVG + Markdown Scorecard.

### Two Modes: `compare` and `run`

1. **`eos bakeoff compare` (zero-runner grading):** Grades two existing worktrees or Git branches that share the same `card_uid` and base `forked_from_commit`.
2. **`eos bakeoff run` (lean sequential execution):** Spawns two isolated worktrees at identical `--base-ref`, enforces `evaluate_bakeoff_dispatch_gate()` (`BakeoffDispatchGateMatrix.lean`) and zero-trust card consent, scrubs host credentials (`GH_TOKEN`, `GITHUB_TOKEN`, `SSH_AUTH_SOCK`, `SSH_AGENT_PID`, cross-stack keys) via `build_bakeoff_runner_env()`, runs each stack sequentially, and blocks private cards from external runners (`PrivacyPolicyError`).

```sh
# 1. Compare two existing candidate worktrees from the same base commit
python3 eos/epic.py bakeoff compare ../wt-stack-a ../wt-stack-b --card S1-01 --epic specs/EPIC_001_APP --svg-out .eos-local/bakeoffs/s1-01.svg

# 2. Run a controlled sequential 2-stack bake-off on one card
python3 eos/epic.py bakeoff run --card S1-01 --epic specs/EPIC_001_APP --stack-a "model=sonnet,cmd=pytest -q" --stack-b "model=gemini,cmd=pytest -q" --json
```

All bake-off artifacts and scorecards are stored under gitignored `.eos-local/bakeoffs/` (`0o600`), scrubbed against secret leakage and XSS, previewable in the Dashboard **FinOps** tab (`GET /api/bakeoffs`), and excluded from static public exports.

[↑ Back to Top](#table-of-contents)

---

## 4. Holdout Scenarios, Typed Personas & Live `#epic` Factory Rooms

EOS `v1.6.0` hardens factory verification and live cross-session collaboration with three coordinated primitives:

### 1. Read-Only Holdout Scenarios (`holdout:` + `verify --holdout`)

Protect hidden acceptance tests or golden evaluation suites so implementation agents cannot edit the grading rubric while fixing bugs:

- Configure `holdout:` (`paths:` and `require_on_milestone: true|false`) in `eos/eos_repo_config.yaml`.
- Run `epic.py verify <ID> --holdout -- <command>` to verify holdout integrity (`Holdout Gate: PASS` in `Receipt Schema: v2`) and catch any working-tree or branch edits to `holdout.paths` during Skeptic QA and `epic.py check-pr --strict`.

```sh
# Verify a card while enforcing read-only Holdout Scenario path integrity
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
```

### 2. Typed Agent Personas (`personas:` + `can_edit_code: false`)

Prevent review-only, planning, or research personas from silently claiming or editing production code paths:

- Declare `personas:` in `eos/eos_repo_config.yaml` (e.g., `verifier: { role: reviewer, can_edit_code: false }`).
- Both `epic.py claim` and `eos_proof.run_pr_proof_check()` enforce `check_persona_claim_permission()` — allowing documentation/spec paths (`docs/`, `specs/`, `*.md`, `*.txt`) while blocking code edits with `PersonaPermissionError` / `fail_persona_violation`.

### 3. Live `#epic` Factory Rooms (`.eos-board/`)

Coordinate multi-swarm teams from the Dashboard **Board & Swarms** tab without switching tools:

- Switch between `#all` and per-epic `#EPIC_...` channels backed by `.eos-board/messages.jsonl` (`exclude_private` enforced).
- Click `@agent` quick-reply chips to prefill mentions, click inline card-ID badges to inspect cards directly, and dispatch targeted directives via `to_epic` routing (`epic.py board post --to-epic <EPIC_ID>`).

```sh
# Post a directive straight to the active swarm room for an epic
python3 eos/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --message "Freeze schema before Wave 2"
```

[↑ Back to Top](#table-of-contents)

---

## 5. Multi-Repo `eos top --portfolio` & FinOps v2 (OTLP, OpenCode & Devin)

### Multi-Repo `eos top --portfolio`

Monitor all active local repositories from a single terminal cockpit (`framework/eos_top.py`):

- Run `epic.py top --portfolio` (or pass `--repos /path/a /path/b`) to inspect combined epic status, active claims, stalled locks, and FinOps totals across repositories — respecting `exclude_private` filters and mandatory `sanitize_terminal_text()` ANSI/BiDi sanitization.

```sh
# Launch live multi-repo terminal cockpit across explicit repositories
python3 eos/epic.py top --portfolio --repos /path/to/repo-a /path/to/repo-b --once --plain
```

### FinOps v2: Antigravity OTLP, OpenCode RO-SQLite & Devin `--acus`

EOS `v1.6.0` expands empirical FinOps (`framework/eos_finops_parsers.py`) beyond Claude Code and Codex JSONL while keeping zero third-party SDK dependencies:

| Telemetry Source | Ingestion Path | Security & Privacy Boundary |
| :--- | :--- | :--- |
| **Antigravity Dual Opt-In OTLP** | `epic.py usage otlp-listen` (`127.0.0.1`/`::1` loopback HTTP `/v1/traces`, `/v1/metrics`) + JSONL tail | Bearer token (`compare_digest`), `application/json` only, `512 KiB` / `500`-span / `60 rps` limits, and in-memory PII stripping (`gen_ai.prompt`, `tool.arguments`, `user.email`) via `OtlpReceiverGateMatrix.lean`. |
| **OpenCode RO-SQLite** | `epic.py usage ingest --tool all` | Dedicated read-only URI connection (`?mode=ro`, `PRAGMA query_only=ON`, `enable_load_extension(False)`) while keeping `.sqlite`/`.db` blocked in general `BINARY_LOG_SUFFIXES`. |
| **Cognition Devin ACUs** | `epic.py usage record --acus <N>` | Records finite non-negative Agent Compute Units (`acus >= 0`) explicitly alongside token and USD cost attribution. |

```sh
# 1. Start the opt-in loopback OTLP receiver (127.0.0.1 only)
python3 eos/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status

# 2. Preview bounded local session log ingestion across supported tools
python3 eos/epic.py usage ingest --tool all --since 48 --dry-run

# 3. Record explicit Devin ACUs against a card
python3 eos/epic.py usage record --tool devin --acus 2.5 --card S1-01
```

[↑ Back to Top](#table-of-contents)

---

## 6. Wheel-Packaged `$0` Digital-Twin Sim-Lab (`eos sim-lab`)

Validate that your installed EOS runtime (both source checkouts and `pip`/`uvx` wheels) enforces core concurrency, privacy, rollback, and verification invariants end-to-end in `< 15 seconds` with **$0.00 AI token spend**:

```sh
# 1. Run all 5 real-process digital-twin scenarios inside an isolated temporary Git repo
python3 eos/epic.py sim-lab --json

# 2. Emit a portable CI Sim-Lab runner template into a directory
python3 eos/epic.py sim-lab --emit-template .eos-local/sim-lab-ci
```

### The 5 Built-In Scenarios

1. **`claim_contention`:** Two real OS subprocesses race to claim the same card under POSIX `flock` + `claim_epoch` enforcement.
2. **`rewind_negative_memory`:** Simulates a retry-loop stall in a real worktree, runs `eos rewind` (`0o600` archive-before-reset), and verifies Negative Memory injection.
3. **`board_pause_and_budget`:** Verifies `.eos-board/` Pause claim blocking and per-card budget threshold enforcement.
4. **`pr_proof_scope_creep`:** Verifies `eos_proof.run_pr_proof_check()` catches out-of-scope `owns_paths` / `protected_paths` drift on a real Git diff and passes once scoped.
5. **`recall_triggers_and_bakeoff`:** Exercises dual-table FTS5 `eos recall` (zero private leak), read-only `wake_on:` trigger firing (`date` + `sentinel_ready`), and 2-stack `eos bakeoff` SVG scorecard generation.

[↑ Back to Top](#table-of-contents)

---

## 7. Related Documentation

- **[Terminal Control Room & FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)** — Full `eos top` keybindings, pricing overrides, and FinOps Leaderboard guide.
- **[Native Git Worktrees, IDE Interop & `eos rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Linked worktree lifecycle, squash-merge gating, and Negative Memory rollbacks.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — `42` MCP tools (`23`/`40`/`42`, including `eos_recall_related`, `eos_autopilot_status`, `eos_reflex_status`, `eos_skills_status`, and `eos_kill_switch_trigger` + typed `effect_class` / `outcome_state`) and `14` `--client` presets (`zed`, `goose`, `amp`).
- **[PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)** — Holdout verification receipts, `Owned Files SHA-256`, and `Verified by EOS` CI checks.
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Native plugin installer targets (`zed`, `goose`, `amp`) and Factory/Jules/Repomix/DeepWiki/ACP recipes.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — All `36` Lean 4 `decide` modules (`285` public theorems) and `6` TLA+ models (`12` configs).

[↑ Back to Top](#table-of-contents)
