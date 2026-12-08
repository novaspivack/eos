# 026_001_AUT — 4-Lens Crucible & Technical Specification: Opt-In `EOS Autopilot` (`eos dispatch`) & Mechanical Cross-Model Adversarial Verification (`Writer != Auditor`)

> **Origin:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-20.md` (`status: deferred`; remains `status: deferred` until Project Owner runs `epic.py promote` per `framework/eos_backlog.py:148-185`).
> **Baseline:** Grounded against `novaspivack/eos` at commit `84acbe2` (`EOS_VERSION = "1.3.1"` in `framework/eos_version.py:3`, plus `EPIC_020_GRD` privacy/dirty-diff/backlog-reconciliation/Devin code and `EPIC_021_PRF`–`EPIC_023_TOP` specs).
> **Release-Track Note:** Sibling `EPIC_020_GRD` ships separately on its own release track (`v1.3.1`/`v1.3.2`). `EPIC_026_AUT` (alongside `EPIC_021_PRF`–`EPIC_025_ECO`) targets a **future release AFTER `EPIC_020_GRD`** (version TBD, **NOT** bundled into `EPIC_020_GRD`).

---

## Executive Self-Assessment (Honest Ratings)

| Dimension | Score | Basis |
| :--- | :---: | :--- |
| **Technical Feasibility** | **7.5 / 10** | **Part A** (Core `Writer != Auditor` mechanical gate in `framework/eos_orchestrator.py` + `framework/epic.py`) is **9.5 / 10** feasible — ~250 LOC building directly on `skeptic_audit`, `DEFAULT_SKEPTIC_CONFIG`, `effective_policy`, and `SkepticDoneGateMatrix.lean`. **Part B** (`modules/autopilot/` `eos dispatch` headless CLI subprocess factory) is **6.5 / 10** due to external CLI flag drift across vendor tools (`claude`, `codex`, `gemini`, `opencode`, `devin`), consumer subscription `429` anti-abuse risks, real-time cost-accounting lag, self-reported model-family spoofing limits, and its hard dependency on `EPIC_024_WKT` native worktrees for parallel local execution. Splitting Part A from Part B raises overall phased delivery confidence dramatically. |
| **Viral Adoption Potential** | **9.5 / 10** | *"Never let the same model grade its own homework"* is an immediately memorable, universally relatable engineering meme for 2026 AI-assisted coding. Turning existing developer subscriptions (Claude + Gemini + Codex + OpenCode) into a zero-SaaS-tax, cross-model self-verifying factory — backed by `Verified by EOS` PR Proof Packets (`EPIC_021_PRF`) — has huge Show HN / X / Reddit viral leverage. |
| **Estimated Engineering Effort** | **`L` (Large) combined; `S` (Part A) + `M` (Part B)** | **7 scoped cards across 3 waves** (`S1-01` Part A Core Gate [`S`], `S1-02` Part B `modules/autopilot/` Engine [`M`], `S1-03` Opt-In Registry/Installer/Doctor [`S`], `S2-01` Lean 4 + TLA+ + AST Ratchets + Chaos Fuzz [`M`], `S2-02` Dashboard UI + 14-Lang i18n [`S-M`], `S3-01`..`S3-02` Docs/8-Lang Sync/Verification [`S-M`]). Total ~4–7 focused days for a parallel swarm, or **1–2 days** if Part A ships first in Wave A and Part B stages after `EPIC_024_WKT`. |

---

## Pillar 1 — What We Already Have (Exact Codebase Grounding)

Every claim below is verified directly against live repository files:

1. **Skeptic QA Engine & Lean 4 Proof Matrix (`framework/eos_orchestrator.py`, `framework/eos_config.py`, `framework/epic.py`, `formal/lean/`):**
   - `framework/eos_config.py:1609-1696` (`load_skeptic_config`, `validate_skeptic_config`) parses `skeptic:` / `orchestrator.skeptic:` with `enabled`, `auto_on_done`, `require_different_agent`, `require_evidence_files`, `preferred_model` (currently advisory string only), `reopen_on_defect`, `open_bug_on_defect`, `require_acceptance_section`, `require_test_run_record`, and `require_fresh_evidence`.
   - `framework/eos_orchestrator.py:148-159` defines `DEFAULT_SKEPTIC_CONFIG`; `351-378` defines `VALID_SKEPTIC_DONE_DECISIONS` and `evaluate_skeptic_done_gate()`, auto-exported by `scripts/export_eos_tables_to_lean.py` into `formal/lean/EOSFormal/SkepticDoneGateMatrix.lean:1-84` (all 32 finite states proved via `decide`, `0 sorry`).
   - `framework/eos_orchestrator.py:1170-1357` (`_audit_single_done_card`) enforces `require_different_agent` (`1185-1220`) by comparing `skeptic_by` against `completed_by`, `agent`, and `agent_ids_in_history(card)`, plus open dependency checks (`1223-1232`), `## Acceptance` / `## Remaining` checks (`1235-1279`), `verify-*.log` `Exit Code: 0` checks (`1295-1310`), and fresh hashed evidence (`1321-1343`).
   - `framework/epic.py:122,135,145` already declares `completed_by` and `reviewer_model` in `OPTIONAL_KEYS`, `NULLABLE_STR_KEYS`, and `FRONT_MATTER_ORDER`.
   - `framework/epic.py:3775-3860` (`_maybe_run_auto_skeptic_on_done`) and `5397-5403` (`release_card`) automatically run Skeptic QA when `status == "done"`, refusing `--skip-skeptic` fail-closed when `skeptic.auto_on_done` is locked in `upstream_locked_true`.
