# `033_000_GOV_MASTER_ORCHESTRATION` — EOS `v1.9.4` Stream Settings, Custom Card-ID Prefixes, Skeptic Governance, Fast-Delete, Budget Reclaim & No Auto-Push

- **Epic:** `EPIC_033_GOV` (`specs/EPIC_033_GOV/`)
- **Target Release:** EOS **`v1.9.4`** (Patch Governance & Ergonomics Release — Option A per `D-20261210-01`)
- **Live Status & Cards:** See `_eos/STATE.md`, `_eos/DECISIONS.md`, and `_eos/work/<ID>.md` (live execution state is never duplicated here).
- **Status Note:** Epic architecture and Crucible rulings are locked (`D-20261210-01`..`D-20261210-03`); Project Owner may append additional patch cards before kicking off implementation.

---

## 1. Consolidated 3-Lens Adversarial Crucible Findings & Round-2 Resolutions

### Pillar 1 — `PRIV-06`-Safe Custom Card-ID Prefixes & 12-Surface Bare-Regex Sweep
1. **Root cause fixed across the entire bug class:**
   - Custom streams created via Dashboard/CLI never stored or registered a `card_id_prefix`, and `add_card_comment_epic` (`framework/epic.py:10501`) — plus 12+ sibling bare `CARD_ID_RE` / `STAGES` call sites across `eos_mcp.py` (`921, 1179, 1919, 2034, 2299, 2402, 7560, 7600, 7839`), `epic.py` (`4248, 12493, 13904-13965`), `eos_control.py` (`1303, 1691-1707`), `eos_replay.py` (`1182`), and `streams.py` (`233-246, 209-211`) — rejected custom/module prefixes.
2. **Strict validation & reserved blocklist (`validate_custom_card_id_prefix`):**
   - Regex `^[A-Z][A-Z0-9]{1,7}$`, rejecting reserved tokens `D`, `OI`, `EPIC`, `MSG`, `DEC`, `X`, `Z`, and `^S[1-9][0-9]*$`.
3. **Three declarative prefix sources with strict `PRIV-06` partitioning:**
   - Tracked stream entries / `stream_settings` / repo `card_id_prefixes` in `eos_repo_config.yaml` (public/tracked only).
   - Private/local stream entries / `stream_settings` in gitignored `.eos-local/eos_local_streams.yaml` (never in tracked config).
   - Epic-local `card_id_prefix` / `card_id_prefixes` in `_eos/EPIC.md` front matter.
   - `eos_config.all_stages(..., include_local=..., epic_root=...)` and `card_id_re(...)` partition public vs private prefixes: public error hints (`epic.py:13964`), `export-public`, and `eos_replay` metadata pass `include_local=False`, while `eos_replay` commit-exclusion passes `include_local=True` so commits citing private custom prefixes are always redacted.
   - Extend `PRIV-06` (`eos_privacy.py:2644-2660`) to flag any tracked/public card citing a private-stream-exclusive `<PREFIX>-\d+`.
   - Add `eos/eos_local_streams.yaml` and `.eos-local/eos_local_streams.yaml` to config stat-sig caches (`streams.py:233-246`, `epic.py:1620-1653`).
4. **Existing-card non-crash invariant:**
   - Existing-card mutations/reads (`add_card_comment_epic`, `dirty-diff`, MCP lookup/search/recall) validate path-safety (`_SAFE_CARD_ID_RE`, no traversal/NUL/symlinks, not `D_ID_RE`, file resolves inside `ep.work`) and accept any existing card file already on disk in `ep.work` so an accepted card can never crash with a raw traceback on close/comment/trash.

### Pillar 2 — Extensible Per-Stream Settings (`eos_repo_config.yaml` / `.eos-local/eos_local_streams.yaml` + `Settings → Streams`)
1. **Dynamic 4-layer stream resolution (`_defaults` → `by_kind[delivery_epic | standing_stream]` → inline `stream.settings` → `stream_settings[stream_id]`):**
   - Public/tracked streams persist in `eos_repo_config.yaml`; private/local streams persist exclusively in gitignored `.eos-local/eos_local_streams.yaml` (`DOC-11` rejects private stream IDs leaked into tracked `stream_settings`).
   - Extensible fields per stream: `card_id_prefix`, `skeptic_policy` (`inherit` | `require` | `skip_non_code` | `skip`), `human_fast_trash` (bool), `auto_dispatch` (bool; locked off on Inbox).
   - Defaults: `inbox`, `crm`, `notes`, `ideas`, `watchlist` (and standing non-code streams) default to `skip_non_code`; `epics` / `delivery_epic` streams default to `inherit`.
