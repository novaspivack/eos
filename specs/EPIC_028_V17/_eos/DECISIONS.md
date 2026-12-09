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
- **source:** Project Owner approval (`2026-12-09 11:47–11:48 ET`) following audit of the `v1.7.0` GitHub repo-page draft and `docs/images/`.

## D-20261209-03 — Encode Universal Post-Verification Drift Invalidation Rule (No Unverified Late Tack-Ons) into EOS Structure & Release Playbook

- **date/time (ET):** 2026-12-09 11:57
- **by:** Project Owner
- **decision:** Encode as a permanent, universal EOS structural invariant (both inside `novaspivack/eos` and shipped to all consuming projects via `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `docs/RELEASE_PLAYBOOK.md`, `AGENTS.md`, `eos-workflow` skills, and `framework/EOS_ASSISTANT_KNOWLEDGE.md`): any code, workflow, config, policy, or UI change tacked on *after* verification, a Cross-Seam Bug Hunt, or a Cross-Model `@verifier` PASS **invalidates** that prior audit receipt. Before releasing or marking `done`, the team MUST re-run verification and a fresh Cold Cross-Model `@verifier` + Cross-Seam audit covering the post-audit delta against the final `HEAD`.
- **verbatim:** `Remember, if we tack on any last-minute features in any release after we already ran verification and the cross-model verification (or checking seams for bugs), if we've added things after that, we need to run those checks again. Add that to our development process. In general, that's probably something that should be a rule in EOS, because you don't want to verify and check for bugs, and then you add some things, and you didn't verify and check for bugs, and then you release. That's a safety catch that should be in the EOS structure, not only for us.`
- **rationale:** Prevents unverified late additions from bypassing Skeptic QA, cross-seam audits, and receipt `HEAD`-freshness guarantees right before shipping.
- **supersedes:** []
- **amends:** [D-20261209-01]
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner standing architectural directive (`2026-12-09 11:56 ET`).

## D-20261209-04 — SuperPlane Integration Recipe + Positioning in v1.7.0 and 4-Item v1.8.0 Roadmap Deferral

- **date/time (ET):** 2026-12-09 11:57
- **by:** Project Owner
- **decision:** (1) Fold `examples/integrations/superplane-verified-by-eos.md` (`Verified by EOS` as a required PR check inside `.superplane/main.yml`) and the sharp local-vs-hosted software factory positioning contrast in `README.md` into `v1.7.0` (`S3-02`); (2) Defer the 4 heavier feature items (`$0` Mechanical Card Readiness Scoring `ready --score`, PR Proof 1-line Merge Confidence summary, single-file `eos_factory.yaml` + `export|plan|apply`, and multi-repo cross-linked cards + schedule/inbound-webhook triggers) cleanly to `v1.8.0` (tracked privately in `internal/private/COMPETITORS/_eos/work/CMP-01.md`).
- **verbatim:** `And yes, in the decisions, both 1 and 2 are approved.`
- **rationale:** Captures high-leverage SuperPlane distribution and clear positioning immediately in `v1.7.0` with zero code risk while keeping `v1.7.0` focused and shipping cleanly today.
- **supersedes:** []
- **amends:** [D-20261209-02]
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner approval (`2026-12-09 11:57 ET`).

## D-20261209-05 — Standing Upstream Generalization & Productization Rule (EOS Repo Maintenance)

- **date/time (ET):** 2026-12-09 12:16
- **by:** Project Owner
- **decision:** Adopt as a permanent standing rule in `AGENTS.md` (EOS repository maintenance): any local development practice, rule, helper, verification check, or methodology developed or refined while building EOS that would benefit external teams MUST be evaluated for abstraction and inclusion in EOS itself (rules, Doctor checks, CLI/MCP/Dashboard, or handbooks) — and whenever worthwhile, durably carded into the current or next release rather than left as a local-only habit.
- **verbatim:** `As a standing rule, any development practice that we develop here locally that we think would benefit others should be evaluated for inclusion in the EOS repo itself that others would get. That includes rules or helpers or other processes or methodologies. Anything that we find useful that we think we could abstract, generalize, and share through EOS should be evaluated and then carded, if so, and added to the release or a release.`
- **rationale:** Turns our own real-world dogfooding of EOS into a continuous product-quality flywheel for every EOS user.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner standing rule directive (`2026-12-09 12:15 ET`).

## D-20261209-06 — Human-Readable Epic, Spec & Release Summaries in Chat & Terminal (EOS Rule Shipped in v1.7.0)

- **date/time (ET):** 2026-12-09 12:28
- **by:** Project Owner
- **decision:** Ship as a universal EOS communication rule in `v1.7.0` (`instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `eos-workflow` skills): whenever referencing, listing, or summarizing any epic, spec, or release in chat or terminal, always include (1) a crisp 1-sentence catchphrase explaining what it is about, (2) plain-English bullet points of what it does, and (3) a drill-down footer with the epic/card ID, clickable local Dashboard/file link, and copyable CLI inspect command.
- **verbatim:** `whenever we make an epic or a release, we need two things: 1. For epics, we need a single sentence, kind of a catchphrase... 2. When you list epics, a human-readable description of what the epic does with bullet points. The same thing for releases is useful... include the epic number, a link to the card that they can click on, on the dashboard, or a terminal command as well, in the footers. This can be a rule that ships in the 1.7 release as well...`
- **rationale:** Eliminates opaque bare epic/card IDs in chat and terminal so humans get instant clarity plus 1-click drill-down to full detail.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner standing rule directive (`2026-12-09 12:27 ET`).