2. **Monotonic Policy Ceilings & Non-Delegable Root Human Escapes (`framework/eos_orchestrator.py`, `framework/eos_config.py`, `framework/eos_trust.py`):**
   - `framework/eos_config.py:1493-1540` (`load_master_policy`) reads `~/.eos/master_policy.yaml` (`EOS_MASTER_POLICY_PATH`).
   - `framework/eos_orchestrator.py:78-118` defines `AUTHORITY_LEVELS` and `_CANONICAL_HUMAN_ONLY_ESCAPES` (`accept_application`, `decline_application`, `team_kick`, `team_leave`, `trust_revoke`, `trust_approve`, `allow_unsandboxed`, `override_quota`, `sandbox_shell`, `sandbox_run`, `destructive_delete*`, `external_spend*`, `external_deploy*`); `268-348` (`is_root_human_escape`, `evaluate_orchestrator_authority_gate`) pins human escapes to `escalate_and_wait` / `deny_human_only`.
   - `framework/eos_orchestrator.py:442-827` (`effective_policy`) implements monotonic `Master -> Parent -> Project` inheritance, including `locked_true` for `skeptic.*` (`685-773`) and `circuit_breaker.*` (`621-683`), plus `orchestrator_tick` (`1901-2338`) for watchdog evaluation, circuit breakers, and budget alerts (`2231-2261`).
   - `framework/eos_trust.py:248-297` defines `DangerousCardError` (`--allow-protected-paths`, `--allow-high-risk`) and `SandboxRequiredError` (`--opt-out-sandbox --ack-host-risk`), requiring interactive human approval (`eos trust approve`, `eos trust allow-unsandboxed`).
3. **Ready Queue, Atomic Claim/Release, Transcript Retry-Loop Detector, Budgets & Device Quotas (`framework/epic.py`, `framework/eos_device.py`):**
   - `framework/epic.py:1787-1819` (`ready_cards`) and `9596-9600,12525-12627` (`epic.py ready --json`) emit deterministic priority-sorted ready cards with `queue_rev`, `fits_local`, and `capacity_warnings`.
   - `framework/epic.py:4457-4600` (`claim_card`) acquires `flock`, checks `claim_epoch` and `expected_queue_rev`, enforces `owns_paths` overlaps, records `session_tool` / `session_id` / `owner_pid`, and resolves linked worktrees via `--git-common-dir`.
   - `framework/epic.py:5822-5916` (`detect_transcript_retry_loop`) inspects the bounded 64 KB tail of `.jsonl`/`.ndjson` transcripts (`_local_transcript_candidates` at `5429-5465` covering Antigravity, `~/.claude/projects`, `~/.codex/sessions`), and `5937-6350` (`assess_card_liveness`, `reclaim_card`) implements 4-signal stall detection + `reclaim.retry_loop_threshold` (`framework/eos_config.py:1393`).
   - `framework/epic.py:718-889` (`run_card_verification`) runs commands without `shell=True` and writes SHA-256-hashable `verify-<CARD_ID>.log` receipts (`Card:`, `Epic:`, `Agent:`, `Git HEAD:`, `Status:`, `Exit Code:`).
   - `framework/eos_device.py:56-85` (`max_concurrent_agents`, `max_daily_tokens`, `max_daily_cost_usd`, `max_tokens_per_card`, `max_cost_usd_per_card`, `max_wall_minutes_per_card`), `926-977` (`record_usage_event` into `.eos-local/usage_ledger.json` `0o600`), `1018-1050` (`check_contribution_quotas`), and `1215-1380` (`evaluate_card_budget`, `check_card_budget`).
4. **Opt-In Module System & Static Invariant Ratchets (`framework/eos_config.py`, `modules/`, `scripts/`):**
   - `framework/eos_config.py:408` defines `KNOWN_MODULES: tuple[str, ...] = ("theory", "lean", "experiments", "releases", "ops", "github_bridge", "trackers")`; `415-589` loads `<eos>/modules/<name>/hooks.py` ONLY when listed in `modules:`, and under `EOS_TRUSTED_RUNTIME=1` verifies SHA-256 digests against `OFFICIAL_MANIFEST.json` / `EOS_MANIFEST.json`.
   - `modules/README.md:156-188` and `modules/experiments/hooks.py:1-37` / `modules/github_bridge/hooks.py:1-36` define the module contract (`CARD_SCHEMA`, `EXTRA_STAGES`, `validate`, `register_cli`, `site_snapshot`).
   - `scripts/check_eos_invariants.py:181-324` AST-enforces zero `framework/ -> modules/` imports and zero cross-module `modules/A -> modules/B` imports; `326-436` bans `shell=True`, `eval`, `exec`, `os.system`, `os.popen`; `438-486` forbids nested `epic_lock` + `board_lock`; `1194-1318` dynamically verifies all `KNOWN_MODULES` have `modules.<name>` keys across all 14 locales in `framework/site_assets/i18n/locales.json`.

### Exact Gaps Today

