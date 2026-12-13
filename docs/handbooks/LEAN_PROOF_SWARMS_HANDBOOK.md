# Large-Scale Lean 4 Proof Swarms Handbook

This handbook explains how to coordinate 5–100+ parallel AI agents in Lean 4 formalization campaigns safely on SwarmCNS™ using the optional `lean` module. It serves both builders new to formal theorem proving and swarm coordinators who need strict file isolation, automated soundness and anti-vacuity auditing, dead-branch pruning, and supply-chain security for `lakefile.lean`.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

**Lean 4** is a programming language and interactive theorem prover in which a small mathematical kernel mechanically verifies every step of a proof. A **Lean 4 proof swarm** divides a large formalization target (such as a research paper or protocol safety proof) into dozens of smaller lemma files so 5–100+ AI agents can prove pieces in parallel.

Unconstrained multi-agent Lean campaigns fail in four predictable ways:

1. **Monolithic file gridlock & `.olean` rebuild storms:** Dozens of provers editing one shared `.lean` file collide constantly and trigger $O(N)$ full-project recompiles of compiled Lean artifacts (`.olean` files).
2. **Statement weakening (moving the goalposts):** A prover simplifies a target theorem's statement instead of proving the actual target.
3. **Silent soundness cheats & vacuous proofs:** Provers introduce incomplete proof placeholders (`sorry`, `admit`), custom `axiom` declarations, unverified compiler shortcuts (`native_decide`, `unsafe`, `@[implemented_by]`, `@[csimp]`), or **vacuous proofs** that look green while proving nothing useful (`False → P`, contradictory hypotheses, `n < 0` on `Nat`, or concluding a premise verbatim).
4. **Lakefile supply-chain RCE:** Untrusted `lakefile.lean` or `lakefile.toml` build scripts (`IO.Process`, `@[extern]`, `precompileModules`, or unpinned git dependencies) execute arbitrary code on your machine during `lake build` or even when an editor opens the project.

**Core mental model — 3-Layer Interface-First Layout + 2-Stage Pipeline:** Freeze core definitions (`*Defs.lean`) and target theorem statements (`*Stmt.lean`) in Layer 1, assign each independent leaf proof file in Layer 2 exclusively to one Fast-Prover (`LN-P-*`) followed by an independent Smart-Reviewer (`LN-A-*`) running `#print axioms` checks, and wire audited leaves into an Assembly file in Layer 3. SwarmCNS's optional `lean` module enforces all four guardrails with zero-dependency static scanners, disjoint card partitioning, optional sandboxed `lake env lean --stdin` kernel checks, and Lakefile RCE traps inside `cns verify-repo --strict`.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team / Role | Trigger | Practical Outcome with `modules/lean/` |
| :--- | :--- | :--- |
| **Formal Mathematics & Paper Verification Leads** | Formalizing a multi-lemma theorem or research monograph with 10–100 parallel provers | Locked `*Defs.lean`/`*Stmt.lean` interfaces stop goalpost drift; `lean sync` generates disjoint `LN-P-*` and `LN-A-*` cards automatically |
| **Verified Systems & Cryptography Engineers** | Proving protocol or compiler invariants where `unsafe` or FFI shortcuts would invalidate guarantees | Comment-stripped soundness scanner blocks `sorry`, `admit`, custom `axiom`, `native_decide`, `unsafe`, `@[extern]`, and `@[csimp]` |
| **Exploratory Proof-Search Swarms** | Agents spawn speculative helper lemmas that are later bypassed during final theorem assembly | `epic.py lean prune` runs backward BFS from `goal_theorems` and reversibly parks unused `todo` cards as `deferred` without deleting code |
| **Open-Source Maintainers Reviewing External Lean PRs** | Accepting community formalization PRs from untrusted contributors | `epic.py verify-repo --strict` scans `lakefile.lean`/`lakefile.toml` for RCE traps before `sandbox run --network=none -- lake build` |
| **Hybrid Theory + AutoResearch Programmes** | Combining conceptual conjecture discovery with automated `sorry_count` burndown | Composes `modules: [theory, experiments, lean]` with `proof_kernel` oracles and Knowledge Graph traceability |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Imagine a formalization lead launching `EPIC_001_LEN` to prove `Demo.MainTheorem` in a repository whose Lean package lives under `formal/lean/`:

