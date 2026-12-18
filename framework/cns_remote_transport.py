"""SSRF-guarded pure-stdlib remote transport, rate fuse, external effects ledger,
guarded Auto-PR push/quarantine, and Cloudflare setup helpers for EOS (v1.9.0).

Pure Python 3.9+ stdlib (+ optional PyYAML via ``cns_config``) + sibling EOS
safety modules (``_atomic``, ``cns_config``, ``cns_diff``, ``cns_autopilot_kernel``).
Zero third-party HTTP/SDK dependencies, zero ``urllib.request.urlopen()`` calls,
zero ``shell=True``, zero ``framework/ -> modules/`` imports, and zero nested
``epic_lock`` / ``board_lock`` acquisitions.

Security invariants:
1. Strict HTTPS-only host allowlist (``ALLOWED_REMOTE_HOSTS`` plus optional TLS
   SMTP host loaded solely from ``0o600`` symlink-free local config).
2. Blocks literal and DNS-resolved private/loopback/link-local/metadata/ULA IPs
   and HTTP 3xx redirects to non-allowlisted hosts or unsafe IPs.
3. Rejects URL-embedded credentials; reads tokens solely from environment
   variables and scrubs tokens from all exceptions, logs, and ledger metadata.
4. Persists conditional ETag/If-Modified-Since cursors, physical outbound
   rate-limit/idempotency fuse state, and external side-effects ledger strictly
   under gitignored ``.eos-local/`` with symlink-free checks, ``O_NOFOLLOW``,
   and atomic ``0o600`` writes.
5. Sole home of Auto-PR ``git push`` (preserving AST ban in ``modules/autopilot/``),
   enforcing opt-in, ``push_policy != "no_push"``, ``eos/autopilot/`` branch
   prefix, verification gates, secret-hygiene diff scan, physical PR rate fuse,
   and draft-only human merge wall.
"""

from __future__ import annotations

import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import re
import socket
import ssl
import stat
import subprocess
import tempfile
import time
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence
import urllib.error
import urllib.parse
import urllib.request

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - optional PyYAML fallback
    yaml = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from ._atomic import atomic_write_json
    except ImportError:  # pragma: no cover
        atomic_write_json = None  # type: ignore[assignment]

try:
    import cns_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_config = None  # type: ignore[assignment]

try:
    import cns_diff  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_diff  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_diff = None  # type: ignore[assignment]

try:
    import cns_autopilot_kernel  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_autopilot_kernel  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_autopilot_kernel = None  # type: ignore[assignment]

try:
    import cns_secret_patterns  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback (stdlib-only module)
    from . import cns_secret_patterns  # type: ignore[no-redef]


SCHEMA_VERSION = 1

ALLOWED_REMOTE_HOSTS: frozenset[str] = frozenset(
    {
        "api.github.com",
        "api.cloudflare.com",
        "api.resend.com",
    }
)

DEFAULT_TIMEOUT_SECONDS = 15.0
MIN_TIMEOUT_SECONDS = 0.5
MAX_TIMEOUT_SECONDS = 60.0
MAX_REDIRECTS = 3
MAX_RESPONSE_BYTES = 16 * 1024 * 1024  # 16 MiB
MAX_ERROR_BODY_BYTES = 64 * 1024  # 64 KiB
GIT_TIMEOUT_SECONDS = 30.0

DEFAULT_MAX_PRS_PER_HOUR = 3
DEFAULT_MAX_GITHUB_REPLIES_PER_HOUR = 10
DEFAULT_MAX_EMAILS_PER_HOUR = 5
DEFAULT_MAX_REPLIES_PER_THREAD_PER_DAY = 2

FUSE_WINDOW_HOUR_SECONDS = 3600.0
FUSE_WINDOW_DAY_SECONDS = 86400.0
FUSE_IDEMPOTENCY_RETENTION_SECONDS = 7 * 86400.0
MAX_FUSE_RECORDS = 2000
MAX_LEDGER_RECORDS = 5000

FUSE_KINDS: tuple[str, ...] = ("pr", "github_reply", "email")
FUSE_REFUSAL_CODES: tuple[str, ...] = (
    "rate_limit_exceeded",
    "thread_daily_cap_exceeded",
    "duplicate_idempotency_key",
)

REVERSIBILITY_DRAFT_PR = "REVERSIBLE_EXTERNAL_DRAFT_PR"
REVERSIBILITY_IRREVERSIBLE = "IRREVERSIBLE_EXTERNAL"

AUTOPILOT_BRANCH_PREFIX = "eos/autopilot/"

_BLOCKED_IP_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)

_BLOCKED_HOSTNAMES: frozenset[str] = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata.google.internal",
        "metadata.goog",
    }
)

_SAFE_ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SAFE_HOSTNAME_RE = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
_SAFE_OWNER_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SAFE_REMOTE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SAFE_GIT_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/^~-]{0,199}$")
_SAFE_AUTOPILOT_BRANCH_RE = re.compile(r"^eos/autopilot/[A-Za-z0-9._/-]+$")
_SAFE_ZONE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SAFE_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

_TOKEN_SCRUB_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bre_[A-Za-z0-9_]{12,}\b"), "[REDACTED_RESEND_KEY]"),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"), "[REDACTED_PEM_HEADER]"),
    (re.compile(r"(?i)\b(Bearer|Token|Basic)\s+[A-Za-z0-9._~+/=-]{8,}"), r"\1 [REDACTED]"),
    (
        re.compile(r"(?i)(\b(?:api_key|apikey|token|secret|password|passwd|auth_token|cf_token|resend_api_key)\s*[=:]\s*)([^\s\"',;}{]+)"),
        r"\1[REDACTED]",
    ),
)

_FORBIDDEN_PUSH_FLAGS: frozenset[str] = frozenset(
    {
        "-f",
        "--force",
        "--force-with-lease",
        "--force-if-includes",
        "--no-verify",
        "--mirror",
        "--all",
        "--prune",
        "--delete",
    }
)

_SENSITIVE_PATH_PREFIXES: tuple[str, ...] = (
    ".cns-local/",
    ".cns-board/",
    ".cns-chat/",
    ".cns-site/",
    ".eos-local/",
    ".eos-board/",
    ".eos-chat/",
    ".eos-site/",
    ".private-provenance/",
    "internal/",
)

_KIND_ALIASES: dict[str, str] = {
    "pr": "pr",
    "draft_pr": "pr",
    "autopilot_pr": "pr",
    "github_reply": "github_reply",
    "github_comment": "github_reply",
    "issue_reply": "github_reply",
    "discussion_reply": "github_reply",
    "email": "email",
    "email_reply": "email",
    "resend_email": "email",
    "smtp_email": "email",
}


class RemoteTransportError(RuntimeError):
    """Base error for EOS SSRF-guarded remote transport operations."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "remote_transport_error",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details: dict[str, Any] = dict(details or {})


class RemoteTransportConfigError(RemoteTransportError, ValueError):
    """Raised when local remote-transport config or env token config is invalid."""


class RemoteTransportValidationError(RemoteTransportError, ValueError):
    """Raised when URL, branch, target, or payload parameters fail validation."""


class RemoteTransportSSRFError(RemoteTransportValidationError):
    """Raised when an outbound URL violates HTTPS, allowlist, or SSRF IP rules."""


class RemoteTransportRateLimitError(RemoteTransportError):
    """Raised when an outbound action violates rate limits or idempotency dedup."""


class RemoteTransportHTTPError(RemoteTransportError):
    """Raised when an outbound HTTPS request returns a 4xx/5xx error."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        redacted_url: str = "<redacted>",
        body: str = "",
        code: str = "http_error",
    ) -> None:
        super().__init__(message, code=code, details={"status": status, "redacted_url": redacted_url})
        self.status = status
        self.redacted_url = redacted_url
        self.body = body


class RemoteTransportPushError(RemoteTransportError):
    """Raised when guarded Auto-PR branch push refuses or fails."""


