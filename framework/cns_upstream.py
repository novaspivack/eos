"""Opt-In 3-Layer Upstream Ecosystem Drift Radar Core & Security Guards (SwarmCNS v2.5.0).

Pure Python 3.10+ stdlib + PyYAML (via ``cns_config.yaml_safe_load``) + sibling core
modules only. Zero third-party HTTP/XML dependencies.

Security & privacy invariants:
- Strictly opt-in: ``upstream_watch.enabled`` defaults to ``False`` and makes zero
  network/DNS calls unless explicitly enabled and actively invoked without ``--offline``.
- Monotonic OFF clamp: ``master_policy.yaml`` or ``cns_repo_config.yaml`` setting
  ``upstream_watch.enabled: false`` always overrides ``cns/upstream_watch.yaml``.
- Consuming-repo boundary: ``is_swarmcns_source_repo()`` fails closed to ``False``.
  ``validate_owned_adapters()`` mechanically blocks symlinks, traversal, broad
  wildcards, constitutional/protected/holdout paths, ``cns/``, ``eos/``, and (in
  consuming repos) ``framework/**``.
- SSRF & XML hardening: reuses ``cns_webhooks`` pinned-IP HTTPS opener without
  ``ProxyHandler``, blocks ``.internal``/``.arpa``/``.home``/``.corp`` suffixes,
  caps responses at ``2 MiB``, and parses Atom feeds with Expat with DOCTYPE/ENTITY
  rejected fail-closed, max depth ``32``, max elements ``10,000``.
- Prompt-injection fencing: release notes are sanitized, secret/token-scrubbed,
  truncated to ``<= 2000`` chars, and unconditionally fenced with
  ``trust_tier="unverified_peer"`` (even in solo mode). Raw bodies are NEVER
  persisted in ``.cns-local/upstream_state.json``.
"""

from __future__ import annotations

import argparse
import contextlib
from dataclasses import dataclass
from datetime import datetime, timezone
import fnmatch
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import re
import ssl
import stat
import sys
import threading
import time
from typing import Any, Callable, Iterator, Mapping, Sequence
import urllib.error
import urllib.parse
import urllib.request
import xml.parsers.expat

import yaml

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None  # type: ignore[assignment]

try:
    import tomllib as _tomllib  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - Python 3.10 fallback
    _tomllib = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json, atomic_write_yaml
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json, atomic_write_yaml

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_mandates
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_mandates

try:
    import cns_remote_transport
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_remote_transport

try:
    import cns_secret_patterns
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_secret_patterns

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security

try:
    import cns_webhooks
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_webhooks

try:
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from .cns_version import CNS_VERSION
    except ImportError:
        CNS_VERSION = "0.0.0-unknown"


# ---------------------------------------------------------------------------
# Constants & Exceptions
# ---------------------------------------------------------------------------

SCHEMA_VERSION = 1
MAX_FEED_BYTES = 2 * 1024 * 1024  # 2 MiB
MAX_XML_ELEMENTS = 10_000
MAX_XML_DEPTH = 32
MAX_NOTES_CHARS = 2000
MAX_RECENT_CHECKS = 100
DEFAULT_TIMEOUT_SECONDS = 10.0
MIN_TIMEOUT_SECONDS = 1.0
MAX_TIMEOUT_SECONDS = 15.0
DEFAULT_CHECK_INTERVAL_HOURS = 24
MIN_CHECK_INTERVAL_HOURS = 1
MAX_CHECK_INTERVAL_HOURS = 720

WATCH_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")

REMEDIATION_MODES: tuple[str, ...] = ("report_only", "approve_pr", "autopilot_patch")
SOURCE_TYPES: tuple[str, ...] = (
    "github_releases_atom",
    "pypi_json",
    "npm_registry",
    "https_json",
    "https_changelog",
)
VERSION_SCHEMES: tuple[str, ...] = ("auto", "semver", "calver")
FILTER_MODES: tuple[str, ...] = ("major_minor", "major_only", "breaking_only", "all")
SEVERITIES: tuple[str, ...] = ("P1", "P2")

DEFAULT_BREAKING_KEYWORDS: tuple[str, ...] = (
    "breaking",
    "deprecated",
    "removed",
    "renamed",
    "incompatible",
    "yanked",
    "cve",
)

UPSTREAM_DRIFT_GATE_DECISIONS: tuple[str, ...] = (
    "noop_opt_in_disabled",
    "deny_ssrf_or_unsafe_url",
    "deny_core_boundary_violation",
    "suppress_patch_noise",
    "suppress_duplicate_card",
    "allow_report_dry_run",
    "allow_card_only",
    "hold_remediation_gate",
    "allow_isolated_draft_pr",
)

_BLOCKED_HOST_SUFFIXES: tuple[str, ...] = (
    ".localhost",
    ".local",
    ".internal",
    ".arpa",
    ".home",
    ".corp",
)
_BLOCKED_EXACT_HOSTS: frozenset[str] = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata.google.internal",
        "metadata.goog",
    }
)

_GLOB_META_CHARS: frozenset[str] = frozenset("*?[")
_WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_DOCTYPE_OR_ENTITY_RE = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)

_ALWAYS_BLOCKED_ADAPTER_PATTERNS: tuple[str, ...] = (
    "cns/**",
    "eos/**",
    ".cns-local/**",
    ".eos-local/**",
    ".github/**",
    ".git/**",
    "_cns/**",
    "_eos/**",
    "**/_cns/**",
    "**/_eos/**",
    "formal/lean/**",
    "formal/tla/**",
    "scripts/check_cns_invariants.py",
    "scripts/export_cns_tables_to_lean.py",
    "scripts/run_tlc.py",
    "cns/upstream_watch.yaml",
    "eos/upstream_watch.yaml",
    "holdout.paths",
)

_SOURCE_REPO_IMMUTABLE_ADAPTER_FILES: tuple[str, ...] = (
    "framework/cns_upstream.py",
    "framework/cns_mandates.py",
    "framework/cns_security.py",
    "framework/cns_trust.py",
    "framework/cns_autopilot_kernel.py",
    "framework/cns_remote_transport.py",
    "framework/cns_v19_gates.py",
    "framework/cns_guard.py",
    "framework/cns_privacy.py",
    "framework/cns_secret_patterns.py",
    "framework/cns_publish_audit.py",
    "framework/cns_proof.py",
    "framework/cns_cross_repo.py",
    "framework/cns_skills.py",
    "framework/cns_control_loops.py",
    "framework/cns_methodologies.py",
    "framework/cns_human_wait.py",
    "framework/cns_card_lifecycle.py",
    "framework/cns_email_cos.py",
    "framework/cns_llm_router.py",
    "framework/cns_repo_config.yaml",
    "framework/cns_local_streams.yaml",
    "framework/cns_templates/constitution/**",
)

_INPROC_LOCKS_GUARD = threading.Lock()
_INPROC_LOCKS: dict[str, threading.Lock] = {}


def _import_sibling(name: str) -> Any:
    """Lazy cycle-free sibling import helper."""
    if name == "cns_intake":
        try:
            import cns_intake as _mod  # noqa: PLC0415
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_intake as _mod  # type: ignore[no-redef] # noqa: PLC0415
            return _mod
    if name == "cns_human_wait":
        try:
            import cns_human_wait as _mod  # noqa: PLC0415
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_human_wait as _mod  # type: ignore[no-redef] # noqa: PLC0415
            return _mod
    if name == "cns_autopilot_kernel":
        try:
            import cns_autopilot_kernel as _mod  # noqa: PLC0415
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_autopilot_kernel as _mod  # type: ignore[no-redef] # noqa: PLC0415
            return _mod
    if name == "cns_privacy":
        try:
            import cns_privacy as _mod  # noqa: PLC0415
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_privacy as _mod  # type: ignore[no-redef] # noqa: PLC0415
            return _mod
    if name == "cns_gc":
        try:
            import cns_gc as _mod  # noqa: PLC0415
            return _mod
        except ImportError:  # pragma: no cover
            from . import cns_gc as _mod  # type: ignore[no-redef] # noqa: PLC0415
            return _mod
    if name == "epic":
        try:
            import epic as _mod  # noqa: PLC0415
            return _mod
        except ImportError:  # pragma: no cover
            from . import epic as _mod  # type: ignore[no-redef] # noqa: PLC0415
            return _mod
    raise ImportError(f"Unsupported sibling module: {name!r}")


_UPSTREAM_FINGERPRINT_RE = re.compile(r"\b(upstream:[a-z0-9][a-z0-9._-]{0,63}:[^\s`'\"]+)")
_CLOSED_CARD_STATUSES: frozenset[str] = frozenset({"done", "dropped", "moved"})


class UpstreamError(Exception):
    """Base exception for SwarmCNS Upstream Drift Radar errors."""


class UpstreamConfigError(UpstreamError, ValueError):
    """Raised when ``upstream_watch.yaml`` is missing, malformed, symlinked, or invalid."""


class UpstreamBoundaryError(UpstreamError, ValueError):
    """Raised when ``owned_adapters`` violates consuming-repo or L0 boundary rules."""


class UpstreamSSRFError(UpstreamError, ValueError):
    """Raised when an upstream URL violates HTTPS/SSRF/host restrictions."""


class UpstreamFetchError(UpstreamError, RuntimeError):
    """Raised when fetching an upstream feed fails or exceeds safety caps."""


class UpstreamParseError(UpstreamError, ValueError):
    """Raised when parsing an upstream Atom/JSON/changelog payload fails."""


class UpstreamStorageError(UpstreamError, RuntimeError):
    """Raised when local ``upstream_state.json`` or lock files are symlinked or corrupt."""


# ---------------------------------------------------------------------------
# Pure 8-Boolean (256-State) Gate for Lean 4 #78
# ---------------------------------------------------------------------------


def evaluate_upstream_drift_gate(
    opt_in_enabled: bool,
    url_ssrf_safe: bool,
    adapters_boundary_safe: bool,
    actionable_drift: bool,
    not_already_handled: bool,
    card_write_requested: bool,
    auto_remediation_opted_in: bool,
    remediation_safety_gates_ok: bool,
) -> str:
    """Evaluate the pure 256-state finite Upstream Drift Radar gate (Lean 4 ``#78``).

    Exported to ``formal/lean/CnsFormal/UpstreamDriftGateMatrix.lean``.
    """
    if not bool(opt_in_enabled):
        return "noop_opt_in_disabled"
    if not bool(url_ssrf_safe):
        return "deny_ssrf_or_unsafe_url"
    if not bool(adapters_boundary_safe):
        return "deny_core_boundary_violation"
    if not bool(actionable_drift):
        return "suppress_patch_noise"
    if not bool(not_already_handled):
        return "suppress_duplicate_card"
    if not bool(card_write_requested):
        return "allow_report_dry_run"
    if not bool(auto_remediation_opted_in):
        return "allow_card_only"
    if not bool(remediation_safety_gates_ok):
        return "hold_remediation_gate"
    return "allow_isolated_draft_pr"


# ---------------------------------------------------------------------------
# Hardened Source-Repo Detection & Mechanical Core-Boundary Guard
# ---------------------------------------------------------------------------


def _utc_iso(epoch: float | None = None) -> str:
    ts = time.time() if epoch is None else float(epoch)
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_pyproject_project_name(pyproject_path: Path) -> str | None:
    raw = pyproject_path.read_bytes()
    text = raw.decode("utf-8")
    if _tomllib is not None:
        data = _tomllib.loads(text)
        proj = data.get("project") if isinstance(data, dict) else None
        name = proj.get("name") if isinstance(proj, dict) else None
        return str(name).strip() if isinstance(name, str) else None

    # Pure-stdlib TOML [project] name fallback for Python 3.10
    in_project = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            in_project = line.strip() == "[project]"
            continue
        if in_project:
            m = re.match(r'^name\s*=\s*(?:"([^"]+)"|\'([^\']+)\')\s*(?:#.*)?$', line)
            if m:
                return (m.group(1) or m.group(2) or "").strip()
    return None


def _is_regular_file_no_symlinks(root: Path, real_root: Path, rel_posix: str) -> bool:
    cur = root
    parts = PurePosixPath(rel_posix).parts
    for idx, part in enumerate(parts):
        cur = cur / part
        if cur.is_symlink():
            return False
        if idx < len(parts) - 1:
            if not cur.is_dir():
                return False
    try:
        st = cur.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        return False
    try:
        real_cur = Path(os.path.realpath(cur))
        return real_cur.is_relative_to(real_root)
    except OSError:
        return False


def is_swarmcns_source_repo(repo_root: Path | str | None) -> bool:
    """Fail-closed check returning True ONLY for the SwarmCNS source repository itself.

    Does NOT reuse ``cns_mandates.is_eos_source_repo()``. Requires all of:
    1. ``pyproject.toml`` exists as a regular non-symlink file with ``project.name == "swarmcns"``.
    2. ``swarmcns_pkg/__init__.py``, ``framework/epic.py``, ``framework/cns_upstream.py``,
       ``scripts/install.py``, and ``scripts/check_cns_invariants.py`` exist as regular files
       with zero symlink components inside ``repo_root``.
    3. Vendored ``cns/epic.py`` and ``eos/epic.py`` do NOT exist (nor symlinked ``cns``/``eos``).
    """
    if repo_root is None or (isinstance(repo_root, str) and not repo_root.strip()):
        return False
    try:
        raw_root = Path(repo_root).expanduser()
        if raw_root.is_symlink() or not raw_root.is_dir():
            return False
        real_root = Path(os.path.realpath(raw_root))
        if not real_root.is_dir():
            return False

        # (c) Reject vendored cns/epic.py or eos/epic.py (or symlinked runtime dirs)
        for rt_dir in ("cns", "eos"):
            rt_path = raw_root / rt_dir
            if rt_path.is_symlink():
                return False
            epic_cand = rt_path / "epic.py"
            if epic_cand.is_symlink() or epic_cand.exists():
                return False

        # (a) + (b) Required source repo regular files without symlinks
        required_files = (
            "pyproject.toml",
            "swarmcns_pkg/__init__.py",
            "framework/epic.py",
            "framework/cns_upstream.py",
            "scripts/install.py",
            "scripts/check_cns_invariants.py",
        )
        for rel in required_files:
            if not _is_regular_file_no_symlinks(raw_root, real_root, rel):
                return False

        proj_name = _extract_pyproject_project_name(raw_root / "pyproject.toml")
        return proj_name == "swarmcns"
    except (OSError, ValueError, UnicodeDecodeError):
        return False


def _normalize_adapter_rel_path(raw: Any) -> str:
    if not isinstance(raw, str):
        raise UpstreamBoundaryError(f"owned_adapters entry must be a string, got {type(raw).__name__}")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise UpstreamBoundaryError("owned_adapters entry must not contain control characters or NUL")
    stripped = raw.strip()
    if not stripped:
        raise UpstreamBoundaryError("owned_adapters entry must not be empty")
    if stripped.startswith(("/", "\\", "~")) or _WIN_DRIVE_RE.match(stripped):
        raise UpstreamBoundaryError(f"owned_adapters entry must be repo-relative (got {raw!r})")
    slash_norm = stripped.replace("\\", "/")
    raw_segments = slash_norm.split("/")
    if any(seg == ".." for seg in raw_segments):
        raise UpstreamBoundaryError(f"owned_adapters entry must not contain '..' traversal (got {raw!r})")

    norm = slash_norm
    while norm.startswith("./"):
        norm = norm[2:]
    norm = re.sub(r"/+", "/", norm)
    if norm not in ("", "/"):
        norm = norm.rstrip("/")
    if not norm or norm in (".", "/"):
        raise UpstreamBoundaryError(f"owned_adapters entry resolves to empty/root path (got {raw!r})")
    if cns_security.is_broad_wildcard_pattern(norm):
        raise UpstreamBoundaryError(f"owned_adapters entry uses forbidden broad wildcard pattern: {raw!r}")
    return norm


def _check_adapter_symlinks_and_containment(raw_root: Path, real_root: Path, norm_rel: str) -> None:
    if raw_root.is_symlink():
        raise UpstreamBoundaryError(f"Refusing symlinked repo_root: {raw_root}")
    parts = [p for p in norm_rel.split("/") if p]
    cur = raw_root
    for part in parts:
        if any(ch in _GLOB_META_CHARS for ch in part):
            break
        cur = cur / part
        if cur.is_symlink():
            raise UpstreamBoundaryError(f"owned_adapters path traverses symlink at {cur.relative_to(raw_root).as_posix()!r}")
        try:
            real_cur = Path(os.path.realpath(cur))
        except OSError as exc:
            raise UpstreamBoundaryError(f"owned_adapters path could not be resolved safely ({norm_rel!r}): {exc}") from exc
        if not real_cur.is_relative_to(real_root):
            raise UpstreamBoundaryError(f"owned_adapters path escapes repository root: {norm_rel!r}")
        if not cur.exists():
            # Keep checking remaining literal segments just in case a nested symlink exists?
            # If parent does not exist, no symlink can exist below it, and realpath already stayed inside real_root.
            break

    # If path contains glob wildcards, verify any currently matching entries don't traverse symlinks or escape root.
    if any(ch in _GLOB_META_CHARS for ch in norm_rel):
        try:
            for matched in raw_root.glob(norm_rel):
                if matched.is_symlink():
                    raise UpstreamBoundaryError(f"owned_adapters glob matches symlink: {matched}")
                real_m = Path(os.path.realpath(matched))
                if not real_m.is_relative_to(real_root):
                    raise UpstreamBoundaryError(f"owned_adapters glob escapes repository root: {matched}")
        except OSError:
            pass


def _pattern_hits_blocked_target(norm: str, blocked_pat: str) -> bool:
    if cns_security._matches_protected_pattern(norm, blocked_pat, case_insensitive=True):
        return True
    if cns_mandates._match_path_pattern(norm, blocked_pat):
        return True
    # Also catch globs in owned_adapters that would match a blocked exact path or dir prefix
    norm_low = norm.lower()
    blk_low = blocked_pat.lower().rstrip("/")
    if blk_low.endswith("/**"):
        blk_prefix = blk_low[:-3]
        if norm_low == blk_prefix or norm_low.startswith(blk_prefix + "/"):
            return True
    elif any(ch in _GLOB_META_CHARS for ch in norm_low):
        if fnmatch.fnmatchcase(blk_low, norm_low):
            return True
    return False


