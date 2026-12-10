"""Hardened loopback-only Streamable-HTTP MCP transport for EOS.

Implements a pure Python 3.9+ stdlib JSON-RPC 2.0 over HTTP server strictly
bound to loopback addresses (``127.0.0.1``, ``::1``, or ``localhost``) for
remote personal assistants behind a zero-open-port tunnel (such as
Cloudflare Tunnel + Cloudflare Access).

Security invariants:
1. ``is_loopback_bind_host`` unconditionally refuses ``0.0.0.0``, ``::``,
   LAN IPs, and non-loopback hostnames.
2. ``evaluate_mcp_http_auth_gate`` is a pure 64-state finite decision gate
   designed for exhaustive Lean 4 ``decide`` verification.
3. Bearer tokens are stored strictly as SHA-256 digests + 12-char fingerprints
   in ``0o600`` ``.eos-local/mcp_http_tokens.json`` with symlink-free ancestor
   checks and constant-time ``hmac.compare_digest`` verification. Raw tokens
   are NEVER written to disk or audit logs.
4. Per-token rolling-window rate limiting (``McpHttpRateLimiter``, default
   60 req/min) enforces HTTP ``429`` with ``Retry-After``.
5. Append-only ``0o600`` ``.eos-local/mcp_http_audit.jsonl`` records UTC
   timestamp, token fingerprint, profile, JSON-RPC method/tool name, HTTP
   status, gate decision, and latency in milliseconds.
"""

from __future__ import annotations

import collections
import hashlib
import hmac
import http.server
import inspect
import json
import math
import os
import re
import secrets
import stat
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json

try:
    import eos_mcp
except ImportError:  # pragma: no cover - package-relative fallback
    from . import eos_mcp

try:
    from eos_version import EOS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    from .eos_version import EOS_VERSION


VALID_MCP_HTTP_PROFILES: tuple[str, ...] = (
    "readonly",
    "owner_readonly",
    "inbox_only",
    "cos",
    "full",
)

VALID_MCP_HTTP_AUTH_DECISIONS: tuple[str, ...] = (
    "allow_mcp_http",
    "deny_non_loopback_bind",
    "deny_token_store_invalid",
    "deny_unauthorized_bearer",
    "deny_rate_limited_429",
    "deny_invalid_profile",
    "deny_method_not_allowed",
)

MCP_HTTP_AUTH_GATE_DECISIONS: tuple[str, ...] = VALID_MCP_HTTP_AUTH_DECISIONS

ALLOWED_MCP_HTTP_JSONRPC_METHODS: frozenset[str] = frozenset(
    {
        "initialize",
        "ping",
        "notifications/initialized",
        "tools/list",
        "tools/call",
        "resources/list",
        "resources/read",
        "prompts/list",
        "prompts/get",
    }
)

LOOPBACK_BIND_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost"})
MAX_MCP_HTTP_BODY_BYTES: int = 4 * 1024 * 1024
DEFAULT_RATE_LIMIT_PER_MIN: int = 60
MCP_HTTP_TOKENS_REL_PATH: str = ".eos-local/mcp_http_tokens.json"
MCP_HTTP_AUDIT_REL_PATH: str = ".eos-local/mcp_http_audit.jsonl"

_SAFE_LABEL_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_SAFE_FINGERPRINT_RE = re.compile(r"^[a-f0-9]{1,32}$")
_AUDIT_LOCKS_GUARD = threading.Lock()
_AUDIT_LOCKS: dict[str, threading.Lock] = {}
_TOKEN_STORE_LOCKS_GUARD = threading.Lock()
_TOKEN_STORE_LOCKS: dict[str, threading.Lock] = {}


def _audit_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _AUDIT_LOCKS_GUARD:
        lock = _AUDIT_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _AUDIT_LOCKS[key] = lock
        return lock


def _token_store_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _TOKEN_STORE_LOCKS_GUARD:
        lock = _TOKEN_STORE_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _TOKEN_STORE_LOCKS[key] = lock
        return lock


def evaluate_mcp_http_auth_gate(
    is_loopback_host: bool,
    token_store_valid_0600: bool,
    bearer_token_matched: bool,
    rate_limit_ok: bool,
    profile_valid: bool,
    jsonrpc_method_allowed: bool,
) -> str:
    """Pure 64-state finite gate for loopback Streamable-HTTP MCP authorization.

    Exported into Lean 4 (``EOSFormal/McpHttpAuthGateMatrix.lean``) by
    ``scripts/export_eos_tables_to_lean.py``.

    Returns ``"allow_mcp_http"`` iff ALL 6 boolean preconditions are ``True``;
    otherwise returns a deterministic fail-closed denial verdict:
      - ``"deny_non_loopback_bind"``
      - ``"deny_token_store_invalid"``
      - ``"deny_unauthorized_bearer"``
      - ``"deny_rate_limited_429"``
      - ``"deny_invalid_profile"``
      - ``"deny_method_not_allowed"``
    """
    if not bool(is_loopback_host):
        return "deny_non_loopback_bind"
    if not bool(token_store_valid_0600):
        return "deny_token_store_invalid"
    if not bool(bearer_token_matched):
        return "deny_unauthorized_bearer"
    if not bool(rate_limit_ok):
        return "deny_rate_limited_429"
    if not bool(profile_valid):
        return "deny_invalid_profile"
    if not bool(jsonrpc_method_allowed):
        return "deny_method_not_allowed"
    return "allow_mcp_http"


