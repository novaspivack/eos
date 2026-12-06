# 010_000_LEN — Large-Scale Lean 4 Proof Swarm Module (`modules/lean/`)

**Epic:** `specs/EPIC_010_LEN`  
**Depends On:** `specs/EPIC_008_BPL` (`S1-01` Module Core Foundation)  
**Target Release:** EOS `v1.0.0`

---

## 1. Goal: Compilation-Safe, Soundness-Audited Lean 4 Swarms (5–100+ Agents)

Large multi-agent Lean 4 formalization campaigns fail without mechanical guardrails because:
1. Monolithic `.lean` files cause merge gridlock and O(N) `.olean` rebuild storms.
2. Unconstrained provers silently weaken theorem statements, introduce hidden axioms/`native_decide`/`sorryAx`, prove vacuous tautologies (`False → P`, conclusion-as-premise), or leave behind mountains of dead non-load-bearing lemmas.
3. Untrusted Lean files/Lakefiles (`IO.Process.spawn`, `@[extern]`, `elab`/`macro`, `precompileModules`) execute arbitrary host code during `lake build` or LSP hover.

`modules/lean/` solves all three with pure-Python stdlib tooling (+ optional sandboxed `lake env lean` kernel verification) composable with `modules/theory/` and `modules/experiments/`.

---

## 2. Interface-First Decomposition & `lean_dag.py` (`S1-01`)

- **3-Layer Proof Layout:**
  1. **Frozen Interface Layer (`*Defs.lean`, `*Stmt.lean`):** Definitions and target theorem signatures locked under `lean.locked_paths` in `eos_repo_config.yaml` (enforced via `DEFAULT_PROTECTED_PATHS` / `DangerousCardError` — provers cannot weaken statements without an explicit human `D-YYYYMMDD-NN` Decision + Architect card).
  2. **Disjoint Leaf Proof Layer (`Proofs/<Sub>/<Lemma>.lean`):** One lemma or tight cluster per file importing only frozen interfaces, mapped 1:1 to `LN-*` EOS cards with exclusive `owns_paths:` and `strict_path_locks: true`.
  3. **Assembly Layer (`Assembly.lean`):** Imports audited leaf proofs to discharge target Goal Theorem(s).
- **`modules/lean/lean_dag.py` (Pure Stdlib):**
  - Lexical scanner stripping nested `/- ... -/` and `--` comments and string literals; extracts `import` edges, `namespace`/`section` scopes, top-level declarations (`theorem`, `lemma`, `def`, `abbrev`, `structure`, `inductive`, `class`, `axiom`, `opaque`), and `sorry`/`admit` locations.
  - Builds both the **module import DAG** and **declaration reference DAG**.
  - `epic.py lean sync --epic <DIR> --goals <Goal1,Goal2>`: creates/updates `LN-*` cards with disjoint `owns_paths:` and exact `depends_on:` edges (refusing cycles), supporting the **2-Stage Fast-Prover (`lean-sorry-fill`) → Smart-Reviewer (`lean-audit`)** card pipeline.

---

## 3. Soundness, Anti-Vacuity & Load-Bearing Proof Auditor (`S1-02`)

- **`modules/lean/lean_audit.py`:**
  1. **Soundness & Cheat Scanner:** Comment-stripped static ban on `sorry`, `admit`, custom `axiom`, `native_decide`, `unsafe`, `@[implemented_by]`, `@[extern]`, `partial` in proof-relevant defs, `Lean.ofReduceBool`, and untrusted `elab`/`macro` outside allowlisted library dirs. When `lake` is available, pipes `#print axioms <Goal>` to sandboxed `lake env lean --stdin` (zero workspace writes) asserting `axioms ⊆ {propext, Classical.choice, Quot.sound}`.
  2. **Vacuity & Tautology Hunter:** Flags `False → P` / `Empty → P`, conclusion syntactically identical to a binder hypothesis, contradictory literal hypotheses (`P` ∧ `¬P`, `x = y` ∧ `x ≠ y`), unsatisfiable `Nat` bounds (`n < 0`), trivial `True` goals, and (when `lake` is present) signature drift against frozen `Stmt.lean`.
  3. **Load-Bearing Reachability & Dead-Branch Pruner (`epic.py lean prune`):** Runs backward BFS from configured `goal_theorems` over the declaration DAG to classify every lemma as **load-bearing** vs. **non-load-bearing scaffolding** (`dead-branch`), tagging orphaned lemmas so the swarm stops burning tokens on dead avenues and parks them cleanly on the side without autonomous deletion.
  4. **Unused Premise Detection:** Flags unused named hypotheses statically and via `linter.unusedVariables` when `lake` runs.
- **Supply-Chain Hardening (`framework/eos_trust.py`):** Add `_scan_lean_traps()` to `verify_repo_security()` flagging `IO.Process`, `IO.FS`, `@[extern]`, `precompileModules`, `moreLinkArgs`, `script`, and unpinned git deps in `lakefile.lean`/`lakefile.toml`; mandate `eos sandbox run --network=none` for verifying untrusted external Lean PRs.

---

## 4. Hooks, Dashboard Projection & Handbook (`S1-03`, `S2-01`, `S2-02`)

- `modules/lean/hooks.py`: Registers `EXTRA_STAGES = ("LN",)`, typed `CARD_SCHEMA` (`lean_file`, `lean_decls`, `sorry_count`, `axioms_checked`, `load_bearing`, `prover_tier`), CLI `epic.py lean sync|audit|status|prune`, `validate` soundness gate, and `site_snapshot` JSON projecting proof completion, `sorry` burn-down, and load-bearing graph data directly into the Overview **Live Subway Map** and `Modules ▾ → Lean` tab.
- Full positive/negative/cheat-detection test suite in `tests/test_lean_module.py` + `docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md`.
