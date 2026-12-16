# SwarmCNS™ Release Playbook (Mandatory Pre-Push & Publish Standard)

> **Always-On Rule (`AGENTS.md`):** Every SwarmCNS release **MUST** execute Gates 0–6 of this playbook in strict order. Formal verification and multi-plane cross-seam bug hunting happen **before** final live visual UI QA and showcase deck capture (so visual QA tests the hardened, post-remediation build), and **all** documentation, localization, and full-suite checks finish **before** pushing or tagging.

---

## Gate 0 — SemVer Policy & Immutability

1. **Default to Patch `.releases` (`vX.Y.(Z+1)`):** Always cut a patch release (e.g., `v1.3.2`, `v1.3.3`) unless the Project Owner explicitly authorizes a minor or major version bump (`v1.4.0` / `v2.0.0`).
2. **Never re-tag an already-published version:** Once `vX.Y.Z` is tagged, published to GitHub Releases / PyPI / Official MCP Registry, or hashed into `~/.cns/trusted/OFFICIAL_MANIFEST.json`, the tag is permanently immutable. Any post-release fix requires a new patch version (`vX.Y.(Z+1)`).

---

## Gate 1 — Formal Verification, AST Ratchets & Seeded Chaos Fuzzing

For every new or modified security boundary, finite policy/decision matrix, or concurrency protocol:

1. **Lean 4 Machine-Checked Proofs (`decide`, `0 sorry`, `0 axiom`):**
   - Implement the gate as a pure, finite, deterministic Python function.
   - Auto-export its exhaustive truth table via `scripts/export_cns_tables_to_lean.py --write` into `formal/lean/CnsFormal/<Matrix>.lean` and import it in `formal/lean/CnsFormal.lean`.
   - Prove safety invariants with `decide` (`0 sorry`, `0 axiom`) and verify with:
     ```sh
     python3 scripts/export_cns_tables_to_lean.py --check
     lake --dir formal/lean build
     ```
2. **TLA+ Model Checking (TLC):** Run across all Fixed + Buggy configs whenever locking, queueing, or concurrency protocols change:
   ```sh
   python3 scripts/run_tlc.py
   ```
3. **Static AST & Secret-Hygiene CI Ratchets:** Add general, anti-brittle static checks (with positive and negative tests) in `scripts/check_cns_invariants.py` (zero network imports in core offline modules, zero raw secret/diff leakage into tracked cards or static/public exports, anti-spoofing isolation, HTTP POST CSRF/Host/writable guards, and dynamic all-language UI i18n parity).
4. **Seeded Chaos / Property Fuzzing:** Add deterministic stdlib-only seeded fuzz tests under `tests/` exercising hostile inputs, traversal/symlink escapes, secret redaction, env-spoofing permutations, and state-matrix invariants.

---

## Gate 2 — Multi-Plane Cross-Seam Bug Analysis & Cold `@verifier` Audit

Run bug hunting and independent verification **before** final visual QA & showcase capture so every backend, seam, security, and JS defect is already remediated:

1. **Inverted Multi-Plane Cross-Seam Sweep (`cross-seam-bug-hunting`):** Map every touched subsystem seam (CLI ↔ MCP ↔ Dashboard HTTP API ↔ Frontend JS ↔ Static/Public Exporters ↔ Doctor ↔ Install/Packaging ↔ Trust/Sandbox) and sweep across:
   - Retroactive-invariant blindspots (new privacy/visibility/promotion rules vs. older readers, search, snapshots, and static/public exporters)
   - Entry-gate & middleware parity (Host, CSRF, `writable`, `forced_readonly`, `exclude_private`, `?repo=` multi-repo isolation, MCP profile gating, `<untrusted_*>` fencing)
   - CREATE vs. UPDATE symmetry (card creation, editing, bug creation, quick-add, blueprints, promotion)
   - Cache invalidation, lock ordering (zero nested `epic_lock` + `board_lock`), and manifest/packaging parity
   - Constant/count/copy drift across code, tests, docs, and localization catalogs
