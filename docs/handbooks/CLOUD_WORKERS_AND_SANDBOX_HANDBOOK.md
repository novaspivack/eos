# Cloud Workers, Elastic Nodes & Hardened Sandboxes Handbook

Run untrusted multi-user repositories safely inside isolated local OCI containers (`cns sandbox`), integrate native **Cloud Coding Agents** (**Cognition Devin**, **OpenHands**, **Grok Build / Cursor Cloud**, **OpenAI Codex Cloud**, **GitHub Codespaces**), attach elastic **Docker and GPU worker nodes**, and cap CPU, RAM, and rolling 24-hour LLM/token donations with **SETI@home quotas**. This handbook serves contributors joining external Metaswarms and operators running cloud or GPU worker pods.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

SwarmCNS™ combines an **asymmetric zero-trust sandbox model** with hardware-aware worker scheduling and rolling 24-hour contribution quotas. You get zero-friction bare-metal execution on your own solo repositories, while external multi-user Metaswarms and remote cloud workers run inside hardened Linux OCI containers with kernel-verified containment and strict CPU, RAM, and spend caps.

### What Problem It Solves

Joining someone else's repository or connecting cloud coding agents introduces three immediate risks:

1. **Untrusted build and test execution:** Remote `.devcontainer` files, Makefiles, or test suites can inspect your home directory, steal SSH keys, or exfiltrate secrets over the network.
2. **Resource starvation:** Parallel build tools and test runners often ignore laptop limits and spawn dozens of threads until your machine freezes.
3. **Runaway token and cloud bills:** Uncapped multi-agent loops can burn through daily LLM tokens or cloud compute credits before anyone notices.

SwarmCNS addresses all three mechanically: `cns sandbox` enforces offline, non-root containers without trusting repository-supplied DevContainer hooks; kernel cgroups and thread-pool throttling prevent CPU/RAM exhaustion; and SETI@home quotas cap rolling 24-hour card claims, tokens, and USD spend.

### Who It Is For

- **External contributors** joining a `multi_user` Metaswarm safely from a laptop using the Global Trusted CLI (`~/.cns/bin/cns`).
- **Cloud agent operators** connecting Cognition Devin, OpenHands, Cursor Cloud, OpenAI Codex Cloud, or GitHub Codespaces alongside local IDE agents.
- **Infrastructure leads** attaching elastic Docker or CUDA GPU worker pods to run heavy build, training, or verification cards off developer machines.

### Key Mental Model & Non-Destructive Defaults

- **Asymmetric friction:** Your own `solo` repositories—and the `team.leader` working on their own repository—stay **100% zero-friction** on bare metal. Mandatory sandboxing activates only when you join someone else's `multi_user` Metaswarm (`joined_multi_user: true`).
- **Kernel-verified containment:** SwarmCNS never relies on spoofable environment variables to decide whether an agent is sandboxed; it checks root-owned kernel and container markers before lifting `SandboxRequiredError`.
- **Volunteer-style resource caps:** Just like SETI@home, you choose the exact CPU cores, RAM, GPU tier, and rolling 24-hour token/USD budget each device or pod donates.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | How SwarmCNS Sandboxes & Cloud Workers Help | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **External Contributor Joining a Community Metaswarm** | Redeems a Team Leader invite on an unfamiliar repository | `cns team join` sets `require_sandbox: true`; `cns sandbox run` runs code inside a `--network=none` non-root container | Untrusted tests cannot read `~/.ssh`, cloud credentials, or host `$HOME` |
| **Cloud Coding Agent in Parallel Fleet** | Launches Devin Cloud or OpenHands alongside local Antigravity/Claude sessions | Detects kernel container runtime (`cloud_agent_hints`) and connects via `--client devin` MCP config | Cloud VM coordinates atomically over Git refs and board sync without colliding with laptop agents |
| **ML / Lean Engineer Offloading Heavy Workloads** | Epic includes `gpu_required: true` or `resources.tier: heavy` cards | Onboards an elastic CUDA pod via `device detect` and filters with `ready --fit-local` | Laptops stay responsive while GPU pods claim and verify heavy training or formalization cards |
| **Contributor Bounding LLM & Compute Spend** | Wants to donate spare capacity without risking an unexpected bill | Configures `max_cards_per_day`, `max_daily_tokens`, and `max_daily_cost_usd` in `.cns-local/device_profile.json` | `claim` fails closed with `QuotaExceededError` the moment any rolling 24h cap is reached |
| **Maintainer Running External Role-Stack Bake-Offs** | Compares models/runners on public benchmark cards | `evaluate_bakeoff_dispatch_gate()` blocks private cards and scrubs `GH_TOKEN`/`SSH_AUTH_SOCK` | External benchmark runners cannot access private streams or host Git credentials |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Onboarding an Elastic GPU Worker Pod + Sandboxed Contributor Verification

