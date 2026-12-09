# EOS + OpenHands Integration Guide

Connect **OpenHands** (local container runtimes and **OpenHands Cloud**) to **EOS (Epic Operating System)** so OpenHands agents execute safely inside kernel-verified sandboxes with atomic file-scope locks, per-card spend caps, SHA-256 verification receipts, and cross-VM Git-ref board sync.

## Table of Contents

1. [Kernel-Verified Sandbox Detection (`openhands-cloud`)](#1-kernel-verified-sandbox-detection-openhands-cloud)
2. [Lean `AGENTS.md` and `eos-workflow` Skill Wiring](#2-lean-agentsmd-and-eos-workflow-skill-wiring)
3. [CLI and MCP Workflow Inside OpenHands](#3-cli-and-mcp-workflow-inside-openhands)
4. [Multi-VM Board Sync, Budgets, and Stall Circuit Breakers](#4-multi-vm-board-sync-budgets-and-stall-circuit-breakers)
5. [Honest Concurrency and Anti-Spoofing Semantics](#5-honest-concurrency-and-anti-spoofing-semantics)

---

## 1. Kernel-Verified Sandbox Detection (`openhands-cloud`)

When OpenHands runs inside an isolated Linux OCI container, `framework/eos_sandbox.py` inspects `OPENHANDS_WORKSPACE`, `OPENHANDS_SESSION_ID`, and `ALLHANDS_RUNTIME` **strictly as an informational hint** to report `"openhands-cloud"` in `cloud_agent_hints`:

```sh
# Inspect OS/kernel sandbox verification and cloud_agent_hints
python3 eos/epic.py sandbox status --json
```

**Zero bare-metal spoofing:** `eos_trust.detect_sandbox_environment()` never trusts unprivileged environment variables to grant sandbox clearance. It checks only root-owned (`st_uid == 0`, non-symlink) OS and kernel containment markers (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, `/proc/1/cgroup`, `/proc/self/mountinfo`).

- **Inside a verified OpenHands OCI container:** `is_sandboxed` is `true` and `cloud_agent_hints` includes `"openhands-cloud"`.
- **On bare metal:** Setting `OPENHANDS_WORKSPACE=1` or `ALLHANDS_RUNTIME=1` leaves `is_sandboxed` as `false` and `cloud_agent_hints` as `[]`, so `multi_user` sandbox gates still fail closed with `SandboxRequiredError`.

See the [Cloud Workers, Elastic Nodes & Hardened Sandboxes Handbook](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) for full container isolation details.

[↑ Back to Top](#table-of-contents)

---

## 2. Lean `AGENTS.md` and `eos-workflow` Skill Wiring

Keep your repository root `AGENTS.md` compact and delegate detailed steps to [`.agents/skills/eos-workflow/SKILL.md`](../../.agents/skills/eos-workflow/SKILL.md) so OpenHands sessions see the coordination contract immediately at boot:

```markdown
<!-- eos:start -->
## EOS Coordination Contract (Required)

- **State & Pause Check:** Run `python3 eos/epic.py board status` and read `specs/EOS_HOME.md` before editing.
- **Atomic Claim Before Editing:** Claim one ready card with explicit `--owns-paths` before touching code (`python3 eos/epic.py claim S1-01 --agent openhands-1 --epic specs/EPIC_001_APP --owns-paths app/api.py`).
- **Refusals Are Hard Stops:** If `claim` refuses (`CardClaimedError`, `QueuePrecedenceError`, `SandboxRequiredError`), stop or pick a disjoint card / `--worktree`. Never force-release another agent's card.
- **Verification Receipts:** Run tests through `python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` before releasing `--status done`.
- **Full Workflow Skill:** Follow `.agents/skills/eos-workflow/SKILL.md` and `eos/EOS_AGENT_RULES.md`.
<!-- eos:end -->
```

When onboarding an external or `multi_user` repository inside an OpenHands container, verify the checkout before claiming cards:

```sh
# 1. Verify repository manifest and check for IDE/MCP traps
~/.eos/bin/eos verify-repo --strict --repo /path/to/your-repo

# 2. Check board pause state and sandbox verification
~/.eos/bin/eos board status --repo /path/to/your-repo
~/.eos/bin/eos sandbox status --repo /path/to/your-repo --json
```

[↑ Back to Top](#table-of-contents)

---

## 3. CLI and MCP Workflow Inside OpenHands

OpenHands can drive EOS directly through `epic.py` CLI commands or connect over `stdio` MCP using `--client generic`:

### Option A: `stdio` MCP Setup (`--client generic`)

Generate a standard `mcpServers.eos` configuration block pointing at `~/.eos/bin/eos` (or `python3 framework/epic.py` locally) and place it in your OpenHands user/runtime MCP settings outside tracked repository files:

```sh
# Generate full worker MCP config for an OpenHands sandbox session
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile full --client generic --agent openhands-1

# Or generate a read-only observer config for evaluation/triage runs
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile readonly --client generic --agent openhands-observer
```

### Option B: Standard CLI Claim-Verify-Release Loop

```sh
# 1. Pull latest team board shards and inspect ready cards
python3 eos/epic.py board sync --pull-only
python3 eos/epic.py ready --epic specs/EPIC_001_APP --fit-local --json

# 2. Claim atomically with explicit file ownership
python3 eos/epic.py claim S1-01 --agent openhands-1 --epic specs/EPIC_001_APP --owns-paths app/routes.py tests/test_routes.py

# 3. Log token and USD spend against the card budget
python3 eos/epic.py usage record --tokens 24000 --cost-usd 0.18 --card S1-01 --epic specs/EPIC_001_APP

# 4. Run real tests through epic.py verify to generate a SHA-256 receipt
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --agent openhands-1 -- pytest -q tests/test_routes.py

# 5. Confirm zero stale evidence, release cleanly, and push board shard
python3 eos/epic.py stale --strict
python3 eos/epic.py release S1-01 --agent openhands-1 --status done --note "Verified tests and SHA-256 receipt" --epic specs/EPIC_001_APP
python3 eos/epic.py board sync --push-only
```

[↑ Back to Top](#table-of-contents)

---

## 4. Multi-VM Board Sync, Budgets, and Stall Circuit Breakers

Because OpenHands Cloud containers run in separate VMs or pods, combine **board sync**, **per-card budgets**, and **stall circuit breakers** to prevent runaway loops and cross-VM drift:

- **Cross-VM Git-ref board sync:** `epic.py board sync` exchanges per-user orphan Git refs (`refs/eos/users/<handle>`) and emergency pause state (`refs/eos/control`) with zero `messages.jsonl` merge conflicts.
- **Per-card spend caps:** Add optional `budget:` ceilings (`max_tokens`, `max_cost_usd`, `max_wall_minutes`) to card front matter so runaway OpenHands loops fail closed with `CardBudgetExceededError`.
- **Retry-loop stall detector:** `reclaim.retry_loop_threshold` (default `5` in `eos/eos_repo_config.yaml`) flags repeating failing commands via `epic.py reclaim --check-stalls`.

```sh
# Check for retry-loop stalls or abandoned claims across active workers
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
```

[↑ Back to Top](#table-of-contents)

---

## 5. Honest Concurrency and Anti-Spoofing Semantics

| Boundary | Behavior in OpenHands Environments |
| :--- | :--- |
| **Container clearance** | Requires kernel/root-owned OCI markers (`/.dockerenv`, `/.eos-sandbox-verified`, `/run/.containerenv`, `/proc/1/cgroup`, `/proc/self/mountinfo`). Never trusts `OPENHANDS_*` or `ALLHANDS_RUNTIME` on bare metal. |
| **Single-host concurrency** | Advisory POSIX `flock` on `_eos/.eos.lock` enforces linearizable `claim`, `release`, `owns_paths` overlap refusal, and monotonic `claim_epoch` across processes sharing one host. |
| **Multi-VM concurrency** | Separate OpenHands Cloud containers isolate board shards via `refs/eos/users/<handle>` (`epic.py board sync`) and enforce merge-time Git conflict detection on PRs. |
| **Human-only escapes** | `trust approve`, `allow-unsandboxed`, `--override-quota`, `team kick`, and `sandbox shell/run` stay blocked across every MCP profile (`deny_human_only`). |

[↑ Back to Top](#table-of-contents)
