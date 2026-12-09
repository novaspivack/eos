---
id: EPIC_021_PRF
title: "EOS Proof Packets & 1-Line Verified-by-EOS GitHub PR Check"
status: complete
scope: "Deliver a blast-radius scope-creep audit (owns_paths & security.protected_paths), tamper-evident SHA-256 & Git-HEAD drift merge gate (epic.py gh check-pr --strict), cross-model auditor sign-off badge, 1-line reusable GitHub workflow & composite action with fork-PR safety, formal Lean 4 PrProofGateMatrix (0 sorry, 0 axiom), AST/workflow ratchets, chaos fuzzing, 14-language Dashboard Proof Readiness preview, and 8-language docs sync (designed from deferred IDE-15 for a post-EPIC_020_GRD release)."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# EOS Proof Packets & 1-Line `Verified by EOS` GitHub PR Check — Charter

## Goal and north star

Eliminate AI pull-request review fatigue by turning EOS's informational GitHub PR summary (`modules/github_bridge/bridge.py`) into an **enforceable, tamper-evident, 1-line `Verified by EOS` GitHub PR Check & Proof Packet**:
1. Fail-closed blast-radius audit comparing actual PR diffs against linked card `owns_paths` and `security.protected_paths`,
2. Tamper-evident verification binding `verify-*.log` (`Status: PASS`, `Exit Code: 0`, `Card:`/`Epic:` match, SHA-256 `evidence_hashes`, and zero post-verify `Git HEAD` code drift),
3. Scannable collapsible `<!-- eos-pr-summary -->` Proof Packet with Cross-Model Skeptic sign-off (`Writer != Auditor`) and bounded efficiency summary, and
4. 5-line reusable GitHub workflow & composite action with safe fork-PR `workflow_run` comment handling and shallow-clone protection,
backed by a zero-`sorry` Lean 4 proof matrix (`PrProofGateMatrix.lean`), AST/workflow/PII ratchets, chaos fuzzing, 14-language Dashboard localization, and cold cross-model `@verifier` sign-off.

## Scope and non-goals

- **In scope:** `S1-01` (offline-deterministic `modules/github_bridge/pr_proof.py`, `evaluate_pr_proof_gate()`, blast-radius matcher, `gh check-pr --strict` & upgraded Proof Packet renderer), `S1-02` (`framework/epic.py`, `streams.py` `Git HEAD` drift & gitignored receipt checks, read-only MCP `eos_check_pr_proof`, `eos_doctor.py` `DOC-13`), `S1-03` (`actions/eos-proof-check/`, `.github/workflows/eos-pr-proof-reusable.yml`, `examples/ci/eos-pr-proof.yml`, safe fork-PR `workflow_run` commenter), `S2-01` (`PrProofGateMatrix.lean`, AST/workflow/PII ratchets, seeded chaos fuzz suite), `S2-02` (Dashboard PR Proof Readiness preview across all 14 locales + RTL), `S3-01` (canonical docs, handbooks, `install.py` packaging, Assistant Knowledge), and `S3-02` (7-language `docs/i18n/` sync, Chrome QA, cold `@verifier`, release readiness).
- **Not in scope:** Outbound network calls inside `modules/github_bridge/*.py` (`check_v120_bridge_invariants`), executing untrusted fork PR code inside `pull_request_target`, leaking private `visibility: private` cards or `.eos-local/` secrets into public PR comments, or bundling into `EPIC_020_GRD` (ships on a subsequent release track TBD).
- **Interface with other epics:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-15.md` (`IDE-15` remains `status: deferred` until Project Owner runs `epic.py promote`); coordinates seams with `EPIC_020_GRD` (privacy/sensitive-file filters), `EPIC_022_ONB` (`eos init`/`eos replay`), `EPIC_023_TOP` (efficiency receipt), `EPIC_024_WKT` (worktree merge/rewind invalidation), and `EPIC_026_AUT` (cross-model `Writer != Auditor`).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, zero-dependency Python 3.10+ stdlib + `PyYAML` core), `modules/github_bridge/GITHUB_BRIDGE_RULES.md`, `021_000_PRF_MASTER_ORCHESTRATION.md`, and `021_001_PRF_CRUCIBLE_AND_SPEC.md`. Preserve 100% offline-deterministic execution inside `modules/github_bridge/` (zero HTTP/socket imports); never use `pull_request_target` with untrusted PR head code; claim cards with `epic.py claim` before editing and verify with `epic.py verify`.

## Specs

- `021_000_PRF_MASTER_ORCHESTRATION.md` — Master orchestration, 5-pillar synthesis, wave plan, cross-epic seams, and open Project Owner decisions.
- `021_001_PRF_CRUCIBLE_AND_SPEC.md` — 4-lens Crucible, red-team attack/failure analysis, exact schemas, and 5-pillar technical specification.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, and the generated index and dependency graph in `generated/`.
