# 046_003_CHN — Vertical Starter Blueprints, Strategy Digest (`cns digest --strategy`) & v2.3.0 Polish

## 1. Five Opt-In Non-Engineering Vertical Starter Blueprints

### Goal
Make SwarmCNS immediately usable as a general-purpose multi-agent nervous system beyond software engineering, with **zero tax or clutter** on coding-only repositories.

### Built-In Blueprint Files (`framework/cns_templates/blueprints/*.yaml`)
Add 5 pure-YAML blueprints (zero executable keys, validated by `cns_blueprints.py` schema & AST checks) mapping `recommended_personas` strictly to **existing verified built-in personas** in `framework/cns_templates/personas/` (`program_manager`, `backlog_curator`, `researcher`, `domain_expert`, `requirements_analyst`, `backlog_decomposer`, `security_auditor`, `technical_writer`, `product_designer`):

| Slug | Audience / Vertical | Stream Presets (`stream_presets`, all `custom: true`) | Recommended Personas (Verified Built-In) | Starter Card DAG |
| :--- | :--- | :--- | :--- | :--- |
| `solo-founder` | Solo founder / indie builder | `roadmap` (`delivery_epic`), `inbox` (`standing_stream`), `launch-ops` (`delivery_epic`), `decisions` (`standing_stream`) | `program_manager`, `backlog_curator` | Project charter → Weekly inbox triage → Launch readiness checklist → Owner decision gate |
| `research-desk` | Research analyst / scientific lab | `literature` (`standing_stream`), `evidence` (`standing_stream`), `critique` (`delivery_epic`), `synthesis` (`delivery_epic`) | `researcher`, `domain_expert` | Source scoping → Claims & evidence ledger → Independent fact-check/critique gate → Synthesis brief |
| `agency-multi-client` | Agency / consultancy | `client-intake` (`standing_stream`, `visibility: local_private`), `deliverables` (`delivery_epic`), `approvals` (`standing_stream`) | `requirements_analyst`, `backlog_decomposer` | Client brief intake → Deliverable scoping → Quality review → Client approval gate |
| `operations-triage` | Ops / support / executive desk | `sop-library` (`standing_stream`), `triage-queue` (`standing_stream`), `escalations` (`standing_stream`), `sla-audit` (`delivery_epic`) | `backlog_curator`, `security_auditor` | SOP baseline → Routing & escalation rules → Recurring triage runbook → SLA audit gate |
| `growth-and-content` | Marketing / editorial / community | `editorial-calendar` (`standing_stream`), `campaigns` (`delivery_epic`), `community` (`standing_stream`), `review` (`delivery_epic`) | `technical_writer`, `product_designer` | Editorial brief → Draft & asset creation → Brand/fact review gate → Publish sign-off gate |

### Schema Extension & Safety Hardening in `framework/cns_blueprints.py` (100% Backwards-Compatible)
- Support optional top-level fields on blueprint YAML:
  - `category`: `"engineering"` (default when omitted) | `"vertical"` (enables `cns blueprint list --category vertical` filtering without cluttering coding defaults).
  - `stream_presets`: list of valid `streams.py` stream definitions (`id`, `label`, `kind`, `path`, `stream_kind`, `custom: true`, optional `visibility`).
  - `recommended_personas`: list of verified built-in persona slugs (wired into `_collect_persona_status()` so `--enable-personas` enables them cleanly, and validated by regression test confirming every slug exists in `framework/cns_templates/personas/`).
- **Critical `specs/` Auto-Discovery & `PRIV-06` Safety on `--apply-streams`:**
  - Every merged stream preset MUST set `custom: true` so `framework/streams.py:2506` (`has_primary_streams`) NEVER silently disables `specs/` epic auto-discovery!
  - Any preset with `visibility: local_private` (e.g., `client-intake`) routes strictly to gitignored `cns_local_streams.yaml` (never tracked `cns/cns_repo_config.yaml`).
  - Reject symlinked blueprint files (enabling `strict_symlinks` for blueprints) and symlinked `cns/cns_repo_config.yaml`, write atomically, never overwrite existing custom streams, never weaken existing stream visibility/quarantine, and never mutate `privacy.repo_posture`.
- `cns blueprint apply <name> --epic <epic> [--dry-run] [--apply-streams] [--enable-personas]`:
  - `--dry-run` previews planned cards, optional stream presets, and optional personas without writing to disk.
  - Default `apply` (without `--apply-streams`) creates starter DAG cards only — 100% zero-tax for coding repos.

---

## 2. Optional Daily Read-Only Strategy Digest & Executive Memory Rollup (`cns digest --strategy`)

### Goal
Provide a compact, bounded-token daily/weekly executive memory briefing that any agent (or the single Orchestrator chat) can read on Turn 1 to orient across active epics, recent decisions, blockers, open follow-ons, and Negative Memory — strictly **pull-based**, **`$0` deterministic by default**, and **`PRIV-06` privacy-safe**.

### Design (`framework/cns_digest.py`)
Add `build_strategy_digest(repo_root, *, days=1, max_lines=120, max_tokens=1500, exclude_private=True, summarize=False, write_path=None, now_epoch=None)`:

1. **Pull-Based Data Sources (Read-Only):**
   - Active epics & card progress counts (`_discover_epics()` hardened to require `(cns_dir / "EPIC.md").is_file()`)
   - Completed cards in the lookback window (`--days` uses `default=None` in `epic.py` so `--strategy` resolves to `1` and `--weekly` resolves to `7`, max `365`)
   - Recent `DECISIONS.md` rulings in window
   - Open blockers & awaiting-human cards
   - Open structured Follow-Ons (`framework/cns_followon.py`, respecting `exclude_private` and fencing untrusted text)
   - Negative Memory (`Prior Attempt Summary` + `cns_rewind` attempt lessons)
   - Active Chain status snapshot (`framework/cns_chain.py`, non-sensitive metadata only, respecting `exclude_private`)
2. **Hard Output Ceiling (Zero Context Bloat):**
   - `max_lines` (default `120`, clamped `20..500`) and `max_tokens` (default `1500`, deterministic `ceil(chars / 4)` estimator, clamped `200..8000`).
   - Deterministic priority truncation keeps section headers + highest-priority items (`Blockers & Decisions` → `Open Follow-Ons` → `Active Epics` → `Recent Decisions` → `Completed Cards` → `Negative Memory`) and appends a transparent `_[truncated to budget: N lines / ~M tokens]_` footer when capped.
3. **Strict `PRIV-06` Privacy Separation & Local-Only Mechanical Guard (NEVER Tracked on Public Repos):**
   - Add `"repo_private"` to `_PRIVATE_VISIBILITIES` in `framework/cns_digest.py:52` so `exclude_private=True` (default) strips `private`, `local_private`, AND `repo_private` content (plus `cns_secret_patterns.redact_secrets` and host-home scrubbing).
   - **Strictly local-only default `--write` target (mechanical public-leak prevention):**
     - `--write` ALWAYS defaults to gitignored `0o600` `<repo_root>/.cns-local/STRATEGY_BRIEF.md` (NEVER a tracked file like `specs/STRATEGY_BRIEF.md` or `<repo_root>/_cns/`).
     - On `public` or `private_may_publish` repositories (`cns_privacy.load_privacy_posture()`), passing `--out <path>` targeting ANY path outside `.cns-local/` / `.eos-local/` / `.cns-board/` / `internal/private/` is **mechanically refused (fail-closed `DigestValidationError`)** so strategy briefs, commercial thinking, enterprise plans, or CRM summaries can NEVER accidentally enter tracked Git.
     - Even on `private_team` / `local_only` repos, `--out` rejects symlinks, repo escapes, and `<repo_root>/_cns/` (which would poison repo-root epic discovery), and `--include-private` (`exclude_private=False`) ALWAYS forces gitignored `0o600` `.cns-local/STRATEGY_BRIEF.md`.
   - **Permanent CI/Privacy Ratchet:** Add `STRATEGY_BRIEF.md` to `_V190_NEVER_TRACKED_*` in `scripts/check_cns_invariants.py` and `.gitignore` so tracked strategy briefs fail CI automatically on `public` repos.
4. **Optional LLM Synthesis (`--summarize`):**
   - Lazily delegates to `cns_llm_router.route_llm_call(..., surface="summarizer_and_digest")` with `<untrusted_external>` fencing, falling back cleanly to `$0` deterministic output if unconfigured.
5. **CLI, Turn-1 Discovery & MCP Integration:**
   - CLI: `cns digest --strategy [--days 1] [--max-lines 120] [--max-tokens 1500] [--write] [--out <path>] [--include-private] [--summarize] [--json]`
   - Turn-1 discovery: optional 1-line note in `cns status` when local `.cns-local/STRATEGY_BRIEF.md` exists (never exposing its contents in public exports), plus a concise note in `instructions/AGENTS.example.md`.
   - Optional opt-in post-checkpoint config flag (`digest.auto_strategy_on_checkpoint: false` by default).
   - MCP: `cns_strategy_digest` (`read` tier — registered in `readonly`, `owner_readonly`, `cos`, `full`; NOT in `core` so `core` stays strictly at 20 tools; enforces `_resolve_mcp_exclude_private()`).

---

## 3. v2.3.0 Targeted Polish & CI Stability Fixes

1. **`framework/footers/portable.md:4`:** Replace legacy brand wording with `SwarmCNS` so newly installed and upgraded consuming repositories print clean SwarmCNS agent briefs.
2. **`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md:3` and `:189`:** Replace the two remaining legacy brand wording occurrences with `SwarmCNS`.
3. **`tests/test_v1101_perf_and_hook_fixes.py`:** Raise `FAST_SECONDS` from `3.0` to `8.0` so busy `macos-latest` GitHub Actions runners do not intermittently flake on the sub-threshold async doctor-notice latency assertion while still proving non-blocking behavior (versus the 30s blocked scan).
4. **Pre-existing hardening:** Require `(cns_dir / "EPIC.md").is_file()` in `framework/cns_digest.py::_discover_epics()`, add `"repo_private"` to `_PRIVATE_VISIBILITIES`, and enable `strict_symlinks` for blueprints in `framework/cns_blueprints.py`.
