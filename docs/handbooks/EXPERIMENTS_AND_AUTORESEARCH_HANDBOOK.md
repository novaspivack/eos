# SwarmCNS™ Experiments & AutoResearch Handbook

This handbook explains how to run Git-native benchmark ledgers and Karpathy-style mechanical-oracle AutoResearch optimization ratchets with locked evaluation scripts, greedy or beam-archive selection, and safe discard isolation. It is written for both engineers new to automated optimization loops and ML researchers or formalization leads using the optional `experiments` module.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

A **Karpathy-style mechanical-oracle AutoResearch ratchet** is a tight, automated hill-climbing loop: an AI agent edits a declared target file (such as `train.py` or an ansatz script), runs a fast, deterministic scoring script (the **mechanical oracle**), keeps the change if and only if the target metric strictly improves (**ratchet**), and reverts failed attempts cleanly while keeping a permanent log of every experiment.

Without structural guardrails, autonomous optimization loops break down in three ways: agents edit the evaluation script itself to inflate scores (**Goodhart hacking**), repeat dead-end ideas because negative results disappear from chat history, or run `git reset --hard` on shared branches and wipe out another agent's work.

**Core mental model — Locked Oracle + Append-Only Ledger + Non-Destructive Rollback:** The optional `experiments` module (`modules/experiments/`) locks your evaluation script by SHA-256 hash (`eval_script_sha256`), records every win and discarded regression in an append-only JSONL ledger (`_eos/experiments/ledger.jsonl`), and restores failed edits only inside declared `editable_paths` via `--restore-discard` or isolated `exp/<slug>` worktrees. It supports both **greedy** mode (keep the single best winner per wave) and **beam** archive mode (keep the top-$k$ distinct candidates across rugged landscapes).

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

AutoResearch works on **any problem with a fast, deterministic, hard-to-game mechanical oracle** (`eval.py` or a shell verifier) that scores changes to declared `editable_paths` (typically one `target.*` file):

| Domain | `oracle_type` | `editable_paths` | Deterministic Oracle (`eval_cmd`) | Target Metric (`metric_direction`) |
| :--- | :--- | :--- | :--- | :--- |
| **ML / LLM Training** | `benchmark` | `["train.py"]` | Fixed held-out validation eval script | `val_bpb` / `val_loss` (`min`) |
| **Lean 4 Proof Burndown** | `proof_kernel` | `["Proofs/Target.lean"]` | `lake build` + `sorry` / axiom counter | `sorry_count` (`min`) |
| **Extremal Math & Counterexamples** | `mechanical` | `["construction.py"]` | Exact admissibility checker + bound verifier | `bound_gap` or `violation_score` (`min` / `max`) |
| **Mathematical Physics & SymPy** | `mechanical` | `["ansatz.py"]` | Exact symbolic conservation laws, PDE residuals, held-out regimes | `pde_residual` (`min`) |
| **Circuit / Constructive Bounds** | `mechanical` | `["circuit.py"]` | Equivalence checker + gate/depth counter | `gate_count` / `depth` (`min`) |

**When NOT to use `modules/experiments/`:** Avoid trial-and-error ratchets for open-ended conceptual theorizing (use `modules/theory/` first for **Split Discovery → Ratchet**) or subjective **LLM-as-judge** scalar scores inside `eval.py`, which agents reliably hack over 20–50 rounds.

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose an ML engineer wants two parallel agents to minimize validation loss (`val_loss`) in `train.py` against a locked held-out evaluator `eval.py`:

1. **Scaffold the AutoResearch wave (`autoresearch` blueprint):** In `specs/EPIC_001_EXP`, the coordinator applies the `autoresearch` blueprint (`metric_name=val_loss`, `metric_direction=min`) and pins `eval.py`'s SHA-256 digest inside `eval_script_sha256` on `EXP-01` and `EXP-02` (`editable_paths: ["train.py"]`, `baseline_value: 2.41`).
2. **Wave 1 (`greedy` ratchet):** Agent A modifies learning-rate warmup in `train.py` on `EXP-01` (`val_loss = 2.34`), while Agent B tests an optimizer tweak on `EXP-02` in an isolated worktree (`val_loss = 2.48`). Running `epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --strategy greedy --restore-discard` verifies `eval.py`'s SHA-256 hasn't changed, marks `EXP-01` as `keep_decision: keep`, marks `EXP-02` as `keep_decision: discard` + `done`, and restores only `train.py` on the discarded checkout without touching `_eos/experiments/ledger.jsonl` or `main`.
3. **Wave 2 (`beam` archive for a rugged refactor):** Next, the team wants to test multi-step architectural changes that might temporarily dip before paying off. Running `epic.py exp evaluate --wave 2 --epic specs/EPIC_001_EXP --strategy beam --beam-width 3` preserves the top-3 distinct candidates (`keep_decision: beam_keep`).
4. **Inspect ledger & Dashboard:** Both wins and failures remain permanently logged in `specs/EPIC_001_EXP/_eos/experiments/ledger.jsonl`. Running `epic.py exp compare EXP-01 EXP-02` or opening **Modules ▾ → Experiments** in the SwarmCNS Dashboard renders the live leaderboard, wave frontier, and metric deltas.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Install and Enable `--with-module experiments`

