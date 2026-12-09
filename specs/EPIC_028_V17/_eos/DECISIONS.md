# EOS `v1.7.0` (`EPIC_028_V17`) — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the seven fields below.

## D-20261209-01 — Authorize EOS v1.7.0 (EPIC_028_V17) Execution Directly After v1.6.0

- **date/time (ET):** 2026-12-09 09:30
- **by:** Project Owner
- **decision:** Immediately following the live shipment of EOS `v1.6.0`, execute and ship minor release **EOS `v1.7.0`** under unified 3-wave epic **`EPIC_028_V17`** (`12` strictly disjoint cards, 100% Free / AGPL-3.0, zero new runtime dependencies): (1) Layer-1 Immutable Autopilot Safety Kernel (`framework/eos_autopilot_kernel.py`) with `allow:`/`deny:` monotonicity, Green/Amber/Orange/Red budget pacing, symmetric Positive+Negative `ResultsLedger`, strict memory decoupling (`StartupContextMiddleware`), and out-of-process stdio JSON-RPC Composable Middleware SPI; (2) Zero-Token Local Reactive Reflex Tree (`framework/eos_reflex.py`); (3) Admitted Skill & Rule Library (`framework/eos_skills.py`); (4) Native EOS ACP Adapter (`framework/eos_acp.py`); (5) Opt-in `modules/autopilot/` (`basic`/`engineer` profiles, isolated worktrees, rewind, `5s` watchdog) + Local Agent Registry & `<= 5s` Global Kill-Switch; and (6) 5 new Lean 4 `decide` modules (`31 -> 36`), `EOSAutopilotKillSwitch.tla` (`Fixed`+`Buggy`), 14-language RTL Dashboard UI (`modules.autopilot`), and full `docs/RELEASE_PLAYBOOK.md` Gates 0–6 verification.
- **verbatim:** `Okay, I want you to run right into 1.7 after you ship 1.6. And then ship 1.7. If 1.7 hasn't gone through its crucibles and if it isn't fully designed, you can do that now to prepare it while we're working on 1.6.`
- **rationale:** Builds directly on shipped `v1.6.0` primitives (`eos_recall`, `eos_triggers`, `eos_bakeoff`, `eos_sim`, `eos_worktree`, `eos_rewind`) with a formally verified safety kernel and process-isolated plugin boundary.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner authorization (`2026-12-09 09:29–09:30 ET`) + 2-lens read-only Crucible completed in parallel with `v1.6.0`.

## D-20261209-02 — Fold v1.7.0 GitHub Repo-Page Overhaul, Self-Dogfooding PR Proof Badge, Full 23-PNG Screenshot Refresh & GitHub About Box Updates into v1.7.0

- **date/time (ET):** 2026-12-09 11:48
- **by:** Project Owner
- **decision:** Approved all 3 launch-polish decisions for `v1.7.0`: (1) Fold into `S3-02`/`S3-03` the `README.md` above-the-fold overhaul + 14-file `docs/i18n/` sync, `CHANGELOG.md` & `release.yml` crisp `v1.7.0` intro, `.gitattributes` (`specs/** linguist-documentation`), self-dogfooding `.github/workflows/eos-pr-proof.yml` (40-char SHA pinned) + `Verified by EOS` badge, full refresh of all 23 live Dashboard PNGs in `docs/images/` at `1440×900 @2x` against a synthetic `v1.7.0` demo fixture + new `docs/images/dashboard-autopilot.png` + new `1280×640` `docs/images/eos-social-preview.png` (preserving `eos-cover.png` & `metaswarm-live-negotiation.jpg`); (2) Apply GitHub repo About box updates (description, homepage `https://www.novaspivack.com/technology/introducing-eos-epic-operating-system`, and 20 topics) via GitHub API when `v1.7.0` ships; (3) Hold public starter Discussions (3 threads) and `good first issue` starter Issues until immediately after `v1.7.0` is live for exact copy preview.
- **verbatim:** `all decisions approved`
- **rationale:** All 23 live Dashboard PNGs dated back to `v1.0.0` (Dec 6) before `v1.1`–`v1.7` UI evolution; updating README top, self-dogfooding PR Proof, About box metadata, and live screenshots together gives `v1.7.0` an accurate, high-impact public launch page.
- **supersedes:** []
- **amends:** [D-20261209-01]
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner approval (`2026-12-09 11:47–11:48 ET`) following audit of `/Users/nova/Downloads/repo-updates-v1.7.md` and `docs/images/`.