2. **Security lockdown (`L0` + privacy pin):**
   - Add `eos/eos_local_streams.yaml` and `**/eos_local_streams.yaml` to `CONSTITUTIONAL_IMMUTABLE_PATHS`, `UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS`, `TIER_LOCKED_PATHS["L0"]` (`eos_mandates.py`), and `eos_guard._PROTECTED_IMMUTABLE_FRAGMENTS`.
   - Reject any `eos_local_streams.yaml` entry shadowing a built-in/shared stream ID (`epics`, etc.) or overlapping a `delivery_epic` path (`eos_config.py:520-525`).
   - Include tracked `stream_settings` (`skeptic`, `card_id_prefix`) in `compute_privacy_policy_sha256` (`eos_privacy.py:1867-1898`) and auto-refresh the human pin on Human CLI / Dashboard `POST /api/streams/settings` when already validly pinned.
3. **14-Language RTL Dashboard UX (`Settings → Streams`):**
   - Add compact segmented header bar inside Settings (`General` | `Privacy` | `Streams` | `Assistant & AI`).
   - Dynamically render every live stream (built-in, module, custom, private) with color swatch, visibility/origin badges, LTR-isolated prefix pill, Quality Check dropdown, Quick Trash toggle, `🔒 Locked by Master Policy` badge when locked, collapsed `▸ More` drawer, and `+ New Stream`.
   - Fix swapped `kanban.stream_private_title` / `kanban.stream_private_hint` across all 14 locales.

### Pillar 3 — Stream-Scoped Skeptic Governance & 3-Tier Pre-Mutation `--override-skeptic`
1. **Master Policy scope (`D-20261210-02`):**
   - Add `skeptic.scope` (`delivery_epics` default | `all` | `code_cards`) to `~/.eos/master_policy.yaml` inheritance so locked global `auto_on_done: true` protects all engineering/code epics while stopping false friction on non-code standing streams.
   - **Non-Overridable Code-Touching Guard:** Neither `skip_non_code`/`skip` nor `ledger_stages` may exempt any card with non-empty code `owns_paths`, git diff outside the stream's `_eos/` directory, or belonging to a `delivery_epic`. Block `eos_backlog.promote_card` from laundering code-owning cards into skip streams.
   - **No front-matter relaxation:** Reject agent-writable card attributes (`tags`, `card_kind`) for skipping Skeptic; tags (`milestone`, `security`, `skeptic-required`, `holdout-gated`) may only escalate rigor.
2. **3-Tier Pre-Mutation Override Gate (`D-20261210-03`):**
   - Execute authorization **BEFORE** writing `status: done` (eliminating transient `done` flash and half-mutated crashes). Route both `--override-skeptic` and legacy `--skip-skeptic` through the same gate:
     - **Explicit Human (Interactive CLI / CSRF+Host writable Dashboard):** Allowed by default with mandatory non-empty `--override-reason` unless `master_policy.yaml` sets `lock_even_for_human: true`.
     - **Mandated Orchestrator Agent:** Default DENY; allowed only when all 4 mechanical proofs hold (`allow_mandated_orchestrator_override: true`, human-activated `mandates.yaml` `allow` rule for `action: skeptic_override` matching `leader_id`, orchestrator `!=` writer/holder, non-empty reason).
     - **Worker Agent / MCP Client:** Unconditionally DENIED (`deny_override_unauthorized`); never exposed on `eos_release`; added to `HUMAN_ONLY_ESCAPE_TOOLS`.
   - **Honest Non-Forged Provenance:** Never forge `skeptic_by` or fake SHA certificates. Stamp flat scalar front-matter fields (`skeptic_override_by`, `skeptic_override_actor_kind`, `skeptic_override_reason`, `skeptic_override_at`), append to `.eos-local/flight_recorder.jsonl` + `## History` + `## Comments`, and display transparently in `eos_proof.py` (never silently upgrading locked code PRs to cross-model verified).

