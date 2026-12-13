---
id: 038_000_APL
epic: EPIC_038_APL
title: "Autopilot, Panels, Teams & Workflows Live Test Lab, Circuit-Breaker Audit & UX Discovery — Master Orchestration"
status: ready_not_started
created: "2026-12-12"
---

# `038_000_APL` — Autopilot, Panels, Teams & Workflows Live Test Lab, Circuit-Breaker Audit & UX Discovery

> **Slated / Ready to Operate (DO NOT START YET):** This epic is fully researched, designed, and DAG-wired on the board while the `v1.10.4` patch release (`EPIC_037_DDS`) completes. Do **not** claim cards or begin execution until the Project Owner explicitly starts `EPIC_038_APL`.

## 1. Executive Summary & North Star

EOS has shipped a rich autonomous execution and multi-role orchestration stack across `v1.7.0`–`v1.10.4`:
- **Autopilot v1 & v2** (`framework/cns_autopilot_kernel.py`, `framework/cns_mandates.py`, `framework/cns_control_loops.py`, opt-in `modules/autopilot/` with `3A–3D` self-heal, 4-phase crash journal, budget pacing, `<= 5s` kill-switch, and guarded Draft Auto-PR)
- **Specialist Personas (`13` built-in)**, **Named Agent Teams (`5` built-in + `human:<handle>` seats)**, **Hybrid Dialectical Panels (`6` archetypes × `7` formats)**, **Composable & Bounded-Recursive Workflows (`4` built-in + `loop evaluate`)**, and **`$0` Methodology Routing** (`framework/cns_methodologies.py`, `framework/cns_blueprints.py`)

Yet we have **never run Autopilot, Panels, Teams, Personas, Methodologies, or Composable Workflows end-to-end on real goals outside unit tests**.

**North Star:** Build a reproducible, shippable, single-repo **Test Lab** (`examples/advanced-test-lab/`, modeled directly after `examples/collision-lab/`, cleanly split internally into `--bench autopilot` and `--bench orchestration` so both benches run independently or together across integration seams), execute constrained `$0` deterministic AND bounded live LLM trials with strict stopping conditions, conduct a forensic code + UX audit across four high-risk planes, and deliver an evidence-backed remediation backlog cleanly separated into **small patch fixes (`v1.10.x`)** vs. **next feature epic (`v1.11.0+`)**.

---

## 2. Pre-Execution Code-Grounded Baseline Findings (2026-12-12 Audit)

Before writing this epic, we inspected the live codebase and identified **seven concrete hypotheses/gaps** that this epic must rigorously test and resolve:

