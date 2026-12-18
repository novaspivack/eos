---
id: 054_000_SHD
epic: EPIC_054_SHD
title: "Pre-Existing Privacy, Trust, Audit & Version Hardening — Master Orchestration"
status: planned
created: "2026-12-18"
work_sections:
  - "§1"
  - "§2"
  - "§3"
  - "§4"
---

# 054_000_SHD — Pre-Existing Privacy, Trust, Audit & Version Hardening

> **1-Sentence Theme:** Fixes a cohesive set of pre-existing privacy-boundary, Git-hook/audit, trust-verification, and version-drift defects discovered during static security review of `SwarmCNS™ v2.5.1`, ready to ship immediately as a clean hardening patch (`v2.5.2`).

## Scope & Design Principles

- **Standalone hardening patch:** Every issue below exists in the live `v2.5.1` runtime today and affects standard `public`, `private_may_publish`, and `private_team` repositories.
- **Fail-closed everywhere:** Eliminate silent parse-error swallowing, silent `ValueError` fallbacks that downgrade visibility, warn-only history-scan truncation under `--strict`, and `PATH`-shadowed signature verification.
- **Zero regressions & backwards compatibility:** Preserve existing valid workflows, CLI defaults (except strict fail-closed security gates), and `PRIV-06` non-exceptable invariants.

---

## §1 — Unify `PRIV-06` Relation Registry, Core-Stage Prefix Coverage & Redacted Findings (`S1-01`)
<!-- eos:work S1-01 -->