1. **Verify supply chain & lock Layer 1 interfaces:** The lead runs `epic.py verify-repo --strict` to confirm `lakefile.lean` has zero RCE traps and pinned git dependency SHAs, then finalizes `CoreDefs.lean` and `TargetStmt.lean` with zero `sorry` sites.
2. **Generate the 2-stage DAG (`epic.py lean sync`):** SwarmCNS parses imports and declarations across `formal/lean/`, verifies acyclicity, and creates paired `LN-*` cards for every non-locked file (`Proofs/PartA.lean`, `Proofs/PartB.lean`, `Proofs/DeadHelper.lean`, `Assembly.lean`). Notice `LN-P-Proofs-PartB` automatically depends on `LN-A-Proofs-PartA` (the Smart-Reviewer card, not just the prover card) so downstream provers never build on unaudited lemmas.
3. **Stage 1 — Fast-Prover fills `sorry`:** Worker `prover-1` claims `LN-P-Proofs-PartA` (which exclusively owns `owns_paths: ["formal/lean/Proofs/PartA.lean"]`), proves `partA_helper`, posts a short handoff note on the cross-session board (`epic.py board post --from prover-1 --to @reviewer-1 --card LN-P-Proofs-PartA --message "Discharged sorry in PartA.lean"`), and releases the card.
4. **Stage 2 — Smart-Reviewer audits soundness & axioms:** A stronger reviewer (`reviewer-1`) claims `LN-A-Proofs-PartA` (`owns_paths: []`), runs `epic.py lean audit --epic specs/EPIC_001_LEN --goals Demo.MainTheorem --lake --strict`, confirms zero soundness cheats, zero vacuity findings, and `#print axioms` contained in `{propext, Classical.choice, Quot.sound}`, and sets `axioms_checked: true`.
5. **Prune dead branches & inspect Dashboard:** `Proofs/DeadHelper.lean` turns out not to be needed for `Demo.MainTheorem`. Running `epic.py lean prune --epic specs/EPIC_001_LEN --goals Demo.MainTheorem` marks it `load_bearing: false`, tags it `dead-branch`, and moves its unclaimed `todo` card to `deferred` without deleting the `.lean` file. Opening **Modules ▾ → Lean** in the SwarmCNS Dashboard displays live `sorry_burndown`, the `load_bearing_graph` DAG, and Knowledge Graph `proves_file` / `audits` edges before running `epic.py checkpoint`.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Verify Repository Safety & Enable `--with-module lean`

The `lean` module is opt-in and off by default so code-only repositories carry zero Lean overhead. Enable it only in repositories that formalize theorems in Lean 4:

```sh
# 1. Fresh SwarmCNS install with the Lean 4 proof swarm module enabled
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --with-module lean

# 2. Or add the Lean module to an existing SwarmCNS repository
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module lean

# 3. Verify Lakefile and repo supply-chain safety before opening in an IDE or building
python3 cns/epic.py verify-repo --strict
```

Configure `lean:` settings in `cns/cns_repo_config.yaml` and add the one-line module rule pointer to your repository's `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules`:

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

> Large-scale Lean 4 proof swarm work follows `cns/modules/lean/LEAN_RULES.md` (SwarmCNS optional module `lean`).

### Step 2: Structure Your Lean Package in 3 Layers

Separate frozen definitions and theorem statements (Layer 1) from parallel leaf proof files (Layer 2) and final theorem assembly (Layer 3):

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

### Step 3: Initialize an Epic & Sync the Lean DAG into Cards