def is_loopback_bind_host(host: str) -> bool:
    """Return True iff ``host`` is strictly one of ``127.0.0.1``, ``::1``, or ``localhost``.

    Unconditionally refuses ``0.0.0.0``, ``::``, LAN IPs, other hostnames,
    host:port strings, and whitespace/control characters.
    """
    if not isinstance(host, str):
        return False
    raw = host.strip()
    if not raw or raw != host or any(ch.isspace() for ch in raw):
        return False
    return raw.lower() in LOOPBACK_BIND_HOSTS


def _extract_host_without_port(host_header: str) -> str | None:
    raw = str(host_header or "").strip()
    if not raw or any(ch.isspace() for ch in raw) or "@" in raw or "/" in raw:
        return None
    if raw.startswith("["):
        end_bracket = raw.find("]")
        if end_bracket == -1:
            return None
        hostname = raw[1:end_bracket]
        rest = raw[end_bracket + 1 :]
        if rest:
            if not rest.startswith(":"):
                return None
            port_str = rest[1:]
            if not port_str.isdigit() or not (1 <= int(port_str) <= 65535):
                return None
        return hostname.lower()
    if raw == "::1":
        return "::1"
    if raw.count(":") > 1:
        return None
    if ":" in raw:
        hostname, port_str = raw.split(":", 1)
        if not port_str.isdigit() or not (1 <= int(port_str) <= 65535):
            return None
        return hostname.lower()
    return raw.lower()


def is_allowed_http_host_header(
    host_header: str,
    *,
    allowed_hosts: Sequence[str] | None = None,
) -> bool:
    """Validate an incoming HTTP ``Host`` header against loopback + optional explicit allowlist."""
    hostname = _extract_host_without_port(host_header)
    if not hostname:
        return False
    if hostname in LOOPBACK_BIND_HOSTS:
        return True
    if allowed_hosts:
        normalized_extra = {
            str(h or "").strip().lower()
            for h in allowed_hosts
            if str(h or "").strip()
        }
        return hostname in normalized_extra
    return False


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _assert_safe_eos_local_file(
    repo_root: Path | str,
    filename: str,
    *,
    create_dir: bool = False,
) -> Path:
    """Resolve ``<repo_root>/.eos-local/<filename>`` enforcing symlink-free ancestors."""
    root_raw = Path(repo_root).expanduser()
    try:
        if os.path.islink(str(root_raw)) or root_raw.is_symlink():
            raise PermissionError(f"Refusing symlinked repository root: {root_raw}")
    except OSError as exc:
        raise PermissionError(f"Unable to inspect repository root {root_raw}: {exc}") from exc
    root = root_raw.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Repository root is not a directory: {root}")

    eos_local = root / ".eos-local"
    try:
        if os.path.islink(str(eos_local)) or eos_local.is_symlink():
            raise PermissionError(f"Refusing symlinked .eos-local directory: {eos_local}")
    except OSError as exc:
        raise PermissionError(f"Unable to inspect .eos-local directory: {exc}") from exc

    if not eos_local.exists():
        if not create_dir:
            return eos_local / filename
        eos_local.mkdir(mode=0o700, parents=True, exist_ok=True)
    elif not eos_local.is_dir():
        raise PermissionError(f"Expected directory at {eos_local}")

    target = eos_local / filename
    try:
        if os.path.islink(str(target)) or target.is_symlink():
            raise PermissionError(f"Refusing symlinked file: {target}")
    except OSError as exc:
        raise PermissionError(f"Unable to inspect target file {target}: {exc}") from exc

    if target.exists():
        if not target.is_file():
            raise PermissionError(f"Expected regular file at {target}")
        if not target.resolve().is_relative_to(root):
            raise PermissionError(f"Target path escapes repo_root: {target}")
    return target


