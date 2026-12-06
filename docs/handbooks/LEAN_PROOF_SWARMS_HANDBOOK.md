# Large-Scale Lean 4 Proof Swarms Handbook

A practical, copy-pasteable operational guide to running **5–100+ agent Lean 4 formalization swarms** safely on EOS using the optional `lean` module (`EPIC_010_LEN`).

---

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

---

## 1. Why Lean 4 Proof Swarms Need Mechanical Guardrails

Unconstrained multi-agent Lean 4 formalization campaigns fail in four predictable ways:

1. **Monolithic file gridlock & `.olean` rebuild storms:** Dozens of provers editing one shared `.lean` file collide constantly and trigger $O(N)$ full-project recompiles.
2. **Statement weakening (moving the goalposts):** A prover simplifies a target theorem's statement instead of proving it.
3. **Silent soundness cheats & vacuous proofs:** Provers introduce `sorry`, `admit`, custom `axiom`, `native_decide`, `unsafe`, `@[implemented_by]`, `Lean.ofReduceBool`, or prove vacuous statements (`False → P`, contradictory hypotheses, `n < 0` on `Nat`, conclusion identical to a premise).
4. **Lakefile supply-chain RCE:** Untrusted `lakefile.lean` / `lakefile.toml` scripts, `IO.Process`, `@[extern]`, `precompileModules`, or unpinned git dependencies execute arbitrary host code during `lake build` or IDE LSP hover.

EOS's `lean` module closes all four with zero-dependency static scanners, disjoint card partitioning, optional sandboxed `lake env lean --stdin` kernel checks, and Lakefile RCE traps in `eos verify-repo --strict`.

