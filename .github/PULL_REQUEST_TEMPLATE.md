## Summary

<!-- Briefly describe what this PR changes and why. Link any related Issue or Discussion. -->

## Type of Change

- [ ] Bug fix (non-breaking fix for an existing issue)
- [ ] New feature / enhancement
- [ ] Security hardening or invariant check
- [ ] Documentation / examples / tests

## Contributor License Agreement (CLA) / Contribution Grant

- [ ] **CLA Agreement (Required):** I have read and agree to the **[SwarmCNS Contributor License Agreement (`CLA.md`)](https://github.com/swarmcns/swarmcns/blob/main/CLA.md)** (and [`CONTRIBUTING.md`](https://github.com/swarmcns/swarmcns/blob/main/CONTRIBUTING.md)). I confirm this contribution is my original work (or I have authority to submit it) and grant perpetual, worldwide, irrevocable, royalty-free copyright and patent rights under `FSL-1.1-Apache-2.0`, `Apache-2.0`, any other open-source, source-available, or Fair Source license (including without limitation FSL, Elastic License 2.0 / ELv2, MPL-2.0, MIT, or successor versions), and commercial or proprietary license terms to Nova Spivack while retaining copyright to my contribution.

## Verification Checklist

- [ ] `python -m pytest -q` passes offline (no skipped assertions)
- [ ] `python scripts/check_cns_invariants.py` passes (`0` errors — zero third-party deps in `framework/` & `modules/`, no cross-module imports, HTTP/XSS/AST ratchets)
- [ ] `examples/EPIC_001_DEM` reference fixture is untouched and `python framework/epic.py validate --strict --epic examples/EPIC_001_DEM` passes
- [ ] `python framework/epic.py stale --strict` and `python framework/epic.py check-rules --strict` pass
- [ ] `python framework/epic.py site build --out .cns-site --exclude-private` succeeds
- [ ] Zero secrets, PII, or local machine home paths (`/Users/...`, `/home/...`) in tracked files
- [ ] If any SwarmCNS feature, CLI command, Dashboard control, or coordination safeguard changed: `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `framework/cns_version.py`, and `CHANGELOG.md` are synchronized (see `AGENTS.md`)

## AI Assistance Disclosure (Optional)

<!-- Per CONTRIBUTING.md, if AI coding tools (e.g. Antigravity, Claude Code, Codex, Grok Build / Cursor) assisted with this PR, briefly note them here and confirm you reviewed and tested all changes. -->
- [ ] AI-assisted PR (tools used: _none / specify in PR body_)
