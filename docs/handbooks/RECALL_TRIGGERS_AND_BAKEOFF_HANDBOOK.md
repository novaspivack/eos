# Hybrid Recall, `wake_on:` Triggers, Role-Stack Bake-Offs & Sim-Lab Handbook

Find past shipped work, standing decisions, and Negative Memory across your repository in milliseconds (`cns recall`), defer work cleanly with read-only conditional triggers (`wake_on:`), benchmark two AI role-stacks from the exact same base commit (`cns bakeoff`), enforce Holdout Scenarios and Typed Personas, collaborate in live `#epic` Factory Rooms, monitor multi-repo portfolios with FinOps v2 telemetry, and validate runtime invariants using SwarmCNS™'s `$0` Digital-Twin Simulation Lab (`cns sim-lab`).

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

This handbook brings together SwarmCNS's local memory, deferred scheduling, empirical benchmarking, and runtime isolation primitives (`framework/cns_recall.py`, `framework/cns_triggers.py`, `framework/cns_bakeoff.py`, `framework/cns_sim.py`, `framework/cns_top.py`, `framework/cns_finops_parsers.py`, `framework/cns_security.py`, and `framework/cns_proof.py`):

- **Hybrid Local Recall (`cns recall`):** Combines SQLite FTS5 full-text search, exponential recency decay, and bounded 2-hop graph bridges across shipped cards, standing decisions, and Negative Memory—with zero external vector databases and zero network calls by default.
- **Mechanical Conditional Triggers (`wake_on:`):** Evaluates calendar dates, epic completions, card completions, Git tags, and Swarm Chaining Sentinels strictly read-only so deferred cards surface for human confirmation instead of waking autonomously.
- **Role-Stack Bake-Off Engine (`cns bakeoff`):** Grades or runs two candidate model, prompt, or tool stacks from the identical base commit and generates a privacy-scrubbed `1200×630` dark-mode SVG and Markdown scorecard.
- **Factory Isolation, Portfolio FinOps & `$0` Sim-Lab:** Protects golden evaluation suites (**Holdout Scenarios**), restricts review-only agents (**Typed Personas**), routes `#epic` Factory Room directives, monitors multi-repo portfolios with `cns top --portfolio`, ingests OTLP/OpenCode/Devin FinOps telemetry, and exercises core SwarmCNS invariants in `< 15 seconds` with `$0.00` LLM spend (`cns sim-lab`).

### What Problem It Solves

As repositories grow across dozens of epics, standard text search misses *why* an architectural decision was locked or *which* rejected approach already failed in a previous attempt. At the same time, deferred cards are easily forgotten without explicit wake conditions, choosing between AI coding stacks relies on guesswork, and unguarded agents can accidentally edit acceptance tests or code paths outside their role.

### Who It Is For

- **Metaswarm coordinators and tech leads** who want agents to inherit institutional memory, respect role boundaries, and coordinate cleanly across `#epic` rooms.
- **Platform and FinOps engineers** tracking multi-repo agent velocity, OTLP/OpenCode/Devin compute spend, and empirical model bake-offs.
- **Solo builders and CI maintainers** who want zero-cost Digital-Twin validation (`cns sim-lab`) and non-destructive `wake_on:` reminders.

### Key Mental Model & Core Terms

