# EOS Optional Module `autopilot`: Local Dispatcher, Declarative Runners & `<= 5s` Watchdog

**Module:** `autopilot` · **Status:** optional, opt-in (off by default) · **Installs to:** `<EOS_DIR>/modules/autopilot/`
(`AUTOPILOT_RULES.md`, `__init__.py`, `autopilot.py`, `runners.py`, `watchdog.py`, `hooks.py`) and enables `autopilot` under `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories where you want local, bounded, human-governed Autopilot dispatching (`eos dispatch`) across ready EOS cards inside isolated sibling Git worktrees with deterministic `<= 5s` process-group kill-switch cleanup, budget-band pacing, and archive-before-reset rewind on failures.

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

---

## 2. Layer-1 Safety Invariants (Non-Bypassable)

1. **Always opt-in & fail-closed:** `evaluate_autopilot_dispatch_gate()` denies execution unless `autopilot` is enabled, the kill-switch is inactive, the board is unpaused, the budget band allows launch (`green` or `amber`), an isolated `eos_worktree` is active when mutating or `max_workers > 1`, concurrency is within `master_policy.yaml` clamps, and the card is ready and unclaimed.
2. **Monotonic capability profiles:** `basic` (read/test/edit owned paths, `max_workers: 1`, no external local runners or worktree spawns) and `engineer` (isolated worktrees, local runners, rewind, `max_workers: 2`) plus gitignored custom profiles in `~/.eos/autopilot_profiles/` or `.eos-local/autopilot_profiles/` can only be tightened—never loosened—by `master_policy.yaml` and `HUMAN_ONLY_CAPABILITIES`.
3. **Budget-band pacing (`Green -> Amber -> Orange -> Red`):**
   - `green` (`< 60%`): full configured concurrency (`allow_full`).
   - `amber` (`60–80%`): downshift concurrency to `1` (`downshift_worker`).
   - `orange` (`80–95%`): freeze new worker launches (`freeze_new_launches`).
   - `red` (`>= 95%` / `100%` or hard cap breached): immediate `hard_halt`.
4. **Credential-scrubbed runners (`runners.py`):** Built-in runners (`dry-run`, `mock`, `claude-code`, `codex`, `antigravity`, `opencode`) and gitignored `custom-local` runners always launch with `shell=False`, `start_new_session=True`, stripped `FORBIDDEN_CREDENTIAL_ENVS` (`GH_TOKEN`, `GITHUB_TOKEN`, `SSH_AUTH_SOCK`, `AWS_SECRET_ACCESS_KEY`, `OPENAI_API_KEY`, etc.), and hard rejection of `git push`, `push --force`, `--no-verify`, `rm -rf`, `reset --hard`, and human-only escape flags.
5. **Deterministic `<= 5s` process-group watchdog (`watchdog.py`):** Monitors `pid`/`pgid` against timeouts, `.eos-local/kill_switch.json`, `board_paused`, and Red budget; sends `SIGTERM -> grace_seconds (5s default) -> SIGKILL` via `os.killpg(pgid, ...)`, reaps cleanly, archives dirty work via `eos_rewind` before reset, and logs symmetric `win`/`loss` outcomes to `.eos-local/results_ledger.json` (`0o600`).
