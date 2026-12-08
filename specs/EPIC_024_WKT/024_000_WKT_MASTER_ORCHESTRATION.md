# 024_000_WKT — Master Orchestration: First-Class Native Git Worktree Engine, IDE Worktree Interop & `eos rewind` Negative-Memory Time-Travel

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate live checkboxes here).
> **Origin & Backlog Note:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-18.md`. Per schema invariants (`framework/eos_backlog.py:886-890`), `IDE-18` remains `status: deferred` in `specs/DEFERRED/EPIC_002_IDE/` until the Project Owner runs `epic.py promote`, so `EPIC_024_WKT` cards intentionally omit `promoted_from:` frontmatter.
> **Release-Track Note:** `EPIC_020_GRD` ships separately on its own release track (`v1.3.1` / patch track). `EPIC_024_WKT` targets a **future post-`EPIC_020_GRD` release** (version number TBD, never bundled into `EPIC_020_GRD`).

## Goal

Replace EOS's legacy disabled worktree stubs (`worktree.enabled: false` / missing `worktree_common` & `worktree_cap_check` imports in `framework/epic.py`) with a **zero-dependency, pure-stdlib Native Git Worktree Engine (`framework/eos_worktree.py`)**, seamless **IDE Worktree Interop** (Antigravity, Claude Code `--worktree`, Cursor, Devin, manual linked trees), and **Time-Travel Rollback with Negative Memory (`framework/eos_rewind.py` / `epic.py rewind <ID>`)**:

1. **First-Class Worktree Lifecycle & IDE Auto-Discovery:** `epic.py claim <ID> --worktree`, `epic.py worktree {list,spawn,bind,check,gc}`, automatic `--git-common-dir` primary-checkout `_eos/` coordination (eliminating split-brain `_eos/` edits), sibling-worktree boundary validation (fixing the live `is_relative_to(repo_root)` bug), squash-merge-safe `release --status done` gating, and non-destructive `worktree gc --dry-run | --confirm`.
2. **Time-Travel Checkpoints & Negative Memory (`eos rewind <ID>`):** Automatic lightweight `refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>` checkpoints on `claim`, **archive-before-reset** persistence of secret-redacted dirty patches + failing `verify` tails into gitignored `.eos-local/attempts/` (`0o600`), stale `verify` receipt invalidation, `rework_rewind` FinOps ledger logging, and bounded secret-safe `## Prior Attempt Summary (Do Not Repeat)` Negative Memory injection.

---

## 5-Pillar Executive Synthesis

| Pillar | Synthesis (See [`024_001_WKT_CRUCIBLE_AND_SPEC.md`](024_001_WKT_CRUCIBLE_AND_SPEC.md) for Full Crucible) |
| :--- | :--- |
| **1. What We Already Have** | `framework/epic.py:3995-4003` & `framework/eos_board.py:485-525` (`--git-common-dir` primary root resolution), `framework/eos_diff.py:1-250` (bounded secret-redacted dirty diff engine & `_registered_worktree_roots`), `framework/eos_privacy.py:106-133` (`evaluate_card_privacy_gate`), `framework/epic.py:6050-6380` (retry-loop liveness & `reclaim_card` snapshots), `framework/eos_doctor.py:891-986` (`DOC-08`), `framework/eos_orchestrator.py:195-245,1615-1805` (conflict adjudication), `formal/tla/EOSClaimReorder.tla`, and 17 Lean 4 `decide` modules. **Core Gaps & Live Bugs:** `card_worktree_path()` (`epic.py:3493-3507`) & `_validate_worktree_arg()` (`eos_mcp.py:529-541`) reject sibling/IDE worktrees outside `repo_root`; missing `worktree_common`/`worktree_cap_check` stubs crash if enabled; `set_status`/`checkpoint`/`verify` lack `--git-common-dir` primary routing; no merge/squash-merge release gate; no `worktree gc`; and no `eos rewind` Negative Memory loop. |
| **2. What It Would Take to Build It** | **Effort: `M` (Medium — 7 cards across 3 waves, ~1.5–2.5 focused days for a 2–3 worker swarm).** Pure Python 3.10+ stdlib + `PyYAML` (zero new deps, zero network imports, zero `shell=True`). New modules `framework/eos_worktree.py` & `framework/eos_rewind.py`; targeted upgrades in `framework/epic.py`, `eos_config.py`, `eos_doctor.py` (`DOC-08`), `eos_mcp.py`, `eos_orchestrator.py`, `eos_repo_config.yaml`; 2 Lean 4 `decide` matrices (`WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`); `EOSWorktreeRewind.tla` (`Fixed` + `Buggy`); AST/safety ratchets in `scripts/check_eos_invariants.py`; chaos fuzz suite; 14-locale RTL-safe Dashboard UI; and canonical + 8-language docs sync. |
| **3. How We'd Make It Work** | Validate all worktree paths against `git worktree list --porcelain` sharing primary `--git-common-dir` (fixing sibling IDE worktree containment); route all `_eos/` mutations strictly to primary checkout; verify merges via `merge-base --is-ancestor` with `merge-tree`/`git cherry` squash-merge equivalence fallback; enforce **archive-before-reset** (`evaluate_rewind_gate`) saving bounded patches to `.eos-local/attempts/` (`0o600`) before resetting worktree to `refs/eos/pre-claim/...`; redact and sanitize Negative Memory via `eos_diff.redact_secret_text()` + `check_public_secret_hygiene()` before updating `## Prior Attempt Summary (Do Not Repeat)`. |
| **4. How We'd Release It** | Ships via PyPI (`epic-operating-system`), `scripts/install.py --upgrade`, `install_global.py --upgrade`, and `eos doctor` (`DOC-08`) in a **post-`EPIC_020_GRD` release** (version TBD, candidate bundling with `EPIC_023_TOP` + `EPIC_026_AUT`). **AGPL-3.0 vs. Commercial Edition (`IDE-08`) boundary remains UNDECIDED** — Option A/C (100% local single-repo worktrees + `eos rewind` in AGPL-3.0 OSS; hosted multi-VM cloud orchestration & compliance retention in `IDE-08`) vs. Option B (`rewind` gated to Commercial) are documented for Project Owner decision. |
| **5. How We Get People to Use It** | Lead with maximum broad developer virality (Show HN, X, Reddit `r/ClaudeAI`/`r/LocalLLaMA`/`r/ExperiencedDevs`): *"Parallel Antigravity/Claude Code/Cursor agents never stomp each other's git index, and `eos rewind` Negative Memory stops infinite AI retry loops in 1 command."* Zero-config auto-bind inside IDE-spawned worktrees; Cognition Devin remote/local interop documented as secondary workflow. |