[↑ Back to Table of Contents](#table-of-contents)

---

## 2. Installation & Configuration (`--with-module lean`)

Enable the optional `lean` module in any EOS-managed repository:

```bash
# Fresh install with Lean module
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --with-module lean

# Add Lean module to an existing EOS repo
python3 /path/to/eos/scripts/install.py --destination /path/to/repo --upgrade --with-module lean
```

Configure `lean:` settings in `eos/eos_repo_config.yaml`:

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

Add the module rule pointer to your repository's `AGENTS.md` / `CLAUDE.md` / `.cursor/rules`:

> Large-scale Lean 4 proof swarm work follows `eos/modules/lean/LEAN_RULES.md` (EOS optional module `lean`).

[↑ Back to Table of Contents](#table-of-contents)

---

## 3. 3-Layer Interface-First Proof Layout

Structure every Lean 4 swarm repository into three strict dependency layers:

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

- Files matching `lean.locked_paths` (`*Defs.lean`, `*Stmt.lean`) are **frozen** once locked.
- `epic.py lean sync` refuses to assign locked files to prover cards and errors if any locked file contains `sorry` or `admit`.
- `epic.py validate` rejects any fast-prover (`prover_tier: fast`) card whose `owns_paths` or `lean_file` hits a locked path unless the card cites a human `D-YYYYMMDD-NN` Decision in `decisions:`.

[↑ Back to Table of Contents](#table-of-contents)

---

## 4. DAG Sync & Two-Stage Pipeline (`lean-sorry-fill` → `lean-audit`)

Run `epic.py lean sync` to parse your Lean project (stripping nested `/- ... -/` and `--` comments and string literals), build the module import DAG and declaration reference DAG, verify acyclicity, and materialize disjoint `LN-*` cards:

```bash
python3 eos/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem
```

Preview without modifying cards using `--dry-run`:

```bash
python3 eos/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem --dry-run --json
```

### How the 2-Stage Pipeline Works

For each non-locked proof file `Proofs/SubA/Lemma1.lean`, `lean sync` creates two sequenced `LN-*` cards:

1. **Stage 1 — Fast-Prover (`LN-P-*`, `prover_tier: fast`):**
   - Exclusively owns `owns_paths: ["formal/lean/Proofs/SubA/Lemma1.lean"]`.
   - `depends_on:` points to the **Smart-Reviewer (`LN-A-*`)** cards of upstream imported proof files (so downstream provers never build on unaudited lemmas).
   - Uses a fast prover model (`lean-sorry-fill` workflow) to discharge `sorry` placeholders.
2. **Stage 2 — Smart-Reviewer (`LN-A-*`, `prover_tier: smart`):**
   - `owns_paths: []` (zero path overlap!).
   - `depends_on: ["LN-P-*"]`.
   - Uses a strong reviewer model (`lean-audit` workflow) to verify zero cheats, zero vacuity, `#print axioms`, and `axioms_checked: true`.

If you want single-stage cards only, pass `--single-stage`. You can also instantiate the whole campaign skeleton from the built-in loop blueprint:

```bash
python3 eos/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_LEN --var goal_theorem=MainTheorem
```

[↑ Back to Table of Contents](#table-of-contents)

---

## 5. Soundness, Axiom Whitelist & Anti-Vacuity Auditing

Run the full soundness and anti-vacuity audit on demand or before marking any `LN-*` card `done`:

```bash
# Pure-stdlib static audit (runs anywhere, no Lean binary required)
python3 eos/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --strict

# Full audit including sandboxed `lake env lean --stdin` #print axioms check
python3 eos/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --lake --strict --json
```

### Static Soundness Bans

`lean_audit.py` strips nested comments and string literals and blocks:

| Banned Construct | Risk Prevented |
| :--- | :--- |
| `sorry`, `admit`, `sorryAx` | Incomplete or admitted proofs |
| Custom `axiom` declarations | Unproven axioms smuggled into proofs |
| `native_decide`, `Lean.ofReduceBool`, `reduceBool`, `trustCompiler` | Trusting unverified compiled C/LLVM evaluation |
| `unsafe`, `@[implemented_by]`, `@[extern]` | Runtime override or FFI backdoors |
| `partial` in proof-relevant defs | Non-terminating / unsound definitions |
| `elab`, `elab_rules`, `macro`, `macro_rules` outside `lean.allow_tactic_dirs` | Untrusted metaprogramming synthesizing `sorryAx` |

### Kernel `#print axioms` Verification

With `--lake`, `lean_audit.py` pipes `import ...` + `#print axioms <Goal>` into `lake env lean --stdin` (zero workspace writes) and asserts:

```text
axioms(Goal) ⊆ {propext, Classical.choice, Quot.sound}
```

When `lake` is not installed on a machine, `check_axioms_with_lake()` degrades gracefully (`available: false`, `checked: false`) while keeping all static soundness, vacuity, and DAG gates active.

### Vacuity, Signature Drift & Unused Premise Checks

`scan_vacuity()` catches:

1. **Uninhabited premises:** `False → P`, `Empty → P`, `(h : False)`
2. **Conclusion-as-premise:** `(h : P) : P`
3. **Contradictory literal hypotheses:** `(h1 : P) (h2 : ¬P)` or `(h1 : x = y) (h2 : x ≠ y)`
4. **Unsatisfiable `Nat` bounds:** `(n : Nat) (h : n < 0)`
5. **Trivial goals:** `: True`
6. **Signature drift:** Theorem signatures in proof files diverging from frozen `*Stmt.lean`
7. **Unused named hypotheses:** Named premise `(h_unused : Q)` never referenced in later types, conclusion, or proof body

`epic.py validate` enforces the soundness and anti-vacuity gate on every `done` Lean card automatically, backed by the formally verified `LeanProofAuditMatrix.lean` decision table (`48` states, `5` theorems, `0 sorry`) and `scripts/check_eos_invariants.py`.

[↑ Back to Table of Contents](#table-of-contents)

---

## 6. Load-Bearing Reachability & Non-Destructive Dead-Branch Pruning

During exploratory proof search, swarms often create helper lemmas that turn out not to be needed for the target theorem. Burning tokens polishing dead lemmas wastes quota.

Run `epic.py lean prune` to trace **backward BFS** from `goal_theorems` across the declaration DAG:

```bash
# Preview dead-branch classification without modifying cards
python3 eos/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem --dry-run

# Tag unreachable cards `dead-branch`, set `load_bearing: false`, and park unclaimed `todo` cards
python3 eos/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem
```

- **Zero autonomous deletions:** `prune` never deletes `.lean` files or EOS cards.
- **Reversible parking:** Unreachable `todo` cards are tagged `dead-branch` and moved to `status: deferred`; if a later refactor connects them back to a goal theorem, re-running `lean prune` or `lean sync` restores `load_bearing: true` and removes the `dead-branch` tag.

[↑ Back to Table of Contents](#table-of-contents)

---

## 7. Lakefile Supply-Chain Security & Sandboxed PR Verification

Before opening or building an external Lean 4 repository or PR:

1. **Run `verify-repo --strict`:** `eos_trust.verify_repo_security()` calls `_scan_lean_traps()` to scan every `lakefile.lean` and `lakefile.toml` for:
   - `IO.Process` (build-time subprocess execution)
   - `IO.FS` (build-time arbitrary file reads/writes)
   - `@[extern]` (FFI native execution)
   - `precompileModules` (loading native shared libraries into Lean/LSP)
   - `moreLinkArgs` (linker flag injection)
   - `script` / `[[lean_script]]` (arbitrary Lake build scripts)
   - Unpinned git dependencies (`from git "..."` without a commit SHA pin, or mutable refs like `main`/`master`)
2. **Protected paths:** `lakefile.lean` and `lakefile.toml` are included in `DEFAULT_PROTECTED_PATHS` (`eos_security.py`), so peer cards touching them trigger `DangerousCardError` until explicitly approved by a human.
3. **Network-isolated builds:** Always build untrusted external Lean PRs inside an isolated container with networking disabled:

```bash
python3 eos/epic.py verify-repo --strict
python3 eos/epic.py sandbox run --network=none -- lake build
```

[↑ Back to Table of Contents](#table-of-contents)

---

## 8. Dashboard Projection & Knowledge Graph (`snapshot["modules"]["lean"]`)

Inspect live proof progress from the CLI:

```bash
python3 eos/epic.py lean status --repo . --json
```

When `modules: [lean]` is enabled, `streams.collect_repo_snapshot()` mounts the JSON projection under `snapshot["modules"]["lean"]` and surfaces **Modules ▾ → Lean** in the Dashboard tab bar (showing Sorry Burndown KPIs, per-file table, and audit findings), containing:

- `summary`: `total_files`, `locked_files`, `total_decls`, `proved_decls`, `sorry_count`, `sorry_files`, `load_bearing_decls`, `dead_branch_decls`, `total_cards`, `done_cards`, `axioms_checked_cards`, `completion_pct`, `soundness_errors`, `vacuity_warnings`, `cycle_count`
- `sorry_burndown`: per-file declaration, `sorry_count`, `load_bearing`, and `locked` breakdown
- `load_bearing_graph`: declaration `nodes` and `uses_decl` `edges`
- `cards`: `LN-*` card progress (`prover_tier`, `axioms_checked`, `load_bearing`, `dead_branch`)
- `card_kg_edges`: Knowledge Graph links (`proves_file`, `proves_decl`) connecting EOS cards to Lean files and theorems

[↑ Back to Table of Contents](#table-of-contents)

---

## 9. End-to-End Proof Swarm Campaign Playbook

```bash
# 1. Verify repository supply-chain & Lakefile safety first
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

[↑ Back to Table of Contents](#table-of-contents)
