# EOS repository maintenance

Read README.md, PROVENANCE.md and docs/ARCHITECTURE.md before changing this package.
The repository contains a reusable framework and synthetic fixtures, not an active
research programme or authority to execute external work.

Use `examples/EPIC_001_DEM` only to inspect the demonstration. Preserve that reference
example; create a new disposable instance with `scripts/create_example.py` for edits.
The consuming-project template is `instructions/AGENTS.example.md`. A real project
creates its own EOS_HOME, scope, decisions, evidence and owner cards.

Keep code, examples, tests and docs universal. Do not import source-project cards,
claims, results, credentials, identities or work state. Detailed provenance belongs
only in `.private-provenance/`; it must remain ignored, untracked and absent from
archives. The public provenance manifest uses neutral snapshot IDs and hashes.

Preserve history and acceptance requirements. Keep source hashes separate from
packaged hashes. Before adapting storage or schema behavior, add meaningful conflict,
recovery and preservation checks. Do not treat workflow status or receipt metadata
as scientific truth, authenticated approval or permission to publish.

Run `python -m pytest -q` and strict validation of `examples/EPIC_001_DEM` after changes.
Record actual results and untested limits in docs/VERIFICATION.md. Keep the disabled
worktree integration explicit. Changes must not claim distributed execution or
crash-atomic Markdown updates without implementing and verifying them.

**Assistant Knowledge & Version Synchronization Rule:** Whenever any EOS feature, CLI
command, Dashboard control, or coordination safeguard is added or changed, update
`framework/EOS_ASSISTANT_KNOWLEDGE.md` in the same change and keep `EOS_VERSION`
(`framework/eos_version.py`), `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`,
`README.md`, and `QUICKSTART.md` strictly synchronized (enforced by pytest).

**README, Documentation & Release Notes Writing Rule (`docs/DOCS_STYLE_GUIDE.md`):**
Follow `docs/DOCS_STYLE_GUIDE.md` across `README.md`, `QUICKSTART.md`, `docs/*.md`,
`docs/handbooks/*.md`, GitHub Releases, and Discussions:
- **`README.md`, What's New & Releases (human front door):** Short, scannable plain English —
  lead with the big idea, practical benefit, and 1–2 highlights. Never write dense walls of
  CLI flags, config keys, internal identifiers, or internal epic IDs. Link each section/bullet
  directly to its matching handbook/doc or `CHANGELOG.md` section anchor (e.g.,
  `CHANGELOG.md#103--2026-12-06`) as well as `CHANGELOG.md` as a whole.
- **Reference docs & handbooks (`docs/`, `docs/handbooks/`):** Keep full technical depth (never
  dumb down), structured so both humans and agents can read it effortlessly — short paragraphs,
  tables for options/flags, no backtick soup, and **every runnable command on its own line inside
  a fenced code block** for 1-click copying.

**Release Process Checklist (Every `vX.Y.Z` Release):**
1. **Sync all repo version surfaces:** `framework/eos_version.py` (`EOS_VERSION`),
   `framework/EOS_ASSISTANT_KNOWLEDGE.md` (`**EOS Version:**` and safeguards range),
   `CHANGELOG.md` (top version heading — full technical details live here), `README.md`
   (concise, human-readable What's New callout linking to `CHANGELOG.md` + Release badge),
   `QUICKSTART.md` (title version), and `docs/VERIFICATION.md` (recorded test/check results).
2. **Verify locally before pushing:** `python -m pytest -q`,
   `python scripts/check_eos_invariants.py`,
   `python scripts/export_eos_tables_to_lean.py --check`,
   `python framework/epic.py doctor --no-global --strict`,
   `python framework/epic.py check-rules --strict`,
   `python framework/epic.py stale --strict`, and
   `python framework/epic.py validate --strict --epic examples/EPIC_001_DEM`.
3. **Wait for green GitHub Actions CI, then tag & publish the GitHub Release (Immutable Releases — Never Re-Tag):**
   After CI passes on `main`, create an annotated tag (`git tag -a vX.Y.Z <sha> -m "EOS vX.Y.Z"`),
   push the tag (`git push origin vX.Y.Z`), and publish the matching GitHub Release marked
   as **Latest** (with maintainer approval). **Never move or re-tag an already-published
   `vX.Y.Z` tag after `framework/` changes** — because `~/.eos/trusted/OFFICIAL_MANIFEST.json`
   verifies exact per-version SHA-256 digests, any post-release fix must always bump the
   patch version (`vX.Y.(Z+1)`) cleanly.
4. **Sync Discussions & external surfaces:** Post or update the `Announcements` thread in
   GitHub Discussions (and mark any superseded pre-release thread as updated with a link to
   the live release), update any shipped feature request in the community tracker, and run
   `scripts/install_global.py --upgrade` on maintainer workstations to refresh `~/.eos/trusted/`.

The user controls repository visibility, publication, licensing and external actions.
Never overwrite existing consuming-project instructions or state during installation.