- **Anchor-and-Bridge Recall:** Searches a local gitignored SQLite index (split into separate public and private FTS5 tables) and follows up to 2 graph hops so related cards and decisions appear together without leaking private data.
- **Read-Only Trigger Sovereignty (`wake_on:`):** Fired triggers only surface `⚡` wake candidates for human confirmation—they never auto-claim or auto-transition cards behind your back.
- **Holdout Scenarios & Typed Personas:** Golden acceptance tests stay read-only to coding workers (`holdout:`), while non-coding roles such as reviewers (`can_edit_code: false`) are blocked from editing production source files.
- **Digital-Twin Sim-Lab (`cns sim-lab`):** Runs five real-process end-to-end tests inside a temporary Git repository so both source checkouts and installed wheels prove their safety boundaries offline.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Agent Avoiding Repeat Mistakes** | Starting work on a subsystem with past rollbacks or locked rulings | `cns recall` surfaces **Standing Decisions**, **Rejected / Negative Memory**, and 2-hop bridges in `epic.py brief` (`<untrusted_recall_hit>`) |
| **Deferring Work Until a Milestone** | A follow-on card depends on `v1.6.0` tagging or another epic finishing | `wake_on:` watches the condition read-only and raises a `⚡` **Wake to Todo** chip in the Dashboard when ready |
| **Comparing Two Model/Tool Stacks** | Deciding whether Stack A or Stack B handles real repo cards better and cheaper | `cns bakeoff compare` / `run` scores correctness, blast radius, rework, duration, and cost in a `1200×630` SVG scorecard |
| **Protecting Golden Tests & Reviewer Roles** | Multi-agent Metaswarm where a reviewer agent should never alter source code | `holdout:` blocks edits to hidden test suites (`verify --holdout`), and `personas:` enforces `can_edit_code: false` at `claim` and `check-pr` |
| **Portfolio FinOps & Multi-Repo Triage** | Managing several local repositories across Claude Code, Codex, Antigravity, OpenCode, and Devin | `cns top --portfolio` shows live status across repos while FinOps v2 ingests OTLP, RO-SQLite, and Devin `--acus` telemetry |
| **Zero-Cost Release / CI Verification** | Verifying a fresh `pip` or `uvx` SwarmCNS installation before running live swarms | `cns sim-lab` exercises locking, rewind, board pause, PR proof, recall, triggers, and bake-off in `< 15s` at `$0.00` token cost |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose your team maintains a payments repository (`specs/EPIC_001_APP`) and wants to resume deferred work safely while benchmarking two AI coding stacks:

1. **A deferred card wakes on a release tag:** Card `S2-04` was deferred with `wake_on: { mode: all, epic_complete: EPIC_001_APP, git_tag: v1.6.0 }`. Once `v1.6.0` is tagged, `epic.py doctor` and the Dashboard surface a `⚡` badge next to `S2-04`. The Project Owner clicks **Wake to Todo** (`POST /api/card/wake`), moving `S2-04` into active `todo`—never automatically, always human-confirmed.
2. **An agent pulls prior context via Hybrid Recall:** Before editing token rotation, the engineer runs `epic.py recall "auth token" --limit 12` (or reads the bounded `<untrusted_recall_hit>` footer injected by `epic.py brief`). Recall returns hits grouped into **Shipped**, **Active**, **Waiting**, **Standing Decisions**, and **Rejected / Negative Memory**, along with a 1-line 2-hop bridge showing why an earlier middleware design was rolled back.
3. **Two stacks compete in a controlled Bake-Off:** To test whether Stack A or Stack B handles `S1-01` cleanly, the coordinator runs `epic.py bakeoff run` from the identical base commit (`--base-ref`). SwarmCNS scrubs host credentials from the runner environment, executes each stack sequentially in isolated worktrees, blocks any private card from external runners, and saves a `1200×630` scorecard under `.cns-local/bakeoffs/` viewable in the Dashboard **FinOps** tab.
4. **Holdout gates, Factory Rooms, and `$0` Sim-Lab close the loop:** The winning patch passes `epic.py verify S1-01 --holdout -- pytest -q` (confirming `holdout.paths` stayed untouched), while a `verifier` persona (`can_edit_code: false`) signs off. The program lead posts a freeze directive to `#EPIC_001_APP` via `epic.py board post --to-epic EPIC_001_APP`, tracks cross-repo cost in `cns top --portfolio`, and runs `epic.py sim-lab --json` to confirm all five core invariants pass before release.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Search Shipped Work, Decisions, and Negative Memory (`cns recall`)

Query local repository memory from the terminal, the Dashboard **Recall** drawer, or read-tier MCP (`cns_recall_related`):

```sh
# 1. Search past shipped work, standing decisions, and negative memory
python3 cns/epic.py recall "auth token" --limit 12

# 2. Disable 45-day decay and exclude private streams
python3 cns/epic.py recall "auth token" --no-decay --exclude-private --json

# 3. Enable opt-in Tier-2 local loopback embeddings (from .cns-local/recall.yaml)
python3 cns/epic.py recall "auth token" --semantic
```

### Step 2: Add Read-Only `wake_on:` Triggers to Deferred Cards

Add a `wake_on:` mapping to any `status: deferred` or `hold: true` card front matter, then audit health with `epic.py doctor`:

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

```sh
# Audit wake_on: schema health and list ready-to-wake candidates (read-only)
python3 cns/epic.py doctor --no-global
```