| # | Area | Verified Codebase Anchor | Empirical Risk / Gap to Validate |
| :--- | :--- | :--- | :--- |
| **F1** | **Built-in Runner CLI & Env Auth Friction** | `modules/autopilot/runners.py:290-343`, `175-259` | Built-in `antigravity` (`agy run`), `claude-code` (`claude --print`), `codex` (`codex exec`), and `opencode` (`opencode run`) have never been tested live under `scrub_forbidden_env()` (which strips `*_API_KEY`/`*_TOKEN`). Non-interactive write permissions, auth passthrough for local/API runners, and real binary flags must be verified live. |
| **F2** | **No Periodic Status Reports or Durable Status Record** | `modules/autopilot/autopilot.py:3385-3736` | `dispatch` prints a 1-line summary or JSON and exits; there is **zero** configurable reporting cadence (`on_task_complete`, `on_goal_complete`, `on_blocker_or_question`, `hourly`, `daily`, `quiet`), zero human-readable Status Record for *"What's the status?"* queries, and zero Owner Inbox push on stop/blocker. |
| **F3** | **Circuit-Breaker & Stuck-Loop Edge Cases** | `modules/autopilot/autopilot.py:1857-2680, 3442-3462` | Strong `3A–3D` Layer-1 primitives exist, but: (a) no mid-turn idle-stdout/progress stall detector inside a 600s runner turn; (b) `dispatch_multi_wave()` line 3460 breaks ALL remaining waves on a single card failure (`if not wave_res.get("ok"): break`) even if independent cards are healthy; (c) cross-invocation poison-card re-claim loops and structured *"I stopped because X, I need Y from you, then I'll continue"* handoffs need stress-testing and clear escalation tiers. |
| **F4** | **Multi-User & Multi-Chat Concurrency Seams** | `modules/autopilot/autopilot.py:2733, 2783-2798`, `framework/cns_control_loops.py:88-94` | (a) `modules/autopilot/autopilot.py` has **zero** calls to Remote Git CAS Leases (`eos_leases.py`) for `team.mode: multi_user`; (b) concurrent local Autopilots in separate chats share `.eos-local/` (`reconcile_autopilot_crash_journal()` cross-PID behavior and per-epic vs 1-per-repo concurrency policy must be verified); (c) `TOPOLOGY_PRIMARY_DISPATCHER` returns `deny_non_authoritative_actor` whenever `/swarm` and Autopilot coexist. |
| **F5** | **Antigravity `/swarm` vs. Cross-IDE Execution** | `modules/autopilot/runners.py:326-333`, `framework/cns_control_loops.py` | Autopilot has no native bridge to launch or supervise Antigravity `/swarm` waves, nor a clear fallback specification for IDEs without `/swarm` (Claude Code, Codex, Cursor, Zed, OpenCode, Ollama/vLLM). |
| **F6** | **Discoverability & Missing `/eos-autopilot` Entry Point** | `plugins/antigravity-eos/skills/` (17 skills), `README.md`, `QUICKSTART.md` | EOS ships `/eos-plan`, `/eos-next`, `/eos-flow`, `/eos-panel`, `/eos-govern`, etc., but **zero `/eos-autopilot` slash command/skill** and no 60-second Autonomy Ladder guide. Users can easily remain unaware Autopilot exists. |
| **F7** | **Untested Panels, Personas, Methodologies, Teams & Workflows** | `framework/eos_templates/{personas,teams,workflows,blueprints}/` | `13` personas, `5` teams, `4` composable workflows (`design-to-delivery`, `full-sdlc-delivery`, `iterative-refinement-loop`, `research-to-spec`), `6` panel archetypes × `7` formats, and `loop evaluate` have unit tests but zero real end-to-end execution runs (both standalone and driven by Autopilot with `awaiting: human` shields). |

---

## 3. Child Specs & Methodology

1. **[`038_001_APL_AUTOPILOT_AND_ORCHESTRATION_TEST_LAB.md`](038_001_APL_AUTOPILOT_AND_ORCHESTRATION_TEST_LAB.md):** Architecture, directory layout, 7 constrained test suites (grouped into `--bench autopilot` and `--bench orchestration`, plus `--bench all`), hard token/cost/wall-clock stopping conditions, `$0` deterministic harness, and constrained live LLM trial methodology.
2. **[`038_002_APL_BREAKERS_REPORTING_COORDINATION_AND_UX_AUDIT.md`](038_002_APL_BREAKERS_REPORTING_COORDINATION_AND_UX_AUDIT.md):** Deep audit protocol for Periodic Status Reports & Durable Status Record, Circuit Breakers & Stop-and-Ask UX, Multi-User / Multi-Chat / `/swarm` & Cross-IDE Coordination, Discoverability & `/eos-autopilot` UX, and Patch-vs-Epic Triage Rubric.

---

## 4. Stage Architecture & DAG Overview

Live execution state lives strictly in `_eos/STATE.md` and `_eos/work/<ID>.md` (never duplicated here).

- **Stage 1 — Single-Repo Shippable Test Lab (`examples/advanced-test-lab/`):**
  - `S1-01` *(eos:work S1-01)*: Build `examples/advanced-test-lab/create_lab.py` & modular 7-suite definitions (`suites/autopilot/` for Suites 1–5 + `suites/orchestration/` for Suites 6–7, optional local bare remote for multi-user/Auto-PR).
  - `S1-02` *(eos:work S1-02)*: Build `examples/advanced-test-lab/run_lab.py` (`--mode deterministic` `$0` harness + `--mode live` constrained LLM runner with hard stopping conditions & telemetry scorecard), `examples/advanced-test-lab/README.md`, and `tests/test_advanced_test_lab.py`.