| Gap ID | What Is Missing or Weak Today | Exact Location |
| :--- | :--- | :--- |
| **GAP-01** | `require_different_agent` checks string equality (`auditor.lower() == w.lower()`) — two different agent IDs running on the **same model family** (e.g. `claude-dev-1` and `claude-reviewer-2`) pass Skeptic QA unchecked, and `preferred_model` is advisory only. | `framework/eos_orchestrator.py:1185-1220`, `framework/eos_config.py:1609-1662` |
| **GAP-02** | **No canonical model-family fields or normalization** (`writer_model_family`, `writer_tool`, `auditor_model_family`, `auditor_tool`, `cross_model_attestation`) on card frontmatter, `claim`/`release`, or `verify-*.log`; and `release_card()` defaults `skeptic_by` to `rel_agent` (`epic.py:5401`) when omitted. | `framework/epic.py:120-150,4457-4481,5264-5404`, `framework/eos_orchestrator.py:1170-1220` |
| **GAP-03** | **No formal cross-model audit matrix** in `eos_orchestrator.py` or Lean 4 (`CrossModelAuditGateMatrix.lean`) and no `Master Policy` monotonic lock-in for `require_different_model_family`. | `framework/eos_orchestrator.py:351-378,685-773` |
| **GAP-04** | **No opt-in `modules/autopilot/` (`eos dispatch`) headless runner loop** — `autopilot` is not in `KNOWN_MODULES`, `MODULE_POINTERS`, or `i18n/*.json`; there is no declarative CLI runner registry, process-group watchdog, `429` anti-abuse backoff, or automatic `eos rewind` Negative Memory loop. | `framework/eos_config.py:408`, `scripts/install.py:56-66`, `modules/` |
| **GAP-05** | **Worktrees are disabled in default EOS config (`worktree.enabled: false`)** — parallel local CLI dispatchers without `EPIC_024_WKT` (`eos_worktree.py`) would stomp each other's `.git/index` and working tree. | `framework/eos_repo_config.yaml:8-11`, `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-18.md:45-48` |

---

## 4-Lens Crucible Analysis (Architecture + Red-Team Security + Developer UX + Go-To-Market)

### Lens 1 — Architecture & Systems (Including Part A vs. Part B Split Evaluation)

**Critical Architectural Decision — Split Part A (Core Gate) from Part B (Opt-In Dispatcher):**
Putting headless CLI subprocess orchestration into core `framework/` would violate EOS's core design promise (lightweight, zero-bloat Git/Markdown coordination) and couple every repo to volatile external CLI flags. Conversely, gating `Writer != Auditor` inside a purely optional module would mean teams running Antigravity + Claude Code manually or via `EPIC_021_PRF` CI checks don't get mechanical cross-model verification out of the box.

Therefore, `EPIC_026_AUT` cleanly separates:
- **Part A — Core Cross-Model `Writer != Auditor` Gate (`framework/`):** ~250 LOC of pure stdlib + `PyYAML` policy logic inside `framework/eos_orchestrator.py`, `framework/eos_config.py`, `framework/epic.py`, and `framework/eos_mcp.py`. Works **today with zero worktree dependency**, zero subprocess spawning, and immediate integration with `EPIC_021_PRF` Proof Packets and `EPIC_023_TOP` FinOps leaderboards.
- **Part B — Opt-In `EOS Autopilot` Factory (`modules/autopilot/`, `--with-module autopilot`):** Strictly dormant by default, isolated behind `KNOWN_MODULES` with zero `framework/ -> modules/` imports (`check_eos_invariants.py`). Acts as a **thin mechanical dispatcher** over existing EOS primitives (`ready --json`, `claim`, `verify`, `release`, `reclaim`, `orchestrator skeptic`, `board pause`, `eos_device` budgets, and `EPIC_024_WKT` worktrees/`eos rewind`). Parallel local dispatch (`max_concurrent_agents > 1`) is **hard-gated on `EPIC_024_WKT`**; without isolated per-card worktrees, Part B allows only `max_concurrent_agents == 1` (sequential) or `--dry-run`.

### Lens 2 — Red-Team Security & Hidden Technical Landmines (Defensive Analysis Only)

Here is the unvarnished engineering reality on every hard landmine:

1. **Landmine 1 — Self-Reported Model-Family Spoofing (The Attestation Ceiling):**
   - *Reality check:* In a zero-network, zero-API-key local CLI, `epic.py` cannot intercept TLS traffic to Anthropic/Google/OpenAI to cryptographically prove which weights generated a patch. Any script *could* pass `--writer-model-family gemini` while running Claude behind a custom proxy.
   - *Defensive mitigations (3 layers + honest labeling):*
     1. **Canonical Normalization (`normalize_model_family`):** Collapse aliases (`claude-sonnet-4-5`, `anthropic/claude-opus-4` -> `anthropic_claude`; `gemini-2.5-pro`, `antigravity-neon` -> `google_gemini`; `gpt-5-codex`, `o3`, `codex` -> `openai`; `grok-4` -> `xai_grok`; `deepseek-*`, `qwen-*`, `llama-*` -> `open_weights`; unrecognized -> `unknown`). Prevents superficial string bypasses (`claude-3.7` vs `claude-4`). Fail closed on `unknown` when `require_different_model_family: true` (unless `allow_unknown_model_family: true` is explicitly configured).
     2. **Local Provenance Corroboration (`attestation_conflict`):** Cross-check declared family against locally observed `session_tool`, transcript path (`.claude/projects/` vs `.gemini/antigravity/` vs `.codex/sessions/`), and `modules/autopilot/` runner spec. If `session_tool == "claude-code"` claims `google_gemini` (without a declared custom proxy override), `evaluate_cross_model_audit_gate()` fails closed with `deny_attestation_conflict`.
     3. **Dispatcher-Observed vs. Self-Reported Attribution:** Record `cross_model_attestation: "dispatcher_observed" | "transcript_corroborated" | "self_reported"` in card metadata and `EPIC_021_PRF` Proof Packets so human PR reviewers see honestly *how strong* the cross-model guarantee is.

