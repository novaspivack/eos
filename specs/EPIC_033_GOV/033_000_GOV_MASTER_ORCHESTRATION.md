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
3. **`$0` Wake-on-Release (`D-20261210-06`):** On `release`, `reclaim`, and `done` unblocking downstream `depends_on` cards, append compact metadata-only `card_freed` / `card_unblocked` events to `.eos-board/events.jsonl` (strictly separate from human/coordinator unread directives so `board read --unread` stays clean; `PRIV-06` privacy-safe) + `$0` `epic.py wait-card <ID>` and `epic.py board watch --wake-on-release` so parked agents wake instantaneously with zero LLM polling burn.
4. **Discussion `#5` Polish:** Add idempotent `<!-- eos-latest-release:start/end -->` marker refresh in `.github/workflows/release.yml` (non-fatal fallback on 403) + `tests/test_release_workflow.py` coverage.

---

## 2. Canonical Formal & CI Verification Targets

- **Lean 4 (`leanprover/lean4:v4.14.0`, `0 sorry`, `0 axiom`):** Upgrade & verify `SkepticDoneGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, and `AutoPrGateMatrix.lean`.
- **AST CI Ratchets (`scripts/check_eos_invariants.py`):** Forbid bare `CARD_ID_RE.match` / `STAGES` checks outside config/defs; assert `eos_override_skeptic`/`eos_skip_skeptic` in `HUMAN_ONLY_ESCAPE_TOOLS`; assert `eos_local_streams.yaml` in `L0`; assert `eos_release` never accepts override args; stay comfortably under all context-budget ceilings (`EOS_AGENT_RULES.md <= 75,000 B`).
- **Release Playbook:** Execute `docs/RELEASE_PLAYBOOK.md` Gates 0–6 (including Cold Cross-Model `@verifier` PASS, Live Chrome `@2x` Visual QA EN/RTL/Mobile, full pytest, `formal.yml` on `v4.14.0`, green 5-job CI, tag `v1.9.4`, PyPI, Official MCP Registry, Discussion `#5`, and workstation upgrade).

---

## 3. Additional Crucible Blueprints Folded into `v1.9.4` (`D-20261210-04`, `D-20261210-05`)

### Pillar 6 — Unified Optional Per-Task Model Router, OpenRouter, Ordered Fallback Chains & Autopilot Advisory (`IDE-29-B` + `IDE-31`)
1. **Pure-stdlib `framework/eos_llm_router.py` (`$0` default, decoupled from `IDE-28` Companion Node):**
   - 7 active `TASK_SURFACES` (`dashboard_chat`, `email_cos`, `inbox_triage`, `autopilot_reflex`, `headless_worker`, `cross_model_verifier`, `summarizer_and_digest`) + `companion_node` reserved for `v1.10.0`.
   - Unifies OpenRouter + all 11 providers from `eos_chat_store.PROVIDER_CATALOG` (deleting duplicated `_OPENAI_COMPAT_PROVIDER_DEFAULTS` & raw `urllib.request` in `eos_control.py`, fixing Mistral default drift, sending OpenRouter `HTTP-Referer`/`X-Title`/optional `data_collection: "deny"`, extracting token/cost usage across OpenAI-compat, Anthropic, and Gemini wire formats).
   - Config layering outside Git: built-in `$0` `local` -> `~/.eos/settings.json` (backward-compatible with legacy flat keys) -> primary-repo-resolved `0o600` `.eos-local/models.json` (`models.lock` strictly non-nested) -> env overrides -> trust-gated per-card `model_profile:` (`V19_CARD_SCHEMA`).
2. **Ordered Fallback Chains, Circuit Breaker, `MAX_TOKENS` Fail-Loud & Anti-Escalation:**
   - Max 5 hops, per-profile circuit breaker (3 consecutive transport/5xx/`429` failures -> `60s -> 180s -> 600s` cooldown).
   - **Anti-escalation cost guard:** Fallback hops with higher `cost_tier` (`zero < low < standard < frontier`) than primary are DENIED unless explicitly listed by the human in `fallbacks` AND `allow_fallback_cost_escalation: true` AND within USD caps.
   - **`MAX_TOKENS` fail-loud:** Truncation (`length` / `max_tokens` / `MAX_TOKENS`) immediately returns `LlmResult(ok=False, status="truncated_max_tokens", truncated=True)` — never silently parsed or masked.
