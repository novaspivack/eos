# 022_001_ONB — 4-Lens Crucible & Deep Technical Specification: `uvx/eos init` Repo X-Ray & Shareable `eos replay` Build Movies

> **Status:** Spec locked for Wave 1–3 execution (`EPIC_022_ONB`).
> **Backlog Provenance:** Derived from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-16.md` (`IDE-16` remains `status: deferred` in `specs/DEFERRED/EPIC_002_IDE/` until Project Owner promotes it).
> **Reference Policy:** Undecided open-core boundary options reference `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-08.md`.

---

## Executive Summary & Self-Assessment

- **Effort Estimate:** **`M`** (~2–3 weeks solo engineering; ~4–6 days across a 3-wave swarm with parallel UI/Formal/Docs tracks).
- **Feasibility Score:** **`8.5 / 10`** — High feasibility because EOS already owns the PyPI launcher (`eos_pkg/__init__.py`), atomic installers (`scripts/install*.py`), Subway Map & Gantt SVG renderers (`framework/site_assets/app.js`), fail-closed `export-public` filter (`framework/eos_site.py`), and privacy/hygiene gates (`framework/eos_privacy.py`). Main complexity lies in (a) safe backward-compatible `eos init` CLI disambiguation, (b) XSS-free zero-CDN HTML/SVG replay rendering from untrusted Git/card text, and (c) zero-PII anonymization of `.eos-board/` coordination events.
- **Virality Score:** **`9.0 / 10`** — Combines the two highest-leverage adoption loops in developer tools: **instant 10-second `uvx` zero-clone value** (see your own repo rendered as a live Subway Map from existing TODOs/roadmaps) and **exportable visual proof artifacts** (`eos replay` HTML time-lapse + SVG summary cards built for X, Show HN, Reddit, READMEs, and PRs).

---

## Pillar 1: What We Already Have (Grounded in Live Code)

Every existing subsystem below was inspected directly in the repository:

1. **PyPI Distribution & Zero-Trust Entrypoint (`eos` / `eos-mcp`):**
   - `pyproject.toml:51-53` already publishes console scripts `eos = "eos_pkg:main"` and `eos-mcp = "eos_pkg:main_mcp"` under `epic-operating-system` (`dependencies = ["PyYAML>=6.0"]`, `requires-python = ">=3.10"`, `pyproject.toml:6-42`), force-including `framework/` as `eos_pkg/_framework` and `modules/` as `eos_pkg/_modules` (`pyproject.toml:64-66`).
   - `eos_pkg/__init__.py:19-107` implements `resolve_framework_dir()`, `_blocked_import_paths()`, `_prepare_isolated_sys_path()`, and `main()` setting `EOS_TRUSTED_RUNTIME=1` and `EOS_PACKAGE_INSTALL=1` while blocking untrusted `.py` imports from `cwd` or `--repo`.
   - **Gap:** Running `uvx epic-operating-system init` today hits `framework/epic.py:9465-9470`, which requires `--id EPIC_... --title ...` for bootstrapping a single `_eos/` epic folder — there is **no repo-level 10-second onboarding flow**.

2. **Installers, Global Trusted Runtime & IDE Plugin Bundles:**
   - `scripts/install.py:76-260` provides `_atomic_copy_bytes()`, `_sync_modules()`, `enable_module_in_config()`, `install_starter_epic()` (`specs/EPIC_000_EOS`), and `EOS_MANIFEST.json` SHA-256 verification (`scripts/install.py:299-400`).
   - `scripts/install_global.py:135-180` installs read-only `0o444` files into `~/.eos/trusted/` and `~/.eos/bin/eos` with `OFFICIAL_MANIFEST.json`.
   - `scripts/install_plugin.py:34-180` already supports 4 targets (`antigravity`, `claude`, `cursor`, `codex`, plus `all --upgrade`) without clobbering `settings.json`, `CLAUDE.md`, `AGENTS.md`, `mcp.json`, or `config.toml`.
   - **Gap:** Onboarding currently requires cloning/locating the EOS repo and running multiple manual scripts (`install.py`, `install_global.py`, `install_plugin.py`, `doctor --fix-gitignore`), or pasting `instructions/DRY_RUN_PROMPT.md:1-68` / `instructions/GET_STARTED_PROMPT.md:1-63` into an agent chat. Note also `scripts/install.py` and `scripts/install_plugin.py` live under `scripts/`, NOT inside `eos_pkg/_framework/` (`pyproject.toml:64-66`), so `uvx` wheel execution cannot call `scripts/install.py` directly unless shared onboarding/install helpers live inside `framework/`.

3. **Subway Map, Gantt Timeline & Public Export Pipeline:**
   - `framework/streams.py:1842-1845,2476-2580` computes non-fabricated timestamps (`claimed_at`, `started_at`, `completed_at`, `updated_at`) and DAG `progress_map` nodes/edges.
   - `framework/site_assets/app.js:5683-5814` (`buildSubwayMapSvgString`) and `app.js:5983-6188` (Gantt SVG renderer) already render interactive SVG Subway Maps and Gantt timelines with zero external dependencies.
   - `framework/eos_site.py:474-505` (`evaluate_public_export_filter`), `eos_site.py:576-597` (`check_public_secret_hygiene`), `eos_site.py:720-981` (`export_public_progress`), and `formal/lean/EOSFormal/PublicExportFilterMatrix.lean:1-314` already implement and formally verify (`decide`, 216 finite states) fail-closed stripping of `private` / `ops` streams, `ops_pii`, `repo_root`, `board`, `owner_inbox`, and `ops` module artifacts.
   - `framework/site_assets/embed.html:1-51` enforces strict CSP (`default-src 'none'`).
   - **Gap:** `export-public` exports a **static point-in-time** `public-status.json` + `eos-widget.js`; there is no event-timeline compiler (`Git log` + `## History` + anonymized `.eos-board/` metrics + `verify-*.log` receipts), no single-file animated playback HTML, no standalone SVG summary card generator, and no Dashboard Replay UI.

