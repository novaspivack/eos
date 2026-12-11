# EOS repository maintenance

Read `README.md`, `PROVENANCE.md`, and `docs/ARCHITECTURE.md` before changing this package.
This repository contains a reusable framework and synthetic fixtures, not an active
research programme or authority to execute external work.

## Core Boundaries & Hygiene

- **Reference example & template:** Preserve `examples/EPIC_001_DEM` for inspection only; use `scripts/create_example.py` for disposable edits. The consuming-project template is `instructions/AGENTS.example.md`.
- **Universal content & provenance:** Keep code, examples, tests, and docs universal — never import source-project cards, claims, results, credentials, identities, or work state. Detailed provenance belongs only in `.private-provenance/` (ignored, untracked, absent from archives); public provenance uses neutral snapshot IDs and hashes.
- **Repository Privacy Posture (`repo_posture: public`):** EOS is a public OSS repo (`privacy.repo_posture: public`, out-of-band human pin) with `.gitignored` `.eos-local/` private back-office streams. Keep only intentionally public files in Git, honor `PRIV-06` (`Private -> Public` `public_ref:` only), and run `epic.py audit-public` before public milestone pushes.
- **Git Commit & Push Discipline (`push_policy: no_push`):** Create scoped local `git commit` checkpoints freely after `.gitignore`/public-safe checks, but **never auto-push** — run `git push` on `novaspivack/eos` only during Release Playbook Gate 6, when an owning spec/card explicitly calls for it, or when the Project Owner explicitly asks. Docs-only and housekeeping commits stay local (report count and SHAs).
- **Integrity, storage & honest claims:** Preserve history, acceptance criteria, and separate source vs. packaged hashes. Add conflict, recovery, and preservation checks before changing storage or schema behavior. Never treat workflow status or receipts as scientific truth, authenticated approval, or publish permission, and never claim distributed execution or multi-file ACID Markdown updates without implementing and verifying them.
- **Baseline verification:** Run `python -m pytest -q` and strict validation of `examples/EPIC_001_DEM` after changes; record actual results and untested limits in `docs/VERIFICATION.md`.

## Standing Code, UI & Docs Invariants

- **Assistant Knowledge & Version Sync:** Update `framework/EOS_ASSISTANT_KNOWLEDGE.md` (and `$0` Chat Assistant in `framework/eos_control.py` + regression tests) in the same change as any added/changed EOS feature, CLI command, Dashboard control, or safeguard, and keep `EOS_VERSION` (`framework/eos_version.py`), `EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, and `QUICKSTART.md` strictly synchronized (enforced by pytest).
- **Dashboard UI All-Language Localization:** Zero hardcoded user-facing English in `framework/site_assets/app.js` or `index.html`. Every new/modified Dashboard UI element and `KNOWN_MODULES` label (`modules.<name>`) MUST use the Dashboard `i18n` catalog with native translations across **every locale in `framework/site_assets/i18n/locales.json`** (14+ locales) and RTL safety (`ar`, `he`, future RTL), enforced by `scripts/check_eos_invariants.py` and `tests/test_i18n_v110.py`.
- **Docs & Release Notes (`docs/DOCS_STYLE_GUIDE.md`):** Read and follow `docs/DOCS_STYLE_GUIDE.md`. Keep `README.md` and Releases short, plain English linked to handbooks and `CHANGELOG.md` anchors (no flag walls or internal epic IDs); keep `docs/` and `docs/handbooks/` deep and scannable with tables and **every runnable command on its own line in a fenced code block**.

## On-Demand Playbooks & Repo Conventions (EOS Repo Only)

- **Every-Epic Completion & Post-Verification Drift Invalidation:** Before closing any epic in this repo, satisfy the applicable gates of `docs/RELEASE_PLAYBOOK.md` (Gates 1–4: Lean 4/TLA+/AST/chaos fuzzing, cross-seam + cold read-only `@verifier` `0 P0/P1/P2`, docs/handbooks/rules/`DOC-01`..`DOC-19`/installers/14-lang UI & `docs/i18n/` sync, `epic.py verify` + `release --skeptic-by verifier` + `checkpoint`). Any change added *after* `verify`, Cross-Seam, or `@verifier` PASS invalidates affected receipts — run a Coordinator Late Add-On Re-Run Audit for full or targeted-delta re-runs without wasting cycles on unaffected steps.
- **Mandatory Release Playbook (`docs/RELEASE_PLAYBOOK.md`, Gates 0–6):** Before **any** EOS release, read and execute `docs/RELEASE_PLAYBOOK.md` strictly in order (patch default `vX.Y.(Z+1)`, never re-tag, never push before Gates 0–5 pass, then Gate 6 standalone push → green CI → annotated tag → Release/PyPI/MCP/pinned Discussion `#5` → local `~/.eos` upgrade).
- **Upstream Generalization:** When we refine a useful local rule, helper, check, or workflow while building EOS, evaluate shipping it inside EOS itself and card it for the current or next release.
- **Swarm & Chat Title Convention:** Put `EOS - <Epic/Topic>` immediately after `/swarm` on line 1 and call `swarm(action:"title", title:"EOS - <Epic/Topic>")`.

The user controls repository visibility, publication, licensing, and external actions.
Never overwrite existing consuming-project instructions or state during installation.
