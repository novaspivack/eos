# 032_000_PRV — Master Orchestration: EOS `v1.9.3` (Posture-Aware Defensive Privacy, 5-Plane Publication Audit, Fast-Path Carding & Context-Budget Ratchet)

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate checkboxes here).

## Goal

Ship **EOS `v1.9.3`** unifying repository-aware defensive privacy across all EOS repository archetypes (public OSS + `.gitignored` private back-office, private incubation repos that may flip public, private company/team shared CRM & Knowledge Factory repos, and local-only workspaces), adding a read-only offline 5-plane publication audit (`eos audit-public`), eliminating card-creation friction (`< 3s` 1-command fast path + stdlib YAML frontmatter resilience), adding a lightweight always-on context-budget CI ratchet, and remediating all 8 discovered `v1.9.2` privacy-seam defects through `docs/RELEASE_PLAYBOOK.md` Gates 0–6.

## Architectural Contract (Shared Across Workers)

### 1. Four Repository Visibility Postures (`privacy.repo_posture`)
- `public`: Only `public_tracked` (`public`) allowed in Git. `repo_private_tracked` (`repo_private`/`tracked`) hard-blocked. Supports `.gitignored` `local_private_gitignored` back-office streams cleanly.
- `private_may_publish` *(fail-safe default when unset on a repo with a Git remote)*: Same public-ready tracked isolation as `public` from commit 1 so flipping public requires zero history rewrite.
- `private_team`: Allows `public_tracked` and `repo_private_tracked` in private Git (shared company CRM, ops, strategy, internal design notes, private Knowledge Factory). `local_private_gitignored` reserved for personal PHI/HR, founder-only notes, and raw `private_email`. `export-public` strips all `repo_private_tracked`.
- `local_only` *(default when unset on a repo with no Git remote)*: Allows `public_tracked` and `repo_private_tracked` locally; enforces Layer-0 `hard_never_commit` secrets; `eos doctor` warns if a Git remote is later added.

### 2. Four Storage Visibility Tiers (Backwards-Compatible)
- `public_tracked` (YAML `visibility: public`)
- `repo_private_tracked` (YAML `visibility: repo_private`; alias `tracked`)
- `local_private_gitignored` (YAML `visibility: local_private`; alias `private`; verified `git check-ignore` under `.eos-local/streams/`, `.eos-local/private/`, `internal/private/`, `internal/founder-private/`, `0o600`)
- `hard_never_commit` (Layer-0 non-overridable floor: raw credentials, API keys `sk-proj-*`/`sk-ant-*`/AWS/GCP/GitHub/Stripe/Slack/Sentry/Linear/Notion, PEM private keys, bearer/JWT tokens, DB credential URLs, `.env` secrets, `.eos-local/` auth tokens, SSNs/payment PANs — blocked across all 4 postures with zero exception bypass outside explicit synthetic test fixtures).

### 3. Four-Layer Policy Precedence & Out-of-Band Human Trust
- **Layer 0 (Immutable Code + Lean 4):** `hard_never_commit`, `local_private` never tracked, `repo_private` never in `public` repo or `export-public`.
- **Layer 1 (`~/.eos/master_policy.yaml`):** Split into `privacy.defaults_by_posture.<posture>` and `privacy.hard_floor`. Lock down `EOS_MASTER_POLICY_PATH` outside test mode (`PYTEST_CURRENT_TEST` or explicit test harness).
- **Layer 2 (`eos/eos_repo_config.yaml` + `~/.eos/repo_privacy_ledger.json` `0o600`):** Protect privacy config in `CONSTITUTIONAL_IMMUTABLE_PATHS`, `CONSTITUTIONAL_HUMAN_ONLY_WALLS`, and `_PROTECTED_IMMUTABLE_FRAGMENTS`. Pin `{repo_posture, privacy_policy_sha256}` out-of-band; tampering fails closed (`deny_policy_pin_tampered`).
- **Layer 3 (`~/.eos/privacy_exceptions.json` `0o600`):** Human-only (TTY CLI or CSRF-verified Dashboard modal; never MCP or autonomous agents), TOCTOU-bound to `(repo_id, rel_path, rule_code, content_sha256, reason, expires_at)`. Never bypasses Layer-0 credentials.

### 4. Confidential-Split (`PRIV-06`)
- Strict one-way `Private -> Public` references only (`public_ref: <PUBLIC_EPIC>/<PUBLIC_CARD>` on private companions).
- Zero private file paths, zero private epic/card IDs, zero `public -> private` `moved_to`/`promoted_from`/`depends_on`/`spec` edges in public files (`PRIV-06` enforced in `validate --strict`, `check-privacy --strict`, `eos_backlog.py`, and `eos_recall.py`).

### 5. Canonical Shared API Contracts (Worker Seam Boundary)
- `framework/eos_secret_patterns.py`: Exports `SECRET_PATTERNS`, `PII_PATTERNS`, `scan_secrets(text)`, `scan_pii(text)`, `redact_secrets(text)`, `has_raw_credential(text)`, `has_pii(text)`.
- `framework/eos_privacy.py`: Exports `VALID_REPO_POSTURES`, `VALID_VISIBILITIES` (`("public", "repo_private", "tracked", "local_private", "private")`), `normalize_visibility(val)`, `evaluate_visibility_exception_gate(...)` (`384` states), `resolve_repo_posture(repo_root, policy=None)`, `verify_repo_privacy_pin(repo_root, policy=None)`, `pin_repo_privacy_posture(repo_root, posture, ...)`, `add_privacy_exception(...)`, `list_privacy_exceptions(...)`, `revoke_privacy_exception(...)`, `has_valid_privacy_exception(...)`, `check_priv06_references(...)`, `classify_content_privacy(...)`, `format_posture_banner(...)`.
- `framework/eos_yaml_fallback.py`: Pure-stdlib YAML safe loader/dumper fallback for EOS frontmatter & config when `PyYAML` is absent in sandboxed Python interpreters.
- `framework/eos_publish_audit.py`: Offline read-only 5-plane `run_publish_audit(repo_root, ...)` writing `0o600` punch list to `.eos-local/publish_audit_<ts>.md`.

## 4-Stage Wave Plan (11 Cards)

| Stage | Cards | Parallelism | Gate |
| :--- | :--- | :--- | :--- |
| **S1 — Core Runtime, 8 Seam Fixes & Fast-Path** | `S1-01`, `S1-03` → `S1-02` | Wave 1A (`S1-01`, `S1-03`) → Wave 1B (`S1-02`) | `G1` |
| **S2 — 5-Plane `audit-public`, Formal Proofs, Fuzzing & Context-Budget Ratchet** | `S2-01`, `S2-02` | Parallel alongside `S1-02` after Wave 1A | `G2` |
| **S3 — 14-Language Dashboard UI, Docs, Handbooks, Manifests & 14-File `docs/i18n/`** | `S3-01`, `S3-02` → `S3-03` | `S3-01` + `S3-02` parallel → `S3-03` | `G3` |
| **S4 — Release Playbook Gates 2–6 (Cross-Seam, Cold `@verifier`, Live Visual QA & `v1.9.3` Release)** | `S4-01`, `S4-02`, `S4-03` | Sequential | `G4` |
