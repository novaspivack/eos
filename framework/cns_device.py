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
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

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
USAGE_LEDGER_RETENTION_SECONDS = 7 * 86400
ROLLING_USAGE_WINDOW_SECONDS = 86400
CONTRIBUTION_QUOTA_KEYS: tuple[str, ...] = (
    "max_concurrent_agents",
    "max_subagents_per_card",
    "max_cards_per_day",
    "max_daily_tokens",
    "max_daily_cost_usd",
    "max_tokens_per_card",
    "max_cost_usd_per_card",
    "max_wall_minutes_per_card",
)
VALID_BUDGET_ON_EXCEED: tuple[str, ...] = (
    "pause_and_escalate",
    "warn",
    "block",
)
CARD_BUDGET_SCHEMA_KEYS: set[str] = {
    "max_tokens",
    "max_cost_usd",
    "max_wall_minutes",
    "on_exceed",
}
CARD_BUDGET_WARN_RATIO: float = 0.80
VALID_COST_SOURCES: tuple[str, ...] = (
    "explicit",
    "user_pricing_table",
    "estimated_fallback",
    "prefix_fallback",
    "unattributed",
)
VALID_ATTEMPT_OUTCOMES: tuple[str, ...] = (
    "active",
    "verified_done",
    "rework_reclaim",
    "rework_verify_fail",
    "rework_rewind",
    "abandoned",
)
JOINER_DEFAULT_DEVICE_CAPS: dict[str, Any] = {
    "max_tier": "standard",
    "gpu": {"available": False},
    "docker_available": False,
    "max_concurrent_agents": 1,
    "max_subagents_per_card": 2,
    "max_cards_per_day": 5,
}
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


class QuotaExceededError(RuntimeError):
    """Raised when claiming a card would exceed local SETI@home contribution quotas."""

    def __init__(
        self,
        first: list[str] | str = "",
        second: list[str] | None = None,
        *,
        card_id: str = "",
        profile: dict[str, Any] | None = None,
        usage: dict[str, Any] | None = None,
    ) -> None:
        if second is not None:
            resolved_card_id = str(first or "").strip()
            resolved_reasons = list(second)
        elif isinstance(first, (list, tuple)):
            resolved_card_id = str(card_id or "").strip()
            resolved_reasons = [str(r) for r in first]
        else:
            resolved_card_id = str(card_id or "").strip()
            resolved_reasons = [str(first)] if first else []

        self.card_id = resolved_card_id
        self.reasons = resolved_reasons
        self.profile = dict(profile) if profile is not None else {}
        self.usage = dict(usage) if usage is not None else {}
        detail = "; ".join(self.reasons) if self.reasons else "local contribution quota exceeded"
        target = f" for card {self.card_id!r}" if self.card_id else ""
        message = (
            f"Local contribution quota exceeded{target}: {detail}. "
            "Pass --override-quota interactively (human override only), "
            "wait for the rolling 24h window to advance, or update "
            ".eos-local/device_profile.json."
        )
        super().__init__(message)


class CardBudgetExceededError(QuotaExceededError):
    """Raised when a card's accumulated tokens, USD cost, or wall time exceeds its budget."""

    def __init__(
        self,
        card_id: str,
        reasons: list[str],
        *,
        budget: dict[str, Any] | None = None,
        usage: dict[str, Any] | None = None,
        on_exceed: str = "pause_and_escalate",
        ratios: dict[str, Any] | None = None,
        profile: dict[str, Any] | None = None,
    ) -> None:
        self.card_id = str(card_id or "").strip()
        self.reasons = [str(r) for r in (reasons or [])]
        self.budget = dict(budget) if budget is not None else {}
        self.usage = dict(usage) if usage is not None else {}
        self.on_exceed = str(on_exceed or "pause_and_escalate")
        self.ratios = dict(ratios) if ratios is not None else {}
        self.profile = dict(profile) if profile is not None else {}
        detail = "; ".join(self.reasons) if self.reasons else "per-card budget exceeded"
        target = f" for card {self.card_id!r}" if self.card_id else ""
        message = (
            f"Per-card budget exceeded{target} (on_exceed={self.on_exceed}): {detail}. "
            "Adjust the card's budget: block or local per-card caps in .eos-local/device_profile.json, "
            "or pass --override-quota interactively (human override only)."
        )
        RuntimeError.__init__(self, message)


def _resolve_local_dir(repo_root: Path | str) -> Path:
    root = Path(repo_root).expanduser().resolve()
    cand_new = root / ".cns-local"
    if cand_new.exists() or cand_new.is_symlink():
        return cand_new
    cand_old = root / ".eos-local"
    if cand_old.exists() or cand_old.is_symlink():
        return cand_old
    return cand_new


def global_profile_path() -> Path:
    """Return the user-global device profile path (``~/.cns/device_profile.json`` or ``~/.eos/device_profile.json``)."""
    env_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    if env_home:
        return Path(env_home).expanduser() / "device_profile.json"
    cand_new = Path.home() / ".cns" / "device_profile.json"
    try:
        if cand_new.exists():
            return cand_new
    except OSError:
        pass
    cand_old = Path.home() / ".eos" / "device_profile.json"
    try:
        if cand_old.exists():
            return cand_old
    except OSError:
        pass
    return cand_new


