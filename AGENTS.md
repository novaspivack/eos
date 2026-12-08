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

**Dashboard UI All-Language Localization Rule (Mandatory for All Current & Future Languages):**
Every new or modified EOS Dashboard UI element — tabs, panels, modals, buttons, badges,
empty states, Settings controls, and optional module display labels (`KNOWN_MODULES` →
`modules.<name>`) — MUST use the Dashboard `i18n` catalog (never hardcode user-facing
English text in `framework/site_assets/app.js` or `index.html`) AND provide native
translations across **every locale registered in `framework/site_assets/i18n/locales.json`**
(currently 14 languages, and automatically every additional language added in future
releases), including RTL layout safety (`ar`, `he`, and any future RTL locale). Enforced
dynamically for all registered locales by `scripts/check_eos_invariants.py` and
`tests/test_i18n_v110.py`.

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

**Checklist A — Every-Epic Completion Checklist (EOS Repo Only — Never Forced on Consuming Projects):**
Whenever an epic finishes inside the EOS repository itself, complete EVERY item before closing the epic:
1. **Formal Verification, Chaos Fuzzing & AST Ratchets:**
   - Audit every new or modified security boundary, finite policy/decision matrix, or concurrency protocol.
   - Add/update static AST & secret-hygiene ratchets in `scripts/check_eos_invariants.py`.
   - Add seeded chaos/property fuzz tests in `tests/` (zero third-party dev dependencies).
   - Export any new/updated live Python finite decision table via `scripts/export_eos_tables_to_lean.py --write` and prove safety invariants with `decide` (`0 sorry`, `0 axiom`) via `lake --dir formal/lean build`.
   - Run `python scripts/run_tlc.py` across all TLA+ Fixed+Buggy configs whenever locking, queueing, or concurrency protocols change.
2. **EOS Chat Assistant & Assistant Knowledge Sync:**
   - Update `framework/EOS_ASSISTANT_KNOWLEDGE.md` (file map, safeguards, MCP tool counts, module/handbook/Lean counts).
   - Verify `framework/eos_control.py`'s built-in `$0` local EOS Chat Assistant (`eos version`, `what's new`, and dynamic `EOS_ASSISTANT_KNOWLEDGE.md` retrieval) accurately covers the new capabilities and has regression tests.
3. **Rules, Doctor, UI Localization & Installer Consistency:**
   - Verify `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `instructions/GET_STARTED_PROMPT.md`, and `plugins/antigravity-eos/` reflect any new commands, workflows, or safety boundaries without conflicting with `epic.py check-rules --strict`.
   - Verify every new/changed Dashboard UI string, Settings control, or `KNOWN_MODULES` module label is localized across **all locales registered in `framework/site_assets/i18n/locales.json`** (zero hardcoded English, 100% key + placeholder parity across all current and future languages).
   - Verify `framework/eos_doctor.py` (`DOC-01`..`DOC-10`) checks any new upgrade, permission, plugin-staleness, or secret-hygiene invariant.
   - Verify `scripts/install.py`, `scripts/install_global.py`, `scripts/install_plugin.py`, and `framework/eos_config.py` (`KNOWN_MODULES`) package all new runtime files, assets, and modules cleanly.
4. **Cold Independent `@verifier` Audit & Zero Known Bugs:**
   - Run a cold read-only `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), fix every uncovered bug and re-verify before closing cards (`epic.py verify` + `epic.py release --skeptic-by verifier`), then run `epic.py checkpoint`.

**Checklist B — Pre-Release & Publish Checklist (Before Every `vX.Y.Z` GitHub Release):**
1. **Sync All Version Surfaces (`vX.Y.Z`):**
   - `framework/eos_version.py` (`EOS_VERSION`), `framework/EOS_ASSISTANT_KNOWLEDGE.md` (`**EOS Version:**` & safeguards range), `plugins/antigravity-eos/plugin.json` (`version`), `CHANGELOG.md` (full technical details under `## X.Y.Z — YYYY-MM-DD`), `README.md` (concise plain-English What's New linking to `CHANGELOG.md#<anchor>` + updated counts/CLI Cheat Sheet), `QUICKSTART.md`, and `specs/EOS_HOME.md`.
