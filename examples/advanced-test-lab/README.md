# SwarmCNS™ Advanced Test Lab

A clean-room, reproducible test lab for validating SwarmCNS Autopilot execution, circuit breakers, multi-user coordination, Hybrid Dialectical Panels, specialist personas, Named Teams, Composable Workflows, and bounded loops in one disposable Git repository.

*(Nothing under `examples/` is ever copied into consumer repositories by `scripts/install.py`.)*

## Table of Contents

- [1. Architecture: One Lab Repo, Two Independent Benches](#1-architecture-one-lab-repo-two-independent-benches)
- [2. Quick Start (`$0` Deterministic Verification in Under 60 Seconds)](#2-quick-start-0-deterministic-verification-in-under-60-seconds)
- [3. The 7 Test Suites & Hard Stopping Conditions](#3-the-7-test-suites--hard-stopping-conditions)
- [4. Running Bounded Live LLM Bake-Offs (`--mode live`)](#4-running-bounded-live-llm-bake-offs---mode-live)
- [5. Live Multi-IDE & Dashboard Inspection](#5-live-multi-ide--dashboard-inspection)
- [6. 20–50 Agent Swarm Scale Simulation & Chaos Harness](#6-2050-agent-swarm-scale-simulation--chaos-harness)

---

## 1. Architecture: One Lab Repo, Two Independent Benches

The lab creates a single clean-room Git repository containing two cleanly separated test benches that can run independently or together across their integration seam:

- **Autopilot Bench (`--bench autopilot`):** Exercises autonomous execution, self-heal retries, theoretical research derivation, autonomy profiles, governance dials, 6 circuit breakers, and multi-user / multi-chat coordination across Suites 1–5.
- **Orchestration Bench (`--bench orchestration`):** Exercises Hybrid Dialectical Panels with live human seats, read-only containment across all 13 built-in personas, `$0` methodology routing, all 5 Named Teams, all 4 Composable Workflows, and bounded loop evaluation across Suites 6–7.
- **Cross-Seam Integration (`--bench all`):** Runs both benches and verifies that Autopilot respects read-only persona routing and `awaiting: owner` human gates inside team workflow epics.

[↑ Back to Top](#table-of-contents)

---

## 2. Quick Start (`$0` Deterministic Verification in Under 60 Seconds)

Run the full `$0` offline deterministic suite directly from the repository root (creates a disposable temporary Git repo, executes all 7 suites plus the cross-seam check, and prints the Telemetry Scorecard):

```sh
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

You can also run each bench independently or inspect the generated repository directly:

```sh
# 1. Create a persistent disposable lab repo (with optional bare remote)
python3 examples/advanced-test-lab/create_lab.py --output /tmp/cns-advanced-test-lab --bench all --with-bare-remote

# 2. Run only the Autopilot bench ($0 deterministic)
python3 examples/advanced-test-lab/run_lab.py --repo /tmp/cns-advanced-test-lab --bench autopilot --mode deterministic

# 3. Run only the Orchestration bench ($0 deterministic)
python3 examples/advanced-test-lab/run_lab.py --repo /tmp/cns-advanced-test-lab --bench orchestration --mode deterministic

# 4. Run the offline pytest suite
python3 -m pytest -q tests/test_advanced_test_lab.py
```

[↑ Back to Top](#table-of-contents)

---

## 3. The 7 Test Suites & Hard Stopping Conditions

### Bench A — `--bench autopilot` (Suites 1–5)

| Suite | Lab Epic | What It Exercises | Hard Stopping Condition |
| :--- | :--- | :--- | :--- |
| **1. Engineering & Self-Heal** | `EPIC_001_ENG` | Multi-wave worktree edits on `app/rate_limiter.py`, seeded failing test -> `3A` self-heal fix, 4-phase journal, `ResultsLedger`, Cross-Model Verifier. | `max_waves=2`, `max_self_heal_retries=2`, `max_cards=3`, `timeout=180s`, `budget_cap=$1.00`. |
| **2. Theoretical Research & Derivation** | `EPIC_002_RES` | Weighted multi-queue allocation proof (`research/problem.md`), deterministic 200-trial counterexample verifier (`research/verify_derivation.py`), `research_lab` read-only personas, `DEC-*` gate. | `max_waves=3`, `max_cards=4`, `timeout=180s`, `budget_cap=$1.50`. |
| **3. Autonomy Levels & Governance Dials** | `EPIC_003_AUT` | `basic` profile denial, `engineer` + Canary Wave-1 clamp, `canary-unlock` multi-wave, Policy Studio `shadow` vs `enforced`, `DEC-*`, `wait-human` / `resume-human`. | `max_waves=2`, `max_cards=5`, `timeout=120s`, `budget_cap=$1.00`. |
| **4. Circuit Breakers & Chaos** | `EPIC_004_BRK` | `3A` identical failure oscillation stop, 3-wave inverse-patch churn halt, `owns_paths` rejection + `cns rewind`, budget bands (`green -> red`), cyclic deadlock halt, `<= 5s` kill-switch. | `timeout=30s` per fault; kill-switch `<= 5.0s`. |
| **5. Multi-User & Multi-Chat Coordination** | `EPIC_005_CRD` | Two concurrent OS processes racing on `S1-01`, sibling clones (`alice`, `bob`) testing Remote Git CAS Leases, board `--kind consult`, and `/swarm` topology authority gating. | `timeout=60s`, 0 double-claims, 0 corrupted cards. |

### Bench B — `--bench orchestration` (Suites 6–7)

| Suite | Lab Epic | What It Exercises | Hard Stopping Condition |
| :--- | :--- | :--- | :--- |
| **6. Dialectical Panels, 13 Personas & Methodologies** | `EPIC_006_PNL` | All 6 panel archetypes & 7 formats, `human:<handle>` seats & `awaiting` shielding, `can_edit_code: false` containment across all 13 personas, `$0` methodology recommendation & trap skill adjudication. | `rounds=3`, `max_cards=6`, `timeout=120s`, `budget_cap=$1.00`. |
| **7. Composable Workflows, 5 Teams & Bounded Loops** | `EPIC_007_WFT` | All 5 Named Teams (`human:<handle>` seat check), all 4 Composable Workflows (`workflow plan` depth checks), and `loop evaluate --stalled` -> `--passed` + escalation to `dialectical-panel`. | `max_iterations=2`, `max_waves=2`, `timeout=120s`, `budget_cap=$1.00`. |

[↑ Back to Top](#table-of-contents)

---

## 4. Running Bounded Live LLM Bake-Offs (`--mode live`)

Live mode is strictly fail-closed and refuses to launch unless explicit stopping bounds (`--budget-cap-usd`, `--max-waves`, `--timeout`) are supplied. Any budget above `$10.00` also requires `--allow-high-budget`.

Supported live runners are `codex`, `claude-code`, `antigravity`, `opencode`, and `custom-local`.

```sh
# Run Suite 1 against a live runner with strict budget and wave caps
python3 examples/advanced-test-lab/run_lab.py \
  --repo /tmp/cns-advanced-test-lab \
  --bench autopilot \
  --suite s1_engineering_selfheal \
  --mode live \
  --runner codex \
  --budget-cap-usd 1.00 \
  --max-waves 2 \
  --max-cards 3 \
  --timeout 180 \
  --max-wall-minutes 10 \
  --scorecard-json /tmp/scorecard.json \
  --scorecard-md /tmp/scorecard.md
```

[↑ Back to Top](#table-of-contents)

---

## 5. Live Multi-IDE & Dashboard Inspection

To inspect the generated lab epics, DAGs, panel cards, and live Autopilot state in the local SwarmCNS Dashboard:

```sh
cd /tmp/cns-advanced-test-lab
python3 cns/epic.py validate --strict --all
python3 cns/epic.py site serve --writable --port 8770
```

[↑ Back to Top](#table-of-contents)

---

## 6. 20–50 Agent Swarm Scale Simulation & Chaos Harness

Benchmark real POSIX `flock` CAS claim contention, monotonic `claim_epoch` fencing, `strict_path_locks`, high-throughput `.cns-board/` messaging, and chaos fault recovery across 20 to 50 concurrent OS processes at `$0`:

```sh
# 20-agent default scale benchmark
python3 examples/advanced-test-lab/scale_sim.py --agents 20 --cards 40 --seed 42 --json

# 50-agent stress + chaos fault-injection benchmark
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# Offline scale regression tests
python3 -m pytest -q tests/test_swarm_scale_sim_v21.py
```

[↑ Back to Top](#table-of-contents)