### Step 3: Benchmark Two Role-Stacks with `cns bakeoff`

Compare two existing candidate worktrees or execute a controlled sequential 2-stack run on the same card and base commit:

```sh
# 1. Compare two existing candidate worktrees from the same base commit
python3 cns/epic.py bakeoff compare ../wt-stack-a ../wt-stack-b --card S1-01 --epic specs/EPIC_001_APP --svg-out .cns-local/bakeoffs/s1-01.svg

# 2. Run a controlled sequential 2-stack bake-off on one card
python3 cns/epic.py bakeoff run --card S1-01 --epic specs/EPIC_001_APP --stack-a "model=sonnet,cmd=pytest -q" --stack-b "model=gemini,cmd=pytest -q" --json
```

### Step 4: Configure Holdout Scenarios and Typed Personas

Declare `holdout:` and `personas:` in `cns/cns_repo_config.yaml`, then enforce holdout integrity during `epic.py verify`:

```yaml
# cns/cns_repo_config.yaml
holdout:
  paths:
    - tests/golden_eval/
  require_on_milestone: true
personas:
  verifier:
    role: reviewer
    can_edit_code: false
```

```sh
# Verify a card while enforcing read-only Holdout Scenario path integrity
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
```

### Step 5: Coordinate in Live `#epic` Factory Rooms

Route targeted directives into per-epic channels inside `.cns-board/messages.jsonl` and inspect replies in the Dashboard **Board & Swarms** tab:

```sh
# Post a directive straight to the active swarm room for an epic
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --message "Freeze schema before Wave 2"
```

### Step 6: Monitor Multi-Repo Portfolios and Ingest FinOps v2 Telemetry

Launch the portfolio cockpit and optionally collect Antigravity OTLP, OpenCode RO-SQLite, or Cognition Devin ACU usage:

```sh
# 1. Launch live multi-repo terminal cockpit across explicit repositories
python3 cns/epic.py top --portfolio --repos /path/to/repo-a /path/to/repo-b --once --plain

# 2. Start the opt-in loopback OTLP receiver (127.0.0.1 only)
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status

# 3. Preview bounded local session log ingestion across supported tools
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run

# 4. Record explicit Devin ACUs against a card
python3 cns/epic.py usage record --tool devin --acus 2.5 --card S1-01
```

### Step 7: Run the `$0` Digital-Twin Simulation Lab (`cns sim-lab`)

Validate core SwarmCNS concurrency, privacy, rollback, and verification guarantees in `< 15 seconds` with zero AI token spend:

```sh
# 1. Run all 5 real-process digital-twin scenarios inside an isolated temporary Git repo
python3 cns/epic.py sim-lab --json

# 2. Emit a portable CI Sim-Lab runner template into a directory
python3 cns/epic.py sim-lab --emit-template .cns-local/sim-lab-ci
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Hybrid Anchor-and-Bridge Recall Architecture (`framework/cns_recall.py`)

- **5 grouped output sections:** Hits are organized into **Shipped**, **Active**, **Waiting**, **Standing Decisions**, and **Rejected / Negative Memory**, plus 1-line **2-hop bridge paths** connecting related cards and `DECISIONS.md` entries.
- **45-day recency decay (`--no-decay` to disable):** Recent shipped work and active decisions rank higher by default unless you pass `--no-decay` for historical forensics.
- **Dual-table FTS5 privacy isolation:** Public and private records are indexed in separate FTS5 tables (`fts_public` vs. `fts_private`) inside gitignored `.cns-local/recall_index.sqlite` (`0o600`, symlink-guarded, `O_NOFOLLOW`), with pre-BFS private vertex stripping so `A(pub) -> B(priv) -> C(pub)` never leaks private BM25 IDF weights or snippets when `exclude_private=True`.
- **Opt-in loopback-only Tier-2 embeddings (`--semantic`):** Disabled by default; when configured in `.cns-local/recall.yaml` against a loopback endpoint (`127.0.0.1` / `::1`), `evaluate_recall_embedding_endpoint_gate()` enforces zero HTTP redirects, `<= 5.0s` timeout, `<= 2 MiB` body cap, and skips private documents on non-loopback targets.
- **CLI, MCP, Dashboard & Card Briefs:** Available from CLI (`epic.py recall`), read-tier MCP (`cns_recall_related`), Dashboard **Recall** drawer (`GET /api/recall`), and bounded `<untrusted_recall_hit>` context footers inside `epic.py brief` (`<= 600` chars / `<= 8` lines). Static exports (`site build`, `site export-public`, `cns replay`) never read or embed `recall_index.sqlite`.

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `--epic <ID\|PATH>` | All epics | Filter recall hits to a single epic |
| `--no-decay` | `false` | Disable 45-day exponential recency decay |
| `--semantic` | `false` | Enable opt-in loopback embeddings from `.cns-local/recall.yaml` |
| `--limit <N>` | `12` | Maximum anchor hits returned |
| `--exclude-private` | `false` | Restrict queries strictly to `fts_public` |
| `--json` | `false` | Emit structured JSON groups and bridge paths |

### Fast Card & Epic Search (`epic.py find`, aliases `search` / `cards`)

Where `recall` answers *"what did we decide or ship about X?"*, `find` answers *"which cards exist that match these fields?"* in under 100 ms warm, in this repo or any other repo via `--repo`. It never crawls `specs/` on a warm call: a structured `card_index` / `epic_index` plus partitioned `card_fts_public` / `card_fts_private` FTS5 tables live inside the same gitignored `.cns-local/recall_index.sqlite`, refreshed incrementally by file `mtime_ns` + size (only changed cards are parsed; deleted cards are pruned). The tables have their own schema version, so recall migrations never touch them and existing databases upgrade in place.

```sh
# Open P0 bugs anywhere in this repo
python3 cns/epic.py find --status open --severity P0 --kind bug

