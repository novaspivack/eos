# SwarmCNS™ Power Workflows Handbook (`v1.5.0`)

Combine SwarmCNS's highest-leverage capabilities into fast, repeatable end-to-end engineering workflows—from 10-second repository onboarding and automated pull-request proof gates to parallel IDE worktrees, time-travel rollbacks, live terminal supervision, and offline build replays. This guide serves both team leads adopting multi-agent workflows and engineers looking for copy-ready commands across Antigravity, Claude Code, Codex, Cursor, and GitHub Actions.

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

SwarmCNS Power Workflows link six core tools into one cohesive delivery loop: read-only onboarding, isolated Git worktrees, failure-preserving rollbacks, cryptographic pull-request proof gates, a zero-token terminal cockpit with empirical cost accounting, and single-file build replays. Each step works independently, and together they eliminate the coordination friction that slows down multi-agent repositories.

### What Problem It Solves

As soon as a repository moves beyond one developer and one chat window, four failure modes appear:

- **Noisy onboarding:** Heavy setup scripts clobber existing `AGENTS.md`, `CLAUDE.md`, or editor rules.
- **Parallel collisions:** Multiple coding assistants editing the same working directory overwrite files and corrupt Git-tracked task state.
- **Repeated mistakes:** Hard resets wipe out both dead-end edits and the context of *why* an approach failed, causing the next agent to repeat the same bug.
- **Opaque cost and verification:** Teams track raw token spend without knowing which model actually lands verified work on the first try.

### Who It Is For

- **Solo and small-team builders** who want zero-clobber onboarding and verifiable pull requests in under five minutes.
- **Multi-IDE engineers** running Antigravity `/swarm`, Antigravity `/fork`, Claude Code, Cursor, or Devin concurrently on one repository.
- **Maintainers and tech leads** supervising parallel fleets from SSH or `tmux`, enforcing CI proof gates, and sharing privacy-safe progress replays.

### Key Mental Model

Think of the Power Workflows pipeline as a **closed-loop factory floor**:

1. **X-Ray & Wire (`cns init`):** Inspect the repo read-only and wrap reversible SwarmCNS rule pointers around existing agent instructions.
2. **Isolate (`worktree` + `--git-common-dir`):** Give every agent its own code workbench while routing all `_cns/` card locks and board state back to the primary checkout.
3. **Fail Fast & Remember (`cns rewind`):** Archive secret-redacted diagnostics before resetting a bad attempt, then inject **Negative Memory** so the next agent chooses a different path.
4. **Prove (`check-pr` + `verify`):** Bind tests to exact `Git HEAD` commits and declared file ownership before merging.
5. **Supervise & Measure (`cns top` + `cns usage`):** Monitor live workers at zero token cost and rank models by cost per verified card.
6. **Replay (`cns replay`):** Export a self-contained, zero-CDN HTML build movie and summary SVG card with private data stripped.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Scenario | Trigger | Workflow Used | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Zero-Clobber Repo Evaluation** | Evaluating SwarmCNS on an active codebase with existing `AGENTS.md` and Cursor rules | Workflow 1 (`cns init --dry-run` / `--yes`) | Read-only repo X-Ray runs first; reversible `<!-- cns:start -->` markers leave existing rules untouched |
| **Parallel Multi-IDE Metaswarm** | Running Antigravity `/swarm` (or `/fork`), Claude Code, Cursor, and Devin simultaneously | Workflow 2 (`claim --worktree auto`, `worktree list`) | Separate sibling worktrees prevent edit collisions while `--git-common-dir` prevents split-brain `_cns/` state |
| **Breaking Agent Retry Loops** | An implementation branch fails tests repeatedly or drifts off architecture | Workflow 3 (`cns verify` + `cns rewind`) | Secret-redacted patch and log tail are archived; worktree resets cleanly with **Negative Memory** added to the card |
| **Enforcing PR Proof in GitHub CI** | Requiring linked cards, file-ownership bounds, and test receipts on every pull request | Workflow 4 (`check-pr --strict`, `cns-pr-proof.yml`) | Pull requests fail closed on `HEAD` drift, protected-path edits, missing receipts, or unverified signatures |
| **Live SSH Fleet & Cost Control** | Supervising active workers in a terminal and auditing which model wastes tokens | Workflow 5 (`cns top`, `cns usage leaderboard`) | Instant pause, stall reclaim, dirty-diff inspection, and cost-per-verified-card rankings without opening a browser |
| **Sharing Milestone Demos** | Shipping a milestone and sharing progress with stakeholders or a community | Workflow 6 (`cns replay`) | Generates an offline zero-CDN HTML replay and 1200×630 SVG summary card guaranteed free of private streams or emails |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Consider a team shipping an API and UI update in `specs/EPIC_001_APP` using two concurrent coding tools:

1. **Onboard safely:** A maintainer previews setup with `uvx swarmcns init --dry-run`, sees the read-only X-Ray summary, and applies reversible rule markers with `uvx swarmcns init --yes`.
2. **Dispatch parallel worktrees:** The coordinator claims `S1-01` (`src/api/`) for `ag-coord` and `S1-02` (`src/ui/`) for `claude-1` with `--worktree auto`. Both agents edit isolated sibling checkouts while `epic.py worktree list` confirms zero split-brain `_cns/` diffs.
3. **Recover from a bad attempt:** `ag-coord` edits a database serializer, runs `epic.py verify S1-01 -- pytest -q tests/test_api.py`, and breaks backward compatibility. Instead of wiping history blindly, the lead runs `epic.py rewind S1-01 --reason "Schema change broke backward compatibility" --failure-category verify_fail`. SwarmCNS archives the secret-redacted patch and failing test tail under `.eos-local/attempts/`, resets to the pre-claim ref, logs `rework_rewind` in FinOps, and injects a **Negative Memory** note into `epic.py brief S1-01`.
4. **Verify and pass the PR gate:** A fresh agent claims `S1-01`, avoids the serializer pitfall, passes `epic.py verify`, and runs `epic.py check-pr --strict` before pushing. GitHub Actions runs the 5-line `Verified by SwarmCNS` workflow and posts a clean proof packet on the PR.
5. **Supervise, benchmark, and replay:** While `S1-02` finishes, the lead opens `epic.py top`, presses `l` to inspect cost per verified card on the FinOps Leaderboard, releases `S1-01` with `--clear-worktree`, and exports an offline milestone movie via `epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg --theme auto`.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: 10-Second Onboarding & Read-Only Repo X-Ray (`cns init`)

Run a dry-run X-Ray first to inspect documentation, IDE configs, and rule hygiene before writing reversible rule markers across supported tools:

```sh
# 1. Preview the safe read-only repo X-Ray and planned rule markers
uvx swarmcns init --dry-run

# 2. Apply reversible SwarmCNS setup (add --cross-model to require Writer != Auditor)
uvx swarmcns init --yes

# 3. Verify rule-marker hygiene anytime (or cleanly remove markers with --uninstall)
cns doctor --no-global --strict
```

### Step 2: Parallel Multi-IDE Worktrees & Antigravity 2.39 `/fork`

Claim cards on separate sibling worktrees before parallel agents begin editing, inspect cross-IDE health, and clean up after merge:

```sh
# 1. Claim cards on separate sibling worktrees before agents start editing
python3 cns/epic.py claim S1-01 --agent ag-coord --epic specs/EPIC_001_APP --owns-paths src/api/ --worktree auto
python3 cns/epic.py claim S1-02 --agent claude-1 --epic specs/EPIC_001_APP --owns-paths src/ui/ --worktree auto

# 2. Inspect active IDE worktrees and split-brain health across Antigravity/Claude/Cursor/Devin
python3 cns/epic.py worktree list

# 3. After merging on main, release cleanly and preview non-destructive GC
python3 cns/epic.py release S1-01 --agent ag-coord --status done --clear-worktree --epic specs/EPIC_001_APP
python3 cns/epic.py worktree gc --dry-run
```

> **Antigravity 2.39 `/fork` tip:** After `'Fork in Current Folder'` or `'Fork in New Git Worktree'`, always run `epic.py board presence` and `epic.py worktree list`, adopt a fresh `--agent` handle, and never release parent-claimed cards (`ForkedSessionError` protects them mechanically).