def _read_0600_json_nofollow(path: Path) -> tuple[bool, dict[str, Any] | None, str]:
    """Open and parse a regular JSON file with ``O_NOFOLLOW`` and strict ``0o600`` mode check."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except FileNotFoundError:
        return (False, None, "token_store_missing")
    except OSError as exc:
        return (False, None, f"token_store_unreadable: {exc}")

    fd_owned_by_fh = False
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return (False, None, "token_store_not_regular_file")
        if os.name != "nt":
            mode = stat.S_IMODE(st.st_mode)
            if mode & 0o077:
                return (False, None, f"token_store_insecure_mode_0o{mode:03o}")
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            fd_owned_by_fh = True
            raw = fh.read()
    except Exception as exc:  # noqa: BLE001
        return (False, None, f"token_store_read_error: {exc}")
    finally:
        if not fd_owned_by_fh:
            try:
                os.close(fd)
            except OSError:
                pass

    if not raw.strip():
        return (False, None, "token_store_empty")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return (False, None, "token_store_corrupt_json")

    if not isinstance(parsed, dict) or not isinstance(parsed.get("tokens"), dict):
        return (False, None, "token_store_invalid_schema")
    return (True, parsed, "ok")


def _validate_label(label: str) -> str:
    clean = str(label or "").strip()
    if not _SAFE_LABEL_RE.match(clean):
        raise ValueError(
            f"Invalid token label {label!r}; expected 1-64 characters matching [A-Za-z0-9._-]."
        )
    return clean


def _token_sha256_and_fingerprint(raw_token: str) -> tuple[str, str]:
    digest = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    return (digest, digest[:12])


def ensure_mcp_http_token(
    repo_root: Path | str,
    *,
    label: str = "default",
    profile: str = "readonly",
    rotate: bool = False,
) -> dict[str, Any]:
    """Create or rotate a SHA-256 hashed MCP HTTP bearer token in ``0o600`` ``.eos-local/mcp_http_tokens.json``.

    The plaintext ``token`` is returned ONLY when a token is newly created or
    rotated; it is NEVER persisted to disk or written to audit logs.
    """
    clean_label = _validate_label(label)
    if profile not in VALID_MCP_HTTP_PROFILES:
        raise ValueError(
            f"Invalid MCP HTTP profile {profile!r}; expected one of {', '.join(VALID_MCP_HTTP_PROFILES)}"
        )

    token_path = _assert_safe_eos_local_file(repo_root, "mcp_http_tokens.json", create_dir=True)
    lock = _token_store_lock_for(token_path)
    with lock:
        token_path = _assert_safe_eos_local_file(repo_root, "mcp_http_tokens.json", create_dir=True)
        store: dict[str, Any] = {"schema_version": 1, "tokens": {}}
        if token_path.exists():
            ok, parsed, reason = _read_0600_json_nofollow(token_path)
            if not ok or parsed is None:
                raise PermissionError(f"Refusing invalid/insecure MCP HTTP token store ({reason}): {token_path}")
            store = parsed

        tokens_map = dict(store.get("tokens") or {})
        existing = tokens_map.get(clean_label)

        if isinstance(existing, dict) and not bool(existing.get("revoked", False)) and not rotate:
            return {
                "ok": True,
                "created": False,
                "rotated": False,
                "label": clean_label,
                "profile": str(existing.get("profile") or profile),
                "fingerprint": str(existing.get("fingerprint") or ""),
                "token": None,
                "token_path": str(token_path),
            }

        raw_token = f"eos_mcp_{secrets.token_urlsafe(32)}"
        digest, fingerprint = _token_sha256_and_fingerprint(raw_token)
        now_iso = _utc_now_iso()
        is_rotation = isinstance(existing, dict)
        entry: dict[str, Any] = {
            "label": clean_label,
            "profile": profile,
            "token_sha256": digest,
            "fingerprint": fingerprint,
            "created_at": str(existing.get("created_at") or now_iso) if is_rotation else now_iso,
            "rotated_at": now_iso if is_rotation else None,
            "revoked": False,
        }
        tokens_map[clean_label] = entry
        payload = {
            "schema_version": 1,
            "updated_at": now_iso,
            "tokens": tokens_map,
        }
        atomic_write_json(token_path, payload, indent=2, ensure_ascii=False, mode=0o600)
        if os.name != "nt":
            try:
                os.chmod(token_path, 0o600)
            except OSError:
                pass
        return {
            "ok": True,
            "created": not is_rotation,
            "rotated": is_rotation,
            "label": clean_label,
            "profile": profile,
            "fingerprint": fingerprint,
            "token": raw_token,
            "token_path": str(token_path),
        }


def verify_mcp_http_bearer(
    repo_root: Path | str,
    token: str,
    *,
    expected_profile: str | None = None,
) -> dict[str, Any]:
    """Verify a presented bearer token against ``0o600`` ``.eos-local/mcp_http_tokens.json`` in constant time."""
    try:
        token_path = _assert_safe_eos_local_file(repo_root, "mcp_http_tokens.json", create_dir=False)
    except (PermissionError, FileNotFoundError, OSError) as exc:
        return {
            "ok": False,
            "valid": False,
            "token_store_valid_0600": False,
            "matched": False,
            "profile_valid": False,
            "reason": f"token_store_unsafe: {exc}",
            "fingerprint": "",
            "profile": "",
            "label": "",
        }

    if not token_path.exists():
        return {
            "ok": False,
            "valid": False,
            "token_store_valid_0600": False,
            "matched": False,
            "profile_valid": False,
            "reason": "token_store_missing",
            "fingerprint": "",
            "profile": "",
            "label": "",
        }

    store_ok, parsed, store_reason = _read_0600_json_nofollow(token_path)
    if not store_ok or parsed is None:
        return {
            "ok": False,
            "valid": False,
            "token_store_valid_0600": False,
            "matched": False,
            "profile_valid": False,
            "reason": store_reason,
            "fingerprint": "",
            "profile": "",
            "label": "",
        }

    tokens_map = parsed.get("tokens") or {}
    if not tokens_map:
        return {
            "ok": False,
            "valid": False,
            "token_store_valid_0600": False,
            "matched": False,
            "profile_valid": False,
            "reason": "token_store_empty",
            "fingerprint": "",
            "profile": "",
            "label": "",
        }

    raw_token = token if isinstance(token, str) else ""
    if not raw_token or any(ch.isspace() for ch in raw_token):
        return {
            "ok": False,
            "valid": False,
            "token_store_valid_0600": True,
            "matched": False,
            "profile_valid": False,
            "reason": "missing_or_malformed_bearer_token",
            "fingerprint": "",
            "profile": "",
            "label": "",
        }

    presented_digest, _ = _token_sha256_and_fingerprint(raw_token)
    matched_entry: dict[str, Any] | None = None
    matched_label = ""
    # Evaluate all active token records without short-circuiting to preserve constant-time scan.
    for lbl, rec in tokens_map.items():
        if not isinstance(rec, dict):
            continue
        stored_digest = str(rec.get("token_sha256") or "")
        if len(stored_digest) != 64:
            continue
        eq = hmac.compare_digest(presented_digest, stored_digest)
        if eq and not bool(rec.get("revoked", False)) and matched_entry is None:
            matched_entry = rec
            matched_label = str(rec.get("label") or lbl)

    if matched_entry is None:
        return {
            "ok": False,
            "valid": False,
            "token_store_valid_0600": True,
            "matched": False,
            "profile_valid": False,
            "reason": "unauthorized_bearer_token",
            "fingerprint": "",
            "profile": "",
            "label": "",
        }

    entry_profile = str(matched_entry.get("profile") or "")
    entry_fp = str(matched_entry.get("fingerprint") or "")
    profile_ok = entry_profile in VALID_MCP_HTTP_PROFILES
    if expected_profile is not None:
        profile_ok = profile_ok and (expected_profile in VALID_MCP_HTTP_PROFILES) and (entry_profile == expected_profile)

    return {
        "ok": bool(profile_ok),
        "valid": bool(profile_ok),
        "token_store_valid_0600": True,
        "matched": True,
        "profile_valid": bool(profile_ok),
        "reason": "ok" if profile_ok else "profile_mismatch_or_invalid",
        "fingerprint": entry_fp,
        "profile": entry_profile,
        "label": matched_label,
    }


class McpHttpRateLimiter:
    """Thread-safe per-token rolling-window rate limiter (default 60 req/min)."""

    def __init__(
        self,
        max_requests: int = DEFAULT_RATE_LIMIT_PER_MIN,
        window_seconds: float = 60.0,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.max_requests = int(max_requests)
        self.window_seconds = max(1.0, float(window_seconds))
        self._clock = clock if clock is not None else time.monotonic
        self._lock = threading.Lock()
        self._buckets: dict[str, collections.deque[float]] = {}

    def consume(self, token_key: str) -> tuple[bool, int, int]:
        """Attempt to consume 1 request slot for ``token_key``.

        Returns ``(allowed, remaining, retry_after_seconds)``.
        """
        key = str(token_key or "anonymous")
        if self.max_requests <= 0:
            return (False, 0, max(1, int(math.ceil(self.window_seconds))))

        now = float(self._clock())
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._buckets.get(key)
            if dq is None:
                dq = collections.deque()
                self._buckets[key] = dq
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                wait_s = max(1, int(math.ceil((dq[0] + self.window_seconds) - now)))
                return (False, 0, wait_s)
            dq.append(now)
            remaining = max(0, self.max_requests - len(dq))
            if len(self._buckets) > 1024:
                stale = [k for k, q in self._buckets.items() if not q or q[-1] <= cutoff]
                for k in stale:
                    if k != key:
                        del self._buckets[k]
            return (True, remaining, 0)

    def remaining(self, token_key: str) -> int:
        key = str(token_key or "anonymous")
        if self.max_requests <= 0:
            return 0
        now = float(self._clock())
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._buckets.get(key)
            if not dq:
                return self.max_requests
            while dq and dq[0] <= cutoff:
                dq.popleft()
            return max(0, self.max_requests - len(dq))

    def reset(self, token_key: str | None = None) -> None:
        with self._lock:
            if token_key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(str(token_key), None)


def _sanitize_fingerprint_for_audit(fingerprint: str) -> str:
    clean = str(fingerprint or "").strip().lower()
    if _SAFE_FINGERPRINT_RE.match(clean):
        return clean
    return "anonymous"


def _scrub_secret_text(value: str, secret_token: str = "") -> str:
    out = str(value or "")
    if secret_token:
        out = out.replace(secret_token, "<redacted-bearer>")
    out = re.sub(r"\beos_mcp_[A-Za-z0-9_-]{8,}\b", "<redacted-bearer>", out)
    out = re.sub(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}", "Bearer <redacted-bearer>", out)
    return out


def append_mcp_http_audit(
    repo_root: Path | str,
    *,
    token_fingerprint: str,
    profile: str,
    method: str,
    tool_name: str | None = None,
    status_code: int,
    latency_ms: float,
    decision: str = "",
    raw_secret_to_scrub: str = "",
) -> Path:
    """Append one JSONL audit event to ``0o600`` ``.eos-local/mcp_http_audit.jsonl``."""
    audit_path = _assert_safe_eos_local_file(repo_root, "mcp_http_audit.jsonl", create_dir=True)
    record = {
        "timestamp": _utc_now_iso(),
        "token_fingerprint": _sanitize_fingerprint_for_audit(token_fingerprint),
        "profile": _scrub_secret_text(str(profile or ""), raw_secret_to_scrub)[:64],
        "method": _scrub_secret_text(str(method or ""), raw_secret_to_scrub)[:128],
        "tool_name": _scrub_secret_text(str(tool_name or ""), raw_secret_to_scrub)[:128] if tool_name else "",
        "status_code": int(status_code),
        "latency_ms": round(max(0.0, float(latency_ms)), 3),
        "decision": _scrub_secret_text(str(decision or ""), raw_secret_to_scrub)[:64],
    }
    line = json.dumps(record, ensure_ascii=False) + "\n"
    line_bytes = line.encode("utf-8")

    lock = _audit_lock_for(audit_path)
    with lock:
        audit_path = _assert_safe_eos_local_file(repo_root, "mcp_http_audit.jsonl", create_dir=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(audit_path), flags, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise PermissionError(f"Audit log is not a regular file: {audit_path}")
            if os.name != "nt" and (stat.S_IMODE(st.st_mode) & 0o077):
                os.fchmod(fd, 0o600)
            written = 0
            while written < len(line_bytes):
                written += os.write(fd, line_bytes[written:])
        finally:
            os.close(fd)
    return audit_path


def _extract_bearer_from_header(auth_header: str) -> str:
    raw = str(auth_header or "").strip()
    if not raw:
        return ""
    parts = raw.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return ""
    return parts[1]


def _build_mcp_server_for_profile(
    repo_root: Path | str,
    *,
    profile: str,
    agent: str = "mcp-http",
) -> tuple[Any, bool]:
    """Instantiate ``eos_mcp.EosMcpServer``; applies read-only wrapper if ``owner_readonly`` isn't registered yet."""
    if profile not in VALID_MCP_HTTP_PROFILES:
        raise ValueError(
            f"Invalid MCP HTTP profile {profile!r}; expected one of {', '.join(VALID_MCP_HTTP_PROFILES)}"
        )
    if profile in eos_mcp.VALID_MCP_PROFILES:
        return (eos_mcp.EosMcpServer(repo_root, profile=profile, agent=agent), False)
    if profile == "owner_readonly":
        # Compatibility bridge until S3-02g registers `owner_readonly` in `eos_mcp.VALID_MCP_PROFILES`:
        # allow opt-in private local reads while strictly enforcing `tier == "read"` only.
        return (eos_mcp.EosMcpServer(repo_root, profile="cos", agent=agent), True)
    raise ValueError(f"Unsupported MCP profile {profile!r}")


