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
        CNS_VERSION = "2.5.0"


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
        return _default_manifest(config_path=str(manifest_path), exists=True)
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
            "already_exists": target.exists(),
            "path": str(target),
            "yaml": yaml_preview,
        }

    if target.exists():
        return {
            "ok": True,
            "written": False,
            "already_exists": True,
            "path": str(target),
            "yaml": target.read_text(encoding="utf-8"),
        }

    atomic_write_yaml(target, payload, sort_keys=False)
    return {
        "ok": True,
        "written": True,
        "already_exists": False,
        "path": str(target),
        "yaml": yaml_preview,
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
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise UpstreamStorageError(f"{state_file} is not a regular file")
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            raw_text = fh.read()
    except UpstreamStorageError:
        raise
    except (OSError, UnicodeDecodeError) as exc:
        raise UpstreamStorageError(f"Failed reading {state_file}: {exc}") from exc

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
        "last_card_id": str(entry["last_card_id"])[:128] if entry.get("last_card_id") else None,
        "last_card_version": str(entry["last_card_version"])[:128] if entry.get("last_card_version") else None,
        "acked_at": str(entry["acked_at"])[:64] if entry.get("acked_at") else None,
        "acked_by": str(entry["acked_by"])[:64] if entry.get("acked_by") else None,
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


def load_upstream_state(repo_root: Path | str) -> dict[str, Any]:
    """Read ``.cns-local/upstream_state.json`` safely with zero network calls."""
    with _upstream_watch_lock(repo_root):
        return _read_state_unlocked(repo_root)


def get_upstream_status_summary(
    repo_root: Path | str,
    *,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return read-only Upstream Drift Radar status summary with ZERO network/DNS calls."""
    root = Path(repo_root).expanduser().resolve()
    manifest_error: str | None = None
    try:
        manifest = load_upstream_watch_manifest(root, strict_boundaries=False, master_policy=master_policy)
    except UpstreamConfigError as exc:
        manifest = _default_manifest(config_path=str(_manifest_path_for_read(root)), exists=True)
        manifest_error = str(exc)

    state_error: str | None = None
    try:
        state = load_upstream_state(root)
    except UpstreamStorageError as exc:
        state = _default_state()
        state_error = str(exc)

    entries = state.get("entries") or {}
    actionable = [
        {"id": wid, **ent}
        for wid, ent in sorted(entries.items())
        if isinstance(ent, dict) and ent.get("status") == "actionable_drift"
    ]
    clean_count = sum(1 for ent in entries.values() if isinstance(ent, dict) and ent.get("status") == "checked_clean")
    error_count = sum(1 for ent in entries.values() if isinstance(ent, dict) and ent.get("status") == "error")

    return {
        "ok": manifest_error is None and state_error is None,
        "enabled": bool(manifest["enabled"]),
        "manifest_exists": bool(manifest["exists"]),
        "config_path": manifest["config_path"],
        "remediation_mode": manifest["remediation_mode"],
        "check_interval_hours": manifest["check_interval_hours"],
        "include_prereleases": bool(manifest["include_prereleases"]),
        "clamped_off": bool(manifest.get("clamped_off")),
        "clamped_mode": bool(manifest.get("clamped_mode")),
        "watch_count": len(manifest["watches"]),
        "last_check_epoch": state.get("last_check_epoch"),
        "actionable_count": len(actionable),
        "clean_count": clean_count,
        "error_count": error_count,
        "actionable": actionable,
        "entries": entries,
        "recent_checks": state.get("recent_checks") or [],
        "error": manifest_error or state_error,
    }


def ack_upstream_version(
    repo_root: Path | str,
    watch_id: str,
    version: str | None = None,
    *,
    acked_by: str = "human",
) -> dict[str, Any]:
    """Acknowledge a drifted upstream version locally in ``upstream_state.json`` (zero network calls)."""
    wid = str(watch_id or "").strip()
    if not wid or not WATCH_ID_RE.fullmatch(wid):
        raise UpstreamConfigError(f"Invalid upstream watch id {watch_id!r}")

    now_epoch = time.time()
    now_iso = _utc_iso(now_epoch)
    with _upstream_watch_lock(repo_root):
        state = _read_state_unlocked(repo_root)
        entries = dict(state.get("entries") or {})
        existing = dict(entries.get(wid) or {})
        target_ver = str(version).strip() if version else str(existing.get("latest_seen_version") or "").strip()
        if not target_ver:
            raise UpstreamConfigError(f"No version specified and no latest_seen_version recorded for {wid!r}")

        existing["last_audited_version"] = target_ver
        if not existing.get("latest_seen_version"):
            existing["latest_seen_version"] = target_ver
        existing["status"] = "checked_clean"
        existing["reason"] = "acked"
        existing["bump_kind"] = "none"
        existing["matched_signals"] = []
        existing["acked_at"] = now_iso
        existing["acked_by"] = str(acked_by or "human").strip()[:64]
        entries[wid] = _sanitize_state_entry(existing)
        state["entries"] = entries
        state_file = _write_state_unlocked(repo_root, state)

    return {
        "ok": True,
        "watch_id": wid,
        "acked_version": target_ver,
        "acked_at": now_iso,
        "acked_by": existing["acked_by"],
        "state_path": str(state_file),
    }


# ---------------------------------------------------------------------------
# Main Check Orchestration (Zero-Network when Disabled or Offline)
# ---------------------------------------------------------------------------


def check_upstreams(
    repo_root: Path | str,
    *,
    offline: bool = False,
    watch_id: str | None = None,
    dry_run: bool = False,
    write_state: bool = True,
    fetcher: Callable[..., dict[str, Any]] | None = None,
    timeout_seconds: float | None = None,
    master_policy: Mapping[str, Any] | None = None,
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
            "offline": bool(offline),
            "dry_run": bool(dry_run),
            "gate_decision": gate,
            "checked": 0,
            "actionable": 0,
            "clean": 0,
            "errors": 0,
            "results": [],
        }

    if offline:
        summary = get_upstream_status_summary(root, master_policy=master_policy)
        return {
            "ok": summary["ok"],
            "enabled": True,
            "offline": True,
            "dry_run": bool(dry_run),
            "gate_decision": "allow_report_dry_run",
            "checked": 0,
            "actionable": summary["actionable_count"],
            "clean": summary["clean_count"],
            "errors": summary["error_count"],
            "results": summary["actionable"],
        }

    watches = list(manifest["watches"])
    if watch_id is not None:
        clean_wid = str(watch_id).strip()
        watches = [w for w in watches if w["id"] == clean_wid]

    now_epoch = time.time()
    results: list[dict[str, Any]] = []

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
                    card_write_requested=not dry_run,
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
                    card_write_requested=not dry_run,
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
                            "status": entry_rec["status"],
                            "reason": "not_modified_304",
                            "latest_version": entry_rec.get("latest_seen_version"),
                            "last_audited_version": effective_audited or None,
                            "not_modified": True,
                            "gate_decision": "suppress_patch_noise" if entry_rec["status"] == "checked_clean" else "allow_report_dry_run",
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
                not_already_handled = not (
                    prev.get("last_card_version")
                    and latest_ver
                    and str(prev.get("last_card_version")).strip() == latest_ver
                )
                gate = evaluate_upstream_drift_gate(
                    opt_in_enabled=True,
                    url_ssrf_safe=True,
                    adapters_boundary_safe=True,
                    actionable_drift=bool(action_info["actionable"]),
                    not_already_handled=not_already_handled,
                    card_write_requested=not dry_run,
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
                        "canary_status": watch.get("canary_status"),
                    }
                )
                entries[wid] = entry_rec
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
                        "fenced_notes": fenced_info["fenced_notes"],
                        "suspicious_warnings": fenced_info["suspicious_warnings"],
                        "hold_for_human": fenced_info["hold_for_human"],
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

    return {
        "ok": error_count == 0,
        "enabled": True,
        "offline": False,
        "dry_run": bool(dry_run),
        "remediation_mode": manifest["remediation_mode"],
        "checked": len(results),
        "actionable": actionable_count,
        "clean": clean_count,
        "errors": error_count,
        "results": results,
    }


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
    "check_upstreams",
    "evaluate_actionability",
    "evaluate_upstream_drift_gate",
    "fetch_upstream_feed",
    "get_upstream_status_summary",
    "init_upstream_watch_manifest",
    "is_swarmcns_source_repo",
    "load_upstream_state",
    "load_upstream_watch_manifest",
    "match_breaking_signals",
    "parse_atom_feed",
    "parse_version",
    "sanitize_and_fence_notes",
    "upstream_lock_path",
    "upstream_state_dir",
    "upstream_state_path",
    "validate_owned_adapters",
    "validate_upstream_url",
]