3. **Security, SSRF, Secrets & FinOps Hard Caps:**
   - SSRF guard: loopback HTTP (`127.0.0.1`/`localhost`/`::1`, proxy bypass, redirects disabled) for Ollama/LM Studio; HTTPS-only + DNS private/metadata IP block + `_NoRedirectHandler` on POST + `4 MiB` response cap for cloud/custom endpoints; patch `eos_remote_transport.py:919` to strip `x-goog-api-key` on redirects.
   - Add Groq (`gsk_`), xAI (`xai-`), and OpenRouter (`sk-or-v1-`) to `eos_secret_patterns.py`; add `.eos-local/models.json` & `.eos-chat/settings.json` to `eos_privacy._PRIVATE_META_FILES`; register `framework/eos_llm_router.py` in `CORE_REQUIRED_EOS_FILES`, `REQUIRED_PACKAGED_RUNTIME_ASSETS`, `L0`/`CONSTITUTIONAL_IMMUTABLE_PATHS`, and `_V190_SANCTIONED_NETWORK_FILES`; lock `.eos-local/models.json` at `L4` & human-only walls.
   - Hard FinOps caps (`max_usd_per_day` monotonically tightened against Policy Studio `daily_cap_usd` + active autopilot reservations, `max_usd_per_card`, `max_tokens_per_call`) downgrade cleanly to `$0` deterministic mode + deduplicated Owner Inbox alert; record every call into `eos_finops` (`eos usage`) and add starter fallback pricing rates for DeepSeek/xAI/Groq/Mistral/GPT-4.1.
   - **OpenRouter-aware Cross-Model Verifier:** Unified `resolve_model_family()` parses underlying vendor (`openrouter:anthropic/claude-*` -> `anthropic_claude`; `openrouter/auto` -> `"unknown"` fail-closed) on **every hop** (primary + fallbacks).
   - **Untrusted card guard:** Quarantined/inbox cards cannot override `model_profile:`; `frontier` profiles default to `allow_card_override: false`.
4. **UX & `IDE-31` Touchpoints:** Unified 4-tab Settings modal (`General | Privacy | Streams | Models & AI`) with `Simple` + `Advanced` (Named Profiles, Per-Task Routing, Ordered Fallback Chains, 1-click `Test Connection`, `$0 Local-Only` / `Local-First 3-Tier` presets) across 14 locales + RTL; `IDE-31` advisory wired into `eos init` (zero-network 1-line tip), Dashboard Autopilot tab, and Policy Studio daily-cap hint; new `docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md`.
5. **Lean 4 `#59` `ModelRoutingBudgetGateMatrix.lean` (256 states, `v4.14.0`, `0 sorry`, `0 axiom`):** Proves `unconfigured_never_spends`, `cap_breach_downgrades_to_zero_cost`, `verifier_same_family_denied`, `unapproved_fallback_escalation_denied`, `max_tokens_never_silent_success`, `untrusted_card_override_denied`, and `allow_paid_call_iff`.

### Pillar 7 — Approved External Skill Catalog Discovery & Human-Gated SHA-256 Admission + Agent Skills `spec/` Interop (`IDE-23`)
1. **Zero-network core preserved:** `eos_skills.py` & `eos_methodologies.py` remain 100% offline; opt-in catalog discovery/fetch runs strictly through SSRF-guarded `eos_remote_transport.py` using GitHub Git Trees API (`api.github.com`) to inspect exact Git object modes (`100644` vs `120000`/`100755`/`160000`) before reading `SKILL.md`.
2. **Human-only L0 `skills.trusted_catalogs` (OFF by default, `allow_mandated_agent_constrained: false` per `D-20261210-05`):**
   - Monotonic tightening from `~/.eos/master_policy.yaml`; immutable 40-char Git commit SHAs only (never branches/tags); Markdown-only default (`allow_executable_sidecars: false`); fail-closed `64 KiB` / `1024 B` front-matter caps (never silent truncation).
