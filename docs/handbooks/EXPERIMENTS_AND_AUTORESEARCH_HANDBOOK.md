# EOS Experiments & AutoResearch Handbook

This handbook explains how to run Git-native benchmark ledgers and Karpathy-style AutoResearch optimization ratchets with locked evaluation scripts, greedy or beam-archive selection, and safe discard isolation. It is written for ML engineers, formalization leads, and computational researchers running iterative optimization loops with the optional `experiments` module.

## Table of Contents

1. [What `modules/experiments/` Gives You](#1-what-modulesexperiments-gives-you)
2. [Generalized Mechanical-Oracle Domains (Beyond ML)](#2-generalized-mechanical-oracle-domains-beyond-ml)
3. [Where AutoResearch Breaks Down (And How to Adapt It)](#3-where-autoresearch-breaks-down-and-how-to-adapt-it)
4. [Split Discovery → Ratchet with `theory` and `lean`](#4-split-discovery--ratchet-with-theory-and-lean)
5. [Card Schema, Locked Oracles, and Append-Only Ledger](#5-card-schema-locked-oracles-and-append-only-ledger)
6. [Greedy vs. Beam Archive Mode (`epic.py exp ...`)](#6-greedy-vs-beam-archive-mode-epicpy-exp-)
7. [Safe Discard Isolation (No `git reset --hard` on `main`)](#7-safe-discard-isolation-no-git-reset---hard-on-main)
8. [Validation Rules & Anti-Goodhart Warnings](#8-validation-rules--anti-goodhart-warnings)
9. [Related Documentation](#9-related-documentation)

---

## 1. What `modules/experiments/` Gives You

Iterative optimization loops fail when agents edit the benchmark script itself, lose track of negative results, or clobber shared Git branches with `git reset --hard`. The optional `experiments` module locks your evaluation script by SHA-256 hash, records every attempt permanently in an append-only JSONL ledger, and restores failed edits cleanly.

Enable `modules/experiments/` only in repositories running empirical benchmarks or constructive optimization loops:

```sh
# Install or upgrade an existing EOS repository with the experiments module
python3 scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
```

This installs `eos/modules/experiments/` (`EXPERIMENTS_RULES.md`, `experiments.py`, `hooks.py`), adds `experiments` to `eos/eos_repo_config.yaml`, activates the `EXP` work-card stage, and registers `epic.py exp evaluate | compare | leaderboard` plus `snapshot["modules"]["experiments"]` (**Modules ▾ → Experiments** in the EOS Dashboard).

[↑ Back to Top](#table-of-contents)

---

## 2. Generalized Mechanical-Oracle Domains (Beyond ML)

AutoResearch is not limited to neural network training. It works on **any problem with a fast, deterministic, hard-to-game mechanical oracle** (`eval.py` or a shell verifier) that scores changes to declared `editable_paths` (typically a single `target.*` file).

| Domain | `oracle_type` | `editable_paths` | Deterministic Oracle (`eval_cmd`) | Target Metric (`metric_direction`) |
| :--- | :--- | :--- | :--- | :--- |
| **ML / LLM Training** | `benchmark` | `["train.py"]` | Fixed held-out validation eval script | `val_bpb` / `val_loss` (`min`) |
| **Lean 4 Proof Burndown** | `proof_kernel` | `["Proofs/Target.lean"]` | `lake build` + `sorry` / axiom counter | `sorry_count` (`min`) |
| **Extremal Math & Counterexamples** | `mechanical` | `["construction.py"]` | Exact admissibility checker + bound verifier | `bound_gap` or `violation_score` (`min` / `max`) |
| **Mathematical Physics & SymPy** | `mechanical` | `["ansatz.py"]` | Exact symbolic conservation laws, PDE residuals, held-out regimes | `pde_residual` (`min`) |
| **Circuit / Constructive Bounds** | `mechanical` | `["circuit.py"]` | Equivalence checker + gate/depth counter | `gate_count` / `depth` (`min`) |

[↑ Back to Top](#table-of-contents)

---

## 3. Where AutoResearch Breaks Down (And How to Adapt It)

Autonomous hill-climbing fails predictably outside its sweet spot. Watch for three common failure modes before launching an optimization wave:

1. **Open-Ended Conceptual Theorizing:** When a problem lacks a crisp, fast scalar verifier (such as inventing a new mathematical definition or debating system architecture), trial-and-error loops spin without signal.
2. **Goodhart Hacking via LLM-as-Judge:** Putting a subjective LLM-as-judge scalar score inside `eval.py` breaks down over 20–50 rounds because candidates mutate outputs to flatter the judge prompt rather than solving the real problem. `epic.py validate` emits an explicit anti-Goodhart warning whenever subjective LLM-judge patterns appear in `metric_name`, `eval_cmd`, or the eval script.
3. **Local Optima on Rugged Landscapes:** Purely `greedy` selection discards promising structural leaps whenever an intermediate refactor temporarily worsens the scalar metric before paying off in the next wave.

### Concrete Adaptations Built Into `modules/experiments/`

- **Top-$k$ Beam Archive Mode (`--strategy beam --beam-width 3`):** Preserves the top-$k$ distinct candidates with `keep_decision: beam_keep` so multi-step paradigm shifts survive non-monotonic valleys.
- **Locked Oracle Integrity (`eval_script_sha256`):** Pins the SHA-256 of the eval script before execution and during `epic.py validate`. Any oracle edit fails loudly, and `editable_paths` may never overlap the eval script.
- **Configurable Scope & Timeouts (`editable_paths`, `timeout_sec`):** Keeps each wave bounded to explicit files and strict wall-clock budgets.

[↑ Back to Top](#table-of-contents)

---

## 4. Split Discovery → Ratchet with `theory` and `lean`

In scientific and formal-methods projects, pure hill-climbing works best **after** conceptual framing has already produced a concrete candidate structure and verifier. Composing `modules: [theory, experiments]` — and `lean` for Lean 4 proof burndown — splits exploration cleanly into two phases:

1. **Discovery Phase ([Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)):** Propose hypotheses (`IDE-*`), record derivations and notes (`NOT-*`), debate alternatives with `supports`, `contradicts`, and `refutes`, and bind findings in `_eos/audit/claims.yaml`.
2. **Ratchet Phase (`modules/experiments/` & [Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)):** Once a hypothesis yields a concrete constructive ansatz, bound, or tactic skeleton (`target.*`) paired with a deterministic oracle, hand it to `EXP-*` cards linked via `supports: [IDE-H1]` or `related: [S2-T1]`.
3. **Permanent Dead-End Memory:** Every run — including failures and regressions — is appended to `_eos/experiments/ledger.jsonl` so subsequent waves never re-test dead ends.

[↑ Back to Top](#table-of-contents)

---

## 5. Card Schema, Locked Oracles, and Append-Only Ledger

Every `EXP-*` card tracks its oracle, editable scope, baseline, and ratchet decision in typed YAML front matter (`CARD_SCHEMA`) so `epic.py validate --strict` verifies experiment integrity automatically.

### Typed `EXP-*` Front-Matter Fields

| Field | Type | Description |
| :--- | :--- | :--- |
| `metric_name` | `str` | Scalar metric identifier |
| `metric_direction` | `enum:min,max` | Direction of strict improvement |
| `strategy` | `enum:greedy,beam` | Selection strategy (`greedy` or `beam`) |
| `beam_width` | `int` | Archive width in `beam` mode (default `3`) |
| `oracle_type` | `enum:mechanical,benchmark,proof_kernel` | Deterministic verifier category |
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

### Append-Only Ledger (`<EPIC>/_eos/experiments/ledger.jsonl`)

Every `epic.py exp evaluate` run appends one JSON line to `<EPIC>/_eos/experiments/ledger.jsonl`, preserving both wins and discarded dead ends across waves:

| Ledger Field Group | Recorded Keys |
| :--- | :--- |
| **Run identity & timing** | `timestamp`, `epic`, `card_id`, `wave`, `parent_exp`, `wall_time_sec` |
| **Oracle & Git provenance** | `oracle_type`, `oracle_sha256`, `baseline_sha`, `commit_sha`, `editable_paths` |
| **Scoring & ratchet verdict** | `strategy`, `metric_name`, `metric_direction`, `baseline_value`, `candidate_value`, `delta`, `keep_decision` |
| **Inputs & diagnostics** | `params`, `error` |

[↑ Back to Top](#table-of-contents)

---

## 6. Greedy vs. Beam Archive Mode (`epic.py exp ...`)

Choose **`greedy`** mode when a single scalar metric rises smoothly and you want only the single best improvement kept each wave. Choose **`beam`** mode when intermediate refactors can dip before unlocking a breakthrough, keeping the top-$k$ distinct candidates across waves.

```sh
# 1. Scaffold a full AutoResearch wave or create individual EXP-* cards
python3 eos/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss --var metric_direction=min
python3 eos/epic.py new EXP-01 --epic specs/EPIC_001_EXP --title "Baseline ansatz tweak" --stage EXP

# 2. Evaluate wave 1 in greedy mode (marks best strictly improving candidate keep; others discard + done)
python3 eos/epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --strategy greedy --restore-discard

# 3. Evaluate wave 2 in beam archive mode (retains top-3 distinct candidates as beam_keep)
python3 eos/epic.py exp evaluate --wave 2 --epic specs/EPIC_001_EXP --strategy beam --beam-width 3

# 4. Compare two runs or inspect the leaderboard
python3 eos/epic.py exp compare EXP-01 EXP-02 --epic specs/EPIC_001_EXP
python3 eos/epic.py exp leaderboard --epic specs/EPIC_001_EXP --json
```

[↑ Back to Top](#table-of-contents)

---

## 7. Safe Discard Isolation (No `git reset --hard` on `main`)

> [!CAUTION]
> **Never run `git reset --hard HEAD~1` on `main` or shared checkouts.** In multi-agent or shared working trees, a hard reset destroys sibling work, uncommitted notes, and EOS ledgers.

`modules/experiments/` enforces non-destructive isolation so failed candidates can be rolled back safely:

- **Use disposable branches or worktrees:** Run active AutoResearch loops on a dedicated branch or isolated `git worktree` (such as `exp/<slug>`).
- **Use `--restore-discard`:** Before running `eval_cmd`, EOS captures an in-memory snapshot of **only** the declared `editable_paths`. On `discard`, it restores solely those files (or falls back to targeted `git checkout <baseline_sha> -- <editable_path>`), leaving `main`, unrelated edits, and `_eos/experiments/ledger.jsonl` untouched.

[↑ Back to Top](#table-of-contents)

---

## 8. Validation Rules & Anti-Goodhart Warnings

`epic.py validate` enforces the following invariants whenever `modules: [experiments]` is enabled:

1. **Strict Ratchet Monotonicity:** `keep_decision: keep` fails validation unless `candidate_value` strictly improves over `baseline_value` in `metric_direction` (or the card cites an explicit `D-YYYYMMDD-NN` override decision in `decisions:`).
2. **Wave Caps:** At most `1` `keep` card per wave in `greedy` mode, and at most `beam_width` `beam_keep` cards per wave in `beam` mode.
3. **Locked Oracle Integrity:** If `eval_script_sha256` is pinned, its digest must match the resolved `eval_cmd` script on disk, and `editable_paths` must not overlap the eval script.
4. **Anti-Goodhart & Unpinned Warnings:** Validation warns if an `eval_cmd` script lacks a pinned `eval_script_sha256` or if subjective LLM-as-judge indicators appear.

[↑ Back to Top](#table-of-contents)

---

## 9. Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** · **[Experiments Module Rules](../../modules/experiments/EXPERIMENTS_RULES.md)**
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Using the `autoresearch` blueprint and `autoresearch-run` card template.
- **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — Upstream hypothesis discovery before handing off to an AutoResearch ratchet.
- **[Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Using `proof_kernel` oracles and multi-agent Lean 4 formalization.
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** · **[User Guide](../USER_GUIDE.md)** · **[Vocabulary](../VOCABULARY.md)**

[↑ Back to Top](#table-of-contents)
