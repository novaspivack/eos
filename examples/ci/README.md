# SwarmCNS GitHub Actions CI Templates

Drop-in GitHub Actions workflow templates for running strict **SwarmCNS** validation, publishing **Verified by SwarmCNS** pull-request proof packets (including safe fork PR commenting), bridging GitHub issues, and turning failed CI runs into quarantined `BUG-*` cards.
All templates in this directory are licensed under [`Apache-2.0`](LICENSE).

## Table of Contents

1. [Available CI Workflow Templates](#1-available-ci-workflow-templates)
2. [Strict Epic & Evidence Validation (`cns-validate.yml`)](#2-strict-epic--evidence-validation-cns-validateyml)
3. [Verified by SwarmCNS 5-Line PR Proof Gate (`cns-pr-proof.yml`)](#3-verified-by-cns-5-line-pr-proof-gate-cns-pr-proofyml)
4. [Two-Stage Fork-PR Safe Proof Commenter (`cns-pr-proof-fork-comment.yml`)](#4-two-stage-fork-pr-safe-proof-commenter-cns-pr-proof-fork-commentyml)
5. [CI Failure to Quarantined `BUG-*` Card Intake (`cns-ci-bug-intake.yml`)](#5-ci-failure-to-quarantined-bug--card-intake-cns-ci-bug-intakeyml)
6. [Security Hygiene and Customization (`DOC-13`)](#6-security-hygiene-and-customization-doc-13)

---

## 1. Available CI Workflow Templates

| Template File | Purpose | Key Trigger & Security Model |
| :--- | :--- | :--- |
| [`cns-validate.yml`](cns-validate.yml) | Strict epic schema, evidence freshness, and rule-conflict checks. | `pull_request` + `push` (`main`), `contents: read`, `fetch-depth: 0`. |
| [`cns-pr-proof.yml`](cns-pr-proof.yml) | 5-line **Verified by SwarmCNS** PR & direct-push proof gate calling the reusable workflow. | `pull_request` + `push` (`main`), least-privilege `contents: read`, `pull-requests: write`, `checks: write`. |
| [`cns-pr-proof-fork-comment.yml`](cns-pr-proof-fork-comment.yml) | Safe two-stage fork-PR Proof Packet commenter. | `workflow_run` (`NO` checkout, `NO` `pull_request_target`), SHA-verified PR targeting. |
| [`cns-fork-coordinator.yml`](cns-fork-coordinator.yml) | Safe outside-contributor issue claim + fork PR Proof coordinator (`gh work-issue --fork`). | `issues`/`issue_comment` + `pull_request_target` (checks out trusted default branch ONLY, `0` fork head checkout) + `workflow_run`. |
| [`cns-ci-bug-intake.yml`](cns-ci-bug-intake.yml) | Turns failing CI runs into scrubbed, quarantined `BUG-*` cards. | `workflow_run` (same-repo failures) + `workflow_dispatch`, `env:`-bound payloads only. |
| [`cns-github-bridge.yml`](cns-github-bridge.yml) | Syncs labeled GitHub issues to SwarmCNS cards and posts PR card summaries. | `issues` + `pull_request`, serialized `concurrency`, `env:`-bound JSON. |
| [`cns-intake.yml`](cns-intake.yml) | Webhook intake (`card`, `inbox`, `snapshot`) via `repository_dispatch`. | `repository_dispatch`, `<untrusted_external_intake>` quarantine fencing. |
| [`cns-intake-email.yml`](cns-intake-email.yml) | Cloudflare Email Worker (`cns-intake-email`) HMAC-verified inbox dispatch. | `repository_dispatch`, `verify_cloudflare_hmac_envelope`, `cns intake sync-email`. |
| [`cns-intake-web.yml`](cns-intake-web.yml) | Cloudflare Turnstile Web Contact Form (`cns-intake-web`) HMAC-verified inbox dispatch. | `repository_dispatch`, `verify_cloudflare_hmac_envelope`, `cns intake add --source-channel web_turnstile`. |
| [`cns-eval-regression-gate.yml`](cns-eval-regression-gate.yml) | Frozen golden eval regression gate (score, p95 latency, cost bounds). | `pull_request` + `workflow_dispatch`, `contents: read`, 40-char SHA pinned. |
| [`cns-hygiene-docs-sweep.yml`](cns-hygiene-docs-sweep.yml) | Weekly read-only hygiene, stale, privacy, rule-lint, doctor, and link sweep. | `schedule` + `workflow_dispatch`, `contents: read`, 40-char SHA pinned. |
| [`upstream-canary.yml`](upstream-canary.yml) | Weekly read-only upstream drift check (`cns upstream check --json`) and isolated 4-SDK canary matrix (`langgraph`, `crewai`, `google-adk`, `openai-agents`). | `schedule` (`0 7 * * 1`) + `workflow_dispatch`, `contents: read`, `env:`-bound inputs, 40-char SHA pinned, isolated per-lane venvs. |

[↑ Back to Top](#table-of-contents)

---

## 2. Strict Epic & Evidence Validation (`cns-validate.yml`)

Copy `cns-validate.yml` into your repository's `.github/workflows/` directory and commit it:

```sh
mkdir -p .github/workflows
cp /path/to/cns/examples/ci/cns-validate.yml .github/workflows/cns-validate.yml
```

Once pushed, GitHub Actions runs three checks on every pull request and push to `main`:

| Step | Command | What It Catches |
| :--- | :--- | :--- |
| **Strict Epic Validation** | `cns validate --strict --epic <EPIC>` | Schema errors, dependency cycles, broken spec or decision links, modified append-only `DECISIONS.md` entries, and stale generated files. |
| **Evidence Freshness** | `cns stale --strict` | `done` cards whose recorded evidence files changed after completion or were deleted, plus abandoned claims. |
| **Rule-Conflict Linter** | `cns check-rules --strict` | Conflicting agent instructions, competing live status trackers, always-on rule bloat, and duplicate spec names. |

> **Why `fetch-depth: 0` is important:** `validate --strict` compares `_cns/DECISIONS.md` (or legacy `_eos/DECISIONS.md`) against Git history to confirm past decisions were never silently altered. Full Git history lets that check work accurately in CI.

[↑ Back to Top](#table-of-contents)

---

## 3. Verified by SwarmCNS 5-Line PR Proof Gate (`cns-pr-proof.yml`)

Use [`cns-pr-proof.yml`](cns-pr-proof.yml) when you want an instant **Verified by SwarmCNS** GitHub Actions check on every PR **and direct push to `main`** with minimal YAML boilerplate:

```sh
mkdir -p .github/workflows
cp /path/to/cns/examples/ci/cns-pr-proof.yml .github/workflows/cns-pr-proof.yml
```

The 5-line job delegates directly to `swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v2`:

- Verifies linked SwarmCNS cards, SHA-256 `verify-*.log` receipts, blast-radius `owns_paths` coverage, optional signed commits, and optional cross-model Writer != Auditor checks (`cns check-pr --strict`).
- On **`pull_request`** events: writes a concise **Verified by SwarmCNS** summary to `GITHUB_STEP_SUMMARY`, uploads the `eos-proof-packet` artifact (`eos-proof-packet.json` + `eos-proof-packet.md`), and upserts the `<!-- eos-pr-summary -->` PR comment on same-repository PRs (cleanly skipping comment writes on read-only fork PRs).
- On **direct `push` to `main`**: verifies the exact `github.event.before..github.sha` commit range (bound strictly via `env:` for `DOC-13` safety), publishes the Proof Packet to `GITHUB_STEP_SUMMARY`, uploads `eos-proof-packet`, skips PR comment writes cleanly, and fails closed if any owned file drifted or no linked SwarmCNS card is present. Pair it with the live `README.md` badge printed by `cns init` so your repository badge reflects live `main` verification status.

[↑ Back to Top](#table-of-contents)

---

## 4. Two-Stage Fork-PR Safe Proof Commenter (`cns-pr-proof-fork-comment.yml`)

For open-source repositories accepting external fork PRs, pair `cns-pr-proof.yml` with [`cns-pr-proof-fork-comment.yml`](cns-pr-proof-fork-comment.yml):

```sh
mkdir -p .github/workflows
cp /path/to/cns/examples/ci/cns-pr-proof-fork-comment.yml .github/workflows/cns-pr-proof-fork-comment.yml
```

How the two-stage security model prevents `pull_request_target` / PwnRequest exploits:

- **Stage 1 (`cns-pr-proof.yml`):** Runs in the unprivileged `pull_request` context with read-only permissions for forks and uploads the `eos-proof-packet` artifact.
- **Stage 2 (`cns-pr-proof-fork-comment.yml`):** Triggers via `workflow_run` (`workflows: ["Verified by SwarmCNS"]`) on the trusted default branch with **no `actions/checkout`**, **no `contents` permission**, and **no `pull_request_target`**.
- **Strict artifact & PR verification:** Validates `eos-proof-packet.json` (`schema_version == 1`), verifies the PR number against `workflow_run.head_sha` and live GitHub PR state, strips ANSI/control/BiDi/active HTML/comments, caps output at `65,000` chars, and upserts `<!-- eos-pr-summary -->`.

[↑ Back to Top](#table-of-contents)

---

## 5. CI Failure to Quarantined `BUG-*` Card Intake (`cns-ci-bug-intake.yml`)

Copy [`cns-ci-bug-intake.yml`](cns-ci-bug-intake.yml) to turn failed same-repository CI runs automatically into scrubbed, quarantined `BUG-*` cards (requires the optional `trackers` module):

```sh
# 1. Ensure the optional trackers module is installed in your repo
python3 /path/to/cns/scripts/install.py --destination . --upgrade --with-module trackers

# 2. Copy the CI bug-intake workflow
mkdir -p .github/workflows
cp /path/to/cns/examples/ci/cns-ci-bug-intake.yml .github/workflows/cns-ci-bug-intake.yml
```

Key behaviors:

- **Safe trigger boundary:** Runs on `workflow_run` (`conclusion == 'failure'` from the same repository only — skipping fork PRs) or manual `workflow_dispatch` (`run_id`).
- **Scrubbed quarantine intake:** Fetches failed job logs via GitHub REST API and pipes JSON into `epic.py sync import --provider ci-log --stdin --json`, which scrubs DSNs/cookies/auth headers/DB URLs/tokens/PII, fences `<untrusted_external>`, pins a scrubbed snapshot under `evidence/snapshots/`, and adds a reproduction `## Acceptance` checklist.
- **Scoped commits only:** Stages only `specs/`, `_cns/`, and `_eos/` (never `git add -A`) under serialized `concurrency`.

See the [Sentry, Datadog & CI Log Bug-Intake Guide](../integrations/sentry-ci-bug-intake.md) for local `gh run view --log-failed` one-liners and Sentry/Datadog recipes.

[↑ Back to Top](#table-of-contents)

---

## 6. Security Hygiene and Customization (`DOC-13`)

Every SwarmCNS workflow template follows the `DOC-13` invariants enforced automatically by `cns doctor`:

- **Zero `pull_request_target` + head checkout:** Never combine `pull_request_target` with checking out `github.event.pull_request.head.*` or `github.head_ref`.
- **Zero inline event interpolation in `run:`:** Always bind `${{ github.event.* }}` and `${{ inputs.* }}` through `env:` variables before reading them in shell or Python steps.
- **Full history (`fetch-depth: 0`):** Always pass `fetch-depth: 0` to `actions/checkout` on any validation, stale, diff, or proof workflow.
- **Post-upgrade Doctor in CI:** Add this step to catch `.gitignore` drift, malformed rule markers (`DOC-14`), or workflow security regressions (`DOC-13`):

```sh
cns doctor --no-global --strict
```

[↑ Back to Top](#table-of-contents)
