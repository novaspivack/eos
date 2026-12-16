# Autopilot Safety Kernel, Reactive Reflexes, Admitted Skills & ACP Handbook

Run bounded, human-governed Autopilot dispatching (`cns dispatch`) with mechanical capability caps, Green/Amber/Orange/Red budget pacing, `$0` local reactive reflexes (`cns reflex`), SHA-256-pinned skills (`cns skills`), ACP editor connections (`cns acp serve`), and a deterministic `<= 5s` global kill-switch (`cns kill-switch`). This guide serves both agent builders seeking safe automation defaults and platform engineers configuring SwarmCNS™'s Layer-1 Safety Kernel and opt-in `modules/autopilot/` dispatcher.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
   - [Safe Verification via Advanced Test Lab (`examples/advanced-test-lab/`)](#safe-verification-via-advanced-test-lab-examplesadvanced-test-lab)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

Autonomous coding loops fail in predictable ways: an agent burns through a token budget retrying a failing command, edits protected safety files, or runs unsupervised in the background without a reliable stop button. SwarmCNS solves this by splitting its automation stack into two strict layers:

- **Layer 1 — Immutable Mechanical Safety Kernel (Always On):** Ships in core `framework/` (`cns_autopilot_kernel.py`, `cns_reflex.py`, `cns_skills.py`, `cns_acp.py`). It enforces default-deny capability lattices, daily USD spend bands, protected-path locks, `$0` local reflex filtering, and a `<= 5s` process-group kill-switch — none of which can ever be weakened by agents, skills, or plugins.
- **Layer 2 — Opt-In Local Autopilot Dispatcher (Off by Default):** Lives in `modules/autopilot/` (`--with-module autopilot`). Unless explicitly installed and enabled in `cns/cns_repo_config.yaml`, SwarmCNS never spawns autonomous background workers.

> [!TIP]
> **Smart 3-Tier Model Routing (Keep Continuous Runs Fast & Affordable)**
>
> You stay in full control of which models power each stage of your workflow. To keep continuous Autopilot loops fast and cost-effective without sacrificing verification quality, consider pairing SwarmCNS's mechanical gates with a 3-tier routing strategy:
>
> 1. **`$0` Deterministic Layer:** Use `cns reflex` and `wake_on:` triggers for polling, queue scanning, and triage filtering at zero LLM token cost before any model wakes up.
> 2. **Local or Cost-Optimized Hosted Models for Continuous Loops:** Consider routing long, unattended Autopilot implementation loops to **locally hosted models** (such as Ollama, LM Studio, or vLLM) or **cost-optimized hosted models** (such as DeepSeek or OpenRouter Flash/mini tiers) rather than expensive frontier models — always your choice.
> 3. **Frontier Models for High-Leverage Judgment:** Reserve frontier models for architecture and specification design (`/cns-design`), tricky multi-file debugging, and independent cross-model `@verifier` audits (`Writer != Auditor`).

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role or Scenario | Trigger Event | How SwarmCNS Autopilot & Safety Kernel Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Solo Developer Running Overnight Fixes** | Queue of ready bug/feature cards before logging off | Enables `modules/autopilot/` with `engineer` profile, isolated Git worktrees, and a strict USD daily cap | Workers stay inside `owns_paths`, downshift automatically at `60%` spend (`amber`), and halt at `>= 95%` (`red`) |
| **Platform Lead Eliminating Idle Polling Burn** | Background watchers waking LLMs on noisy board events | Routes board, verify, and budget checks through `$0` `cns reflex` rules | Only actionable `addressed`, `failed`, or `approval` events trigger wakes; `local_noop` noise costs `$0.00` |
| **Team Lead Curating Proven Agent Skills** | An agent discovers a faster test or lint checklist | Captures it as a quarantined Stage-1 observation, runs `epic.py verify` + `cns_bakeoff`, then admits with SHA-256 pinning | Proven skills promote safely while trap-scanning blocks any attempt to alter `framework/` or `master_policy.yaml` |
| **Editor Integration (Zed / ACP Clients)** | Connecting an ACP-compatible editor to SwarmCNS | Launches `cns acp serve --mode readonly --exclude-private` | Enforces mode ceilings, strict stdout JSON-RPC purity, and `<untrusted_*>` peer fencing |
| **Operator Emergency Intervention** | A worker behaves unexpectedly or hits external rate limits | Runs `cns kill-switch trigger` or clicks **Emergency Stop (`<= 5s`)** in the Dashboard | Board pauses immediately, dirty worktrees archive safely via `cns rewind`, and managed process groups terminate within `<= 5s` |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Bounded Overnight Loop, Reflex Filtering, Skill Promotion & Emergency Stop

1. **Zero-Token Pre-Filter (`cns reflex eval`):** At 10:00 PM, three board heartbeats and one ready bug card (`BUG-14`) land. `cns reflex eval` classifies the heartbeats as `local_noop` (`$0.00` spent) and emits a single `addressed` wake for `BUG-14`.
2. **Bounded Worker Dispatch (`cns dispatch`):** The worker runs in an isolated `git worktree` under the `engineer` capability profile against a `$20.00` daily cap (`green` band). It fixes `BUG-14`, passes targeted tests, and records a `"win"` in `.cns-local/results_ledger.json`.
3. **Quarantined Skill Capture (`cns skills observe` -> `admit`):** The worker records a reusable pytest speed-up tip as `OBS-0001` inside `.cns-local/skill_observations.json`. After passing verification and showing positive `cns_bakeoff` delta (`0.25`), the owner promotes it to SHA-256-pinned `SKL-0001`.
4. **Budget Downshift & Emergency Kill-Switch:** On card `S2-03`, daily spend crosses `60%` (`amber`), automatically downshifting concurrency to `1`. When an external staging endpoint begins timing out repeatedly, the operator clicks **Emergency Stop (`<= 5s`)** in Dashboard **Modules → Autopilot** (`cns kill-switch trigger`). SwarmCNS pauses the board, archives dirty worktree state via `cns rewind`, and terminates the worker process group cleanly within 5 seconds.

```text
[cns reflex] 3 board heartbeats -> local_noop ($0.00) | BUG-14 -> addressed
[ResultsLedger] BUG-14 win (worktree feat/bug-14 verified) | Budget band: green -> amber (concurrency=1)
[cns kill-switch] owner triggered "Staging timeout" -> board paused, worktree archived, pgid terminated in 0.4s
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Inspect Built-In Layer-1 Safety & Budget State

Even before enabling `modules/autopilot/`, inspect your active capability ceiling, budget band, and `ResultsLedger`:

```sh
# 1. Inspect clamped capability profile, active agents, and kill-switch state
python3 cns/epic.py autopilot status --json

# 2. Check the live Green/Amber/Orange/Red budget pacing band
python3 cns/epic.py autopilot budget --json

# 3. Inspect symmetric Positive + Negative ResultsLedger outcomes
python3 cns/epic.py autopilot ledger --limit 25 --json
```

### Step 2: Configure & Dry-Run `$0` Local Reactive Reflexes

Audit reflex rules and simulate event classification with zero LLM calls:

```sh
# 1. Inspect $0 reflex rules, clamped limits, and bounded state
python3 cns/epic.py reflex status --json

# 2. Dry-run reflex evaluation across ready cards, unread board mentions, and failures
python3 cns/epic.py reflex eval --dry-run --json

# 3. Reset bounded reflex hop/cooldown state if saturated (DOC-17 remediation)
python3 cns/epic.py reflex reset --json
```

### Step 3: Observe, Verify & Admit Reusable Skills

Capture candidate skills in quarantine, verify trap scans and bake-off deltas, and audit passive context cost:

```sh
# 1. Record a Stage-1 quarantined observation
python3 cns/epic.py skills observe --name "Fast pytest target" --target-path tests/ --content "Run targeted unit tests before full suite" --json

# 2. Promote an observation after verify + positive bakeoff delta
python3 cns/epic.py skills admit OBS-0001 --verify-receipt-ok --bakeoff-delta 0.25 --human-approved --json

# 3. Re-hash and trap-scan all admitted skills, audit context footprint, or revoke by ID
python3 cns/epic.py skills verify --json
python3 cns/epic.py skills list --json
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py skills revoke SKL-0001 --reason "Superseded" --json
```

### Step 4: Connect ACP-Compatible Editors (`cns acp serve`)

Launch the stdio JSON-RPC 2.0 ACP adapter with an explicit mode ceiling (`readonly`, `cos`, or `full`) and private stream exclusion:

```sh
# 1. Launch read-only ACP stdio adapter with private streams excluded
python3 cns/epic.py acp serve --mode readonly --exclude-private --agent-id zed-acp

# 2. Launch Chief of Staff ACP session via the Global Trusted CLI
~/.cns/bin/cns --repo /path/to/your-repo acp serve --mode cos --agent-id zed-cos
```

### Step 5: Enable Opt-In `modules/autopilot/` & Choose Your Runner

Install the optional `autopilot` module only when you want automated local worker dispatch:

```sh
# Install or upgrade SwarmCNS with the opt-in autopilot module
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module autopilot
```

> [!TIP]
> **Choosing Your `--runner` & Model Tier (Smart 3-Tier Routing)**
>
> Before launching `cns dispatch`, remember you have full choice over which model backs your runner:
>
> - **Continuous implementation loops:** Consider pointing `custom-local` or your runner config at a **local model** (Ollama, LM Studio, vLLM) or a **cost-optimized hosted model** (DeepSeek, OpenRouter Flash/mini) while relying on `$0` `cns reflex` for pre-filtering.
> - **High-leverage judgment & verification:** Use frontier models selectively for `/cns-design` planning, complex debugging, and independent cross-model `@verifier` review (`Writer != Auditor`).

Dry-run your dispatch gates first, then launch a bounded `--once` run:

```sh
# 1. Dry-run dispatch gates before launching any worker
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json

# 2. Run a single bounded engineer-profile dispatch in isolated sibling worktrees
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --once --profile engineer --runner claude-code --max-workers 2 --json
```

### Step 6: Operate the `<= 5s` Global Kill-Switch

Test or trigger the deterministic emergency halt whenever needed:

```sh
# 1. Check current kill-switch state
python3 cns/epic.py kill-switch status --json

# 2. Emergency stop: pause board, set kill-switch, and terminate managed Autopilot process groups (<= 5s)
python3 cns/epic.py kill-switch trigger --actor owner --reason "Emergency halt" --grace-seconds 5.0 --json

# 3. Clear the kill-switch (warns with `cns board resume` if board stays paused; pass --unpause-board if authorized Leader)
python3 cns/epic.py kill-switch clear --actor owner --reason "Issue resolved" --json
python3 cns/epic.py kill-switch clear --actor owner --reason "Issue resolved" --unpause-board --json
```

### Safe Verification via Advanced Test Lab (`examples/advanced-test-lab/`)

Before enabling `modules/autopilot/` on a production repository, verify your capability profiles, `3A` self-heal retries, circuit breakers, and `<= 5s` kill-switch safely inside a clean-room disposable Git repository using [`examples/advanced-test-lab/`](../../examples/advanced-test-lab/README.md). *(Note: [`scripts/install.py`](../../scripts/install.py) skips `examples/`, so none of the test-lab harnesses are ever copied into consumer repositories.)*

#### 1. Run the `$0` Deterministic Autopilot Verification Suite (`< 60s`)

The offline deterministic runner exercises `basic` vs. `engineer` capability profiles, Canary Wave-1 clamps, `3A` self-heal on a seeded failing test, all 6 circuit breakers (oscillation, 3-wave inverse-patch churn, `owns_paths` rejection + `cns rewind`, Green/Amber/Orange/Red budget bands, cyclic deadlock halt, and `<= 5s` kill-switch termination), plus multi-process claim races and Remote Git CAS Leases:

```sh
# 1. Run all 7+1 suites (Autopilot + Orchestration + cross-seam check) at $0 in < 60s
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. Run only the Autopilot bench (Suites 1-5) in a disposable temp repository
python3 examples/advanced-test-lab/run_lab.py --bench autopilot --mode deterministic --json

# 3. Stress-test 50 concurrent OS processes with chaos recovery (0 double-claims/corruption/lost msgs)
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

#### 2. Run a Hard-Capped `--mode live` Trial in a Disposable Repo

When you are ready to test a real LLM runner (`codex`, `claude-code`, `antigravity`, `opencode`, or `custom-local`) before pointing it at production code, create a persistent disposable lab repo and run `--mode live`. Live mode fails closed with exit code `2` unless you supply `--budget-cap-usd`, `--max-waves`, and `--timeout` (plus `--allow-high-budget` for budgets over `$10.00`):

```sh
# 1. Provision a persistent disposable lab repo for the Autopilot bench
python3 examples/advanced-test-lab/create_lab.py --output /tmp/cns-advanced-test-lab --bench autopilot

# 2. Run a strictly bounded live trial on Suite 1 and save the Scorecard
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

## 5. Full Technical Specification & Reference Details

### Architecture: Layer 1 (Immutable Safety Kernel) vs. Layer 2 (Opt-In Autopilot)

SwarmCNS separates mechanical safety from autonomous dispatch so that no runner, reflex rule, admitted skill, or plugin can ever weaken your security rules:

- **Layer 1 — Immutable Mechanical Safety Kernel (`framework/cns_autopilot_kernel.py`):** Always ships with core SwarmCNS and enforces default-deny `allow:` / `deny:` capability lattices, `master_policy.yaml` monotonic clamping, protected-path and holdout-path locks, Green/Amber/Orange/Red budget pacing, symmetric Positive+Negative `ResultsLedger`, strict memory decoupling (`StartupContextMiddleware`), and non-removable Layer-1 middleware bookends.
- **Layer 2 — Opt-In Local Autopilot (`modules/autopilot/`):** Strictly **off by default** unless installed via `--with-module autopilot` and enabled in `cns/cns_repo_config.yaml`. Core `framework/` modules never import `modules/autopilot/` (enforced by AST checks in `scripts/check_cns_invariants.py`).

| Layer | Location | What It Controls | Can Be Bypassed by Agents or Skills? |
| :--- | :--- | :--- | :--- |
| **Layer 1** | `framework/cns_autopilot_kernel.py`, `cns_reflex.py`, `cns_skills.py`, `cns_acp.py`, `cns_board.py`, `cns_device.py` | Capability bounds, budget bands, protected/holdout paths, kill-switch, reflex gates, skill immutability, ACP mode clamps | **No** — monotonically clamped by `~/.cns/master_policy.yaml` and verified in Lean 4 |
| **Layer 2** | `modules/autopilot/` (`autopilot.py`, `runners.py`, `watchdog.py`, `hooks.py`) | Bounded local worker dispatch (`cns dispatch`), isolated `cns_worktree` lifecycles, `<= 5s` `os.killpg` watchdog | **No** — every launch passes `evaluate_autopilot_dispatch_gate()` and Layer-1 bookends |

### Capability Profiles, Budget Pacing & `ResultsLedger`

#### Monotonic Capability Profiles (`basic` & `engineer`)

Every Autopilot worker runs under a declarative capability profile that can only be tightened — never loosened — by `~/.cns/master_policy.yaml` and `HUMAN_ONLY_CAPABILITIES`:

| Profile | Default Allowed Capabilities | Max Workers | Worktree / Runner Scope |
| :--- | :--- | :--- | :--- |
| **`basic`** *(default)* | Read files, run tests, edit `owns_paths`, claim/release assigned card | `1` | Primary or assigned scope only; no external local runners or worktree spawns |
| **`engineer`** | `basic` plus isolated `cns_worktree` dispatch, local runners, `cns rewind` | `2` | Isolated sibling Git worktrees; scrubbed runner env |
| **Custom Local** | Defined in gitignored `~/.cns/autopilot_profiles/` or `.cns-local/autopilot_profiles/` | Clamped by `master_policy.yaml` | Symlink-guarded; `allow: []` in `master_policy.yaml` fails closed to zero capabilities |

#### Green / Amber / Orange / Red Budget Pacing

Spending against your effective daily USD cap (`min(project_cap, device_cap, master_policy_cap)`) maps deterministically to four pacing bands (`BudgetPacingBandGateMatrix.lean`):

| Band | Spend Utilization | Policy Action | Effect on Dispatch & Reflexes |
| :--- | :--- | :--- | :--- |
| **`green`** | `< 60%` | `allow_full` | Full configured worker concurrency and LLM reflex wakes allowed |
| **`amber`** | `60% – < 80%` | `downshift_worker` | Worker concurrency downshifted to `1`; LLM reflex wakes remain allowed |
| **`orange`** | `80% – < 95%` | `freeze_new_launches` | New worker launches and new LLM reflex wakes are **blocked**; running workers finish |
| **`red`** | `>= 95%` (or hard cap / kill-switch active) | `hard_halt` | Immediate **hard halt** across dispatchers and reflexes |

#### Symmetric Positive + Negative `ResultsLedger`

`ResultsLedger` records every dispatched run symmetrically in gitignored `.cns-local/results_ledger.json` (`0o600`, secret-scrubbed) as either `"win"` (verified completion) or `"loss"` (test failure, stall, rewind, or budget/kill-switch halt). `StartupContextMiddleware` injects a bounded `<= 8` recent-attempt memory footer (excluding `private` epics when `exclude_private=True`) while keeping ephemeral worker scratch state decoupled from durable `DECISIONS.md` and `specs/`.

### Global `<= 5s` Kill-Switch & Local Agent Registry

The `<= 5s` Global Kill-Switch is backed by `.cns-local/kill_switch.json` (`0o600`, symlink-guarded, fail-closed on corruption) and `.cns-board/presence.json`:

1. **Instant fail-closed flag:** Writes `.cns-local/kill_switch.json` (`active: true`, actor, reason, timestamp) and pauses the shared board (`control.paused: true`) without nesting `epic_lock` and `board_lock`.
2. **Managed process-group termination:** Scans local, fresh `managed_by_autopilot: true` entries in `.cns-board/presence.json` (skipping PID `1`, self, parent, remote hosts, and stale TTL entries) and sends `SIGTERM` to each managed `pgid`, escalating to `SIGKILL` after `--grace-seconds` (`5.0s` default).
3. **Archive-before-reset safety:** Dirty worker worktrees are archived to `.cns-local/attempts/` via `cns rewind` before reset so uncommitted progress is never lost.

### Zero-Token Local Reactive Reflex Tree (`cns reflex`)

Instead of polling LLMs on timers, `framework/cns_reflex.py` classifies repository, board, verify, and budget events locally at **`$0.00` token cost** and wakes an LLM session **only** for actionable event classes:

| Classification | Default Trigger Rules | Wake Target |
| :--- | :--- | :--- |
| **`addressed`** | `card_ready_unclaimed`, `board_addressed_message` | Targeted LLM worker / addressed agent (subject to gate) |
| **`failed`** | `verify_failed`, `ci_failed` | Fixer / rewind workflow (subject to gate) |
| **`approval`** | `owner_decision_required`, `human_only_capability`, `wake_on_ready` | **Owner Inbox only** (never auto-executes LLM work) |
| **`local_noop`** | `budget_orange`, `budget_red`, `stale_claim_timeout`, `board_noise` | `$0` deterministic local action or suppression (`none`) |

Every candidate wake passes `evaluate_reflex_dispatch_gate()` (`ReflexDispatchGateMatrix.lean`): it is denied whenever the board is paused, the kill-switch is active, budget is `orange` or `red`, cooldown has not elapsed, `hop_count >= max_reflex_hops`, origin is `unverified_peer`, or active slots reach `slot_cap` (decremented per wake within a batch). Configuration is monotonically clamped by `master_policy.yaml`.

### Admitted Skill & Rule Library (`cns skills`)

SwarmCNS separates untrusted raw skill observations from promoted, SHA-256-pinned admitted skills (`framework/cns_skills.py`) so agents cannot self-modify safety rules:

1. **Stage 1 — Quarantined Observations (`cns skills observe`):** Stored in `.cns-local/skill_observations.json` (`0o600`), tagged with origin `trust_tier`, and fenced in `<untrusted_skill_observation>` blocks when read over MCP or Dashboard.
2. **Stage 2 — Layer-1 Immutability & Trap Scanning:** `scan_skill_content()` blocks any content or `target_paths` (including directory globs like `framework/**`, `scripts/**`, `formal/**`) attempting to alter Layer-1 safety files, `master_policy.yaml`, `protected_paths`, or smuggle BiDi/ANSI traps.
3. **Stage 3 — Evidence-Backed Admission (`cns skills admit`):** `evaluate_admitted_skill_gate()` (`AdmittedSkillPromotionGateMatrix.lean`) requires a passing `epic.py verify` receipt, positive `cns_bakeoff` improvement (`--bakeoff-delta > 0`), clean trust scan, SHA-256 content pinning in `.cns-local/admitted_skills.json`, and explicit `--human-approved` for non-local sharing.
4. **Opt-In External Skill Catalogs (`skills.trusted_catalogs`, off by default):** When configured by a human at `L0` using immutable 40-char Git commit SHAs, `cns skills catalog list|search` and `cns skills propose` fetch bundles via SSRF-guarded Git Trees (`api.github.com`, Markdown-only by default, `64 KiB` / `1024 B` caps, Unicode Variation-Selector trap defense, and mandatory OSI license gate overriding repo-root `LICENSE`) into quarantined `EXTPROP-*` proposals. Admission (`cns skills admit-external` or **Audit → Governance** UI) requires human approval + TOCTOU SHA-256 verification (`ExternalSkillAdmissionGateMatrix.lean`), and `verify_admitted_skills()` re-verifies catalog allowlists and hashes on every load. All 18 bundled SwarmCNS skills include Agent Skills `spec/` frontmatter with `license: Apache-2.0`.
5. **Optional Model Router Integration (`cns models`):** Both `autopilot_reflex` and `headless_worker` route optional LLM calls through `framework/cns_llm_router.py` (`$0` local default, `0o600` `.cns-local/models.json`, hard USD caps; see [Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).

### Out-of-Process Stdio JSON-RPC Middleware SPI

SwarmCNS provides a composable lifecycle hook pipeline (`on_wakeup` -> `before_tool` -> `after_tool` -> `on_obstacle` -> `on_finish`) without ever running arbitrary Python plugins inside the SwarmCNS process (`importlib` remains strictly locked in `scripts/check_cns_invariants.py`):

- **Non-removable Layer-1 bookends:** `Layer1CapabilityBookend`, `Layer1BudgetBookend`, and `Layer1KillSwitchBookend` run around every user-configured SPI hook and cannot be disabled or reordered.
- **Gitignored local policy only:** External SPI plugins must be declared in gitignored `.cns-local/policy.json` or `~/.cns/local_policy.json` (`0o600`) — never from Git-tracked `cns_repo_config.yaml`.
- **Isolated execution:** Plugins spawn out-of-process over `stdio` JSON-RPC 2.0 (`shell=False`, `start_new_session=True`) with scrubbed `FORBIDDEN_CREDENTIAL_ENVS`, bounded streaming stdout/stderr caps (`max_payload_bytes`), `os.killpg` timeouts, and blocked `payload_patch` mutation of `command`, `capability`, or `target_paths`.

### Native SwarmCNS ACP Adapter (`cns acp serve`)

Alongside MCP (`cns mcp serve`), SwarmCNS ships a pure-stdlib JSON-RPC 2.0 **Agent Client Protocol (ACP)** stdio adapter (`framework/cns_acp.py`) for Zed and ACP-compatible editors:

- **Shared framing & strict stdout purity:** Accepts both `Content-Length` and NDJSON framing on `stdin` (terminating cleanly on oversized framing errors to prevent smuggling) and writes strictly JSON-RPC to `stdout`.
- **Least-privilege session clamps:** Sessions clamp requested modes to the server's `--mode` ceiling (`readonly` default, `cos`, or `full`), preserve `--exclude-private` isolation, delegate tool and resource gates directly to `cns_mcp`, and wrap untrusted peer data in `<untrusted_*>` fences.

### `cns dispatch` CLI Reference & Runner Safety

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--epic` | All active epics | Target epic folder or ID |
| `--dry-run` | `false` | Evaluate `evaluate_autopilot_dispatch_gate()`, profile, and budget band without mutating state |
| `--once` | `true` | Execute a single bounded dispatch pass |
| `--profile` | `basic` | Capability profile (`basic`, `engineer`, or local custom profile) |
| `--runner` | `dry-run` | Runner (`dry-run`, `mock`, `claude-code`, `codex`, `antigravity`, `antigravity-swarm`, `opencode`, `cursor-agent`, `ollama`, `custom-local`) |
| `--allow-shared-epic` | `false` | Opt in to concurrent Autopilot dispatchers sharing the same epic (disjoint epics run in parallel automatically via `autopilot_<epic_slug>.lock`) |
| `--llm-proxy` | `false` | Opt-in parent-process loopback token-isolated LLM proxy (`127.0.0.1` + `CNS_RUN_TOKEN`, keeping raw keys stripped from child env) |
| `--max-workers` | Profile cap | Requested parallel workers (clamped by policy and Amber downshift) |
| `--budget-cap-usd` | Device/config cap | Daily USD ceiling (monotonically clamped by `master_policy.yaml`) |
| `--max-cost-usd` | `none` | Session-scoped USD ceiling across dispatched waves |
| `--max-cards` | `none` | Session-scoped maximum card count for this dispatch run |
| `--max-wall-minutes` | `none` | Session-scoped wall-clock duration cap in minutes |
| `--timeout` | Configured default | Per-worker wall-clock timeout in seconds |
| `--grace-seconds` | `5.0` | `SIGTERM -> SIGKILL` grace window for watchdog termination |
| `--exclude-private` | `false` | Exclude private-stream cards and private ledger entries |

*(Safety reminder: `validate_runner_argv` inspects every executable basename — including full paths such as `/usr/bin/git` or `/bin/rm` — and blocks `git push`, `git branch -D`, `git reset --hard`, `--no-verify`, `--dangerously-bypass-approvals-and-sandbox`, `rm -rf`, and human-only flags while stripping `FORBIDDEN_CREDENTIAL_ENVS` from child environments. Mid-turn `idle_stdout_stall` and `repetitive_output_loop` breakers cross-check worktree file mtimes so silent active builds are not false-killed; failed poison cards quarantine across ticks in `0o600` `.cns-local/card_quarantine.json` and 3 consecutive epic failures trip the consecutive failure fuse. Multi-user mode defaults to `require_remote_lease: true` with wave-boundary `board sync`, while solo mode remains 100% local-first; `antigravity-swarm` supervises Antigravity `/swarm` waves with automatic `ThreadPoolExecutor` fallback.)*

### Periodic Status Reports, 4-Tier Escalation Matrix & `/cns-autopilot`

SwarmCNS records durable `$0` status digests into `.cns-local/autopilot_status_log.jsonl` (`0o600`, FIFO-bounded) and `.cns-local/AUTOPILOT_STATUS.md` (plus optional `PRIV-06`-filtered `_cns/generated/AUTOPILOT_STATUS.md` when `render_tracked_status_md: true`). Configure cadence monotonically under `autopilot.reporting` (`on_blocker_or_question`, `on_goal_complete`, `on_task_complete`, `schedule: off|hourly|daily|custom_minutes`).

| Tier | Trigger Condition | Escalation Action |
| :--- | :--- | :--- |
| **Tier 0** | Healthy wave / task completion (`green` band) | Appends `$0` status log entry + updates `AUTOPILOT_STATUS.md` |
| **Tier 1** | Budget `amber` downshift (`60–80%`) or `3A` self-heal retry | Downshifts concurrency to `1`, records retry signature & progress |
| **Tier 2** | Breaker trip (`orange`/`red` budget, consecutive failure fuse, `3A` churn) | Quarantines failing card (`card_quarantine.json`), isolates healthy siblings, or halts dispatch with 4-part Stop-and-Ask summary (`why_stopped`, `what_succeeded`, `question_for_human`, `resume_command`) |
| **Tier 3** | Kill-switch active, `DEC-*` block, `wait-human`, or governance freeze | Pauses / freezes execution immediately until explicit human resume |

```sh
# Query durable status digest & 4-part Stop-and-Ask summary ($0, read-only)
python3 cns/epic.py autopilot report --since 24h --history 10 --json

# Clear poison-card quarantine and reset the consecutive failure fuse after fixing
python3 cns/epic.py autopilot unquarantine S1-01 --epic specs/EPIC_001_APP --reason "Root cause fixed"
python3 cns/epic.py autopilot unquarantine --all --json

# Or use the /cns-autopilot slash command in Antigravity, Claude Code, Cursor, or OpenCode
# Sub-actions: status | report | dry-run <epic> | start <epic> (Pre-Flight Confirm) | stop (<=5s)
```

### Bounded Follow-On Ledger Consumer (`autopilot.followons`)

Autopilot v2 can optionally triage non-blocking Tier-1/Tier-2 items from the durable `.cns-board/followons.json` ledger (`framework/cns_followon.py`) at wave boundaries via `consume_autopilot_followons()` (`modules/autopilot/autopilot.py`):

- **Opt-in & Monotonically Clamped:** `autopilot.followons.enabled` defaults to `false`. Enabling it is clamped by `~/.cns/master_policy.yaml` (`policy_allows_tier2`, `max_auto_promoted_per_wave` capped at `<= 20`) and `cns_control_loops` authority (`FollowOnTriageGateMatrix.lean` `#69`, `512` states).
- **Strict Tier Bounds:** Untrusted runner items are field-allowlisted (`<= 20` items per run), protected-path overlaps never auto-execute, `PRIV-06` visibility prevents private items from leaking into public cards, and `kind: decision` or chain-unblocking items **always escalate** to human CLI/Dashboard resolution (`cns_followon_resolve_decision_human` is blocked across all MCP profiles).

### Dashboard, MCP Tools, Doctor (`DOC-17`) & Formal Guarantees

- **Dashboard Autopilot & Safety Module:** When `autopilot` is enabled (or Autopilot state exists), select **Modules → Autopilot** in the SwarmCNS Dashboard (`GET /api/autopilot/status`, `GET /api/autopilot/report`, `GET /api/autopilot/dry-run`, `POST /api/autopilot/reporting-cadence`, `POST /api/autopilot/kill-switch` gated by `Host`/`CSRF`/`--writable`, zero leakage in static/public exports) to view the Status Digest panel, 4-part Stop-and-Ask handoff banner, unified `frozen`/`canary`/`cooloff` badges, Reporting Cadence selector, `$0` Dry-Run Preview, Green/Amber/Orange/Red pacing meter, active Agent Registry, `$0` Reflex rules, Quarantined Observations vs. Admitted Skills, `ResultsLedger`, and the 1-click **Emergency Stop (`<= 5s`)** / **Clear & Resume** controls across all 14 UI languages (including Arabic & Hebrew RTL), alongside the Board & Swarms Chains & Follow-Ons cockpit.
- **MCP Tools (`86` total across `6` profiles `43/43/2/20/84/86`):** `cns_preflight_check`, `cns_upstream_status`, `cns_autopilot_status`, `cns_autopilot_report`, `cns_next_batch`, `cns_chain_status`, `cns_followon_list`, `cns_followon_add`, `cns_followon_resolve`, `cns_strategy_digest`, `cns_housekeep_plan`, `cns_housekeep_run`, `cns_reflex_status`, `cns_models_status`, `cns_skills_status`, `cns_skills_catalog_search` (`read` tier), `cns_skills_propose_external`, and `cns_kill_switch_trigger` (`cos_write` tier, `effect_class: "irreversible"`).
- **Doctor (`DOC-17`):** Audits `.cns-local/` permissions (`0o600`, symlink-free), active kill-switch status, `verify_admitted_skills` SHA-256 integrity, reflex hop/state health, and orphaned `managed_by_autopilot` PIDs in `presence.json`.
- **Formal Verification & `$0` Sim-Lab:** Security and authority decision gates are auto-exported to Lean 4 (`AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `1,600`-state `ControlLoopAuthorityGateMatrix.lean`, `512`-state `ChainLaunchGateMatrix.lean`, and `512`-state `FollowOnTriageGateMatrix.lean`, `0 sorry`, `0 axiom`), concurrency, kill-switch termination, chain/follow-on lifecycles, and Autopilot `/swarm` single-owner supervision are modeled in `formal/tla/CnsAutopilotKillSwitch.tla`, `formal/tla/CnsSwarmAutopilotBridge.tla`, and `formal/tla/CnsChainFollowOnLifecycle.tla` (`Fixed` + `Buggy`), and `epic.py sim-lab --json` runs Scenario 6 (`autopilot_safety_cycle`) against a real child process group at `$0.00` token cost.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Demo Project, Collision Lab, and Advanced Test Lab Handbook](DEMO_AND_COLLISION_LAB_HANDBOOK.md)** — Offline `$0` 7+1 Autopilot & Orchestration test lab, 20–50 agent chaos scale harness, and 16-epic playground.
- **[Advanced Test Lab README](../../examples/advanced-test-lab/README.md)** — Suite inventory, hard stopping bounds, and scorecard flags.
- **[Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)** — `autopilot_reflex` and `headless_worker` per-task routing, OpenRouter, and hard USD caps.
- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — Autopilot v2 (`3A–3D`), Policy Studio, Layer `0.5` Constitution, `cns guard` / `/freeze`, and Causal Rollback.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — `cns_autopilot_status`, `cns_reflex_status`, `cns_skills_status`, and `cns_kill_switch_trigger`.
- **[Worktree & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Isolated worktree lifecycles and Negative Memory rewind.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
