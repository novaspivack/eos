# 022_000_ONB — Master Orchestration: 10-Second Onboarding (`uvx/eos init` Repo X-Ray) & Shareable `eos replay` Animated Build Movies

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate checkboxes or live status here).
>
> **Backlog Provenance:** Derived from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-16.md`. Note that `IDE-16` remains `status: deferred` in `specs/DEFERRED/EPIC_002_IDE/` until Project Owner promotes it; cards in this epic intentionally omit `promoted_from:` until that promotion occurs.

## Charter & North Star

Turn first-time discovery of **EOS (Epic Operating System)** into a **10-second terminal-to-Subway-Map aha moment**, and turn every completed multi-agent sprint into a **verifiable, zero-CDN, shareable animated build movie & summary card**:

1. **`uvx epic-operating-system init` / `eos init` (10-Second Repo X-Ray & Reversible Onboarding):**
   - Auto-detect installed coding tools/IDEs (`Antigravity`, `Claude Code`, `Cursor`, `Codex`, `OpenCode`, `Cline/Roo`, `Windsurf`, `Devin`),
   - Safely install repo-local `eos/` (or wire `~/.eos/bin/eos`), wrap pointer rules inside reversible `<!-- eos:start --> ... <!-- eos:end -->` markers without clobbering existing `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/`,
   - Optionally scan existing `TODO` / `FIXME` markers, roadmaps, and local issue exports into a starter Subway Map epic (with strict secret/PII redaction and zero unapproved mutations), and
   - Launch the local loopback Dashboard (`--open` in interactive TTY) in under 10 seconds, while preserving 100% backward compatibility with `epic.py init --id EPIC_... --title ...`.
2. **`eos replay` (Shareable Zero-CDN Time-Lapse Build Movies & SVG Summary Cards):**
   - Compile Git commit history, card `## History` timestamps, anonymized coordination counters (collisions prevented, retry loops caught, pauses — never raw `.eos-board/` message text or handles), and `verify-*.log` SHA-256 receipts into:
     - A **single-file, zero-CDN, XSS-safe interactive HTML time-lapse** (`1x`/`4x`/`10x` scrub, play/pause, Subway Map + Gantt playback, light/dark toggle), and
     - A **crisp standalone SVG summary card** (`--svg-out`) ready for X, Reddit, Show HN, GitHub READMEs, and Release Changelogs,
   - Enforcing fail-closed allowlist filtering (`check_public_secret_hygiene()` + `PublicExportFilterMatrix.lean` / `ReplayExportFilterMatrix.lean`) so replays never leak private streams, `ops` PII, local filesystem paths, raw dirty diffs, or `.eos-local/` secrets.

---

## 5-Pillar Executive Synthesis