2. **Docs, Handbooks, Front-Door i18n & Runbooks Pass (`docs/DOCS_STYLE_GUIDE.md`):**
   - Author new operational handbooks and `examples/integrations/` recipes whenever major new workflows ship.
   - Refresh all 7 front-door translations under `docs/i18n/` (`README.<lang>.md` and `QUICKSTART.<lang>.md` for `zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) whenever canonical `README.md` or `QUICKSTART.md` changes, keeping `<!-- eos-i18n-source-sha256: <sha256> -->` strictly synchronized (enforced by `scripts/check_eos_invariants.py` and `tests/test_readme_and_quickstart.py`).
   - Update `docs/handbooks/README.md` (handbook count + index + Quick Reference Map), `docs/FAQ.md`, `docs/INSTALLATION.md`, `docs/ARCHITECTURE.md`, `SECURITY.md`, `modules/README.md`, and `tests/test_readme_and_quickstart.py` (every fenced CLI command, relative link, and `#anchor` verified).
3. **Rules, Doctor & Global Hygiene Check:**
   - Confirm shipped rules (`instructions/EOS_AGENT_RULES.md`, `GET_STARTED_PROMPT.md`, `plugins/antigravity-eos/rules/AGENTS.md`) and `framework/eos_doctor.py` are 100% consistent with every shipped feature.
   - Confirm `epic.py check-rules --strict`, `epic.py doctor --no-global --strict`, and maintainer `epic.py doctor --strict` (with global checks enabled, zero stale global IDE rule pins) pass cleanly.
4. **Full Local Verification Suite (Zero Failures Allowed):**
   - `python -m pytest -q`
   - `python scripts/check_eos_invariants.py`
   - `python scripts/export_eos_tables_to_lean.py --check`
   - `lake --dir formal/lean build` (when Lean toolchain is installed)
   - `python scripts/run_tlc.py` (when TLC is installed)
   - `python framework/epic.py check-rules --strict`
   - `python framework/epic.py stale --strict`
   - `python framework/epic.py validate --strict --epic examples/EPIC_001_DEM`
   - Record exact verified counts, formal proof results, and untested limits in `docs/VERIFICATION.md`.
5. **Pre-Push Directives Check, Push & Green GitHub Actions CI:**
   - Run mandatory **Pre-Push Last-Minute Directives Check** (`python framework/epic.py board read --for coordinator --unread`), acknowledge any incoming directives, verify `git status` and `git ls-files` (zero secrets, zero local paths), push to `origin/main`, and wait until **all** GitHub Actions CI workflows pass green.
6. **Immutable Tag, GitHub Release, Discussions & Workstation Refresh:**
   - Create an annotated tag (`git tag -a vX.Y.Z <green_sha> -m "EOS vX.Y.Z"`), push `origin vX.Y.Z`, and publish the matching GitHub Release marked **Latest** (with maintainer approval) including the standard **Sync Your Fork & Upgrade** fenced block (`git fetch upstream && git merge upstream/main`, `python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade`, `python3 /path/to/eos/scripts/install_global.py --upgrade`).
   - **Never move or re-tag an already-published `vX.Y.Z` tag after `framework/` changes** — because `~/.eos/trusted/OFFICIAL_MANIFEST.json` verifies exact per-version SHA-256 digests, any post-release fix must always bump the patch version (`vX.Y.(Z+1)`).
   - Update GitHub Discussions `#5` (`Announcements`, including the **Sync Your Fork & Upgrade** block and marking superseded pre-release threads), update any shipped feature request in the community tracker, refresh the maintainer workstation (`python scripts/install_global.py --upgrade`, `python scripts/install_plugin.py --target antigravity --upgrade` if installed, and `python framework/epic.py doctor --strict`), and remind the user to restart the EOS Dashboard server.

**EOS Swarm & Chat Title Convention (EOS Repo Only):** When starting or drafting a `/swarm` prompt for the EOS repository itself, place `EOS - <Epic/Topic>` immediately after `/swarm` on line 1 (`/swarm` must remain the very first token) and immediately call `swarm(action:"title", title:"EOS - <Epic/Topic>")` so EOS chats stay prefixed with `EOS - ` in multi-repo IDE sidebars.

The user controls repository visibility, publication, licensing and external actions.
Never overwrite existing consuming-project instructions or state during installation.
