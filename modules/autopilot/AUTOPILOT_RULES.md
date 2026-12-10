# EOS Optional Module `autopilot`: Local Dispatcher, Declarative Runners & Hardened v2 Guardrails

**Module:** `autopilot` · **Status:** optional, opt-in (off by default) · **Installs to:** `<EOS_DIR>/modules/autopilot/`
(`AUTOPILOT_RULES.md`, `__init__.py`, `autopilot.py`, `runners.py`, `watchdog.py`, `hooks.py`) and enables `autopilot` under `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories where you want local, bounded, human-governed Autopilot dispatching (`eos dispatch`) across ready EOS cards inside isolated sibling Git worktrees with deterministic `<= 5s` process-group kill-switch cleanup, budget-band pacing, 4-phase verified execution, and archive-before-reset rewind on failures.

**When NOT to install.** Leave it off in repositories that only use interactive IDE sessions or manual card execution.

---

## 1. CLI Command (`epic.py dispatch ...`)

```sh
# Preview dispatch gates, clamped capability profile, and budget pacing without mutating state
python eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
```

```sh
# Run one bounded local dispatch pass using the engineer profile in isolated worktrees
python eos/epic.py dispatch --epic specs/EPIC_001_APP --once --profile engineer --runner mock --max-workers 2 --budget-cap-usd 20 --json
```

```sh
# Run bounded multi-wave DAG dispatch with Canary / Cooloff / Arbiter limits and guarded Draft PR creation
python eos/epic.py dispatch --epic specs/EPIC_001_APP --multi-wave --max-waves 3 --verify-cmd "python -m pytest -q" --self-heal --auto-pr --json
```

---

## 2. Layer-1 & v1.9.0 Hardened Safety Invariants (Non-Bypassable)

1. **Always opt-in & fail-closed:** `evaluate_autopilot_dispatch_gate()` denies execution unless `autopilot` is enabled, the kill-switch is inactive, the board is unpaused, `autopilot_frozen` and `rollback_fence` are clear, the budget band + hourly rate caps allow launch, an isolated `eos_worktree` is active when mutating or `max_workers > 1`, concurrency is within `master_policy.yaml` clamps, and the card has no blocking `DEC-*` decisions and is ready and unclaimed.
2. **Budget reservations & non-USD rate caps (`0o600` `.eos-local/budget_reservations.json`):** Every dispatch reserves `DEFAULT_RUN_RESERVATION_USD = $0.50` per slot BEFORE spawning under non-nested `autopilot_dispatch.lock` so `$0.00` or missing runner telemetry cannot bypass daily/hourly USD caps. Enforces `DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR = 12` and `DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR = 90` clamped monotonically by `master_policy.yaml` and reconciles actual usage on exit.
3. **4-Phase Journal (`0o600` `.eos-local/autopilot_journal.json`) — No Exit-0 Phantom Wins:** Runner exit-0 ONLY advances `RUNNING -> VERIFYING_LOCAL` (never directly to `DONE`). Completing `DONE`/`PR_OPENED` requires a non-empty in-scope diff, diff-size breaker enforcement (`max_card_files = 25`, `max_card_loc = 1500`), a fresh HEAD verification receipt, and a Cross-Model Verifier `PASS` (`max_verifier_rounds = 2`).
4. **Crash reconciliation & `EOS_RUN_TOKEN` watchdog (`watchdog.py`, `runners.py`):** Startup `reconcile_autopilot_crash_journal()` recovers orphaned `CLAIMED`/`RUNNING` runs, fails closed if `_on_spawn` cannot record presence/journal (immediate `SIGKILL`), maintains `60s` presence heartbeats, polls live `mandate_epoch` / `rollback_fence` / `autopilot_frozen`, tags child environments with `EOS_RUN_TOKEN`, sweeps token-tagged descendants on halt/kill, and runs a `200ms` post-kill mtime quiet check.
5. **Bounded `3A` self-heal oscillation & churn breakers:** Normalizes failure signatures (`_normalize_retry_loop_text`), enforces monotonic test progress (`failed_new <= failed_prev and passed_new >= passed_prev`), tracks inverse-patch / 3-wave churn in `0o600` `.eos-local/wave_history.json`, enforces `max_total_self_heal_retries_per_epic_24h = 10`, and gates retries through `eos_v19_gates.evaluate_self_heal_retry_gate()`.
6. **Multi-wave DAG, Canary, Cooloff & Guarded Auto-PR (`3B`–`3D`):** Enforces Canary (`max_workers=1, max_waves=1`), Consecutive-Rollback Cooloff (`auto_pr=off, max_waves=1`), `arbiter_cascade_limit` (`max_waves_after_arbiter=1`), rollback `ResultsLedger` tombstoning (`tombstoned_by_rollback`), and routes all remote branch pushes and Draft PR creation exclusively through `eos_v19_gates.evaluate_auto_pr_gate()`, `bridge.build_autopilot_pr_payload()`, and `eos_remote_transport.push_autopilot_branch()` + `open_autopilot_pr()` (zero direct `git push` or network imports in `modules/autopilot/`).
7. **Single-Owner Authority & `$0` Sandboxed Methodologies:** `dispatch_epic()` enforces `eos_control_loops.detect_active_topology()`, cyclic deadlock circuit-breaking, and post-verify freeze checks inside `evaluate_autopilot_dispatch_gate()`, while `StartupContextMiddleware` injects `<= 3` policy-adjudicated methodology/skill pointers from `eos_methodologies` (`<eos_skill_sandbox>` wrapped when constrained, traps/unapproved escalations excluded).
