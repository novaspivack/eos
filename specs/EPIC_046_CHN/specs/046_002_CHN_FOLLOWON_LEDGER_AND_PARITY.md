# 046_002_CHN — Durable Structured Follow-On Ledger (`cns followon`) & Chat/Dashboard/Autopilot Parity

## 1. Problem & Goal

In multi-agent workflows, workers and background swarms routinely surface follow-up bugs, implied ripple checks, docs updates, and open human decisions in ephemeral chat prose (`## Follow-on tasks` / `## Decisions for you`). When a stream finishes in the background or a session ends, those follow-ons silently fall through the cracks.

`framework/cns_followon.py` establishes a **single durable Follow-On Ledger** that closes this gap across all three surfaces:
1. **Single Orchestrator Chat:** Sees a concise, deduplicated rollup of every open follow-on and decision from all background streams (including Turn-1 counts in `cns_overview`) and triages them in chat (`cns followon resolve` / `promote` / `defer` / `drop`).
2. **14-Locale Web Dashboard:** Displays the exact same ledger in a dedicated **Swarm Chains & Follow-On Ledger** cockpit (on **Board & Swarms**, plus wired into the topbar Attention badge `getEffectiveHumanAttentionState()` and **Overview** alert pill), allowing the owner to answer decisions, promote items to CNS cards, defer, or drop directly from the browser.
3. **Autopilot v2 (`modules/autopilot/`):** Reads eligible open follow-ons under strict policy and `cns_control_loops` authority bounds — autonomously promoting/handling Tier-1/Tier-2 policy-allowed items (`explicit`, `implied`, `bug`) while **always escalating Tier-3 `decision` / untrusted / protected-path / out-of-policy items** to the human owner.

**100% State Parity Invariant:** Answering a decision or triaging a follow-on in the Orchestrator chat, CLI, or Web Dashboard writes the **same** atomic `0o600` ledger record and posts a valid, pause-allowed board message (`kind="answer"`, `[followon-resolved:FO-...]`, opaque-redacted if private). `cns chain tick` reads the follow-on ledger outside `chain_lock` and immediately unblocks any `awaiting_decision` chain stream — zero AB-BA lock cycles!

---

## 2. Data Model, Untrusted Harvester & Privacy Architecture (`PRIV-06`)

### Storage & Lock Hygiene
- **File:** `<primary_root>/.cns-board/followons.json` (`0o600`, gitignored, shared across all worktrees, chats, background runners, Autopilot, and the Dashboard; dual-read fallback `.eos-board/followons.json` if present).
- **Lock:** Dedicated `<primary_root>/.cns-board/.followons.lock` (registered in `check_cns_invariants.py::lock_aliases`; NEVER nested with `epic_lock`, `board_lock`, `chain_lock`, or `worktree_lineage_lock`).
- **Retention & Bounds:** Bounded ring of closed items (`max_closed_entries = 500`, FIFO archive to `0o600` `.cns-local/followons_archive.jsonl`), plus a hard cap of `max_open_entries = 500` (if exceeded, emit an explicit overflow alert rather than unbounded growth).

### Follow-On Record Schema (`schema_version: 1`)

```json
{
  "id": "FO-20261214-001",
  "schema_version": 1,
  "kind": "decision",
  "severity": "P1",
  "status": "open",
  "title": "Choose default concurrency cap for background chain runners",
  "summary": "Background streams default to max_concurrent=2; confirm whether 2 or 3 is preferred.",
  "recommendation": "Keep default at 2 for predictable local CPU/RAM headroom.",
  "options": ["2 (Recommended)", "3", "1 (strictly serial)"],
  "source_epic": "EPIC_046_CHN",
  "source_card": "S1-01",
  "source_stream": "s1-core",
  "source_swarm": "v230-wave-1",
  "source_chain": "v230-release-wave",
  "source_run_id": "run-a1b2c3",
  "created_by": "worker-chain-1",
  "created_at": "2026-12-14T21:15:00Z",
  "updated_at": "2026-12-14T21:15:00Z",
  "seen_count": 1,
  "visibility": "public",
  "trust_tier": "local_self",
  "owns_paths": ["framework/cns_chain.py"],
  "tags": ["chain", "ux"],
  "autopilot_tier": "tier_3_human",
  "unblocks_chain": "v230-release-wave",
  "unblocks_stream": "s2-verify",
  "resolution": null,
  "resolved_by": null,
  "resolved_via": null,
  "resolved_at": null,
  "promoted_card_ref": null,
  "decision_id": null,
  "dedup_fingerprint": "sha256:..."
}
```

