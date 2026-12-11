# EOS GitHub Actions CI Templates

Drop-in GitHub Actions workflow templates for running strict **EOS (Epic Operating System)** validation, publishing **Verified by EOS** pull-request proof packets (including safe fork PR commenting), bridging GitHub issues, and turning failed CI runs into quarantined `BUG-*` cards.

## Table of Contents

1. [Available CI Workflow Templates](#1-available-ci-workflow-templates)
2. [Strict Epic & Evidence Validation (`eos-validate.yml`)](#2-strict-epic--evidence-validation-eos-validateyml)
3. [Verified by EOS 5-Line PR Proof Gate (`eos-pr-proof.yml`)](#3-verified-by-eos-5-line-pr-proof-gate-eos-pr-proofyml)
4. [Two-Stage Fork-PR Safe Proof Commenter (`eos-pr-proof-fork-comment.yml`)](#4-two-stage-fork-pr-safe-proof-commenter-eos-pr-proof-fork-commentyml)
5. [CI Failure to Quarantined `BUG-*` Card Intake (`eos-ci-bug-intake.yml`)](#5-ci-failure-to-quarantined-bug--card-intake-eos-ci-bug-intakeyml)
6. [Security Hygiene and Customization (`DOC-13`)](#6-security-hygiene-and-customization-doc-13)

---

## 1. Available CI Workflow Templates

| Template File | Purpose | Key Trigger & Security Model |
| :--- | :--- | :--- |
| [`eos-validate.yml`](eos-validate.yml) | Strict epic schema, evidence freshness, and rule-conflict checks. | `pull_request` + `push` (`main`), `contents: read`, `fetch-depth: 0`. |
| [`eos-pr-proof.yml`](eos-pr-proof.yml) | 5-line **Verified by EOS** PR & direct-push proof gate calling the reusable workflow. | `pull_request` + `push` (`main`), least-privilege `contents: read`, `pull-requests: write`, `checks: write`. |
| [`eos-pr-proof-fork-comment.yml`](eos-pr-proof-fork-comment.yml) | Safe two-stage fork-PR Proof Packet commenter. | `workflow_run` (`NO` checkout, `NO` `pull_request_target`), SHA-verified PR targeting. |
| [`eos-fork-coordinator.yml`](eos-fork-coordinator.yml) | Safe outside-contributor issue claim + fork PR Proof coordinator (`gh work-issue --fork`). | `issues`/`issue_comment` + `pull_request_target` (checks out trusted default branch ONLY, `0` fork head checkout) + `workflow_run`. |
| [`eos-ci-bug-intake.yml`](eos-ci-bug-intake.yml) | Turns failing CI runs into scrubbed, quarantined `BUG-*` cards. | `workflow_run` (same-repo failures) + `workflow_dispatch`, `env:`-bound payloads only. |
| [`eos-github-bridge.yml`](eos-github-bridge.yml) | Syncs labeled GitHub issues to EOS cards and posts PR card summaries. | `issues` + `pull_request`, serialized `concurrency`, `env:`-bound JSON. |
| [`eos-intake.yml`](eos-intake.yml) | Webhook intake (`card`, `inbox`, `snapshot`) via `repository_dispatch`. | `repository_dispatch`, `<untrusted_external_intake>` quarantine fencing. |
| [`eos-intake-email.yml`](eos-intake-email.yml) | Cloudflare Email Worker (`eos-intake-email`) HMAC-verified inbox dispatch. | `repository_dispatch`, `verify_cloudflare_hmac_envelope`, `eos intake sync-email`. |
| [`eos-intake-web.yml`](eos-intake-web.yml) | Cloudflare Turnstile Web Contact Form (`eos-intake-web`) HMAC-verified inbox dispatch. | `repository_dispatch`, `verify_cloudflare_hmac_envelope`, `eos intake add --source-channel web_turnstile`. |
| [`eos-eval-regression-gate.yml`](eos-eval-regression-gate.yml) | Frozen golden eval regression gate (score, p95 latency, cost bounds). | `pull_request` + `workflow_dispatch`, `contents: read`, 40-char SHA pinned. |
| [`eos-hygiene-docs-sweep.yml`](eos-hygiene-docs-sweep.yml) | Weekly read-only hygiene, stale, privacy, rule-lint, doctor, and link sweep. | `schedule` + `workflow_dispatch`, `contents: read`, 40-char SHA pinned. |

[↑ Back to Top](#table-of-contents)

---

## 2. Strict Epic & Evidence Validation (`eos-validate.yml`)

Copy `eos-validate.yml` into your repository's `.github/workflows/` directory and commit it:

```sh
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-validate.yml .github/workflows/eos-validate.yml
```

Once pushed, GitHub Actions runs three checks on every pull request and push to `main`:

| Step | Command | What It Catches |
| :--- | :--- | :--- |
| **Strict Epic Validation** | `python eos/epic.py validate --strict --epic <EPIC>` | Schema errors, dependency cycles, broken spec or decision links, modified append-only `DECISIONS.md` entries, and stale generated files. |
| **Evidence Freshness** | `python eos/epic.py stale --strict` | `done` cards whose recorded evidence files changed after completion or were deleted, plus abandoned claims. |
| **Rule-Conflict Linter** | `python eos/epic.py check-rules --strict` | Conflicting agent instructions, competing live status trackers, always-on rule bloat, and duplicate spec names. |

> **Why `fetch-depth: 0` is important:** `validate --strict` compares `_eos/DECISIONS.md` against Git history to confirm past decisions were never silently altered. Full Git history lets that check work accurately in CI.

[↑ Back to Top](#table-of-contents)

---

## 3. Verified by EOS 5-Line PR Proof Gate (`eos-pr-proof.yml`)

Use [`eos-pr-proof.yml`](eos-pr-proof.yml) when you want an instant **Verified by EOS** GitHub Actions check on every PR **and direct push to `main`** with minimal YAML boilerplate:

```sh
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-pr-proof.yml .github/workflows/eos-pr-proof.yml
```

The 5-line job delegates directly to `novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1`:

- Verifies linked EOS cards, SHA-256 `verify-*.log` receipts, blast-radius `owns_paths` coverage, optional signed commits, and optional cross-model Writer != Auditor checks (`eos check-pr --strict`).
- On **`pull_request`** events: writes a concise **Verified by EOS** summary to `GITHUB_STEP_SUMMARY`, uploads the `eos-proof-packet` artifact (`eos-proof-packet.json` + `eos-proof-packet.md`), and upserts the `<!-- eos-pr-summary -->` PR comment on same-repository PRs (cleanly skipping comment writes on read-only fork PRs).
- On **direct `push` to `main`**: verifies the exact `github.event.before..github.sha` commit range (bound strictly via `env:` for `DOC-13` safety), publishes the Proof Packet to `GITHUB_STEP_SUMMARY`, uploads `eos-proof-packet`, skips PR comment writes cleanly, and fails closed if any owned file drifted or no linked EOS card is present. Pair it with the live `README.md` badge printed by `eos init` so your repository badge reflects live `main` verification status.

[↑ Back to Top](#table-of-contents)

---

## 4. Two-Stage Fork-PR Safe Proof Commenter (`eos-pr-proof-fork-comment.yml`)

For open-source repositories accepting external fork PRs, pair `eos-pr-proof.yml` with [`eos-pr-proof-fork-comment.yml`](eos-pr-proof-fork-comment.yml):

```sh
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-pr-proof-fork-comment.yml .github/workflows/eos-pr-proof-fork-comment.yml
```

How the two-stage security model prevents `pull_request_target` / PwnRequest exploits:

- **Stage 1 (`eos-pr-proof.yml`):** Runs in the unprivileged `pull_request` context with read-only permissions for forks and uploads the `eos-proof-packet` artifact.
- **Stage 2 (`eos-pr-proof-fork-comment.yml`):** Triggers via `workflow_run` (`workflows: ["Verified by EOS"]`) on the trusted default branch with **no `actions/checkout`**, **no `contents` permission**, and **no `pull_request_target`**.
- **Strict artifact & PR verification:** Validates `eos-proof-packet.json` (`schema_version == 1`), verifies the PR number against `workflow_run.head_sha` and live GitHub PR state, strips ANSI/control/BiDi/active HTML/comments, caps output at `65,000` chars, and upserts `<!-- eos-pr-summary -->`.

[↑ Back to Top](#table-of-contents)

---

## 5. CI Failure to Quarantined `BUG-*` Card Intake (`eos-ci-bug-intake.yml`)

Copy [`eos-ci-bug-intake.yml`](eos-ci-bug-intake.yml) to turn failed same-repository CI runs automatically into scrubbed, quarantined `BUG-*` cards (requires the optional `trackers` module):

```sh
# 1. Ensure the optional trackers module is installed in your repo
python3 /path/to/eos/scripts/install.py --destination . --upgrade --with-module trackers

# 2. Copy the CI bug-intake workflow
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-ci-bug-intake.yml .github/workflows/eos-ci-bug-intake.yml
```

Key behaviors:

- **Safe trigger boundary:** Runs on `workflow_run` (`conclusion == 'failure'` from the same repository only — skipping fork PRs) or manual `workflow_dispatch` (`run_id`).
- **Scrubbed quarantine intake:** Fetches failed job logs via GitHub REST API and pipes JSON into `epic.py sync import --provider ci-log --stdin --json`, which scrubs DSNs/cookies/auth headers/DB URLs/tokens/PII, fences `<untrusted_external>`, pins a scrubbed snapshot under `evidence/snapshots/`, and adds a reproduction `## Acceptance` checklist.
- **Scoped commits only:** Stages only `specs/` and `_eos/` (never `git add -A`) under serialized `concurrency`.

See the [Sentry, Datadog & CI Log Bug-Intake Guide](../integrations/sentry-ci-bug-intake.md) for local `gh run view --log-failed` one-liners and Sentry/Datadog recipes.

[↑ Back to Top](#table-of-contents)

---

## 6. Security Hygiene and Customization (`DOC-13`)

Every EOS workflow template follows the `DOC-13` invariants enforced automatically by `epic.py doctor`:

- **Zero `pull_request_target` + head checkout:** Never combine `pull_request_target` with checking out `github.event.pull_request.head.*` or `github.head_ref`.
- **Zero inline event interpolation in `run:`:** Always bind `${{ github.event.* }}` and `${{ inputs.* }}` through `env:` variables before reading them in shell or Python steps.
- **Full history (`fetch-depth: 0`):** Always pass `fetch-depth: 0` to `actions/checkout` on any validation, stale, diff, or proof workflow.
- **Post-upgrade Doctor in CI:** Add this step to catch `.gitignore` drift, malformed rule markers (`DOC-14`), or workflow security regressions (`DOC-13`):

```sh
python eos/epic.py doctor --no-global --strict
```

[↑ Back to Top](#table-of-contents)
