# 026_000_AUT — Master Orchestration: Opt-In `EOS Autopilot` (`eos dispatch`) & Mechanical Cross-Model Adversarial Verification (`Writer != Auditor`)

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate checkboxes or live status here).
> **Backlog Provenance:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-20.md`. Note that `IDE-20` intentionally remains `status: deferred` in `specs/DEFERRED/EPIC_002_IDE/` until Project Owner runs `epic.py promote` (`framework/eos_backlog.py:148-185`), so cards in `EPIC_026_AUT` intentionally omit `promoted_from:` frontmatter.
> **Release-Track Note:** Sibling `EPIC_020_GRD` ships separately (`v1.3.1`/`v1.3.2`). `EPIC_026_AUT` (alongside `EPIC_021_PRF`–`EPIC_025_ECO`) targets a **future release AFTER `EPIC_020_GRD`** (version TBD, **NOT** bundled into `EPIC_020_GRD`).

---

## Goal

Turn EOS into a **zero-SaaS-tax, mechanically self-verifying multi-model software factory** without adding any LLM dependency or API key to EOS core (`framework/`):

1. **Part A — Core Mechanical Cross-Model `Writer != Auditor` Gate (`framework/`):** Extend Skeptic QA (`skeptic:` + Master Policy `locked_true` + `epic.py claim`/`release`/`orchestrator skeptic`) with canonical model-family normalization (`normalize_model_family`), local session/transcript corroboration, and a formally proved 128-state gate (`evaluate_cross_model_audit_gate()` -> `CrossModelAuditGateMatrix.lean`) so the same model family can never grade its own homework.
2. **Part B — Opt-In `EOS Autopilot` Factory (`modules/autopilot/`, `--with-module autopilot`):** Strictly dormant by default and isolated behind `KNOWN_MODULES`. Dispatches `ready --json` cards to user-configured local CLI / cloud runners (`claude`, `codex`, `gemini`, `opencode`, `openhands`, `devin`) inside isolated `EPIC_024_WKT` worktrees, supervises execution with process-group watchdogs (`board pause`, `429` anti-abuse circuit breaker, `reclaim.retry_loop_threshold`, wall-clock/cost ceilings, `eos rewind` Negative Memory), triggers cold cross-model Skeptic QA, and outputs `EPIC_021_PRF` Proof Packets for human merge approval.

---

## 5-Pillar Executive Synthesis

| Pillar | Synthesis (Full Analysis in [`026_001_AUT_CRUCIBLE_AND_SPEC.md`](026_001_AUT_CRUCIBLE_AND_SPEC.md)) |
| :--- | :--- |
| **1. What We Already Have** | `framework/eos_config.py:1609-1696` (`skeptic:` config), `framework/eos_orchestrator.py:361-378` (`evaluate_skeptic_done_gate` -> `SkepticDoneGateMatrix.lean:1-84`), `685-773` (Master Policy `locked_true`), `1170-1357` (`_audit_single_done_card`), `framework/epic.py:122` (`reviewer_model`/`completed_by`), `4457` (`claim_card`), `5264-5404` (`release_card` auto-skeptic), `5822` (`detect_transcript_retry_loop`), `718` (`run_card_verification`), `9596,12525` (`ready --json`), `framework/eos_device.py:56-85,926,1215` (`max_concurrent_agents`, `usage_ledger.json`, `evaluate_card_budget`), `framework/eos_trust.py:248-297` (human-only escapes), `framework/eos_config.py:408` (`KNOWN_MODULES`), and `scripts/check_eos_invariants.py` (module isolation & dangerous-API ratchets). **Core gaps:** string-only `require_different_agent` (same-model aliases pass), no `writer_model_family`/`auditor_model_family` fields, `release_card` defaulting `skeptic_by` to `rel_agent`, no `modules/autopilot/`, and `worktree.enabled: false` today (needs `EPIC_024_WKT` for parallel local dispatch). |
| **2. What It Would Take to Build** | **Effort: `L` combined (`S` for Part A Core Gate + `M` for Part B `modules/autopilot/`), 7 cards across 3 waves.** Pure Python 3.10+ stdlib + `PyYAML` (zero LLM SDKs, zero network imports in `modules/autopilot/`). New/updated files: Part A core gate (`framework/{eos_orchestrator,eos_config,epic,eos_mcp}.py`), Part B opt-in `modules/autopilot/` (`hooks.py`, `autopilot.py`, `runners.py`, `watchdog.py`, `AUTOPILOT_RULES.md`), `eos_doctor.py` + `scripts/install*.py`, 2 Lean 4 `decide` modules (`CrossModelAuditGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`), `formal/tla/EOSAutopilotDispatch.tla` (`_Fixed`/`_Buggy`), AST ratchets + chaos fuzz tests, 14-locale RTL-safe Dashboard panel, and canonical + 8-language docs. **Honest landmines addressed:** self-reported model-family spoofing ceiling (canonical normalization + local transcript corroboration + `attestation_mode`), fragile CLI flags & consumer `429` anti-abuse risk (declarative `.eos-local/autopilot.yaml` + `DEVNULL` + `killpg` + exponential `429` cooldown), budget-accounting lag (hard wall-clock + `5s` polling), and parallel `git` corruption without `EPIC_024_WKT`. |
| **3. How We'd Make It Work** | Clean Part A / Part B separation: Part A runs synchronously inside `epic.py` (`evaluate_cross_model_audit_gate()`, Master Policy lock-in, fail-closed `release_card`). Part B (`modules/autopilot/`) runs as an opt-in supervisor over `ready --json` -> `EPIC_024_WKT` worktree -> `claim` -> `Popen(..., start_new_session=True, shell=False)` -> `5s` watchdog (`board pause` / budget / retry-loop / `429`) -> `verify` -> cold cross-model auditor -> `EPIC_021_PRF` Proof Packet for human merge (never auto-pushing or passing human-only bypass flags). |
| **4. How We'd Release It** | Ships **after `EPIC_020_GRD`** (target version TBD — never bundled into `EPIC_020_GRD`). Recommended two-stage rollout: **Part A (`Writer != Auditor`)** can ship early alongside `EPIC_021_PRF` (`Verified by EOS`), while **Part B (`modules/autopilot/`)** stages immediately after `EPIC_024_WKT` (native worktrees + `eos rewind`). **Open-Core (AGPL-3.0) vs. Commercial (`IDE-08`) boundary remains UNDECIDED** — candidate options (all local AGPL-3.0 vs. Part A OSS / Part B Commercial) documented below for Project Owner decision. |
| **5. How We Get People to Use It** | Lead with *"Never let the same model grade its own homework"* + *"Zero-SaaS-Tax Multi-Subscription Software Factory"* across Show HN, X (30s split-screen Claude writer -> cold Gemini/Codex Skeptic catch -> `Verified by EOS` PR Proof Packet), and Reddit (`r/ClaudeAI`, `r/codex`, `r/LocalLLaMA`, `r/programming`), prioritizing broad OSS developer virality first and cloud agents (`Devin`/`OpenHands`) as secondary interoperability recipes. |

---

## Wave & Parallelism Plan

| Wave | Cards | Parallelism | Disjoint File Ownership | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1A (Core & Opt-In Module)** | `S1-01`, `S1-02` | 2 parallel workers | `S1-01`: `framework/{eos_orchestrator.py,eos_config.py,epic.py,eos_mcp.py}`, `tests/test_cross_model_audit_gate.py` · `S1-02`: `modules/autopilot/*`, `tests/test_autopilot_dispatch.py` | `G1` |
| **Wave 1B (Registry, Installer & Doctor)** | `S1-03` | 1 worker (`depends_on: [S1-01, S1-02]`) | `S1-03`: `framework/{eos_config.py,eos_doctor.py}`, `scripts/{install.py,install_global.py}`, `framework/site_assets/i18n/*.json` (`modules.autopilot`), `tests/{test_security_seams.py,test_autopilot_cli_doctor.py}` | `G1` |
| **Wave 2 (Formal Proofs, TLA+, Ratchets & 14-Lang Dashboard UI)** | `S2-01`, `S2-02` | 2 parallel workers | `S2-01`: `scripts/{export_eos_tables_to_lean.py,check_eos_invariants.py}`, `formal/lean/`, `formal/tla/`, `tests/test_autopilot_chaos_fuzz.py` · `S2-02`: `framework/{eos_site.py,eos_control.py}`, `framework/site_assets/{index.html,app.js,styles.css,i18n/*}`, `tests/test_dashboard_autopilot.py` | `G2` |
| **Wave 3 (Canonical Docs -> 8-Lang `docs/i18n/` Sync, Cold `@verifier` & Gate)** | `S3-01` -> `S3-02` | Sequential | `S3-01`: `modules/README.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `docs/handbooks/`, `examples/integrations/autopilot-factory.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `SECURITY.md`, `tests/test_readme_and_quickstart.py` · `S3-02`: `docs/i18n/`, `docs/VERIFICATION.md` | `G3` |

---

## Cross-Epic Seam Map (`EPIC_020_GRD` through `EPIC_026_AUT`)

| Neighbor Epic | Interface Contract with `EPIC_026_AUT` |
| :--- | :--- |
| **`EPIC_020_GRD`** (`v1.3.1`/`v1.3.2`, separate prior release) | Honors `eos_privacy` (`visibility: private` exclusion from external cloud runners), `eos_diff` redacted diffs in Negative Memory/auditor briefs, and `eos_trust` human-only consent gates (never auto-approving `DangerousCardError`). |
| **`EPIC_021_PRF`** (`IDE-15`, Proof Packets) | Part A populates `writer_model_family`, `auditor_model_family`, and `cross_model_attestation` consumed by `modules/github_bridge/pr_proof.py::evaluate_pr_proof_gate()`; Part B outputs Proof Packets for human merge rather than auto-pushing. |
| **`EPIC_022_ONB`** (`IDE-16`, `eos init` & `eos replay`) | `eos replay` visualizes cross-model handoffs (`Writer [claude] -> Auditor [gemini] -> PASS`) and rewind attempts from card history & receipts. |
| **`EPIC_023_TOP`** (`IDE-17`, `eos top` & FinOps) | `modules/autopilot/` writes runner/model/wall-time/rework events to `.eos-local/usage_ledger.json` for empirical Cost-per-Verified-Card ranking; `eos top` renders live autopilot PIDs and trips `5s` process-group termination via `board pause`. |
| **`EPIC_024_WKT`** (`IDE-18`, Native Worktrees & `eos rewind`) | **Hard prerequisite for parallel Part B (`max_concurrent_agents > 1`).** Uses `eos_worktree` per-card isolated worktrees and `eos rewind` Negative Memory (`## Prior Attempt Summary (Do Not Repeat)`). |
| **`EPIC_025_ECO`** (`IDE-19`, Universal Agent Ecosystem) | Shares canonical tool/family names (`claude`, `codex`, `opencode`, `openhands`, `gemini`, `devin`, `antigravity`, `amp`, `goose`) with `framework/eos_mcp.py` and `framework/eos_sandbox.py`. |

---

## Standing Invariants

1. **Zero LLM / API-key / network dependency in core & `modules/autopilot/`:** Strictly Python 3.10+ stdlib + `PyYAML`; zero `framework/ -> modules/` imports; zero vendor HTTP SDKs or `shell=True` in `modules/autopilot/`.
2. **Honest cross-model attestation:** Normalize aliases to canonical model families, fail closed on `unknown` or `session_tool` attestation conflicts, and explicitly distinguish `dispatcher_observed` vs. `transcript_corroborated` vs. `self_reported`.
3. **Never bypass human-only escapes or auto-push:** `modules/autopilot/` is AST-ratcheted against passing `--override-quota`, `--accept-remote-card`, `--allow-protected-paths`, `--allow-high-risk`, `--opt-out-sandbox`, `--skip-skeptic`, `--skip-cross-model`, or running `git push` / merging to protected branches.
4. **Process-group isolation & `429` anti-abuse protection:** Every spawned CLI runs with `stdin=DEVNULL`, `start_new_session=True`, tracked `.eos-local/autopilot_pids.json` (`0o600`), `SIGTERM->5s->SIGKILL` cleanup, and exponential `429`/auth cooldowns (zero retry storms).
5. **Parallel worktree safety & 14-language/formal parity:** `max_concurrent_agents > 1` is refused without `EPIC_024_WKT` isolated worktrees; Lean 4 matrices (`0 sorry`, `0 axiom`), TLA+ (`EOSAutopilotDispatch.tla`), and all 14 Dashboard locales (`ar`/`he` RTL-safe) remain synchronized.

---

## Open Project Owner Decisions (Before Execution Kickoff)

1. **Part A vs. Part B Phased Rollout & Target Release Version (Post-`EPIC_020_GRD`):** Confirm whether to ship **Part A** (`Writer != Auditor` core gate, `S1-01`) early in the first post-`EPIC_020_GRD` release alongside `EPIC_021_PRF`, and stage **Part B** (`modules/autopilot/`) right after `EPIC_024_WKT` (native worktrees + `eos rewind`) lands, OR bundle both together after `EPIC_024_WKT`. *(Crucible recommendation: ship Part A early alongside `EPIC_021_PRF`; stage Part B immediately after `EPIC_024_WKT`.)*
2. **Open-Core (AGPL-3.0) vs. Commercial Edition (`IDE-08`) Boundary (Currently UNDECIDED):** Choose among **Option A** (Part A + single-repo local `modules/autopilot/` in AGPL-3.0 OSS; Hosted Cloud Fleet Scheduler, Ephemeral Cloud OCI Sandboxes, Org-Wide Policy Push, and SOC 2/ISO/EU AI Act Compliance Audit Packs in Commercial `IDE-08`), **Option B** (Part A in AGPL-3.0 OSS; Part B `modules/autopilot/` local factory in Commercial/Source-Available), or **Option C** (all local CLI AGPL-3.0 OSS; Dashboard Autopilot Fleet Control Plane + Multi-Repo Scheduler + Cloud Sandboxes Commercial). *(Crucible recommendation: Option A for maximum viral adoption.)*
3. **Promote `IDE-20` & Default Cross-Model Policy:** Decide when to run `epic.py promote IDE-20` into `EPIC_026_AUT`, and confirm whether `skeptic.require_different_model_family` defaults to `false` (opt-in on existing repos, `true` when `modules: [autopilot]` is enabled) with `allow_unknown_model_family: false`. *(Crucible recommendation: opt-in `false` by default for solo/legacy repos so nothing breaks unexpectedly, and `true` automatically inside `modules/autopilot/` + 1-line opt-in in `eos_repo_config.yaml` / `~/.eos/master_policy.yaml`.)*
