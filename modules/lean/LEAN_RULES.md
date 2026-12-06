# EOS Optional Module `lean`: Large-Scale Lean 4 Proof Swarms

**Module:** `lean` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/lean/`
(`hooks.py`, `lean_dag.py`, `lean_audit.py`, `LEAN_RULES.md`) and adds `lean` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories running Lean 4 formalization campaigns (5–100+ parallel prover and reviewer agents). Do **not** install it in repositories with no Lean 4 formalization work.

**Precedence.** These rules extend `EOS_AGENT_RULES.md`. The repo's governing docs and core EOS rules take precedence wherever they differ.

---

## 1. 3-Layer Interface-First Proof Layout

Large Lean 4 swarms avoid merge gridlock and `.olean` rebuild storms by splitting every campaign into three strict layers:

1. **Frozen Interface Layer (`*Defs.lean`, `*Stmt.lean`, and `lean.locked_paths`):**
   - Definitions and target theorem statements are finalized first and locked in `eos/eos_repo_config.yaml` under `lean.locked_paths`.
   - Provers (`prover_tier: fast`, `lean-sorry-fill`) are **forbidden** from claiming or editing locked interface paths unless a human records an explicit `D-YYYYMMDD-NN` decision and cites it in `decisions:`.
2. **Disjoint Leaf Proof Layer (`Proofs/<Sub>/<Lemma>.lean`):**
   - One lemma or tight lemma cluster per file, importing only frozen interfaces and audited upstream leaves.
   - Mapped 1:1 to `LN-P-*` cards with exclusive `owns_paths:` and `strict_path_locks: true`.
3. **Assembly Layer (`Assembly.lean`):**
   - Imports audited leaf proofs to discharge the configured `goal_theorems`.

---

## 2. Two-Stage Pipeline (`lean-sorry-fill` → `lean-audit`)

`epic.py lean sync --epic <EPIC> --goals <Goal1,Goal2>` generates two sequenced `LN-*` cards per non-locked proof file:

1. **Fast-Prover (`LN-P-*`, `prover_tier: fast`):** Owns the `.lean` file exclusively (`owns_paths: [<file>]`) and discharges `sorry` goals.
2. **Smart-Reviewer (`LN-A-*`, `prover_tier: smart`):** Depends on `LN-P-*`, holds `owns_paths: []`, runs `epic.py lean audit --lake --strict`, and verifies `#print axioms <= {propext, Classical.choice, Quot.sound}` before marking `axioms_checked: true`.

### Typed `CARD_SCHEMA` Fields

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `lean_file` | `str` | Repo-relative path to the owned `.lean` file |
| `lean_decls` | `list[str]` | Qualified Lean declaration names in that file |
| `sorry_count` | `int` | Count of `sorry`/`admit` sites remaining |
| `axioms_checked` | `bool` | `true` only after `#print axioms` verification |
| `load_bearing` | `bool` | Reachable via backward BFS from `goal_theorems` |
| `prover_tier` | `enum:fast,smart,architect` | Pipeline tier for this card |

---

## 3. Soundness, Anti-Vacuity & Dead-Branch Pruning

Every `LN-*` card marked `done` is gated by `epic.py validate`:

- **Zero Cheat Tolerance:** Static comment-stripped ban on `sorry`, `admit`, `sorryAx`, custom `axiom`, `native_decide`, `unsafe`, `@[implemented_by]`, `@[extern]`, `partial` defs, `Lean.ofReduceBool`, and untrusted `elab`/`macro` outside `lean.allow_tactic_dirs`.
- **Anti-Vacuity Gate:** Rejects `False -> P` / `Empty -> P`, conclusion-as-premise, contradictory literal hypotheses (`P` & `¬P`, `x = y` & `x ≠ y`), unsatisfiable `Nat` bounds (`n < 0`), trivial `True` goals, and signature drift against frozen `*Stmt.lean`.
- **Non-Destructive Dead-Branch Pruning:** `epic.py lean prune --epic <EPIC> --goals <Goal>` runs backward BFS from `goal_theorems`, tags unreachable lemmas `dead-branch` (`load_bearing: false`), and parks unclaimed `todo` cards to `deferred` without deleting any file or card.

---

## 4. Lakefile Supply-Chain Security

- `lakefile.lean` and `lakefile.toml` are protected paths (`DEFAULT_PROTECTED_PATHS`).
- `epic.py verify-repo --strict` runs `_scan_lean_traps()` to block `IO.Process`, `IO.FS`, `@[extern]`, `precompileModules`, `moreLinkArgs`, `script`, and unpinned git dependencies.
- Always verify untrusted external Lean PRs inside an isolated container with networking disabled:

```bash
python3 eos/epic.py sandbox run --network=none -- lake build
```

---

## 5. CLI Quick Reference

```bash
python3 eos/epic.py lean sync --epic specs/EPIC_001_LEN --goals MainTheorem
python3 eos/epic.py lean audit --epic specs/EPIC_001_LEN --goals MainTheorem --lake --strict
python3 eos/epic.py lean status --repo . --json
python3 eos/epic.py lean prune --epic specs/EPIC_001_LEN --goals MainTheorem
```