---

## Wave & Parallelism Plan

| Wave | Cards | Parallelism | Disjoint File Ownership | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1A (Core Worktree & Rewind Engines)** | `S1-01`, `S1-02` | 2 parallel workers | `S1-01`: `framework/eos_worktree.py`, `tests/test_worktree_lifecycle.py` · `S1-02`: `framework/eos_rewind.py`, `tests/test_eos_rewind.py` | — |
| **Wave 1B (Core CLI, MCP, Doctor & Config Wiring)** | `S1-03` | 1 wiring worker (after `S1-01`, `S1-02`) | `S1-03`: `framework/{epic.py,eos_config.py,eos_doctor.py,eos_mcp.py,eos_orchestrator.py,eos_repo_config.yaml}`, `tests/test_worktree_cli_mcp_doctor.py` | `G1` |
| **Wave 2 (Formal Proofs/TLA+/Ratchets & 14-Lang Dashboard UI)** | `S2-01`, `S2-02` | 2 parallel workers | `S2-01`: `scripts/{export_eos_tables_to_lean,check_eos_invariants}.py`, `formal/lean/`, `formal/tla/`, `tests/test_worktree_rewind_chaos.py` · `S2-02`: `framework/{eos_site,eos_control}.py`, `framework/site_assets/`, `tests/test_dashboard_worktree_rewind.py` | `G2` |
| **Wave 3 (Docs, Installer, Knowledge -> 8-Lang `docs/i18n/`, Cold `@verifier`)** | `S3-01` -> `S3-02` | Sequential (`S3-02` fans out translation workers if needed) | `S3-01`: `docs/handbooks/`, `docs/{ARCHITECTURE,FAQ}.md`, `examples/worktrees/README.md`, `instructions/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `scripts/install*.py`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `tests/test_readme_and_quickstart.py` · `S3-02`: `docs/i18n/`, `docs/VERIFICATION.md` | `G3` |

---

## Cross-Epic Seam Map (`EPIC_020_GRD` through `EPIC_026_AUT`)

| Peer Epic | Interface Contract with `EPIC_024_WKT` |
| :--- | :--- |
| **`EPIC_020_GRD`** (`eos_diff.py`, `eos_privacy.py`, `eos_backlog.py`) | `eos_rewind` reuses `eos_diff.collect_card_dirty_diff()` & `redact_secret_text()` and obeys `eos_privacy.evaluate_card_privacy_gate()` (private cards never write Negative Memory into tracked `.md` files). `IDE-18` stays `deferred` until Project Owner runs `epic.py promote`. |
| **`EPIC_021_PRF`** (Proof Packets & `gh check-pr`) | `eos_worktree.verify_branch_merged()` reports PR merge-cleanliness for Proof Packets; `eos_rewind` clears `evidence_hashes` so pre-rewind `verify-*.log` receipts fail closed in `gh check-pr --strict`. |
| **`EPIC_022_ONB`** (`eos init` & `eos replay`) | `eos init` detects linked worktrees cleanly via `--git-common-dir`; `eos replay` reads rewind counts and branch metadata (never `.eos-local/attempts/` patches) for timeline playback. |
| **`EPIC_023_TOP`** (`eos top` & FinOps) | `eos_worktree.discover_worktrees()` supplies live IDE/worktree badges to `eos top`; `eos rewind` writes `attempt_outcome: "rework_rewind"` events to `.eos-local/usage_ledger.json` for accurate Rework Cost accounting. |
| **`EPIC_025_ECO`** (IDE Ecosystem) | Shares IDE worktree signatures (`Antigravity`, `Claude Code`, `Cursor`, `OpenCode`, `Cline/Roo`, `Devin`) and MCP tool registration patterns. |
| **`EPIC_026_AUT`** (Autopilot & Cross-Model Gate) | Autopilot spawns isolated worker trees via `claim --worktree` and automatically triggers `eos rewind <ID>` upon retry-loop or budget halt so replacement runners inherit Negative Memory. |

---

## Standing Invariants

1. **Archive-Before-Reset & Zero Unapproved Deletions (`evaluate_rewind_gate`):** `eos rewind` NEVER executes `git reset --hard` or `git clean` on dirty work unless bounded secret-redacted archival into `.eos-local/attempts/` (`0o600`) succeeded first; `eos worktree gc` defaults to `--dry-run` and NEVER removes dirty, unmerged, locked, or active-card worktrees.
2. **Primary-Checkout `_eos/` Authority (`--git-common-dir`):** All `_eos/` state mutations, locks, receipts, and `.eos-board/` operations resolve onto the primary checkout via `git rev-parse --git-common-dir`; linked worktrees never mutate divergent `_eos/` copies.
3. **Zero Network Imports & Zero `shell=True`:** `framework/eos_worktree.py` and `framework/eos_rewind.py` remain pure Python 3.10+ stdlib + `PyYAML` with zero network imports, zero `shell=True`, and zero nested `epic_lock` + `board_lock`.
4. **Zero Secret / Raw-Diff / Host-Path Leakage:** Raw attempt patches stay strictly inside gitignored `.eos-local/attempts/` (`0o600`); tracked `## Prior Attempt Summary (Do Not Repeat)` entries are bounded, secret-redacted, host-path-stripped, and verified by `check_public_secret_hygiene()`.
5. **Formal Verification & 14-Language Localization:** Both `evaluate_worktree_release_gate()` and `evaluate_rewind_gate()` are exported to Lean 4 (`0 sorry`, `0 axiom`), `EOSWorktreeRewind.tla` (`Fixed` + `Buggy`) passes TLC, and all Dashboard UI strings in `S2-02` are localized across all 14 locales in `locales.json` (`ar`/`he` RTL-safe).