1. **Contributor verifies out-of-repo first:** Before opening an external repository on their laptop, a contributor runs `~/.cns/bin/cns verify-repo --strict --repo /path/to/repo` so SwarmCNS scans for tampered hooks, untrusted `.mcp.json` traps, and unsafe scripts from outside the repo.
2. **Mandatory sandbox engages on `team join`:** After redeeming a Leader invite, `.cns-local/policy.json` records `joined_multi_user: true` and `require_sandbox: true`. Trying to run tests or claim cards bare-metal fails closed with `SandboxRequiredError`.
3. **Elastic GPU worker pod joins the Metaswarm:** Meanwhile, an operator boots a Linux CUDA container built with a root-owned `/.eos-sandbox-verified` marker, joins as `gpu-worker-1`, runs `cns device detect`, and updates `.cns-local/device_profile.json` to offer `max_tier: gpu` and a `$15.00/day` SETI@home cap.
4. **Hardware-matched claim & CFS throttling:** `gpu-worker-1` runs `ready --fit-local`, receives `GPU-01` (`gpu_required: true`), approves and claims it, logs `25,000` tokens (`$0.15`) via `cns usage record`, and syncs progress back on `refs/eos/users/gpu-worker-1`. On the contributor's laptop, `cns sandbox run` runs the verification suite under `--cpus=4 --memory=8g --network=none`, keeping the host isolated and responsive.

```text
[eos trust] joined_multi_user=true require_sandbox=true -> bare-metal claim blocked (SandboxRequiredError)
[eos sandbox] OCI verified (/.eos-sandbox-verified uid=0) | cpus=4 memory=8g pids=256 network=none
[eos device] gpu-worker-1 ready --fit-local -> matched GPU-01 (min_vram_gb=16) | 24h cap: $0.15 / $15.00
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Build the Hardened Reference OCI Image

Build SwarmCNS's hardened reference sandbox image once from [`examples/zero-trust-sandbox/`](../../examples/zero-trust-sandbox/README.md) instead of trusting remote `.devcontainer/devcontainer.json` scripts:

```sh
# Build the hardened reference OCI sandbox image
docker build -t eos-zero-trust-sandbox:0.8 examples/zero-trust-sandbox
```

### Step 2: Inspect Trust & Run Commands Inside the Sandbox

Use the out-of-repo Global Trusted CLI (`~/.cns/bin/cns`) to verify the repository, inspect sandbox detection, and execute untrusted commands offline by default:

```sh
# 1. Inspect repo verification, trust policy, sandbox detection, and approved card count
~/.cns/bin/cns trust status --repo /path/to/repo

# 2. Check OS/kernel sandbox detection, Docker daemon state, offered caps, and throttle env
~/.cns/bin/cns sandbox status --repo /path/to/repo

# 3. Open an interactive isolated shell inside the container (default --network=none)
~/.cns/bin/cns sandbox shell --repo /path/to/repo

# 4. Run an untrusted test command inside the container with network disabled
~/.cns/bin/cns sandbox run --repo /path/to/repo -- pytest -q

