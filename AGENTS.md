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

**Repository Privacy Posture (`repo_posture: public`):** EOS is a public OSS repo (`privacy.repo_posture: public`, out-of-band human pin) with `.gitignored` `.eos-local/` private back-office streams; keep only intentionally public files in Git, honor `PRIV-06` (`Private -> Public` `public_ref:` only), and run `epic.py audit-public` before public milestone pushes.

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
2. **EOS Chat Assistant, Architecture, Comparison, Handbooks & Knowledge Sync (Every Release & Post-Audit Feature Add-On):**
   - Run a full-file audit and re-sync across `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/COMPARISON_MATRIX.md`, `docs/handbooks/README.md` + any new handbooks, `framework/EOS_ASSISTANT_KNOWLEDGE.md` (file map, safeguards, MCP tool counts, module/handbook/Lean counts), and all 14 `docs/i18n/` translations before Gate 5/6.
   - Verify `framework/eos_control.py`'s built-in `$0` local EOS Chat Assistant (`eos version`, `what's new`, and dynamic `EOS_ASSISTANT_KNOWLEDGE.md` retrieval) accurately covers the new capabilities and has regression tests.
3. **Rules, Doctor, UI Localization & Installer Consistency:**
   - Verify `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `instructions/GET_STARTED_PROMPT.md`, and `plugins/antigravity-eos/` reflect any new commands, workflows, or safety boundaries without conflicting with `epic.py check-rules --strict`.
   - Verify every new/changed Dashboard UI string, Settings control, or `KNOWN_MODULES` module label is localized across **all locales registered in `framework/site_assets/i18n/locales.json`** (zero hardcoded English, 100% key + placeholder parity across all current and future languages).
   - Verify `framework/eos_doctor.py` (`DOC-01`..`DOC-19`; `DOC-11` checks posture/pins/YAML fallback; `PRIV-05` deduplicated to `DOC-19`) covers any new upgrade, privacy, backlog, plugin, or secret invariant.
   - Verify `scripts/install.py`, `scripts/install_global.py`, `scripts/install_plugin.py`, and `framework/eos_config.py` (`KNOWN_MODULES`) package all new runtime files, assets, and modules cleanly.