Use `epic.py lean sync` (or scaffold a full campaign with `lean-proof-campaign`) to materialize disjoint 2-stage `LN-*` cards directly from your Lean import and declaration graph:

```sh
# 1. Initialize the formalization epic (or apply the built-in blueprint)
python3 cns/epic.py init --epic specs/EPIC_001_LEN --id EPIC_001_LEN --title "Formalize MainTheorem"
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_LEN --var goal_theorem=MainTheorem

# 2. Preview generated cards and dependencies without writing files
python3 cns/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem --dry-run --json

# 3. Materialize 2-stage LN-* cards (Fast-Prover -> Smart-Reviewer) and render DAG views
python3 cns/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem
python3 cns/epic.py render --epic specs/EPIC_001_LEN
```

Pass `--single-stage` to `lean sync` if you want single-stage prover cards only.

### Step 4: Dispatch Parallel Provers and Prune Dead Branches

Check ready `LN-P-*` leaves, run Fast-Provers in parallel with exclusive `owns_paths`, and run non-destructive dead-branch pruning once the assembly structure settles:

```sh
# 1. List ready prover leaves whose upstream reviewer cards are done
python3 cns/epic.py ready --epic specs/EPIC_001_LEN

# 2. Preview dead-branch classification without modifying any cards
python3 cns/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem --dry-run

# 3. Tag unreachable cards dead-branch, set load_bearing: false, and park unclaimed todo cards
python3 cns/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem
```

### Step 5: Audit Soundness, Check Status, and Checkpoint

Run static and kernel axiom verification, inspect live `sorry` burndown in the CLI or Dashboard (**Modules ▾ → Lean**), and checkpoint strictly:

```sh
# 1. Pure-stdlib static audit (runs anywhere, no Lean binary required)
python3 cns/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --strict

# 2. Full audit including sandboxed `lake env lean --stdin` #print axioms check
python3 cns/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --lake --strict --json

# 3. Print live Lean sorry burndown, load-bearing graph, and audit findings as JSON
python3 cns/epic.py lean status --repo . --json

# 4. Checkpoint & verify strict SwarmCNS invariants (build untrusted PRs inside sandbox first if needed)
python3 cns/epic.py sandbox run --network=none -- lake build
python3 cns/epic.py checkpoint --epic specs/EPIC_001_LEN
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Frozen Interface Enforcement & Human-Decision Gate

- **Locked interface patterns:** Files matching `lean.locked_paths` (`*Defs.lean` and `*Stmt.lean`, plus `**/*Defs.lean` and `**/*Stmt.lean`) are **frozen** once locked.
- **Sync refusal on unready interfaces:** `epic.py lean sync` refuses to assign locked files to prover cards and raises `LeanLockedInterfaceError` if any locked file contains `sorry` or `admit`.
- **Human-decision gate:** `epic.py validate` rejects any fast-prover (`prover_tier: fast`), smart-reviewer (`smart`), or `architect` card whose `owns_paths` or `lean_file` hits a locked path — as well as direct unapproved disk edits to locked files (`require_human`) — unless the card cites an explicit human `D-YYYYMMDD-NN` decision in `decisions:`.

### Lexical Parser & Two-Stage Pipeline Internals

`lean_dag.py` strips nested `/- ... -/` and `--` comments, raw strings (`r#"..."#`, `r##"..."##`), and escaped char literals (`'\"'`, `'\x41'`) before building the module import DAG and declaration reference DAG (`theorem`, `lemma`, `def`, `abbrev`, `structure`, `inductive`, `class`, `opaque`), verifying acyclicity (`LeanDagCycleError` on import or declaration cycles).

For each non-locked proof file (for example `Proofs/SubA/Lemma1.lean`), `lean sync` creates two sequenced `LN-*` cards:

1. **Stage 1 — Fast-Prover (`LN-P-*`, `prover_tier: fast`):** Exclusively owns `owns_paths: ["formal/lean/Proofs/SubA/Lemma1.lean"]` and discharges `sorry` placeholders using the `lean-sorry-fill` workflow. Its `depends_on:` points to the **Smart-Reviewer (`LN-A-*`)** cards of upstream imported proof files so downstream provers never build on unaudited lemmas.
2. **Stage 2 — Smart-Reviewer (`LN-A-*`, `prover_tier: smart`):** Holds `owns_paths: []` (zero path overlap) and `depends_on: ["LN-P-*"]`. A stronger reviewer model runs the `lean-audit` workflow to verify zero cheats, zero vacuity, `#print axioms`, and `axioms_checked: true`.

### Typed `LN-*` Front-Matter Fields (`CARD_SCHEMA`)

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `lean_file` | `str` | Repo-relative path to the owned `.lean` file (required when marking `done` unless human `D-*` exception is cited) |
| `lean_decls` | `list[str]` | Qualified Lean declaration names in that file |
| `sorry_count` | `int` | Count of `sorry` or `admit` sites remaining |
| `axioms_checked` | `bool` | `true` only after `#print axioms` verification |
| `load_bearing` | `bool` | Reachable via backward BFS from `goal_theorems` |
| `prover_tier` | `enum:fast,smart,architect` | Pipeline tier assigned to the card |

### Static Soundness Bans & Kernel `#print axioms` Verification

Passing `lake build` is not enough when AI agents write proofs — an agent can still satisfy the compiler using `sorry`, custom axioms, or vacuous hypotheses. `lean_audit.py` strips nested comments, strings, and guillemets (`«...»`), then blocks all soundness cheats:

| Banned Construct | Risk Prevented |
| :--- | :--- |
| `sorry`, `admit`, `sorryAx` | Incomplete or admitted proofs |
| Custom `axiom` declarations | Unproven axioms smuggled into proofs |
| `native_decide`, `Lean.ofReduceBool`, `reduceBool`, `trustCompiler` | Trusting unverified compiled C/LLVM evaluation |
| `unsafe`, `@[implemented_by]`, `@[extern]` | Runtime override or FFI backdoors |
| `@[csimp]` | Compiler-only lemma substitution outside kernel checking |
| `partial` in proof-relevant defs | Non-terminating or unsound definitions |
| `elab`, `elab_rules`, `macro`, `macro_rules` outside `lean.allow_tactic_dirs` | Untrusted metaprogramming synthesizing `sorryAx` |

With `--lake`, `lean_audit.py` validates goal and import names against newline/command injection (`#eval`), refuses to run if a Lakefile trap is present, pipes `import ...` and `#print axioms <Goal>` into `lake env lean --stdin` (zero workspace writes), and asserts only standard Lean axioms appear:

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

`epic.py validate` enforces the soundness and anti-vacuity gate on every `done` Lean card automatically, backed by the formally verified `LeanProofAuditMatrix.lean` decision table (`48` states, `5` theorems, `0 sorry`) and `scripts/check_cns_invariants.py`.

### Non-Destructive Dead-Branch Pruning

`epic.py lean prune` traces **backward BFS** from `goal_theorems` across the declaration DAG and parks unreachable exploration branches safely without deleting code:

- **Zero autonomous deletions:** `prune` never deletes `.lean` files or SwarmCNS cards.
- **Reversible parking:** Unreachable `todo` cards are tagged `dead-branch`, marked `load_bearing: false`, and moved to `status: deferred`. If a later refactor connects them back to a goal theorem, re-running `lean prune` or `lean sync` restores `load_bearing: true` and removes the `dead-branch` tag.

### Lakefile Supply-Chain Security & Sandboxed PR Verification

In Lean 4, simply opening a repository in an editor or running `lake build` can execute arbitrary code inside `lakefile.lean` or `lakefile.toml`.

1. **Scan `lakefile.lean` and `lakefile.toml` traps:** Running `epic.py verify-repo --strict` invokes `_scan_lean_traps()` across both Lakefile formats:

| Lakefile Trap Category | Blocked Constructs |
| :--- | :--- |
| **Build-time execution & I/O** | `IO.Process`, `IO.FS`, `Lake.proc`, `script`, `[[lean_script]]` |
| **Native libraries & compiler flags** | `@[extern]`, `extern_lib`, `precompileModules`, `[[extern_lib]]`, `dynlibs`, `plugins`, `moreLinkArgs`, `moreLeancArgs`, `moreServerArgs`, `moreGlobalServerArgs` |
| **Unpinned dependencies** | `from git "..."` or TOML `[[require]]` missing a 40-char commit SHA pin or using mutable refs like `main` / `master` |

2. **Protected paths:** `lakefile.lean` and `lakefile.toml` belong to `DEFAULT_PROTECTED_PATHS` (`cns_security.py`), so peer cards touching them raise `DangerousCardError` until explicitly approved by a human.
3. **Network-isolated builds:** Always run untrusted external Lean builds inside an isolated container with networking disabled (`epic.py sandbox run --network=none -- lake build`).

### Dashboard Projection & Knowledge Graph (`snapshot["modules"]["lean"]`)

When `modules: [lean]` is enabled, `streams.collect_repo_snapshot()` mounts a structured projection under `snapshot["modules"]["lean"]` (rendered in **Modules ▾ → Lean**):

| Snapshot Field | Contents |
| :--- | :--- |
| `summary` | Counts for `total_files`, `locked_files`, `total_decls`, `proved_decls`, `sorry_count`, `sorry_files`, `load_bearing_decls`, `dead_branch_decls`, `total_cards`, `done_cards`, `axioms_checked_cards`, `completion_pct`, `soundness_errors`, `vacuity_warnings`, and `cycle_count` |
| `sorry_burndown` | Per-file breakdown of declarations, `sorry_count`, `load_bearing`, and `locked` status |
| `load_bearing_graph` | Declaration `nodes` and `uses_decl` `edges` |
| `cards` | `LN-*` card progress (`prover_tier`, `axioms_checked`, `load_bearing`, `dead_branch`) |
| `card_kg_edges` | Knowledge Graph links (`proves_file`, `proves_decl`, `audits`) connecting SwarmCNS cards to Lean files and theorems |

### Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `lean sync` raises `LeanLockedInterfaceError` | A frozen `*Defs.lean` or `*Stmt.lean` file still contains `sorry` or `admit` | Complete or finalize the interface definition/statement before running `lean sync` |
| `validate` rejects card touching `*Stmt.lean` | Prover or reviewer card targets a frozen path without a human ruling | Keep provers in `Proofs/` or record a `D-YYYYMMDD-NN` entry in `DECISIONS.md` and cite it in `decisions:` |
| `lean sync` fails with `LeanDagCycleError` | Circular `import` or mutually recursive declarations across modules | Break the import cycle into a shared lower layer before syncing cards |
| `check_axioms_with_lake` reports `checked: false` | `lake` binary not installed locally (or `require_lake_axioms: false`) | Install Lean/Elan or run `--lake --strict` in CI where `lake` is present |
| `verify-repo --strict` fails on `lakefile.lean` / `lakefile.toml` | Unpinned `git` dependency (`@ "main"`) or RCE/FFI trap construct | Pin dependencies to a full 40-char commit SHA and remove build scripts/FFI flags |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** · **[Lean Module Rules](../../modules/lean/LEAN_RULES.md)**
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — How SwarmCNS verifies its own safety matrices in Lean 4 and TLA+.
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — Combining `lean` (`proof_kernel` oracle) with AutoResearch `sorry` burndown loops.
- **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — Tracking upstream hypotheses, derivations, and refutations before formalization.
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Using the `lean-proof-campaign` blueprint and `lean-sorry-fill` / `lean-audit` card templates.
- **[Security Model](../../SECURITY.md)** · **[User Guide](../USER_GUIDE.md)** · **[Vocabulary](../VOCABULARY.md)**

[↑ Back to Top](#table-of-contents)