### Step 3: Failing Fast & Not Repeating Mistakes (`cns rewind`)

Run tests through `epic.py verify` to capture a receipt; if the branch hits a dead end, rewind to the pre-claim state and refresh the brief with Negative Memory:

```sh
# 1. Run tests through epic.py verify to capture a tamper-evident receipt
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q tests/test_api.py

# 2. If the attempt failed or stalled, archive diagnostics and rewind to pre-claim state
python3 eos/epic.py rewind S1-01 --epic specs/EPIC_001_APP --reason "Schema change broke backward compatibility" --failure-category verify_fail

# 3. Re-generate the brief (now includes secret-safe Negative Memory) before a fresh agent claims
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP
```

### Step 4: 5-Line `Verified by SwarmCNS` GitHub PR Proof Gate

Validate your branch locally with `check-pr --strict`, install the 5-line GitHub Actions workflow, and verify workflow security with Doctor:

```sh
# 1. Run the exact PR Proof Gate locally before pushing
python3 cns/epic.py check-pr --strict

# 2. Add the 5-line workflow template to .github/workflows/cns-pr-proof.yml
mkdir -p .github/workflows
cp /path/to/swarmcns/examples/ci/cns-pr-proof.yml .github/workflows/cns-pr-proof.yml

# 3. Audit workflow security and full-history checkout hygiene (DOC-13)
python3 cns/epic.py doctor --no-global --strict
```

### Step 5: Terminal Control Room (`cns top`) & Empirical FinOps

Launch the live zero-token terminal control room, opt in to local usage ingestion, and compare model efficiency on verified cards:

```sh
# 1. Open the zero-token, pure-stdlib live Terminal Control Room
python3 cns/epic.py top

# 2. Opt in to ingesting recent local Claude Code / Codex JSONL session usage
python3 cns/epic.py usage ingest --tool all --since 48

# 3. Compare cost per verified card and first-pass verification rates (or copy a share card)
python3 cns/epic.py usage leaderboard
python3 cns/epic.py usage leaderboard --share-card
```

### Step 6: Zero-CDN Build Movies (`cns replay`) & Shareable Artifacts

Export a self-contained offline build replay HTML file and a 1200×630 SVG summary card once a milestone lands:

```sh
# Export single-file zero-CDN build replay HTML and 1200x630 summary SVG card
python3 cns/epic.py replay \
  --out .cns-site/build-replay.html \
  --svg-out .cns-site/build-replay.svg \
  --theme auto
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Workflow 1 — 10-Second Onboarding & Read-Only Repo X-Ray (`cns init`)

- **Trigger & Audience:** Evaluate or enable SwarmCNS inside an existing Git repository in seconds without clobbering existing `AGENTS.md`, `CLAUDE.md`, or Cursor rules.
- **Mechanism:** `uvx swarmcns init` (or `cns init`) inspects documentation, IDE configs, and rule lints read-only (`--xray`), then wraps SwarmCNS pointer rules inside reversible `<!-- cns:start --> ... <!-- cns:end -->` markers across **9 supported coding tools**.
- **Opt-In Source Scanning:** Source-file `TODO` / `FIXME` scanning stays off by default unless you explicitly opt in with `--scan-todos`.
- **Cross-Model & Uninstall Controls:** Pass `--cross-model` during `init --yes` to require `Writer != Auditor`, or pass `--uninstall` to remove SwarmCNS rule markers cleanly.

### Workflow 2 — Parallel Multi-IDE Worktrees & Antigravity 2.39 `/fork`

- **State Authority (`--git-common-dir`):** All `epic.py` state commands resolve `--git-common-dir` back to the primary checkout so `_cns/` and `.cns-board/` never diverge across worker branches.
- **Auto-Discovery & Split-Brain Guard:** `epic.py worktree list` automatically discovers linked worktrees across Antigravity, Claude Code, Cursor, and Devin and flags any uncommitted or unmerged `_cns/` diffs (`DOC-08`).
- **Forked Session Protection:** After Antigravity 2.39 `'Fork in Current Folder'` or `'Fork in New Git Worktree'`, agents must check `epic.py board presence` and `epic.py worktree list`, adopt a fresh `--agent` handle, and avoid releasing parent-claimed cards (`ForkedSessionError` blocks cross-session lock releases mechanically).

### Workflow 3 — Failing Fast & Not Repeating Mistakes (`cns rewind`)

- **Archive Before Reset:** `epic.py rewind` archives the secret-redacted patch and failing `verify-*.log` tail in `.cns-local/attempts/` (`0600` permissions) **before** resetting the worktree to `refs/eos/pre-claim/...`.
- **File Preservation & Accounting:** Preserves pre-existing untracked files, invalidates stale verification receipts, and logs a `rework_rewind` outcome for Empirical FinOps.
- **Negative Memory Injection:** Appends a secret-safe `## Prior Attempt Summary (Do Not Repeat)` entry to the card (or injects it solely into `epic.py brief` for private cards) so the next agent does not repeat the same failure.

