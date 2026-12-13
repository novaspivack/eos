# Zero-Trust Metaswarm Sandbox (`eos-zero-trust-sandbox:0.8`)

Reference container image, DevContainer configuration, and deployment guide for isolating untrusted repository code and capping CPU/RAM usage when joining a multi-user SwarmCNS Metaswarm.

*(Nothing under `examples/` is copied into your repository by `scripts/install.py`. For your active repository, `eos sandbox init-devcontainer` writes a profile-tuned copy into gitignored `.eos-local/devcontainer/`.)*

---

## 1. Local Joiner Isolation (`eos sandbox` & DevContainer)

When you join someone else's `multi_user` Metaswarm (`team join`), SwarmCNS enables `require_sandbox: true` in `.eos-local/policy.json` by default (`team.leader` and `solo` repositories incur zero sandbox friction).

### Build the Reference Image Once

```sh
docker build -t eos-zero-trust-sandbox:0.8 examples/zero-trust-sandbox
```

### Run Interactive Shells or One-Shot Commands

```sh
# Check OS/kernel sandbox state, Docker daemon status, and active throttle caps
eos sandbox status --repo /path/to/repo

# Launch an isolated interactive shell with zero host $HOME / ~/.ssh / docker.sock mounts
eos sandbox shell --repo /path/to/repo

# Run untrusted tests inside the container with network disabled (--network=none)
eos sandbox run --repo /path/to/repo -- pytest -q
```

### Or Open in DevContainers (VS Code / Cursor / Antigravity)

Generate a repo-local, gitignored DevContainer tailored to your `.eos-local/device_profile.json` caps:

```sh
eos sandbox init-devcontainer --repo /path/to/repo
```

Both `build_docker_run_args()` and `write_safe_devcontainer()` enforce:

- Non-root `eosuser` with `HOME=/workspace/.eos-local/sandbox-home`
- Root-owned `0444` `/.eos-sandbox-verified` marker inside the image
- `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit=256`, and `--tmpfs /tmp:rw,noexec,nosuid,size=512m`
- `--network=none` by default
- Zero host `$HOME`, `~/.ssh`, cloud credential, or `/var/run/docker.sock` mounts
- Zero host `initializeCommand` hooks (which execute on the host before container startup)
- Optional read-only bind mount of `~/.eos/trusted` at `/opt/eos-trusted` when global trusted SwarmCNS is installed

If you fully trust the repository on bare metal and accept host risk, a human can explicitly opt out:

```sh
eos trust allow-unsandboxed --ack-host-risk --repo /path/to/repo
```

Opted-out host runs can still apply lowered scheduling priority and thread-pool caps via `build_local_nice_command()` (`nice -n 10`).

---

## 2. Hard OS Core & RAM Cgroup Capping (Even for Hardcoded Multiprocessing)

Untrusted test suites or build scripts often hardcode `multiprocessing.Pool(64)`, `pytest -n auto`, or multi-threaded BLAS/Rust/Go workers that ignore polite hints and starve your laptop.

`framework/cns_sandbox.py` enforces **two complementary layers** derived from `cns_device.load_effective_device_profile(repo_root)`:

1. **Kernel CFS & Memory Cgroup Caps (`docker run` / DevContainer `runArgs`):**
   - `--cpus=<cpu_cores>` caps total CPU quota at the Linux kernel scheduler level — even if code spawns 64 Python processes, their aggregate CPU time cannot exceed `<cpu_cores>`.
   - `--memory=<ram_gb>g` enforces a hard cgroup memory limit so runaway allocations cannot OOM-crash the host.
   - `--pids-limit=256` bounds fork bombs and runaway process trees.
2. **Thread-Pool Environment Throttling (`build_resource_throttle_env()`):**
   - Sets `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS`, `RAYON_NUM_THREADS`, `GOMAXPROCS`, `JULIA_NUM_THREADS`, `CMAKE_BUILD_PARALLEL_LEVEL`, `PYTEST_XDIST_AUTO_NUM_WORKERS`, and `CNS_OFFERED_CPU_CORES` to `cpu_cores`.
   - Sets `CNS_OFFERED_RAM_GB` from `ram_gb` and `CNS_MAX_SUBAGENTS` from `max_subagents_per_card`.

---

## 3. Cloud Agents & Dedicated Elastic Cloud Docker / GPU Metaswarm Worker Nodes

Because **Grok Build (Cursor Cloud Agents)**, **OpenAI Codex Cloud / ChatGPT sandboxes**, **GitHub Codespaces**, **Railway**, and **dedicated Docker/Kubernetes GPU worker pods** already execute inside Linux OCI containers, they work with SwarmCNS zero-trust sandboxing natively with zero extra configuration:

- `cns_trust.detect_sandbox_environment()` inspects OS/kernel and root-owned (`st_uid == 0`) isolation markers (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, `/proc/1/cgroup`, and overlayfs root mounts) — never spoofable unprivileged environment variables like `DEVCONTAINER=1`.
- `cns_sandbox.sandbox_status()` reports `is_sandboxed: true`, `in_oci_container: true`, and informational `cloud_agent_hints` (`cursor-cloud-agent`, `grok-build-cloud`, `openai-codex-cloud`, `github-codespaces`, `railway`, `kubernetes`, `devcontainer`) when running inside a verified container.

### Joining a Metaswarm from an Elastic Cloud Docker / GPU Worker Node

1. Run your worker inside this image (or a CUDA base image with `/.eos-sandbox-verified` owned by `root`).
2. Verify the target repository before claiming work:
   ```sh
   eos verify-repo --strict --repo /workspace
   ```
3. Join the Metaswarm and advertise the node's hardware profile (`heavy` / `gpu`):
   ```sh
   eos team join <invite-token> --repo /workspace
   eos device detect --repo /workspace
   ```
4. Claim eligible cards and sync progress safely over per-node sibling Git refs (`refs/eos/users/<node-handle>`) without granting any untrusted code access to a developer workstation.