def validate_owned_adapters(repo_root: Path | str, owned_adapters: Any) -> list[str]:
    """Validate ``owned_adapters`` against core-boundary, constitutional, holdout, and symlink rules.

    Returns normalized repo-relative paths or raises ``UpstreamBoundaryError`` fail-closed.
    """
    if not isinstance(owned_adapters, (list, tuple)) or len(owned_adapters) == 0:
        raise UpstreamBoundaryError("owned_adapters must be a non-empty list of repo-relative paths")

    raw_root = Path(repo_root).expanduser()
    if raw_root.is_symlink() or not raw_root.is_dir():
        raise UpstreamBoundaryError(f"Invalid repository root for owned_adapters validation: {repo_root}")
    real_root = Path(os.path.realpath(raw_root))

    is_source = is_swarmcns_source_repo(raw_root)
    blocked_patterns: list[str] = [
        *cns_security.DEFAULT_PROTECTED_PATHS,
        *cns_mandates.UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS,
        *_ALWAYS_BLOCKED_ADAPTER_PATTERNS,
    ]
    if not is_source:
        blocked_patterns.append("framework/**")
    else:
        blocked_patterns.extend(_SOURCE_REPO_IMMUTABLE_ADAPTER_FILES)

    holdout_paths: tuple[str, ...] = ()
    try:
        rcfg = cns_config.load_repo_config(repo_root=raw_root)
        holdout_paths = cns_security.get_holdout_paths(rcfg)
    except (OSError, ValueError, TypeError, yaml.YAMLError):
        holdout_paths = ()

    validated: list[str] = []
    seen: set[str] = set()
    for item in owned_adapters:
        norm = _normalize_adapter_rel_path(item)
        _check_adapter_symlinks_and_containment(raw_root, real_root, norm)

        for pat in blocked_patterns:
            if _pattern_hits_blocked_target(norm, pat):
                raise UpstreamBoundaryError(
                    f"owned_adapters path {norm!r} violates immutable core/protected boundary ({pat!r})"
                )

        if holdout_paths and cns_security.matches_holdout_path(norm, holdout_paths, case_insensitive=True):
            raise UpstreamBoundaryError(
                f"owned_adapters path {norm!r} overlaps read-only holdout.paths"
            )

        if norm not in seen:
            seen.add(norm)
            validated.append(norm)

    return validated


# ---------------------------------------------------------------------------
# SSRF-Safe Networking, Redirects & Expat XML Parsing
# ---------------------------------------------------------------------------


def _clamp_timeout(raw: Any) -> float:
    if raw is None or isinstance(raw, bool):
        return DEFAULT_TIMEOUT_SECONDS
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_SECONDS
    if val != val:  # NaN
        return DEFAULT_TIMEOUT_SECONDS
    return max(MIN_TIMEOUT_SECONDS, min(MAX_TIMEOUT_SECONDS, val))


def _check_upstream_host_suffix(url: str) -> None:
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise UpstreamSSRFError("Upstream URL is missing a valid host")
    if host in _BLOCKED_EXACT_HOSTS or any(host.endswith(sfx) for sfx in _BLOCKED_HOST_SUFFIXES):
        raise UpstreamSSRFError(
            f"Blocked local/internal upstream host {host!r} ({cns_webhooks.redact_webhook_url(url)})"
        )


def validate_upstream_url(url: str, *, resolve_dns: bool = True) -> tuple[str, list[str]]:
    """Validate an upstream feed/registry URL against strict HTTPS + SSRF + suffix rules."""
    if not isinstance(url, str):
        raise UpstreamSSRFError("Upstream URL must be a string")
    _check_upstream_host_suffix(url.strip())
    try:
        cleaned, ips = cns_webhooks.resolve_and_validate_webhook_url(
            url,
            allow_private=False,
            resolve_dns=resolve_dns,
        )
    except cns_webhooks.WebhookError as exc:
        raise UpstreamSSRFError(str(exc)) from exc
    _check_upstream_host_suffix(cleaned)
    return cleaned, ips


class _UpstreamSSRFRedirectHandler(cns_webhooks._SSRFGuardedRedirectHandler):
    """Redirect handler enforcing both ``cns_webhooks`` SSRF rules and blocked host suffixes."""

    def __init__(self, *, pinned_ips: dict[str, str] | None = None) -> None:
        super().__init__(allow_private=False, pinned_ips=pinned_ips)

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        try:
            _check_upstream_host_suffix(newurl)
        except Exception:
            if fp is not None:
                with contextlib.suppress(OSError):
                    fp.close()
            raise
        try:
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        except cns_webhooks.WebhookError as exc:
            raise UpstreamSSRFError(str(exc)) from exc


def build_upstream_opener(
    *,
    pinned_ips: dict[str, str] | None = None,
) -> urllib.request.OpenerDirector:
    """Build an ``OpenerDirector`` with pinned-IP HTTPS, SSRF redirects, and ZERO ``ProxyHandler``."""
    ip_map = dict(pinned_ips) if pinned_ips else {}
    opener = urllib.request.OpenerDirector()
    ssl_ctx = ssl.create_default_context()
    opener.add_handler(urllib.request.UnknownHandler())
    opener.add_handler(
        cns_webhooks._PinnedSSRFHTTPSHandler(
            context=ssl_ctx,
            allow_private=False,
            pinned_ips=ip_map,
        )
    )
    opener.add_handler(urllib.request.HTTPDefaultErrorHandler())
    opener.add_handler(_UpstreamSSRFRedirectHandler(pinned_ips=ip_map))
    opener.add_handler(urllib.request.HTTPErrorProcessor())
    return opener


def fetch_upstream_feed(
    url: str,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
    timeout_seconds: float | None = None,
    opener: urllib.request.OpenerDirector | None = None,
    resolve_dns: bool | None = None,
) -> dict[str, Any]:
    """Fetch an upstream release/registry endpoint using pinned-IP SSRF opener and 2 MiB cap."""
    do_dns = (opener is None) if resolve_dns is None else bool(resolve_dns)
    cleaned_url, ips = validate_upstream_url(url, resolve_dns=do_dns)
    redacted_url = cns_webhooks.redact_webhook_url(cleaned_url)
    timeout = _clamp_timeout(timeout_seconds)

    headers: dict[str, str] = {
        "Accept-Encoding": "identity",
        "User-Agent": f"SwarmCNS-UpstreamRadar/{CNS_VERSION}",
    }
    if etag:
        headers["If-None-Match"] = str(etag)
    if last_modified:
        headers["If-Modified-Since"] = str(last_modified)

    pinned_map: dict[str, str] = {}
    parsed_host = (urllib.parse.urlsplit(cleaned_url).hostname or "").strip().lower().rstrip(".")
    if parsed_host and ips:
        pinned_map[parsed_host] = ips[0]

    active_opener = opener if opener is not None else build_upstream_opener(pinned_ips=pinned_map)
    req = urllib.request.Request(cleaned_url, headers=headers, method="GET")

    try:
        with active_opener.open(req, timeout=timeout) as resp:
            status_code = getattr(resp, "status", None)
            if status_code is None and hasattr(resp, "getcode"):
                status_code = resp.getcode()
            code = int(status_code) if status_code is not None else 200
            resp_headers = getattr(resp, "headers", None)
            resp_etag = _header_get(resp_headers, "ETag")
            resp_lm = _header_get(resp_headers, "Last-Modified")
            content_type = _header_get(resp_headers, "Content-Type") or ""
            cl_raw = _header_get(resp_headers, "Content-Length")
            if cl_raw:
                try:
                    if int(cl_raw) > MAX_FEED_BYTES:
                        raise UpstreamFetchError(
                            f"Upstream response Content-Length ({cl_raw} bytes) exceeds 2 MiB limit for {redacted_url}"
                        )
                except ValueError:
                    pass
            if code == 304:
                return {
                    "status": 304,
                    "body": b"",
                    "etag": resp_etag or etag,
                    "last_modified": resp_lm or last_modified,
                    "content_type": content_type,
                }
            if code < 200 or code >= 300:
                raise UpstreamFetchError(f"Unexpected HTTP status {code} from {redacted_url}")
            raw_bytes = resp.read(MAX_FEED_BYTES + 1)
            if not isinstance(raw_bytes, (bytes, bytearray)):
                raw_bytes = str(raw_bytes).encode("utf-8")
            if len(raw_bytes) > MAX_FEED_BYTES:
                raise UpstreamFetchError(
                    f"Upstream response body exceeded {MAX_FEED_BYTES} bytes (2 MiB) cap for {redacted_url}"
                )
            return {
                "status": code,
                "body": bytes(raw_bytes),
                "etag": resp_etag,
                "last_modified": resp_lm,
                "content_type": content_type,
            }
    except urllib.error.HTTPError as exc:
        if int(getattr(exc, "code", 0) or 0) == 304:
            resp_headers = getattr(exc, "headers", None)
            return {
                "status": 304,
                "body": b"",
                "etag": _header_get(resp_headers, "ETag") or etag,
                "last_modified": _header_get(resp_headers, "Last-Modified") or last_modified,
                "content_type": _header_get(resp_headers, "Content-Type") or "",
            }
        raise UpstreamFetchError(
            f"HTTP {getattr(exc, 'code', 'error')} fetching {redacted_url}: {cns_webhooks._sanitize_error_message(exc, cleaned_url, redacted_url)}"
        ) from exc
    except (cns_webhooks.WebhookError, UpstreamSSRFError) as exc:
        raise UpstreamSSRFError(str(exc)) from exc
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
        raise UpstreamFetchError(
            f"Network error fetching {redacted_url}: {cns_webhooks._sanitize_error_message(exc, cleaned_url, redacted_url)}"
        ) from exc


def _header_get(headers: Any, name: str) -> str | None:
    if headers is None:
        return None
    val = None
    if hasattr(headers, "get"):
        val = headers.get(name)
        if val is None:
            val = headers.get(name.lower())
    if isinstance(val, str) and val.strip():
        return val.strip()
    return None


def parse_atom_feed(raw_bytes: bytes) -> list[dict[str, Any]]:
    """Parse an Atom feed via pure-stdlib Expat with DOCTYPE/ENTITY/depth/element limits."""
    if not isinstance(raw_bytes, (bytes, bytearray)):
        raise UpstreamParseError("Atom payload must be bytes")
    data = bytes(raw_bytes)
    if len(data) > MAX_FEED_BYTES:
        raise UpstreamParseError(f"Atom XML exceeds {MAX_FEED_BYTES} bytes limit")
    if not data.strip():
        raise UpstreamParseError("Atom XML payload is empty")
    if _DOCTYPE_OR_ENTITY_RE.search(data):
        raise UpstreamParseError("Forbidden XML DOCTYPE or ENTITY declaration in Atom feed")

    entries: list[dict[str, Any]] = []
    elem_count = 0
    depth = 0
    in_entry = False
    entry_depth = 0
    cur_entry: dict[str, Any] = {}
    cur_field: str | None = None
    field_buf: list[str] = []

    def _reject_dtd(*_args: Any, **_kwargs: Any) -> None:
        raise ValueError("Forbidden XML DOCTYPE/ENTITY/notation declaration in Atom feed")

    def _on_start(name: str, attrs: dict[str, str]) -> None:
        nonlocal elem_count, depth, in_entry, entry_depth, cur_entry, cur_field, field_buf
        elem_count += 1
        if elem_count > MAX_XML_ELEMENTS:
            raise ValueError(f"Atom XML element count exceeded {MAX_XML_ELEMENTS}")
        depth += 1
        if depth > MAX_XML_DEPTH:
            raise ValueError(f"Atom XML nesting depth exceeded {MAX_XML_DEPTH}")

        local = name.rsplit(":", 1)[-1].lower()
        if local == "entry" and not in_entry:
            in_entry = True
            entry_depth = depth
            cur_entry = {"title": "", "id": "", "updated": "", "link": "", "notes": ""}
            cur_field = None
            field_buf = []
            return
        if in_entry and depth == entry_depth + 1:
            if local == "link":
                href = str(attrs.get("href") or "").strip()
                rel = str(attrs.get("rel") or "alternate").strip().lower()
                if href and (not cur_entry["link"] or rel == "alternate"):
                    cur_entry["link"] = href
            elif local in ("title", "id", "updated", "published", "content", "summary"):
                cur_field = local
                field_buf = []

    def _on_char(chunk: str) -> None:
        if cur_field is not None:
            field_buf.append(chunk)

    def _on_end(name: str) -> None:
        nonlocal depth, in_entry, entry_depth, cur_entry, cur_field, field_buf
        local = name.rsplit(":", 1)[-1].lower()
        if in_entry and cur_field is not None and depth == entry_depth + 1 and local == cur_field:
            val = "".join(field_buf).strip()
            if cur_field in ("content", "summary"):
                if val and (cur_field == "content" or not cur_entry["notes"]):
                    cur_entry["notes"] = val
            elif cur_field in ("updated", "published"):
                if val and (cur_field == "updated" or not cur_entry["updated"]):
                    cur_entry["updated"] = val
            elif cur_field in ("title", "id"):
                cur_entry[cur_field] = val
            cur_field = None
            field_buf = []
        if in_entry and depth == entry_depth and local == "entry":
            entries.append(cur_entry)
            in_entry = False
            entry_depth = 0
            cur_entry = {}
        depth -= 1

    parser = xml.parsers.expat.ParserCreate("utf-8")
    parser.StartDoctypeDeclHandler = _reject_dtd
    parser.EntityDeclHandler = _reject_dtd
    parser.UnparsedEntityDeclHandler = _reject_dtd
    parser.NotationDeclHandler = _reject_dtd
    parser.ExternalEntityRefHandler = lambda *_a, **_kw: _reject_dtd()  # type: ignore[assignment]
    parser.StartElementHandler = _on_start
    parser.CharacterDataHandler = _on_char
    parser.EndElementHandler = _on_end

    try:
        parser.Parse(data, True)
    except (xml.parsers.expat.ExpatError, ValueError) as exc:
        raise UpstreamParseError(f"Atom XML parse rejected: {exc}") from exc

    return entries


def sanitize_and_fence_notes(raw_notes: str | None, *, watch_id: str) -> dict[str, Any]:
    """Sanitize, secret-scrub, truncate (<= 2000 chars), and fence notes as ``unverified_peer``."""
    step1 = cns_security.sanitize_untrusted_text(raw_notes)
    step2 = cns_secret_patterns.redact_secrets(step1)
    step3 = cns_remote_transport.scrub_tokens(step2)
    bounded = step3[:MAX_NOTES_CHARS]
    suspicious = cns_security.scan_suspicious_content(bounded)
    fenced = cns_security.fence_untrusted(
        bounded,
        kind="upstream",
        author=watch_id,
        trust_tier="unverified_peer",
    )
    return {
        "sanitized_notes": bounded,
        "fenced_notes": fenced,
        "suspicious_warnings": suspicious,
        "hold_for_human": bool(suspicious),
    }


# ---------------------------------------------------------------------------
# Version Parsing (SemVer & CalVer) & Zero-Noise Actionability Filter
# ---------------------------------------------------------------------------


@dataclass(frozen=True, order=False)
class ParsedVersion:
    raw: str
    scheme: str  # "semver" | "calver"
    core: tuple[int, ...]
    prerelease: tuple[tuple[int, int | str], ...]
    is_prerelease: bool

    def sort_key(self) -> tuple[Any, ...]:
        # Prerelease sorts BEFORE final release (1, ()) > (0, prerelease)
        pre_flag = 0 if self.is_prerelease else 1
        return (self.core, pre_flag, self.prerelease)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, ParsedVersion):
            return NotImplemented
        return self.sort_key() < other.sort_key()

    def __le__(self, other: object) -> bool:
        if not isinstance(other, ParsedVersion):
            return NotImplemented
        return self.sort_key() <= other.sort_key()

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, ParsedVersion):
            return NotImplemented
        return self.sort_key() > other.sort_key()

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, ParsedVersion):
            return NotImplemented
        return self.sort_key() >= other.sort_key()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ParsedVersion):
            return NotImplemented
        return self.sort_key() == other.sort_key()


_PRE_PART_RE = re.compile(r"[._-]+")
_CALVER_RE = re.compile(
    r"^(?P<year>20\d{2}|19\d{2})[-.](?P<month>0?[1-9]|1[0-2])(?:[-.](?P<day>\d{1,3}))?(?:[-.](?P<micro>\d{1,4}))?"
    r"(?:(?:[-.]?(?P<pre>(?:alpha|beta|rc|dev|a|b|pre)[0-9A-Za-z._-]*)))?(?:\+[0-9A-Za-z._-]+)?$",
    re.IGNORECASE,
)
_SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)(?:\.(?P<minor>0|[1-9]\d*))?(?:\.(?P<patch>0|[1-9]\d*))?"
    r"(?:[-.](?P<pre>(?:alpha|beta|rc|dev|pre|preview|nightly)[0-9A-Za-z._-]*)|-(?P<dash_pre>[0-9A-Za-z._-]+)|(?P<pep_pre>(?:a|b|rc)[0-9]+))?"
    r"(?:\+[0-9A-Za-z._-]+)?$",
    re.IGNORECASE,
)


