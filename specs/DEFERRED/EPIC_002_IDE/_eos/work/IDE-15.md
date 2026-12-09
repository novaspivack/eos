---
id: IDE-15
title: "EOS Proof Packets & 1-Line Verified-by-EOS GitHub PR Check (Blast-Radius Scope Audit, Tamper Merge Gate & Cross-Model Sign-Off)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_021_PRF/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, viral, github, pr-check, proof-packet, verification, blast-radius, skeptic, next-release]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-15 — EOS Proof Packets & 1-Line `Verified by EOS` GitHub PR Check

## Scope

Upgrade EOS's existing informational `modules/github_bridge/` PR summary comment (`v1.2.0`) into a **high-trust, merge-gating GitHub PR Proof Packet & 1-line Reusable GitHub Action** designed to eliminate AI PR review fatigue:

1. **Blast-Radius & `owns_paths` Scope-Creep Audit (`modules/github_bridge/` + `framework/epic.py`):**
   - Compare the PR's actual changed files (`git diff --name-only <base>...HEAD`) against the linked EOS card's declared `owns_paths` and `security.protected_paths`.
   - Flag unauthorized out-of-scope edits (especially sensitive paths such as auth, billing, migrations, CI workflows, or security config) prominently in both the PR Proof Packet comment and the check exit status.
2. **Hard Tamper-Evident Merge Gate (`epic.py gh check-pr --strict`):**
   - Run `epic.py stale --strict` and verify all attached `epic.py verify` command receipts (`Status: PASS`, `Exit Code: 0`, SHA-256 `evidence_hashes` matching current HEAD).
   - Fail the GitHub Check (non-zero exit) if a single byte of verified evidence or covered code drifted after verification ran, or if required acceptance items remain open.
3. **Scannable Proof Packet & Cross-Model Sign-Off Badge:**
   - Render a clean, collapsible PR Proof Packet keyed by `<!-- eos-pr-summary -->` displaying:
     - **Verified by EOS** status pill (`PASS` / `SCOPE CREEP` / `STALE EVIDENCE` / `FAILED RECEIPT`),
     - **Blast-Radius Summary** (`N` files touched, `100% in owns_paths` vs. out-of-scope warnings),
     - **SHA-256 Command Receipts** (command, exit code, duration, digest),
     - **Cross-Model Skeptic Sign-Off** (writer tool/model vs. independent auditor tool/model), and
     - **Efficiency Receipt** (wall time, recorded token/USD usage, retry-loop count).
4. **1-Line Reusable GitHub Action (`uses: novaspivack/eos-action@v1` or reusable workflow):**
   - Replace manual 300-line workflow copying with a 5-line copy-pasteable GitHub Actions step so any repository can enable `Verified by EOS` PR checks in under 60 seconds.

## Acceptance

- Pure policy gate function `evaluate_pr_proof_gate()` exported to Lean 4 (`decide`, `0 sorry`, `0 axiom`) verifying fail-closed behavior on stale hashes, failed receipts, and unauthorized protected-path scope creep.
- Offline-deterministic CLI command `epic.py gh check-pr --strict --diff-file <FILE> --cards <IDS>` covered by unit and chaos tests with zero network imports in `modules/github_bridge/`.
- 5-line reusable workflow / GitHub Action template tested end-to-end on synthetic pass, scope-creep, and stale-evidence PR scenarios.

## Key facts

- Builds directly on `modules/github_bridge/bridge.py` (`format-pr-comment`, shipped in `v1.2.0`), closing the gap between an informational PR comment and an enforceable, tamper-evident merge gate + scope-creep detector.
- Every repository using `Verified by EOS` PR Checks exposes verifiable proof packets natively inside GitHub PR reviews.

## History

- 2026-12-08 17:30 ET — created (deferred) during post-`v1.3.1` viral adoption & roadmap planning.
- 2026-12-08 19:43 ET — status deferred → moved. Promoted into EPIC_021_PRF/S1-01 (EOS v1.4.0 Viral Growth Pack, 100% AGPL-3.0).

## Remaining

- Prioritize into upcoming release epic (`EPIC_021_*`+) and decide open-source vs. enterprise-tier boundaries for org-wide policy templates.
