# SwarmCNS Optional Module `experiments`: Eval Ledger & AutoResearch Ratchet

**Module:** `experiments` · **Status:** optional, opt-in · **Installs to:** `<CNS_DIR>/modules/experiments/`
(`EXPERIMENTS_RULES.md`, `experiments.py`, `hooks.py`) and adds `experiments` to `modules:` in `<CNS_DIR>/cns_repo_config.yaml`.

**When to install.** Install it in repositories running iterative optimization, benchmark sweeps, or Karpathy-style **AutoResearch** loops with a fast, deterministic, hard-to-game mechanical oracle:
- ML training / hyperparameter / architecture validation loss (`oracle_type: benchmark` or `mechanical`)
- Lean 4 `sorry`-burndown (`target.lean` + `lake build` kernel oracle, `oracle_type: proof_kernel`)
- Extremal math / combinatorics / counterexample hunting (`oracle_type: mechanical`)
- Mathematical physics / variational ansatzes / symbolic residuals (`SymPy`, exact conservation laws, PDE residuals)
- Constructive bound / circuit depth minimization

**Do NOT use it for:** open-ended conceptual theorizing (use `modules/theory/` for **Split Discovery -> Ratchet**), or subjective LLM-as-judge scalar scores inside `eval.py` (which Goodhart-hack over dozens of rounds).

---

## 1. Stage, Card Schema, and Ledger

- **Stage:** `EXP` (cards like `EXP-01`, `EXP-02`, ...).
- **Append-only ledger:** `<EPIC>/_cns/experiments/ledger.jsonl` (with legacy `_eos/` dual-read) records every evaluated run (`timestamp`, `epic`, `card_id`, `wave`, `strategy`, `platform`, `metric_name`, `metric_direction`, `oracle_type`, `oracle_sha256`, `baseline_sha`, `commit_sha`, `baseline_value`, `candidate_value`, `delta`, `wall_time_sec`, `keep_decision`, `parent_exp`, `editable_paths`, `params`, `error`). Negative results and dead ends are preserved permanently so swarms do not repeat failed experiments.

### Typed `CARD_SCHEMA` fields

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `metric_name` | `str` | Target scalar metric name (e.g. `val_bpb`, `sorry_count`, `pde_residual`) |
| `metric_direction` | `enum:min,max` | Whether lower (`min`) or higher (`max`) is strictly better |
| `strategy` | `enum:greedy,beam` | `greedy` (single winner per wave) or `beam` (top-`k` archive) |
| `beam_width` | `int` | Maximum `beam_keep` cards per wave in `beam` mode (default `3`) |
| `oracle_type` | `enum:mechanical,benchmark,proof_kernel` | Deterministic verifier class |
| `eval_cmd` | `str` | Deterministic evaluation command (executed with `shell=False`) |
| `eval_script_sha256` | `str` | Pinned 64-hex SHA-256 of the eval script (verified before execution and on `validate`) |
| `timeout_sec` | `int` | Per-run execution timeout in seconds |
| `editable_paths` | `list[str]` | Repo-relative target files allowed to change (never overlaps eval script) |
| `baseline_sha` | `str` | Git SHA of the baseline frontier |
| `baseline_value` | `float` | Metric value before candidate edit |
| `candidate_value` | `float` | Metric value produced by candidate |
| `keep_decision` | `enum:pending,keep,discard,beam_keep` | Ratchet verdict |
| `parent_exp` | `str` | Optional parent `EXP-*` card ID |
| `wave` | `int` | Optimization wave number |
| `platform` | `str` | Optional hardware platform tag (`<= 64` ASCII chars `[A-Za-z0-9._-]`, e.g. `H100`, `M4-Max`, `4090`) for bucketing and filtering |

---

## 2. CLI Commands (`cns exp ...`)

```sh
# Evaluate all EXP-* cards in wave 1 (greedy ratchet)
python3 cns/epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --strategy greedy

# Tag evaluated runs with a hardware platform (e.g. H100, M4-Max, 4090)
python3 cns/epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --platform H100

# Evaluate rugged landscape in beam archive mode (top-3 distinct candidates kept)
python3 cns/epic.py exp evaluate --wave 2 --epic specs/EPIC_001_EXP --strategy beam --beam-width 3

# Compare two experiment runs (flags platform_mismatch when platforms differ)
python3 cns/epic.py exp compare EXP-01 EXP-02 --epic specs/EPIC_001_EXP

# View repository or epic leaderboard, optionally filtered by hardware platform
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP --platform H100
```

---

## 3. Safety & Validation Rules

1. **Locked Oracle Integrity:** Always pin `eval_script_sha256`. Both `exp evaluate` and `epic.py validate` refuse to accept or execute a script whose SHA-256 drifted, and forbid `editable_paths` from overlapping the eval script.
2. **Safe Discard Isolation (NO `git reset --hard` on `main` or shared checkouts):** Never run `git reset --hard HEAD~1` on `main`, `master`, or shared checkouts. Run experiments in a dedicated branch/worktree (`exp/<slug>`) or pass `--restore-discard` so only declared `editable_paths` are restored from the pre-run snapshot while keeping `ledger.jsonl` intact.
3. **Strict Ratchet Validation:**
   - `keep_decision: keep` fails `epic.py validate` unless `candidate_value` strictly improves over `baseline_value` in `metric_direction` (or cites an explicit `D-YYYYMMDD-NN` override decision).
   - At most `1` `keep` per wave in `greedy` mode; at most `beam_width` `beam_keep` per wave in `beam` mode.
   - Subjective LLM-as-judge patterns trigger an anti-Goodhart warning.