def _strip_version_prefix(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    # Strip npm/git package tags like "@scope/pkg@1.2.3" or "pkg@1.2.3"
    if "@" in s:
        tail = s.rsplit("@", 1)[-1].strip()
        if tail and any(ch.isdigit() for ch in tail):
            s = tail
    # Strip common tag prefixes like "release-1.2.3", "ver-1.2.3", "v1.2.3"
    s = re.sub(r"^(?:release|rel|version|ver)[-_.:/ ]+", "", s, flags=re.IGNORECASE)
    if s.lower().startswith("v") and len(s) > 1 and s[1].isdigit():
        s = s[1:]
    # Strip ISO timestamp suffix on CalVer like "2025-06-18T12:00:00Z"
    m_iso = re.match(r"^(20\d{2}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}", s)
    if m_iso:
        s = m_iso.group(1)
    return s.strip()


def _parse_prerelease_tuple(pre_str: str | None) -> tuple[tuple[int, int | str], ...]:
    if not pre_str:
        return ()
    parts: list[tuple[int, int | str]] = []
    for tok in _PRE_PART_RE.split(pre_str.strip()):
        if not tok:
            continue
        if tok.isdigit():
            parts.append((0, int(tok)))
        else:
            # Split alpha/beta/rc + trailing number like rc1 -> ("rc", 1)
            m = re.match(r"^([a-zA-Z]+)(\d+)$", tok)
            if m:
                parts.append((1, m.group(1).lower()))
                parts.append((0, int(m.group(2))))
            else:
                parts.append((1, tok.lower()))
    return tuple(parts)


def parse_version(raw: str | None, *, scheme: str = "auto") -> ParsedVersion | None:
    """Parse SemVer or CalVer version strings (with optional ``v``/``pkg@``/``release-`` prefixes)."""
    if scheme not in VERSION_SCHEMES:
        raise UpstreamConfigError(f"Unsupported version_scheme {scheme!r}")
    if not raw or not isinstance(raw, str):
        return None
    cleaned = _strip_version_prefix(raw)
    if not cleaned:
        return None

    if scheme in ("auto", "calver"):
        m_cal = _CALVER_RE.fullmatch(cleaned)
        if m_cal:
            year = int(m_cal.group("year"))
            month = int(m_cal.group("month"))
            day = int(m_cal.group("day") or 0)
            micro = int(m_cal.group("micro") or 0)
            pre_raw = m_cal.group("pre")
            if scheme == "calver" or year >= 2000:
                return ParsedVersion(
                    raw=raw.strip(),
                    scheme="calver",
                    core=(year, month, day, micro),
                    prerelease=_parse_prerelease_tuple(pre_raw),
                    is_prerelease=bool(pre_raw),
                )

    if scheme in ("auto", "semver"):
        m_sem = _SEMVER_RE.fullmatch(cleaned)
        if m_sem:
            major = int(m_sem.group("major"))
            minor = int(m_sem.group("minor") or 0)
            patch = int(m_sem.group("patch") or 0)
            pre_raw = m_sem.group("pre") or m_sem.group("dash_pre") or m_sem.group("pep_pre")
            return ParsedVersion(
                raw=raw.strip(),
                scheme="semver",
                core=(major, minor, patch),
                prerelease=_parse_prerelease_tuple(pre_raw),
                is_prerelease=bool(pre_raw),
            )

    return None


def _extract_version_from_text(text: str) -> str | None:
    if not text:
        return None
    # Match CalVer or SemVer token in a title or tag
    m = re.search(
        r"\b(?:[A-Za-z0-9._-]+@)?v?(20\d{2}[-.](?:0?[1-9]|1[0-2])[-.]\d{1,3}(?:[-.]\d{1,4})?|[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:[-.][A-Za-z0-9._-]+)?)\b",
        text,
    )
    if m:
        return m.group(0)
    return None


def match_breaking_signals(
    notes_text: str,
    breaking_keywords: Sequence[str] = DEFAULT_BREAKING_KEYWORDS,
    *,
    yanked: bool = False,
    deprecated: bool = False,
) -> list[str]:
    """Return deduplicated matched breaking/deprecation/yank/CVE signal tokens."""
    signals: list[str] = []
    seen: set[str] = set()
    if yanked:
        signals.append("yanked")
        seen.add("yanked")
    if deprecated:
        signals.append("deprecated")
        seen.add("deprecated")
    low = (notes_text or "").lower()
    if low:
        for kw in breaking_keywords:
            clean_kw = str(kw or "").strip().lower()
            if not clean_kw or clean_kw in seen:
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(clean_kw)}(?![a-z0-9])", low):
                seen.add(clean_kw)
                signals.append(clean_kw)
    return signals


def evaluate_actionability(
    *,
    latest_version: str | None,
    last_audited_version: str | None,
    version_scheme: str = "auto",
    filter_mode: str = "major_minor",
    breaking_keywords: Sequence[str] = DEFAULT_BREAKING_KEYWORDS,
    sanitized_notes: str = "",
    yanked: bool = False,
    deprecated: bool = False,
    canary_status: str | None = None,
    default_severity: str = "P2",
) -> dict[str, Any]:
    """Apply the Zero-Noise Actionability Filter to an upstream release check."""
    if filter_mode not in FILTER_MODES:
        raise UpstreamConfigError(f"Unsupported filter_mode {filter_mode!r}")

    canary_norm = str(canary_status or "").strip().lower()
    canary_failed = canary_norm == "failed"
    signals = match_breaking_signals(
        sanitized_notes,
        breaking_keywords,
        yanked=yanked,
        deprecated=deprecated,
    )

    latest_parsed = parse_version(latest_version, scheme=version_scheme) if latest_version else None
    audited_parsed = parse_version(last_audited_version, scheme=version_scheme) if last_audited_version else None

    if latest_version and latest_parsed is None:
        return {
            "status": "error",
            "actionable": False,
            "reason": "unparseable_latest_version",
            "bump_kind": "unknown",
            "severity": default_severity,
            "matched_signals": signals,
        }

    # Immediate escalations regardless of bump size: canary failure, yanked, deprecated, breaking keywords
    if canary_failed:
        return {
            "status": "actionable_drift",
            "actionable": True,
            "reason": "canary_failed",
            "bump_kind": "canary_failed",
            "severity": "P1",
            "matched_signals": signals,
        }
    if yanked or deprecated:
        return {
            "status": "actionable_drift",
            "actionable": True,
            "reason": "yanked" if yanked else "deprecated",
            "bump_kind": "yanked" if yanked else "deprecated",
            "severity": "P1",
            "matched_signals": signals,
        }

    if not latest_parsed:
        return {
            "status": "error",
            "actionable": False,
            "reason": "no_version_found",
            "bump_kind": "unknown",
            "severity": default_severity,
            "matched_signals": signals,
        }

    if audited_parsed is not None and latest_parsed <= audited_parsed:
        return {
            "status": "checked_clean",
            "actionable": False,
            "reason": "up_to_date",
            "bump_kind": "none",
            "severity": default_severity,
            "matched_signals": signals,
        }

    # Determine bump_kind
    if audited_parsed is None:
        bump_kind = "minor"
    elif latest_parsed.scheme == "calver" or audited_parsed.scheme == "calver":
        l_core = latest_parsed.core
        a_core = audited_parsed.core
        if l_core[0] > a_core[0]:
            bump_kind = "major"
        else:
            bump_kind = "calver"
    else:
        l_maj, l_min, l_pat = latest_parsed.core[:3]
        a_maj, a_min, a_pat = audited_parsed.core[:3]
        if l_maj > a_maj:
            bump_kind = "major"
        elif l_min > a_min:
            bump_kind = "minor"
        else:
            bump_kind = "patch"

    if signals:
        return {
            "status": "actionable_drift",
            "actionable": True,
            "reason": "breaking_signal",
            "bump_kind": bump_kind,
            "severity": "P1",
            "matched_signals": signals,
        }

    if filter_mode == "breaking_only":
        return {
            "status": "checked_clean",
            "actionable": False,
            "reason": "suppressed_non_breaking",
            "bump_kind": bump_kind,
            "severity": default_severity,
            "matched_signals": signals,
        }

    if filter_mode == "major_only":
        if bump_kind == "major":
            return {
                "status": "actionable_drift",
                "actionable": True,
                "reason": "major_bump",
                "bump_kind": bump_kind,
                "severity": "P1",
                "matched_signals": signals,
            }
        return {
            "status": "checked_clean",
            "actionable": False,
            "reason": f"suppressed_{bump_kind}",
            "bump_kind": bump_kind,
            "severity": default_severity,
            "matched_signals": signals,
        }

    if filter_mode == "major_minor":
        if bump_kind == "patch":
            return {
                "status": "checked_clean",
                "actionable": False,
                "reason": "suppressed_patch",
                "bump_kind": bump_kind,
                "severity": default_severity,
                "matched_signals": signals,
            }
        sev = "P1" if bump_kind == "major" else ("P1" if default_severity == "P1" else "P2")
        return {
            "status": "actionable_drift",
            "actionable": True,
            "reason": f"{bump_kind}_bump",
            "bump_kind": bump_kind,
            "severity": sev,
            "matched_signals": signals,
        }

    # filter_mode == "all"
    sev = "P1" if bump_kind == "major" else ("P1" if default_severity == "P1" else "P2")
    return {
        "status": "actionable_drift",
        "actionable": True,
        "reason": f"{bump_kind}_bump",
        "bump_kind": bump_kind,
        "severity": sev,
        "matched_signals": signals,
    }


# ---------------------------------------------------------------------------
# Payload Extractors per source_type
# ---------------------------------------------------------------------------


def _extract_json_selector(obj: Any, selector: str | None) -> Any:
    if not selector:
        return None
    cur = obj
    for part in str(selector).split("."):
        part = part.strip()
        if not part:
            continue
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return cur


def _extract_from_payload(
    watch: Mapping[str, Any],
    raw_bytes: bytes,
) -> dict[str, Any]:
    source_type = str(watch["source_type"])
    scheme = str(watch.get("version_scheme") or "auto")
    include_pre = bool(watch.get("include_prereleases", False))
    selector = watch.get("version_selector")

    if source_type == "github_releases_atom":
        entries = parse_atom_feed(raw_bytes)
        chosen: dict[str, Any] | None = None
        chosen_ver: str | None = None
        for entry in entries:
            link = str(entry.get("link") or "")
            tag_from_link = ""
            if "/releases/tag/" in link:
                tag_from_link = urllib.parse.unquote(link.split("/releases/tag/", 1)[-1].split("?", 1)[0].strip("/"))
            cand_raw = tag_from_link or _extract_version_from_text(str(entry.get("title") or "")) or str(entry.get("id") or "").rsplit("/", 1)[-1]
            parsed = parse_version(cand_raw, scheme=scheme)
            if parsed is None:
                continue
            if parsed.is_prerelease and not include_pre:
                continue
            chosen = entry
            chosen_ver = cand_raw
            break
        if chosen is None:
            raise UpstreamParseError("No matching release entry found in Atom feed")
        return {
            "latest_version": chosen_ver,
            "notes": f"{chosen.get('title', '')}\n{chosen.get('notes', '')}".strip(),
            "yanked": False,
            "deprecated": False,
        }

    if source_type in ("pypi_json", "npm_registry", "https_json"):
        if len(raw_bytes) > MAX_FEED_BYTES:
            raise UpstreamParseError(f"JSON payload exceeds {MAX_FEED_BYTES} bytes limit")
        try:
            data = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UpstreamParseError(f"Invalid JSON payload: {exc}") from exc
        if not isinstance(data, dict):
            raise UpstreamParseError("Upstream JSON root must be an object")

        if source_type == "pypi_json":
            info = data.get("info") if isinstance(data.get("info"), dict) else {}
            releases = data.get("releases") if isinstance(data.get("releases"), dict) else {}
            latest_ver: str | None = None
            info_ver = str(info.get("version") or "").strip() if info else ""
            if info_ver:
                pv = parse_version(info_ver, scheme=scheme)
                if pv is not None and (include_pre or not pv.is_prerelease):
                    latest_ver = info_ver
            if latest_ver is None and releases:
                best_pv: ParsedVersion | None = None
                for ver_str in releases:
                    pv = parse_version(str(ver_str), scheme=scheme)
                    if pv is None or (pv.is_prerelease and not include_pre):
                        continue
                    if best_pv is None or pv > best_pv:
                        best_pv = pv
                        latest_ver = str(ver_str)
            if not latest_ver:
                raise UpstreamParseError("PyPI JSON missing usable version")
            rel_files = releases.get(latest_ver) if isinstance(releases.get(latest_ver), list) else []
            yanked = bool(info.get("yanked", False)) or (
                bool(rel_files) and all(isinstance(f, dict) and bool(f.get("yanked", False)) for f in rel_files)
            )
            yank_reasons = [
                str(f.get("yanked_reason") or "").strip()
                for f in rel_files
                if isinstance(f, dict) and f.get("yanked_reason")
            ]
            notes = "\n".join(
                bit for bit in (str(info.get("summary") or ""), *yank_reasons) if bit
            )
            return {
                "latest_version": latest_ver,
                "notes": notes,
                "yanked": yanked,
                "deprecated": False,
            }

        if source_type == "npm_registry":
            dist_tags = data.get("dist-tags") if isinstance(data.get("dist-tags"), dict) else {}
            versions = data.get("versions") if isinstance(data.get("versions"), dict) else {}
            latest_ver = str(dist_tags.get("latest") or data.get("version") or "").strip() or None
            if include_pre and dist_tags:
                best_pv = parse_version(latest_ver, scheme=scheme) if latest_ver else None
                for tag_ver in dist_tags.values():
                    pv = parse_version(str(tag_ver), scheme=scheme)
                    if pv is not None and (best_pv is None or pv > best_pv):
                        best_pv = pv
                        latest_ver = str(tag_ver)
            if not latest_ver:
                raise UpstreamParseError("npm registry JSON missing dist-tags.latest / version")
            pv = parse_version(latest_ver, scheme=scheme)
            if pv is not None and pv.is_prerelease and not include_pre:
                # Fall back to newest non-prerelease in versions
                best_non: ParsedVersion | None = None
                chosen_non: str | None = None
                for vkey in versions:
                    cpv = parse_version(str(vkey), scheme=scheme)
                    if cpv is not None and not cpv.is_prerelease and (best_non is None or cpv > best_non):
                        best_non = cpv
                        chosen_non = str(vkey)
                if chosen_non is None:
                    raise UpstreamParseError("Only prerelease npm versions available while include_prereleases=false")
                latest_ver = chosen_non
            ver_meta = versions.get(latest_ver) if isinstance(versions.get(latest_ver), dict) else data
            dep_val = ver_meta.get("deprecated") if isinstance(ver_meta, dict) else None
            deprecated = bool(dep_val)
            notes = str(dep_val) if isinstance(dep_val, str) else str(ver_meta.get("description") or "")
            return {
                "latest_version": latest_ver,
                "notes": notes,
                "yanked": False,
                "deprecated": deprecated,
            }

        # https_json
        raw_ver: Any = _extract_json_selector(data, selector) if selector else None
        if raw_ver is None:
            for key in ("tag_name", "version", "latest", "name"):
                if key in data and data[key]:
                    raw_ver = data[key]
                    break
        latest_ver = str(raw_ver or "").strip() or None
        if not latest_ver:
            raise UpstreamParseError("https_json payload missing version")
        pv = parse_version(latest_ver, scheme=scheme)
        if pv is not None and pv.is_prerelease and not include_pre:
            raise UpstreamParseError("Latest https_json version is a prerelease and include_prereleases=false")
        notes = ""
        for nkey in ("body", "notes", "release_notes", "changelog", "description", "summary"):
            if isinstance(data.get(nkey), str) and data[nkey].strip():
                notes = data[nkey]
                break
        return {
            "latest_version": latest_ver,
            "notes": notes,
            "yanked": bool(data.get("yanked", False)),
            "deprecated": bool(data.get("deprecated", False)),
        }

    # https_changelog
    try:
        text = raw_bytes.decode("utf-8", errors="replace")
    except Exception as exc:
        raise UpstreamParseError(f"Failed to decode changelog text: {exc}") from exc

    lines = text.splitlines()
    found_ver: str | None = None
    section_lines: list[str] = []
    heading_re = re.compile(r"^\s{0,3}(?:#{1,4}\s+|\[)?v?(20\d{2}[-.]\d{1,2}(?:[-.]\d{1,3})?|\d+\.\d+(?:\.\d+)?(?:[-.][A-Za-z0-9._-]+)?)\b")
    for line in lines:
        if found_ver is None:
            if selector and selector in line:
                cand = _extract_version_from_text(line)
            else:
                m = heading_re.match(line)
                cand = m.group(1) if m else None
            if cand:
                pv = parse_version(cand, scheme=scheme)
                if pv is not None and (include_pre or not pv.is_prerelease):
                    found_ver = cand
                    section_lines.append(line)
        else:
            if heading_re.match(line) and len(section_lines) > 0:
                break
            section_lines.append(line)
            if len("\n".join(section_lines)) >= MAX_NOTES_CHARS:
                break
    if not found_ver:
        raise UpstreamParseError("No version heading found in https_changelog payload")
    return {
        "latest_version": found_ver,
        "notes": "\n".join(section_lines),
        "yanked": False,
        "deprecated": False,
    }


# ---------------------------------------------------------------------------
# Manifest Loading & Normalization
# ---------------------------------------------------------------------------


def _manifest_path_for_read(repo_root: Path) -> Path:
    return cns_config.resolve_runtime_file(repo_root, "upstream_watch.yaml")


def _assert_no_symlink_manifest_path(repo_root: Path, path: Path) -> None:
    if repo_root.is_symlink():
        raise UpstreamConfigError(f"Refusing symlinked repo root: {repo_root}")
    if path.parent.is_symlink():
        raise UpstreamConfigError(f"Refusing symlinked upstream_watch directory: {path.parent}")
    if path.is_symlink():
        raise UpstreamConfigError(f"Refusing symlinked upstream_watch manifest: {path}")
    real_root = Path(os.path.realpath(repo_root))
    if path.exists():
        real_path = Path(os.path.realpath(path))
        if not real_path.is_relative_to(real_root):
            raise UpstreamConfigError(f"upstream_watch manifest escapes repo root: {path}")


def _default_manifest(*, config_path: str | None = None, exists: bool = False) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "exists": exists,
        "config_path": config_path,
        "enabled": False,
        "remediation_mode": "report_only",
        "check_interval_hours": DEFAULT_CHECK_INTERVAL_HOURS,
        "include_prereleases": False,
        "card_severity_default": "P2",
        "watches": [],
        "clamped_off": False,
        "clamped_mode": False,
    }


def _coerce_bool_strict(val: Any, field: str) -> bool:
    if isinstance(val, bool):
        return val
    raise UpstreamConfigError(f"{field} must be a boolean, got {type(val).__name__}")


def _clamp_check_interval(val: Any) -> int:
    if val is None:
        return DEFAULT_CHECK_INTERVAL_HOURS
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise UpstreamConfigError(f"check_interval_hours must be numeric, got {type(val).__name__}")
    iv = int(val)
    return max(MIN_CHECK_INTERVAL_HOURS, min(MAX_CHECK_INTERVAL_HOURS, iv))


