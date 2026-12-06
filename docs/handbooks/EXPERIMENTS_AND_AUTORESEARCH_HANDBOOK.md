# EOS Experiments & AutoResearch Handbook

**Running Git-native benchmark ledgers and Karpathy-style AutoResearch optimization ratchets across ML, Lean 4 proof burndown, extremal combinatorics, mathematical physics, and constructive bounds — with locked oracles, beam archives, and safe discard isolation.**

---

## Table of Contents

1. [What `modules/experiments/` Gives You](#1-what-modulesexperiments-gives-you)
2. [Generalized Mechanical-Oracle Domains (Beyond ML)](#2-generalized-mechanical-oracle-domains-beyond-ml)
3. [Where AutoResearch Breaks Down (And How to Adapt It)](#3-where-autoresearch-breaks-down-and-how-to-adapt-it)
4. [Split Discovery → Ratchet with `theory` and `lean`](#4-split-discovery--ratchet-with-theory-and-lean)
5. [Card Schema, Locked Oracles, and Append-Only Ledger](#5-card-schema-locked-oracles-and-append-only-ledger)
6. [Greedy vs. Beam Archive Mode (`epic.py exp ...`)](#6-greedy-vs-beam-archive-mode-epicpy-exp-)
7. [Safe Discard Isolation (No `git reset --hard` on `main`)](#7-safe-discard-isolation-no-git-reset---hard-on-main)
8. [Validation Rules & Anti-Goodhart Warnings](#8-validation-rules--anti-goodhart-warnings)

---

## 1. What `modules/experiments/` Gives You

Enable `modules/experiments/` only in repositories doing iterative empirical or constructive optimization:

```sh
python scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
```

This installs `eos/modules/experiments/` (`EXPERIMENTS_RULES.md`, `experiments.py`, `hooks.py`), enables `experiments` in `eos/eos_repo_config.yaml`, activates the `EXP` work-card stage, and mounts `epic.py exp evaluate | compare | leaderboard` plus `snapshot["modules"]["experiments"]` (**Modules ▾ → Experiments** in the EOS Dashboard).

[↑ Back to Table of Contents](#table-of-contents)

---

## 2. Generalized Mechanical-Oracle Domains (Beyond ML)

AutoResearch works on **any problem with a fast, deterministic, hard-to-game mechanical oracle** (`eval.py` or a shell verifier) evaluating declared `editable_paths` (typically a single `target.*` file):

| Domain | `oracle_type` | `editable_paths` | Deterministic Oracle (`eval_cmd`) | Target Metric (`metric_direction`) |
| :--- | :--- | :--- | :--- | :--- |
| **ML / LLM Training** | `benchmark` | `["train.py"]` | Fixed held-out validation eval script | `val_bpb` / `val_loss` (`min`) |
| **Lean 4 Proof Burndown** | `proof_kernel` | `["Proofs/Target.lean"]` | `lake build` + `sorry` / axiom counter | `sorry_count` (`min`) |
| **Extremal Math & Counterexamples** | `mechanical` | `["construction.py"]` | Exact admissibility checker + bound verifier | `bound_gap` or `violation_score` (`min` / `max`) |
| **Mathematical Physics & SymPy** | `mechanical` | `["ansatz.py"]` | Exact symbolic conservation laws, PDE residuals, held-out regimes | `pde_residual` (`min`) |
| **Circuit / Constructive Bounds** | `mechanical` | `["circuit.py"]` | Equivalence checker + gate/depth counter | `gate_count` / `depth` (`min`) |

[↑ Back to Table of Contents](#table-of-contents)

---

## 3. Where AutoResearch Breaks Down (And How to Adapt It)

Autonomous hill-climbing fails predictably outside its sweet spot. Watch for three failure modes:

1. **Open-Ended Conceptual Theorizing:** When the problem lacks a crisp, fast scalar verifier (for instance, inventing a new mathematical definition or debating system architecture), blind trial-and-error loops spin without signal.
2. **Goodhart Hacking via LLM-as-Judge:** Putting a subjective LLM-as-judge scalar score inside `eval.py` fails over 20–50 optimization rounds because the candidate mutates outputs to flatter the judge prompt rather than solving the real problem. `epic.py validate` emits an explicit anti-Goodhart warning whenever subjective LLM-judge patterns appear in `metric_name`, `eval_cmd`, or the eval script.
3. **Local Optima on Rugged Landscapes:** Purely `greedy` selection discards promising structural leaps whenever an intermediate refactor temporarily worsens the scalar metric before paying off in the next wave.

### Concrete Adaptations Built into `modules/experiments/`

- **Top-$k$ Beam Archive Mode (`--strategy beam --beam-width 3`):** Preserves the top-$k$ distinct candidates with `keep_decision: beam_keep` so multi-step paradigm shifts survive non-monotonic valleys.
- **Locked Oracle Integrity (`eval_script_sha256`):** Pins the SHA-256 of the eval script before execution and during `epic.py validate`. Any oracle edit fails loudly, and `editable_paths` may never overlap the eval script.
- **Configurable Scope & Timeouts (`editable_paths`, `timeout_sec`):** Keeps each wave bounded to explicit files and wall-clock budgets.

[↑ Back to Table of Contents](#table-of-contents)

---

## 4. Split Discovery → Ratchet with `theory` and `lean`

For research repositories, compose `modules: [theory, experiments]` (and `lean` when verifying Lean 4 proofs):

1. **Discovery Phase (`modules/theory/`):** Propose hypotheses (`IDE-*`), record derivations/notes (`NOT-*`), debate alternatives with `supports` / `contradicts` / `refutes`, and bind findings in `_eos/audit/claims.yaml`.
2. **Ratchet Phase (`modules/experiments/`):** Once a hypothesis yields a concrete constructive ansatz, bound, or tactic skeleton (`target.*`) paired with a deterministic oracle, hand it to `EXP-*` cards linked via `supports: [IDE-H1]` or `related: [S2-T1]`.
3. **Permanent Dead-End Memory:** Every run—including failures and regressions—is appended to `_eos/experiments/ledger.jsonl` so subsequent waves never re-test dead ends.

[↑ Back to Table of Contents](#table-of-contents)

---

## 5. Card Schema, Locked Oracles, and Append-Only Ledger

`EXP-*` cards support the following typed front-matter fields (`CARD_SCHEMA`):

| Field | Type | Description |
| :--- | :--- | :--- |
| `metric_name` | `str` | Scalar metric identifier |
| `metric_direction` | `enum:min,max` | Direction of strict improvement |
| `strategy` | `enum:greedy,beam` | Selection strategy (`greedy` or `beam`) |
| `beam_width` | `int` | Archive width in `beam` mode (default `3`) |
| `oracle_type` | `enum:mechanical,benchmark,proof_kernel` | Oracle category |
| `eval_cmd` | `str` | Command executed via `subprocess.run(..., shell=False)` |
| `eval_script_sha256` | `str` | 64-hex SHA-256 of the locked evaluation script |
| `timeout_sec` | `int` | Execution timeout in seconds |
| `editable_paths` | `list[str]` | Target files permitted to change during the experiment |
| `baseline_sha` | `str` | Baseline Git commit SHA |
| `baseline_value` | `float` | Metric value before candidate change |
| `candidate_value` | `float` | Metric value produced by candidate |
| `keep_decision` | `enum:pending,keep,discard,beam_keep` | Ratchet verdict |
| `parent_exp` | `str` | Optional ancestor `EXP-*` card ID |
| `wave` | `int` | Optimization wave number |

Every `exp evaluate` call appends a JSON line to `<EPIC>/_eos/experiments/ledger.jsonl` capturing `timestamp`, `epic`, `card_id`, `wave`, `strategy`, `metric_name`, `metric_direction`, `oracle_type`, `oracle_sha256`, `baseline_sha`, `commit_sha`, `baseline_value`, `candidate_value`, `delta`, `wall_time_sec`, `keep_decision`, `parent_exp`, `editable_paths`, `params`, and `error`.

[↑ Back to Table of Contents](#table-of-contents)

---

## 6. Greedy vs. Beam Archive Mode (`epic.py exp ...`)

```sh
# 1. Create candidate EXP-* cards for wave 1
python eos/epic.py new EXP-01 --epic specs/EPIC_001_EXP --title "Baseline ansatz tweak" --stage EXP

# 2. Evaluate wave 1 in greedy mode (marks best strictly improving candidate keep; others discard + done)
python eos/epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --strategy greedy --restore-discard

# 3. Evaluate wave 2 in beam archive mode (retains top-3 distinct candidates as beam_keep)
python eos/epic.py exp evaluate --wave 2 --epic specs/EPIC_001_EXP --strategy beam --beam-width 3

# 4. Compare two runs or inspect the leaderboard
python eos/epic.py exp compare EXP-01 EXP-02 --epic specs/EPIC_001_EXP
python eos/epic.py exp leaderboard --epic specs/EPIC_001_EXP --json
```

[↑ Back to Table of Contents](#table-of-contents)

---

## 7. Safe Discard Isolation (No `git reset --hard` on `main`)

> [!CAUTION]
> **Never run `git reset --hard HEAD~1` on `main` or shared checkouts.** In multi-agent or shared working trees, a hard reset destroys sibling work, uncommitted notes, and EOS ledgers.

`modules/experiments/` enforces non-destructive isolation:

- Run active AutoResearch loops on a dedicated disposable branch or isolated `git worktree` (`exp/<slug>`).
- Pass `--restore-discard` to `epic.py exp evaluate`: before running `eval_cmd`, EOS captures an in-memory snapshot of **only** the declared `editable_paths` and restores solely those files on `discard` (or falls back to targeted `git checkout <baseline_sha> -- <editable_path>`), leaving `main`, unrelated edits, and `_eos/experiments/ledger.jsonl` untouched.

[↑ Back to Table of Contents](#table-of-contents)

---

## 8. Validation Rules & Anti-Goodhart Warnings

`epic.py validate` enforces the following invariants whenever `modules: [experiments]` is enabled:

1. **Strict Ratchet Monotonicity:** `keep_decision: keep` fails validation unless `candidate_value` strictly improves over `baseline_value` in `metric_direction` (or the card cites an explicit `D-YYYYMMDD-NN` override decision in `decisions:`).
2. **Wave Caps:** At most `1` `keep` card per wave in `greedy` mode; at most `beam_width` `beam_keep` cards per wave in `beam` mode.
3. **Locked Oracle Integrity:** If `eval_script_sha256` is pinned, its digest must match the resolved `eval_cmd` script on disk, and `editable_paths` must not overlap the eval script.
4. **Anti-Goodhart & Unpinned Warnings:** Warns if an `eval_cmd` script lacks a pinned `eval_script_sha256` or if subjective LLM-as-judge indicators appear.

---

**Related Documentation:** [Modules README](../../modules/README.md) · [Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Research and Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)