Enable `modules/experiments/` only in repositories running empirical benchmarks or constructive optimization loops:

```sh
# Install or upgrade an existing SwarmCNS repository with the experiments module
python3 scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
```

This installs `eos/modules/experiments/` (`EXPERIMENTS_RULES.md`, `experiments.py`, `hooks.py`), adds `experiments` to `eos/cns_repo_config.yaml`, activates the `EXP` work-card stage, and registers `epic.py exp evaluate | compare | leaderboard` plus `snapshot["modules"]["experiments"]` (**Modules ▾ → Experiments** in the SwarmCNS Dashboard).

### Step 2: Frame Open Questions First (`theory` → `experiments`)

If your domain still needs conceptual framing (such as choosing an ansatz family or proving admissibility conditions), start in `modules/theory/` (**Split Discovery → Ratchet**) and hand off to `EXP-*` cards once a concrete `target.*` file and deterministic verifier exist.

### Step 3: Scaffold `EXP-*` Cards & Pin Your Locked Oracle

Apply the built-in `autoresearch` loop blueprint or create individual `EXP-*` cards with `eval_script_sha256` pinned to your evaluator script and `editable_paths` disjoint from it:

```sh
# 1. Scaffold a full AutoResearch wave or create individual EXP-* cards
python3 eos/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss --var metric_direction=min
python3 eos/epic.py new EXP-01 --epic specs/EPIC_001_EXP --title "Baseline ansatz tweak" --stage EXP
```

### Step 4: Evaluate Wave 1 in `greedy` Mode with Safe Discard Isolation

Run experiments on a dedicated branch or isolated worktree (`exp/<slug>`), and pass `--restore-discard` so discarded edits restore only `editable_paths`:

```sh
# Evaluate wave 1 in greedy mode (marks best strictly improving candidate keep; others discard + done)
python3 eos/epic.py exp evaluate --wave 1 --epic specs/EPIC_001_EXP --strategy greedy --restore-discard
```

### Step 5: Use Top-$k$ `beam` Archive Mode on Rugged Landscapes

When intermediate structural refactors temporarily worsen the scalar metric before unlocking a larger gain, switch to `beam` archive mode:

```sh
# Evaluate wave 2 in beam archive mode (retains top-3 distinct candidates as beam_keep)
python3 eos/epic.py exp evaluate --wave 2 --epic specs/EPIC_001_EXP --strategy beam --beam-width 3
```

### Step 6: Compare Runs, Inspect the Leaderboard, and Validate

Review deltas across candidates, inspect the append-only leaderboard, and verify strict ratchet invariants:

```sh
# Compare two runs, inspect the leaderboard, and validate strictly
python3 eos/epic.py exp compare EXP-01 EXP-02 --epic specs/EPIC_001_EXP
python3 eos/epic.py exp leaderboard --epic specs/EPIC_001_EXP --json
python3 eos/epic.py validate --strict --epic specs/EPIC_001_EXP
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Where AutoResearch Breaks Down (And How to Adapt It)

Autonomous hill-climbing fails predictably outside its sweet spot. Watch for three common failure modes before launching an optimization wave:

1. **Open-Ended Conceptual Theorizing:** When a problem lacks a crisp, fast scalar verifier (such as inventing a new mathematical definition or debating system architecture), trial-and-error loops spin without signal.
2. **Goodhart Hacking via LLM-as-Judge:** Putting a subjective LLM-as-judge scalar score inside `eval.py` breaks down over 20–50 rounds because candidates mutate outputs to flatter the judge prompt rather than solving the real problem. `epic.py validate` emits an explicit anti-Goodhart warning whenever subjective LLM-judge patterns appear in `metric_name`, `eval_cmd`, or the eval script.
3. **Local Optima on Rugged Landscapes:** Purely `greedy` selection discards promising structural leaps whenever an intermediate refactor temporarily worsens the scalar metric before paying off in the next wave.

Concrete adaptations built into `modules/experiments/`:

- **Top-$k$ Beam Archive Mode (`--strategy beam --beam-width 3`):** Preserves the top-$k$ distinct candidates with `keep_decision: beam_keep` so multi-step paradigm shifts survive non-monotonic valleys.
- **Locked Oracle Integrity (`eval_script_sha256`):** Pins the SHA-256 of the eval script before execution and during `epic.py validate`. Any oracle edit fails loudly, and `editable_paths` may never overlap the eval script.
- **Configurable Scope & Timeouts (`editable_paths`, `timeout_sec`):** Keeps each wave bounded to explicit files and strict wall-clock budgets.

### Split Discovery → Ratchet with `theory` and `lean`

In scientific and formal-methods projects, pure hill-climbing works best **after** conceptual framing has already produced a concrete candidate structure and verifier. Composing `modules: [theory, experiments]` — and `lean` for Lean 4 proof burndown — splits exploration cleanly into two phases:

1. **Discovery Phase ([Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)):** Propose hypotheses (`IDE-*`), record derivations and notes (`NOT-*`), debate alternatives with `supports`, `contradicts`, and `refutes`, and bind findings in `_eos/audit/claims.yaml`.
2. **Ratchet Phase (`modules/experiments/` & [Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)):** Once a hypothesis yields a concrete constructive ansatz, bound, or tactic skeleton (`target.*`) paired with a deterministic oracle, hand it to `EXP-*` cards linked via `supports: [IDE-H1]` or `related: [S2-T1]`.
3. **Permanent Dead-End Memory:** Every run — including failures and regressions — is appended to `_eos/experiments/ledger.jsonl` so subsequent waves never re-test dead ends.

### Typed `EXP-*` Front-Matter Fields (`CARD_SCHEMA`)

Every `EXP-*` card tracks its oracle, editable scope, baseline, and ratchet decision in typed YAML front matter so `epic.py validate --strict` verifies experiment integrity automatically:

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

### Safe Discard Isolation (No `git reset --hard` on `main`)

> [!CAUTION]
> **Never run `git reset --hard HEAD~1` on `main` or shared checkouts.** In multi-agent or shared working trees, a hard reset destroys sibling work, uncommitted notes, and SwarmCNS ledgers.

`modules/experiments/` enforces non-destructive isolation so failed candidates can be rolled back safely:

- **Use disposable branches or worktrees:** Run active AutoResearch loops on a dedicated branch or isolated `git worktree` (such as `exp/<slug>`).
- **Use `--restore-discard`:** Before running `eval_cmd`, SwarmCNS captures an in-memory snapshot of **only** the declared `editable_paths`. On `discard`, it restores solely those files (or falls back to targeted `git checkout <baseline_sha> -- <editable_path>`), leaving `main`, unrelated edits, and `_eos/experiments/ledger.jsonl` untouched.

### Validation Rules, Anti-Goodhart Warnings & Troubleshooting

`epic.py validate` enforces the following invariants whenever `modules: [experiments]` is enabled:

1. **Strict Ratchet Monotonicity:** `keep_decision: keep` fails validation unless `candidate_value` strictly improves over `baseline_value` in `metric_direction` (or the card cites an explicit `D-YYYYMMDD-NN` override decision in `decisions:`).
2. **Wave Caps:** At most `1` `keep` card per wave in `greedy` mode, and at most `beam_width` `beam_keep` cards per wave in `beam` mode.
3. **Locked Oracle Integrity:** If `eval_script_sha256` is pinned, its digest must match the resolved `eval_cmd` script on disk, and `editable_paths` must not overlap the eval script.
4. **Anti-Goodhart & Unpinned Warnings:** Validation warns if an `eval_cmd` script lacks a pinned `eval_script_sha256` or if subjective LLM-as-judge indicators appear.

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `validate` rejects `keep_decision: keep` | `candidate_value` tied or worsened `baseline_value` in `metric_direction` | Mark `discard` or record an explicit `D-YYYYMMDD-NN` decision if overriding |
| `exp evaluate` refuses to run | `eval_script_sha256` drifted on disk or `editable_paths` overlaps the eval script | Restore the locked eval script (or re-pin intentionally) and keep `editable_paths` separate |
| Anti-Goodhart warning during validation | Subjective LLM-judge pattern detected in `metric_name` or `eval_cmd`, or missing `eval_script_sha256` | Replace subjective judges with a deterministic mechanical verifier and pin its SHA-256 |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** · **[Experiments Module Rules](../../modules/experiments/EXPERIMENTS_RULES.md)**
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Using the `autoresearch` blueprint and `autoresearch-run` card template.
- **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — Upstream hypothesis discovery before handing off to an AutoResearch ratchet.
- **[Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)** — Using `proof_kernel` oracles and multi-agent Lean 4 formalization.
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** · **[User Guide](../USER_GUIDE.md)** · **[Vocabulary](../VOCABULARY.md)**

[↑ Back to Top](#table-of-contents)