2. **Landmine 2 — Subprocess CLI Fragility, Interactive Prompt Hangs & Consumer Auth/ToS Anti-Abuse Risk:**
   - *Reality check:* External CLIs (`claude -p`, `codex exec`, `gemini`, `opencode run`, `devin`) evolve flags rapidly, block indefinitely on interactive permission/trust/login prompts if stdin isn't closed, leak zombie child processes on `SIGINT`/timeout, and can trigger **account suspension / anti-abuse flags** if a dispatcher tight-loops on `429 RESOURCE_EXHAUSTED` against consumer subscriptions!
   - *Defensive mitigations:*
     - **User-Owned Declarative Runner Registry (`.eos-local/autopilot.yaml`):** Never hardcode brittle vendor flags in `framework/`. `modules/autopilot/runners.py` provides starter `argv` templates (strictly list-form, zero `shell=True`, `{prompt_file}` / `{worktree}` / `{card_id}` placeholders only) that the user inspects and enables locally, validated by `epic.py autopilot doctor` (`which <bin>`, `--version`, non-interactive flag check).
     - **Non-Interactive Hardening & Process-Group Watchdog:** Spawn every child with `stdin=subprocess.DEVNULL`, `start_new_session=True` (POSIX process group isolation), scrubbed environment allowlist (never inheriting unrelated cloud/API secrets unless explicitly declared in runner `pass_env`), and `.eos-local/autopilot_pids.json` (`0o600`) tracking. On `SIGINT`/`SIGTERM`, timeout, `board pause`, or retry-loop trip: `os.killpg(pgid, SIGTERM)` -> 5s grace -> `os.killpg(pgid, SIGKILL)`.
     - **`429` / Quota / Auth Circuit Breaker (Zero Retry Storms):** Watchdog scans bounded stderr/stdout tails for `429`, `RESOURCE_EXHAUSTED`, `rate_limit`, `quota`, or auth/login prompts. On first hit: immediately halt that runner, apply exponential backoff (`cooldown_seconds`, default `300s`, max 1 retry or `0` retries for auth failures), trip `circuit_breaker` / `board pause` on consecutive hits, and escalate to Owner Inbox — **never** tight-loop consumer subscription endpoints.

3. **Landmine 3 — Runaway Cost & Compute Burn When Accounting Lags Execution:**
   - *Reality check:* `eos_device.evaluate_card_budget()` (`framework/eos_device.py:1215`) only knows tokens/USD recorded in `.eos-local/usage_ledger.json`. If a subprocess runs unchecked for 40 minutes and only logs usage on exit, per-card cost caps arrive too late.
   - *Defensive mitigations:*
     - Enforce **hard wall-clock timeout** (`max_wall_minutes` from `card.budget:` or `autopilot.default_max_wall_minutes`, default `25m`) inside the watchdog loop (checked every `5s`), killing the process group immediately on expiry.
     - Run **incremental mid-flight polling** every `5–10s`: check `detect_transcript_retry_loop()` (`reclaim.retry_loop_threshold`, `framework/epic.py:5822`), read incremental token estimates via `EPIC_023_TOP` `eos_finops_parsers` (when available) + `evaluate_card_budget()`, and check `eos_board.get_control_state()` (`paused`) so a human clicking Pause in `eos top` or the Dashboard halts running child processes within `<= 5s`.

4. **Landmine 4 — Parallel Git Corruption Without `EPIC_024_WKT`:**
   - *Reality check:* Running 2 local agents in one repo checkout corrupts `.git/index` and produces interleaved dirty diffs.
   - *Defensive mitigation:* `evaluate_autopilot_dispatch_gate()` checks `worktree_ready`. When `max_concurrent_agents > 1`, dispatch **refuses** unless `EPIC_024_WKT` (`eos_worktree`) provides an isolated per-card worktree outside `repo_root`. Pre-`EPIC_024_WKT`, `eos dispatch` runs strictly sequentially (`max_concurrent_agents: 1`) or `--dry-run`.

5. **Landmine 5 — Autonomous Escalation / Human-Escape / Merge Bypass:**
   - *Reality check:* An autonomous factory must never auto-approve untrusted peer cards (`DangerousCardError`), opt out of sandboxes (`SandboxRequiredError`), override quotas (`--override-quota`), bypass `require_different_model_family` (`--skip-cross-model`), or push/force-merge directly to `main`.
   - *Defensive mitigation:* AST ratchets in `scripts/check_eos_invariants.py` statically forbid `modules/autopilot/` from passing any human-only flag or running `git push` / `git merge` into protected branches. Peer cards lacking human consent are skipped at dispatch time and surfaced in Owner Inbox. Completed cards produce `EPIC_021_PRF` Proof Packets for **human** review/merge.

### Lens 3 — Developer UX & Virality
- **Zero-Friction Part A (`3` lines in `eos_repo_config.yaml`):**
  ```yaml
  skeptic:
    auto_on_done: true
    require_different_agent: true
    require_different_model_family: true
  ```
- **Stage-to-Model Routing (`S1` fast/cheap writer -> cold frontier `Auditor`):**
  Configure `modules/autopilot/` once in `.eos-local/autopilot.yaml` (e.g., `writer: codex` or `claude-sonnet`, `auditor: gemini-pro` or `codex`), run `eos dispatch --epic specs/EPIC_001_APP --dry-run` to preview the exact `argv`, worktrees, and cost ceilings, then run `eos dispatch` beside `eos top` (`EPIC_023_TOP`).
- **Negative Memory Self-Healing:** When an agent stalls (`retry_loop_threshold` hit) or fails cold cross-model Skeptic QA, `eos rewind` (`EPIC_024_WKT`) records a redacted `## Prior Attempt Summary (Do Not Repeat)` and `eos dispatch` can route the retry to an alternate configured runner or escalate after `max_attempts` (default `2`).

