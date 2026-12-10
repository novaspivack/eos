---
id: IDE-12
title: "Strictly Private Local-Only Stream & Card Leak-Prevention Guardrails (Privacy Policy Rules, Pre-Commit/Pre-Push Leak Gate & Dashboard Move-to-Private)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_020_GRD/S1-01"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, privacy, security, crm-guardrails, gitignore, guardrails, pre-commit, dashboard, rules]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-12 — Strictly Private Local-Only Stream & Card Leak-Prevention Guardrails

## Scope

Prevent agents and humans from ever accidentally staging, committing, or pushing private/personal/CRM cards into a shared or public Git repository by turning EOS stream & card privacy from a manual `.gitignore` convention into a **mechanically enforced, policy-driven, fail-closed guardrail**:

1. **Declarative Privacy Policy Rules (`eos_repo_config.yaml` / `.eos-local/privacy_policy.yaml`):**
   - Allow repo owners to declare **strictly private / local-only rules** by:
     - **Stream category or ID** (e.g., `force_private_categories: [crm, advisory, finance]`, `force_private_streams: [crm-*]`),
     - **Card type / tags / front-matter markers** (e.g., `visibility: private`, `tags: [private, pii, crm, personal]`), and
     - **Designated private storage root** (e.g., `internal/private/` or `.eos-local/private/`).
   - Provide a pure, formalizable gate function `evaluate_card_privacy_gate()` (Lean 4 `decide` candidate!) deciding `(allow_tracked | block_private_in_tracked_path | block_private_staged_for_commit | redirect_to_private_stream)`.
2. **Mechanical Write-Time, Staging-Time & Pre-Push Leak Prevention (`framework/epic.py`, `framework/eos_doctor.py`, `scripts/check_eos_invariants.py`):**
   - **Write-time enforcement (`epic.py` / MCP `eos_create_card`):** If a user or agent creates or edits a card matching a `force_private_*` rule inside a Git-tracked public stream, fail closed (or auto-route when explicitly opted in) and refuse to write it into a tracked path.
   - **Git-tracking & staging leak watcher (`epic.py doctor` / `epic.py check-privacy --strict` + optional `.git/hooks/pre-commit` & `pre-push` hook installer):**
     - Fail closed if *any* `private: true` stream path or `visibility: private` card is tracked in `git ls-files` or staged in `git diff --cached`.
     - Verify every `private: true` stream path is actively matched by `git check-ignore`.
     - Add an Antigravity/IDE `PreInvocation` or pre-push rule check warning agents immediately if a private-designated file appears in `git status --porcelain` (unignored).
3. **Dashboard UX — 1-Click Safe Privacy Controls (`framework/site_assets/app.js` + `framework/eos_control.py`):**
   - Clear **Private / Local-Only (Gitignored)** lock badge on private streams & cards vs. **Tracked (Shared/Public Git)** badge on tracked streams.
   - Safe **"Move to Private Stream"** action on cards (physically moving the `.md` file into a verified gitignored `private: true` stream and refusing to toggle a mere front-matter flag in place inside a public Git-tracked folder).
   - All new UI labels localized across every locale in `framework/site_assets/i18n/locales.json`.

## Acceptance

- Pure `evaluate_card_privacy_gate()` with exhaustive unit, chaos, and Lean 4 `decide` verification (`0 sorry`, `0 axiom`).
- `epic.py check-privacy --strict` (and `epic.py doctor`) fails closed whenever a `private: true` stream or `visibility: private` / `force_private_*` card is unignored, staged, or tracked in `git ls-files`.
- Optional non-destructive git `pre-commit` / `pre-push` hook installer (`epic.py privacy install-hook`) blocks accidental commits/pushes of private cards across all coding agents and terminal workflows.
- Dashboard supports creating strictly private streams, clearly badges Private vs. Shared/Public streams, and supports safe physical "Move to Private Stream" with 100% all-language i18n parity.

## Key facts

- Today EOS already supports gitignored local streams (`.eos-local/eos_local_streams.yaml` + `private: true` + `exclude_private=True` in `streams.py`) and fail-closed PII blocking on `modules/trackers/` imports (`v1.3.0`).
- This card closes the remaining human/agent footgun: preventing accidental creation, staging, or pushing of private/CRM cards into tracked public directories, and enabling declarative per-stream / per-card-type privacy rules.

## History

- 2026-12-08 13:34 ET — created (deferred) per owner request during EOS `v1.3.1` marketplace rollout.
- 2026-12-08 17:09 ET — status deferred → moved. Promoted into EPIC_020_GRD/S1-01 (EOS v1.4.0)

## Remaining

- Design spec & promote into next roadmap epic (`EPIC_020_*`) when prioritized.