2. **Cold Independent Cross-Model `@verifier` Audit:** Dispatch a fresh, read-only verifier agent auditing the complete `origin/main..HEAD` diff.
3. **Zero Unresolved Findings:** Fix every `P0`, `P1`, and `P2` defect found by either pass, add regression tests, and re-verify until **`0 P0, 0 P1, 0 P2`** (`VERDICT: PASS`).
4. **Post-Verification Drift Invalidation & Coordinator Late Add-On Re-Run Audit (Mandatory Invariant):** Any code, workflow, config, policy, or UI change added *after* `epic.py verify`, a Cross-Seam Bug Hunt, or a Cross-Model `@verifier` PASS **invalidates** prior audit receipts for affected surfaces. For each late add-on, fix, or directive, the coordinator **MUST** analyze already-completed steps/gates (sibling card tests, Lean/TLA+ proofs, AST/context/privacy ratchets, Visual UI QA, docs/i18n sync, Cross-Seam sweep, Cold `@verifier`) and determine which steps need to be re-run in full, re-run in part (targeted delta — e.g., re-capturing only changed views/flows + RTL/mobile in Visual UI QA unless global shell/CSS/nav changed), and/or updated in light of what was added so they remain complete — without wasting time re-running steps genuinely unaffected by the add-on.

---

## Gate 3 — Live Visual UI QA & Final Showcase Deck (On Post-Fix Final Build)

Whenever a release adds or modifies Dashboard UI, styles, templates, localization, or visual widgets, run live browser QA **after** Gate 2 remediation so screenshots capture the final shipped code:

1. **Seed realistic state:** Run the live local Dashboard (`epic.py site serve --writable`) on a disposable demo repo exercising every new UI flow (real dirty worktrees, sensitive-file redaction, private vs. tracked streams, writable mutations, error states).
2. **Test live in a real browser across Desktop, RTL & Mobile:**
   - Desktop `1440×900` (English + dark/light where applicable)
   - Desktop `1440×900` RTL (`ar` or `he`, confirming `<html dir="rtl">`, zero untranslated strings, and LTR-isolated code/diff/path blocks)
   - Mobile `390×844` (confirming zero page-level horizontal overflow: `scrollWidth <= innerWidth`)
   - Interactive flows: verify `0` uncaught JS console errors, `0` unexpected `4xx`/`5xx` API responses, and zero raw secrets in the rendered DOM.
3. **Inspect every screenshot directly:** Open and visually inspect every captured PNG via `read_file` — never rely solely on text summaries or unit tests. Fix every visual, layout, truncation, contrast, RTL, or functional defect and re-verify until spotless. *(If any code/UI/config change is applied during visual QA remediation, re-run verification and a fresh Cold `@verifier` delta check before Gate 5.)*
4. **Preserve final clean captures:** Save ONLY the final post-fix PNGs and a self-contained offline HTML showcase deck (`epic.py showcase build`) under gitignored `internal/screenshots/` (verifying `git ls-files internal/screenshots/` is empty) and update `internal/screenshots/README.md`.

---

## Gate 3B — Zero-Mock Stranger Real-CLI E2E & `$0` Sim-Lab Smoke Test

Before shipping any new CLI surface, onboarding flow, or release, verify the literal first-time-user ("stranger") workflow end-to-end via real subprocess invocations (zero mocked unit fixtures or pre-populated internal state) and run the built-in `$0` Digital-Twin Sim-Lab:

```sh
python3 -m pytest -q tests/test_stranger_cli_e2e.py
python3 framework/epic.py sim-lab --json
```

Confirm that fresh-repo setup, card lifecycle (`claim` / `verify` / `release` / `rewind`), worktree interop, `cns top --once --json`, `usage`, `recall`, `wake_on:` triggers, `bakeoff`, `check-pr --strict`, and external action/package ref resolution all pass cleanly against realistic user configs. *(Optional Tier-B pre-tag live smoke check: build a wheel via `python3 -m build` and run `cns sim-lab --json` from an isolated clean venv before pushing a release tag.)*

---

## Gate 4 — Complete Pre-Push Documentation, Assistant Knowledge & i18n Sync

All documentation, version manifests, architecture/comparison maps, handbooks, full-file Assistant Knowledge audit, and translations **MUST** be re-synced and committed **BEFORE** Gate 5/6 (pushing or tagging) — both for every release and for any post-audit feature add-on:

1. **Sync all version & packaging manifests to `X.Y.Z`:**
   - `framework/cns_version.py` (`CNS_VERSION`)
   - `swarmcns_pkg/__init__.py`
   - `pyproject.toml`
   - `server.json` (both top-level and package versions)
   - `plugins/antigravity-swarmcns/plugin.json`, `plugins/agent-plugin/plugin.json`, `plugins/claude-swarmcns/.claude-plugin/plugin.json`, `plugins/hermes-swarmcns/plugin.yaml`, `plugins/hermes-swarmcns/__init__.py`, `.claude-plugin/marketplace.json`, `.claude-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `examples/integrations/hermes-plugin-catalog-swarmcns.yaml`
   - Verify `scripts/install.py`, `scripts/install_global.py`, `scripts/install_plugin.py`, and `pyproject.toml` package all new runtime files cleanly.
2. **Sync canonical docs, handbooks, architecture, rules & Assistant Knowledge (`docs/DOCS_STYLE_GUIDE.md` — mechanically enforced by `scripts/check_cns_invariants.py`):**
   - **Architecture & Platform Map (mandatory — CI-ratcheted):** Audit and update **both** `docs/ARCHITECTURE.md` and `docs/PLATFORM_ARCHITECTURE_MAP.md` to the target `CNS_VERSION`. Every tracked `framework/eos_*.py` module MUST be documented in `docs/PLATFORM_ARCHITECTURE_MAP.md`, and every new capability cluster (control loops, governance gates, personas/teams/workflows/panels, MCP/CLI surfaces, Lean/TLA+ proofs) must be reflected cleanly.
   - **Handbooks & Runbooks (mandatory — CI-ratcheted):** Every major new user-facing capability cluster MUST have dedicated, runnable step-by-step handbook coverage under `docs/handbooks/` (either a new numbered handbook or a deep updated section), every `*_HANDBOOK.md`/`*_RUNBOOK.md` file MUST be listed in `docs/handbooks/README.md`, and the exact on-disk handbook count MUST match `docs/handbooks/README.md`, `README.md`, and `framework/CNS_ASSISTANT_KNOWLEDGE.md`.
   - `CHANGELOG.md` (`## X.Y.Z — YYYY-MM-DD`)
   - `README.md` (plain-English What's New linking to `CHANGELOG.md#<anchor>`, plus a concise **"Recent Releases"** continuity check confirming no prior dot releases since the last minor/major are missing from the front page; updated MCP tool counts, Formal Verification module/theorem counts, handbook/persona/team/workflow/skill/FAQ counts, and CLI Cheat Sheet)
   - `QUICKSTART.md`
   - `docs/VOCABULARY.md`, `docs/FAQ.md`, `docs/COMPARISON_MATRIX.md`, `SECURITY.md`, `modules/README.md`
   - `instructions/CNS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `instructions/GET_STARTED_PROMPT.md`, and bundled `cns-workflow/SKILL.md` copies
   - `framework/CNS_ASSISTANT_KNOWLEDGE.md` and `framework/cns_control.py`'s built-in `$0` local SwarmCNS Chat Assistant (+ `tests/test_cns_assistant.py`).
     - **Mandatory Full-File Assistant Knowledge & `$0` Chat Assistant Freshness Audit:** Do **NOT** merely append a new release section — audit *every* section of `framework/CNS_ASSISTANT_KNOWLEDGE.md` (File & Directory Map, `KNOWN_MODULES`, Dashboard `Modules ▾` dropdown, MCP tool list & profile counts, `DOC-01..DOC-N`, Lean 4 / TLA+ / Sim-Lab / Handbook / FAQ / i18n counts, and `framework/cns_control.py` `$0` Chat Assistant replies) so zero legacy numbers or stale module lists survive mid-file.
   - `specs/CNS_HOME.md`
   - **Consuming User Repositories:** Consuming projects using SwarmCNS should enforce their own repo-specific release runbook mechanically via `epic.py release-playbook init-playbook` + `epic.py release-playbook gate-check` (and optional `qa_gate.playbook_path`) so no human or agent release can bypass repo-specific documentation, verification, or sign-off steps.
3. **Sync all 14 front-door translation files (`docs/i18n/`):**
   - Refresh all 14 files (`README.<lang>.md` and `QUICKSTART.<lang>.md` for `zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) with exact canonical `<!-- cns-i18n-source-sha256: <sha256> -->` parity, zero broken anchors/links, zero BiDi characters, zero leaked internal IDs, and 100% parseable CLI fences before Gate 5/6.
