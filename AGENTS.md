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

**Git Commit & Push Discipline (`push_policy: no_push`):** Create scoped local `git commit` checkpoints freely after `.gitignore`/public-safe checks, but **never auto-push** — run `git push` on `novaspivack/eos` only during Release Playbook Gate 6, when an owning spec/card explicitly calls for it, or when the Project Owner explicitly asks. Docs-only and housekeeping commits stay local (report count and SHAs).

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

**Dashboard UI All-Language Localization Rule:** Every new or modified Dashboard UI element (tabs, panels, modals, buttons, badges, empty states, Settings controls, and `KNOWN_MODULES` → `modules.<name>`) MUST use the Dashboard `i18n` catalog (zero hardcoded English in `framework/site_assets/app.js` or `index.html`) with native translations across **every locale in `framework/site_assets/i18n/locales.json`** (14+ locales) and RTL safety (`ar`, `he`, and future RTL locales), enforced by `scripts/check_eos_invariants.py` and `tests/test_i18n_v110.py`.

**Docs & Release Notes Rule (`docs/DOCS_STYLE_GUIDE.md`):** Follow `docs/DOCS_STYLE_GUIDE.md` across `README.md`, `QUICKSTART.md`, `docs/`, `docs/handbooks/`, Releases, and Discussions. Keep `README.md`/Releases short, plain English linked to handbooks and `CHANGELOG.md` anchors (no flag walls or internal epic IDs); keep reference docs/handbooks deep and scannable with tables and **every runnable command on its own line in a fenced code block**.

**Checklist A — Every-Epic Completion Checklist (EOS Repo Only):**
Before closing any epic in this repo:
1. **Formal Verification, Chaos Fuzzing & AST Ratchets:** Audit new/changed security boundaries, finite decision matrices, and concurrency protocols; add AST/secret ratchets (`scripts/check_eos_invariants.py`) and stdlib seeded chaos fuzz tests (`tests/`); export finite tables (`scripts/export_eos_tables_to_lean.py --write` → `lake --dir formal/lean build`, `0 sorry`/`0 axiom`); run `python scripts/run_tlc.py` on locking/queueing/concurrency changes.
2. **Docs, Handbooks, Knowledge & `$0` Chat Sync:** Audit and sync `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/COMPARISON_MATRIX.md`, `docs/handbooks/README.md` + new handbooks, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, all 14 `docs/i18n/` translations, and `framework/eos_control.py`'s `$0` local Chat Assistant (with regression tests).
3. **Rules, Doctor, i18n & Installer Consistency:** Sync `instructions/` and `plugins/antigravity-eos/` (`epic.py check-rules --strict`); verify 100% Dashboard UI locale parity; verify `framework/eos_doctor.py` (`DOC-01`..`DOC-19`; `DOC-11` posture/pins/YAML; `PRIV-05` → `DOC-19`); verify `install.py`, `install_global.py`, `install_plugin.py`, and `KNOWN_MODULES`.
4. **Cold `@verifier` & Post-Verification Drift Invalidation:** Run cold read-only `@verifier` (`0 P0/0 P1/0 P2`), fix and re-verify before closing (`epic.py verify` + `release --skeptic-by verifier` + `checkpoint`). Any change added *after* `verify`, Cross-Seam, or `@verifier` PASS invalidates affected receipts — run a Coordinator Late Add-On Re-Run Audit to re-run full or targeted-delta gates without wasting cycles on unaffected steps.

**Checklist B — Mandatory EOS Release Playbook (`docs/RELEASE_PLAYBOOK.md`, Gates 0–6 in Order):**
Never skip a gate or push before Gates 0–5 pass:
0. **Patch Default (`vX.Y.(Z+1)`):** Default to patch releases unless Project Owner authorizes minor/major; **never re-tag a published tag**.
1. **Formal Verification & Eval:** Lean export + `lake build` (`0 sorry`/`0 axiom`), TLC (`run_tlc.py`) on concurrency changes, AST/secret ratchets, and seeded chaos fuzz tests.
2. **Cross-Seam Bug Hunt & Cold `@verifier`:** Inverted cross-seam sweep + cold cross-model `@verifier` until **`0 P0, 0 P1, 0 P2` (`PASS`)** on final `HEAD` (applying Late Add-On Re-Run Audit to any subsequent change).
3. **Live Visual UI QA & Deck (Post-Fix Build):** Live `epic.py site serve --writable` on realistic fixtures — Desktop `1440×900` (EN + RTL `ar`/`he`) & Mobile `390×844` (`0` console/HTTP/overflow errors), inspect every PNG via `read_file`, archive final HTML deck in gitignored `internal/screenshots/`.
4. **Pre-Push Docs, Knowledge & 14-File `docs/i18n/` Sync:** Sync `X.Y.Z` across all version/packaging/plugin manifests, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `docs/` (`ARCHITECTURE`, `PLATFORM_ARCHITECTURE_MAP`, `COMPARISON_MATRIX`, `handbooks/`, `FAQ`, `VERIFICATION`), `SECURITY.md`, `instructions/`, `EOS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat, `specs/EOS_HOME.md`, and all 14 `docs/i18n/` SHA-256 translations before Gate 5/6.
5. **Full Local Gate Suite:** Pass `pytest -q`, `check_eos_invariants.py`, `export_eos_tables_to_lean.py --check`, `lake build`, `run_tlc.py`, `check-rules --strict`, `check-privacy --strict`, `stale --strict`, `doctor --no-global --strict`, `validate --strict --epic examples/EPIC_001_DEM`, `board read --for coordinator --unread`, and clean `git ls-files` / `git log origin/main..HEAD`.
6. **Push, Green CI, Tag, Multi-Channel Release & Pinned Discussion:** Standalone `git push origin main` → green CI → annotated tag `vX.Y.Z` → GitHub Release (Latest + Sync/Upgrade block) → confirm PyPI + Official MCP Registry → auto-pin Discussion `#5` → update community tracker → `install_global.py --upgrade --upgrade-plugins` + `doctor --strict` + Dashboard restart reminder.

**Upstream Generalization Rule (EOS Repo Only):** When we refine a useful local rule, helper, check, or workflow while building EOS, evaluate shipping it inside EOS itself and card it for the current or next release.

**EOS Swarm & Chat Title Convention (EOS Repo Only):** Put `EOS - <Epic/Topic>` immediately after `/swarm` on line 1 and call `swarm(action:"title", title:"EOS - <Epic/Topic>")`.

The user controls repository visibility, publication, licensing and external actions.
Never overwrite existing consuming-project instructions or state during installation.
