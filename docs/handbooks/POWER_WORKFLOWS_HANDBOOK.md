# EOS Power Workflows Handbook (`v1.5.0`)

Put EOS's highest-leverage capabilities together into fast, repeatable end-to-end workflows—from 10-second onboarding and automated PR Proof gates to parallel IDE worktrees, time-travel rollbacks, live terminal control, and empirical model-cost optimization. This guide is for engineers and team leads who want copy-ready power workflows across Antigravity, Claude Code, Codex, Cursor, and CI.

## Table of Contents

1. [Workflow 1 — 10-Second Onboarding & Read-Only Repo X-Ray (`eos init`)](#workflow-1--10-second-onboarding--read-only-repo-x-ray-eos-init)
2. [Workflow 2 — Parallel Multi-IDE Worktrees & Antigravity 2.39 `/fork`](#workflow-2--parallel-multi-ide-worktrees--antigravity-239-fork)
3. [Workflow 3 — Failing Fast & Not Repeating Mistakes (`eos rewind`)](#workflow-3--failing-fast--not-repeating-mistakes-eos-rewind)
4. [Workflow 4 — 5-Line `Verified by EOS` GitHub PR Proof Gate](#workflow-4--5-line-verified-by-eos-github-pr-proof-gate)
5. [Workflow 5 — Terminal Control Room (`eos top`) & Empirical FinOps](#workflow-5--terminal-control-room-eos-top--empirical-finops)
6. [Workflow 6 — Zero-CDN Build Movies (`eos replay`) & Shareable Artifacts](#workflow-6--zero-cdn-build-movies-eos-replay--shareable-artifacts)
7. [Related Handbooks](#related-handbooks)

---

## Workflow 1 — 10-Second Onboarding & Read-Only Repo X-Ray (`eos init`)

**When to use it:** You want to evaluate or enable EOS inside an existing Git repository in seconds without clobbering existing `AGENTS.md`, `CLAUDE.md`, or Cursor rules.

**How it works:** `uvx epic-operating-system init` (or `eos init`) inspects documentation, IDE configs, and rule lints read-only (`--xray`), then wraps EOS pointer rules inside reversible `<!-- eos:start --> ... <!-- eos:end -->` markers across 9 supported coding tools. Source-file `TODO`/`FIXME` scanning stays off unless you opt in with `--scan-todos`.

```sh
# 1. Preview the safe read-only repo X-Ray and planned rule markers
uvx epic-operating-system init --dry-run

# 2. Apply reversible EOS setup (add --cross-model to require Writer != Auditor)
uvx epic-operating-system init --yes

# 3. Verify rule-marker hygiene anytime (or cleanly remove markers with --uninstall)
eos doctor --no-global --strict
```

[↑ Back to Top](#table-of-contents)

---

## Workflow 2 — Parallel Multi-IDE Worktrees & Antigravity 2.39 `/fork`

**When to use it:** You are running Antigravity `/swarm` (or `'Fork in New Git Worktree'`), Claude Code, Cursor, or Devin concurrently on the same repo and want zero file collisions or split-brain `_eos/` edits.

**How it works:** All `epic.py` state commands resolve `--git-common-dir` back to the primary checkout, while `epic.py worktree list` auto-discovers linked worktrees across IDEs and flags any split-brain `_eos/` diffs (`DOC-08`).

```sh
# 1. Claim cards on separate sibling worktrees before agents start editing
python3 eos/epic.py claim S1-01 --agent ag-coord --epic specs/EPIC_001_APP --owns-paths src/api/ --worktree auto
python3 eos/epic.py claim S1-02 --agent claude-1 --epic specs/EPIC_001_APP --owns-paths src/ui/ --worktree auto

# 2. Inspect active IDE worktrees and split-brain health across Antigravity/Claude/Cursor/Devin
python3 eos/epic.py worktree list

# 3. After merging on main, release cleanly and preview non-destructive GC
python3 eos/epic.py release S1-01 --agent ag-coord --status done --clear-worktree --epic specs/EPIC_001_APP
python3 eos/epic.py worktree gc --dry-run
```

> **Antigravity 2.39 `/fork` tip:** After `'Fork in Current Folder'` or `'Fork in New Git Worktree'`, always run `epic.py board presence` and `epic.py worktree list`, adopt a fresh `--agent` handle, and never release parent-claimed cards (`ForkedSessionError` protects them mechanically).

[↑ Back to Top](#table-of-contents)

---

## Workflow 3 — Failing Fast & Not Repeating Mistakes (`eos rewind`)

**When to use it:** An implementation branch fails verification, loops on errors, or takes the wrong architectural turn and you want to reset cleanly without losing what went wrong.

**How it works:** `epic.py rewind` archives the secret-redacted patch and failing `verify-*.log` tail in `.eos-local/attempts/` (`0600`) **before** resetting the worktree to `refs/eos/pre-claim/...`, preserves pre-existing untracked files, invalidates stale receipts, logs `rework_rewind` for FinOps, and appends a secret-safe `## Prior Attempt Summary (Do Not Repeat)` entry so the next agent does not repeat the failure.

```sh
# 1. Run tests through epic.py verify to capture a tamper-evident receipt
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q tests/test_api.py

# 2. If the attempt failed or stalled, archive diagnostics and rewind to pre-claim state
python3 eos/epic.py rewind S1-01 --epic specs/EPIC_001_APP --reason "Schema change broke backward compatibility" --failure-category verify_fail

# 3. Re-generate the brief (now includes secret-safe Negative Memory) before a fresh agent claims
python3 eos/epic.py brief S1-01 --epic specs/EPIC_001_APP
```

[↑ Back to Top](#table-of-contents)

---

## Workflow 4 — 5-Line `Verified by EOS` GitHub PR Proof Gate

**When to use it:** You want every pull request checked locally and in GitHub Actions for linked cards, declared `owns_paths` blast radius, non-bypassable `security.protected_paths`, SHA-256 `verify-*.log` receipts, post-verify `Git HEAD` drift, and optional `Writer != Auditor` cross-model sign-off.

```sh
# 1. Run the exact PR Proof Gate locally before pushing
python3 eos/epic.py check-pr --strict

# 2. Add the 5-line workflow template to .github/workflows/eos-pr-proof.yml
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-pr-proof.yml .github/workflows/eos-pr-proof.yml

# 3. Audit workflow security and full-history checkout hygiene (DOC-13)
python3 eos/epic.py doctor --no-global --strict
```

- **Fork PRs:** Pair with [examples/ci/eos-pr-proof-fork-comment.yml](../../examples/ci/eos-pr-proof-fork-comment.yml) for safe two-stage `workflow_run` PR commenting without `pull_request_target` + head checkout risks.
- **Opt-in signed commits:** Set `pr_proof.require_signed_commits: true` or pass `--require-signed-commits` to verify GPG/SSH/X.509 commit signatures via `git verify-commit --raw`.

[↑ Back to Top](#table-of-contents)

---

## Workflow 5 — Terminal Control Room (`eos top`) & Empirical FinOps

**When to use it:** You are supervising parallel agents from a terminal or SSH session and want live visibility plus hard data on which model/tool delivers verified cards at the lowest rework cost.

```sh
# 1. Open the zero-token, pure-stdlib live Terminal Control Room
python3 eos/epic.py top

# 2. Opt in to ingesting recent local Claude Code / Codex JSONL session usage
python3 eos/epic.py usage ingest --tool all --since 48

# 3. Compare cost per verified card and first-pass verification rates (or copy a share card)
python3 eos/epic.py usage leaderboard
python3 eos/epic.py usage leaderboard --share-card
```

Inside `eos top`, press `p` to Pause/Resume, `r` to reclaim a stalled card, `d` to inspect a secret-redacted dirty diff, `m` to send a 1-line board directive, or `l` to view the FinOps Leaderboard overlay.

[↑ Back to Top](#table-of-contents)

---

## Workflow 6 — Zero-CDN Build Movies (`eos replay`) & Shareable Artifacts

**When to use it:** An epic or release lands and you want an interactive offline HTML build replay and a crisp 1200×630 summary SVG card—guaranteed free of private streams, `ops` data, `.eos-local/` files, or Git emails.

```sh
# Export single-file zero-CDN build replay HTML and 1200x630 summary SVG card
python3 eos/epic.py replay \
  --out .eos-site/build-replay.html \
  --svg-out .eos-site/build-replay.svg \
  --theme auto
```

Pass `--include-cost` if you explicitly want aggregate token/cost totals included on the replay card, or generate replays directly from the Dashboard Progress Map's **Export Replay** modal.

[↑ Back to Top](#table-of-contents)

---

## Related Handbooks

- **[Worktree & `eos rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Full reference for linked worktrees, allowlists, squash-merge gates, and Negative Memory
- **[Terminal Control Room & FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)** — Complete `eos top`, `eos usage ingest`, pricing overrides, and `DOC-15` guide
- **[IDE Plugins & GitHub Bridge Handbook](IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)** — Plugin installers, PR Proof templates, and GitHub Actions automation
- **[Best Practices Handbook](EOS_BEST_PRACTICES_HANDBOOK.md)** — Crucibles, Cold-Eye & Align audits, Zero-Mock Stranger E2E verification, and phase handoffs

[↑ Back to Top](#table-of-contents)
