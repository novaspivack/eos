---
id: 038_001_APL
epic: EPIC_038_APL
title: "Autopilot & Orchestration Test Lab Architecture and Constrained Trial Methodology"
status: ready_not_started
created: "2026-12-12"
---

# `038_001_APL` — Single-Repo Shippable Test Lab & Constrained Trial Methodology

## 1. Design Principle: One Shippable Repo, Two Modular Benches (`examples/advanced-test-lab/`)

Modeled directly after `examples/collision-lab/` (and excluded from consumer installs by `scripts/install.py`), `examples/advanced-test-lab/` ships inside `swarmcns/swarmcns` so maintainers and SwarmCNS users can reproduce every test locally in under 60 seconds.

To preserve **single-repo simplicity** while allowing **independent execution** of Autopilot tests vs. Panels/Personas/Teams/Workflows tests (and testing their cross-seam integration!), the lab uses one generator with two clean modular bench namespaces:

```text
examples/advanced-test-lab/
├── README.md                          # Clean-room quickstart + live trial prompts (like collision-lab)
├── create_lab.py                      # Generates 1 disposable Git repo (+ optional local bare remote)
├── run_lab.py                         # Executes --mode deterministic ($0) or --mode live (capped)
└── suites/
    ├── autopilot/                     # --bench autopilot (Suites 1-5)
    │   ├── s1_engineering_selfheal.py # EPIC_001_ENG
    │   ├── s2_research_breakthrough.py# EPIC_002_RES
    │   ├── s3_autonomy_dials.py       # EPIC_003_AUT
    │   ├── s4_breakers_chaos.py       # EPIC_004_BRK
    │   └── s5_multi_user_coord.py     # EPIC_005_CRD
    └── orchestration/                 # --bench orchestration (Suites 6-7)
        ├── s6_panels_personas.py      # EPIC_006_PNL
        └── s7_workflows_teams.py      # EPIC_007_WFT
```

