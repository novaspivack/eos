# Native Git Worktrees, IDE Interop & `eos rewind` Handbook

Coordinate parallel AI coding agents across isolated Git worktrees without split-brain state, auto-discover IDE-created worktrees, enforce squash-merge-safe release gates, and roll back failed attempts cleanly with `eos rewind` **Negative Memory**. This handbook covers the core worktree, rewind, and commit-verification engines in `framework/cns_worktree.py`, `framework/cns_rewind.py`, and `framework/cns_proof.py`.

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

SwarmCNS™ combines two tightly integrated mechanisms for parallel, failure-resilient coding:

- **Native Git Worktree Orchestration (`eos worktree`):** Spawns, discovers, validates, and safely cleans up linked Git worktrees across Antigravity, Claude Code, Cursor, Devin, and manual checkouts while keeping one single source of truth on your primary checkout.
- **Archive-Before-Reset & Negative Memory (`eos rewind`):** Rolls back dead-end agent attempts cleanly without wiping pre-existing developer files—and automatically records a secret-redacted **"Do Not Repeat" Negative Memory** summary so the next attempt avoids the exact same trap.

### What Problem It Solves

Running multiple AI agents in one shared directory causes overwritten files and `.git/index` lock contention. Giving each agent a linked `git worktree` isolates code edits, but introduces a subtler risk: if worker branches edit or commit `_eos/` files independently, your project immediately hits **split-brain `_eos/` state**.

Even worse, when an agent goes down a dead end, blind rollback commands like `git reset --hard` followed by `git clean -fd` either destroy untracked developer files or erase all evidence of *what failed*—causing the next agent to repeat the exact same mistake.

### Who It Is For

- **Multi-IDE builders** running Antigravity, Claude Code, Cursor, and Devin sessions concurrently on one machine.
- **Team and CI maintainers** using GitHub squash-merges who need merge verification without mutating working trees.
- **Reliability-focused engineers** who want safe recovery from agent retry loops with preserved diagnostics and **Negative Memory**.

### Key Mental Model & Core Terms

Think of SwarmCNS worktrees as **separate workbenches sharing one central dispatch board—plus a flight recorder whenever an experiment is rolled back**:

- **Primary Checkout Authority (`--git-common-dir`):** Every SwarmCNS state mutation (`claim`, `release`, `comment`, `checkpoint`, `board`) resolves the repository's primary checkout automatically so `_eos/` and `.eos-board/` never diverge across worker branches.
- **Negative Memory:** When `eos rewind` resets a failed attempt, it first archives the secret-redacted diff and failing test tail locally, then writes a concise `## Prior Attempt Summary (Do Not Repeat)` warning onto the card (or injects it solely into `epic.py brief` for private cards) so future agents learn from the failure without leaking secrets or raw code hunks.
- **Squash-Merge Release Gate:** Verifies that a bound worktree is clean and integrated into the target branch—even when GitHub squash-merged the PR rather than creating a merge commit.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Parallel Multi-IDE Metaswarm** | Running Antigravity `/swarm`, Claude Code, and Cursor on the same repo simultaneously | Each tool works in an isolated worktree while SwarmCNS routes all `_eos/` card claims and board messages to the primary checkout with zero split-brain drift |
| **Agent Retry-Loop & Dead-End Recovery** | An agent's refactor causes test deadlocks or breaks architecture after 4 attempts | `eos rewind` archives the failing patch and log tail, restores only post-claim files, and injects **Negative Memory** so the next attempt takes a different path |
| **Sensitive / Private Card Rollbacks** | A failed attempt happens on a `visibility: private` card | Negative Memory stays strictly inside local `0600` `.eos-local/attempts/` and injects into `epic.py brief`—never touching Git-tracked Markdown |
| **GitHub Squash-Merge Teams** | Feature branches are squash-merged into `main`, so commit SHAs differ from `main` history | `eos worktree check` and `release --status done` recognize squash-merges via non-mutating `git merge-tree` or `patch-id` equivalence |
| **High-Assurance / Signed-Commit Orgs** | Policy requires cryptographic author proof and zero accidental worktree deletion | Opt-in `require_signed_commits` validates GPG/SSH/X.509 signatures, while `worktree gc` defaults to `--dry-run` and never passes `-f` |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose two agents are working on `specs/EPIC_001_APP`, and `worker-1` takes on card `S1-01` (`src/auth/`):