# 5. Allow outbound bridge networking only when explicitly needed (e.g., package fetch)
~/.cns/bin/cns sandbox run --repo /path/to/repo --network bridge -- pytest -q
```

If you prefer opening the repository in VS Code, Cursor, or Antigravity via a safe generated DevContainer (without altering the repo's own `.devcontainer/`), generate a gitignored one under `.cns-local/devcontainer/`:

```sh
# Generate a gitignored DevContainer config under .cns-local/devcontainer/
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/repo
```

### Step 3: Onboard an Elastic Docker or GPU Worker Node

To attach a cloud Docker or CUDA GPU container to a Metaswarm:

```sh
# 1. Verify the repository strictly before opening or claiming
~/.cns/bin/cns verify-repo --strict --repo /workspace

# 2. Fetch control refs, redeem a Leader invite, and push the node's user ref
~/.cns/bin/cns board sync --pull-only --repo /workspace
~/.cns/bin/cns team join "eos-invite://v1/..." --handle gpu-worker-1 --repo /workspace
~/.cns/bin/cns board sync --push-only --repo /workspace

# 3. Auto-detect CPU, RAM, free disk, NVIDIA GPU/VRAM (nvidia-smi), and Docker
~/.cns/bin/cns device detect --repo /workspace --json
~/.cns/bin/cns device show --repo /workspace
```

After the Team Leader runs `cns team accept-join <INV-...>` and `board sync`, the worker node is authorized on `refs/eos/users/gpu-worker-1`. Because `team join` initializes conservative defaults (`max_tier: standard` and `gpu.available: false`), update `.cns-local/device_profile.json` (or use Dashboard **Identity & Team Governance** → **Save Capacity & Quota Limits**) on dedicated GPU pods to offer `max_tier: gpu` and `gpu: {"available": true}`, then claim matching cards:

```sh
# Claim hardware-matched cards and sync progress
~/.cns/bin/cns --repo /workspace ready --fit-local --epic specs/EPIC_001_APP
~/.cns/bin/cns --repo /workspace trust approve GPU-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns --repo /workspace claim GPU-01 --agent gpu-worker-1 --epic specs/EPIC_001_APP
~/.cns/bin/cns board sync --repo /workspace
```

### Step 4: Connect Cloud Coding Agents & Track SETI@home Quotas

For **Cognition Devin**, generate a `--client devin` MCP block or test the offline cross-agent collision demo:

```sh
# 1. Generate Devin MCP config (cos or full profile)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin --agent devin-cloud-1

# 2. Run the offline Devin Cloud + Claude Code + Antigravity zero-collision demo
python3 examples/collision-lab/devin_cross_agent_demo.py --json
```

Inspect, log, or reset rolling 24-hour contribution quotas with `cns usage`:

```sh
# Show rolling 24h claims, tokens, USD cost, and active caps
~/.cns/bin/cns usage show --repo /path/to/repo

# Record token, Devin ACU, and USD spend for a card
~/.cns/bin/cns usage record --tokens 25000 --acus 2.5 --cost-usd 0.15 --card S1-02 --repo /path/to/repo

# Reset the local usage ledger
~/.cns/bin/cns usage reset --repo /path/to/repo
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Asymmetric Zero-Trust Sandbox Model

SwarmCNS keeps your own `solo` repositories — and the `team.leader` working on their own repository — **100% zero-friction**, with no container requirement.

When you **join someone else's `multi_user` Metaswarm** via `cns team join`, SwarmCNS writes `joined_multi_user: true` and `require_sandbox: true` into `.cns-local/policy.json` (`0600`). Attempting to claim cards on bare metal outside a verified container fails closed with `SandboxRequiredError`.

A human who inspects and fully trusts a repository on bare metal can explicitly opt out or re-enable enforcement from a local terminal:

```sh
# Human-only bare-metal opt-out (agents MUST NEVER run this autonomously)
~/.cns/bin/cns trust allow-unsandboxed --ack-host-risk --repo /path/to/repo

# Re-enable mandatory sandbox enforcement at any time
~/.cns/bin/cns trust require-sandbox --repo /path/to/repo

# For human-opted-out bare-metal runs, apply nice -n 10 + thread-pool caps
~/.cns/bin/cns sandbox run --repo /path/to/repo --local-nice -- pytest -q
```

### Hardened Local Container Isolation (`cns sandbox`)

Instead of trusting a remote repository's own `.devcontainer/devcontainer.json` (which can run arbitrary `initializeCommand` host scripts), SwarmCNS ships a hardened reference OCI image and DevContainer specification in [`examples/zero-trust-sandbox/`](../../examples/zero-trust-sandbox/README.md), managed by `cns sandbox` (`framework/cns_sandbox.py`). `cns sandbox init-devcontainer` writes a profile-tuned `.cns-local/devcontainer/devcontainer.json` and `Dockerfile` (gitignored, never modifying the repository's `.devcontainer/`).

Both `build_docker_run_args()` and `write_safe_devcontainer()` enforce strict container isolation by default:

| Isolation Boundary | Enforced Behavior |
| :--- | :--- |
| **Non-root user & isolated `$HOME`** | Runs as `eosuser` with `HOME=/workspace/.cns-local/sandbox-home` and a root-owned `0444` `/.eos-sandbox-verified` marker. |
| **Dropped privileges & fork caps** | Enforces `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit=256`, and `--tmpfs /tmp:rw,noexec,nosuid,size=512m`. |
| **Offline by default** | Sets `--network=none` unless `--network bridge` is explicitly requested. |
| **Zero host secret mounts** | Never mounts host `$HOME`, `~/.ssh`, cloud credential directories, or `/var/run/docker.sock`, and writes zero host `initializeCommand` hooks. |
| **Read-only `.cns-local/` protection** | Bind-mounts `/workspace/.cns-local` **read-only** (explicitly pinning `policy.json`, `approvals.json`, `identity.json`, `device_profile.json`, and `devcontainer`), with selective read-write mounts **only** for `.cns-local/sandbox-home` and `.cns-local/usage_ledger.json`. |
| **Optional trusted CLI mount** | When `~/.cns/trusted` exists on the host, mounts it read-only at `/opt/eos-trusted`. |

### Kernel CFS Limits and Thread-Pool Throttling

Untrusted build scripts or test suites often hardcode `multiprocessing.Pool(64)` or `pytest -n auto` and starve your machine. `framework/cns_sandbox.py` reads your offered hardware limits from `.cns-local/device_profile.json` (merged over `~/.cns/device_profile.json`) and enforces **two complementary layers**.

#### Layer 1: Linux Kernel Cgroup Limits

| Docker Flag | Effect |
| :--- | :--- |
| `--cpus=<cpu_cores>` | Caps total CPU scheduler quota at the kernel CFS level regardless of how many processes are spawned |
| `--memory=<ram_gb>g` | Enforces a hard memory limit so runaway allocations cannot OOM-crash the host |
| `--pids-limit=256` | Stops fork bombs and runaway worker process trees |

#### Layer 2: Thread-Pool Environment Throttles

`build_resource_throttle_env()` sets standard thread-pool variables from `cpu_cores`, `ram_gb`, and `max_subagents_per_card` so well-behaved runtimes stay within your offered budget:

| Environment Variables | Bound Value |
| :--- | :--- |
| `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS` | `cpu_cores` |
| `RAYON_NUM_THREADS`, `GOMAXPROCS`, `JULIA_NUM_THREADS` | `cpu_cores` |
| `CMAKE_BUILD_PARALLEL_LEVEL`, `PYTEST_XDIST_AUTO_NUM_WORKERS`, `CNS_OFFERED_CPU_CORES` | `cpu_cores` |
| `CNS_OFFERED_RAM_GB` | `ram_gb` |
| `CNS_MAX_SUBAGENTS` | `max_subagents_per_card` |