> **Optional Split Seam:** Because `suites/autopilot/` and `suites/orchestration/` share zero hardcoded coupling, if the Project Owner prefers two standalone folders (`examples/advanced-test-lab/` and `examples/orchestration-lab/`), `suites/orchestration/` can be promoted to its own folder with zero redesign. Default recommendation: keep unified so `--bench all` tests the critical integration seam (*Autopilot driving a Team's Composable Workflow that includes a Dialectical Panel and read-only Personas*).

---

## 2. The 7 Constrained Test Suites & Stopping Conditions

Every suite defines (a) a concrete goal, (b) deterministic verification criteria, (c) explicit stopping conditions, and (d) exact EOS subsystems exercised.

### Bench A — `--bench autopilot` (Suites 1–5)

| Suite | Lab Epic | Goal & Scenario | Subsystems Exercised | Hard Stopping Condition |
| :--- | :--- | :--- | :--- | :--- |
| **1. Engineering & Self-Heal** | `EPIC_001_ENG` | Implement a small Python feature (`app/rate_limiter.py`) + fix a deliberately seeded failing edge-case test so `3A` self-heal must diagnose the failure, patch, pass `VERIFYING_LOCAL`, and clear Cross-Model `@verifier`. | `eos dispatch --multi-wave --self-heal`, isolated `eos_worktree`, 4-phase journal (`CLAIMED → RUNNING → VERIFYING_LOCAL → CROSS_MODEL_AUDITING → DONE`), `ResultsLedger`, diff-size breaker. | `max_waves=2`, `max_self_heal_retries=2`, `max_cards=3`, `timeout=180s`, `budget_cap_usd=1.00`. Stops on `pytest` 100% pass + fresh `HEAD` receipt or retry exhaustion. |
| **2. Theoretical Research & Breakthrough Derivation** | `EPIC_002_RES` | Solve a constrained non-CRUD theoretical problem: e.g., derive & verify a tight upper/lower bound or closed-form optimal schedule for a synthetic multi-queue resource-allocation problem (`research/problem.md`), using `breakthrough-discovery` (4-bin foundations, Assumption Ledger, kill-test counterexample check) and a deterministic Python verifier (`research/verify_derivation.py`) that checks algebraic identities and randomized counterexample trials. | `research_lab` team, `scientist` + `breakthrough_strategist` + `researcher` personas (`can_edit_code: false` writing only to `docs/research/**` / `specs/**/reports/**`), `DEC-*` hypothesis selection, `StartupContextMiddleware` methodology injection. | `max_waves=2`, `max_cards=4`, `timeout=180s`, `budget_cap_usd=1.50`. Stops when `verify_derivation.py` confirms 0 counterexamples + proof sketch passes rubric, or `DEC-*` blocks for human review. |
| **3. Autonomy Levels & Governance Dials Matrix** | `EPIC_003_AUT` | Progressively step through every autonomy level on identical small tasks: (a) `basic` profile (no worktree spawn/external runner), (b) `engineer` + Canary (`max_workers=1, max_waves=1`), (c) `canary-unlock` + `multi-wave` (`max_workers=2, max_waves=2`), (d) Policy Studio `shadow` mode (verdicts logged to `.eos-local/shadow_audit.jsonl`, not blocking) vs `enforced` mode, (e) blocking `DEC-*` + `wait-human` / `resume-human` pause & resume. | `eos_autopilot_kernel.py` profiles, `eos_mandates.py` (`shadow`/`enforced`, `mandate_epoch`, 8 dials), `eos_human_wait.py`, Canary & Cooloff state machines. | `max_waves=2`, `max_cards=5`, `timeout=120s`, `budget_cap_usd=1.00`. Each tier asserts exact expected `gate_reason` / `outcome` before advancing. |
| **4. Circuit Breakers, Chaos & Emergency Stop** | `EPIC_004_BRK` | Deliberately trigger 6 failure/abuse conditions: (1) poison card producing identical test failure twice → `3A` failure-signature oscillation stop; (2) 3-wave inverse-patch churn → `wave_history.json` halt; (3) worker attempting to edit `owns_paths`-violating or `protected_paths` file → Layer-1 block + `eos rewind`; (4) budget crossing `green → amber → orange → red`; (5) cyclic `reflex → autopilot → fail → rewind → reflex` → `halt_cyclic_deadlock`; (6) mid-run `eos kill-switch trigger` → `<= 5s` `os.killpg` + `EOS_RUN_TOKEN` sweep + crash-journal reconciliation. | `watchdog.py`, `eos_autopilot_kernel.py`, `eos_v19_gates.py`, `eos_control_loops.py`, `eos_reflex.py`, `eos_rewind.py`. | Strict `timeout=30s` per fault injection; kill-switch must terminate & quiet-check in `<= 5.0s`. |
| **5. Multi-User & Multi-Chat Coordination** | `EPIC_005_CRD` | (a) Two concurrent local `eos dispatch` processes (simulating two separate IDE chats on one machine) racing on a 4-card epic; (b) two simulated human users (`alice`, `bob`) in two sibling clones synced via a local bare Git remote (`--with-bare-remote`) testing `.eos-board/` refs, `flock` CAS, Remote Git CAS Leases (`eos lease`), and `--kind consult`; (c) active `/swarm` presence + Autopilot dispatch testing `evaluate_control_loop_authority_gate` topology arbitration. | `eos_board.py`, `eos_leases.py`, `eos_control_loops.py`, `eos_worktree.py`, `modules/autopilot/autopilot.py`. | Barrier-synchronized 2-process / 2-clone race with `timeout=60s`, verifying 0 double-claims, 0 corrupted cards, and documenting every real coordination gap. |

### Bench B — `--bench orchestration` (Suites 6–7)

| Suite | Lab Epic | Goal & Scenario | Subsystems Exercised | Hard Stopping Condition |
| :--- | :--- | :--- | :--- | :--- |
| **6. Hybrid Dialectical Panels, 13 Personas & Methodologies** | `EPIC_006_PNL` | (a) Materialize and execute 3 distinct panel archetypes (`genius_team`, `tiger_team`, `user_panel`, plus plan/format validation for `management_team`, `board_of_directors`, `expert_panel`) across `interactive`, `batch`, and `hybrid` turn modes with live `human:<handle>` Moderator/Participant seats; verify Autopilot **never** auto-claims `awaiting: human` panel turns; (b) test mechanical `can_edit_code: false` containment across all **13** built-in personas (positive valid non-code write + negative `.py` write refusal + zero-diff audit for `security_auditor` / `backlog_curator`); (c) run `$0` `methodology recommend` and `adjudicate_skill_against_policy` with trap/policy conflict fixtures. | `epic.py panel formats|plan|apply`, `epic.py personas catalog|show|enable|disable`, `is_safe_non_code_path()`, `eos_methodologies.py`, `StartupContextMiddleware`. | `rounds=3` (minimum valid panel depth), `max_cards=6`, `timeout=120s`, `budget_cap_usd=1.00`. |
| **7. Composable Workflows, 5 Named Teams & Bounded Loops** | `EPIC_007_WFT` | (a) Enable & verify all **5** built-in Named Teams (`core_delivery`, `design_studio`, `product_discovery`, `program_governance`, `research_lab`) including `human:<handle>` lead/member injection; (b) `workflow plan` + `workflow apply --enable-personas` across all **4** built-in composable workflows (`research-to-spec`, `full-sdlc-delivery`, `design-to-delivery`, `iterative-refinement-loop`) verifying DAG expansion, cycle/depth caps, and team inheritance; (c) execute `iterative-refinement-loop` through both `--passed` exit contract and `--stalled` escalation (`epic.py loop evaluate`) into `dialectical-panel`; (d) cross-seam test (`--bench all`): dispatch Autopilot on a `research_lab` workflow epic and verify persona routing + human-seat shielding end-to-end. | `epic.py teams`, `epic.py workflow list|show|plan|apply`, `epic.py loop evaluate`, `eos_blueprints.py`, Autopilot persona/model routing. | `max_iterations=2`, `max_waves=2`, `timeout=120s`, `budget_cap_usd=1.00`. |

---

## 3. Two Execution Modes (`$0` Deterministic + Constrained Live LLM)

1. **Mode 1 — `--mode deterministic` (`$0.00`, CI-Ready, `< 60s`):**
   - Uses custom local Python test runners registered strictly inside the disposable lab's `.eos-local/autopilot_runners.json` (never touching user `~/.eos/`).
   - Unlike the trivial built-in `mock` runner (which prints 1 line and makes 0 edits), the lab's deterministic runners perform **real Git worktree edits**, **real test failures on attempt 0 followed by real fixes on self-heal attempt 1**, **real mathematical verification artifact creation**, **real deliberate `owns_paths` violations**, **real hanging subprocesses for `<= 5s` kill-switch timing**, and **real `--kind consult` board replies**.
   - Runs cleanly in `pytest` (`tests/test_advanced_test_lab.py`) and in GitHub Actions with zero API keys and zero network access.
2. **Mode 2 — `--mode live` (Constrained Real LLM / Real IDE Bake-Off):**
   - Invokes real installed runners (`codex`, `claude-code`, `antigravity`, `opencode`, or `custom-local` e.g. Ollama/OpenRouter) against selected suites (`--suite s1_engineering_selfheal`, `--suite s2_research_breakthrough`, `--suite s6_panels_personas`, `--suite s7_workflows_teams`).
   - Enforces hard pre-flight guardrails before spawning:
     - `--budget-cap-usd` (default `$2.00`, hard-refuses if omitted or `> $10.00` without `--allow-high-budget`)
     - `--max-waves` (default `2`), `--max-cards` (default `3`), `--timeout` (default `180s`), `--max-wall-minutes` (default `15`)
   - Captures a structured **Telemetry Scorecard** (`scorecard.json` + `scorecard.md`): runner argv/env compatibility, exit code, wall seconds, waves executed, self-heal retries, files/LOC changed, `why_stopped`, and human-readable pass/fail/friction notes.

---

## 4. Verification & Ship Criteria (`S1-01`, `S1-02`, `S2-01`, `S4-01`)

- `python3 examples/advanced-test-lab/create_lab.py --output /tmp/eos-advanced-test-lab` creates a clean-room repo passing `epic.py validate --strict` across all 7 lab epics.
- `python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json` exits `0` in `< 60s` at `$0.00` and produces a full scorecard verifying both Autopilot and Orchestration benches.
- `python3 -m pytest tests/test_advanced_test_lab.py -q` passes 100% offline.
- `scripts/install.py` verified to NEVER copy `examples/advanced-test-lab/` into consumer repos.
- `S2-01` runs both Mode 1 (all 7 suites) and Mode 2 (available real runners under strict caps) and logs every finding with exact reproduction commands in `specs/EPIC_038_APL/evidence/EMPIRICAL_TRIAL_REPORT.md`.