def _handle_owner_readonly_compat(server: Any, payload: dict[str, Any]) -> dict[str, Any] | None:
    """Enforce strict read-only tool gate when bridging ``owner_readonly`` before S3-02g."""
    method = payload.get("method")
    req_id = payload.get("id")
    has_id = "id" in payload
    if method == "tools/list":
        resp = server.handle_message(payload)
        if isinstance(resp, dict) and isinstance(resp.get("result"), dict):
            tools = resp["result"].get("tools") or []
            filtered = []
            for tool in tools:
                if not isinstance(tool, dict):
                    continue
                tname = str(tool.get("name") or "")
                spec = eos_mcp.TOOL_REGISTRY.get(tname)
                if spec is not None and spec.tier == "read":
                    filtered.append(tool)
            resp["result"]["tools"] = filtered
        return resp

    if method == "tools/call":
        params = payload.get("params")
        if not isinstance(params, dict):
            return server.handle_message(payload)
        raw_name = params.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            return server.handle_message(payload)
        clean_name = raw_name.strip()
        if clean_name in eos_mcp.HUMAN_ONLY_ESCAPE_TOOLS:
            err_res = server._error_tool_result(  # noqa: SLF001
                "HumanOnlyEscapeDenied",
                f"Tool {clean_name!r} is a human_only_escape and is unconditionally denied across all MCP profiles (deny_human_only).",
                extra={
                    "tool": clean_name,
                    "tier": "human_only_escape",
                    "profile": "owner_readonly",
                    "gate_decision": "deny_human_only",
                },
            )
            return None if not has_id else {"jsonrpc": "2.0", "id": req_id, "result": err_res}
        spec = eos_mcp.TOOL_REGISTRY.get(clean_name)
        if spec is None:
            return server.handle_message(payload)
        if spec.tier != "read":
            err_res = server._error_tool_result(  # noqa: SLF001
                "ProfileDeniedError",
                f"Tool {clean_name!r} (tier={spec.tier}) is not permitted under MCP profile 'owner_readonly' (deny_profile).",
                extra={
                    "tool": clean_name,
                    "tier": spec.tier,
                    "profile": "owner_readonly",
                    "gate_decision": "deny_profile",
                },
            )
            return None if not has_id else {"jsonrpc": "2.0", "id": req_id, "result": err_res}

    return server.handle_message(payload)