### Verified Problems
1. **Unscanned GraphRAG relation fields (`framework/cns_privacy.py:3000` vs `framework/cns_recall.py:168-177`):** `check_priv06_references()` checks only 8 front-matter metadata keys (`moved_to`, `promoted_from`, `depends_on`, `spec`, `evidence`, `related`, `parent`, `public_ref`). It omits 7 of the 8 relation keys materialized into graph edges by `framework/cns_recall.py:168-177` (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`, `governs`, `superseded_by`) as well as `amends`, `decisions`, and `blocks`. A public card referencing a private card ID via `supersedes:` or `refutes:` bypasses `PRIV-06` front-matter checks.
2. **Core-stage prefix blindness (`framework/cns_config.py:283-287, :686-694` + `framework/cns_privacy.py:2866-2883`):** `private_exclusive_prefixes()` subtracts all built-in `CORE_STAGES` (`PAP`, `CRM`, `IDE`, `WCH`, `NOT`, etc.) as public. When a repository configures a private/local stream using one of those built-in prefixes (such as a private `CRM` or `NOT` stream), `private_exclusive_prefixes()` returns empty for that prefix and `PRIV-06`'s prefix-based reference scan cannot detect leaked `CRM-*` or `NOT-*` IDs in public files.
3. **Verbose private ID echo in findings (`framework/cns_privacy.py:3068-3071`):** `PRIV-06` finding messages print the matched private card ID verbatim into CLI output, which risks exposing private identifiers in public CI logs when `check-privacy` runs in GitHub Actions.

### Required Fixes
- Define a single canonical shared relation-key tuple (`CARD_RELATION_METADATA_KEYS`) in `framework/cns_config.py` covering all recall edge fields and structural link keys (`moved_to`, `promoted_from`, `depends_on`, `spec`, `evidence`, `related`, `parent`, `public_ref`, `supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`, `governs`, `superseded_by`, `amends`, `decisions`, `blocks`) and import it in both `framework/cns_privacy.py` and `framework/cns_recall.py`.
- Supplement `PRIV-06` prefix matching with exact private card-ID and private epic-ID membership collected from configured local/private streams (so private `CRM-*`, `NOT-*`, `PAP-*`, `IDE-*`, `WCH-*` cards are caught even though their prefixes are in `CORE_STAGES`), without false-positiving on public cards that share a prefix.
- Add finding-redaction support (`--redact-findings` / automatic redaction when `CI=true` or in non-local audit reports) so `PRIV-06` reports the offending public file, field/line, and a stable compact hash (`private-ref:<sha8>`) rather than echoing private IDs into public CI logs.
- Add positive, negative, and valid-pass unit tests in `tests/test_privacy_hardening.py` (including `supersedes:`/`refutes:` leaks, private `CRM-01` vs public `CRM-01` disambiguation, and redacted CI output).

---

## §2 — Fail-Closed `PRIV-05` Parse Errors, Blob-Level Git Hook Ratchet, `audit-public` Truncation & `age` Secret Patterns (`S1-02`)
<!-- eos:work S1-02 -->

### Verified Problems
1. **Silent parse-error swallowing (`framework/cns_privacy.py:3525-3540`):** During `PRIV-05` scanning of tracked `.yaml`, `.yml`, and `.json` files, parse failures hit `except Exception: pass`. A malformed file silently skips privacy inspection instead of reporting a finding.
2. **Worktree-only `pre-commit` & range-blind `pre-push` hooks (`framework/cns_privacy.py:1202-1211, :3647-3658`):** Installed Git hooks inspect only staged filenames (`git diff --cached --name-only`) and run `check-privacy` against the working tree rather than staged Git index blobs (`git cat-file --batch` on `:path`). Partial staging (`git add -p`) or clean/dirty divergence can slip uninspected content into a commit, and `pre-push` does not scan the pushed commit range (`<remote_sha>..<local_sha>`), allowing an earlier plaintext commit fixed in a later commit to push.
3. **Warn-only truncation in `audit-public` Plane 2 (`framework/cns_publish_audit.py:44-46, :1232, :1981`):** Plane-2 Git history scanning caps at `DEFAULT_MAX_BLOBS = 2000` / `DEFAULT_MAX_BYTES = 512 KiB` and records unscanned/truncated blobs only as `P2` warnings—allowing `audit-public --strict` to return `ok = True` when part of the Git history was never scanned.
4. **Missing `age` private-key patterns (`framework/cns_secret_patterns.py:17-88`):** `SECRET_PATTERNS` covers OpenAI, Anthropic, GitHub, AWS, Stripe, PEM keys, etc., but has zero patterns for `age` secret keys (`AGE-SECRET-KEY-1…`, `AGE-SECRET-KEY-PQ-1…`) or `age` plugin identities (`AGE-PLUGIN-…`).

### Required Fixes
- Surface an explicit `PRIV-05` finding (error under `--strict`, warning otherwise) whenever a tracked `.yaml`/`.yml`/`.json` file fails to parse during privacy inspection; never silently `pass`.
- Upgrade `cns privacy` hook execution so `pre-commit` inspects staged index blob contents (`git cat-file`) for staged paths and `pre-push` scans the pushed commit range (`git rev-list --objects <remote>..<local>`).
- Make `audit-public --strict` fail closed (`P1` blocker) whenever Plane-2 Git blob scanning truncates (`beyond_max_blobs > 0`, `skipped_oversize_blobs > 0`, or `failed_chunk_blobs > 0`), with an explicit opt-in override flag (`--allow-truncated-history`) that logs a loud warning.
- Add `AGE-SECRET-KEY-(?:PQ-)?1…` and `AGE-PLUGIN-…` regexes to `framework/cns_secret_patterns.py` (`SECRET_PATTERNS`) with positive tests (blocking secret keys) and negative tests (ensuring public `age1…` / `age1pq1…` recipients never trigger false positives).

---

## §3 — Harden `normalize_visibility()` Fallbacks, `cns_trust.py` `ssh-keygen` Resolution & Stale `CNS_VERSION` Fallbacks (`S1-03`)
<!-- eos:work S1-03 -->

### Verified Problems
1. **Fail-open `normalize_visibility()` `ValueError` fallbacks (`framework/cns_followon.py:1580-1582, :1820-1822`; `framework/cns_privacy.py:969-971, :1314-1316, :2048-2050, :2656-2658`):** Six call sites catch `ValueError` from `normalize_visibility()` and substitute a fallback. Specifically, `framework/cns_followon.py:1580-1582` and `:1820-1822` fall back to `vis_hint = None`, causing an unrecognized or future restrictive visibility string to downgrade to the stream default or `"public"` instead of clamping fail-closed to `"local_private"`. Meanwhile, the four `cns_privacy.py` sites silently coerce or skip without emitting a diagnostic warning.
2. **Unpinned `ssh-keygen` `PATH` lookup (`framework/cns_trust.py:1242-1260`):** Manifest SSH signature verification invokes bare `"ssh-keygen"` at line `1244` using the ambient process `PATH`, exposing `cns verify-repo` to `PATH` shadowing from relative, repo-local, or world-writable directories.
3. **Stale hardcoded `CNS_VERSION` fallback constants (`framework/cns_llm_router.py:74`, `framework/cns_upstream.py:101`):** Both modules hardcode stale fallback version strings (`"1.9.4"` and `"2.5.0"`) when `cns_version` import fails, diverging from authoritative `CNS_VERSION = "2.5.1"` (`framework/cns_version.py:7`).

### Required Fixes
- Update `framework/cns_followon.py:1580-1582, :1820-1822` so an unknown visibility value clamps fail-closed to `"local_private"` (never downgrading to `None`/`public`), and audit the 4 `cns_privacy.py` catch sites (`:969-971, :1314-1316, :2048-2050, :2656-2658`) to emit explicit diagnostic warnings (and fail closed in `--strict` validation) on unknown visibility values.
- Resolve `ssh-keygen` in `framework/cns_trust.py:1242-1260` via a dedicated safe-binary helper (`_resolve_trusted_ssh_keygen()`) that requires an absolute, non-symlink-escaping executable from trusted system paths (rejecting relative `PATH` entries, repo-local paths, and world-writable directories), with a unit test verifying `PATH`-shadowing rejection.
- Eliminate stale hardcoded `CNS_VERSION` literals in `framework/cns_llm_router.py:74` and `framework/cns_upstream.py:101` (use `"0.0.0-unknown"` or read `cns_version.py` deterministically) and add an AST/pytest invariant in `tests/` (or `scripts/check_cns_invariants.py`) preventing future hardcoded version fallback drift across `framework/`.

---

## §4 — Full Verification, Docs/Assistant Sync & Patch Release Readiness (`S2-01`)
<!-- eos:work S2-01 -->

### Scope & Gates
- Run the full test suite (`python3 -m pytest -q`), `scripts/check_cns_invariants.py`, `python3 framework/epic.py validate --strict --epic examples/EPIC_001_DEM`, and `python3 framework/epic.py audit-public --strict`.
- Update `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `framework/cns_control.py` (if any CLI flag/rule description changes), `docs/SECURITY.md`, and `docs/VERIFICATION.md` in sync with the fixes.
- Run a cross-seam bug hunt and cold cross-model read-only `@verifier` pass (`0 P0 / 0 P1 / 0 P2`) per `docs/RELEASE_PLAYBOOK.md` Gates 1–4, then record `epic.py verify` receipts, release all cards `done`, and checkpoint `EPIC_054_SHD`.
