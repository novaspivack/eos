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

import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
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


def _probe_docker_cli_and_daemon() -> dict[str, Any]:
    docker_cli = shutil.which("docker")
    daemon_running = False
    server_version: str | None = None
    if docker_cli:
        try:
            proc = subprocess.run(
                [docker_cli, "info", "--format", "{{.ServerVersion}}"],
                capture_output=True,
                text=True,
                timeout=1,
                check=False,
            )
            if proc.returncode == 0:
                daemon_running = True
                ver = proc.stdout.strip()
                server_version = ver or None
        except (OSError, subprocess.SubprocessError):
            daemon_running = False
    return {
        "cli_available": bool(docker_cli),
        "cli_path": docker_cli,
        "daemon_running": daemon_running,
        "server_version": server_version,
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
    (regex #"/\.eos(/|$)")
    (regex #"/\.config/gh(/|$)")
    (regex #"/\.netrc(/|$)")
    (regex #"/\.git-credentials(/|$)")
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
        '    (regex #"/\\.eos(/|$)")',
        '    (regex #"/\\.config/gh(/|$)")',
        '    (regex #"/\\.netrc(/|$)")',
        '    (regex #"/\\.git-credentials(/|$)")',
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


__all__ = [
    "REVIEWER_MACOS_SEATBELT_PROFILE",
    "SANDBOX_IMAGE",
    "build_docker_run_args",
    "build_local_nice_command",
    "build_resource_throttle_env",
    "build_reviewer_sandbox_command",
    "format_reviewer_sandbox_result",
    "format_sandbox_status",
    "run_in_sandbox",
    "run_reviewer_sandbox",
    "sandbox_status",
    "write_safe_devcontainer",
]