### Pillar 4 — Human Fast-Delete / Trash + Proof-Certificate Hardening
1. **Instant reversible cleanup:** Deleting/trashing/dropping never triggers Skeptic QA. Wire 10-second **Undo** onto the Dashboard Trash/Archive toast (`showToast` action), enable quick `🗑` on unclaimed Inbox cards, add Dashboard `✅ Mark Done` + amber `Close Anyway (Human Override)` panel, and keep permanent `purge` human-only + 2-step.
2. **`P0` Agent-Trash & MCP Actor Scrubbing:** Restrict non-human `trash` of `done`/verified/`BUG`/audit cards (`eos_card_lifecycle.py` + `CardArchiveTrashGateMatrix.lean`), remove `allow_broken_refs` from MCP `eos_card_trash`/`eos_card_archive`, scrub reserved human actor names across MCP lifecycle tools, add `confirm_verified_delete` warning for humans trashing verified `done` cards, and log `trash`/`purge` to `.eos-local/flight_recorder.jsonl`.
3. **Proof cleanup & `eos_proof.py` hardening:** Clear `evidence_hashes`/`completed_by`/`skeptic_by`/`skeptic_override_*` on `done → dropped` (`epic.py:5611`), stop `eos_proof.py` from falsely failing PRs whose only card diff marks an unused card `dropped`, and fail closed when a card referenced in a multi-card PR title/body was trashed (`eos_proof.py:1966-1981`).

### Pillar 5 — `IDE-33` (Budget Reclaim Lifecycle), `IDE-34` (No Auto-Push Standard) & Discussion `#5` Polish
1. **`IDE-33`:** Auto-resolve deduplicated `[Budget Escalation]` Owner Inbox entry upon clean reclaim after budget raise (`epic.py`), add optional orchestrator tick watchdog for unclaimed raised-budget/unblocked cards while Autopilot is off, and document both + empty-chat/zero-token watcher hygiene in `docs/handbooks/FINOPS_AND_DEVICE_QUOTAS_HANDBOOK.md`.
2. **`IDE-34`:** Standardize 3-tier `push_policy` (`no_push` default, `push_on_release`, narrowed `push_on_complete`), fail closed on `push_on_release` in `eos_remote_transport.py` + `AutoPrGateMatrix.lean`, add `RL-10` contradiction linter in `eos_rules_lint.py`, add advisory `eos guard` warning on unapproved `git push`, and sync `instructions/EOS_AGENT_RULES.md` + `AGENTS.example.md` cleanly under CI context-budget ceilings.
3. **Discussion `#5` Polish:** Add idempotent `<!-- eos-latest-release:start/end -->` marker refresh in `.github/workflows/release.yml` (non-fatal fallback on 403) + `tests/test_release_workflow.py` coverage.

---

## 2. Canonical Formal & CI Verification Targets

- **Lean 4 (`leanprover/lean4:v4.14.0`, `0 sorry`, `0 axiom`):** Upgrade & verify `SkepticDoneGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, and `AutoPrGateMatrix.lean`.
- **AST CI Ratchets (`scripts/check_eos_invariants.py`):** Forbid bare `CARD_ID_RE.match` / `STAGES` checks outside config/defs; assert `eos_override_skeptic`/`eos_skip_skeptic` in `HUMAN_ONLY_ESCAPE_TOOLS`; assert `eos_local_streams.yaml` in `L0`; assert `eos_release` never accepts override args; stay comfortably under all context-budget ceilings (`EOS_AGENT_RULES.md <= 75,000 B`).
- **Release Playbook:** Execute `docs/RELEASE_PLAYBOOK.md` Gates 0–6 (including Cold Cross-Model `@verifier` PASS, Live Chrome `@2x` Visual QA EN/RTL/Mobile, full pytest, `formal.yml` on `v4.14.0`, green 5-job CI, tag `v1.9.4`, PyPI, Official MCP Registry, Discussion `#5`, and workstation upgrade).