1. **Claim with an isolated worktree & pre-claim checkpoint:** Running `epic.py claim S1-01 --worktree auto` creates a sibling worktree on branch `eos/S1-01`, copies allowlisted local env files (such as `.env.local`), and stamps a lightweight pre-claim Git ref alongside a `0600` pre-claim untracked-file manifest.
2. **Failure & Negative Memory via `eos rewind`:** `worker-1` modifies the auth middleware, hits a test deadlock, and leaves dirty edits behind. Instead of running `git reset --hard && git clean -fd`, you run `epic.py rewind S1-01 --reason "Auth middleware approach caused deadlock" --failure-category test_failure`. SwarmCNS archives the bounded, secret-redacted patch and failing `verify-S1-01.log` tail into `.eos-local/attempts/`, resets only post-claim files (sparing any pre-existing untracked files), clears stale evidence hashes, logs `rework_rewind` in FinOps, and writes a compact **Negative Memory** block under `## Prior Attempt Summary (Do Not Repeat)` on `S1-01`.
3. **Second attempt succeeds:** A fresh agent runs `epic.py brief S1-01`, reads the Negative Memory warning in the Card Inspector or brief, avoids the middleware deadlock, passes `epic.py verify`, and squash-merges the PR into `main`.
4. **Squash-merge verification & safe GC:** Running `epic.py worktree check --card S1-01` confirms the tree is clean and squash-merged. Releasing `S1-01` with `--clear-worktree` succeeds, and `epic.py worktree gc --dry-run` previews cleanup before `--confirm` removes the inactive worktree safely.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Claim, Spawn, or Bind a Linked Worktree

Create a sibling worktree automatically during `claim`, spawn one ahead of time, or bind an existing IDE-created worktree:

```sh
# 1. Claim a card and spawn a clean sibling worktree automatically
python3 eos/epic.py claim S1-01 --agent worker-1 --epic specs/EPIC_001_APP --owns-paths src/auth/ --worktree auto

# 2. Or spawn first, then bind later (e.g., from inside an IDE-created linked worktree)
python3 eos/epic.py worktree spawn S1-02 --epic specs/EPIC_001_APP --bind
python3 eos/epic.py worktree bind S1-03 auto --epic specs/EPIC_001_APP
```

### Step 2: Configure Worktrees & Safe Local Env Allowlist *(Optional)*

Enable automated worktree merge gating and tune safety thresholds in `eos/cns_repo_config.yaml`:

```yaml
# eos/cns_repo_config.yaml
worktree:
  enabled: true
  branch_prefix: "eos"
  max_worktrees: 40
  stale_dirty_hours: 24
```

To copy gitignored local environment files (such as `.env.local`) into newly spawned worktrees safely, list one repo-relative path per line inside gitignored `.eos-local/worktree_env_allowlist` on the primary checkout (or pass `--no-sync-allowlist` on `worktree spawn` to skip copying).

### Step 3: Monitor Worktree Health & Split-Brain Alerts

Audit all linked worktrees (including IDE-created trees from Antigravity, Claude Code, Cursor, and Devin) and check `DOC-08` split-brain health anytime:

```sh
# Inspect all linked worktrees, active card bindings, and split-brain _eos/ alerts
python3 eos/epic.py worktree list

# Run Doctor checks including DOC-08 linked-worktree and split-brain audits
python3 eos/epic.py doctor --no-global
```

You can also view live worker provider badges and split-brain warnings in the Dashboard under **Overview** and **Board & Swarms → Worktree Health & IDE Interop**.