4. **Record exact verified results in `docs/VERIFICATION.md`:** Include exact pytest counts, Lean 4 module/theorem counts, TLA+ state counts, AST ratchet status, live visual QA summary, and untested limits.

---

## Gate 5 — Full Local Verification Suite & Pre-Push Directives Check

Run every check locally (including the **full** parallel pytest suite — ~2–4 min on a multi-core workstation — so stale assertions never trigger extra CI round-trips) and require **exit `0`** (zero failures):

```sh
python3 -m pytest -q -n auto --dist worksteal
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
lake --dir formal/lean build
python3 scripts/run_tlc.py
python3 framework/epic.py check-rules --strict
python3 framework/epic.py check-privacy --strict
python3 framework/epic.py stale --strict
python3 framework/epic.py gc --shipped --dry-run --strict
python3 framework/epic.py doctor --no-global --strict
python3 framework/epic.py validate --strict --epic examples/EPIC_001_DEM
```

Immediately before pushing:
1. Run the **Pre-Push Last-Minute Directives Check:**
   ```sh
   python3 framework/epic.py board read --for coordinator --unread
   ```
2. Verify `git status`, `git ls-files` (zero secrets, zero local home paths, zero `internal/screenshots/` files), and `git log origin/main..HEAD --oneline` (confirming no unintended commits from concurrent sessions are swept in), and confirm no code, workflow, config, policy, or UI changes landed *after* the latest `epic.py verify`, Cross-Seam Bug Hunt, and Cold `@verifier` PASS receipt against final `HEAD` (otherwise re-verify and re-audit first).

---

## Gate 5B — Mandatory Local Live E2E & Real-Browser Verification (Hard Blocker Before Gate 6)

Unit tests and `--dry-run` checks are **NOT sufficient** to push or tag a release. Before executing **Gate 6 (`git push` / `git tag`)** for **any** release (including tiny hotfix patches), the coordinator MUST run the literal end-user workflow locally and verify every check passes cleanly:

1. **Literal `install.py --upgrade` Timing & Zero-Hang Check:**
   - Run `scripts/install.py --destination <disposable_multi_epic_repo> --upgrade` (e.g. a temporary copy of `examples/showcase-demo` or a multi-epic synthetic repo) and confirm it exits `0` promptly (`< 10s`), prints live progress (never sitting silent), runs the fast post-upgrade doctor check, and completes repo-scoped FinOps refresh cleanly.
2. **Literal Live CLI & FinOps Smoke Check:**
   - Exercise every CLI command or workflow touched in the release against a real repository (not only mocks/dry-runs), confirming expected output, repo-scoping isolation, and acceptable wall-clock latency.
3. **Literal Live `site serve` Real-Browser QA (Automated via Built-In Browser Subagent — Zero Human Clicks Required):**
   - Start `python3 framework/epic.py site serve --writable --port <ephemeral_port> --no-open` against the repository and inspect it directly in a real browser (`browser` subagent):
     - Confirm initial `GET /` loads cleanly (`< 5s`) with **zero flickering, blanking, or reload loops** observed over `>= 6s` with Auto-Refresh active.
     - Confirm **`0` browser console errors** and **`0` failed/aborted HTTP requests** (zero `4xx`, zero `5xx`, zero `net::ERR_ABORTED` on background polling).
     - Exercise every newly added or modified UI control/tab (e.g. Overview, FinOps tab + **Import IDE Costs** button, Settings) and **visually inspect** the captured screenshot(s) directly before proceeding.
   - Stop the temporary server cleanly and record the exact observed Gate 5B timings, console/network error counts (`0`/`0`), and inspected tabs in `docs/VERIFICATION.md`.
   - **Hard stop rule:** If *any* Gate 5B check hangs, flickers, fails, or logs console/network errors, **STOP — do NOT push or tag** until the root cause is fixed, regression-tested, and Gate 5B passes cleanly on the final commit.

---

## Gate 6 — Push, Green CI, Immutable Tag, Multi-Channel Release & Pinned Discussion

