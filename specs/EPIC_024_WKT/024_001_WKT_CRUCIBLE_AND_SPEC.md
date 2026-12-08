# 024_001_WKT — 4-Lens Crucible & Technical Specification: First-Class Native Git Worktree Engine, IDE Worktree Interop & `eos rewind` Negative-Memory Time-Travel

> **Origin:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-18.md` (`status: deferred`; remains deferred until Project Owner promotes it via `epic.py promote` per `framework/eos_backlog.py:814-896`).
> **Baseline:** Grounded against `novaspivack/eos` `main` at `84acbe2` (`EOS_VERSION = "1.3.1"` in `framework/eos_version.py:3`, plus `EPIC_020_GRD` privacy/dirty-diff/backlog modules and sibling `EPIC_021_PRF`..`EPIC_023_TOP` orchestration specs).
> **Release-Track Note:** Per Project Owner directive, `EPIC_020_GRD` ships separately on its own release track (`v1.3.1` / patch track); `EPIC_024_WKT` targets a **future post-`EPIC_020_GRD` release** (version number TBD, never bundled into `EPIC_020_GRD`).

---

## Executive Self-Assessment (Honest Ratings)

| Dimension | Score | Basis |
| :--- | :---: | :--- |
| **Technical Feasibility** | **9 / 10** | Core `--git-common-dir` primary-checkout resolution (`framework/epic.py:3995-4003`, `framework/eos_board.py:485-525`), bounded secret-redacted dirty diff capture (`framework/eos_diff.py:1-250`), deterministic conflict adjudication (`framework/eos_orchestrator.py:1615-1805`), retry-loop liveness detection (`framework/epic.py:6050-6200`), and `DOC-08` porcelain inspection (`framework/eos_doctor.py:891-986`) are already battle-tested in pure stdlib + `PyYAML`. The remaining 1 point of complexity lies in Git edge cases (squash-merge verification, detached HEAD / rebase-in-progress states, symlink-safe `.eos-local/worktree_env_allowlist`, and split-brain `_eos/` prevention when IDEs launch agents inside linked worktrees). |
| **Viral Adoption Potential** | **9 / 10** | Solves two visceral, universal pain points for AI-assisted coding teams in 2026: (1) **"My parallel Claude Code / Antigravity / Cursor agents stomped each other's `git status` and index"** and (2) **"An AI agent burned $4 and 20 turns stuck in a retry loop, and resetting it erased why it failed so the next agent repeated the exact same mistake."** Native IDE worktree auto-discovery + `eos rewind` Negative Memory turns multi-agent Git isolation from fragile bespoke scripts into a 1-command developer superpower. |
| **Estimated Engineering Effort** | **`M` (Medium)** | 7 scoped cards across 3 waves (`S1-01` + `S1-02` parallel -> `S1-03`, `S2-01` + `S2-02` parallel, `S3-01` -> `S3-02`); ~1.5–2.5 focused days for a 2–3 worker swarm, including 2 Lean 4 `decide` proof matrices, bounded TLA+ extension, AST/safety ratchets, chaos fuzzing, 14-locale Dashboard UI, and 8-language `docs/i18n/` sync. |

---

## Pillar 1 — What We Already Have (Exact Codebase Grounding)

Every claim below is verified directly against live repository files:

1. **Legacy Disabled Worktree Hooks & Reference Example:**
   - `framework/eos_repo_config.yaml:8-11` sets `worktree.enabled: false` and `validate.worktree_check: false`.
   - `framework/eos_config.py:136-145` exposes `worktree_enabled()` and `worktree_validate()`, defaulting `worktree.enabled` to `True` if the `worktree:` key is omitted from a consuming project's config.
   - `framework/epic.py:2644-2676` (`_worktree_cap_warnings`, `check_worktree_hygiene`), `framework/epic.py:3510-3518` (`card_worktree_problems`), `framework/epic.py:8151-8162` (`worktree_state_lines`), and `framework/epic.py:9125-9128` (`_run_checkpoint_unlocked`) dynamically attempt `import worktree_common` and `import worktree_cap_check` (legacy source-project scripts omitted when EOS was extracted), printing `"worktree checkpoint: not implemented in this copy; set worktree.enabled to false or port the worktree scripts"` if enabled.
   - `framework/epic.py:3606-3620` (`_set_status_unlocked`) still references legacy `python scripts/agent_worktree.py done ...` in `done`/`moved` error/warning guidance when `worktree_enabled()` is True.
   - `examples/worktrees/README.md:1-150` documents an optional, observational-only `examples/worktrees/worktree_example.py` helper explicitly warning `"Keep worktree.enabled: false and validate.worktree_check: false"` and offering no lifecycle integration, rewind, or cleanup.
2. **Primary-Checkout `--git-common-dir` & Card Worktree Metadata:**
   - `framework/epic.py:122,135,145,156` already preserves `worktree`, `branch`, `started`, `owns_paths`, `session_tool`, `session_id`, `claimed_session_id`, and `claim_epoch` in card YAML frontmatter.
   - `framework/epic.py:3995-4003` (`resolve_shared_epic_for_claim`) and `framework/eos_board.py:485-525` already resolve linked worktrees onto the primary checkout via `git rev-parse --git-common-dir` so `claim_card`, `release_card`, `reclaim_card`, and `.eos-board/` synchronize on one shared lock/board.
   - `framework/epic.py:4988-5092` (`claim_card`) already relaxes `owns_paths` collision refusal across separate working trees (`_same_working_tree`, `4025-4030`) unless `strict_path_locks` / `--strict-paths` is active, emitting cross-worktree coordination warnings instead.
   - `framework/epic.py:5341-5363` (`release_card`) inspects `_git_modified_files(check_dir)` using `_resolve_working_tree(card.opt("worktree"), target_epic.repo_root)` (`4016-4022`).
3. **Doctor `DOC-08`, Dirty Diff Engine, Privacy, Liveness & Conflict Adjudication:**
   - `framework/eos_doctor.py:891-986` (`DOC-08`) parses `git worktree list --porcelain`, skips primary index `0`, counts `rev-list --count HEAD..<wt_head>` and `git status --porcelain`, and warns on unmerged or dirty linked worktrees.
   - `framework/eos_diff.py:1-250` (`EPIC_020_GRD`) provides `evaluate_dirty_diff_gate()`, `_registered_worktree_roots()` (`213-233`), `is_path_inside_worktree_boundary()` (`236-260+`), sensitive filename & inline secret redaction (`_SENSITIVE_*`, `_SECRET_TOKEN_PATTERNS`, `69-143`), bounded capture (`MAX_DIFF_FILES = 25`, `MAX_DIFF_LINES = 200`, `MAX_DIFF_BYTES = 24576`), and atomic `0o600` persistence under `.eos-local/reclaim-diffs/`.
   - `framework/eos_privacy.py:106-133` enforces `evaluate_card_privacy_gate()` so private streams/cards never leak into Git-tracked files.
   - `framework/epic.py:6050-6380` (`assess_card_liveness`, `reclaim_card`) detects `retry_loop_detected`, dead `owner_pid`, and `stalled_dirty`, captures `.eos-local/reclaim-diffs/` snapshots, bumps `claim_epoch`, and leaves raw diff hunks strictly out of tracked card files (enforced by `scripts/check_eos_invariants.py:1396-1505`).
   - `framework/eos_orchestrator.py:195-245` (`_validate_worktree_path`) and `1615-1805` (`adjudicate_worktree_conflicts`) deterministically rank overlapping worktree conflicts by dependency order -> priority -> severity -> diff blast radius (`_compute_git_blast_radius`) -> claim age, escalating semantic ties.
   - `framework/eos_site.py:336,3380-3442` and `framework/site_assets/app.js:2541-2735,3103-3144,9286,9972` already render a `board.col_worktree` column and local-only dirty diff drawer in the Dashboard.
   - `formal/tla/EOSClaimReorder.tla:1-411` models non-nested `epic_lock` / `board_lock` ordering and `claim_epoch` fencing; `formal/lean/EOSFormal.lean:1-17` imports 17 zero-`sorry` Lean 4 decision matrices.

### Exact Gaps & Live Bugs Today

| Gap ID | Defect or Missing Capability | Exact Location |
| :--- | :--- | :--- |
| **GAP-01 (Live Containment Bug)** | `card_worktree_path()` and `_validate_worktree_arg()` enforce `resolved.is_relative_to(repo_root)` — rejecting **all** sibling and IDE-managed worktrees outside `repo_root` (`../repo-wt-*`, `~/.gemini/antigravity/worktrees/...`, `~/.claude/worktrees/...`, `~/.cursor/worktrees/...`), contradicting `examples/worktrees/README.md:34` and `eos_diff.is_path_inside_worktree_boundary()`. | `framework/epic.py:3493-3507`, `framework/eos_mcp.py:529-541` |
| **GAP-02 (Missing Native Engine)** | `worktree_common` and `worktree_cap_check` do not exist in the repo; enabling `worktree.enabled: true` crashes `validate`, `state`, `checkpoint`, and `set_status` (`ModuleNotFoundError`) and has no `epic.py worktree` or `claim --worktree` CLI. | `framework/epic.py:2644-2676,3510-3518,8151-8162,9125-9128`, `framework/eos_repo_config.yaml:8-11` |
| **GAP-03 (Split-Brain `_eos/` Risk)** | `claim_card`, `release_card`, and `reclaim_card` call `resolve_shared_epic_for_claim()`, whereas `set_status`, `checkpoint`, `verify`, and `validate` run against worktree-local `epic` when invoked inside a linked worktree, creating divergent `_eos/work/<ID>.md` edits that conflict on branch merge. | `framework/epic.py:3865,3995-4003,9052` |
| **GAP-04 (No Merge Gate or Squash-Merge Awareness)** | `release_card --status done` does not verify `git merge-base --is-ancestor` (or squash/cherry-pick equivalence) against the target branch; `DOC-08` reports false-positive `ahead > 0` for squash-merged branches and misses card-status correlation. | `framework/epic.py:5264-5375`, `framework/eos_doctor.py:931-964` |
| **GAP-05 (No `eos rewind` or Negative Memory)** | No `refs/eos/pre-claim/...` checkpoint ref is stamped on `claim`, no `epic.py rewind <ID>` command exists to archive dirty patches + failure logs before resetting a stalled/failed attempt, stale `verify` receipts are not invalidated on rollback, and failed attempts inject zero structured Negative Memory for the next agent. | `framework/epic.py:4870-5261,6202-6380` |
| **GAP-06 (No Non-Destructive GC)** | No `epic.py worktree gc --dry-run | --confirm` exists to safely list and clean only clean, verified-merged, closed-card worktrees without risking dirty/unmerged work. | `framework/eos_doctor.py:978-983`, `examples/worktrees/README.md:132` |
| **GAP-07 (No Worktree/Rewind Dashboard Panel or Formal Proofs)** | Dashboard shows `board.col_worktree` string and dirty diff drawer, but lacks a linked-worktree health/IDE-interop panel, `gc --dry-run` preview, and per-card attempt/rewind timeline; Lean 4 & TLA+ lack formal models for `evaluate_worktree_release_gate`, `evaluate_rewind_gate`, and pre-claim ref / archive-before-reset invariants. | `framework/eos_site.py`, `framework/site_assets/app.js`, `formal/lean/`, `formal/tla/` |

---

## Pillar 2 — 4-Lens Crucible & What It Would Take to Build It

### Lens 1 — Architecture & Systems
- **Two Clean Pure-Stdlib Core Modules:**
  - `framework/eos_worktree.py`: worktree discovery (`git worktree list --porcelain` + `--git-common-dir`), IDE provider classification (`antigravity`, `claude-code`, `cursor`, `devin`, `eos`, `manual`), sibling worktree spawn/bind, safe `.eos-local/worktree_env_allowlist` copy, squash-merge-safe merge verification, non-destructive `gc_worktrees()`, and `evaluate_worktree_release_gate()`.
  - `framework/eos_rewind.py`: lightweight pre-claim Git ref lifecycle (`refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>`), fail-closed dirty archival into `.eos-local/attempts/<EPIC>/<CARD>/epoch_<N>.{json,patch}` (`mode 0o600`), clean worktree reset post-archive, `verify` receipt invalidation, `rework_rewind` usage ledger logging, secret-redacted Negative Memory extraction (`## Prior Attempt Summary (Do Not Repeat)` / `.eos-local` brief), and `evaluate_rewind_gate()`.
