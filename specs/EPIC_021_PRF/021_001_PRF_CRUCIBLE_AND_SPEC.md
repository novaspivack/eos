# 021_001_PRF — 4-Lens Crucible & Technical Specification: EOS Proof Packets & 1-Line `Verified by EOS` GitHub PR Check

> **Origin:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-15.md` (`status: deferred`; remains deferred until Project Owner promotes it per `framework/eos_backlog.py:148-185`).
> **Baseline:** Grounded against `novaspivack/eos` `main` at `d796d76` (`EOS_VERSION = "1.3.1"` in `framework/eos_version.py:3`, plus `EPIC_020_GRD` Waves 1–2 privacy, dirty-diff, backlog-reconciliation, and Cognition Devin code).

---

## Executive Self-Assessment (Honest Ratings)

| Dimension | Score | Basis |
| :--- | :---: | :--- |
| **Technical Feasibility** | **9 / 10** | ~70% of the primitive building blocks already exist in `modules/github_bridge/bridge.py`, `framework/epic.py`, `framework/eos_board.py`, `framework/eos_security.py`, `framework/eos_orchestrator.py`, and `framework/streams.py`. Zero new runtime dependencies (`PyYAML` + Python 3.10+ stdlib). The remaining 1 point of complexity is CI/GitHub plumbing edge cases: fork-PR read-only `GITHUB_TOKEN` vs. `pull_request_target` RCE trap, shallow clones, and receipt spoofing in untrusted PRs. |
| **Viral Adoption Potential** | **9 / 10** | Solves a universal 2026 pain point ("AI-generated PR review fatigue" — 1,000-line AI PRs with hidden out-of-scope edits and unverified test claims). Every PR on every open-source or team repo that adopts the 5-line workflow posts a crisp, scannable `Verified by EOS` Proof Packet (`<!-- eos-pr-summary -->`) natively inside GitHub's PR UI — turning every merged PR into a zero-cost, high-trust developer billboard. |
| **Estimated Engineering Effort** | **`M` (Medium)** | 7 scoped cards across 3 waves (`S1-01`..`S1-03`, `S2-01`..`S2-02`, `S3-01`..`S3-02`); ~1–2 focused days for a 2–3 worker swarm, including Lean 4 `decide` proof, AST ratchets, chaos fuzzing, 14-locale Dashboard preview, and 8-language `docs/i18n/` sync. |

---

## Pillar 1 — What We Already Have (Exact Codebase Grounding)

Every claim below is verified directly against live repository files:

1. **Offline-Deterministic GitHub Bridge (`modules/github_bridge/`):**
   - `modules/github_bridge/bridge.py:42` defines `PR_COMMENT_MARKER = "<!-- eos-pr-summary -->"`.
   - `modules/github_bridge/bridge.py:438-473` implements `_parse_verify_receipt(receipt_path, raw_ref, recorded_hash)`, parsing `Status`, `Exit Code`, `Command`, `Finished (UTC)`, `Git HEAD`, and `hash_matches` (`recorded_hash == actual_hash`).
   - `modules/github_bridge/bridge.py:476-568` implements `format_pr_comment(epic_path, card_ids)` rendering an informational Markdown summary table (Card, Title, Status, Verify Receipt, Evidence Hashes) and returning structured JSON + Markdown.
   - `modules/github_bridge/bridge.py:672-697` implements `validate()` and `699-763` implements `site_snapshot()` returning JSON-primitive summary data for the Dashboard.
   - `modules/github_bridge/bridge.py:830-869` registers `epic.py gh import-issue | format-pr-comment | sync-plan` via `modules/github_bridge/hooks.py:29-31`.
   - `scripts/check_eos_invariants.py:1009-1031` (`check_v120_bridge_invariants`) AST-enforces zero network imports (`http`, `socket`, `ssl`, `requests`, `httpx`, `aiohttp`, `urllib.request`, `urllib.error`) inside `modules/github_bridge/*.py`.
2. **Existing CI Templates (`examples/ci/`):**
   - `examples/ci/eos-github-bridge.yml:34-40,171-313` defines a `pr-summary` job on `pull_request` (`fetch-depth: 0`, `permissions: { contents: read, pull-requests: write }`), passes `GH_PR_JSON` via `env:`, scans PR title/body/branch with `\b([A-Z][A-Z0-9]*-\d+)\b`, invokes `epic.py gh format-pr-comment`, and upserts the `<!-- eos-pr-summary -->` PR comment via `urllib.request`.
   - `examples/ci/eos-validate.yml:16-80` validates all `_eos/EPIC.md` epics (`validate --strict`), cross-epic `stale --strict`, and `check-rules --strict`.
   - `examples/ci/eos-intake.yml:1-100` demonstrates `env:`-safe `repository_dispatch` ingestion.
3. **Tamper-Evident Receipts & Evidence Hashing (`framework/epic.py`, `framework/streams.py`):**
   - `framework/epic.py:718-889` (`run_card_verification`) executes commands without `shell=True`, captures `Git HEAD`, `Status`, `Exit Code`, `Duration (s)`, and bounded stdout/stderr into `<epic>/evidence/verify-<CARD_ID>.log`, computes `sha256:<hex>` via `hash_evidence_target()` (`415-442`), and records the artifact in `evidence:`.
   - `framework/epic.py:3701-3735` (`set_status`) automatically computes/records `evidence_hashes` on `done` transitions and blocks silent re-hashing on `done -> done` unless `--rehash-evidence` is explicitly passed.
   - `framework/streams.py:994-1103` (`_check_card_evidence`) and `3026-3100` (`scan_repo_stale_evidence`, wired into `epic.py stale` at `framework/epic.py:10913-11005`) detect missing or SHA-256-mismatched evidence files across all epics.
4. **`owns_paths` Glob Matcher & `security.protected_paths` (`framework/eos_board.py`, `framework/eos_security.py`, `framework/eos_config.py`):**
   - `framework/eos_board.py:345-479` provides `normalize_owned_paths()`, `paths_overlap()` (full `**` DP segment-level glob overlap + `case_insensitive` handling), and `find_path_overlaps()`.
   - `framework/eos_security.py:26-52` defines `DEFAULT_PROTECTED_PATHS` (`eos/**`, `.eos-local/**`, `.eos-board/**`, `.github/**`, `.git/**`, `AGENTS.md`, `.env*`, `lakefile.lean`, etc.); `290-303` implements `_matches_protected_pattern()`; `framework/eos_config.py:1343-1353` exposes `get_protected_paths(cfg)`.
5. **Skeptic QA & Usage Ledger (`framework/eos_orchestrator.py`, `framework/eos_config.py`, `framework/eos_device.py`):**
   - `framework/eos_config.py:1609-1696` parses `skeptic:` (`auto_on_done`, `require_different_agent`, `require_evidence_files`, `preferred_model`, etc.).
   - `framework/eos_orchestrator.py:361-378` (`evaluate_skeptic_done_gate` -> `formal/lean/EOSFormal/SkepticDoneGateMatrix.lean:1-84`) and `1175-1357` (`_audit_single_done_card`) enforce independent `skeptic_by` attribution, acceptance/remaining checks, and receipt exit-code checks.
   - `framework/eos_device.py:196-198,876-1010` stores local rolling/per-card token and USD usage in gitignored `.eos-local/usage_ledger.json` (`0o600`).
6. **`EPIC_020_GRD` Building Blocks Already Landed on `main`:**
   - `framework/eos_privacy.py:106-133` (`evaluate_card_privacy_gate`, private stream/card leak rules), `framework/eos_diff.py:192-210,273-288` (`evaluate_dirty_diff_gate`, sensitive filename + inline secret redaction), `framework/eos_backlog.py:148-185` (`evaluate_backlog_promotion_gate`), and `framework/eos_doctor.py:549-1127` (`DOC-01`..`DOC-12`).

### Exact Gaps Today

| Gap ID | What Is Missing or Weak Today | Exact Location |
| :--- | :--- | :--- |
| **GAP-01** | `format_pr_comment` is **informational only** — exits `0` even if receipts have `Status: FAIL`, `Exit Code != 0`, `hash_matches: False`, or card `status != done`. | `modules/github_bridge/bridge.py:476-568` |
| **GAP-02** | **Zero blast-radius / `owns_paths` / `protected_paths` scope audit** — PRs can touch `.github/workflows/**`, auth/billing, or unrelated modules without any diff check against card `owns_paths`. | `modules/github_bridge/bridge.py`, `examples/ci/eos-github-bridge.yml:200-271` |
| **GAP-03** | **No post-`verify` code-drift detection** — `_check_card_evidence` hashes the `.log` receipt file, NOT whether code inside `owns_paths` changed after `receipt.git_head` (`git diff <receipt_head>..HEAD`). | `framework/streams.py:1017-1048`, `modules/github_bridge/bridge.py:451-473` |
| **GAP-04** | **`stale --tracked-only` skips gitignored evidence silently** — if `evidence/*.log` is gitignored, CI `--tracked-only` reports zero stale items even though no verifiable receipt exists on disk in CI. | `framework/streams.py:1089-1095` |
| **GAP-05** | **Receipt binding gaps** — `_parse_verify_receipt` does not verify `Card:` / `Epic:` headers match the card being checked, nor does `format_pr_comment` guard against a receipt copied from another card or an unverified `status: done` edit inside the same PR. | `modules/github_bridge/bridge.py:438-473` |
| **GAP-06** | **No 1-line reusable GitHub Action / Workflow & fork-PR comment safety** — adopters must copy 313 lines (`eos-github-bridge.yml`), and fork PRs (`pull_request` read-only `GITHUB_TOKEN`) fail HTTP `403` when attempting to upsert `<!-- eos-pr-summary -->`. | `examples/ci/eos-github-bridge.yml:171-313` |
| **GAP-07** | **No Cross-Model / Efficiency summary in PR Proof Packet** and no Dashboard PR Proof Readiness preview. | `modules/github_bridge/bridge.py:530-560,699-763` |

---

## 4-Lens Crucible Findings & Resolved Design Tensions

### Lens 1 — Architecture & Systems
- **Reuse, don't duplicate:** `framework/eos_proof.py` (directly importable by `framework/eos_mcp.py` and `modules/github_bridge/` with zero `framework/ -> modules/` AST violations) imports `eos_board.normalize_owned_paths` / `paths_overlap` (`framework/eos_board.py:345-479`), `eos_security._matches_protected_pattern` + `eos_config.get_protected_paths` (`framework/eos_config.py:1343-1353`), `eos_diff.is_sensitive_path` / secret redactor (`framework/eos_diff.py:262-288`), `epic.hash_evidence_target` (`framework/epic.py:415-442`), and `streams.scan_repo_stale_evidence` (`framework/streams.py:3026`).
- **Single pure policy core:** All merge-gating decisions flow through one pure function `evaluate_pr_proof_gate(...)` (8 boolean inputs -> 8 exact outcomes, `256` states), auto-exported to `formal/lean/EOSFormal/PrProofGateMatrix.lean`.
- **Zero-network module invariant preserved:** `modules/github_bridge/` performs **zero** HTTP/socket calls (`check_v120_bridge_invariants`). Git diff inspection runs locally via `subprocess.run(["git", ...], shell=False)` with explicit timeouts and `--diff-file` / `--stdin` override for pure deterministic unit/chaos tests.

### Lens 2 — Red-Team Security & Invariants (Defensive Analysis Only)
1. **Trap 1 — `pull_request_target` RCE ("PwnRequest"):**
   - *Risk:* If a workflow uses `pull_request_target` to gain `pull-requests: write` on fork PRs and checks out `github.event.pull_request.head.sha` before running `epic.py` (which imports repo Python code / config / pytest), a malicious fork PR executes arbitrary code with repo write secrets.
   - *Resolution:* Reusable gate workflow runs strictly on `pull_request` with `permissions: { contents: read }` (plus `checks: write` / `pull-requests: write` ONLY when `!github.event.pull_request.head.repo.fork`). Fork PR comments use GitHub's two-stage `workflow_run` pattern: stage 1 (`pull_request`) writes a strictly schema-validated JSON + sanitized Markdown artifact (`eos-proof-packet.json`, `eos-proof-packet.md`); stage 2 (`workflow_run`) runs on trusted `main` without checking out fork code, re-sanitizes the payload (strips HTML comments/scripts/event-injection, enforces `<untrusted_external>`-grade escaping + max length), and posts the comment.
2. **Trap 2 — Shallow Clones Breaking `git diff base...HEAD` & Append-Only Checks:**
   - *Risk:* `actions/checkout@v4` defaults to `fetch-depth: 1`. In a shallow clone, `git merge-base <base> <head>` fails or returns exit `128`, which a naive script might treat as "0 changed files -> PASS!".
   - *Resolution:* `pr_proof.py` treats `git diff` exit != 0 or missing merge-base as **fail-closed** (`diff_unavailable` -> `receipts_valid_and_fresh = False` / explicit `error_shallow_clone`), and `actions/eos-proof-check/` + `eos-pr-proof-reusable.yml` default to `fetch-depth: 0` (or narrow targeted `git fetch origin <base_sha> <head_sha>` fallback).
3. **Trap 3 — Forged / Laundered Receipts & Self-Certification in the Same PR:**
   - *Risk:* In an untrusted PR, an author (or hallucinating agent) edits `S1-01.md` to `status: done` and hand-crafts a fake `verify-S1-01.log` with `Status: PASS` + matching `evidence_hashes` without running tests, OR copies `verify-S1-02.log` into `S1-01.md`'s `evidence:`.
   - *Resolution (Defense-in-Depth):*
     1. Bind receipt metadata strictly: `_parse_verify_receipt` MUST assert `Card: <ID>` == card ID, `Epic: <NAME>` == epic name, `Status: PASS`, `Exit Code: 0`, and `hash_matches == True` (`recorded_sha256 == actual_sha256`).
     2. Bind `Git HEAD`: check `git diff --name-only <receipt.git_head>..HEAD` for any overlap with `card.owns_paths` (or repo code). If code inside `owns_paths` changed *after* `verify` ran, fail as `STALE EVIDENCE (post-verify code drift)`.
     3. Detect PR-local receipt/status mutation (`receipt_mutated_in_pr` flag in Proof Packet) and support `--require-cross-model` (`writer != auditor` & `writer_model_family != auditor_model_family`) plus optional **CI Live Re-Verify Mode** (`verify_command` re-executed in trusted CI runner).
4. **Trap 4 — `owns_paths` Glob & Path-Traversal Edge Cases:**
   - *Risk:* PR paths with `./`, `../`, symlinks, Windows `\`, Unicode BiDi overrides, or macOS case-insensitivity (`Auth.py` vs `auth.py`) could bypass naive `fnmatch`.
   - *Resolution:* Normalize all diff paths via `eos_board.normalize_owned_path()` (rejecting `..`, absolute paths, NUL/control chars, and symlinks outside repo root), compare case-sensitively on Linux CI (`case_insensitive=False` default for Git PR gates, optional repo setting), and test against `security.protected_paths` using `eos_security._matches_protected_pattern()` **and** `eos_board.paths_overlap()`.
5. **Trap 5 — Secret / Private-Stream / Host-Path Leakage in Public PR Comments:**
   - *Risk:* Attaching `.eos-local/usage_ledger.json` details, private `visibility: private` card titles, or `/Users/<user>/...` absolute paths into a public GitHub PR comment leaks local PII/secrets.
   - *Resolution:* Public Proof Packet renderer explicitly filters out `private: true` / `visibility: private` cards (refusing or redacting with `[REDACTED PRIVATE CARD]`), omits local host paths (`repo_root`-relative only), strips ANSI/BiDi/control characters via `eos_security.sanitize_untrusted_text()`, and omits actor handles from `.eos-local/usage_ledger.json` (numeric aggregate wall-time / token / USD totals only when explicitly opted in via `--include-usage`).

### Lens 3 — Developer UX & Virality
- **10-Second Scannability:** Reviewers hate 200-line bot dumps. The Proof Packet puts a 3-line executive header at the top (`Verified by EOS: PASS` | `Blast Radius: 4/4 files in owns_paths (0 protected escapes)` | `Auditor: claude != gemini`), followed by `<details>` collapsible sections for Command Receipts (SHA-256), File-by-File Blast Radius, and Efficiency Receipt.
- **Actionable Error Messages:** When `check-pr --strict` fails, both CI logs and the PR comment state the exact failing card, exact offending path or stale SHA-256, and the exact 1-line local fix command (e.g., `python3 eos/epic.py verify S1-01 --epic specs/EPIC_021_PRF -- pytest -q`).
- **No False-Positive Revolt on Day 1:** `non_protected_creep` emits a visible warning pill (`PASS (SCOPE WARNING)`) by default unless `--strict-scope` (or `pr_proof.strict_scope: true`) is enabled, whereas `touches_protected_outside_owns` (`.github/**`, `eos/**`, `.env*`, auth/migrations if configured) **always fails closed** even without `--strict-scope`.

### Lens 4 — Go-To-Market & Distribution
- **Reusable Workflow vs. Composite Action Tradeoff:**
  - *Reusable Workflow* (`uses: novaspivack/eos/.github/workflows/pr-proof.yml@v1`) needs literally 5 lines in `.github/workflows/eos-pr-proof.yml`, handles `fetch-depth: 0`, Python setup, PyYAML caching, `check-pr --strict`, Job Summary, and comment upsert automatically — zero boilerplate.
  - *Composite Action* (`uses: novaspivack/eos/actions/eos-proof-check@v1`, or mirrored `novaspivack/eos-action@v1`) fits teams with an existing custom CI workflow that want to add one `steps:` entry (`- uses: novaspivack/eos/actions/eos-proof-check@v1`).
  - *Resolution:* Ship **both** backed by the exact same CLI (`epic.py gh check-pr`) so teams choose 5-line standalone workflow OR 1-line job step.

---

## Pillar 2 — What It Would Take to Build It

### Exact Files to Create / Modify

| Card | Files Owned | Purpose |
| :--- | :--- | :--- |
| **`S1-01`** | `framework/eos_proof.py` *(new)*, `modules/github_bridge/bridge.py`, `modules/github_bridge/hooks.py`, `tests/test_pr_proof_gate.py` *(new)* | Pure `evaluate_pr_proof_gate()`, git diff parser, `owns_paths` + `protected_paths` blast-radius engine, receipt binding & `Git HEAD` drift verifier in `framework/eos_proof.py`; thin GitHub adapter & Proof Packet Markdown/JSON/Check-Run formatter in `modules/github_bridge/`, `gh check-pr` CLI, `site_snapshot` proof readiness fields, unit tests. |
| **`S1-02`** | `framework/epic.py`, `framework/streams.py`, `framework/eos_mcp.py`, `framework/eos_doctor.py`, `tests/test_pr_proof_cli_mcp.py` *(new)* | Harden `stale` (`--require-git-head-fresh` / tracked vs gitignored receipt visibility), add `eos_check_pr_proof` read-only MCP tool, add `DOC-13` doctor check (workflow `pull_request_target` / `fetch-depth: 0` / `env:` hygiene), unit/integration tests. |
| **`S1-03`** | `actions/eos-proof-check/action.yml` *(new)*, `.github/workflows/eos-pr-proof-reusable.yml` *(new)*, `examples/ci/eos-pr-proof.yml` *(new)*, `examples/ci/eos-pr-proof-fork-comment.yml` *(new)*, `examples/ci/eos-github-bridge.yml`, `tests/test_pr_proof_action_workflows.py` *(new)* | Composite GitHub Action, reusable workflow, 5-line copy-paste template, safe two-stage `workflow_run` fork-PR commenter template, `eos-github-bridge.yml` upgrade option, YAML/script schema tests. |
| **`S2-01`** | `scripts/export_eos_tables_to_lean.py`, `scripts/check_eos_invariants.py`, `formal/lean/EOSFormal/PrProofGateMatrix.lean` *(new)*, `formal/lean/EOSFormal.lean`, `tests/test_pr_proof_chaos_fuzz.py` *(new)* | Auto-export 256-state `evaluate_pr_proof_gate` to Lean 4 (`0 sorry`, `0 axiom`), extend AST/workflow/PII ratchets in `check_eos_invariants.py`, seeded chaos fuzz suite. |
| **`S2-02`** | `framework/eos_site.py`, `framework/site_assets/{app.js,styles.css,index.html,i18n/*.json}`, `tests/test_dashboard_pr_proof.py` *(new)* | Dashboard `github_bridge` module panel & card drawer **PR Proof Readiness** badge + 1-click copy of `check-pr` CLI & 5-line Action YAML, localized across all **14** registered locales (`locales.json`) + RTL (`ar`, `he`). |
| **`S3-01`** | `scripts/install.py`, `instructions/*`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `modules/github_bridge/GITHUB_BRIDGE_RULES.md`, `examples/ci/README.md`, `docs/*`, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `SECURITY.md`, `tests/test_readme_and_quickstart.py` | Package `pr_proof.py` + `eos-pr-proof.yml` in `install.py`, update rules, handbooks, Assistant Knowledge, README/QUICKSTART, and CLI link tests. |
| **`S3-02`** | `docs/i18n/*`, `docs/VERIFICATION.md` | Refresh all 14 `docs/i18n/` files to exact canonical SHA-256 parity, live Chrome `@2x` visual QA (incl. RTL), cold cross-model `@verifier` audit (`0 P0`/`P1`/`P2`), full test/formal suite, record results in `docs/VERIFICATION.md`. |

### Formal Verification Kernel (`evaluate_pr_proof_gate`)

Pure Python function in `framework/eos_proof.py` (exported to `formal/lean/EOSFormal/PrProofGateMatrix.lean`, 8 booleans -> `256` states):

```python
PR_PROOF_DECISIONS: tuple[str, ...] = (
    "fail_no_linked_cards",
    "fail_protected_scope_creep",
    "fail_incomplete_cards",
    "fail_stale_or_invalid_evidence",
    "fail_cross_model_signoff",
    "fail_scope_creep",
    "pass_with_scope_warning",
    "pass_verified",
)

def evaluate_pr_proof_gate(
    has_linked_cards: bool,
    all_cards_done: bool,
    receipts_valid_and_fresh: bool,
    protected_outside_owns: bool,
    non_protected_creep: bool,
    strict_scope: bool,
    require_cross_model: bool,
    cross_model_distinct: bool,
) -> str:
    if not has_linked_cards:
        return "fail_no_linked_cards"
    if protected_outside_owns:
        return "fail_protected_scope_creep"
    if not all_cards_done:
        return "fail_incomplete_cards"
    if not receipts_valid_and_fresh:
        return "fail_stale_or_invalid_evidence"
    if require_cross_model and not cross_model_distinct:
        return "fail_cross_model_signoff"
    if non_protected_creep and strict_scope:
        return "fail_scope_creep"
    if non_protected_creep:
        return "pass_with_scope_warning"
    return "pass_verified"
```

Required Lean 4 `decide` theorems (`0 sorry`, `0 axiom`):
1. `no_linked_cards_fails`: `evaluatePrProofGate false ... = .fail_no_linked_cards`.
2. `protected_creep_always_fails`: `has_linked = true -> protected = true -> evaluatePrProofGate ... = .fail_protected_scope_creep` (even when `strict_scope = false`).
3. `incomplete_cards_never_pass`: `all_done = false -> result ∉ {.pass_verified, .pass_with_scope_warning}`.
4. `stale_or_invalid_never_passes`: `receipts_fresh = false -> result ∉ {.pass_verified, .pass_with_scope_warning}`.
5. `missing_cross_model_never_passes`: `req_cm = true -> cm_ok = false -> result ∉ {.pass_verified, .pass_with_scope_warning}`.
6. `strict_scope_blocks_unowned`: `strict_scope = true -> non_prot = true -> result ∉ {.pass_verified, .pass_with_scope_warning}`.
7. `pass_verified_iff`: exact biconditional characterizing when `.pass_verified` is returned.

*(TLA+ is **not** needed because PR proof evaluation is a stateless read-only gate with no concurrent lock state machine; existing TLA+ models remain green via `scripts/run_tlc.py`.)*

---

## Pillar 3 — How We'd Make It Work (End-to-End Architecture)

### 1. CLI Contract (`epic.py gh check-pr`)

```bash
python3 eos/epic.py gh check-pr \
  --epic specs/EPIC_021_PRF \
  --cards S1-01,S1-02 \
  --base origin/main --head HEAD \
  --strict --strict-scope --require-cross-model \
  --format md --json-out .eos-local/proof-packet.json
```

Inputs & Discovery:
- `--cards`: comma-separated IDs, OR `--pr-meta-file <JSON>` (reads PR title/body/branch via `\b([A-Z][A-Z0-9]*-\d+)\b`, matching `examples/ci/eos-github-bridge.yml:231`), OR `--auto-discover` across all repo epics.
- Diff source: `--diff-file <FILE>` (newline-separated changed paths for 100% offline deterministic testing) OR `--base <REF> --head <REF>` running `git diff --name-only <base>...<head>` (first verifying `git rev-parse --is-shallow-repository` / `git merge-base <base> <head>` succeeds; failing closed if shallow).
- Optional config block in `eos_repo_config.yaml` under `pr_proof:`:
  - `strict_scope` (`bool`, default `false` — warn on non-protected unowned edits unless `true`)
  - `allowed_unowned_globs` (`list[str]`, default `["specs/**/_eos/generated/**", "specs/**/evidence/**"]` — excludes non-protected generated/card evidence paths from scope creep noise)
  - `require_cross_model` (`bool`, default `false`, inherits/aligns with `skeptic.require_different_agent`)
  - `require_head_match` (`bool`, default `true` — checks `git diff --name-only <receipt.git_head>..HEAD` against `owns_paths`)
  - `allow_unlinked_prs` (`bool`, default `false` — when `true` and PR touches no code/only docs, allows explicit opt-out outside `--strict`)

### 2. Blast-Radius Classification Algorithm

For every normalized changed path `p` in the PR diff:
1. Check if `p` matches any linked card's `owns_paths` via `eos_board.paths_overlap(p, ow, case_insensitive=False)`.
   - Also check `allowed_unowned_globs` (excluding protected paths — **protected paths can NEVER be whitelisted via `allowed_unowned_globs`**, only via explicit card `owns_paths`!).
2. Check if `p` matches `eos_config.get_protected_paths(cfg)` via `eos_security._matches_protected_pattern(p, pat)`.
3. Bucket classification:
   - `in_scope`: matches a linked card's `owns_paths`.
   - `protected_escape`: matches `security.protected_paths` AND NOT in linked cards' `owns_paths` -> forces `protected_outside_owns = True` -> **hard FAIL**.
   - `unowned_non_protected`: neither in `owns_paths` nor `allowed_unowned_globs` nor protected -> flags `non_protected_creep = True` (also tags `eos_diff.is_sensitive_path(p)` prominently!).

### 3. Receipt, Hash & Code-Drift Verification

For every linked card `c`:
1. Card status must be `done`, zero open `depends_on`, zero `- [ ]` in `## Acceptance` / `## Remaining`, and NOT a `private: true` / `visibility: private` card leaking on a public PR.
2. Parse all `verify-*.log` refs in `c.evidence`:
   - Verify `Card: <c.id>` and `Epic: <ep.name>` match `c` (prevents cross-card receipt spoofing).
   - Verify `Status: PASS` and `Exit Code: 0`.
   - Verify `c.evidence_hashes[norm_ref]` exists AND equals `hash_evidence_target(resolved_path)` (`hash_matches == True`).
   - Verify `receipt.git_head` is a valid commit ancestor of `HEAD` and `git diff --name-only <receipt.git_head>..<head>` has **zero overlap** with `c.owns_paths` (if `c.owns_paths` is empty, zero overlap with any non-`_eos/` PR file).
3. Cross-model / Independent Auditor check (`_resolve_audit_attribution`):
   - Extracts `writer_agent` (`completed_by` / `agent`), `writer_model_family` (optional card metadata `writer_model_family` / `session_tool`), `auditor_agent` (`skeptic_by` in `## History` / frontmatter), and `auditor_model_family` (`reviewer_model` / `auditor_model_family`).
   - Aligns seamlessly with `EPIC_026_AUT` (`IDE-20`) cross-model schema when present, and falls back cleanly to `agent != skeptic_by` when `EPIC_026_AUT` is absent.

### 4. PR Proof Packet Output Schema (`<!-- eos-pr-summary -->`)

```markdown
<!-- eos-pr-summary -->
### Verified by EOS — `PASS` (`EPIC_021_PRF`)

- **Gate Verdict:** `PASS` (`pass_verified`) · **Cards:** `2/2 done` · **Blast Radius:** `4/4 files in owns_paths (0 protected escapes)`
- **Auditor Sign-Off:** `claude (coder)` != `gemini (skeptic)` · **Efficiency:** `18.4s verify` · `0 retry loops`

<details>
<summary>Proof Packet Details (Receipts, Blast Radius & Remediation)</summary>

| Card | Status | Verify Receipt | SHA-256 | HEAD Drift | Auditor |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `S1-01` | `done` | `PASS` (exit `0`, `11.2s`) | `sha256:9f82a1...` | `0 files drifted` | `verifier` |

#### Blast Radius Audit
- **In `owns_paths` (4):** `modules/github_bridge/pr_proof.py`, ...
- **Protected-path escapes (0):** _none_
- **Unowned files (0):** _none_

</details>

<sub>Verified deterministically by [EOS](https://github.com/novaspivack/eos) · Add `Verified by EOS` to any repo in 5 lines</sub>
```

*(JSON schema v1 emitted via `--json` / `--json-out` includes `schema_version: 1`, `verdict`, `exit_code`, `cards`, `blast_radius`, `receipts`, `cross_model`, `efficiency`, `remediation`, and sanitized `markdown` capped cleanly under GitHub's 65,536-char comment limit with deterministic truncation.)*

---

## Pillar 4 — How We'd Release It

### Release Track & Bundling Options (Post-`EPIC_020_GRD`)

> **Release Alignment:** Per Project Owner update (`2026-12-08 18:25 ET`), `EPIC_020_GRD` ships separately on its own release (`v1.3.1`). `EPIC_021_PRF` targets a **future release AFTER `EPIC_020_GRD`** (target version TBD — never bundled into `EPIC_020_GRD`).

1. **Option 1 — `v1.4.0` Proof + Onboarding Viral Duo (`EPIC_021_PRF` + `EPIC_022_ONB`):** Bundle PR Proof Packets with `eos init` / `eos replay` for a cohesive "10-Second Onboarding -> 1-Line PR Trust Gate" release.
2. **Option 2 — `v1.4.0` Standalone Flagship (`EPIC_021_PRF` first):** Fastest time-to-market (`M` effort) to ship `Verified by EOS` PR Checks and start accruing organic PR badges across OSS repos immediately.
3. **Option 3 — Phased Platform Wave (`v1.4.0`–`v1.5.0` across `EPIC_021_PRF`..`EPIC_026_AUT`):** Sequence `EPIC_021_PRF` -> `EPIC_022_ONB` -> `EPIC_023_TOP` -> `EPIC_024_WKT` -> `EPIC_026_AUT`.

### Packaging, Upgrade & Distribution Mechanics
- **PyPI (`epic-operating-system`):** Updated CLI (`eos gh check-pr`) available via `uvx --from epic-operating-system eos gh check-pr ...` with zero extra dependencies (`PyYAML` only).
- **Repo Installer & Doctor:** `scripts/install.py --destination <repo> --with-module github_bridge --upgrade` installs `pr_proof.py` + `examples/ci/eos-pr-proof.yml`; `eos doctor` (`DOC-13`) audits existing `.github/workflows/eos-*.yml` files for `fetch-depth: 0` and safe `pull_request` permissions.
- **GitHub Action Versioning:** Tag major rolling tag `v1` alongside immutable semver `vX.Y.Z` on `novaspivack/eos` (so `uses: novaspivack/eos/.github/workflows/pr-proof.yml@v1` works immediately) and optionally publish `novaspivack/eos-action@v1` to GitHub Marketplace.

### Open-Core (AGPL-3.0) vs. Commercial Edition (`IDE-08`) Boundary — **UNDECIDED**

> **Status:** No commercial boundary has been decided yet (`specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-08.md:25-32`). Below are the three candidate options for Project Owner decision:

| Option | AGPL-3.0 Open Source (`EPIC_021_PRF`) | Commercial / Enterprise (`IDE-08`) | Pros / Cons |
| :--- | :--- | :--- | :--- |
| **Option A (Recommended)** | Full single-repo `gh check-pr --strict`, Proof Packet PR comments, 1-line Action/Workflow, Lean 4 gate, cross-model badge. | Org-wide centralized branch-protection sync, multi-repo PR Proof aggregation dashboard, signed SLSA/SOC 2/ISO/HIPAA compliance export packs, Slack/Teams merge-gate approvals. | **Pros:** Maximum developer virality; zero friction on OSS/indie PRs; clear enterprise governance moat. **Cons:** Single-repo teams pay $0. |
| **Option B** | CLI `gh check-pr` + Markdown comment only. | GitHub Check Run inline line-annotations, cross-model verification enforcement, org templates. | **Pros:** Earlier SaaS trigger. **Cons:** Hurts free PR Check UX and weakens Show HN adoption hook. |
| **Option C** | Everything self-hosted in GitHub Actions under AGPL-3.0. | Hosted SaaS control plane + managed zero-setup webhook/app runner (`EOS GitHub App` with 1-click OAuth). | **Pros:** Purest open-source goodwill; GitHub App removes even 5-line YAML copy-pasting for paid teams. **Cons:** Requires operating a hosted GitHub App later. |

---

## Pillar 5 — How We Get People to Use It & Integrate It

1. **The 10-Second Aha Moment:** A reviewer opens a 900-line AI-authored PR. Instead of hunting through 18 files wondering *"Did the agent secretly edit `.github/workflows` or skip tests?"*, the top comment reads: **`Verified by EOS: PASS · 4/4 files in owns_paths · 0 protected escapes · SHA-256 pytest receipt (11.2s) · claude != gemini`**. Instant trust.
2. **Viral PR Billboard Loop (Prioritizing Broad Developer Virality First):**
   - Every PR comment includes a clean, non-spammy 1-line footer linking to the 5-line setup snippet. Every contributor, maintainer, and OSS reviewer on GitHub sees EOS Proof Packets in their normal PR workflow without installing anything locally first.
3. **Launch Channels & Content Hooks (Broad Dev Ecosystem First; Devin Secondary):**
   - **Show HN & X / Twitter:** Side-by-side 20-second video/GIF: *"Your AI coding agent just opened a 1,200-line PR. Did it touch auth or fake its tests?"* -> 5-line YAML -> red `SCOPE CREEP: touched .github/workflows/deploy.yml outside owns_paths` block vs. green `Verified by EOS` Proof Packet.
   - **Reddit (`r/programming`, `r/ClaudeAI`, `r/LocalLLaMA`, `r/ExperiencedDevs`):** Concrete postmortem-style demo showing how `Writer != Auditor` + blast-radius diff checks catch real agent scope drift.
   - **OSS Shield Badge & Template:** `[![Verified by EOS](...)]` README badge + 1-click `.github/workflows/eos-pr-proof.yml` drop-in for `Claude Code`, `Cursor`, `Codex`, `Antigravity`, `OpenCode`, and *(secondarily)* `Devin` PRs.
