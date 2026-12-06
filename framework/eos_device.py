"""Pure-stdlib Device Capacity Profile and card resource pre-claim guard for EOS.

Detects local hardware capacity (CPU cores, RAM, free disk space, best-effort
GPU, and optional Docker availability) using only the Python standard library
and persists it to ``~/.eos/device_profile.json`` (mode ``0o600``) with a 24h
TTL cache and optional gitignored per-repo overrides at
``<repo_root>/.eos-local/device_profile.json``.

Solo-mode invariant: ``max_tier`` defaults to ``"unrestricted"`` and cards
without a ``resources:`` block fast-path with zero overhead.
"""

from __future__ import annotations

import inspect
import json
import math
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

VALID_RESOURCE_TIERS = ("light", "standard", "heavy", "gpu")
MAX_TIER_CHOICES = ("light", "standard", "heavy", "gpu", "unrestricted")
RESOURCE_SCHEMA_KEYS = {
    "tier",
    "min_ram_gb",
    "min_disk_gb",
    "min_cpu_cores",
    "gpu_required",
    "min_vram_gb",
    "docker_required",
    "estimated_minutes",
}

DEFAULT_TTL_SECONDS = 86400
_TIER_ORDER = {
    "light": 0,
    "standard": 1,
    "heavy": 2,
    "gpu": 3,
    "unrestricted": 4,
}


class CapacityExceededError(RuntimeError):
    """Raised when a card's ``resources:`` requirements exceed local device capacity."""

    def __init__(
        self,
        card_id: str,
        reasons: list[str],
        required: dict[str, Any] | None = None,
        profile: dict[str, Any] | None = None,
    ) -> None:
        self.card_id = card_id
        self.reasons = list(reasons)
        self.required = dict(required) if required is not None else {}
        self.profile = dict(profile) if profile is not None else {}
        detail = "; ".join(self.reasons) if self.reasons else "device capacity exceeded"
        message = (
            f"Card {card_id!r} exceeds local device capacity: {detail}. "
            "Pass --override-capacity to claim anyway, or update "
            "~/.eos/device_profile.json or .eos-local/device_profile.json."
        )
        super().__init__(message)


def global_profile_path() -> Path:
    """Return the user-global device profile path (``~/.eos/device_profile.json``)."""
    return Path.home() / ".eos" / "device_profile.json"


def local_profile_path(repo_root: Path | str) -> Path:
    """Return the gitignored per-repo override path (``.eos-local/device_profile.json``)."""
    return Path(repo_root) / ".eos-local" / "device_profile.json"


def _is_non_negative_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value)) and float(value) >= 0.0


def _is_non_negative_int(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, int):
        return False
    return value >= 0


def validate_card_resources(resources: Any) -> list[str]:
    """Validate an optional card ``resources:`` mapping and return error strings."""
    if resources is None:
        return []
    if not isinstance(resources, dict):
        return [f"resources must be a mapping, got {type(resources).__name__}"]

    errors: list[str] = []
    unknown = sorted(
        repr(k) for k in resources if not isinstance(k, str) or k not in RESOURCE_SCHEMA_KEYS
    )
    if unknown:
        errors.append(
            f"resources: unknown key(s) {', '.join(unknown)} "
            f"(allowed: {', '.join(sorted(RESOURCE_SCHEMA_KEYS))})"
        )

    if "tier" in resources and resources["tier"] is not None:
        tier = resources["tier"]
        if not isinstance(tier, str) or tier not in VALID_RESOURCE_TIERS:
            errors.append(
                f"resources.tier {tier!r} must be one of {', '.join(VALID_RESOURCE_TIERS)}"
            )

    for key in ("min_ram_gb", "min_disk_gb", "min_vram_gb", "estimated_minutes"):
        if key in resources and resources[key] is not None:
            val = resources[key]
            if not _is_non_negative_number(val):
                errors.append(
                    f"resources.{key} must be a non-negative number, got {val!r}"
                )

    if "min_cpu_cores" in resources and resources["min_cpu_cores"] is not None:
        cores = resources["min_cpu_cores"]
        if not _is_non_negative_int(cores):
            errors.append(
                f"resources.min_cpu_cores must be a non-negative integer, got {cores!r}"
            )

    for key in ("gpu_required", "docker_required"):
        if key in resources and resources[key] is not None:
            flag = resources[key]
            if not isinstance(flag, bool):
                errors.append(
                    f"resources.{key} must be a boolean (true/false), got {flag!r}"
                )

    return errors