# Full-text query combined with structured filters, in another repo, as JSON
python3 cns/epic.py find "sqlite index" --repo ~/code/other-repo --status open --json

# Repo map in one call: open epics with open/total card counts
python3 cns/epic.py find --epics --repo ~/code/other-repo
```

| Flag | Default | Purpose |
| :--- | :--- | :--- |
| `[query]` | none | Full-text terms; every term must match title, body, ids, tags, or `owns_paths` |
| `--status <S>` | all | `open` (`todo` + `in_progress` + `blocked`), an exact status, or a comma-separated list |
| `--severity <P0..P3>` / `--kind <K>` / `--tag <T>` / `--owner <A>` | none | Structured filters (`--owner` matches the owner or claiming agent) |
| `--epic <E>` / `--stream <S>` | none | Epic ID, ID prefix, or directory; stream from the card `stream:` field, else the owning epic stream |
| `--fast-filed` | `false` | Only fast-filed cards that still need triage |
| `--epics` / `--all-epics` | `false` | Repo map of open epics (or every epic) instead of cards |
| `--exclude-private` | `false` | Never match, count, or rank private (PRIV-06) cards or epics |
| `--limit <N>` | `30` | Maximum cards returned |
| `--rebuild` | `false` | Discard incremental state and re-index every card |
| `--json` | `false` | Emit `elapsed_ms`, `indexed_cards`, and `matches[]` |

Privacy flags reuse the recall PRIV-06 helpers and are recomputed whenever the privacy or stream configuration changes. If the target repo's `.cns-local/` is not writable (for example a read-only checkout), `find` answers from a temporary in-memory index and says so in its output (`fallback_reason` in JSON). `find` is CLI-only; it adds no MCP tool.

### Mechanical `wake_on:` Conditional Triggers (`framework/cns_triggers.py`, `DOC-16`)

Add an optional `wake_on:` mapping to any `status: deferred` or `hold: true` card front matter:

| Key | Valid Values | Behavior |
| :--- | :--- | :--- |
| `mode` | `any` \| `all` | Combine multiple conditions with OR (`any`) or AND (`all`) |
| `date` | `YYYY-MM-DD` | Fires when local Eastern Time date `>=` target date (`America/New_York`) |
| `epic_complete` | `EPIC_...` | Fires when all cards in the target epic reach closed status |
| `card_done` | `<CARD>` or `<EPIC>/<CARD>` | Fires when the referenced card reaches `done` |
| `git_tag` | Tag name | Fires when the local Git repository resolves the tag (`refs/tags/<tag>`) |
| `sentinel_ready` | Sentinel slug | Fires when `.cns-board/sentinels/<slug>.json` is `READY` |
| `snoozed_until` | `YYYY-MM-DD` | Suppresses wake surfacing until after the snooze date |

- **Non-execution sovereignty:** `evaluate_wake_on_gate()` (verified across `32` states in `WakeOnTriggerGateMatrix.lean`) ensures invalid schemas fail closed, active non-waiting cards noop, snoozed triggers defer, and `allow_human_wake` requires explicit human action.
- **Doctor `DOC-16` & Dashboard chips:** `epic.py doctor` runs `DOC-16` to catch malformed `wake_on:` blocks or stale triggers on active cards, while the Dashboard renders `⏳` (waiting) / `⚡` (ready to wake) chips and 1-click **Wake to Todo** (`POST /api/card/wake`), **Snooze 7d** (`POST /api/card/snooze`), and **Clear Trigger** actions.

### Role-Stack Bake-Off Engine & `1200×630` Scorecards (`framework/cns_bakeoff.py`)

1. **`cns bakeoff compare` (zero-runner grading):** Grades two existing worktrees or Git branches that share the same `card_uid` and base `forked_from_commit` on correctness, blast radius, retry/rewind waste, wall-clock duration, and empirical FinOps cost.
2. **`cns bakeoff run` (lean sequential execution):** Spawns two isolated worktrees at identical `--base-ref`, enforces `evaluate_bakeoff_dispatch_gate()` (`BakeoffDispatchGateMatrix.lean`) and zero-trust card consent, scrubs host credentials (`GH_TOKEN`, `GITHUB_TOKEN`, `SSH_AUTH_SOCK`, `SSH_AGENT_PID`, cross-stack keys) via `build_bakeoff_runner_env()`, runs each stack sequentially, and blocks private cards from external runners (`PrivacyPolicyError`).
3. **Storage & Dashboard preview:** All bake-off artifacts and `1200×630` dark-mode SVG + Markdown scorecards are stored under gitignored `.cns-local/bakeoffs/` (`0o600`), scrubbed against secret leakage and XSS, previewable in the Dashboard **FinOps** tab (`GET /api/bakeoffs`), and excluded from static public exports.

### Holdout Scenarios, Typed Personas & Live `#epic` Factory Rooms

