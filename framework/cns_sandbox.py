"""Zero-trust container sandbox builder, thread-throttle mapper, and DevContainer
generator for multi-user EOS Metaswarms (EPIC_006_TRB).

Pure Python 3.10+ stdlib + sibling ``_atomic``, ``cns_device``, and ``cns_trust`` only.

Design invariants:
- Never passes ``shell=True`` to ``subprocess``.
- Never mounts host ``$HOME``, ``~/.ssh``, cloud credentials, or ``docker.sock``.
- Derives kernel CFS CPU/RAM caps (``--cpus``, ``--memory``) and thread-pool
  environment throttles from the user's effective device profile so even
  hardcoded ``multiprocessing.Pool(N)`` or BLAS workloads cannot starve the host.
- Relies strictly on ``cns_trust.detect_sandbox_environment()`` (OS/kernel and
  root-owned markers, never unprivileged env vars) for sandbox verification.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_device
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_device  # type: ignore[no-redef]

try:
    import cns_trust
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_trust  # type: ignore[no-redef]

SANDBOX_IMAGE = "eos-zero-trust-sandbox:0.8"

_UNSAFE_MOUNT_CHARS: tuple[str, ...] = ("\x00", "\n", "\r", ",")

_CPU_THROTTLE_ENV_KEYS: tuple[str, ...] = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "RAYON_NUM_THREADS",
    "GOMAXPROCS",
    "JULIA_NUM_THREADS",
    "CMAKE_BUILD_PARALLEL_LEVEL",
    "PYTEST_XDIST_AUTO_NUM_WORKERS",
    "CNS_OFFERED_CPU_CORES",
)

_CLOUD_AGENT_ENV_HINTS: tuple[tuple[str, str], ...] = (
    ("CODESPACES", "github-codespaces"),
    ("CURSOR_AGENT", "cursor-cloud-agent"),
    ("DEVIN_SESSION_ID", "devin-cloud"),
    ("DEVIN_WORKSPACE", "devin-cloud"),
    ("DEVIN_ENV", "devin-cloud"),
    ("COGNITION_DEVIN", "devin-cloud"),
    ("GROK_BUILD", "grok-build-cloud"),
    ("CODEX_SANDBOX", "openai-codex-cloud"),
    ("OPENAI_CODEX", "openai-codex-cloud"),
    ("OPENHANDS_WORKSPACE", "openhands-cloud"),
    ("OPENHANDS_SESSION_ID", "openhands-cloud"),
    ("ALLHANDS_RUNTIME", "openhands-cloud"),
    ("RAILWAY_ENVIRONMENT", "railway"),
    ("KUBERNETES_SERVICE_HOST", "kubernetes"),
    ("REMOTE_CONTAINERS", "devcontainer"),
)


def _extract_positive_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value > 0 else None


def _extract_non_negative_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value >= 0 else None


def _format_positive_ram_gb(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    num = float(value)
    if not math.isfinite(num) or num <= 0.0:
        return None
    if isinstance(value, int) or num.is_integer():
        return str(int(num))
    return f"{round(num, 2):g}"


def _reject_unsafe_chars(text: str, label: str) -> str:
    for ch in _UNSAFE_MOUNT_CHARS:
        if ch in text:
            raise ValueError(f"{label} contains unsafe mount/argument character {ch!r}")
    return text


def _validate_repo_root(repo_root: Path | str) -> Path:
    if repo_root is None:
        raise ValueError("repo_root must not be None")
    raw = str(repo_root)
    if not raw.strip():
        raise ValueError("repo_root must not be empty")
    _reject_unsafe_chars(raw, "repo_root")
    resolved = Path(raw).expanduser().resolve()
    _reject_unsafe_chars(str(resolved), "resolved repo_root")
    if not resolved.exists():
        raise FileNotFoundError(f"Repository root does not exist: {resolved}")
    if not resolved.is_dir():
        raise NotADirectoryError(f"Repository root is not a directory: {resolved}")
    return resolved


def _validate_cli_token(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    token = value.strip()
    _reject_unsafe_chars(token, label)
    if any(ch.isspace() for ch in token):
        raise ValueError(f"{label} must not contain whitespace: {token!r}")
    if token.startswith("-"):
        raise ValueError(f"{label} must not start with '-': {token!r}")
    return token


def _normalize_command(command: Sequence[str] | str | None) -> list[str]:
    if command is None:
        return []
    if isinstance(command, str):
        parts = shlex.split(command)
    elif isinstance(command, Sequence) and not isinstance(command, (bytes, bytearray)):
        parts = [str(part) for part in command]
    else:
        raise TypeError("command must be a sequence of strings, a string, or None")
    for part in parts:
        if "\x00" in part:
            raise ValueError("command arguments must not contain NUL bytes")
    return parts


def build_resource_throttle_env(profile: dict[str, Any] | None) -> dict[str, str]:
    """Map device-profile CPU, RAM, and subagent caps to thread-pool env vars."""
    if not isinstance(profile, dict):
        return {}
    env: dict[str, str] = {}

    cores = _extract_positive_int(profile.get("cpu_cores"))
    if cores is not None:
        cores_str = str(cores)
        for key in _CPU_THROTTLE_ENV_KEYS:
            env[key] = cores_str

    ram_str = _format_positive_ram_gb(profile.get("ram_gb"))
    if ram_str is not None:
        env["CNS_OFFERED_RAM_GB"] = ram_str

    max_subagents = _extract_non_negative_int(profile.get("max_subagents_per_card"))
    if max_subagents is not None:
        env["CNS_MAX_SUBAGENTS"] = str(max_subagents)

    return env


def build_docker_run_args(
    repo_root: Path | str,
    command: Sequence[str] | str | None = None,
    *,
    profile: dict[str, Any] | None = None,
    interactive: bool = True,
    network: str = "none",
    image: str = SANDBOX_IMAGE,
) -> list[str]:
    """Construct a hardened ``docker run`` argv list without ``shell=True`` or host secret mounts."""
    resolved_root = _validate_repo_root(repo_root)
    net_token = _validate_cli_token(network, "network")
    if net_token.lower() == "host" or net_token.lower().startswith("host:"):
        raise ValueError("network='host' is forbidden in zero-trust sandbox")
    image_token = _validate_cli_token(image, "image")
    cmd_parts = _normalize_command(command)

    eff_profile = (
        dict(profile)
        if isinstance(profile, dict)
        else cns_device.load_effective_device_profile(resolved_root, allow_detect=False)
    )

    args: list[str] = ["docker", "run", "--rm"]
    if interactive:
        args.extend(["-i", "-t"])

    args.extend(
        [
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--pids-limit=256",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=512m",
            "--workdir",
            "/workspace",
            "--mount",
            f"type=bind,src={resolved_root},dst=/workspace",
        ]
    )

    # Protect ALL host-side trust, identity, approval, quota, owner-inbox, and devcontainer state
    # inside .eos-local/ by bind-mounting .eos-local itself read-only (preventing container code
    # from creating forged approvals.json/owner_inbox.md even before those files exist on the host),
    # then selectively overlaying RW mounts only for sandbox-home and usage_ledger.json when present.
    has_eos_only = (resolved_root / ".eos-local").is_dir() and not (resolved_root / ".cns-local").exists()
    home_local_name = ".eos-local" if has_eos_only else ".cns-local"
    for local_name in (".cns-local", ".eos-local"):
        cns_local_dir = resolved_root / local_name
        if cns_local_dir.is_dir() and not cns_local_dir.is_symlink():
            cns_local_res = str(cns_local_dir.resolve())
            _reject_unsafe_chars(cns_local_res, local_name)
            args.extend(
                [
                    "--mount",
                    f"type=bind,src={cns_local_res},dst=/workspace/{local_name},readonly",
                ]
            )
            sandbox_home = cns_local_dir / "sandbox-home"
            if sandbox_home.is_dir() and not sandbox_home.is_symlink():
                sh_res = str(sandbox_home.resolve())
                _reject_unsafe_chars(sh_res, f"{local_name}/sandbox-home")
                args.extend(
                    [
                        "--mount",
                        f"type=bind,src={sh_res},dst=/root",
                    ]
                )
                args.extend(
                    [
                        "--mount",
                        f"type=bind,src={sh_res},dst=/workspace/{local_name}/sandbox-home",
                    ]
                )
            usage_ledger = cns_local_dir / "usage_ledger.json"
            if usage_ledger.is_file() and not usage_ledger.is_symlink():
                ul_res = str(usage_ledger.resolve())
                _reject_unsafe_chars(ul_res, f"{local_name}/usage_ledger.json")
                args.extend(
                    [
                        "--mount",
                        f"type=bind,src={ul_res},dst=/workspace/{local_name}/usage_ledger.json",
                    ]
                )
            for protected_name in (
                "policy.json",
                "approvals.json",
                "identity.json",
                "device_profile.json",
                "devcontainer",
            ):
                protected_path = cns_local_dir / protected_name
                if protected_path.exists() and not protected_path.is_symlink():
                    prot_resolved = str(protected_path.resolve())
                    _reject_unsafe_chars(prot_resolved, f"{local_name}/{protected_name}")
                    args.extend(
                        [
                            "--mount",
                            f"type=bind,src={prot_resolved},dst=/workspace/{local_name}/{protected_name},readonly",
                        ]
                    )

    trusted_dir = cns_trust.global_eos_home() / "trusted"
    if trusted_dir.is_dir() and not trusted_dir.is_symlink():
        trusted_resolved = str(trusted_dir.resolve())
        _reject_unsafe_chars(trusted_resolved, "trusted_dir")
        args.extend(
            [
                "--mount",
                f"type=bind,src={trusted_resolved},dst=/opt/eos-trusted,readonly",
            ]
        )

    cores = _extract_positive_int(eff_profile.get("cpu_cores"))
    if cores is not None:
        args.append(f"--cpus={cores}")

    ram_str = _format_positive_ram_gb(eff_profile.get("ram_gb"))
    if ram_str is not None:
        args.append(f"--memory={ram_str}g")

    args.extend(["-e", f"HOME=/workspace/{home_local_name}/sandbox-home"])
    for key, val in build_resource_throttle_env(eff_profile).items():
        args.extend(["-e", f"{key}={val}"])

    args.append(f"--network={net_token}")
    args.append(image_token)
    args.extend(cmd_parts)
    return args


def build_local_nice_command(
    command: Sequence[str] | str,
    *,
    profile: dict[str, Any] | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Build a lowered-priority ``nice -n 10`` argv and throttled env for opted-out host runs."""
    cmd_parts = _normalize_command(command)
    if not cmd_parts:
        raise ValueError("command must not be empty")
    merged_env = dict(os.environ)
    merged_env.update(build_resource_throttle_env(profile))
    return (["nice", "-n", "10", *cmd_parts], merged_env)