def _normalize_watch(
    raw: Any,
    index: int,
    *,
    repo_root: Path,
    top_enabled: bool,
    default_include_prereleases: bool,
    default_severity: str,
    strict_boundaries: bool,
) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise UpstreamConfigError(f"watches[{index}] must be a YAML mapping")
    wid = str(raw.get("id") or "").strip()
    if not wid or not WATCH_ID_RE.fullmatch(wid):
        raise UpstreamConfigError(
            f"watches[{index}].id {wid!r} invalid; must match {WATCH_ID_RE.pattern}"
        )
    display_name = str(raw.get("display_name") or wid).strip()
    if not display_name:
        raise UpstreamConfigError(f"watches[{index}] ({wid}) has empty display_name")
    source_type = str(raw.get("source_type") or "").strip()
    if source_type not in SOURCE_TYPES:
        raise UpstreamConfigError(
            f"watches[{index}] ({wid}) has unsupported source_type {source_type!r}; "
            f"expected one of {', '.join(SOURCE_TYPES)}"
        )
    url = str(raw.get("url") or "").strip()
    if not url:
        raise UpstreamConfigError(f"watches[{index}] ({wid}) is missing 'url'")

    version_scheme = str(raw.get("version_scheme") or "auto").strip().lower()
    if version_scheme not in VERSION_SCHEMES:
        raise UpstreamConfigError(
            f"watches[{index}] ({wid}) has unsupported version_scheme {version_scheme!r}"
        )
    filter_mode = str(raw.get("filter_mode") or "major_minor").strip().lower()
    if filter_mode not in FILTER_MODES:
        raise UpstreamConfigError(
            f"watches[{index}] ({wid}) has unsupported filter_mode {filter_mode!r}"
        )
    include_pre = (
        _coerce_bool_strict(raw["include_prereleases"], f"watches[{index}].include_prereleases")
        if "include_prereleases" in raw and raw["include_prereleases"] is not None
        else default_include_prereleases
    )
    severity = str(raw.get("severity") or default_severity).strip().upper()
    if severity not in SEVERITIES:
        raise UpstreamConfigError(
            f"watches[{index}] ({wid}) has unsupported severity {severity!r}; expected P1 or P2"
        )

    raw_kws = raw.get("breaking_keywords")
    if raw_kws is None:
        breaking_keywords = list(DEFAULT_BREAKING_KEYWORDS)
    elif isinstance(raw_kws, (list, tuple)):
        breaking_keywords = [str(k).strip().lower() for k in raw_kws if str(k or "").strip()]
    else:
        raise UpstreamConfigError(f"watches[{index}] ({wid}) breaking_keywords must be a list")

    raw_adapters = raw.get("owned_adapters")
    if strict_boundaries:
        owned_adapters = validate_owned_adapters(repo_root, raw_adapters)
    else:
        if not isinstance(raw_adapters, (list, tuple)):
            owned_adapters = []
        else:
            owned_adapters = [str(a) for a in raw_adapters]

    watch_enabled = (
        _coerce_bool_strict(raw["enabled"], f"watches[{index}].enabled")
        if "enabled" in raw and raw["enabled"] is not None
        else True
    )
    if not top_enabled:
        watch_enabled = False

    last_audited = raw.get("last_audited_version")
    last_audited_str = str(last_audited).strip() if last_audited is not None else ""
    version_selector = str(raw["version_selector"]).strip() if raw.get("version_selector") is not None else None
    canary_status = str(raw["canary_status"]).strip().lower() if raw.get("canary_status") is not None else None
    raw_priv = raw.get("private")
    is_private = _coerce_bool_strict(raw_priv, f"watches[{index}].private") if raw_priv is not None else False
    vis_raw = str(raw.get("visibility") or ("private" if is_private else "public")).strip().lower()
    if vis_raw in ("private", "repo_private", "local_private"):
        is_private = True
    elif vis_raw != "public":
        raise UpstreamConfigError(
            f"watches[{index}] ({wid}) has unsupported visibility {vis_raw!r}; expected public or private"
        )

    return {
        "id": wid,
        "display_name": display_name,
        "source_type": source_type,
        "url": url,
        "last_audited_version": last_audited_str,
        "version_scheme": version_scheme,
        "filter_mode": filter_mode,
        "include_prereleases": include_pre,
        "breaking_keywords": breaking_keywords,
        "owned_adapters": owned_adapters,
        "severity": severity,
        "version_selector": version_selector or None,
        "enabled": watch_enabled,
        "canary_status": canary_status or None,
        "private": is_private,
        "visibility": vis_raw,
    }


def load_upstream_watch_manifest(
    repo_root: Path | str,
    *,
    strict_boundaries: bool = False,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load ``cns/upstream_watch.yaml`` (or legacy ``eos/upstream_watch.yaml``) with zero network calls."""
    root = Path(repo_root).expanduser().resolve()
    manifest_path = _manifest_path_for_read(root)
    _assert_no_symlink_manifest_path(root, manifest_path)

    policy_clamp = cns_config.load_upstream_watch_config(root, master_policy=master_policy)

    if not manifest_path.exists():
        out = _default_manifest(config_path=str(manifest_path), exists=False)
        out["clamped_off"] = bool(policy_clamp.get("clamped_off"))
        out["clamped_mode"] = bool(policy_clamp.get("clamped_mode"))
        return out
    if not manifest_path.is_file():
        raise UpstreamConfigError(f"upstream_watch manifest is not a regular file: {manifest_path}")

    try:
        raw_text = manifest_path.read_text(encoding="utf-8")
        loaded = cns_config.yaml_safe_load(raw_text)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise UpstreamConfigError(f"Failed to parse {manifest_path}: {exc}") from exc

    if loaded is None:
        out = _default_manifest(config_path=str(manifest_path), exists=True)
        out["clamped_off"] = bool(policy_clamp.get("clamped_off"))
        out["clamped_mode"] = bool(policy_clamp.get("clamped_mode"))
        return out
    if not isinstance(loaded, dict):
        raise UpstreamConfigError(f"{manifest_path} must be a YAML mapping, got {type(loaded).__name__}")

    schema_ver = loaded.get("schema_version", SCHEMA_VERSION)
    if isinstance(schema_ver, bool) or not isinstance(schema_ver, int) or schema_ver != SCHEMA_VERSION:
        raise UpstreamConfigError(f"Unsupported upstream_watch schema_version {schema_ver!r} (expected {SCHEMA_VERSION})")

    if "upstream_watch" in loaded:
        if loaded["upstream_watch"] is None:
            section: dict[str, Any] = {}
        elif isinstance(loaded["upstream_watch"], dict):
            section = dict(loaded["upstream_watch"])
        else:
            raise UpstreamConfigError("upstream_watch block must be a mapping")
    else:
        # Graceful flat top-level schema acceptance
        section = dict(loaded)

    enabled = (
        _coerce_bool_strict(section["enabled"], "upstream_watch.enabled")
        if "enabled" in section and section["enabled"] is not None
        else False
    )

    raw_mode = section.get("remediation_mode", "report_only")
    if not isinstance(raw_mode, str) or raw_mode.strip() not in REMEDIATION_MODES:
        raise UpstreamConfigError(
            f"Unsupported remediation_mode {raw_mode!r}; expected one of {', '.join(REMEDIATION_MODES)}"
        )
    remediation_mode = raw_mode.strip()

    clamped_off = False
    if policy_clamp.get("clamped_off"):
        enabled = False
        clamped_off = True

    clamped_mode = False
    max_mode = str(policy_clamp.get("remediation_mode") or "autopilot_patch")
    mode_rank = {m: idx for idx, m in enumerate(REMEDIATION_MODES)}
    if max_mode in mode_rank and mode_rank[max_mode] < mode_rank[remediation_mode]:
        remediation_mode = max_mode
        clamped_mode = True
    if clamped_off:
        remediation_mode = "report_only"

    check_interval_hours = _clamp_check_interval(section.get("check_interval_hours"))
    include_prereleases = (
        _coerce_bool_strict(section["include_prereleases"], "upstream_watch.include_prereleases")
        if "include_prereleases" in section and section["include_prereleases"] is not None
        else False
    )
    card_severity_default = str(section.get("card_severity_default") or "P2").strip().upper()
    if card_severity_default not in SEVERITIES:
        raise UpstreamConfigError(
            f"Unsupported card_severity_default {card_severity_default!r}; expected P1 or P2"
        )

    raw_watches = section.get("watches")
    if raw_watches is None:
        watch_list: list[Any] = []
    elif isinstance(raw_watches, list):
        watch_list = raw_watches
    else:
        raise UpstreamConfigError("upstream_watch.watches must be a list")

    watches: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(watch_list):
        norm_w = _normalize_watch(
            item,
            idx,
            repo_root=root,
            top_enabled=enabled,
            default_include_prereleases=include_prereleases,
            default_severity=card_severity_default,
            strict_boundaries=strict_boundaries,
        )
        if norm_w["id"] in seen_ids:
            raise UpstreamConfigError(f"Duplicate upstream watch id: {norm_w['id']!r}")
        seen_ids.add(norm_w["id"])
        watches.append(norm_w)

    return {
        "schema_version": SCHEMA_VERSION,
        "exists": True,
        "config_path": str(manifest_path),
        "enabled": enabled,
        "remediation_mode": remediation_mode,
        "check_interval_hours": check_interval_hours,
        "include_prereleases": include_prereleases,
        "card_severity_default": card_severity_default,
        "watches": watches,
        "clamped_off": clamped_off,
        "clamped_mode": clamped_mode,
    }


def _scan_project_upstream_candidates(repo_root: Path) -> list[dict[str, str]]:
    """Read-only scan of user's own project files (never cns/, eos/, or framework/) for init hints."""
    candidates: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def _add(source_file: str, name: str, kind: str) -> None:
        key = (source_file, name)
        if name and key not in seen and len(candidates) < 40:
            seen.add(key)
            candidates.append({"source_file": source_file, "name": name, "kind": kind})

    for rel in ("cns_openapi.yaml", "cns_openapi.yml", "cns_openapi.json", "openapi.yaml", "openapi.yml", "openapi.json"):
        p = repo_root / rel
        if p.is_file() and not p.is_symlink():
            _add(rel, p.stem, "openapi_spec")

    pkg_json = repo_root / "package.json"
    if pkg_json.is_file() and not pkg_json.is_symlink():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
            if isinstance(data, dict):
                for section in ("dependencies", "devDependencies", "peerDependencies"):
                    deps = data.get(section)
                    if isinstance(deps, dict):
                        for dep_name in sorted(deps.keys())[:20]:
                            _add("package.json", str(dep_name), "npm_dependency")
        except (OSError, json.JSONDecodeError):
            pass

    py_toml = repo_root / "pyproject.toml"
    if py_toml.is_file() and not py_toml.is_symlink():
        try:
            raw_txt = py_toml.read_text(encoding="utf-8", errors="replace")
            if _tomllib is not None:
                parsed = _tomllib.loads(raw_txt)
                proj = parsed.get("project") if isinstance(parsed, dict) else None
                deps = proj.get("dependencies") if isinstance(proj, dict) else None
                if isinstance(deps, list):
                    for dep in deps[:20]:
                        pkg = re.split(r"[<>=!~;\[\s]", str(dep).strip(), maxsplit=1)[0]
                        if pkg:
                            _add("pyproject.toml", pkg, "python_dependency")
            else:
                for line in raw_txt.splitlines():
                    m = re.match(r'^\s*"([A-Za-z0-9._-]+)', line)
                    if m:
                        _add("pyproject.toml", m.group(1), "python_dependency")
        except (OSError, ValueError):
            pass

    req_txt = repo_root / "requirements.txt"
    if req_txt.is_file() and not req_txt.is_symlink():
        try:
            for line in req_txt.read_text(encoding="utf-8", errors="replace").splitlines()[:40]:
                clean = line.strip()
                if not clean or clean.startswith(("#", "-")):
                    continue
                pkg = re.split(r"[<>=!~;\[\s]", clean, maxsplit=1)[0]
                if pkg:
                    _add("requirements.txt", pkg, "python_dependency")
        except OSError:
            pass

    return candidates


def init_upstream_watch_manifest(
    repo_root: Path | str,
    *,
    write: bool = False,
    enabled: bool = False,
    remediation_mode: str = "report_only",
) -> dict[str, Any]:
    """Generate (and optionally write) a clean opt-in-disabled ``cns/upstream_watch.yaml``."""
    if remediation_mode not in REMEDIATION_MODES:
        raise UpstreamConfigError(
            f"Unsupported remediation_mode {remediation_mode!r}; expected one of {', '.join(REMEDIATION_MODES)}"
        )
    root = Path(repo_root).expanduser().resolve()
    target = _manifest_path_for_read(root)
    _assert_no_symlink_manifest_path(root, target)
    detected_candidates = _scan_project_upstream_candidates(root)

    payload = {
        "schema_version": SCHEMA_VERSION,
        "upstream_watch": {
            "enabled": bool(enabled),
            "remediation_mode": remediation_mode,
            "check_interval_hours": DEFAULT_CHECK_INTERVAL_HOURS,
            "include_prereleases": False,
            "card_severity_default": "P2",
            "watches": [],
        },
    }
    yaml_preview = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)

    if not write:
        return {
            "ok": True,
            "written": False,
            "dry_run": True,
            "already_exists": target.exists(),
            "path": str(target),
            "yaml": yaml_preview,
            "detected_candidates": detected_candidates,
        }

    if target.exists():
        return {
            "ok": True,
            "written": False,
            "dry_run": False,
            "already_exists": True,
            "path": str(target),
            "yaml": target.read_text(encoding="utf-8"),
            "detected_candidates": detected_candidates,
        }

    atomic_write_yaml(target, payload, sort_keys=False)
    return {
        "ok": True,
        "written": True,
        "dry_run": False,
        "already_exists": False,
        "path": str(target),
        "yaml": yaml_preview,
        "detected_candidates": detected_candidates,
    }


# ---------------------------------------------------------------------------
# Local 0o600 State Storage (.cns-local/upstream_state.json) & Non-Nested Lock
# ---------------------------------------------------------------------------


def upstream_state_dir(repo_root: Path | str) -> Path:
    root = Path(repo_root).expanduser().resolve()
    return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")


def upstream_state_path(repo_root: Path | str) -> Path:
    return upstream_state_dir(repo_root) / "upstream_state.json"


def upstream_lock_path(repo_root: Path | str) -> Path:
    return upstream_state_dir(repo_root) / "upstream_watch.lock"


def _inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _INPROC_LOCKS_GUARD:
        lock = _INPROC_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INPROC_LOCKS[key] = lock
        return lock


@contextlib.contextmanager
def _upstream_watch_lock(repo_root: Path | str) -> Iterator[None]:
    """Acquire non-nested ``.cns-local/upstream_watch.lock`` (never nested with epic/board locks)."""
    lock_file = upstream_lock_path(repo_root)
    state_dir = lock_file.parent
    if state_dir.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked state directory: {state_dir}")
    state_dir.mkdir(parents=True, exist_ok=True)
    if lock_file.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked upstream lock file: {lock_file}")

    inproc = _inproc_lock_for(lock_file)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(str(lock_file), flags, 0o600)
        except OSError as exc:
            raise UpstreamStorageError(f"Failed to open upstream_watch.lock: {exc}") from exc
        try:
            if os.name != "nt" and hasattr(os, "fchmod"):
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX)
            try:
                yield
            finally:
                if _fcntl is not None:
                    try:
                        _fcntl.flock(fd, _fcntl.LOCK_UN)
                    except OSError:
                        pass
        finally:
            try:
                os.close(fd)
            except OSError:
                pass


def _default_state() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "last_check_epoch": None,
        "entries": {},
        "recent_checks": [],
    }