0. **Pre-Tag Publishing Prerequisites (Verify Before First `v2` / `cns` Tag):**
   - **PyPI OIDC Trusted Publisher:** Confirm PyPI Trusted Publisher is pre-registered for project `swarmcns` (`swarmcns/swarmcns`, workflow `publish-pypi.yml`, environment `pypi`) before creating the release tag.
   - **Official MCP Registry Auth:** For `server.json` `"name": "ai.swarmcns/swarmcns"`, confirm the Cloudflare DNS TXT record (`v=MCPv1; k=ed25519; p=<pub>`) is published on `swarmcns.ai` and GitHub Actions secret `MCP_DNS_PRIVATE_KEY` is configured (alternative: `io.github.swarmcns/swarmcns` uses zero-secret `github-oidc`).
1. **Push to `origin/main` (standalone command):**
   ```sh
   git push origin main
   ```
2. **Wait until ALL GitHub Actions CI workflows pass green** on the pushed SHA (`ci.yml`, `formal.yml`, etc. via `github-mcp-server` `actions_list` / `actions_get`).
3. **Create & push immutable annotated tag `vX.Y.Z` on the green SHA (triggers automated `.github/workflows/release.yml`):**
   ```sh
   git tag -a vX.Y.Z <green_sha> -m "SwarmCNS vX.Y.Z"
   git push origin vX.Y.Z
   ```
4. **Verify automated GitHub Release, floating `v2` tag, & Discussion `#8` (`release.yml`):**
   - Confirm `.github/workflows/release.yml` completes green, creates/updates the `vX.Y.Z` GitHub Release (marked Latest, plain-English highlights + `CHANGELOG.md#<anchor>` + `Sync Your Fork & Upgrade` block), updates the floating major `v2` tag, and posts/pins Discussion `#8` (`Announcements`).
   - Verify the floating `v2` tag resolves on origin:
     ```sh
     git ls-remote --tags origin refs/tags/v2
     ```
5. **Confirm automated PyPI & Official MCP Registry publishing succeeds:** Verify the release publish workflow uploads `swarmcns==X.Y.Z` to PyPI and registers `ai.swarmcns/swarmcns@X.Y.Z` on the Official MCP Registry.
6. **Verify Discussion `#8` Title, Pin Status & Community Catch-Up (`Announcements`):**
   - Confirm `.github/workflows/release.yml` posted the `vX.Y.Z` update (linking `https://github.com/swarmcns/swarmcns/releases/tag/vX.Y.Z` + `Sync Your Fork & Upgrade` block), refreshed the idempotent `<!-- cns-latest-release:start/end -->` summary block, **automatically updated the Discussion `#8` title to include `vX.Y.Z`** (requires repo secret `CNS_DISCUSSION_PAT` with `Discussions: Read and write` on `swarmcns/swarmcns`; never ask the maintainer whether to bump the title), and kept Discussion `#8` pinned (unpinning any superseded release thread).
   - Audit GitHub Discussions and Releases to verify every release since the previous announcement (including intermediate dot releases) is clearly represented, and check for any unanswered community Discussions or Issues.
7. **Update Community Tracker & Local Maintainer Workstation:**
   - Close every shipped release-gate card, completed epic (`status: complete`), and linked roadmap/strategy/inbox card immediately after tagging/publishing (zero file deletions):
     ```sh
     python3 framework/epic.py gc --shipped --apply
     ```
   - Update shipped items in the community feature-request tracker when applicable.
   - Refresh the local workstation and verify zero drift:
     ```sh
     python3 scripts/install_global.py --upgrade --upgrade-plugins
     python3 framework/epic.py doctor --strict
     ```
   - Remind the maintainer to restart any running local SwarmCNS Dashboard server so it serves the newly installed `vX.Y.Z` build.
8. **Publish Release Announcement to `https://updates.swarmcns.ai` (Standing Atom-Always / Email-Major-Only Policy):**
   - **Atom feed (`https://updates.swarmcns.ai/feed.atom`):** **ALWAYS** publish **every** release (major, minor, and patch `.` releases) via `POST https://updates.swarmcns.ai/admin/broadcast` using the local `0o600` admin token at `~/.cns/updates_admin_token.json` (never echoing the token in chat or committing it to Git).
   - **Subscriber email delivery:** **ALWAYS** send subscriber email blasts for **major** releases (`v2.0.0`, `v3.0.0`, etc.). For minor and patch (`.` ) releases, keep email blasts **optional / sparing** (Atom-only by default once supported by the worker; do not spam subscribers on every dot release).