### Workflow 4 — 5-Line `Verified by SwarmCNS` GitHub PR Proof Gate

- **Verified Checks:** Locally (`epic.py check-pr --strict`) and in GitHub Actions, SwarmCNS checks linked cards, declared `owns_paths` blast radius, non-bypassable `security.protected_paths`, SHA-256 `verify-*.log` receipts, post-verify `Git HEAD` drift, and optional `Writer != Auditor` cross-model sign-off.
- **Fork PR Safety:** Pair with [examples/ci/cns-pr-proof-fork-comment.yml](../../examples/ci/cns-pr-proof-fork-comment.yml) for safe two-stage `workflow_run` PR commenting without `pull_request_target` + head checkout risks.
- **Opt-In Signed Commits:** Set `pr_proof.require_signed_commits: true` or pass `--require-signed-commits` to verify GPG/SSH/X.509 commit signatures via `git verify-commit --raw`.
- **Workflow Hygiene (`DOC-13`):** `epic.py doctor --no-global --strict` audits GitHub Actions workflow security and full-history checkout hygiene.

### Workflow 5 — Terminal Control Room (`cns top`) & Empirical FinOps

- **Runtime & Interactive Keys:** `epic.py top` runs on pure Python stdlib with `os.stat()`-gated caching (zero idle LLM tokens). Inside the TUI:
  - `p` — Pause or Resume the Metaswarm.
  - `r` — Reclaim a stalled card.
  - `d` — Inspect a secret-redacted dirty diff.
  - `m` — Send a 1-line board directive.
  - `l` — View the live FinOps Leaderboard overlay.
- **Usage Ingestion & Ranking:** `cns usage ingest --tool all --since 48` opts in to parsing local Claude Code and Codex JSONL session logs (read-only on metadata), while `cns usage leaderboard` and `--share-card` rank models by cost per verified card and first-pass verification rate.

### Workflow 6 — Zero-CDN Build Movies (`cns replay`) & Shareable Artifacts

- **Privacy & Export Guarantees:** `epic.py replay` exports an interactive offline HTML build replay (`--out`) and a 1200×630 summary SVG card (`--svg-out`, `--theme auto`) guaranteed free of private streams, `ops` data, `.cns-local/` files, or Git emails.
- **Cost Inclusion & Dashboard Access:** Pass `--include-cost` if you explicitly want aggregate token/cost totals included on the replay card, or generate replays directly from the Dashboard Progress Map's **Export Replay** modal.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Worktree & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Full reference for linked worktrees, allowlists, squash-merge gates, and Negative Memory
- **[Terminal Control Room & FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)** — Complete `cns top`, `cns usage ingest`, pricing overrides, and `DOC-15` guide
- **[PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)** — Detailed walkthrough of `Verified by SwarmCNS` PR checks, signed commits, and fork-PR safety
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Plugin installers, PR Proof templates, and GitHub Actions automation
- **[Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** — Crucibles, Cold-Eye & Align audits, Zero-Mock Stranger E2E verification, and phase handoffs

[↑ Back to Top](#table-of-contents)
