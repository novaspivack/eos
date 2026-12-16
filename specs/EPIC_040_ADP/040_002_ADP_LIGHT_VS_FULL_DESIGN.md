---
id: 040_002_ADP_LIGHT_VS_FULL_DESIGN
epic: EPIC_040_ADP
title: "Light Path vs Full/Advanced Path & Reversible Profile Upgrade Design"
status: approved
version: "2.4.0"
---

# 040_002_ADP — Light vs Full Path & Reversible Profile Upgrade

## 1. CLI Ergonomics (`cns init --profile light|full` & `cns upgrade-profile`)
- **Default (`cns init --profile light`):** Preserves zero-tax defaults (`adoption.profile: light`, `skeptic.require_different_model_family: false`, `worktree.enabled: false`, `preflight.mode: light`, `preflight.block_on: hard_only`). Zero extra prompts under `--yes`.
- **Full (`cns init --profile full`):** Configures the full governance preset cleanly in one command:
  - `adoption.profile: full`
  - `skeptic.auto_on_done: true`
  - `skeptic.require_different_agent: true`
  - `skeptic.require_different_model_family: true`
  - `worktree.enabled: true`
  - `preflight.mode: light` (`block_on: hard_only`)
- **Reversible Upgrade / Downgrade (`cns upgrade-profile <light|full> [--dry-run] [--apply] [--json]`):**
  - Default preview (`--dry-run` unless `--apply` is passed) prints the exact YAML delta on `cns/cns_repo_config.yaml`.
  - On `--apply`: writes a `0o600` backup of the previous config to `.cns-local/profile_backup_<ts>.yaml`, updates only the profile keys cleanly, and **never deletes** any `_cns/` cards, decisions, receipts, or modules when switching `full -> light`.

## 2. Front-Door Copy Discipline (Zero Bloat)
- Keep `README.md` concise (~200–225 lines): add a crisp 1-row mention of `--profile light` (default) vs `--profile full` and place **Cross-Model `Writer != Auditor` Verification** first in the optional switches list (`S1-08`).
- Document the complete Light-vs-Full configuration delta and reversible `cns upgrade-profile` workflow in `QUICKSTART.md` and `docs/INSTALLATION.md`.