def _read_state_unlocked(repo_root: Path | str) -> dict[str, Any]:
    state_dir = upstream_state_dir(repo_root)
    if state_dir.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked state directory: {state_dir}")
    state_file = upstream_state_path(repo_root)
    if state_file.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked upstream_state.json: {state_file}")
    if not state_file.exists():
        return _default_state()

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(state_file), flags)
    except OSError as exc:
        raise UpstreamStorageError(f"Cannot read {state_file}: {exc}") from exc
    fh = None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise UpstreamStorageError(f"{state_file} is not a regular file")
        fh = os.fdopen(fd, "r", encoding="utf-8")
        with fh:
            raw_text = fh.read()
    except UpstreamStorageError:
        raise
    except (OSError, UnicodeDecodeError) as exc:
        raise UpstreamStorageError(f"Failed reading {state_file}: {exc}") from exc
    finally:
        if fh is None:
            try:
                os.close(fd)
            except OSError:
                pass

    if not raw_text.strip():
        return _default_state()
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise UpstreamStorageError(f"Corrupt JSON in {state_file}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise UpstreamStorageError(f"{state_file} must contain a JSON object")

    entries = parsed.get("entries") if isinstance(parsed.get("entries"), dict) else {}
    recent = parsed.get("recent_checks") if isinstance(parsed.get("recent_checks"), list) else []
    return {
        "schema_version": SCHEMA_VERSION,
        "last_check_epoch": parsed.get("last_check_epoch"),
        "entries": dict(entries),
        "recent_checks": list(recent)[-MAX_RECENT_CHECKS:],
    }


def _sanitize_state_entry(entry: Mapping[str, Any]) -> dict[str, Any]:
    """Build a strict state entry guaranteed never to persist raw release note bodies."""
    allowed_status = entry.get("status")
    if allowed_status not in ("checked_clean", "actionable_drift", "error"):
        allowed_status = "error"
    raw_sigs = entry.get("matched_signals")
    sigs = [str(s)[:64] for s in raw_sigs] if isinstance(raw_sigs, list) else []
    raw_swc = entry.get("suspicious_warning_count", 0)
    if isinstance(raw_swc, bool) or not isinstance(raw_swc, (int, float)):
        suspicious_warning_count = 0
    else:
        suspicious_warning_count = max(0, int(raw_swc))
    hold_for_human = bool(entry.get("hold_for_human", False)) or suspicious_warning_count > 0
    return {
        "last_checked_epoch": entry.get("last_checked_epoch"),
        "etag": str(entry["etag"])[:256] if entry.get("etag") else None,
        "last_modified": str(entry["last_modified"])[:128] if entry.get("last_modified") else None,
        "latest_seen_version": str(entry["latest_seen_version"])[:128] if entry.get("latest_seen_version") else None,
        "last_audited_version": str(entry["last_audited_version"])[:128] if entry.get("last_audited_version") else None,
        "status": allowed_status,
        "reason": str(entry.get("reason") or "")[:128],
        "bump_kind": str(entry.get("bump_kind") or "none")[:64],
        "matched_signals": sigs,
        "hold_for_human": hold_for_human,
        "suspicious_warning_count": suspicious_warning_count,
        "last_card_id": str(entry["last_card_id"])[:128] if entry.get("last_card_id") else None,
        "last_card_version": str(entry["last_card_version"])[:128] if entry.get("last_card_version") else None,
        "last_remediated_version": str(entry["last_remediated_version"])[:128] if entry.get("last_remediated_version") else None,
        "last_remediation_mode": str(entry["last_remediation_mode"])[:32] if entry.get("last_remediation_mode") else None,
        "last_remediation_decision": str(entry["last_remediation_decision"])[:64] if entry.get("last_remediation_decision") else None,
        "acked_at": str(entry["acked_at"])[:64] if entry.get("acked_at") else None,
        "acked_by": str(entry["acked_by"])[:64] if entry.get("acked_by") else None,
        "ack_note": str(entry["ack_note"])[:256] if entry.get("ack_note") else None,
        "canary_status": str(entry["canary_status"])[:64] if entry.get("canary_status") else None,
    }


def _write_state_unlocked(repo_root: Path | str, state: Mapping[str, Any]) -> Path:
    state_dir = upstream_state_dir(repo_root)
    if state_dir.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked state directory: {state_dir}")
    state_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(state_dir, 0o700)
        except OSError:
            pass
    state_file = upstream_state_path(repo_root)
    if state_file.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked upstream_state.json: {state_file}")

    raw_entries = state.get("entries") if isinstance(state.get("entries"), Mapping) else {}
    clean_entries = {
        str(k): _sanitize_state_entry(v)
        for k, v in raw_entries.items()
        if isinstance(v, Mapping)
    }
    raw_recent = state.get("recent_checks") if isinstance(state.get("recent_checks"), list) else []
    clean_recent = [dict(r) for r in raw_recent[-MAX_RECENT_CHECKS:] if isinstance(r, Mapping)]

    payload = {
        "schema_version": SCHEMA_VERSION,
        "last_check_epoch": state.get("last_check_epoch"),
        "entries": clean_entries,
        "recent_checks": clean_recent,
    }
    atomic_write_json(state_file, payload, mode=0o600)
    return state_file


def _read_state_readonly(repo_root: Path | str) -> dict[str, Any]:
    """Read ``.cns-local/upstream_state.json`` with ZERO disk writes (returns default if absent)."""
    state_dir = upstream_state_dir(repo_root)
    if state_dir.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked state directory: {state_dir}")
    state_file = upstream_state_path(repo_root)
    if state_file.is_symlink():
        raise UpstreamStorageError(f"Refusing symlinked upstream_state.json: {state_file}")
    if not state_file.exists():
        return _default_state()
    return _read_state_unlocked(repo_root)


def load_upstream_state(repo_root: Path | str) -> dict[str, Any]:
    """Read ``.cns-local/upstream_state.json`` safely with zero network calls."""
    with _upstream_watch_lock(repo_root):
        return _read_state_unlocked(repo_root)


def _is_watch_private(
    root: Path,
    watch: Mapping[str, Any] | None,
    *,
    policy: Mapping[str, Any] | None = None,
) -> bool:
    if not isinstance(watch, Mapping):
        return False
    if bool(watch.get("private")):
        return True
    vis_raw = watch.get("visibility")
    vis = str(vis_raw or "public").strip().lower()
    if vis in ("private", "repo_private", "local_private"):
        return True
    try:
        cns_privacy = _import_sibling("cns_privacy")
        if vis_raw is not None and str(vis_raw).strip():
            # Unknown tiers (e.g. ``secret``) clamp to local_private: never shown in exclude_private views.
            norm = cns_privacy.normalize_visibility_fail_closed(vis_raw, context="upstream watch")
            if norm in ("local_private", "repo_private"):
                return True
        pol = dict(policy) if policy is not None else cns_privacy.load_privacy_policy(root)
        for rel_p in watch.get("owned_adapters") or ():
            s = str(rel_p or "").strip().replace("\\", "/").rstrip("*")
            if not s:
                continue
            cand = (root / s).resolve()
            if cand == root or cand.is_relative_to(root):
                if cns_privacy._is_under_private_storage(cand, root, pol):
                    return True
    except (ImportError, OSError, ValueError):
        return True  # fail closed: a watch whose privacy cannot be established is treated as private
    return False


def get_upstream_status_summary(
    repo_root: Path | str,
    *,
    exclude_private: bool = False,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return read-only Upstream Drift Radar status summary with ZERO network/DNS calls and ZERO disk writes."""
    root = Path(repo_root).expanduser().resolve()
    manifest_error: str | None = None
    try:
        manifest = load_upstream_watch_manifest(root, strict_boundaries=False, master_policy=master_policy)
    except UpstreamConfigError as exc:
        manifest = _default_manifest(config_path=str(_manifest_path_for_read(root)), exists=True)
        manifest_error = str(exc)

    state_error: str | None = None
    try:
        state = _read_state_readonly(root)
    except UpstreamStorageError as exc:
        state = _default_state()
        state_error = str(exc)

    watches = list(manifest.get("watches") or [])
    private_watch_ids: set[str] = set()
    if exclude_private:
        try:
            cns_privacy = _import_sibling("cns_privacy")
            pol = cns_privacy.load_privacy_policy(root)
        except Exception:
            pol = None
        visible_watches: list[dict[str, Any]] = []
        for w in watches:
            if _is_watch_private(root, w, policy=pol):
                private_watch_ids.add(str(w.get("id") or ""))
            else:
                visible_watches.append(w)
        watches = visible_watches

    raw_entries = state.get("entries") or {}
    entries: dict[str, Any] = {}
    for wid, ent in sorted(raw_entries.items()):
        if not isinstance(ent, dict):
            continue
        if exclude_private and wid in private_watch_ids:
            continue
        rec = dict(ent)
        if exclude_private and rec.get("last_card_id"):
            # INB-* cards live in the private #1 Inbox stream; redact card ID when exclude_private=True
            rec["last_card_id"] = None
        entries[wid] = rec

    actionable = [
        {
            "id": wid,
            **ent,
            "hold_for_human": bool(ent.get("hold_for_human", False)),
            "suspicious_warning_count": int(ent.get("suspicious_warning_count") or 0),
        }
        for wid, ent in sorted(entries.items())
        if isinstance(ent, dict) and ent.get("status") == "actionable_drift"
    ]
    clean_count = sum(1 for ent in entries.values() if isinstance(ent, dict) and ent.get("status") == "checked_clean")
    error_count = sum(1 for ent in entries.values() if isinstance(ent, dict) and ent.get("status") == "error")

    cfg_path_out: str | None = manifest["config_path"]
    if exclude_private and cfg_path_out:
        try:
            cfg_path_out = Path(cfg_path_out).resolve().relative_to(root).as_posix()
        except ValueError:
            cfg_path_out = Path(cfg_path_out).name

    return {
        "ok": manifest_error is None and state_error is None,
        "enabled": bool(manifest["enabled"]),
        "manifest_exists": bool(manifest["exists"]),
        "config_path": cfg_path_out,
        "remediation_mode": manifest["remediation_mode"],
        "check_interval_hours": manifest["check_interval_hours"],
        "include_prereleases": bool(manifest["include_prereleases"]),
        "clamped_off": bool(manifest.get("clamped_off")),
        "clamped_mode": bool(manifest.get("clamped_mode")),
        "watch_count": len(watches),
        "last_check_epoch": state.get("last_check_epoch"),
        "actionable_count": len(actionable),
        "clean_count": clean_count,
        "error_count": error_count,
        "actionable": actionable,
        "entries": entries,
        "recent_checks": state.get("recent_checks") or [],
        "error": manifest_error or state_error,
    }


def _update_manifest_audited_version_unlocked(
    root: Path,
    watch_id: str,
    target_ver: str,
) -> tuple[bool, Path]:
    """Atomically update ``last_audited_version`` in ``cns/upstream_watch.yaml`` if present."""
    manifest_path = _manifest_path_for_read(root)
    _assert_no_symlink_manifest_path(root, manifest_path)
    if not manifest_path.is_file():
        return False, manifest_path
    try:
        raw_text = manifest_path.read_text(encoding="utf-8")
        loaded = cns_config.yaml_safe_load(raw_text)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise UpstreamConfigError(f"Failed to parse {manifest_path}: {exc}") from exc
    if not isinstance(loaded, dict):
        return False, manifest_path

    if isinstance(loaded.get("upstream_watch"), dict):
        watches_list = loaded["upstream_watch"].get("watches")
    else:
        watches_list = loaded.get("watches")
    if not isinstance(watches_list, list):
        return False, manifest_path

    updated = False
    for item in watches_list:
        if isinstance(item, dict) and str(item.get("id") or "").strip() == watch_id:
            item["last_audited_version"] = target_ver
            updated = True
            break
    if updated:
        atomic_write_yaml(manifest_path, loaded, sort_keys=False)
    return updated, manifest_path


def ack_upstream_version(
    repo_root: Path | str,
    watch_id: str,
    version: str | None = None,
    *,
    acked_by: str = "human",
    note: str = "",
    update_manifest: bool = True,
) -> dict[str, Any]:
    """Acknowledge a drifted upstream version in ``upstream_watch.yaml`` and ``upstream_state.json`` (0 network calls)."""
    wid = str(watch_id or "").strip()
    if not wid or not WATCH_ID_RE.fullmatch(wid):
        raise UpstreamConfigError(f"Invalid upstream watch id {watch_id!r}")

    root = Path(repo_root).expanduser().resolve()
    now_epoch = time.time()
    now_iso = _utc_iso(now_epoch)
    clean_actor = " ".join(cns_security.sanitize_untrusted_text(str(acked_by or "human")).splitlines()).strip()[:64] or "human"
    clean_note = " ".join(cns_security.sanitize_untrusted_text(str(note or "")).splitlines()).strip()[:256]

    manifest_updated = False
    manifest_path = _manifest_path_for_read(root)

    with _upstream_watch_lock(root):
        state = _read_state_unlocked(root)
        entries = dict(state.get("entries") or {})
        existing = dict(entries.get(wid) or {})
        target_ver = str(version).strip() if version else str(existing.get("latest_seen_version") or "").strip()
        if not target_ver:
            raise UpstreamConfigError(f"No version specified and no latest_seen_version recorded for {wid!r}")

        if update_manifest:
            manifest_updated, manifest_path = _update_manifest_audited_version_unlocked(root, wid, target_ver)

        existing["last_audited_version"] = target_ver
        if not existing.get("latest_seen_version"):
            existing["latest_seen_version"] = target_ver
        existing["status"] = "checked_clean"
        existing["reason"] = "acked"
        existing["bump_kind"] = "none"
        existing["matched_signals"] = []
        existing["hold_for_human"] = False
        existing["suspicious_warning_count"] = 0
        existing["acked_at"] = now_iso
        existing["acked_by"] = clean_actor
        if clean_note:
            existing["ack_note"] = clean_note
        entries[wid] = _sanitize_state_entry(existing)
        state["entries"] = entries
        state_file = _write_state_unlocked(repo_root, state)

    return {
        "ok": True,
        "watch_id": wid,
        "acked_version": target_ver,
        "acked_at": now_iso,
        "acked_by": clean_actor,
        "note": clean_note,
        "manifest_updated": manifest_updated,
        "manifest_path": str(manifest_path),
        "state_path": str(state_file),
    }


# ---------------------------------------------------------------------------
# Deduplicated #1 Inbox Carding & Open-Card Fingerprints
# ---------------------------------------------------------------------------


def upstream_dedup_key(watch_id: str, target_version: str) -> str:
    """Return canonical ``(upstream_id, target_version)`` deduplication key."""
    return f"upstream:{str(watch_id).strip()}:{str(target_version).strip()}"


def _collect_open_upstream_fingerprints(root: Path) -> dict[str, str]:
    """Scan open ``INB-*`` / intake cards for existing ``upstream:<id>:<ver>`` fingerprints."""
    seen: dict[str, str] = {}
    candidate_dirs: list[Path] = []
    try:
        cns_intake = _import_sibling("cns_intake")
        inbox_dir = cns_intake.resolve_triage_inbox_epic_dir(root)
        candidate_dirs.append(inbox_dir)
    except (ImportError, OSError, ValueError) as exc:
        _ = exc  # fallback to canonical local triage_inbox paths below
    for extra in (root / "_cns" / "triage_inbox", root / "_eos" / "triage_inbox"):
        if extra.is_dir() and not extra.is_symlink() and extra not in candidate_dirs:
            candidate_dirs.append(extra)
    for st_dir_name in (".cns-local", ".eos-local"):
        streams_root = root / st_dir_name / "streams"
        if streams_root.is_dir() and not streams_root.is_symlink():
            for child in sorted(streams_root.iterdir()):
                if child.is_dir() and not child.is_symlink() and child not in candidate_dirs:
                    candidate_dirs.append(child)

    try:
        cns_gc = _import_sibling("cns_gc")
        split_fm = cns_gc._split_yaml_frontmatter
    except ImportError:
        split_fm = None

    for ep_dir in candidate_dirs:
        if ep_dir.is_symlink() or not ep_dir.is_dir():
            continue
        meta_dir = cns_config.resolve_epic_meta_dir(ep_dir)
        work_dir = meta_dir / "work"
        scan_dirs = [work_dir] if work_dir.is_dir() and not work_dir.is_symlink() else [ep_dir]
        for sdir in scan_dirs:
            for cf in sorted(sdir.glob("INB-*.md")):
                if cf.is_symlink() or not cf.is_file():
                    continue
                try:
                    text = cf.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                card_id = cf.stem
                meta: dict[str, Any] = {}
                if callable(split_fm):
                    parsed = split_fm(text)
                    if parsed is not None:
                        meta = parsed[0]
                else:
                    if text.startswith("---\n"):
                        parts = text.split("\n---\n", 1)
                        if len(parts) == 2:
                            try:
                                loaded_fm = cns_config.yaml_safe_load(parts[0][4:])
                                if isinstance(loaded_fm, dict):
                                    meta = loaded_fm
                            except Exception:
                                meta = {}
                status = str(meta.get("status") or "").strip().lower()
                if status in _CLOSED_CARD_STATUSES or meta.get("archived") is True or meta.get("trashed") is True:
                    continue
                cid_from_meta = str(meta.get("id") or card_id).strip()
                for key_field in ("extra_fingerprint", "housekeep_fingerprint", "source_ref"):
                    val = str(meta.get(key_field) or "").strip()
                    if val.startswith("upstream:") and val not in seen:
                        seen[val] = cid_from_meta
                for tag in meta.get("tags") or ():
                    tval = str(tag).strip()
                    if tval.startswith("upstream:") and tval not in seen:
                        seen[tval] = cid_from_meta
                for match_fp in _UPSTREAM_FINGERPRINT_RE.findall(text):
                    if match_fp not in seen:
                        seen[match_fp] = cid_from_meta
    return seen


def _is_drift_already_carded(
    root: Path,
    *,
    watch_id: str,
    target_version: str,
    state_entry: Mapping[str, Any],
    open_fps: Mapping[str, str],
) -> tuple[bool, str | None, str]:
    """Check 3-layer deduplication: ``upstream_state.json``, ``inbox_dedup.json``, and open ``INB-*`` cards."""
    dedup_key = upstream_dedup_key(watch_id, target_version)
    if (
        str(state_entry.get("last_card_version") or "").strip() == target_version
        and state_entry.get("last_card_id")
    ):
        return True, str(state_entry.get("last_card_id")), "upstream_state"
    if dedup_key in open_fps:
        return True, str(open_fps[dedup_key]), "open_inbox_card"
    try:
        cns_intake = _import_sibling("cns_intake")
        if cns_intake.has_dedup_id(root, dedup_key):
            existing_id = str(state_entry.get("last_card_id") or "") or None
            return True, existing_id, "inbox_dedup"
    except (ImportError, OSError, ValueError):
        return False, None, ""
    return False, None, ""


def _resolve_inbox_epic_id(root: Path) -> str:
    try:
        cns_intake = _import_sibling("cns_intake")
        inbox_dir = cns_intake.resolve_triage_inbox_epic_dir(root)
        cns_dir = cns_config.resolve_epic_meta_dir(inbox_dir)
        epic_md = cns_dir / "EPIC.md"
        if epic_md.is_file() and not epic_md.is_symlink():
            raw = epic_md.read_text(encoding="utf-8", errors="replace")
            if raw.startswith("---\n"):
                parts = raw.split("\n---\n", 1)
                if len(parts) == 2:
                    fm = cns_config.yaml_safe_load(parts[0][4:])
                    if isinstance(fm, dict) and fm.get("id"):
                        return str(fm["id"]).strip()
    except (ImportError, OSError, ValueError, yaml.YAMLError):
        return "EPIC_000_INB"
    return "EPIC_000_INB"


def card_actionable_drift(
    repo_root: Path | str,
    drift_item: Mapping[str, Any],
    *,
    raw_notes: str | None = None,
    dry_run: bool = False,
    notify_board: bool = True,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Create a deduplicated quarantined ``INB-*`` card for actionable upstream drift.

    Never nests ``_upstream_watch_lock`` with ``epic_lock`` / ``board_lock``.
    Zero cards are created for ``checked_clean`` or suppressed patch bumps.
    """
    root = Path(repo_root).expanduser().resolve()
    status = str(drift_item.get("status") or "").strip().lower()
    actionable = bool(drift_item.get("actionable", status == "actionable_drift"))
    wid = str(drift_item.get("id") or drift_item.get("watch_id") or "").strip()
    target_version = str(
        drift_item.get("latest_version") or drift_item.get("latest_seen_version") or ""
    ).strip()

    if status != "actionable_drift" or not actionable or not wid or not target_version:
        return {
            "ok": True,
            "created": False,
            "deduplicated": False,
            "reason": "not_actionable",
            "watch_id": wid,
            "target_version": target_version,
            "gate_decision": "suppress_patch_noise",
        }

    # Validate owned_adapters fail-closed before touching Inbox
    validated_adapters = validate_owned_adapters(root, drift_item.get("owned_adapters"))
    display_name = str(drift_item.get("display_name") or wid).strip()
    severity = str(drift_item.get("severity") or "P2").strip().upper()
    if severity not in SEVERITIES:
        severity = "P2"
    bump_kind = str(drift_item.get("bump_kind") or "minor").strip()
    last_audited = str(drift_item.get("last_audited_version") or "none").strip() or "none"
    signals = [str(s) for s in (drift_item.get("matched_signals") or ()) if str(s).strip()]
    reason = str(drift_item.get("reason") or "actionable_drift").strip()
    dedup_key = upstream_dedup_key(wid, target_version)

    # Always scrub & fence release notes unconditionally via sanitize_and_fence_notes()
    notes_source = raw_notes if raw_notes is not None else str(drift_item.get("sanitized_notes") or drift_item.get("notes") or "")
    fenced_info = sanitize_and_fence_notes(notes_source, watch_id=wid)
    merged_warnings: list[str] = list(fenced_info["suspicious_warnings"])
    for w_warn in drift_item.get("suspicious_warnings") or ():
        s_warn = str(w_warn).strip()
        if s_warn and s_warn not in merged_warnings:
            merged_warnings.append(s_warn)

    # Read current state + open cards + inbox_dedup (non-nested with epic_lock)
    state = _read_state_readonly(root)
    state_entry = dict((state.get("entries") or {}).get(wid) or {})
    effective_hold = bool(
        fenced_info["hold_for_human"]
        or drift_item.get("hold_for_human")
        or state_entry.get("hold_for_human")
        or merged_warnings
    )
    open_fps = _collect_open_upstream_fingerprints(root)
    already_carded, existing_cid, dedup_src = _is_drift_already_carded(
        root,
        watch_id=wid,
        target_version=target_version,
        state_entry=state_entry,
        open_fps=open_fps,
    )
    if already_carded:
        return {
            "ok": True,
            "created": False,
            "deduplicated": True,
            "dedup_source": dedup_src,
            "dedup_key": dedup_key,
            "card_id": existing_cid,
            "watch_id": wid,
            "target_version": target_version,
            "severity": severity,
            "owns_paths": validated_adapters,
            "fenced_notes": fenced_info["fenced_notes"],
            "hold_for_human": effective_hold,
            "suspicious_warnings": merged_warnings,
            "gate_decision": "suppress_duplicate_card",
        }

    if dry_run:
        return {
            "ok": True,
            "created": False,
            "deduplicated": False,
            "dry_run": True,
            "dedup_key": dedup_key,
            "watch_id": wid,
            "target_version": target_version,
            "severity": severity,
            "owns_paths": validated_adapters,
            "fenced_notes": fenced_info["fenced_notes"],
            "hold_for_human": effective_hold,
            "suspicious_warnings": merged_warnings,
            "gate_decision": "allow_report_dry_run",
        }

    cns_intake = _import_sibling("cns_intake")
    body_lines = [
        f"upstream_id: {wid}",
        f"display_name: {display_name}",
        f"target_version: {target_version}",
        f"last_audited_version: {last_audited}",
        f"bump_kind: {bump_kind}",
        f"reason: {reason}",
        f"dedup_key: {dedup_key}",
        f"owned_adapters: {', '.join(validated_adapters)}",
    ]
    if signals:
        body_lines.append(f"matched_signals: {', '.join(signals)}")
    if merged_warnings:
        body_lines.append(f"suspicious_warnings: {', '.join(merged_warnings)}")
    elif effective_hold:
        body_lines.append("suspicious_warnings: hold_for_human_from_cached_state")
    if fenced_info["sanitized_notes"]:
        body_lines.append("")
        body_lines.append("Release Notes:")
        body_lines.append(fenced_info["sanitized_notes"])

    drop_res = cns_intake.create_intake_drop(
        root,
        title=f"[{severity}] Upstream drift: {display_name} ({wid}) {last_audited} -> {target_version}",
        body="\n".join(body_lines),
        source_channel="upstream_radar",
        sender=wid,
        source_ref=dedup_key,
        owns_paths=validated_adapters,
        severity=severity,
        extra_fingerprint=dedup_key,
        tags=["upstream_radar", wid, bump_kind],
        enforce_rate_limit=False,
        notify_board=notify_board,
        caller_identity="cns-upstream-radar",
        now_ts=now_ts,
    )
    card_id = str(drop_res["card_id"])
    cns_intake.record_dedup_id(root, dedup_key)

    with _upstream_watch_lock(root):
        cur_state = _read_state_unlocked(root)
        cur_entries = dict(cur_state.get("entries") or {})
        cur_rec = dict(cur_entries.get(wid) or state_entry)
        cur_rec["last_card_id"] = card_id
        cur_rec["last_card_version"] = target_version
        cur_entries[wid] = _sanitize_state_entry(cur_rec)
        cur_state["entries"] = cur_entries
        _write_state_unlocked(root, cur_state)

    return {
        "ok": True,
        "created": True,
        "deduplicated": False,
        "card_id": card_id,
        "card_path": drop_res["path"],
        "dedup_key": dedup_key,
        "watch_id": wid,
        "target_version": target_version,
        "severity": severity,
        "owns_paths": validated_adapters,
        "fenced_notes": fenced_info["fenced_notes"],
        "hold_for_human": effective_hold,
        "suspicious_warnings": merged_warnings,
        "gate_decision": "allow_card_only",
    }


# ---------------------------------------------------------------------------
# Main Check Orchestration (Zero-Network when Disabled or Offline)
# ---------------------------------------------------------------------------


def check_upstreams(
    repo_root: Path | str,
    *,
    offline: bool = False,
    watch_id: str | None = None,
    watch_ids: Sequence[str] | None = None,
    dry_run: bool = False,
    create_cards: bool = False,
    write_state: bool = True,
    exclude_private: bool = False,
    fetcher: Callable[..., dict[str, Any]] | None = None,
    timeout_seconds: float | None = None,
    master_policy: Mapping[str, Any] | None = None,
    notify_board: bool = True,
) -> dict[str, Any]:
    """Check configured upstream watches with strict opt-in, SSRF, boundary, XML, and noise guards.

    Makes ZERO network/DNS calls when ``enabled: false`` or ``offline=True``.
    """
    root = Path(repo_root).expanduser().resolve()
    manifest = load_upstream_watch_manifest(root, strict_boundaries=False, master_policy=master_policy)

    if not manifest["enabled"]:
        gate = evaluate_upstream_drift_gate(
            opt_in_enabled=False,
            url_ssrf_safe=True,
            adapters_boundary_safe=True,
            actionable_drift=False,
            not_already_handled=True,
            card_write_requested=False,
            auto_remediation_opted_in=False,
            remediation_safety_gates_ok=False,
        )
        return {
            "ok": True,
            "enabled": False,
            "status": "disabled",
            "offline": bool(offline),
            "dry_run": bool(dry_run),
            "gate_decision": gate,
            "checked": 0,
            "actionable": 0,
            "clean": 0,
            "errors": 0,
            "cards_created": [],
            "cards_deduplicated": [],
            "results": [],
        }

    if offline:
        summary = get_upstream_status_summary(root, exclude_private=exclude_private, master_policy=master_policy)
        filter_ids: set[str] = set()
        if watch_id is not None and str(watch_id).strip():
            filter_ids.add(str(watch_id).strip())
        if watch_ids:
            filter_ids.update(str(w).strip() for w in watch_ids if str(w).strip())
        off_results = list(summary["actionable"])
        if filter_ids:
            off_results = [r for r in off_results if r.get("id") in filter_ids]
        return {
            "ok": summary["ok"],
            "enabled": True,
            "status": "offline",
            "offline": True,
            "dry_run": bool(dry_run),
            "remediation_mode": manifest["remediation_mode"],
            "gate_decision": "allow_report_dry_run",
            "checked": 0,
            "actionable": len(off_results),
            "clean": summary["clean_count"],
            "errors": summary["error_count"],
            "cards_created": [],
            "cards_deduplicated": [],
            "results": off_results,
        }

    watches = list(manifest["watches"])
    filter_ids_set: set[str] = set()
    if watch_id is not None and str(watch_id).strip():
        filter_ids_set.add(str(watch_id).strip())
    if watch_ids:
        filter_ids_set.update(str(w).strip() for w in watch_ids if str(w).strip())
    if filter_ids_set:
        watches = [w for w in watches if w["id"] in filter_ids_set]

    if exclude_private:
        try:
            cns_privacy = _import_sibling("cns_privacy")
            priv_pol = cns_privacy.load_privacy_policy(root)
        except Exception:
            priv_pol = None
        watches = [w for w in watches if not _is_watch_private(root, w, policy=priv_pol)]

    now_epoch = time.time()
    results: list[dict[str, Any]] = []
    card_payloads: dict[str, str] = {}
    open_fps = _collect_open_upstream_fingerprints(root) if create_cards and not dry_run else {}

    with _upstream_watch_lock(root):
        state = _read_state_unlocked(root)
        entries = dict(state.get("entries") or {})

        for watch in watches:
            wid = watch["id"]
            if not watch.get("enabled", True):
                continue

            prev = dict(entries.get(wid) or {})
            effective_audited = str(prev.get("last_audited_version") or watch.get("last_audited_version") or "").strip()

            # 1. URL SSRF pre-validation
            url_ssrf_safe = True
            url_error: str | None = None
            try:
                validate_upstream_url(watch["url"], resolve_dns=(fetcher is None))
            except UpstreamSSRFError as exc:
                url_ssrf_safe = False
                url_error = str(exc)

            if not url_ssrf_safe:
                gate = evaluate_upstream_drift_gate(
                    opt_in_enabled=True,
                    url_ssrf_safe=False,
                    adapters_boundary_safe=True,
                    actionable_drift=False,
                    not_already_handled=True,
                    card_write_requested=bool(create_cards) and not dry_run,
                    auto_remediation_opted_in=False,
                    remediation_safety_gates_ok=False,
                )
                entry_rec = _sanitize_state_entry(
                    {
                        **prev,
                        "last_checked_epoch": now_epoch,
                        "last_audited_version": effective_audited or None,
                        "status": "error",
                        "reason": "ssrf_blocked",
                        "bump_kind": "none",
                        "matched_signals": [],
                    }
                )
                entries[wid] = entry_rec
                results.append(
                    {
                        "id": wid,
                        "display_name": watch["display_name"],
                        "status": "error",
                        "reason": "ssrf_blocked",
                        "error": url_error,
                        "gate_decision": gate,
                    }
                )
                continue

            # 2. Core-boundary owned_adapters guard
            adapters_safe = True
            boundary_error: str | None = None
            try:
                validated_adapters = validate_owned_adapters(root, watch.get("owned_adapters"))
            except UpstreamBoundaryError as exc:
                adapters_safe = False
                validated_adapters = []
                boundary_error = str(exc)

            if not adapters_safe:
                gate = evaluate_upstream_drift_gate(
                    opt_in_enabled=True,
                    url_ssrf_safe=True,
                    adapters_boundary_safe=False,
                    actionable_drift=False,
                    not_already_handled=True,
                    card_write_requested=bool(create_cards) and not dry_run,
                    auto_remediation_opted_in=False,
                    remediation_safety_gates_ok=False,
                )
                entry_rec = _sanitize_state_entry(
                    {
                        **prev,
                        "last_checked_epoch": now_epoch,
                        "last_audited_version": effective_audited or None,
                        "status": "error",
                        "reason": "core_boundary_violation",
                        "bump_kind": "none",
                        "matched_signals": [],
                    }
                )
                entries[wid] = entry_rec
                results.append(
                    {
                        "id": wid,
                        "display_name": watch["display_name"],
                        "status": "error",
                        "reason": "core_boundary_violation",
                        "error": boundary_error,
                        "gate_decision": gate,
                    }
                )
                continue

            # 3. Fetch feed (real pinned-IP SSRF opener or injected test fetcher)
            try:
                req_headers: dict[str, str] = {"Accept-Encoding": "identity"}
                if prev.get("etag"):
                    req_headers["If-None-Match"] = str(prev["etag"])
                if prev.get("last_modified"):
                    req_headers["If-Modified-Since"] = str(prev["last_modified"])

                if fetcher is not None:
                    resp = fetcher(watch, req_headers)
                else:
                    resp = fetch_upstream_feed(
                        watch["url"],
                        etag=prev.get("etag"),
                        last_modified=prev.get("last_modified"),
                        timeout_seconds=timeout_seconds,
                    )

                resp_status = int(resp.get("status", 200))
                if resp_status == 304:
                    prev_status = prev.get("status") or "checked_clean"
                    is_act = prev_status == "actionable_drift"
                    latest_cached = str(prev.get("latest_seen_version") or "").strip()
                    already_c, _, _ = _is_drift_already_carded(
                        root,
                        watch_id=wid,
                        target_version=latest_cached,
                        state_entry=prev,
                        open_fps=open_fps,
                    ) if (is_act and latest_cached) else (False, None, "")
                    entry_rec = _sanitize_state_entry(
                        {
                            **prev,
                            "last_checked_epoch": now_epoch,
                            "etag": resp.get("etag") or prev.get("etag"),
                            "last_modified": resp.get("last_modified") or prev.get("last_modified"),
                            "status": prev_status if prev_status in ("checked_clean", "actionable_drift") else "checked_clean",
                            "reason": "not_modified_304",
                        }
                    )
                    entries[wid] = entry_rec
                    results.append(
                        {
                            "id": wid,
                            "display_name": watch["display_name"],
                            "source_type": watch["source_type"],
                            "status": entry_rec["status"],
                            "actionable": is_act,
                            "reason": "not_modified_304",
                            "bump_kind": entry_rec.get("bump_kind", "none"),
                            "severity": watch["severity"],
                            "matched_signals": entry_rec.get("matched_signals", []),
                            "latest_version": entry_rec.get("latest_seen_version"),
                            "last_audited_version": effective_audited or None,
                            "owned_adapters": validated_adapters,
                            "not_modified": True,
                            "hold_for_human": bool(entry_rec.get("hold_for_human", False)),
                            "suspicious_warning_count": int(entry_rec.get("suspicious_warning_count") or 0),
                            "gate_decision": (
                                "suppress_patch_noise"
                                if entry_rec["status"] == "checked_clean"
                                else ("suppress_duplicate_card" if already_c else "allow_report_dry_run")
                            ),
                        }
                    )
                    continue

                raw_body = resp.get("body", b"")
                if isinstance(raw_body, str):
                    raw_body_bytes = raw_body.encode("utf-8")
                elif isinstance(raw_body, (bytes, bytearray)):
                    raw_body_bytes = bytes(raw_body)
                else:
                    raise UpstreamParseError(f"Fetcher returned invalid body type {type(raw_body).__name__}")
                if len(raw_body_bytes) > MAX_FEED_BYTES:
                    raise UpstreamFetchError(f"Upstream body exceeded {MAX_FEED_BYTES} bytes (2 MiB) cap")

                extracted = _extract_from_payload(watch, raw_body_bytes)
                fenced_info = sanitize_and_fence_notes(extracted.get("notes"), watch_id=wid)
                action_info = evaluate_actionability(
                    latest_version=extracted.get("latest_version"),
                    last_audited_version=effective_audited or None,
                    version_scheme=watch["version_scheme"],
                    filter_mode=watch["filter_mode"],
                    breaking_keywords=watch["breaking_keywords"],
                    sanitized_notes=fenced_info["sanitized_notes"],
                    yanked=bool(extracted.get("yanked", False)),
                    deprecated=bool(extracted.get("deprecated", False)),
                    canary_status=watch.get("canary_status"),
                    default_severity=watch["severity"],
                )

                latest_ver = str(extracted.get("latest_version") or "").strip()
                already_c, _, _ = _is_drift_already_carded(
                    root,
                    watch_id=wid,
                    target_version=latest_ver,
                    state_entry=prev,
                    open_fps=open_fps,
                ) if latest_ver else (False, None, "")
                not_already_handled = not already_c
                gate = evaluate_upstream_drift_gate(
                    opt_in_enabled=True,
                    url_ssrf_safe=True,
                    adapters_boundary_safe=True,
                    actionable_drift=bool(action_info["actionable"]),
                    not_already_handled=not_already_handled,
                    card_write_requested=bool(create_cards) and not dry_run,
                    auto_remediation_opted_in=manifest["remediation_mode"] in ("approve_pr", "autopilot_patch"),
                    remediation_safety_gates_ok=False,
                )

                entry_rec = _sanitize_state_entry(
                    {
                        **prev,
                        "last_checked_epoch": now_epoch,
                        "etag": resp.get("etag"),
                        "last_modified": resp.get("last_modified"),
                        "latest_seen_version": latest_ver or prev.get("latest_seen_version"),
                        "last_audited_version": effective_audited or None,
                        "status": action_info["status"],
                        "reason": action_info["reason"],
                        "bump_kind": action_info["bump_kind"],
                        "matched_signals": action_info["matched_signals"],
                        "hold_for_human": bool(fenced_info["hold_for_human"]),
                        "suspicious_warning_count": len(fenced_info["suspicious_warnings"]),
                        "canary_status": watch.get("canary_status"),
                    }
                )
                entries[wid] = entry_rec
                if action_info["actionable"]:
                    card_payloads[wid] = fenced_info["sanitized_notes"]
                results.append(
                    {
                        "id": wid,
                        "display_name": watch["display_name"],
                        "source_type": watch["source_type"],
                        "status": action_info["status"],
                        "actionable": bool(action_info["actionable"]),
                        "reason": action_info["reason"],
                        "bump_kind": action_info["bump_kind"],
                        "severity": action_info["severity"],
                        "matched_signals": action_info["matched_signals"],
                        "latest_version": latest_ver,
                        "last_audited_version": effective_audited or None,
                        "owned_adapters": validated_adapters,
                        "sanitized_notes": fenced_info["sanitized_notes"],
                        "fenced_notes": fenced_info["fenced_notes"],
                        "suspicious_warnings": fenced_info["suspicious_warnings"],
                        "suspicious_warning_count": len(fenced_info["suspicious_warnings"]),
                        "hold_for_human": bool(fenced_info["hold_for_human"]),
                        "gate_decision": gate,
                    }
                )
            except (UpstreamError, ValueError, OSError) as exc:
                entry_rec = _sanitize_state_entry(
                    {
                        **prev,
                        "last_checked_epoch": now_epoch,
                        "last_audited_version": effective_audited or None,
                        "status": "error",
                        "reason": "fetch_or_parse_error",
                        "bump_kind": "none",
                        "matched_signals": [],
                    }
                )
                entries[wid] = entry_rec
                results.append(
                    {
                        "id": wid,
                        "display_name": watch["display_name"],
                        "status": "error",
                        "reason": "fetch_or_parse_error",
                        "error": str(exc),
                        "gate_decision": "deny_ssrf_or_unsafe_url" if isinstance(exc, UpstreamSSRFError) else "hold_remediation_gate",
                    }
                )

        actionable_count = sum(1 for r in results if r.get("status") == "actionable_drift")
        clean_count = sum(1 for r in results if r.get("status") == "checked_clean")
        error_count = sum(1 for r in results if r.get("status") == "error")

        if write_state and not dry_run:
            state["last_check_epoch"] = now_epoch
            state["entries"] = entries
            recent = list(state.get("recent_checks") or [])
            recent.append(
                {
                    "timestamp": _utc_iso(now_epoch),
                    "checked": len(results),
                    "actionable": actionable_count,
                    "clean": clean_count,
                    "errors": error_count,
                }
            )
            state["recent_checks"] = recent[-MAX_RECENT_CHECKS:]
            _write_state_unlocked(root, state)

    # Create deduplicated #1 Inbox cards AFTER releasing _upstream_watch_lock (never nest locks!)
    cards_created: list[dict[str, Any]] = []
    cards_deduplicated: list[dict[str, Any]] = []
    if create_cards and not dry_run:
        for item in results:
            if item.get("status") != "actionable_drift":
                continue
            wid = str(item.get("id") or "")
            card_res = card_actionable_drift(
                root,
                item,
                raw_notes=card_payloads.get(wid),
                dry_run=False,
                notify_board=notify_board,
            )
            item["card_id"] = card_res.get("card_id")
            item["card_created"] = bool(card_res.get("created"))
            item["card_deduplicated"] = bool(card_res.get("deduplicated"))
            item["gate_decision"] = card_res.get("gate_decision") or item.get("gate_decision")
            if card_res.get("created"):
                cards_created.append(
                    {"id": wid, "card_id": card_res["card_id"], "version": item.get("latest_version"), "severity": item.get("severity")}
                )
            elif card_res.get("deduplicated"):
                cards_deduplicated.append(
                    {"id": wid, "card_id": card_res.get("card_id"), "version": item.get("latest_version"), "dedup_source": card_res.get("dedup_source")}
                )

    return {
        "ok": error_count == 0,
        "enabled": True,
        "status": "checked",
        "offline": False,
        "dry_run": bool(dry_run),
        "remediation_mode": manifest["remediation_mode"],
        "checked": len(results),
        "actionable": actionable_count,
        "clean": clean_count,
        "errors": error_count,
        "cards_created": cards_created,
        "cards_deduplicated": cards_deduplicated,
        "results": results,
    }


# ---------------------------------------------------------------------------
# Graduated Periodic Maintenance Sweeper (report_only | approve_pr | autopilot_patch)
# ---------------------------------------------------------------------------


def _resolve_effective_sweep_mode(
    root: Path,
    manifest: Mapping[str, Any],
    *,
    requested_mode: str | None,
    master_policy: Mapping[str, Any] | None = None,
) -> tuple[str, bool]:
    """Resolve sweep remediation_mode monotonically clamped by repo config & master_policy."""
    if requested_mode is not None:
        clean_req = str(requested_mode).strip()
        if clean_req not in REMEDIATION_MODES:
            raise UpstreamConfigError(
                f"Unsupported remediation_mode {requested_mode!r}; expected one of {', '.join(REMEDIATION_MODES)}"
            )
    else:
        clean_req = str(manifest.get("remediation_mode") or "report_only").strip()

    policy_clamp = cns_config.load_upstream_watch_config(root, master_policy=master_policy)
    mode_rank = {m: idx for idx, m in enumerate(REMEDIATION_MODES)}
    eff_mode = clean_req
    clamped = False

    if policy_clamp.get("clamped_off") or manifest.get("clamped_off"):
        return "report_only", eff_mode != "report_only"

    # Always clamp eff_mode explicitly against BOTH master_policy AND cns_repo_config.yaml
    rc_raw = cns_config.load_repo_config(repo_root=root)
    rc_uw = rc_raw.get("upstream_watch") if isinstance(rc_raw, Mapping) else None
    mp_in = dict(master_policy) if isinstance(master_policy, Mapping) else master_policy
    mp_raw = cns_config._resolve_master_policy_for_clamp(mp_in)
    mp_uw = mp_raw.get("upstream_watch") if isinstance(mp_raw, Mapping) else None

    clamp_sources: list[Any] = []
    if isinstance(rc_uw, Mapping) and "remediation_mode" in rc_uw:
        clamp_sources.append(rc_uw.get("remediation_mode"))
    if isinstance(mp_uw, Mapping) and "remediation_mode" in mp_uw:
        clamp_sources.append(mp_uw.get("remediation_mode"))
    if isinstance(mp_raw, Mapping) and "upstream_watch_remediation_mode" in mp_raw:
        clamp_sources.append(mp_raw.get("upstream_watch_remediation_mode"))

    for clamp_src in clamp_sources:
        if clamp_src is None:
            continue
        if isinstance(clamp_src, str) and clamp_src.strip() in mode_rank:
            clamp_m = clamp_src.strip()
            if mode_rank[clamp_m] < mode_rank[eff_mode]:
                eff_mode = clamp_m
                clamped = True
        else:
            if eff_mode != "report_only":
                clamped = True
            eff_mode = "report_only"

    if policy_clamp.get("clamped_mode"):
        ceiling = str(policy_clamp.get("remediation_mode") or "report_only").strip()
        if ceiling in mode_rank and mode_rank[ceiling] < mode_rank[eff_mode]:
            eff_mode = ceiling
            clamped = True

    if requested_mode is None and manifest.get("clamped_mode"):
        clamped = True

    return eff_mode, clamped


def _build_isolated_draft_pr_plan(
    *,
    watch_id: str,
    target_version: str,
    mode: str,
    card_id: str | None,
    owned_adapters: Sequence[str],
) -> dict[str, Any]:
    safe_ver = re.sub(r"[^A-Za-z0-9._-]+", "-", str(target_version or "latest")).strip("-") or "latest"
    return {
        "watch_id": watch_id,
        "target_version": target_version,
        "mode": mode,
        "card_id": card_id,
        "owns_paths": list(owned_adapters),
        "isolated_worktree": True,
        "worktree_branch": f"upstream/{watch_id}/{safe_ver}",
        "draft_pr_only": True,
        "auto_merge": False,
        "direct_push_main": False,
        "quarantined_card_auto_dispatched": False,
        "requires_verify_and_cross_model_verifier": True,
        "gate_decision": "allow_isolated_draft_pr",
    }


def _evaluate_autopilot_patch_safety(
    root: Path,
    *,
    watch_id: str,
    card_id: str | None,
    owned_adapters: Sequence[str],
    hold_for_human: bool,
    sanitized_notes: str,
    master_policy: Mapping[str, Any] | None = None,
) -> tuple[bool, list[str]]:
    """Evaluate ALL mandatory monotonic safety gates for ``autopilot_patch``."""
    reasons: list[str] = []

    # 1. Prompt-injection / suspicious content fail-closed check
    suspicious = list(cns_security.scan_suspicious_content(sanitized_notes))
    if hold_for_human or suspicious:
        reasons.append("suspicious_release_notes")

    # 2. Autopilot soft safe-mode freeze check
    if cns_mandates.is_autopilot_frozen(root):
        reasons.append("autopilot_frozen")

    # 3. Effective governance + dials.auto_pr == "draft"
    mp_dict = dict(master_policy) if master_policy is not None else None
    gov = cns_mandates.load_effective_governance(root, master_policy=mp_dict)
    if gov.get("fail_closed"):
        reasons.append("governance_fail_closed")
    if gov.get("autopilot_frozen"):
        if "autopilot_frozen" not in reasons:
            reasons.append("autopilot_frozen")
    if gov.get("cooloff_active"):
        reasons.append("cooloff_active")
    dials = gov.get("dials") if isinstance(gov.get("dials"), dict) else {}
    if str(dials.get("auto_pr") or "off").strip().lower() != "draft":
        reasons.append("auto_pr_dial_not_draft")

    # 4. Mandate policy evaluation
    pol_ctx: dict[str, Any] = {
        "action": "auto_pr",
        "autonomous": True,
        "target_paths": list(owned_adapters),
        "card_id": card_id or "",
        "upstream_id": watch_id,
    }
    if mp_dict is None:
        pol = cns_mandates.evaluate_policy(root, pol_ctx)
    else:
        pol = cns_mandates._evaluate_against_gov(gov, pol_ctx)
    if not pol.get("allowed") or pol.get("blocked") or pol.get("verdict") in ("deny", "hold_for_human"):
        reasons.append(f"mandate_policy:{pol.get('gate_decision') or pol.get('verdict')}")

    # 5. Autopilot v2 CapabilityProfile check scoped to target_paths=owned_adapters
    cns_kernel = _import_sibling("cns_autopilot_kernel")
    repo_cfg = cns_config.load_repo_config(repo_root=root)
    ap_sec = repo_cfg.get("autopilot") if isinstance(repo_cfg.get("autopilot"), dict) else {}
    prof_name = str(ap_sec.get("profile") or "engineer").strip() or "engineer"
    try:
        profile = cns_kernel.load_capability_profile(
            prof_name,
            repo_root=root,
            master_policy=mp_dict,
            repo_config=repo_cfg,
            strict_permissions=False,
        )
        ok_edit, dec_edit = cns_kernel.check_capability(
            profile,
            "edit_owned_paths",
            target_paths=list(owned_adapters),
            repo_config=repo_cfg,
            master_policy=mp_dict,
        )
        if not ok_edit:
            reasons.append(f"capability_denied:{dec_edit}")
        ok_wt, dec_wt = cns_kernel.check_capability(
            profile,
            "spawn_worktree",
            target_paths=list(owned_adapters),
            repo_config=repo_cfg,
            master_policy=mp_dict,
        )
        if not ok_wt:
            reasons.append(f"capability_denied:{dec_wt}")
    except Exception as exc:
        reasons.append(f"capability_error:{exc}")

    return (len(reasons) == 0), reasons


def sweep_upstreams(
    repo_root: Path | str,
    *,
    mode: str | None = None,
    apply: bool = False,
    create_cards: bool = False,
    offline: bool = False,
    watch_id: str | None = None,
    watch_ids: Sequence[str] | None = None,
    exclude_private: bool = False,
    fetcher: Callable[..., dict[str, Any]] | None = None,
    timeout_seconds: float | None = None,
    master_policy: Mapping[str, Any] | None = None,
    actor: str = "cns-upstream-sweeper",
    notify_board: bool = True,
) -> dict[str, Any]:
    """Run the Graduated Periodic Maintenance Sweeper (``report_only`` | ``approve_pr`` | ``autopilot_patch``).

    Dry-run by default (``apply=False``). Every decision is backed by ``evaluate_upstream_drift_gate()`` (Lean 4 #78).
    Never pushes directly to ``main``, auto-merges, or auto-dispatches quarantined ``INB-*`` cards.
    """
    root = Path(repo_root).expanduser().resolve()
    manifest = load_upstream_watch_manifest(root, strict_boundaries=False, master_policy=master_policy)
    eff_mode, mode_clamped = _resolve_effective_sweep_mode(
        root,
        manifest,
        requested_mode=mode,
        master_policy=master_policy,
    )

    if not manifest["enabled"]:
        gate = evaluate_upstream_drift_gate(
            opt_in_enabled=False,
            url_ssrf_safe=True,
            adapters_boundary_safe=True,
            actionable_drift=False,
            not_already_handled=True,
            card_write_requested=False,
            auto_remediation_opted_in=False,
            remediation_safety_gates_ok=False,
        )
        return {
            "ok": True,
            "enabled": False,
            "status": "disabled",
            "offline": bool(offline),
            "apply": bool(apply),
            "dry_run": not bool(apply) and not bool(create_cards),
            "remediation_mode": eff_mode,
            "configured_remediation_mode": manifest["remediation_mode"],
            "mode_clamped": mode_clamped,
            "gate_decision": gate,
            "checked": 0,
            "actionable": 0,
            "clean": 0,
            "errors": 0,
            "held_count": 0,
            "planned_count": 0,
            "cards_created": [],
            "cards_deduplicated": [],
            "remediation_plans": [],
            "decisions": [],
            "results": [],
        }

    check_res = check_upstreams(
        root,
        offline=offline,
        watch_id=watch_id,
        watch_ids=watch_ids,
        dry_run=(not apply and not create_cards),
        create_cards=False,
        write_state=bool(apply or create_cards) and not offline,
        exclude_private=exclude_private,
        fetcher=fetcher,
        timeout_seconds=timeout_seconds,
        master_policy=master_policy,
        notify_board=notify_board,
    )

    watches_by_id = {str(w["id"]): w for w in manifest.get("watches") or () if isinstance(w, dict)}
    state_snapshot = _read_state_readonly(root)
    entries_snapshot = state_snapshot.get("entries") or {}
    open_fps = _collect_open_upstream_fingerprints(root)

    cards_created: list[dict[str, Any]] = []
    cards_deduplicated: list[dict[str, Any]] = []
    remediation_plans: list[dict[str, Any]] = []
    sweep_decisions: list[dict[str, Any]] = []
    held_count = 0
    planned_count = 0

    cns_human_wait = _import_sibling("cns_human_wait")
    inbox_epic_id = _resolve_inbox_epic_id(root)

    for item in check_res.get("results") or ():
        wid = str(item.get("id") or "")
        watch = watches_by_id.get(wid) or {}
        if item.get("status") != "actionable_drift":
            sweep_decisions.append(
                {
                    "id": wid,
                    "status": item.get("status"),
                    "gate_decision": item.get("gate_decision") or "suppress_patch_noise",
                }
            )
            continue

        target_ver = str(item.get("latest_version") or item.get("latest_seen_version") or "").strip()
        raw_adapters = item.get("owned_adapters") or watch.get("owned_adapters")
        raw_url = str(watch.get("url") or "https://example.invalid").strip()
        severity = str(item.get("severity") or watch.get("severity") or "P2").strip().upper()
        if severity not in SEVERITIES:
            severity = "P2"

        # Verify SSRF and core boundary before any remediation gate
        url_safe = True
        try:
            if watch.get("url"):
                validate_upstream_url(raw_url, resolve_dns=False)
        except UpstreamSSRFError:
            url_safe = False

        adapters_safe = True
        validated_adapters: list[str] = []
        try:
            validated_adapters = validate_owned_adapters(root, raw_adapters)
        except UpstreamBoundaryError:
            adapters_safe = False

        if not url_safe or not adapters_safe:
            gate = evaluate_upstream_drift_gate(
                opt_in_enabled=True,
                url_ssrf_safe=url_safe,
                adapters_boundary_safe=adapters_safe,
                actionable_drift=True,
                not_already_handled=True,
                card_write_requested=bool(apply or create_cards),
                auto_remediation_opted_in=eff_mode in ("approve_pr", "autopilot_patch"),
                remediation_safety_gates_ok=False,
            )
            item["gate_decision"] = gate
            sweep_decisions.append({"id": wid, "status": "error", "gate_decision": gate})
            continue

        # Normalize item fields (handles offline results from upstream_state.json)
        prev_entry = dict(entries_snapshot.get(wid) or {})
        effective_hold = bool(
            item.get("hold_for_human")
            or prev_entry.get("hold_for_human")
            or int(item.get("suspicious_warning_count") or prev_entry.get("suspicious_warning_count") or 0) > 0
        )
        norm_item = {
            **item,
            "display_name": item.get("display_name") or watch.get("display_name") or wid,
            "latest_version": target_ver,
            "last_audited_version": item.get("last_audited_version") or watch.get("last_audited_version"),
            "owned_adapters": validated_adapters,
            "severity": severity,
            "sanitized_notes": item.get("sanitized_notes") or "",
            "suspicious_warnings": list(item.get("suspicious_warnings") or ()),
            "hold_for_human": effective_hold,
        }
        already_carded, existing_cid, _ = _is_drift_already_carded(
            root,
            watch_id=wid,
            target_version=target_ver,
            state_entry=prev_entry,
            open_fps=open_fps,
        )
        already_remediated = (
            str(prev_entry.get("last_remediated_version") or "").strip() == target_ver
            and prev_entry.get("last_remediation_decision") == "allow_isolated_draft_pr"
        )

        # Case 1: report_only
        if eff_mode == "report_only":
            want_card = bool(apply or create_cards)
            if not want_card:
                gate = evaluate_upstream_drift_gate(
                    opt_in_enabled=True,
                    url_ssrf_safe=True,
                    adapters_boundary_safe=True,
                    actionable_drift=True,
                    not_already_handled=not already_carded,
                    card_write_requested=False,
                    auto_remediation_opted_in=False,
                    remediation_safety_gates_ok=False,
                )
                item["gate_decision"] = gate
                sweep_decisions.append({"id": wid, "version": target_ver, "gate_decision": gate})
                continue

            card_res = card_actionable_drift(
                root,
                norm_item,
                raw_notes=norm_item.get("sanitized_notes") or None,
                dry_run=False,
                notify_board=notify_board,
            )
            if card_res.get("created"):
                cards_created.append({"id": wid, "card_id": card_res["card_id"], "version": target_ver, "severity": severity})
                open_fps[upstream_dedup_key(wid, target_ver)] = str(card_res["card_id"])
            elif card_res.get("deduplicated"):
                cards_deduplicated.append({"id": wid, "card_id": card_res.get("card_id"), "version": target_ver})
            gate = card_res["gate_decision"]
            item["card_id"] = card_res.get("card_id")
            item["gate_decision"] = gate
            sweep_decisions.append({"id": wid, "version": target_ver, "card_id": card_res.get("card_id"), "gate_decision": gate})
            continue

        # Case 2 & 3: approve_pr or autopilot_patch
        if not apply:
            if create_cards:
                card_res = card_actionable_drift(
                    root,
                    norm_item,
                    raw_notes=norm_item.get("sanitized_notes") or None,
                    dry_run=False,
                    notify_board=notify_board,
                )
                if card_res.get("created"):
                    cards_created.append({"id": wid, "card_id": card_res["card_id"], "version": target_ver, "severity": severity})
                    open_fps[upstream_dedup_key(wid, target_ver)] = str(card_res["card_id"])
                elif card_res.get("deduplicated"):
                    cards_deduplicated.append({"id": wid, "card_id": card_res.get("card_id"), "version": target_ver})
                gate = card_res["gate_decision"]
                item["card_id"] = card_res.get("card_id")
                item["gate_decision"] = gate
                sweep_decisions.append({"id": wid, "version": target_ver, "card_id": card_res.get("card_id"), "gate_decision": gate})
                continue

            gate = evaluate_upstream_drift_gate(
                opt_in_enabled=True,
                url_ssrf_safe=True,
                adapters_boundary_safe=True,
                actionable_drift=True,
                not_already_handled=not already_remediated,
                card_write_requested=False,
                auto_remediation_opted_in=True,
                remediation_safety_gates_ok=False,
            )
            item["gate_decision"] = gate
            sweep_decisions.append(
                {
                    "id": wid,
                    "version": target_ver,
                    "gate_decision": gate,
                    "would_require_human_approval": eff_mode == "approve_pr",
                    "owns_paths": validated_adapters,
                }
            )
            continue

        # apply == True for approve_pr or autopilot_patch:
        # Step A: File deduped #1 Inbox card (never auto-dispatched)
        card_res = card_actionable_drift(root, norm_item, dry_run=False, notify_board=notify_board)
        card_id = str(card_res.get("card_id") or existing_cid or f"UPSTREAM-{wid}")
        if card_res.get("created"):
            cards_created.append({"id": wid, "card_id": card_id, "version": target_ver, "severity": severity})
            open_fps[upstream_dedup_key(wid, target_ver)] = card_id
        elif card_res.get("deduplicated"):
            cards_deduplicated.append({"id": wid, "card_id": card_id, "version": target_ver})
        item["card_id"] = card_id

        if already_remediated:
            gate = evaluate_upstream_drift_gate(
                opt_in_enabled=True,
                url_ssrf_safe=True,
                adapters_boundary_safe=True,
                actionable_drift=True,
                not_already_handled=False,
                card_write_requested=True,
                auto_remediation_opted_in=True,
                remediation_safety_gates_ok=False,
            )
            item["gate_decision"] = gate
            sweep_decisions.append({"id": wid, "version": target_ver, "card_id": card_id, "gate_decision": gate})
            continue

        hold_reasons: list[str] = []
        if eff_mode == "approve_pr":
            hw_rec = cns_human_wait.get_human_wait_record(root, inbox_epic_id, card_id)
            human_approved = bool(
                isinstance(hw_rec, dict)
                and str(hw_rec.get("status") or "").strip().lower() == "resumed"
                and not bool(hw_rec.get("active"))
            )
            if not human_approved:
                hw_res = cns_human_wait.request_human_wait(
                    root,
                    inbox_epic_id,
                    card_id,
                    awaiting_kind="permission",
                    reason=f"Approve isolated Draft PR remediation for upstream {wid} -> {target_ver}",
                    actor=actor,
                )
                hold_reasons.append("awaiting_human_permission")
                item["human_wait"] = {
                    "epic_id": inbox_epic_id,
                    "card_id": card_id,
                    "status": hw_res.get("status"),
                    "awaiting_kind": hw_res.get("awaiting_kind"),
                }
            gates_ok = human_approved
        else:
            # autopilot_patch
            gates_ok, hold_reasons = _evaluate_autopilot_patch_safety(
                root,
                watch_id=wid,
                card_id=card_id,
                owned_adapters=validated_adapters,
                hold_for_human=bool(
                    item.get("hold_for_human")
                    or prev_entry.get("hold_for_human")
                    or card_res.get("hold_for_human")
                    or int(item.get("suspicious_warning_count") or prev_entry.get("suspicious_warning_count") or 0) > 0
                ),
                sanitized_notes=str(item.get("sanitized_notes") or item.get("fenced_notes") or ""),
                master_policy=master_policy,
            )

        gate = evaluate_upstream_drift_gate(
            opt_in_enabled=True,
            url_ssrf_safe=True,
            adapters_boundary_safe=True,
            actionable_drift=True,
            not_already_handled=True,
            card_write_requested=True,
            auto_remediation_opted_in=True,
            remediation_safety_gates_ok=gates_ok,
        )
        item["gate_decision"] = gate
        item["hold_reasons"] = hold_reasons

        if gate == "allow_isolated_draft_pr":
            planned_count += 1
            plan = _build_isolated_draft_pr_plan(
                watch_id=wid,
                target_version=target_ver,
                mode=eff_mode,
                card_id=card_id,
                owned_adapters=validated_adapters,
            )
            remediation_plans.append(plan)
            item["remediation_plan"] = plan
            with _upstream_watch_lock(root):
                cur_state = _read_state_unlocked(root)
                cur_entries = dict(cur_state.get("entries") or {})
                cur_rec = dict(cur_entries.get(wid) or prev_entry)
                cur_rec["last_card_id"] = card_id
                cur_rec["last_card_version"] = target_ver
                cur_rec["last_remediated_version"] = target_ver
                cur_rec["last_remediation_mode"] = eff_mode
                cur_rec["last_remediation_decision"] = gate
                cur_entries[wid] = _sanitize_state_entry(cur_rec)
                cur_state["entries"] = cur_entries
                _write_state_unlocked(root, cur_state)
            sweep_decisions.append(
                {
                    "id": wid,
                    "version": target_ver,
                    "card_id": card_id,
                    "gate_decision": gate,
                    "remediation_plan": plan,
                }
            )
        else:
            held_count += 1
            with _upstream_watch_lock(root):
                cur_state = _read_state_unlocked(root)
                cur_entries = dict(cur_state.get("entries") or {})
                cur_rec = dict(cur_entries.get(wid) or prev_entry)
                cur_rec["last_card_id"] = card_id
                cur_rec["last_card_version"] = target_ver
                cur_rec["last_remediation_mode"] = eff_mode
                cur_rec["last_remediation_decision"] = gate
                cur_entries[wid] = _sanitize_state_entry(cur_rec)
                cur_state["entries"] = cur_entries
                _write_state_unlocked(root, cur_state)
            sweep_decisions.append(
                {
                    "id": wid,
                    "version": target_ver,
                    "card_id": card_id,
                    "gate_decision": gate,
                    "hold_reasons": hold_reasons,
                }
            )

    return {
        "ok": bool(check_res.get("ok", True)),
        "enabled": True,
        "status": "held" if held_count > 0 else ("planned" if planned_count > 0 else "checked"),
        "offline": bool(offline),
        "apply": bool(apply),
        "dry_run": not bool(apply) and not bool(create_cards),
        "remediation_mode": eff_mode,
        "configured_remediation_mode": manifest["remediation_mode"],
        "mode_clamped": mode_clamped,
        "checked": int(check_res.get("checked", 0) or 0),
        "actionable": int(check_res.get("actionable", 0) or 0),
        "clean": int(check_res.get("clean", 0) or 0),
        "errors": int(check_res.get("errors", 0) or 0),
        "held_count": held_count,
        "planned_count": planned_count,
        "cards_created": cards_created,
        "cards_deduplicated": cards_deduplicated,
        "remediation_plans": remediation_plans,
        "decisions": sweep_decisions,
        "results": check_res.get("results", []),
    }


# ---------------------------------------------------------------------------
# CLI Subparser & Formatting (`cns upstream init|check|ack|status|sweep`)
# ---------------------------------------------------------------------------


def format_upstream_report(report: Mapping[str, Any], *, action: str = "status") -> str:
    """Format a concise human-readable summary for ``cns upstream`` CLI commands."""
    if action == "init":
        mode_lbl = "written" if report.get("written") else ("exists" if report.get("already_exists") else "dry-run")
        cands = report.get("detected_candidates") or []
        lines = [
            f"Upstream Drift Radar init ({mode_lbl}): {report.get('path')}",
            f"Detected project dependency/spec candidates: {len(cands)} (always opt-in disabled by default)",
        ]
        for c in cands[:10]:
            lines.append(f"  - [{c.get('kind')}] {c.get('name')} ({c.get('source_file')})")
        return "\n".join(lines)

    if action == "ack":
        return (
            f"Upstream Drift Radar ack: {report.get('watch_id')} -> {report.get('acked_version')} "
            f"(by={report.get('acked_by')}, manifest_updated={report.get('manifest_updated')})"
        )

    if not report.get("enabled"):
        return "Upstream Drift Radar: disabled (opt-in required in cns/upstream_watch.yaml; 0 network calls)."

    act = int(report.get("actionable_count", report.get("actionable", 0)) or 0)
    cln = int(report.get("clean_count", report.get("clean", 0)) or 0)
    err = int(report.get("error_count", report.get("errors", 0)) or 0)
    mode = str(report.get("remediation_mode") or "report_only")
    lines = [
        f"Upstream Drift Radar ({action} | mode={mode}): actionable={act}, clean={cln}, errors={err}"
    ]
    items = report.get("actionable") if "actionable" in report and isinstance(report.get("actionable"), list) else (report.get("results") or [])
    for it in items:
        if not isinstance(it, Mapping):
            continue
        wid = it.get("id")
        ver = it.get("latest_version") or it.get("latest_seen_version") or "-"
        st = it.get("status")
        gd = it.get("gate_decision") or ""
        cid = f" card={it['card_id']}" if it.get("card_id") else ""
        lines.append(f"  - [{st}] {wid} ({ver}){cid} {gd}".rstrip())
    return "\n".join(lines)


def register_upstream_subparser(subparsers: Any) -> Any:
    """Register the ``upstream`` subcommand (``init|check|ack|status|sweep``) on argparse subparsers."""
    up_p = subparsers.add_parser(
        "upstream",
        help="opt-in $0 upstream ecosystem drift radar (init|check|ack|status|sweep)",
    )
    up_sub = up_p.add_subparsers(dest="upstream_cmd", required=True)

    # init
    p_init = up_sub.add_parser("init", help="preview or write opt-in-disabled cns/upstream_watch.yaml")
    p_init.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
    init_grp = p_init.add_mutually_exclusive_group()
    init_grp.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview without writing files (default)")
    init_grp.add_argument("--write", action="store_true", help="write cns/upstream_watch.yaml (enabled: false)")
    p_init.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")

    # check
    p_chk = up_sub.add_parser("check", help="check enabled upstream watches (zero calls when disabled or --offline)")
    p_chk.add_argument("--repo", type=Path, default=None, help="repository root")
    p_chk.add_argument("--id", dest="ids", nargs="+", action="extend", default=[], help="specific watch ID(s) to check")
    chk_grp = p_chk.add_mutually_exclusive_group()
    chk_grp.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview check without writing state or cards (default)")
    chk_grp.add_argument("--card", action="store_true", help="record state and create deduplicated #1 Inbox cards on drift")
    p_chk.add_argument("--offline", action="store_true", help="read cached state only with zero network calls")
    p_chk.add_argument("--strict", action="store_true", help="exit 2 when actionable drift is detected")
    p_chk.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="exclude private watches and redact card IDs (PRIV-06)")
    p_chk.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")

    # ack
    p_ack = up_sub.add_parser("ack", help="acknowledge a drifted upstream version and mark checked_clean")
    p_ack.add_argument("entry_id", help="upstream watch entry ID")
    p_ack.add_argument("--version", required=True, help="audited upstream version to record")
    p_ack.add_argument("--by", dest="actor", default="human", help="actor recording the acknowledgement (default: human)")
    p_ack.add_argument("--note", default="", help="optional acknowledgement note")
    p_ack.add_argument("--repo", type=Path, default=None, help="repository root")
    p_ack.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")

    # status
    p_st = up_sub.add_parser("status", help="offline read-only upstream drift status (0 network calls, 0 disk writes)")
    p_st.add_argument("--repo", type=Path, default=None, help="repository root")
    p_st.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="exclude private watches and redact card IDs (PRIV-06)")
    p_st.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")

    # sweep
    p_sw = up_sub.add_parser("sweep", help="graduated periodic maintenance sweeper (report_only|approve_pr|autopilot_patch)")
    p_sw.add_argument("--repo", type=Path, default=None, help="repository root")
    p_sw.add_argument("--mode", choices=REMEDIATION_MODES, default=None, help="override remediation mode (clamped by policy)")
    p_sw.add_argument("--apply", action="store_true", help="apply configured remediation gate (default: dry-run)")
    p_sw.add_argument("--card", action="store_true", help="file deduplicated #1 Inbox cards on actionable drift")
    p_sw.add_argument("--offline", action="store_true", help="evaluate cached state offline with zero network calls")
    p_sw.add_argument("--strict", action="store_true", help="exit 3 if held for human approval, or exit 2 on actionable drift")
    p_sw.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="exclude private watches (PRIV-06)")
    p_sw.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")

    return up_p