### Native Cloud Coding Agents & Anti-Spoofing Detection

Cloud coding environments — including **Cognition Devin** (**Devin Cloud**, **Devin Desktop**, **Devin CLI**, **Devin Outposts**), **OpenHands**, **Grok Build / Cursor Cloud Agents**, **OpenAI Codex Cloud**, **GitHub Codespaces**, **Railway**, and **Kubernetes** pods — already run inside Linux OCI containers.

#### Kernel-Verified Detection (Anti-Spoofing)

`cns_trust.detect_sandbox_environment()` **never** trusts spoofable unprivileged environment variables such as `DEVCONTAINER=1`, `DEVIN_SESSION_ID=1`, `COGNITION_DEVIN=1`, or `OPENHANDS_SANDBOX=1` to grant sandbox clearance. Instead, it requires root-owned (`st_uid == 0`, non-symlink) OS and kernel markers:

| Detection Signal | What SwarmCNS Checks |
| :--- | :--- |
| **`/.eos-sandbox-verified`** | Root-owned (`0444`) SwarmCNS sandbox marker file |
| **`/.dockerenv` & `/run/.containerenv`** | Root-owned container runtime markers on Linux |
| **`/proc/1/cgroup`** | Kernel cgroup strings (`docker`, `containerd`, `kubepods`, `libpod`, `buildkit`, `colima`) |
| **`/proc/self/mountinfo`** | `overlay` root filesystem mount |

Once kernel containment is verified, `sandbox_status()` also reports informational `cloud_agent_hints` detected from environment indicators (`devin-cloud`, `openhands-cloud`, `cursor-cloud-agent`, `grok-build-cloud`, `openai-codex-cloud`, `github-codespaces`, `railway`, `kubernetes`, `devcontainer`). On bare metal, `cloud_agent_hints` stays `[]` and setting `DEVIN_*` or `OPENHANDS_*` variables never bypasses `SandboxRequiredError`.

#### Cognition Devin Integration Kit

Connect Cognition Devin directly alongside Antigravity, Claude Code, Codex, and Cursor using SwarmCNS's first-class integration kit:

- **16 KiB-safe `AGENTS.md` + `cns-workflow` skill:** Keep root `AGENTS.md` compact so Devin reads the atomic claim contract within its 16 KiB boot window and loads full steps on demand from `.agents/skills/cns-workflow/SKILL.md`.
- **Native `--client devin` MCP config:** Print a ready-to-paste `stdio` JSON block (`mcpServers.eos`) without creating repo-local `.mcp.json` files.
- **Playbook, lifecycle hooks & API/MCP bridge:** Use Pre-Tool pause guards (`board status --json`), Pre-Push strict checks (`stale --strict` + `check-privacy --strict`), per-card spend `budget:` caps, and `epic.py board sync` across isolated Devin Cloud VMs. See the complete walkthrough in [`examples/integrations/devin-cns-integration.md`](../../examples/integrations/devin-cns-integration.md).

### SETI@home Rolling 24-Hour Contribution Quotas

Just like volunteer computing in SETI@home, you decide exactly how much CPU, RAM, and LLM token or USD spend your device or cloud node contributes to an external Metaswarm.

#### Quota Keys in Local Device Profile

| Key | Joiner Default | Meaning |
| :--- | :--- | :--- |
| `max_concurrent_agents` | `1` | Max simultaneous active local claims on this repo |
| `max_subagents_per_card` | `2` | Exported as `CNS_MAX_SUBAGENTS` inside sandboxes |
| `max_cards_per_day` | `5` | Max `claim` events allowed in a rolling 24-hour window |
| `max_daily_tokens` | `null` *(unlimited)* | Max tokens logged in a rolling 24-hour window |
| `max_daily_cost_usd` | `null` *(unlimited)* | Max USD cost logged in a rolling 24-hour window |