### Valid Enums
- `kind`: `"explicit"` | `"implied"` | `"bug"` | `"decision"`
- `severity`: `"P0"` | `"P1"` | `"P2"` | `"P3"`
- `status`: `"open"` | `"answered"` | `"carded"` | `"done"` | `"deferred"` | `"dropped"`
- `visibility`: `"public"` | `"repo_private"` | `"local_private"` (fail-closed monotonic inheritance from `source_epic`/`source_stream`/`owns_paths`; `cns_privacy.is_epic_in_private_stream()` forces `"local_private"`).
- `trust_tier`: `"local_self"` | `"untrusted_runner_stdout"` | `"untrusted_external"`
- `autopilot_tier`: `"tier_1_auto"` | `"tier_2_card"` | `"tier_3_human"`
- `resolved_via`: `"chat"` | `"cli"` | `"dashboard"` | `"mcp"` | `"autopilot"`

### Strict Untrusted Runner Follow-On Harvester (`ingest_untrusted_runner_followons`)
Because background CLI runners read untrusted code/docs/web inputs, **both** stdout ```` ```cns-followons ```` blocks (bounded 64 KB tail) **and** runner-authored `.followons.json` receipt drops are treated as **strictly untrusted**:
1. **Strict field allowlist:** Accept ONLY `{kind, severity, title, summary, recommendation, options, tags, owns_paths}` (reject or ignore every other key).
2. **Hard caps:** Maximum `20` items per stream run; title `<= 200` chars; summary/recommendation `<= 1200` chars; max `6` options.
3. **Kernel-authoritative overwrite:** Kernel hard-sets `id`, `status = "open"`, `resolution = resolved_by = resolved_via = resolved_at = None`, `trust_tier = "untrusted_runner_stdout"`, `autopilot_tier = "tier_3_human"`, `source_epic`, `source_card`, `source_stream`, `source_chain`, `source_run_id`, `created_by`, and `unblocks_*` (runner can NEVER forge `answered`, `owner`, `local_self`, or `tier_1_auto`).
4. **Monotonic visibility:** Runner can only restrict visibility (`public -> repo_private -> local_private`), NEVER downgrade a private stream's visibility to `public`.
5. **Protected-path blast-radius union:** Compute `touches_protected_path` across `union(followon.owns_paths, stream.owns_paths, worktree_diff_paths)` so an omitted `owns_paths` cannot slip past protected-path checks.
6. **Prompt-injection fencing & scrubbing:** Secret redaction (`cns_secret_patterns.redact_secrets`) + host-home scrubbing run on write; every LLM read path (`cns_followon_list`, `cns followon summary`, `build_strategy_digest`) fences untrusted follow-on text with `cns_security.fence_untrusted(..., kind="followon")`.

---

## 3. Pure Formalizable Gate Matrix (`evaluate_followon_triage_gate`)

Implemented as a pure, finite, deterministic Python function returning a **single canonical decision string**, exported to Lean 4 (`FollowOnTriageGateMatrix.lean`, `#69`, `512` states, `0 sorry`, `0 axiom`):

### Inputs (`4 × 2^7 = 512` states)
- `kind: str` — `"explicit"` | `"implied"` | `"bug"` | `"decision"`
- `visibility_private: bool` — `visibility in ("repo_private", "local_private")`
- `untrusted_source: bool` — `trust_tier != "local_self"` (includes runner stdout/receipts and external intake)
- `touches_protected_path: bool` — `union(owns_paths, stream_owns_paths, diff_paths)` overlaps `protected_paths` / `holdout.paths` / human-only surfaces
- `autopilot_enabled: bool` — Autopilot v2 follow-on handling explicitly enabled by policy
- `kill_switch_active: bool` — global kill-switch, board pause, or `/freeze` active
- `policy_allows_tier2: bool` — repo/master mandate allows Tier-2 autonomous carding/handling AND `cns_control_loops` authority allows dispatch
- `budget_ok: bool` — spend band is green

