# EOS GitHub Actions CI Template

This folder contains a drop-in GitHub Actions workflow template (`eos-validate.yml`) that any project using EOS can copy to run strict epic validation, evidence freshness checks, and rule-conflict linting automatically on every pull request.

## Table of Contents

1. [Quick Setup](#quick-setup)
2. [What This Workflow Checks](#what-this-workflow-checks)
3. [Customization Options](#customization-options)

---

## Quick Setup

Copy `eos-validate.yml` into your repository's `.github/workflows/` directory and commit it:

```sh
mkdir -p .github/workflows
cp /path/to/eos/examples/ci/eos-validate.yml .github/workflows/eos-validate.yml
```

Once pushed, GitHub Actions runs EOS validation on every pull request and every push to `main`.

---

## What This Workflow Checks

| Step | Command | What It Catches |
| :--- | :--- | :--- |
| **Strict Epic Validation** | `python eos/epic.py validate --strict --epic <EPIC>` | Schema errors, dependency cycles, broken spec or decision links, modified append-only `DECISIONS.md` entries, and stale generated files. |
| **Evidence Freshness** | `python eos/epic.py stale --strict` | `done` cards whose recorded evidence files changed after completion or were deleted, plus abandoned claims. |
| **Rule-Conflict Linter** | `python eos/epic.py check-rules --strict` | Conflicting agent instructions, competing live status trackers, always-on rule bloat, and duplicate spec names. |

> **Why `fetch-depth: 0` is important:** `validate --strict` compares `_eos/DECISIONS.md` against Git history to confirm past decisions were never silently altered. Full Git history lets that check work accurately in CI.

---

## Customization Options

- **Different EOS directory:** If you installed EOS outside `eos/`, replace `eos/epic.py` with your tool path.
- **Different default branch:** Change `branches: [main]` if your repository uses another primary branch.
- **Post-Upgrade Doctor in CI:** To also catch `.gitignore` drift or forgotten stale `awaiting` cards on PRs, add a step running:

```sh
python eos/epic.py doctor --no-global --strict
```
