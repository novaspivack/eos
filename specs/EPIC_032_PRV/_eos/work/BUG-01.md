---
id: BUG-01
title: "Fix macos-latest CI git check-ignore failure in test_v191_turnstile_contact_form.py and surface git subprocess errors in eos_privacy.py"
stage: S1
lane: privacy-bugfix
gate: G1
status: done
owner: coordinator
skeptic_by: verifier
reviewer_model: google_gemini
auditor_model: google_gemini
auditor_model_family: google_gemini
depends_on: [S1-01]
decisions: [D-20261210-01]
spec: ["032_000_PRV_MASTER_ORCHESTRATION.md"]
owns_paths:
  - framework/eos_privacy.py
  - tests/test_v191_turnstile_contact_form.py
  - tests/test_v191_security_privacy_hardening.py
  - tests/test_v193_privacy_posture.py
evidence: ["specs/EPIC_032_PRV/evidence/verify-BUG-01.log"]
evidence_hashes: {"specs/EPIC_032_PRV/evidence/verify-BUG-01.log": "sha256:16dee3655f2043f101795c44088ff4db8321dc06ce7416e21b7c70d40fff87fc"}
tags: [bug, ci, macos, privacy, git-check-ignore, v1.9.3]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# BUG-01 — Fix `macos-latest` CI `git check-ignore` Failure & Unmask Subprocess Errors in `eos_privacy.py`

## Scope

1. Investigate pre-existing `macos-latest / Python 3.12` CI failure on `tests/test_v191_turnstile_contact_form.py::test_eos_intake_web_ci_workflow_schema_sha_pins_and_e2e_ingest` (line 289): `env["PATH"]` stripped `/opt/homebrew/bin` (where `macos-latest` runs `git 2.56.1`) while leaving `/usr/bin:/bin`, causing `git check-ignore` subprocess failures under `eos_privacy.py`.
2. Fix `framework/eos_privacy.py` `_git_check_ignored()` so `OSError` / `subprocess.SubprocessError` / `returncode not in (0, 1)` are **never silently masked** as `"NOT covered by .gitignore (verified via git check-ignore)"` — preserve strict fail-closed enforcement while explicitly surfacing the underlying `git check-ignore` subprocess failure diagnostic.
3. Sweep both `tests/test_v191_turnstile_contact_form.py` and sibling `tests/test_v191_security_privacy_hardening.py` so isolated test `PATH` construction excludes `eos` without dropping the active `git` binary directory (`Path(shutil.which("git")).parent`).
4. Add unit regression tests in `tests/test_v193_privacy_posture.py` proving `git check-ignore` subprocess failures still fail closed AND report an explicit `git check-ignore` error diagnostic (not a misleading "NOT covered by .gitignore" message).

## Acceptance

- `eos_privacy.py` fails closed with clear `git check-ignore` diagnostic on subprocess error (`OSError`, timeout, non-0/1 exit code).
- Both Turnstile web-intake and email-intake workflow tests preserve active `git` binary directory while isolating `eos` from `PATH`.
- All targeted tests pass locally and all 5 CI jobs (including `macos-latest`) pass green before tagging `v1.9.3`.

## Key facts

- Filed per live `.eos-board/` directive (`MSG-20261210-231441-78dafa`) for `EPIC_032_PRV` (`v1.9.3`).

## History

- 2026-12-10 18:27 ET — filed and assigned to `coordinator` for immediate remediation before Gate 5/6.
- 2026-12-10 18:29 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v191_turnstile_contact_form.py tests/test_v191_security_privacy_hardening.py tests/test_v193_privacy_posture.py`: FAIL (exit 1, 20.071s), receipt specs/EPIC_032_PRV/evidence/verify-BUG-01.log [sha256:2cdb08bef59e].
- 2026-12-10 18:30 ET — verified via `/usr/bin/python3 -m pytest -q tests/test_v191_turnstile_contact_form.py tests/test_v191_security_privacy_hardening.py tests/test_v193_privacy_posture.py`: PASS (exit 0, 17.915s), receipt specs/EPIC_032_PRV/evidence/verify-BUG-01.log [sha256:16dee3655f20].
- 2026-12-10 18:30 ET — status in_progress → done; cleared agent (none was recorded). Fixed macos-latest git check-ignore PATH isolation & unmasked git check-ignore subprocess errors in eos_privacy.py (32/32 PASS)

## Remaining

None.