4. **Cold Independent `@verifier` Audit & Post-Verification Drift Invalidation:**
   - Run a cold read-only `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), fix every uncovered bug and re-verify before closing cards (`epic.py verify` + `epic.py release --skeptic-by verifier`), then run `epic.py checkpoint`.
   - **No unverified late tack-ons & Coordinator Late Add-On Re-Run Audit:** Any code, workflow, config, policy, or UI change added *after* `epic.py verify`, a Cross-Seam Bug Hunt, or a Cross-Model `@verifier` PASS invalidates affected prior audit receipts. For each late add-on, fix, or directive, the coordinator MUST analyze completed gates/steps (tests, Lean/TLA+, AST/context/privacy ratchets, Visual UI QA, docs/i18n, Cross-Seam, Cold `@verifier`) and run full, targeted-delta (e.g., changed views + RTL/mobile unless global shell/CSS/nav changed), or updated re-runs without wasting time on unaffected steps.

**Checklist B — Mandatory EOS Release Playbook Rule (`docs/RELEASE_PLAYBOOK.md`, Gates 0–6 — Always Follow in Order):**
Every EOS release **MUST** follow **`docs/RELEASE_PLAYBOOK.md`** strictly in order (never skip a gate; never push before Gates 0–5 pass):
0. **Patch `.releases` Default (`vX.Y.(Z+1)`):** Default to patch releases unless the Project Owner authorizes minor/major; **never re-tag an already-published `vX.Y.Z` tag**.
1. **Formal Verification & Evaluation:** Export live Python decision gates (`scripts/export_eos_tables_to_lean.py --write` -> `lake --dir formal/lean build`, `0 sorry`/`0 axiom`), run TLA+ TLC (`scripts/run_tlc.py`) on concurrency changes, add AST/secret ratchets (`scripts/check_eos_invariants.py`), and add stdlib seeded chaos fuzz tests.
2. **Multi-Plane Cross-Seam Bug Analysis & Cold `@verifier` Audit:** Run an inverted cross-seam sweep (`cross-seam-bug-hunting` across CLI, MCP, Dashboard API, Frontend JS, Static/Public Exporters, Doctor, Packaging, and Trust/Sandbox) plus a cold cross-model `@verifier` audit; fix every `P0`/`P1`/`P2` with regression tests until **`0 P0, 0 P1, 0 P2` (`PASS`)**. Any subsequent code, workflow, config, policy, or UI addition requires a Coordinator Late Add-On Re-Run Audit determining which completed gates need full re-run, targeted delta re-run, or update against final `HEAD`.
3. **Live Visual UI QA & Final Showcase Deck (On Post-Fix Build):** Boot live `epic.py site serve --writable` on realistic fixtures, verify Desktop `1440×900` (EN + RTL `ar`/`he`) and Mobile `390×844` (`0` console errors, `0` 4xx/5xx, `0` overflow), visually inspect every PNG via `read_file`, fix any UI flaw, and archive final clean PNGs in a gitignored HTML deck under `internal/screenshots/`.
4. **Complete Pre-Push Docs, Architecture, Comparison, Handbooks, Assistant Knowledge & 8-Language `docs/i18n/` Sync:** On every release and any post-audit feature add-on, re-sync `X.Y.Z` across all version/packaging/plugin manifests, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/COMPARISON_MATRIX.md`, `docs/handbooks/README.md` + new handbooks, `docs/FAQ.md`, `SECURITY.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md` (full-file audit), `$0` Chat Assistant, `specs/EOS_HOME.md`, `docs/VERIFICATION.md`, and all 14 `docs/i18n/` SHA-256 translations **before Gate 5/6**.
5. **Full Local Verification Suite & Pre-Push Directives Check:** Pass `pytest -q`, `check_eos_invariants.py`, `export_eos_tables_to_lean.py --check`, `lake build`, `run_tlc.py`, `check-rules --strict`, `check-privacy --strict`, `stale --strict`, `doctor --no-global --strict`, `validate --strict --epic examples/EPIC_001_DEM`, `board read --for coordinator --unread`, and clean `git ls-files` / `git log origin/main..HEAD`.
6. **Push, Green CI, Immutable Tag, Multi-Channel Release & Pinned Discussion:** Push `origin/main` (standalone) -> all GitHub Actions CI green -> annotated tag `vX.Y.Z` -> GitHub Release (Latest + Sync Your Fork & Upgrade block) -> confirm PyPI + Official MCP Registry workflows -> post & auto-pin Discussion `#5` tagging the `vX.Y.Z` release -> update community tracker -> `install_global.py --upgrade --upgrade-plugins` + `doctor --strict` + Dashboard restart reminder.

**Upstream Generalization & Productization Rule (EOS Repo Only):**
Whenever we develop or refine a useful local development practice, rule, helper, verification check, or methodology while building EOS, evaluate whether to abstract and ship it inside EOS itself (rules, Doctor checks, CLI/MCP/Dashboard, or handbooks) and durably card it for the current or next release rather than leaving it local-only.

**EOS Swarm & Chat Title Convention (EOS Repo Only):** When starting or drafting a `/swarm` prompt for the EOS repository itself, place `EOS - <Epic/Topic>` immediately after `/swarm` on line 1 (`/swarm` must remain the very first token) and immediately call `swarm(action:"title", title:"EOS - <Epic/Topic>")` so EOS chats stay prefixed with `EOS - ` in multi-repo IDE sidebars.

The user controls repository visibility, publication, licensing and external actions.
Never overwrite existing consuming-project instructions or state during installation.