def _utc_iso(now_ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(float(now_ts), tz=timezone.utc) if now_ts is not None else datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 0x20 or (0x7F <= code <= 0x9F):
            return True
    return False


def _clamp_timeout(raw: Any) -> float:
    if raw is None or isinstance(raw, bool):
        return DEFAULT_TIMEOUT_SECONDS
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_SECONDS
    if val != val:
        return DEFAULT_TIMEOUT_SECONDS
    return max(MIN_TIMEOUT_SECONDS, min(MAX_TIMEOUT_SECONDS, val))


def _resolve_repo_root(repo_root: Path | str) -> Path:
    return Path(repo_root).expanduser().resolve()


def _resolve_local_dir(repo_root: Path | str) -> Path:
    root = _resolve_repo_root(repo_root)
    if cns_config is not None and hasattr(cns_config, "resolve_repo_state_dir"):
        return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    mg = root / ".cns-local"
    eos = root / ".eos-local"
    return eos if (eos.exists() or eos.is_symlink()) and not (mg.exists() or mg.is_symlink()) else mg


def remote_cursors_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/remote_cursors.json`` (or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "remote_cursors.json"


def remote_fuse_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/remote_fuse.json`` (or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "remote_fuse.json"


def external_effects_ledger_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/external_effects_ledger.json`` (or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "external_effects_ledger.json"


def local_remote_config_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/remote_transport.yaml`` (or ``.eos-local/...``)."""
    return _resolve_local_dir(repo_root) / "remote_transport.yaml"


def _remote_lock_path(repo_root: Path | str) -> Path:
    return _resolve_local_dir(repo_root) / "remote_transport.lock"


def _assert_no_symlink_ancestors(target: Path, *, stop_at: Path, label: str) -> None:
    """Refuse symlinks at ``target`` or any intermediate path component under ``stop_at``."""
    cur = target
    while True:
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise RemoteTransportConfigError(
                    f"Refusing symlinked path component for {label}: {cur}",
                    code="symlink_refused",
                    details={"path": str(cur)},
                )
        except OSError as exc:
            raise RemoteTransportConfigError(
                f"Failed to inspect path component for {label} ({cur}): {exc}",
                code="path_inspect_error",
            ) from exc
        if cur == stop_at or cur.parent == cur:
            break
        cur = cur.parent


def _ensure_safe_eos_local_dir(repo_root: Path, *, create: bool = True) -> Path:
    resolved_root = _resolve_repo_root(repo_root)
    for cand_name in (".cns-local", ".eos-local"):
        _assert_no_symlink_ancestors(resolved_root / cand_name, stop_at=resolved_root, label=cand_name)
    local_dir = _resolve_local_dir(resolved_root)
    if local_dir.exists():
        if not local_dir.is_dir():
            raise RemoteTransportConfigError(
                f"Expected directory at {local_dir}, found non-directory",
                code="invalid_eos_local_dir",
            )
    elif create:
        local_dir.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            try:
                os.chmod(local_dir, 0o700)
            except OSError:
                pass
    if local_dir.exists():
        resolved_local = local_dir.resolve()
        if not resolved_local.is_relative_to(resolved_root):
            raise RemoteTransportConfigError(
                f".eos-local escapes repo root: {resolved_local}",
                code="path_escape",
            )
    return local_dir


def _is_git_tracked(path: Path, *, repo_root: Path | None = None) -> bool:
    resolved = path.resolve()
    git_root = repo_root.resolve() if repo_root is not None else None
    if git_root is None:
        for cand in (resolved.parent, *resolved.parent.parents):
            if (cand / ".git").exists():
                git_root = cand
                break
    if git_root is None or not (git_root / ".git").exists():
        return False
    try:
        rel = resolved.relative_to(git_root)
    except ValueError:
        return False
    try:
        proc = subprocess.run(
            ["git", "-C", str(git_root), "ls-files", "--error-unmatch", "--", rel.as_posix()],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _read_text_nofollow_0600(
    path: Path,
    *,
    boundary_root: Path,
    label: str,
    require_0600: bool = False,
) -> str | None:
    """Safely read a regular file via ``O_NOFOLLOW`` with optional strict ``0o600`` check."""
    _assert_no_symlink_ancestors(path, stop_at=boundary_root, label=label)
    if not path.exists() and not os.path.islink(str(path)):
        return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise RemoteTransportConfigError(
            f"Refusing to open {label} ({path}): {exc}",
            code="unsafe_open",
        ) from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise RemoteTransportConfigError(
                f"{label} is not a regular file: {path}",
                code="not_regular_file",
            )
        if require_0600 and os.name != "nt":
            mode_bits = stat.S_IMODE(st.st_mode)
            if mode_bits != 0o600:
                raise RemoteTransportConfigError(
                    f"{label} ({path}) must have mode 0o600 (found {oct(mode_bits)})",
                    code="insecure_permissions",
                )
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            fd = -1
            return fh.read()
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass


def _atomic_write_0600_json(path: Path, data: Any, *, repo_root: Path, label: str) -> Path:
    """Atomically write ``data`` as JSON at ``0o600`` after symlink-free validation."""
    resolved_root = _resolve_repo_root(repo_root)
    local_dir = _ensure_safe_eos_local_dir(resolved_root, create=True)
    _assert_no_symlink_ancestors(path, stop_at=resolved_root, label=label)
    if path.exists() and path.is_dir():
        raise RemoteTransportConfigError(f"Expected file at {path}, found directory", code="not_regular_file")

    if atomic_write_json is not None:
        return atomic_write_json(path, data, indent=2, ensure_ascii=False, mode=0o600)

    local_dir.mkdir(parents=True, exist_ok=True)
    fd, raw_temp = tempfile.mkstemp(prefix=".eos-remote.", suffix=".tmp", dir=str(local_dir))
    temp_path = Path(raw_temp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        if os.name != "nt":
            os.chmod(temp_path, 0o600)
        os.replace(temp_path, path)
        return path
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


@contextmanager
def _remote_transport_lock(repo_root: Path | str) -> Iterator[None]:
    """Acquire dedicated ``.eos-local/remote_transport.lock`` (never nested with epic/board locks)."""
    resolved_root = _resolve_repo_root(repo_root)
    local_dir = _ensure_safe_eos_local_dir(resolved_root, create=True)
    lock_path = _remote_lock_path(resolved_root)
    _assert_no_symlink_ancestors(lock_path, stop_at=resolved_root, label="remote_transport.lock")
    if lock_path.exists() and lock_path.is_dir():
        raise RemoteTransportConfigError(f"Refusing directory at lock path: {lock_path}", code="invalid_lock")

    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(lock_path), flags, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise RemoteTransportConfigError(f"Lock target is not a regular file: {lock_path}", code="invalid_lock")
        if os.name != "nt" and hasattr(os, "fchmod"):
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


# ---------------------------------------------------------------------------
# 1. URL Redaction, Token Scrubbing & Strict SSRF Guard
# ---------------------------------------------------------------------------


def redact_url(url: str) -> str:
    """Preserve scheme + host (and optional port), redacting userinfo, paths, and queries."""
    if not isinstance(url, str):
        return "<redacted>"
    cleaned = url.strip()
    if not cleaned:
        return "<redacted>"
    try:
        parsed = urllib.parse.urlsplit(cleaned)
    except ValueError:
        return "<redacted>"

    scheme = parsed.scheme.lower()
    if not scheme:
        return "<redacted>"
    hostname = parsed.hostname or ""
    if not hostname:
        return f"{scheme}://<redacted>"

    host_part = f"[{hostname}]" if ":" in hostname else hostname
    try:
        port = parsed.port
    except ValueError:
        port = None
    netloc = f"{host_part}:{port}" if port is not None else host_part
    path = parsed.path or ""
    redacted_path = path if path in ("", "/") else "/<redacted>"
    redacted_query = "?<redacted>" if parsed.query else ""
    return f"{scheme}://{netloc}{redacted_path}{redacted_query}"


def scrub_tokens(
    text: str | None,
    *,
    extra_secrets: Sequence[str] = (),
) -> str:
    """Scrub env-injected secrets, API tokens, JWTs, PEM blocks, and URL credentials."""
    if text is None:
        return ""
    s = str(text)
    if not s:
        return ""

    for sec in extra_secrets:
        sec_str = str(sec or "").strip()
        if len(sec_str) >= 4:
            s = s.replace(sec_str, "[REDACTED]")

    # Strip userinfo from embedded URLs before pattern matching
    s = re.sub(r"(https?://)([^/\s@]+)@", r"\1[REDACTED]@", s, flags=re.IGNORECASE)

    if cns_autopilot_kernel is not None:
        try:
            s = cns_autopilot_kernel.scrub_secrets(s)
        except Exception:
            pass

    for pat, repl in _TOKEN_SCRUB_PATTERNS:
        s = pat.sub(repl, s)
    # Shared canonical credential patterns (age identities, DB URLs, vendor keys); applied
    # directly so coverage never depends on the optional autopilot-kernel import above.
    s, _ = cns_secret_patterns.redact_secret_tokens(s)
    return s


def _scrub_obj(obj: Any, *, extra_secrets: Sequence[str] = ()) -> Any:
    if isinstance(obj, str):
        return scrub_tokens(obj, extra_secrets=extra_secrets)
    if isinstance(obj, list):
        return [_scrub_obj(item, extra_secrets=extra_secrets) for item in obj]
    if isinstance(obj, tuple):
        return [_scrub_obj(item, extra_secrets=extra_secrets) for item in obj]
    if isinstance(obj, dict):
        return {
            scrub_tokens(str(k), extra_secrets=extra_secrets): _scrub_obj(v, extra_secrets=extra_secrets)
            for k, v in obj.items()
        }
    return obj


def _parse_ip_with_optional_scope(
    raw_host: str,
) -> tuple[ipaddress.IPv4Address | ipaddress.IPv6Address, str] | None:
    base, _, scope = raw_host.partition("%")
    try:
        return ipaddress.ip_address(base), scope
    except ValueError:
        if not scope:
            try:
                packed = socket.inet_aton(base)
                return ipaddress.IPv4Address(packed), ""
            except OSError:
                pass
        return None


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str | None:
    """Return a non-empty block reason if ``ip_obj`` is private/loopback/link-local/metadata/unsafe."""
    candidates: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = [ip_obj]
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            candidates.append(ip_obj.ipv4_mapped)
        if ip_obj.sixtofour is not None:
            candidates.append(ip_obj.sixtofour)
        if ip_obj.teredo is not None:
            candidates.extend(ip_obj.teredo)

    for cand in candidates:
        for net in _BLOCKED_IP_NETWORKS:
            if cand.version == net.version and cand in net:
                return f"blocked network {net}"
        if cand.is_loopback:
            return "loopback address"
        if cand.is_link_local:
            return "link-local / metadata address"
        if cand.is_private:
            return "private network address"
        if cand.is_unspecified:
            return "unspecified address"
        if cand.is_multicast:
            return "multicast address"
        if cand.is_reserved or not cand.is_global:
            return "reserved / non-global address"
    return None


def _validate_smtp_hostname(raw_host: str) -> str:
    host = str(raw_host or "").strip().lower().rstrip(".")
    if not host or _has_control_chars(host) or any(ch.isspace() for ch in host):
        raise RemoteTransportConfigError("Invalid optional SMTP host in local config", code="invalid_smtp_host")
    if _parse_ip_with_optional_scope(host) is not None:
        raise RemoteTransportConfigError("Optional SMTP host must be a DNS hostname, not an IP literal", code="invalid_smtp_host")
    if host in _BLOCKED_HOSTNAMES or host.endswith((".localhost", ".local", ".internal")):
        raise RemoteTransportConfigError(f"Blocked local/internal SMTP host: {host}", code="invalid_smtp_host")
    if not _SAFE_HOSTNAME_RE.fullmatch(host):
        raise RemoteTransportConfigError(f"Malformed optional SMTP host: {host!r}", code="invalid_smtp_host")
    return host


def load_optional_smtp_host(
    repo_root: Path | str | None = None,
    *,
    config_path: Path | str | None = None,
) -> str | None:
    """Load an optional TLS SMTP host exclusively from ``0o600`` symlink-free local config."""
    if config_path is not None:
        cand = Path(config_path).expanduser()
        boundary = cand.parent
        resolved_repo: Path | None = _resolve_repo_root(repo_root) if repo_root is not None else None
        if resolved_repo is not None:
            cand_resolved = cand.resolve() if not cand.is_symlink() else cand
            if cand_resolved.is_relative_to(resolved_repo):
                allowed_locals = (
                    (resolved_repo / ".cns-local").resolve() if not (resolved_repo / ".cns-local").is_symlink() else None,
                    (resolved_repo / ".eos-local").resolve() if not (resolved_repo / ".eos-local").is_symlink() else None,
                )
                if not any(ld is not None and cand_resolved.is_relative_to(ld) for ld in allowed_locals):
                    raise RemoteTransportConfigError(
                        f"Refusing remote_transport config outside .cns-local/ / .eos-local/: {cand}",
                        code="config_outside_eos_local",
                    )
                boundary = resolved_repo
    elif repo_root is not None:
        resolved_repo = _resolve_repo_root(repo_root)
        cand = local_remote_config_path(resolved_repo)
        boundary = resolved_repo
    else:
        return None

    if resolved_repo is not None and _is_git_tracked(cand, repo_root=resolved_repo):
        raise RemoteTransportConfigError(
            f"Refusing Git-tracked remote_transport config: {cand}",
            code="config_git_tracked",
        )

    raw_text = _read_text_nofollow_0600(
        cand,
        boundary_root=boundary,
        label="remote_transport config",
        require_0600=True,
    )
    if raw_text is None or not raw_text.strip():
        return None

    loaded: Any = None
    if cand.suffix.lower() == ".json":
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise RemoteTransportConfigError(f"Invalid JSON in {cand}: {exc}", code="invalid_config") from exc
    elif cns_config is not None:
        try:
            loaded = cns_config.yaml_safe_load(raw_text)
        except Exception as exc:
            raise RemoteTransportConfigError(f"Invalid YAML in {cand}: {exc}", code="invalid_config") from exc
    elif yaml is not None:  # pragma: no cover
        try:
            loaded = yaml.safe_load(raw_text)
        except Exception as exc:
            raise RemoteTransportConfigError(f"Invalid YAML in {cand}: {exc}", code="invalid_config") from exc
    else:  # pragma: no cover
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise RemoteTransportConfigError(f"Cannot parse {cand} without PyYAML or JSON: {exc}", code="invalid_config") from exc

    if loaded is None:
        return None
    if not isinstance(loaded, dict):
        raise RemoteTransportConfigError(f"remote_transport config {cand} must be a mapping", code="invalid_config")

    raw_smtp = loaded.get("smtp_host")
    if raw_smtp is None and isinstance(loaded.get("smtp"), dict):
        raw_smtp = loaded["smtp"].get("host")
    if raw_smtp is None or not str(raw_smtp).strip():
        return None
    return _validate_smtp_hostname(str(raw_smtp))


def effective_allowed_hosts(
    repo_root: Path | str | None = None,
    *,
    extra_smtp_host: str | None = None,
    config_path: Path | str | None = None,
) -> frozenset[str]:
    """Return ``ALLOWED_REMOTE_HOSTS`` plus optional verified ``0o600`` TLS SMTP host."""
    hosts = set(ALLOWED_REMOTE_HOSTS)
    smtp_host = load_optional_smtp_host(repo_root, config_path=config_path)
    if smtp_host:
        hosts.add(smtp_host)
    if extra_smtp_host:
        hosts.add(_validate_smtp_hostname(extra_smtp_host))
    return frozenset(hosts)


def resolve_and_validate_outbound_url(
    url: str,
    *,
    allowed_hosts: Iterable[str] | None = None,
    allow_smtp_host: str | None = None,
    repo_root: Path | str | None = None,
    resolve_dns: bool = True,
) -> tuple[str, list[str]]:
    """Validate an outbound URL and return ``(cleaned_url, validated_ips)`` for DNS pinning."""
    if not isinstance(url, str):
        raise RemoteTransportValidationError("Outbound URL must be a string", code="invalid_url")
    if _has_control_chars(url):
        raise RemoteTransportValidationError(
            "Outbound URL must not contain control characters",
            code="invalid_url",
        )
    cleaned = url.strip()
    if not cleaned:
        raise RemoteTransportValidationError("Outbound URL must not be empty", code="invalid_url")
    if any(ch.isspace() for ch in cleaned):
        raise RemoteTransportValidationError(
            "Outbound URL must not contain whitespace or control characters",
            code="invalid_url",
        )

    try:
        parsed = urllib.parse.urlsplit(cleaned)
    except ValueError as exc:
        raise RemoteTransportValidationError(f"Malformed outbound URL: {exc}", code="invalid_url") from exc

    scheme = parsed.scheme.lower()
    if scheme != "https":
        raise RemoteTransportSSRFError(
            f"Outbound URL must use https:// scheme (got {scheme or 'none'}://)",
            code="ssrf_scheme_denied",
        )

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise RemoteTransportSSRFError(
            "Outbound URL must not embed username/password credentials",
            code="ssrf_credentials_denied",
        )

    try:
        port = parsed.port
    except ValueError as exc:
        raise RemoteTransportValidationError(f"Invalid port in outbound URL: {exc}", code="invalid_port") from exc

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise RemoteTransportValidationError("Outbound URL is missing a valid host", code="invalid_host")

    unquoted_host = urllib.parse.unquote(hostname)
    parsed_literal = _parse_ip_with_optional_scope(unquoted_host)
    if parsed_literal is not None:
        ip_obj, scope = parsed_literal
        reason = "scoped IPv6 literal" if scope else (_is_blocked_ip(ip_obj) or "direct IP literal")
        raise RemoteTransportSSRFError(
            f"Blocked {reason} in outbound URL ({redact_url(cleaned)})",
            code="ssrf_ip_denied",
        )

    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith((".localhost", ".local", ".internal")):
        raise RemoteTransportSSRFError(
            f"Blocked local/metadata outbound host: {hostname}",
            code="ssrf_host_denied",
        )

    if allowed_hosts is not None:
        allowed_set = {str(h).strip().lower().rstrip(".") for h in allowed_hosts if str(h or "").strip()}
    else:
        allowed_set = set(effective_allowed_hosts(repo_root=repo_root, extra_smtp_host=allow_smtp_host))

    if hostname not in allowed_set:
        raise RemoteTransportSSRFError(
            f"Outbound host {hostname!r} is not in ALLOWED_REMOTE_HOSTS",
            code="ssrf_host_not_allowlisted",
        )

    if not resolve_dns:
        return cleaned, []

    target_port = port or 443
    try:
        addr_infos = socket.getaddrinfo(hostname, target_port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise RemoteTransportSSRFError(
            f"DNS resolution failed for outbound host {hostname!r}: {exc}",
            code="ssrf_dns_failed",
        ) from exc

    if not addr_infos:
        raise RemoteTransportSSRFError(
            f"DNS resolution returned no addresses for outbound host {hostname!r}",
            code="ssrf_dns_empty",
        )

    seen_ips: set[str] = set()
    ordered_ips: list[str] = []
    for info in addr_infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        raw_ip = str(sockaddr[0])
        if raw_ip in seen_ips:
            continue
        seen_ips.add(raw_ip)
        parsed_resolved = _parse_ip_with_optional_scope(raw_ip)
        if parsed_resolved is None:
            raise RemoteTransportSSRFError(
                f"Unparseable resolved IP for {hostname!r}: {raw_ip!r}",
                code="ssrf_dns_unparseable",
            )
        ip_obj, scope = parsed_resolved
        if scope:
            raise RemoteTransportSSRFError(
                f"Blocked scoped IPv6 resolution for {hostname!r}",
                code="ssrf_dns_scoped",
            )
        reason = _is_blocked_ip(ip_obj)
        if reason is not None:
            raise RemoteTransportSSRFError(
                f"Blocked DNS resolution to {reason} for {hostname!r}",
                code="ssrf_dns_private_ip",
            )
        ordered_ips.append(raw_ip)

    if not ordered_ips:
        raise RemoteTransportSSRFError(
            f"DNS resolution yielded no usable addresses for outbound host {hostname!r}",
            code="ssrf_dns_empty",
        )

    return cleaned, ordered_ips


def validate_outbound_url(
    url: str,
    *,
    allowed_hosts: Iterable[str] | None = None,
    allow_smtp_host: str | None = None,
    repo_root: Path | str | None = None,
    resolve_dns: bool = True,
) -> str:
    """Validate an outbound URL against HTTPS-only, allowlist, and SSRF IP/DNS rules."""
    cleaned, _ = resolve_and_validate_outbound_url(
        url,
        allowed_hosts=allowed_hosts,
        allow_smtp_host=allow_smtp_host,
        repo_root=repo_root,
        resolve_dns=resolve_dns,
    )
    return cleaned


class _SSRFGuardedRedirectHandler(urllib.request.HTTPRedirectHandler):
    """HTTP 3xx redirect handler re-validating every redirect target against SSRF + allowlist."""

    max_repeats = 2
    max_redirections = MAX_REDIRECTS

    def __init__(
        self,
        *,
        allowed_hosts: frozenset[str] | None = None,
        resolve_dns: bool = True,
        pinned_ips: dict[str, str] | None = None,
    ) -> None:
        self.allowed_hosts = allowed_hosts if allowed_hosts is not None else ALLOWED_REMOTE_HOSTS
        self.resolve_dns = resolve_dns
        self._pinned_ips = pinned_ips if pinned_ips is not None else {}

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
            _, ips = resolve_and_validate_outbound_url(
                newurl,
                allowed_hosts=self.allowed_hosts,
                resolve_dns=self.resolve_dns,
            )
        except Exception:
            if fp is not None:
                try:
                    fp.close()
                except Exception:
                    pass
            raise

        new_host = (urllib.parse.urlsplit(newurl).hostname or "").strip().lower().rstrip(".")
        if new_host and ips:
            self._pinned_ips[new_host] = tuple(ips)

        next_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if next_req is not None:
            orig_host = (urllib.parse.urlsplit(req.full_url).hostname or "").strip().lower().rstrip(".")
            if orig_host != new_host:
                for hdr_key in list(next_req.headers.keys()):
                    if hdr_key.lower() in ("authorization", "x-api-key", "x-goog-api-key", "cookie"):
                        next_req.remove_header(hdr_key)
        return next_req


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection that connects directly to pre-validated IP(s) to prevent DNS-rebinding TOCTOU."""

    def __init__(
        self,
        host: str,
        port: int | None = None,
        *,
        pinned_ips: tuple[str, ...] | None = None,
        pinned_ip: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(host, port=port, **kwargs)
        if pinned_ips:
            self._pinned_ips: tuple[str, ...] = tuple(pinned_ips)
        elif pinned_ip:
            self._pinned_ips = (pinned_ip,)
        else:
            self._pinned_ips = ()

    def connect(self) -> None:
        targets = self._pinned_ips if self._pinned_ips else (self.host,)
        last_err: OSError | None = None
        sock = None
        for connect_host in targets:
            try:
                sock = socket.create_connection((connect_host, self.port), self.timeout, self.source_address)
                break
            except OSError as exc:
                last_err = exc
        if sock is None:
            if last_err is not None:
                raise last_err
            raise OSError(f"Failed to connect to {self.host}:{self.port}")
        if self._tunnel_host:
            self.sock = sock
            self._tunnel()
        sni_host = self._tunnel_host if self._tunnel_host else self.host
        self.sock = self._context.wrap_socket(sock, server_hostname=sni_host)


class _PinnedSSRFHTTPSHandler(urllib.request.HTTPSHandler):
    """HTTPSHandler that pins DNS-resolved IPs per host across validate -> connect."""

    def __init__(
        self,
        *,
        context: ssl.SSLContext | None = None,
        allowed_hosts: frozenset[str] | None = None,
        resolve_dns: bool = True,
        pinned_ips: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        super().__init__(context=context)
        self._allowed_hosts = allowed_hosts if allowed_hosts is not None else ALLOWED_REMOTE_HOSTS
        self._resolve_dns = resolve_dns
        self._pinned_ips = pinned_ips if pinned_ips is not None else {}

    def https_open(self, req: urllib.request.Request) -> Any:
        parsed = urllib.parse.urlsplit(req.full_url)
        host = (parsed.hostname or "").strip().lower().rstrip(".")
        if self._resolve_dns and host and host not in self._pinned_ips:
            _, ips = resolve_and_validate_outbound_url(
                req.full_url,
                allowed_hosts=self._allowed_hosts,
                resolve_dns=True,
            )
            if ips:
                self._pinned_ips[host] = tuple(ips)
        raw_pinned = self._pinned_ips.get(host)
        pinned_tuple = (
            (raw_pinned,) if isinstance(raw_pinned, str) else tuple(raw_pinned) if raw_pinned else None
        )

        def _make_conn(
            conn_host: str,
            timeout: float = socket._GLOBAL_DEFAULT_TIMEOUT,  # type: ignore[assignment]
            **kw: Any,
        ) -> _PinnedHTTPSConnection:
            return _PinnedHTTPSConnection(
                conn_host,
                timeout=timeout,
                context=self._context,
                pinned_ips=pinned_tuple,
                **kw,
            )

        return self.do_open(_make_conn, req)


def _build_ssrf_safe_opener(
    *,
    allowed_hosts: Iterable[str] | None = None,
    resolve_dns: bool = True,
    pinned_ips: dict[str, tuple[str, ...]] | None = None,
) -> urllib.request.OpenerDirector:
    """Build an ``OpenerDirector`` supporting strictly HTTPS + IP-pinned DNS + SSRF-validated redirects."""
    eff_allowed = (
        frozenset(str(h).strip().lower().rstrip(".") for h in allowed_hosts if str(h or "").strip())
        if allowed_hosts is not None
        else ALLOWED_REMOTE_HOSTS
    )
    ip_map = dict(pinned_ips) if pinned_ips else {}
    opener = urllib.request.OpenerDirector()
    ssl_ctx = ssl.create_default_context()
    opener.add_handler(urllib.request.UnknownHandler())
    opener.add_handler(
        _PinnedSSRFHTTPSHandler(
            context=ssl_ctx,
            allowed_hosts=eff_allowed,
            resolve_dns=resolve_dns,
            pinned_ips=ip_map,
        )
    )
    opener.add_handler(urllib.request.HTTPDefaultErrorHandler())
    opener.add_handler(
        _SSRFGuardedRedirectHandler(
            allowed_hosts=eff_allowed,
            resolve_dns=resolve_dns,
            pinned_ips=ip_map,
        )
    )
    opener.add_handler(urllib.request.HTTPErrorProcessor())
    return opener


def resolve_env_token(token_env: str | None, *, required: bool = False) -> str:
    """Read an API token strictly from ``os.environ[token_env]``."""
    if token_env is None or not str(token_env).strip():
        if required:
            raise RemoteTransportConfigError("Missing required token_env name", code="missing_token_env")
        return ""
    env_name = str(token_env).strip()
    if not _SAFE_ENV_NAME_RE.fullmatch(env_name):
        raise RemoteTransportConfigError(f"Invalid environment variable name: {env_name!r}", code="invalid_token_env")
    val = os.environ.get(env_name, "").strip()
    if required and not val:
        raise RemoteTransportConfigError(
            f"Required token environment variable {env_name!r} is unset or empty",
            code="unset_token_env",
        )
    return val


def _normalize_headers_map(raw_headers: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    if raw_headers is None:
        return out
    items = raw_headers.items() if hasattr(raw_headers, "items") else []
    for k, v in items:
        out[str(k).lower()] = str(v)
    return out


def http_request(
    url: str,
    *,
    method: str = "GET",
    headers: Mapping[str, str] | None = None,
    json_body: Any = None,
    body_bytes: bytes | None = None,
    token_env: str | None = None,
    auth_scheme: str = "Bearer",
    require_token: bool = False,
    etag: str | None = None,
    if_modified_since: str | None = None,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    allowed_hosts: Iterable[str] | None = None,
    repo_root: Path | str | None = None,
    resolve_dns: bool = True,
    opener: Any = None,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute an SSRF-guarded HTTPS request with conditional ETag / 304 support and token scrubbing."""
    clean_method = str(method or "GET").strip().upper()
    if clean_method not in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"):
        raise RemoteTransportValidationError(f"Unsupported HTTP method {method!r}", code="invalid_method")

    eff_allowed = (
        frozenset(str(h).strip().lower().rstrip(".") for h in allowed_hosts if str(h or "").strip())
        if allowed_hosts is not None
        else effective_allowed_hosts(repo_root=repo_root)
    )
    eff_resolve_dns = resolve_dns if transport_fn is None else False
    validated_url, resolved_ips = resolve_and_validate_outbound_url(
        url,
        allowed_hosts=eff_allowed,
        repo_root=repo_root,
        resolve_dns=eff_resolve_dns,
    )
    validated_host = (urllib.parse.urlsplit(validated_url).hostname or "").strip().lower().rstrip(".")
    pinned_map = {validated_host: tuple(resolved_ips)} if (validated_host and resolved_ips) else None
    redacted_url = redact_url(validated_url)

    token_val = resolve_env_token(token_env, required=require_token)
    extra_secrets = (token_val,) if token_val else ()

    req_headers: dict[str, str] = {
        "User-Agent": "EOS-RemoteTransport/1.9.0",
        "Accept": "application/json",
    }
    if headers:
        for k, v in headers.items():
            req_headers[str(k)] = str(v)
    if token_val:
        scheme_clean = str(auth_scheme or "Bearer").strip()
        req_headers["Authorization"] = f"{scheme_clean} {token_val}" if scheme_clean else token_val
    if etag:
        req_headers["If-None-Match"] = str(etag).strip()
    if if_modified_since:
        req_headers["If-Modified-Since"] = str(if_modified_since).strip()

    payload_bytes = body_bytes
    if json_body is not None and payload_bytes is None:
        payload_bytes = json.dumps(json_body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json; charset=utf-8")

    clamped_timeout = _clamp_timeout(timeout_seconds)

    if transport_fn is not None:
        try:
            raw_resp = transport_fn(
                url=validated_url,
                method=clean_method,
                headers=dict(req_headers),
                body=payload_bytes,
                json_body=json_body,
                timeout=clamped_timeout,
            )
        except RemoteTransportError:
            raise
        except Exception as exc:
            raise RemoteTransportError(
                scrub_tokens(f"Transport request to {redacted_url} failed: {exc}", extra_secrets=extra_secrets),
                code="transport_failed",
            ) from None

        if not isinstance(raw_resp, dict):
            raise RemoteTransportError(
                f"transport_fn returned non-dict ({type(raw_resp).__name__}) for {redacted_url}",
                code="invalid_transport_response",
            )
        status_code = int(raw_resp.get("status", 200))
        resp_headers = _normalize_headers_map(raw_resp.get("headers"))
        if status_code == 304:
            return {
                "ok": True,
                "status": 304,
                "not_modified": True,
                "headers": resp_headers,
                "etag": resp_headers.get("etag") or etag,
                "last_modified": resp_headers.get("last-modified") or if_modified_since,
                "body": b"",
                "text": "",
                "json": None,
                "redacted_url": redacted_url,
            }
        if status_code >= 400:
            err_body = scrub_tokens(str(raw_resp.get("text") or raw_resp.get("body") or ""), extra_secrets=extra_secrets)
            raise RemoteTransportHTTPError(
                f"HTTP {status_code} from {redacted_url}: {err_body[:400]}".strip(),
                status=status_code,
                redacted_url=redacted_url,
                body=err_body,
            )
        parsed_json = raw_resp.get("json")
        raw_body = raw_resp.get("body", b"")
        if isinstance(raw_body, str):
            text_val = raw_body
            body_out = raw_body.encode("utf-8")
        elif isinstance(raw_body, (bytes, bytearray)):
            body_out = bytes(raw_body)
            text_val = body_out.decode("utf-8", errors="replace")
        elif parsed_json is not None:
            text_val = json.dumps(parsed_json, ensure_ascii=False)
            body_out = text_val.encode("utf-8")
        else:
            body_out = b""
            text_val = str(raw_resp.get("text") or "")
        if parsed_json is None and text_val.lstrip().startswith(("{", "[")):
            try:
                parsed_json = json.loads(text_val)
            except json.JSONDecodeError:
                parsed_json = None
        return {
            "ok": True,
            "status": status_code,
            "not_modified": False,
            "headers": resp_headers,
            "etag": resp_headers.get("etag") or raw_resp.get("etag"),
            "last_modified": resp_headers.get("last-modified") or raw_resp.get("last_modified"),
            "body": body_out,
            "text": text_val,
            "json": parsed_json,
            "redacted_url": redacted_url,
        }

    active_opener = opener if opener is not None else _build_ssrf_safe_opener(
        allowed_hosts=eff_allowed,
        resolve_dns=resolve_dns,
        pinned_ips=pinned_map,
    )
    req = urllib.request.Request(
        validated_url,
        data=payload_bytes,
        headers=req_headers,
        method=clean_method,
    )

    try:
        with active_opener.open(req, timeout=clamped_timeout) as resp:
            code = getattr(resp, "status", None)
            if code is None and hasattr(resp, "getcode"):
                code = resp.getcode()
            status_code = int(code) if code is not None else 200
            resp_headers = _normalize_headers_map(getattr(resp, "headers", None))
            if status_code == 304:
                return {
                    "ok": True,
                    "status": 304,
                    "not_modified": True,
                    "headers": resp_headers,
                    "etag": resp_headers.get("etag") or etag,
                    "last_modified": resp_headers.get("last-modified") or if_modified_since,
                    "body": b"",
                    "text": "",
                    "json": None,
                    "redacted_url": redacted_url,
                }
            raw_bytes = resp.read(MAX_RESPONSE_BYTES + 1)
            if len(raw_bytes) > MAX_RESPONSE_BYTES:
                raise RemoteTransportError(
                    f"Response from {redacted_url} exceeded {MAX_RESPONSE_BYTES} bytes",
                    code="response_too_large",
                )
            text_val = raw_bytes.decode("utf-8", errors="replace")
            parsed_json: Any = None
            ctype = resp_headers.get("content-type", "").lower()
            if "json" in ctype or text_val.lstrip().startswith(("{", "[")):
                if text_val.strip():
                    try:
                        parsed_json = json.loads(text_val)
                    except json.JSONDecodeError:
                        parsed_json = None
            return {
                "ok": True,
                "status": status_code,
                "not_modified": False,
                "headers": resp_headers,
                "etag": resp_headers.get("etag"),
                "last_modified": resp_headers.get("last-modified"),
                "body": raw_bytes,
                "text": text_val,
                "json": parsed_json,
                "redacted_url": redacted_url,
            }
    except urllib.error.HTTPError as exc:
        resp_headers = _normalize_headers_map(getattr(exc, "headers", None))
        err_code = int(getattr(exc, "code", 0) or 0)
        try:
            if err_code == 304:
                return {
                    "ok": True,
                    "status": 304,
                    "not_modified": True,
                    "headers": resp_headers,
                    "etag": resp_headers.get("etag") or etag,
                    "last_modified": resp_headers.get("last-modified") or if_modified_since,
                    "body": b"",
                    "text": "",
                    "json": None,
                    "redacted_url": redacted_url,
                }
            raw_err = b""
            try:
                raw_err = exc.read(MAX_ERROR_BODY_BYTES) or b""
            except Exception:
                raw_err = b""
            scrubbed_body = scrub_tokens(
                raw_err.decode("utf-8", errors="replace"),
                extra_secrets=extra_secrets,
            )
            scrubbed_msg = scrub_tokens(
                f"HTTP {err_code} from {redacted_url}: {scrubbed_body[:400]}".strip(),
                extra_secrets=extra_secrets,
            )
            raise RemoteTransportHTTPError(
                scrubbed_msg,
                status=err_code or None,
                redacted_url=redacted_url,
                body=scrubbed_body,
            ) from None
        finally:
            try:
                exc.close()
            except Exception:
                pass
    except RemoteTransportError:
        raise
    except (urllib.error.URLError, OSError, ValueError) as exc:
        safe_msg = scrub_tokens(
            f"HTTPS request to {redacted_url} failed: {exc}",
            extra_secrets=extra_secrets,
        )
        raise RemoteTransportError(safe_msg, code="request_failed") from None


# ---------------------------------------------------------------------------
# 2. Conditional ETag / If-Modified-Since Cursors (.eos-local/remote_cursors.json)
# ---------------------------------------------------------------------------


def _load_json_doc_unlocked(path: Path, *, repo_root: Path, label: str, default_doc: dict[str, Any]) -> dict[str, Any]:
    raw_text = _read_text_nofollow_0600(path, boundary_root=repo_root, label=label, require_0600=False)
    if raw_text is None or not raw_text.strip():
        return dict(default_doc)
    try:
        loaded = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise RemoteTransportConfigError(f"Corrupted JSON in {label} ({path}): {exc}", code="corrupt_json") from exc
    if not isinstance(loaded, dict):
        raise RemoteTransportConfigError(f"{label} ({path}) must be a JSON object", code="corrupt_json")
    return loaded


def load_remote_cursor(repo_root: Path | str, cursor_key: str) -> dict[str, Any] | None:
    """Load a conditional ETag / If-Modified-Since cursor from ``.eos-local/remote_cursors.json``."""
    clean_key = str(cursor_key or "").strip()
    if not clean_key:
        raise RemoteTransportValidationError("cursor_key must be non-empty", code="invalid_cursor_key")
    resolved_root = _resolve_repo_root(repo_root)
    cpath = remote_cursors_path(resolved_root)
    doc = _load_json_doc_unlocked(
        cpath,
        repo_root=resolved_root,
        label="remote_cursors.json",
        default_doc={"version": SCHEMA_VERSION, "cursors": {}},
    )
    cursors = doc.get("cursors")
    if not isinstance(cursors, dict):
        return None
    entry = cursors.get(clean_key)
    return dict(entry) if isinstance(entry, dict) else None


def save_remote_cursor(
    repo_root: Path | str,
    cursor_key: str,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
    url: str | None = None,
    last_status: int | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Atomically save a conditional ETag / If-Modified-Since cursor at ``0o600``."""
    clean_key = str(cursor_key or "").strip()
    if not clean_key or _has_control_chars(clean_key):
        raise RemoteTransportValidationError("cursor_key must be a non-empty valid string", code="invalid_cursor_key")
    resolved_root = _resolve_repo_root(repo_root)
    cpath = remote_cursors_path(resolved_root)

    with _remote_transport_lock(resolved_root):
        doc = _load_json_doc_unlocked(
            cpath,
            repo_root=resolved_root,
            label="remote_cursors.json",
            default_doc={"version": SCHEMA_VERSION, "cursors": {}},
        )
        cursors = doc.get("cursors")
        if not isinstance(cursors, dict):
            cursors = {}
        existing = cursors.get(clean_key) if isinstance(cursors.get(clean_key), dict) else {}
        entry: dict[str, Any] = {
            "key": clean_key,
            "etag": str(etag).strip() if etag is not None and str(etag).strip() else existing.get("etag"),
            "last_modified": (
                str(last_modified).strip()
                if last_modified is not None and str(last_modified).strip()
                else existing.get("last_modified")
            ),
            "url": redact_url(url) if url else existing.get("url"),
            "last_status": int(last_status) if last_status is not None else existing.get("last_status"),
            "updated_at": _utc_iso(),
            "metadata": _scrub_obj(dict(metadata)) if isinstance(metadata, Mapping) else dict(existing.get("metadata") or {}),
        }
        cursors[clean_key] = entry
        out_doc = {
            "version": SCHEMA_VERSION,
            "cursors": cursors,
        }
        _atomic_write_0600_json(cpath, out_doc, repo_root=resolved_root, label="remote_cursors.json")
        return dict(entry)


# ---------------------------------------------------------------------------
# 3. Physical Outbound Rate-Limit & Idempotency Fuse (.eos-local/remote_fuse.json)
# ---------------------------------------------------------------------------


def _normalize_fuse_kind(kind: str) -> str:
    tok = str(kind or "").strip().lower()
    norm = _KIND_ALIASES.get(tok)
    if norm not in FUSE_KINDS:
        raise RemoteTransportValidationError(
            f"Unsupported outbound fuse kind {kind!r}; expected one of {', '.join(FUSE_KINDS)}",
            code="invalid_fuse_kind",
        )
    return norm


def _canonical_body_bytes(body: Any) -> bytes:
    if body is None:
        return b""
    if isinstance(body, (bytes, bytearray)):
        return bytes(body)
    if isinstance(body, str):
        return body.encode("utf-8")
    return json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _compute_idempotency_key(target_ref: str, body: Any) -> tuple[str, str]:
    body_bytes = _canonical_body_bytes(body)
    body_hash = hashlib.sha256(body_bytes).hexdigest()
    idemp_key = hashlib.sha256(f"{target_ref}\n{body_hash}".encode("utf-8")).hexdigest()
    return body_hash, idemp_key


def _resolve_fuse_limits(limits: Mapping[str, Any] | None) -> dict[str, int]:
    defaults = {
        "pr": DEFAULT_MAX_PRS_PER_HOUR,
        "github_reply": DEFAULT_MAX_GITHUB_REPLIES_PER_HOUR,
        "email": DEFAULT_MAX_EMAILS_PER_HOUR,
        "thread_daily": DEFAULT_MAX_REPLIES_PER_THREAD_PER_DAY,
    }
    if not isinstance(limits, Mapping):
        return defaults
    key_map = {
        "max_prs_per_hour": "pr",
        "pr": "pr",
        "max_github_replies_per_hour": "github_reply",
        "github_reply": "github_reply",
        "max_emails_per_hour": "email",
        "email": "email",
        "max_replies_per_thread_per_day": "thread_daily",
        "thread_daily": "thread_daily",
    }
    out = dict(defaults)
    for k, dest in key_map.items():
        if k in limits and limits[k] is not None and not isinstance(limits[k], bool):
            try:
                val = int(limits[k])
                if val >= 0:
                    out[dest] = val
            except (TypeError, ValueError):
                pass
    return out


def _evaluate_fuse_records(
    records: list[dict[str, Any]],
    *,
    norm_kind: str,
    clean_target: str,
    clean_thread: str | None,
    idemp_key: str,
    body_hash: str,
    now: float,
    resolved_limits: dict[str, int],
    dry_run: bool,
) -> dict[str, Any]:
    hour_cutoff = now - FUSE_WINDOW_HOUR_SECONDS
    day_cutoff = now - FUSE_WINDOW_DAY_SECONDS

    duplicate_found = any(str(rec.get("idempotency_key") or "") == idemp_key for rec in records)
    hourly_count = sum(
        1
        for rec in records
        if str(rec.get("kind") or "") == norm_kind
        and float(rec.get("ts") or 0.0) > hour_cutoff
        and float(rec.get("ts") or 0.0) <= now + 60.0
    )
    hourly_limit = resolved_limits[norm_kind]

    thread_daily_count = 0
    thread_daily_limit = resolved_limits["thread_daily"]
    if clean_thread:
        thread_daily_count = sum(
            1
            for rec in records
            if str(rec.get("thread_id") or "") == clean_thread
            and float(rec.get("ts") or 0.0) > day_cutoff
            and float(rec.get("ts") or 0.0) <= now + 60.0
        )

    allowed = True
    code = "ok"
    reason = "within outbound fuse limits"

    if duplicate_found:
        allowed = False
        code = "duplicate_idempotency_key"
        reason = f"Duplicate outbound payload already recorded for target_ref={clean_target!r}"
    elif hourly_count >= hourly_limit:
        allowed = False
        code = "rate_limit_exceeded"
        reason = f"Hourly outbound cap reached for kind={norm_kind!r} ({hourly_count}/{hourly_limit})"
    elif clean_thread and thread_daily_count >= thread_daily_limit:
        allowed = False
        code = "thread_daily_cap_exceeded"
        reason = (
            f"Daily per-thread cap reached for thread_id={clean_thread!r} "
            f"({thread_daily_count}/{thread_daily_limit})"
        )

    return {
        "allowed": allowed,
        "code": code,
        "reason": reason,
        "kind": norm_kind,
        "target_ref": clean_target,
        "thread_id": clean_thread,
        "idempotency_key": idemp_key,
        "body_sha256": body_hash,
        "hourly_count": hourly_count,
        "hourly_limit": hourly_limit,
        "thread_daily_count": thread_daily_count,
        "thread_daily_limit": thread_daily_limit,
        "dry_run": bool(dry_run),
        "recorded": False,
    }


def check_and_record_outbound_fuse(
    repo_root: Path | str,
    *,
    kind: str,
    target_ref: str,
    body: Any,
    thread_id: str | None = None,
    now_ts: float | None = None,
    limits: Mapping[str, Any] | None = None,
    dry_run: bool = False,
    raise_on_deny: bool = False,
) -> dict[str, Any]:
    """Enforce physical 1h rate limits, 24h per-thread cap, and SHA-256 idempotency dedup."""
    norm_kind = _normalize_fuse_kind(kind)
    clean_target = str(target_ref or "").strip()
    if not clean_target:
        raise RemoteTransportValidationError("target_ref must be non-empty", code="invalid_target_ref")
    clean_thread = str(thread_id).strip() if thread_id is not None and str(thread_id).strip() else None

    now = float(now_ts) if now_ts is not None else time.time()
    resolved_limits = _resolve_fuse_limits(limits)
    body_hash, idemp_key = _compute_idempotency_key(clean_target, body)
    resolved_root = _resolve_repo_root(repo_root)
    fpath = remote_fuse_path(resolved_root)

    if dry_run:
        doc = _load_json_doc_unlocked(
            fpath,
            repo_root=resolved_root,
            label="remote_fuse.json",
            default_doc={"version": SCHEMA_VERSION, "records": []},
        )
        raw_records = doc.get("records")
        records = [dict(r) for r in raw_records if isinstance(r, dict)] if isinstance(raw_records, list) else []
        res = _evaluate_fuse_records(
            records,
            norm_kind=norm_kind,
            clean_target=clean_target,
            clean_thread=clean_thread,
            idemp_key=idemp_key,
            body_hash=body_hash,
            now=now,
            resolved_limits=resolved_limits,
            dry_run=True,
        )
        if raise_on_deny and not res["allowed"]:
            raise RemoteTransportRateLimitError(res["reason"], code=res["code"], details=res)
        return res

    with _remote_transport_lock(resolved_root):
        doc = _load_json_doc_unlocked(
            fpath,
            repo_root=resolved_root,
            label="remote_fuse.json",
            default_doc={"version": SCHEMA_VERSION, "records": []},
        )
        raw_records = doc.get("records")
        records = [dict(r) for r in raw_records if isinstance(r, dict)] if isinstance(raw_records, list) else []
        retention_cutoff = now - FUSE_IDEMPOTENCY_RETENTION_SECONDS
        kept_records = [
            r
            for r in records
            if float(r.get("ts") or 0.0) >= retention_cutoff
        ]

        res = _evaluate_fuse_records(
            kept_records,
            norm_kind=norm_kind,
            clean_target=clean_target,
            clean_thread=clean_thread,
            idemp_key=idemp_key,
            body_hash=body_hash,
            now=now,
            resolved_limits=resolved_limits,
            dry_run=False,
        )
        if not res["allowed"]:
            if raise_on_deny:
                raise RemoteTransportRateLimitError(res["reason"], code=res["code"], details=res)
            return res

        new_rec = {
            "ts": now,
            "timestamp": _utc_iso(now),
            "kind": norm_kind,
            "target_ref": scrub_tokens(clean_target),
            "thread_id": scrub_tokens(clean_thread) if clean_thread else None,
            "body_sha256": body_hash,
            "idempotency_key": idemp_key,
        }
        kept_records.append(new_rec)
        if len(kept_records) > MAX_FUSE_RECORDS:
            kept_records = kept_records[-MAX_FUSE_RECORDS:]

        out_doc = {
            "version": SCHEMA_VERSION,
            "updated_at": _utc_iso(now),
            "records": kept_records,
        }
        _atomic_write_0600_json(fpath, out_doc, repo_root=resolved_root, label="remote_fuse.json")
        res["recorded"] = True
        return res


# ---------------------------------------------------------------------------
# 4. External Side-Effects Ledger (.eos-local/external_effects_ledger.json)
# ---------------------------------------------------------------------------


def is_reversible_effect_class(reversibility_class: str) -> bool:
    """Return True if ``reversibility_class`` represents a reversible external side-effect."""
    norm = str(reversibility_class or "").strip().upper()
    return norm.startswith("REVERSIBLE") or norm == "PR_DRAFT"


def record_external_effect(
    repo_root: Path | str,
    *,
    card_uid: str,
    decision_ids: Sequence[str] | Iterable[str] = (),
    kind: str,
    target_ref: str,
    url_or_msg_id: str,
    reversibility_class: str,
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Record an external side-effect in ``0o600`` ``.eos-local/external_effects_ledger.json``."""
    clean_card_uid = str(card_uid or "").strip()
    clean_kind = str(kind or "").strip()
    clean_target = str(target_ref or "").strip()
    clean_rev = str(reversibility_class or "").strip()
    if not clean_card_uid or not clean_kind or not clean_target or not clean_rev:
        raise RemoteTransportValidationError(
            "card_uid, kind, target_ref, and reversibility_class must be non-empty",
            code="invalid_effect_record",
        )

    clean_decisions = [str(d).strip() for d in decision_ids if str(d or "").strip()]
    resolved_root = _resolve_repo_root(repo_root)
    lpath = external_effects_ledger_path(resolved_root)

    with _remote_transport_lock(resolved_root):
        doc = _load_json_doc_unlocked(
            lpath,
            repo_root=resolved_root,
            label="external_effects_ledger.json",
            default_doc={"version": SCHEMA_VERSION, "next_seq": 1, "entries": []},
        )
        raw_entries = doc.get("entries")
        entries = [dict(e) for e in raw_entries if isinstance(e, dict)] if isinstance(raw_entries, list) else []
        next_seq = max(1, int(doc.get("next_seq") or (len(entries) + 1)))

        entry = {
            "effect_id": f"EFF-{next_seq:05d}",
            "seq": next_seq,
            "timestamp": _utc_iso(),
            "card_uid": clean_card_uid,
            "decision_ids": clean_decisions,
            "kind": clean_kind,
            "target_ref": scrub_tokens(clean_target),
            "url_or_msg_id": scrub_tokens(str(url_or_msg_id or "")),
            "reversibility_class": clean_rev,
            "reversible": is_reversible_effect_class(clean_rev),
            "quarantined": False,
            "metadata": _scrub_obj(dict(metadata)) if isinstance(metadata, Mapping) else {},
        }
        entries.append(entry)
        if len(entries) > MAX_LEDGER_RECORDS:
            entries = entries[-MAX_LEDGER_RECORDS:]

        out_doc = {
            "version": SCHEMA_VERSION,
            "next_seq": next_seq + 1,
            "updated_at": _utc_iso(),
            "entries": entries,
        }
        _atomic_write_0600_json(lpath, out_doc, repo_root=resolved_root, label="external_effects_ledger.json")
        return dict(entry)


def query_external_effects(
    repo_root: Path | str,
    *,
    card_uids: Iterable[str] | None = None,
    decision_ids: Iterable[str] | None = None,
    kind: str | None = None,
    reversibility_class: str | None = None,
    match_any: bool = False,
) -> list[dict[str, Any]]:
    """Query recorded external side-effects by ``card_uids`` and/or ``decision_ids``."""
    resolved_root = _resolve_repo_root(repo_root)
    lpath = external_effects_ledger_path(resolved_root)
    doc = _load_json_doc_unlocked(
        lpath,
        repo_root=resolved_root,
        label="external_effects_ledger.json",
        default_doc={"version": SCHEMA_VERSION, "next_seq": 1, "entries": []},
    )
    raw_entries = doc.get("entries")
    entries = [dict(e) for e in raw_entries if isinstance(e, dict)] if isinstance(raw_entries, list) else []

    card_filter = {str(c).strip() for c in card_uids if str(c or "").strip()} if card_uids is not None else None
    dec_filter = {str(d).strip() for d in decision_ids if str(d or "").strip()} if decision_ids is not None else None
    kind_filter = str(kind).strip() if kind is not None and str(kind).strip() else None
    rev_filter = str(reversibility_class).strip() if reversibility_class is not None and str(reversibility_class).strip() else None

    results: list[dict[str, Any]] = []
    for entry in entries:
        if kind_filter is not None and str(entry.get("kind") or "") != kind_filter:
            continue
        if rev_filter is not None and str(entry.get("reversibility_class") or "") != rev_filter:
            continue

        if card_filter is not None and dec_filter is not None and match_any:
            card_hit = str(entry.get("card_uid") or "") in card_filter
            entry_decs = {str(d) for d in (entry.get("decision_ids") or [])}
            dec_hit = bool(entry_decs & dec_filter)
            if not (card_hit or dec_hit):
                continue
        else:
            if card_filter is not None and str(entry.get("card_uid") or "") not in card_filter:
                continue
            if dec_filter is not None:
                entry_decs = {str(d) for d in (entry.get("decision_ids") or [])}
                if not (entry_decs & dec_filter):
                    continue
        results.append(dict(entry))
    return results


def _mark_pr_quarantined_in_ledger(
    repo_root: Path,
    *,
    owner_repo: str,
    pr_number: int,
    decision_id: str,
    reason: str,
) -> int:
    lpath = external_effects_ledger_path(repo_root)
    if not lpath.exists() and not os.path.islink(str(lpath)):
        return 0
    target_pr = f"{owner_repo}#{pr_number}"
    updated = 0
    with _remote_transport_lock(repo_root):
        doc = _load_json_doc_unlocked(
            lpath,
            repo_root=repo_root,
            label="external_effects_ledger.json",
            default_doc={"version": SCHEMA_VERSION, "next_seq": 1, "entries": []},
        )
        raw_entries = doc.get("entries")
        entries = [dict(e) for e in raw_entries if isinstance(e, dict)] if isinstance(raw_entries, list) else []
        for entry in entries:
            meta = entry.get("metadata") if isinstance(entry.get("metadata"), dict) else {}
            matches = (
                str(entry.get("target_ref") or "") == target_pr
                or (
                    str(meta.get("owner_repo") or "") == owner_repo
                    and str(meta.get("pr_number") or "") == str(pr_number)
                )
            )
            if matches:
                entry["quarantined"] = True
                entry["quarantined_at"] = _utc_iso()
                entry["quarantined_by_decision"] = str(decision_id)
                entry["quarantine_reason"] = scrub_tokens(reason)[:300]
                updated += 1
        if updated:
            doc["entries"] = entries
            doc["updated_at"] = _utc_iso()
            _atomic_write_0600_json(lpath, doc, repo_root=repo_root, label="external_effects_ledger.json")
    return updated


# ---------------------------------------------------------------------------
# 5. Guarded Auto-PR Push & Quarantine (Sole Home of Auto-PR `git push`)
# ---------------------------------------------------------------------------


def scan_diff_for_secrets(
    diff_text: str | None,
    *,
    changed_paths: Sequence[str] = (),
) -> list[str]:
    """Scan changed filenames and added diff lines for sensitive paths or leaked secrets."""
    findings: list[str] = []
    for raw_p in changed_paths:
        norm = str(raw_p or "").strip().replace("\\", "/")
        while norm.startswith("./"):
            norm = norm[2:]
        if not norm:
            continue
        low = norm.lower()
        if any(low == pfx.rstrip("/") or low.startswith(pfx) for pfx in _SENSITIVE_PATH_PREFIXES):
            findings.append(f"Sensitive internal/local path in diff: {norm}")
            continue
        if cns_diff is not None and cns_diff.is_sensitive_path(norm):
            findings.append(f"Sensitive credential/key path in diff: {norm}")

    if not diff_text:
        return findings

    added_lines: list[str] = []
    for line in str(diff_text).splitlines():
        if line.startswith("+++"):
            continue
        if line.startswith("+"):
            added_lines.append(line[1:])
    added_blob = "\n".join(added_lines) if added_lines else str(diff_text)

    if cns_diff is not None:
        _, count = cns_diff.redact_diff_text(added_blob)
        if count > 0:
            findings.append(f"Detected {count} secret/credential literal(s) in added diff lines")

    for pat, _ in _TOKEN_SCRUB_PATTERNS:
        if pat.search(added_blob):
            msg = f"Detected secret token pattern ({pat.pattern[:32]}) in diff"
            if msg not in findings:
                findings.append(msg)
            break

    return findings


def _inspect_branch_diff_for_secrets(
    repo_root: Path,
    *,
    branch: str,
    base_ref: str,
) -> list[str]:
    """Inspect git diff between ``base_ref`` and ``branch`` (or ``HEAD``) for secrets/sensitive paths."""
    clean_base = str(base_ref or "HEAD~1").strip()
    if not _SAFE_GIT_REF_RE.fullmatch(clean_base) or clean_base.startswith("-"):
        raise RemoteTransportPushError(f"Unsafe base_ref {base_ref!r}", code="invalid_base_ref")

    # Verify target branch ref exists locally; fall back to HEAD only if branch matches current HEAD
    head_ref = f"refs/heads/{branch}"
    rev_check = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", head_ref],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    target_rev = head_ref if rev_check.returncode == 0 else "HEAD"

    base_check = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", clean_base],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if base_check.returncode == 0:
        names_cmd = ["git", "-C", str(repo_root), "diff", "--name-only", f"{clean_base}..{target_rev}"]
        diff_cmd = ["git", "-C", str(repo_root), "diff", "--unified=0", f"{clean_base}..{target_rev}"]
    else:
        names_cmd = ["git", "-C", str(repo_root), "show", "--pretty=format:", "--name-only", target_rev]
        diff_cmd = ["git", "-C", str(repo_root), "show", "--pretty=format:", "--unified=0", target_rev]

    names_proc = subprocess.run(names_cmd, capture_output=True, text=True, timeout=15, check=False)
    diff_proc = subprocess.run(diff_cmd, capture_output=True, text=True, timeout=20, check=False)
    if names_proc.returncode != 0 or diff_proc.returncode != 0:
        raise RemoteTransportPushError(
            "Unable to compute git diff for secret-hygiene scan before push",
            code="diff_scan_failed",
        )
    changed_paths = [line.strip() for line in names_proc.stdout.splitlines() if line.strip()]
    return scan_diff_for_secrets(diff_proc.stdout, changed_paths=changed_paths)


def _push_policy_allows_transport(
    push_policy: Any,
    *,
    actor_role: str = "orchestrator",
    at_exit_gate: bool = True,
    allow_legacy: bool = True,
) -> bool:
    """Evaluate 3-tier ``push_policy`` for guarded remote transport (fail-closed on ``push_on_release``)."""
    try:
        try:
            import cns_config as _eos_config  # type: ignore[import-not-found]
        except ImportError:
            from . import cns_config as _eos_config  # type: ignore[no-redef]
        return bool(
            _eos_config.push_policy_allows_autonomous_push(
                push_policy,
                actor_role=actor_role,
                at_exit_gate=at_exit_gate,
                allow_legacy_aliases=allow_legacy,
            )
        )
    except Exception:
        norm = str(push_policy or "no_push").strip().lower()
        if not norm or norm in ("no_push", "push_on_release", "deny", "disabled", "false", "0"):
            return False
        if norm == "push_on_complete":
            role = str(actor_role or "").strip().lower()
            if role not in (
                "orchestrator",
                "coordinator",
                "wave_orchestrator",
                "epic_orchestrator",
                "program_orchestrator",
                "leader",
            ):
                return False
            return bool(at_exit_gate)
        if allow_legacy and norm in ("allow", "pr_only"):
            return True
        return False


def evaluate_auto_pr_gate(
    opt_in_enabled: bool,
    push_policy_allows: bool,
    autopilot_branch_prefix: bool,
    verify_head_fresh: bool,
    cross_model_verifier_pass: bool,
    rate_fuse_ok: bool,
    secrets_clean: bool,
    draft_only_no_automerge: bool,
    *,
    push_policy: str | None = None,
    actor_role: str = "orchestrator",
    at_exit_gate: bool = True,
) -> str:
    """Evaluate the guarded Draft Auto-PR gate with 3-tier ``push_policy`` support.

    Preserves full legacy 8-argument compatibility (delegating to
    ``cns_v19_gates.evaluate_auto_pr_gate`` when ``push_policy`` is omitted)
    while failing closed on ``push_on_release``, ``no_push``, and non-orchestrator
    or mid-wave ``push_on_complete`` calls when ``push_policy`` is supplied.
    """
    eff_push_allows = bool(push_policy_allows)
    if push_policy is not None:
        eff_push_allows = eff_push_allows and _push_policy_allows_transport(
            push_policy,
            actor_role=actor_role,
            at_exit_gate=at_exit_gate,
            allow_legacy=True,
        )
    try:
        try:
            import cns_v19_gates as _eos_v19_gates  # type: ignore[import-not-found]
        except ImportError:
            from . import cns_v19_gates as _eos_v19_gates  # type: ignore[no-redef]
        return str(
            _eos_v19_gates.evaluate_auto_pr_gate(
                opt_in_enabled=bool(opt_in_enabled),
                push_policy_allows=eff_push_allows,
                autopilot_branch_prefix=bool(autopilot_branch_prefix),
                verify_head_fresh=bool(verify_head_fresh),
                cross_model_verifier_pass=bool(cross_model_verifier_pass),
                rate_fuse_ok=bool(rate_fuse_ok),
                secrets_clean=bool(secrets_clean),
                draft_only_no_automerge=bool(draft_only_no_automerge),
            )
        )
    except Exception:
        if not bool(opt_in_enabled):
            return "deny_opt_in_disabled"
        if not eff_push_allows:
            return "deny_push_policy_no_push"
        if not bool(autopilot_branch_prefix):
            return "deny_invalid_branch_prefix"
        if not bool(draft_only_no_automerge):
            return "deny_non_draft_or_automerge"
        if not bool(secrets_clean):
            return "deny_secrets_detected"
        if not bool(verify_head_fresh):
            return "deny_stale_or_missing_verify"
        if not bool(cross_model_verifier_pass):
            return "deny_cross_model_verifier_not_pass"
        if not bool(rate_fuse_ok):
            return "deny_pr_rate_fuse_exceeded"
        return "allow_draft_pr"


def push_autopilot_branch(
    repo_root: Path | str,
    *,
    branch: str,
    remote: str = "origin",
    push_policy: str = "allow",
    auto_pr_enabled: bool = False,
    verify_passed: bool = False,
    verifier_passed: bool = False,
    base_ref: str = "HEAD~1",
    dry_run: bool = False,
    token_env: str | None = None,
    limits: Mapping[str, Any] | None = None,
    now_ts: float | None = None,
    actor_role: str = "orchestrator",
    at_exit_gate: bool = True,
) -> dict[str, Any]:
    """Sole guarded Auto-PR ``git push`` entrypoint in EOS.

    Enforces:
      - ``auto_pr_enabled=True`` (explicit opt-in)
      - ``push_policy`` authorizes autonomous push (fails closed on ``no_push``,
        ``push_on_release``, and non-orchestrator/mid-wave ``push_on_complete``)
      - ``branch.startswith("eos/autopilot/")`` with safe ref characters
      - ``verify_passed=True`` and ``verifier_passed=True``
      - zero ``--force`` / ``--force-with-lease`` / ``--no-verify`` flags
      - diff secret-hygiene scan before pushing
      - physical PR rate-limit fuse check
    """
    if not bool(auto_pr_enabled):
        raise RemoteTransportPushError(
            "Refusing Auto-PR push: auto_pr_enabled is False (opt-in required)",
            code="auto_pr_disabled",
        )

    if not _push_policy_allows_transport(
        push_policy,
        actor_role=actor_role,
        at_exit_gate=at_exit_gate,
        allow_legacy=True,
    ):
        raise RemoteTransportPushError(
            f"Refusing Auto-PR push under push_policy={push_policy!r} (actor_role={actor_role!r}, at_exit_gate={at_exit_gate})",
            code="push_policy_denied",
        )

    clean_branch = str(branch or "").strip()
    if (
        not clean_branch.startswith(AUTOPILOT_BRANCH_PREFIX)
        or not _SAFE_AUTOPILOT_BRANCH_RE.fullmatch(clean_branch)
        or ".." in clean_branch
        or clean_branch.endswith("/")
    ):
        raise RemoteTransportPushError(
            f"Refusing Auto-PR push: branch {branch!r} must start with {AUTOPILOT_BRANCH_PREFIX!r} and be a safe ref",
            code="invalid_autopilot_branch",
        )

    clean_remote = str(remote or "").strip()
    if not clean_remote or not _SAFE_REMOTE_NAME_RE.fullmatch(clean_remote):
        raise RemoteTransportPushError(
            f"Refusing Auto-PR push: unsafe remote name {remote!r}",
            code="invalid_remote",
        )

    if not bool(verify_passed):
        raise RemoteTransportPushError(
            "Refusing Auto-PR push: fresh HEAD verify_passed=True is required",
            code="verify_not_passed",
        )
    if not bool(verifier_passed):
        raise RemoteTransportPushError(
            "Refusing Auto-PR push: cross-model verifier_passed=True is required",
            code="verifier_not_passed",
        )

    resolved_root = _resolve_repo_root(repo_root)
    secret_findings = _inspect_branch_diff_for_secrets(
        resolved_root,
        branch=clean_branch,
        base_ref=base_ref,
    )
    if secret_findings:
        raise RemoteTransportPushError(
            f"Refusing Auto-PR push: secret-hygiene scan failed ({'; '.join(secret_findings)})",
            code="secret_hygiene_failed",
            details={"findings": secret_findings},
        )

    # Read-only fuse peek here (open_autopilot_pr records the physical PR slot).
    fuse_check = check_and_record_outbound_fuse(
        resolved_root,
        kind="pr",
        target_ref=f"push:{clean_remote}:{clean_branch}",
        body=f"push:{clean_remote}:{clean_branch}:{base_ref}",
        now_ts=now_ts,
        limits=limits,
        dry_run=True,
    )
    if not fuse_check["allowed"]:
        raise RemoteTransportPushError(
            f"Refusing Auto-PR push: {fuse_check['reason']}",
            code=str(fuse_check["code"]),
            details={"fuse": fuse_check},
        )

    refspec = f"refs/heads/{clean_branch}:refs/heads/{clean_branch}"
    cmd = ["git", "-C", str(resolved_root), "push", clean_remote, refspec]
    if any(tok in _FORBIDDEN_PUSH_FLAGS for tok in cmd):
        raise RemoteTransportPushError("Forbidden git push flag detected", code="forbidden_push_flag")

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "pushed": False,
            "remote": clean_remote,
            "branch": clean_branch,
            "command": cmd,
            "secret_findings": [],
            "fuse": fuse_check,
        }

    token_val = resolve_env_token(token_env, required=False)
    extra_secrets = (token_val,) if token_val else ()
    git_env = dict(os.environ)
    git_env["GIT_TERMINAL_PROMPT"] = "0"

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=GIT_TIMEOUT_SECONDS,
        check=False,
        env=git_env,
    )
    safe_stdout = scrub_tokens(proc.stdout, extra_secrets=extra_secrets)
    safe_stderr = scrub_tokens(proc.stderr, extra_secrets=extra_secrets)
    if proc.returncode != 0:
        raise RemoteTransportPushError(
            f"git push failed (exit {proc.returncode}): {safe_stderr.strip() or safe_stdout.strip()}",
            code="git_push_failed",
            details={"returncode": proc.returncode, "stderr": safe_stderr, "stdout": safe_stdout},
        )

    return {
        "ok": True,
        "dry_run": False,
        "pushed": True,
        "remote": clean_remote,
        "branch": clean_branch,
        "command": cmd,
        "stdout": safe_stdout,
        "stderr": safe_stderr,
        "fuse": fuse_check,
    }


def open_autopilot_pr(
    repo_root: Path | str,
    *,
    owner_repo: str,
    branch: str,
    base_branch: str,
    title: str,
    body: str,
    card_uid: str,
    decision_ids: Sequence[str] | Iterable[str] = (),
    token_env: str = "GITHUB_TOKEN",
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    dry_run: bool = False,
    limits: Mapping[str, Any] | None = None,
    now_ts: float | None = None,
    push_policy: str | None = None,
    actor_role: str = "orchestrator",
    at_exit_gate: bool = True,
) -> dict[str, Any]:
    """Open an always-Draft GitHub PR for an ``eos/autopilot/*`` branch and record it in the ledger."""
    if push_policy is not None and not _push_policy_allows_transport(
        push_policy,
        actor_role=actor_role,
        at_exit_gate=at_exit_gate,
        allow_legacy=True,
    ):
        raise RemoteTransportPushError(
            f"Refusing Auto-PR open under push_policy={push_policy!r}",
            code="push_policy_denied",
        )
    clean_owner_repo = str(owner_repo or "").strip()
    if not _SAFE_OWNER_REPO_RE.fullmatch(clean_owner_repo):
        raise RemoteTransportValidationError(
            f"Invalid GitHub owner_repo {owner_repo!r}",
            code="invalid_owner_repo",
        )

    clean_branch = str(branch or "").strip()
    if not clean_branch.startswith(AUTOPILOT_BRANCH_PREFIX) or not _SAFE_AUTOPILOT_BRANCH_RE.fullmatch(clean_branch):
        raise RemoteTransportValidationError(
            f"Auto-PR branch {branch!r} must start with {AUTOPILOT_BRANCH_PREFIX!r}",
            code="invalid_autopilot_branch",
        )

    clean_base = str(base_branch or "").strip()
    if not clean_base or not _SAFE_GIT_REF_RE.fullmatch(clean_base) or ".." in clean_base:
        raise RemoteTransportValidationError(f"Invalid base_branch {base_branch!r}", code="invalid_base_branch")

    clean_title = scrub_tokens(str(title or "").strip())
    clean_body = scrub_tokens(str(body or "").strip())
    clean_card_uid = str(card_uid or "").strip()
    if not clean_title or not clean_card_uid:
        raise RemoteTransportValidationError("title and card_uid must be non-empty", code="invalid_pr_fields")

    target_ref = f"{clean_owner_repo}:{clean_branch}->{clean_base}"
    fuse_res = check_and_record_outbound_fuse(
        repo_root,
        kind="pr",
        target_ref=target_ref,
        body=f"{clean_title}\n{clean_body}",
        now_ts=now_ts,
        limits=limits,
        dry_run=dry_run,
        raise_on_deny=True,
    )

    payload = {
        "title": clean_title,
        "body": clean_body,
        "head": clean_branch,
        "base": clean_base,
        "draft": True,  # Always Draft PR — never merges autonomously
    }
    api_url = f"https://api.github.com/repos/{clean_owner_repo}/pulls"

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "draft": True,
            "owner_repo": clean_owner_repo,
            "branch": clean_branch,
            "base_branch": clean_base,
            "url": redact_url(api_url),
            "payload": payload,
            "fuse": fuse_res,
        }

    resp = http_request(
        api_url,
        method="POST",
        headers={"Accept": "application/vnd.github+json"},
        json_body=payload,
        token_env=token_env,
        require_token=(transport_fn is None),
        repo_root=repo_root,
        transport_fn=transport_fn,
    )
    resp_json = resp.get("json") if isinstance(resp.get("json"), dict) else {}
    pr_number = resp_json.get("number")
    pr_url = str(resp_json.get("html_url") or resp_json.get("url") or api_url)
    effect_target = f"{clean_owner_repo}#{pr_number}" if pr_number is not None else f"{clean_owner_repo}:{clean_branch}"

    effect_entry = record_external_effect(
        repo_root,
        card_uid=clean_card_uid,
        decision_ids=decision_ids,
        kind="autopilot_draft_pr",
        target_ref=effect_target,
        url_or_msg_id=pr_url,
        reversibility_class=REVERSIBILITY_DRAFT_PR,
        metadata={
            "owner_repo": clean_owner_repo,
            "pr_number": pr_number,
            "branch": clean_branch,
            "base_branch": clean_base,
            "draft": True,
        },
    )

    return {
        "ok": True,
        "dry_run": False,
        "draft": True,
        "owner_repo": clean_owner_repo,
        "branch": clean_branch,
        "base_branch": clean_base,
        "pr_number": pr_number,
        "url": pr_url,
        "effect": effect_entry,
        "fuse": fuse_res,
        "response": resp,
    }


def quarantine_rolled_back_pr(
    repo_root: Path | str,
    *,
    owner_repo: str,
    pr_number: int,
    decision_id: str,
    reason: str,
    branch: str | None = None,
    token_env: str = "GITHUB_TOKEN",
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Comment on and close an open ``eos/autopilot/*`` Draft PR upon causal decision rollback."""
    clean_owner_repo = str(owner_repo or "").strip()
    if not _SAFE_OWNER_REPO_RE.fullmatch(clean_owner_repo):
        raise RemoteTransportValidationError(f"Invalid owner_repo {owner_repo!r}", code="invalid_owner_repo")

    if isinstance(pr_number, bool) or int(pr_number) <= 0:
        raise RemoteTransportValidationError(f"Invalid pr_number {pr_number!r}", code="invalid_pr_number")
    pr_num = int(pr_number)

    if branch is not None:
        clean_branch = str(branch).strip()
        if not clean_branch.startswith(AUTOPILOT_BRANCH_PREFIX):
            raise RemoteTransportValidationError(
                f"Refusing to quarantine non-autopilot PR branch {branch!r}",
                code="invalid_autopilot_branch",
            )

    clean_decision = str(decision_id or "").strip()
    clean_reason = scrub_tokens(str(reason or "").strip())
    if not clean_decision:
        raise RemoteTransportValidationError("decision_id must be non-empty", code="invalid_decision_id")

    comment_url = f"https://api.github.com/repos/{clean_owner_repo}/issues/{pr_num}/comments"
    pr_url = f"https://api.github.com/repos/{clean_owner_repo}/pulls/{pr_num}"
    comment_body = (
        f"[EOS Causal Rollback Quarantine]\n\n"
        f"This `eos/autopilot/*` Draft PR has been quarantined and closed because parent decision "
        f"`{clean_decision}` was rolled back.\n\n"
        f"**Reason:** {clean_reason or 'Parent decision rolled back'}"
    )

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "owner_repo": clean_owner_repo,
            "pr_number": pr_num,
            "decision_id": clean_decision,
            "comment_body": comment_body,
            "closed": False,
            "commented": False,
        }

    comment_resp = http_request(
        comment_url,
        method="POST",
        headers={"Accept": "application/vnd.github+json"},
        json_body={"body": comment_body},
        token_env=token_env,
        require_token=(transport_fn is None),
        repo_root=repo_root,
        transport_fn=transport_fn,
    )
    close_resp = http_request(
        pr_url,
        method="PATCH",
        headers={"Accept": "application/vnd.github+json"},
        json_body={"state": "closed"},
        token_env=token_env,
        require_token=(transport_fn is None),
        repo_root=repo_root,
        transport_fn=transport_fn,
    )

    resolved_root = _resolve_repo_root(repo_root)
    ledger_updated = _mark_pr_quarantined_in_ledger(
        resolved_root,
        owner_repo=clean_owner_repo,
        pr_number=pr_num,
        decision_id=clean_decision,
        reason=clean_reason,
    )

    return {
        "ok": True,
        "dry_run": False,
        "owner_repo": clean_owner_repo,
        "pr_number": pr_num,
        "decision_id": clean_decision,
        "commented": True,
        "closed": True,
        "ledger_updated": ledger_updated,
        "comment_response": comment_resp,
        "close_response": close_resp,
    }


# ---------------------------------------------------------------------------
# 6. Cloudflare Email Routing Worker Setup Helpers
# ---------------------------------------------------------------------------


def build_cloudflare_worker_setup_summary(
    domain: str = "swarmcns.ai",
    repo_slug: str = "eos",
    support_address: str = "support@swarmcns.ai",
) -> dict[str, Any]:
    """Build offline setup summary & Wrangler checklist for Cloudflare Email -> EOS Inbox."""
    clean_domain = str(domain or "").strip().lower().rstrip(".")
    if not clean_domain or not _SAFE_HOSTNAME_RE.fullmatch(clean_domain) or _has_control_chars(clean_domain):
        raise RemoteTransportValidationError(f"Invalid domain {domain!r}", code="invalid_domain")

    clean_slug = str(repo_slug or "").strip()
    if not clean_slug or not _SAFE_SLUG_RE.fullmatch(clean_slug):
        raise RemoteTransportValidationError(f"Invalid repo_slug {repo_slug!r}", code="invalid_repo_slug")

    clean_support = str(support_address or "").strip().lower()
    if not clean_support or not _SAFE_EMAIL_RE.fullmatch(clean_support) or _has_control_chars(clean_support):
        raise RemoteTransportValidationError(f"Invalid support_address {support_address!r}", code="invalid_support_address")

    primary_alias = f"intake+cns-inbox@{clean_domain}"
    repo_alias = f"intake+cns-inbox-{clean_slug}@{clean_domain}"
    worker_name = "eos-email-to-inbox-bridge"
    example_dir = "examples/integrations/cloudflare-email-to-cns-inbox"
    required_secrets = ["CNS_INTAKE_HMAC_SECRET", "GITHUB_DISPATCH_TOKEN"]
    wrangler_vars = {
        "DELIVERY_MODE": "github_dispatch",
        "ALLOWED_REPOS": clean_slug,
        "MAX_BODY_BYTES": "32768",
        "REPLAY_WINDOW_SECONDS": "300",
    }
    steps = [
        f"Copy {example_dir}/wrangler.toml.example to wrangler.toml and set ALLOWED_SENDERS and ALLOWED_REPOS={clean_slug}.",
        "Set Wrangler secrets: `wrangler secret put CNS_INTAKE_HMAC_SECRET` and `wrangler secret put GITHUB_DISPATCH_TOKEN`.",
        "Deploy worker: `wrangler deploy`.",
        f"In Cloudflare Dashboard -> Email Routing -> Routing Rules, route `{clean_support}`, `{primary_alias}`, and `{repo_alias}` to Worker `{worker_name}`.",
        "Write gitignored `.eos-local/inbox_bridge.yaml` with `hmac_secret_env: CNS_INTAKE_HMAC_SECRET` and run `chmod 600 .eos-local/inbox_bridge.yaml`.",
    ]
    summary_markdown = "\n".join(
        [
            f"### Cloudflare Email Routing Setup (`{clean_domain}` / `{clean_slug}`)",
            "",
            f"- **Worker:** `{worker_name}` (`{example_dir}`)",
            f"- **Support Address:** `{clean_support}`",
            f"- **Primary Alias:** `{primary_alias}`",
            f"- **Repo-Scoped Alias:** `{repo_alias}`",
            f"- **Required Secrets:** {', '.join(f'`{s}`' for s in required_secrets)}",
            "",
            "#### Steps",
            *[f"{idx}. {step}" for idx, step in enumerate(steps, start=1)],
        ]
    )

    return {
        "ok": True,
        "domain": clean_domain,
        "repo_slug": clean_slug,
        "support_address": clean_support,
        "primary_alias": primary_alias,
        "repo_alias": repo_alias,
        "worker_name": worker_name,
        "example_dir": example_dir,
        "local_config_path": ".eos-local/inbox_bridge.yaml",
        "wrangler_vars": wrangler_vars,
        "required_secrets": required_secrets,
        "steps": steps,
        "summary_markdown": summary_markdown,
    }


def verify_cloudflare_email_routing_status(
    zone_id: str,
    *,
    token_env: str = "CLOUDFLARE_API_TOKEN",
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Read-only check of Cloudflare Email Routing status for ``zone_id`` via ``api.cloudflare.com``."""
    clean_zone = str(zone_id or "").strip()
    if not clean_zone or not _SAFE_ZONE_ID_RE.fullmatch(clean_zone):
        raise RemoteTransportValidationError(f"Invalid Cloudflare zone_id {zone_id!r}", code="invalid_zone_id")

    url = f"https://api.cloudflare.com/client/v4/zones/{clean_zone}/email/routing"
    resp = http_request(
        url,
        method="GET",
        token_env=token_env,
        require_token=(transport_fn is None),
        repo_root=repo_root,
        transport_fn=transport_fn,
    )
    payload = resp.get("json") if isinstance(resp.get("json"), dict) else {}
    result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
    success = bool(payload.get("success", resp.get("ok", False)))
    enabled = bool(result.get("enabled", False))
    status_str = str(result.get("status") or ("enabled" if enabled else "disabled"))

    return {
        "ok": success,
        "zone_id": clean_zone,
        "enabled": enabled,
        "status": status_str,
        "tag": result.get("tag"),
        "redacted_url": resp.get("redacted_url") or redact_url(url),
    }


# ---------------------------------------------------------------------------
# 6. Opt-In Tier-2 External Skill Catalog Transport (api.github.com ONLY)
# ---------------------------------------------------------------------------

_PINNED_SHA1_40_RE = re.compile(r"^[0-9a-f]{40}$")
_UNSAFE_TREE_TEXT_RE = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\ufe00-\ufe0f\U000e0000-\U000e007f\U000e0100-\U000e01ef]"
)
_SKILL_FRONTMATTER_EXTRACT_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)

_BINARY_SIDECAR_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".exe", ".dll", ".so", ".dylib", ".wasm", ".bin", ".o", ".a", ".lib",
        ".pyc", ".pyo", ".class", ".jar", ".war", ".ear",
        ".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar",
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".tiff",
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".woff", ".woff2", ".ttf", ".otf", ".eot",
        ".mp3", ".mp4", ".wav", ".ogg", ".mov", ".avi", ".mkv",
        ".sqlite", ".sqlite3", ".db",
    }
)
_EXECUTABLE_SIDECAR_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".sh", ".bash", ".zsh", ".ksh", ".csh", ".fish",
        ".py", ".pyw", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx",
        ".rb", ".pl", ".pm", ".php", ".ps1", ".psm1", ".bat", ".cmd", ".vbs",
        ".awk", ".sed", ".lua", ".r", ".go", ".rs", ".c", ".cc", ".cpp", ".h",
    }
)
_LICENSE_BASENAME_PREFIXES: tuple[str, ...] = ("license", "licence", "copying")


def _load_effective_skills_catalog_cfg(
    repo_root: Path | str,
    *,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    root = _resolve_repo_root(repo_root)
    if cns_config is None:
        raise RemoteTransportConfigError("cns_config is required for external skill catalog transport", code="missing_eos_config")
    repo_cfg = cns_config.load_repo_config(repo_root=root)
    return cns_config.load_skills_catalog_config(repo_cfg, master_policy=master_policy)


def _resolve_trusted_catalog_entry(
    skills_cfg: Mapping[str, Any],
    *,
    repo: str = "",
    commit_sha: str = "",
    catalog_id: str = "",
) -> dict[str, Any]:
    if not bool(skills_cfg.get("external_discovery_enabled")):
        raise RemoteTransportConfigError(
            "External skill catalog discovery is disabled (skills.external_discovery_enabled: false)",
            code="external_discovery_disabled",
        )

    clean_repo = str(repo or "").strip().strip("/")
    clean_sha = str(commit_sha or "").strip().lower()
    clean_id = str(catalog_id or "").strip().lower()

    if clean_repo and not _SAFE_OWNER_REPO_RE.fullmatch(clean_repo):
        raise RemoteTransportValidationError(f"Invalid catalog repo slug {repo!r}", code="invalid_catalog_repo")

    if commit_sha and not _PINNED_SHA1_40_RE.fullmatch(clean_sha):
        raise RemoteTransportValidationError(
            f"External skill catalog ref {commit_sha!r} must be an immutable 40-char Git commit SHA",
            code="unpinned_commit_ref",
        )

    catalogs = list(skills_cfg.get("trusted_catalogs") or ())
    matched: dict[str, Any] | None = None
    for cat in catalogs:
        if not isinstance(cat, Mapping) or not bool(cat.get("enabled", True)):
            continue
        c_repo = str(cat.get("repo") or "").strip().strip("/")
        c_sha = str(cat.get("commit_sha") or "").strip().lower()
        c_id = str(cat.get("id") or "").strip().lower()
        if clean_id and c_id != clean_id:
            continue
        if clean_repo and c_repo.lower() != clean_repo.lower():
            continue
        if clean_sha and c_sha != clean_sha:
            continue
        matched = dict(cat)
        break

    if matched is None:
        raise RemoteTransportSSRFError(
            f"External skill catalog source (repo={clean_repo or clean_id or '?'}, sha={clean_sha or '?'}) is not in active skills.trusted_catalogs",
            code="unallowlisted_catalog_source",
        )
    eff_sha = str(matched.get("commit_sha") or "").strip().lower()
    if not _PINNED_SHA1_40_RE.fullmatch(eff_sha):
        raise RemoteTransportValidationError(
            f"Catalog {matched.get('repo')!r} commit_sha is not a valid 40-char Git commit SHA",
            code="unpinned_commit_ref",
        )
    return matched


def _validate_tree_entry_path(raw_path: Any) -> str:
    if not isinstance(raw_path, str):
        raise RemoteTransportValidationError("Git tree entry path must be a string", code="unsafe_tree_path")
    if _UNSAFE_TREE_TEXT_RE.search(raw_path):
        raise RemoteTransportValidationError(f"Git tree path contains unsafe control/BiDi chars: {raw_path!r}", code="unsafe_tree_path")
    if raw_path.startswith("/") or "\\" in raw_path:
        raise RemoteTransportValidationError(f"Git tree path traversal/escape rejected: {raw_path!r}", code="path_traversal_denied")
    parts = raw_path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise RemoteTransportValidationError(f"Git tree path traversal/empty segment rejected: {raw_path!r}", code="path_traversal_denied")
    if any(part.startswith(".") for part in parts):
        raise RemoteTransportValidationError(f"Hidden/dotfile Git tree entry rejected: {raw_path!r}", code="hidden_tree_path_denied")
    return "/".join(parts)


def _validate_tree_entry_mode_and_type(entry: Mapping[str, Any], clean_path: str) -> tuple[str, str]:
    mode = str(entry.get("mode") or "").strip()
    etype = str(entry.get("type") or "").strip().lower()
    if mode == "120000":
        raise RemoteTransportValidationError(f"Git symlink entry (mode 120000) rejected: {clean_path}", code="unsafe_git_mode_symlink")
    if mode == "100755":
        raise RemoteTransportValidationError(f"Git executable entry (mode 100755) rejected: {clean_path}", code="unsafe_git_mode_executable")
    if mode == "160000" or etype == "commit":
        raise RemoteTransportValidationError(f"Git submodule/gitlink (mode 160000) rejected: {clean_path}", code="unsafe_git_mode_submodule")
    if etype == "blob" and mode != "100644":
        raise RemoteTransportValidationError(f"Unsupported Git blob mode {mode!r} for {clean_path} (expected 100644)", code="unsafe_git_mode")
    if etype == "tree" and mode != "040000":
        raise RemoteTransportValidationError(f"Unsupported Git tree mode {mode!r} for {clean_path} (expected 040000)", code="unsafe_git_mode")
    if etype not in ("blob", "tree"):
        raise RemoteTransportValidationError(f"Unsupported Git tree object type {etype!r} for {clean_path}", code="unsafe_git_type")
    return mode, etype


def _is_license_filename(name: str) -> bool:
    low = name.lower()
    return any(low == p or low.startswith(p + ".") or low.startswith(p + "-") or low.startswith(p + "_") for p in _LICENSE_BASENAME_PREFIXES)


def _validate_blob_extension_and_size(
    clean_path: str,
    *,
    raw_size: Any,
    max_skill_bytes: int,
    allow_executable_sidecars: bool,
) -> None:
    name = PurePosixPath(clean_path).name
    suffix = PurePosixPath(clean_path).suffix.lower()
    if suffix in _BINARY_SIDECAR_EXTENSIONS:
        raise RemoteTransportValidationError(
            f"Binary file extension {suffix!r} rejected in external skill tree: {clean_path}",
            code="binary_file_denied",
        )
    if not allow_executable_sidecars and suffix in _EXECUTABLE_SIDECAR_EXTENSIONS:
        raise RemoteTransportValidationError(
            f"Executable sidecar {clean_path!r} rejected (allow_executable_sidecars: false)",
            code="executable_sidecar_denied",
        )
    if raw_size is not None:
        if isinstance(raw_size, bool) or not isinstance(raw_size, int) or raw_size < 0:
            raise RemoteTransportValidationError(f"Invalid Git blob size for {clean_path}", code="invalid_blob_size")
        if raw_size > max_skill_bytes:
            raise RemoteTransportValidationError(
                f"External skill file {clean_path!r} exceeds fail-closed {max_skill_bytes} byte cap ({raw_size} B)",
                code="size_cap_exceeded",
            )


def _is_in_catalog_scope(clean_path: str, subdir: str) -> bool:
    if "/" not in clean_path and _is_license_filename(clean_path):
        return True
    if not subdir:
        return True
    return clean_path == subdir or clean_path.startswith(subdir + "/")


def fetch_external_skill_tree(
    repo_root: Path | str,
    *,
    repo: str = "",
    commit_sha: str = "",
    catalog_id: str = "",
    token_env: str | None = "GITHUB_TOKEN",
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    opener: Any = None,
    resolve_dns: bool = True,
    master_policy: dict[str, Any] | None = None,
    strict: bool = True,
) -> dict[str, Any]:
    """Fetch and strictly inspect a pinned GitHub Git Tree for an allowlisted external skill catalog.

    Rejects ``120000`` symlinks, ``100755`` executables, ``160000`` submodules,
    binaries, path traversal, executable sidecars (unless opted in), and
    oversized blobs before returning skill paths.
    """
    root = _resolve_repo_root(repo_root)
    skills_cfg = _load_effective_skills_catalog_cfg(root, master_policy=master_policy)
    cat = _resolve_trusted_catalog_entry(
        skills_cfg,
        repo=repo,
        commit_sha=commit_sha,
        catalog_id=catalog_id,
    )
    eff_repo = str(cat["repo"])
    eff_sha = str(cat["commit_sha"])
    subdir = str(cat.get("skills_subdir") or "")
    max_skill_bytes = int(skills_cfg.get("max_skill_bytes") or 65_536)
    allow_sidecars = bool(cat.get("allow_executable_sidecars", False)) and bool(
        skills_cfg.get("allow_executable_sidecars", False)
    )

    url = f"https://api.github.com/repos/{eff_repo}/git/trees/{eff_sha}?recursive=1"
    resp = http_request(
        url,
        method="GET",
        token_env=token_env,
        require_token=False,
        timeout_seconds=timeout_seconds,
        allowed_hosts=("api.github.com",),
        repo_root=root,
        resolve_dns=resolve_dns,
        opener=opener,
        transport_fn=transport_fn,
    )
    payload = resp.get("json")
    if not isinstance(payload, dict) or not isinstance(payload.get("tree"), list):
        raise RemoteTransportValidationError(
            f"GitHub Git Trees API returned invalid payload for {eff_repo}@{eff_sha[:12]}",
            code="invalid_git_tree_payload",
        )
    if bool(payload.get("truncated")):
        raise RemoteTransportValidationError(
            f"GitHub Git Trees API response for {eff_repo}@{eff_sha[:12]} was truncated (fail-closed)",
            code="git_tree_truncated",
        )

    clean_entries: list[dict[str, Any]] = []
    rejected_entries: list[dict[str, str]] = []
    for raw_item in payload["tree"]:
        if not isinstance(raw_item, Mapping):
            if strict:
                raise RemoteTransportValidationError("Git tree item must be a mapping", code="invalid_git_tree_entry")
            continue
        raw_path = raw_item.get("path")
        try:
            clean_path = _validate_tree_entry_path(raw_path)
            if not _is_in_catalog_scope(clean_path, subdir):
                continue
            mode, etype = _validate_tree_entry_mode_and_type(raw_item, clean_path)
            if etype == "blob":
                _validate_blob_extension_and_size(
                    clean_path,
                    raw_size=raw_item.get("size"),
                    max_skill_bytes=max_skill_bytes,
                    allow_executable_sidecars=allow_sidecars,
                )
        except RemoteTransportValidationError as exc:
            if strict:
                raise
            rejected_entries.append({"path": str(raw_path or ""), "code": exc.code, "reason": str(exc)})
            continue

        blob_sha = str(raw_item.get("sha") or "").strip().lower()
        if etype == "blob" and not _PINNED_SHA1_40_RE.fullmatch(blob_sha):
            err_msg = f"Invalid Git blob SHA {blob_sha!r} for {clean_path}"
            if strict:
                raise RemoteTransportValidationError(err_msg, code="invalid_blob_sha")
            rejected_entries.append({"path": clean_path, "code": "invalid_blob_sha", "reason": err_msg})
            continue

        clean_entries.append(
            {
                "path": clean_path,
                "mode": mode,
                "type": etype,
                "sha": blob_sha,
                "size": raw_item.get("size"),
            }
        )

    skill_dirs: list[str] = []
    seen_dirs: set[str] = set()
    rejected_paths = [str(r.get("path") or "").strip("/") for r in rejected_entries if str(r.get("path") or "").strip("/")]
    for ent in clean_entries:
        if ent["type"] != "blob":
            continue
        p = PurePosixPath(ent["path"])
        if p.name.lower() == "skill.md":
            sdir = "" if str(p.parent) == "." else str(p.parent)
            has_rejected_child = any(
                (rp == sdir or rp.startswith(sdir + "/")) if sdir else True
                for rp in rejected_paths
            )
            if has_rejected_child:
                continue
            if sdir not in seen_dirs:
                seen_dirs.add(sdir)
                skill_dirs.append(sdir)

    return {
        "ok": True,
        "catalog": cat,
        "repo": eff_repo,
        "commit_sha": eff_sha,
        "skills_subdir": subdir,
        "entries": clean_entries,
        "skill_paths": sorted(skill_dirs),
        "rejected_entries": rejected_entries,
        "redacted_url": resp.get("redacted_url") or redact_url(url),
    }


def _fetch_github_blob_text(
    repo_root: Path,
    *,
    repo: str,
    blob_sha: str,
    clean_path: str,
    max_bytes: int,
    token_env: str | None,
    timeout_seconds: float,
    transport_fn: Callable[..., dict[str, Any]] | None,
    opener: Any,
    resolve_dns: bool,
    verify_git_sha: bool = True,
) -> str:
    if not _PINNED_SHA1_40_RE.fullmatch(blob_sha):
        raise RemoteTransportValidationError(f"Invalid Git blob SHA {blob_sha!r}", code="invalid_blob_sha")
    url = f"https://api.github.com/repos/{repo}/git/blobs/{blob_sha}"
    resp = http_request(
        url,
        method="GET",
        token_env=token_env,
        require_token=False,
        timeout_seconds=timeout_seconds,
        allowed_hosts=("api.github.com",),
        repo_root=repo_root,
        resolve_dns=resolve_dns,
        opener=opener,
        transport_fn=transport_fn,
    )
    j = resp.get("json")
    if not isinstance(j, dict):
        raise RemoteTransportValidationError(f"Invalid Git blob response for {clean_path}", code="invalid_blob_payload")
    encoding = str(j.get("encoding") or "base64").strip().lower()
    raw_content = j.get("content")
    if not isinstance(raw_content, str):
        raise RemoteTransportValidationError(f"Missing blob content for {clean_path}", code="invalid_blob_payload")
    if encoding == "base64":
        try:
            raw_bytes = base64.b64decode(raw_content.encode("ascii"), validate=True)
        except Exception as exc:
            raise RemoteTransportValidationError(f"Invalid base64 blob for {clean_path}: {exc}", code="invalid_blob_base64") from None
    elif encoding == "utf-8":
        raw_bytes = raw_content.encode("utf-8")
    else:
        raise RemoteTransportValidationError(f"Unsupported blob encoding {encoding!r} for {clean_path}", code="unsupported_blob_encoding")

    if len(raw_bytes) > max_bytes:
        raise RemoteTransportValidationError(
            f"External skill file {clean_path!r} exceeds fail-closed {max_bytes} byte cap ({len(raw_bytes)} B)",
            code="size_cap_exceeded",
        )
    if b"\x00" in raw_bytes:
        raise RemoteTransportValidationError(
            f"Binary NUL byte detected in external skill file {clean_path!r}",
            code="binary_file_denied",
        )
    computed_git_sha = hashlib.sha1(f"blob {len(raw_bytes)}\x00".encode("ascii") + raw_bytes).hexdigest()
    if (transport_fn is None or verify_git_sha) and computed_git_sha != blob_sha:
        raise RemoteTransportValidationError(
            f"Git blob SHA mismatch for {clean_path!r}",
            code="blob_sha_mismatch",
        )
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RemoteTransportValidationError(
            f"Non-UTF-8 binary content rejected in {clean_path!r}: {exc}",
            code="binary_file_denied",
        ) from None


def _compute_bundle_sha256(
    *,
    repo: str,
    commit_sha: str,
    skill_path: str,
    skill_md: str,
    license_file: Mapping[str, Any] | None,
    companion_files: Sequence[Mapping[str, Any]],
) -> str:
    norm_companions = sorted(
        (
            {
                "path": str(c.get("path") or ""),
                "content": str(c.get("content") or ""),
            }
            for c in companion_files
        ),
        key=lambda item: item["path"],
    )
    lic_payload = (
        {
            "path": str(license_file.get("path") or ""),
            "scope": str(license_file.get("scope") or ""),
            "content": str(license_file.get("content") or ""),
        }
        if isinstance(license_file, Mapping)
        else None
    )
    payload = {
        "repo": repo.lower(),
        "commit_sha": commit_sha.lower(),
        "skill_path": skill_path,
        "skill_md": skill_md,
        "license_file": lic_payload,
        "companion_files": norm_companions,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def fetch_external_skill_bundle(
    repo_root: Path | str,
    *,
    skill_path: str,
    repo: str = "",
    commit_sha: str = "",
    catalog_id: str = "",
    token_env: str | None = "GITHUB_TOKEN",
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    opener: Any = None,
    resolve_dns: bool = True,
    master_policy: dict[str, Any] | None = None,
    tree_data: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Fetch a pinned external skill bundle (``SKILL.md``, per-skill/root ``LICENSE*``, companions).

    Enforces fail-closed ``64 KiB`` skill content / ``1024 B`` frontmatter caps
    with ZERO silent truncation, per-skill ``LICENSE*`` precedence over repo-root
    ``LICENSE*``, and strict mode/path/sidecar checks.
    """
    root = _resolve_repo_root(repo_root)
    skills_cfg = _load_effective_skills_catalog_cfg(root, master_policy=master_policy)
    cat = _resolve_trusted_catalog_entry(
        skills_cfg,
        repo=repo,
        commit_sha=commit_sha,
        catalog_id=catalog_id,
    )
    eff_repo = str(cat["repo"])
    eff_sha = str(cat["commit_sha"])
    subdir = str(cat.get("skills_subdir") or "")
    max_skill_bytes = int(skills_cfg.get("max_skill_bytes") or 65_536)
    max_fm_bytes = int(skills_cfg.get("max_frontmatter_bytes") or 1_024)
    allow_sidecars = bool(cat.get("allow_executable_sidecars", False)) and bool(
        skills_cfg.get("allow_executable_sidecars", False)
    )

    norm_skill_path = ""
    raw_sp = str(skill_path or "").strip().strip("/")
    if raw_sp and raw_sp != ".":
        norm_skill_path = _validate_tree_entry_path(raw_sp)
    if subdir and norm_skill_path != subdir and not norm_skill_path.startswith(subdir + "/"):
        raise RemoteTransportValidationError(
            f"Skill path {norm_skill_path!r} is outside catalog skills_subdir {subdir!r}",
            code="skill_path_outside_catalog_scope",
        )

    if tree_data is None:
        tree_res = fetch_external_skill_tree(
            root,
            repo=eff_repo,
            commit_sha=eff_sha,
            catalog_id=str(cat.get("id") or ""),
            token_env=token_env,
            timeout_seconds=timeout_seconds,
            transport_fn=transport_fn,
            opener=opener,
            resolve_dns=resolve_dns,
            master_policy=master_policy,
            strict=True,
        )
    else:
        tree_res = dict(tree_data)

    entries = list(tree_res.get("entries") or ())
    skill_md_entry: Mapping[str, Any] | None = None
    if norm_skill_path:
        sp_parts = norm_skill_path.split("/")
        ancestor_dirs = ["/".join(sp_parts[:k]) for k in range(len(sp_parts), 0, -1)] + [""]
    else:
        ancestor_dirs = [""]
    ancestor_set = set(ancestor_dirs)
    licenses_by_dir: dict[str, list[Mapping[str, Any]]] = {d: [] for d in ancestor_dirs}
    subtree_license_entries: list[Mapping[str, Any]] = []
    companion_entries: list[Mapping[str, Any]] = []

    prefix = f"{norm_skill_path}/" if norm_skill_path else ""
    for ent in entries:
        if not isinstance(ent, Mapping):
            continue
        cpath = _validate_tree_entry_path(ent.get("path"))
        mode, etype = _validate_tree_entry_mode_and_type(ent, cpath)
        if etype != "blob":
            continue
        _validate_blob_extension_and_size(
            cpath,
            raw_size=ent.get("size"),
            max_skill_bytes=max_skill_bytes,
            allow_executable_sidecars=allow_sidecars,
        )
        if "/" in cpath:
            c_parent, c_fname = cpath.rsplit("/", 1)
        else:
            c_parent, c_fname = "", cpath
        if c_parent in ancestor_set and _is_license_filename(c_fname):
            licenses_by_dir[c_parent].append(ent)
        if prefix and not cpath.startswith(prefix):
            continue
        rel_in_skill = cpath[len(prefix) :] if prefix else cpath
        if "/" not in rel_in_skill and rel_in_skill.lower() == "skill.md":
            skill_md_entry = ent
        elif "/" not in rel_in_skill and _is_license_filename(rel_in_skill):
            pass  # Captured in licenses_by_dir[norm_skill_path]
        else:
            if "/" in rel_in_skill and _is_license_filename(c_fname):
                subtree_license_entries.append(ent)
            companion_entries.append(ent)

    if skill_md_entry is None:
        raise RemoteTransportValidationError(
            f"Missing SKILL.md under {norm_skill_path or '<root>'} in {eff_repo}@{eff_sha[:12]}",
            code="missing_skill_md",
        )

    skill_md_text = _fetch_github_blob_text(
        root,
        repo=eff_repo,
        blob_sha=str(skill_md_entry.get("sha") or ""),
        clean_path=str(skill_md_entry.get("path") or "SKILL.md"),
        max_bytes=max_skill_bytes,
        token_env=token_env,
        timeout_seconds=timeout_seconds,
        transport_fn=transport_fn,
        opener=opener,
        resolve_dns=resolve_dns,
    )
    fm_match = _SKILL_FRONTMATTER_EXTRACT_RE.match(skill_md_text)
    fm_bytes = len(fm_match.group(1).encode("utf-8")) if fm_match else 0
    if fm_bytes > max_fm_bytes:
        raise RemoteTransportValidationError(
            f"External skill {norm_skill_path!r} frontmatter exceeds fail-closed {max_fm_bytes} byte cap ({fm_bytes} B)",
            code="frontmatter_size_cap_exceeded",
        )

    # Walk ancestor directories from skill dir up to repo root to find the nearest LICENSE* scope.
    scope_lic_entries: list[Mapping[str, Any]] = []
    lic_scope = "missing"
    for anc_dir in ancestor_dirs:
        cands = licenses_by_dir.get(anc_dir) or []
        if cands:
            scope_lic_entries = sorted(cands, key=lambda e: str(e.get("path") or ""))
            if anc_dir == norm_skill_path:
                lic_scope = "skill"
            elif anc_dir == "":
                lic_scope = "repo_root"
            else:
                lic_scope = "parent_dir"
            break

    blob_cache: dict[tuple[str, str], str] = {}

    def _fetch_cached_blob(ent: Mapping[str, Any]) -> str:
        bpath = str(ent.get("path") or "")
        bsha = str(ent.get("sha") or "")
        key = (bpath, bsha)
        if key not in blob_cache:
            blob_cache[key] = _fetch_github_blob_text(
                root,
                repo=eff_repo,
                blob_sha=bsha,
                clean_path=bpath,
                max_bytes=max_skill_bytes,
                token_env=token_env,
                timeout_seconds=timeout_seconds,
                transport_fn=transport_fn,
                opener=opener,
                resolve_dns=resolve_dns,
            )
        return blob_cache[key]

    license_file: dict[str, Any] | None = None
    if len(scope_lic_entries) == 1 and not subtree_license_entries:
        chosen_lic_entry = scope_lic_entries[0]
        lic_path = str(chosen_lic_entry.get("path") or "")
        lic_text = _fetch_cached_blob(chosen_lic_entry)
        license_file = {
            "path": lic_path,
            "scope": lic_scope,
            "sha256": hashlib.sha256(lic_text.encode("utf-8")).hexdigest(),
            "content": lic_text,
        }
    elif scope_lic_entries or subtree_license_entries:
        try:
            import cns_skills as _eos_skills  # noqa: PLC0415
        except ImportError:  # pragma: no cover
            from . import cns_skills as _eos_skills  # type: ignore[no-redef]
        allowed_lics = skills_cfg.get("allowed_licenses") or _eos_skills.VALID_OSI_SKILL_LICENSES
        fetched_scope_lics: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for ent in scope_lic_entries:
            lpath = str(ent.get("path") or "")
            ltext = _fetch_cached_blob(ent)
            lobj = {
                "path": lpath,
                "scope": lic_scope,
                "sha256": hashlib.sha256(ltext.encode("utf-8")).hexdigest(),
                "content": ltext,
            }
            vres = _eos_skills.verify_external_skill_license(
                lobj,
                frontmatter_license="",
                allowed_licenses=allowed_lics,
            )
            if not vres.get("ok"):
                raise RemoteTransportValidationError(
                    f"External skill {norm_skill_path!r} failed multi-license OSI check on {lpath!r}: {vres.get('reason')}",
                    code="non_osi_license",
                )
            fetched_scope_lics.append((lobj, vres))
        for ent in sorted(subtree_license_entries, key=lambda e: str(e.get("path") or "")):
            lpath = str(ent.get("path") or "")
            ltext = _fetch_cached_blob(ent)
            lobj = {
                "path": lpath,
                "scope": "subtree",
                "sha256": hashlib.sha256(ltext.encode("utf-8")).hexdigest(),
                "content": ltext,
            }
            vres = _eos_skills.verify_external_skill_license(
                lobj,
                frontmatter_license="",
                allowed_licenses=allowed_lics,
            )
            if not vres.get("ok"):
                raise RemoteTransportValidationError(
                    f"External skill {norm_skill_path!r} failed subtree license OSI check on {lpath!r}: {vres.get('reason')}",
                    code="non_osi_license",
                )
        if fetched_scope_lics:
            fm_parsed = _eos_skills.parse_and_validate_agent_skill_frontmatter(
                skill_md_text,
                skill_path=norm_skill_path,
                max_frontmatter_bytes=max_fm_bytes,
                require_name_match_dir=False,
                repo_root=root,
            )
            fm_spdx = _eos_skills._normalize_osi_spdx(fm_parsed.get("license", ""))
            chosen_obj = fetched_scope_lics[0][0]
            if fm_spdx:
                for lobj, vres in fetched_scope_lics:
                    if vres.get("spdx") == fm_spdx:
                        chosen_obj = lobj
                        break
            license_file = chosen_obj

    companion_entries.sort(key=lambda e: str(e.get("path") or ""))
    if len(companion_entries) > 32:
        raise RemoteTransportValidationError(
            f"External skill {norm_skill_path!r} exceeds max 32 companion files ({len(companion_entries)})",
            code="too_many_companion_files",
        )
    companions: list[dict[str, Any]] = []
    total_bundle_bytes = len(skill_md_text.encode("utf-8"))
    for comp in companion_entries:
        cpath = str(comp.get("path") or "")
        rel_in_skill = cpath[len(prefix) :] if prefix else cpath
        ctext = _fetch_cached_blob(comp)
        total_bundle_bytes += len(ctext.encode("utf-8"))
        if total_bundle_bytes > 512 * 1024:
            raise RemoteTransportValidationError(
                f"External skill bundle {norm_skill_path!r} exceeds 512 KiB total bundle cap",
                code="bundle_size_cap_exceeded",
            )
        companions.append(
            {
                "path": cpath,
                "rel_path": rel_in_skill,
                "mode": str(comp.get("mode") or "100644"),
                "blob_sha": str(comp.get("sha") or ""),
                "sha256": hashlib.sha256(ctext.encode("utf-8")).hexdigest(),
                "content": ctext,
            }
        )

    bundle_sha = _compute_bundle_sha256(
        repo=eff_repo,
        commit_sha=eff_sha,
        skill_path=norm_skill_path,
        skill_md=skill_md_text,
        license_file=license_file,
        companion_files=companions,
    )
    return {
        "ok": True,
        "catalog_id": str(cat.get("id") or eff_repo.lower()),
        "repo": eff_repo,
        "commit_sha": eff_sha,
        "skill_path": norm_skill_path,
        "allow_mandated_agent_constrained": bool(cat.get("allow_mandated_agent_constrained", False)),
        "allow_executable_sidecars": allow_sidecars,
        "skill_md": skill_md_text,
        "skill_md_sha256": hashlib.sha256(skill_md_text.encode("utf-8")).hexdigest(),
        "frontmatter_bytes": fm_bytes,
        "license_file": license_file,
        "companion_files": companions,
        "bundle_sha256": bundle_sha,
    }


def search_external_skill_catalog(
    repo_root: Path | str,
    *,
    query: str = "",
    catalog_id: str = "",
    repo: str = "",
    limit: int = 20,
    token_env: str | None = "GITHUB_TOKEN",
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    opener: Any = None,
    resolve_dns: bool = True,
    master_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Read-only search across active allowlisted external skill catalogs."""
    root = _resolve_repo_root(repo_root)
    skills_cfg = _load_effective_skills_catalog_cfg(root, master_policy=master_policy)
    if not bool(skills_cfg.get("external_discovery_enabled")):
        return {
            "ok": True,
            "enabled": False,
            "catalogs": [],
            "results": [],
            "rejected_catalogs": list(skills_cfg.get("rejected_catalogs") or ()),
        }

    q_low = str(query or "").strip().lower()
    q_tokens = [tok for tok in re.split(r"[\s/_.-]+", q_low) if tok]
    eff_limit = max(1, min(100, int(limit)))

    results: list[dict[str, Any]] = []
    searched_catalogs: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for cat in skills_cfg.get("trusted_catalogs") or ():
        if catalog_id and str(cat.get("id") or "").lower() != catalog_id.strip().lower():
            continue
        if repo and str(cat.get("repo") or "").lower() != repo.strip().lower():
            continue
        searched_catalogs.append(dict(cat))
        try:
            tree = fetch_external_skill_tree(
                root,
                repo=str(cat["repo"]),
                commit_sha=str(cat["commit_sha"]),
                catalog_id=str(cat["id"]),
                token_env=token_env,
                timeout_seconds=timeout_seconds,
                transport_fn=transport_fn,
                opener=opener,
                resolve_dns=resolve_dns,
                master_policy=master_policy,
                strict=False,
            )
        except RemoteTransportError as exc:
            errors.append({"catalog_id": str(cat["id"]), "repo": str(cat["repo"]), "error": str(exc)})
            continue

        for sp in tree.get("skill_paths") or ():
            name_hint = PurePosixPath(sp).name if sp else str(cat["repo"]).split("/")[-1]
            hay = f"{cat['id']} {cat['repo']} {sp} {name_hint}".lower()
            if q_tokens and not all(tok in hay for tok in q_tokens):
                continue
            results.append(
                {
                    "catalog_id": cat["id"],
                    "repo": cat["repo"],
                    "commit_sha": cat["commit_sha"],
                    "skill_path": sp,
                    "name": name_hint,
                    "allow_mandated_agent_constrained": bool(cat.get("allow_mandated_agent_constrained", False)),
                }
            )
            if len(results) >= eff_limit:
                break
        if len(results) >= eff_limit:
            break

    return {
        "ok": True,
        "enabled": True,
        "query": str(query or ""),
        "catalogs": searched_catalogs,
        "results": results[:eff_limit],
        "rejected_catalogs": list(skills_cfg.get("rejected_catalogs") or ()),
        "errors": errors,
    }


_SAFE_PKG_NAME_RE = re.compile(r"^[A-Za-z0-9@._/-]{1,128}$")
_OSV_ECOSYSTEM_MAP = {
    "python": "PyPI",
    "pypi": "PyPI",
    "npm": "npm",
    "node": "npm",
    "go": "Go",
    "rust": "crates.io",
    "cargo": "crates.io",
}


def fetch_registry_latest_version(
    ecosystem: str,
    package_name: str,
    *,
    repo_root: Path | str | None = None,
    timeout_seconds: float = 10.0,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
) -> str | None:
    """Opt-in SSRF-guarded latest-version lookup on PyPI or npmjs (never called offline)."""
    eco = str(ecosystem or "").strip().lower()
    pkg = str(package_name or "").strip()
    if not _SAFE_PKG_NAME_RE.fullmatch(pkg) or ".." in pkg:
        return None
    if eco in ("python", "pypi"):
        url = f"https://pypi.org/pypi/{urllib.parse.quote(pkg, safe='')}/json"
        res = http_request(
            url,
            allowed_hosts=("pypi.org",),
            repo_root=repo_root,
            timeout_seconds=timeout_seconds,
            transport_fn=transport_fn,
        )
        data = res.get("json") if isinstance(res.get("json"), dict) else {}
        info = data.get("info") if isinstance(data.get("info"), dict) else {}
        ver = str(info.get("version") or "").strip()
        return ver or None
    if eco in ("npm", "node"):
        url = f"https://registry.npmjs.org/{urllib.parse.quote(pkg, safe='@')}/latest"
        res = http_request(
            url,
            allowed_hosts=("registry.npmjs.org",),
            repo_root=repo_root,
            timeout_seconds=timeout_seconds,
            transport_fn=transport_fn,
        )
        data = res.get("json") if isinstance(res.get("json"), dict) else {}
        ver = str(data.get("version") or "").strip()
        return ver or None
    return None


def fetch_osv_advisories(
    packages: Sequence[Mapping[str, Any]],
    *,
    repo_root: Path | str | None = None,
    timeout_seconds: float = 15.0,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Opt-in SSRF-guarded OSV batch advisory lookup (``api.osv.dev``) for CVEs and ``MAL-*`` incidents."""
    queries: list[dict[str, Any]] = []
    meta_rows: list[tuple[str, str, str]] = []
    for item in packages:
        if not isinstance(item, Mapping):
            continue
        eco_raw = str(item.get("ecosystem") or "").strip().lower()
        osv_eco = _OSV_ECOSYSTEM_MAP.get(eco_raw)
        name = str(item.get("name") or "").strip()
        ver = str(item.get("version") or "").strip()
        if not osv_eco or not _SAFE_PKG_NAME_RE.fullmatch(name):
            continue
        q: dict[str, Any] = {"package": {"ecosystem": osv_eco, "name": name}}
        if ver:
            q["version"] = ver
        queries.append(q)
        meta_rows.append((eco_raw or osv_eco.lower(), name, ver))
    if not queries:
        return []
    advisories: list[dict[str, Any]] = []
    for start in range(0, len(queries), 100):
        batch_queries = queries[start : start + 100]
        batch_meta = meta_rows[start : start + 100]
        res = http_request(
            "https://api.osv.dev/v1/querybatch",
            method="POST",
            json_body={"queries": batch_queries},
            allowed_hosts=("api.osv.dev",),
            repo_root=repo_root,
            timeout_seconds=timeout_seconds,
            transport_fn=transport_fn,
        )
        data = res.get("json") if isinstance(res.get("json"), dict) else {}
        results = data.get("results") if isinstance(data.get("results"), list) else []
        for idx, entry in enumerate(results):
            if idx >= len(batch_meta) or not isinstance(entry, Mapping):
                continue
            eco, pkg_name, ver = batch_meta[idx]
            for vuln in entry.get("vulns") or []:
                if not isinstance(vuln, Mapping):
                    continue
                vid = str(vuln.get("id") or "").strip()
                if not vid:
                    continue
                sev = "critical" if vid.upper().startswith("MAL-") else "high"
                advisories.append({
                    "id": vid,
                    "ecosystem": eco,
                    "package": pkg_name,
                    "version": ver,
                    "severity": str(vuln.get("severity") or sev).lower() if isinstance(vuln.get("severity"), str) else sev,
                    "summary": str(vuln.get("summary") or vuln.get("details") or f"OSV advisory {vid}")[:240],
                    "fixed_version": "",
                    "references": [f"https://osv.dev/vulnerability/{vid}"],
                })
    return advisories


__all__ = [
    "ALLOWED_REMOTE_HOSTS",
    "AUTOPILOT_BRANCH_PREFIX",
    "DEFAULT_MAX_EMAILS_PER_HOUR",
    "DEFAULT_MAX_GITHUB_REPLIES_PER_HOUR",
    "DEFAULT_MAX_PRS_PER_HOUR",
    "DEFAULT_MAX_REPLIES_PER_THREAD_PER_DAY",
    "DEFAULT_TIMEOUT_SECONDS",
    "FUSE_KINDS",
    "FUSE_REFUSAL_CODES",
    "MAX_REDIRECTS",
    "MAX_TIMEOUT_SECONDS",
    "MIN_TIMEOUT_SECONDS",
    "REVERSIBILITY_DRAFT_PR",
    "REVERSIBILITY_IRREVERSIBLE",
    "RemoteTransportConfigError",
    "RemoteTransportError",
    "RemoteTransportHTTPError",
    "RemoteTransportPushError",
    "RemoteTransportRateLimitError",
    "RemoteTransportSSRFError",
    "RemoteTransportValidationError",
    "SCHEMA_VERSION",
    "_build_ssrf_safe_opener",
    "build_cloudflare_worker_setup_summary",
    "check_and_record_outbound_fuse",
    "effective_allowed_hosts",
    "evaluate_auto_pr_gate",
    "external_effects_ledger_path",
    "fetch_external_skill_bundle",
    "fetch_external_skill_tree",
    "fetch_osv_advisories",
    "fetch_registry_latest_version",
    "http_request",
    "is_reversible_effect_class",
    "load_optional_smtp_host",
    "load_remote_cursor",
    "local_remote_config_path",
    "open_autopilot_pr",
    "push_autopilot_branch",
    "quarantine_rolled_back_pr",
    "query_external_effects",
    "record_external_effect",
    "redact_url",
    "remote_cursors_path",
    "remote_fuse_path",
    "resolve_and_validate_outbound_url",
    "resolve_env_token",
    "save_remote_cursor",
    "scan_diff_for_secrets",
    "scrub_tokens",
    "search_external_skill_catalog",
    "validate_outbound_url",
    "verify_cloudflare_email_routing_status",
]
