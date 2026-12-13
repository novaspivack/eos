# PR Proof Packets & Trust Handbook

Automatically attach tamper-evident SHA-256 verification receipts, blast-radius audits, and optional GPG/SSH/X.509 cryptographic commit signatures to every pull request, direct push to `main`, and GitHub Release. This guide explains what **Verified by SwarmCNS™** Proof Packets are, how the four-layer trust stack works in pure Python, and how to enable the 5-line GitHub Proof Gate and live `README.md` badge in five minutes.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

An **SwarmCNS PR Proof Packet**—displayed on GitHub as a **`Verified by SwarmCNS`** check run and collapsible PR summary comment—is an automated merge-readiness audit attached to every pull request, direct push to `main`, and GitHub Release.

Instead of asking human reviewers to read hundreds of AI-generated lines blind, SwarmCNS verifies mechanically that every change traces back to completed task cards, stayed inside its declared file scope, ran real tests matching the exact committed code, and optionally passed signed-commit and independent cross-model audits.

### What Problem It Solves

When AI coding agents open pull requests, reviewers consistently hit four failure modes:

- **AI PR review fatigue:** Reviewers cannot tell at a glance whether tests actually ran on the final commit or hours earlier on stale code.
- **Scope creep outside declared files:** An agent asked to fix a billing bug may silently modify authentication middleware, CI workflows, or configuration files without mentioning it.
- **Post-verify code drift:** Tests pass on commit `A`, someone tweaks a file in commit `B`, and the PR merges with stale green status.
- **Same-model self-audit:** The same AI model that wrote a subtle bug reviews its own diff and signs off on it.

### Who It Is For

- **Solo developers** who want a fast local sanity check before pushing so last-second edits never slip past tests.
- **PR reviewers and maintainers** who want a scannable proof summary of blast radius, test exit codes, and auditor attribution.
- **Security, compliance, and open-source teams** who need protected-path enforcement, tamper-evident SHA-256 verification receipts, optional cryptographic commit signatures, and safe fork-PR CI workflows.

### Key Mental Model & Core Terms

Think of a PR Proof Packet as a **cryptographically pinned lab report** attached to every code change:

- **Card & `owns_paths`:** Each task **card** declares the exact files or directories (`owns_paths`) an agent is authorized to touch.
- **Protected Paths (`security.protected_paths`):** Sensitive areas such as auth logic, `.github/workflows/`, `cns/`, and secrets that cannot be edited outside declared ownership.
- **Tamper-Evident SHA-256 Verification Receipt:** A plain-text log (`verify-*.log`) written when tests run through `epic.py verify`, recording the real exit code, `Git HEAD`, and an **`Owned Files SHA-256`** digest over owned files—whose SHA-256 hash is pinned when the card closes.
- **Optional Cryptographic Commit Signatures:** Opt-in `git verify-commit --raw` enforcement verifying GPG, SSH, or X.509 signatures across every commit in a PR range.
- **Zero-Tooling Runtime:** Everything runs locally and in CI with standard **Python 3.10+ and PyYAML**—end users never install Lean 4 or cloud services.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Stakeholder | What Problem It Solves | What They Get Out of the Box |
| :--- | :--- | :--- |
| **Solo Developers** | Forgetting to re-run tests after a quick last-second tweak | Zero-ceremony local `check-pr --strict` sanity check and 1-commit PR flow without false drift errors |
| **PR Reviewers & Maintainers** | Reviewing massive AI-generated diffs without proof of scope or test runs | A single scannable `Verified by SwarmCNS` summary showing exact files touched, protected-path escapes, and real test exit codes |
| **Engineering Managers / CTOs** | Unverified AI code reaching `main` across mixed tools (Antigravity, Claude Code, Codex, Cursor) | Uniform, tool-agnostic merge evidence, retry-loop counts, and optional `Writer != Auditor` sign-off |
| **Security & Compliance Teams** | Silent edits to auth, secrets, or CI workflows and unauthenticated commits | Non-bypassable `security.protected_paths` enforcement, tamper-evident SHA-256 verification receipts, and optional GPG/SSH/X.509 commit verification |
| **Open-Source Communities** | Untrusted fork PRs triggering unsafe CI workflows or flooding maintainers | Safe two-stage `workflow_run` fork PR commenting with zero `pull_request_target` head-checkout exposure |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Follow how a typical fix moves from branch creation to a green **`Verified by SwarmCNS`** badge in one commit:

1. **Claim with explicit scope:** On branch `feat/S1-01-billing-fix`, an agent claims card `S1-01` in `specs/EPIC_001_APP` and declares `owns_paths` covering `src/billing/` and `tests/test_billing.py`.
2. **Edit and capture a tamper-evident receipt:** After fixing the rounding bug, the agent runs `pytest` *through* `epic.py verify S1-01`. SwarmCNS executes the real test command (`shell=False`), records `Git HEAD` plus the deterministic **`Owned Files SHA-256`** digest across `src/billing/` and `tests/test_billing.py`, and writes `specs/EPIC_001_APP/evidence/verify-S1-01.log`.
3. **Release and commit together (1-Commit Workflow):** The agent releases `S1-01` as `done`—which pins the SHA-256 hash of `verify-S1-01.log` inside the card's `evidence_hashes:` metadata—and commits code, card, and receipt in a single commit. Because `receipt_git_head` equals `receipt_commit^1`, no later commit modified `owns_paths`, and `Owned Files SHA-256` matches the committed Git blobs, SwarmCNS passes with **zero false `HEAD` drift**.
4. **Local pre-push check & GitHub Proof Gate:** Running `epic.py check-pr --base main --head HEAD --strict` locally previews the exact verdict. When pushed, the 5-line `.github/workflows/cns-pr-proof.yml` workflow posts the **Verified by SwarmCNS** check run and collapsible `<!-- eos-pr-summary -->` comment showing `PASS`, linked card status, blast radius (`0` protected escapes), `Same-Model Self-Audit` notice (or independent cross-model auditor sign-off), and runtime/retry metrics.
5. **What happens on drift or direct push:** If someone edits `src/billing/` after `verify` without re-running it, the gate fails closed (`fail_stale_or_invalid_evidence`). If a team pushes verified commits directly to `main`, the same gate records a commit status check, full Job Summary (`GITHUB_STEP_SUMMARY`), and `eos-proof-packet` artifact without needing an open PR.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Initialize SwarmCNS in 10 Seconds

Run `cns init` inside any existing Git repository. It performs a safe, read-only X-Ray of your docs and IDE rules, adds reversible `<!-- cns:start --> ... <!-- cns:end -->` pointer blocks, and sets up your starter epic:

```sh
# Preview what eos init will configure without modifying files
uvx swarmcns init --dry-run

# Initialize SwarmCNS cleanly in your repository
uvx swarmcns init --yes
```

If you prefer vendoring SwarmCNS directly into `cns/` inside your repo instead of using `uvx`, run the installer with a starter epic:

```sh
# Alternative: install vendored cns/ with a 4-card starter epic
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter
```

### Step 2: Follow the 1-Commit Workflow (No False `HEAD` Drift)

A common question from newcomers is: *"If I run tests before I commit, won't committing change `Git HEAD` and trigger a drift error?"*

SwarmCNS handles the normal **1-commit PR flow** automatically because `receipt_git_head` equals `receipt_commit^1`, no subsequent commit touches `owns_paths`, and `Owned Files SHA-256` matches the committed Git blobs at `receipt_commit`:

```sh
# 1. Create a feature branch and claim a card with declared owns_paths
git checkout -b feat/S1-01-billing-fix
python3 cns/epic.py claim S1-01 --agent dev-1 --epic specs/EPIC_001_APP --owns-paths src/billing/ tests/test_billing.py

# 2. Run your real tests through epic.py verify (writes verify-S1-01.log)
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP -- python3 -m pytest -q tests/test_billing.py

# 3. Release the card as done (pins SHA-256 evidence hashes)
python3 cns/epic.py release S1-01 --agent dev-1 --status done --note "Billing tests green" --epic specs/EPIC_001_APP

# 4. Commit code + card + receipt together in one commit
git add src/billing/ tests/test_billing.py specs/EPIC_001_APP/
git commit -m "S1-01: fix billing tax rounding"

# 5. Run the exact PR Proof Gate locally before pushing
python3 cns/epic.py check-pr --base main --head HEAD --strict
```

### Step 3: Add the 5-Line `@v2` GitHub Action