3. **Mandatory OSI License Gate & Agent Skills `spec/` Interop:**
   - Per-skill `LICENSE*` strictly overrides repo-root `LICENSE`; cross-checks canonical OSI grant text (`MIT`, `Apache-2.0`, `BSD-*`, `ISC`, `CC0-1.0`) and unconditionally denies proprietary/source-available/non-commercial licenses.
   - Validate Agent Skills `spec/` frontmatter (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools` cross-checked against policy sandbox) and add `license: AGPL-3.0` to EOS's 15 bundled `SKILL.md`s.
4. **Hardened Trap Scanner & `origin`-Aware Verification:**
   - Close Unicode Variation-Selector smuggling (`\ufe00-\ufe0f`, `\U000e0100-\U000e01ef`) in both `eos_skills.py` and `eos_security.py`; unify Constitution Articles III–V patterns into `scan_skill_content()`; scan companion `scripts/`/`references/` files; add `eos_skill_admit_external`, `eos_skill_trusted_catalog_edit`, `eos_skill_waiver_decide_human` to `HUMAN_ONLY_ESCAPE_TOOLS`.
   - Dispatch `verify_admitted_skills()` & `DOC-17` on `origin: "external_catalog"` (re-verifying SHA-256, active catalog allowlist, license, and traps on every load — failing closed immediately on catalog revocation!).
   - Surface quarantined `EXTPROP-*` proposals inside existing **Audit → Governance** (hidden when unconfigured, 14 locales + RTL) with `[Approve Direct]` / `[Approve Constrained]` / `[Reject]` (CSRF + TOCTOU SHA-256).
5. **Lean 4 `#60` `ExternalSkillAdmissionGateMatrix.lean` (192 states, `v4.14.0`, `0 sorry`, `0 axiom`):** Proves `trap_or_constitution_violation_always_denied`, `unallowlisted_source_always_denied`, `unpinned_ref_always_denied`, `non_osi_license_always_denied`, `unapproved_agent_never_admits`, `mandated_agent_never_admits_direct`, and `mandated_agent_without_mandate_never_admits`.

### Pillar 8 — High-Leverage Ecosystem Interop & Stale Backlog Cleanup
1. **Wave-2 Transcript Retry-Loop Parser Parity (`EPIC_025_ECO/S2-01` remaining half) + `EPIC_026_AUT` Closeout:** Extend `_iter_transcript_records()` / `_extract_transcript_target()` / `_classify_transcript_result()` (`epic.py`) for `opencode`, `openhands`, `cline`, `roo`, and `goose` JSONL tails (`64 KiB` bounded) + `tests/test_eco_wave2_clients_and_transcripts.py`; flip stale `specs/EPIC_026_AUT/_eos/EPIC.md` (`0` open cards) to `status: complete`.
2. **Evaluator-Optimizer Blueprint, `$0` Contextual Recall & Pure-Stdlib Rubric Grader:** Add `framework/eos_templates/blueprints/evaluator-optimizer.yaml`; prepend `$0` deterministic `[kind · epic/card · status · section]` contextual headers inside public/private partitions in `framework/eos_recall.py`; add pure-stdlib declarative weighted rubric grader shared by `eos_bakeoff.py` and `eos_sim.py`.
3. **Zero-Trust `.claude/agents/*.md` Persona Importer:** Add `eos personas import <path.md>` (symlink-safe, `scan_skill_content()` trap-scan, hard-rejects `permissionMode: bypassPermissions`, maps `tools`/`disallowedTools` -> `can_edit_code` flagging `Bash` on read-only personas, binds `model:` directly to live `eos_llm_router` profiles).
4. **MCP `2025-06-18` Complete `ToolAnnotations`, `structuredContent` & Multi-MCP Guardrail:** Emit `title`, `idempotentHint`, and explicit `openWorldHint: false` on offline tools (`eos_mcp.py:8354`); emit `structuredContent` alongside backward-compatible `content[0].text` on `tools/call` for `protocolVersion >= "2025-06-18"`; add `check_mcp_sibling_configs` audit in `eos doctor`/`eos guard` warning when repo `.mcp.json` co-mounts root-write `filesystem`/`git` servers alongside `/freeze` or read-only personas.
