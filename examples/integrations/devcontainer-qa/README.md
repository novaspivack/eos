# Ephemeral Zero-Trust Devcontainer QA Harness

Run untrusted or isolation-sensitive QA commands (`pytest`, lint, build, smoke checks) inside an ephemeral, least-privilege **Docker / Colima** container and bind passing results into SwarmCNS `qa_gate` (`harness:devcontainer_qa`).

## Table of Contents

1. [Security Invariants](#1-security-invariants)
2. [Local Runtime Setup (Colima & Docker)](#2-local-runtime-setup-colima--docker)
3. [Running Ephemeral Devcontainer QA](#3-running-ephemeral-devcontainer-qa)
4. [Opt-In Deploy Preview & Rollback Receipt Hooks](#4-opt-in-deploy-preview--rollback-receipt-hooks)

---

## 1. Security Invariants

Every container launched by `cns_sandbox.run_devcontainer_qa()` and `cns_plan_gate.run_devcontainer_qa_gate()` enforces the 256-state Lean-4-ready gate (`evaluate_devcontainer_qa_gate`):

- **No privilege escalation:** `--cap-drop=ALL`, `--security-opt=no-new-privileges`, zero `--privileged`, zero `--cap-add`.
- **No host/socket mounts:** Never mounts `docker.sock`, Colima/OrbStack/containerd sockets, `$HOME`, `~/.ssh`, or host secrets. Masks `.cns-local/` and `.env*` files read-only.
- **Non-root UID:** Always passes explicit non-root `--user` (default `1000:1000`); `remoteUser: root` and `uid=0` are denied.
- **Loopback-only ports & default-off network:** Defaults to `--network=none`, blocks `--network=host`, and normalizes any `-p` publish ports strictly to `127.0.0.1:<host>:<container>`.
- **Scrubbed environment:** Strips host secrets (`*_TOKEN`, `*_KEY`, `*_SECRET`, `AWS_*`, `GITHUB_*`, etc.) plus `DOCKER_HOST`, `COLIMA_HOME`, `SSH_AUTH_SOCK`, `KUBECONFIG`, `LD_PRELOAD`, and `DYLD_*`.
- **Resource caps & guaranteed cleanup:** Enforces `--cpus`, `--memory`, `--pids-limit`, hard wall-clock `timeout_seconds`, `--name`/`--label cns.managed=true`/`--cidfile`, `try/finally: docker rm -f`, and `reap_orphan_containers()`.
- **Untrusted `devcontainer.json` refusal:** Unconditionally blocks `initializeCommand` and `dockerComposeFile`, and refuses lifecycle hooks (`postCreateCommand`, `onCreateCommand`, `updateContentCommand`, `postStartCommand`, `features`) unless `repo_trusted=True`.

[↑ Back to Top](#table-of-contents)

---

## 2. Local Runtime Setup (Colima & Docker)

On macOS with Colima:

```sh
# Install Colima + Docker CLI if needed, then start the runtime
brew install colima docker
colima start
```

Verify SwarmCNS detects your runtime cleanly:

```sh
python3 cns/epic.py sandbox status --json
```

If the daemon is stopped, `run_devcontainer_qa_gate()` fails closed with `deny_runtime_unavailable` and prints the exact `colima start` remediation hint.

[↑ Back to Top](#table-of-contents)

---

## 3. Running Ephemeral Devcontainer QA

Copy [`devcontainer.qa.example.json`](devcontainer.qa.example.json) as a baseline template and run [`qa-smoke-script.sh`](qa-smoke-script.sh), or invoke the Python API directly:

```sh
bash examples/integrations/devcontainer-qa/qa-smoke-script.sh /path/to/your-repo
```

Or run the gate from Python to record a `harness:devcontainer_qa` receipt bound to `(git_head, surface_tree_sha256)` in `.cns-local/plan_qa_receipts.json`:

```python
from pathlib import Path
from framework import cns_plan_gate

result = cns_plan_gate.run_devcontainer_qa_gate(
    Path("/path/to/your-repo"),
    image="python:3.12-slim",
    command_argv=["python3", "-m", "pytest", "-q"],
    devcontainer_path="examples/integrations/devcontainer-qa/devcontainer.qa.example.json",
    repo_trusted=False,
    epic_id="EPIC_001_APP",
    card_id="S1-01",
)
print(result["decision"], result["receipt_recorded"])
```

If any owned file or `git HEAD` changes after the run, `check_qa_gate()` automatically marks `harness:devcontainer_qa` stale (`STALE_SURFACE` or `STALE_HEAD`).

[↑ Back to Top](#table-of-contents)

---

## 4. Opt-In Deploy Preview & Rollback Receipt Hooks

External preview/deploy tooling (Cloudflare Workers, Vercel, Netlify, or local preview servers) can record SSRF-validated, digest-bound receipts into `qa_gate`:

```python
from framework import cns_plan_gate

cns_plan_gate.record_deploy_preview_receipt(
    "/path/to/your-repo",
    preview_url="https://pr-42.example.workers.dev",
    provider="cloudflare",
    check_passed=True,
    evidence_note="Smoke HTTP 200 OK",
    epic_id="EPIC_001_APP",
    card_id="S1-01",
)

cns_plan_gate.record_rollback_receipt(
    "/path/to/your-repo",
    rollback_cmd_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    provider="generic",
    verified=True,
    evidence_note="Verified rollback script dry-run",
    epic_id="EPIC_001_APP",
    card_id="S1-01",
)
```

Both hooks enforce `https://` (blocking RFC1918/link-local/metadata SSRF IPs) or loopback `http://127.0.0.1` / `http://localhost`, redact URL query strings and secrets, never execute `shell=True`, and automatically invalidate on `STALE_HEAD` or `STALE_SURFACE`.

[↑ Back to Top](#table-of-contents)