Copy SwarmCNS's reusable workflow template into `.github/workflows/cns-pr-proof.yml`. The reusable workflow checks out full Git history (`fetch-depth: 0` so merge-base and drift checks work accurately) and calls `swarmcns/swarmcns/actions/cns-proof-check@v2`:

```sh
# Create .github/workflows/cns-pr-proof.yml from the bundled 5-line template
mkdir -p .github/workflows
cp /path/to/swarmcns/examples/ci/cns-pr-proof.yml .github/workflows/cns-pr-proof.yml
```

Complete workflow file:

```yaml
# Verified by SwarmCNS — 5-Line Proof Gate Workflow (.github/workflows/cns-pr-proof.yml)
name: Verified by SwarmCNS
on:
  pull_request:
    types: [opened, synchronize, reopened]
  push:
    branches: [main]
permissions:
  contents: read
  pull-requests: write
  checks: write
jobs:
  eos-proof:
    uses: swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v2
```

Commit and push this file alongside your branch, or merge it to `main` first so every PR and direct push to `main` runs the check automatically.

### Step 4: Read Your First `Verified by SwarmCNS` Badge

Once the workflow completes on a pull request, SwarmCNS posts a collapsible summary comment (marked `<!-- eos-pr-summary -->`) and creates a **Verified by SwarmCNS** GitHub Check Run:

- **Header verdict:** Shows **`PASS`**, **`PASS (SCOPE WARNING)`**, or **`FAIL`** alongside the linked epic name(s).
- **Summary bullets:**
  - **Cards:** How many linked cards are `done` with zero open dependencies or unchecked acceptance boxes.
  - **Blast Radius:** How many changed files fall inside `owns_paths`, plus how many protected paths were modified outside `owns_paths`.
  - **Auditor Sign-Off:** Shows whether an independent cross-model auditor signed off, or displays a non-blocking **`Same-Model Self-Audit`** notice when cross-model enforcement is off.
  - **Efficiency:** Total verification runtime and retry loops recorded in card history.
- **Expandable Proof Packet Details:** Contains a per-card receipt table (`Status`, truncated `SHA-256`, `HEAD Drift`, `Auditor`), full blast-radius file lists, and exact **Remediation** commands if anything needs fixing.

*(Privacy protection is built in: private streams, `visibility: private` cards, `.cns-local/` paths, and local developer home directories are automatically scrubbed before rendering any PR Proof Packet.)*

### Step 5: Opt Into Cross-Model Verification & Signed Commits *(Optional)*

When you are ready for stricter governance, enable `Writer != Auditor` cross-model verification and optional GPG/SSH/X.509 cryptographic commit signing in `cns/cns_repo_config.yaml`:

```yaml
# cns/cns_repo_config.yaml
pr_proof:
  strict_scope: false          # true fails on any non-protected edit outside owns_paths
  require_cross_model: true    # fail unless writer and auditor use different model families
  require_signed_commits: true # fail unless every PR commit has a valid GPG/SSH/X.509 signature
```

You can also enforce these flags directly from the CLI (see the [Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) for pairings and enterprise policy locks):

```sh
# Enforce strict scope, cross-model sign-off, and signed commits locally
python3 cns/epic.py check-pr --base main --head HEAD --strict --strict-scope --require-cross-model --require-signed-commits
```

### Step 6: Set Up Safe Fork-PR Commenting & Run `DOC-13` Workflow Hygiene

Public open-source repositories accept pull requests from forks. GitHub restricts `GITHUB_TOKEN` to read-only on `pull_request` events from forks, so `cns-pr-proof-reusable.yml@v2` skips PR comment writes on forks and uploads a sanitized `eos-proof-packet` artifact instead.

Never use `pull_request_target` combined with checking out the PR head commit—that pattern exposes repository secrets to untrusted fork code (a **PwnRequest** vulnerability). Instead, copy SwarmCNS's two-stage `workflow_run` commenter and audit workflows regularly with `DOC-13`:

```sh
# 1. Add the safe two-stage workflow_run fork PR commenter
cp /path/to/swarmcns/examples/ci/cns-pr-proof-fork-comment.yml .github/workflows/cns-pr-proof-fork-comment.yml

# 2. Audit workflow security and full-history checkout hygiene (DOC-13)
python3 cns/epic.py doctor --no-global --strict
```

### Step 7: Add the Live `README.md` Badge

