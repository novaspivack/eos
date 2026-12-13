# Wiring `Verified by SwarmCNS™` Into SuperPlane Workflows

Teams running **SuperPlane 1.1** (`.superplane/main.yml`) can keep their hosted workflow orchestration while adding **SwarmCNS** as a local, free, Git-native control plane and enforcing **`Verified by SwarmCNS`** (`eos-pr-proof`) as a required PR merge gate.

## Table of Contents

1. [How SwarmCNS and SuperPlane Complement Each Other](#1-how-cns-and-superplane-complement-each-other)
2. [Add the `Verified by SwarmCNS` Workflow](#2-add-the-verified-by-cns-workflow)
3. [Require `Verified by SwarmCNS` Inside `.superplane/main.yml`](#3-require-verified-by-cns-inside-superplanemainyml)
4. [Verify Locally Before Pushing](#4-verify-locally-before-pushing)

---

## 1. How SwarmCNS and SuperPlane Complement Each Other

- **SuperPlane** coordinates hosted workflows, approvals, and branch/PR triggers across your cloud pipeline.
- **SwarmCNS** lives directly inside your Git repository (zero database, zero SaaS lock-in, Fair Source `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge) to coordinate parallel coding agents (`Claude Code`, `Codex`, `Antigravity`, `Cursor`) with atomic card claims, declared `owns_paths:` locks, SHA-256 `epic.py verify` receipts, and blast-radius PR Proof Packets.
- Wiring `Verified by SwarmCNS` as a required PR check guarantees that every SuperPlane-triggered agent PR carries a linked card, clean `owns_paths` scope, and non-drifted verification receipt before merge.

## 2. Add the `Verified by SwarmCNS` Workflow

Copy the 5-line reusable caller workflow into `.github/workflows/cns-pr-proof.yml` inside your repository:

```yaml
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

## 3. Require `Verified by SwarmCNS` Inside `.superplane/main.yml`

Add the `eos-pr-proof` check name to your SuperPlane PR merge-gate stage (and keep `Verified by SwarmCNS` listed under GitHub branch protection required status checks):

```yaml
# .superplane/main.yml (snippet)
stages:
  pr_gate:
    name: Pull Request Verification Gate
    require_checks:
      - "Verified by SwarmCNS / eos-proof"
    on_pass: ready_to_merge
    on_fail: block_and_notify
```

*(Note: If your SuperPlane workflow dispatches automated agent PRs, include the SwarmCNS card ID such as `S1-01` in the PR title or body so `eos check-pr --strict` resolves the linked card, its `verify-*.log` receipt, and its `owns_paths` automatically.)*

## 4. Verify Locally Before Pushing

Run the exact same PR Proof gate locally before opening or updating a SuperPlane PR:

```sh
# 1. Verify card tests and pin a tamper-evident receipt
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q

# 2. Run the strict PR Proof blast-radius and receipt check locally
python3 eos/epic.py check-pr --strict
```

See [PR Proof Packets & Trust Handbook](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) and [GitHub Actions CI Templates](../ci/README.md) for fork-PR comment handling and optional cross-model (`Writer != Auditor`) enforcement.