4. **Rule Linting, Privacy Guardrails & Doctor Checks:**
   - `framework/eos_rules_lint.py:25-135` enforces `ALWAYS_ON_BUDGET_WARN_CHARS = 12_000` and rules `RL-01`..`RL-07` (`check-rules --strict`).
   - `framework/eos_privacy.py:106-134` (`evaluate_card_privacy_gate`) prevents private/sensitive cards from landing in tracked paths.
   - `framework/eos_doctor.py:49-56,549-1127` checks `DOC-01`..`DOC-12` including `.gitignore` entries (`REQUIRED_GITIGNORE_ENTRIES`), rule files, manifests, worktrees, and privacy.
   - `framework/eos_board.py:68-98,6877` persists `.eos-board/` files (`presence.json`, `messages.jsonl`, `reservations.json`, `control.json`, `moderation.json`, `invites.json`) with `MAX_BOARD_MESSAGES = 500` and `archive_board()`.
   - `scripts/check_eos_invariants.py:1-1590` enforces zero external deps, AST dangerous-API bans, HTTP CSRF/host gates, zero external CDN URLs, no `innerHTML` in `eos-widget.js`/`embed.html`, secret/home-path hygiene, and Lean table sync.

---

## Pillar 2: What It Would Take to Build It (Files, Tech Stack, Effort & Landmines)

### 2.1 Exact Files to Create & Modify