When you run `cns init` (or `uvx swarmcns init --yes`), SwarmCNS detects your `origin` GitHub remote offline and prints a copy-ready live badge snippet (`build_verified_badge_snippet`). You can also paste this into any repository's `README.md` (replacing `<owner>/<repo>` with your GitHub slug):

```markdown
[![Verified by SwarmCNS](https://github.com/<owner>/<repo>/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/<owner>/<repo>/actions/workflows/cns-pr-proof.yml)
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### The Four-Layer Trust Stack

SwarmCNS builds trust in four layered checks. Every runtime check runs locally with **standard Python 3.10+ and PyYAML**—zero cloud lock-in and zero network calls.

| Trust Layer | What It Guarantees | Required on User Machines |
| :--- | :--- | :--- |
| **Tamper-Evident SHA-256 Verification Receipts + `Owned Files SHA-256`** | Real test command passed on the exact committed owned files | Python 3.10+ & PyYAML |
| **Cryptographic Commit Signatures *(opt-in)*** | Every PR commit carries a valid GPG, SSH, or X.509 signature | Git + configured signing key |
| **`CNS_MANIFEST.json` + `verify-repo`** | Installed SwarmCNS scripts match official hashes with no hidden hooks | Python 3.10+ & PyYAML |
| **Build-Time Lean 4 Gate Proofs** | All 256 gate combinations obey strict fail-closed precedence | **None** *(verified at SwarmCNS release time)* |

- **Layer 1 — Tamper-Evident SHA-256 Verification Receipts & `Owned Files SHA-256`:** `epic.py verify` executes your real test command (`shell=False`) and writes `specs/<EPIC>/evidence/verify-<CARD>.log` recording card ID, epic name, agent handle, command, UTC timestamp, duration, status (`PASS`, `FAIL`, or `TIMEOUT`), real exit code, `Git HEAD`, and **`Owned Files SHA-256`** over all existing regular files matching `owns_paths`. On `done`, `epic.py release` pins the SHA-256 hash of `verify-<CARD>.log` inside the card's `evidence_hashes:` metadata so post-test edits or tampered logs fail closed.
- **Layer 2 — Optional Cryptographic Author Identity (`require_signed_commits`):** Defaults to `false` for zero solo friction. When `true`, SwarmCNS runs pure-stdlib `git verify-commit --raw` across every commit in the PR range to validate GPG, SSH, or X.509 signatures, failing closed on any unsigned or untrusted commit.
- **Layer 3 — Supply-Chain File Integrity (`CNS_MANIFEST.json`):** Each EOS-installed repository tracks SHA-256 hashes of its SwarmCNS runtime scripts in `cns/CNS_MANIFEST.json`. Running `verify-repo --strict` (or using `~/.cns/bin/cns`) cross-checks those hashes against `~/.cns/trusted/OFFICIAL_MANIFEST.json` and scans Git hooks, VS Code tasks, devcontainers, and MCP configs for host-execution traps (`TamperedRepoError`, exit `3`).
- **Layer 4 — Build-Time Lean 4 Proofs:** During SwarmCNS release builds, SwarmCNS exports the live 256-state Python decision table from `evaluate_pr_proof_gate()` into `formal/lean/CnsFormal/PrProofGateMatrix.lean` and proves 9 machine-checked `decide` theorems with **zero `sorry` and zero axioms**. **End users never install Lean 4.**

### Direct Pushes, GitHub Releases & `DOC-13` Workflow Hygiene

Starting in `v1.5.1`, the same fail-closed **Verified by SwarmCNS** Proof Gate covers all three delivery surfaces:

| Surface | Trigger / Source | What Reviewers & Users See |
| :--- | :--- | :--- |
| **Pull Requests** | `on: pull_request` | GitHub Check Run, collapsible `<!-- eos-pr-summary -->` PR comment, Actions Job Summary, and `eos-proof-packet` artifact |
| **Direct Pushes to `main`** | `on: push` (`branches: [main]`) | Green commit status check on `main`, full Proof Packet in the GitHub Actions Job Summary (`GITHUB_STEP_SUMMARY`), and `eos-proof-packet` artifact (skips PR comment writes cleanly; fails closed if owned files drifted or no card is linked) |
| **GitHub Releases** | `.github/workflows/release.yml` | **Verified by SwarmCNS** badge and verification footer stamped automatically on every published GitHub Release |
| **Live `README.md` Badge** | `cns init` (`build_verified_badge_snippet`) | Copy-ready Markdown badge wired to your repo's live `cns-pr-proof.yml` workflow status—turns red automatically if any PR or direct push breaks verification |

- **Two-Stage Fork-PR `workflow_run` Model:** Stage 1 runs unprivileged on `pull_request`, evaluates the PR Proof Gate, and uploads only the sanitized `eos-proof-packet` JSON/Markdown artifact. Stage 2 (`cns-pr-proof-fork-comment.yml`) runs via `workflow_run` on the trusted default branch with **zero code checkout**, verifies `workflow_run.head_sha` against the live open PR via the GitHub API, strips active HTML/ANSI/BiDi characters, and upserts `<!-- eos-pr-summary -->`.
- **Approved-Base Monotonic PR Proof Policy (`approved_base_monotonic`):** `framework/cns_proof.py` resolves `merge-base(base, head)` (`approved_base_commit`) and loads `cns_repo_config.yaml` directly from that approved base commit via `git show` (with symlink and byte-limit checks). Branch edits can tighten `pr_proof`, `security.protected_paths`, `holdout.paths`, or `skeptic` rules, but can never weaken gates established on the approved base.
- **Signed Build Provenance & Attestation Verification (`.github/workflows/publish-pypi.yml`):** Official PyPI wheel and source distribution builds are attested by SHA-pinned `actions/attest-build-provenance` (`v4.2.2`). Verify downloaded release artifacts locally before installing:

```sh
# Verify SLSA build provenance against swarmcns/swarmcns before installing
gh attestation verify dist/*.whl --repo swarmcns/swarmcns
```

- **Read-Only Reviewer Sandbox (`epic.py sandbox reviewer`):** Review or run read-only verification checks inside a network-denied, read-only reviewer sandbox (`auto`, `oci`, or `macos` backend presets) without exposing host credentials:

```sh
# Preview or execute a read-only check inside the network-denied reviewer sandbox
python3 cns/epic.py sandbox reviewer --dry-run
python3 cns/epic.py sandbox reviewer -- python3 -m pytest -q tests/test_auth.py
```

- **`DOC-13` Workflow Audit:** `epic.py doctor --no-global --strict` inspects `.github/workflows/` for PwnRequest (`pull_request_target` head-checkout) traps, inline `${{ github.event.* }}` shell injection, missing `fetch-depth: 0`, and unresolved `@v1` action tags. On `push` events, `actions/cns-proof-check/action.yml` binds `github.event_name`, `github.event.before`, and `github.sha` strictly via `env:` variables and verifies the exact `before..sha` range with `fetch-depth: 0`.

### Opt-In Plan-First & Pre-Ship QA / Compliance / Human-Review Gates (`cns plan-gate`, `cns qa-gate`)

Both `plan_gate` and `qa_gate` (`framework/cns_plan_gate.py`, proved across `256` states in `PlanAndQaGateMatrix.lean`) are **`100%` OFF globally by default** for zero solo friction. Repositories or individual specs/cards can opt in monotonically—specs and cards can **only escalate** requirements, never relax repository, playbook, or Master Policy rules:

- **Plan-First Gate (`epic.py plan-gate`):** Binds spec/plan approvals and spec-stage checks (`coding_standards`, `compliance`, `reuse_and_integration`) to exact `spec_sha256` and `playbook_sha256` digests (`docs/CODING_STANDARDS.md`, `docs/QA_PLAYBOOK.md`, `docs/COMPLIANCE_PLAYBOOK.md`).
- **Pre-Ship QA / Safety / Compliance Gate (`epic.py qa-gate`):** Binds QA receipts (`plane`, `methodology`, `harness`, `compliance`, `test_plan`, `simulation_plan`) to `(git_head, surface_tree_sha256, playbook_sha256, harness_id)` with **zero untrusted script auto-execution** from playbooks. Built-in methodologies include `visual_qa`, `e2e_holdout`, `perf_speedup`, `lean_proof_audit`, `security_verifier`, `safety_eval`, and `compliance_eval`.
- **Human-Only Default `human_review` Sign-Off:** The `human_review` plane requires a human actor by default (`--actor-kind human`), allowing `mandated_agent` delegation only when `qa_gate.allow_mandated_agent_human_review: true` is explicitly paired with an active human-approved `cns/mandates.yaml` `human_review_signoff` rule (never when `strict_human_only` locks it). Any edit to linked specs, playbooks, `git HEAD`, or touched files invalidates affected receipts (`exit 4` `EXIT_AWAITING_APPROVAL`; `exit 3` `EXIT_AWAITING_HUMAN`; `exit 5` `EXIT_GOVERNANCE_BLOCKED`).

```sh
# Check or approve a digest-bound spec/plan gate
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP --spec specs/001_001_AUTH.md
python3 cns/epic.py plan-gate approve S1-01 --epic specs/EPIC_001_APP --spec specs/001_001_AUTH.md --actor owner --actor-kind human

# Record and enforce a HEAD + playbook-bound pre-ship QA check
python3 cns/epic.py qa-gate record S1-01 --epic specs/EPIC_001_APP --check plane:e2e_holdout --pass --actor owner --actor-kind human
python3 cns/epic.py qa-gate check S1-01 --epic specs/EPIC_001_APP
```

### Configuration Reference (`cns/cns_repo_config.yaml`)

All `pr_proof:` settings live under `cns/cns_repo_config.yaml` and default to low-friction safe values:

| Key | Default | Effect |
| :--- | :--- | :--- |
| `pr_proof.strict_scope` | `false` | When `false`, unowned edits to non-protected files produce `pass_with_scope_warning`. When `true`, they fail with `fail_scope_creep`. |
| `pr_proof.allowed_unowned_globs` | `["specs/**/_cns/generated/**", "specs/**/evidence/**"]` | Paths exempted from unowned scope warnings. **Never** bypasses `security.protected_paths`. |
| `pr_proof.require_cross_model` | `false` *(inherits `skeptic.require_different_model_family`)* | Requires distinct writer vs. auditor model families (`fail_cross_model_signoff` if missing or same family). |
| `pr_proof.require_head_match` | `true` | Checks `verify-*.log` `Git HEAD` and `Owned Files SHA-256` against the PR head to block post-verify code drift. |
| `pr_proof.allow_unlinked_prs` | `false` | When `true` (and `--strict` is off), allows docs-only unlinked PRs (`README`, `.md`, `.rst`, `.txt`, `.adoc`) without failing. |
| `pr_proof.require_signed_commits` | `false` *(or `security.require_signed_commits`)* | Fails closed (`fail_unsigned_commits`) unless every commit in `base..head` passes `git verify-commit --raw`. |
| `pr_proof.case_insensitive` | `false` | Enables case-insensitive `owns_paths` matching (useful for mixed-case filesystems). |

### Local CLI & MCP Quick Reference

```sh
# Core check-pr (works on any repo without enabling github_bridge)
python3 cns/epic.py check-pr --base main --head HEAD --strict

# Emit JSON or GitHub Check-Run payload
python3 cns/epic.py check-pr --base main --head HEAD --format json
python3 cns/epic.py check-pr --base main --head HEAD --format check-run

# Inspect PR Proof readiness across all cards in the Dashboard or via MCP
python3 cns/epic.py site serve --writable --port 8765
```

Read-only MCP clients can also call **`cns_check_pr_proof`** or read **`cns://proof-packets`** (available in all profiles: `readonly`, `owner_readonly`, `cos`, and `full`).

### Troubleshooting Cheat Sheet & Fix Commands

| Verdict / Status | Plain-English Meaning | Exact Fix Commands |
| :--- | :--- | :--- |
| **`PASS`** (`pass_verified`) | All linked cards are `done`, receipts valid and fresh, all files inside `owns_paths`, and all enabled checks green | Ready to merge—no action needed. |
| **`PASS (SCOPE WARNING)`** (`pass_with_scope_warning`) | Non-protected files were edited outside `owns_paths` while `strict_scope` is `false` | Review the unowned file list or expand `owns_paths:` on the card if intentional. |
| **`FAIL`** (`fail_no_linked_cards`) | No SwarmCNS card ID (e.g., `S1-01`) was found in `--cards`, PR title/body, branch name, or commit messages | Add the card ID to your PR title/body/branch, or pass `--cards S1-01` explicitly. |
| **`FAIL`** (`fail_scope_creep`) | Non-protected files were modified outside declared `owns_paths` while `--strict-scope` is enabled | Revert out-of-scope edits, or add the paths to the card's `owns_paths:` and re-verify. |
| **`FAIL`** (`fail_protected_scope_creep`) | Sensitive paths in `security.protected_paths` (auth, `.github/workflows/`, `cns/`, secrets) were modified outside `owns_paths` | Declare the exact protected paths on the card's `owns_paths:` (requires human approval in `multi_user` mode) or revert them. |
| **`FAIL`** (`fail_incomplete_cards`) | A linked card is not `done`, has open dependencies, or still has unchecked `- [ ]` acceptance/remaining boxes | Finish dependencies, check off acceptance items, verify, and release the card as `done`. |
| **`FAIL`** (`fail_stale_or_invalid_evidence` — *missing receipt*) | Linked card has no `verify-*.log` receipt attached | Run `epic.py verify` with your real test command and re-release the card as `done`. |
| **`FAIL`** (`fail_stale_or_invalid_evidence` — *receipt failed or tampered*) | Receipt recorded a non-zero exit code, `INVALIDATED_BY_REWIND`, or SHA-256 mismatch against `evidence_hashes` | Fix the failing test, re-run `epic.py verify`, and re-release or refresh evidence hashes cleanly. |
| **`FAIL`** (`fail_stale_or_invalid_evidence` — *post-verify drift*) | Owned files changed after `verify` ran, or `Owned Files SHA-256` does not match committed blobs | Re-run `epic.py verify`, update `done` evidence hashes, and commit the refreshed receipt. |
| **`FAIL`** (`fail_cross_model_signoff`) | Cross-model audit is required, but writer and auditor share a model family or auditor metadata is missing | Have a different model family audit and release with `--skeptic-by` and `--auditor-model-family`. |
| **`FAIL`** (`fail_unsigned_commits`) | `require_signed_commits` is enabled and one or more commits in `base..head` lack a trusted GPG/SSH/X.509 signature | Configure Git commit signing, re-sign commits (`git rebase --exec 'git commit --amend --no-edit -S'`), and push. |
| **`FAIL`** (`error_shallow_clone` / `diff_unavailable`) | CI checked out a shallow clone without full history (`merge-base` cannot be computed) | Set `fetch-depth: 0` on `actions/checkout@v4` in your workflow file. |
| **Notice: `Same-Model Self-Audit`** | Informational only (non-blocking): cross-model enforcement is off and no distinct auditor was recorded | Optional: opt into `require_cross_model: true` or run a second-opinion audit before merging. |

```sh
# 1. Refresh a missing, failed, tampered, or drifted verification receipt
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP -- python3 -m pytest -q
python3 cns/epic.py release S1-01 --agent dev-1 --status done --note "Refreshed verification" --epic specs/EPIC_001_APP

# 2. Record an independent cross-model auditor sign-off
python3 cns/epic.py release S1-01 --agent dev-1 --status done --skeptic-by claude-verifier --auditor-model-family anthropic_claude --epic specs/EPIC_001_APP

# 3. Verify PR Proof locally (add --require-signed-commits or --require-cross-model as needed)
python3 cns/epic.py check-pr --base main --head HEAD --strict

# 4. Audit workflow YAML files for DOC-13 shallow-clone or PwnRequest traps
python3 cns/epic.py doctor --no-global --strict
```

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)** — Configure `Writer != Auditor` enforcement, model allowlists, enterprise policy locks, and Skeptic QA
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Install IDE plugin bundles, sync GitHub Issues & PRs, and wire `epic.py gh` workflows
- **[Quality Gates, Remote Leases & Fork Mode Handbook](QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)** — Approved-base monotonic PR proofs, SLSA build provenance (`gh attestation verify`), read-only `sandbox reviewer`, `plan_gate`/`qa_gate`, and fork coordinator CI
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — Explore SwarmCNS's 4-layer Verification Pyramid (AST ratchets, chaos fuzzing, Lean 4 `decide` tables, TLA+)
- **[Power Workflows Handbook (`v1.5.0`)](POWER_WORKFLOWS_HANDBOOK.md)** — End-to-end workflows combining `cns init`, worktrees, `cns rewind`, PR Proof, `cns top`, and `cns replay`

[↑ Back to Top](#table-of-contents)