def _detect_ram_gb() -> float | None:
    """Detect total physical RAM in GiB using stdlib / OS primitives."""
    try:
        if sys.platform == "darwin":
            proc = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                mem_bytes = int(proc.stdout.strip())
                if mem_bytes > 0:
                    return round(mem_bytes / (1024 ** 3), 2)
            return None
        if sys.platform.startswith("linux") and hasattr(os, "sysconf"):
            page_size = os.sysconf("SC_PAGE_SIZE")
            phys_pages = os.sysconf("SC_PHYS_PAGES")
            if isinstance(page_size, int) and isinstance(phys_pages, int) and page_size > 0 and phys_pages > 0:
                return round((page_size * phys_pages) / (1024 ** 3), 2)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        return None
    return None


def _detect_disk_free_gb(repo_root: Path | None = None) -> float | None:
    """Detect free disk space in GiB for ``repo_root`` or ``Path.home()``."""
    target = Path(repo_root) if repo_root is not None else Path.home()
    candidates = [target, *target.parents, Path.home()]
    for candidate in candidates:
        try:
            if candidate.exists():
                usage = shutil.disk_usage(str(candidate))
                return round(usage.free / (1024 ** 3), 2)
        except OSError:
            continue
    return None


def _parse_vram_gb_from_text(text: str) -> float | None:
    """Parse VRAM size from ``system_profiler`` lines like 'VRAM (Total): 16 GB'."""
    for raw_line in text.splitlines():
        lower = raw_line.lower()
        if "vram" not in lower or ":" not in raw_line:
            continue
        _, rhs = raw_line.split(":", 1)
        parts = rhs.strip().split()
        if not parts:
            continue
        try:
            amount = float(parts[0])
        except ValueError:
            continue
        unit = parts[1].upper() if len(parts) > 1 else "MB"
        if unit.startswith("G"):
            return round(amount, 2)
        if unit.startswith("M"):
            return round(amount / 1024.0, 2)
    return None