- **Primary-Checkout `_eos/` Single-Source-of-Truth (`--git-common-dir`):** Extend `resolve_shared_epic_for_claim(epic)` (renamed/aliased cleanly as `resolve_shared_epic(epic)`) across `set_status`, `checkpoint`, `run_card_verification`, and `eos_control` mutations whenever EOS detects a linked worktree (`_git_common_dir != .git`). Code edits happen inside the isolated worktree; `_eos/` state, receipts, and `.eos-board/` live strictly in the primary checkout (and `.eos-local/` stays shared at primary root).
- **Zero New Dependencies & Zero Network Imports:** Strictly Python 3.10+ stdlib (`subprocess`, `pathlib`, `json`, `shutil`, `re`, `os`, `hashlib`, `datetime`) + `PyYAML` via `eos_config`. Zero `shell=True`, zero HTTP/socket imports, zero nested `epic_lock` + `board_lock`.

### Lens 2 — Red-Team Security & Hidden Technical Landmines (Defensive Only)
1. **Landmine 1 — IDE External Worktree Paths & `.git` File vs. Directory (`Antigravity / Claude Code / Cursor / Devin`):**
   - *Hazard:* Antigravity (`~/.gemini/antigravity/worktrees/<conv-id>/<name>`), Claude Code (`~/.claude/worktrees/` or `<repo>/.claude/worktrees/`), Cursor (`~/.cursor/worktrees/`), and Devin (`remote:` URIs or container mounts) place worktrees **outside** `repo_root` and use a `.git` *file* (`gitdir: ...`) instead of a `.git` directory. Current `card_worktree_path()` (`epic.py:3493-3507`) and `_validate_worktree_arg()` (`eos_mcp.py:529-541`) crash with `PathContainmentError`/`ValueError`, while naive `.git/worktrees` path concatenation fails inside linked worktrees.
   - *Mitigation:* Unify path validation around `eos_diff.is_path_inside_worktree_boundary()` (`repo_root` OR `os.path.realpath()` match inside `git worktree list --porcelain` whose `rev-parse --git-common-dir` equals primary checkout's `--git-common-dir`), rejecting `..`, `~` traversal, NUL/control characters, and unregistered external directories. Always resolve Git admin dirs via `git rev-parse --git-dir` / `--git-common-dir`, never assuming `.git/` is a directory.
2. **Landmine 2 — Split-Brain `_eos/` Edits Inside Linked Worktrees:**
   - *Hazard:* If an agent inside worktree `W` runs `epic.py status`, `verify`, or `checkpoint` against `W/_eos/` instead of `primary/_eos/`, or commits edits to `W/_eos/work/<ID>.md`, merging `W` back onto `main` overwrites newer `claim_epoch` / `History` / sibling card updates on primary!
   - *Mitigation:* Route all `_eos/` writes (`set_status`, `claim`, `release`, `reclaim`, `rewind`, `verify`, `checkpoint`) through `resolve_shared_epic()` onto primary checkout; add a check in `eos_worktree.check_worktree()` and `DOC-08` flagging dirty `_eos/` modifications inside linked worktrees (`split_brain_eos_diff`) so agents never merge stale `_eos/` snapshots over primary.
3. **Landmine 3 — Detached HEAD, Unborn HEAD, or Mid-Rebase/Merge State During `release`:**
   - *Hazard:* Worktrees frequently sit on detached `HEAD` (e.g., `git rebase` pause, `git cherry-pick`, or CI/agent checkout), or have an active `.git/MERGE_HEAD` / `rebase-merge` / `rebase-apply` dir. Calling `git merge-base --is-ancestor <branch> main` on a detached HEAD or deleted branch name produces misleading exit codes or ignores uncommitted/in-progress conflict resolution.
   - *Mitigation:* Inspect `git rev-parse --git-dir` for `MERGE_HEAD`, `REBASE_HEAD`, `CHERRY_PICK_HEAD`, `rebase-merge`, `rebase-apply`, and `BISECT_LOG`. Any active Git operation forces `is_dirty = True` (`in_progress_git_op`) and fails closed in `evaluate_worktree_release_gate()`. When `branch` is detached, verify against the worktree's exact recorded `HEAD` SHA (`merge-base --is-ancestor <head_sha> <target>`) rather than a stale branch name.
4. **Landmine 4 — `git branch` Reuse & Squash-Merge False Negatives on `merge-base --is-ancestor`:**
   - *Hazard:* GitHub/GitLab teams overwhelmingly use **Squash and Merge** or **Rebase and Merge**. After a squash merge onto `main`, the worktree branch's commit SHA is *not* an ancestor of `main`, so naive `git merge-base --is-ancestor <branch> main` fails `release --status done` and blocks `worktree gc` forever! Conversely, if a branch name (`agent/task-1`) is reused across two unrelated claims, an old merged ref could trick a name-only check.
   - *Mitigation:* Two-tier deterministic merge check: (a) fast path `git merge-base --is-ancestor <head_sha> <target>`, then (b) **squash/rebase equivalence fallback** when `worktree_tree_sha == diff-free` against target: run `git diff --quiet <target>...<head_sha>`? No — `...` uses merge-base; instead compute whether applying `branch` onto `target` yields an empty diff (`git cherry <target> <head_sha>` all `-` lines, OR `git commit-tree <head_sha>^{tree} -p <target>` / `git diff --quiet <target> <head_sha>` when all target changes are already in `head`, OR `git merge-tree --write-tree <target> <head_sha>` comparing resulting tree OID == `<target>^{tree}`!). Using `git merge-tree --write-tree <target> <head_sha>` (Git 2.38+) or `git diff --quiet` patch-id check cleanly proves *zero remaining diff* even after squash-merge without mutating the working tree! And always bind branch checks to the exact `<head_sha>` (not just branch name) plus `refs/eos/pre-claim/<CARD>/<epoch>` base lineage, falling back to explicit `--accept-worktree "<reason>"` when external cherry-picks omit partial commits.
5. **Landmine 5 — Symlink & Path-Traversal Attacks in `.eos-local/worktree_env_allowlist`:**
   - *Hazard:* A malicious PR or compromised dependency could plant a symlink inside `repo_root` (e.g., `node_modules/.cache -> ~/.ssh` or `config/local -> /etc/passwd`) or add `../secrets` / `.git/hooks/post-checkout` into `.eos-local/worktree_env_allowlist`, causing `worktree spawn` to exfiltrate host files into a linked worktree or overwrite `.git` hooks.
   - *Mitigation:* Strictly parse `.eos-local/worktree_env_allowlist` only from primary checkout (never from untrusted PR files), verify `0o600` / non-symlink config file, reject any entry with absolute path, `..`, `~`, NUL/control chars, `.git` / `_eos` / `.eos-board` / `.eos-local` prefixes, check `os.path.islink()` on every component (`follow_symlinks=False` / `O_NOFOLLOW` pattern) and verify `realpath` stays inside `repo_root`, and copy regular files/dirs safely (`symlinks=False`) without overwriting existing files.
6. **Landmine 6 — Secret & Raw-Diff Leaks Inside `## Prior Attempt Summary (Do Not Repeat)` Negative Memory:**
   - *Hazard:* If `eos rewind` writes raw stack traces, `stderr` environment dumps, or dirty diff hunks directly into Git-tracked `_eos/work/<ID>.md`, API keys, `.env` values, `/Users/<name>/...` host paths, or `diff_text` leak straight into Git history (and violate `check_v140_diff_leakage_ratchets` & `check_public_secret_hygiene`!).
   - *Mitigation:*
     - Full bounded patches (`epoch_<N>.patch`) and failing `verify-*.log` tails live **strictly** in gitignored `.eos-local/attempts/<EPIC>/<CARD>/epoch_<N>.json` (`mode 0o600`), processed through `eos_diff.collect_card_dirty_diff()` redaction first.
     - What goes into tracked `## Prior Attempt Summary (Do Not Repeat)` (for non-private cards) is **strictly structured metadata + sanitized 1-line lesson**: `epoch`, `branch`, `base_ref`, `files_touched` (count + non-sensitive repo-relative paths only, max 10), `failure_category` (`verify_fail` | `retry_loop` | `stalled_dirty` | `manual_rewind`), `sanitized_reason` (passed through `eos_diff.redact_secret_text()`, `eos_security.sanitize_untrusted_text()`, stripped of `/Users/...` & `/home/...` host prefixes, bounded to `<= 280` chars, and verified against `eos_site.check_public_secret_hygiene()` — failing closed to `[REDACTED — see local .eos-local/attempts/...]` if any secret pattern hits).
     - For `private: true` / `visibility: private` cards (`eos_privacy`), Negative Memory lives strictly in `.eos-local/attempts/` (injected at `claim --brief` / `brief` time when local), never in tracked files.
7. **Landmine 7 — Destructive Reset Before Archive (`git reset --hard` Data Loss):**
   - *Hazard:* Running `git reset --hard` or `git clean -fd` during `eos rewind` before archival succeeds (e.g., disk full, permission error, or unrecognized dirty state) permanently destroys hours of agent or human work!
   - *Mitigation:* Enforce **Archive-Before-Reset** both in `evaluate_rewind_gate()` (Lean 4 `decide` proof: `has_unarchived_dirty = true -> block_unarchived_dirty_work`, NEVER `allow_rewind_*`), in TLA+ (`EOSWorktreeRewind.tla`), and in `scripts/check_eos_invariants.py` AST ratchet (no `reset --hard` or `worktree remove --force` outside gated helper post-archive).

### Lens 3 — Developer UX & Virality
- **Zero-Friction Command Flow:**
  - `epic.py claim S1-01 --worktree` -> auto-creates sibling `../<repo>-wt-S1-01-e1`, branch `eos/EPIC_024_WKT/S1-01`, stamps `refs/eos/pre-claim/EPIC_024_WKT/S1-01/epoch_1`, syncs allowlisted `.eos-local/worktree_env_allowlist` deps, binds `worktree:` and `branch:` on the card.
  - Already in Antigravity / Claude Code `--worktree` / Cursor? Just run `epic.py claim S1-01` inside that worktree — EOS auto-detects the linked worktree via `git rev-parse --show-toplevel` + `git worktree list --porcelain` and binds it automatically with zero extra flags!
  - Agent hits a wall after 5 failed test cycles? One command: `epic.py rewind S1-01 --reason "Approach X broke async lock ordering; try Y"`. Archive saved locally, worktree reset cleanly to pre-claim ref, `verify` receipt invalidated, and the next agent immediately sees `## Prior Attempt Summary (Do Not Repeat)` in `epic.py brief S1-01`!
  - Done? `epic.py release S1-01 --status done` verifies merge ancestry (including squash-merge equivalence) and clean tree, then `epic.py worktree gc --dry-run` / `--confirm` sweeps merged trees safely.

### Lens 4 — Go-To-Market & Distribution
- **Positioning:** EOS becomes the **only** zero-dependency Git coordination layer that treats *every* coding agent's worktree (Antigravity, Claude Code, Cursor, Codex, Devin, local CLI) as a first-class citizen AND gives agents "Negative Memory" across rollbacks.
- **Prioritize Maximum Broad Developer Virality First:** Target solo builders & small teams running 2–6 parallel AI agents on laptops (Show HN, X before/after demos, Reddit `r/ClaudeAI`, `r/LocalLLaMA`, `r/ExperiencedDevs`, `r/programming`), with Cognition Devin (`IDE-14`) cloud/local worktree parity as a clean secondary recipe.

### Exact Files to Create / Modify & Effort Estimate

**Effort Estimate:** **`M` (Medium)** — 7 cards across 3 waves.

| Card | Files Owned | Purpose |
| :--- | :--- | :--- |
| **`S1-01`** | `framework/eos_worktree.py` *(new)*, `tests/test_worktree_lifecycle.py` *(new)* | Pure-stdlib Git worktree engine, IDE auto-discovery (`porcelain` + `--git-common-dir`), `evaluate_worktree_release_gate()`, squash-merge-safe ancestry/equivalence check, safe `.eos-local/worktree_env_allowlist`, non-destructive `gc_worktrees()`, unit tests. |
| **`S1-02`** | `framework/eos_rewind.py` *(new)*, `tests/test_eos_rewind.py` *(new)* | Lightweight `refs/eos/pre-claim/...` checkpoint refs, `evaluate_rewind_gate()`, archive-before-reset `.eos-local/attempts/` patch+log persistence (`0o600`), `verify` receipt invalidation, `rework_rewind` FinOps ledger event, secret-safe Negative Memory formatter, unit tests. |
| **`S1-03`** | `framework/epic.py`, `framework/eos_config.py`, `framework/eos_doctor.py`, `framework/eos_mcp.py`, `framework/eos_orchestrator.py`, `framework/eos_repo_config.yaml`, `tests/test_worktree_cli_mcp_doctor.py` *(new)* | Retire legacy `worktree_common`/`worktree_cap_check` stubs; fix `card_worktree_path()` & `_validate_worktree_arg()` sibling-worktree containment bug; route `_eos/` mutations via `--git-common-dir` primary checkout; wire `claim --worktree`, `worktree {list,spawn,bind,check,gc}`, `rewind`, fail-closed `release`; upgrade `DOC-08`; add MCP worktree/rewind tools; integration tests. |
| **`S2-01`** | `scripts/export_eos_tables_to_lean.py`, `scripts/check_eos_invariants.py`, `formal/lean/EOSFormal.lean`, `formal/lean/EOSFormal/WorktreeReleaseGateMatrix.lean` *(new)*, `formal/lean/EOSFormal/RewindGateMatrix.lean` *(new)*, `formal/tla/EOSClaimReorder.tla`, `formal/tla/EOSWorktreeRewind.tla` *(new)*, `formal/tla/EOSWorktreeRewind_Fixed.cfg` *(new)*, `formal/tla/EOSWorktreeRewind_Buggy.cfg` *(new)*, `tests/test_worktree_rewind_chaos.py` *(new)* | Lean 4 `decide` proofs (`0 sorry`, `0 axiom`) for `evaluate_worktree_release_gate()` & `evaluate_rewind_gate()`; bounded TLA+ Fixed+Buggy model; AST/safety/secret-leak ratchets in `check_eos_invariants.py`; seeded chaos fuzz tests. |
| **`S2-02`** | `framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/{app.js,index.html,styles.css,i18n/*.json}`, `tests/test_dashboard_worktree_rewind.py` *(new)* | Dashboard Worktree Health & IDE-Interop panel, `gc --dry-run` preview, per-card Attempt & Negative Memory timeline + local writable `rewind` trigger, 100% localized across all **14** registered locales (`locales.json`) + RTL (`ar`, `he`) safety. |
| **`S3-01`** | `docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md` *(new)*, `docs/handbooks/README.md`, `docs/ARCHITECTURE.md`, `docs/FAQ.md`, `examples/worktrees/README.md`, `instructions/*`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `scripts/install.py`, `scripts/install_global.py`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `tests/test_readme_and_quickstart.py` | Comprehensive handbook, `examples/worktrees/README.md` migration note, installer manifest packaging (`eos_worktree.py`, `eos_rewind.py`), Assistant Knowledge sync, canonical docs following `docs/DOCS_STYLE_GUIDE.md`. |
| **`S3-02`** | `docs/i18n/*`, `docs/VERIFICATION.md` | Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files to exact canonical SHA-256 parity, live browser `@2x` visual QA (desktop/mobile/RTL), cold cross-model `@verifier` audit (`0 P0`, `0 P1`, `0 P2`), full verification suite, record exact results in `docs/VERIFICATION.md`. |

---

## Pillar 3 — How We'd Make It Work (End-to-End Architecture)

### 1. Pure Formalizable Gate Contracts

#### A. `evaluate_worktree_release_gate()` (`framework/eos_worktree.py` -> `WorktreeReleaseGateMatrix.lean`)
5 boolean inputs (`32` finite states) -> 6 deterministic decisions (`WORKTREE_RELEASE_GATE_DECISIONS`):

```python
WORKTREE_RELEASE_GATE_DECISIONS: tuple[str, ...] = (
    "allow_no_worktree",
    "allow_clean_merged",
    "allow_accepted_override",
    "block_missing_worktree",
    "block_dirty_worktree",
    "block_unmerged_worktree",
)

def evaluate_worktree_release_gate(
    worktree_configured: bool,
    worktree_exists: bool,
    is_dirty: bool,
    merge_verified: bool,
    accept_worktree_override: bool,
) -> str:
    if not bool(worktree_configured):
        return "allow_no_worktree"
    if bool(accept_worktree_override):
        return "allow_accepted_override"
    if not bool(worktree_exists):
        return "block_missing_worktree"
    if bool(is_dirty):
        return "block_dirty_worktree"
    if not bool(merge_verified):
        return "block_unmerged_worktree"
    return "allow_clean_merged"
```

Proven invariants in Lean 4 (`decide`, `0 sorry`, `0 axiom`):
- `dirty_never_clean_merged`: `is_dirty = true -> decision != allow_clean_merged`.
- `unmerged_never_clean_merged`: `merge_verified = false -> decision != allow_clean_merged`.
- `missing_never_clean_merged`: `worktree_exists = false -> decision != allow_clean_merged`.
- `allow_clean_merged_iff`: `allow_clean_merged` holds iff `worktree_configured ∧ worktree_exists ∧ ¬is_dirty ∧ merge_verified ∧ ¬accept_worktree_override`.

#### B. `evaluate_rewind_gate()` (`framework/eos_rewind.py` -> `RewindGateMatrix.lean`)
5 boolean inputs (`32` finite states) -> 6 deterministic decisions (`REWIND_GATE_DECISIONS`):

```python
REWIND_GATE_DECISIONS: tuple[str, ...] = (
    "allow_rewind_clean",
    "allow_rewind_archived",
    "deny_unclaimed_card",
    "deny_missing_checkpoint_ref",
    "deny_outside_worktree_boundary",
    "block_unarchived_dirty_work",
)

def evaluate_rewind_gate(
    card_claimed: bool,
    worktree_in_boundary: bool,
    ref_exists: bool,
    has_dirty_work: bool,
    dirty_archived_ok: bool,
) -> str:
    if not bool(card_claimed):
        return "deny_unclaimed_card"
    if not bool(worktree_in_boundary):
        return "deny_outside_worktree_boundary"
    if not bool(ref_exists):
        return "deny_missing_checkpoint_ref"
    if bool(has_dirty_work) and not bool(dirty_archived_ok):
        return "block_unarchived_dirty_work"
    if bool(has_dirty_work):
        return "allow_rewind_archived"
    return "allow_rewind_clean"
```

Proven invariants in Lean 4 (`decide`, `0 sorry`, `0 axiom`):
- `unarchived_dirty_never_allows_rewind`: `(has_dirty_work = true ∧ dirty_archived_ok = false) -> decision != allow_rewind_clean ∧ decision != allow_rewind_archived`.
- `outside_boundary_never_allows_rewind`: `worktree_in_boundary = false -> decision != allow_rewind_clean ∧ decision != allow_rewind_archived`.
- `missing_ref_never_allows_rewind`: `ref_exists = false -> decision != allow_rewind_clean ∧ decision != allow_rewind_archived`.

### 2. Native IDE Worktree Interop & `--git-common-dir` Topology

```
Primary Checkout (/path/to/repo)
 ├── .git/                        <-- shared common git dir (--git-common-dir)
 │    ├── worktrees/<wt-name>/    <-- Git admin metadata for all linked worktrees
 │    └── refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>
 ├── _eos/                        <-- SINGLE AUTHORITATIVE EOS STATE & LOCK (.eos.lock)
 ├── .eos-board/                  <-- SINGLE SHARED LIVE BOARD & PRESENCE
 └── .eos-local/                  <-- GITIGNORED LOCAL ARTIFACTS (0o600)
      ├── attempts/<EPIC>/<CARD>/epoch_<N>.{json,patch}
      ├── reclaim-diffs/          <-- EPIC_020_GRD dirty diff snapshots
      └── worktree_env_allowlist  <-- opt-in non-secret local env bootstrap list

Linked Worktrees (Discovered via `git worktree list --porcelain`, validated via `--git-common-dir`):
 ├── ../repo-wt-S1-01-e1/         <-- EOS native sibling worktree (`epic.py claim S1-01 --worktree`)
 ├── ~/.gemini/antigravity/worktrees/...  <-- Antigravity native worktree (auto-bound!)
 ├── ~/.claude/worktrees/...      <-- Claude Code `--worktree` (auto-bound!)
 └── ~/.cursor/worktrees/...      <-- Cursor worktree (auto-bound!)
```

1. **Auto-Discovery (`eos_worktree.discover_worktrees(repo_root)`):**
   - Runs `git -C <repo_root> worktree list --porcelain -z` (NUL-delimited to survive spaces/special chars in paths), parses `worktree`, `HEAD`, `branch`, `detached`, `locked`, `prunable`, `bare`.
   - Classifies `provider` heuristically by path/branch convention (`antigravity`, `claude-code`, `cursor`, `devin`, `eos`, `manual`) — informational only, never trusted as a security boundary.
   - Verifies each candidate shares the exact resolved `git rev-parse --git-common-dir` of primary checkout.
2. **Auto-Bind on `claim` & `status`:**
   - When an agent runs `epic.py claim <ID>` from inside any linked worktree (and omits `--worktree`), EOS resolves `cwd` -> `git rev-parse --show-toplevel`, confirms it is a registered linked worktree (not primary), and automatically records `worktree: <resolved_path>` and `branch: <branch_or_HEAD>` on the card while locking `primary/_eos/.eos.lock`.
   - Passing `--worktree` (no path) or `--worktree auto` from primary checkout spawns a clean sibling worktree at `../<repo_name>-wt-<card_slug>-e<epoch>` on branch `eos/<epic>/<card_id>` (overridable via `worktree.root` and `worktree.branch_prefix`).
3. **Squash-Merge-Safe Verification (`eos_worktree.verify_branch_merged(repo_root, wt_path, branch, head_sha, target_branch)`):**
   - Step 1: Reject immediately if `wt_path` has dirty tracked/untracked files (excluding ignored files unless configured) or active `MERGE_HEAD` / `REBASE_HEAD` / `CHERRY_PICK_HEAD` / `rebase-merge` / `rebase-apply`.
   - Step 2: Check `git merge-base --is-ancestor <head_sha> <target_ref>` -> `merged_ancestor`.
   - Step 3: If not ancestor, check **squash/rebase equivalence**:
     - Compare `git cherry <target_ref> <head_sha>` (all commits prefixed `-`), OR run `git merge-tree --write-tree <target_ref> <head_sha>` (Git 2.38+) and confirm resulting tree OID equals `<target_ref>^{tree}` (meaning merging `<head_sha>` into `<target_ref>` produces zero file differences!).
   - Returns structured `{merged: bool, method: "ancestor" | "tree_equivalent" | "unmerged", ahead_commits: int, dirty_files: int, active_git_op: str | None}`.
4. **Non-Destructive `epic.py worktree gc [--dry-run | --confirm]`:**
   - Default is `--dry-run` (lists eligible worktrees only, mutates nothing).
   - A linked worktree is eligible for removal **only if ALL hold**: (a) not primary checkout, (b) not `locked`, (c) zero dirty files & zero active Git ops, (d) `verify_branch_merged(...)["merged"] is True`, and (e) either bound to a closed EOS card (`done`/`dropped`/`moved`) or unbound with `prunable`/explicit merged branch and no active `.eos-board/` presence.
   - `--confirm` removes eligible clean merged worktrees via `git worktree remove <path>` (never `--force`) and clears stale card `worktree`/`branch` only after `worktree remove` succeeds.

### 3. `eos rewind <ID>` Time-Travel & Negative Memory Flow

1. **Pre-Claim Ref Stamp (`claim_card` hook):**
   - Right after `claim_card` acquires the card (and outside `epic_lock` or before releasing worktree spawn), `eos_rewind.stamp_pre_claim_ref(board_root, epic_id, card_id, epoch, target_sha)` writes lightweight ref `refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>` pointing to the worktree's base `HEAD` SHA (no heavy git tags/branches polluting `git branch` or `git tag`).
2. **Rewind Execution (`epic.py rewind <ID> [--reason ...] [--keep-worktree | --reset-worktree]`):**
   - Acquires `epic_lock` briefly only to validate card ownership/claim (`card_claimed`, `claim_epoch` CAS check, `evaluate_rewind_gate` pre-check) or runs archival BEFORE mutating card status:
     - **Phase A (Read-only Archive, zero locks held):** Collect dirty diff via `eos_diff.collect_card_dirty_diff()`, capture bounded full patch (`git diff HEAD` + untracked text previews up to `MAX_DIFF_BYTES`) + tail of `<epic>/evidence/verify-<ID>.log` + `assess_card_liveness()` retry-loop signature, redact all secrets (`eos_diff.redact_secret_text()`), and atomically write `.eos-local/attempts/<EPIC>/<CARD>/epoch_<N>.{json,patch}` (`0o600`).
     - **Phase B (Gate & Worktree Reset):** Evaluate `evaluate_rewind_gate(...)`. If dirty work existed and Phase A failed, **abort with `block_unarchived_dirty_work`** — zero destructive Git commands run. Once archived, reset the linked worktree cleanly (`git -C <wt> reset --hard <pre_claim_ref>` + remove only non-ignored untracked files created after claim; never run on primary checkout unless `--allow-primary-reset` and never touch `.eos-local/` or `_eos/`).
     - **Phase C (Card State + Receipt Invalidation + Negative Memory + Ledger):** Under `epic_lock`, bump `claim_epoch`, clear `agent`/`started`/`evidence_hashes` (invalidating stale `verify` PASS receipts so `EPIC_021_PRF` `gh check-pr` cannot accept pre-rewind evidence!), set `status: todo`, append History entry, and write bounded secret-redacted entry under `## Prior Attempt Summary (Do Not Repeat)` (non-private cards) or `.eos-local/attempts/` brief injection (`visibility: private` cards). Outside `epic_lock`, record `rework_rewind` event in `.eos-local/usage_ledger.json` (`eos_device.record_usage_event`) and notify `.eos-board/`.

### 4. Cross-Epic Seam Contracts (`EPIC_020_GRD` through `EPIC_026_AUT`)

| Neighbor Epic | Seam Contract |
| :--- | :--- |
| **`EPIC_020_GRD`** (`eos_diff.py`, `eos_privacy.py`, `eos_backlog.py`) | `eos_rewind` delegates dirty diff collection & secret redaction directly to `eos_diff.collect_card_dirty_diff()` & `redact_secret_text()`, never reimplementing secret regexes. `eos_rewind` honors `eos_privacy.evaluate_card_privacy_gate()` so `private: true` cards never write attempt summaries into tracked files. `IDE-18` remains `status: deferred` until Project Owner runs `epic.py promote`. |
| **`EPIC_021_PRF`** (Proof Packets & `gh check-pr`) | `eos_worktree.verify_branch_merged()` feeds PR Proof Packet worktree merge status; `eos_rewind` clears `evidence_hashes` and stamps a `rewound_at_epoch` marker so pre-rewind `verify-*.log` receipts fail closed in `gh check-pr --strict`. |
| **`EPIC_022_ONB`** (`eos init` & `eos replay`) | `eos init` uses `--git-common-dir` discovery to avoid re-scaffolding inside linked worktrees; `eos replay` consumes rewind count & branch metadata (never raw `.eos-local/attempts/` patches) to animate retry-and-recover arcs cleanly. |
| **`EPIC_023_TOP`** (`eos top` & FinOps) | `eos_worktree.discover_worktrees()` enriches `eos top` Fleet Roster worktree/IDE badges; `eos rewind` logs `attempt_outcome: "rework_rewind"` in `.eos-local/usage_ledger.json` so `eos_finops` separates Rework Cost from Verified-Done Cost accurately. |
| **`EPIC_025_ECO`** (Universal IDE Ecosystem) | Shared IDE worktree path signatures (`Antigravity`, `Claude Code`, `Cursor`, `OpenCode`, `Cline/Roo`, `Devin`) and MCP presets. |
| **`EPIC_026_AUT`** (Autopilot & Cross-Model Gate) | `modules/autopilot/` invokes `epic.py claim <ID> --worktree` to isolate parallel workers and triggers `epic.py rewind <ID>` automatically when `retry_loop_detected` or budget halts fire, giving the next runner structured Negative Memory. |

---

## Pillar 4 — How We'd Release It

### Distribution & Upgrade Path
- **Release Track:** Per Project Owner ruling, `EPIC_020_GRD` ships separately (`v1.3.1` / patch track). `EPIC_024_WKT` ships in a **future post-`EPIC_020_GRD` release** (version number TBD — candidate options below).
- **Packaging:** Distributed via PyPI (`epic-operating-system`), `scripts/install.py --upgrade` (`EOS_MANIFEST.json` automatically installing `framework/eos_worktree.py` and `framework/eos_rewind.py`), `scripts/install_global.py --upgrade`, and `eos doctor` (`DOC-08` migration guide).
- **Safe Migration from `worktree.enabled: false`:**
  - `eos_config.worktree_enabled()` defaults safely when `worktree_common` is retired: repositories with `worktree.enabled: false` retain opt-out behavior without breaking; `eos doctor` (`DOC-08`) detects legacy `worktree.enabled: false` configs and prints the 1-line opt-in snippet (`worktree: { enabled: true }`) alongside any unmerged/orphaned worktrees found.

### Open-Core (AGPL-3.0) vs. Commercial Edition (`IDE-08`) Boundary — **UNDECIDED**

> **Status: Explicitly Undecided.** No commercial vs. open-source placement for `EPIC_024_WKT` capabilities has been locked by the Project Owner. Below are the candidate boundary options for Project Owner ruling before release packaging:

| Option | AGPL-3.0 Open-Source Scope | Commercial Edition (`IDE-08`) Scope | Pros & Cons |
| :--- | :--- | :--- | :--- |
| **Option A *(Crucible Recommended)*** | **100% of single-repo native Git worktree lifecycle (`eos_worktree.py`), IDE interop (`Antigravity`/`Claude`/`Cursor`/`Devin`), `worktree gc`, and `eos rewind` Negative Memory** ship free in AGPL-3.0 core. | Hosted multi-VM / cloud runner worktree orchestration across 50–500 remote sandboxes, org-wide centralized worktree policy ceilings, and compliance audit retention of rewind archives (`IDE-08`). | **Pros:** Maximizes developer adoption & viral word-of-mouth (local worktrees + rewind have zero SaaS cost to run and worktables/IDEs require local execution anyway). **Cons:** Less differentiation if an enterprise only runs single-machine local agents. |
| **Option B** | Core `eos worktree` lifecycle (`spawn`/`bind`/`gc`/release gate) in AGPL-3.0; **Negative Memory cross-attempt learning / `eos rewind`** gated to Commercial/Pro license. | `eos rewind` Negative Memory engine + cross-repo attempt analytics + hosted cloud sandboxes. | **Pros:** Clear "reliability/AI memory" upsell hook. **Cons:** Severe friction for OSS virality; developers expect `rewind`/rollback to be a basic local CLI primitive, and AGPL-3.0 code is inspectable locally. |
| **Option C** | Everything local CLI/git-native in AGPL-3.0, **including** `eos rewind`; Commercial Edition covers **only** hosted SaaS control plane, SSO/RBAC, and managed remote runners. | Hosted EOS Cloud Control Plane, distributed multi-VM cloud worktree locks, enterprise SSO/SCIM, compliance packs. | **Pros:** Cleanest conceptual boundary ("local git = AGPL-3.0, hosted cloud/enterprise org = Commercial"). Very similar to Option A in practice. |

### Post-`EPIC_020_GRD` Release-Bundling Options
1. **Option 1 (Standalone Focused Release):** Ship `EPIC_024_WKT` standalone immediately after `EPIC_022_ONB`/`EPIC_021_PRF` as a focused "Parallel Agents & Time-Travel" release.
2. **Option 2 *(Recommended)* (Bundled with `EPIC_023_TOP` + `EPIC_026_AUT`):** Bundle `EPIC_024_WKT` with `EPIC_023_TOP` (`eos top` live fleet monitor) and `EPIC_026_AUT` (Autopilot) — because Autopilot (`IDE-20`) explicitly `depends_on: [IDE-15, IDE-18]`, shipping worktree isolation + rewind alongside `eos top` creates a cohesive "Autonomous Multi-Agent Factory" release narrative.

---

## Pillar 5 — How We Get People to Use It & Integrate It

1. **The Viral Hook ("Parallel Agents Never Stomp Each Other + Negative Memory Stops AI Loops"):**
   - Every developer using Claude Code (`--worktree`), Antigravity (`/fork` in worktree), Cursor, or Codex hits the exact same two walls within 48 hours: branch/index collisions across parallel sessions and agents burning tokens repeating the exact same broken fix.
   - **Signature Demo (30-second GIF / terminal clip):** Two parallel agents (`Claude Code` + `Antigravity`) claim `S1-01` and `S1-02` into isolated worktrees automatically, one hits a dead-end bug loop, `eos rewind S1-01` saves the patch & injects `## Prior Attempt Summary (Do Not Repeat)`, and the replacement agent solves it on turn 1 without repeating the trap.
2. **Zero-Config IDE Interop Adoption:**
   - Users don't have to abandon Antigravity's `/fork` worktrees or Claude Code's `--worktree` flag. Running `epic.py claim <ID>` inside any IDE-created worktree binds it automatically (`--git-common-dir`), shares one live `_eos/` board, and blocks `release --status done` if the worktree isn't merged.
3. **Channel Launch Strategy (Broad Developer Virality First, Devin Secondary):**
   - **Show HN & X:** Lead with a crisp before/after benchmark ("Why AI agents repeat the same failed fix 5 times — and how Git pre-claim refs + Negative Memory fixes it in 1 command").
   - **Reddit (`r/ClaudeAI`, `r/LocalLLaMA`, `r/ExperiencedDevs`, `r/programming`):** Share copy-paste multi-worktree setups for Antigravity, Claude Code, and Cursor with zero SaaS signup.
   - **Cognition Devin (Secondary):** Extend `examples/integrations/devin-eos-integration.md` showing how remote Devin branches bind via `worktree:` / `branch:` and reconcile cleanly alongside local IDE worktrees via `adjudicate_worktree_conflicts` and `DOC-08`.