def _resolve_cli_repo_root(args: Any, epic_mod: Any | None) -> Path:
    raw_repo = getattr(args, "repo", None)
    if raw_repo is not None:
        return Path(raw_repo).expanduser().resolve()
    if epic_mod is not None and hasattr(epic_mod, "_resolve_cli_repo_root"):
        return epic_mod._resolve_cli_repo_root(None)
    return Path.cwd().resolve()


def cmd_upstream(args: Any, *, epic_mod: Any | None = None) -> int:
    """CLI handler for ``cns upstream init|check|ack|status|sweep``."""
    repo_root = _resolve_cli_repo_root(args, epic_mod)
    sub_cmd = str(getattr(args, "upstream_cmd", "") or "").strip()
    as_json = bool(getattr(args, "as_json", False))

    if sub_cmd == "init":
        write_flag = bool(getattr(args, "write", False)) and not bool(getattr(args, "dry_run", False))
        res = init_upstream_watch_manifest(repo_root, write=write_flag)
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(format_upstream_report(res, action="init"))
        return 0 if res.get("ok", True) else 1

    if sub_cmd == "status":
        res = get_upstream_status_summary(
            repo_root,
            exclude_private=bool(getattr(args, "exclude_private", False)),
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(format_upstream_report(res, action="status"))
        return 0 if res.get("ok", True) else 1

    if sub_cmd == "ack":
        res = ack_upstream_version(
            repo_root,
            str(args.entry_id),
            version=str(args.version),
            acked_by=str(getattr(args, "actor", "human") or "human"),
            note=str(getattr(args, "note", "") or ""),
            update_manifest=True,
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(format_upstream_report(res, action="ack"))
        return 0 if res.get("ok", True) else 1

    if sub_cmd == "check":
        create_cards = bool(getattr(args, "card", False)) and not bool(getattr(args, "dry_run", False))
        dry_run = not create_cards
        raw_ids = list(getattr(args, "ids", None) or ())
        res = check_upstreams(
            repo_root,
            offline=bool(getattr(args, "offline", False)),
            watch_ids=raw_ids or None,
            dry_run=dry_run,
            create_cards=create_cards,
            write_state=not dry_run,
            exclude_private=bool(getattr(args, "exclude_private", False)),
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(format_upstream_report(res, action="check"))
        if bool(getattr(args, "strict", False)) and int(res.get("actionable", 0) or 0) > 0:
            return 2
        return 0 if res.get("ok", True) else 1

    if sub_cmd == "sweep":
        apply_flag = bool(getattr(args, "apply", False))
        card_flag = bool(getattr(args, "card", False))
        strict_flag = bool(getattr(args, "strict", False))
        res = sweep_upstreams(
            repo_root,
            mode=getattr(args, "mode", None),
            apply=apply_flag,
            create_cards=card_flag,
            offline=bool(getattr(args, "offline", False)),
            exclude_private=bool(getattr(args, "exclude_private", False)),
        )
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(format_upstream_report(res, action="sweep"))
        held = int(res.get("held_count", 0) or 0)
        if held > 0 and (apply_flag or strict_flag):
            return 3
        if strict_flag and int(res.get("actionable", 0) or 0) > 0:
            return 2
        return 0 if res.get("ok", True) else 1

    raise UpstreamConfigError(f"Unknown upstream subcommand: {sub_cmd!r}")


__all__ = [
    "DEFAULT_BREAKING_KEYWORDS",
    "DEFAULT_CHECK_INTERVAL_HOURS",
    "DEFAULT_TIMEOUT_SECONDS",
    "FILTER_MODES",
    "MAX_FEED_BYTES",
    "MAX_NOTES_CHARS",
    "MAX_TIMEOUT_SECONDS",
    "MAX_XML_DEPTH",
    "MAX_XML_ELEMENTS",
    "MIN_TIMEOUT_SECONDS",
    "ParsedVersion",
    "REMEDIATION_MODES",
    "SCHEMA_VERSION",
    "SEVERITIES",
    "SOURCE_TYPES",
    "UPSTREAM_DRIFT_GATE_DECISIONS",
    "UpstreamBoundaryError",
    "UpstreamConfigError",
    "UpstreamError",
    "UpstreamFetchError",
    "UpstreamParseError",
    "UpstreamSSRFError",
    "UpstreamStorageError",
    "VERSION_SCHEMES",
    "WATCH_ID_RE",
    "ack_upstream_version",
    "build_upstream_opener",
    "card_actionable_drift",
    "check_upstreams",
    "cmd_upstream",
    "evaluate_actionability",
    "evaluate_upstream_drift_gate",
    "fetch_upstream_feed",
    "format_upstream_report",
    "get_upstream_status_summary",
    "init_upstream_watch_manifest",
    "is_swarmcns_source_repo",
    "load_upstream_state",
    "load_upstream_watch_manifest",
    "match_breaking_signals",
    "parse_atom_feed",
    "parse_version",
    "register_upstream_subparser",
    "sanitize_and_fence_notes",
    "sweep_upstreams",
    "upstream_dedup_key",
    "upstream_lock_path",
    "upstream_state_dir",
    "upstream_state_path",
    "validate_owned_adapters",
    "validate_upstream_url",
]
