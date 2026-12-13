# Quality Gates, Remote Leases, Fork Mode & Hygiene Handbook

An operational guide to SwarmCNS™'s **100% opt-in** pre-plan and pre-ship quality gates (`plan_gate` and `qa_gate`), read-only Reviewer Sandbox, approved-base PR proofs and SLSA provenance, cross-machine Remote Git CAS Leases, outside-contributor Fork Mode, and `$0` daily hygiene, dependency, digest, and safe bulk tools.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

SwarmCNS's lightweight core (`epic.py new` → `claim` → `verify` → `release`) requires **zero** quality gates, **zero** remote leases, **zero** fork CI workflows, and **zero** background enrichment. **Every capability in this handbook defaults to OFF or opt-in**, so solo developers and fast prototypes move with zero friction.

When your repository transitions into multi-machine coordination, regulated domains, or open-source external contributions, you can turn on only the safeguards you need:

1. **Symmetric `plan_gate` & `qa_gate`:** Digest-bound Spec/Plan approval before coding and surface/playbook/HEAD-bound QA verification before shipping — with monotonic escalation only (specs and cards can add rigor, never weaken repo or Master Policy rules).
2. **Reviewer Sandbox, Approved-Base PR Proofs & SLSA Provenance:** Inspect untrusted diffs in a read-only, network-denied sandbox (`epic.py sandbox reviewer`), block PR branches from weakening `cns_repo_config.yaml` against `merge-base`, and verify signed release provenance.
3. **Remote Git CAS Leases (`epic.py lease`):** Atomic cross-machine Compare-And-Swap card leases on hidden Git refs with strictly monotonic fencing tokens.
4. **Turnkey GitHub Issues & Fork Mode (`epic.py gh work-issue`):** Let outside contributors claim maintainer-approved issues and submit verified PR Proof Packets without push access or `pull_request_target` fork-head checkout risks.
5. **Daily Hygiene, Related Repos, Dependencies & Safe Bulk Ops:** Mechanical `PreToolUse` card guards, stream enrichment + `$0` `--auto-link`, `$0` backlog hygiene, dry-run-first `bulk`, `$0` weekly digests, and offline-first `deps check`.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

- **Enforcing domain-specific pre-ship QA without slowing down docs/chores:** Keep `qa_gate` globally OFF while enabling `qa-required`, `perf-qa-required`, or `docs-required` on critical specs/cards — or target `qa_gate.surface_rules` exclusively at `api/**` and `auth/**`.
- **Auditing external PRs safely on a workstation:** Run `epic.py sandbox reviewer` to inspect diffs and run read-only tests inside a container or macOS Seatbelt profile with `--network=none` and `.env*` / `.cns-local` masked out.
- **Preventing duplicate cross-machine claims across distributed runners:** Turn on `leases.remote_enabled: true` so agents on different laptops or cloud pods acquire atomic Git CAS leases (`refs/eos/leases/<epic>/<card>`) backed by positive integer fencing tokens.
- **Accepting outside fork PRs securely:** Label a GitHub Issue `eos:approved` and deploy `examples/ci/cns-fork-coordinator.yml` so external contributors get an auto-claimed card, active-claim caps, protected-path blocks, and PR Proof Packet comments without exposing repository secrets.
- **Keeping multi-epic backlogs clean at `$0` cost:** Run `epic.py backlog hygiene --strict` in CI, generate `epic.py digest --weekly` on Fridays, catch undeclared or deprecated imports (`google-generativeai` → `google-genai`) offline with `epic.py deps check --scan-imports`, and re-tag release milestones safely via dry-run `epic.py bulk`.

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Imagine a maintainer hardening a public repository that accepts external contributor PRs and enforces strict QA on payment endpoints.

