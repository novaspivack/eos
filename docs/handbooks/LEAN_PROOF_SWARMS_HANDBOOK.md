# Large-Scale Lean 4 Proof Swarms Handbook

This handbook explains how to run 5–100+ agent Lean 4 formalization swarms safely on EOS using the optional `lean` module. It is written for formalization leads and multi-agent swarm coordinators who need disjoint file ownership, automated soundness and anti-vacuity auditing, dead-branch pruning, and supply-chain protection for `lakefile.lean`.

## Table of Contents

1. [Why Lean 4 Proof Swarms Need Mechanical Guardrails](#1-why-lean-4-proof-swarms-need-mechanical-guardrails)
2. [Installation & Configuration (`--with-module lean`)](#2-installation--configuration---with-module-lean)
3. [3-Layer Interface-First Proof Layout](#3-3-layer-interface-first-proof-layout)
4. [DAG Sync & Two-Stage Pipeline (`lean-sorry-fill` → `lean-audit`)](#4-dag-sync--two-stage-pipeline-lean-sorry-fill--lean-audit)
5. [Soundness, Axiom Whitelist & Anti-Vacuity Auditing](#5-soundness-axiom-whitelist--anti-vacuity-auditing)
6. [Load-Bearing Reachability & Non-Destructive Dead-Branch Pruning](#6-load-bearing-reachability--non-destructive-dead-branch-pruning)
7. [Lakefile Supply-Chain Security & Sandboxed PR Verification](#7-lakefile-supply-chain-security--sandboxed-pr-verification)
8. [Dashboard Projection & Knowledge Graph (`snapshot["modules"]["lean"]`)](#8-dashboard-projection--knowledge-graph-snapshotmoduleslean)
9. [End-to-End Proof Swarm Campaign Playbook](#9-end-to-end-proof-swarm-campaign-playbook)
10. [Related Documentation](#10-related-documentation)

---

## 1. Why Lean 4 Proof Swarms Need Mechanical Guardrails

Unconstrained multi-agent Lean 4 formalization campaigns fail in four predictable ways. Without strict structural isolation, parallel provers overwrite one another, weaken theorem statements, or smuggle unsound axioms into passing builds.

1. **Monolithic file gridlock & `.olean` rebuild storms:** Dozens of provers editing one shared `.lean` file collide constantly and trigger $O(N)$ full-project recompiles.
2. **Statement weakening (moving the goalposts):** A prover simplifies a target theorem's statement instead of proving it.
3. **Silent soundness cheats & vacuous proofs:** Provers introduce `sorry`, `admit`, custom `axiom`, `native_decide`, `unsafe`, `@[implemented_by]`, `@[csimp]`, or prove vacuous statements (`False → P`, contradictory hypotheses, `n < 0` on `Nat`, conclusion identical to a premise).
4. **Lakefile supply-chain RCE:** Untrusted `lakefile.lean` or `lakefile.toml` scripts, `IO.Process`, `@[extern]`, `precompileModules`, or unpinned git dependencies execute arbitrary host code during `lake build` or IDE LSP hover.

EOS's `lean` module closes all four gaps with zero-dependency static scanners, disjoint card partitioning, optional sandboxed `lake env lean --stdin` kernel checks, and Lakefile RCE traps inside `eos verify-repo --strict`.

[↑ Back to Top](#table-of-contents)

---

## 2. Installation & Configuration (`--with-module lean`)

The `lean` module is opt-in and off by default so code-only repositories carry zero Lean overhead. Enable it only in repositories that formalize theorems in Lean 4:

```sh
# 1. Fresh EOS install with the Lean 4 proof swarm module enabled
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --with-module lean

# 2. Add the Lean module to an existing EOS repository
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --upgrade --with-module lean
```

Configure `lean:` settings in `eos/eos_repo_config.yaml` to point at your Lean package root, locked interface patterns, and top-level goal theorems:

```yaml
modules: [lean]
strict_path_locks: true

lean:
  root: "formal/lean"           # Directory containing lakefile.lean / *.lean
  locked_paths:
    - "*Defs.lean"
    - "*Stmt.lean"
    - "**/*Defs.lean"
    - "**/*Stmt.lean"
  goal_theorems:
    - "MainTheorem"
  allow_tactic_dirs:
    - "Tactics"
  require_lake_axioms: false    # Set true in CI environments with Lean 4 installed
```

Add the one-line module rule pointer to your repository's `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules`:

> Large-scale Lean 4 proof swarm work follows `eos/modules/lean/LEAN_RULES.md` (EOS optional module `lean`).

[↑ Back to Top](#table-of-contents)

---

## 3. 3-Layer Interface-First Proof Layout

Large Lean swarms avoid merge conflicts by separating stable definitions and theorem statements from parallel proof leaves. Structure every Lean 4 swarm repository into three strict dependency layers:

```text
formal/lean/
  lakefile.lean                 # Protected (DEFAULT_PROTECTED_PATHS); no scripts/FFI
  lean-toolchain                # Pinned Lean 4 toolchain version
  CoreDefs.lean                 # Layer 1 (LOCKED): core types & definitions
  TargetStmt.lean               # Layer 1 (LOCKED): target theorem statements
  Proofs/
    SubA/Lemma1.lean            # Layer 2 (DISJOINT): owned exclusively by LN-P-SubA-Lemma1
    SubB/Lemma2.lean            # Layer 2 (DISJOINT): owned exclusively by LN-P-SubB-Lemma2
  Assembly.lean                 # Layer 3 (ASSEMBLY): imports audited leaves to prove MainTheorem
```

### Frozen Interface Enforcement

- **Locked interface patterns:** Files matching `lean.locked_paths` (`*Defs.lean` and `*Stmt.lean`) are **frozen** once locked.
- **Sync refusal on unready interfaces:** `epic.py lean sync` refuses to assign locked files to prover cards and errors if any locked file contains `sorry` or `admit`.
- **Human-decision gate:** `epic.py validate` rejects any fast-prover (`prover_tier: fast`), smart-reviewer (`smart`), or `architect` card whose `owns_paths` or `lean_file` hits a locked path — as well as direct unapproved disk edits to locked files (`require_human`) — unless the card cites an explicit human `D-YYYYMMDD-NN` decision in `decisions:`.

[↑ Back to Top](#table-of-contents)

---

## 4. DAG Sync & Two-Stage Pipeline (`lean-sorry-fill` → `lean-audit`)

Instead of manually creating cards for dozens of Lean files, run `epic.py lean sync` to parse your Lean project, build the module import DAG and declaration reference DAG, verify acyclicity, and materialize disjoint `LN-*` cards. The lexical parser strips nested `/- ... -/` and `--` comments, raw strings (`r#"..."#`), and escaped char literals before building the DAG.

```sh
# 1. Materialize 2-stage LN-* cards from your Lean 4 import and declaration DAG
python3 eos/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem

# 2. Preview generated cards and dependencies without writing files
python3 eos/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem --dry-run --json
```

### How the 2-Stage Pipeline Works

For each non-locked proof file `Proofs/SubA/Lemma1.lean`, `lean sync` creates two sequenced `LN-*` cards:

1. **Stage 1 — Fast-Prover (`LN-P-*`, `prover_tier: fast`):** Exclusively owns `owns_paths: ["formal/lean/Proofs/SubA/Lemma1.lean"]` and discharges `sorry` placeholders using the `lean-sorry-fill` workflow. Its `depends_on:` points to the **Smart-Reviewer (`LN-A-*`)** cards of upstream imported proof files so downstream provers never build on unaudited lemmas.
2. **Stage 2 — Smart-Reviewer (`LN-A-*`, `prover_tier: smart`):** Holds `owns_paths: []` (zero path overlap) and `depends_on: ["LN-P-*"]`. A stronger reviewer model runs the `lean-audit` workflow to verify zero cheats, zero vacuity, `#print axioms`, and `axioms_checked: true`.

Pass `--single-stage` if you want single-stage prover cards only, or instantiate the full campaign skeleton from the built-in loop blueprint:

```sh
# Instantiate the built-in Lean proof campaign blueprint
python3 eos/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_LEN --var goal_theorem=MainTheorem
```

### Typed `LN-*` Front-Matter Fields (`CARD_SCHEMA`)

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `lean_file` | `str` | Repo-relative path to the owned `.lean` file (required when marking `done` unless human `D-*` exception is cited) |
| `lean_decls` | `list[str]` | Qualified Lean declaration names in that file |
| `sorry_count` | `int` | Count of `sorry` or `admit` sites remaining |
| `axioms_checked` | `bool` | `true` only after `#print axioms` verification |
| `load_bearing` | `bool` | Reachable via backward BFS from `goal_theorems` |
| `prover_tier` | `enum:fast,smart,architect` | Pipeline tier assigned to the card |

[↑ Back to Top](#table-of-contents)

---

## 5. Soundness, Axiom Whitelist & Anti-Vacuity Auditing

Passing `lake build` is not enough when AI agents write proofs — an agent can still satisfy the compiler using `sorry`, custom axioms, or vacuous hypotheses. Run the soundness and anti-vacuity audit on demand or before marking any `LN-*` card `done`.

```sh
# 1. Pure-stdlib static audit (runs anywhere, no Lean binary required)
python3 eos/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --strict

# 2. Full audit including sandboxed `lake env lean --stdin` #print axioms check
python3 eos/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --lake --strict --json
```

### Static Soundness Bans

`lean_audit.py` strips nested comments, strings, and guillemets (`«...»`), then blocks all soundness cheats:

| Banned Construct | Risk Prevented |
| :--- | :--- |
| `sorry`, `admit`, `sorryAx` | Incomplete or admitted proofs |
| Custom `axiom` declarations | Unproven axioms smuggled into proofs |
| `native_decide`, `Lean.ofReduceBool`, `reduceBool`, `trustCompiler` | Trusting unverified compiled C/LLVM evaluation |
| `unsafe`, `@[implemented_by]`, `@[extern]` | Runtime override or FFI backdoors |
| `@[csimp]` | Compiler-only lemma substitution outside kernel checking |
| `partial` in proof-relevant defs | Non-terminating or unsound definitions |
| `elab`, `elab_rules`, `macro`, `macro_rules` outside `lean.allow_tactic_dirs` | Untrusted metaprogramming synthesizing `sorryAx` |

### Kernel `#print axioms` Verification

With `--lake`, `lean_audit.py` pipes `import ...` and `#print axioms <Goal>` into `lake env lean --stdin` (zero workspace writes) and asserts only standard Lean axioms appear:

```text
axioms(Goal) ⊆ {propext, Classical.choice, Quot.sound}
```

When `lake` is not installed on a machine, `check_axioms_with_lake()` degrades gracefully (`available: false`, `checked: false`) while keeping all static soundness, vacuity, and DAG gates active (unless `lean.require_lake_axioms: true` is configured for strict CI).

### Vacuity, Signature Drift & Unused Premise Checks

`scan_vacuity()` catches seven subtle ways a proof can look green while proving nothing useful:

1. **Uninhabited premises:** Hypotheses like `False → P`, `Empty → P`, or `(h : False)`.
2. **Conclusion-as-premise:** Tautologies like `(h : P) : P`.
3. **Contradictory literal hypotheses:** Incompatible assumptions such as `(h1 : P) (h2 : ¬P)` or `(h1 : x = y) (h2 : x ≠ y)`.
4. **Unsatisfiable `Nat` bounds:** Impossible constraints such as `(n : Nat) (h : n < 0)`.
5. **Trivial goals:** Target theorems concluding `: True`.
6. **Signature drift:** Theorem signatures in proof files diverging from frozen `*Stmt.lean`.
7. **Unused named hypotheses:** Named premises `(h_unused : Q)` never referenced in later types, conclusion, or proof body.

`epic.py validate` enforces the soundness and anti-vacuity gate on every `done` Lean card automatically, backed by the formally verified `LeanProofAuditMatrix.lean` decision table (`48` states, `5` theorems, `0 sorry`) and `scripts/check_eos_invariants.py`.

[↑ Back to Top](#table-of-contents)

---

## 6. Load-Bearing Reachability & Non-Destructive Dead-Branch Pruning

During exploratory proof search, swarms frequently create helper lemmas that turn out not to be needed for the final assembly theorem. Burning tokens polishing unreachable lemmas wastes quota and slows convergence.

Run `epic.py lean prune` to trace **backward BFS** from `goal_theorems` across the declaration DAG and park dead branches safely without deleting code:

```sh
# 1. Preview dead-branch classification without modifying any cards
python3 eos/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem --dry-run

# 2. Tag unreachable cards `dead-branch`, set `load_bearing: false`, and defer unclaimed todo cards
python3 eos/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem
```

- **Zero autonomous deletions:** `prune` never deletes `.lean` files or EOS cards.
- **Reversible parking:** Unreachable `todo` cards are tagged `dead-branch` and moved to `status: deferred`. If a later refactor connects them back to a goal theorem, re-running `lean prune` or `lean sync` restores `load_bearing: true` and removes the `dead-branch` tag.

[↑ Back to Top](#table-of-contents)

---

## 7. Lakefile Supply-Chain Security & Sandboxed PR Verification

In Lean 4, simply opening a repository in an editor or running `lake build` can execute arbitrary code inside `lakefile.lean` or `lakefile.toml`. Before opening or building an external Lean 4 repository or PR, verify supply-chain safety out-of-repo and build inside a network-disabled container:

1. **Scan `lakefile.lean` and `lakefile.toml` traps:** Running strict repository verification (`epic.py verify-repo`) invokes `_scan_lean_traps()` across both Lakefile formats:

| Lakefile Trap Category | Blocked Constructs |
| :--- | :--- |
| **Build-time execution & I/O** | `IO.Process`, `IO.FS`, `script`, `[[lean_script]]` |
| **Native libraries & compiler flags** | `@[extern]`, `precompileModules`, `[[extern_lib]]`, `dynlibs`, `plugins`, `moreLinkArgs`, `moreLeancArgs`, `moreServerArgs`, `moreGlobalServerArgs` |
| **Unpinned dependencies** | `from git "..."` missing a commit SHA pin or using mutable refs like `main` / `master` |

2. **Protected paths:** `lakefile.lean` and `lakefile.toml` belong to `DEFAULT_PROTECTED_PATHS` (`eos_security.py`), so peer cards touching them raise `DangerousCardError` until explicitly approved by a human.
3. **Network-isolated builds:** Always run untrusted external Lean builds inside an isolated sandbox with networking disabled:

```sh
# 1. Verify Lakefile and repo supply-chain safety before opening or building
python3 eos/epic.py verify-repo --strict

# 2. Build untrusted Lean PRs inside a network-isolated container sandbox
python3 eos/epic.py sandbox run --network=none -- lake build
```

[↑ Back to Top](#table-of-contents)

---

## 8. Dashboard Projection & Knowledge Graph (`snapshot["modules"]["lean"]`)

Inspect live proof burndown and soundness health from the CLI or inside the EOS Dashboard (**Modules ▾ → Lean**):

```sh
# Print live Lean sorry burndown, load-bearing graph, and audit findings as JSON
python3 eos/epic.py lean status --repo . --json
```

When `modules: [lean]` is enabled, `streams.collect_repo_snapshot()` mounts a structured projection under `snapshot["modules"]["lean"]`:

| Snapshot Field | Contents |
| :--- | :--- |
| `summary` | Counts for `total_files`, `locked_files`, `total_decls`, `proved_decls`, `sorry_count`, `sorry_files`, `load_bearing_decls`, `dead_branch_decls`, `total_cards`, `done_cards`, `axioms_checked_cards`, `completion_pct`, `soundness_errors`, `vacuity_warnings`, and `cycle_count` |
| `sorry_burndown` | Per-file breakdown of declarations, `sorry_count`, `load_bearing`, and `locked` status |
| `load_bearing_graph` | Declaration `nodes` and `uses_decl` `edges` |
| `cards` | `LN-*` card progress (`prover_tier`, `axioms_checked`, `load_bearing`, `dead_branch`) |
| `card_kg_edges` | Knowledge Graph links (`proves_file`, `proves_decl`, `audits`) connecting EOS cards to Lean files and theorems |

[↑ Back to Top](#table-of-contents)

---

## 9. End-to-End Proof Swarm Campaign Playbook

Use this sequence to launch and verify a Lean 4 formalization campaign from cold start to strict checkpoint:

```sh
# 1. Verify repository supply-chain and Lakefile safety first
python3 eos/epic.py verify-repo --strict

# 2. Initialize epic and lock frozen *Defs.lean / *Stmt.lean interfaces
python3 eos/epic.py init --epic specs/EPIC_001_LEN --id EPIC_001_LEN --title "Formalize MainTheorem"

# 3. Sync Lean 4 DAG into disjoint 2-stage LN-* cards (Fast-Prover -> Smart-Reviewer)
python3 eos/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem
python3 eos/epic.py render --epic specs/EPIC_001_LEN

# 4. Dispatch Fast-Prover swarm on ready LN-P-* cards (exclusive owns_paths)
python3 eos/epic.py ready --epic specs/EPIC_001_LEN

# 5. Prune dead branches once assembly structure settles
python3 eos/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem

# 6. Smart-Reviewer soundness, anti-vacuity & #print axioms gate
python3 eos/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --lake --strict

# 7. Checkpoint & verify strict EOS invariants
python3 eos/epic.py checkpoint --epic specs/EPIC_001_LEN
```

[↑ Back to Top](#table-of-contents)

---

## 10. Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** · **[Lean Module Rules](../../modules/lean/LEAN_RULES.md)**
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — How EOS verifies its own safety matrices in Lean 4 and TLA+.
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — Combining `lean` (`proof_kernel` oracle) with AutoResearch `sorry` burndown loops.
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Using the `lean-proof-campaign` blueprint and `lean-sorry-fill` / `lean-audit` card templates.
- **[Security Model](../../SECURITY.md)** · **[User Guide](../USER_GUIDE.md)** · **[Vocabulary](../VOCABULARY.md)**

[↑ Back to Top](#table-of-contents)