def local_profile_path(repo_root: Path | str) -> Path:
    """Return the gitignored per-repo override path (``.cns-local/device_profile.json`` or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "device_profile.json"


def usage_ledger_path(repo_root: Path | str) -> Path:
    """Return the gitignored rolling 24h usage ledger path (``.cns-local/usage_ledger.json`` or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "usage_ledger.json"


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


def validate_card_budget(budget: Any) -> list[str]:
    """Validate an optional card ``budget:`` mapping and return error strings."""
    if budget is None:
        return []
    if not isinstance(budget, dict):
        return [f"budget must be a mapping, got {type(budget).__name__}"]

    errors: list[str] = []
    unknown = sorted(
        repr(k) for k in budget if not isinstance(k, str) or k not in CARD_BUDGET_SCHEMA_KEYS
    )
    if unknown:
        errors.append(
            f"budget: unknown key(s) {', '.join(unknown)} "
            f"(allowed: {', '.join(sorted(CARD_BUDGET_SCHEMA_KEYS))})"
        )

    if "max_tokens" in budget and budget["max_tokens"] is not None:
        val = budget["max_tokens"]
        if isinstance(val, bool) or not isinstance(val, int) or val < 1:
            errors.append(f"budget.max_tokens must be a positive integer (>= 1), got {val!r}")

    for key in ("max_cost_usd", "max_wall_minutes"):
        if key in budget and budget[key] is not None:
            val = budget[key]
            if (
                isinstance(val, bool)
                or not isinstance(val, (int, float))
                or not math.isfinite(float(val))
                or float(val) <= 0.0
            ):
                errors.append(f"budget.{key} must be a positive finite number (> 0), got {val!r}")

    if "on_exceed" in budget and budget["on_exceed"] is not None:
        oe = budget["on_exceed"]
        if not isinstance(oe, str) or oe.strip() not in VALID_BUDGET_ON_EXCEED:
            errors.append(
                f"budget.on_exceed {oe!r} must be one of {', '.join(VALID_BUDGET_ON_EXCEED)}"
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


def _ensure_quota_defaults(profile: dict[str, Any]) -> dict[str, Any]:
    for qk in CONTRIBUTION_QUOTA_KEYS:
        profile.setdefault(qk, None)
    return profile


def _merge_profiles(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, val in override.items():
        if key == "gpu" and isinstance(val, dict) and isinstance(merged.get("gpu"), dict):
            merged["gpu"] = {**merged["gpu"], **val}
        else:
            merged[key] = val
    if "max_tier" not in merged or merged["max_tier"] is None:
        merged["max_tier"] = "unrestricted"
    return _ensure_quota_defaults(merged)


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
    return _ensure_quota_defaults(base)


def load_local_device_overrides(repo_root: Path | str) -> dict[str, Any]:
    """Read gitignored per-repo capacity overrides from ``.eos-local/device_profile.json``."""
    data = _read_json_dict(local_profile_path(repo_root))
    return dict(data) if data else {}


def _parse_optional_positive_int(raw: Any, field_name: str) -> int | None:
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        return None
    if isinstance(raw, bool):
        raise ValueError(f"{field_name} must be a positive integer (>= 1).")
    if isinstance(raw, int):
        if raw < 1:
            raise ValueError(f"{field_name} must be a positive integer (>= 1).")
        return raw
    if isinstance(raw, float):
        if not math.isfinite(raw) or not raw.is_integer() or int(raw) < 1:
            raise ValueError(f"{field_name} must be a positive integer (>= 1).")
        return int(raw)
    if isinstance(raw, str):
        s = raw.strip()
        try:
            val = int(s)
        except ValueError:
            try:
                fval = float(s)
            except ValueError as exc:
                raise ValueError(f"{field_name} must be a positive integer (>= 1).") from exc
            if not math.isfinite(fval) or not fval.is_integer() or int(fval) < 1:
                raise ValueError(f"{field_name} must be a positive integer (>= 1).")
            return int(fval)
        if val < 1:
            raise ValueError(f"{field_name} must be a positive integer (>= 1).")
        return val
    raise ValueError(f"{field_name} must be a positive integer (>= 1).")


def _parse_optional_positive_float(raw: Any, field_name: str) -> float | None:
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        return None
    if isinstance(raw, bool):
        raise ValueError(f"{field_name} must be a positive finite number (> 0).")
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a positive finite number (> 0).") from exc
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{field_name} must be greater than 0.")
    return val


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

    for int_field in (
        "max_concurrent_agents",
        "max_subagents_per_card",
        "max_cards_per_day",
        "max_daily_tokens",
        "max_tokens_per_card",
    ):
        if int_field in overrides:
            parsed_int = _parse_optional_positive_int(overrides[int_field], int_field)
            if parsed_int is not None:
                clean[int_field] = parsed_int

    for float_field in (
        "max_daily_cost_usd",
        "max_cost_usd_per_card",
        "max_wall_minutes_per_card",
    ):
        if float_field in overrides:
            parsed_flt = _parse_optional_positive_float(overrides[float_field], float_field)
            if parsed_flt is not None:
                clean[float_field] = parsed_flt

    save_device_profile(clean, lpath)
    return clean


def apply_joiner_default_device_caps(repo_root: Path | str) -> dict[str, Any]:
    """Write conservative joiner device & quota caps if ``.eos-local/device_profile.json`` is absent or ``{}``."""
    lpath = local_profile_path(repo_root)
    if lpath.is_file():
        raw_text = lpath.read_text(encoding="utf-8", errors="replace").strip()
        if raw_text:
            existing = _read_json_dict(lpath)
            if existing is None:
                raise ValueError(f"Invalid JSON in {lpath}")
            if existing:
                return dict(existing)

    caps: dict[str, Any] = {
        "max_tier": "standard",
        "gpu": {"available": False},
        "docker_available": False,
        "max_concurrent_agents": 1,
        "max_subagents_per_card": 2,
        "max_cards_per_day": 5,
    }
    save_device_profile(caps, lpath)
    return caps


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

    return _ensure_quota_defaults(base)


def _write_ledger_atomically(path: Path, ledger: dict[str, Any]) -> None:
    payload = json.dumps(ledger, indent=2, sort_keys=True) + "\n"
    write_kwargs: dict[str, Any] = {}
    if "mode" in inspect.signature(atomic_write_text).parameters:
        write_kwargs["mode"] = 0o600
    atomic_write_text(path, payload, **write_kwargs)
    if "mode" not in write_kwargs:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def _event_epoch(event: dict[str, Any]) -> float | None:
    epoch = event.get("ts_epoch")
    if not isinstance(epoch, bool) and isinstance(epoch, (int, float)) and math.isfinite(float(epoch)):
        return float(epoch)
    ts = event.get("ts")
    if isinstance(ts, str) and ts.strip():
        raw = ts.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            return None
    return None


def load_usage_ledger(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.eos-local/usage_ledger.json`` (returns empty structure when absent)."""
    path = usage_ledger_path(repo_root)
    if not path.is_file():
        return {"version": 1, "events": []}
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        return {"version": 1, "events": []}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"Usage ledger {path} must be a JSON object, got {type(loaded).__name__}")
    events = loaded.get("events")
    if events is None:
        events = []
    elif not isinstance(events, list):
        raise ValueError(f"Usage ledger {path} 'events' field must be a JSON list")
    clean_events = [dict(ev) for ev in events if isinstance(ev, dict)]
    return {
        "version": int(loaded.get("version") or 1),
        "events": clean_events,
    }


@contextmanager
def _usage_ledger_lock(repo_root: Path | str) -> Iterator[None]:
    """Serialize read-modify-write updates on ``.eos-local/usage_ledger.json`` via POSIX flock."""
    lock_path = usage_ledger_path(repo_root).parent / "usage_ledger.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if fcntl is None:
        yield
        return
    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def reset_usage_ledger(repo_root: Path | str) -> dict[str, Any]:
    """Atomically reset ``.eos-local/usage_ledger.json`` to an empty ledger with ``0o600`` (no deletion)."""
    empty: dict[str, Any] = {"version": 1, "events": []}
    with _usage_ledger_lock(repo_root):
        _write_ledger_atomically(usage_ledger_path(repo_root), empty)
    return {"version": 1, "events": []}


def _archive_pruned_finops_events(
    repo_root: Path | str,
    pruned_events: list[dict[str, Any]],
) -> None:
    """Persist pruned rolling ledger events into ``.eos-local/finops_rollup.json``."""
    if not pruned_events:
        return
    try:
        import cns_finops as _eos_finops
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_finops as _eos_finops
    _eos_finops.archive_pruned_events(repo_root, pruned_events)


def _load_archived_finops_fingerprints(repo_root: Path | str) -> set[str]:
    """Return the set of archived ``source_fingerprint`` strings from ``finops_rollup.json``."""
    try:
        import cns_finops as _eos_finops
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_finops as _eos_finops
    return _eos_finops.load_archived_fingerprints(repo_root)


def _has_archived_finops_fingerprint(
    repo_root: Path | str,
    source_fingerprint: str,
) -> bool:
    """Return True if ``source_fingerprint`` was already archived in ``finops_rollup.json``."""
    if not source_fingerprint:
        return False
    return str(source_fingerprint).strip() in _load_archived_finops_fingerprints(repo_root)


def _validate_nonneg_int_arg(value: Any, field_name: str) -> int:
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer.")
    return int(value)


def _validate_nonneg_float_arg(value: Any, field_name: str) -> float:
    if value is None:
        return 0.0
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or float(value) < 0.0
    ):
        raise ValueError(f"{field_name} must be a non-negative finite number.")
    return float(value)


def _build_usage_event(
    *,
    kind: str = "claim",
    card_uid: str = "",
    tokens: int = 0,
    cost_usd: float | None = 0.0,
    actor: str = "",
    now_epoch: float | None = None,
    tool: str = "",
    model: str = "",
    model_family: str = "",
    runner: str = "",
    wall_seconds: float = 0.0,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read_tokens: int = 0,
    cost_source: str = "explicit",
    stage: str = "",
    session_id: str = "",
    claim_epoch: int = 0,
    attempt_outcome: str = "active",
    source_fingerprint: str = "",
    acus: float = 0.0,
    unpriced: bool = False,
) -> dict[str, Any]:
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
        raise ValueError("tokens must be a non-negative integer.")
    if cost_usd is not None and (
        isinstance(cost_usd, bool)
        or not isinstance(cost_usd, (int, float))
        or not math.isfinite(float(cost_usd))
        or float(cost_usd) < 0.0
    ):
        raise ValueError("cost_usd must be a non-negative finite number or None.")

    clean_wall_seconds = _validate_nonneg_float_arg(wall_seconds, "wall_seconds")
    clean_acus = _validate_nonneg_float_arg(acus, "acus")
    clean_input_tokens = _validate_nonneg_int_arg(input_tokens, "input_tokens")
    clean_output_tokens = _validate_nonneg_int_arg(output_tokens, "output_tokens")
    clean_cache_read_tokens = _validate_nonneg_int_arg(cache_read_tokens, "cache_read_tokens")
    clean_claim_epoch = _validate_nonneg_int_arg(claim_epoch, "claim_epoch")

    clean_cost_source = str(cost_source if cost_source is not None else "explicit").strip().lower() or "explicit"
    if clean_cost_source not in VALID_COST_SOURCES:
        raise ValueError(
            f"cost_source must be one of {', '.join(VALID_COST_SOURCES)}; got {cost_source!r}."
        )

    clean_attempt_outcome = str(attempt_outcome if attempt_outcome is not None else "active").strip().lower() or "active"
    if clean_attempt_outcome not in VALID_ATTEMPT_OUTCOMES:
        raise ValueError(
            f"attempt_outcome must be one of {', '.join(VALID_ATTEMPT_OUTCOMES)}; got {attempt_outcome!r}."
        )

    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
    if not math.isfinite(ref_epoch):
        raise ValueError("now_epoch must be finite.")

    clean_kind = str(kind or "claim").strip() or "claim"
    clean_fingerprint = str(source_fingerprint or "").strip()
    ts_iso = (
        datetime.fromtimestamp(ref_epoch, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    ev: dict[str, Any] = {
        "kind": clean_kind,
        "card_uid": str(card_uid or "").strip(),
        "tokens": int(tokens),
        "input_tokens": clean_input_tokens,
        "output_tokens": clean_output_tokens,
        "cache_read_tokens": clean_cache_read_tokens,
        "cost_usd": float(cost_usd) if cost_usd is not None else None,
        "cost_source": clean_cost_source,
        "actor": str(actor or "").strip(),
        "tool": str(tool or "").strip(),
        "model": str(model or "").strip(),
        "model_family": str(model_family or "").strip(),
        "runner": str(runner or "").strip(),
        "wall_seconds": clean_wall_seconds,
        "stage": str(stage or "").strip(),
        "session_id": str(session_id or "").strip(),
        "claim_epoch": clean_claim_epoch,
        "attempt_outcome": clean_attempt_outcome,
        "source_fingerprint": clean_fingerprint,
        "ts": ts_iso,
        "ts_epoch": ref_epoch,
    }
    if unpriced or cost_usd is None:
        ev["unpriced"] = True
    if clean_acus > 0.0:
        ev["acus"] = round(clean_acus, 6)
    return ev


def record_usage_event(
    repo_root: Path | str,
    *,
    kind: str = "claim",
    card_uid: str = "",
    tokens: int = 0,
    cost_usd: float | None = 0.0,
    actor: str = "",
    now_epoch: float | None = None,
    tool: str = "",
    model: str = "",
    model_family: str = "",
    runner: str = "",
    wall_seconds: float = 0.0,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read_tokens: int = 0,
    cost_source: str = "explicit",
    stage: str = "",
    session_id: str = "",
    claim_epoch: int = 0,
    attempt_outcome: str = "active",
    source_fingerprint: str = "",
    acus: float = 0.0,
    unpriced: bool = False,
) -> dict[str, Any]:
    """Append a usage event to ``.eos-local/usage_ledger.json`` (0600) and archive/prune events > 7 days old."""
    event = _build_usage_event(
        kind=kind,
        card_uid=card_uid,
        tokens=tokens,
        cost_usd=cost_usd,
        actor=actor,
        now_epoch=now_epoch,
        tool=tool,
        model=model,
        model_family=model_family,
        runner=runner,
        wall_seconds=wall_seconds,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read_tokens,
        cost_source=cost_source,
        stage=stage,
        session_id=session_id,
        claim_epoch=claim_epoch,
        attempt_outcome=attempt_outcome,
        source_fingerprint=source_fingerprint,
        acus=acus,
        unpriced=unpriced,
    )
    clean_fingerprint = str(event.get("source_fingerprint") or "").strip()
    ref_epoch = float(event["ts_epoch"])

    with _usage_ledger_lock(repo_root):
        ledger = load_usage_ledger(repo_root)
        existing_events = ledger.get("events") or []

        if clean_fingerprint:
            for existing in existing_events:
                if str(existing.get("source_fingerprint") or "").strip() == clean_fingerprint:
                    return dict(existing)
            if _has_archived_finops_fingerprint(repo_root, clean_fingerprint):
                return dict(event)

        retention_cutoff = ref_epoch - float(USAGE_LEDGER_RETENTION_SECONDS)
        kept: list[dict[str, Any]] = []
        pruned: list[dict[str, Any]] = []
        for ev in existing_events:
            ev_ts = _event_epoch(ev)
            if ev_ts is not None and ev_ts >= retention_cutoff:
                kept.append(ev)
            else:
                pruned.append(ev)

        if pruned:
            _archive_pruned_finops_events(repo_root, pruned)

        kept.append(event)

        _write_ledger_atomically(
            usage_ledger_path(repo_root),
            {"version": int(ledger.get("version") or 1), "events": kept},
        )
    return event


def record_usage_events_batch(
    repo_root: Path | str,
    event_specs: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    *,
    now_epoch: float | None = None,
) -> list[dict[str, Any]]:
    """Atomically append a batch of usage events in O(N) with a single lock and single ledger write.

    Validates all events upfront before acquiring the lock, deduplicates against both live ledger
    and archived rollup fingerprints (loaded once), archives events older than 7 days in one rollup
    write, and writes ``.eos-local/usage_ledger.json`` (0600) once.
    """
    if not event_specs:
        return []

    if now_epoch is not None and (isinstance(now_epoch, bool) or not math.isfinite(float(now_epoch))):
        raise ValueError("now_epoch must be finite.")

    normalized: list[dict[str, Any]] = [
        _build_usage_event(
            **(
                {**spec, "now_epoch": now_epoch}
                if (now_epoch is not None and spec.get("now_epoch") is None)
                else spec
            )
        )
        for spec in event_specs
    ]
    has_any_fp = any(bool(ev.get("source_fingerprint")) for ev in normalized)

    with _usage_ledger_lock(repo_root):
        ledger = load_usage_ledger(repo_root)
        existing_events = ledger.get("events") or []

        seen_fps: set[str] = {
            str(ev.get("source_fingerprint") or "").strip()
            for ev in existing_events
            if str(ev.get("source_fingerprint") or "").strip()
        }
        archived_fps: set[str] = _load_archived_finops_fingerprints(repo_root) if has_any_fp else set()

        new_events: list[dict[str, Any]] = []
        for ev in normalized:
            fp = str(ev.get("source_fingerprint") or "").strip()
            if fp:
                if fp in seen_fps or fp in archived_fps:
                    continue
                seen_fps.add(fp)
            new_events.append(ev)

        if not new_events:
            return []

        max_new_ts = max(float(ev["ts_epoch"]) for ev in new_events)
        retention_ref = max(float(now_epoch), max_new_ts) if now_epoch is not None else max_new_ts
        retention_cutoff = retention_ref - float(USAGE_LEDGER_RETENTION_SECONDS)

        kept: list[dict[str, Any]] = []
        pruned: list[dict[str, Any]] = []
        for ev in existing_events:
            ev_ts = _event_epoch(ev)
            if ev_ts is not None and ev_ts >= retention_cutoff:
                kept.append(ev)
            else:
                pruned.append(ev)
        for ev in new_events:
            if float(ev["ts_epoch"]) >= retention_cutoff:
                kept.append(ev)
            else:
                pruned.append(ev)

        if pruned:
            _archive_pruned_finops_events(repo_root, pruned)

        _write_ledger_atomically(
            usage_ledger_path(repo_root),
            {"version": int(ledger.get("version") or 1), "events": kept},
        )
    return new_events


def summarize_rolling_24h_usage(
    repo_root: Path | str,
    *,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Return rolling 24-hour claim, token, cost, and event totals from ``.eos-local/usage_ledger.json``."""
    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
    cutoff = ref_epoch - float(ROLLING_USAGE_WINDOW_SECONDS)
    ledger = load_usage_ledger(repo_root)

    claims_24h = 0
    tokens_24h = 0
    cost_usd_24h = 0.0
    events_24h = 0
    priced_events_24h = 0
    unpriced_events_24h = 0
    unpriced_tokens_24h = 0
    unpriced_models_24h: set[str] = set()

    for ev in ledger.get("events") or []:
        ev_ts = _event_epoch(ev)
        if ev_ts is None or ev_ts < cutoff:
            continue
        events_24h += 1
        ev_kind = str(ev.get("kind") or "claim").strip().lower()
        if ev_kind == "claim":
            claims_24h += 1
        raw_tok = ev.get("tokens")
        ev_tok = raw_tok if (not isinstance(raw_tok, bool) and isinstance(raw_tok, int) and raw_tok > 0) else 0
        if ev_tok > 0:
            tokens_24h += ev_tok
        raw_cost = ev.get("cost_usd")
        has_pos_cost = (
            not isinstance(raw_cost, bool)
            and isinstance(raw_cost, (int, float))
            and math.isfinite(float(raw_cost))
            and float(raw_cost) > 0.0
        )
        if has_pos_cost:
            cost_usd_24h += float(raw_cost)
        raw_acus = ev.get("acus")
        has_pos_acus = (
            not isinstance(raw_acus, bool)
            and isinstance(raw_acus, (int, float))
            and math.isfinite(float(raw_acus))
            and float(raw_acus) > 0.0
        )
        ev_cs = str(ev.get("cost_source") or "").strip().lower()
        ev_unpriced = bool(ev.get("unpriced") is True) or (raw_cost is None and not has_pos_acus) or (
            ev_cs == "unattributed" and not has_pos_cost and not has_pos_acus
        )
        if ev_unpriced:
            if ev_tok > 0:
                unpriced_events_24h += 1
                unpriced_tokens_24h += ev_tok
                ev_model = str(ev.get("model") or "").strip()
                if ev_model:
                    unpriced_models_24h.add(ev_model)
        elif ev_tok > 0 or has_pos_cost or has_pos_acus:
            priced_events_24h += 1

    return {
        "claims_24h": claims_24h,
        "tokens_24h": tokens_24h,
        "cost_usd_24h": round(cost_usd_24h, 6),
        "events_24h": events_24h,
        "has_cost_telemetry_24h": priced_events_24h > 0,
        "unpriced_events_24h": unpriced_events_24h,
        "unpriced_tokens_24h": unpriced_tokens_24h,
        "unpriced_models_24h": sorted(unpriced_models_24h),
    }


def check_contribution_quotas(
    repo_root: Path | str,
    profile: dict[str, Any] | None,
    *,
    active_local_claims: int = 0,
) -> tuple[bool, list[str]]:
    """Check local SETI@home contribution quotas against ``profile`` and rolling 24h usage."""
    if not isinstance(profile, dict):
        return (True, [])

    max_agents = profile.get("max_concurrent_agents")
    max_cards = profile.get("max_cards_per_day")
    max_tokens = profile.get("max_daily_tokens")
    max_cost = profile.get("max_daily_cost_usd")

    if max_agents is None and max_cards is None and max_tokens is None and max_cost is None:
        return (True, [])

    reasons: list[str] = []

    if max_agents is not None and not isinstance(max_agents, bool):
        limit_agents = int(max_agents)
        if active_local_claims >= limit_agents:
            reasons.append(
                f"active local claims ({active_local_claims}) reached max_concurrent_agents ({limit_agents})"
            )

    if max_cards is not None or max_tokens is not None or max_cost is not None:
        summary = summarize_rolling_24h_usage(repo_root)
        if max_cards is not None and not isinstance(max_cards, bool):
            limit_cards = int(max_cards)
            if summary["claims_24h"] >= limit_cards:
                reasons.append(
                    f"rolling 24h claims ({summary['claims_24h']}) reached max_cards_per_day ({limit_cards})"
                )
        if max_tokens is not None and not isinstance(max_tokens, bool):
            limit_tokens = int(max_tokens)
            if summary["tokens_24h"] >= limit_tokens:
                reasons.append(
                    f"rolling 24h tokens ({summary['tokens_24h']}) reached max_daily_tokens ({limit_tokens})"
                )
        if max_cost is not None and not isinstance(max_cost, bool):
            limit_cost = float(max_cost)
            if summary["cost_usd_24h"] >= limit_cost:
                reasons.append(
                    f"rolling 24h cost (${summary['cost_usd_24h']:g}) reached max_daily_cost_usd (${limit_cost:g})"
                )

    return (len(reasons) == 0, reasons)


def _positive_int_or_none(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int) and val >= 1:
        return val
    return None


def _positive_float_or_none(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)) and math.isfinite(float(val)) and float(val) > 0.0:
        return float(val)
    return None


def _parse_iso_epoch(raw: Any) -> float | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    txt = raw.strip()
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(txt)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def resolve_effective_card_budget(
    card_budget: dict[str, Any] | None = None,
    profile: dict[str, Any] | None = None,
    repo_quotas: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve effective per-card limits with monotonic zero-trust ceiling.

    A card's ``budget:`` block or ``cns_repo_config.yaml`` ``quotas:`` block can
    tighten a limit, but can NEVER exceed a joiner's local per-card ceiling in
    ``.eos-local/device_profile.json``.
    """
    cb = card_budget if isinstance(card_budget, dict) else {}
    prof = profile if isinstance(profile, dict) else {}
    rq = repo_quotas if isinstance(repo_quotas, dict) else {}

    def _min_int(*vals: Any) -> int | None:
        nums = [n for n in (_positive_int_or_none(v) for v in vals) if n is not None]
        return min(nums) if nums else None

    def _min_float(*vals: Any) -> float | None:
        nums = [n for n in (_positive_float_or_none(v) for v in vals) if n is not None]
        return min(nums) if nums else None

    local_tokens = _positive_int_or_none(prof.get("max_tokens_per_card"))
    local_cost = _positive_float_or_none(prof.get("max_cost_usd_per_card"))
    local_wall = _positive_float_or_none(prof.get("max_wall_minutes_per_card"))

    eff_tokens = _min_int(cb.get("max_tokens"), rq.get("max_tokens_per_card"), local_tokens)
    eff_cost = _min_float(cb.get("max_cost_usd"), rq.get("max_cost_usd_per_card"), local_cost)
    eff_wall = _min_float(cb.get("max_wall_minutes"), rq.get("max_wall_minutes_per_card"), local_wall)

    raw_on_exceed = cb.get("on_exceed")
    if not isinstance(raw_on_exceed, str) or raw_on_exceed.strip() not in VALID_BUDGET_ON_EXCEED:
        raw_on_exceed = rq.get("on_exceed")
    on_exceed = (
        raw_on_exceed.strip()
        if isinstance(raw_on_exceed, str) and raw_on_exceed.strip() in VALID_BUDGET_ON_EXCEED
        else "pause_and_escalate"
    )

    return {
        "max_tokens": eff_tokens,
        "max_cost_usd": eff_cost,
        "max_wall_minutes": eff_wall,
        "on_exceed": on_exceed,
        "local_caps": {
            "max_tokens": local_tokens,
            "max_cost_usd": local_cost,
            "max_wall_minutes": local_wall,
        },
        "has_budget": bool(eff_tokens is not None or eff_cost is not None or eff_wall is not None),
    }


def summarize_card_usage(
    repo_root: Path | str,
    card_uid: str,
    *,
    card_id: str | None = None,
    claimed_at: str | None = None,
    wall_clock_seconds: float | None = None,
    yaml_tokens: int = 0,
    yaml_cost_usd: float = 0.0,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Return accumulated token, USD cost, claim, and wall-clock usage for one card."""
    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()
    clean_uid = str(card_uid or "").strip()
    clean_cid = str(card_id or "").strip()
    if not clean_cid and "/" in clean_uid:
        clean_cid = clean_uid.rsplit("/", 1)[-1].strip()

    ledger = load_usage_ledger(repo_root)
    tokens = int(yaml_tokens) if (not isinstance(yaml_tokens, bool) and isinstance(yaml_tokens, int) and yaml_tokens > 0) else 0
    cost_usd = float(yaml_cost_usd) if _is_non_negative_number(yaml_cost_usd) else 0.0
    claims = 0
    events = 0

    for ev in ledger.get("events") or []:
        ev_uid = str(ev.get("card_uid") or "").strip()
        if not ev_uid:
            continue
        matched = (clean_uid and ev_uid == clean_uid) or (
            clean_cid and "/" not in ev_uid and ev_uid == clean_cid
        )
        if not matched:
            continue
        events += 1
        ev_kind = str(ev.get("kind") or "claim").strip().lower()
        if ev_kind == "claim":
            claims += 1
        raw_tok = ev.get("tokens")
        if not isinstance(raw_tok, bool) and isinstance(raw_tok, int) and raw_tok > 0:
            tokens += raw_tok
        raw_cost = ev.get("cost_usd")
        if not isinstance(raw_cost, bool) and isinstance(raw_cost, (int, float)) and math.isfinite(float(raw_cost)) and float(raw_cost) > 0.0:
            cost_usd += float(raw_cost)

    wall_minutes = 0.0
    if wall_clock_seconds is not None and _is_non_negative_number(wall_clock_seconds):
        wall_minutes = max(wall_minutes, float(wall_clock_seconds) / 60.0)
    claimed_ep = _parse_iso_epoch(claimed_at)
    if claimed_ep is not None and ref_epoch > claimed_ep:
        wall_minutes = max(wall_minutes, (ref_epoch - claimed_ep) / 60.0)

    return {
        "card_uid": clean_uid or clean_cid,
        "tokens": tokens,
        "cost_usd": round(cost_usd, 6),
        "wall_minutes": round(wall_minutes, 2),
        "claims": claims,
        "events": events,
    }


def evaluate_card_budget(
    repo_root: Path | str,
    card_uid: str,
    *,
    card_budget: dict[str, Any] | None = None,
    profile: dict[str, Any] | None = None,
    repo_quotas: dict[str, Any] | None = None,
    card_id: str | None = None,
    claimed_at: str | None = None,
    wall_clock_seconds: float | None = None,
    yaml_tokens: int = 0,
    yaml_cost_usd: float = 0.0,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Evaluate per-card usage against effective per-card budget & monotonic local ceilings."""
    limits = resolve_effective_card_budget(card_budget, profile, repo_quotas)
    usage = summarize_card_usage(
        repo_root,
        card_uid,
        card_id=card_id,
        claimed_at=claimed_at,
        wall_clock_seconds=wall_clock_seconds,
        yaml_tokens=yaml_tokens,
        yaml_cost_usd=yaml_cost_usd,
        now_epoch=now_epoch,
    )
    if not limits["has_budget"]:
        return {
            "has_budget": False,
            "card_uid": usage["card_uid"],
            "limits": {
                "max_tokens": None,
                "max_cost_usd": None,
                "max_wall_minutes": None,
                "on_exceed": limits["on_exceed"],
            },
            "usage": usage,
            "ratios": {"tokens": None, "cost_usd": None, "wall_minutes": None, "max": 0.0},
            "status": "none",
            "warnings": [],
            "exceeded_reasons": [],
            "should_block": False,
            "should_escalate": False,
            "effective_on_exceed": limits["on_exceed"],
        }

    warnings: list[str] = []
    exceeded_reasons: list[str] = []
    local_cap_breached = False
    ratios: dict[str, float | None] = {"tokens": None, "cost_usd": None, "wall_minutes": None}
    local_caps = limits["local_caps"]

    max_tok = limits["max_tokens"]
    if max_tok is not None:
        r_tok = float(usage["tokens"]) / float(max_tok)
        ratios["tokens"] = round(r_tok, 4)
        if usage["tokens"] >= max_tok:
            exceeded_reasons.append(
                f"card tokens ({usage['tokens']}) reached max_tokens ({max_tok})"
            )
            if local_caps["max_tokens"] is not None and usage["tokens"] >= local_caps["max_tokens"]:
                local_cap_breached = True
        elif r_tok >= CARD_BUDGET_WARN_RATIO:
            warnings.append(
                f"card tokens ({usage['tokens']}/{max_tok}, {int(r_tok * 100)}%) reached >=80% warning threshold"
            )

    max_cost = limits["max_cost_usd"]
    if max_cost is not None:
        r_cost = float(usage["cost_usd"]) / float(max_cost)
        ratios["cost_usd"] = round(r_cost, 4)
        if usage["cost_usd"] >= max_cost:
            exceeded_reasons.append(
                f"card cost (${usage['cost_usd']:g}) reached max_cost_usd (${max_cost:g})"
            )
            if local_caps["max_cost_usd"] is not None and usage["cost_usd"] >= local_caps["max_cost_usd"]:
                local_cap_breached = True
        elif r_cost >= CARD_BUDGET_WARN_RATIO:
            warnings.append(
                f"card cost (${usage['cost_usd']:g}/${max_cost:g}, {int(r_cost * 100)}%) reached >=80% warning threshold"
            )

    max_wall = limits["max_wall_minutes"]
    if max_wall is not None:
        r_wall = float(usage["wall_minutes"]) / float(max_wall)
        ratios["wall_minutes"] = round(r_wall, 4)
        if usage["wall_minutes"] >= max_wall:
            exceeded_reasons.append(
                f"card wall time ({usage['wall_minutes']:g}m) reached max_wall_minutes ({max_wall:g}m)"
            )
            if local_caps["max_wall_minutes"] is not None and usage["wall_minutes"] >= local_caps["max_wall_minutes"]:
                local_cap_breached = True
        elif r_wall >= CARD_BUDGET_WARN_RATIO:
            warnings.append(
                f"card wall time ({usage['wall_minutes']:g}m/{max_wall:g}m, {int(r_wall * 100)}%) reached >=80% warning threshold"
            )

    finite_ratios = [v for v in ratios.values() if v is not None]
    max_ratio = round(max(finite_ratios), 4) if finite_ratios else 0.0

    # Zero-trust monotonicity: a peer card setting on_exceed: warn can NEVER
    # weaken a local per-card ceiling configured in .eos-local/device_profile.json.
    effective_on_exceed = limits["on_exceed"]
    if local_cap_breached and effective_on_exceed == "warn":
        effective_on_exceed = "block"

    if exceeded_reasons:
        status = "exceeded"
    elif warnings:
        status = "warning"
    else:
        status = "ok"

    should_block = bool(exceeded_reasons and effective_on_exceed in ("block", "pause_and_escalate"))
    should_escalate = bool(exceeded_reasons and effective_on_exceed == "pause_and_escalate")

    return {
        "has_budget": True,
        "card_uid": usage["card_uid"],
        "limits": {
            "max_tokens": max_tok,
            "max_cost_usd": max_cost,
            "max_wall_minutes": max_wall,
            "on_exceed": limits["on_exceed"],
        },
        "usage": usage,
        "ratios": {**ratios, "max": max_ratio},
        "status": status,
        "warnings": warnings,
        "exceeded_reasons": exceeded_reasons,
        "should_block": should_block,
        "should_escalate": should_escalate,
        "effective_on_exceed": effective_on_exceed,
    }


def check_card_budget(
    repo_root: Path | str,
    card_uid: str,
    *,
    card_budget: dict[str, Any] | None = None,
    profile: dict[str, Any] | None = None,
    repo_quotas: dict[str, Any] | None = None,
    card_id: str | None = None,
    claimed_at: str | None = None,
    wall_clock_seconds: float | None = None,
    yaml_tokens: int = 0,
    yaml_cost_usd: float = 0.0,
    now_epoch: float | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Return ``(allowed, exceeded_reasons, evaluation_dict)`` for a card's per-card budget."""
    ev = evaluate_card_budget(
        repo_root,
        card_uid,
        card_budget=card_budget,
        profile=profile,
        repo_quotas=repo_quotas,
        card_id=card_id,
        claimed_at=claimed_at,
        wall_clock_seconds=wall_clock_seconds,
        yaml_tokens=yaml_tokens,
        yaml_cost_usd=yaml_cost_usd,
        now_epoch=now_epoch,
    )
    return (not ev["should_block"], list(ev["exceeded_reasons"]), ev)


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

    max_agents = profile.get("max_concurrent_agents")
    max_subagents = profile.get("max_subagents_per_card")
    max_cards = profile.get("max_cards_per_day")
    max_tokens = profile.get("max_daily_tokens")
    max_cost = profile.get("max_daily_cost_usd")
    max_tok_card = profile.get("max_tokens_per_card")
    max_cost_card = profile.get("max_cost_usd_per_card")
    max_wall_card = profile.get("max_wall_minutes_per_card")
    if max_cost is not None:
        cost_f = float(max_cost)
        cost_line = f"${cost_f:.2f}" if cost_f >= 0.01 and round(cost_f, 2) == cost_f else f"${cost_f:g}"
    else:
        cost_line = "unlimited"
    if max_cost_card is not None:
        cc_f = float(max_cost_card)
        card_cost_line = f"${cc_f:.2f}" if cc_f >= 0.01 and round(cc_f, 2) == cc_f else f"${cc_f:g}"
    else:
        card_cost_line = "unlimited"

    lines = [
        f"Device Capacity Profile ({hostname} — {plat})",
        f"  max_tier:     {max_tier}",
        f"  cpu_cores:    {cpu_cores if cpu_cores is not None else 'unknown'}",
        f"  ram_gb:       {f'{ram_gb} GB' if ram_gb is not None else 'unknown'}",
        f"  disk_free_gb: {f'{disk_gb} GB' if disk_gb is not None else 'unknown'}",
        f"  gpu:          {gpu_line}",
        f"  docker:       {docker_line}",
        f"  max_concurrent_agents:     {max_agents if max_agents is not None else 'unlimited'}",
        f"  max_subagents_per_card:    {max_subagents if max_subagents is not None else 'unlimited'}",
        f"  max_cards_per_day:         {max_cards if max_cards is not None else 'unlimited'}",
        f"  max_daily_tokens:          {max_tokens if max_tokens is not None else 'unlimited'}",
        f"  max_daily_cost_usd:        {cost_line}",
        f"  max_tokens_per_card:       {max_tok_card if max_tok_card is not None else 'unlimited'}",
        f"  max_cost_usd_per_card:     {card_cost_line}",
        f"  max_wall_minutes_per_card: {f'{max_wall_card:g}m' if max_wall_card is not None else 'unlimited'}",
        f"  detected_at:  {detected_at}",
    ]
    return "\n".join(lines)


def get_current_budget_band(
    repo_root: Path | str,
    cap_usd: float | None = None,
    *,
    spent_usd: float | None = None,
    is_new_launch: bool = True,
    repo_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return canonical live budget band and pacing decision from ``cns_autopilot_kernel``.

    Combines local rolling 24h device spend (when ``spent_usd`` is omitted), effective
    daily USD cap (when ``cap_usd`` is omitted), and ``.eos-local/kill_switch.json``
    state via ``classify_spend_band()`` and ``evaluate_budget_pacing_gate()``.
    """
    try:
        import cns_autopilot_kernel as _kernel
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_autopilot_kernel as _kernel
    try:
        import cns_config as _eos_config
    except ImportError:  # pragma: no cover - pure-stdlib / standalone fallback
        _eos_config = None  # type: ignore[assignment]

    root = Path(repo_root).expanduser().resolve()

    if spent_usd is not None:
        if isinstance(spent_usd, bool):
            raise ValueError("spent_usd must be a numeric value")
        eff_spent = float(spent_usd)
    else:
        usage_24h = summarize_rolling_24h_usage(root)
        eff_spent = float(usage_24h.get("cost_usd_24h") or 0.0)

    policy_corrupt = False
    explicit_cap: float | None = None
    if cap_usd is not None:
        if isinstance(cap_usd, bool):
            raise ValueError("cap_usd must be a numeric value")
        explicit_cap = float(cap_usd)

    cap_candidates: list[float] = []
    if explicit_cap is not None and not math.isnan(explicit_cap):
        cap_candidates.append(explicit_cap)

    prof = load_effective_device_profile(root, allow_detect=False)
    local_cap = _positive_float_or_none(prof.get("max_daily_cost_usd"))
    if local_cap is not None:
        cap_candidates.append(local_cap)

    mp: dict[str, Any] = {}
    try:
        raw_mp_env = (
            os.environ.get("CNS_MASTER_POLICY_PATH", "").strip()
            or os.environ.get("EOS_MASTER_POLICY_PATH", "").strip()
        )
        raw_mp_path = Path(raw_mp_env).expanduser() if raw_mp_env else (_kernel._global_eos_dir() / "master_policy.yaml")
        if os.path.islink(str(raw_mp_path)) or raw_mp_path.is_symlink():
            policy_corrupt = True
        else:
            mp = _kernel._effective_master_policy_dict()
            mp_auto = _kernel._extract_master_autopilot_section(mp)
            mp_bp = mp.get("budget_pacing") if isinstance(mp, dict) and isinstance(mp.get("budget_pacing"), dict) else {}
            mp_ap_bp = mp_auto.get("budget_pacing") if isinstance(mp_auto.get("budget_pacing"), dict) else {}
            for src in (mp_auto, mp_bp, mp_ap_bp, mp if isinstance(mp, dict) else {}):
                for key in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
                    cand = _positive_float_or_none(src.get(key))
                    if cand is not None:
                        cap_candidates.append(cand)
    except _kernel.AutopilotPolicyError:
        policy_corrupt = True

    if repo_config is not None:
        eff_rc: dict[str, Any] = dict(repo_config) if isinstance(repo_config, dict) else {}
    elif _eos_config is not None:
        eff_rc = _eos_config.load_repo_config(repo_root=root)
    else:
        eff_rc = _kernel._load_repo_config_safe(root)

    amber_pct = 0.60
    orange_pct = 0.80
    red_pct = 0.95
    if _eos_config is not None:
        try:
            ap_cfg = _eos_config.load_autopilot_config(eff_rc, master_policy=mp)
            ap_cap = _positive_float_or_none(ap_cfg.get("daily_cap_usd"))
            if ap_cap is not None:
                cap_candidates.append(ap_cap)
            bp_cfg = _eos_config.load_budget_pacing_config(eff_rc, master_policy=mp)
            amber_pct = float(bp_cfg.get("amber_pct", 0.60))
            orange_pct = float(bp_cfg.get("orange_pct", 0.80))
            red_pct = float(bp_cfg.get("red_pct", 0.95))
            for sec_name in ("budget_pacing", "autopilot"):
                sec = eff_rc.get(sec_name)
                if isinstance(sec, dict):
                    for key in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
                        cand = _positive_float_or_none(sec.get(key))
                        if cand is not None:
                            cap_candidates.append(cand)
        except _eos_config.SwarmCNSConfigError:
            policy_corrupt = True
    else:
        for sec_name in ("budget_pacing", "autopilot"):
            sec = eff_rc.get(sec_name)
            if isinstance(sec, dict):
                for key in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
                    cand = _positive_float_or_none(sec.get(key))
                    if cand is not None:
                        cap_candidates.append(cand)

    if explicit_cap is not None and math.isnan(explicit_cap):
        eff_cap: float | None = explicit_cap
    else:
        eff_cap = min(cap_candidates) if cap_candidates else None

    try:
        import cns_board as _eos_board
    except ImportError:  # pragma: no cover - package-relative fallback
        try:
            from . import cns_board as _eos_board  # type: ignore[no-redef]
        except ImportError:
            _eos_board = None  # type: ignore[assignment]

    if _eos_board is not None:
        ks_state = _eos_board.get_kill_switch_state(root)
        kill_switch_active = bool(ks_state.get("active", False))
    else:  # pragma: no cover - standalone fallback
        local_dir = root / ".eos-local"
        ks_file = local_dir / "kill_switch.json"
        if local_dir.is_symlink() or ks_file.is_symlink():
            kill_switch_active = True
        elif not ks_file.exists():
            kill_switch_active = False
        else:
            raw_ks = _read_json_dict(ks_file)
            kill_switch_active = True if raw_ks is None else bool(raw_ks.get("active", False))

    if policy_corrupt:
        spend_band = "red"
        ratio = 1.0
        hard_cap_breached = True
    elif eff_cap is None:
        if not math.isfinite(eff_spent):
            spend_band = "red"
            ratio = 1.0
            hard_cap_breached = True
        else:
            spend_band = "green"
            ratio = 0.0
            hard_cap_breached = False
    else:
        spend_band = _kernel.classify_spend_band(
            eff_spent,
            eff_cap,
            amber_pct=amber_pct,
            orange_pct=orange_pct,
            red_pct=red_pct,
        )
        if not math.isfinite(eff_spent) or math.isnan(eff_cap):
            ratio = 1.0
            hard_cap_breached = True
        elif eff_cap <= 0.0:
            ratio = 1.0 if eff_spent > 0.0 else 0.0
            hard_cap_breached = eff_spent > 0.0
        else:
            raw_ratio = max(0.0, eff_spent) / eff_cap
            ratio = round(raw_ratio, 6)
            hard_cap_breached = raw_ratio >= 1.0

    action, reason = _kernel.evaluate_budget_pacing_gate(
        spend_band=spend_band,
        is_new_launch=bool(is_new_launch),
        is_kill_switch_active=kill_switch_active,
        hard_cap_breached=hard_cap_breached,
    )

    return {
        "spent_usd": round(eff_spent, 6) if math.isfinite(eff_spent) else eff_spent,
        "cap_usd": eff_cap,
        "ratio": ratio,
        "spend_band": spend_band,
        "action": action,
        "reason": reason,
        "kill_switch_active": kill_switch_active,
        "hard_cap_breached": hard_cap_breached,
    }


__all__ = [
    "CARD_BUDGET_SCHEMA_KEYS",
    "CARD_BUDGET_WARN_RATIO",
    "CONTRIBUTION_QUOTA_KEYS",
    "CapacityExceededError",
    "CardBudgetExceededError",
    "DEFAULT_TTL_SECONDS",
    "JOINER_DEFAULT_DEVICE_CAPS",
    "MAX_TIER_CHOICES",
    "QuotaExceededError",
    "RESOURCE_SCHEMA_KEYS",
    "ROLLING_USAGE_WINDOW_SECONDS",
    "USAGE_LEDGER_RETENTION_SECONDS",
    "VALID_ATTEMPT_OUTCOMES",
    "VALID_BUDGET_ON_EXCEED",
    "VALID_COST_SOURCES",
    "VALID_RESOURCE_TIERS",
    "apply_joiner_default_device_caps",
    "check_card_budget",
    "check_card_capacity",
    "check_contribution_quotas",
    "detect_device_profile",
    "evaluate_card_budget",
    "format_device_profile",
    "get_current_budget_band",
    "global_profile_path",
    "load_detected_device_profile",
    "load_effective_device_profile",
    "load_local_device_overrides",
    "load_usage_ledger",
    "local_profile_path",
    "record_usage_event",
    "record_usage_events_batch",
    "reset_usage_ledger",
    "resolve_effective_card_budget",
    "save_device_profile",
    "save_local_device_overrides",
    "summarize_card_usage",
    "summarize_rolling_24h_usage",
    "usage_ledger_path",
    "validate_card_budget",
    "validate_card_resources",
]
