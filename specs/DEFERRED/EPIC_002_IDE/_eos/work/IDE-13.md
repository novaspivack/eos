---
id: IDE-13
title: "Reclaimed Card Dirty Worktree Diff Viewer (Live Bounded Secret-Redacted Diff Panel in Dashboard, CLI & MCP)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_020_GRD/S1-02"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, reclaim, worktree, diff, dashboard, mcp, cli, security, triage, ux, next-release]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-13 — Reclaimed Card Dirty Worktree Diff Viewer

## Scope

Close the reviewer triage loop when a stalled or dead worker's card is reclaimed with uncommitted changes (`stalled_dirty` -> `blocked`) by surfacing a **live, bounded, secret-redacted dirty worktree diff** directly on the reclaimed card across the Dashboard, CLI, and MCP — **without ever writing raw diff content into Git-tracked `_eos/work/<ID>.md` card files**:

1. **Pure Policy Gate & Bounded Secret-Redacted Diff Reader (`framework/eos_diff.py` + `framework/epic.py`):**
   - Add a pure, formalizable decision function `evaluate_dirty_diff_gate()` (Lean 4 `decide` candidate, `0 sorry`, `0 axiom`) returning `(allow_live_diff | redact_sensitive_file | deny_outside_worktree_boundary | deny_public_export | unavailable_remote_or_missing)`.
   - Verify the card's `worktree` path resolves inside registered `git worktree list` / `repo_root` boundaries before running any read-only `git` command (fail closed against path traversal in foreign/untrusted repos).
   - Run read-only `git status --porcelain`, `git diff --stat HEAD`, and bounded `git diff --no-color -U3 HEAD` scoped to non-EOS code files (plus optional bounded preview of small text untracked files), skipping binaries.
   - **Fail-closed secret & credential protection:**
     - Never show raw content for sensitive paths (`.env*`, `*.pem`, `*.key`, `*secret*`, `*credential*`, SSH keys, keystores) — emit a shielded `[SENSITIVE FILE — CONTENT REDACTED]` marker instead.
     - Apply secret-pattern redaction to diff hunk lines (API keys, bearer tokens, private key headers, JWTs, high-entropy assignments) so uncommitted local secrets are never exposed to agents, logs, or screenshots.
   - **Hard size & truncation caps:** Cap files (e.g., `<= 25`), lines (e.g., `<= 200`), and total bytes (e.g., `<= 24 KB`), with an explicit `truncated` flag and remaining count (`no-masking`).
   - **Zero tracked card bloat:** Tracked `_eos/work/<ID>.md` cards stay compact — `reclaim_card()` records only compact non-sensitive summary metadata (dirty file count, worktree/branch pointer, `claim_epoch`). Optionally store a bounded, redacted, auto-pruned reclaim-time snapshot strictly under gitignored `.eos-local/reclaim-diffs/` so local reviewers retain context even if the worktree is later moved or archived.
   - **Explicit state honesty:** When the worktree is on another machine (`remote`) or no longer exists locally, return a clear structured reason (`unavailable_remote` / `worktree_missing`) rather than an empty diff.
2. **Dashboard Card Detail Drawer (`framework/eos_site.py` + `framework/site_assets/app.js`):**
   - Add a local-only API endpoint `GET /api/card/dirty-diff?epic=<EPIC>&card=<ID>` served strictly by live local `eos site serve` (never embedded into static `eos site export` or public `eos-widget.js` bundles).
   - Render a collapsible **"Dirty Worktree Diff"** panel inside the card drawer for `blocked` / reclaimed cards (and any active card with local dirty files) showing:
     - Worktree path, branch, and `claim_epoch`,
     - Per-file `--stat` summary (`+added / -removed` badges + sensitive-file shield badge),
     - Unified diff viewer (`+`/`-` line styling + truncation notice),
     - Safe non-destructive triage helpers: 1-click copy of `cd <worktree> && git diff` / `git status` commands, and explicit human confirmation to move back to `todo` once reviewed (never auto-running `git reset --hard` or deleting uncommitted edits).
   - Full all-language i18n coverage across every locale registered in `framework/site_assets/i18n/locales.json` (including RTL layout safety).
3. **CLI & MCP Surfaces (`framework/epic.py`, `framework/eos_mcp.py`):**
   - CLI: `epic.py diff <CARD_ID> [--epic ...]` and `epic.py reclaim <CARD_ID> --diff` (and `--json`) printing the bounded, redacted `--stat` + unified diff directly in the terminal.
   - MCP: read-only `eos_get_card_dirty_diff` tool returning the bounded, redacted diff wrapped in `<untrusted_diff>` fencing (`eos_security.fence_untrusted()`) so reviewer/coordinator agents can triage stalled partial work safely without shell-diving.

## Acceptance

- Pure `evaluate_dirty_diff_gate()` exported to `formal/lean/` via `scripts/export_eos_tables_to_lean.py` with exhaustive `decide` safety proofs (`0 sorry`, `0 axiom`) plus unit & chaos tests.
- Zero raw diff bytes or secrets ever written to Git-tracked `_eos/work/<ID>.md`, static HTML exports, or public widget bundles (enforced by tests + AST/invariant checks).
- Sensitive files (`.env*`, private keys, credentials) and secret tokens are reliably redacted; out-of-boundary worktree paths fail closed; binary/oversized diffs truncate cleanly without hanging.
- Dashboard card drawer renders the collapsible Dirty Worktree Diff panel cleanly on live `eos site serve` with 100% all-language localization parity across `framework/site_assets/i18n/locales.json`.
- CLI (`epic.py diff` / `reclaim --diff`) and MCP (`eos_get_card_dirty_diff` with `<untrusted_diff>` fencing) return identical bounded, redacted summaries.

## Key facts

- Triggered by a public community feature suggestion (X) observing that defaulting dirty reclaims to `blocked` prevents multi-agent edit collisions, and asking whether the reviewer sees the dirty diff directly on the reclaimed card.
- Today (`v1.3.1`), `reclaim_card()` in `framework/epic.py` already preserves `worktree` and `branch` on the card, moves dirty stalled cards to `blocked`, and posts up to 5 dirty filenames to the board escalation — while `eos_doctor.py` flags uncommitted worktrees. Adding live on-demand diff inspection on the card completes the triage loop cleanly without bloating tracked Markdown or leaking secrets.
- Candidate for the next release (`v1.4.0` / `EPIC_020_*`).

## History

- 2026-12-08 17:01 ET — created (deferred, tagged `next-release`) following community feedback on dirty-reclaim triage UX.
- 2026-12-08 17:10 ET — status deferred → moved. Promoted into EPIC_020_GRD/S1-02 (EOS v1.4.0)

## Remaining

- Promote into the next release epic (`EPIC_020_*` / `v1.4.0`) and write the detailed implementation spec before coding.