| Pillar | Synthesis |
| :--- | :--- |
| **1. What We Already Have** | PyPI package entrypoints (`pyproject.toml:51-53`, `eos_pkg/__init__.py:72-107` with zero-trust `sys.path` isolation), atomic installer & upgrade scripts (`scripts/install.py:76-260`, `scripts/install_global.py:135-180`, `scripts/install_plugin.py:143-180`), human-gated onboarding playbooks (`instructions/DRY_RUN_PROMPT.md:1-68`, `instructions/GET_STARTED_PROMPT.md:1-63`), Dashboard Subway Map & Gantt SVG renderers (`framework/site_assets/app.js:5683-6188`), fail-closed `export-public` filter (`framework/eos_site.py:474-505,720-981`), privacy guardrails (`framework/eos_privacy.py:106-134`), `PublicExportFilterMatrix.lean:1-314`, and AST/hygiene ratchets (`scripts/check_eos_invariants.py:1-1590`). **Core gaps:** no CLI `eos init` repo-level onboarding command (current `init` in `framework/epic.py:9465-9470` requires `--id`), no automated reversible `<!-- eos:start -->` marker patcher, no repo X-Ray TODO/roadmap importer, no time-lapse event compiler, and no single-file replay HTML/SVG exporter or Dashboard Replay modal. |
| **2. What It Would Take to Build It** | **Effort: `M` (2–3 weeks solo / 4–6 days across 3 parallel swarm waves).** Pure Python 3.10+ stdlib + `PyYAML` (zero new runtime dependencies, zero Node/Playwright/ffmpeg). New core modules `framework/eos_init.py` and `framework/eos_replay.py`, zero-CDN `framework/site_assets/replay.html` template, thin wiring in `framework/epic.py`, `framework/eos_site.py`, `framework/eos_control.py`, `framework/eos_doctor.py` (`DOC-13`), `scripts/install.py`, 14-locale RTL-safe i18n keys, 2 new zero-`sorry` Lean 4 proof modules (`InitSafetyGateMatrix.lean`, `ReplayExportFilterMatrix.lean`), AST/XSS ratchets in `scripts/check_eos_invariants.py`, and unit + chaos fuzz tests. |
| **3. How We'd Make It Work** | Disambiguate `eos init` (repo X-Ray when `--id`/`--title` omitted) vs. `epic.py init --id ...` (epic bootstrap) without breaking legacy callers. Prevent `uvx` ephemeral virtualenv path leaks (`tool_path` always points to repo `eos/epic.py` or `~/.eos/bin/eos`, never `/tmp`/uvx cache). Wrap rules atomically inside `<!-- eos:start --> ... <!-- eos:end -->` with `check-rules --strict` pre-flight. Compile replays from allowlisted public events only (`ReplayEventKind`), rendering via DOM `createElement`/`textContent`/`createElementNS` (zero `innerHTML`, strict CSP, `_safe_json_for_script`), verified by `check_public_secret_hygiene()`. |
| **4. How We'd Release It** | Ships **after `EPIC_020_GRD`** (which ships separately as `v1.3.1` per Project Owner). Targets a future release (`v1.4.0` / `v1.5.0` or phased viral wave — exact version & bundling across `EPIC_021_PRF`–`EPIC_026_AUT` TBD by Project Owner). Distributed via PyPI (`uvx epic-operating-system init`, `pipx run`), `install.py --upgrade`, and `eos doctor` (`DOC-13`). **Open-Core / Commercial boundary (`IDE-08`) remains explicitly undecided:** options documented below for Project Owner decision before commercial packaging. |
| **5. How We Get People to Use It & Integrate It** | Optimize first for **broad open-source developer virality** (PyPI / GitHub / Show HN / X / Reddit): 10-second `uvx epic-operating-system init --dry-run` -> live Subway Map on their own repo, followed by 1-command `eos replay` producing shareable zero-CDN build movies & crisp SVG summary cards ("4 agents, 18 cards, 3 collisions prevented, 0 failed tests") for READMEs, changelogs, and PRs. Secondary integration with Cognition Devin and cloud agents via shared replay & onboarding recipes. |

---

## Cross-Epic Seam Map

| Peer Epic | Direction | Integration Seam & Contract |
| :--- | :--- | :--- |
| **`EPIC_020_GRD`** (`v1.3.1`, separate prior release) | Consumes | Reuses `framework/eos_privacy.py` (`evaluate_card_privacy_gate`, `private: true` stream exclusion), `framework/eos_site.py` (`check_public_secret_hygiene`, `_PUBLIC_HYGIENE_PATTERNS`), and `framework/eos_backlog.py` (`promoted_from:` hygiene). `eos init` X-Ray never places private/sensitive matches into tracked streams; `eos replay` never reads `.eos-local/reclaim-diffs/` or raw dirty diffs. |
| **`EPIC_021_PRF`** (`IDE-15`, Proof Packets) | Produces for | `eos replay --svg-out` generates deterministic, zero-PII summary card SVGs and replay digests that `modules/github_bridge/` (`Verified by EOS` PR Proof Packets) can embed or attach as build evidence alongside command receipts. |
| **`EPIC_023_TOP`** (`IDE-17`, `eos top` & FinOps) | Consumes (opt-in) | When `--include-cost` is explicitly passed to `eos replay` (off by default for public exports), consumes normalized verified-card cost & rework summary metrics from `EPIC_023_TOP` / `usage_ledger.json` rather than inventing separate cost math. |
| **`EPIC_024_WKT`** (`IDE-18`, Native Worktrees) | Bidirectional | `eos init` detects linked `git worktree` checkouts cleanly via `git rev-parse --git-common-dir`; `eos replay` renders worktree lane metadata if present in card/history snapshots without leaking local worktree filesystem paths. |
| **`EPIC_025_ECO`** (`IDE-19`, Universal IDE Ecosystem) | Shared Registry | `eos init` IDE auto-detection (`Antigravity`, `Claude Code`, `Cursor`, `Codex`, `OpenCode`, `Cline/Roo`, `Windsurf`, `Devin`) shares target definitions and non-clobbering snippet contracts with `scripts/install_plugin.py` and `framework/eos_mcp.py`. |

---

## Wave & Parallelism Plan

