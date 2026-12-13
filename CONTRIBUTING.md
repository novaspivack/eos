# Contributing to SwarmCNS™

Thank you for contributing to **SwarmCNS**! Whether you are fixing a bug, hardening Metaswarm coordination, improving the zero-CDN Dashboard, or refining documentation, we welcome clean, well-tested pull requests from the community.

---

## 1. Contributor License Agreement (CLA) / Contribution Grant

SwarmCNS core is available under **Fair Source (`FSL-1.1-Apache-2.0`)** ([LICENSE](LICENSE) — free unlimited internal commercial & personal use, auto-converting to `Apache-2.0` after 2 years; see [fsl.software](https://fsl.software) and [fair.io](https://fair.io)) (`Copyright (c) 2026 Nova Spivack`), while repo-touching CI Actions (`actions/cns-proof-check/`), IDE plugins (`plugins/`), skills, and CI templates (`examples/ci/`) are **`Apache-2.0`**. Historical releases `<= v1.10.x` published under the legacy name (`novaspivack/eos`) remain irrevocably **`AGPL-3.0-only`**, with **commercial dual-licensing and future relicensing rights** retained by Nova Spivack (see [CLA.md](CLA.md), [PROVENANCE.md](PROVENANCE.md), and [README.md](README.md#license)).

To keep future licensing flexibility and commercial dual-licensing legally clean for the project without heavyweight paperwork, all external contributions are governed by the plain-English **[Contributor License Agreement (`CLA.md`)](CLA.md)**:

- By submitting a pull request to `swarmcns/swarmcns` and checking the CLA / Contribution Grant box in [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md), you confirm that you have read and agree to **[CLA.md](CLA.md)**:
  1. Your contribution is your original work (or you have the necessary individual or corporate authority to submit it).
  2. You grant Nova Spivack and recipients of SwarmCNS a perpetual, worldwide, non-exclusive, royalty-free, irrevocable copyright and patent license to use, modify, distribute, and relicense your contribution under `FSL-1.1-Apache-2.0`, `Apache-2.0`, any other open-source, source-available, or Fair Source license (including without limitation FSL, Elastic License 2.0 / ELv2, MPL-2.0, Apache-2.0, MIT, or successor versions), and commercial or proprietary license terms.
- You retain full copyright ownership of your own contributions.

---

## 2. Core Engineering Rules

### Zero External Runtime Dependencies
- **Core SwarmCNS (`framework/`, installed into consumer `cns/` or legacy `eos/` directories) MUST use Python 3.10+ stdlib + `PyYAML` only.**
- Do **not** add new third-party PyPI packages, Node/npm build steps, Java dependencies, or external databases/daemons to `framework/` or `requirements.txt`.
- Core SwarmCNS never requires an LLM API key or external runtime to operate.
- The Dashboard (`framework/site_assets/`) must remain **100% self-contained and zero-CDN** (no external scripts, fonts, or stylesheets).

### Universal Scope & Synthetic Fixtures Only
- Keep all code, templates, tests, examples, and docs strictly universal.
- Never include personal credentials, private project records, real internal URLs, or local machine paths in tracked files or test fixtures; use invented synthetic fixtures and temporary directories (`tmp_path`).
- Keep `instructions/AGENTS.example.md` and `instructions/CNS_AGENT_RULES.md` free of optional `theory`-module keywords (code-only installs must remain completely neutral).
- Preserve `examples/EPIC_001_DEM` as the reference example; use `scripts/create_example.py` for disposable test instances.

### Version & Assistant Knowledge Sync (`AGENTS.md`)
Whenever any SwarmCNS feature, CLI command, Dashboard control, or coordination safeguard is added or changed:
1. Update [`framework/CNS_ASSISTANT_KNOWLEDGE.md`](framework/CNS_ASSISTANT_KNOWLEDGE.md) in the same change.
2. Keep `CNS_VERSION` in [`framework/cns_version.py`](framework/cns_version.py), [`framework/CNS_ASSISTANT_KNOWLEDGE.md`](framework/CNS_ASSISTANT_KNOWLEDGE.md), and [`CHANGELOG.md`](CHANGELOG.md) strictly synchronized (enforced by `pytest`).

### Consistent Terminology
- Use capital-M **"Metaswarm"** / **"Metaswarms"** consistently when referring to multiple independent swarms collaborating peer-to-peer across chats, IDEs, or machines via `epic.py board`.

---

## 3. Commit & AI-Attribution Convention

- **Preserve public Git history:** Existing `main` history is never force-pushed or rewritten.
- **Clean, descriptive commits:** Write concise, imperative commit messages summarizing *what* changed and *why* (for example, `feat(board): add archive search offset validation` or `fix(site): escape inline JSON script tags`).
- **AI-tool attribution:** Because SwarmCNS is built to coordinate human developers and AI coding agents (**Antigravity**, **Claude Code**, **Codex**, **Grok Build / Cursor**, etc.), AI-assisted PRs are warmly welcomed. Please note any AI-tool assistance in the **PR description** (using the checkbox/notes in the PR template) rather than adding inconsistent or noisy commit trailers.

---

## 4. Local Setup & Verification Checklist

Before opening a pull request, set up a local Python 3.10+ environment and run the same checks that CI enforces:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
```

Run the full verification suite:

```sh
# 1. Full offline test suite
python -m pytest -q

# 2. Strict validation of the reference demonstration epic
python framework/epic.py validate --strict --epic examples/EPIC_001_DEM

# 3. Strict stale-evidence check across tracked epics
python framework/epic.py stale --strict

# 4. Static Dashboard smoke build (outputs to gitignored .cns-site/)
python framework/epic.py site build --out .cns-site --exclude-private
```

If `scripts/check_cns_invariants.py` is present, run it as well:

```sh
python scripts/check_cns_invariants.py
```

### Pull Request Tips
- Keep PRs focused and scoped to one cohesive fix or feature.
- Add regression tests in `tests/` for bug fixes and new behaviors (all tests must run offline without network access).
- Document any behavioral or operational boundary changes in `docs/` (for example, `docs/ARCHITECTURE.md` or `docs/VERIFICATION.md`).
- For questions, design proposals, or Metaswarm feedback, start a thread in [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions). For security issues, follow [SECURITY.md](SECURITY.md) rather than opening a public issue or PR.
