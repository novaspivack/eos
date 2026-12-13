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
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_mcp
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_mcp

try:
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    from .cns_version import CNS_VERSION


VALID_MCP_HTTP_PROFILES: tuple[str, ...] = (
    "core",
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
MCP_HTTP_PROTOCOL_VERSIONS: tuple[str, ...] = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_MCP_HTTP_PROTOCOL_VERSION: str = "2025-06-18"
MAX_MCP_HTTP_BODY_BYTES: int = 4 * 1024 * 1024
MAX_MCP_HTTP_BATCH_SIZE: int = 64
DEFAULT_RATE_LIMIT_PER_MIN: int = 60
DEFAULT_AUDIT_MAX_BYTES: int = 5 * 1024 * 1024
DEFAULT_AUDIT_BACKUPS: int = 3
DEFAULT_HTTP_REQUEST_TIMEOUT_SECONDS: float = 15.0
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

    Exported into Lean 4 (``CnsFormal/McpHttpAuthGateMatrix.lean``) by
    ``scripts/export_cns_tables_to_lean.py``.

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

    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        try:
            if os.path.islink(str(cand)) or cand.is_symlink():
                raise PermissionError(f"Refusing symlinked {cand_name} directory: {cand}")
        except OSError as exc:
            raise PermissionError(f"Unable to inspect {cand_name} directory: {exc}") from exc

    cns_local = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")

    if not cns_local.exists():
        if not create_dir:
            return cns_local / filename
        cns_local.mkdir(mode=0o700, parents=True, exist_ok=True)
    elif not cns_local.is_dir():
        raise PermissionError(f"Expected directory at {cns_local}")

    target = cns_local / filename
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

        raw_token = f"cns_mcp_{secrets.token_urlsafe(32)}"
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


def rotate_bearer_token(
    repo_root: Path | str,
    *,
    label: str = "default",
    profile: str | None = None,
) -> dict[str, Any]:
    """Rotate a bearer token in ``0o600`` ``.eos-local/mcp_http_tokens.json``, preserving existing profile if omitted."""
    clean_label = _validate_label(label)
    token_path = _assert_safe_eos_local_file(repo_root, "mcp_http_tokens.json", create_dir=True)
    eff_profile = profile
    if eff_profile is None and token_path.exists():
        lock = _token_store_lock_for(token_path)
        with lock:
            ok, parsed, reason = _read_0600_json_nofollow(token_path)
            if not ok or parsed is None:
                raise PermissionError(f"Refusing invalid/insecure MCP HTTP token store ({reason}): {token_path}")
            rec = (parsed.get("tokens") or {}).get(clean_label)
            if isinstance(rec, dict) and rec.get("profile") in VALID_MCP_HTTP_PROFILES:
                eff_profile = str(rec["profile"])
    return ensure_mcp_http_token(
        repo_root,
        label=clean_label,
        profile=eff_profile or "readonly",
        rotate=True,
    )


def revoke_mcp_http_token(
    repo_root: Path | str,
    *,
    label: str = "default",
) -> dict[str, Any]:
    """Revoke a named bearer token entry in ``0o600`` ``.eos-local/mcp_http_tokens.json``."""
    clean_label = _validate_label(label)
    token_path = _assert_safe_eos_local_file(repo_root, "mcp_http_tokens.json", create_dir=False)
    if not token_path.exists():
        return {"ok": False, "revoked": False, "label": clean_label, "reason": "token_store_missing"}
    lock = _token_store_lock_for(token_path)
    with lock:
        ok, parsed, reason = _read_0600_json_nofollow(token_path)
        if not ok or parsed is None:
            raise PermissionError(f"Refusing invalid/insecure MCP HTTP token store ({reason}): {token_path}")
        tokens_map = dict(parsed.get("tokens") or {})
        existing = tokens_map.get(clean_label)
        if not isinstance(existing, dict):
            return {"ok": False, "revoked": False, "label": clean_label, "reason": "label_not_found"}
        updated = dict(existing)
        updated["revoked"] = True
        updated["revoked_at"] = _utc_now_iso()
        tokens_map[clean_label] = updated
        payload = {
            "schema_version": int(parsed.get("schema_version") or 1),
            "updated_at": _utc_now_iso(),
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
            "revoked": True,
            "label": clean_label,
            "fingerprint": str(updated.get("fingerprint") or ""),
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

    lock = _token_store_lock_for(token_path)
    with lock:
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

    def consume(self, token_key: str, *, cost: int = 1) -> tuple[bool, int, int]:
        """Attempt to consume ``cost`` request slots atomically for ``token_key``.

        Returns ``(allowed, remaining, retry_after_seconds)``.
        """
        key = str(token_key or "anonymous")
        req_cost = max(1, int(cost))
        if self.max_requests <= 0 or req_cost > self.max_requests:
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
            if len(dq) + req_cost > self.max_requests:
                oldest = dq[0] if dq else now
                wait_s = max(1, int(math.ceil((oldest + self.window_seconds) - now)))
                return (False, max(0, self.max_requests - len(dq)), wait_s)
            for _ in range(req_cost):
                dq.append(now)
            remaining = max(0, self.max_requests - len(dq))
            if len(self._buckets) > 1024:
                stale = [k for k, q in self._buckets.items() if not q or q[-1] <= cutoff]
                for k in stale:
                    if k != key:
                        del self._buckets[k]
                if len(self._buckets) > 1024:
                    # Evict oldest-active keys first to keep memory bounded under cardinality floods
                    evict_order = sorted(
                        (k for k in self._buckets if k != key),
                        key=lambda k: self._buckets[k][-1] if self._buckets[k] else 0.0,
                    )
                    for k in evict_order[: len(self._buckets) - 1024]:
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
    out = re.sub(r"(?i)\b(?:bearer|token|basic)\s+[A-Za-z0-9._~+/=-]{8,}", "Bearer <redacted-bearer>", out)
    out = re.sub(r"\bsk-[A-Za-z0-9_-]{12,}\b", "<redacted-key>", out)
    out = re.sub(r"\bre_[A-Za-z0-9_]{12,}\b", "<redacted-key>", out)
    out = re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})\b", "<redacted-gh-token>", out)
    out = re.sub(r"\bAIza[0-9A-Za-z_-]{20,}\b", "<redacted-google-key>", out)
    out = re.sub(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b", "<redacted-slack-token>", out)
    out = re.sub(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b", "<redacted-jwt>", out)
    return out


def _rotate_audit_file_unlocked(
    audit_path: Path,
    *,
    max_bytes: int,
    max_backups: int,
) -> None:
    """Rotate ``mcp_http_audit.jsonl`` safely when it reaches ``max_bytes`` (preserving ``0o600``)."""
    if max_bytes <= 0 or max_backups <= 0 or not audit_path.exists():
        return
    if audit_path.is_symlink():
        raise PermissionError(f"Refusing symlinked audit log: {audit_path}")
    try:
        size = audit_path.stat().st_size
    except OSError:
        return
    if size < max_bytes:
        return

    for idx in range(max_backups, 0, -1):
        src = audit_path if idx == 1 else audit_path.with_name(f"{audit_path.name}.{idx - 1}")
        dst = audit_path.with_name(f"{audit_path.name}.{idx}")
        if src.is_symlink() or dst.is_symlink():
            raise PermissionError(f"Refusing symlinked rotated audit file: {src} -> {dst}")
        if src.is_file():
            os.replace(src, dst)
            if os.name != "nt":
                try:
                    os.chmod(dst, 0o600)
                except OSError:
                    pass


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
    max_bytes: int = DEFAULT_AUDIT_MAX_BYTES,
    max_backups: int = DEFAULT_AUDIT_BACKUPS,
) -> Path:
    """Append one JSONL audit event to ``0o600`` ``.eos-local/mcp_http_audit.jsonl`` with automatic rotation."""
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
        _rotate_audit_file_unlocked(audit_path, max_bytes=int(max_bytes), max_backups=int(max_backups))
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


class McpHttpSessionStore:
    """Thread-safe bounded store mapping ``Mcp-Session-Id`` to token fingerprint, profile & protocol version."""

    def __init__(
        self,
        *,
        max_sessions: int = 256,
        ttl_seconds: float = 86400.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.max_sessions = max(1, int(max_sessions))
        self.ttl_seconds = max(60.0, float(ttl_seconds))
        self._clock = clock if clock is not None else time.monotonic
        self._lock = threading.Lock()
        self._sessions: dict[str, dict[str, Any]] = {}

    def create(
        self,
        *,
        token_fingerprint: str,
        profile: str,
        protocol_version: str = DEFAULT_MCP_HTTP_PROTOCOL_VERSION,
    ) -> str:
        sid = secrets.token_urlsafe(24)
        now = float(self._clock())
        with self._lock:
            self._prune_unlocked(now)
            if len(self._sessions) >= self.max_sessions:
                oldest_sid = min(self._sessions, key=lambda k: self._sessions[k]["last_seen"])
                self._sessions.pop(oldest_sid, None)
            self._sessions[sid] = {
                "session_id": sid,
                "token_fingerprint": str(token_fingerprint or "anonymous"),
                "profile": str(profile),
                "protocol_version": str(protocol_version),
                "created_at": now,
                "last_seen": now,
            }
        return sid

    def validate(
        self,
        session_id: str,
        *,
        token_fingerprint: str,
        profile: str,
    ) -> tuple[str, dict[str, Any] | None]:
        """Return ``(status, record)`` where status is ``ok``, ``missing``, ``forbidden``, or ``invalid``."""
        clean_sid = str(session_id or "").strip()
        if not clean_sid or len(clean_sid) > 128 or any(ch.isspace() for ch in clean_sid):
            return ("invalid", None)
        now = float(self._clock())
        with self._lock:
            self._prune_unlocked(now)
            rec = self._sessions.get(clean_sid)
            if rec is None:
                return ("missing", None)
            if rec["token_fingerprint"] != str(token_fingerprint or "anonymous") or rec["profile"] != str(profile):
                return ("forbidden", None)
            rec["last_seen"] = now
            return ("ok", dict(rec))

    def delete(
        self,
        session_id: str,
        *,
        token_fingerprint: str,
        profile: str,
    ) -> str:
        status, _rec = self.validate(session_id, token_fingerprint=token_fingerprint, profile=profile)
        if status != "ok":
            return status
        with self._lock:
            self._sessions.pop(str(session_id).strip(), None)
        return "deleted"

    def _prune_unlocked(self, now: float) -> None:
        cutoff = now - self.ttl_seconds
        expired = [k for k, v in self._sessions.items() if v["last_seen"] <= cutoff]
        for k in expired:
            del self._sessions[k]


def _build_mcp_server_for_profile(
    repo_root: Path | str,
    *,
    profile: str,
    agent: str = "mcp-http",
    caller_identity: str | None = None,
    caller_label: str | None = None,
) -> Any:
    """Instantiate ``cns_mcp.EosMcpServer`` directly for any validated MCP HTTP profile."""
    if profile not in VALID_MCP_HTTP_PROFILES:
        raise ValueError(
            f"Invalid MCP HTTP profile {profile!r}; expected one of {', '.join(VALID_MCP_HTTP_PROFILES)}"
        )
    if profile not in cns_mcp.VALID_MCP_PROFILES:
        raise ValueError(f"Unsupported MCP profile {profile!r}")
    return cns_mcp.EosMcpServer(
        repo_root,
        profile=profile,
        agent=agent,
        caller_identity=caller_identity,
        caller_label=caller_label,
    )


def _negotiate_initialize_protocol(
    req_payload: Mapping[str, Any],
    resp_payload: dict[str, Any] | None,
    *,
    header_protocol_version: str | None = None,
) -> tuple[dict[str, Any] | None, str]:
    params = req_payload.get("params") if isinstance(req_payload.get("params"), Mapping) else {}
    req_ver = str((params or {}).get("protocolVersion") or header_protocol_version or "").strip()
    negotiated = req_ver if req_ver in MCP_HTTP_PROTOCOL_VERSIONS else DEFAULT_MCP_HTTP_PROTOCOL_VERSION
    if isinstance(resp_payload, dict) and isinstance(resp_payload.get("result"), dict):
        resp_payload["result"]["protocolVersion"] = negotiated
    return resp_payload, negotiated


def dispatch_mcp_jsonrpc(
    repo_root: Path | str,
    payload: dict[str, Any],
    *,
    profile: str = "readonly",
    agent: str = "mcp-http",
    protocol_version_hint: str | None = None,
    caller_identity: str | None = None,
    caller_label: str | None = None,
) -> dict[str, Any] | None:
    """Dispatch one parsed JSON-RPC 2.0 request to ``cns_mcp.EosMcpServer``."""
    server = _build_mcp_server_for_profile(
        repo_root,
        profile=profile,
        agent=agent,
        caller_identity=caller_identity,
        caller_label=caller_label,
    )
    resp = server.handle_message(payload)
    if str(payload.get("method") or "") == "initialize":
        resp, _ver = _negotiate_initialize_protocol(
            payload,
            resp,
            header_protocol_version=protocol_version_hint,
        )
    return resp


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
    body: dict[str, Any] | list[dict[str, Any]] | None,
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


def _dispatch_single_rpc_item(
    repo_root: Path | str,
    item: Any,
    *,
    profile: str,
    agent: str,
    handler_fn: Callable[..., Any] | None,
    protocol_version_header: str | None,
    raw_bearer: str,
    caller_identity: str | None = None,
    caller_label: str | None = None,
) -> tuple[int, dict[str, Any] | None, str, str, str]:
    """Validate and dispatch one JSON-RPC 2.0 dict item, returning ``(http_status, resp_obj, rpc_method, tool_name, decision)``."""
    if not isinstance(item, dict):
        return (
            400,
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 Request object."}},
            "invalid_request",
            "",
            "deny_invalid_jsonrpc",
        )
    has_id = "id" in item
    req_id = item.get("id")
    if item.get("jsonrpc") != "2.0" or not isinstance(item.get("method"), str) or not str(item.get("method") or "").strip():
        return (
            400,
            {
                "jsonrpc": "2.0",
                "id": req_id if has_id else None,
                "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 Request: expected jsonrpc='2.0' and string method."},
            },
            str(item.get("method") or "invalid_request"),
            "",
            "deny_invalid_jsonrpc",
        )

    rpc_method = str(item.get("method") or "")
    params = item.get("params")
    tool_name = str(params.get("name") or "") if rpc_method == "tools/call" and isinstance(params, dict) else ""

    method_allowed = (
        rpc_method in ALLOWED_MCP_HTTP_JSONRPC_METHODS
        or (not has_id and rpc_method.startswith("notifications/"))
    )
    decision = evaluate_mcp_http_auth_gate(True, True, True, True, True, method_allowed)
    if decision != "allow_mcp_http":
        return (
            405,
            {
                "jsonrpc": "2.0",
                "id": req_id if has_id else None,
                "error": {"code": -32601, "message": f"Method not allowed: {rpc_method!r}"},
            },
            rpc_method,
            tool_name,
            decision,
        )

    try:
        if handler_fn is None:
            rpc_resp = dispatch_mcp_jsonrpc(
                repo_root,
                item,
                profile=profile,
                agent=agent,
                protocol_version_hint=protocol_version_header,
                caller_identity=caller_identity,
                caller_label=caller_label,
            )
        else:
            rpc_resp = _invoke_handler_fn(
                handler_fn,
                repo_root,
                item,
                profile=profile,
                agent=agent,
            )
            if rpc_method == "initialize" and isinstance(rpc_resp, dict):
                rpc_resp, _ = _negotiate_initialize_protocol(
                    item,
                    rpc_resp,
                    header_protocol_version=protocol_version_header,
                )
    except Exception as exc:  # noqa: BLE001
        safe_msg = _scrub_secret_text(str(exc), raw_bearer)
        return (
            500,
            {
                "jsonrpc": "2.0",
                "id": req_id if has_id else None,
                "error": {"code": -32603, "message": f"Internal error: {safe_msg}"},
            },
            rpc_method,
            tool_name,
            "internal_error",
        )

    return (202 if rpc_resp is None else 200, rpc_resp, rpc_method, tool_name, decision)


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
    session_store: McpHttpSessionStore | None = None,
    session_id_header: str | None = None,
    protocol_version_header: str | None = None,
) -> dict[str, Any]:
    """Process one Streamable-HTTP ``POST /mcp`` request (single or JSON-RPC batch) deterministically."""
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
    token_label = str(bearer_info.get("label") or "").strip()
    caller_identity = f"mcp-token:{fp}" if fp else None
    caller_label = token_label or None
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
            extra_headers={"WWW-Authenticate": 'Bearer realm="cns-mcp"'},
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

    clean_proto_hdr = str(protocol_version_header or "").strip() or None
    if clean_proto_hdr is not None and clean_proto_hdr not in MCP_HTTP_PROTOCOL_VERSIONS:
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            status_code=400,
            latency_ms=latency_ms,
            decision="deny_unsupported_protocol_version",
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=400,
            body={
                "error": "unsupported_protocol_version",
                "message": f"Unsupported MCP-Protocol-Version {clean_proto_hdr!r}; supported: {', '.join(MCP_HTTP_PROTOCOL_VERSIONS)}",
            },
            decision="deny_unsupported_protocol_version",
            token_fingerprint=fp,
            profile=profile,
            method="http:POST",
            tool_name="",
            latency_ms=latency_ms,
        )

    clean_sid = str(session_id_header or "").strip() or None
    active_session_rec: dict[str, Any] | None = None
    if clean_sid is not None and session_store is not None:
        sid_status, sid_rec = session_store.validate(clean_sid, token_fingerprint=fp, profile=profile)
        if sid_status in ("missing", "invalid"):
            latency_ms = (time.monotonic() - t0) * 1000.0
            _safe_audit_log(
                repo_root,
                audit=audit,
                token_fingerprint=fp,
                profile=profile,
                method="http:POST",
                tool_name="",
                status_code=404 if sid_status == "missing" else 400,
                latency_ms=latency_ms,
                decision=f"deny_session_{sid_status}",
                raw_secret_to_scrub=raw_bearer,
            )
            return _json_response_result(
                status_code=404 if sid_status == "missing" else 400,
                body={"error": f"session_{sid_status}", "message": "Unknown or invalid Mcp-Session-Id."},
                decision=f"deny_session_{sid_status}",
                token_fingerprint=fp,
                profile=profile,
                method="http:POST",
                tool_name="",
                latency_ms=latency_ms,
            )
        if sid_status == "forbidden":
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
                decision="deny_session_forbidden",
                raw_secret_to_scrub=raw_bearer,
            )
            return _json_response_result(
                status_code=403,
                body={"error": "session_forbidden", "message": "Mcp-Session-Id belongs to a different token or profile."},
                decision="deny_session_forbidden",
                token_fingerprint=fp,
                profile=profile,
                method="http:POST",
                tool_name="",
                latency_ms=latency_ms,
            )
        active_session_rec = sid_rec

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

    if isinstance(parsed, list):
        if not parsed:
            latency_ms = (time.monotonic() - t0) * 1000.0
            _safe_audit_log(
                repo_root,
                audit=audit,
                token_fingerprint=fp,
                profile=profile,
                method="batch_empty",
                tool_name="",
                status_code=400,
                latency_ms=latency_ms,
                decision="deny_invalid_jsonrpc",
                raw_secret_to_scrub=raw_bearer,
            )
            return _json_response_result(
                status_code=400,
                body={"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "JSON-RPC 2.0 batch must not be empty."}},
                decision="deny_invalid_jsonrpc",
                token_fingerprint=fp,
                profile=profile,
                method="batch_empty",
                tool_name="",
                latency_ms=latency_ms,
            )
        if len(parsed) > MAX_MCP_HTTP_BATCH_SIZE:
            latency_ms = (time.monotonic() - t0) * 1000.0
            _safe_audit_log(
                repo_root,
                audit=audit,
                token_fingerprint=fp,
                profile=profile,
                method="batch_too_large",
                tool_name="",
                status_code=400,
                latency_ms=latency_ms,
                decision="deny_batch_too_large",
                raw_secret_to_scrub=raw_bearer,
            )
            return _json_response_result(
                status_code=400,
                body={
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": f"Batch size exceeds maximum of {MAX_MCP_HTTP_BATCH_SIZE} requests."},
                },
                decision="deny_batch_too_large",
                token_fingerprint=fp,
                profile=profile,
                method="batch_too_large",
                tool_name="",
                latency_ms=latency_ms,
            )

        if rate_limiter is not None:
            rate_ok, _rem, retry_after = rate_limiter.consume(fp or "default", cost=len(parsed))
            if not rate_ok:
                decision = evaluate_mcp_http_auth_gate(True, True, True, False, profile_ok, True)
                latency_ms = (time.monotonic() - t0) * 1000.0
                _safe_audit_log(
                    repo_root,
                    audit=audit,
                    token_fingerprint=fp,
                    profile=profile,
                    method="http:batch",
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
                    method="http:batch",
                    tool_name="",
                    latency_ms=latency_ms,
                    extra_headers={"Retry-After": str(max(1, int(retry_after)))},
                )

        batch_responses: list[dict[str, Any]] = []
        resp_headers: dict[str, str] = {}
        eff_proto = clean_proto_hdr or (active_session_rec["protocol_version"] if active_session_rec else DEFAULT_MCP_HTTP_PROTOCOL_VERSION)
        for sub_item in parsed:
            sub_status, sub_resp, sub_method, _sub_tool, _sub_dec = _dispatch_single_rpc_item(
                repo_root,
                sub_item,
                profile=profile,
                agent=agent,
                handler_fn=handler_fn,
                protocol_version_header=eff_proto,
                raw_bearer=raw_bearer,
                caller_identity=caller_identity,
                caller_label=caller_label,
            )
            if sub_method == "initialize" and sub_status == 200 and isinstance(sub_resp, dict):
                neg_ver = str(((sub_resp.get("result") or {}).get("protocolVersion")) or eff_proto)
                resp_headers["MCP-Protocol-Version"] = neg_ver
                if session_store is not None:
                    new_sid = session_store.create(token_fingerprint=fp, profile=profile, protocol_version=neg_ver)
                    resp_headers["Mcp-Session-Id"] = new_sid
            if sub_resp is not None:
                batch_responses.append(sub_resp)
        if clean_sid and "Mcp-Session-Id" not in resp_headers:
            resp_headers["Mcp-Session-Id"] = clean_sid
        if active_session_rec and "MCP-Protocol-Version" not in resp_headers:
            resp_headers["MCP-Protocol-Version"] = str(active_session_rec.get("protocol_version") or eff_proto)
        elif clean_proto_hdr and "MCP-Protocol-Version" not in resp_headers:
            resp_headers["MCP-Protocol-Version"] = clean_proto_hdr

        final_status = 202 if not batch_responses else 200
        latency_ms = (time.monotonic() - t0) * 1000.0
        _safe_audit_log(
            repo_root,
            audit=audit,
            token_fingerprint=fp,
            profile=profile,
            method=f"batch:{len(parsed)}",
            tool_name="",
            status_code=final_status,
            latency_ms=latency_ms,
            decision="allow_mcp_http",
            raw_secret_to_scrub=raw_bearer,
        )
        return _json_response_result(
            status_code=final_status,
            body=batch_responses if batch_responses else None,
            decision="allow_mcp_http",
            token_fingerprint=fp,
            profile=profile,
            method=f"batch:{len(parsed)}",
            tool_name="",
            latency_ms=latency_ms,
            extra_headers=resp_headers,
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

    rate_ok = True
    retry_after = 0
    if rate_limiter is not None:
        rate_ok, _rem, retry_after = rate_limiter.consume(fp or "default", cost=1)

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

    eff_proto = clean_proto_hdr or (active_session_rec["protocol_version"] if active_session_rec else DEFAULT_MCP_HTTP_PROTOCOL_VERSION)
    status_code, rpc_resp, rpc_method, tool_name, decision = _dispatch_single_rpc_item(
        repo_root,
        parsed,
        profile=profile,
        agent=agent,
        handler_fn=handler_fn,
        protocol_version_header=eff_proto,
        raw_bearer=raw_bearer,
        caller_identity=caller_identity,
        caller_label=caller_label,
    )
    resp_headers = {}
    if rpc_method == "initialize" and status_code == 200 and isinstance(rpc_resp, dict):
        neg_ver = str(((rpc_resp.get("result") or {}).get("protocolVersion")) or eff_proto)
        resp_headers["MCP-Protocol-Version"] = neg_ver
        if session_store is not None:
            resp_headers["Mcp-Session-Id"] = session_store.create(
                token_fingerprint=fp,
                profile=profile,
                protocol_version=neg_ver,
            )
    else:
        if clean_sid:
            resp_headers["Mcp-Session-Id"] = clean_sid
        if active_session_rec:
            resp_headers["MCP-Protocol-Version"] = str(active_session_rec.get("protocol_version") or eff_proto)
        elif clean_proto_hdr:
            resp_headers["MCP-Protocol-Version"] = clean_proto_hdr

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
        extra_headers=resp_headers,
    )


class _ChunkedPayloadTooLarge(ValueError):
    """Raised when a chunked HTTP request exceeds ``MAX_MCP_HTTP_BODY_BYTES``."""


class _ChunkedParseError(ValueError):
    """Raised when a chunked HTTP request is malformed."""


def _read_chunked_body(rfile: Any, *, max_bytes: int = MAX_MCP_HTTP_BODY_BYTES) -> bytes:
    """Safely read an HTTP/1.1 ``Transfer-Encoding: chunked`` request body with strict size limits."""
    chunks: list[bytes] = []
    total = 0
    while True:
        size_line = rfile.readline(4096)
        if not size_line:
            raise _ChunkedParseError("Unexpected EOF while reading chunk size line")
        if len(size_line) >= 4096 and not size_line.endswith(b"\n"):
            raise _ChunkedParseError("Chunk size line too long")
        raw_size_part = size_line.split(b";", 1)[0].strip()
        if not raw_size_part:
            raise _ChunkedParseError("Empty chunk size")
        try:
            chunk_size = int(raw_size_part, 16)
        except ValueError as exc:
            raise _ChunkedParseError(f"Invalid hex chunk size: {raw_size_part!r}") from exc
        if chunk_size < 0:
            raise _ChunkedParseError("Negative chunk size")
        if chunk_size == 0:
            for _ in range(64):
                trailer = rfile.readline(4096)
                if not trailer or trailer in (b"\r\n", b"\n"):
                    break
            break
        if total + chunk_size > max_bytes:
            raise _ChunkedPayloadTooLarge(f"Chunked body exceeds {max_bytes} bytes")
        data = rfile.read(chunk_size)
        if len(data) != chunk_size:
            raise _ChunkedParseError("Unexpected EOF inside chunk data")
        crlf = rfile.readline(4)
        if crlf not in (b"\r\n", b"\n"):
            raise _ChunkedParseError("Missing CRLF after chunk payload")
        chunks.append(data)
        total += chunk_size
    return b"".join(chunks)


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
    request_timeout_seconds: float = DEFAULT_HTTP_REQUEST_TIMEOUT_SECONDS,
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
    sessions = McpHttpSessionStore()
    extra_hosts = tuple(str(h).strip() for h in (allowed_hosts or ()) if str(h).strip())
    eff_timeout = max(1.0, float(request_timeout_seconds))

    class _McpHttpHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self) -> None:
            self.timeout = eff_timeout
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
            t0 = time.monotonic()
            host_hdr = self.headers.get("Host") or ""
            raw_bearer = _extract_bearer_from_header(self.headers.get("Authorization") or "")
            http_method = "http:HEAD" if head_only else "http:GET"
            if not is_allowed_http_host_header(host_hdr, allowed_hosts=extra_hosts):
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint="anonymous",
                    profile=profile,
                    method=http_method,
                    tool_name="",
                    status_code=403,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="deny_non_loopback_bind",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(
                    403,
                    {"error": "deny_non_loopback_bind", "message": "Non-loopback Host header refused."},
                    head_only=head_only,
                )
                return
            req_path = urllib.parse.urlsplit(self.path or "/").path or "/"
            if req_path == "/health":
                tok_path = _assert_safe_eos_local_file(resolved_root, "mcp_http_tokens.json", create_dir=False)
                store_ok = False
                if tok_path.exists() and not tok_path.is_symlink():
                    store_ok, _parsed, _reason = _read_0600_json_nofollow(tok_path)
                self._send_json_simple(
                    200,
                    {
                        "ok": True,
                        "service": "cns-mcp-http",
                        "version": CNS_VERSION,
                        "transport": "streamable-http",
                        "protocol_versions": list(MCP_HTTP_PROTOCOL_VERSIONS),
                        "profile": profile,
                        "host": host,
                        "token_store_valid": bool(store_ok),
                    },
                    head_only=head_only,
                )
                return
            if req_path == "/mcp":
                accept_hdr = str(self.headers.get("Accept") or "").lower()
                if not head_only and "text/event-stream" in accept_hdr:
                    b_info = verify_mcp_http_bearer(resolved_root, raw_bearer, expected_profile=profile)
                    fp = str(b_info.get("fingerprint") or "")
                    if not b_info.get("token_store_valid_0600") or not b_info.get("matched"):
                        _safe_audit_log(
                            resolved_root,
                            audit=True,
                            token_fingerprint=fp or "anonymous",
                            profile=profile,
                            method=http_method,
                            tool_name="",
                            status_code=401,
                            latency_ms=(time.monotonic() - t0) * 1000.0,
                            decision="deny_unauthorized_bearer",
                            raw_secret_to_scrub=raw_bearer,
                        )
                        self._send_json_simple(
                            401,
                            {"error": "deny_unauthorized_bearer", "message": "Unauthorized."},
                            extra={"WWW-Authenticate": 'Bearer realm="cns-mcp"'},
                        )
                        return
                    if not b_info.get("profile_valid"):
                        _safe_audit_log(
                            resolved_root,
                            audit=True,
                            token_fingerprint=fp or "anonymous",
                            profile=profile,
                            method=http_method,
                            tool_name="",
                            status_code=403,
                            latency_ms=(time.monotonic() - t0) * 1000.0,
                            decision="deny_invalid_profile",
                            raw_secret_to_scrub=raw_bearer,
                        )
                        self._send_json_simple(403, {"error": "deny_invalid_profile", "message": "Profile mismatch."})
                        return
                    rate_ok, _rem, retry_after = limiter.consume(fp or "default", cost=1)
                    if not rate_ok:
                        _safe_audit_log(
                            resolved_root,
                            audit=True,
                            token_fingerprint=fp or "anonymous",
                            profile=profile,
                            method=http_method,
                            tool_name="",
                            status_code=429,
                            latency_ms=(time.monotonic() - t0) * 1000.0,
                            decision="deny_rate_limited_429",
                            raw_secret_to_scrub=raw_bearer,
                        )
                        self._send_json_simple(
                            429,
                            {"error": "deny_rate_limited_429", "retry_after_seconds": retry_after},
                            extra={"Retry-After": str(max(1, int(retry_after)))},
                        )
                        return
                    sid_hdr = str(self.headers.get("Mcp-Session-Id") or "").strip() or None
                    if sid_hdr is not None:
                        st, _rec = sessions.validate(sid_hdr, token_fingerprint=fp, profile=profile)
                        if st != "ok":
                            _safe_audit_log(
                                resolved_root,
                                audit=True,
                                token_fingerprint=fp or "anonymous",
                                profile=profile,
                                method=http_method,
                                tool_name="",
                                status_code=404 if st == "missing" else 403,
                                latency_ms=(time.monotonic() - t0) * 1000.0,
                                decision=f"session_{st}",
                                raw_secret_to_scrub=raw_bearer,
                            )
                            self._send_json_simple(404 if st == "missing" else 403, {"error": f"session_{st}"})
                            return
                    sse_payload = "event: endpoint\ndata: /mcp\n\n: keepalive\n\n".encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("MCP-Protocol-Version", DEFAULT_MCP_HTTP_PROTOCOL_VERSION)
                    if sid_hdr:
                        self.send_header("Mcp-Session-Id", sid_hdr)
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(sse_payload)
                    _safe_audit_log(
                        resolved_root,
                        audit=True,
                        token_fingerprint=fp or "anonymous",
                        profile=profile,
                        method=http_method,
                        tool_name="",
                        status_code=200,
                        latency_ms=(time.monotonic() - t0) * 1000.0,
                        decision="allow_mcp_http_sse",
                        raw_secret_to_scrub=raw_bearer,
                    )
                    return

                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint="anonymous",
                    profile=profile,
                    method=http_method,
                    tool_name="",
                    status_code=405,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="method_not_allowed",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(
                    405,
                    {"error": "method_not_allowed", "message": "Use POST /mcp for JSON-RPC requests or GET /mcp with Accept: text/event-stream."},
                    head_only=head_only,
                    extra={"Allow": "POST, GET, DELETE"},
                )
                return
            self._send_json_simple(404, {"error": "not_found"}, head_only=head_only)

        def do_POST(self) -> None:
            t0 = time.monotonic()
            host_hdr = self.headers.get("Host") or ""
            auth_hdr = self.headers.get("Authorization") or ""
            raw_bearer = _extract_bearer_from_header(auth_hdr)
            if not is_loopback_bind_host(host) or not is_allowed_http_host_header(host_hdr, allowed_hosts=extra_hosts):
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint="anonymous",
                    profile=profile,
                    method="http:POST",
                    tool_name="",
                    status_code=403,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="deny_non_loopback_bind",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(
                    403,
                    {"error": "deny_non_loopback_bind", "message": "Non-loopback bind or Host header refused."},
                )
                return

            req_path = urllib.parse.urlsplit(self.path or "/").path or "/"
            if req_path != "/mcp":
                self._send_json_simple(404, {"error": "not_found"})
                return

            b_info = verify_mcp_http_bearer(resolved_root, raw_bearer, expected_profile=profile)
            fp = str(b_info.get("fingerprint") or "")
            if not b_info.get("token_store_valid_0600") or not b_info.get("matched"):
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:POST",
                    tool_name="",
                    status_code=401,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="deny_unauthorized_bearer",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(
                    401,
                    {"error": "deny_unauthorized_bearer", "message": "Unauthorized: valid 0o600 MCP bearer token required."},
                    extra={"WWW-Authenticate": 'Bearer realm="cns-mcp"'},
                )
                return
            if not b_info.get("profile_valid") or profile not in VALID_MCP_HTTP_PROFILES:
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:POST",
                    tool_name="",
                    status_code=403,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="deny_invalid_profile",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(
                    403,
                    {"error": "deny_invalid_profile", "message": "Token profile does not permit this MCP HTTP server profile."},
                )
                return

            te_hdr = str(self.headers.get("Transfer-Encoding") or "").lower()
            is_chunked = "chunked" in te_hdr
            try:
                if is_chunked:
                    body_bytes = _read_chunked_body(self.rfile, max_bytes=MAX_MCP_HTTP_BODY_BYTES)
                else:
                    raw_len = (self.headers.get("Content-Length") or "").strip()
                    if not raw_len:
                        self._send_json_simple(
                            411,
                            {"error": "invalid_content_length", "message": "Content-Length or Transfer-Encoding: chunked required."},
                        )
                        return
                    if not raw_len.isdigit():
                        self._send_json_simple(
                            400,
                            {"error": "invalid_content_length", "message": "Valid non-negative integer Content-Length required."},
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
            except _ChunkedPayloadTooLarge as exc:
                self._send_json_simple(413, {"error": "payload_too_large", "message": str(exc)})
                return
            except _ChunkedParseError as exc:
                self._send_json_simple(400, {"error": "invalid_chunked_encoding", "message": str(exc)})
                return
            except TimeoutError:
                self._send_json_simple(408, {"error": "request_timeout", "message": "Timed out reading request body."})
                return

            sid_hdr = self.headers.get("Mcp-Session-Id")
            proto_hdr = self.headers.get("MCP-Protocol-Version")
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
                session_store=sessions,
                session_id_header=sid_hdr,
                protocol_version_header=proto_hdr,
            )
            self._send_bytes(res["status_code"], res["body_bytes"], res["headers"])

        def do_PUT(self) -> None:
            self._send_json_simple(405, {"error": "method_not_allowed"}, extra={"Allow": "POST, GET, DELETE"})

        def do_DELETE(self) -> None:
            t0 = time.monotonic()
            req_path = urllib.parse.urlsplit(self.path or "/").path or "/"
            if req_path != "/mcp":
                self._send_json_simple(404, {"error": "not_found"})
                return
            host_hdr = self.headers.get("Host") or ""
            raw_bearer = _extract_bearer_from_header(self.headers.get("Authorization") or "")
            if not is_allowed_http_host_header(host_hdr, allowed_hosts=extra_hosts):
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint="anonymous",
                    profile=profile,
                    method="http:DELETE",
                    tool_name="",
                    status_code=403,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="deny_non_loopback_bind",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(403, {"error": "deny_non_loopback_bind"})
                return
            b_info = verify_mcp_http_bearer(resolved_root, raw_bearer, expected_profile=profile)
            fp = str(b_info.get("fingerprint") or "")
            if not b_info.get("token_store_valid_0600") or not b_info.get("matched"):
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:DELETE",
                    tool_name="",
                    status_code=401,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="deny_unauthorized_bearer",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(401, {"error": "deny_unauthorized_bearer"}, extra={"WWW-Authenticate": 'Bearer realm="cns-mcp"'})
                return
            rate_ok, _rem, retry_after = limiter.consume(fp or "default", cost=1)
            if not rate_ok:
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:DELETE",
                    tool_name="",
                    status_code=429,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="deny_rate_limited_429",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(
                    429,
                    {"error": "deny_rate_limited_429", "retry_after_seconds": retry_after},
                    extra={"Retry-After": str(max(1, int(retry_after)))},
                )
                return
            sid_hdr = str(self.headers.get("Mcp-Session-Id") or "").strip()
            if not sid_hdr:
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:DELETE",
                    tool_name="",
                    status_code=400,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="missing_session_id",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(400, {"error": "missing_session_id", "message": "Mcp-Session-Id header required."})
                return
            del_status = sessions.delete(sid_hdr, token_fingerprint=fp, profile=profile)
            if del_status == "deleted":
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:DELETE",
                    tool_name="",
                    status_code=200,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="allow_mcp_http_delete",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(200, {"ok": True, "deleted": True, "session_id": sid_hdr})
            elif del_status == "forbidden":
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:DELETE",
                    tool_name="",
                    status_code=403,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="session_forbidden",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(403, {"error": "session_forbidden"})
            else:
                _safe_audit_log(
                    resolved_root,
                    audit=True,
                    token_fingerprint=fp or "anonymous",
                    profile=profile,
                    method="http:DELETE",
                    tool_name="",
                    status_code=404,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    decision="session_not_found",
                    raw_secret_to_scrub=raw_bearer,
                )
                self._send_json_simple(404, {"error": "session_not_found"})

        def do_PATCH(self) -> None:
            self._send_json_simple(405, {"error": "method_not_allowed"}, extra={"Allow": "POST, GET, DELETE"})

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
    server.cns_mcp_http_repo_root = resolved_root  # type: ignore[attr-defined]
    server.cns_mcp_http_profile = profile  # type: ignore[attr-defined]
    server.cns_mcp_http_rate_limiter = limiter  # type: ignore[attr-defined]
    server.cns_mcp_http_session_store = sessions  # type: ignore[attr-defined]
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
    "DEFAULT_AUDIT_BACKUPS",
    "DEFAULT_AUDIT_MAX_BYTES",
    "DEFAULT_HTTP_REQUEST_TIMEOUT_SECONDS",
    "DEFAULT_MCP_HTTP_PROTOCOL_VERSION",
    "DEFAULT_RATE_LIMIT_PER_MIN",
    "LOOPBACK_BIND_HOSTS",
    "MAX_MCP_HTTP_BATCH_SIZE",
    "MAX_MCP_HTTP_BODY_BYTES",
    "MCP_HTTP_AUDIT_REL_PATH",
    "MCP_HTTP_AUTH_GATE_DECISIONS",
    "MCP_HTTP_PROTOCOL_VERSIONS",
    "MCP_HTTP_TOKENS_REL_PATH",
    "McpHttpRateLimiter",
    "McpHttpSessionStore",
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
    "revoke_mcp_http_token",
    "rotate_bearer_token",
    "serve_mcp_http",
    "verify_mcp_http_bearer",
]