1. **Pre-code Plan Gate (`plan_gate`):** A spec in `specs/billing_v2.md` sets `plan_gate_required: true` and `coding_standards` + `safety_eval` checks. Before coding starts, `epic.py plan-gate record` logs the spec checks and the human maintainer runs `epic.py plan-gate approve` to bind the spec's SHA-256 digest into `.cns-local/plan_qa_receipts.json`.
2. **Fork Contributor Claim (`gh work-issue --fork`):** A maintainer labels Issue `#42` with `eos:approved`. The fork coordinator CI checks out the trusted default branch, verifies contributor claim caps (`<= 2` active claims) and protected paths, creates/claims the SwarmCNS card via `epic.py gh work-issue 42 --fork`, and posts the Draft PR template.
3. **Pre-ship QA Gate & Reviewer Sandbox (`qa_gate` + `sandbox reviewer`):** After tests pass, the reviewer opens a network-denied `epic.py sandbox reviewer` session to verify behavior, then `epic.py qa-gate record` binds the passing `safety_eval` and `docs_sync` receipts to the current `git HEAD`, touched surface tree hash, and `docs/QA_PLAYBOOK.md` SHA-256.
4. **Approved-Base PR Proof (`check-pr`):** On PR submission, `epic.py check-pr --strict` resolves `approved_base_commit` from `merge-base`, confirming the PR branch did not relax `pr_proof` or `protected_paths`, and `workflow_run` posts the sanitized Proof Packet comment.
5. **Weekly Hygiene & Digest (`$0`):** Every Friday, `epic.py backlog hygiene --strict`, `epic.py deps check --scan-imports`, and `epic.py digest --weekly` verify zero stale/duplicate cards, clean dependencies, and a summary of merged-PR lessons.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Opt Into `plan_gate` and `qa_gate` (Globally or Selectively)

To keep solo work fast, leave both gates OFF globally and enable them either per-spec/per-card or via targeted `cns/cns_repo_config.yaml` rules:

```bash
# 1. Check current plan_gate and qa_gate status (exits 0 when gates are inactive)
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP

# 2. Record a pre-code spec check and human Plan Gate approval
python3 cns/epic.py plan-gate record S1-01 --epic specs/EPIC_001_APP --spec specs/billing.md --check coding_standards --pass --actor alice --actor-kind human
python3 cns/epic.py plan-gate approve S1-01 --epic specs/EPIC_001_APP --spec specs/billing.md --actor alice --actor-kind human
python3 cns/epic.py plan-gate check S1-01 --epic specs/EPIC_001_APP --spec specs/billing.md

# 3. Record pre-ship QA receipts bound to HEAD + surface + playbook and verify
python3 cns/epic.py qa-gate record S1-01 --epic specs/EPIC_001_APP --check methodology:safety_eval --pass --actor verifier-1 --actor-kind cross_model_verifier
python3 cns/epic.py qa-gate record S1-01 --epic specs/EPIC_001_APP --check plane:human_review --pass --actor alice --actor-kind human
python3 cns/epic.py qa-gate check S1-01 --epic specs/EPIC_001_APP
```

### Step 2: Inspect PRs in the Reviewer Sandbox & Verify Approved-Base + SLSA

Use `sandbox reviewer` for untrusted code inspection, run `check-pr` against the base branch, and verify published package provenance with `gh attestation verify`:

```bash
# Preview the read-only, network-denied reviewer sandbox command
python3 cns/epic.py sandbox reviewer --dry-run -- python3 -m pytest -q

# Execute read-only verification inside the reviewer sandbox (auto-selects macOS Seatbelt or OCI Docker)
python3 cns/epic.py sandbox reviewer -- python3 -m pytest -q

# Enforce PR Proof against approved base policy
python3 cns/epic.py check-pr --base main --head HEAD --strict

# Verify SLSA Build Provenance on downloaded PyPI release distributions
gh attestation verify dist/*.whl --owner novaspivack
```

### Step 3: Acquire and Manage Optional Remote Git CAS Leases

When multiple machines or cloud pods share one upstream Git remote, opt into `leases.remote_enabled: true` in `cns/cns_repo_config.yaml` and coordinate claims with `epic.py lease`:

```bash
# 1. Atomically acquire a 30-minute (1800s) remote CAS lease on origin
python3 cns/epic.py lease acquire S1-01 --epic specs/EPIC_001_APP --holder runner-west-1 --ttl 1800 --json

# 2. Check lease status or verify holder + fencing token before writing
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py lease verify S1-01 --epic specs/EPIC_001_APP --holder runner-west-1 --fencing-token 1

# 3. Renew an active lease or release cleanly when done
python3 cns/epic.py lease renew S1-01 --epic specs/EPIC_001_APP --holder runner-west-1 --fencing-token 1 --ttl 1800
python3 cns/epic.py lease release S1-01 --epic specs/EPIC_001_APP --holder runner-west-1 --fencing-token 1

# 4. Maintainer emergency revoke (human-only, mandatory rationale, bumps fencing token)
python3 cns/epic.py lease revoke S1-01 --epic specs/EPIC_001_APP --actor alice --actor-kind human --reason "Worker host offline"
```