---

## Open Project Owner Decisions (Before Execution Kickoff)

1. **Promote `IDE-18` & Select Target Release Track (Post-`EPIC_020_GRD`):** Decide when to run `epic.py promote IDE-18` into `EPIC_024_WKT` and which post-`EPIC_020_GRD` release (standalone vs. bundled with `EPIC_023_TOP` + `EPIC_026_AUT`, recommended) will ship `EPIC_024_WKT`.
2. **Open-Core (AGPL-3.0) vs. Commercial Edition (`IDE-08`) Boundary (Currently UNDECIDED):** Choose among Option A (100% local single-repo worktrees + `eos rewind` in AGPL-3.0 OSS; hosted multi-VM cloud orchestration & compliance retention in `IDE-08`), Option B (core worktree lifecycle OSS, `eos rewind` Negative Memory Commercial), or Option C (all local Git CLI/UI OSS, hosted SaaS/SSO/distributed locking Commercial). *Crucible recommendation: Option A / C (maximum viral developer adoption).*
3. **Squash-Merge Verification Strictness (`merge_tree` vs. `--accept-worktree`):** Confirm whether `release --status done` should auto-accept squash-merged branches when `git merge-tree --write-tree <target> <head>` matches `<target>^{tree}` (recommended, prevents false positives on squash-merge repos) or require strict commit ancestry + `--accept-worktree`.
4. **Negative Memory Storage Default (`## Prior Attempt Summary` on Card vs. `.eos-local/` Only):** Confirm whether non-private cards should append the sanitized, secret-redacted `## Prior Attempt Summary (Do Not Repeat)` section onto `_eos/work/<ID>.md` (recommended so fresh sessions across machines/worktrees inherit anti-loop context) or keep all Negative Memory strictly in gitignored `.eos-local/attempts/` and inject via `epic.py brief` only.