def _render_devcontainer_dockerfile(local_rel: str = ".cns-local") -> str:
    return (
        "# Auto-generated by cns_sandbox.write_safe_devcontainer()\n"
        "# Zero-Trust Metaswarm container: non-root eosuser, root-owned marker, zero host secrets.\n"
        "FROM python:3.12-slim\n\n"
        "ENV PYTHONDONTWRITEBYTECODE=1 \\\n"
        "    PYTHONUNBUFFERED=1 \\\n"
        f"    HOME=/workspace/{local_rel}/sandbox-home\n\n"
        "RUN apt-get update \\\n"
        "    && apt-get install -y --no-install-recommends git ca-certificates bash \\\n"
        "    && rm -rf /var/lib/apt/lists/* \\\n"
        "    && pip install --no-cache-dir PyYAML \\\n"
        "    && useradd --create-home --shell /bin/bash eosuser \\\n"
        "    && touch /.eos-sandbox-verified \\\n"
        "    && chmod 0444 /.eos-sandbox-verified \\\n"
        "    && mkdir -p /workspace \\\n"
        "    && chown eosuser:eosuser /workspace\n\n"
        "USER eosuser\n"
        "WORKDIR /workspace\n"
        'CMD ["/bin/bash"]\n'
    )


def write_safe_devcontainer(
    repo_root: Path | str,
    *,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Atomically write a hardened DevContainer config under ``.eos-local/devcontainer/``."""
    resolved_root = _validate_repo_root(repo_root)
    eff_profile = (
        dict(profile)
        if isinstance(profile, dict)
        else cns_device.load_effective_device_profile(resolved_root, allow_detect=False)
    )

    run_args: list[str] = [
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=256",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=512m",
        "--network=none",
    ]
    cores = _extract_positive_int(eff_profile.get("cpu_cores"))
    if cores is not None:
        run_args.append(f"--cpus={cores}")
    ram_str = _format_positive_ram_gb(eff_profile.get("ram_gb"))
    if ram_str is not None:
        run_args.append(f"--memory={ram_str}g")

    try:
        import cns_config as _mg_cfg  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_config as _mg_cfg  # type: ignore[no-redef]
    cns_local_dir = _mg_cfg.resolve_repo_state_dir(resolved_root, ".cns-local", ".eos-local")
    local_rel = cns_local_dir.name

    container_env: dict[str, str] = {
        "HOME": f"/workspace/{local_rel}/sandbox-home",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    container_env.update(build_resource_throttle_env(eff_profile))

    dc_dir = cns_local_dir / "devcontainer"
    dc_dir.mkdir(parents=True, exist_ok=True)
    sandbox_home = cns_local_dir / "sandbox-home"
    if not sandbox_home.exists() and not sandbox_home.is_symlink():
        sandbox_home.mkdir(parents=True, exist_ok=True)

    devcontainer_mounts: list[str] = [
        f"source=${{localWorkspaceFolder}}/{local_rel},target=/workspace/{local_rel},type=bind,readonly",
    ]
    if sandbox_home.is_dir() and not sandbox_home.is_symlink():
        devcontainer_mounts.append(
            f"source=${{localWorkspaceFolder}}/{local_rel}/sandbox-home,target=/workspace/{local_rel}/sandbox-home,type=bind"
        )
    usage_ledger = cns_local_dir / "usage_ledger.json"
    if usage_ledger.is_file() and not usage_ledger.is_symlink():
        devcontainer_mounts.append(
            f"source=${{localWorkspaceFolder}}/{local_rel}/usage_ledger.json,target=/workspace/{local_rel}/usage_ledger.json,type=bind"
        )
    for protected_name in (
        "policy.json",
        "approvals.json",
        "identity.json",
        "device_profile.json",
        "devcontainer",
    ):
        protected_path = cns_local_dir / protected_name
        if protected_path.exists() and not protected_path.is_symlink():
            devcontainer_mounts.append(
                f"source=${{localWorkspaceFolder}}/{local_rel}/{protected_name},target=/workspace/{local_rel}/{protected_name},type=bind,readonly"
            )

    devcontainer_payload: dict[str, Any] = {
        "name": "EOS Zero-Trust Metaswarm Sandbox",
        "build": {
            "dockerfile": "Dockerfile",
            "context": ".",
        },
        "workspaceFolder": "/workspace",
        "workspaceMount": "source=${localWorkspaceFolder},target=/workspace,type=bind",
        "remoteUser": "eosuser",
        "containerUser": "eosuser",
        "capDrop": ["ALL"],
        "securityOpt": ["no-new-privileges:true"],
        "runArgs": run_args,
        "containerEnv": container_env,
        "mounts": devcontainer_mounts,
    }

    dc_json_path = dc_dir / "devcontainer.json"
    dockerfile_path = dc_dir / "Dockerfile"

    atomic_write_text(
        dc_json_path,
        json.dumps(devcontainer_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        mode=0o644,
    )
    atomic_write_text(
        dockerfile_path,
        _render_devcontainer_dockerfile(local_rel),
        encoding="utf-8",
        mode=0o644,
    )

    return {
        "ok": True,
        "devcontainer_dir": str(dc_dir),
        "devcontainer_json": str(dc_json_path),
        "dockerfile": str(dockerfile_path),
        "remote_user": "eosuser",
        "marker_path": str(cns_trust.SANDBOX_MARKER_PATH),
        "run_args": run_args,
        "container_env": container_env,
        "profile_caps": {
            "cpu_cores": cores,
            "ram_gb": eff_profile.get("ram_gb"),
            "max_tier": eff_profile.get("max_tier") or "unrestricted",
            "max_subagents_per_card": eff_profile.get("max_subagents_per_card"),
        },
    }


def _detect_docker_socket_and_provider() -> tuple[str, str | None, bool, str | None]:
    """Detect active Docker/Colima/OrbStack runtime provider, socket path, and Colima CLI presence."""
    colima_cli = shutil.which("colima")
    colima_installed = bool(colima_cli)
    docker_host = os.environ.get("DOCKER_HOST", "").strip() or None
    colima_home = Path(os.environ.get("COLIMA_HOME") or (Path.home() / ".colima")).expanduser()
    candidates: tuple[tuple[str, Path], ...] = (
        ("colima", colima_home / "default" / "docker.sock"),
        ("colima", colima_home / "docker.sock"),
        ("orbstack", Path.home() / ".orbstack" / "run" / "docker.sock"),
        ("docker_desktop", Path.home() / ".docker" / "run" / "docker.sock"),
        ("linux_docker", Path("/var/run/docker.sock")),
        ("linux_docker", Path("/run/docker.sock")),
    )
    socket_path: str | None = None
    socket_provider: str | None = None
    for prov, cand in candidates:
        try:
            if cand.exists():
                socket_path = str(cand)
                socket_provider = prov
                break
        except OSError:
            continue

    if docker_host:
        low_dh = docker_host.lower()
        if "colima" in low_dh:
            return ("colima", socket_path, colima_installed, docker_host)
        if "orbstack" in low_dh:
            return ("orbstack", socket_path, colima_installed, docker_host)
        if ".docker/" in low_dh:
            return ("docker_desktop", socket_path, colima_installed, docker_host)
        return ("docker_host", socket_path, colima_installed, docker_host)

    if socket_provider:
        return (socket_provider, socket_path, colima_installed, docker_host)
    if colima_installed:
        return ("colima", None, True, None)
    if sys.platform == "darwin" and Path("/Applications/Docker.app").exists():
        return ("docker_desktop", None, False, None)
    if sys.platform.startswith("linux"):
        return ("linux_docker", None, False, None)
    return ("none", None, False, None)


def _probe_docker_cli_and_daemon() -> dict[str, Any]:
    docker_cli = shutil.which("docker")
    daemon_running = False
    server_version: str | None = None
    provider, socket_path, colima_installed, docker_host = _detect_docker_socket_and_provider()
    server_os: str | None = None
    server_name: str | None = None
    if docker_cli:
        try:
            proc = subprocess.run(
                [docker_cli, "info", "--format", "{{.ServerVersion}}|{{.OperatingSystem}}|{{.Name}}"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0:
                daemon_running = True
                parts = proc.stdout.strip().split("|")
                ver = parts[0].strip() if parts else ""
                server_version = ver or None
                server_os = parts[1].strip() if len(parts) > 1 and parts[1].strip() else None
                server_name = parts[2].strip() if len(parts) > 2 and parts[2].strip() else None
                hint = f"{server_os or ''} {server_name or ''}".lower()
                if "colima" in hint:
                    provider = "colima"
                elif "orbstack" in hint:
                    provider = "orbstack"
                elif "docker desktop" in hint:
                    provider = "docker_desktop"
                elif provider == "none":
                    provider = "docker"
        except (OSError, subprocess.SubprocessError):
            daemon_running = False

    remediation = ""
    if not daemon_running:
        if not docker_cli:
            if sys.platform == "darwin":
                remediation = "Docker CLI not found. Install Docker/Colima (`brew install colima docker`) and run `colima start`."
            else:
                remediation = "Docker CLI not found. Install Docker Engine and start the Docker daemon."
        elif colima_installed or provider == "colima":
            remediation = "Container daemon is not running. Start Colima with `colima start` and retry."
        elif provider == "orbstack":
            remediation = "OrbStack daemon is not running. Start OrbStack (or run `colima start`) and retry."
        elif sys.platform == "darwin":
            remediation = "Docker daemon is not running. Start your container runtime (e.g., `colima start` or Docker Desktop)."
        else:
            remediation = "Docker daemon is not running. Start the Docker daemon (e.g., `sudo systemctl start docker`)."

    return {
        "cli_available": bool(docker_cli),
        "cli_path": docker_cli,
        "daemon_running": daemon_running,
        "server_version": server_version,
        "runtime_provider": provider,
        "colima_installed": colima_installed,
        "socket_path": socket_path,
        "docker_host": docker_host,
        "remediation": remediation,
    }


def _detect_cloud_agent_hints(is_sandboxed: bool) -> list[str]:
    if not is_sandboxed:
        return []
    hints: list[str] = []
    for env_key, label in _CLOUD_AGENT_ENV_HINTS:
        val = os.environ.get(env_key, "").strip()
        if val and val.lower() not in ("0", "false", "no"):
            if label not in hints:
                hints.append(label)
    return hints


def sandbox_status(repo_root: Path | str) -> dict[str, Any]:
    """Return combined sandbox environment, Docker availability, device caps, and throttle env."""
    resolved_root = _validate_repo_root(repo_root)
    sandbox_env = cns_trust.detect_sandbox_environment()
    is_sandboxed = bool(sandbox_env.get("is_sandboxed"))
    docker_info = _probe_docker_cli_and_daemon()
    profile = cns_device.load_effective_device_profile(resolved_root, allow_detect=False)
    throttle_env = build_resource_throttle_env(profile)
    policy = cns_trust.load_local_trust_policy(resolved_root)
    trusted_dir = cns_trust.global_eos_home() / "trusted"

    return {
        "repo_root": str(resolved_root),
        "image": SANDBOX_IMAGE,
        "sandbox": sandbox_env,
        "is_sandboxed": is_sandboxed,
        "in_oci_container": is_sandboxed,
        "cloud_agent_hints": _detect_cloud_agent_hints(is_sandboxed),
        "docker": docker_info,
        "effective_profile": profile,
        "throttle_env": throttle_env,
        "policy": policy,
        "devcontainer_configured": any(
            (resolved_root / local_name / "devcontainer" / "devcontainer.json").is_file()
            for local_name in (".cns-local", ".eos-local")
        ),
        "trusted_runtime_path": str(trusted_dir.resolve()) if trusted_dir.is_dir() else None,
    }


def format_sandbox_status(status: dict[str, Any]) -> str:
    """Format ``sandbox_status()`` output for human-readable CLI display."""
    sb = status.get("sandbox") if isinstance(status.get("sandbox"), dict) else {}
    reasons = sb.get("reasons") if isinstance(sb.get("reasons"), list) else []
    docker = status.get("docker") if isinstance(status.get("docker"), dict) else {}
    prof = status.get("effective_profile") if isinstance(status.get("effective_profile"), dict) else {}
    throttle = status.get("throttle_env") if isinstance(status.get("throttle_env"), dict) else {}
    hints = status.get("cloud_agent_hints") if isinstance(status.get("cloud_agent_hints"), list) else []

    docker_state = (
        f"running (server {docker.get('server_version') or 'unknown'})"
        if docker.get("daemon_running")
        else ("CLI found, daemon not running" if docker.get("cli_available") else "not installed")
    )
    sb_state = "YES (" + ", ".join(str(r) for r in reasons) + ")" if status.get("is_sandboxed") else "NO (bare metal)"
    lines = [
        f"EOS Zero-Trust Sandbox Status ({status.get('repo_root', '')})",
        f"  sandboxed / OCI: {sb_state}",
        f"  cloud hints:     {', '.join(str(h) for h in hints) if hints else 'none'}",
        f"  docker:          {docker_state}",
        f"  default image:   {status.get('image', SANDBOX_IMAGE)}",
        f"  devcontainer:    {'configured' if status.get('devcontainer_configured') else 'not initialized'}",
        f"  offered caps:    cpu_cores={prof.get('cpu_cores')}, ram_gb={prof.get('ram_gb')}, max_tier={prof.get('max_tier')}",
        f"  throttle env:    {len(throttle)} variable(s) active",
    ]
    return "\n".join(lines)


def run_in_sandbox(
    repo_root: Path | str,
    command: Sequence[str] | str | None = None,
    *,
    interactive: bool = True,
    local_nice: bool = False,
    network: str = "none",
    image: str = SANDBOX_IMAGE,
) -> int:
    """Execute ``command`` (or an interactive shell) inside the container sandbox or ``nice -n 10``."""
    resolved_root = _validate_repo_root(repo_root)
    profile = cns_device.load_effective_device_profile(resolved_root, allow_detect=False)

    if local_nice:
        cmd: Sequence[str] | str | None = command
        if cmd is None:
            if not interactive:
                raise ValueError("command is required for non-interactive local_nice execution")
            cmd = [os.environ.get("SHELL") or "/bin/sh"]
        argv, env = build_local_nice_command(cmd, profile=profile)
        proc = subprocess.run(argv, cwd=str(resolved_root), env=env, check=False)
        return int(proc.returncode)

    try:
        import cns_config as _mg_cfg  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_config as _mg_cfg  # type: ignore[no-redef]
    sandbox_home = _mg_cfg.resolve_repo_state_dir(resolved_root, ".cns-local", ".eos-local") / "sandbox-home"
    sandbox_home.mkdir(parents=True, exist_ok=True)
    argv = build_docker_run_args(
        resolved_root,
        command=command,
        profile=profile,
        interactive=interactive,
        network=network,
        image=image,
    )
    proc = subprocess.run(argv, cwd=str(resolved_root), check=False)
    return int(proc.returncode)


REVIEWER_MACOS_SEATBELT_PROFILE = r"""(version 1)
(deny default)
(allow process-exec process-fork)
(allow sysctl-read)
(allow mach-lookup)
(deny network*)
(allow file-read*)
(deny file-read*
    (regex #"/\.ssh(/|$)")
    (regex #"/\.aws(/|$)")
    (regex #"/\.gnupg(/|$)")
    (regex #"/\.kube(/|$)")
    (regex #"/\.cns(/|$)")
    (regex #"/\.eos(/|$)")
    (regex #"/\.config/gh(/|$)")
    (regex #"/\.netrc(/|$)")
    (regex #"/\.git-credentials(/|$)")
    (regex #"/\.cns-local(/|$)")
    (regex #"/\.eos-local(/|$)")
    (regex #"/\.env(\.[^/]*)?(/|$)"))
(deny file-write*)
(allow file-write*
    (subpath "/tmp")
    (subpath "/private/tmp")
    (literal "/dev/null")
    (literal "/dev/stdout")
    (literal "/dev/stderr"))
"""

_REVIEWER_BACKENDS: frozenset[str] = frozenset({"auto", "oci", "docker", "macos", "sandbox-exec"})

_REVIEWER_SAFE_HOST_ENV_KEYS: tuple[str, ...] = ("PATH", "LANG", "LC_ALL", "TERM", "TMPDIR")

_REVIEWER_SENSITIVE_ENV_PREFIXES: tuple[str, ...] = (
    "AWS_",
    "GITHUB_",
    "OPENROUTER_",
    "ANTHROPIC_",
    "OPENAI_",
    "GEMINI_",
)

_REVIEWER_SENSITIVE_ENV_SUFFIXES: tuple[str, ...] = (
    "_TOKEN",
    "_KEY",
    "_SECRET",
    "_PASSWORD",
    "_CREDENTIAL",
    "_CREDENTIALS",
)


def _is_sensitive_env_key(key: str) -> bool:
    upper = key.strip().upper()
    return upper.startswith(_REVIEWER_SENSITIVE_ENV_PREFIXES) or upper.endswith(
        _REVIEWER_SENSITIVE_ENV_SUFFIXES
    )


def _build_reviewer_allowlist_env(
    profile: dict[str, Any] | None,
    *,
    home_dir: str = "/tmp/eos-reviewer-home",
) -> dict[str, str]:
    """Construct a minimal allowlist env for the reviewer sandbox (never inherits host secrets)."""
    env: dict[str, str] = {}
    for key in _REVIEWER_SAFE_HOST_ENV_KEYS:
        val = os.environ.get(key)
        if val:
            env[key] = val
    env.setdefault("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    env.setdefault("TMPDIR", "/tmp")
    env["HOME"] = home_dir
    env["PYTHONNOUSERSITE"] = "1"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    for k, v in build_resource_throttle_env(profile).items():
        if not _is_sensitive_env_key(k):
            env[k] = v
    return env


def _sbpl_quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _sbpl_ere_escape(value: str) -> str:
    special = set(r"\.+*?()[]{}^$|")
    out: list[str] = []
    for ch in value:
        if ch in special:
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


def _build_macos_reviewer_seatbelt_profile(resolved_root: Path) -> str:
    """Build Seatbelt SBPL profile denying network, writes, user secret dirs, and repo secret paths."""
    deny_rules: list[str] = [
        '    (regex #"/\\.ssh(/|$)")',
        '    (regex #"/\\.aws(/|$)")',
        '    (regex #"/\\.gnupg(/|$)")',
        '    (regex #"/\\.kube(/|$)")',
        '    (regex #"/\\.cns(/|$)")',
        '    (regex #"/\\.eos(/|$)")',
        '    (regex #"/\\.config/gh(/|$)")',
        '    (regex #"/\\.netrc(/|$)")',
        '    (regex #"/\\.git-credentials(/|$)")',
        '    (regex #"/\\.cns-local(/|$)")',
        '    (regex #"/\\.eos-local(/|$)")',
        '    (regex #"/\\.env(\\.[^/]*)?(/|$)")',
    ]

    home_candidates: list[Path] = []
    try:
        home_raw = Path.home()
        home_candidates.append(home_raw)
        home_res = home_raw.resolve()
        if home_res != home_raw:
            home_candidates.append(home_res)
    except (RuntimeError, OSError):
        pass

    seen_rules: set[str] = set(deny_rules)
    for home_dir in home_candidates:
        for rel_dir in (".ssh", ".aws", ".gnupg", ".kube", ".cns", ".eos", ".config/gh"):
            rule = f'    (subpath "{_sbpl_quote(str(home_dir / rel_dir))}")'
            if rule not in seen_rules:
                seen_rules.add(rule)
                deny_rules.append(rule)
        for rel_file in (".netrc", ".git-credentials"):
            rule = f'    (literal "{_sbpl_quote(str(home_dir / rel_file))}")'
            if rule not in seen_rules:
                seen_rules.add(rule)
                deny_rules.append(rule)

    repo_str = str(resolved_root)
    for rule in (
        f'    (subpath "{_sbpl_quote(str(resolved_root / ".cns-local"))}")',
        f'    (subpath "{_sbpl_quote(str(resolved_root / ".eos-local"))}")',
        f'    (literal "{_sbpl_quote(str(resolved_root / ".env"))}")',
        f'    (regex #"^{_sbpl_quote(_sbpl_ere_escape(repo_str))}/\\.env\\..*")',
    ):
        if rule not in seen_rules:
            seen_rules.add(rule)
            deny_rules.append(rule)

    deny_block = "(deny file-read*\n" + "\n".join(deny_rules) + ")"
    return "\n".join(
        [
            "(version 1)",
            "(deny default)",
            "(allow process-exec process-fork)",
            "(allow sysctl-read)",
            "(allow mach-lookup)",
            "(deny network*)",
            "(allow file-read*)",
            deny_block,
            "(deny file-write*)",
            "(allow file-write*",
            '    (subpath "/tmp")',
            '    (subpath "/private/tmp")',
            '    (literal "/dev/null")',
            '    (literal "/dev/stdout")',
            '    (literal "/dev/stderr"))',
        ]
    )


def build_reviewer_sandbox_command(
    repo_root: Path | str,
    command: Sequence[str] | str | None = None,
    *,
    backend: str = "auto",
    profile: dict[str, Any] | None = None,
    interactive: bool = False,
    image: str = SANDBOX_IMAGE,
) -> dict[str, Any]:
    """Build a read-only, network-denied reviewer sandbox command (OCI or macOS ``sandbox-exec``)."""
    resolved_root = _validate_repo_root(repo_root)
    raw_backend = str(backend or "auto").strip().lower()
    if raw_backend not in _REVIEWER_BACKENDS:
        raise ValueError(
            f"Unsupported reviewer sandbox backend {backend!r}; expected one of auto, oci, macos"
        )

    if raw_backend == "auto":
        if sys.platform == "darwin" and shutil.which("sandbox-exec"):
            eff_backend = "macos"
        else:
            eff_backend = "oci"
    elif raw_backend in ("oci", "docker"):
        eff_backend = "oci"
    else:
        eff_backend = "macos"

    cmd_parts = _normalize_command(command) or ["git", "status", "--short"]
    eff_profile = (
        dict(profile)
        if isinstance(profile, dict)
        else cns_device.load_effective_device_profile(resolved_root, allow_detect=False)
    )
    allowlist_env = _build_reviewer_allowlist_env(eff_profile, home_dir="/tmp/eos-reviewer-home")

    if eff_backend == "macos":
        seatbelt_profile = _build_macos_reviewer_seatbelt_profile(resolved_root)
        argv = ["sandbox-exec", "-p", seatbelt_profile, *cmd_parts]
        return {
            "ok": True,
            "preset": "reviewer",
            "backend": "macos",
            "read_only": True,
            "network": "none",
            "repo_root": str(resolved_root),
            "command": cmd_parts,
            "argv": argv,
            "seatbelt_profile": seatbelt_profile,
            "env": allowlist_env,
        }

    image_token = _validate_cli_token(image, "image")
    argv = ["docker", "run", "--rm"]
    if interactive:
        argv.extend(["-i", "-t"])
    argv.extend(
        [
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--pids-limit=256",
            "--read-only",
            "--network=none",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=256m",
            "--workdir",
            "/workspace",
            "--mount",
            f"type=bind,src={resolved_root},dst=/workspace,readonly",
        ]
    )

    for local_name in (".cns-local", ".eos-local"):
        cns_local_path = resolved_root / local_name
        if cns_local_path.exists() or cns_local_path.is_symlink():
            argv.extend(["--tmpfs", f"/workspace/{local_name}:ro,size=1m"])

    for env_cand in sorted(resolved_root.glob(".env*")):
        env_name = env_cand.name
        if env_name != ".env" and not env_name.startswith(".env."):
            continue
        _reject_unsafe_chars(env_name, f"repo env path {env_name}")
        target = f"/workspace/{env_name}"
        if env_cand.is_dir() and not env_cand.is_symlink():
            argv.extend(["--tmpfs", f"{target}:ro,size=1m"])
        else:
            argv.extend(["--mount", f"type=bind,source=/dev/null,target={target},readonly"])

    cores = _extract_positive_int(eff_profile.get("cpu_cores"))
    if cores is not None:
        argv.append(f"--cpus={cores}")
    ram_str = _format_positive_ram_gb(eff_profile.get("ram_gb"))
    if ram_str is not None:
        argv.append(f"--memory={ram_str}g")

    argv.extend(["-e", "HOME=/tmp/eos-reviewer-home"])
    argv.extend(["-e", "PYTHONNOUSERSITE=1"])
    argv.extend(["-e", "GIT_CONFIG_NOSYSTEM=1"])
    argv.extend(["-e", "GIT_CONFIG_GLOBAL=/dev/null"])
    throttle_env = build_resource_throttle_env(eff_profile)
    for key, val in throttle_env.items():
        argv.extend(["-e", f"{key}={val}"])

    argv.append(image_token)
    argv.extend(cmd_parts)
    return {
        "ok": True,
        "preset": "reviewer",
        "backend": "oci",
        "read_only": True,
        "network": "none",
        "repo_root": str(resolved_root),
        "command": cmd_parts,
        "argv": argv,
        "seatbelt_profile": None,
        "env": allowlist_env,
    }


def run_reviewer_sandbox(
    repo_root: Path | str,
    command: Sequence[str] | str | None = None,
    *,
    backend: str = "auto",
    dry_run: bool = False,
    interactive: bool = False,
    image: str = SANDBOX_IMAGE,
) -> dict[str, Any]:
    """Preview (``dry_run=True``) or execute the read-only, network-denied reviewer sandbox."""
    spec = build_reviewer_sandbox_command(
        repo_root,
        command,
        backend=backend,
        interactive=interactive,
        image=image,
    )
    if dry_run:
        return {
            **spec,
            "dry_run": True,
            "executed": False,
            "returncode": 0,
        }

    with tempfile.TemporaryDirectory(prefix="eos-reviewer-home-") as tmp_home:
        run_env = _build_reviewer_allowlist_env(None, home_dir=tmp_home)
        for key, val in (spec.get("env") or {}).items():
            if key in ("HOME",):
                continue
            if not _is_sensitive_env_key(str(key)):
                run_env[str(key)] = str(val)
        run_env["HOME"] = tmp_home
        proc = subprocess.run(
            spec["argv"],
            cwd=spec["repo_root"],
            env=run_env,
            check=False,
        )
    return {
        **spec,
        "env": run_env,
        "dry_run": False,
        "executed": True,
        "returncode": int(proc.returncode),
        "ok": int(proc.returncode) == 0,
    }


def format_reviewer_sandbox_result(res: dict[str, Any]) -> str:
    """Format ``run_reviewer_sandbox()`` / ``build_reviewer_sandbox_command()`` for CLI display."""
    argv_disp = " ".join(shlex.quote(str(a)) for a in (res.get("argv") or []))
    lines = [
        f"EOS Reviewer Sandbox ({res.get('repo_root', '')})",
        f"  backend:   {res.get('backend')} (read_only={res.get('read_only')}, network={res.get('network')})",
        f"  dry_run:   {bool(res.get('dry_run', False))}",
        f"  command:   {' '.join(str(x) for x in (res.get('command') or []))}",
        f"  argv:      {argv_disp}",
    ]
    if "returncode" in res:
        lines.append(f"  exit_code: {res['returncode']}")
    return "\n".join(lines)


DEVCONTAINER_QA_GATE_DECISIONS: tuple[str, ...] = (
    "allow_ephemeral_qa_run",
    "deny_privileged_or_unsafe_caps",
    "deny_socket_or_host_mount",
    "deny_root_container_user",
    "deny_non_loopback_port_bind",
    "deny_secret_env_leak",
    "deny_missing_resource_caps_or_cleanup",
    "deny_untrusted_lifecycle_command",
    "deny_runtime_unavailable",
)

_QA_FORBIDDEN_ENV_EXACT: frozenset[str] = frozenset(
    {
        "DOCKER_HOST",
        "COLIMA_HOME",
        "SSH_AUTH_SOCK",
        "SSH_AGENT_PID",
        "KUBECONFIG",
        "LD_PRELOAD",
        "LD_LIBRARY_PATH",
        "DOCKER_CONFIG",
        "DOCKER_CERT_PATH",
        "DOCKER_TLS_VERIFY",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "NPM_TOKEN",
        "PYPI_TOKEN",
        "TWINE_PASSWORD",
        "GH_TOKEN",
        "GITLAB_TOKEN",
    }
)
_QA_FORBIDDEN_ENV_PREFIXES: tuple[str, ...] = (
    "DYLD_",
    "DOCKER_",
    "COLIMA_",
    "SSH_",
    "KUBE_",
    "AZURE_",
    "GCP_",
)
_QA_CONTAINER_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,63}$")
_QA_CPUS_RE = re.compile(r"^(?:\d+(?:\.\d+)?|\.\d+)$")
_QA_MEMORY_RE = re.compile(r"^(\d+)([bkmgBKMG]?)$")
_QA_UID_GID_RE = re.compile(r"^(\d+)(?::(\d+))?$")
_QA_UNSAFE_MOUNT_TOKENS: tuple[str, ...] = (
    "docker.sock",
    "containerd.sock",
    "podman.sock",
    ".colima",
    ".orbstack",
    "${localenv:home}",
    "${localenv:userprofile}",
    "$home",
    "/.ssh",
    "/.aws",
    "/.gnupg",
    "/.kube",
    "/.docker",
    "/.config/gh",
)
_QA_LIFECYCLE_KEYS: tuple[str, ...] = (
    "postCreateCommand",
    "onCreateCommand",
    "updateContentCommand",
    "postStartCommand",
    "postAttachCommand",
)


def evaluate_devcontainer_qa_gate(
    no_privileged_or_caps: bool,
    no_socket_or_host_mounts: bool,
    non_root_uid_enforced: bool,
    loopback_ports_only: bool,
    env_and_secrets_scrubbed: bool,
    resource_caps_and_cleanup_valid: bool,
    lifecycle_cmds_safe_or_trusted: bool,
    runtime_available: bool,
) -> dict[str, Any]:
    """Pure 256-state (2^8) deterministic Devcontainer QA gate for Lean 4 ``decide`` (#77).

    Security invariants are evaluated strictly BEFORE ``runtime_available`` so
    unsafe container specs fail closed with their specific security denial even
    when Docker/Colima is offline.
    """
    checks: tuple[tuple[bool, str, str], ...] = (
        (
            bool(no_privileged_or_caps),
            "deny_privileged_or_unsafe_caps",
            "Privileged containers, unsafe capabilities, or unconfined security profiles are forbidden.",
        ),
        (
            bool(no_socket_or_host_mounts),
            "deny_socket_or_host_mount",
            "Container runtime sockets and sensitive host mounts are forbidden.",
        ),
        (
            bool(non_root_uid_enforced),
            "deny_root_container_user",
            "Container user must be non-root.",
        ),
        (
            bool(loopback_ports_only),
            "deny_non_loopback_port_bind",
            "Published ports must bind strictly to loopback (127.0.0.1) and network=host is forbidden.",
        ),
        (
            bool(env_and_secrets_scrubbed),
            "deny_secret_env_leak",
            "Sensitive host secrets and runtime socket/linker environment variables must be scrubbed.",
        ),
        (
            bool(resource_caps_and_cleanup_valid),
            "deny_missing_resource_caps_or_cleanup",
            "Explicit CPU, memory, PIDs limits, timeout, and container cleanup metadata are required.",
        ),
        (
            bool(lifecycle_cmds_safe_or_trusted),
            "deny_untrusted_lifecycle_command",
            "Host initializeCommand is forbidden and devcontainer lifecycle hooks require repo_trusted=True.",
        ),
        (
            bool(runtime_available),
            "deny_runtime_unavailable",
            "No container runtime daemon is currently available (start Colima or Docker).",
        ),
    )
    for ok_flag, decision, reason in checks:
        if not ok_flag:
            return {"decision": decision, "allow": False, "reason": reason}
    return {
        "decision": "allow_ephemeral_qa_run",
        "allow": True,
        "reason": "All zero-trust Devcontainer QA invariants satisfied.",
    }


def _is_qa_forbidden_env_key(key: str) -> bool:
    upper = str(key or "").strip().upper()
    if not upper:
        return True
    if _is_sensitive_env_key(upper):
        return True
    if upper in _QA_FORBIDDEN_ENV_EXACT:
        return True
    return upper.startswith(_QA_FORBIDDEN_ENV_PREFIXES)


def scrub_qa_env(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Scrub sensitive host secrets, runtime socket vars, and dynamic linker vars for QA runs."""
    clean: dict[str, str] = {
        "HOME": "/tmp",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "PYTHONNOUSERSITE": "1",
    }
    if not isinstance(env, Mapping):
        return clean
    for raw_k, raw_v in env.items():
        key = str(raw_k or "").strip()
        if not key or _is_qa_forbidden_env_key(key):
            continue
        _reject_unsafe_chars(key, f"env key {key!r}")
        if any(ch.isspace() or "=" in ch for ch in key):
            raise ValueError(f"Invalid env key {key!r}")
        val = str(raw_v if raw_v is not None else "")
        if "\x00" in val or "\n" in val or "\r" in val:
            raise ValueError(f"Unsafe control character in env value for {key!r}")
        clean[key] = val
    return clean


def _normalize_loopback_port_spec(raw_port: str) -> str:
    spec = str(raw_port or "").strip()
    if not spec:
        raise ValueError("Empty port mapping is not allowed")
    _reject_unsafe_chars(spec, "port")
    if any(ch.isspace() for ch in spec):
        raise ValueError(f"Port mapping must not contain whitespace: {spec!r}")

    proto_suffix = ""
    base = spec
    if "/" in base:
        base, proto = base.rsplit("/", 1)
        proto_low = proto.lower()
        if proto_low not in ("tcp", "udp"):
            raise ValueError(f"Unsupported port protocol in {spec!r}")
        proto_suffix = f"/{proto_low}"

    parts = base.split(":")
    if len(parts) == 2:
        host_ip = "127.0.0.1"
        host_port_s, cont_port_s = parts
    elif len(parts) == 3:
        host_ip, host_port_s, cont_port_s = parts
        low_ip = host_ip.strip().lower()
        if low_ip not in ("127.0.0.1", "localhost"):
            raise ValueError(
                f"Non-loopback port bind {host_ip!r} is forbidden in {spec!r}; use 127.0.0.1:<host>:<container>"
            )
        host_ip = "127.0.0.1"
    else:
        raise ValueError(
            f"Port mapping {spec!r} must be '<host_port>:<container_port>' or '127.0.0.1:<host_port>:<container_port>'"
        )

    for label, p_str in (("host_port", host_port_s), ("container_port", cont_port_s)):
        if not p_str.isdigit():
            raise ValueError(f"Invalid {label} in port mapping {spec!r}")
        p_num = int(p_str)
        if p_num < 1 or p_num > 65535:
            raise ValueError(f"Port {p_num} out of range (1-65535) in {spec!r}")
    return f"{host_ip}:{int(host_port_s)}:{int(cont_port_s)}{proto_suffix}"


def _validate_non_root_uid_gid(uid_gid: str) -> str:
    raw = str(uid_gid or "").strip()
    if not raw:
        raise ValueError("uid_gid must be non-empty and non-root")
    _reject_unsafe_chars(raw, "uid_gid")
    if raw.lower() == "root":
        raise ValueError("uid_gid='root' is forbidden")
    m = _QA_UID_GID_RE.fullmatch(raw)
    if m:
        uid = int(m.group(1))
        gid = int(m.group(2)) if m.group(2) is not None else uid
        if uid == 0:
            raise ValueError("uid=0 (root) is forbidden in QA containers")
        return f"{uid}:{gid}"
    if any(ch.isspace() for ch in raw) or raw.startswith("-"):
        raise ValueError(f"Invalid uid_gid {uid_gid!r}")
    if raw.split(":", 1)[0].lower() in ("root", "0"):
        raise ValueError(f"Root user {uid_gid!r} is forbidden in QA containers")
    return raw


def _is_unsafe_mount_spec(raw_mount: Any) -> bool:
    if isinstance(raw_mount, Mapping):
        src = str(raw_mount.get("source") or raw_mount.get("src") or "").strip()
        text = json.dumps(dict(raw_mount), sort_keys=True)
    else:
        text = str(raw_mount or "").strip()
        src = ""
        for tok in text.split(","):
            if tok.strip().startswith(("source=", "src=")):
                src = tok.strip().split("=", 1)[1].strip()
                break
        if not src and ":" in text:
            src = text.split(":", 1)[0].strip()

    low = text.lower()
    if any(tok in low for tok in _QA_UNSAFE_MOUNT_TOKENS):
        return True
    src_parts = [p for p in src.replace("\\", "/").split("/") if p]
    if ".." in src_parts:
        return True
    if "${localworkspacefolder}" in src.lower():
        return False
    low_src = src.lower().rstrip("/")
    if low_src in ("", "/", "/etc", "/var", "/var/run", "/run", "/root", "/users", "/home", "~"):
        if src.strip() in ("/", "/etc", "/var", "/var/run", "/run", "/root", "/Users", "/home", "~") or low_src in (
            "/var/run",
            "/run",
            "/root",
            "/etc",
            "/users",
            "/home",
            "~",
        ):
            return True
        if src.strip() == "/":
            return True
    if low_src.startswith(("/var/run/docker", "/run/docker", "/etc/", "/root/", "~/.")) or low_src == "~":
        return True
    return False


def _parse_run_args_tokens(raw_run_args: Any) -> list[str]:
    if not raw_run_args:
        return []
    if isinstance(raw_run_args, str):
        return shlex.split(raw_run_args)
    if isinstance(raw_run_args, Sequence) and not isinstance(raw_run_args, (bytes, bytearray)):
        return [str(x) for x in raw_run_args]
    return [str(raw_run_args)]


def validate_devcontainer_config(
    config_dict: Mapping[str, Any],
    *,
    repo_trusted: bool = False,
) -> dict[str, Any]:
    """Validate a devcontainer configuration against zero-trust QA security invariants."""
    if not isinstance(config_dict, Mapping):
        return {
            "ok": False,
            "violations": ["devcontainer configuration must be a JSON object"],
            "violation_codes": ["invalid_devcontainer_config"],
            "no_privileged_or_caps": False,
            "no_socket_or_host_mounts": True,
            "non_root_uid_enforced": True,
            "loopback_ports_only": True,
            "env_and_secrets_scrubbed": True,
            "lifecycle_cmds_safe_or_trusted": True,
        }

    violations: list[str] = []
    codes: list[str] = []
    no_priv_or_caps = True
    no_socket_or_host = True
    non_root = True
    loopback_only = True
    env_scrubbed = True
    lifecycle_ok = True

    def _fail(flag: str, code: str, msg: str) -> None:
        nonlocal no_priv_or_caps, no_socket_or_host, non_root, loopback_only, env_scrubbed, lifecycle_ok
        if flag == "priv":
            no_priv_or_caps = False
        elif flag == "mount":
            no_socket_or_host = False
        elif flag == "user":
            non_root = False
        elif flag == "port":
            loopback_only = False
        elif flag == "env":
            env_scrubbed = False
        elif flag == "lifecycle":
            lifecycle_ok = False
        if code not in codes:
            codes.append(code)
        violations.append(msg)

    # Hard-blocked regardless of repo_trusted
    if config_dict.get("initializeCommand"):
        _fail("lifecycle", "deny_untrusted_lifecycle_command", "initializeCommand is unconditionally forbidden (runs on host).")
    if config_dict.get("dockerComposeFile"):
        _fail("priv", "deny_privileged_or_unsafe_caps", "dockerComposeFile is unconditionally forbidden.")
    if config_dict.get("privileged") is True:
        _fail("priv", "deny_privileged_or_unsafe_caps", "privileged=true is forbidden.")

    cap_add = config_dict.get("capAdd")
    if isinstance(cap_add, Sequence) and not isinstance(cap_add, (str, bytes)) and len(cap_add) > 0:
        _fail("priv", "deny_privileged_or_unsafe_caps", f"capAdd is forbidden: {list(cap_add)!r}")
    elif isinstance(cap_add, str) and cap_add.strip():
        _fail("priv", "deny_privileged_or_unsafe_caps", f"capAdd is forbidden: {cap_add!r}")

    sec_opt = config_dict.get("securityOpt")
    sec_list = [sec_opt] if isinstance(sec_opt, str) else (list(sec_opt) if isinstance(sec_opt, Sequence) else [])
    for opt in sec_list:
        low_opt = str(opt or "").lower()
        if "unconfined" in low_opt or "label=disable" in low_opt or "label:disable" in low_opt:
            _fail("priv", "deny_privileged_or_unsafe_caps", f"Unsafe securityOpt is forbidden: {opt!r}")

    for user_key in ("remoteUser", "containerUser"):
        u_val = config_dict.get(user_key)
        if u_val is not None:
            u_str = str(u_val).strip().lower()
            if u_str == "root" or u_str == "0" or u_str.startswith("0:"):
                _fail("user", "deny_root_container_user", f"{user_key}={u_val!r} (root) is forbidden.")

    if config_dict.get("workspaceMount") and _is_unsafe_mount_spec(config_dict.get("workspaceMount")):
        _fail("mount", "deny_socket_or_host_mount", "workspaceMount references a forbidden host or socket path.")

    mounts = config_dict.get("mounts")
    if isinstance(mounts, Sequence) and not isinstance(mounts, (str, bytes)):
        for m in mounts:
            if _is_unsafe_mount_spec(m):
                _fail("mount", "deny_socket_or_host_mount", f"Unsafe mount forbidden: {m!r}")

    app_port = config_dict.get("appPort")
    port_items = (
        list(app_port)
        if isinstance(app_port, Sequence) and not isinstance(app_port, (str, bytes))
        else ([app_port] if app_port is not None else [])
    )
    for p_item in port_items:
        p_str = str(p_item or "").strip()
        if not p_str:
            continue
        if "0.0.0.0" in p_str or "::" in p_str or "*" in p_str:
            _fail("port", "deny_non_loopback_port_bind", f"Non-loopback appPort bind forbidden: {p_str!r}")
        elif not (p_str.startswith("127.0.0.1:") or p_str.startswith("localhost:")):
            _fail(
                "port",
                "deny_non_loopback_port_bind",
                f"appPort {p_str!r} must bind explicitly to 127.0.0.1 or localhost.",
            )
        else:
            try:
                _normalize_loopback_port_spec(p_str)
            except ValueError as exc:
                _fail("port", "deny_non_loopback_port_bind", str(exc))

    for env_key in ("containerEnv", "remoteEnv"):
        env_map = config_dict.get(env_key)
        if isinstance(env_map, Mapping):
            for k, v in env_map.items():
                if _is_qa_forbidden_env_key(str(k)):
                    _fail("env", "deny_secret_env_leak", f"Sensitive/forbidden env key {k!r} in {env_key}.")
                elif isinstance(v, str) and "${localenv:" in v.lower():
                    _fail("env", "deny_secret_env_leak", f"Host env interpolation forbidden in {env_key}[{k!r}].")

    tokens = _parse_run_args_tokens(config_dict.get("runArgs"))
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        low_tok = tok.lower()
        next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else ""
        if low_tok == "--privileged" or low_tok.startswith("--privileged="):
            _fail("priv", "deny_privileged_or_unsafe_caps", "runArgs --privileged is forbidden.")
        elif low_tok == "--cap-add" or low_tok.startswith("--cap-add="):
            _fail("priv", "deny_privileged_or_unsafe_caps", "runArgs --cap-add is forbidden.")
            if low_tok == "--cap-add":
                idx += 1
        elif low_tok == "--security-opt" or low_tok.startswith("--security-opt="):
            val = tok.split("=", 1)[1] if "=" in tok else next_tok
            if any(bad in val.lower() for bad in ("unconfined", "label=disable", "label:disable")):
                _fail("priv", "deny_privileged_or_unsafe_caps", f"Unsafe runArgs --security-opt={val!r} is forbidden.")
            if low_tok == "--security-opt":
                idx += 1
        elif low_tok in ("--pid=host", "--ipc=host", "--uts=host", "--userns=host"):
            _fail("priv", "deny_privileged_or_unsafe_caps", f"Host namespace sharing {tok!r} is forbidden.")
        elif low_tok in ("--network=host", "--net=host") or (
            low_tok in ("--network", "--net") and next_tok.lower() == "host"
        ):
            _fail("port", "deny_non_loopback_port_bind", "runArgs --network=host is forbidden.")
            if low_tok in ("--network", "--net"):
                idx += 1
        elif low_tok in ("-u", "--user") or low_tok.startswith("--user=") or (
            tok.startswith("-u") and len(tok) > 2 and not tok.startswith("--")
        ):
            if low_tok in ("-u", "--user"):
                u_val = next_tok
                idx += 1
            elif low_tok.startswith("--user="):
                u_val = tok.split("=", 1)[1]
            else:
                u_val = tok[3:] if tok.startswith("-u=") else tok[2:]
            u_low = u_val.strip().lower()
            if u_low in ("root", "0") or u_low.startswith("0:"):
                _fail("user", "deny_root_container_user", f"runArgs root user {u_val!r} is forbidden.")
        elif low_tok in ("-v", "--volume", "--mount") or low_tok.startswith(("--volume=", "--mount=")) or (
            tok.startswith("-v") and len(tok) > 2 and not tok.startswith("--")
        ):
            if low_tok in ("-v", "--volume", "--mount"):
                m_val = next_tok
                idx += 1
            elif low_tok.startswith(("--volume=", "--mount=")):
                m_val = tok.split("=", 1)[1]
            else:
                m_val = tok[3:] if tok.startswith("-v=") else tok[2:]
            if _is_unsafe_mount_spec(m_val):
                _fail("mount", "deny_socket_or_host_mount", f"Unsafe runArgs mount forbidden: {m_val!r}")
        elif (
            low_tok in ("-p", "--publish", "-P", "--publish-all")
            or low_tok.startswith("--publish=")
            or (tok.startswith("-p") and len(tok) > 2 and not tok.startswith("--"))
        ):
            if low_tok == "--publish-all" or tok == "-P":
                _fail("port", "deny_non_loopback_port_bind", "runArgs -P/--publish-all is forbidden.")
            else:
                if low_tok in ("-p", "--publish"):
                    p_val = next_tok
                    idx += 1
                elif low_tok.startswith("--publish="):
                    p_val = tok.split("=", 1)[1]
                else:
                    p_val = tok[3:] if tok.startswith("-p=") else tok[2:]
                try:
                    if not (p_val.startswith("127.0.0.1:") or p_val.startswith("localhost:")):
                        raise ValueError(f"Port {p_val!r} must bind explicitly to 127.0.0.1")
                    _normalize_loopback_port_spec(p_val)
                except ValueError as exc:
                    _fail("port", "deny_non_loopback_port_bind", str(exc))
        idx += 1

    if not repo_trusted:
        for lc_key in _QA_LIFECYCLE_KEYS:
            val = config_dict.get(lc_key)
            if val:
                _fail(
                    "lifecycle",
                    "deny_untrusted_lifecycle_command",
                    f"Untrusted devcontainer lifecycle hook {lc_key!r} refused when repo_trusted=False.",
                )
        features = config_dict.get("features")
        if isinstance(features, Mapping) and len(features) > 0:
            _fail(
                "lifecycle",
                "deny_untrusted_lifecycle_command",
                "Untrusted devcontainer 'features' refused when repo_trusted=False.",
            )
        elif isinstance(features, Sequence) and not isinstance(features, (str, bytes)) and len(features) > 0:
            _fail(
                "lifecycle",
                "deny_untrusted_lifecycle_command",
                "Untrusted devcontainer 'features' refused when repo_trusted=False.",
            )

    return {
        "ok": len(violations) == 0,
        "violations": violations,
        "violation_codes": codes,
        "no_privileged_or_caps": no_priv_or_caps,
        "no_socket_or_host_mounts": no_socket_or_host,
        "non_root_uid_enforced": non_root,
        "loopback_ports_only": loopback_only,
        "env_and_secrets_scrubbed": env_scrubbed,
        "lifecycle_cmds_safe_or_trusted": lifecycle_ok,
    }


def _strip_jsonc_simple(text: str) -> str:
    if hasattr(cns_trust, "_strip_jsonc_comments"):
        return cns_trust._strip_jsonc_comments(text)
    return text


def _load_devcontainer_json_safe(repo_root: Path, devcontainer_path: Path | str) -> dict[str, Any]:
    raw_path = Path(devcontainer_path)
    cand = raw_path if raw_path.is_absolute() else (repo_root / raw_path)
    if cand.is_symlink():
        raise ValueError(f"Refusing symlinked devcontainer config: {cand}")
    resolved = cand.resolve()
    if not resolved.is_relative_to(repo_root):
        raise ValueError(f"devcontainer_path escapes repository root: {devcontainer_path}")
    walk = repo_root
    for part in resolved.relative_to(repo_root).parts:
        walk = walk / part
        if walk.is_symlink():
            raise ValueError(f"Refusing symlinked path component in devcontainer_path: {walk}")
    if not resolved.is_file():
        raise FileNotFoundError(f"devcontainer.json not found: {resolved}")
    parsed = json.loads(_strip_jsonc_simple(resolved.read_text(encoding="utf-8")))
    if not isinstance(parsed, dict):
        raise ValueError("devcontainer.json must parse to a JSON object")
    return parsed


def build_devcontainer_qa_run_args(
    repo_root: Path | str,
    image: str,
    command_argv: Sequence[str] | str,
    *,
    ports: Sequence[str] | None = None,
    cpus: str = "2",
    memory: str = "2g",
    pids_limit: int = 256,
    uid_gid: str = "1000:1000",
    network: str = "none",
    env: Mapping[str, str] | None = None,
    container_name: str | None = None,
    cidfile: Path | str | None = None,
    readonly_git: bool = True,
) -> list[str]:
    """Construct hardened ephemeral ``docker run`` args for Devcontainer QA execution."""
    resolved_root = _validate_repo_root(repo_root)
    image_token = _validate_cli_token(image, "image")
    cmd_parts = _normalize_command(command_argv)
    if not cmd_parts:
        raise ValueError("command_argv must not be empty")

    net_token = _validate_cli_token(network, "network")
    if net_token.lower() == "host" or net_token.lower().startswith("host:"):
        raise ValueError("network='host' is forbidden in Devcontainer QA runs")

    safe_user = _validate_non_root_uid_gid(uid_gid)

    cpus_str = str(cpus or "").strip()
    if not _QA_CPUS_RE.fullmatch(cpus_str) or float(cpus_str) <= 0.0:
        raise ValueError(f"cpus must be a positive number string (got {cpus!r})")

    mem_str = str(memory or "").strip()
    m_mem = _QA_MEMORY_RE.fullmatch(mem_str)
    if not m_mem or int(m_mem.group(1)) <= 0:
        raise ValueError(f"memory must be a positive size (e.g. '2g', '512m'; got {memory!r})")

    if isinstance(pids_limit, bool) or not isinstance(pids_limit, int) or pids_limit <= 0:
        raise ValueError(f"pids_limit must be a positive integer (got {pids_limit!r})")

    cname = (
        str(container_name).strip()
        if container_name is not None
        else f"cns-qa-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    )
    if not _QA_CONTAINER_NAME_RE.fullmatch(cname):
        raise ValueError(f"Invalid container_name {cname!r}")

    repo_hash = hashlib.sha256(str(resolved_root).encode("utf-8")).hexdigest()
    normalized_ports = [_normalize_loopback_port_spec(p) for p in (ports or ())]
    clean_env = scrub_qa_env(env)

    args: list[str] = [
        "docker",
        "run",
        "--rm",
        "--name",
        cname,
        "--label",
        "cns.managed=true",
        "--label",
        f"cns.repo_root_sha256={repo_hash}",
        "--label",
        f"cns.pid={os.getpid()}",
    ]
    if cidfile is not None:
        cid_str = str(cidfile)
        _reject_unsafe_chars(cid_str, "cidfile")
        args.extend(["--cidfile", cid_str])

    args.extend(
        [
            "--user",
            safe_user,
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            f"--cpus={cpus_str}",
            f"--memory={mem_str}",
            f"--pids-limit={pids_limit}",
            f"--network={net_token}",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=512m",
            "--workdir",
            "/workspace",
            "--mount",
            f"type=bind,src={resolved_root},dst=/workspace",
        ]
    )

    for local_name in (".cns-local", ".eos-local"):
        local_dir = resolved_root / local_name
        if local_dir.exists() or local_dir.is_symlink():
            args.extend(["--tmpfs", f"/workspace/{local_name}:ro,size=1m"])

    if readonly_git:
        git_entry = resolved_root / ".git"
        if git_entry.exists() and not git_entry.is_symlink():
            git_res = str(git_entry.resolve())
            _reject_unsafe_chars(git_res, ".git")
            args.extend(["--mount", f"type=bind,src={git_res},dst=/workspace/.git,readonly"])

    for env_cand in sorted(resolved_root.glob(".env*")):
        env_name = env_cand.name
        if env_name != ".env" and not env_name.startswith(".env."):
            continue
        _reject_unsafe_chars(env_name, f"repo env path {env_name}")
        target = f"/workspace/{env_name}"
        if env_cand.is_dir() and not env_cand.is_symlink():
            args.extend(["--tmpfs", f"{target}:ro,size=1m"])
        else:
            args.extend(["--mount", f"type=bind,source=/dev/null,target={target},readonly"])

    for port_spec in normalized_ports:
        args.extend(["-p", port_spec])

    for k in sorted(clean_env):
        args.extend(["-e", f"{k}={clean_env[k]}"])

    args.append(image_token)
    args.extend(cmd_parts)
    return args


def _qa_state_cids_dir(resolved_root: Path) -> Path:
    try:
        import cns_config as _mg_cfg  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover
        from . import cns_config as _mg_cfg  # type: ignore[no-redef]
    return _mg_cfg.resolve_repo_state_dir(resolved_root, ".cns-local", ".eos-local") / "qa_cids"


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _remove_container_best_effort(docker_cli: str | None, target: str, *, timeout: float = 3.0) -> bool:
    if not docker_cli or not target:
        return False
    try:
        proc = subprocess.run(
            [docker_cli, "rm", "-f", target],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def run_devcontainer_qa(
    repo_root: Path | str,
    image: str,
    command_argv: Sequence[str] | str,
    *,
    timeout_seconds: int = 120,
    ports: Sequence[str] | None = None,
    cpus: str = "2",
    memory: str = "2g",
    pids_limit: int = 256,
    uid_gid: str = "1000:1000",
    network: str = "none",
    env: Mapping[str, str] | None = None,
    container_name: str | None = None,
    readonly_git: bool = True,
    devcontainer_path: Path | str | None = None,
    repo_trusted: bool = False,
) -> dict[str, Any]:
    """Evaluate security invariants and execute an ephemeral Devcontainer QA run with guaranteed cleanup."""
    resolved_root = _validate_repo_root(repo_root)
    probe = _probe_docker_cli_and_daemon()
    runtime_available = bool(probe.get("cli_available") and probe.get("daemon_running"))

    no_priv_or_caps = True
    no_socket_or_host = True
    non_root = True
    loopback_only = True
    env_scrubbed = True
    caps_cleanup_valid = not (
        isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0
    )
    lifecycle_ok = True
    validation_errors: list[str] = []

    if devcontainer_path is not None:
        try:
            dc_cfg = _load_devcontainer_json_safe(resolved_root, devcontainer_path)
            dc_res = validate_devcontainer_config(dc_cfg, repo_trusted=repo_trusted)
            no_priv_or_caps = no_priv_or_caps and bool(dc_res["no_privileged_or_caps"])
            no_socket_or_host = no_socket_or_host and bool(dc_res["no_socket_or_host_mounts"])
            non_root = non_root and bool(dc_res["non_root_uid_enforced"])
            loopback_only = loopback_only and bool(dc_res["loopback_ports_only"])
            env_scrubbed = env_scrubbed and bool(dc_res["env_and_secrets_scrubbed"])
            lifecycle_ok = lifecycle_ok and bool(dc_res["lifecycle_cmds_safe_or_trusted"])
            validation_errors.extend(dc_res["violations"])
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            lifecycle_ok = False
            validation_errors.append(str(exc))

    try:
        _validate_non_root_uid_gid(uid_gid)
    except ValueError as exc:
        non_root = False
        validation_errors.append(str(exc))

    try:
        net_tok = _validate_cli_token(network, "network")
        if net_tok.lower() == "host" or net_tok.lower().startswith("host:"):
            loopback_only = False
            validation_errors.append("network='host' is forbidden")
        for p in ports or ():
            _normalize_loopback_port_spec(p)
    except ValueError as exc:
        loopback_only = False
        validation_errors.append(str(exc))

    cname = (
        str(container_name).strip()
        if container_name is not None
        else f"cns-qa-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    )
    cids_dir = _qa_state_cids_dir(resolved_root)
    cid_path = cids_dir / f"{cname}.cid"
    meta_path = cids_dir / f"{cname}.meta.json"

    argv: list[str] = []
    if all(
        (
            no_priv_or_caps,
            no_socket_or_host,
            non_root,
            loopback_only,
            env_scrubbed,
            caps_cleanup_valid,
            lifecycle_ok,
        )
    ):
        try:
            argv = build_devcontainer_qa_run_args(
                resolved_root,
                image,
                command_argv,
                ports=ports,
                cpus=cpus,
                memory=memory,
                pids_limit=pids_limit,
                uid_gid=uid_gid,
                network=network,
                env=env,
                container_name=cname,
                cidfile=cid_path,
                readonly_git=readonly_git,
            )
        except ValueError as exc:
            caps_cleanup_valid = False
            validation_errors.append(str(exc))

    gate = evaluate_devcontainer_qa_gate(
        no_privileged_or_caps=no_priv_or_caps,
        no_socket_or_host_mounts=no_socket_or_host,
        non_root_uid_enforced=non_root,
        loopback_ports_only=loopback_only,
        env_and_secrets_scrubbed=env_scrubbed,
        resource_caps_and_cleanup_valid=caps_cleanup_valid,
        lifecycle_cmds_safe_or_trusted=lifecycle_ok,
        runtime_available=runtime_available,
    )
    if not gate["allow"]:
        return {
            "ok": False,
            "decision": gate["decision"],
            "reason": gate["reason"],
            "violations": validation_errors,
            "remediation": probe.get("remediation") or "",
            "docker": probe,
            "gate": gate,
            "container_name": cname,
            "argv": argv,
            "returncode": 1,
            "timed_out": False,
        }

    cids_dir.mkdir(parents=True, exist_ok=True)
    cid_path.unlink(missing_ok=True)
    atomic_write_text(
        meta_path,
        json.dumps(
            {
                "container_name": cname,
                "cidfile": str(cid_path),
                "pid": os.getpid(),
                "repo_root": str(resolved_root),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        mode=0o600,
    )

    stdout = ""
    stderr = ""
    returncode = 1
    timed_out = False
    docker_cli = probe.get("cli_path") or shutil.which("docker")
    proc: subprocess.Popen[str] | None = None
    try:
        proc = subprocess.Popen(
            argv,
            cwd=str(resolved_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=float(timeout_seconds))
            returncode = int(proc.returncode or 0)
        except subprocess.TimeoutExpired:
            timed_out = True
            returncode = 124
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                proc.kill()
            try:
                out_rem, err_rem = proc.communicate(timeout=5)
                stdout = out_rem or ""
                stderr = err_rem or ""
            except (OSError, subprocess.SubprocessError):
                pass
    finally:
        cid_val = ""
        if cid_path.is_file():
            try:
                cid_val = cid_path.read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                cid_val = ""
        _remove_container_best_effort(docker_cli, cid_val or cname, timeout=3.0)
        cid_path.unlink(missing_ok=True)
        meta_path.unlink(missing_ok=True)

    return {
        "ok": (returncode == 0 and not timed_out),
        "decision": gate["decision"],
        "reason": gate["reason"],
        "violations": [],
        "remediation": "",
        "docker": probe,
        "gate": gate,
        "container_name": cname,
        "argv": argv,
        "returncode": returncode,
        "timed_out": timed_out,
        "stdout": stdout,
        "stderr": stderr,
    }


def reap_orphan_containers(
    repo_root: Path | str,
    *,
    force_all: bool = False,
    timeout_seconds: float = 3.0,
) -> dict[str, Any]:
    """Reap orphaned Devcontainer QA containers whose spawning PID died (or all when ``force_all=True``)."""
    resolved_root = _validate_repo_root(repo_root)
    repo_hash = hashlib.sha256(str(resolved_root).encode("utf-8")).hexdigest()
    docker_cli = shutil.which("docker")
    cids_dir = _qa_state_cids_dir(resolved_root)

    reaped: list[dict[str, Any]] = []
    seen_targets: set[str] = set()
    errors: list[str] = []

    if cids_dir.is_dir():
        for meta_file in sorted(cids_dir.glob("*.meta.json")):
            if meta_file.is_symlink():
                continue
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"{meta_file.name}: {exc}")
                continue
            if not isinstance(meta, dict):
                continue
            pid = int(meta.get("pid") or 0)
            cname = str(meta.get("container_name") or "").strip()
            cidfile_s = str(meta.get("cidfile") or "").strip()
            cid_val = ""
            cid_p = Path(cidfile_s) if cidfile_s else None
            if cid_p is not None and cid_p.is_file() and not cid_p.is_symlink():
                try:
                    cid_val = cid_p.read_text(encoding="utf-8", errors="replace").strip()
                except OSError:
                    cid_val = ""
            if force_all or not _is_pid_alive(pid):
                target = cid_val or cname
                removed = _remove_container_best_effort(docker_cli, target, timeout=timeout_seconds)
                if target:
                    seen_targets.add(target)
                meta_file.unlink(missing_ok=True)
                if cid_p is not None:
                    cid_p.unlink(missing_ok=True)
                reaped.append(
                    {
                        "target": target,
                        "container_name": cname,
                        "pid": pid,
                        "source": "meta_file",
                        "docker_removed": removed,
                    }
                )

    if docker_cli:
        try:
            ps_proc = subprocess.run(
                [
                    docker_cli,
                    "ps",
                    "-a",
                    "--filter",
                    "label=cns.managed=true",
                    "--filter",
                    f"label=cns.repo_root_sha256={repo_hash}",
                    "--format",
                    '{{.ID}}\t{{.Names}}\t{{.Label "cns.pid"}}',
                ],
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            if ps_proc.returncode == 0:
                for line in ps_proc.stdout.splitlines():
                    parts = line.split("\t")
                    cid = parts[0].strip() if len(parts) > 0 else ""
                    cname = parts[1].strip() if len(parts) > 1 else ""
                    pid_raw = parts[2].strip() if len(parts) > 2 else ""
                    if not cid or cid in seen_targets or cname in seen_targets:
                        continue
                    try:
                        pid_val = int(pid_raw) if pid_raw else 0
                    except ValueError:
                        pid_val = 0
                    if force_all or not _is_pid_alive(pid_val):
                        removed = _remove_container_best_effort(docker_cli, cid, timeout=timeout_seconds)
                        seen_targets.add(cid)
                        reaped.append(
                            {
                                "target": cid,
                                "container_name": cname,
                                "pid": pid_val,
                                "source": "docker_ps",
                                "docker_removed": removed,
                            }
                        )
        except (OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))

    return {
        "ok": len(errors) == 0,
        "repo_root": str(resolved_root),
        "reaped": reaped,
        "reaped_count": len(reaped),
        "errors": errors,
        "docker_available": bool(docker_cli),
    }


__all__ = [
    "DEVCONTAINER_QA_GATE_DECISIONS",
    "REVIEWER_MACOS_SEATBELT_PROFILE",
    "SANDBOX_IMAGE",
    "build_devcontainer_qa_run_args",
    "build_docker_run_args",
    "build_local_nice_command",
    "build_resource_throttle_env",
    "build_reviewer_sandbox_command",
    "evaluate_devcontainer_qa_gate",
    "format_reviewer_sandbox_result",
    "format_sandbox_status",
    "reap_orphan_containers",
    "run_devcontainer_qa",
    "run_in_sandbox",
    "run_reviewer_sandbox",
    "sandbox_status",
    "scrub_qa_env",
    "validate_devcontainer_config",
    "write_safe_devcontainer",
]