### Step 4: Enable GitHub Issue Work-Issue & Fork Coordinator Mode

Enable `--with-module github_bridge`, copy `examples/ci/cns-fork-coordinator.yml` to `.github/workflows/cns-fork-coordinator.yml`, and test locally using an offline fixture first:

```bash
# Preview turnkey Issue -> Claimed Card -> Worktree -> Draft PR body using an offline JSON fixture
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue_42.json --fork --contributor octocat --worktree auto --dry-run

# Apply locally and write the generated Draft PR Proof body
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue_42.json --fork --contributor octocat --draft-pr-body-out /tmp/pr_42.md
```

### Step 5: Run Daily `$0` Hygiene, Dependency Checks, Digests & Safe Bulk Ops

```bash
# Create a card with $0 offline auto-linking (up to 3 PRIV-06-safe related: links)
python3 cns/epic.py new --epic specs/EPIC_001_APP --auto-id --title "Validate webhook timestamps" --ac-format gherkin --auto-link

# Run $0 offline backlog hygiene (strict CI mode)
python3 cns/epic.py backlog hygiene --strict

# Preview a bulk tag update (dry-run by default), then apply explicitly
python3 cns/epic.py bulk --all-epics --tag v1.10.0 --replace-tag v1.10.0=v1.10.1 --note "Shift milestone tag"
python3 cns/epic.py bulk --all-epics --tag v1.10.0 --replace-tag v1.10.0=v1.10.1 --note "Shift milestone tag" --apply

# Generate $0 weekly digest and merged-PR/rewind lessons
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py digest --lessons --days 30

# List related repos and run offline-first dependency hygiene (+ import scan)
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### 5.1 Opt-In Symmetric `plan_gate` & `qa_gate`

Implemented in `framework/cns_plan_gate.py`, with its 256-state finite decision function `evaluate_plan_and_qa_gate()` formally verified via Lean 4 `decide` (`formal/lean/CnsFormal/PlanAndQaGateMatrix.lean`).

#### Global Default OFF & Monotonic Escalation Hierarchy

- **Global default:** Both `plan_gate.enabled` and `qa_gate.enabled` default to `false` across every repository.
- **Selective opt-in surfaces:**
  1. **Master Policy (`~/.cns/master_policy.yaml`):** Highest ceiling; can enforce gates, checks, or `lock_even_for_human: true`.
  2. **Repo config (`cns/cns_repo_config.yaml`):** Sets global defaults or path-scoped `qa_gate.surface_rules`.
  3. **Custom Playbook (`docs/QA_PLAYBOOK.md`, `cns/QA_PLAYBOOK.md`, `docs/COMPLIANCE_PLAYBOOK.md`, or `docs/CODING_STANDARDS.md`):** Front matter can activate requirements; SwarmCNS binds the SHA-256 digest of every configured/auto-detected playbook and **never executes shell scripts or commands** from playbooks.
  4. **Spec Front Matter:** Supports `plan_gate_required`, `spec_checks`, `coding_standards`, `qa_required`, `qa_planes`, `qa_harnesses`, `qa_methodologies`, `compliance_policies`, `test_plans`, `simulation_plans`, and `human_review_required`.
  5. **Card Tags:** Built-in monotonic escalation tags (`CARD_TAG_ESCALATIONS`): `qa-required`, `visual-qa-required`, `perf-qa-required`, `safety-qa-required`, `compliance-qa-required`, `human-review-required`, `plan-gate-required`, `gherkin-ac-required`, and `docs-required`.
- **Monotonic rule:** Specs and cards can **only escalate** rigor — setting `human_review_required: false` or lowering `require_crucible` below repo/Master Policy is blocked and recorded in `relaxation_blocked`.

#### Built-In Spec Checks & QA Methodologies

| Category | Built-In Identifiers |
| :--- | :--- |
| **`BUILTIN_SPEC_CHECKS` (`plan-gate record`)** | `coding_standards`, `reuse_and_integration`, `safety_eval`, `compliance_eval`, `perf_speedup`, `lean_proof_audit`, `security_verifier` |
| **`BUILTIN_QA_METHODOLOGIES` (`qa-gate record`)** | `visual_qa`, `e2e_holdout`, `perf_speedup`, `lean_proof_audit`, `security_verifier`, `safety_eval`, `compliance_eval`, `reuse_and_integration`, `docs_sync` |

#### `cns/cns_repo_config.yaml` Schema Example

```yaml
plan_gate:
  enabled: false                  # Leave OFF globally for zero-friction core; opt in per spec/card or set true
  require_spec: true
  require_plan_and_test_plan: false
  require_crucible: tagged        # off | tagged | all
  require_gherkin_ac: false       # Or trigger selectively via card tag: gherkin-ac-required
  spec_checks: [coding_standards, reuse_and_integration]
  playbook_paths: [docs/CODING_STANDARDS.md]
  lock_even_for_human: false

