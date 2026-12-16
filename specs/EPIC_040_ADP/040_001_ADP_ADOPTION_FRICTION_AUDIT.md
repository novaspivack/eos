---
id: 040_001_ADP_ADOPTION_FRICTION_AUDIT
epic: EPIC_040_ADP
title: "Light-vs-Full Adoption Friction Audit (Post-v2.2.2 Baseline)"
status: approved
version: "2.4.0"
---

# 040_001_ADP — Light-vs-Full Adoption Friction Audit

## 1. Executive Summary
Following the `v2.2.2` README overhaul (`README.md` streamlined to ~204 lines), the front door is much cleaner, yet five concrete adoption-friction seams remain across `QUICKSTART.md`, `docs/INSTALLATION.md`, `framework/cns_init.py`, `framework/cns_doctor.py`, and the Dashboard first-run banner stack (`framework/site_assets/app.js`).

## 2. File:Line Friction Inventory
1. **Stale MCP tool counts & legacy `eos` tokens in onboarding docs/CLI:**
   - `QUICKSTART.md:309-314` and `docs/INSTALLATION.md:160,183` still cite older MCP counts instead of live counts.
   - `QUICKSTART.md:34,40,61,343`, `docs/INSTALLATION.md:211`, `framework/cns_init.py:842,850,1445,1558,1574,1582`, and `framework/epic.py:19494,19502` still emit legacy `"EOS init"` / `"EOS Dashboard"` strings.
2. **Install-path mismatch (`pip install swarmcns` vs `scripts/install.py`):**
   - `README.md:97-100` and `docs/INSTALLATION.md:44-51` lead with `pip install swarmcns` + `cns init --repo .`, whereas `QUICKSTART.md:61-83` still leads with cloning and running `scripts/install.py`.
3. **No explicit Light vs Full profile in `cns init`:**
   - `framework/cns_init.py:1562-1595` asks multi-line interactive prompts (`cross_model` + 4-line background services) without offering a single clean `--profile light|full` flag or a reversible `cns upgrade-profile` command.
4. **Silent `require_different_model_family: false` (`S1-08` overlap):**
   - `framework/cns_init.py:878-887,1569` leaves cross-model QA silently disabled under `--yes` / non-TTY runs; `cns doctor` and `cns verify` emit no discoverable opt-in hint when it is off.
5. **Fragmented UI dismissals & stacked Dashboard banners:**
   - `framework/site_assets/app.js:557-627` uses 6 separate storage keys with no shared CLI `.cns-local/` dismissal state, and `framework/site_assets/index.html:199-205` + `app.js:1555-1748` can stack multiple advisory banners simultaneously on first run.

## 3. Light Path vs Full/Advanced Path Capability Map
- **Light Path (Default, zero-tax 5-minute start):** `cns init` (`--profile light`), atomic cards + `owns_paths` claim locks, cross-chat/IDE `.cns-board/` + `cns ambient`, `cns verify` receipts, `cns preflight` Tier 1 Light, `cns find`/`cns today`/`cns recall`, and local Dashboard.
- **Full / Advanced Path (Opt-in 1-command upgrade):** Cross-model `Writer != Auditor` enforcement (`require_different_model_family: true`), isolated Git worktree mode (`worktree.enabled: true`), optional `modules/` (Autopilot, Experiments, Releases, Trackers), specialist personas/teams/workflows/panels, Plan/QA gates + Devcontainer QA harness, and Model Router.