### Deterministic Priority Order (Fail-Closed)
1. `kill_switch_active` → `"halt_kill_switch"`
2. `kind == "decision"` → `"escalate_human_decision"` (**ALWAYS** human-only)
3. `untrusted_source` → `"escalate_human_untrusted"` (**ALWAYS** human-triaged)
4. `touches_protected_path` → `"escalate_human_protected"` (**ALWAYS** human-only)
5. `not autopilot_enabled` → `"queue_orchestrator_review"`
6. `not budget_ok` → `"defer_budget_guard"`
7. `not policy_allows_tier2` → `"escalate_human_policy"`
8. `visibility_private` → `"autopilot_card_private"` (strictly `--private` carding, never public!)
9. Otherwise → `"autopilot_card_and_queue"`

### Safety Theorems Proved in Lean 4 (`decide`)
- **Kill-switch supremacy:** `kill_switch_active = true -> decision = halt_kill_switch`.
- **Human decision supremacy:** `kind = decision` and `kill_switch_active = false` implies `decision = escalate_human_decision`.
- **Untrusted quarantine:** `untrusted_source = true` implies never `autopilot_card_and_queue` or `autopilot_card_private`.
- **Protected-path wall:** `touches_protected_path = true` implies never autonomous Autopilot execution.
- **Privacy preservation (`PRIV-06`):** `visibility_private = true` implies never `autopilot_card_and_queue`.

---

## 4. Dual Consumers & 100% Parity Contracts

### A. Single Orchestrator Chat & CLI (`cns followon`)

```sh
# Emit a structured follow-on (used by orchestrator, workers, or scripts)
cns followon add --kind implied --severity P1 --title "Update i18n keys for chain banner" \
  --source-epic EPIC_046_CHN --source-card S2-02 --source-chain v230-release-wave

# Single-orchestrator consolidated briefing (open follow-ons + decisions + active chains)
cns followon summary [--chain <chain_id>] [--epic <epic_id>] [--include-private] [--json]

# List / inspect
cns followon list [--status open] [--kind decision] [--epic <epic_id>] [--include-private] [--json]
cns followon show FO-20261214-001 [--json]

# Resolve, promote to a CNS card, defer, or drop (writes single source of truth)
cns followon resolve FO-20261214-001 --answer "Keep default at 2" --by owner --via chat [--record-decision]
cns followon promote FO-20261214-002 [--epic specs/EPIC_046_CHN] [--stage S2] [--private]
cns followon defer FO-20261214-003 --reason "Deferred to v2.3.1"
cns followon drop FO-20261214-004 --reason "Duplicate of S2-01"
```

- **`--record-decision` (opt-in):** Mirrors `cns_ambient.resolve_ambient_conflict` (`framework/cns_ambient.py:1085`) to persist architectural answers into `<epic>/_cns/DECISIONS.md` and call `cns_human_wait.resume_human_wait()` if linked to a waiting card.
- **Optional `--epic` on `promote`:** Defaults to active `source_epic` (when visibility-compatible), else uses `epic.py`'s auto-routed active epic / default private epic (enforcing `cns_privacy.is_epic_in_private_stream()` so private follow-ons can NEVER promote into a public tracked epic!).
- **Lock-free promotion & board sync:** `promote` reads the follow-on under `followon_lock`, releases `followon_lock`, calls card creation (acquiring `epic_lock`), then updates `promoted_card_ref` & `status="carded"` under a second brief `followon_lock` (with idempotency check preventing double-promotion). Board notification posts `kind="answer"` (valid + pause-allowed) outside `followon_lock` and suppresses/opaque-redacts private follow-ons.

### B. 14-Locale Web Dashboard (`framework/cns_site.py` + `app.js`)

| Endpoint | Method | Guards | Purpose |
| :--- | :--- | :--- | :--- |
| `/api/chains/status` | `GET` | `exclude_private` respected, `?repo=` isolation | Returns active/recent chains, stream states, approval digest status, active PIDs (local-only), and sidecar health |
| `/api/followons` | `GET` | `exclude_private` respected, `?repo=` isolation | Returns filtered follow-ons (`open`/`all`, counts by kind/severity, unblocked-chain metadata) |
| `/api/chains/control` | `POST` | `_check_host`, `_check_csrf`, `ctx.writable` | Actions: `cancel` (`<= 5s` halt), `tick` (single `$0` poll), `approve` (requires full 64-char `expected_sha256` checked via `hmac.compare_digest`) |
| `/api/followons/add` | `POST` | `_check_host`, `_check_csrf`, `ctx.writable` | Create a new structured follow-on directly from Dashboard (`resolved_via`/`created_by` owner-tagged) |
| `/api/followons/resolve` | `POST` | `_check_host`, `_check_csrf`, `ctx.writable` | Resolve (`answer`), `done`, `defer`, or `drop` a follow-on (`resolved_via: "dashboard"`, optional `record_decision`) |
| `/api/followons/promote` | `POST` | `_check_host`, `_check_csrf`, `ctx.writable` | Promote an open follow-on into a CNS card (1-click auto-routing + `PRIV-06` private enforcement) |

