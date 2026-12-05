## Summary

<!-- Briefly describe what this PR changes and why. Link any related Issue or Discussion. -->

## Type of Change

- [ ] Bug fix (non-breaking fix for an existing issue)
- [ ] New feature / enhancement
- [ ] Security hardening or invariant check
- [ ] Documentation / examples / tests

## Contributor License Agreement (CLA) / Dual-License Grant

- [ ] **Contribution Grant:** I confirm that this contribution is my original work (or I have rights to submit it) and that by submitting this pull request I grant copyright and patent rights under **both** `AGPL-3.0` and commercial dual-licensing terms to Nova Spivack as described in [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Verification Checklist

- [ ] `python -m pytest -q` passes locally (offline, no skipped assertions)
- [ ] `python framework/epic.py validate --strict --epic examples/EPIC_001_DEM` passes
- [ ] `python framework/epic.py stale --strict` passes
- [ ] `python framework/epic.py site build --out .eos-site --exclude-private` succeeds
- [ ] `framework/` uses Python 3.10+ stdlib + `PyYAML` only (no new external dependencies, no external CDNs)
- [ ] If any EOS feature, CLI command, Dashboard control, or coordination safeguard changed: `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `framework/eos_version.py`, and `CHANGELOG.md` are synchronized

## AI Assistance Disclosure (Optional)

<!-- Per CONTRIBUTING.md, if AI coding tools (e.g. Antigravity, Claude Code, Codex, Grok Build / Cursor) assisted with this PR, briefly note them here and confirm you reviewed and tested all changes. -->
- [ ] AI-assisted PR (tools used: _none / specify in PR body_)