- **Read-Only Holdout Scenarios (`holdout:` + `verify --holdout`):**
  - Configure `holdout:` (`paths:` and `require_on_milestone: true|false`) in `cns/cns_repo_config.yaml`.
  - Run `epic.py verify <ID> --holdout -- <command>` to verify holdout integrity (`Holdout Gate: PASS` in `Receipt Schema: v2`) and catch any working-tree or branch edits to `holdout.paths` during Skeptic QA and `epic.py check-pr --strict`.
- **Typed Agent Personas (`personas:` + `can_edit_code: false`):**
  - Declare `personas:` in `cns/cns_repo_config.yaml` (for example, `verifier: { role: reviewer, can_edit_code: false }`).
  - Both `epic.py claim` and `cns_proof.run_pr_proof_check()` enforce `check_persona_claim_permission()`—allowing documentation/spec paths (`docs/`, `specs/`, `*.md`, `*.txt`) while blocking code edits with `PersonaPermissionError` / `fail_persona_violation`.
- **Live `#epic` Factory Rooms (`.cns-board/`):**
  - Switch between `#all` and per-epic `#EPIC_...` channels in the Dashboard **Board & Swarms** tab backed by `.cns-board/messages.jsonl` (`exclude_private` enforced).
  - Click `@agent` quick-reply chips to prefill mentions, click inline card-ID badges to inspect cards directly, and dispatch targeted directives via `to_epic` routing (`epic.py board post --to-epic <EPIC_ID>`).

### Multi-Repo `cns top --portfolio` & FinOps v2 (`cns_top.py`, `cns_finops_parsers.py`)

- **Multi-Repo Cockpit:** Run `epic.py top --portfolio` (or pass `--repos /path/a /path/b`) to inspect combined epic status, active claims, stalled locks, and FinOps totals across repositories—respecting `exclude_private` filters and mandatory `sanitize_terminal_text()` ANSI/BiDi sanitization.
- **FinOps v2 Ingestion:** Expands empirical FinOps beyond Claude Code and Codex JSONL while keeping zero third-party SDK dependencies:

| Telemetry Source | Ingestion Path | Security & Privacy Boundary |
| :--- | :--- | :--- |
| **Antigravity Dual Opt-In OTLP** | `epic.py usage otlp-listen` (`127.0.0.1`/`::1` loopback HTTP `/v1/traces`, `/v1/metrics`) + JSONL tail | Bearer token (`compare_digest`), `application/json` only, `512 KiB` / `500`-span / `60 rps` limits, and in-memory PII stripping (`gen_ai.prompt`, `tool.arguments`, `user.email`) via `OtlpReceiverGateMatrix.lean`. |
| **OpenCode RO-SQLite** | `epic.py usage ingest --tool all` | Dedicated read-only URI connection (`?mode=ro`, `PRAGMA query_only=ON`, `enable_load_extension(False)`) while keeping `.sqlite`/`.db` blocked in general `BINARY_LOG_SUFFIXES`. |
| **Cognition Devin ACUs** | `epic.py usage record --acus <N>` | Records finite non-negative Agent Compute Units (`acus >= 0`) explicitly alongside token and USD cost attribution. |

### Wheel-Packaged `$0` Digital-Twin Sim-Lab (`framework/cns_sim.py`)

Validates installed SwarmCNS runtimes (both source checkouts and `pip`/`uvx` wheels) end-to-end in `< 15 seconds` with **$0.00 AI token spend** across five built-in scenarios:

1. **`claim_contention`:** Two real OS subprocesses race to claim the same card under POSIX `flock` + `claim_epoch` enforcement.
2. **`rewind_negative_memory`:** Simulates a retry-loop stall in a real worktree, runs `cns rewind` (`0o600` archive-before-reset), and verifies Negative Memory injection.
3. **`board_pause_and_budget`:** Verifies `.cns-board/` Pause claim blocking and per-card budget threshold enforcement.
4. **`pr_proof_scope_creep`:** Verifies `cns_proof.run_pr_proof_check()` catches out-of-scope `owns_paths` / `protected_paths` drift on a real Git diff and passes once scoped.
5. **`recall_triggers_and_bakeoff`:** Exercises dual-table FTS5 `cns recall` (zero private leak), read-only `wake_on:` trigger firing (`date` + `sentinel_ready`), and 2-stack `cns bakeoff` SVG scorecard generation.

### Troubleshooting & Operational Boundaries

| Symptom / Failure | Cause | Resolution |
| :--- | :--- | :--- |
| `--semantic` recall refuses endpoint | Non-loopback host or HTTP redirect configured in `.cns-local/recall.yaml` | Point Tier-2 embeddings strictly to `127.0.0.1` / `::1` with zero redirects |
| `cns bakeoff run` raises `PrivacyPolicyError` | Target card has `visibility: private` or lives in a private stream | External runner bake-offs block private cards fail-closed; use local `compare` on already-verified local worktrees only |
| `PersonaPermissionError` on `claim` or `check-pr` | Agent persona has `can_edit_code: false` and touched files outside `docs/`, `specs/`, `*.md`, `*.txt` | Re-claim with an implementation persona or revert out-of-scope source edits |
| `verify --holdout` or `check-pr` fails Holdout Gate | Working tree or branch modified a path listed under `holdout.paths` | Restore the holdout test file untouched and fix the implementation under test instead |
| `wake_on:` trigger shows `⏳` instead of `⚡` | `snoozed_until` is still active or one condition in `mode: all` is unmet | Inspect `epic.py doctor --no-global` for `DOC-16` diagnostics and wait until all `mode: all` clauses resolve |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Git-Native Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md)** — `SCHEMA_VERSION = 2` `O(N)` GraphRAG upgrade, weighted PPR, and `KFL`/`DEC` curation.
- **[Terminal Control Room & FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)** — Full `cns top` keybindings, pricing overrides, and FinOps Leaderboard guide.
- **[Native Git Worktrees, IDE Interop & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Linked worktree lifecycle, squash-merge gating, and Negative Memory rollbacks.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — `42` MCP tools (`23`/`40`/`42`, including `cns_recall_related`, `cns_autopilot_status`, `cns_reflex_status`, `cns_skills_status`, and `cns_kill_switch_trigger` + typed `effect_class` / `outcome_state`) and `14` `--client` presets (`zed`, `goose`, `amp`).
- **[PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)** — Holdout verification receipts, `Owned Files SHA-256`, and `Verified by SwarmCNS` CI checks.
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Native plugin installer targets (`zed`, `goose`, `amp`) and Factory/Jules/Repomix/DeepWiki/ACP recipes.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — All `36` Lean 4 `decide` modules (`285` public theorems) and `6` TLA+ models (`12` configs).

[↑ Back to Top](#table-of-contents)