def dispatch_mcp_jsonrpc(
    repo_root: Path | str,
    payload: dict[str, Any],
    *,
    profile: str = "readonly",
    agent: str = "mcp-http",
) -> dict[str, Any] | None:
    """Dispatch one parsed JSON-RPC 2.0 request to ``eos_mcp.EosMcpServer``."""
    server, owner_ro_compat = _build_mcp_server_for_profile(
        repo_root, profile=profile, agent=agent
    )
    if owner_ro_compat:
        return _handle_owner_readonly_compat(server, payload)
    return server.handle_message(payload)


def _invoke_handler_fn(
    handler_fn: Callable[..., Any] | None,
    repo_root: Path | str,
    payload: dict[str, Any],
    *,
    profile: str,
    agent: str,
) -> dict[str, Any] | None:
    if handler_fn is None:
        return dispatch_mcp_jsonrpc(repo_root, payload, profile=profile, agent=agent)
    try:
        sig = inspect.signature(handler_fn)
        params = sig.parameters
        if "profile" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            return handler_fn(payload, profile=profile)
        positional = [
            p
            for p in params.values()
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        if len(positional) >= 2:
            return handler_fn(payload, profile)
        return handler_fn(payload)
    except (TypeError, ValueError):
        return handler_fn(payload)


def _json_response_result(
    *,
    status_code: int,
    body: dict[str, Any] | None,
    decision: str,
    token_fingerprint: str,
    profile: str,
    method: str,
    tool_name: str,
    latency_ms: float,
    extra_headers: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    headers: dict[str, str] = {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
    }
    if extra_headers:
        headers.update(extra_headers)
    if body is None:
        raw_bytes = b""
    else:
        headers["Content-Type"] = "application/json; charset=utf-8"
        raw_bytes = json.dumps(body, ensure_ascii=False, default=str).encode("utf-8")
    return {
        "ok": status_code in (200, 202),
        "status_code": status_code,
        "headers": headers,
        "body": body,
        "body_bytes": raw_bytes,
        "decision": decision,
        "token_fingerprint": token_fingerprint,
        "profile": profile,
        "method": method,
        "tool_name": tool_name,
        "latency_ms": latency_ms,
    }


def _safe_audit_log(
    repo_root: Path | str,
    *,
    audit: bool,
    token_fingerprint: str,
    profile: str,
    method: str,
    tool_name: str,
    status_code: int,
    latency_ms: float,
    decision: str,
    raw_secret_to_scrub: str,
) -> None:
    if not audit:
        return
    try:
        append_mcp_http_audit(
            repo_root,
            token_fingerprint=token_fingerprint,
            profile=profile,
            method=method,
            tool_name=tool_name,
            status_code=status_code,
            latency_ms=latency_ms,
            decision=decision,
            raw_secret_to_scrub=raw_secret_to_scrub,
        )
    except (PermissionError, OSError, ValueError):
        pass


def process_mcp_http_request(
    repo_root: Path | str,
    *,
    host: str = "127.0.0.1",
    host_header: str | None = None,
    auth_header: str = "",
    body_bytes: bytes = b"",
    profile: str = "readonly",
    rate_limiter: McpHttpRateLimiter | None = None,
    handler_fn: Callable[..., Any] | None = None,
    allowed_hosts: Sequence[str] | None = None,
    agent: str = "mcp-http",
    audit: bool = True,
) -> dict[str, Any]:
    """Process one Streamable-HTTP ``POST /mcp`` request deterministically (socket-free testable).

    Enforces loopback host binding, optional HTTP ``Host`` header allowlist,
    ``0o600`` token-store hygiene, constant-time bearer verification, per-token
    rolling-window rate limiting, profile validity, and JSON-RPC method allowlisting.
    """
    t0 = time.monotonic()
    raw_bearer = _extract_bearer_from_header(auth_header)
    bind_ok = is_loopback_bind_host(host)
    header_ok = True if host_header is None else is_allowed_http_host_header(host_header, allowed_hosts=allowed_hosts)
    is_loopback_ok = bind_ok and header_ok

    if not is_loopback_ok:
        decision = evaluate_mcp_http_auth_gate(False, False, False, False, False, False)
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint="anonymous",
            profile=profile,
            method="http:POST",
            tool_name="",
            status_code=403,
            latency_ms=latency_ms,
            decision=decision,
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=403,
            body={"error": decision, "message": "Non-loopback bind or Host header refused."},
            decision=decision,
            token_fingerprint="",
            profile=profile,
            method="http:POST",
            tool_name="",
            latency_ms=latency_ms,
        )

    bearer_info = verify_mcp_http_bearer(repo_root, raw_bearer, expected_profile=profile)
    token_store_ok = bool(bearer_info.get("token_store_valid_0600"))
    bearer_matched = bool(bearer_info.get("matched"))
    fp = str(bearer_info.get("fingerprint") or "")
    profile_ok = bool(bearer_info.get("profile_valid")) and (profile in VALID_MCP_HTTP_PROFILES)

    if not token_store_ok or not bearer_matched:
        decision = evaluate_mcp_http_auth_gate(True, token_store_ok, bearer_matched, True, profile_ok, True)
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp or "anonymous",
            profile=profile,
            method="http:POST",
            tool_name="",
            status_code=401,
            latency_ms=latency_ms,
            decision=decision,
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=401,
            body={"error": decision, "message": "Unauthorized: valid 0o600 MCP bearer token required."},
            decision=decision,
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            latency_ms=latency_ms,
            extra_headers={"WWW-Authenticate": 'Bearer realm="eos-mcp"'},
        )

    rate_ok = True
    retry_after = 0
    if rate_limiter is not None:
        rate_ok, _rem, retry_after = rate_limiter.consume(fp or "default")

    if not rate_ok:
        decision = evaluate_mcp_http_auth_gate(True, True, True, False, profile_ok, True)
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            status_code=429,
            latency_ms=latency_ms,
            decision=decision,
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=429,
            body={"error": decision, "message": "Rate limit exceeded.", "retry_after_seconds": retry_after},
            decision=decision,
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            latency_ms=latency_ms,
            extra_headers={"Retry-After": str(max(1, int(retry_after)))},
        )

    if not profile_ok:
        decision = evaluate_mcp_http_auth_gate(True, True, True, True, False, True)
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            status_code=403,
            latency_ms=latency_ms,
            decision=decision,
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=403,
            body={"error": decision, "message": f"Invalid or mismatched MCP profile {profile!r}."},
            decision=decision,
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            latency_ms=latency_ms,
        )

    if len(body_bytes) > MAX_MCP_HTTP_BODY_BYTES:
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            status_code=413,
            latency_ms=latency_ms,
            decision="deny_payload_too_large",
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=413,
            body={
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": f"Request body exceeds {MAX_MCP_HTTP_BODY_BYTES} bytes."},
            },
            decision="deny_payload_too_large",
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            latency_ms=latency_ms,
        )

    try:
        text = body_bytes.decode("utf-8")
        parsed = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method="parse_error",
            tool_name="",
            status_code=400,
            latency_ms=latency_ms,
            decision="deny_parse_error",
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=400,
            body={"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}},
            decision="deny_parse_error",
            token_fingerprint=fp,
            profile=profile,
            method="parse_error",
            tool_name="",
            latency_ms=latency_ms,
        )

    if not isinstance(parsed, dict):
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method="invalid_request",
            tool_name="",
            status_code=400,
            latency_ms=latency_ms,
            decision="deny_invalid_jsonrpc",
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=400,
            body={"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 Request object."}},
            decision="deny_invalid_jsonrpc",
            token_fingerprint=fp,
            profile=profile,
            method="invalid_request",
            tool_name="",
            latency_ms=latency_ms,
        )

    rpc_method = str(parsed.get("method") or "")
    has_id = "id" in parsed
    req_id = parsed.get("id")
    params = parsed.get("params")
    tool_name = str(params.get("name") or "") if rpc_method == "tools/call" and isinstance(params, dict) else ""

    method_allowed = (
        rpc_method in ALLOWED_MCP_HTTP_JSONRPC_METHODS
        or (not has_id and rpc_method.startswith("notifications/"))
    )
    decision = evaluate_mcp_http_auth_gate(True, True, True, True, True, method_allowed)
    if decision != "allow_mcp_http":
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method=rpc_method or "missing_method",
            tool_name=tool_name,
            status_code=405,
            latency_ms=latency_ms,
            decision=decision,
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=405,
            body={
                "jsonrpc": "2.0",
                "id": req_id if has_id else None,
                "error": {"code": -32601, "message": f"Method not allowed: {rpc_method!r}"},
            },
            decision=decision,
            token_fingerprint=fp,
            profile=profile,
            method=rpc_method or "missing_method",
            tool_name=tool_name,
            latency_ms=latency_ms,
        )

    try:
        rpc_resp = _invoke_handler_fn(
            handler_fn,
            repo_root,
            parsed,
            profile=profile,
            agent=agent,
        )
    except Exception as exc:  # noqa: BLE001
        latency_ms = (time.monotonic() - t0) * 1000.0
        safe_msg = _scrub_secret_text(str(exc), raw_bearer)
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method=rpc_method,
            tool_name=tool_name,
            status_code=500,
            latency_ms=latency_ms,
            decision="internal_error",
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=500,
            body={
                "jsonrpc": "2.0",
                "id": req_id if has_id else None,
                "error": {"code": -32603, "message": f"Internal error: {safe_msg}"},
            },
            decision="internal_error",
            token_fingerprint=fp,
            profile=profile,
            method=rpc_method,
            tool_name=tool_name,
            latency_ms=latency_ms,
        )

    status_code = 202 if rpc_resp is None else 200
    latency_ms = (time.monotonic() - t0) * 1000.0
    _safe_audit_log(
        repo_root,
        audit=audit,
        token_fingerprint=fp,
        profile=profile,
        method=rpc_method,
        tool_name=tool_name,
        status_code=status_code,
        latency_ms=latency_ms,
        decision=decision,
        raw_secret_to_scrub=raw_bearer,
    )
    return _json_response_result(
        status_code=status_code,
        body=rpc_resp,
        decision=decision,
        token_fingerprint=fp,
        profile=profile,
        method=rpc_method,
        tool_name=tool_name,
        latency_ms=latency_ms,
    )


class _LoopbackMcpThreadingHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_mcp_http_server(
    repo_root: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    profile: str = "readonly",
    handler_fn: Callable[..., Any] | None = None,
    rate_limit_per_min: int = DEFAULT_RATE_LIMIT_PER_MIN,
    allowed_hosts: Sequence[str] | None = None,
    agent: str = "mcp-http",
) -> http.server.ThreadingHTTPServer:
    """Create a hardened loopback-only ``ThreadingHTTPServer`` serving Streamable-HTTP MCP."""
    if not is_loopback_bind_host(host):
        raise ValueError(
            f"Refusing non-loopback MCP HTTP bind host {host!r}; only 127.0.0.1, ::1, or localhost is permitted."
        )
    if profile not in VALID_MCP_HTTP_PROFILES:
        raise ValueError(
            f"Invalid MCP HTTP profile {profile!r}; expected one of {', '.join(VALID_MCP_HTTP_PROFILES)}"
        )

    resolved_root = Path(repo_root).expanduser().resolve()
    limiter = McpHttpRateLimiter(max_requests=int(rate_limit_per_min), window_seconds=60.0)
    extra_hosts = tuple(str(h).strip() for h in (allowed_hosts or ()) if str(h).strip())

    class _McpHttpHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self) -> None:
            self.timeout = 15.0
            super().setup()

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Never emit request headers or potential credentials to stderr.
            return

        def _send_bytes(
            self,
            status_code: int,
            raw_bytes: bytes,
            headers: Mapping[str, str],
            *,
            head_only: bool = False,
        ) -> None:
            self.send_response(int(status_code))
            for k, v in headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(raw_bytes)))
            self.send_header("Connection", "close")
            self.end_headers()
            if not head_only and raw_bytes:
                self.wfile.write(raw_bytes)

        def _send_json_simple(
            self,
            status_code: int,
            payload: dict[str, Any],
            *,
            head_only: bool = False,
            extra: Mapping[str, str] | None = None,
        ) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            hdrs = {
                "Content-Type": "application/json; charset=utf-8",
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
            }
            if extra:
                hdrs.update(extra)
            self._send_bytes(status_code, raw, hdrs, head_only=head_only)

        def do_GET(self) -> None:
            self._handle_get_or_head(head_only=False)

        def do_HEAD(self) -> None:
            self._handle_get_or_head(head_only=True)

        def _handle_get_or_head(self, *, head_only: bool) -> None:
            host_hdr = self.headers.get("Host") or ""
            if not is_allowed_http_host_header(host_hdr, allowed_hosts=extra_hosts):
                self._send_json_simple(
                    403,
                    {"error": "deny_non_loopback_bind", "message": "Non-loopback Host header refused."},
                    head_only=head_only,
                )
                return
            req_path = urllib.parse.urlsplit(self.path or "/").path or "/"
            if req_path == "/health":
                tok_path = resolved_root / ".eos-local" / "mcp_http_tokens.json"
                store_ok = False
                if tok_path.exists() and not tok_path.is_symlink():
                    store_ok, _parsed, _reason = _read_0600_json_nofollow(tok_path)
                self._send_json_simple(
                    200,
                    {
                        "ok": True,
                        "service": "eos-mcp-http",
                        "version": EOS_VERSION,
                        "transport": "streamable-http",
                        "profile": profile,
                        "host": host,
                        "token_store_valid": bool(store_ok),
                    },
                    head_only=head_only,
                )
                return
            if req_path == "/mcp":
                self._send_json_simple(
                    405,
                    {"error": "method_not_allowed", "message": "Use POST /mcp for JSON-RPC requests."},
                    head_only=head_only,
                    extra={"Allow": "POST"},
                )
                return
            self._send_json_simple(404, {"error": "not_found"}, head_only=head_only)

        def do_POST(self) -> None:
            req_path = urllib.parse.urlsplit(self.path or "/").path or "/"
            if req_path != "/mcp":
                self._send_json_simple(404, {"error": "not_found"})
                return

            raw_len = (self.headers.get("Content-Length") or "").strip()
            if not raw_len or not raw_len.isdigit():
                self._send_json_simple(
                    411 if not raw_len else 400,
                    {"error": "invalid_content_length", "message": "Valid Content-Length header required."},
                )
                return
            content_length = int(raw_len)
            if content_length > MAX_MCP_HTTP_BODY_BYTES:
                self._send_json_simple(
                    413,
                    {"error": "payload_too_large", "message": f"Body exceeds {MAX_MCP_HTTP_BODY_BYTES} bytes."},
                )
                return

            body_bytes = self.rfile.read(content_length) if content_length > 0 else b""
            host_hdr = self.headers.get("Host") or ""
            auth_hdr = self.headers.get("Authorization") or ""
            res = process_mcp_http_request(
                resolved_root,
                host=host,
                host_header=host_hdr,
                auth_header=auth_hdr,
                body_bytes=body_bytes,
                profile=profile,
                rate_limiter=limiter,
                handler_fn=handler_fn,
                allowed_hosts=extra_hosts,
                agent=agent,
                audit=True,
            )
            self._send_bytes(res["status_code"], res["body_bytes"], res["headers"])

        def do_PUT(self) -> None:
            self._send_json_simple(405, {"error": "method_not_allowed"}, extra={"Allow": "POST, GET"})

        def do_DELETE(self) -> None:
            self._send_json_simple(405, {"error": "method_not_allowed"}, extra={"Allow": "POST, GET"})

        def do_PATCH(self) -> None:
            self._send_json_simple(405, {"error": "method_not_allowed"}, extra={"Allow": "POST, GET"})

    server_cls = _LoopbackMcpThreadingHTTPServer
    bind_addr: tuple[Any, ...] = (host, int(port))
    if hasattr(http.server, "_get_best_family"):
        try:
            family, sockaddr = http.server._get_best_family(host, int(port))  # noqa: SLF001

            class _FamilyLoopbackMcpServer(_LoopbackMcpThreadingHTTPServer):
                address_family = family

            server_cls = _FamilyLoopbackMcpServer
            bind_addr = sockaddr
        except OSError:
            pass

    server = server_cls(bind_addr, _McpHttpHandler)
    server.eos_mcp_http_repo_root = resolved_root  # type: ignore[attr-defined]
    server.eos_mcp_http_profile = profile  # type: ignore[attr-defined]
    server.eos_mcp_http_rate_limiter = limiter  # type: ignore[attr-defined]
    return server


