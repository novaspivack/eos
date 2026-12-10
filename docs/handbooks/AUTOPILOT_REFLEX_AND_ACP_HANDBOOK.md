# Autopilot Safety Kernel, Reactive Reflexes, Admitted Skills & ACP Handbook

Run bounded, human-governed Autopilot dispatching (`eos dispatch`), enforce monotonic capability profiles and Green/Amber/Orange/Red budget pacing, route `$0` local reactive reflexes (`eos reflex`), promote SHA-256-pinned skills (`eos skills`), connect ACP-compatible editors (`eos acp serve`), and trigger a deterministic `<= 5s` global kill-switch (`eos kill-switch`). This handbook covers EOS `v1.7.0`'s opt-in Autopilot & Safety stack (`framework/eos_autopilot_kernel.py`, `framework/eos_reflex.py`, `framework/eos_skills.py`, `framework/eos_acp.py`, and `modules/autopilot/`).

## Table of Contents

1. [Architecture: Layer 1 (Immutable Safety Kernel) vs. Layer 2 (Opt-In Autopilot)](#1-architecture-layer-1-immutable-safety-kernel-vs-layer-2-opt-in-autopilot)
2. [Capability Profiles, Budget Pacing & ResultsLedger](#2-capability-profiles-budget-pacing--resultsledger)
3. [Global `<= 5s` Kill-Switch & Local Agent Registry](#3-global--5s-kill-switch--local-agent-registry)
4. [Zero-Token Local Reactive Reflex Tree (`eos reflex`)](#4-zero-token-local-reactive-reflex-tree-eos-reflex)
5. [Admitted Skill & Rule Library (`eos skills`)](#5-admitted-skill--rule-library-eos-skills)
6. [Out-of-Process Stdio JSON-RPC Middleware SPI](#6-out-of-process-stdio-json-rpc-middleware-spi)
7. [Native EOS ACP Adapter (`eos acp serve`)](#7-native-eos-acp-adapter-eos-acp-serve)
8. [Opt-In `modules/autopilot/` Dispatcher (`eos dispatch`) & Watchdog](#8-opt-in-modulesautopilot-dispatcher-eos-dispatch--watchdog)
9. [Dashboard, MCP Tools, Doctor (`DOC-17`) & Formal Guarantees](#9-dashboard-mcp-tools-doctor-doc-17--formal-guarantees)
10. [Related Documentation](#10-related-documentation)

---

## 1. Architecture: Layer 1 (Immutable Safety Kernel) vs. Layer 2 (Opt-In Autopilot)

EOS separates mechanical safety from autonomous dispatch so that no runner, reflex rule, admitted skill, or plugin can ever weaken your security rules:

- **Layer 1 — Immutable Mechanical Safety Kernel (`framework/eos_autopilot_kernel.py`):** Always ships with core EOS and enforces default-deny `allow:` / `deny:` capability lattices, `master_policy.yaml` monotonic clamping, protected-path and holdout-path locks, Green/Amber/Orange/Red budget pacing, symmetric Positive+Negative `ResultsLedger`, strict memory decoupling (`StartupContextMiddleware`), and non-removable Layer-1 middleware bookends.
- **Layer 2 — Opt-In Local Autopilot (`modules/autopilot/`):** Strictly **off by default** unless installed via `--with-module autopilot` and enabled in `eos/eos_repo_config.yaml`. Core `framework/` modules never import `modules/autopilot/` (enforced by AST checks in `scripts/check_eos_invariants.py`).

| Layer | Location | What It Controls | Can Be Bypassed by Agents or Skills? |
| :--- | :--- | :--- | :--- |
| **Layer 1** | `framework/eos_autopilot_kernel.py`, `eos_reflex.py`, `eos_skills.py`, `eos_acp.py`, `eos_board.py`, `eos_device.py` | Capability bounds, budget bands, protected/holdout paths, kill-switch, reflex gates, skill immutability, ACP mode clamps | **No** — monotonically clamped by `~/.eos/master_policy.yaml` and verified in Lean 4 |
| **Layer 2** | `modules/autopilot/` (`autopilot.py`, `runners.py`, `watchdog.py`, `hooks.py`) | Bounded local worker dispatch (`eos dispatch`), isolated `eos_worktree` lifecycles, `<= 5s` `os.killpg` watchdog | **No** — every launch passes `evaluate_autopilot_dispatch_gate()` and Layer-1 bookends |

[↑ Back to Top](#table-of-contents)

---

## 2. Capability Profiles, Budget Pacing & ResultsLedger

### Monotonic Capability Profiles (`basic` & `engineer`)

Every Autopilot worker runs under a declarative capability profile that can only be tightened — never loosened — by `~/.eos/master_policy.yaml` and `HUMAN_ONLY_CAPABILITIES`:

| Profile | Default Allowed Capabilities | Max Workers | Worktree / Runner Scope |
| :--- | :--- | :--- | :--- |
| **`basic`** *(default)* | Read files, run tests, edit `owns_paths`, claim/release assigned card | `1` | Primary or assigned scope only; no external local runners or worktree spawns |
| **`engineer`** | `basic` plus isolated `eos_worktree` dispatch, local runners, `eos rewind` | `2` | Isolated sibling Git worktrees; scrubbed runner env |
| **Custom Local** | Defined in gitignored `~/.eos/autopilot_profiles/` or `.eos-local/autopilot_profiles/` | Clamped by `master_policy.yaml` | Symlink-guarded; `allow: []` in `master_policy.yaml` fails closed to zero capabilities |

### Green / Amber / Orange / Red Budget Pacing

Spending against your effective daily USD cap (`min(project_cap, device_cap, master_policy_cap)`) maps deterministically to four pacing bands (`BudgetPacingBandGateMatrix.lean`):

| Band | Spend Utilization | Policy Action | Effect on Dispatch & Reflexes |
| :--- | :--- | :--- | :--- |
| **`green`** | `< 60%` | `allow_full` | Full configured worker concurrency and LLM reflex wakes allowed |
| **`amber`** | `60% – < 80%` | `downshift_worker` | Worker concurrency downshifted to `1`; LLM reflex wakes remain allowed |
| **`orange`** | `80% – < 95%` | `freeze_new_launches` | New worker launches and new LLM reflex wakes are **blocked**; running workers finish |
| **`red`** | `>= 95%` (or hard cap / kill-switch active) | `hard_halt` | Immediate **hard halt** across dispatchers and reflexes |

### Symmetric Positive + Negative `ResultsLedger`

`ResultsLedger` records every dispatched run symmetrically in gitignored `.eos-local/results_ledger.json` (`0o600`, secret-scrubbed) as either `"win"` (verified completion) or `"loss"` (test failure, stall, rewind, or budget/kill-switch halt). `StartupContextMiddleware` injects a bounded `<= 8` recent-attempt memory footer (excluding `private` epics when `exclude_private=True`) while keeping ephemeral worker scratch state decoupled from durable `DECISIONS.md` and `specs/`.

```sh
# Inspect clamped capability profile, active agents, and kill-switch state
python3 eos/epic.py autopilot status --json

# Check the live Green/Amber/Orange/Red budget pacing band
python3 eos/epic.py autopilot budget --json

# Inspect symmetric Positive + Negative ResultsLedger outcomes
python3 eos/epic.py autopilot ledger --limit 25 --json
```

[↑ Back to Top](#table-of-contents)

---

## 3. Global `<= 5s` Kill-Switch & Local Agent Registry

When you need to stop Autopilot workers immediately, EOS provides a deterministic `<= 5s` Global Kill-Switch backed by `.eos-local/kill_switch.json` (`0o600`, symlink-guarded, fail-closed on corruption) and `.eos-board/presence.json`:

1. **Instant fail-closed flag:** Writes `.eos-local/kill_switch.json` (`active: true`, actor, reason, timestamp) and pauses the shared board (`control.paused: true`) without nesting `epic_lock` and `board_lock`.
2. **Managed process-group termination:** Scans local, fresh `managed_by_autopilot: true` entries in `.eos-board/presence.json` (skipping PID `1`, self, parent, remote hosts, and stale TTL entries) and sends `SIGTERM` to each managed `pgid`, escalating to `SIGKILL` after `--grace-seconds` (`5.0s` default).
3. **Archive-before-reset safety:** Dirty worker worktrees are archived to `.eos-local/attempts/` via `eos rewind` before reset so uncommitted progress is never lost.

```sh
# Check current kill-switch state
python3 eos/epic.py kill-switch status --json

# Emergency stop: pause board, set kill-switch, and terminate managed Autopilot process groups (<= 5s)
python3 eos/epic.py kill-switch trigger --actor owner --reason "Emergency halt" --grace-seconds 5.0 --json

# Clear the kill-switch when ready (and resume the board separately when ready to dispatch)
python3 eos/epic.py kill-switch clear --actor owner --reason "Issue resolved" --json
```

[↑ Back to Top](#table-of-contents)

---

## 4. Zero-Token Local Reactive Reflex Tree (`eos reflex`)

Instead of polling LLMs on timers, `framework/eos_reflex.py` classifies repository, board, verify, and budget events locally at **`$0.00` token cost** and wakes an LLM session **only** for three actionable event classes:

| Classification | Default Trigger Rules | Wake Target |
| :--- | :--- | :--- |
| **`addressed`** | `card_ready_unclaimed`, `board_addressed_message` | Targeted LLM worker / addressed agent (subject to gate) |
| **`failed`** | `verify_failed`, `ci_failed` | Fixer / rewind workflow (subject to gate) |
| **`approval`** | `owner_decision_required`, `human_only_capability`, `wake_on_ready` | **Owner Inbox only** (never auto-executes LLM work) |
| **`local_noop`** | `budget_orange`, `budget_red`, `stale_claim_timeout`, `board_noise` | `$0` deterministic local action or suppression (`none`) |

Every candidate wake passes `evaluate_reflex_dispatch_gate()` (`ReflexDispatchGateMatrix.lean`): it is denied whenever the board is paused, the kill-switch is active, budget is `orange` or `red`, cooldown has not elapsed, `hop_count >= max_reflex_hops`, origin is `unverified_peer`, or active slots reach `slot_cap` (decremented per wake within a batch). Configuration is monotonically clamped by `master_policy.yaml`.

```sh
# Inspect $0 reflex rules, clamped limits, and bounded state
python3 eos/epic.py reflex status --json

# Dry-run reflex evaluation across ready cards, unread board mentions, and failures
python3 eos/epic.py reflex eval --dry-run --json

# Reset bounded reflex hop/cooldown state if saturated (DOC-17 remediation)
python3 eos/epic.py reflex reset --json
```

[↑ Back to Top](#table-of-contents)

---

## 5. Admitted Skill & Rule Library (`eos skills`)

EOS separates untrusted raw skill observations from promoted, SHA-256-pinned admitted skills (`framework/eos_skills.py`) so agents cannot self-modify safety rules:

1. **Stage 1 — Quarantined Observations (`eos skills observe`):** Stored in `.eos-local/skill_observations.json` (`0o600`), tagged with origin `trust_tier`, and fenced in `<untrusted_skill_observation>` blocks when read over MCP or Dashboard.
2. **Stage 2 — Layer-1 Immutability & Trap Scanning:** `scan_skill_content()` blocks any content or `target_paths` (including directory globs like `framework/**`, `scripts/**`, `formal/**`) attempting to alter Layer-1 safety files, `master_policy.yaml`, `protected_paths`, or smuggle BiDi/ANSI traps.
3. **Stage 3 — Evidence-Backed Admission (`eos skills admit`):** `evaluate_admitted_skill_gate()` (`AdmittedSkillPromotionGateMatrix.lean`) requires a passing `epic.py verify` receipt, positive `eos_bakeoff` improvement (`--bakeoff-delta > 0`), clean trust scan, SHA-256 content pinning in `.eos-local/admitted_skills.json`, and explicit `--human-approved` for non-local sharing.

```sh
# Record a Stage-1 quarantined observation
python3 eos/epic.py skills observe --name "Fast pytest target" --target-path tests/ --content "Run targeted unit tests before full suite" --json

# Promote an observation after verify + positive bakeoff delta
python3 eos/epic.py skills admit OBS-0001 --verify-receipt-ok --bakeoff-delta 0.25 --human-approved --json

# Re-hash and trap-scan all admitted skills, audit passive context footprint, or revoke one by ID
python3 eos/epic.py skills verify --json
python3 eos/epic.py skills list --json
python3 eos/epic.py skills context-bill --json
python3 eos/epic.py skills revoke SKL-0001 --reason "Superseded" --json
```

[↑ Back to Top](#table-of-contents)

---

## 6. Out-of-Process Stdio JSON-RPC Middleware SPI

EOS provides a composable lifecycle hook pipeline (`on_wakeup` -> `before_tool` -> `after_tool` -> `on_obstacle` -> `on_finish`) without ever running arbitrary Python plugins inside the EOS process (`importlib` remains strictly locked in `scripts/check_eos_invariants.py`):

- **Non-removable Layer-1 bookends:** `Layer1CapabilityBookend`, `Layer1BudgetBookend`, and `Layer1KillSwitchBookend` run around every user-configured SPI hook and cannot be disabled or reordered.
- **Gitignored local policy only:** External SPI plugins must be declared in gitignored `.eos-local/policy.json` or `~/.eos/local_policy.json` (`0o600`) — never from Git-tracked `eos_repo_config.yaml`.
- **Isolated execution:** Plugins spawn out-of-process over `stdio` JSON-RPC 2.0 (`shell=False`, `start_new_session=True`) with scrubbed `FORBIDDEN_CREDENTIAL_ENVS`, bounded streaming stdout/stderr caps (`max_payload_bytes`), `os.killpg` timeouts, and blocked `payload_patch` mutation of `command`, `capability`, or `target_paths`.

[↑ Back to Top](#table-of-contents)

---

## 7. Native EOS ACP Adapter (`eos acp serve`)

Alongside MCP (`eos mcp serve`), EOS ships a pure-stdlib JSON-RPC 2.0 **Agent Client Protocol (ACP)** stdio adapter (`framework/eos_acp.py`) for Zed and ACP-compatible editors:

- **Shared framing & strict stdout purity:** Accepts both `Content-Length` and NDJSON framing on `stdin` (terminating cleanly on oversized framing errors to prevent smuggling) and writes strictly JSON-RPC to `stdout`.
- **Least-privilege session clamps:** Sessions clamp requested modes to the server's `--mode` ceiling (`readonly` default, `cos`, or `full`), preserve `--exclude-private` isolation, delegate tool and resource gates directly to `eos_mcp`, and wrap untrusted peer data in `<untrusted_*>` fences.

```sh
# Launch read-only ACP stdio adapter with private streams excluded
python3 eos/epic.py acp serve --mode readonly --exclude-private --agent-id zed-acp

# Launch Chief of Staff ACP session via the Global Trusted CLI
~/.eos/bin/eos --repo /path/to/your-repo acp serve --mode cos --agent-id zed-cos
```

[↑ Back to Top](#table-of-contents)

---

## 8. Opt-In `modules/autopilot/` Dispatcher (`eos dispatch`) & Watchdog

Enable `modules/autopilot/` only when you want EOS to launch local worker subprocesses automatically against ready cards:

```sh
# Install or upgrade EOS with the opt-in autopilot module
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module autopilot
```

Key CLI options for `epic.py dispatch`:

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--epic` | All active epics | Target epic folder or ID |
| `--dry-run` | `false` | Evaluate `evaluate_autopilot_dispatch_gate()`, profile, and budget band without mutating state |
| `--once` | `true` | Execute a single bounded dispatch pass |
| `--profile` | `basic` | Capability profile (`basic`, `engineer`, or local custom profile) |
| `--runner` | `dry-run` | Runner (`dry-run`, `mock`, `claude-code`, `codex`, `antigravity`, `opencode`, `custom-local`) |
| `--max-workers` | Profile cap | Requested parallel workers (clamped by policy and Amber downshift) |
| `--budget-cap-usd` | Device/config cap | Daily USD ceiling (monotonically clamped by `master_policy.yaml`) |
| `--timeout` | Configured default | Per-worker wall-clock timeout in seconds |
| `--grace-seconds` | `5.0` | `SIGTERM -> SIGKILL` grace window for watchdog termination |
| `--exclude-private` | `false` | Exclude private-stream cards and private ledger entries |

```sh
# 1. Dry-run dispatch gates before launching any worker
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json

# 2. Run a single bounded engineer-profile dispatch in isolated sibling worktrees
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --once --profile engineer --runner claude-code --max-workers 2 --json
```

*(Safety reminder: `validate_runner_argv` inspects every executable basename — including full paths such as `/usr/bin/git` or `/bin/rm` — and blocks `git push`, `git branch -D`, `git reset --hard`, `--no-verify`, `rm -rf`, and human-only flags while stripping `FORBIDDEN_CREDENTIAL_ENVS` from child environments.)*

[↑ Back to Top](#table-of-contents)

---

## 9. Dashboard, MCP Tools, Doctor (`DOC-17`) & Formal Guarantees

- **Dashboard Autopilot & Safety Module:** When `autopilot` is enabled (or Autopilot state exists), select **Modules → Autopilot** in the EOS Dashboard (`GET /api/autopilot/status`, `POST /api/autopilot/kill-switch` gated by `Host`/`CSRF`/`--writable`, zero leakage in static/public exports) to view the color-coded Green/Amber/Orange/Red pacing meter, active Agent Registry, `$0` Reflex rules, Quarantined Observations vs. Admitted Skills, `ResultsLedger`, and the 1-click **Emergency Stop (`<= 5s`)** / **Clear & Resume** controls across all 14 UI languages (including Arabic & Hebrew RTL).
- **MCP Tools (`60` total):** `eos_autopilot_status`, `eos_reflex_status`, `eos_skills_status` (`read` tier), and `eos_kill_switch_trigger` (`cos_write` tier, `effect_class: "irreversible"`).
- **Doctor (`DOC-17`):** Audits `.eos-local/` permissions (`0o600`, symlink-free), active kill-switch status, `verify_admitted_skills` SHA-256 integrity, reflex hop/state health, and orphaned `managed_by_autopilot` PIDs in `presence.json`.
- **Formal Verification & `$0` Sim-Lab:** All 5 security decision gates are auto-exported to Lean 4 (`AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `0 sorry`, `0 axiom`), concurrency and kill-switch termination are modeled in `formal/tla/EOSAutopilotKillSwitch.tla` (`Fixed` + `Buggy`), and `epic.py sim-lab --json` runs Scenario 6 (`autopilot_safety_cycle`) against a real child process group at `$0.00` token cost.

[↑ Back to Top](#table-of-contents)

---

## 10. Related Documentation

- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — `v1.9.0`–`v1.9.1` Autopilot v2 (`3A–3D`), Policy Studio, Layer `0.5` Constitution, `eos guard` / `/freeze`, and Causal Rollback.
- **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)** — `eos_autopilot_status`, `eos_reflex_status`, `eos_skills_status`, and `eos_kill_switch_trigger`.
- **[Worktree & `eos rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Isolated worktree lifecycles and Negative Memory rewind.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