| Action | Path | Purpose |
| :--- | :--- | :--- |
| **Create** | `framework/eos_clients.py` | Shared canonical `CLIENT_DETECTION_SPECS` + reversible `apply_marker_rule()` inside `framework/` (bundled in PyPI wheel and imported by both `eos_init.py` and `scripts/install_plugin.py`). |
| **Create** | `framework/eos_init.py` | Repo X-Ray scanner (`TODO`/`FIXME`, roadmaps, IDE detection via `eos_clients.py`), `evaluate_init_target_gate()`, self-contained `eos/` copier from active runtime (`resolve_framework_dir()` + `resolve_instructions_dir()`), `--dry-run` trial clone orchestrator, non-TTY guardrails. |
| **Create** | `framework/eos_replay.py` | Timeline event compiler (`git log`, card `## History`, `verify-*.log` receipts, anonymized board/control counters, opt-in cost totals), `evaluate_replay_export_filter()`, `check_public_secret_hygiene()` integration, single-file zero-CDN HTML compiler, standalone SVG summary card renderer (`--svg-out`). |
| **Create** | `framework/site_assets/replay.html` | Self-contained zero-CDN replay player template (strict CSP, DOM `createElement`/`textContent`/`createElementNS` SVG builder, play/pause/scrub `1x`/`4x`/`10x`, Subway Map + Gantt playback, light/dark toggle). |
| **Modify** | `framework/epic.py` | Disambiguate `eos init` (repo onboarding when `--id`/`--title` absent; legacy `init_epic` when `--id` present + `init-epic` alias; `onboard`/`xray` aliases) and add `eos replay` CLI subcommand (`--epic`, `--all`, `--out`, `--svg-out`, `--format`, `--include-cost`, `--dry-run`, `--json`). |
| **Modify** | `eos_pkg/__init__.py`, `pyproject.toml` | Force-include `"instructions" = "eos_pkg/_instructions"` in `pyproject.toml`, expose `resolve_framework_dir()` and `resolve_instructions_dir()` cleanly in `eos_pkg`, and never write ephemeral `uvx` cache paths into generated repo configs. |
| **Modify** | `framework/eos_doctor.py` | Add `DOC-14` (reserved cleanly after `DOC-13`=`021_PRF`): detect corrupted/unclosed `<!-- eos:start -->` markers, stale `uvx`/ephemeral virtualenv `tool_path` in `eos_repo_config.yaml`, and stale unrefreshed `eos/` installs. |
| **Modify** | `scripts/install.py` | Reuse shared marker/config helpers or keep `install.py` aligned with `framework/eos_init.py` so `install.py` and `uvx eos init` write identical `EOS_MANIFEST.json` checksums. |
| **Modify** | `framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/{app.js,index.html,styles.css,i18n/*.json}` | Add Dashboard Replay modal & `Export Replay` / `Export Summary SVG` actions (`GET /api/replay/download` for read-only browser downloads preserving `check_eos_site_post_gates`; `POST /api/replay/export` strictly gated by `_check_host` + `_check_csrf` + `ctx.writable` for disk writes), localized across all 14 locales in `locales.json` (including RTL `ar`, `he`). |
| **Create/Modify** | `scripts/export_eos_tables_to_lean.py`, `formal/lean/EOSFormal/{InitSafetyGateMatrix,ReplayExportFilterMatrix}.lean`, `formal/lean/EOSFormal.lean` | Export `evaluate_init_target_gate()` and `evaluate_replay_export_filter()` to Lean 4 (`0 sorry`, `0 axiom`, `decide`). |
| **Modify** | `scripts/check_eos_invariants.py` | Extend AST/asset ratchets to enforce zero CDN URLs, strict CSP, and zero `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write` in `framework/site_assets/replay.html` + `framework/eos_replay.py`, plus HTTP gate coverage on any new `/api/replay*` route. |
| **Create** | `tests/test_eos_init_v150.py`, `tests/test_eos_replay_v150.py`, `tests/test_dashboard_onb_v150.py`, `tests/test_onb_chaos_fuzz.py` | Unit, integration, XSS/SVG injection, secret/path leak, RTL/14-locale i18n, and seeded chaos fuzz suites. |
| **Modify** | `README.md`, `QUICKSTART.md`, `instructions/{DRY_RUN_PROMPT,GET_STARTED_PROMPT}.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `docs/handbooks/`, `docs/i18n/*.md`, `tests/test_readme_and_quickstart.py`, `docs/VERIFICATION.md` | Document `uvx epic-operating-system init` and `eos replay`, sync all 7 front-door translations, update Assistant Knowledge, and record verification. |

### 2.2 Zero-Dependency Feasibility & Effort

- **Pure Python 3.10+ stdlib + `PyYAML`:** 100% feasible. HTML/SVG generation uses pure Python strings + `_safe_json_for_script()` + inline SVG DOM rendering (zero headless Chromium, Playwright, Puppeteer, Cairo, or ffmpeg dependencies).
- **Effort Estimate:** **`M`** — Wave 1 (`S1-01`..`S1-03`): ~2–3 days; Wave 2 (`S2-01`..`S2-02`): ~1.5–2 days; Wave 3 (`S3-01`..`S3-02`): ~1 day.

---

## Pillar 3: 4-Lens Crucible Analysis & Concrete Architecture

### 3.1 Lens 1 — Architecture & Systems

1. **CLI Disambiguation (`eos init` vs. Legacy `epic.py init --id ...`):**
   - Existing callers (`scripts/install.py:183`, CI, user repos) invoke `epic.py init --id EPIC_001_FOO --title "..."`.
   - **Design:** Make `--id` and `--title` *optional* on `sub.add_parser("init")` (`framework/epic.py:9465-9469`). Dispatch deterministically:
     - If `--id` or `--title` is provided -> route to legacy `init_epic()` (require both `--id` and `--title`, preserving exact existing error messages and exit codes!).
     - If neither `--id` nor `--title` is provided -> route to `eos_init.run_repo_init(args)`.
     - Also register explicit unambiguous aliases: `epic.py init-epic` (always epic bootstrap) and `epic.py onboard` / `epic.py xray` (always repo X-Ray onboarding).

2. **Solving the `uvx` Ephemeral Virtualenv Landmine:**
   - When a user runs `uvx epic-operating-system init`, `sys.executable` and `eos_pkg.__file__` live inside an ephemeral uv cache directory (e.g., `~/.cache/uv/archive-v0/...`) that `uv` may garbage-collect later.
   - **Invariant:** `eos_init.py` MUST resolve source assets from `Path(__file__).resolve().parent` (`eos_pkg/_framework` when running from wheel, or repo `framework/` when running from a checkout) and copy `eos/` into `<target_repo>/eos/` with a valid `EOS_MANIFEST.json`, setting `tool_path: eos/epic.py` in `eos/eos_repo_config.yaml` (or `~/.eos/bin/eos` if global install is explicitly selected). **Never** write `sys.executable`, `sys.argv[0]`, or any cache/venv path into `eos_repo_config.yaml`, `AGENTS.md`, or `.mcp.json`.

3. **4-Phase `eos init` Execution Pipeline (Pure State Machine):**
   - **Phase 1 (Read-Only X-Ray):**
     - Verify target directory (git repo check via `git rev-parse --show-toplevel`, handling linked worktrees via `--git-common-dir`; if not a git repo, require `--allow-non-git` or offer `git init` in interactive TTY).
     - Detect installed coding IDEs/agents using read-only path checks (never creating directories for unused IDEs):
       - Antigravity (`~/.gemini/config` or `.gemini/`), Claude Code (`~/.claude` or `CLAUDE.md`), Cursor (`~/.cursor` or `.cursor/`), Codex (`~/.codex` or `AGENTS.md`), OpenCode (`~/.config/opencode` or `opencode.json`), Cline/Roo (`.clinerules` or `.roo/`), Windsurf (`~/.codeium/windsurf` or `.windsurfrules`), Devin (`.devin/` or Devin config).
     - Scan repo metadata (`README.md`, `ROADMAP.md`, `TODO.md`, `pyproject.toml`/`package.json`/`Cargo.toml`/`go.mod`) and optionally bounded `TODO`/`FIXME` comments (`--scan-todos`, skipping `_SCAN_SKIP_DIRS`, `.gitignore` patterns via `git check-ignore`, binaries >256 KiB, max 200 files / max 25 candidate items).
     - Run `eos_rules_lint` read-only (`check-rules`) to surface conflicts upfront.
   - **Phase 2 (Plan / `--dry-run` Mode):**
     - `--dry-run`: prints exact file diff plan + detected IDEs + X-Ray epic preview + rule-lint findings without touching the target repo (or with `--trial`, creates `../<repo>-eos-trial` sibling clone matching `DRY_RUN_PROMPT.md` with `push_policy: no_push`).
     - **Non-TTY Safety:** If `not sys.stdin.isatty()` and neither `--yes` nor `--dry-run` is passed, exit non-zero (`exit 2`) with clear instructions (`Pass --dry-run to preview or --yes to apply non-interactively`) — never hang on `input()` in CI/scripts.
   - **Phase 3 (Atomic Reversible Apply):**
     - Copy `eos/` framework files atomically (`_atomic.atomic_write_text`), write `EOS_MANIFEST.json`, add `REQUIRED_GITIGNORE_ENTRIES` (`eos_doctor.py:49-56`), create `eos/eos_repo_config.yaml` (`repo_id`, `tool_path: eos/epic.py`, `approval_authority`).
     - Wrap concise EOS pointer block inside `<!-- eos:start --> ... <!-- eos:end -->` in detected repo rule files (`AGENTS.md`, `CLAUDE.md`), and write standalone `.cursor/rules/eos.mdc` (only if Cursor detected). Run `eos_rules_lint` in-memory on the resulting text *before* committing the write so marker blocks never introduce `RL-01`..`RL-07` violations or exceed `ALWAYS_ON_BUDGET_WARN_CHARS` (12,000 chars) without warning.
     - Scaffold `specs/EOS_HOME.md` + starter epic (`specs/EPIC_001_<XXX>` from X-Ray candidates or `specs/EPIC_000_EOS`), passing all candidate items through `eos_privacy.evaluate_card_privacy_gate()`.
   - **Phase 4 (Verify & Launch):**
     - Run `checkpoint` + `validate --strict` + `check-rules --strict`.
     - Unless `--no-open` (auto-set in non-TTY / `CI` / `SSH_CONNECTION`), launch `eos_site.serve_site(..., open_browser=True)` on `127.0.0.1:8765` (fallback ephemeral free port if `8765` busy).

4. **`eos replay` Event-Timeline Compiler (`framework/eos_replay.py`):**
   - Merges four ordered sources into normalized `ReplayEvent` records (`{seq, ts_utc, kind, epic_id, card_uid, stage, actor, title_sanitized, receipt_sha256, meta}`):
     1. **Card `## History` transitions:** Parsed from `_eos/work/*.md` (`status X -> Y`, `agent ... assigned`, `verified via ...`, `reclaimed`, `retry_loop`).
     2. **Git commit milestones:** `git log --format=%H%x1f%aI%x1f%s --date=iso-strict` (strictly omitting `%ae` author email and `%an` raw author name!). Matches card IDs (`S1-01`) or epic IDs in commit subjects.
     3. **Verification receipts:** `evidence/verify-*.log` + card `evidence_hashes` (status PASS/FAIL, exit code, duration, truncated `sha256` prefix).
     4. **Anonymized coordination counters:** Aggregate counts & event-kind pulses from `.eos-board/messages.jsonl` / `control.json` (`collision_prevented`, `retry_loop_caught`, `board_pause`, `board_resume`) — strictly **never** exporting raw message bodies, moderation queues, invites, reservations, or un-sanitized handles.
   - **Opt-in Cost Totals (`--include-cost`, default `False`):** Adds aggregate token/USD counters per public card/epic from `usage_ledger.json` / `EPIC_023_TOP` telemetry when explicitly requested.
   - **Standalone SVG Summary Card (`--svg-out`):** Renders a crisp 1200x630 (OpenGraph / social-share friendly) vector SVG card with: repo title, epic title, completion progress bar, cards done / total, active/participating sanitized agent badges, collisions prevented, retry loops halted, verified SHA-256 receipt count, wall duration, and optional cost total. Zero external fonts (system UI sans/mono stack), dark & light CSS variables or `--theme light|dark`.

### 3.2 Lens 2 — Red-Team Security & Invariants (Strictly Defensive)

| Attack / Failure Mode | Severity | Mitigation | Formal / CI Ratchet |
| :--- | :--- | :--- | :--- |
| **1. Stored XSS / SVG `<script>` Injection in `eos replay` HTML** (malicious Git commit subject, card title, or TODO comment containing `</script>`, `<svg onload=...>`, `javascript:`) | **Critical** | Use `_safe_json_for_script()` (escaping `<`, `>`, `&`, U+2028, U+2029) for embedded JSON; render all replay DOM & SVG nodes strictly via `document.createElement`, `document.createElementNS`, and `.textContent` / `.setAttribute` (never `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, or `eval`); enforce strict CSP `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:;">`. | `scripts/check_eos_invariants.py` AST/regex ratchet banning `innerHTML`/CDN URLs in `framework/site_assets/replay.html` & `framework/eos_replay.py`; `tests/test_eos_replay_v150.py` XSS payload round-trip tests. |
| **2. Private Stream / `.eos-board/` / Local Path / Email Leak into `eos replay`** | **High** | Enforce `evaluate_replay_export_filter()` (mirroring `PublicExportFilterMatrix.lean`): unconditionally strip `private` streams, `ops` streams/modules, `board_raw`, `owner_inbox`, `repo_root`, `unredacted_diff`, and `local_usage_raw`. Strip `%ae`/`%an` from `git log`, sanitize actors via `_sanitize_public_actor()`, and fail closed via `check_public_secret_hygiene(payload, repo_root=...)` before writing HTML or SVG. | `formal/lean/EOSFormal/ReplayExportFilterMatrix.lean` (`decide`, `0 sorry`); `tests/test_onb_chaos_fuzz.py` leak-injection fuzz tests. |
| **3. Secret Leak via Repo X-Ray `--scan-todos`** (a `// TODO: remove test key sk-...` in source code copied into Git-tracked `_eos/work/*.md` card!) | **High** | Run `_PUBLIC_HYGIENE_PATTERNS` + `eos_privacy.evaluate_card_privacy_gate()` on every scanned TODO line; redact matched secret spans (`[REDACTED]`) before preview or card synthesis, truncate to 120 chars, skip `.env*` / keyfiles / `.gitignore`d files unconditionally, and classify security-flagged matches through `eos_privacy`. | Unit + chaos tests in `tests/test_eos_init_v150.py` & `tests/test_onb_chaos_fuzz.py`. |
| **4. Symlink Traversal / Arbitrary File Overwrite during `eos init` Marker Patching** | **High** | Refuse symlinks (`is_symlink()`), verify resolved path containment inside `repo_root`, validate marker pairing (at most one `<!-- eos:start -->` paired with one `<!-- eos:end -->` in order; fail closed on malformed markers rather than truncating user text), and write atomically via `_atomic.atomic_write_text()`. | `formal/lean/EOSFormal/InitSafetyGateMatrix.lean` (`decide`, `0 sorry`) + symlink/malformed-marker tests. |
| **5. `uvx` Ephemeral Cache Path Written to Repo Config or `.mcp.json`** | **Medium** | `tool_path` hardcoded to `eos/epic.py` (repo-local) or validated `~/.eos/bin/eos`; `DOC-13` in `framework/eos_doctor.py` flags any `tool_path` containing `/cache/`, `/tmp/`, `/uv/`, or `/pipx/`. | `DOC-13` doctor check + `tests/test_onb_cli_integration_v150.py`. |
| **6. Non-TTY Hang / Unintended Mutating `eos init` in CI** | **Medium** | Detect `sys.stdin.isatty()`; fail closed (`exit 2`) if interactive choices needed without `--yes` or `--dry-run`. | Non-TTY subprocess tests in `tests/test_eos_init_v150.py`. |

### 3.3 Lens 3 — Developer UX & Virality

- **10-Second Interactive Flow:**
  1. `uvx epic-operating-system init --dry-run` (instant zero-mutation repo X-Ray in ~2–4s): prints detected IDEs (`Found: Cursor, Claude Code`), discovered roadmap/TODO items (`Found 7 actionable TODOs across src/`), rule-lint status (`0 conflicts`), and exact proposed file list.
  2. `uvx epic-operating-system init` (or `--yes --open`): installs `eos/`, wires reversible markers, creates starter Subway Map epic, opens `http://127.0.0.1:8765` directly to the live Subway Map.
  3. **Zero-Friction Undo:** `uvx epic-operating-system init --uninstall` (or `git revert` on the single init commit) cleanly strips `<!-- eos:start --> ... <!-- eos:end -->` blocks and restores untouched user prose.
- **Dashboard Replay UX (14 Languages + RTL):**
  - Add an **"Export Replay"** button on the Subway Map / Gantt toolbar opening a localized Replay Export modal: scope selector (`All public epics` vs. single epic), options (`Include Gantt track`, `Generate SVG summary card`, optional `Include recorded cost` when `usage_ledger.json` exists), and instant **Download HTML Movie** + **Download SVG Summary Card**.
  - All new UI labels, tooltips, and modal states added to all 14 files in `framework/site_assets/i18n/*.json` with logical CSS (`margin-inline-start`, `inset-inline-end`) for `ar` and `he` RTL safety.

### 3.4 Lens 4 — Go-To-Market & Distribution

- **Release Track Alignment (Post-`EPIC_020_GRD`):** `EPIC_020_GRD` ships independently as `v1.3.1`. `EPIC_022_ONB` ships in a subsequent release (`v1.4.0` or `v1.5.0`, exact bundling TBD by Project Owner).
- **Primary Viral Loop:** Maximize broad developer adoption first (PyPI `uvx`, GitHub README, Show HN, X, Reddit). Secondary integration with Cognition Devin and cloud agents via shared replay & onboarding recipes.

### 3.5 Resolved Cross-Lens Tensions

1. **`.eos-board/` events vs. `PublicExportFilterMatrix.lean` (`board_always_stripped`):**
   - *Tension:* `IDE-16` wants `.eos-board/` coordination highlights (collisions prevented, retry loops caught, pauses) in `eos replay`, while `PublicExportFilterMatrix.lean:287-291` proves `board_always_stripped`.
   - *Resolution:* Raw `.eos-board/` payloads (`board_raw`: messages, authors, moderation, invites) remain unconditionally stripped. `eos replay` compiles **anonymized coordination telemetry events** (`ReplayEventKind.coord_counter`: event type + UTC timestamp + public card UID, zero text/handles/PII) gated by a dedicated formal matrix `ReplayExportFilterMatrix.lean`.
2. **X-Ray TODO Scanning Speed vs. Noise/Secrets:**
   - *Tension:* Scanning a 50k-file monorepo for `TODO`s breaks the "10-second" budget and risks pulling secrets into tracked cards.
   - *Resolution:* Cap scan at 200 tracked source files (`git ls-files` first, prioritized by root README/ROADMAP/TODO docs and top-level `src/`), skip binaries/vendor dirs, redact secrets via `_PUBLIC_HYGIENE_PATTERNS`, and make deep code-TODO import opt-in (`--scan-todos`) or previewed in `--dry-run` before card creation.

---

## Pillar 4: How We'd Release It & Undecided Commercial Boundary (`IDE-08`)

1. **Package & CLI Distribution:**
   - **PyPI (`uvx epic-operating-system init` / `pipx run epic-operating-system init`):** Zero-install discovery path. `pyproject.toml` already bundles `framework` -> `eos_pkg/_framework`; we ensure `eos_pkg` exposes `eos init` and `eos replay` cleanly with zero extra runtime dependencies.
   - **Upgrades (`scripts/install.py --upgrade` & `eos doctor`):** Existing EOS repos get `framework/eos_init.py`, `framework/eos_replay.py`, `framework/site_assets/replay.html`, and `DOC-13` marker/tool_path checks cleanly on `--upgrade`.
   - **Homebrew / pipx friendliness:** Pure-stdlib + PyYAML wheel builds cleanly for `pipx`, `uv tool install`, and future Homebrew formula wrapping `pip` virtualenv.

2. **Release-Bundling Options (Post-`EPIC_020_GRD`):**
   - Remember `EPIC_020_GRD` ships separately (`v1.3.1`). `EPIC_022_ONB` targets a subsequent release (`v1.4.0` / `v1.5.0` / phased waves):
     - **Option A — Viral Pair (`v1.4.0` = `EPIC_022_ONB` + `EPIC_021_PRF`):** Pairs 10-second `uvx` onboarding + shareable `eos replay` movies with `Verified by EOS` GitHub PR Proof Packets. Strongest narrative for Show HN / GitHub adoption ("try in 10s, prove in every PR").
     - **Option B — Full Platform Wave (`v1.4.0`/`v1.5.0` = `EPIC_021_PRF` + `EPIC_022_ONB` + `EPIC_023_TOP` + `EPIC_024_WKT`):** Combines onboarding, replays, proof packets, `eos top` FinOps, and native worktrees into one landmark release. Higher coordination surface, longer time-to-ship.
     - **Option C — Phased Releases (`v1.4.0` `EPIC_022_ONB` standalone -> `v1.4.1`/`v1.5.0` `EPIC_021_PRF` + `EPIC_023_TOP`):** Fastest time to ship the `uvx` onboarding hook, then layers PR Proof Packets and FinOps on top.

3. **AGPL-3.0 Open-Source vs. Commercial Edition (`IDE-08`) Boundary Options (EXPLICITLY UNDECIDED):**
   > **Status: Undecided.** Per `IDE-08.md:25-31`, no commercial boundary has been locked by the Project Owner. Below are the candidate options and tradeoffs:
   - **Option 1 — Full Local Virality Open Source (Recommended):** Keep `uvx eos init`, repo X-Ray, single-file `eos replay` HTML/SVG export, and single-repo Dashboard Replay modal **100% AGPL-3.0 free & open source**. Reserve **hosted shareable replay galleries (`replay.eos...` permalinks), multi-repo org-wide onboarding rollouts, and enterprise compliance replay archives** for the Commercial/Enterprise Edition (`IDE-08`).
     - *Pros:* Zero friction for Show HN / OSS adoption; developers freely embed SVG cards and HTML replays in public repos (each carrying subtle `"Built with EOS"` attribution). AGPL-3.0 still blocks SaaS competitors from white-labeling hosted EOS dashboards.
     - *Cons:* No direct revenue from solo local replay generation.
   - **Option 2 — Commercial Pro Features Inside Replay/Onboarding:** Gate advanced replay features (e.g., multi-epic portfolio time-lapse stitching, custom enterprise branding/white-label SVG themes, or bulk org-repo X-Ray) under Commercial Edition while keeping single-epic CLI `eos init` & `eos replay` AGPL-3.0 free.
     - *Pros:* Clearer upsell trigger for multi-repo engineering teams.
     - *Cons:* Adds licensing/entitlement complexity to local CLI and risks friction if developers feel "nagged" during viral sharing.

---

## Pillar 5: How We Get People to Use It & Integrate It

1. **The 10-Second Terminal-to-Subway-Map Aha Moment:**
   - Put one copy-pasteable command at the very top of `README.md`, `QUICKSTART.md`, and release announcements:
     `uvx epic-operating-system init --dry-run`
   - In under 10 seconds, without cloning EOS or modifying a single file, the developer sees their real repository's detected AI IDEs, roadmap items, and rule-conflict audit — and with one confirmation opens a live local Subway Map of their own codebase.
2. **Self-Propagating Viral Loop via `eos replay` Artifacts:**
   - Every completed epic produces a 1-click **HTML time-lapse movie** and **SVG summary card** (`eos replay --epic ... --svg-out ...`) showing concrete, verifiable engineering proof: cards shipped, parallel agents coordinated, collisions prevented, retry loops caught, and SHA-256 verification receipts.
   - Developers embed the SVG card in **GitHub `README.md`**, **Release Notes**, and **PR descriptions** (`EPIC_021_PRF` Proof Packets), and post 10x animated build replays on **X, Reddit (`r/LocalLLaMA`, `r/ClaudeAI`, `r/programming`), and Show HN** — turning every real EOS sprint into organic distribution.
3. **Zero-Regret Adoption & Cloud-Agent Secondary Funnel:**
   - Marker-wrapped rules (`<!-- eos:start --> ... <!-- eos:end -->`) + `--dry-run` trial clone + `--uninstall` eliminate the #1 fear of adopting agent frameworks ("will this clobber my `CLAUDE.md` / `AGENTS.md`?").
   - Secondary cloud-agent loop: `examples/integrations/` recipes show how CI/Cognition Devin runs can auto-emit an `eos replay` artifact on epic completion for async human review.

---

## Formal Verification & Test Plan

1. **Lean 4 Finite Decision Matrices (`lake --dir formal/lean build`, `0 sorry`, `0 axiom`):**
   - `InitSafetyGateMatrix.lean`: `evaluate_init_target_gate(target_is_git, target_is_symlink, marker_state, is_tty, mode)` -> `allow_apply | dry_run_only | refuse_symlink | refuse_malformed_markers | refuse_non_tty_without_yes` (proving symlinks, malformed markers, and unflagged non-TTY invocations fail closed).
   - `ReplayExportFilterMatrix.lean`: `evaluate_replay_export_filter(stream_vis, event_class, module_type, include_cost)` -> `include_event | strip_event` (proving private/ops streams, `board_raw`, `owner_inbox`, `repo_root`, `unredacted_diff`, `ops_pii`, and `ops` module artifacts are unconditionally stripped, and `cost_summary` is stripped unless explicitly opted in).
2. **AST & Asset Ratchets (`scripts/check_eos_invariants.py`):**
   - Extend static checks to `framework/site_assets/replay.html` and `framework/eos_replay.py` (zero CDN URLs, strict CSP meta tag, zero `innerHTML` / `outerHTML` / `insertAdjacentHTML` / `document.write` / `eval`), and verify any new `/api/replay*` route in `framework/eos_site.py`.
3. **Test Suites:**
   - `tests/test_eos_init_v150.py`: empty repo, existing `AGENTS.md`/`CLAUDE.md` byte-preservation, `--dry-run` zero-mutation, `--uninstall` exact restoration, non-TTY exit 2, symlink refusal, `uvx` cache path isolation, `--scan-todos` secret redaction, legacy `init --id ... --title ...` compatibility.
   - `tests/test_eos_replay_v150.py`: timeline merge determinism, SVG summary card validity, XSS payload neutralization (`</script>`, `<svg onload=...>`), strict private/ops/email/local-path stripping, zero-CDN CSP verification.
   - `tests/test_dashboard_onb_v150.py` + `tests/test_i18n_v110.py`: Dashboard replay modal & 14-locale + RTL parity.
   - `tests/test_onb_chaos_fuzz.py`: seeded randomized fuzzing over malformed markers, adversarial commit/card strings, and secret-bearing TODOs.
