---
name: cns-harden
description: Run Architectural Hardening & Formal Verification pass — single-owner state machines, AST ratchets, stdlib chaos fuzzing, and Lean 4 / TLA+ checks.
license: Apache-2.0
---

# /cns-harden — Architectural Hardening & Formal Verification

Eliminate implicit state machines, concurrency races, and architectural drift with ratchets, fuzzing, and surgical formal proofs.

## 1. Identify High-Risk Seams

Audit target subsystems for:
- Implicit state machines or competing writers -> enforce single-owner CAS transitions and pure functional decision cores (`evaluate_*_gate()`).
- Security, privacy, path-containment, and UI state boundaries.

## 2. Add Static AST Ratchets & Stdlib Chaos Fuzzing

- Add targeted AST/hygiene ratchets (e.g., `scripts/check_cns_invariants.py` in SwarmCNS, or repo CI checks) catching the general defect class.
- Add deterministic seeded stdlib property/chaos fuzz tests covering positive, negative, boundary, and concurrency interleavings.

## 3. Apply Surgical Formal Verification (Where Warranted)

- **Finite policy/decision matrices:** Export pure Python decision tables (`scripts/export_cns_tables_to_lean.py --write`) and verify safety theorems with `decide` (`0 sorry`, `0 axiom`) via `lake -d formal/lean build`.
- **High-risk concurrency / locking protocols:** Model in `formal/tla/*.tla` with both a passing `Fixed` config and a failing `Buggy` counterexample config, then verify via `scripts/run_tlc.py`.

## 4. Verify All Checks Pass

Run tests, static ratchets, Lean build, and TLC checks; never autonomously delete files, tables, or flags.