def serve_mcp_http(
    repo_root: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 8766,
    profile: str = "readonly",
    rate_limit_per_min: int = DEFAULT_RATE_LIMIT_PER_MIN,
    allowed_hosts: Sequence[str] | None = None,
    agent: str = "mcp-http",
) -> int:
    """Start the blocking loopback Streamable-HTTP MCP server until interrupted."""
    server = create_mcp_http_server(
        repo_root,
        host=host,
        port=port,
        profile=profile,
        rate_limit_per_min=rate_limit_per_min,
        allowed_hosts=allowed_hosts,
        agent=agent,
    )
    actual_host, actual_port = server.server_address[:2]
    fmt_host = f"[{actual_host}]" if ":" in str(actual_host) else str(actual_host)
    print(f"EOS MCP Streamable-HTTP ({profile}) listening strictly on http://{fmt_host}:{actual_port}/mcp")
    print("Health endpoint: /health | Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping EOS MCP Streamable-HTTP server.")
    finally:
        server.server_close()
    return 0


__all__ = [
    "ALLOWED_MCP_HTTP_JSONRPC_METHODS",
    "DEFAULT_RATE_LIMIT_PER_MIN",
    "LOOPBACK_BIND_HOSTS",
    "MAX_MCP_HTTP_BODY_BYTES",
    "MCP_HTTP_AUDIT_REL_PATH",
    "MCP_HTTP_AUTH_GATE_DECISIONS",
    "MCP_HTTP_TOKENS_REL_PATH",
    "McpHttpRateLimiter",
    "VALID_MCP_HTTP_AUTH_DECISIONS",
    "VALID_MCP_HTTP_PROFILES",
    "append_mcp_http_audit",
    "create_mcp_http_server",
    "dispatch_mcp_jsonrpc",
    "ensure_mcp_http_token",
    "evaluate_mcp_http_auth_gate",
    "is_allowed_http_host_header",
    "is_loopback_bind_host",
    "process_mcp_http_request",
    "serve_mcp_http",
    "verify_mcp_http_bearer",
]
