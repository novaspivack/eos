# PR Proof Packets & Trust Handbook

Automatically attach tamper-evident verification receipts, blast-radius audits, and optional cryptographic commit signatures to every pull request, direct push to `main`, and GitHub Release—so reviewers and users can verify AI-assisted changes in seconds instead of reading thousands of lines blind. This beginner-friendly guide explains what **Verified by EOS** Proof Packets are, how the underlying trust stack works without requiring any exotic tools, and how to set up the 5-line GitHub Proof Gate and live `README.md` badge in five minutes.

## Table of Contents

1. [What Is an EOS PR Proof Packet? (Plain-English Explainer)](#what-is-an-eos-pr-proof-packet-plain-english-explainer)
2. [Who Benefits and How](#who-benefits-and-how)
3. [The Trust Stack Demystified](#the-trust-stack-demystified)
4. [Step-by-Step 5-Minute Walkthrough](#step-by-step-5-minute-walkthrough)
5. [Direct Pushes, GitHub Releases & Live README Badges (`v1.5.1`)](#direct-pushes-github-releases--live-readme-badges-v151)
6. [Configuration Reference](#configuration-reference)
7. [Troubleshooting Cheat Sheet](#troubleshooting-cheat-sheet)
8. [Related Handbooks](#related-handbooks)

---

## What Is an EOS PR Proof Packet? (Plain-English Explainer)

When an AI coding agent opens a pull request with 400 lines of changes across six files, reviewers face four recurring problems:

- **AI PR review fatigue:** It is hard to tell at a glance whether the tests actually ran on the final code or whether the agent only ran a partial check hours earlier.
- **Scope creep outside declared files:** An agent asked to fix a billing bug sometimes silently edits authentication middleware, CI workflows, or configuration files you never asked it to touch.
- **Post-verify code drift:** Tests passed at commit `A`, then someone tweaked one more file at commit `B` and merged without re-running verification.
- **Same-model self-audit:** The same AI model that wrote a subtle bug reviews its own diff and cheerfully signs off on it.

An **EOS PR Proof Packet** (displayed on GitHub as a **`Verified by EOS`** check run and collapsible PR summary comment) solves all four problems mechanically. Before a PR merges, EOS checks that the PR links to completed task cards, that every modified file stayed inside those cards' declared `owns_paths` (with strict protection around sensitive paths), that real test receipts (`verify-*.log`) match their SHA-256 hashes and final committed code, and optionally that commits are signed and reviewed by an independent model family.

[↑ Back to Top](#table-of-contents)

---

## Who Benefits and How

| Stakeholder | What Problem It Solves | What They Get Out of the Box |
| :--- | :--- | :--- |
| **Solo Developers** | Forgetting to re-run tests after a quick last-second tweak | Zero-ceremony local `check-pr --strict` sanity check and 1-commit PR flow without false drift errors |
| **PR Reviewers & Maintainers** | Reviewing massive AI-generated diffs without proof of scope or test runs | A single scannable `Verified by EOS` summary showing exact files touched, protected-path escapes, and real test exit codes |
| **Engineering Managers / CTOs** | Unverified AI code reaching `main` across mixed tools (Antigravity, Claude Code, Codex, Cursor) | Uniform, tool-agnostic merge evidence, retry-loop counts, and optional `Writer != Auditor` sign-off |
| **Security & Compliance Teams** | Silent edits to auth, secrets, or CI workflows and unauthenticated commits | Non-bypassable `security.protected_paths` enforcement, SHA-256 tamper-evident logs, and optional GPG/SSH/X.509 commit verification |
| **Open-Source Communities** | Untrusted fork PRs triggering unsafe CI workflows or flooding maintainers | Safe two-stage `workflow_run` fork PR commenting with zero `pull_request_target` head-checkout exposure |

[↑ Back to Top](#table-of-contents)

---

## The Trust Stack Demystified

EOS builds trust in four layered checks. Every check runs locally with **standard Python 3.10+ and PyYAML**—zero cloud lock-in and zero network calls.

### Layer 1: Tamper-Evident Receipts & `Owned Files SHA-256`

When you verify a card with `epic.py verify`, EOS runs your real test command (`shell=False`) and writes a plain-text receipt to `specs/<EPIC>/evidence/verify-<CARD>.log`. That receipt records:

- The card ID, epic name, agent handle, command, UTC timestamp, duration, status (`PASS`, `FAIL`, or `TIMEOUT`), and real exit code.
- The current `Git HEAD` commit hash at the moment tests ran.
- An **`Owned Files SHA-256`** digest computed deterministically over all existing regular files matching the card's `owns_paths`.

When the card is marked `done`, EOS pins the SHA-256 hash of `verify-<CARD>.log` inside the card's `evidence_hashes:` metadata. If anyone edits or deletes the receipt later, or changes owned code after tests pass, the PR Proof Gate catches it immediately.

### Layer 2: Optional Cryptographic Author Identity (Signed Commits)

For teams that want cryptographic proof of *who* authored every commit in a PR, EOS includes opt-in commit signature verification (`require_signed_commits`).

- **Default zero friction:** Off by default (`false`) so solo developers and quick trials are never blocked.
- **When enabled:** Uses pure-stdlib `git verify-commit --raw` to check every commit in the PR range for a valid GPG, SSH, or X.509 signature—failing closed if any commit is unsigned or untrusted.

### Layer 3: Supply-Chain File Integrity (`EOS_MANIFEST.json`)

Each EOS-installed repository tracks SHA-256 hashes of its EOS runtime scripts in `eos/EOS_MANIFEST.json`. When you run `verify-repo --strict` (or use the out-of-repo `~/.eos/bin/eos` Global Trusted CLI), EOS cross-checks those hashes against `~/.eos/trusted/OFFICIAL_MANIFEST.json` and scans Git hooks, VS Code tasks, devcontainers, and MCP configs for host-execution traps.

### Layer 4: Build-Time Lean 4 Proofs (Users Never Install Lean 4!)

How do you know the PR Proof Gate itself has no logic bugs or accidental bypasses across edge cases?

During EOS development and release builds, EOS exports the live 256-state Python decision table from `evaluate_pr_proof_gate()` directly into `formal/lean/EOSFormal/PrProofGateMatrix.lean` and proves 9 machine-checked `decide` theorems with **zero `sorry` and zero axioms**.

> **Important reassurance:** **End users NEVER install Lean 4!** Lean 4 runs only at EOS build and CI verification time inside the `novaspivack/eos` repository. Your repository and your GitHub Actions runner execute pure Python and PyYAML in milliseconds.

| Trust Layer | What It Guarantees | Required on User Machines |
| :--- | :--- | :--- |
| **Verification Receipts + `Owned Files SHA-256`** | Real test command passed on the exact committed owned files | Python 3.10+ & PyYAML |
| **Signed Commits *(opt-in)*** | Every PR commit carries a valid GPG, SSH, or X.509 signature | Git + configured signing key |
| **`EOS_MANIFEST.json` + `verify-repo`** | Installed EOS scripts match official hashes with no hidden hooks | Python 3.10+ & PyYAML |
| **Build-Time Lean 4 Gate Proofs** | All 256 gate combinations obey strict fail-closed precedence | **None** *(verified at EOS release time)* |

[↑ Back to Top](#table-of-contents)

---

## Step-by-Step 5-Minute Walkthrough

### Step 1: Initialize EOS in 10 Seconds

Run `eos init` inside any existing Git repository. It performs a safe, read-only X-Ray of your docs and IDE rules, adds reversible `<!-- eos:start --> ... <!-- eos:end -->` pointer blocks, and sets up your starter epic.

```sh
# Preview what eos init will configure without modifying files
uvx epic-operating-system init --dry-run

# Initialize EOS cleanly in your repository
uvx epic-operating-system init --yes
```

If you prefer vendoring EOS directly into `eos/` inside your repo instead of using `uvx`, run the installer with a starter epic:

```sh
# Alternative: install vendored eos/ with a 4-card starter epic
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter
```

### Step 2: Follow the 1-Commit Workflow (No False `HEAD` Drift)

A common question from newcomers is: *"If I run tests before I commit, won't committing change `Git HEAD` and trigger a drift error?"*

EOS handles the normal **1-commit PR flow** automatically:

1. Claim a card with explicit `owns_paths` covering the files you plan to change.
2. Edit your files inside `owns_paths`.
3. Run your test suite through `epic.py verify` so EOS records `Git HEAD` and `Owned Files SHA-256`.
4. Mark the card `done` via `epic.py release` (which pins the receipt hash).
5. Commit your code, card, and `verify-*.log` together in **one commit**, then run `check-pr --strict`.

Because `receipt_git_head` equals `receipt_commit^1`, no later commit modified `owns_paths`, and `Owned Files SHA-256` matches the committed Git blobs at `receipt_commit`, EOS passes the check with zero false drift errors.

```sh
# 1. Create a feature branch and claim a card with declared owns_paths
git checkout -b feat/S1-01-billing-fix
python3 eos/epic.py claim S1-01 --agent dev-1 --epic specs/EPIC_001_APP --owns-paths src/billing/ tests/test_billing.py

# 2. Run your real tests through epic.py verify (writes verify-S1-01.log)
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- python3 -m pytest -q tests/test_billing.py

# 3. Release the card as done (pins SHA-256 evidence hashes)
python3 eos/epic.py release S1-01 --agent dev-1 --status done --note "Billing tests green" --epic specs/EPIC_001_APP

# 4. Commit code + card + receipt together in one commit
git add src/billing/ tests/test_billing.py specs/EPIC_001_APP/
git commit -m "S1-01: fix billing tax rounding"

# 5. Run the exact PR Proof Gate locally before pushing
python3 eos/epic.py check-pr --base main --head HEAD --strict
```

### Step 3: Add the 5-Line `@v1` GitHub Action

Copy EOS's reusable workflow template into `.github/workflows/eos-pr-proof.yml`. The reusable workflow checks out full Git history (`fetch-depth: 0` so merge-base and drift checks work accurately) and calls `novaspivack/eos/actions/eos-proof-check@v1`.

```sh
# Create .github/workflows/eos-pr-proof.yml from the bundled 5-line template
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-pr-proof.yml .github/workflows/eos-pr-proof.yml
```

Here is the complete workflow file:

```yaml
# Verified by EOS — 5-Line Proof Gate Workflow (.github/workflows/eos-pr-proof.yml)
name: Verified by EOS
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
    uses: novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1
```

Commit and push this file alongside your branch, or merge it to `main` first so every PR and direct push to `main` runs the check automatically.

### Step 4: Read Your First `Verified by EOS` Badge

Once the workflow completes on a pull request, EOS posts a collapsible summary comment (marked `<!-- eos-pr-summary -->`) and creates a **Verified by EOS** GitHub Check Run:

- **Header verdict:** Shows **`PASS`**, **`PASS (SCOPE WARNING)`**, or **`FAIL`** alongside the linked epic name(s).
- **Summary bullets:**
  - **Cards:** How many linked cards are `done` with zero open dependencies or unchecked acceptance boxes.
  - **Blast Radius:** How many changed files fall inside `owns_paths`, plus how many protected paths were modified outside `owns_paths`.
  - **Auditor Sign-Off:** Shows whether an independent cross-model auditor signed off, or displays a non-blocking **`Same-Model Self-Audit`** notice when cross-model enforcement is off.
  - **Efficiency:** Total verification runtime and retry loops recorded in card history.
- **Expandable Proof Packet Details:** Contains a per-card receipt table (`Status`, truncated `SHA-256`, `HEAD Drift`, `Auditor`), full blast-radius file lists, and exact **Remediation** commands if anything needs fixing.

> **Privacy protection built in:** Private streams, `visibility: private` cards, `.eos-local/` paths, and local developer home directories are automatically scrubbed before rendering any PR Proof Packet.

### Step 5: Opt Into Cross-Model Verification & Signed Commits *(Optional)*

When you are ready for stricter governance, enable `Writer != Auditor` cross-model verification and cryptographic commit signing in `eos/eos_repo_config.yaml` (or pass the flags directly to `check-pr` or the reusable workflow):

```yaml
# eos/eos_repo_config.yaml
pr_proof:
  strict_scope: false          # true fails on any non-protected edit outside owns_paths
  require_cross_model: true    # fail unless writer and auditor use different model families
  require_signed_commits: true # fail unless every PR commit has a valid GPG/SSH/X.509 signature
```

You can also toggle these directly on the command line or in `.github/workflows/eos-pr-proof.yml`:

```sh
# Enforce strict scope, cross-model sign-off, and signed commits locally
python3 eos/epic.py check-pr --base main --head HEAD --strict --strict-scope --require-cross-model --require-signed-commits
```

See the [Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) for full details on configuring `Writer != Auditor` pairings and enterprise locks.

### Step 6: Safe Fork-PR Commenting & `DOC-13` Workflow Hygiene

Public open-source repositories accept pull requests from forks. GitHub restricts `GITHUB_TOKEN` to read-only on `pull_request` events from forks, so `eos-pr-proof-reusable.yml@v1` automatically skips PR comment writes on forks and uploads a sanitized `eos-proof-packet` artifact instead.

Never use `pull_request_target` combined with checking out the PR head commit—that pattern exposes repository secrets to untrusted fork code (a **PwnRequest** vulnerability). Instead, copy EOS's two-stage `workflow_run` commenter:

```sh
# Add the safe two-stage workflow_run fork PR commenter
cp /path/to/eos/examples/ci/eos-pr-proof-fork-comment.yml .github/workflows/eos-pr-proof-fork-comment.yml
```

How the two-stage commenter stays safe:

- Stage 1 runs unprivileged on `pull_request`, evaluates the PR Proof Gate, and uploads only the `eos-proof-packet` JSON/Markdown artifact.
- Stage 2 runs via `workflow_run` on the trusted default branch with **zero code checkout**, verifies `workflow_run.head_sha` against the live open PR via the GitHub API, strips active HTML/ANSI/BiDi characters, and upserts `<!-- eos-pr-summary -->`.

Run EOS Doctor (`DOC-13`) anytime to audit all workflows in `.github/workflows/` for PwnRequest traps, inline `${{ github.event.* }}` shell injection, missing `fetch-depth: 0`, and unresolved `@v1` action tags:

```sh
# Audit workflow security and full-history checkout hygiene (DOC-13)
python3 eos/epic.py doctor --no-global --strict
```

[↑ Back to Top](#table-of-contents)

---

## Direct Pushes, GitHub Releases & Live README Badges (`v1.5.1`)

Many solo developers and high-velocity teams push verified commits directly to `main` rather than opening a pull request for every change. Starting in **`v1.5.1`**, the same fail-closed **Verified by EOS** Proof Gate covers all three surfaces:

| Surface | Trigger / Source | What Reviewers & Users See |
| :--- | :--- | :--- |
| **Pull Requests** | `on: pull_request` | GitHub Check Run, collapsible `<!-- eos-pr-summary -->` PR comment, Actions Job Summary, and `eos-proof-packet` artifact |
| **Direct Pushes to `main`** | `on: push` (`branches: [main]`) | Green commit status check on `main`, full Proof Packet in the GitHub Actions Job Summary (`GITHUB_STEP_SUMMARY`), and `eos-proof-packet` artifact (skips PR comment writes cleanly; fails closed if owned files drifted or no card is linked) |
| **GitHub Releases** | `.github/workflows/release.yml` | **Verified by EOS** badge and verification footer stamped automatically on every published GitHub Release |
| **Live `README.md` Badge** | `eos init` (`build_verified_badge_snippet`) | Copy-ready Markdown badge wired to your repo's live `eos-pr-proof.yml` workflow status—turns red automatically if any PR or direct push breaks verification |

### Copy-Ready Live `README.md` Badge

When you run `eos init` (or `uvx epic-operating-system init --yes`), EOS detects your `origin` GitHub remote offline and prints a copy-ready live badge snippet at the end of the summary. You can also paste this into any repository's `README.md` (replacing `<owner>/<repo>` with your GitHub slug):

```markdown
[![Verified by EOS](https://github.com/<owner>/<repo>/actions/workflows/eos-pr-proof.yml/badge.svg)](https://github.com/<owner>/<repo>/actions/workflows/eos-pr-proof.yml)
```

> **Security note (`DOC-13`):** On `push` events, `actions/eos-proof-check/action.yml` binds `github.event_name`, `github.event.before`, and `github.sha` strictly via `env:` variables (zero inline `${{ github.event.* }}` shell interpolation) and verifies the exact `before..sha` commit range with `fetch-depth: 0`.

[↑ Back to Top](#table-of-contents)

---

## Configuration Reference

All `pr_proof:` settings live under `eos/eos_repo_config.yaml` and default to low-friction safe values:

| Key | Default | Effect |
| :--- | :--- | :--- |
| `pr_proof.strict_scope` | `false` | When `false`, unowned edits to non-protected files produce `pass_with_scope_warning`. When `true`, they fail with `fail_scope_creep`. |
| `pr_proof.allowed_unowned_globs` | `["specs/**/_eos/generated/**", "specs/**/evidence/**"]` | Paths exempted from unowned scope warnings. **Never** bypasses `security.protected_paths`. |
| `pr_proof.require_cross_model` | `false` *(inherits `skeptic.require_different_model_family`)* | Requires distinct writer vs. auditor model families (`fail_cross_model_signoff` if missing or same family). |
| `pr_proof.require_head_match` | `true` | Checks `verify-*.log` `Git HEAD` and `Owned Files SHA-256` against the PR head to block post-verify code drift. |
| `pr_proof.allow_unlinked_prs` | `false` | When `true` (and `--strict` is off), allows docs-only unlinked PRs (`README`, `.md`, `.rst`, `.txt`, `.adoc`) without failing. |
| `pr_proof.require_signed_commits` | `false` *(or `security.require_signed_commits`)* | Fails closed (`fail_unsigned_commits`) unless every commit in `base..head` passes `git verify-commit --raw`. |
| `pr_proof.case_insensitive` | `false` | Enables case-insensitive `owns_paths` matching (useful for mixed-case filesystems). |

### Local CLI & MCP Quick Reference

```sh
# Core check-pr (works on any repo without enabling github_bridge)
python3 eos/epic.py check-pr --base main --head HEAD --strict

# Emit JSON or GitHub Check-Run payload
python3 eos/epic.py check-pr --base main --head HEAD --format json
python3 eos/epic.py check-pr --base main --head HEAD --format check-run

# Inspect PR Proof readiness across all cards in the Dashboard or via MCP
python3 eos/epic.py site serve --writable --port 8765
```

Read-only MCP clients can also call **`eos_check_pr_proof`** or read **`eos://proof-packets`** (available in all profiles: `readonly`, `cos`, and `full`).

[↑ Back to Top](#table-of-contents)

---

## Troubleshooting Cheat Sheet

| Verdict / Status | Plain-English Meaning | Exact Fix Commands |
| :--- | :--- | :--- |
| **`PASS`** (`pass_verified`) | All linked cards are `done`, receipts valid and fresh, all files inside `owns_paths`, and all enabled checks green | Ready to merge—no action needed. |
| **`PASS (SCOPE WARNING)`** (`pass_with_scope_warning`) | Non-protected files were edited outside `owns_paths` while `strict_scope` is `false` | Review the unowned file list or expand `owns_paths:` on the card if intentional. |
| **`FAIL`** (`fail_no_linked_cards`) | No EOS card ID (e.g., `S1-01`) was found in `--cards`, PR title/body, branch name, or commit messages | Add the card ID to your PR title/body/branch, or pass `--cards S1-01` explicitly. |
| **`FAIL`** (`fail_scope_creep`) | Non-protected files were modified outside declared `owns_paths` while `--strict-scope` is enabled | Revert out-of-scope edits, or add the paths to the card's `owns_paths:` and re-verify. |
| **`FAIL`** (`fail_protected_scope_creep`) | Sensitive paths in `security.protected_paths` (auth, `.github/workflows/`, `eos/`, secrets) were modified outside `owns_paths` | Declare the exact protected paths on the card's `owns_paths:` (requires human approval in `multi_user` mode) or revert them. |
| **`FAIL`** (`fail_incomplete_cards`) | A linked card is not `done`, has open dependencies, or still has unchecked `- [ ]` acceptance/remaining boxes | Finish dependencies, check off acceptance items, verify, and release the card as `done`. |
| **`FAIL`** (`fail_stale_or_invalid_evidence` — *missing receipt*) | Linked card has no `verify-*.log` receipt attached | Run `epic.py verify` with your real test command and re-release the card as `done`. |
| **`FAIL`** (`fail_stale_or_invalid_evidence` — *receipt failed or tampered*) | Receipt recorded a non-zero exit code, `INVALIDATED_BY_REWIND`, or SHA-256 mismatch against `evidence_hashes` | Fix the failing test, re-run `epic.py verify`, and re-release or refresh evidence hashes cleanly. |
| **`FAIL`** (`fail_stale_or_invalid_evidence` — *post-verify drift*) | Owned files changed after `verify` ran, or `Owned Files SHA-256` does not match committed blobs | Re-run `epic.py verify`, update `done` evidence hashes, and commit the refreshed receipt. |
| **`FAIL`** (`fail_cross_model_signoff`) | Cross-model audit is required, but writer and auditor share a model family or auditor metadata is missing | Have a different model family audit and release with `--skeptic-by` and `--auditor-model-family`. |
| **`FAIL`** (`fail_unsigned_commits`) | `require_signed_commits` is enabled and one or more commits in `base..head` lack a trusted GPG/SSH/X.509 signature | Configure Git commit signing, re-sign commits (`git rebase --exec 'git commit --amend --no-edit -S'`), and push. |
| **`FAIL`** (`error_shallow_clone` / `diff_unavailable`) | CI checked out a shallow clone without full history (`merge-base` cannot be computed) | Set `fetch-depth: 0` on `actions/checkout@v4` in your workflow file. |
| **Notice: `Same-Model Self-Audit`** | Informational only (non-blocking): cross-model enforcement is off and no distinct auditor was recorded | Optional: opt into `require_cross_model: true` or run a second-opinion audit before merging. |

### Copy-Ready Fix Commands

```sh
# 1. Refresh a missing, failed, tampered, or drifted verification receipt
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- python3 -m pytest -q
python3 eos/epic.py release S1-01 --agent dev-1 --status done --note "Refreshed verification" --epic specs/EPIC_001_APP

# 2. Record an independent cross-model auditor sign-off
python3 eos/epic.py release S1-01 --agent dev-1 --status done --skeptic-by claude-verifier --auditor-model-family anthropic_claude --epic specs/EPIC_001_APP

# 3. Verify PR Proof locally (add --require-signed-commits or --require-cross-model as needed)
python3 eos/epic.py check-pr --base main --head HEAD --strict

# 4. Audit workflow YAML files for DOC-13 shallow-clone or PwnRequest traps
python3 eos/epic.py doctor --no-global --strict
```

[↑ Back to Top](#table-of-contents)

---

## Related Handbooks

- **[Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)** — Configure `Writer != Auditor` enforcement, model allowlists, enterprise policy locks, and Skeptic QA
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Install IDE plugin bundles, sync GitHub Issues & PRs, and wire `epic.py gh` workflows
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — Explore EOS's 4-layer Verification Pyramid (AST ratchets, chaos fuzzing, Lean 4 `decide` tables, TLA+)
- **[Power Workflows Handbook (`v1.5.0`)](POWER_WORKFLOWS_HANDBOOK.md)** — End-to-end workflows combining `eos init`, worktrees, `eos rewind`, PR Proof, `eos top`, and `eos replay`

[↑ Back to Top](#table-of-contents)
