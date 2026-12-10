# Cloud Workers, Elastic Nodes & Hardened Sandboxes Handbook

Run untrusted multi-user repositories safely inside isolated local OCI containers (`eos sandbox`), integrate native **Cloud Coding Agents** (**Cognition Devin**, **OpenHands**, **Grok Build / Cursor Cloud**, **OpenAI Codex Cloud**, **GitHub Codespaces**), attach elastic **Docker and GPU worker nodes**, and cap CPU, RAM, and rolling 24-hour LLM/token donations with **SETI@home quotas**. This guide is for contributors joining external Metaswarms and operators running cloud worker pods.

## Table of Contents

1. [Asymmetric Zero-Trust Sandbox Model](#asymmetric-zero-trust-sandbox-model)
2. [Hardened Local Container Sandboxes (eos sandbox)](#hardened-local-container-sandboxes-eos-sandbox)
3. [Kernel CFS Limits and Thread-Pool Throttling](#kernel-cfs-limits-and-thread-pool-throttling)
4. [Native Cloud Coding Agents (Devin, OpenHands, Cursor Cloud, Codex Cloud, Codespaces)](#native-cloud-coding-agents-devin-openhands-cursor-cloud-codex-cloud-codespaces)
5. [Running Elastic Docker and GPU Worker Nodes](#running-elastic-docker-and-gpu-worker-nodes)
6. [SETI@home Rolling 24-Hour Contribution Quotas](#setihome-rolling-24-hour-contribution-quotas)
7. [Verification Checklist and Honest Boundaries](#verification-checklist-and-honest-boundaries)
8. [Related Documentation](#related-documentation)

---

## Asymmetric Zero-Trust Sandbox Model

EOS keeps your own `solo` repositories — and the `team.leader` working on their own repository — **100% zero-friction**, with no container requirement.

When you **join someone else's `multi_user` Metaswarm** via `eos team join`, EOS writes `joined_multi_user: true` and `require_sandbox: true` into `.eos-local/policy.json` (`0600`). Attempting to claim cards on bare metal outside a verified container fails closed with `SandboxRequiredError`.

A human who inspects and fully trusts a repository on bare metal can explicitly opt out or re-enable enforcement from a local terminal:

```sh
# Inspect repo verification, trust policy, sandbox detection, and approved card count
~/.eos/bin/eos trust status --repo /path/to/repo

# Human-only bare-metal opt-out (agents MUST NEVER run this autonomously)
~/.eos/bin/eos trust allow-unsandboxed --ack-host-risk --repo /path/to/repo

# Re-enable mandatory sandbox enforcement at any time
~/.eos/bin/eos trust require-sandbox --repo /path/to/repo
```

[↑ Back to Top](#table-of-contents)

---

## Hardened Local Container Sandboxes (eos sandbox)

Instead of trusting a remote repository's own `.devcontainer/devcontainer.json` (which can run arbitrary `initializeCommand` host scripts), EOS ships a hardened reference OCI image and DevContainer specification in [`examples/zero-trust-sandbox/`](../../examples/zero-trust-sandbox/README.md), managed by `eos sandbox` (`framework/eos_sandbox.py`).

### 1. Build the Reference Image Once

```sh
# Build the hardened reference OCI sandbox image
docker build -t eos-zero-trust-sandbox:0.8 examples/zero-trust-sandbox
```

### 2. Inspect, Launch a Shell, or Run Commands

```sh
# Check OS/kernel sandbox detection, Docker daemon state, offered caps, and throttle env
~/.eos/bin/eos sandbox status --repo /path/to/repo

# Open an interactive isolated shell inside the container (default --network=none)
~/.eos/bin/eos sandbox shell --repo /path/to/repo

# Run an untrusted test command inside the container with network disabled
~/.eos/bin/eos sandbox run --repo /path/to/repo -- pytest -q

# Allow outbound bridge networking only when explicitly needed (e.g., package fetch)
~/.eos/bin/eos sandbox run --repo /path/to/repo --network bridge -- pytest -q

# For human-opted-out bare-metal runs, apply nice -n 10 + thread-pool caps
~/.eos/bin/eos sandbox run --repo /path/to/repo --local-nice -- pytest -q
```

### 3. Or Open a Clean DevContainer (VS Code / Cursor / Antigravity)

```sh
# Generate a gitignored DevContainer config under .eos-local/devcontainer/
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/repo
```

This writes a profile-tuned `.eos-local/devcontainer/devcontainer.json` and `Dockerfile` (gitignored, never modifying the repository's `.devcontainer/`).

### What the Hardened Container Enforces

Both `build_docker_run_args()` and `write_safe_devcontainer()` enforce strict container isolation by default:

| Isolation Boundary | Enforced Behavior |
| :--- | :--- |
| **Non-root user & isolated `$HOME`** | Runs as `eosuser` with `HOME=/workspace/.eos-local/sandbox-home` and a root-owned `0444` `/.eos-sandbox-verified` marker. |
| **Dropped privileges & fork caps** | Enforces `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit=256`, and `--tmpfs /tmp:rw,noexec,nosuid,size=512m`. |
| **Offline by default** | Sets `--network=none` unless `--network bridge` is explicitly requested. |
| **Zero host secret mounts** | Never mounts host `$HOME`, `~/.ssh`, cloud credential directories, or `/var/run/docker.sock`, and writes zero host `initializeCommand` hooks. |
| **Read-only `.eos-local/` protection** | Bind-mounts `/workspace/.eos-local` **read-only** (explicitly pinning `policy.json`, `approvals.json`, `identity.json`, `device_profile.json`, and `devcontainer`), with selective read-write mounts **only** for `.eos-local/sandbox-home` and `.eos-local/usage_ledger.json`. |
| **Optional trusted CLI mount** | When `~/.eos/trusted` exists on the host, mounts it read-only at `/opt/eos-trusted`. |

[↑ Back to Top](#table-of-contents)

---

## Kernel CFS Limits and Thread-Pool Throttling

Untrusted build scripts or test suites often hardcode `multiprocessing.Pool(64)` or `pytest -n auto` and starve your machine. `framework/eos_sandbox.py` reads your offered hardware limits from `.eos-local/device_profile.json` (merged over `~/.eos/device_profile.json`) and enforces **two complementary layers**.

### Layer 1: Linux Kernel Cgroup Limits

| Docker Flag | Effect |
| :--- | :--- |
| `--cpus=<cpu_cores>` | Caps total CPU scheduler quota at the kernel CFS level regardless of how many processes are spawned |
| `--memory=<ram_gb>g` | Enforces a hard memory limit so runaway allocations cannot OOM-crash the host |
| `--pids-limit=256` | Stops fork bombs and runaway worker process trees |

### Layer 2: Thread-Pool Environment Throttles

`build_resource_throttle_env()` sets standard thread-pool variables from `cpu_cores`, `ram_gb`, and `max_subagents_per_card` so well-behaved runtimes stay within your offered budget:

| Environment Variables | Bound Value |
| :--- | :--- |
| `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS` | `cpu_cores` |
| `RAYON_NUM_THREADS`, `GOMAXPROCS`, `JULIA_NUM_THREADS` | `cpu_cores` |
| `CMAKE_BUILD_PARALLEL_LEVEL`, `PYTEST_XDIST_AUTO_NUM_WORKERS`, `EOS_OFFERED_CPU_CORES` | `cpu_cores` |
| `EOS_OFFERED_RAM_GB` | `ram_gb` |
| `EOS_MAX_SUBAGENTS` | `max_subagents_per_card` |

[↑ Back to Top](#table-of-contents)

---

## Native Cloud Coding Agents (Devin, OpenHands, Cursor Cloud, Codex Cloud, Codespaces)

Cloud coding environments — including **Cognition Devin** (**Devin Cloud**, **Devin Desktop**, **Devin CLI**, **Devin Outposts**), **OpenHands**, **Grok Build / Cursor Cloud Agents**, **OpenAI Codex Cloud**, **GitHub Codespaces**, **Railway**, and **Kubernetes** pods — already run inside Linux OCI containers.

### Kernel-Verified Detection (Anti-Spoofing)

`eos_trust.detect_sandbox_environment()` **never** trusts spoofable unprivileged environment variables such as `DEVCONTAINER=1`, `DEVIN_SESSION_ID=1`, `COGNITION_DEVIN=1`, or `OPENHANDS_SANDBOX=1` to grant sandbox clearance. Instead, it requires root-owned (`st_uid == 0`, non-symlink) OS and kernel markers:

| Detection Signal | What EOS Checks |
| :--- | :--- |
| **`/.eos-sandbox-verified`** | Root-owned (`0444`) EOS sandbox marker file |
| **`/.dockerenv` & `/run/.containerenv`** | Root-owned container runtime markers on Linux |
| **`/proc/1/cgroup`** | Kernel cgroup strings (`docker`, `containerd`, `kubepods`, `libpod`, `buildkit`, `colima`) |
| **`/proc/self/mountinfo`** | `overlay` root filesystem mount |

Once kernel containment is verified, `sandbox_status()` also reports informational `cloud_agent_hints` detected from environment indicators (`devin-cloud`, `openhands-cloud`, `cursor-cloud-agent`, `grok-build-cloud`, `openai-codex-cloud`, `github-codespaces`, `railway`, `kubernetes`, `devcontainer`). On bare metal, `cloud_agent_hints` stays `[]` and setting `DEVIN_*` or `OPENHANDS_*` variables never bypasses `SandboxRequiredError`.

### Cognition Devin (Devin Cloud, Desktop, CLI & Outposts)

Connect Cognition Devin directly alongside Antigravity, Claude Code, Codex, and Cursor using EOS's first-class integration kit:

- **16 KiB-safe `AGENTS.md` + `eos-workflow` skill:** Keep root `AGENTS.md` compact so Devin reads the atomic claim contract within its 16 KiB boot window and loads full steps on demand from `.agents/skills/eos-workflow/SKILL.md`.
- **Native `--client devin` MCP config:** Print a ready-to-paste `stdio` JSON block (`mcpServers.eos`) without creating repo-local `.mcp.json` files.
- **Playbook, lifecycle hooks & API/MCP bridge:** Use Pre-Tool pause guards (`board status --json`), Pre-Push strict checks (`stale --strict` + `check-privacy --strict`), per-card spend `budget:` caps, and `epic.py board sync` across isolated Devin Cloud VMs.

```sh
# 1. Generate Devin MCP config (cos or full profile)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client devin --agent devin-cloud-1

# 2. Run the offline Devin Cloud + Claude Code + Antigravity zero-collision demo
python3 examples/collision-lab/devin_cross_agent_demo.py --json
```

See the complete step-by-step guide in [`examples/integrations/devin-eos-integration.md`](../../examples/integrations/devin-eos-integration.md).

[↑ Back to Top](#table-of-contents)

---

## Running Elastic Docker and GPU Worker Nodes

Teams can attach elastic cloud Docker or CUDA GPU containers to a Metaswarm so heavy build, ML, or evaluation cards (`resources.tier: heavy` or `gpu`, `gpu_required: true`, `min_vram_gb`) run safely off developer laptops.

### Step-by-Step Elastic Node Onboarding

1. **Boot a verified container:** Start from `eos-zero-trust-sandbox:0.8` or a CUDA base image containing a root-owned `0444` `/.eos-sandbox-verified` marker and `~/.eos/bin/eos` installed from `https://github.com/novaspivack/eos`.
2. **Verify the repository strictly before opening or claiming:**

   ```sh
   ~/.eos/bin/eos verify-repo --strict --repo /workspace
   ```

3. **Fetch control refs, redeem a Leader invite, and sync the node's ref:**

   ```sh
   ~/.eos/bin/eos board sync --pull-only --repo /workspace
   ~/.eos/bin/eos team join "eos-invite://v1/..." --handle gpu-worker-1 --repo /workspace
   ~/.eos/bin/eos board sync --push-only --repo /workspace
   ```

   *(After the Leader runs `eos team accept-join <INV-...>` and `board sync`, the worker node is authorized on its own `refs/eos/users/gpu-worker-1` ref.)*

4. **Detect node hardware and configure offered GPU capacity:**

   ```sh
   # Auto-detect CPU, RAM, free disk, NVIDIA GPU/VRAM (nvidia-smi), and Docker
   ~/.eos/bin/eos device detect --repo /workspace --json
   ~/.eos/bin/eos device show --repo /workspace
   ```

   *(Note: `team join` initializes conservative `.eos-local/device_profile.json` defaults with `max_tier: standard` and `gpu.available: false`. For an authorized dedicated GPU worker pod, update `.eos-local/device_profile.json` or Dashboard **Identity & Team Governance** → **Save Capacity & Quota Limits** to offer `max_tier: gpu` and `gpu: {"available": true}`.)*

5. **Claim locally eligible cards and sync progress:**

   ```sh
   ~/.eos/bin/eos --repo /workspace ready --fit-local --epic specs/EPIC_001_APP
   ~/.eos/bin/eos --repo /workspace trust approve GPU-01 --epic specs/EPIC_001_APP
   ~/.eos/bin/eos --repo /workspace claim GPU-01 --agent gpu-worker-1 --epic specs/EPIC_001_APP
   ~/.eos/bin/eos board sync --repo /workspace
   ```

[↑ Back to Top](#table-of-contents)

---

## SETI@home Rolling 24-Hour Contribution Quotas

Just like volunteer computing in SETI@home, you decide exactly how much CPU, RAM, and LLM token or USD spend your device or cloud node contributes to an external Metaswarm.

### Quota Keys in Local Device Profile

| Key | Joiner Default | Meaning |
| :--- | :--- | :--- |
| `max_concurrent_agents` | `1` | Max simultaneous active local claims on this repo |
| `max_subagents_per_card` | `2` | Exported as `EOS_MAX_SUBAGENTS` inside sandboxes |
| `max_cards_per_day` | `5` | Max `claim` events allowed in a rolling 24-hour window |
| `max_daily_tokens` | `null` *(unlimited)* | Max tokens logged in a rolling 24-hour window |
| `max_daily_cost_usd` | `null` *(unlimited)* | Max USD cost logged in a rolling 24-hour window |

*(Solo repositories default to `null` / unlimited quotas and `max_tier: unrestricted`.)*

### Managing and Inspecting Usage (`eos usage`)

Rolling 24-hour events are recorded in gitignored `.eos-local/usage_ledger.json` (`0600`, automatically pruned after 7 days):

```sh
# Show rolling 24h claims, tokens, USD cost, and active caps
~/.eos/bin/eos usage show --repo /path/to/repo

# Record token, Devin ACU, and USD spend for a card
~/.eos/bin/eos usage record --tokens 25000 --acus 2.5 --cost-usd 0.15 --card S1-02 --repo /path/to/repo

# Reset the local usage ledger
~/.eos/bin/eos usage reset --repo /path/to/repo
```

When any quota is reached, `claim` fails closed with `QuotaExceededError`. Adjust your caps in `.eos-local/device_profile.json` or Dashboard **Identity & Team Governance**, or pass human-only `--override-quota` interactively in a local terminal (never over MCP and never autonomously by an agent).

[↑ Back to Top](#table-of-contents)

---

## Verification Checklist and Honest Boundaries

### Sandbox & Cloud Worker Checklist

- [ ] Global Trusted CLI installed from official `https://github.com/novaspivack/eos` (`~/.eos/bin/eos`).
- [ ] `eos verify-repo --strict --repo <path>` passed before opening or joining.
- [ ] `eos sandbox status --repo <path>` confirms `sandboxed / OCI: YES` (or human explicitly opted out locally via `trust allow-unsandboxed --ack-host-risk`).
- [ ] `.eos-local/device_profile.json` reflects intended `cpu_cores`, `ram_gb`, `max_tier`, GPU/Docker toggles, and rolling 24h SETI@home quotas.

### Honest Operational Boundaries

- **Container strength depends on the host OCI runtime:** `eos sandbox` hardens `docker run` and DevContainers (`--cap-drop=ALL`, `no-new-privileges`, `--network=none`, read-only `.eos-local/`), but relies on your underlying Docker, Colima, or Linux kernel isolation.
- **`--network=bridge` opens outbound network access:** Keep `--network=none` (default) whenever executing untrusted code that does not require network access.
- **Remote Git credentials on cloud worker pods:** Elastic worker pods pushing to `refs/eos/users/<handle>` require repository Git push credentials; scope those credentials strictly to the intended repository and follow least privilege.
- **Usage ledger relies on cooperative reporting:** Claim counts (`claims_24h`) are tracked automatically on `claim`; token, ACU (`--acus`), and USD spend totals (`tokens_24h`, `cost_usd_24h`) reflect events recorded via `eos usage record`, MCP `eos_usage_record`, opt-in local session log ingestion (`eos usage ingest` for Claude Code, Codex, and OpenCode RO-SQLite), or the opt-in loopback OTLP receiver (`eos usage otlp-listen`).
- **Bake-off & holdout isolation:** Role-Stack Bake-Offs (`eos bakeoff run`) enforce `evaluate_bakeoff_dispatch_gate()` (blocking private cards from external runners and scrubbing `GH_TOKEN`/`GITHUB_TOKEN`/`SSH_AUTH_SOCK`), while **Holdout Scenarios** (`holdout.paths` + `verify --holdout`) and **Typed Personas** (`can_edit_code: false`) prevent test-rubric tampering or read-only agent code edits.

## Related Documentation

- [Zero-Trust Sandbox Example README](../../examples/zero-trust-sandbox/README.md)
- [Zero-Trust Sandbox Dockerfile](../../examples/zero-trust-sandbox/Dockerfile)
- [Security Policy](../../SECURITY.md)
- [EOS User Guide](../USER_GUIDE.md)
- [EOS FAQ](../FAQ.md)
- [EOS Vocabulary](../VOCABULARY.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [Chief of Staff & MCP Integration Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