def _detect_gpu() -> dict[str, Any]:
    """Best-effort GPU detection returning ``{available, name, vram_gb}``."""
    unavailable: dict[str, Any] = {"available": False, "name": None, "vram_gb": None}
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
            if lines:
                names: list[str] = []
                vrams: list[float] = []
                for line in lines:
                    parts = [p.strip() for p in line.split(",", 1)]
                    if parts[0]:
                        names.append(parts[0])
                    if len(parts) > 1 and parts[1]:
                        try:
                            mib = float(parts[1])
                            if math.isfinite(mib) and mib >= 0:
                                vrams.append(round(mib / 1024.0, 2))
                        except ValueError:
                            pass
                name = names[0] if names else None
                if len(names) > 1 and name is not None:
                    name = f"{name} (x{len(names)})"
                vram_gb = max(vrams) if vrams else None
                return {"available": True, "name": name, "vram_gb": vram_gb}
    except (OSError, subprocess.SubprocessError):
        pass

    if sys.platform == "darwin":
        brand: str | None = None
        try:
            brand_proc = subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if brand_proc.returncode == 0 and brand_proc.stdout.strip():
                brand = brand_proc.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            brand = None

        chipset: str | None = None
        vram_gb: float | None = None
        has_metal_gpu = False
        try:
            sp_proc = subprocess.run(
                ["system_profiler", "SPDisplaysDataType"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if sp_proc.returncode == 0 and sp_proc.stdout.strip():
                sp_out = sp_proc.stdout
                for line in sp_out.splitlines():
                    stripped = line.strip()
                    if stripped.startswith("Chipset Model:"):
                        val = stripped.split(":", 1)[1].strip()
                        if val:
                            chipset = val
                            has_metal_gpu = True
                    elif stripped == "Type: GPU":
                        has_metal_gpu = True
                vram_gb = _parse_vram_gb_from_text(sp_out)
        except (OSError, subprocess.SubprocessError):
            pass

        if brand and "apple" in brand.lower():
            return {
                "available": True,
                "name": chipset or brand,
                "vram_gb": vram_gb,
            }
        if has_metal_gpu and chipset:
            return {
                "available": True,
                "name": chipset,
                "vram_gb": vram_gb,
            }

    return unavailable


def _detect_docker_available() -> bool:
    """Probe Docker daemon availability with a strict 1-second timeout."""
    try:
        proc = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=1,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _detect_hostname() -> str:
    try:
        return socket.gethostname() or "unknown"
    except OSError:
        return "unknown"


def _detect_platform() -> str:
    """Return OS platform string without spawning ``uname -p`` subprocesses."""
    try:
        sys_name = platform.system()
        rel = platform.release()
        mach = platform.machine()
        parts = [p for p in (sys_name, rel, mach) if p]
        return "-".join(parts) if parts else sys.platform
    except OSError:
        return sys.platform


def detect_device_profile(
    repo_root: Path | None = None,
    *,
    check_docker: bool = True,
    check_gpu: bool = True,
) -> dict[str, Any]:
    """Detect local hardware and runtime capacity using pure Python stdlib."""
    now_epoch = time.time()
    detected_at = (
        datetime.fromtimestamp(now_epoch, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    gpu_info = (
        _detect_gpu()
        if check_gpu
        else {"available": False, "name": None, "vram_gb": None}
    )
    docker_available: bool | None = (
        _detect_docker_available() if check_docker else None
    )
    return {
        "cpu_cores": os.cpu_count() or 1,
        "ram_gb": _detect_ram_gb(),
        "disk_free_gb": _detect_disk_free_gb(repo_root),
        "gpu": gpu_info,
        "docker_available": docker_available,
        "max_tier": "unrestricted",
        "detected_at": detected_at,
        "detected_epoch": now_epoch,
        "hostname": _detect_hostname(),
        "platform": _detect_platform(),
    }


def save_device_profile(profile: dict[str, Any], path: Path | None = None) -> Path:
    """Persist ``profile`` atomically with ``0o600`` permissions."""
    target = Path(path) if path is not None else global_profile_path()
    payload = json.dumps(profile, indent=2, sort_keys=True) + "\n"
    write_kwargs: dict[str, Any] = {}
    if "mode" in inspect.signature(atomic_write_text).parameters:
        write_kwargs["mode"] = 0o600
    atomic_write_text(target, payload, **write_kwargs)
    if "mode" not in write_kwargs:
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
    return target


def _read_json_dict(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def _profile_timestamp(profile: dict[str, Any], path: Path) -> float | None:
    epoch = profile.get("detected_epoch")
    if not isinstance(epoch, bool) and isinstance(epoch, (int, float)) and math.isfinite(float(epoch)):
        return float(epoch)
    detected_at = profile.get("detected_at")
    if isinstance(detected_at, str) and detected_at.strip():
        raw = detected_at.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            pass
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def _is_cache_fresh(profile: dict[str, Any], path: Path, ttl_seconds: int) -> bool:
    if ttl_seconds <= 0:
        return False
    ts = _profile_timestamp(profile, path)
    if ts is None:
        return False
    age = time.time() - ts
    if age < -300.0:
        return False
    return age < float(ttl_seconds)


def _merge_profiles(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, val in override.items():
        if key == "gpu" and isinstance(val, dict) and isinstance(merged.get("gpu"), dict):
            merged["gpu"] = {**merged["gpu"], **val}
        else:
            merged[key] = val
    if "max_tier" not in merged or merged["max_tier"] is None:
        merged["max_tier"] = "unrestricted"
    return merged


def load_detected_device_profile(
    repo_root: Path | None = None,
    *,
    allow_detect: bool = False,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    """Load the auto-detected global device profile without per-repo local overrides."""
    gpath = global_profile_path()
    cached = _read_json_dict(gpath)
    fresh = cached is not None and _is_cache_fresh(cached, gpath, ttl_seconds)

    if fresh and cached is not None:
        base = dict(cached)
    elif allow_detect:
        base = detect_device_profile(repo_root, check_docker=True)
        save_device_profile(base, gpath)
    elif cached is not None:
        base = dict(cached)
    else:
        base = detect_device_profile(repo_root, check_docker=False, check_gpu=False)

    if "max_tier" not in base or base["max_tier"] is None:
        base["max_tier"] = "unrestricted"
    return base


def load_local_device_overrides(repo_root: Path | str) -> dict[str, Any]:
    """Read gitignored per-repo capacity overrides from ``.eos-local/device_profile.json``."""
    data = _read_json_dict(local_profile_path(repo_root))
    return dict(data) if data else {}


def save_local_device_overrides(
    repo_root: Path | str,
    overrides: dict[str, Any] | None = None,
    *,
    reset: bool = False,
) -> dict[str, Any]:
    """Validate and atomically persist per-repo capacity caps to ``.eos-local/device_profile.json``.

    When ``reset=True``, writes an empty mapping ``{}`` (mode ``0o600``) so the
    effective profile reverts to auto-detected hardware without deleting files.
    """
    lpath = local_profile_path(repo_root)
    if reset:
        save_device_profile({}, lpath)
        return {}
    if not isinstance(overrides, dict):
        raise ValueError("Device capacity payload must be a JSON object.")

    clean: dict[str, Any] = {}

    if "cpu_cores" in overrides and overrides["cpu_cores"] is not None and str(overrides["cpu_cores"]).strip() != "":
        raw_cores = overrides["cpu_cores"]
        if isinstance(raw_cores, bool):
            raise ValueError("cpu_cores must be a positive integer.")
        try:
            cores_f = float(raw_cores)
            cores = int(cores_f)
        except (TypeError, ValueError) as exc:
            raise ValueError("cpu_cores must be a positive integer.") from exc
        if not math.isfinite(cores_f) or cores_f != float(cores) or cores < 1:
            raise ValueError("cpu_cores must be a positive integer (>= 1).")
        clean["cpu_cores"] = cores

    if "ram_gb" in overrides and overrides["ram_gb"] is not None and str(overrides["ram_gb"]).strip() != "":
        raw_ram = overrides["ram_gb"]
        if isinstance(raw_ram, bool):
            raise ValueError("ram_gb must be a positive number.")
        try:
            ram_val = float(raw_ram)
        except (TypeError, ValueError) as exc:
            raise ValueError("ram_gb must be a positive number.") from exc
        if not math.isfinite(ram_val) or ram_val <= 0.0:
            raise ValueError("ram_gb must be greater than 0.")
        clean["ram_gb"] = round(ram_val, 2)

    if "disk_free_gb" in overrides and overrides["disk_free_gb"] is not None and str(overrides["disk_free_gb"]).strip() != "":
        raw_disk = overrides["disk_free_gb"]
        if isinstance(raw_disk, bool):
            raise ValueError("disk_free_gb must be a non-negative number.")
        try:
            disk_val = float(raw_disk)
        except (TypeError, ValueError) as exc:
            raise ValueError("disk_free_gb must be a non-negative number.") from exc
        if not math.isfinite(disk_val) or disk_val < 0.0:
            raise ValueError("disk_free_gb must be >= 0.")
        clean["disk_free_gb"] = round(disk_val, 2)

    if "max_tier" in overrides and overrides["max_tier"] is not None and str(overrides["max_tier"]).strip() != "":
        tier = str(overrides["max_tier"]).strip().lower()
        if tier not in MAX_TIER_CHOICES:
            raise ValueError(
                f"max_tier {tier!r} must be one of {', '.join(MAX_TIER_CHOICES)}"
            )
        clean["max_tier"] = tier

    if "allow_gpu" in overrides and overrides["allow_gpu"] is not None:
        if not isinstance(overrides["allow_gpu"], bool):
            raise ValueError("allow_gpu must be a boolean.")
        clean["gpu"] = {"available": overrides["allow_gpu"]}
    elif "gpu" in overrides and isinstance(overrides["gpu"], dict) and "available" in overrides["gpu"]:
        if not isinstance(overrides["gpu"]["available"], bool):
            raise ValueError("gpu.available must be a boolean.")
        clean["gpu"] = {"available": overrides["gpu"]["available"]}

    if "allow_docker" in overrides and overrides["allow_docker"] is not None:
        if not isinstance(overrides["allow_docker"], bool):
            raise ValueError("allow_docker must be a boolean.")
        clean["docker_available"] = overrides["allow_docker"]
    elif "docker_available" in overrides and overrides["docker_available"] is not None:
        if not isinstance(overrides["docker_available"], bool):
            raise ValueError("docker_available must be a boolean.")
        clean["docker_available"] = overrides["docker_available"]

    save_device_profile(clean, lpath)
    return clean


def load_effective_device_profile(
    repo_root: Path | None = None,
    *,
    allow_detect: bool = False,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    """Load global cached profile + optional ``.eos-local/device_profile.json`` overlay.

    Never invokes a ``docker`` subprocess when the cache is valid or when
    ``allow_detect=False``.
    """
    base = load_detected_device_profile(
        repo_root,
        allow_detect=allow_detect,
        ttl_seconds=ttl_seconds,
    )
    if repo_root is not None:
        local_override = _read_json_dict(local_profile_path(repo_root))
        if local_override:
            base = _merge_profiles(base, local_override)

    return base


def check_card_capacity(
    resources: dict[str, Any] | None,
    profile: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Check whether ``profile`` satisfies a card's ``resources:`` requirements."""
    if not resources:
        return (True, [])
    if not isinstance(resources, dict):
        return (False, [f"resources must be a mapping, got {type(resources).__name__}"])

    reasons: list[str] = []

    req_tier = resources.get("tier")
    max_tier = profile.get("max_tier") or "unrestricted"
    if req_tier is not None:
        if not isinstance(req_tier, str) or req_tier not in VALID_RESOURCE_TIERS:
            reasons.append(
                f"unknown required tier {req_tier!r} (valid: {', '.join(VALID_RESOURCE_TIERS)})"
            )
        elif max_tier != "unrestricted":
            if not isinstance(max_tier, str) or max_tier not in MAX_TIER_CHOICES:
                reasons.append(f"invalid device profile max_tier {max_tier!r}")
            elif _TIER_ORDER[req_tier] > _TIER_ORDER[max_tier]:
                reasons.append(
                    f"requires tier {req_tier!r}, but device max_tier is {max_tier!r}"
                )

    req_ram = resources.get("min_ram_gb")
    avail_ram = profile.get("ram_gb")
    if (
        req_ram is not None
        and _is_non_negative_number(req_ram)
        and avail_ram is not None
        and _is_non_negative_number(avail_ram)
        and float(avail_ram) < float(req_ram)
    ):
        reasons.append(
            f"requires >= {req_ram} GB RAM, device has {avail_ram} GB"
        )

    req_disk = resources.get("min_disk_gb")
    avail_disk = profile.get("disk_free_gb")
    if (
        req_disk is not None
        and _is_non_negative_number(req_disk)
        and avail_disk is not None
        and _is_non_negative_number(avail_disk)
        and float(avail_disk) < float(req_disk)
    ):
        reasons.append(
            f"requires >= {req_disk} GB free disk, device has {avail_disk} GB"
        )

    req_cores = resources.get("min_cpu_cores")
    avail_cores = profile.get("cpu_cores")
    if (
        req_cores is not None
        and _is_non_negative_int(req_cores)
        and avail_cores is not None
        and _is_non_negative_int(avail_cores)
        and int(avail_cores) < int(req_cores)
    ):
        reasons.append(
            f"requires >= {req_cores} CPU cores, device has {avail_cores}"
        )

    gpu_info = profile.get("gpu") if isinstance(profile.get("gpu"), dict) else {}
    gpu_available = bool(gpu_info.get("available"))

    if resources.get("gpu_required") is True and not gpu_available:
        reasons.append("requires a GPU, but no GPU is available on this device")

    req_vram = resources.get("min_vram_gb")
    if req_vram is not None and _is_non_negative_number(req_vram) and float(req_vram) > 0.0:
        avail_vram = gpu_info.get("vram_gb")
        if not gpu_available:
            reasons.append(
                f"requires >= {req_vram} GB VRAM, but no GPU is available on this device"
            )
        elif (
            avail_vram is not None
            and _is_non_negative_number(avail_vram)
            and float(avail_vram) < float(req_vram)
        ):
            reasons.append(
                f"requires >= {req_vram} GB VRAM, device GPU has {avail_vram} GB"
            )
        elif (
            avail_vram is None
            and avail_ram is not None
            and _is_non_negative_number(avail_ram)
            and float(avail_ram) < float(req_vram)
        ):
            reasons.append(
                f"requires >= {req_vram} GB VRAM, device memory is {avail_ram} GB"
            )

    if resources.get("docker_required") is True and profile.get("docker_available") is False:
        reasons.append("requires Docker, but Docker is not available on this device")

    return (len(reasons) == 0, reasons)


def format_device_profile(profile: dict[str, Any]) -> str:
    """Format a device capacity profile for human-readable CLI display."""
    hostname = profile.get("hostname") or "unknown"
    plat = profile.get("platform") or "unknown"
    cpu_cores = profile.get("cpu_cores")
    ram_gb = profile.get("ram_gb")
    disk_gb = profile.get("disk_free_gb")
    max_tier = profile.get("max_tier") or "unrestricted"
    detected_at = profile.get("detected_at") or "not detected"

    gpu_raw = profile.get("gpu") if isinstance(profile.get("gpu"), dict) else {}
    if gpu_raw.get("available"):
        gpu_name = gpu_raw.get("name") or "available"
        vram = gpu_raw.get("vram_gb")
        gpu_line = f"{gpu_name} ({vram} GB VRAM)" if vram is not None else f"{gpu_name}"
    else:
        gpu_line = "none"

    docker_val = profile.get("docker_available")
    if docker_val is True:
        docker_line = "available"
    elif docker_val is False:
        docker_line = "unavailable"
    else:
        docker_line = "not probed"

    lines = [
        f"Device Capacity Profile ({hostname} — {plat})",
        f"  max_tier:     {max_tier}",
        f"  cpu_cores:    {cpu_cores if cpu_cores is not None else 'unknown'}",
        f"  ram_gb:       {f'{ram_gb} GB' if ram_gb is not None else 'unknown'}",
        f"  disk_free_gb: {f'{disk_gb} GB' if disk_gb is not None else 'unknown'}",
        f"  gpu:          {gpu_line}",
        f"  docker:       {docker_line}",
        f"  detected_at:  {detected_at}",
    ]
    return "\n".join(lines)


__all__ = [
    "CapacityExceededError",
    "DEFAULT_TTL_SECONDS",
    "MAX_TIER_CHOICES",
    "RESOURCE_SCHEMA_KEYS",
    "VALID_RESOURCE_TIERS",
    "check_card_capacity",
    "detect_device_profile",
    "format_device_profile",
    "global_profile_path",
    "load_detected_device_profile",
    "load_effective_device_profile",
    "load_local_device_overrides",
    "local_profile_path",
    "save_device_profile",
    "save_local_device_overrides",
    "validate_card_resources",
]