- **Stage 2 — Empirical Real Runs & 4-Plane Forensic Audit (4 parallel tracks after `S1-02`):**
  - `S2-01` *(eos:work S2-01)*: Run full `$0` deterministic matrix across all 7 suites + constrained live trials (`--budget-cap-usd`, `--max-waves`, `--timeout`) across available runners; log every real failure & metric in `evidence/EMPIRICAL_TRIAL_REPORT.md`.
  - `S2-02` *(eos:work S2-02)*: Audit circuit breakers, stuck-loop edge cases, non-annoying escalation tiers, periodic status reporting (`on_task_complete`/`on_goal_complete`/`on_blocker_or_question`/`hourly`/`daily`/`quiet`), and durable *"What's the status?"* Status Record in `evidence/BREAKERS_AND_REPORTING_AUDIT.md`.
  - `S2-03` *(eos:work S2-03)*: Audit multi-user Autopilot coordination (`.eos-board/` + Remote Git CAS Leases), multi-chat concurrent Autopilots in one IDE, and Antigravity `/swarm` vs. non-Swarm IDE orchestration in `evidence/MULTI_USER_SWARM_IDE_AUDIT.md`.
  - `S2-04` *(eos:work S2-04)*: Audit discoverability across `README.md`, `QUICKSTART.md`, handbooks, Dashboard, and slash commands; specify `/eos-autopilot` + Autonomy Ladder onboarding in `evidence/DISCOVERABILITY_AND_UX_AUDIT.md`.
- **Stage 3 — Synthesis, Triage & Remediation Backlog:**
  - `S3-01` *(eos:work S3-01)*: Produce `evidence/AUTOPILOT_READINESS_VERDICT.md`, classify every finding as **Patch (`v1.10.x`)** vs. **Next Feature Epic (`v1.11.0+`)**, card every bug (`BUG-*`) and improvement durably in EOS, and surface crisp owner decisions.
- **Stage 4 — Shippable Lab Docs Sync & Cold Verification Gate:**
  - `S4-01` *(eos:work S4-01)*: Wire `examples/advanced-test-lab/` into handbooks & `docs/VERIFICATION.md`, verify `scripts/install.py` never copies `examples/`, run `pytest`, `run_lab.py --mode deterministic`, `epic.py validate --strict`, `epic.py audit-public`, and Cold Read-Only `@verifier` (`0 P0/P1/P2`).

---

## 5. Non-Goals & Guardrails

1. **Testing & Design First — No Premature Feature Creep:** `EPIC_038_APL` builds the shippable Test Lab, runs real experiments, and produces verified specs + remediation cards. Production code changes to `framework/` or `modules/autopilot/` belong in the resulting **Patch** or **Follow-On Epic** after Owner review of `S3-01` (except if an urgent P0 test-blocking bug is discovered and explicitly approved).
2. **Strict Token & Wall-Clock Bounding:** Every live trial in `S2-01` MUST set explicit `--budget-cap-usd`, `--max-waves`, `--max-cards`, and `--timeout` stopping conditions. Never launch unbounded continuous runs during testing.
3. **Public-Safe Repo Hygiene (`repo_posture: public`):** All lab fixtures, benchmarks, and reports under `examples/advanced-test-lab/` and `specs/EPIC_038_APL/` must stay 100% synthetic/universal (zero personal credentials, tokens, private paths, or external-project data; verified via `epic.py audit-public`).
4. **Zero-Interference with `v1.10.4` (`EPIC_037_DDS`):** Do not modify `specs/EOS_HOME.md` or `EPIC_037_DDS` files while `v1.10.4` is in flight; update `specs/EOS_HOME.md` only when `EPIC_038_APL` is officially started.
