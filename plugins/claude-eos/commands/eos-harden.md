---
description: Run Architectural Hardening & Formal Verification pass — single-owner state machines, AST ratchets, stdlib chaos fuzzing, and Lean 4 / TLA+ checks.
---

# /eos-harden — Architectural Hardening & Formal Verification

Target subsystem/module: `$ARGUMENTS`

1. **Audit high-risk seams:** Identify implicit state machines, competing writers, or race conditions; consolidate into single-owner CAS transitions and pure functional decision cores (`evaluate_*_gate()`).
2. **Add static ratchets & chaos fuzzing:** Add AST/hygiene ratchets (`scripts/check_eos_invariants.py` or repo CI) catching the general defect class, plus deterministic seeded stdlib chaos/property fuzz tests.
3. **Surgical formal verification (where warranted):**
   - Finite decision matrices -> export/prove Lean 4 tables (`scripts/export_eos_tables_to_lean.py --write` -> `lake -d formal/lean build`, `decide`, `0 sorry`, `0 axiom`).
   - Concurrency/locking protocols -> model in `formal/tla/*.tla` with both passing `Fixed` and failing `Buggy` counterexample configs (`scripts/run_tlc.py`).
4. **Verify all checks pass** without deleting files, tables, or flags autonomously.