- **Public/Static Export Exclusion:** Add `"chains"`, `"chain_runs"`, `"followons"`, `"followon_ledger"`, `"strategy_digest"` to `_FORBIDDEN_PUBLIC_KEYS` in `framework/cns_site.py` so `cns site build` / `export-public` can never leak local chains or private follow-ons.
- **UI Placement & Topbar Attention Parity:**
  - **Topbar Attention Badge (`getEffectiveHumanAttentionState()`):** Include open `decision` follow-ons and `halted_blocked` chains so `#topInboxUnreadBadge` stays 100% accurate.
  - **Board & Swarms tab:** Add a clean collapsible **Swarm Chains & Follow-On Ledger** panel alongside Ambient Peer Conflicts showing (1) active chain progress strips with stream badges + **Cancel Chain** / **Tick** / **Approve** controls, and (2) filterable open **Follow-Ons & Decisions** list (`Decisions`, `Bugs`, `Explicit`, `Implied`) with inline option chips / answer input, **Add Follow-On**, **Promote to Card**, **Defer**, and **Drop**.
  - **Overview tab:** Compact badge pill only when open `decision` follow-ons or `halted_blocked` chains need attention (zero visual clutter when empty).
  - **14 Locales + RTL:** 100% `t("chains.*")` / `t("followons.*")` keys across all 14 locales in `framework/site_assets/i18n/locales.json`.

### C. Autopilot v2 Bounded Consumer (`modules/autopilot/autopilot.py`)
- Opt-in config toggle under `autopilot.followons.enabled` (default `false`).
- Before promoting any follow-on, verifies `cns_control_loops.evaluate_control_loop_authority_gate()` (preventing double-dispatch into an active manual `/swarm`).
- Evaluates `evaluate_followon_triage_gate()` for every `status == "open"` follow-on:
  - `autopilot_card_and_queue` / `autopilot_card_private`: atomically promotes up to `max_auto_promoted_per_wave` (default `3`), marking `status = "carded"` + `promoted_card_ref` so no item is ever double-promoted.
  - `escalate_human_*`: records Tier-3 escalation in Autopilot status digest and leaves `status == "open"` untouched for the human owner.

### D. MCP Surface (`framework/cns_mcp.py` + `framework/cns_extensions.py`)
- **`CORE_PROFILE_TOOLS` remains strictly 20 tools** (zero growth); existing `cns_overview` adds compact `active_chains_count`, `open_followons_count`, and `open_decisions_count` so `core`-profile Orchestrators see pending chains/decisions on Turn 1.
- Add 4 typed MCP tools to non-`core` profiles (`readonly`/`owner_readonly`/`cos`/`full`), ALL enforcing `_resolve_mcp_exclude_private()` (respecting `multi_user` and `readonly` boundaries):
  1. `cns_chain_status` (`read` tier — `readonly`, `owner_readonly`, `cos`, `full`)
  2. `cns_followon_list` (`read` tier — `readonly`, `owner_readonly`, `cos`, `full`; fences untrusted follow-ons)
  3. `cns_followon_add` (`cos_write` tier — `cos`, `full`)
  4. `cns_followon_resolve` (`cos_write` tier — `cos`, `full`; **UNCONDITIONALLY denies** `kind == "decision"` OR any item with `unblocks_chain`/`unblocks_stream` via `HumanOnlyEscapeDenied`, and calls `_reject_reserved_human_handle()` on `resolved_by`)
- **Human-Only Escape Wall:** Add `cns_chain_approve`, `cns_chain_start`, `cns_followon_resolve_decision_human` (+ aliases) to BOTH `framework/cns_mcp.py::HUMAN_ONLY_ESCAPE_TOOLS` and `framework/cns_extensions.py::_FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS`.