*(Solo repositories default to `null` / unlimited quotas and `max_tier: unrestricted`.)*

Rolling 24-hour events are recorded in gitignored `.cns-local/usage_ledger.json` (`0600`, automatically pruned after 7 days). When any quota is reached, `claim` fails closed with `QuotaExceededError`. Adjust your caps in `.cns-local/device_profile.json` or Dashboard **Identity & Team Governance**, or pass human-only `--override-quota` interactively in a local terminal (never over MCP and never autonomously by an agent).

### Verification Checklist & Honest Operational Boundaries

#### Sandbox & Cloud Worker Checklist

- [ ] Global Trusted CLI installed from official `https://github.com/swarmcns/swarmcns` (`~/.cns/bin/cns`).
- [ ] `cns verify-repo --strict --repo <path>` passed before opening or joining.
- [ ] `cns sandbox status --repo <path>` confirms `sandboxed / OCI: YES` (or human explicitly opted out locally via `trust allow-unsandboxed --ack-host-risk`).
- [ ] `.cns-local/device_profile.json` reflects intended `cpu_cores`, `ram_gb`, `max_tier`, GPU/Docker toggles, and rolling 24h SETI@home quotas.

#### Honest Operational Boundaries

- **Container strength depends on the host OCI runtime:** `cns sandbox` hardens `docker run` and DevContainers (`--cap-drop=ALL`, `no-new-privileges`, `--network=none`, read-only `.cns-local/`), but relies on your underlying Docker, Colima, or Linux kernel isolation.
- **`--network=bridge` opens outbound network access:** Keep `--network=none` (default) whenever executing untrusted code that does not require network access.
- **Remote Git credentials on cloud worker pods:** Elastic worker pods pushing to `refs/eos/users/<handle>` require repository Git push credentials; scope those credentials strictly to the intended repository and follow least privilege.
- **Usage ledger relies on cooperative reporting:** Claim counts (`claims_24h`) are tracked automatically on `claim`; token, ACU (`--acus`), and USD spend totals (`tokens_24h`, `cost_usd_24h`) reflect events recorded via `cns usage record`, MCP `cns_usage_record`, opt-in local session log ingestion (`cns usage ingest` for Claude Code, Codex, and OpenCode RO-SQLite), or the opt-in loopback OTLP receiver (`cns usage otlp-listen`).
- **Bake-off & holdout isolation:** Role-Stack Bake-Offs (`cns bakeoff run`) enforce `evaluate_bakeoff_dispatch_gate()` (blocking private cards from external runners and scrubbing `GH_TOKEN`/`GITHUB_TOKEN`/`SSH_AUTH_SOCK`), while **Holdout Scenarios** (`holdout.paths` + `verify --holdout`) and **Typed Personas** (`can_edit_code: false`) prevent test-rubric tampering or read-only agent code edits.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Zero-Trust Sandbox Example README](../../examples/zero-trust-sandbox/README.md) — Reference sandbox image build & DevContainer walkthrough
- [Zero-Trust Sandbox Dockerfile](../../examples/zero-trust-sandbox/Dockerfile) — Hardened non-root OCI image definition
- [Devin + SwarmCNS Integration Guide](../../examples/integrations/devin-cns-integration.md) — Complete Cognition Devin Cloud, CLI & Outposts setup
- [Security Policy](../../SECURITY.md) — Out-of-repo trust boundary and sandbox guarantees
- [SwarmCNS User Guide](../USER_GUIDE.md) — Core repository workflow, claims, and verification
- [SwarmCNS FAQ](../FAQ.md) — Common questions on multi-user safety and sandboxes
- [SwarmCNS Vocabulary](../VOCABULARY.md) — Definitions of SwarmCNS terms
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) — Team invites, hidden Git control refs, and moderation
- [Chief of Staff & MCP Integration Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) — Least-privilege MCP profiles and `--client devin` setup

[↑ Back to Top](#table-of-contents)