qa_gate:
  enabled: false                  # Leave OFF globally; opt in via surface_rules, specs, or card tags
  planes: [unit, human_review]
  harnesses: [pytest-fast]
  methodologies: [reuse_and_integration, docs_sync]
  playbook_paths: [docs/QA_PLAYBOOK.md]
  require_human_review_before_release: false
  allow_mandated_agent_human_review: false
  strict_human_only: false
  lock_even_for_human: false
  surface_rules:
    - globs: ["src/billing/**"]
      planes: [integration, human_review]
      methodologies: [safety_eval, compliance_eval]
```

#### Gherkin Acceptance Criteria, `human_review` & Exit Codes

- **Gherkin AC (`Given / When / Then`):** Create cards with `epic.py new --ac-format gherkin` (or set `plan_gate.require_gherkin_ac: true` / card tag `gherkin-ac-required`). `has_valid_gherkin_ac()` validates non-fenced `Given`, `When`, and `Then` clauses.
- **`human_review` Plane Delegation:** By default, `plane:human_review` requires a human actor (`human`, `owner`, `project_owner`, `maintainer`). Setting `qa_gate.allow_mandated_agent_human_review: true` (when `strict_human_only` and `lock_even_for_human` are `false`) permits delegation **only** to an agent explicitly granted `human_review_signoff` in human-approved `cns/mandates.yaml`.
- **Receipt Invalidation & Exit Codes:** Receipts stored in `.cns-local/plan_qa_receipts.json` bind spec/plan SHA-256, playbook SHA-256, `git HEAD`, and touched-surface tree SHA-256. Any edit invalidates affected receipts immediately.

| Exit Code | Constant | Meaning |
| :--- | :--- | :--- |
| `0` | `EXIT_OK` | Gate inactive, all required receipts fresh and passing, or valid human override recorded |
| `3` | `EXIT_AWAITING_HUMAN` | `human_review` plane pending sign-off |
| `4` | `EXIT_AWAITING_APPROVAL` | Missing spec/plan, unapproved/stale digest, stale `HEAD`/surface/playbook, or failing QA receipt |
| `5` | `EXIT_GOVERNANCE_BLOCKED` | Blocked by `lock_even_for_human` or unauthorized non-human override/sign-off attempt |

---

### 5.2 Reviewer Sandbox, Approved-Base PR Proofs & SLSA Provenance

- **Reviewer Sandbox (`epic.py sandbox reviewer`):** Implemented in `framework/cns_sandbox.py`. On Linux/containers (or `--backend oci`), runs `docker run --rm --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=256 --read-only --network=none` with `--mount type=bind,src=<repo>,dst=/workspace,readonly`, masking `.cns-local` with a read-only `tmpfs` and every `.env*` file with `/dev/null` (`readonly`). On macOS (`--backend macos` or `auto`), runs `sandbox-exec` with a Seatbelt profile denying network access and restricting writes strictly to `/tmp` and standard output devices, paired with a scrubbed allowlist environment (`HOME` isolated to a temporary directory, `GIT_CONFIG_GLOBAL=/dev/null`, `PYTHONNOUSERSITE=1`).
- **Approved-Base Monotonic PR Proof (`approved_base_commit`):** Implemented in `framework/cns_proof.py`. When checking a PR with `--base <ref>`, SwarmCNS resolves `merge-base(base, head)` (`_resolve_approved_base_commit`) and loads `cns_repo_config.yaml` directly from that trusted ancestor via `git show` (`approved_base_monotonic`). A PR branch cannot disable `pr_proof`, remove `protected_paths` or `holdout.paths`, or weaken `skeptic` rules from the approved base.
- **SLSA Build Provenance:** Release builds in `.github/workflows/publish-pypi.yml` generate signed provenance via `actions/attest-build-provenance` (`v4.2.2`) over `dist/*`, verifiable via `gh attestation verify`.

---

### 5.3 Remote Git CAS Leases (`epic.py lease`)

Implemented in `framework/cns_remote_leases.py` (`leases.remote_enabled: false` by default).

- **Atomic CAS Protocol:** Stores `lease.json` as Git blob/tree/commit objects (`hash-object -w`, `mktree`, `commit-tree`) without modifying the working tree, then pushes atomically via:
  - `git push <remote> <commit_oid>:refs/eos/leases/<epic>/<card> --force-with-lease=refs/eos/leases/<epic>/<card>:<expected_oid>`
- **Fail-Closed Ref Validation:** Rejects traversal (`..`), leading `-`, NUL/control bytes, whitespace, `@{`, `//`, `.lock`, and Git ref meta-characters.
- **Monotonic Fencing Tokens:** Fresh claims start at `fencing_token = 1`; expired/released takeovers and revocations increment `prev + 1`. `renew`, `release`, and `verify` fail closed unless both `holder` and `fencing_token` match an active, unexpired lease (`ttl` bounded to `60..86400` seconds, default `1800`).
- **Human-Only Revoke:** `revoke` requires `actor_kind == "human"` and a non-empty `--reason`, setting `status = "revoked"` and bumping `fencing_token`.
- **Formal Verification:** Modeled in `formal/tla/CnsRemoteCasLease.tla` and `formal/lean/CnsFormal/RemoteCasLeaseGateMatrix.lean`.

---

### 5.4 GitHub Issues & Outside-Contributor Fork Mode

Implemented in `modules/github_bridge/bridge.py` (`epic.py gh work-issue`) and `examples/ci/cns-fork-coordinator.yml`, with claim gating formally verified in `formal/lean/CnsFormal/ForkContributorClaimGateMatrix.lean`.

- **Turnkey Issue Intake (`epic.py gh work-issue <N>`):** Loads an issue (live API via `cns_remote_transport` or offline `--issue-json`), sanitizes untrusted text inside `<untrusted_external>`, creates or links the SwarmCNS card, optionally provisions a linked worktree (`--worktree auto`), and emits a Draft PR body with Proof Packet instructions.
- **Fork Coordinator Security Model (`cns-fork-coordinator.yml`):**
  1. **Stage 1a (`issues` / `issue_comment`):** Requires maintainer approval labels (`eos:approved` / `eos:ready`), enforces per-contributor active claim caps (`CNS_MAX_CLAIMS_PER_CONTRIBUTOR`, default `2`), blocks protected-path claims from untrusted forks, and runs `gh work-issue --fork`.
  2. **Stage 1b (`pull_request_target`):** Checks out **only** the trusted default branch (**never** `github.event.pull_request.head`), reads PR changed paths via GitHub API, rejects protected-path edits from untrusted forks, and runs `epic.py gh check-pr`.
  3. **Stage 2 (`workflow_run`):** Zero-checkout artifact commenter downloading `eos-proof-packet` from `"Verified by SwarmCNS"`, binding the PR head SHA, sanitizing Markdown, and upserting `<!-- eos-pr-summary -->`.
  4. **Injection Prevention:** Every `github.event.*` field passes strictly through `env:` (`toJson(...)`), never interpolated inline inside `run:` scripts, and all Actions are pinned to 40-character commit SHAs.

---

### 5.5 Daily Hygiene, Card Guard, Related Repos, Dependencies & Safe Bulk Ops

#### `PreToolUse` Mechanical Card Guard, Stream Enrichment & `--auto-link`

- **`PreToolUse` Card Guard (`plugins/antigravity-swarmcns/hooks/cns_card_guard.py`):** Pure-stdlib `<15ms` hook registered in `hooks.json` across Antigravity, Claude Code, and Cursor. Blocks raw file-creation/overwrite tools (`write_file`, `write_to_file`, `create_file`, `Write`, `CreateFile`) targeting `_cns/EPIC.md` or `_cns/work/*.md` so new cards always route through `epic.py new`, `epic.py init`, or `cns_new_card` — while permitting targeted edit tools (`edit_file`, `Edit`) on existing cards and temporary/test fixture paths (`/tmp`, `tests/`, `fixtures/`).
- **Stream Enrichment (`stream_settings.<stream>.enrichment`):** Modes are `off` *(default)*, `local_links`, or `background_agent`. Tracks `enriched_at` / `enrichment_status` idempotently (`--enrich`, `--no-enrich`, `--created-by` on `epic.py new`) so fast instant card creation (`< 3s`) never surprise-burns LLM tokens.
- **`$0` Auto-Link (`epic.py new --auto-link`):** Populates up to `3` `PRIV-06`-safe `related:` "see also" links at creation time via offline `cns recall`.

#### `$0` Offline Backlog Hygiene (`epic.py backlog hygiene`)

Implemented in `framework/cns_hygiene.py`. Audits duplicates (token-Jaccard similarity, `--duplicate-threshold` default `0.55`), stale untouched `todo`/`blocked` cards (`--stale-days` default `90`), placeholder bodies, missing acceptance criteria (plus `--check-gherkin`), broken `depends_on` DAG links, and readiness scores. Enforces strict `PRIV-06` disjoint partitioning: private streams never leak tokens into public findings and appear only under a separate `private_findings` key when `--include-private` is passed.

#### Safe Dry-Run Bulk Operations (`epic.py bulk`)

Implemented in `framework/cns_bulk.py`. Always previews planned per-card diffs with **zero disk writes** unless `--apply` is explicitly supplied. Enforces five fail-closed invariants:

1. **Zero delete/trash capability** (`bulk` never deletes or trashes cards).
2. **No status bypasses:** `--set-status` refuses `done`, `moved`, and `in_progress` (protecting Skeptic QA and claim atomicity).
3. **Active-claim protection:** Currently claimed cards are skipped into `skipped_claimed`.
4. **Immutable provenance:** `--replace-text` never alters `## History`, `id`, `created`, `evidence`, or `evidence_hashes`, and appends one audit line to `## History`.
5. **Strict `PRIV-06` + atomic rollback:** Skips private streams unless `--include-private` is passed, validates `PRIV-06` before writes, and re-renders + `validate --strict` with snapshot rollback on error.

#### `$0` Maintainer Digest (`epic.py digest`)

Implemented in `framework/cns_digest.py`. Generates a `$0` offline weekly maintainer summary (`--weekly`) and extracts merged-PR lessons plus `cns rewind` Negative Memory lessons (`--lessons`) over `--days` (`1..365`, default `7`). Excludes private streams, private paths, and raw home paths by default (`--include-private` opts in). Passing `--summarize` optionally delegates to `cns_llm_router` (`summarizer_and_digest`), falling back cleanly to the `$0` Markdown digest when unconfigured.

#### Related Repos Catalog & Offline-First `epic.py deps`

- **Related Repos (`related_repos`):** Declare public sibling repositories in tracked `cns/cns_repo_config.yaml` (and private sibling repos in gitignored `.cns-local/related_repos.yaml`) with `slug`, `purpose`, `access` (`read_only` or `read_only_reference`), credential-free `https://` `repo_url`, `package`, `reuse_entrypoints`, and `integration_notes` (tracked `related_repos` forbids local filesystem path keys like `local_path` or `repo_root`). List safely via `epic.py deps list` (and automatically embed read-only hints in `epic.py brief`).
- **Offline-First Dependency Hygiene (`epic.py deps check`):** Runs 100% offline by default across Python (`uv.lock`, `poetry.lock`, `Pipfile.lock`, `requirements.lock`, `pyproject.toml`), Node (`package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`), Go (`go.sum`), and Rust (`Cargo.lock`). Flags missing lockfiles, unpinned dependencies, version drift, banned/deprecated packages (such as `google-generativeai` → `google-genai`), and — with `--scan-imports` — undeclared Python source imports via AST scanning. Opt into online checks explicitly with `--check-latest` (PyPI/npm) or `--check-advisories` (OSV CVE lookup).

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Composable Workflows, Named Teams, Specialist Personas & Hybrid Panels Handbook](WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)** — Opt-in personas, named teams with human seats, dialectical panels, and composable workflows
- **[PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)** — `Verified by SwarmCNS` proof packets, `Owned Files SHA-256`, signed commits, and fork-PR comments
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Installing IDE bundles, `cns_card_guard.py`, and `epic.py gh` workflows
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — Lean 4 `decide` matrices (`PlanAndQaGateMatrix.lean`, `RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`) and `CnsRemoteCasLease.tla`
- **[Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)** — Hardened OCI worker sandboxes, CFS throttling, and DevContainer setups
- **[Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)** — Configuring `summarizer_and_digest` and per-task LLM routing

[↑ Back to Top](#table-of-contents)
