# SwarmCNS `$0` Real-Process Sim-Lab

A zero-token (`$0.00`), sub-15-second Digital-Twin Software Factory simulation
for verifying SwarmCNS coordination, recovery, budget guards, PR proof gates,
hybrid recall, `wake_on:` triggers, and role-stack bake-offs using real Git
repositories, real `cns_worktree` worktrees, real OS subprocesses, and real
POSIX `flock` locks.

*(Nothing under `examples/` is ever copied into your own repository by `scripts/install.py`; use `eos sim-lab --emit-template <dir>` to drop this template into your consuming project.)*

## Quick Run

```sh
python3 run_sim.py
```

Machine-readable JSON output (ideal for CI):

```sh
python3 run_sim.py --json
```

If you installed SwarmCNS via `pip` or `uvx`, you can also run directly:

```sh
eos sim-lab --json
```

## Covered Scenarios

1. **`claim_contention`** — Two concurrent OS processes race to claim one card (`flock` + `claim_epoch` enforcement).
2. **`rewind_negative_memory`** — Retry-loop stall in a linked worktree -> `eos rewind` `0o600` archive-before-reset & Negative Memory injection.
3. **`board_pause_and_budget`** — `.eos-board/` emergency pause claim blocking + `cns_device.evaluate_card_budget()` warning/halt bands.
4. **`pr_proof_scope_creep`** — `cns_proof.run_pr_proof_check()` catches out-of-scope / protected-path edits and passes once scoped & verified.
5. **`recall_triggers_and_bakeoff`** — `cns_recall` FTS5 anchor+bridge zero-leak query, `cns_triggers` read-only `wake_on:` firing, and `cns_bakeoff` `1200x630` SVG scorecard generation.
