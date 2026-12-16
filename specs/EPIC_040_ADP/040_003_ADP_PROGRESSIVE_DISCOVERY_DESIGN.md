---
id: 040_003_ADP_PROGRESSIVE_DISCOVERY_DESIGN
epic: EPIC_040_ADP
title: "Quiet Dismissible Anti-Nagging JIT Discovery Hints Design"
status: approved
version: "2.4.0"
---

# 040_003_ADP — Quiet, Dismissible Anti-Nagging JIT Discovery Hints

## 1. Anti-Nagging Invariants
1. **Silent in automation:** Never emit hints when `--json`, `--quiet`, `--no-hints`, `CI=1`, or `not sys.stdout.isatty()` (except explicit `cns init` / `cns doctor` summary line for `S1-08` when not dismissed).
2. **Strict rate limits:** At most `1` single-line hint per CLI invocation; global cooldown `>= 24h` between passive JIT hints; auto-retire any hint after `shown_count >= 3`.
3. **Permanent 1-command dismissal:** Local `0o600` state at `.cns-local/hints_state.json`:
   ```json
   {
     "schema_version": 1,
     "global_last_shown_epoch": 0,
     "hints": {
       "cross_model_qa": {"dismissed": false, "shown_count": 0, "last_shown_epoch": 0}
     }
   }
   ```
   Managed via `cns hints list`, `cns hints dismiss <hint_id|--all>`, and `cns hints reset`.

## 2. Coordinated Trigger Catalog (Including `S1-08`)
- `cross_model_qa` (`S1-08`): Shown on `cns init` / `cns doctor` (and optionally `cns verify` when TTY) if `skeptic.require_different_model_family` is `false`. Automatically silenced once enabled or dismissed.
- `preflight_cross_epic`: Shown when a user works across `>= 2` active epics without `preflight` enabled.
- `worktree_parallel`: Shown when `>= 2` cards are `in_progress` in the same repo with `worktree.enabled: false`.
- `full_profile_upgrade`: Shown after a repo completes its first epic in `light` profile, pointing to `cns upgrade-profile full --dry-run`.

## 3. Dashboard Single-Banner Cap
- Consolidate Dashboard tip dismissals in `localStorage` (`cns_jit_hints_v1`, dual-reading legacy dismissal keys) and cap non-critical advisory banners to at most `1` visible at a time (`serverRestart` > `globalTrustAlert` > `whatsNew` > `registration` > `jitTip`).