### Lens 4 — Go-To-Market & Distribution
- Lead with the **Cross-Model Verification Guarantee** (*"Never let the same model grade its own homework"*) and **Zero-SaaS-Tax Local Factory** (orchestrate subscriptions you already pay for — no extra cloud markup).
- Pair every autopilot-completed branch with an `EPIC_021_PRF` `Verified by EOS` PR Proof Packet showing `Writer: anthropic_claude | Auditor: google_gemini | Verdict: PASS`.

---

## Pillar 2 — What It Would Take to Build It

### Exact Files to Create / Modify

| Card | Files Owned | Purpose |
| :--- | :--- | :--- |
| **`S1-01`** *(Part A — Core)* | `framework/eos_orchestrator.py`, `framework/eos_config.py`, `framework/epic.py`, `framework/eos_mcp.py`, `tests/test_cross_model_audit_gate.py` *(new)* | `normalize_model_family()`, `evaluate_cross_model_audit_gate()` (128 states), `skeptic.require_different_model_family` + `allow_unknown_model_family` + `enforce_cross_model_attestation` + Master Policy `locked_true`, card fields (`writer_model_family`, `writer_tool`, `auditor_model_family`, `auditor_tool`, `cross_model_attestation`), `claim`/`release`/`orchestrator skeptic` CLI + `eos_claim`/`eos_release` MCP wiring, unit tests. |
| **`S1-02`** *(Part B — Module)* | `modules/autopilot/__init__.py`, `modules/autopilot/hooks.py`, `modules/autopilot/runners.py`, `modules/autopilot/watchdog.py`, `modules/autopilot/autopilot.py`, `modules/autopilot/AUTOPILOT_RULES.md`, `tests/test_autopilot_dispatch.py` *(new)* | Pure `evaluate_autopilot_dispatch_gate()` (64 states), declarative `.eos-local/autopilot.yaml` runner registry (`claude`, `codex`, `opencode`, `gemini`, `openhands`, `devin` — zero `shell=True`, zero HTTP SDKs), process-group watchdog (`SIGINT`/`429` backoff/budget/retry-loop/`board pause` kill), cold cross-model auditor dispatch + `eos rewind` hook, synthetic multi-runner simulation tests. |
| **`S1-03`** *(Wiring & Doctor)* | `framework/eos_config.py` (`KNOWN_MODULES`), `framework/eos_doctor.py`, `scripts/install.py`, `scripts/install_global.py`, `framework/site_assets/i18n/*.json` (base `modules.autopilot` key across 14 locales), `tests/test_security_seams.py`, `tests/test_autopilot_cli_doctor.py` *(new)* | Register `"autopilot"` in `KNOWN_MODULES` + `MODULE_POINTERS`, add `DOC-16` (reserved cleanly after `DOC-13`=`021_PRF`, `DOC-14`=`022_ONB`, `DOC-15`=`023_TOP`) autopilot runner/config/trust probe, add `modules.autopilot` key across all 14 locales so `check_dashboard_i18n_parity()` stays green, packaging & CLI smoke tests. |
| **`S2-01`** *(Formal + Ratchets)* | `scripts/export_eos_tables_to_lean.py`, `formal/lean/EOSFormal/CrossModelAuditGateMatrix.lean` *(new)*, `formal/lean/EOSFormal/AutopilotDispatchGateMatrix.lean` *(new)*, `formal/lean/EOSFormal.lean`, `formal/tla/EOSAutopilotDispatch.tla` *(new)*, `formal/tla/EOSAutopilotDispatch_Fixed.cfg` *(new)*, `formal/tla/EOSAutopilotDispatch_Buggy.cfg` *(new)*, `scripts/check_eos_invariants.py`, `tests/test_autopilot_chaos_fuzz.py` *(new)* | Export `evaluate_cross_model_audit_gate()` (128 states) & `evaluate_autopilot_dispatch_gate()` (64 states) to zero-`sorry` Lean 4 `decide` modules, model dispatcher concurrency/pause/epoch/watchdog in TLA+, add AST ratchets (`modules/autopilot/` zero network/LLM SDKs, zero `shell=True`, zero autonomous human-escape flags, zero auto-push), seeded chaos fuzzing. |
| **`S2-02`** *(Dashboard + 14-Lang i18n)* | `framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/{index.html,app.js,styles.css,i18n/*.json}`, `tests/test_dashboard_autopilot.py` *(new)* | Cross-Model Audit badge (`Writer != Auditor`) on card detail/Kanban + read-only `Autopilot` module panel (`site_snapshot`: active PIDs, runner health, `429` cooldowns, rewind count, 1-click CLI command copy), 100% localized across all 14 locales in `locales.json` + RTL safety (`ar`, `he`), local Assistant Knowledge coverage. |
| **`S3-01`** *(Docs & Cookbook)* | `modules/README.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `docs/handbooks/`, `examples/integrations/autopilot-factory.md` *(new)*, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `SECURITY.md`, `tests/test_readme_and_quickstart.py` | Authoritative Autopilot & Cross-Model Verification handbook + multi-subscription cookbook, update `modules/README.md`, `SECURITY.md`, Assistant Knowledge, README/QUICKSTART, and CLI link tests. |
| **`S3-02`** *(i18n Sync & Gate)* | `docs/i18n/*`, `docs/VERIFICATION.md` | Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files to exact canonical SHA-256 parity, live Chrome `@2x` visual QA (incl. RTL), cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), full verification suite, and record results in `docs/VERIFICATION.md`. |

### Formal Verification Kernels

#### 1. `evaluate_cross_model_audit_gate()` (`framework/eos_orchestrator.py` -> `CrossModelAuditGateMatrix.lean`, 128 states)

```python
CROSS_MODEL_AUDIT_DECISIONS: tuple[str, ...] = (
    "bypass_disabled",
    "deny_skip_locked",
    "allow_audited_skip",
    "deny_missing_metadata",
    "deny_attestation_conflict",
    "deny_same_model_family",
    "pass_cross_model",
)

def evaluate_cross_model_audit_gate(
    require_cross_model: bool,
    upstream_locked: bool,
    skip_requested: bool,
    has_writer_family: bool,
    has_auditor_family: bool,
    same_family: bool,
    attestation_conflict: bool,
) -> str:
    if not require_cross_model:
        return "bypass_disabled"
    if skip_requested:
        return "deny_skip_locked" if upstream_locked else "allow_audited_skip"
    if not has_writer_family or not has_auditor_family:
        return "deny_missing_metadata"
    if attestation_conflict:
        return "deny_attestation_conflict"
    if same_family:
        return "deny_same_model_family"
    return "pass_cross_model"
```

Required Lean 4 `decide` theorems (`0 sorry`, `0 axiom`):
1. `disabled_bypasses`: `require_cross_model = false -> result = .bypass_disabled`.
2. `upstream_locked_blocks_skip`: `require_cross_model = true -> upstream_locked = true -> skip_requested = true -> result = .deny_skip_locked`.
3. `missing_metadata_fails_closed`: `require_cross_model = true -> skip = false -> (!has_writer || !has_auditor) -> result = .deny_missing_metadata`.
4. `attestation_conflict_fails_closed`: `require_cross_model = true -> skip = false -> has_writer -> has_auditor -> conflict = true -> result = .deny_attestation_conflict`.
5. `same_family_always_denied`: `require_cross_model = true -> skip = false -> has_writer -> has_auditor -> conflict = false -> same_family = true -> result = .deny_same_model_family`.
6. `pass_iff_distinct_known_consistent_unskipped`: exact biconditional characterizing `.pass_cross_model`.

#### 2. `evaluate_autopilot_dispatch_gate()` (`modules/autopilot/autopilot.py` -> `AutopilotDispatchGateMatrix.lean`, 64 states)

Inputs: `(autopilot_enabled, board_paused, quota_and_budget_ok, worktree_ready, runner_configured, requires_human_escape)` -> returns one of `("deny_disabled", "deny_board_paused", "deny_human_escape_card", "deny_quota_or_budget", "deny_worktree_required", "deny_runner_unconfigured", "allow_dispatch")`. Proves `board_paused`, `requires_human_escape`, `not quota_and_budget_ok`, `not worktree_ready`, or `not runner_configured` can NEVER return `.allow_dispatch`.

#### 3. TLA+ Model (`formal/tla/EOSAutopilotDispatch.tla` + `_Fixed.cfg` / `_Buggy.cfg`)

Models bounded concurrent dispatcher ticks, `max_concurrent_agents` slots, `board_paused` kill signal, `claim_epoch` CAS fencing, watchdog timeout/retry-loop `killpg` + `reclaim`/`rewind`, and writer-to-cold-auditor handoff. Verifies:
- `InvNoOverConcurrency` (`activeWorkers <= MaxConcurrentAgents`)
- `InvPauseHaltsNewDispatch` (`paused => no new spawn`)
- `InvEpochFencesZombieRunner` (old-epoch runner cannot write `done`)
- `InvWriterNeqAuditor` (`verified_done => writerFamily /= auditorFamily`)
- `InvNoOrphanSubprocess` (reclaimed/rewound card has no live child PID)
And `_Buggy.cfg` (`AllowBuggyRace = TRUE`, skipping `claimEpoch` or `board_paused` check) triggers a deterministic TLC invariant violation.

---

## Pillar 3 — How We'd Make It Work (End-to-End Architecture)

### 1. Part A — Canonical Model-Family Normalization & Skeptic Enforcement (`framework/`)
- **Card & CLI Metadata:**
  - `epic.py claim <ID> --agent <A> [--session-tool <T>] [--model-family <M>]` records `writer_model_family` (normalized via `normalize_model_family()`) and `writer_tool` in card frontmatter (append-safe `writers_history` or `writer_model_family` updated per active implementation attempt).
  - `epic.py release <ID> --status done --agent <A> --skeptic-by <AUD> [--auditor-model-family <AM>] [--auditor-tool <AT>]` and `epic.py orchestrator skeptic --by <AUD> --auditor-model-family <AM>` pass auditor family into `_audit_single_done_card()`.
  - **Crucial fix to `release_card()` (`framework/epic.py:5401`):** When `skeptic.require_different_model_family` is `True` and `--skeptic-by` is omitted, do **not** silently fall back `skeptic_by = rel_agent`; either require explicit `--skeptic-by` + `--auditor-model-family` (so cold auditor signs off via `epic.py orchestrator skeptic` or `--skeptic-by` on release) or transition cleanly to `pending_audit` / reopen fail-closed!
- **Master Policy Ceiling (`framework/eos_orchestrator.py:685-773`):**
  - Add `"require_different_model_family"`, `"enforce_cross_model_attestation"` to `_SKEPTIC_KEYS` and `_SKEPTIC_TOGGLE_KEYS` so `~/.eos/master_policy.yaml` can lock `Writer != Auditor` repo-wide and project configs cannot relax it.
- **Provenance Corroboration:**
  - Compare declared `writer_model_family` / `auditor_model_family` against observed `session_tool` (e.g., `claude-code` -> `anthropic_claude`, `codex` -> `openai`, `gemini-cli` -> `google_gemini`, `antigravity` -> multi-model allowed when `--model` / transcript metadata matches, `opencode` -> configurable per model string). Mismatches without an explicit local override flag `attestation_conflict = True`.

### 2. Part B — Opt-In `modules/autopilot/` Dispatcher (`eos dispatch`)
- **Strict Isolation & Pure Stdlib + `PyYAML`:**
  - Registered in `KNOWN_MODULES` only when explicitly installed via `scripts/install.py --with-module autopilot` and enabled via `modules: [autopilot]` in `eos_repo_config.yaml`.
  - Zero network/LLM SDK imports (`urllib`, `http`, `socket`, `requests`, `httpx`, `anthropic`, `openai`, `google.genai` are AST-banned in `modules/autopilot/`).
- **Declarative Runner Config (`.eos-local/autopilot.yaml`, mode `0o600`, gitignored):**
  ```yaml
  version: 1
  max_concurrent_agents: 2   # requires EPIC_024_WKT worktrees when > 1
  default_max_wall_minutes: 25
  rate_limit_cooldown_seconds: 300
  max_attempts_per_card: 2
  runners:
    writer-claude:
      tool: claude-code
      model_family: anthropic_claude
      argv: ["claude", "-p", "{prompt}", "--output-format", "stream-json"]
      worktree_cwd: true
    auditor-gemini:
      tool: gemini-cli
      model_family: google_gemini
      argv: ["gemini", "-p", "{prompt}"]
      worktree_cwd: true
  routing:
    default_writer: writer-claude
    default_auditor: auditor-gemini
    by_stage:
      S1: { writer: writer-claude, auditor: auditor-gemini }
      S2: { writer: writer-claude, auditor: auditor-gemini }
  ```
- **Deterministic Execution Tick (`epic.py autopilot run` / `epic.py dispatch`):**
  1. **Pre-Flight Gate:** Run `evaluate_autopilot_dispatch_gate()`. Verify board is not paused (`eos_board.get_control_state()`), `check_contribution_quotas()` passes, `worktree_ready` holds (if `max_concurrent_agents > 1`), and configured runners pass binary check (`shutil.which`).
  2. **Select Ready Cards:** Call `epic.py ready --fit-local --json`. Skip any card requiring human consent (`DangerousCardError`, `SandboxRequiredError`, `awaiting: owner`, or `visibility: private` if target runner is marked `cloud: true` without explicit allow).
  3. **Spawn Worktree + Claim:** Request isolated worktree via `EPIC_024_WKT` (`eos_worktree`), run `epic.py claim <ID> --agent autopilot-<runner> --worktree <wt> --branch <br> --model-family <fam> --owner-pid <pid> --queue-rev <qrev>`.
  4. **Supervised Subprocess Execution (`watchdog.py`):** Launch `subprocess.Popen(argv, cwd=wt, stdin=subprocess.DEVNULL, start_new_session=True, shell=False, env=scrubbed_env)`. Poll every `5s`:
     - Check `board pause` / emergency stop -> `killpg`.
     - Check `evaluate_card_budget()` wall-clock & incremental usage -> `killpg` + escalate.
     - Check `detect_transcript_retry_loop()` (`reclaim.retry_loop_threshold`) -> `killpg` + `eos rewind` Negative Memory.
     - Scan bounded stderr tail for `429` / auth prompt -> `killpg` + runner cooldown (no retry storm).
  5. **Verify + Cold Cross-Model Auditor Pass:**
     - Run `epic.py verify <ID> -- <test_cmd>` inside the card's worktree.
     - Select an auditor runner with **`auditor.model_family != writer.model_family`** (fail closed if no distinct-family runner is configured!).
     - Spawn cold auditor subprocess with read-only review prompt (card Acceptance, `git diff`, `verify-*.log` SHA-256) and instruct it to run `epic.py orchestrator skeptic` / `epic.py release <ID> --status done --skeptic-by autopilot-<auditor> --auditor-model-family <fam>`.
     - On defect -> reopen card + optionally run `eos rewind` (`Negative Memory`) before retry `attempt 2` (or escalate to Owner Inbox after `max_attempts_per_card`).
     - On clean `PASS` -> generate `EPIC_021_PRF` Proof Packet (`epic.py gh check-pr --cards <ID> --require-cross-model`) and notify human maintainer that the branch is ready to review/merge. **Never run `git push` or `git merge` into protected branches autonomously.**

### 3. Cross-Epic Seam Map (`EPIC_020_GRD` through `EPIC_026_AUT`)

| Neighbor Epic | Seam Direction | Exact Interface Contract |
| :--- | :--- | :--- |
| **`EPIC_020_GRD`** (`v1.3.1`/`v1.3.2`, separate prior release) | Consumes | Enforces `eos_privacy` (`visibility: private` cards never sent to external cloud runners without opt-in), `eos_diff` secret-redacted diffs in Negative Memory/auditor prompts, and `eos_trust` human-only consent gates (never auto-approving `DangerousCardError`). |
| **`EPIC_021_PRF`** (`IDE-15`, Proof Packets) | Produces for | Part A populates `writer_model_family`, `auditor_model_family`, and `cross_model_attestation` consumed by `framework/eos_proof.py::evaluate_pr_proof_gate()`; Part B emits ready-to-merge PR Proof Packets instead of auto-pushing. |
| **`EPIC_022_ONB`** (`IDE-16`, `eos init` & `eos replay`) | Produces for | `eos replay` renders cross-model verification handoffs (`Writer [claude] -> Auditor [gemini] -> PASS`) and rewind loops from card `## History` and receipts. |
| **`EPIC_023_TOP`** (`IDE-17`, `eos top` & FinOps) | Bidirectional | `modules/autopilot/` writes `runner`, `model`, `model_family`, `wall_seconds`, and `rework` events to `.eos-local/usage_ledger.json` so `eos usage leaderboard` ranks cost-per-verified-card across models; `eos top` shows live autopilot child PIDs and honors `p` (`board pause`) kill signals within `5s`. |
| **`EPIC_024_WKT`** (`IDE-18`, Native Worktrees & `eos rewind`) | **Hard Dependency (Parallel Part B)** | Parallel `max_concurrent_agents > 1` requires `eos_worktree` per-card isolated worktrees. Failed/budget-exceeded/stalled runs invoke `eos rewind` to capture redacted `## Prior Attempt Summary (Do Not Repeat)` Negative Memory before re-dispatch. |
| **`EPIC_025_ECO`** (`IDE-19`, Universal Agent Ecosystem) | Shared Registry | Shares canonical tool/family names (`claude`, `codex`, `opencode`, `openhands`, `gemini`, `devin`, `antigravity`, `amp`, `goose`) with `framework/eos_mcp.py` and `framework/eos_sandbox.py`. |

---

## Pillar 4 — How We'd Release It & Undecided Open-Core Boundary

1. **Release Sequencing (Post-`EPIC_020_GRD`):**
   - `EPIC_020_GRD` ships independently (`v1.3.1`/`v1.3.2`). `EPIC_026_AUT` is **never** bundled into `EPIC_020_GRD`.
   - **Recommended Two-Stage Rollout:**
     - **Stage A (Immediate post-`EPIC_020_GRD`, alongside `EPIC_021_PRF`):** Ship **Part A (`S1-01` + `CrossModelAuditGateMatrix.lean`)** early. Zero worktree dependency, minimal LOC, unlocks mechanical `Writer != Auditor` inside `epic.py` and `Verified by EOS` PR Proof Packets immediately.
     - **Stage B (Right after `EPIC_024_WKT` lands):** Ship **Part B (`modules/autopilot/` + `EOSAutopilotDispatch.tla` + Dashboard Panel)** via PyPI `epic-operating-system` + `scripts/install.py --with-module autopilot` + `eos doctor`.
2. **Open-Core (AGPL-3.0) vs. Commercial Edition (`IDE-08`) Boundary — UNDECIDED:**
   No boundary has been locked yet by Project Owner. Three candidate options await decision in `DECISIONS.md` / `026_000_AUT_MASTER_ORCHESTRATION.md`:
   - **Option A (Recommended for Maximum Virality):** Keep **both** Part A (`Writer != Auditor` core gate) and single-repo local Part B (`modules/autopilot/` `--with-module autopilot`) in **AGPL-3.0 open source**; reserve **Hosted Cloud Fleet Scheduler, Ephemeral Cloud OCI Sandboxes, Org-Wide Centrally Pushed `Writer != Auditor` Policies, and SOC 2/ISO/EU AI Act Compliance Audit Packs** for Commercial Edition (`IDE-08`). *Pro:* Massive grassroots developer adoption + AGPL-3.0 protects against proprietary SaaS forks. *Con:* Fewer single-developer paywalls.
   - **Option B:** Keep Part A (`Writer != Auditor` core gate) in **AGPL-3.0 OSS**, and make Part B (`modules/autopilot/` local multi-runner orchestrator) a **Commercial / Source-Available** add-on. *Pro:* Strongest direct monetization of the "factory" layer. *Con:* Blunts organic Show HN / GitHub virality for solo devs and invites OSS wrappers around `epic.py ready --json`.
   - **Option C:** Keep Part A + single-repo CLI Part B in **AGPL-3.0 OSS**; put **UI Autopilot Fleet Control Plane + Multi-Repo Scheduler + Cloud Sandboxes** in Commercial Edition (`IDE-08`).

---

## Pillar 5 — How We Get People to Use It & Integrate It

1. **Anchor Meme & Positioning (Broad Developer Virality First):**
   - **Headline:** *"Never let the same model grade its own homework."*
   - **Sub-hook:** *"Turn your Claude, Gemini, and Codex subscriptions into a verified, cross-model software factory with zero SaaS markup."*
2. **Launch Playbook (Show HN / X / Reddit `r/ClaudeAI`, `r/codex`, `r/LocalLLaMA`, `r/programming`):**
   - **30-Second Split-Screen Video / GIF:** Left terminal runs `eos dispatch` (`Writer: claude-sonnet` coding `S1-01`), middle pane runs `eos top` (`EPIC_023_TOP`), right terminal spawns cold `gemini` Skeptic catching a missing edge case and failing `Writer != Auditor` until fixed, producing a crisp `Verified by EOS` PR Proof Packet (`EPIC_021_PRF`).
   - **Zero-Friction Entry Ramp:** Developers start in 30 seconds with **Part A** (`skeptic.require_different_model_family: true`) inside their existing IDE/CLI workflow, then opt into `--with-module autopilot` when ready for unattended local factory runs.
3. **Secondary Integration — Cloud Agents (`Devin`, `OpenHands`):**
   - Document a crisp recipe (`examples/integrations/autopilot-factory.md`) where local `Claude`/`Codex` implements in a worktree and either local `Gemini` or a cloud `Devin`/`OpenHands` runner acts as the cold independent Skeptic (or vice versa), unified by `EPIC_021_PRF` Proof Packets.
