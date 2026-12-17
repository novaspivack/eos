"""Cross-platform user-level OS background service manager for SwarmCNS (v2.0.0).

Pure Python 3.9+ stdlib (+ sibling ``_atomic`` and ``cns_version``).
Supports non-root, symlink-safe, deterministic service config rendering and
opt-in installation/status/uninstallation across:

- **macOS (``launchd``):** User LaunchAgents ``~/Library/LaunchAgents/ai.swarmcns.*.plist``
  using ``RunAtLoad``, ``KeepAlive`` ONLY for real long-running loops
  (``dashboard``, ``mcp_http``, or explicit ``watcher_loop=True``), and
  ``StartInterval`` for periodic watchers (``watcher``, ``reflex``) — avoiding
  respawn hot-loops. Uses modern ``launchctl bootstrap gui/<uid>``.
  Includes ``migrate-launchd`` to safely boot out legacy ``dev.epicos.*.plist``
  agents before installing ``ai.swarmcns.*.plist`` equivalents.
- **Linux (``systemd --user``):** User units ``~/.config/systemd/user/cns-*.service``
  and ``.timer`` (with ``Persistent=true`` sleep/reboot catch-up), plus
  ``loginctl enable-linger`` guidance.
- **Windows (Task Scheduler):** Non-admin user XML tasks ``SwarmCNS-*`` with
  ``LogonTrigger`` + ``StartWhenAvailable`` catch-up + ``LeastPrivilege``
  (validated via ``xml.etree.ElementTree``).

Safety invariants:
- ZERO direct network imports, ZERO ``shell=True``, ZERO admin/root elevation.
- ZERO host mutations when ``dry_run=True`` or when running under pytest unless an
  explicit ``subprocess_runner`` mock and isolated ``target_dir`` are provided.
- Refuses symlinked target directories, service files, and ephemeral
  ``uv``/``pipx``/temp virtualenv cache paths.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
from typing import Any, Callable, Mapping, Sequence
import warnings
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as _xml_escape

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    from .cns_version import CNS_VERSION


VALID_SERVICE_OSES: tuple[str, ...] = ("macos", "linux", "windows")
VALID_SERVICES: tuple[str, ...] = ("watcher", "reflex", "dashboard", "mcp_http", "chain")
DEFAULT_ONBOARD_SERVICES: tuple[str, ...] = ("watcher", "reflex", "dashboard")
LONG_RUNNING_SERVICES: frozenset[str] = frozenset({"dashboard", "mcp_http"})
PERIODIC_SERVICES: frozenset[str] = frozenset({"watcher", "reflex", "chain"})
VALID_MCP_HTTP_PROFILES: tuple[str, ...] = ("readonly", "owner_readonly", "inbox_only", "cos", "full")
LOOPBACK_HOSTS: tuple[str, ...] = ("127.0.0.1", "localhost", "::1")

SERVICE_ALIASES: dict[str, str] = {
    "email-watcher": "watcher",
    "email_watcher": "watcher",
    "inbox-watcher": "watcher",
    "waker": "reflex",
    "autopilot-reflex": "reflex",
    "chains": "chain",
    "chain-watcher": "chain",
    "chain_watcher": "chain",
    "mcp-http": "mcp_http",
    "mcp_http": "mcp_http",
    "mcp": "mcp_http",
}

MACOS_SERVICE_LABELS: dict[str, str] = {
    "watcher": "ai.swarmcns.watcher",
    "reflex": "ai.swarmcns.reflex",
    "chain": "ai.swarmcns.chain",
    "dashboard": "ai.swarmcns.dashboard",
    "mcp_http": "ai.swarmcns.mcp-http",
}

LINUX_UNIT_NAMES: dict[str, str] = {
    "watcher": "cns-watcher",
    "reflex": "cns-reflex",
    "chain": "cns-chain",
    "dashboard": "cns-dashboard",
    "mcp_http": "cns-mcp-http",
}

WINDOWS_TASK_NAMES: dict[str, str] = {
    "watcher": "SwarmCNS-Watcher",
    "reflex": "SwarmCNS-Reflex",
    "chain": "SwarmCNS-Chain",
    "dashboard": "SwarmCNS-Dashboard",
    "mcp_http": "SwarmCNS-MCP-HTTP",
}

SERVICE_DESCRIPTIONS: dict[str, str] = {
    "watcher": "SwarmCNS Inbox & Email Bridge Periodic Watcher",
    "reflex": "SwarmCNS $0 Autopilot Reactive Reflex Waker",
    "chain": "SwarmCNS $0 Background Chain Watcher",
    "dashboard": "SwarmCNS Local Loopback Dashboard Server",
    "mcp_http": "SwarmCNS Loopback Streamable-HTTP MCP Server",
}

LEGACY_LAUNCHD_TO_SERVICE: dict[str, str] = {
    "dev.epicos.watcher": "watcher",
    "dev.epicos.email-watcher": "watcher",
    "dev.epicos.reflex": "reflex",
    "dev.epicos.dashboard": "dashboard",
    "dev.epicos.mcp-http": "mcp_http",
    "dev.epicos.tunnel": "tunnel",
}

_EPHEMERAL_PACKAGE_MARKERS: tuple[str, ...] = (
    "/cache/",
    "/.cache/",
    "/uv/",
    "/pipx/",
    "archive-v0",
)

_EPHEMERAL_PATH_MARKERS: tuple[str, ...] = (
    "/cache/",
    "/.cache/",
    "/tmp/",
    "/var/folders/",
    "/uv/",
    "/pipx/",
    "archive-v0",
)

_SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SAFE_SERVICE_PATH_RE = re.compile(r"^[A-Za-z0-9._:/\\ ~-]+$")


class ServiceManagerError(RuntimeError):
    """Base error for cross-platform EOS background service management."""


class ServiceValidationError(ServiceManagerError, ValueError):
    """Raised when OS, service name, port, interval, or executable arguments are invalid."""


class ServiceSecurityError(ServiceManagerError, PermissionError):
    """Raised when symlink or path-containment safety checks fail."""


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 0x20 or (0x7F <= code <= 0x9F):
            return True
    return False


def _is_ephemeral_path(raw_path: str) -> bool:
    norm = str(raw_path or "").replace("\\", "/").lower()
    return any(marker in norm for marker in _EPHEMERAL_PATH_MARKERS)


def _is_ephemeral_package_path(raw_path: str) -> bool:
    norm = str(raw_path or "").replace("\\", "/").lower()
    return any(marker in norm for marker in _EPHEMERAL_PACKAGE_MARKERS)


def _validate_token(raw: str, *, label: str) -> str:
    s = str(raw or "").strip()
    if not s or _has_control_chars(s) or "\x00" in s:
        raise ServiceValidationError(f"Invalid {label}: {raw!r}")
    return s


def _validate_port(port: int, *, label: str = "port") -> int:
    if isinstance(port, bool) or not isinstance(port, int) or port < 1024 or port > 65535:
        raise ServiceValidationError(f"{label} must be an integer in 1024..65535 (got {port!r})")
    return port


def _validate_interval(interval_seconds: int, *, label: str = "interval_seconds") -> int:
    if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, int) or interval_seconds < 15 or interval_seconds > 86400:
        raise ServiceValidationError(f"{label} must be an integer in 15..86400 seconds (got {interval_seconds!r})")
    return interval_seconds


def _validate_loopback_host(host: str | None = "127.0.0.1") -> str:
    if host is None:
        return "127.0.0.1"
    clean = _validate_token(str(host), label="dashboard host")
    if clean not in LOOPBACK_HOSTS:
        raise ServiceValidationError(
            f"Dashboard service must bind loopback only ({', '.join(LOOPBACK_HOSTS)}); refusing {host!r}"
        )
    return clean


def _validate_dashboard_repos(repos: Sequence[Path | str] | None) -> list[str]:
    if not repos:
        return []
    raw_items: Sequence[Path | str] = [repos] if isinstance(repos, (str, Path)) else repos
    out: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        tok = _validate_token(str(item), label="dashboard repo")
        if _is_ephemeral_package_path(tok):
            raise ServiceValidationError(f"Refusing ephemeral cache path in dashboard repos: {tok!r}")
        raw = Path(tok).expanduser()
        if raw.is_symlink():
            raise ServiceSecurityError(f"Refusing symlinked dashboard repo path: {raw}")
        for anc in raw.parents:
            if anc.is_symlink() and str(anc) not in _MACOS_OS_SYMLINK_PARENTS:
                raise ServiceSecurityError(f"Refusing symlinked parent directory for dashboard repo: {anc}")
        resolved = raw.resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise ServiceValidationError(f"Dashboard repo path must be an existing directory: {resolved}")
        res_str = str(resolved)
        if _has_control_chars(res_str) or "\x00" in res_str:
            raise ServiceValidationError(f"Invalid dashboard repo path: {res_str!r}")
        if res_str not in seen:
            seen.add(res_str)
            out.append(res_str)
    return out


def _service_filename_and_id(service: str, eff_os: str) -> tuple[str, str]:
    if eff_os == "macos":
        label = MACOS_SERVICE_LABELS[service]
        return f"{label}.plist", label
    if eff_os == "linux":
        unit = LINUX_UNIT_NAMES[service]
        return f"{unit}.service", unit
    task = WINDOWS_TASK_NAMES[service]
    return f"{task}.xml", task


def detect_os_name(os_name: str | None = None) -> str:
    """Normalize an OS name (``macos``, ``linux``, ``windows``) or detect from ``sys.platform``."""
    raw = str(os_name if os_name is not None else sys.platform).strip().lower()
    if raw in ("macos", "darwin", "osx"):
        return "macos"
    if raw in ("linux", "linux2"):
        return "linux"
    if raw in ("windows", "win32", "cygwin", "msys"):
        return "windows"
    raise ServiceValidationError(
        f"Unsupported OS {os_name!r}; expected one of {', '.join(VALID_SERVICE_OSES)}"
    )


def normalize_services(
    services: Sequence[str] | str | None = None,
    *,
    default: Sequence[str] = DEFAULT_ONBOARD_SERVICES,
) -> tuple[str, ...]:
    """Validate and normalize requested service names."""
    if services is None:
        raw_items = list(default)
    elif isinstance(services, str):
        raw_items = [p.strip() for p in services.split(",") if p.strip()]
    else:
        raw_items = [str(p).strip() for p in services if str(p or "").strip()]

    out: list[str] = []
    for item in raw_items:
        low = item.lower()
        canonical = SERVICE_ALIASES.get(low, low)
        if canonical not in VALID_SERVICES:
            raise ServiceValidationError(
                f"Unsupported service {item!r}; expected one of {', '.join(VALID_SERVICES)}"
            )
        if canonical not in out:
            out.append(canonical)
    if not out:
        raise ServiceValidationError("At least one EOS background service must be specified")
    return tuple(out)


def _resolve_repo_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if raw.is_symlink():
        raise ServiceSecurityError(f"Refusing symlinked repo_root: {raw}")
    resolved = raw.resolve()
    if not resolved.exists():
        raise ServiceValidationError(f"Repository root does not exist: {resolved}")
    return resolved


def _resolve_repo_local_dir(root: Path) -> Path:
    mg = root / ".cns-local"
    if mg.is_dir() or mg.is_symlink():
        return mg
    eos = root / ".eos-local"
    if eos.is_dir() or eos.is_symlink():
        return eos
    return mg


def _default_service_dir(os_name: str, *, home_dir: Path | str | None = None) -> Path:
    home = Path(home_dir).expanduser() if home_dir is not None else Path.home()
    if os_name == "macos":
        return home / "Library" / "LaunchAgents"
    if os_name == "linux":
        xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
        if home_dir is None and xdg:
            return Path(xdg).expanduser() / "systemd" / "user"
        return home / ".config" / "systemd" / "user"
    # windows
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if home_dir is None and local_app:
        return Path(local_app).expanduser() / "SwarmCNS" / "services"
    return home / ".cns" / "services" / "windows"


_MACOS_OS_SYMLINK_PARENTS = frozenset({"/var", "/tmp"})


def _assert_safe_dir_and_dest(target_dir: Path, filename: str | None = None) -> Path:
    if target_dir.is_symlink():
        raise ServiceSecurityError(f"Refusing symlinked service directory: {target_dir}")
    for anc in target_dir.parents:
        if anc.is_symlink() and str(anc) not in _MACOS_OS_SYMLINK_PARENTS:
            raise ServiceSecurityError(f"Refusing symlinked parent directory for services: {anc}")
    if filename is None:
        return target_dir
    clean_name = Path(filename).name
    if clean_name != filename or not clean_name or ".." in clean_name:
        raise ServiceValidationError(f"Invalid service filename: {filename!r}")
    dest = target_dir / clean_name
    if dest.is_symlink():
        raise ServiceSecurityError(f"Refusing symlinked service file: {dest}")
    return dest


def _resolve_portable_eos_command(
    root: Path,
    *,
    python_executable: str | None = None,
    epic_script: Path | str | None = None,
    cns_bin: str | None = None,
    home_dir: Path | str | None = None,
) -> list[str]:
    """Resolve a portable, non-ephemeral EOS command prefix for OS background services."""
    if cns_bin is not None:
        tok = _validate_token(cns_bin, label="cns_bin")
        if _is_ephemeral_package_path(tok):
            raise ServiceValidationError(f"Refusing ephemeral cache path for cns_bin: {tok!r}")
        return [tok]

    py_cand = _validate_token(python_executable or sys.executable or "python3", label="python_executable")
    if _is_ephemeral_package_path(py_cand):
        raise ServiceValidationError(f"Refusing ephemeral cache path for python_executable: {py_cand!r}")
    if epic_script is not None:
        ep_tok = _validate_token(str(Path(epic_script).expanduser()), label="epic_script")
        if _is_ephemeral_package_path(ep_tok):
            raise ServiceValidationError(f"Refusing ephemeral cache path for epic_script: {ep_tok!r}")
        return [py_cand, ep_tok]

    pkg_mode = (
        os.environ.get("CNS_PACKAGE_INSTALL", "").strip() == "1"
        or os.environ.get("EOS_PACKAGE_INSTALL", "").strip() == "1"
    )
    cand_mg = root / "cns" / "epic.py"
    cand_eos = root / "eos" / "epic.py"
    cand_fw = root / "framework" / "epic.py"
    if not pkg_mode:
        if cand_mg.is_file() and not cand_mg.is_symlink():
            return [py_cand, str(cand_mg)]
        if cand_eos.is_file() and not cand_eos.is_symlink():
            return [py_cand, str(cand_eos)]
        if cand_fw.is_file() and not cand_fw.is_symlink():
            return [py_cand, str(cand_fw)]

    home = Path(home_dir).expanduser() if home_dir is not None else Path.home()
    bin_cands = (
        home / ".cns" / "bin" / ("cns.exe" if os.name == "nt" else "cns"),
        home / ".eos" / "bin" / ("eos.exe" if os.name == "nt" else "eos"),
    )
    for global_bin in bin_cands:
        is_bad_global = (
            any(m in str(global_bin).replace("\\", "/").lower() for m in ("/cache/", "/.cache/", "/uv/", "/pipx/", "archive-v0"))
            if home_dir is not None
            else _is_ephemeral_path(str(global_bin))
        )
        try:
            is_regular_bin = global_bin.is_file() and not global_bin.is_symlink()
        except OSError:
            is_regular_bin = False
        if is_regular_bin and not is_bad_global:
            return [str(global_bin)]

    for exe_name in ("cns", "eos"):
        which_bin = shutil.which(exe_name)
        if which_bin and not _is_ephemeral_path(which_bin):
            return [which_bin]

    return [py_cand, "-m", "swarmcns_pkg"]


def build_clean_service_path(
    python_executable: str | None = None,
    *,
    os_name: str = "macos",
    home_dir: Path | str | None = None,
) -> str:
    """Build a deterministic, clean ``PATH`` preserving active Conda/venv Python dirs (excluding ephemeral caches)."""
    py_exe = str(python_executable or sys.executable or "").strip()
    entries: list[str] = []

    def _add(p: str) -> None:
        clean = str(p or "").strip()
        if not clean or _has_control_chars(clean) or _is_ephemeral_path(clean):
            return
        if clean not in entries:
            entries.append(clean)

    if py_exe:
        py_parent = str(Path(py_exe).expanduser().parent)
        if py_parent and py_parent != ".":
            _add(py_parent)

    home = Path(home_dir).expanduser() if home_dir is not None else Path.home()
    if os_name == "windows":
        _add(str(home / ".cns" / "bin"))
        _add(str(home / ".eos" / "bin"))
        _add(r"C:\Program Files\Git\cmd")
        _add(r"C:\Windows\System32")
        _add(r"C:\Windows")
        return ";".join(entries)

    _add(str(home / ".cns" / "bin"))
    _add(str(home / ".eos" / "bin"))
    _add(str(home / ".local" / "bin"))
    if os_name == "macos":
        _add("/opt/homebrew/bin")
        _add("/opt/homebrew/sbin")
    _add("/usr/local/bin")
    _add("/usr/bin")
    _add("/bin")
    return ":".join(entries)


def _service_subcommand_argv(
    service: str,
    *,
    port: int = 8765,
    host: str = "127.0.0.1",
    repos: Sequence[Path | str] | None = None,
    writable: bool = True,
    mcp_port: int = 8766,
    mcp_profile: str = "owner_readonly",
    interval_seconds: int = 60,
    watcher_loop: bool = False,
) -> list[str]:
    if service == "watcher":
        if watcher_loop:
            return ["intake", "watch-email", "--loop", "--interval", str(interval_seconds)]
        return ["intake", "watch-email", "--once"]
    if service == "reflex":
        return ["reflex", "tick"]
    if service == "chain":
        return ["chain", "tick", "--all", "--json"]
    if service == "dashboard":
        clean_host = _validate_loopback_host(host)
        clean_port = _validate_port(port, label="dashboard port")
        clean_repos = _validate_dashboard_repos(repos)
        argv = ["site", "serve"]
        if writable:
            argv.append("--writable")
        argv.extend(["--host", clean_host, "--port", str(clean_port), "--no-open"])
        if clean_repos:
            argv.append("--repos")
            argv.extend(clean_repos)
        return argv
    if service == "mcp_http":
        clean_mcp_port = _validate_port(mcp_port, label="mcp_port")
        clean_prof = str(mcp_profile or "owner_readonly").strip()
        if clean_prof not in VALID_MCP_HTTP_PROFILES:
            raise ServiceValidationError(
                f"Invalid mcp_profile {mcp_profile!r}; expected one of {', '.join(VALID_MCP_HTTP_PROFILES)}"
            )
        return [
            "mcp",
            "serve",
            "--transport",
            "http",
            "--host",
            "127.0.0.1",
            "--port",
            str(clean_mcp_port),
            "--profile",
            clean_prof,
        ]
    raise ServiceValidationError(f"Unsupported service: {service!r}")


def _systemd_quote_arg(arg: str) -> str:
    if not arg:
        return '""'
    if all(ch.isalnum() or ch in "._-/:=@" for ch in arg):
        return arg
    escaped = arg.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _iso_to_systemd_sec(interval_seconds: int) -> str:
    return f"{int(interval_seconds)}s"


def _render_macos_plist(
    root: Path,
    service: str,
    program_args: list[str],
    *,
    clean_path: str,
    interval_seconds: int,
    watcher_loop: bool,
) -> tuple[str, str, dict[str, Any]]:
    label = MACOS_SERVICE_LABELS[service]
    logs_dir = _resolve_repo_local_dir(root) / "logs"
    is_long_running = (service in LONG_RUNNING_SERVICES) or (service == "watcher" and watcher_loop)

    plist_obj: dict[str, Any] = {
        "Label": label,
        "ProgramArguments": program_args,
        "WorkingDirectory": str(root),
        "RunAtLoad": True,
        "StandardOutPath": str(logs_dir / f"{service}.out.log"),
        "StandardErrorPath": str(logs_dir / f"{service}.err.log"),
        "EnvironmentVariables": {
            "PATH": clean_path,
            "CNS_REPO_ROOT": str(root),
        },
    }
    if is_long_running:
        # KeepAlive only for real long-running loops; SuccessfulExit=False prevents respawn hot-loops on clean exit.
        plist_obj["KeepAlive"] = {"SuccessfulExit": False}
        plist_obj["ThrottleInterval"] = 10
    else:
        plist_obj["KeepAlive"] = False
        plist_obj["StartInterval"] = int(interval_seconds)
        if service == "chain":
            # Detached chain trampolines must survive short-lived periodic tick exits.
            plist_obj["AbandonProcessGroup"] = True

    raw_xml = plistlib.dumps(plist_obj, fmt=plistlib.FMT_XML, sort_keys=True).decode("utf-8")
    # Sanity parse
    plistlib.loads(raw_xml.encode("utf-8"))
    return f"{label}.plist", raw_xml, {
        "keep_alive": plist_obj["KeepAlive"],
        "start_interval": plist_obj.get("StartInterval"),
        "long_running": is_long_running,
        "abandon_process_group": bool(plist_obj.get("AbandonProcessGroup", False)),
    }


def _render_linux_systemd(
    root: Path,
    service: str,
    program_args: list[str],
    *,
    clean_path: str,
    interval_seconds: int,
    watcher_loop: bool,
) -> tuple[str, str, str | None, str | None, dict[str, Any]]:
    unit_base = LINUX_UNIT_NAMES[service]
    desc = SERVICE_DESCRIPTIONS[service]
    logs_dir = _resolve_repo_local_dir(root) / "logs"
    is_long_running = (service in LONG_RUNNING_SERVICES) or (service == "watcher" and watcher_loop)
    exec_start = " ".join(_systemd_quote_arg(a) for a in program_args)
    service_filename = f"{unit_base}.service"

    service_lines = [
        "[Unit]",
        f"Description={desc} ({root.name})",
        "After=network-online.target",
        "",
        "[Service]",
        f"Type={'simple' if is_long_running else 'oneshot'}",
        f"WorkingDirectory={_systemd_quote_arg(str(root))}",
        f"Environment={_systemd_quote_arg('PATH=' + clean_path)}",
        f"Environment={_systemd_quote_arg('CNS_REPO_ROOT=' + str(root))}",
        f"ExecStart={exec_start}",
        f"StandardOutput=append:{logs_dir / f'{service}.out.log'}",
        f"StandardError=append:{logs_dir / f'{service}.err.log'}",
    ]
    if is_long_running:
        service_lines.extend(
            [
                "Restart=on-failure",
                "RestartSec=5",
                "",
                "[Install]",
                "WantedBy=default.target",
            ]
        )
        timer_filename: str | None = None
        timer_content: str | None = None
    else:
        if service == "chain":
            # KillMode=process ensures detached chain trampolines survive Type=oneshot tick exit.
            service_lines.append("KillMode=process")
        service_lines.extend(
            [
                "",
                "[Install]",
                "WantedBy=default.target",
            ]
        )
        timer_filename = f"{unit_base}.timer"
        timer_lines = [
            "[Unit]",
            f"Description=Periodic Timer for {desc} ({root.name})",
            "",
            "[Timer]",
            "OnBootSec=30s",
            f"OnUnitActiveSec={_iso_to_systemd_sec(interval_seconds)}",
            "Persistent=true",
            f"Unit={service_filename}",
            "",
            "[Install]",
            "WantedBy=timers.target",
        ]
        timer_content = "\n".join(timer_lines) + "\n"

    return (
        service_filename,
        "\n".join(service_lines) + "\n",
        timer_filename,
        timer_content,
        {
            "unit_name": unit_base,
            "is_timer": timer_filename is not None,
            "persistent_catchup": timer_filename is not None,
            "long_running": is_long_running,
            "kill_mode": "process" if service == "chain" else None,
        },
    )


def _render_windows_task_xml(
    root: Path,
    service: str,
    program_args: list[str],
    *,
    interval_seconds: int,
    watcher_loop: bool,
) -> tuple[str, str, dict[str, Any]]:
    task_name = WINDOWS_TASK_NAMES[service]
    desc = SERVICE_DESCRIPTIONS[service]
    is_long_running = (service in LONG_RUNNING_SERVICES) or (service == "watcher" and watcher_loop)

    cmd_exe = program_args[0]
    arg_str = " ".join(
        f'"{a}"' if (" " in a or "\t" in a or '"' in a) else a
        for a in program_args[1:]
    )
    # ISO 8601 duration for Task Scheduler Repetition
    rep_minutes = max(1, (int(interval_seconds) + 59) // 60)
    rep_block = (
        f"      <Repetition>\n"
        f"        <Interval>PT{rep_minutes}M</Interval>\n"
        f"        <StopAtDurationEnd>false</StopAtDurationEnd>\n"
        f"      </Repetition>\n"
        if not is_long_running
        else ""
    )

    xml_text = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
        "  <RegistrationInfo>\n"
        f"    <Description>{_xml_escape(desc)} ({_xml_escape(root.name)})</Description>\n"
        f"    <URI>\\EOS\\{_xml_escape(task_name)}</URI>\n"
        "  </RegistrationInfo>\n"
        "  <Triggers>\n"
        "    <LogonTrigger>\n"
        "      <Enabled>true</Enabled>\n"
        f"{rep_block}"
        "    </LogonTrigger>\n"
        "  </Triggers>\n"
        "  <Principals>\n"
        '    <Principal id="Author">\n'
        "      <LogonType>InteractiveToken</LogonType>\n"
        "      <RunLevel>LeastPrivilege</RunLevel>\n"
        "    </Principal>\n"
        "  </Principals>\n"
        "  <Settings>\n"
        "    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>\n"
        "    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\n"
        "    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\n"
        "    <AllowHardTerminate>true</AllowHardTerminate>\n"
        "    <StartWhenAvailable>true</StartWhenAvailable>\n"
        "    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>\n"
        "    <IdleSettings>\n"
        "      <StopOnIdleEnd>false</StopOnIdleEnd>\n"
        "      <RestartOnIdle>false</RestartOnIdle>\n"
        "    </IdleSettings>\n"
        "    <AllowStartOnDemand>true</AllowStartOnDemand>\n"
        "    <Enabled>true</Enabled>\n"
        "    <Hidden>false</Hidden>\n"
        "    <RunOnlyIfIdle>false</RunOnlyIfIdle>\n"
        "    <WakeToRun>false</WakeToRun>\n"
        "    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>\n"
        f"    <Priority>{7 if not is_long_running else 6}</Priority>\n"
        "  </Settings>\n"
        "  <Actions Context=\"Author\">\n"
        "    <Exec>\n"
        f"      <Command>{_xml_escape(cmd_exe)}</Command>\n"
        f"      <Arguments>{_xml_escape(arg_str)}</Arguments>\n"
        f"      <WorkingDirectory>{_xml_escape(str(root))}</WorkingDirectory>\n"
        "    </Exec>\n"
        "  </Actions>\n"
        "</Task>\n"
    )
    ET.fromstring(xml_text.encode("utf-8"))
    return f"{task_name}.xml", xml_text, {
        "task_name": task_name,
        "at_logon": True,
        "start_when_available": True,
        "least_privilege": True,
        "repetition_minutes": None if is_long_running else rep_minutes,
        "long_running": is_long_running,
    }


def render_service_configs(
    repo_root: Path | str,
    *,
    os_name: str | None = None,
    services: Sequence[str] | str | None = None,
    target_dir: Path | str | None = None,
    home_dir: Path | str | None = None,
    port: int = 8765,
    host: str = "127.0.0.1",
    repos: Sequence[Path | str] | None = None,
    writable: bool = True,
    mcp_port: int = 8766,
    mcp_profile: str = "owner_readonly",
    interval_seconds: int = 60,
    reflex_interval_seconds: int | None = None,
    watcher_loop: bool = False,
    python_executable: str | None = None,
    epic_script: Path | str | None = None,
    cns_bin: str | None = None,
) -> dict[str, Any]:
    """Render deterministic, non-root OS background service configurations without touching disk."""
    root = _resolve_repo_root(repo_root)
    eff_os = detect_os_name(os_name)
    norm_services = normalize_services(services, default=DEFAULT_ONBOARD_SERVICES)
    eff_host = _validate_loopback_host(host)
    eff_repos = _validate_dashboard_repos(repos)
    eff_interval = _validate_interval(int(interval_seconds), label="interval_seconds")
    eff_reflex_interval = _validate_interval(
        int(reflex_interval_seconds if reflex_interval_seconds is not None else eff_interval),
        label="reflex_interval_seconds",
    )

    if target_dir is not None:
        base_dir = Path(target_dir).expanduser()
    else:
        base_dir = _default_service_dir(eff_os, home_dir=home_dir)
    # Only probe filesystem symlink safety during pure rendering when caller supplied
    # an explicit target_dir/home_dir; default host home dirs (~/.config) may not be
    # lstat()-accessible inside cross-OS dry-run sandboxes and are checked strictly on write.
    if target_dir is not None or home_dir is not None:
        _assert_safe_dir_and_dest(base_dir)

    cmd_prefix = _resolve_portable_eos_command(
        root,
        python_executable=python_executable,
        epic_script=epic_script,
        cns_bin=cns_bin,
        home_dir=home_dir,
    )
    clean_path = build_clean_service_path(
        python_executable=cmd_prefix[0] if len(cmd_prefix) > 1 else python_executable,
        os_name=eff_os,
        home_dir=home_dir,
    )

    uid = os.getuid() if hasattr(os, "getuid") else 501
    rendered: list[dict[str, Any]] = []

    for svc in norm_services:
        svc_interval = eff_reflex_interval if svc == "reflex" else eff_interval
        sub_argv = _service_subcommand_argv(
            svc,
            port=port,
            host=eff_host,
            repos=eff_repos or None,
            writable=writable,
            mcp_port=mcp_port,
            mcp_profile=mcp_profile,
            interval_seconds=svc_interval,
            watcher_loop=watcher_loop,
        )
        full_argv = [*cmd_prefix, *sub_argv]
        logs_dir = _resolve_repo_local_dir(root) / "logs"

        if eff_os == "macos":
            fname, xml_content, meta = _render_macos_plist(
                root,
                svc,
                full_argv,
                clean_path=clean_path,
                interval_seconds=svc_interval,
                watcher_loop=watcher_loop,
            )
            dest = base_dir / fname
            label = MACOS_SERVICE_LABELS[svc]
            rendered.append(
                {
                    "service": svc,
                    "id": label,
                    "os": eff_os,
                    "filename": fname,
                    "dest_path": str(dest),
                    "content": xml_content,
                    "program_arguments": full_argv,
                    "extra_files": [],
                    "log_paths": {
                        "stdout": str(logs_dir / f"{svc}.out.log"),
                        "stderr": str(logs_dir / f"{svc}.err.log"),
                    },
                    "commands": {
                        "install": ["launchctl", "bootstrap", f"gui/{uid}", str(dest)],
                        "enable": ["launchctl", "enable", f"gui/{uid}/{label}"],
                        "status": ["launchctl", "print", f"gui/{uid}/{label}"],
                        "uninstall": ["launchctl", "bootout", f"gui/{uid}", str(dest)],
                    },
                    "metadata": meta,
                }
            )
        elif eff_os == "linux":
            svc_file, svc_txt, timer_file, timer_txt, meta = _render_linux_systemd(
                root,
                svc,
                full_argv,
                clean_path=clean_path,
                interval_seconds=svc_interval,
                watcher_loop=watcher_loop,
            )
            dest = base_dir / svc_file
            extra_files: list[dict[str, str]] = []
            enable_target = timer_file or svc_file
            if timer_file and timer_txt:
                extra_files.append(
                    {
                        "filename": timer_file,
                        "dest_path": str(base_dir / timer_file),
                        "content": timer_txt,
                    }
                )
            rendered.append(
                {
                    "service": svc,
                    "id": LINUX_UNIT_NAMES[svc],
                    "os": eff_os,
                    "filename": svc_file,
                    "dest_path": str(dest),
                    "content": svc_txt,
                    "program_arguments": full_argv,
                    "extra_files": extra_files,
                    "log_paths": {
                        "stdout": str(logs_dir / f"{svc}.out.log"),
                        "stderr": str(logs_dir / f"{svc}.err.log"),
                    },
                    "commands": {
                        "reload": ["systemctl", "--user", "daemon-reload"],
                        "enable": ["systemctl", "--user", "enable", "--now", enable_target],
                        "status": ["systemctl", "--user", "is-active", enable_target],
                        "uninstall": ["systemctl", "--user", "disable", "--now", enable_target],
                    },
                    "metadata": meta,
                }
            )
        else:
            fname, xml_txt, meta = _render_windows_task_xml(
                root,
                svc,
                full_argv,
                interval_seconds=svc_interval,
                watcher_loop=watcher_loop,
            )
            dest = base_dir / fname
            task_name = WINDOWS_TASK_NAMES[svc]
            rendered.append(
                {
                    "service": svc,
                    "id": task_name,
                    "os": eff_os,
                    "filename": fname,
                    "dest_path": str(dest),
                    "content": xml_txt,
                    "program_arguments": full_argv,
                    "extra_files": [],
                    "log_paths": {
                        "stdout": str(logs_dir / f"{svc}.out.log"),
                        "stderr": str(logs_dir / f"{svc}.err.log"),
                    },
                    "commands": {
                        "install": ["schtasks", "/Create", "/TN", f"SwarmCNS\\{task_name}", "/XML", str(dest), "/F"],
                        "status": ["schtasks", "/Query", "/TN", f"SwarmCNS\\{task_name}", "/FO", "LIST"],
                        "uninstall": ["schtasks", "/Delete", "/TN", f"SwarmCNS\\{task_name}", "/F"],
                    },
                    "metadata": meta,
                }
            )

    return {
        "ok": True,
        "cns_version": CNS_VERSION,
        "os_name": eff_os,
        "repo_root": str(root),
        "target_dir": str(base_dir),
        "zero_admin_elevation": True,
        "services": rendered,
        "count": len(rendered),
        "dashboard_host": eff_host,
        "dashboard_port": _validate_port(port, label="dashboard port") if "dashboard" in norm_services else port,
        "dashboard_writable": bool(writable),
        "dashboard_repos": eff_repos,
        "linger_guidance": (
            "On headless Linux servers, run `loginctl enable-linger $USER` so systemd user units "
            "continue running across logouts and reboots."
            if eff_os == "linux"
            else None
        ),
    }


render_service_spec = render_service_configs


def _can_invoke_host_service_tools(
    *,
    target_dir_overridden: bool,
    subprocess_runner: Callable[..., Any] | None,
    activate: bool,
) -> bool:
    """Ensure pytest and isolated directory tests NEVER mutate host OS services."""
    if not activate:
        return False
    if subprocess_runner is not None:
        return True
    if target_dir_overridden:
        return False
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    return True


def _run_os_cmd(
    argv: Sequence[str],
    *,
    subprocess_runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    runner = subprocess_runner or subprocess.run
    try:
        proc = runner(
            list(argv),
            capture_output=True,
            text=True,
            shell=False,
            timeout=15,
            check=False,
        )
        rc = int(getattr(proc, "returncode", 0))
        out = str(getattr(proc, "stdout", "") or "").strip()
        err = str(getattr(proc, "stderr", "") or "").strip()
        return {"ok": rc == 0, "argv": list(argv), "returncode": rc, "stdout": out, "stderr": err}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "argv": list(argv), "returncode": -1, "stdout": "", "stderr": str(exc)}


def _extract_existing_service_repo_root(dest_path: Path, eff_os: str) -> str | None:
    """Inspect an existing service config file to extract its configured ``CNS_REPO_ROOT`` or working dir."""
    try:
        raw_bytes = dest_path.read_bytes()
    except OSError:
        return None
    if eff_os == "macos":
        try:
            parsed = plistlib.loads(raw_bytes)
        except Exception:
            return None
        if not isinstance(parsed, dict):
            return None
        env_map = parsed.get("EnvironmentVariables")
        if isinstance(env_map, dict) and env_map.get("CNS_REPO_ROOT"):
            return str(env_map["CNS_REPO_ROOT"]).strip()
        if parsed.get("WorkingDirectory"):
            return str(parsed["WorkingDirectory"]).strip()
        return None
    if eff_os == "linux":
        text = raw_bytes.decode("utf-8", errors="replace")
        work_dir: str | None = None
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("Environment="):
                val = stripped[len("Environment="):].strip().strip('"')
                if val.startswith("CNS_REPO_ROOT="):
                    return val[len("CNS_REPO_ROOT="):].strip()
            elif stripped.startswith("WorkingDirectory="):
                work_dir = stripped[len("WorkingDirectory="):].strip().strip('"')
        return work_dir
    if eff_os == "windows":
        try:
            el = ET.fromstring(raw_bytes)
        except ET.ParseError:
            return None
        for node in el.iter():
            if node.tag.endswith("WorkingDirectory") and node.text and node.text.strip():
                return node.text.strip()
        return None
    return None


def install_services(
    repo_root: Path | str,
    *,
    os_name: str | None = None,
    services: Sequence[str] | str | None = None,
    target_dir: Path | str | None = None,
    home_dir: Path | str | None = None,
    dry_run: bool = False,
    overwrite: bool = True,
    activate: bool = True,
    subprocess_runner: Callable[..., Any] | None = None,
    port: int = 8765,
    host: str = "127.0.0.1",
    repos: Sequence[Path | str] | None = None,
    writable: bool = True,
    mcp_port: int = 8766,
    mcp_profile: str = "owner_readonly",
    interval_seconds: int = 60,
    reflex_interval_seconds: int | None = None,
    watcher_loop: bool = False,
    python_executable: str | None = None,
    epic_script: Path | str | None = None,
    cns_bin: str | None = None,
) -> dict[str, Any]:
    """Render and (unless ``dry_run=True``) install user-level OS background services."""
    rendered = render_service_configs(
        repo_root,
        os_name=os_name,
        services=services,
        target_dir=target_dir,
        home_dir=home_dir,
        port=port,
        host=host,
        repos=repos,
        writable=writable,
        mcp_port=mcp_port,
        mcp_profile=mcp_profile,
        interval_seconds=interval_seconds,
        reflex_interval_seconds=reflex_interval_seconds,
        watcher_loop=watcher_loop,
        python_executable=python_executable,
        epic_script=epic_script,
        cns_bin=cns_bin,
    )
    eff_os = rendered["os_name"]
    root = Path(rendered["repo_root"])
    dest_dir = Path(rendered["target_dir"])
    can_exec = _can_invoke_host_service_tools(
        target_dir_overridden=(target_dir is not None or home_dir is not None),
        subprocess_runner=subprocess_runner,
        activate=activate,
    )

    if dry_run:
        return {
            **rendered,
            "dry_run": True,
            "installed": False,
            "activated": False,
            "written_files": [],
            "command_results": [],
        }

    _assert_safe_dir_and_dest(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    local_dir = _resolve_repo_local_dir(root)
    logs_dir = local_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass

    written_files: list[str] = []
    cmd_results: list[dict[str, Any]] = []
    service_warnings: list[str] = []

    for item in rendered["services"]:
        dest_path = _assert_safe_dir_and_dest(dest_dir, item["filename"])
        if dest_path.exists() and not overwrite:
            raise ServiceManagerError(f"Service file already exists at {dest_path}; pass overwrite=True")
        if dest_path.is_file() and not dest_path.is_symlink() and item["service"] == "chain":
            prev_root = _extract_existing_service_repo_root(dest_path, eff_os)
            if prev_root and os.path.normpath(prev_root) != os.path.normpath(str(root)):
                warn_msg = (
                    f"Overwriting existing chain service {dest_path} that previously targeted "
                    f"CNS_REPO_ROOT={prev_root!r} with {str(root)!r}."
                )
                service_warnings.append(warn_msg)
                warnings.warn(warn_msg, UserWarning, stacklevel=2)
        atomic_write_text(dest_path, item["content"], encoding="utf-8", mode=0o644)
        written_files.append(str(dest_path))

        for extra in item.get("extra_files") or []:
            ex_dest = _assert_safe_dir_and_dest(dest_dir, extra["filename"])
            if ex_dest.exists() and not overwrite:
                raise ServiceManagerError(f"Service timer file already exists at {ex_dest}; pass overwrite=True")
            atomic_write_text(ex_dest, extra["content"], encoding="utf-8", mode=0o644)
            written_files.append(str(ex_dest))

        if can_exec:
            cmds = item["commands"]
            if eff_os == "macos":
                # Bootout any prior instance silently before bootstrap
                _run_os_cmd(cmds["uninstall"], subprocess_runner=subprocess_runner)
                cmd_results.append(_run_os_cmd(cmds["install"], subprocess_runner=subprocess_runner))
                cmd_results.append(_run_os_cmd(cmds["enable"], subprocess_runner=subprocess_runner))
            elif eff_os == "linux":
                cmd_results.append(_run_os_cmd(cmds["reload"], subprocess_runner=subprocess_runner))
                cmd_results.append(_run_os_cmd(cmds["enable"], subprocess_runner=subprocess_runner))
            else:
                cmd_results.append(_run_os_cmd(cmds["install"], subprocess_runner=subprocess_runner))

    return {
        **rendered,
        "dry_run": False,
        "installed": True,
        "activated": bool(can_exec),
        "written_files": written_files,
        "command_results": cmd_results,
        "warnings": service_warnings,
    }


def service_status(
    repo_root: Path | str,
    *,
    os_name: str | None = None,
    services: Sequence[str] | str | None = None,
    target_dir: Path | str | None = None,
    home_dir: Path | str | None = None,
    subprocess_runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Inspect installed service files and (outside pytest/isolated dirs) live OS service states."""
    rendered = render_service_configs(
        repo_root,
        os_name=os_name,
        services=services or VALID_SERVICES,
        target_dir=target_dir,
        home_dir=home_dir,
    )
    eff_os = rendered["os_name"]
    dest_dir = Path(rendered["target_dir"])
    can_query = _can_invoke_host_service_tools(
        target_dir_overridden=(target_dir is not None or home_dir is not None),
        subprocess_runner=subprocess_runner,
        activate=True,
    )

    statuses: list[dict[str, Any]] = []
    for item in rendered["services"]:
        dest_path = _assert_safe_dir_and_dest(dest_dir, item["filename"])
        installed_files = [str(dest_path)] if dest_path.is_file() else []
        for extra in item.get("extra_files") or []:
            ex_path = _assert_safe_dir_and_dest(dest_dir, extra["filename"])
            if ex_path.is_file():
                installed_files.append(str(ex_path))
        is_installed = dest_path.is_file()
        runtime_active: bool | None = None
        runtime_output = ""
        if can_query and is_installed:
            res = _run_os_cmd(item["commands"]["status"], subprocess_runner=subprocess_runner)
            runtime_active = res["ok"]
            runtime_output = res["stdout"] or res["stderr"]

        statuses.append(
            {
                "service": item["service"],
                "id": item["id"],
                "installed": is_installed,
                "installed_files": installed_files,
                "dest_path": str(dest_path),
                "runtime_active": runtime_active,
                "runtime_output": runtime_output[:500],
                "log_paths": item["log_paths"],
            }
        )

    linger_enabled: bool | None = None
    if eff_os == "linux" and can_query:
        user_name = os.environ.get("USER") or ""
        if user_name:
            l_res = _run_os_cmd(["loginctl", "show-user", user_name, "-p", "Linger"], subprocess_runner=subprocess_runner)
            if l_res["ok"]:
                linger_enabled = "Linger=yes" in l_res["stdout"]

    return {
        "ok": True,
        "os_name": eff_os,
        "repo_root": rendered["repo_root"],
        "target_dir": str(dest_dir),
        "installed_count": sum(1 for s in statuses if s["installed"]),
        "services": statuses,
        "linger_enabled": linger_enabled,
        "linger_guidance": rendered.get("linger_guidance"),
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def uninstall_services(
    repo_root: Path | str,
    *,
    os_name: str | None = None,
    services: Sequence[str] | str | None = None,
    target_dir: Path | str | None = None,
    home_dir: Path | str | None = None,
    dry_run: bool = False,
    subprocess_runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Unload and remove EOS-managed OS background service configs safely (never touches symlinks)."""
    rendered = render_service_configs(
        repo_root,
        os_name=os_name,
        services=services or VALID_SERVICES,
        target_dir=target_dir,
        home_dir=home_dir,
    )
    eff_os = rendered["os_name"]
    dest_dir = Path(rendered["target_dir"])
    home_overridden = False
    if home_dir is not None:
        try:
            home_overridden = Path(home_dir).expanduser().resolve() != Path.home().expanduser().resolve()
        except OSError:
            home_overridden = True
    can_exec = _can_invoke_host_service_tools(
        target_dir_overridden=(target_dir is not None or home_overridden),
        subprocess_runner=subprocess_runner,
        activate=True,
    )

    removed_files: list[str] = []
    cmd_results: list[dict[str, Any]] = []

    for item in rendered["services"]:
        dest_path = _assert_safe_dir_and_dest(dest_dir, item["filename"])
        targets = [dest_path]
        for extra in item.get("extra_files") or []:
            targets.append(_assert_safe_dir_and_dest(dest_dir, extra["filename"]))

        if dry_run:
            for t in targets:
                if t.is_file():
                    removed_files.append(str(t))
            continue

        if can_exec:
            cmd_results.append(_run_os_cmd(item["commands"]["uninstall"], subprocess_runner=subprocess_runner))

        for t in targets:
            if t.is_file() and not t.is_symlink():
                t.unlink()
                removed_files.append(str(t))

    if not dry_run and can_exec and eff_os == "linux" and removed_files:
        cmd_results.append(_run_os_cmd(["systemctl", "--user", "daemon-reload"], subprocess_runner=subprocess_runner))

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "os_name": eff_os,
        "repo_root": rendered["repo_root"],
        "target_dir": str(dest_dir),
        "removed_files": removed_files,
        "count": len(removed_files),
        "command_results": cmd_results,
    }


def is_service_installed(
    service: str = "dashboard",
    *,
    os_name: str | None = None,
    target_dir: Path | str | None = None,
    home_dir: Path | str | None = None,
) -> bool:
    """Read-only, symlink-safe check for whether an opt-in OS service file is installed."""
    svc = normalize_services((service,))[0]
    eff_os = detect_os_name(os_name)
    base_dir = Path(target_dir).expanduser() if target_dir is not None else _default_service_dir(eff_os, home_dir=home_dir)
    fname, _svc_id = _service_filename_and_id(svc, eff_os)
    try:
        dest = _assert_safe_dir_and_dest(base_dir, fname)
    except (ServiceSecurityError, ServiceValidationError, OSError):
        return False
    try:
        return dest.is_file() and not dest.is_symlink()
    except OSError:
        return False


def restart_services(
    repo_root: Path | str | None = None,
    services: Sequence[str] | str | None = ("dashboard",),
    *,
    os_name: str | None = None,
    target_dir: Path | str | None = None,
    home_dir: Path | str | None = None,
    dry_run: bool = False,
    subprocess_runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Gracefully restart already-installed user-level OS services (never installs missing daemons)."""
    if repo_root is not None:
        _resolve_repo_root(repo_root)
    eff_os = detect_os_name(os_name)
    norm_services = normalize_services(services, default=("dashboard",))
    base_dir = Path(target_dir).expanduser() if target_dir is not None else _default_service_dir(eff_os, home_dir=home_dir)
    if target_dir is not None or home_dir is not None or not dry_run:
        _assert_safe_dir_and_dest(base_dir)

    home_overridden = False
    if home_dir is not None:
        try:
            home_overridden = Path(home_dir).expanduser().resolve() != Path.home().expanduser().resolve()
        except OSError:
            home_overridden = True
    can_exec = _can_invoke_host_service_tools(
        target_dir_overridden=(target_dir is not None or home_overridden),
        subprocess_runner=subprocess_runner,
        activate=True,
    )
    uid = os.getuid() if hasattr(os, "getuid") else 501

    restarted: list[dict[str, Any]] = []
    planned: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    cmd_results: list[dict[str, Any]] = []

    for svc in norm_services:
        fname, svc_id = _service_filename_and_id(svc, eff_os)
        dest_path = _assert_safe_dir_and_dest(base_dir, fname)
        if not dest_path.is_file() or dest_path.is_symlink():
            skipped.append({"service": svc, "id": svc_id, "reason": "not_installed"})
            continue

        if eff_os == "macos":
            planned_cmds = [
                ["launchctl", "kickstart", "-k", f"gui/{uid}/{svc_id}"],
            ]
        elif eff_os == "linux":
            planned_cmds = [
                ["systemctl", "--user", "daemon-reload"],
                ["systemctl", "--user", "restart", f"{svc_id}.service"],
            ]
        else:
            tn = f"SwarmCNS\\{svc_id}"
            planned_cmds = [
                ["schtasks", "/End", "/TN", tn],
                ["schtasks", "/Run", "/TN", tn],
            ]

        if dry_run:
            planned.append({"service": svc, "id": svc_id, "dest_path": str(dest_path), "commands": planned_cmds})
            continue

        if not can_exec:
            reason = "host_mutation_blocked_under_pytest" if os.environ.get("PYTEST_CURRENT_TEST") else "isolated_target_dir"
            skipped.append({"service": svc, "id": svc_id, "dest_path": str(dest_path), "reason": reason})
            continue

        if eff_os == "macos":
            kick_res = _run_os_cmd(
                ["launchctl", "kickstart", "-k", f"gui/{uid}/{svc_id}"],
                subprocess_runner=subprocess_runner,
            )
            cmd_results.append(kick_res)
            if kick_res["ok"]:
                restarted.append({"service": svc, "id": svc_id, "dest_path": str(dest_path), "method": "kickstart"})
            else:
                bootout_res = _run_os_cmd(
                    ["launchctl", "bootout", f"gui/{uid}", str(dest_path)],
                    subprocess_runner=subprocess_runner,
                )
                cmd_results.append(bootout_res)
                boot_res = _run_os_cmd(
                    ["launchctl", "bootstrap", f"gui/{uid}", str(dest_path)],
                    subprocess_runner=subprocess_runner,
                )
                cmd_results.append(boot_res)
                if boot_res["ok"]:
                    restarted.append(
                        {"service": svc, "id": svc_id, "dest_path": str(dest_path), "method": "bootout+bootstrap"}
                    )
                else:
                    failed.append(
                        {
                            "service": svc,
                            "id": svc_id,
                            "dest_path": str(dest_path),
                            "error": boot_res["stderr"] or boot_res["stdout"] or kick_res["stderr"] or "launchctl restart failed",
                        }
                    )
        elif eff_os == "linux":
            reload_res = _run_os_cmd(
                ["systemctl", "--user", "daemon-reload"],
                subprocess_runner=subprocess_runner,
            )
            cmd_results.append(reload_res)
            rst_res = _run_os_cmd(
                ["systemctl", "--user", "restart", f"{svc_id}.service"],
                subprocess_runner=subprocess_runner,
            )
            cmd_results.append(rst_res)
            if rst_res["ok"]:
                restarted.append(
                    {"service": svc, "id": svc_id, "dest_path": str(dest_path), "method": "systemctl-restart"}
                )
            else:
                failed.append(
                    {
                        "service": svc,
                        "id": svc_id,
                        "dest_path": str(dest_path),
                        "error": rst_res["stderr"] or rst_res["stdout"] or reload_res["stderr"] or "systemctl restart failed",
                    }
                )
        else:
            tn = f"SwarmCNS\\{svc_id}"
            end_res = _run_os_cmd(["schtasks", "/End", "/TN", tn], subprocess_runner=subprocess_runner)
            cmd_results.append(end_res)
            run_res = _run_os_cmd(["schtasks", "/Run", "/TN", tn], subprocess_runner=subprocess_runner)
            cmd_results.append(run_res)
            if run_res["ok"]:
                restarted.append({"service": svc, "id": svc_id, "dest_path": str(dest_path), "method": "schtasks-run"})
            else:
                failed.append(
                    {
                        "service": svc,
                        "id": svc_id,
                        "dest_path": str(dest_path),
                        "error": run_res["stderr"] or run_res["stdout"] or "schtasks restart failed",
                    }
                )

    return {
        "ok": len(failed) == 0,
        "dry_run": bool(dry_run),
        "os_name": eff_os,
        "target_dir": str(base_dir),
        "activated": bool(can_exec and not dry_run),
        "restarted": restarted,
        "planned": planned,
        "skipped": skipped,
        "failed": failed,
        "command_results": cmd_results,
    }


def migrate_launchd_services(
    repo_root: Path | str,
    *,
    launch_agents_dir: Path | str | None = None,
    dry_run: bool = True,
    activate: bool = True,
    subprocess_runner: Callable[..., Any] | None = None,
    port: int = 8765,
    mcp_port: int = 8766,
    mcp_profile: str = "owner_readonly",
    interval_seconds: int = 60,
    watcher_loop: bool = False,
    with_tunnel: bool = False,
    tunnel_name: str = "swarmcns-tunnel",
    python_executable: str | None = None,
    epic_script: Path | str | None = None,
    cns_bin: str | None = None,
) -> dict[str, Any]:
    """Detect ``dev.epicos.*.plist`` LaunchAgents, boot them out cleanly, and install ``ai.swarmcns.*.plist`` equivalents.

    Dry-run by default; pass ``dry_run=False`` (``--apply`` on CLI) to execute.
    Idempotent: if no legacy ``dev.epicos.*.plist`` agents remain, performs zero mutations.
    """
    root = _resolve_repo_root(repo_root)
    if launch_agents_dir is not None:
        raw_la = Path(launch_agents_dir).expanduser()
    else:
        raw_la = Path.home() / "Library" / "LaunchAgents"
    _assert_safe_dir_and_dest(raw_la)
    la_dir = raw_la.resolve() if raw_la.exists() else raw_la

    legacy_agents: list[dict[str, Any]] = []
    mapped_services: list[str] = []
    include_tunnel = bool(with_tunnel)
    if la_dir.is_dir():
        for plist_path in sorted(la_dir.glob("dev.epicos.*.plist")):
            if plist_path.is_symlink():
                raise ServiceSecurityError(f"Refusing symlinked legacy LaunchAgent plist: {plist_path}")
            if not plist_path.is_file():
                continue
            label = plist_path.stem
            try:
                parsed = plistlib.loads(plist_path.read_bytes())
                if isinstance(parsed, dict) and isinstance(parsed.get("Label"), str) and parsed["Label"].strip():
                    label = parsed["Label"].strip()
            except Exception:
                parsed = {}
            svc = LEGACY_LAUNCHD_TO_SERVICE.get(label)
            if svc is None:
                stem_suffix = plist_path.stem[len("dev.epicos."):]
                svc = LEGACY_LAUNCHD_TO_SERVICE.get(f"dev.epicos.{stem_suffix}")
            target_label = (
                "ai.swarmcns.tunnel"
                if svc == "tunnel"
                else (MACOS_SERVICE_LABELS[svc] if svc in MACOS_SERVICE_LABELS else None)
            )
            legacy_agents.append(
                {
                    "legacy_label": label,
                    "legacy_path": str(plist_path),
                    "service": svc,
                    "target_label": target_label,
                    "target_path": str(la_dir / f"{target_label}.plist") if target_label else None,
                }
            )
            if svc == "tunnel":
                include_tunnel = True
            elif svc in VALID_SERVICES and svc not in mapped_services:
                mapped_services.append(svc)

    uid = os.getuid() if hasattr(os, "getuid") else 501
    can_exec = _can_invoke_host_service_tools(
        target_dir_overridden=(launch_agents_dir is not None),
        subprocess_runner=subprocess_runner,
        activate=activate,
    )

    booted_out: list[str] = []
    removed_legacy_files: list[str] = []
    installed_files: list[str] = []
    command_results: list[dict[str, Any]] = []

    if not dry_run and legacy_agents:
        for item in legacy_agents:
            leg_path = Path(item["legacy_path"])
            if can_exec and detect_os_name() == "macos":
                command_results.append(
                    _run_os_cmd(["launchctl", "bootout", f"gui/{uid}", str(leg_path)], subprocess_runner=subprocess_runner)
                )
                booted_out.append(item["legacy_label"])
            elif can_exec and subprocess_runner is not None:
                command_results.append(
                    _run_os_cmd(["launchctl", "bootout", f"gui/{uid}", str(leg_path)], subprocess_runner=subprocess_runner)
                )
                booted_out.append(item["legacy_label"])
            if leg_path.is_file() and not leg_path.is_symlink() and leg_path.name.startswith("dev.epicos."):
                leg_path.unlink()
                removed_legacy_files.append(str(leg_path))

        if mapped_services:
            ins_res = install_services(
                root,
                os_name="macos",
                services=mapped_services,
                target_dir=la_dir,
                dry_run=False,
                activate=activate,
                subprocess_runner=subprocess_runner,
                port=port,
                mcp_port=mcp_port,
                mcp_profile=mcp_profile,
                interval_seconds=interval_seconds,
                watcher_loop=watcher_loop,
                python_executable=python_executable,
                epic_script=epic_script,
                cns_bin=cns_bin,
            )
            installed_files.extend(ins_res.get("written_files") or [])
            command_results.extend(ins_res.get("command_results") or [])

        if include_tunnel:
            import cns_email_cos  # noqa: PLC0415

            tun_res = cns_email_cos.install_launchd_services(
                root,
                services=("tunnel",),
                launch_agents_dir=la_dir,
                dry_run=False,
                port=port,
                tunnel_name=tunnel_name,
                python_executable=python_executable,
                epic_script=epic_script,
            )
            for titem in tun_res.get("services") or []:
                if titem.get("written"):
                    installed_files.append(str(titem["path"]))
                    if can_exec:
                        command_results.append(
                            _run_os_cmd(
                                ["launchctl", "bootstrap", f"gui/{uid}", str(titem["path"])],
                                subprocess_runner=subprocess_runner,
                            )
                        )

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "applied": bool(not dry_run and legacy_agents),
        "already_migrated": len(legacy_agents) == 0,
        "launch_agents_dir": str(la_dir),
        "legacy_agents": legacy_agents,
        "mapped_services": mapped_services,
        "include_tunnel": include_tunnel if legacy_agents else False,
        "booted_out": booted_out,
        "removed_legacy_files": removed_legacy_files,
        "installed_files": installed_files,
        "command_results": command_results,
    }


def register_service_cli(
    subparsers: Any,
    *,
    common_parents: Sequence[Any] = (),
) -> Any:
    """Register ``cns service <render|install|status|uninstall|migrate-launchd|install-launchd>`` CLI subcommands."""
    svc_p = subparsers.add_parser(
        "service",
        parents=list(common_parents),
        help="render, install, inspect, or uninstall cross-platform user background services (macOS/Linux/Windows)",
    )
    svc_sub = svc_p.add_subparsers(dest="service_cmd", required=True)

    def _add_common_svc_args(parser: Any) -> None:
        parser.add_argument("--os", dest="os_name", default=None, choices=VALID_SERVICE_OSES, help="target OS (defaults to current host)")
        parser.add_argument(
            "--services",
            nargs="+",
            default=None,
            help=f"service(s) to manage ({', '.join(VALID_SERVICES)})",
        )
        parser.add_argument("--target-dir", dest="target_dir", type=Path, default=None, help="override OS user service directory")
        parser.add_argument("--port", type=int, default=8765, help="dashboard port (default: 8765)")
        parser.add_argument("--mcp-port", dest="mcp_port", type=int, default=8766, help="loopback MCP HTTP port (default: 8766)")
        parser.add_argument("--mcp-profile", dest="mcp_profile", default="owner_readonly", choices=VALID_MCP_HTTP_PROFILES, help="MCP HTTP profile (default: owner_readonly)")
        parser.add_argument("--interval", type=int, default=60, help="watcher/reflex interval in seconds (default: 60)")
        parser.add_argument("--watcher-loop", dest="watcher_loop", action="store_true", help="use persistent loop mode for watcher instead of periodic timer/interval")
        parser.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
        parser.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")

    p_ren = svc_sub.add_parser("render", help="preview generated OS service configs without writing files")
    _add_common_svc_args(p_ren)

    p_ins = svc_sub.add_parser("install", help="install opt-in user-level OS background services (zero admin elevation)")
    _add_common_svc_args(p_ins)
    p_ins.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview without writing files or activating services")
    p_ins.add_argument("--no-activate", dest="no_activate", action="store_true", help="write config files without invoking launchctl/systemctl/schtasks")

    p_st = svc_sub.add_parser("status", help="check installed EOS user background services and log paths")
    _add_common_svc_args(p_st)

    p_un = svc_sub.add_parser("uninstall", help="unload and remove EOS-managed user background service configs")
    _add_common_svc_args(p_un)
    p_un.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview removals without deleting service files")

    p_rst = svc_sub.add_parser("restart", help="restart already-installed user background services (no-op if not installed)")
    _add_common_svc_args(p_rst)
    p_rst.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview restart commands without executing")

    svc_la = svc_sub.add_parser("install-launchd", help="legacy alias: generate/install macOS ~/Library/LaunchAgents/ai.swarmcns.*.plist")
    svc_la.add_argument("--with-tunnel", dest="with_tunnel", action="store_true", help="also include ai.swarmcns.tunnel cloudflared plist")
    svc_la.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview generated plists without writing files")
    svc_la.add_argument("--launch-agents-dir", dest="launch_agents_dir", type=Path, default=None, help="override ~/Library/LaunchAgents directory")
    svc_la.add_argument("--port", type=int, default=8765, help="dashboard port (default: 8765)")
    svc_la.add_argument("--tunnel-name", dest="tunnel_name", default="swarmcns-tunnel", help="cloudflared tunnel name (default: swarmcns-tunnel)")
    svc_la.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
    svc_la.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")

    svc_mig = svc_sub.add_parser("migrate-launchd", help="boot out legacy dev.epicos.*.plist agents and install ai.swarmcns.*.plist equivalents (dry-run by default)")
    svc_mig.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview migration without modifying LaunchAgents (default)")
    svc_mig.add_argument("--apply", dest="apply", action="store_true", help="execute migration (bootout dev.epicos.* and install ai.swarmcns.*)")
    svc_mig.add_argument("--launch-agents-dir", dest="launch_agents_dir", type=Path, default=None, help="override ~/Library/LaunchAgents directory")
    svc_mig.add_argument("--no-activate", dest="no_activate", action="store_true", help="write plists without invoking launchctl")
    svc_mig.add_argument("--with-tunnel", dest="with_tunnel", action="store_true", help="also migrate/include ai.swarmcns.tunnel")
    svc_mig.add_argument("--port", type=int, default=8765, help="dashboard port (default: 8765)")
    svc_mig.add_argument("--mcp-port", dest="mcp_port", type=int, default=8766, help="loopback MCP HTTP port (default: 8766)")
    svc_mig.add_argument("--mcp-profile", dest="mcp_profile", default="owner_readonly", choices=VALID_MCP_HTTP_PROFILES, help="MCP HTTP profile (default: owner_readonly)")
    svc_mig.add_argument("--interval", type=int, default=60, help="watcher/reflex interval in seconds (default: 60)")
    svc_mig.add_argument("--watcher-loop", dest="watcher_loop", action="store_true", help="use persistent loop mode for watcher")
    svc_mig.add_argument("--tunnel-name", dest="tunnel_name", default="swarmcns-tunnel", help="cloudflared tunnel name (default: swarmcns-tunnel)")
    svc_mig.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
    svc_mig.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    return svc_p


def run_service_cli(args: argparse.Namespace, repo_root: Path | str) -> int:
    """Execute ``cns service ...`` CLI commands and print human or JSON output."""
    import json

    cmd = str(getattr(args, "service_cmd", "") or "")
    as_json = bool(getattr(args, "as_json", False))

    if cmd == "migrate-launchd":
        if getattr(args, "dry_run", False) and getattr(args, "apply", False):
            raise ServiceValidationError("Pass either --dry-run or --apply, not both")
        res = migrate_launchd_services(
            repo_root,
            launch_agents_dir=getattr(args, "launch_agents_dir", None),
            dry_run=not bool(getattr(args, "apply", False)),
            activate=not bool(getattr(args, "no_activate", False)),
            port=int(getattr(args, "port", 8765) or 8765),
            mcp_port=int(getattr(args, "mcp_port", 8766) or 8766),
            mcp_profile=str(getattr(args, "mcp_profile", "owner_readonly") or "owner_readonly"),
            interval_seconds=int(getattr(args, "interval", 60) or 60),
            watcher_loop=bool(getattr(args, "watcher_loop", False)),
            with_tunnel=bool(getattr(args, "with_tunnel", False)),
            tunnel_name=str(getattr(args, "tunnel_name", "swarmcns-tunnel") or "swarmcns-tunnel"),
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            if res.get("already_migrated"):
                print(f"service migrate-launchd{tag}: no legacy dev.epicos.*.plist agents found in {res['launch_agents_dir']}")
            else:
                print(f"service migrate-launchd{tag}: {len(res['legacy_agents'])} legacy agent(s) -> {res['launch_agents_dir']}")
                for item in res["legacy_agents"]:
                    print(f"  - {item['legacy_label']} -> {item['target_label'] or 'unmapped'}")
        return 0

    if cmd == "install-launchd":
        import cns_email_cos  # noqa: PLC0415

        svcs = ["dashboard", "email-watcher"]
        if getattr(args, "with_tunnel", False):
            svcs.append("tunnel")
        res = cns_email_cos.install_launchd_services(
            repo_root,
            services=tuple(svcs),
            launch_agents_dir=getattr(args, "launch_agents_dir", None),
            dry_run=bool(getattr(args, "dry_run", False)),
            port=int(getattr(args, "port", 8765) or 8765),
            tunnel_name=str(getattr(args, "tunnel_name", "swarmcns-tunnel") or "swarmcns-tunnel"),
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            print(f"install-launchd{tag}: {res['count']} service(s) -> {res['launch_agents_dir']}")
            for item in res["services"]:
                print(f"  - {item['label']} ({item['service']}): {item['path']}")
        return 0

    os_name = getattr(args, "os_name", None)
    services = getattr(args, "services", None)
    target_dir = getattr(args, "target_dir", None)
    port = int(getattr(args, "port", 8765) or 8765)
    mcp_port = int(getattr(args, "mcp_port", 8766) or 8766)
    mcp_profile = str(getattr(args, "mcp_profile", "owner_readonly") or "owner_readonly")
    interval = int(getattr(args, "interval", 60) or 60)
    watcher_loop = bool(getattr(args, "watcher_loop", False))

    if cmd == "render":
        res = render_service_configs(
            repo_root,
            os_name=os_name,
            services=services,
            target_dir=target_dir,
            port=port,
            mcp_port=mcp_port,
            mcp_profile=mcp_profile,
            interval_seconds=interval,
            watcher_loop=watcher_loop,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(f"service render ({res['os_name']}): {res['count']} config(s) -> {res['target_dir']}")
            for item in res["services"]:
                print(f"  - {item['service']} ({item['id']}): {item['dest_path']}")
                print(f"    cmd: {' '.join(shlex.quote(a) for a in item['program_arguments'])}")
        return 0

    if cmd == "install":
        res = install_services(
            repo_root,
            os_name=os_name,
            services=services,
            target_dir=target_dir,
            dry_run=bool(getattr(args, "dry_run", False)),
            activate=not bool(getattr(args, "no_activate", False)),
            port=port,
            mcp_port=mcp_port,
            mcp_profile=mcp_profile,
            interval_seconds=interval,
            watcher_loop=watcher_loop,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            print(f"service install{tag} ({res['os_name']}): {res['count']} service(s) -> {res['target_dir']}")
            for item in res["services"]:
                print(f"  - {item['service']} ({item['id']}): {item['dest_path']}")
            if res.get("linger_guidance"):
                print(f"  note: {res['linger_guidance']}")
        return 0

    if cmd == "status":
        res = service_status(
            repo_root,
            os_name=os_name,
            services=services,
            target_dir=target_dir,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(f"service status ({res['os_name']}): {res['installed_count']}/{len(res['services'])} installed in {res['target_dir']}")
            for item in res["services"]:
                state = "installed" if item["installed"] else "not-installed"
                if item["runtime_active"] is True:
                    state += ", active"
                elif item["runtime_active"] is False:
                    state += ", inactive"
                print(f"  - {item['service']} ({item['id']}): {state}")
        return 0

    if cmd == "uninstall":
        res = uninstall_services(
            repo_root,
            os_name=os_name,
            services=services,
            target_dir=target_dir,
            dry_run=bool(getattr(args, "dry_run", False)),
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            print(f"service uninstall{tag} ({res['os_name']}): removed {res['count']} file(s)")
        return 0

    if cmd == "restart":
        res = restart_services(
            repo_root,
            services=services or VALID_SERVICES,
            os_name=os_name,
            target_dir=target_dir,
            dry_run=bool(getattr(args, "dry_run", False)),
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            print(
                f"service restart{tag} ({res['os_name']}): "
                f"restarted={len(res['restarted'])} planned={len(res['planned'])} "
                f"skipped={len(res['skipped'])} failed={len(res['failed'])}"
            )
        return 0 if res.get("ok", True) else 1

    return 2


def register_site_service_subparser(site_subparsers: Any) -> Any:
    """Register ``cns site service <install|uninstall|status|restart>`` under ``cns site``.

    Coordinator wiring in ``framework/epic.py``:
      1) Parser setup (under ``si_sub``):
         ``import cns_service as _cns_site_svc_cli; _cns_site_svc_cli.register_site_service_subparser(si_sub)``
      2) Dispatch (under ``if args.cmd in ("site", "ui"):``):
         ``if args.site_cmd == "service": return _cns_site_svc_cli.cmd_site_service(args, repo_root=repo_root)``
    """
    svc_p = site_subparsers.add_parser(
        "service",
        help="opt-in always-on loopback Dashboard background service (launchd / systemd --user / Task Scheduler)",
    )
    svc_sub = svc_p.add_subparsers(dest="site_service_cmd", required=True)

    def _add_base(parser: Any) -> None:
        parser.add_argument("--os", dest="os_name", default=None, choices=VALID_SERVICE_OSES, help="target OS (defaults to current host)")
        parser.add_argument("--target-dir", dest="target_dir", type=Path, default=None, help="override OS user service directory")
        parser.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
        parser.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
        parser.set_defaults(streams_config=None)

    p_ins = svc_sub.add_parser("install", help="install opt-in always-on loopback Dashboard service")
    _add_base(p_ins)
    p_ins.add_argument("--port", type=int, default=8765, help="loopback dashboard port (default: 8765)")
    p_ins.add_argument("--repos", nargs="+", type=Path, default=None, help="multiple repository roots for Portfolio mode")
    p_ins.add_argument("--readonly", action="store_true", help="serve dashboard read-only (omits --writable)")
    p_ins.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview without writing files or activating service")
    p_ins.add_argument("--no-activate", dest="no_activate", action="store_true", help="write config file without invoking OS service manager")

    p_un = svc_sub.add_parser("uninstall", help="unload and remove the Dashboard background service")
    _add_base(p_un)
    p_un.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview removal without deleting service file")

    p_st = svc_sub.add_parser("status", help="inspect Dashboard background service installation and runtime state")
    _add_base(p_st)

    p_rst = svc_sub.add_parser("restart", help="gracefully restart an already-installed Dashboard background service")
    _add_base(p_rst)
    p_rst.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview restart command without executing")
    return svc_p


register_site_service_subcommand = register_site_service_subparser


def cmd_site_service(
    args: argparse.Namespace,
    *,
    repo_root: Path,
    subprocess_runner: Callable[..., Any] | None = None,
) -> int:
    """Execute ``cns site service <install|uninstall|status|restart>``."""
    import json

    cmd = str(getattr(args, "site_service_cmd", "") or "")
    as_json = bool(getattr(args, "as_json", False))
    os_name = getattr(args, "os_name", None)
    target_dir = getattr(args, "target_dir", None)
    repos = getattr(args, "repos", None)

    if getattr(args, "repo", None) is not None:
        eff_repo = Path(args.repo).expanduser().resolve()
    elif repos:
        eff_repo = Path(repos[0]).expanduser().resolve()
    else:
        eff_repo = Path(repo_root).expanduser().resolve()

    if cmd == "install":
        port = int(getattr(args, "port", 8765) or 8765)
        writable = not bool(getattr(args, "readonly", False))
        res = install_services(
            eff_repo,
            os_name=os_name,
            services=("dashboard",),
            target_dir=target_dir,
            dry_run=bool(getattr(args, "dry_run", False)),
            activate=not bool(getattr(args, "no_activate", False)),
            subprocess_runner=subprocess_runner,
            port=port,
            host="127.0.0.1",
            repos=repos,
            writable=writable,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            item = res["services"][0]
            mode = "writable" if writable else "readonly"
            scope = f"portfolio ({len(res['dashboard_repos'])} repos)" if res.get("dashboard_repos") else "single-repo"
            print(f"site service install{tag} ({res['os_name']}): {item['id']} -> {item['dest_path']}")
            print(f"  url: http://127.0.0.1:{res['dashboard_port']}/ ({mode}, {scope}, --no-open)")
            if res.get("linger_guidance"):
                print(f"  note: {res['linger_guidance']}")
        return 0

    if cmd == "uninstall":
        res = uninstall_services(
            eff_repo,
            os_name=os_name,
            services=("dashboard",),
            target_dir=target_dir,
            dry_run=bool(getattr(args, "dry_run", False)),
            subprocess_runner=subprocess_runner,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            print(f"site service uninstall{tag} ({res['os_name']}): removed {res['count']} file(s)")
        return 0

    if cmd == "status":
        res = service_status(
            eff_repo,
            os_name=os_name,
            services=("dashboard",),
            target_dir=target_dir,
            subprocess_runner=subprocess_runner,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            item = res["services"][0]
            state = "installed" if item["installed"] else "not-installed"
            if item["runtime_active"] is True:
                state += ", active"
            elif item["runtime_active"] is False:
                state += ", inactive"
            print(f"site service status ({res['os_name']}): {item['id']} -> {state} ({item['dest_path']})")
        return 0

    if cmd == "restart":
        res = restart_services(
            eff_repo,
            services=("dashboard",),
            os_name=os_name,
            target_dir=target_dir,
            dry_run=bool(getattr(args, "dry_run", False)),
            subprocess_runner=subprocess_runner,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            tag = " (dry-run)" if res.get("dry_run") else ""
            if res.get("restarted"):
                m = res["restarted"][0]
                print(f"site service restart{tag} ({res['os_name']}): restarted {m['id']} via {m['method']}")
            elif res.get("planned"):
                m = res["planned"][0]
                print(f"site service restart{tag} ({res['os_name']}): would restart {m['id']} ({m['dest_path']})")
            elif res.get("failed"):
                m = res["failed"][0]
                print(f"site service restart{tag} ({res['os_name']}): failed to restart {m['id']}: {m['error']}")
            else:
                reason = (res.get("skipped") or [{}])[0].get("reason", "not_installed")
                print(f"site service restart{tag} ({res['os_name']}): skipped ({reason})")
        return 0 if res.get("ok", True) else 1

    return 2


__all__ = [
    "DEFAULT_ONBOARD_SERVICES",
    "LEGACY_LAUNCHD_TO_SERVICE",
    "LINUX_UNIT_NAMES",
    "LONG_RUNNING_SERVICES",
    "LOOPBACK_HOSTS",
    "MACOS_SERVICE_LABELS",
    "PERIODIC_SERVICES",
    "SERVICE_ALIASES",
    "SERVICE_DESCRIPTIONS",
    "ServiceManagerError",
    "ServiceSecurityError",
    "ServiceValidationError",
    "VALID_MCP_HTTP_PROFILES",
    "VALID_SERVICES",
    "VALID_SERVICE_OSES",
    "WINDOWS_TASK_NAMES",
    "build_clean_service_path",
    "cmd_site_service",
    "detect_os_name",
    "install_services",
    "is_service_installed",
    "migrate_launchd_services",
    "normalize_services",
    "register_service_cli",
    "register_site_service_subcommand",
    "register_site_service_subparser",
    "render_service_configs",
    "render_service_spec",
    "restart_services",
    "run_service_cli",
    "service_status",
    "uninstall_services",
]