### Step 4: Roll Back Failed Attempts with `eos rewind` & Negative Memory

When an attempt hits tests failures or drifts off architecture, rewind safely without erasing diagnostics or pre-existing untracked files:

```sh
# Rewind a failed attempt, archive its diff & verify log, and reset to pre-claim ref
python3 eos/epic.py rewind S1-01 --epic specs/EPIC_001_APP --reason "Auth middleware approach caused deadlock" --failure-category test_failure

# Archive the attempt and reset the card to todo without touching worktree files
python3 eos/epic.py rewind S1-01 --epic specs/EPIC_001_APP --reason "Keep WIP edits for inspection" --keep-worktree
```

Open any Card Inspector in the Dashboard to view **Attempts & Negative Memory** (or trigger **Rewind Card** when `--writable` is active).

### Step 5: Verify Squash-Merge Readiness, Release, and Clean Up

Before closing a card bound to a worktree, verify cleanliness and merge integration, release cleanly, and preview garbage collection before confirming removal:

```sh
# 1. Check cleanliness and squash-merge readiness for a card's worktree before releasing
python3 eos/epic.py worktree check --card S1-01 --epic specs/EPIC_001_APP

# 2. Release cleanly once merged and clear worktree metadata
python3 eos/epic.py release S1-01 --agent worker-1 --status done --clear-worktree --epic specs/EPIC_001_APP

# 3. Preview eligible clean, merged, non-active worktrees (read-only default)
python3 eos/epic.py worktree gc --dry-run

# 4. Remove only verified clean, merged, unlocked, inactive worktrees
python3 eos/epic.py worktree gc --confirm
```

### Step 6: Opt Into Signed Commit Verification *(Optional)*

When teams want cryptographic commit verification across releases, strict validation, and PR checks, enable `require_signed_commits: true` in `eos/cns_repo_config.yaml`:

```yaml
# eos/cns_repo_config.yaml
security:
  require_signed_commits: true
pr_proof:
  require_signed_commits: true
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Primary Checkout Authority via `--git-common-dir`

Every linked worktree checks out its own copy of tracked repository files, including `specs/` and `_eos/`. If an agent commits `_eos/STATE.md` or card edits inside a worker branch, two parallel branches immediately create **split-brain `_eos/` state**.

SwarmCNS prevents split-brain state mechanically:

- **Automatic primary routing:** All `epic.py` mutations (`claim`, `release`, `comment`, `checkpoint`, `board`) resolve `git rev-parse --git-common-dir` and write `_eos/` and `.eos-board/` strictly on the **primary checkout**.
- **Split-brain detection:** `epic.py worktree list` and `epic.py doctor` (`DOC-08`) inspect every linked worktree for uncommitted `_eos/` diffs or unmerged commits touching `_eos/` (`split_brain_eos_diff`) so drift is caught before merge.
- **Standalone worker rule:** Workers edit code inside their linked worktree path and never run `epic.py checkpoint` from a worker branch.

### Worktree Commands & Configuration Reference

| Command | Behavior |
| :--- | :--- |
| `claim <ID> --worktree` | Auto-binds the current linked worktree if run inside one, or spawns a sibling worktree when passed `--worktree auto`. |
| `claim <ID> --worktree <PATH>` | Validates and binds `<PATH>` inside the sibling boundary (or creates/registers `<PATH>`). |
| `worktree spawn <ID> --epic <DIR>` | Creates a sibling worktree outside the repo root on a unique `eos/<card>` branch and copies allowlisted local env files. |
| `worktree bind <ID> <PATH\|auto> --epic <DIR>` | Validates an existing linked worktree (such as an IDE-spawned tree) and records `worktree:` and `branch:` on the card. |

Configuration keys in `eos/cns_repo_config.yaml`:

| Config Key | Default | Meaning |
| :--- | :--- | :--- |
| `worktree.enabled` | `false` | Enables automated worktree merge gating on `release --status done` and `validate`. |
| `worktree.root` | `null` | Optional custom parent directory for spawned sibling worktrees (no `..` or `~`). |
| `worktree.branch_prefix` | `"eos"` | Branch prefix used by `worktree spawn`. |
| `worktree.max_worktrees` | `40` | Safety cap preventing runaway worktree proliferation. |
| `worktree.stale_dirty_hours` | `24` | Age threshold for `DOC-08` stale dirty worktree warnings. |

### IDE Provider Auto-Discovery & Safe Env Allowlist

`epic.py worktree list` runs `git worktree list --porcelain -z` and classifies linked checkouts across supported coding tools without requiring manual registration:

| Provider | Detection Hint / Pattern |
| :--- | :--- |
| **`antigravity`** | Antigravity worktree directories and `swarm-*` branches (`~/.gemini/antigravity/worktrees/` or `swarm-` naming). |
| **`claude-code`** | `.claude/worktrees/` paths and Claude worktree conventions. |
| **`cursor`** | `.cursor/worktrees/` paths and Cursor / Grok Build worktree layouts. |
| **`devin`** | Devin workspace / worktree layouts. |
| **`eos`** | Sibling worktrees created by `epic.py worktree spawn`. |
| **`manual`** | Any other `git worktree add` checkout. |

In the SwarmCNS Dashboard (**Overview** and **Board & Swarms → Worktree Health & IDE Interop**), live workers across linked worktrees and `.eos-board/presence.json` appear in real time with provider badges and split-brain warnings.

**Safe Env Allowlist (`.eos-local/worktree_env_allowlist`):**

- `git worktree add` checks out tracked files only—gitignored `.env`, `.env.local`, or local tool caches are absent in fresh worktrees.
- Instead of copying everything blindly, SwarmCNS supports an explicit, symlink-safe opt-in allowlist stored strictly in gitignored `.eos-local/worktree_env_allowlist` on the primary checkout (one repo-relative path per line, such as `.env.local`).
- Symlinks, `..` traversal, `.git`, `_eos`, `.eos-board`, and `.eos-local` paths are **rejected fail-closed** (`WorktreeError`).
- Copied files keep `0600` permissions when source files are restricted; pass `--no-sync-allowlist` on `worktree spawn` to skip copying.

### Squash-Merge Release Gate & Non-Destructive GC

- **Squash-Merge-Safe Verification (`evaluate_worktree_release_gate`):** When a card has a bound worktree and worktree release gating is active, `epic.py release <ID> --status done` evaluates the Lean 4–verified `evaluate_worktree_release_gate()` matrix (`WorktreeReleaseGateMatrix.lean`).
- **Clean & merged required:** Rejects missing, dirty (`block_dirty_worktree`), or unmerged (`block_unmerged_worktree`) worktrees unless `--accept-worktree "<reason>"` is explicitly provided.
- **Git `< 2.38` & squash-merge compatible:** On Git `>= 2.38`, `verify_branch_merged()` runs non-mutating `git merge-tree --write-tree`; on older Git (`< 2.38`), it falls back to `git cherry` and `patch-id` equivalence so GitHub squash-merges are recognized accurately without mutating any working tree.
- **Non-Destructive Garbage Collection (`worktree gc`):** `epic.py worktree gc` defaults to `--dry-run` and **never** passes `git worktree remove --force` (`-f`). Eligible worktrees must be **clean**, **merged**, **unlocked**, and **not bound to an active non-closed card**. Pass `--confirm` only after reviewing the `--dry-run` output (also previewable in the Dashboard via **Dry-Run GC Preview**).

### `eos rewind`, Archive-Before-Reset & Negative Memory Internals

When an implementation attempt fails tests, hits a retry loop, or drifts off architecture, `epic.py rewind` restores the worktree safely **without losing diagnostics or erasing pre-existing developer files**:

1. **Pre-claim checkpoint ref:** Every `epic.py claim` stamps a lightweight Git ref at `refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>` and saves an atomic `0600` pre-claim untracked-file manifest at `.eos-local/attempts/<EPIC>/<CARD>/pre_claim_untracked_e<N>.json`.
2. **Gate evaluation (`RewindGateMatrix.lean`):** `evaluate_rewind_gate()` fails closed on unclaimed cards, out-of-boundary worktrees, missing checkpoint refs, or unarchived dirty worktrees.
3. **Archive BEFORE reset:** If the worktree is dirty, `eos rewind` writes a bounded, secret-redacted patch, `git diff HEAD`, failing `verify-*.log` tail, retry-loop signature, and count-only diffstat into `.eos-local/attempts/<EPIC>/<CARD>/epoch_<N>.{json,patch}` (`0600`) **before** `git reset --hard` executes.
4. **Safe untracked cleanup:** SwarmCNS **never** runs blind `git clean -fd`. It removes only post-claim regular non-symlink files that were absent from the pre-claim untracked manifest—preserving pre-existing untracked files, symlinks, and protected SwarmCNS paths.
5. **Receipt invalidation & rework accounting:** Clears stale `evidence_hashes`, stamps `rewound_at_epoch`, and logs `attempt_outcome: rework_rewind` in the FinOps ledger.

**Secret-Safe Negative Memory (`## Prior Attempt Summary (Do Not Repeat)`):**

