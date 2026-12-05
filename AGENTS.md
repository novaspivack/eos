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
(`framework/eos_version.py`), `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and `CHANGELOG.md`
strictly synchronized (enforced by pytest).

The user controls repository visibility, publication, licensing and external actions.
Never overwrite existing consuming-project instructions or state during installation.