| Wave | Cards | Parallelism | Disjoint File Ownership | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1 (Core Onboarding, Replay Compiler & CLI Wiring)** | `S1-01`, `S1-02` parallel -> `S1-03` | 2 parallel workers, then 1 wiring worker | `S1-01`: `framework/eos_init.py`, `tests/test_eos_init_v150.py` · `S1-02`: `framework/eos_replay.py`, `framework/site_assets/replay.html`, `tests/test_eos_replay_v150.py` · `S1-03`: `framework/epic.py`, `eos_pkg/__init__.py`, `framework/eos_doctor.py`, `scripts/install.py`, `tests/test_onb_cli_integration_v150.py` | `G1` |
| **Wave 2 (Dashboard Replay UI + 14-Lang i18n, Lean 4 Proofs & Chaos/AST Ratchets)** | `S2-01`, `S2-02` | 2 parallel workers | `S2-01`: `framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/{app.js,index.html,styles.css,i18n/*}`, `tests/test_dashboard_onb_v150.py` · `S2-02`: `scripts/{export_eos_tables_to_lean,check_eos_invariants}.py`, `formal/lean/EOSFormal/{InitSafetyGateMatrix,ReplayExportFilterMatrix}.lean`, `formal/lean/EOSFormal.lean`, `tests/test_onb_chaos_fuzz.py` | `G2` |
| **Wave 3 (Canonical + 8-Lang Docs, Playbooks, Cold `@verifier` & Release Gate)** | `S3-01` -> `S3-02` | Sequential (`S3-01` fans out doc translations if needed) | `S3-01`: `README.md`, `QUICKSTART.md`, `instructions/{DRY_RUN_PROMPT,GET_STARTED_PROMPT}.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `docs/handbooks/`, `docs/i18n/`, `tests/test_readme_and_quickstart.py` · `S3-02`: `docs/VERIFICATION.md`, `CHANGELOG.md`, `pyproject.toml`, `framework/eos_version.py` | `G3` |

---

## Standing Invariants

1. **Zero new runtime dependencies & zero network calls in core:** Strictly Python 3.10+ stdlib + `PyYAML` across `framework/eos_init.py`, `framework/eos_replay.py`, and `eos_pkg/`.
2. **Backward-compatible `init` CLI:** `epic.py init --id EPIC_... --title ...` continues to route deterministically to `init_epic()`; repo-level onboarding runs when `--id`/`--title` are omitted (or via explicit `eos onboard` / `eos xray` aliases).
3. **Never write `uvx` ephemeral cache paths into repo files:** `eos_repo_config.yaml` and generated MCP snippets point strictly to repo-local `eos/epic.py` or `~/.eos/bin/eos`, never temporary virtualenvs.
4. **Reversible marker-wrapped rule wiring & non-TTY safety:** User rule files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/eos.mdc`) are modified only inside `<!-- eos:start --> ... <!-- eos:end -->` markers (never clobbering existing rules), and non-TTY `eos init` fails fast unless `--dry-run` or `--yes` is explicitly supplied.
5. **Fail-closed zero-PII / XSS-safe replays:** `eos replay` enforces `evaluate_replay_export_filter()` + `check_public_secret_hygiene()`, strips all `private`/`ops` streams, raw `.eos-board/` text/handles, `OWNER_INBOX.md`, local filesystem paths, and git author emails, and renders via strict CSP (`default-src 'none'`) + DOM `textContent`/`createElementNS` (zero `innerHTML`).

---

## Open Decisions for Project Owner

1. **Target Release Version & Bundling Strategy (Post-`EPIC_020_GRD`):** `EPIC_020_GRD` ships separately (`v1.3.1`). Should `EPIC_022_ONB` ship standalone as a focused viral adoption release (`v1.4.0`), or bundle with `EPIC_021_PRF` (Proof Packets) and/or `EPIC_023_TOP` (`eos top` FinOps) as `v1.4.0` / `v1.5.0`? *(Recommendation: bundle `EPIC_022_ONB` + `EPIC_021_PRF` as the next flagship `v1.4.0` viral release, pairing 10-second onboarding & build movies with `Verified by EOS` PR proof packets.)*
2. **AGPL-3.0 Open-Source vs. Commercial Edition (`IDE-08`) Boundary (Undecided):** Confirm whether single-repo `eos init` and local single-file `eos replay` stay 100% free under AGPL-3.0 while any future hosted replay gallery / org-wide portfolio onboarding sits in `IDE-08`, or whether a different commercial boundary is desired. *(Recommendation: keep single-repo `eos init` + single-file `eos replay` 100% AGPL-3.0 open source for maximum developer virality; reserve hosted shareable replay galleries / multi-repo org onboarding for `IDE-08`.)*
3. **X-Ray TODO Scanner Default Behavior:** Should `eos init` default to `--dry-run` / interactive confirmation before writing starter cards from `TODO`/`FIXME` scan, and should `--scan-todos` skip private/gitignored paths unconditionally? *(Recommendation: yes — preview detected TODOs/roadmaps first unless `--yes --scan-todos` is passed, and unconditionally skip `_SCAN_SKIP_DIRS`, `.gitignore` matches, and secret-bearing lines.)*
