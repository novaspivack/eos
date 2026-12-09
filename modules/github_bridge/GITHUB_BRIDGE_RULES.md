# EOS Optional Module `github_bridge`: Offline-Deterministic GitHub Issues & PR Bridge

**Module:** `github_bridge` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/github_bridge/`
(`GITHUB_BRIDGE_RULES.md`, `bridge.py`, `hooks.py`) and adds `github_bridge` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories that want deterministic, offline-testable mapping between GitHub Issues and EOS cards, automated PR verification summary comments (`epic.py verify` receipts + SHA-256 `evidence_hashes`), or read-only sync diffs in CI.

---

## 1. CLI Commands (`epic.py gh ...`)

All commands are **100% offline-deterministic** (zero outbound network calls in core; JSON inputs are read via `--from-file` or `--stdin`).

```sh
# Import a GitHub Issue JSON payload into an EOS card (idempotent by html_url)
python eos/epic.py gh import-issue --epic specs/EPIC_001_APP --from-file issue.json --json
```

```sh
# Preview import without writing any files
python eos/epic.py gh import-issue --epic specs/EPIC_001_APP --stdin --stage BUG --dry-run < issue.json
```

```sh
# Render a Markdown PR status & verification summary for named cards (includes <!-- eos-pr-summary -->)
python eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01,BUG-02
```

```sh
# Run the PR Proof Gate checking linked cards, owns_paths blast radius, receipts, and Git HEAD drift
python eos/epic.py gh check-pr --epic specs/EPIC_001_APP --cards S1-01 --strict
```

```sh
# Read-only diff between an array of GitHub Issues and existing epic cards
python eos/epic.py gh sync-plan --epic specs/EPIC_001_APP --from-file issues.json --json
```

---

## 2. Security & Prompt-Injection Invariants

1. **Untrusted external fencing:** Issue titles, bodies, and author handles imported via `gh import-issue` are sanitized (ANSI/C0/C1/bidi/Unicode-tag removal and closing-tag escaping) and enclosed in `<untrusted_external>...</untrusted_external>` inside `## Scope`.
2. **Zero auto-execution approval:** Imported cards set `created_by: external-github-issue` and `status: todo`, and never auto-approve execution in `multi_user` mode.
3. **Safe GitHub Actions wiring:** Pair with `examples/ci/eos-github-bridge.yml`, `examples/ci/eos-intake.yml`, `examples/ci/eos-pr-proof.yml` (5-line `Verified by EOS` reusable workflow), and `examples/ci/eos-pr-proof-fork-comment.yml` (two-stage `workflow_run` fork commenter), which pass `github.event.*` payloads strictly via `env:` variables (never inline `${{ github.event.* }}` shell interpolation), use `fetch-depth: 0` when checking diffs, and enforce serialized `concurrency` (`cancel-in-progress: false`).