- **Public cards:** `eos rewind` appends a compact, bounded (`<= 280` chars reason, `<= 10` files), host-path-stripped, secret-redacted summary under `## Prior Attempt Summary (Do Not Repeat)` on the card—**never** embedding raw diff hunks (`diff_text`/`diff_lines` banned by static AST ratchet).
- **Private cards (`visibility: private`):** Keeps Negative Memory strictly local inside `.eos-local/attempts/` (`0600`) and injects it automatically when generating `epic.py brief` so private details never touch tracked files.
- **Dashboard inspection:** Open any Card Inspector to view **Attempts & Negative Memory** (or trigger **Rewind Card** when `--writable` is active).

### Opt-In Signed Commit Verification & Count-Only Diffstats

- **Opt-In Signed Commit Verification (`require_signed_commits`):** Both `security.require_signed_commits` and `pr_proof.require_signed_commits` default to **`false`** so solo developers encounter zero GPG/SSH signing friction. When enabled (`true`), SwarmCNS uses pure-stdlib `git verify-commit --raw` (supporting GPG, SSH, and X.509 signatures) to fail closed on unsigned or untrusted commits across three enforcement points:
  1. `epic.py release <ID> --status done` — verifies the card's worktree branch / `HEAD` commit.
  2. `epic.py validate --strict` — verifies commits touching `DECISIONS.md`, `EPIC.md`, and `cns_repo_config.yaml`.
  3. `epic.py check-pr --strict --require-signed-commits` (and MCP `cns_check_pr_proof`) — verifies PR commit ranges.
- **Count-Only Diffstats (`reclaim` & `rewind`):** Whenever `epic.py reclaim` or `epic.py rewind` records a recovery event in a card's `## History`, SwarmCNS appends a single secret-safe count-only summary line—for example `diffstat: 3 files changed, +42/-18`—without leaking filenames, paths, or diff contents into Git-tracked Markdown.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Terminal Control Room (`eos top`) & Empirical FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)** — Live TUI cockpit, token/cost ingestion, and cost-per-verified-card leaderboard
- **[Power Workflows Handbook](POWER_WORKFLOWS_HANDBOOK.md)** — End-to-end workflows combining `eos init`, PR Proof Packets, `eos worktree`, `eos rewind`, and `eos top`
- **[Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)** — Cross-IDE coordination, Conversation Forking Discipline, and Sentinels
- **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Crash recovery, `epic.py reclaim`, and `epic.py diff`
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — `CnsWorktreeRewind.tla`, `WorktreeReleaseGateMatrix.lean`, and `RewindGateMatrix.lean`

[↑ Back to Top](#table-of-contents)
