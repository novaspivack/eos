"""Governed OpenAPI 3.x / Swagger 2.0 Tool Bridge for SwarmCNS.

Pure Python 3.9+ standard library (+ optional PyYAML via ``cns_config`` /
``cns_yaml_fallback``) reusing ``cns_remote_transport``, ``cns_secret_patterns``,
``cns_llm_router`` (loopback-only opener), and ``_atomic``.

Security & governance invariants:
1. Pure finite governance gate (``evaluate_openapi_call_gate``) exported for
   Lean 4 ``decide`` verification (``OpenApiCallGateMatrix.lean``):
   - Always denies unregistered specs, non-allowlisted hosts, unsafe schemes,
     and non-env-var auth configs.
   - Safe ``dry_run`` preview when ``execute_requested=False``.
   - ``read`` allowed with ``execute=True``; ``change``/``spend``/``send``
     require ``mutation_policy_allowed or human_approved``; ``irreversible``
     (including ``DELETE``) ALWAYS requires explicit ``human_approved=True``.
2. Strict SSRF & local file hygiene: blocks private/link-local/metadata IPs
   (e.g. ``169.254.169.254``), embedded URL credentials, symlink escapes,
   specs > 5 MiB, external ``$ref`` pointers, circular ``$ref``s, and path-param
   traversal (``..``, ``/``, ``%2f``). Optional ``allow_loopback_http=True``
   permits ``http://127.0.0.1`` / ``http://localhost`` / ``http://[::1]``
   with redirects disabled and proxies bypassed.
3. Env-var-only authentication: ``auth_env`` must match ``^[A-Z][A-Z0-9_]{1,63}$``;
   raw tokens are rejected at registration and scrubbed from errors, logs, and
   responses.
4. Untrusted response fencing & ``0o600`` SHA-256 audit receipts under
   ``.cns-local/openapi_audit.jsonl``.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import html
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile
import time
from typing import Any, Callable, Iterable, Iterator, Mapping
import urllib.parse

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json, atomic_write_text
except ImportError:  # pragma: no cover - package-relative or no-PyYAML fallback
    try:
        from ._atomic import atomic_write_json, atomic_write_text  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover - stock Python without PyYAML
        def atomic_write_text(
            path: Path | str,
            text: str,
            *,
            encoding: str = "utf-8",
            mode: int | None = None,
        ) -> Path:
            target = Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, raw_tmp = tempfile.mkstemp(prefix=".cns-atomic.", suffix=".tmp", dir=str(target.parent))
            tmp_path = Path(raw_tmp)
            try:
                with os.fdopen(fd, "w", encoding=encoding) as fh:
                    fh.write(text)
                    fh.flush()
                    os.fsync(fh.fileno())
                if mode is not None and os.name != "nt":
                    os.chmod(tmp_path, mode)
                os.replace(tmp_path, target)
                return target
            except BaseException:
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
                raise

        def atomic_write_json(
            path: Path | str,
            data: Any,
            *,
            indent: int | None = 2,
            ensure_ascii: bool = False,
            encoding: str = "utf-8",
            mode: int | None = None,
        ) -> Path:
            return atomic_write_text(
                path,
                json.dumps(data, indent=indent, ensure_ascii=ensure_ascii) + "\n",
                encoding=encoding,
                mode=mode,
            )

try:
    import cns_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_config = None  # type: ignore[assignment]

try:
    import cns_remote_transport  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_remote_transport  # type: ignore[no-redef]

try:
    import cns_secret_patterns  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_secret_patterns  # type: ignore[no-redef]

try:
    import cns_yaml_fallback  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_yaml_fallback  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_yaml_fallback = None  # type: ignore[assignment]

try:
    import cns_llm_router  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_llm_router  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_llm_router = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Constants & Pure Finite Gate Enums
# ---------------------------------------------------------------------------

OPENAPI_EFFECT_CLASSES: tuple[str, ...] = (
    "read",
    "change",
    "spend",
    "send",
    "irreversible",
)

OPENAPI_CALL_MODES: tuple[str, ...] = (
    "dry_run",
    "execute",
    "deny",
)

OPENAPI_GATE_REASON_CODES: tuple[str, ...] = (
    "spec_not_registered",
    "host_not_allowlisted",
    "unsafe_scheme",
    "auth_secret_not_env_only",
    "invalid_effect_class",
    "dry_run_preview",
    "allow_read",
    "allow_mutation",
    "allow_irreversible_human_approved",
    "mutation_requires_policy_or_approval",
    "irreversible_requires_human_approval",
)

EFFECT_CLASS_RANK: dict[str, int] = {
    "read": 0,
    "change": 1,
    "send": 2,
    "spend": 2,
    "irreversible": 3,
}

SUPPORTED_HTTP_METHODS: tuple[str, ...] = (
    "get",
    "head",
    "options",
    "post",
    "put",
    "patch",
    "delete",
)

METHOD_DEFAULT_EFFECT_CLASS: dict[str, str] = {
    "GET": "read",
    "HEAD": "read",
    "OPTIONS": "read",
    "POST": "change",
    "PUT": "change",
    "PATCH": "change",
    "DELETE": "irreversible",
}

AUTH_SCHEMES: frozenset[str] = frozenset({"none", "bearer", "api_key", "header", "basic"})
LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})

MAX_SPEC_BYTES: int = 5 * 1024 * 1024  # 5 MiB
MAX_REF_DEPTH: int = 16
MAX_REF_NODES: int = 50_000
DEFAULT_TIMEOUT_SECONDS: float = 15.0
DEFAULT_MAX_RESPONSE_BYTES: int = 256 * 1024  # 256 KiB

_SAFE_SPEC_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SAFE_ENV_VAR_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
_OPENAPI_3X_RE = re.compile(r"^3\.(?:0|1)(?:\.\d+)?$")
_PATH_PARAM_PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")
_FENCE_CLOSE_TAG_RE = re.compile(r"</\s*untrusted_openapi_response\b", re.IGNORECASE)

_CONFIG_CANDIDATES: tuple[tuple[str, ...], ...] = (
    ("cns_openapi.yaml",),
    (".cns", "openapi.yaml"),
    ("cns", "openapi.yaml"),
    (".eos", "openapi.yaml"),
    ("eos", "openapi.yaml"),
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class OpenAPIError(RuntimeError):
    """Base error for SwarmCNS Governed OpenAPI Bridge operations."""

    def __init__(self, message: str, *, code: str = "openapi_error") -> None:
        self.code = str(code)
        super().__init__(message)


class OpenAPIConfigError(OpenAPIError, ValueError):
    """Raised on invalid OpenAPI bridge configuration or auth env-var errors."""


class OpenAPISpecError(OpenAPIError, ValueError):
    """Raised on malformed, oversized, unsupported, or circular OpenAPI specs."""


class OpenAPISpecNotFoundError(OpenAPIError, KeyError):
    """Raised when a requested spec or operation_id is not registered."""


class OpenAPISecurityError(OpenAPIError, ValueError):
    """Raised on SSRF, symlink escape, raw credential, or path traversal violations."""


class OpenAPIGateDeniedError(OpenAPIError, PermissionError):
    """Raised when ``evaluate_openapi_call_gate`` denies execution."""

    def __init__(
        self,
        message: str,
        *,
        reason_code: str,
        mode: str = "deny",
        gate_decision: Mapping[str, Any] | None = None,
    ) -> None:
        self.reason_code = str(reason_code)
        self.mode = str(mode)
        self.gate_decision = dict(gate_decision) if isinstance(gate_decision, Mapping) else {}
        super().__init__(message, code=self.reason_code)


class OpenAPITransportError(OpenAPIError):
    """Raised on HTTP >= 400 or transport failures during OpenAPI execution."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "transport_error",
        status_code: int | None = None,
        redacted_url: str = "",
        body: str = "",
        fenced_response: str = "",
    ) -> None:
        self.status_code = status_code
        self.redacted_url = redacted_url
        self.body = body
        self.fenced_response = fenced_response
        super().__init__(message, code=code)


# ---------------------------------------------------------------------------
# 1. Pure Finite Governance Gate (Lean 4 `decide` Export Ready)
# ---------------------------------------------------------------------------


def evaluate_openapi_call_gate(
    spec_registered: bool,
    host_allowlisted: bool,
    scheme_safe: bool,
    effect_class: str,
    execute_requested: bool,
    mutation_policy_allowed: bool,
    human_approved: bool,
    auth_secret_from_env_only: bool,
) -> tuple[bool, str, str]:
    """Evaluate the bounded finite OpenAPI call governance gate.

    Returns ``(allowed, mode, reason_code)`` where ``mode`` is one of
    ``("dry_run", "execute", "deny")``.

    Invariants:
      - Unconditionally ``deny`` unless ``spec_registered``, ``host_allowlisted``,
        ``scheme_safe``, and ``auth_secret_from_env_only`` are all ``True`` and
        ``effect_class`` is in ``OPENAPI_EFFECT_CLASSES``.
      - When ``not execute_requested`` and all preconditions hold: returns
        ``(True, "dry_run", "dry_run_preview")``.
      - When ``execute_requested``:
        - ``"read"`` -> ``(True, "execute", "allow_read")``
        - ``"change" | "spend" | "send"`` -> allowed iff
          ``mutation_policy_allowed or human_approved``; else ``deny``
          with ``"mutation_requires_policy_or_approval"``.
        - ``"irreversible"`` -> allowed iff ``human_approved`` (even when
          ``mutation_policy_allowed=True``); else ``deny`` with
          ``"irreversible_requires_human_approval"``.
    """
    if not bool(spec_registered):
        return (False, "deny", "spec_not_registered")
    if not bool(host_allowlisted):
        return (False, "deny", "host_not_allowlisted")
    if not bool(scheme_safe):
        return (False, "deny", "unsafe_scheme")
    if not bool(auth_secret_from_env_only):
        return (False, "deny", "auth_secret_not_env_only")
    if effect_class not in OPENAPI_EFFECT_CLASSES:
        return (False, "deny", "invalid_effect_class")

    if not bool(execute_requested):
        return (True, "dry_run", "dry_run_preview")

    if effect_class == "read":
        return (True, "execute", "allow_read")

    if effect_class in ("change", "spend", "send"):
        if bool(mutation_policy_allowed) or bool(human_approved):
            return (True, "execute", "allow_mutation")
        return (False, "deny", "mutation_requires_policy_or_approval")

    # effect_class == "irreversible"
    if bool(human_approved):
        return (True, "execute", "allow_irreversible_human_approved")
    return (False, "deny", "irreversible_requires_human_approval")


# ---------------------------------------------------------------------------
# 2. Path, YAML/JSON, Lock & Master-Policy Helpers
# ---------------------------------------------------------------------------


def _utc_iso(now_ts: float | None = None) -> str:
    ts = time.time() if now_ts is None else float(now_ts)
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_repo_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if raw.is_symlink():
        raise OpenAPISecurityError(f"Refusing symlinked repo_root: {raw}", code="symlink_refused")
    return raw.resolve()


def _assert_no_symlink_under_root(path: Path, *, repo_root: Path, label: str) -> None:
    """Reject symlinks along ``path`` up to ``repo_root`` (or symlinked leaves)."""
    cur = path
    while True:
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise OpenAPISecurityError(
                    f"Refusing symlinked path for {label}: {cur}",
                    code="symlink_refused",
                )
        except OSError as exc:
            raise OpenAPISecurityError(
                f"Unable to inspect path for {label} ({cur}): {exc}",
                code="path_inspect_error",
            ) from exc
        if cur == repo_root or cur.parent == cur:
            break
        cur = cur.parent


def _resolve_local_dir(repo_root: Path, *, create: bool = True) -> Path:
    return cns_remote_transport._ensure_safe_eos_local_dir(repo_root, create=create)


def openapi_audit_log_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/openapi_audit.jsonl`` (or ``.eos-local/...``)."""
    root = _resolve_repo_root(repo_root)
    return cns_remote_transport._resolve_local_dir(root) / "openapi_audit.jsonl"


def _openapi_spec_cache_path(repo_root: Path, name: str) -> Path:
    return cns_remote_transport._resolve_local_dir(repo_root) / "openapi_specs" / f"{name}.json"


def _openapi_lock_path(repo_root: Path) -> Path:
    return cns_remote_transport._resolve_local_dir(repo_root) / "openapi.lock"


@contextmanager
def _openapi_lock(repo_root: Path) -> Iterator[None]:
    local_dir = _resolve_local_dir(repo_root, create=True)
    lock_file = local_dir / "openapi.lock"
    _assert_no_symlink_under_root(lock_file, repo_root=repo_root, label="openapi.lock")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(lock_file), flags, 0o600)
    try:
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


def _load_yaml_text(raw_text: str, *, label: str = "YAML") -> Any:
    if not raw_text.strip():
        return {}
    if cns_config is not None and getattr(cns_config, "yaml", None) is not None:
        try:
            return cns_config.yaml_safe_load(raw_text)
        except Exception as exc:
            raise OpenAPISpecError(f"Invalid {label}: {exc}", code="invalid_yaml") from exc
    if cns_yaml_fallback is not None:
        try:
            return cns_yaml_fallback.safe_load(raw_text)
        except Exception as exc:
            raise OpenAPISpecError(f"Invalid {label}: {exc}", code="invalid_yaml") from exc
    raise OpenAPIConfigError("Neither PyYAML nor cns_yaml_fallback is available", code="yaml_unavailable")


def _dump_yaml_text(data: Mapping[str, Any]) -> str:
    if cns_config is not None and getattr(cns_config, "yaml", None) is not None:
        return str(cns_config.yaml.safe_dump(dict(data), sort_keys=False, allow_unicode=True))
    if cns_yaml_fallback is not None:
        return str(cns_yaml_fallback.safe_dump(dict(data), sort_keys=False, allow_unicode=True))
    return json.dumps(dict(data), indent=2, ensure_ascii=False) + "\n"


def _find_openapi_config_path(repo_root: Path, *, for_write: bool = False) -> Path:
    for parts in _CONFIG_CANDIDATES:
        cand = repo_root.joinpath(*parts)
        if cand.exists() or cand.is_symlink():
            _assert_no_symlink_under_root(cand, repo_root=repo_root, label="/".join(parts))
            if not cand.is_file():
                raise OpenAPIConfigError(f"Expected file at {cand}", code="invalid_config_path")
            return cand
    if for_write:
        default_path = repo_root / "cns_openapi.yaml"
        _assert_no_symlink_under_root(default_path, repo_root=repo_root, label="cns_openapi.yaml")
        return default_path
    return repo_root / "cns_openapi.yaml"


def _load_openapi_registry_unlocked(repo_root: Path) -> tuple[Path, dict[str, Any]]:
    cfg_path = _find_openapi_config_path(repo_root, for_write=False)
    if not cfg_path.exists():
        return cfg_path, {"schema_version": 1, "specs": {}}
    _assert_no_symlink_under_root(cfg_path, repo_root=repo_root, label="openapi config")
    raw_bytes = cfg_path.read_bytes()
    if len(raw_bytes) > MAX_SPEC_BYTES:
        raise OpenAPIConfigError(f"OpenAPI registry config {cfg_path} exceeds {MAX_SPEC_BYTES} bytes", code="config_too_large")
    raw_text = raw_bytes.decode("utf-8")
    loaded = _load_yaml_text(raw_text, label=f"OpenAPI config {cfg_path.name}")
    if loaded is None:
        return cfg_path, {"schema_version": 1, "specs": {}}
    if not isinstance(loaded, Mapping):
        raise OpenAPIConfigError(f"OpenAPI config {cfg_path} must be a mapping", code="invalid_config")
    specs = loaded.get("specs")
    if specs is None:
        specs = {}
    if not isinstance(specs, Mapping):
        raise OpenAPIConfigError(f"OpenAPI config 'specs' in {cfg_path} must be a mapping", code="invalid_config")
    return cfg_path, {
        "schema_version": int(loaded.get("schema_version") or 1),
        "specs": {str(k): dict(v) for k, v in specs.items() if isinstance(v, Mapping)},
    }


def _save_openapi_registry_unlocked(repo_root: Path, doc: Mapping[str, Any]) -> Path:
    cfg_path = _find_openapi_config_path(repo_root, for_write=True)
    _assert_no_symlink_under_root(cfg_path, repo_root=repo_root, label="openapi config")
    dumped = _dump_yaml_text(doc)
    atomic_write_text(cfg_path, dumped, encoding="utf-8")
    return cfg_path


def _load_master_policy_openapi_limits() -> dict[str, Any]:
    """Load optional OpenAPI clamps from ``~/.cns/master_policy.yaml``."""
    if cns_config is None or not hasattr(cns_config, "load_master_policy"):
        return {}
    try:
        mp = cns_config.load_master_policy()
    except Exception:
        return {}
    if not isinstance(mp, Mapping):
        return {}
    sub = mp.get("openapi")
    out: dict[str, Any] = dict(sub) if isinstance(sub, Mapping) else {}
    if "allow_openapi_mutations" in mp and "allow_mutations" not in out:
        out["allow_mutations"] = mp.get("allow_openapi_mutations")
    return out


def _clamp_entry_with_master_policy(entry: Mapping[str, Any]) -> dict[str, Any]:
    """Apply monotonic clamp from ``~/.cns/master_policy.yaml`` without loosening."""
    eff = dict(entry)
    mp = _load_master_policy_openapi_limits()
    enabled = True
    allow_mutations = bool(eff.get("allow_mutations", False))
    allow_loopback_http = bool(eff.get("allow_loopback_http", False))
    hosts = [str(h).strip().lower().rstrip(".") for h in (eff.get("allowed_hosts") or []) if str(h or "").strip()]

    if mp.get("enabled") is False:
        enabled = False
    if mp.get("allow_mutations") is False:
        allow_mutations = False
    if mp.get("require_human_approval_for_all") is True:
        allow_mutations = False
    if mp.get("allow_loopback_http") is False:
        allow_loopback_http = False

    mp_hosts_raw = mp.get("allowed_hosts")
    if isinstance(mp_hosts_raw, (list, tuple, set, frozenset)):
        mp_hosts = {str(h).strip().lower().rstrip(".") for h in mp_hosts_raw if str(h or "").strip()}
        if mp_hosts:
            hosts = [h for h in hosts if h in mp_hosts]

    eff["enabled"] = enabled
    eff["allow_mutations"] = allow_mutations
    eff["allow_loopback_http"] = allow_loopback_http
    eff["allowed_hosts"] = hosts
    return eff


# ---------------------------------------------------------------------------
# 3. SSRF, Host, Auth Env-Var & Path Traversal Validators
# ---------------------------------------------------------------------------


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _validate_spec_name(name: str) -> str:
    clean = str(name or "").strip()
    if not _SAFE_SPEC_NAME_RE.fullmatch(clean):
        raise OpenAPIConfigError(
            f"Invalid OpenAPI spec name {name!r}; expected [A-Za-z0-9][A-Za-z0-9._-]{{0,63}}",
            code="invalid_spec_name",
        )
    return clean


def _is_valid_auth_env_name(auth_env: str | None) -> bool:
    if auth_env is None:
        return True
    raw = str(auth_env)
    if not raw or raw != raw.strip():
        return False
    if cns_secret_patterns.has_raw_credential(raw):
        return False
    return bool(_SAFE_ENV_VAR_RE.fullmatch(raw))


def _validate_auth_config(
    *,
    auth_scheme: str,
    auth_env: str | None,
    auth_header: str,
    auth_prefix: str,
) -> tuple[str, str | None, str, str]:
    scheme = str(auth_scheme or "none").strip().lower()
    if scheme not in AUTH_SCHEMES:
        raise OpenAPIConfigError(
            f"Unsupported auth_scheme {auth_scheme!r}; expected one of {sorted(AUTH_SCHEMES)}",
            code="invalid_auth_scheme",
        )
    clean_env: str | None = None
    if auth_env is not None and str(auth_env) != "":
        raw_env = str(auth_env)
        if not _is_valid_auth_env_name(raw_env):
            raise OpenAPISecurityError(
                "auth_env must be a valid env-var identifier matching ^[A-Z][A-Z0-9_]{1,63}$ (never a raw token)",
                code="invalid_auth_env",
            )
        clean_env = raw_env
    if scheme != "none" and not clean_env:
        raise OpenAPIConfigError(
            f"auth_scheme={scheme!r} requires an auth_env environment variable name",
            code="missing_auth_env",
        )
    hdr = str(auth_header or "Authorization").strip()
    if not hdr or _has_control_chars(hdr) or ":" in hdr or any(ch.isspace() for ch in hdr):
        raise OpenAPIConfigError(f"Invalid auth_header {auth_header!r}", code="invalid_auth_header")
    prefix = "" if auth_prefix is None else str(auth_prefix)
    if _has_control_chars(prefix) or cns_secret_patterns.has_raw_credential(prefix):
        raise OpenAPISecurityError("Unsafe auth_prefix value", code="invalid_auth_prefix")
    return scheme, clean_env, hdr, prefix


def _strip_optional_port(raw_host: str) -> str:
    """Extract lowercase hostname from a host or host:port or [ipv6]:port string."""
    h = str(raw_host or "").strip()
    if not h:
        return ""
    if "://" in h or "/" in h or "@" in h or "?" in h or "#" in h or any(ch.isspace() for ch in h) or _has_control_chars(h):
        raise OpenAPISecurityError(f"Invalid allowlist host entry {raw_host!r}", code="invalid_allowed_host")
    if h.startswith("["):
        end = h.find("]")
        if end == -1:
            raise OpenAPISecurityError(f"Malformed IPv6 host entry {raw_host!r}", code="invalid_allowed_host")
        inner = h[1:end]
        rest = h[end + 1 :]
        if rest and not (rest.startswith(":") and rest[1:].isdigit()):
            raise OpenAPISecurityError(f"Malformed IPv6 host:port entry {raw_host!r}", code="invalid_allowed_host")
        return inner.strip().lower()
    if h.count(":") == 1:
        host_part, port_part = h.split(":", 1)
        if not port_part.isdigit():
            raise OpenAPISecurityError(f"Malformed host:port entry {raw_host!r}", code="invalid_allowed_host")
        return host_part.strip().lower().rstrip(".")
    if h.count(":") > 1:
        # Unbracketed IPv6 literal
        return h.lower()
    return h.lower().rstrip(".")


def _validate_host_ssrf(hostname: str, *, allow_loopback_http: bool) -> str:
    """Validate a single hostname or IP literal against SSRF & loopback rules."""
    clean = str(hostname or "").strip().lower().rstrip(".")
    if not clean or _has_control_chars(clean) or any(ch.isspace() for ch in clean):
        raise OpenAPISecurityError(f"Invalid host {hostname!r}", code="invalid_host")

    is_loopback_name = clean in LOOPBACK_HOSTS
    parsed_ip = cns_remote_transport._parse_ip_with_optional_scope(urllib.parse.unquote(clean))
    if parsed_ip is not None:
        ip_obj, scope = parsed_ip
        if scope:
            raise OpenAPISecurityError(f"Blocked scoped IPv6 literal {clean!r}", code="ssrf_ip_denied")
        if ip_obj.is_loopback:
            if allow_loopback_http:
                return clean
            raise OpenAPISecurityError(
                f"Blocked loopback IP {clean!r} (set allow_loopback_http=True for local dev APIs)",
                code="ssrf_loopback_denied",
            )
        reason = cns_remote_transport._is_blocked_ip(ip_obj) or "direct IP literal"
        raise OpenAPISecurityError(f"Blocked {reason} {clean!r}", code="ssrf_ip_denied")

    if is_loopback_name:
        if allow_loopback_http:
            return clean
        raise OpenAPISecurityError(
            f"Blocked loopback host {clean!r} (set allow_loopback_http=True for local dev APIs)",
            code="ssrf_loopback_denied",
        )

    blocked_hosts = getattr(cns_remote_transport, "_BLOCKED_HOSTNAMES", frozenset())
    if clean in blocked_hosts or clean.endswith((".localhost", ".local", ".internal")):
        raise OpenAPISecurityError(f"Blocked local/metadata host {clean!r}", code="ssrf_host_denied")

    return clean


def _validate_outbound_openapi_url(
    url: str,
    *,
    allowed_hosts: Iterable[str],
    allow_loopback_http: bool,
    resolve_dns: bool,
) -> tuple[str, bool, bool]:
    """Validate URL for OpenAPI invocation.

    Returns ``(cleaned_url, host_allowlisted, scheme_safe)``.
    Raises ``OpenAPISecurityError`` on malformed/credentialed URLs or SSRF IPs.
    """
    if not isinstance(url, str) or not url.strip() or _has_control_chars(url) or any(ch.isspace() for ch in url.strip()):
        return ("", False, False)
    cleaned = url.strip()
    try:
        parsed = urllib.parse.urlsplit(cleaned)
    except ValueError:
        return ("", False, False)

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        return (cleaned, False, False)

    try:
        _ = parsed.port
    except ValueError:
        return (cleaned, False, False)

    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        return (cleaned, False, False)

    allowed_set = {str(h).strip().lower().rstrip(".") for h in allowed_hosts if str(h or "").strip()}
    host_allowlisted = hostname in allowed_set

    if hostname in LOOPBACK_HOSTS:
        scheme_safe = bool(allow_loopback_http) and scheme in ("http", "https")
        return (cleaned, host_allowlisted, scheme_safe)

    if scheme != "https":
        return (cleaned, host_allowlisted, False)

    # Delegate non-loopback HTTPS SSRF validation (IPs, metadata, DNS) to cns_remote_transport
    try:
        cns_remote_transport.validate_outbound_url(
            cleaned,
            allowed_hosts=allowed_set if host_allowlisted else (hostname,),
            resolve_dns=resolve_dns,
        )
    except cns_remote_transport.RemoteTransportError:
        return (cleaned, host_allowlisted, False)

    return (cleaned, host_allowlisted, True)


# ---------------------------------------------------------------------------
# 4. Safe Local Spec Loader & Internal `#/...` $ref Resolver
# ---------------------------------------------------------------------------


def _load_spec_dict(
    repo_root: Path,
    spec_source: Path | str | Mapping[str, Any],
) -> tuple[dict[str, Any], str, str]:
    """Load an OpenAPI/Swagger spec from a local JSON/YAML file or dict.

    Returns ``(parsed_dict, source_descriptor, spec_sha256)``.
    """
    if isinstance(spec_source, Mapping):
        raw_dict = json.loads(json.dumps(dict(spec_source), ensure_ascii=False))
        if not isinstance(raw_dict, dict):
            raise OpenAPISpecError("OpenAPI spec mapping must serialize to a JSON object", code="invalid_spec")
        canon = json.dumps(raw_dict, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return raw_dict, "<dict>", hashlib.sha256(canon).hexdigest()

    if not isinstance(spec_source, (Path, str)):
        raise OpenAPISpecError(
            f"spec_source must be a file path or dict, got {type(spec_source).__name__}",
            code="invalid_spec_source",
        )

    raw_path = Path(spec_source).expanduser()
    if raw_path.is_absolute():
        candidate = raw_path
        # Reject explicit symlink escaping repo_root (or any symlink pointing elsewhere)
        if candidate.is_symlink():
            resolved_cand = candidate.resolve()
            if not resolved_cand.is_relative_to(repo_root):
                raise OpenAPISecurityError(
                    f"Refusing symlinked OpenAPI spec escaping repo root: {candidate} -> {resolved_cand}",
                    code="symlink_escape",
                )
        resolved_spec = candidate.resolve()
    else:
        candidate = repo_root / raw_path
        _assert_no_symlink_under_root(candidate, repo_root=repo_root, label="spec_source")
        resolved_spec = candidate.resolve()
        if not resolved_spec.is_relative_to(repo_root):
            raise OpenAPISecurityError(
                f"Relative spec_source escapes repo_root: {spec_source!r}",
                code="path_escape",
            )

    if not resolved_spec.exists() or not resolved_spec.is_file():
        raise OpenAPISpecError(f"OpenAPI spec file not found: {candidate}", code="spec_file_missing")

    try:
        st = resolved_spec.stat()
    except OSError as exc:
        raise OpenAPISpecError(f"Unable to stat OpenAPI spec {resolved_spec}: {exc}", code="spec_stat_failed") from exc

    if st.st_size > MAX_SPEC_BYTES:
        raise OpenAPISpecError(
            f"OpenAPI spec {resolved_spec.name} ({st.st_size} bytes) exceeds max {MAX_SPEC_BYTES} bytes (5 MiB)",
            code="spec_too_large",
        )

    raw_bytes = resolved_spec.read_bytes()
    if len(raw_bytes) > MAX_SPEC_BYTES:
        raise OpenAPISpecError(
            f"OpenAPI spec {resolved_spec.name} exceeds max {MAX_SPEC_BYTES} bytes (5 MiB)",
            code="spec_too_large",
        )

    spec_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    raw_text = raw_bytes.decode("utf-8")

    stripped = raw_text.lstrip()
    parsed: Any
    if resolved_spec.suffix.lower() == ".json" or stripped.startswith("{"):
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise OpenAPISpecError(f"Invalid JSON in OpenAPI spec {resolved_spec.name}: {exc}", code="invalid_json") from exc
    else:
        parsed = _load_yaml_text(raw_text, label=f"OpenAPI spec {resolved_spec.name}")

    if not isinstance(parsed, dict):
        raise OpenAPISpecError("OpenAPI spec root must be an object/mapping", code="invalid_spec")

    if resolved_spec.is_relative_to(repo_root):
        source_desc = str(resolved_spec.relative_to(repo_root))
    else:
        source_desc = str(resolved_spec)
    return parsed, source_desc, spec_sha256


def _unescape_json_pointer_token(token: str) -> str:
    return token.replace("~1", "/").replace("~0", "~")


def _lookup_json_pointer(root: Mapping[str, Any], ref: str) -> Any:
    if not isinstance(ref, str) or not ref.startswith("#/"):
        raise OpenAPISpecError(
            f"Unsupported or external $ref {ref!r}; only local '#/' JSON Pointers are permitted",
            code="external_ref_denied",
        )
    parts = [_unescape_json_pointer_token(p) for p in ref[2:].split("/")]
    cur: Any = root
    for part in parts:
        if isinstance(cur, Mapping):
            if part not in cur:
                raise OpenAPISpecError(f"Unresolvable $ref pointer {ref!r} (missing key {part!r})", code="unresolved_ref")
            cur = cur[part]
        elif isinstance(cur, list):
            if not part.isdigit():
                raise OpenAPISpecError(f"Unresolvable $ref pointer {ref!r} (non-index {part!r})", code="unresolved_ref")
            idx = int(part)
            if idx < 0 or idx >= len(cur):
                raise OpenAPISpecError(f"Unresolvable $ref pointer {ref!r} (index {idx} out of range)", code="unresolved_ref")
            cur = cur[idx]
        else:
            raise OpenAPISpecError(f"Unresolvable $ref pointer {ref!r}", code="unresolved_ref")
    return cur


def resolve_local_refs(
    node: Any,
    root: Mapping[str, Any],
    *,
    max_depth: int = MAX_REF_DEPTH,
) -> Any:
    """Recursively resolve local ``#/...`` ``$ref`` pointers with cycle & depth guards."""
    budget = [0]

    def _walk(val: Any, active_refs: frozenset[str], depth: int) -> Any:
        budget[0] += 1
        if budget[0] > MAX_REF_NODES:
            raise OpenAPISpecError(
                f"$ref expansion exceeded maximum node budget ({MAX_REF_NODES})",
                code="ref_expansion_limit",
            )
        if depth > max_depth:
            raise OpenAPISpecError(
                f"$ref resolution exceeded maximum depth ({max_depth})",
                code="ref_max_depth",
            )

        if isinstance(val, Mapping):
            if "$ref" in val:
                ref_val = val.get("$ref")
                if not isinstance(ref_val, str):
                    raise OpenAPISpecError(f"Invalid non-string $ref value: {ref_val!r}", code="invalid_ref")
                if ref_val in active_refs:
                    raise OpenAPISpecError(f"Circular $ref detected: {ref_val!r}", code="circular_ref")
                target = _lookup_json_pointer(root, ref_val)
                resolved_target = _walk(target, active_refs | {ref_val}, depth + 1)
                siblings = {
                    str(k): _walk(v, active_refs, depth)
                    for k, v in val.items()
                    if k != "$ref"
                }
                if isinstance(resolved_target, Mapping) and siblings:
                    merged = dict(resolved_target)
                    merged.update(siblings)
                    return merged
                return resolved_target
            return {str(k): _walk(v, active_refs, depth) for k, v in val.items()}

        if isinstance(val, list):
            return [_walk(item, active_refs, depth) for item in val]

        return val

    return _walk(node, frozenset(), 0)


# ---------------------------------------------------------------------------
# 5. OpenAPI 3.0 / 3.1 & Swagger 2.0 Normalization
# ---------------------------------------------------------------------------


def _detect_spec_version(spec: Mapping[str, Any]) -> tuple[str, str]:
    """Return ``(family, raw_version)`` where family is ``'openapi3'`` or ``'swagger2'``."""
    raw_oa = spec.get("openapi")
    if raw_oa is not None:
        oa_str = str(raw_oa).strip()
        if not _OPENAPI_3X_RE.fullmatch(oa_str):
            raise OpenAPISpecError(
                f"Unsupported OpenAPI version {oa_str!r}; expected 3.0.x or 3.1.x",
                code="unsupported_openapi_version",
            )
        return ("openapi3", oa_str)

    raw_sw = spec.get("swagger")
    if raw_sw is not None:
        sw_str = str(raw_sw).strip()
        if sw_str != "2.0":
            raise OpenAPISpecError(
                f"Unsupported Swagger version {sw_str!r}; expected '2.0'",
                code="unsupported_swagger_version",
            )
        return ("swagger2", sw_str)

    raise OpenAPISpecError("Spec missing 'openapi' (3.x) or 'swagger' ('2.0') version field", code="missing_spec_version")


def _expand_server_url(server_obj: Mapping[str, Any]) -> str:
    raw_url = str(server_obj.get("url") or "").strip()
    if not raw_url:
        raise OpenAPISpecError("OpenAPI server entry has empty 'url'", code="empty_server_url")
    variables = server_obj.get("variables")
    if isinstance(variables, Mapping):
        for var_name, var_meta in variables.items():
            if isinstance(var_meta, Mapping) and "default" in var_meta:
                raw_url = raw_url.replace(f"{{{var_name}}}", str(var_meta["default"]))
    if "{" in raw_url or "}" in raw_url:
        raise OpenAPISpecError(f"Unresolved server variable in URL {raw_url!r}", code="unresolved_server_var")
    return raw_url.rstrip("/")


def _extract_base_urls(
    spec: Mapping[str, Any],
    *,
    family: str,
    allow_loopback_http: bool,
) -> list[str]:
    if family == "openapi3":
        servers = spec.get("servers")
        if not isinstance(servers, list) or not servers:
            raise OpenAPISpecError("OpenAPI 3.x spec must declare at least one server URL", code="missing_servers")
        urls: list[str] = []
        for srv in servers:
            if isinstance(srv, Mapping):
                urls.append(_expand_server_url(srv))
        if not urls:
            raise OpenAPISpecError("OpenAPI 3.x 'servers' contains no valid server objects", code="missing_servers")
        return urls

    # Swagger 2.0
    raw_host = str(spec.get("host") or "").strip()
    if not raw_host:
        raise OpenAPISpecError("Swagger 2.0 spec must declare 'host'", code="missing_host")
    base_path = str(spec.get("basePath") or "").strip()
    if base_path and not base_path.startswith("/"):
        base_path = "/" + base_path
    base_path = base_path.rstrip("/")

    raw_schemes = spec.get("schemes")
    schemes = [str(s).strip().lower() for s in raw_schemes] if isinstance(raw_schemes, list) and raw_schemes else ["https"]
    chosen_scheme = "https" if "https" in schemes else (schemes[0] if schemes else "https")
    if allow_loopback_http and "https" not in schemes and "http" in schemes:
        chosen_scheme = "http"
    return [f"{chosen_scheme}://{raw_host}{base_path}"]


def _validate_server_url_for_registration(
    server_url: str,
    *,
    allowed_hosts: set[str],
    allow_loopback_http: bool,
) -> str:
    if not server_url or _has_control_chars(server_url) or any(ch.isspace() for ch in server_url):
        raise OpenAPISecurityError(f"Invalid server URL {server_url!r}", code="invalid_server_url")
    try:
        parsed = urllib.parse.urlsplit(server_url)
    except ValueError as exc:
        raise OpenAPISecurityError(f"Malformed server URL {server_url!r}: {exc}", code="invalid_server_url") from exc

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise OpenAPISecurityError(
            "Server URL must not embed raw username/password credentials",
            code="ssrf_credentials_denied",
        )

    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise OpenAPISecurityError(f"Server URL missing host: {server_url!r}", code="invalid_host")

    _validate_host_ssrf(hostname, allow_loopback_http=allow_loopback_http)

    if hostname in LOOPBACK_HOSTS:
        if not allow_loopback_http:
            raise OpenAPISecurityError(
                f"Loopback server URL {server_url!r} requires allow_loopback_http=True",
                code="ssrf_loopback_denied",
            )
        if scheme not in ("http", "https"):
            raise OpenAPISecurityError(
                f"Loopback server URL must use http:// or https:// (got {scheme or 'none'}://)",
                code="ssrf_scheme_denied",
            )
    else:
        if scheme != "https":
            raise OpenAPISecurityError(
                f"Remote OpenAPI server URL must use https:// (got {scheme or 'none'}://)",
                code="ssrf_scheme_denied",
            )

    if allowed_hosts and hostname not in allowed_hosts:
        raise OpenAPISecurityError(
            f"Server host {hostname!r} is not in allowed_hosts {sorted(allowed_hosts)}",
            code="host_not_allowlisted",
        )
    return server_url


def _synthesize_operation_id(method: str, path: str, seen_ids: set[str]) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", path).strip("_").lower() or "root"
    base = f"{method.lower()}_{slug}"
    cand = base
    idx = 2
    while cand in seen_ids:
        cand = f"{base}_{idx}"
        idx += 1
    return cand


def _resolve_effect_class(method: str, operation_obj: Mapping[str, Any]) -> str:
    default_cls = METHOD_DEFAULT_EFFECT_CLASS[method]
    override = operation_obj.get("x-cns-effect-class")
    if override is None:
        return default_cls
    clean = str(override).strip().lower()
    if clean not in OPENAPI_EFFECT_CLASSES:
        raise OpenAPISpecError(
            f"Invalid x-cns-effect-class {override!r}; expected one of {OPENAPI_EFFECT_CLASSES}",
            code="invalid_effect_class",
        )
    # Monotonically stricter only: never allow weakening (e.g. DELETE -> read)
    if EFFECT_CLASS_RANK[clean] >= EFFECT_CLASS_RANK[default_cls]:
        return clean
    return default_cls


def _normalize_parameters(
    path_params_raw: Any,
    op_params_raw: Any,
    *,
    family: str,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None, bool]:
    """Merge path-level & operation-level parameters and extract Swagger 2.0 body if any."""
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    body_schema: dict[str, Any] | None = None
    body_required = False

    for source in (path_params_raw, op_params_raw):
        if not isinstance(source, list):
            continue
        for raw_p in source:
            if not isinstance(raw_p, Mapping):
                continue
            p_name = str(raw_p.get("name") or "").strip()
            p_in = str(raw_p.get("in") or "").strip().lower()
            if not p_name or not p_in:
                continue
            if family == "swagger2" and p_in == "body":
                if isinstance(raw_p.get("schema"), Mapping):
                    body_schema = dict(raw_p["schema"])
                body_required = bool(raw_p.get("required", False))
                continue
            param_rec = {
                "name": p_name,
                "in": p_in,
                "required": True if p_in == "path" else bool(raw_p.get("required", False)),
                "schema": dict(raw_p["schema"]) if isinstance(raw_p.get("schema"), Mapping) else (
                    {"type": str(raw_p["type"])} if "type" in raw_p else {}
                ),
                "description": str(raw_p.get("description") or "").strip(),
            }
            merged[(p_name, p_in)] = param_rec

    return list(merged.values()), body_schema, body_required


def _extract_openapi3_request_body(operation_obj: Mapping[str, Any]) -> tuple[dict[str, Any] | None, bool]:
    rb = operation_obj.get("requestBody")
    if not isinstance(rb, Mapping):
        return None, False
    req_required = bool(rb.get("required", False))
    content = rb.get("content")
    if not isinstance(content, Mapping) or not content:
        return None, req_required
    chosen = content.get("application/json")
    if not isinstance(chosen, Mapping):
        for ctype_val in content.values():
            if isinstance(ctype_val, Mapping):
                chosen = ctype_val
                break
    if isinstance(chosen, Mapping) and isinstance(chosen.get("schema"), Mapping):
        return dict(chosen["schema"]), req_required
    return None, req_required


def _parse_and_normalize_spec(
    raw_spec: Mapping[str, Any],
    *,
    allowed_hosts: Iterable[str],
    allow_loopback_http: bool,
) -> dict[str, Any]:
    family, version = _detect_spec_version(raw_spec)

    # Validate & normalize explicit allowed_hosts first
    normalized_allowed: list[str] = []
    for h in allowed_hosts:
        clean_h = _validate_host_ssrf(_strip_optional_port(str(h)), allow_loopback_http=allow_loopback_http)
        if clean_h not in normalized_allowed:
            normalized_allowed.append(clean_h)

    raw_base_urls = _extract_base_urls(raw_spec, family=family, allow_loopback_http=allow_loopback_http)
    if not normalized_allowed:
        for srv in raw_base_urls:
            parsed_srv = urllib.parse.urlsplit(srv)
            srv_host = (parsed_srv.hostname or "").strip().lower().rstrip(".")
            if srv_host:
                _validate_host_ssrf(srv_host, allow_loopback_http=allow_loopback_http)
                if srv_host not in normalized_allowed:
                    normalized_allowed.append(srv_host)

    allowed_set = set(normalized_allowed)
    validated_base_urls = [
        _validate_server_url_for_registration(u, allowed_hosts=allowed_set, allow_loopback_http=allow_loopback_http)
        for u in raw_base_urls
    ]
    primary_base_url = validated_base_urls[0]

    paths_raw = raw_spec.get("paths")
    if not isinstance(paths_raw, Mapping):
        raise OpenAPISpecError("Spec must contain a 'paths' mapping", code="missing_paths")

    operations: list[dict[str, Any]] = []
    seen_op_ids: set[str] = set()

    for path_str, raw_path_item in paths_raw.items():
        if not isinstance(path_str, str) or not path_str.startswith("/"):
            continue
        path_item = resolve_local_refs(raw_path_item, raw_spec)
        if not isinstance(path_item, Mapping):
            continue

        path_level_params = path_item.get("parameters")
        path_level_servers = path_item.get("servers")

        for method_lower in SUPPORTED_HTTP_METHODS:
            if method_lower not in path_item:
                continue
            raw_op = path_item[method_lower]
            op_obj = resolve_local_refs(raw_op, raw_spec)
            if not isinstance(op_obj, Mapping):
                continue

            method_upper = method_lower.upper()
            raw_op_id = str(op_obj.get("operationId") or "").strip()
            if raw_op_id:
                if raw_op_id in seen_op_ids:
                    op_id = _synthesize_operation_id(method_upper, f"{raw_op_id}_{path_str}", seen_op_ids)
                else:
                    op_id = raw_op_id
            else:
                op_id = _synthesize_operation_id(method_upper, path_str, seen_op_ids)
            seen_op_ids.add(op_id)

            params, sw_body_schema, sw_body_req = _normalize_parameters(
                path_level_params,
                op_obj.get("parameters"),
                family=family,
            )
            if family == "openapi3":
                body_schema, body_req = _extract_openapi3_request_body(op_obj)
            else:
                body_schema, body_req = sw_body_schema, sw_body_req

            # Optional operation/path server override
            op_base_url = primary_base_url
            override_servers = op_obj.get("servers") if isinstance(op_obj.get("servers"), list) else path_level_servers
            if isinstance(override_servers, list) and override_servers and isinstance(override_servers[0], Mapping):
                op_base_url = _expand_server_url(override_servers[0])

            effect_class = _resolve_effect_class(method_upper, op_obj)
            operations.append(
                {
                    "operation_id": op_id,
                    "method": method_upper,
                    "path": path_str,
                    "base_url": op_base_url,
                    "summary": str(op_obj.get("summary") or "").strip(),
                    "description": str(op_obj.get("description") or "").strip(),
                    "parameters": params,
                    "request_body_schema": body_schema,
                    "request_body_required": bool(body_req),
                    "effect_class": effect_class,
                }
            )

    info = raw_spec.get("info") if isinstance(raw_spec.get("info"), Mapping) else {}
    return {
        "openapi_family": family,
        "openapi_version": version,
        "title": str(info.get("title") or "").strip(),
        "api_version": str(info.get("version") or "").strip(),
        "base_url": primary_base_url,
        "allowed_hosts": normalized_allowed,
        "operations": operations,
    }


# ---------------------------------------------------------------------------
# 6. Registry CRUD (`register`, `list`, `inspect`, `list_operations`, `remove`)
# ---------------------------------------------------------------------------


def _write_spec_cache_unlocked(repo_root: Path, name: str, payload: Mapping[str, Any]) -> Path:
    _resolve_local_dir(repo_root, create=True)
    cache_path = _openapi_spec_cache_path(repo_root, name)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(cache_path.parent, 0o700)
        except OSError:
            pass
    _assert_no_symlink_under_root(cache_path, repo_root=repo_root, label=f"openapi_specs/{name}.json")
    atomic_write_json(cache_path, dict(payload), mode=0o600)
    return cache_path


def _load_spec_operations(repo_root: Path, name: str, entry: Mapping[str, Any]) -> list[dict[str, Any]]:
    cache_path = _openapi_spec_cache_path(repo_root, name)
    spec_source = str(entry.get("spec_source") or "").strip()
    expected_sha = str(entry.get("spec_sha256") or "").strip()

    if spec_source and spec_source != "<dict>":
        # Reload from file & verify TOCTOU sha256 integrity
        raw_spec, _, actual_sha = _load_spec_dict(repo_root, spec_source)
        if expected_sha and actual_sha != expected_sha:
            raise OpenAPISpecError(
                f"OpenAPI spec file for {name!r} changed on disk (sha256 mismatch); re-register to update.",
                code="spec_sha256_mismatch",
            )
        parsed = _parse_and_normalize_spec(
            raw_spec,
            allowed_hosts=entry.get("allowed_hosts") or (),
            allow_loopback_http=bool(entry.get("allow_loopback_http", False)),
        )
        return list(parsed["operations"])

    if cache_path.exists():
        _assert_no_symlink_under_root(cache_path, repo_root=repo_root, label=f"openapi_specs/{name}.json")
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        if isinstance(raw, Mapping) and isinstance(raw.get("operations"), list):
            if expected_sha and raw.get("spec_sha256") != expected_sha:
                raise OpenAPISpecError(
                    f"Cached OpenAPI spec for {name!r} failed sha256 verification",
                    code="spec_sha256_mismatch",
                )
            return [dict(op) for op in raw["operations"] if isinstance(op, Mapping)]

    raise OpenAPISpecNotFoundError(
        f"Normalized operations unavailable for OpenAPI spec {name!r}; re-register the spec.",
        code="operations_unavailable",
    )


def register_openapi_spec(
    repo_root: Path | str,
    *,
    name: str,
    spec_source: Path | str | Mapping[str, Any],
    allowed_hosts: Iterable[str] = (),
    auth_scheme: str = "none",
    auth_env: str | None = None,
    auth_header: str = "Authorization",
    auth_prefix: str = "Bearer ",
    allow_mutations: bool = False,
    allow_loopback_http: bool = False,
    description: str = "",
) -> dict[str, Any]:
    """Validate, parse, and register an OpenAPI 3.0/3.1 or Swagger 2.0 spec in ``cns_openapi.yaml``."""
    root = _resolve_repo_root(repo_root)
    clean_name = _validate_spec_name(name)
    scheme, clean_env, clean_header, clean_prefix = _validate_auth_config(
        auth_scheme=auth_scheme,
        auth_env=auth_env,
        auth_header=auth_header,
        auth_prefix=auth_prefix,
    )

    raw_spec, source_desc, spec_sha256 = _load_spec_dict(root, spec_source)
    parsed = _parse_and_normalize_spec(
        raw_spec,
        allowed_hosts=list(allowed_hosts) if allowed_hosts else (),
        allow_loopback_http=bool(allow_loopback_http),
    )

    record: dict[str, Any] = {
        "name": clean_name,
        "description": str(description or parsed.get("title") or "").strip(),
        "spec_source": source_desc,
        "spec_sha256": spec_sha256,
        "openapi_version": parsed["openapi_version"],
        "base_url": parsed["base_url"],
        "allowed_hosts": parsed["allowed_hosts"],
        "auth_scheme": scheme,
        "auth_env": clean_env,
        "auth_header": clean_header,
        "auth_prefix": clean_prefix,
        "allow_mutations": bool(allow_mutations),
        "allow_loopback_http": bool(allow_loopback_http),
        "operation_count": len(parsed["operations"]),
        "registered_at": _utc_iso(),
    }

    with _openapi_lock(root):
        _, doc = _load_openapi_registry_unlocked(root)
        doc["specs"][clean_name] = record
        cfg_path = _save_openapi_registry_unlocked(root, doc)
        _write_spec_cache_unlocked(
            root,
            clean_name,
            {"spec_sha256": spec_sha256, "operations": parsed["operations"]},
        )

    eff = _clamp_entry_with_master_policy(record)
    return {
        "ok": True,
        **eff,
        "config_path": str(cfg_path),
        "operations": parsed["operations"],
    }


def list_openapi_specs(repo_root: Path | str) -> list[dict[str, Any]]:
    """Return all registered OpenAPI spec entries with master-policy clamps applied."""
    root = _resolve_repo_root(repo_root)
    with _openapi_lock(root):
        _, doc = _load_openapi_registry_unlocked(root)
    out: list[dict[str, Any]] = []
    for spec_name in sorted(doc["specs"].keys()):
        entry = dict(doc["specs"][spec_name])
        entry.setdefault("name", spec_name)
        out.append(_clamp_entry_with_master_policy(entry))
    return out


def inspect_openapi_spec(repo_root: Path | str, name: str) -> dict[str, Any]:
    """Inspect a registered OpenAPI spec including its normalized operations."""
    root = _resolve_repo_root(repo_root)
    clean_name = _validate_spec_name(name)
    with _openapi_lock(root):
        cfg_path, doc = _load_openapi_registry_unlocked(root)
        raw_entry = doc["specs"].get(clean_name)
    if not isinstance(raw_entry, Mapping):
        raise OpenAPISpecNotFoundError(f"OpenAPI spec {clean_name!r} is not registered", code="spec_not_registered")
    entry = dict(raw_entry)
    entry.setdefault("name", clean_name)
    operations = _load_spec_operations(root, clean_name, entry)
    eff = _clamp_entry_with_master_policy(entry)
    eff["config_path"] = str(cfg_path)
    eff["operations"] = operations
    return eff


def list_openapi_operations(
    repo_root: Path | str,
    name: str,
    *,
    query: str | None = None,
    method: str | None = None,
) -> list[dict[str, Any]]:
    """List normalized operations for ``name``, filtered by optional ``query`` and ``method``."""
    spec_info = inspect_openapi_spec(repo_root, name)
    ops: list[dict[str, Any]] = list(spec_info.get("operations") or [])
    clean_method = str(method or "").strip().upper()
    clean_query = str(query or "").strip().lower()
    filtered: list[dict[str, Any]] = []
    for op in ops:
        if clean_method and str(op.get("method") or "").upper() != clean_method:
            continue
        if clean_query:
            haystack = " ".join(
                [
                    str(op.get("operation_id") or ""),
                    str(op.get("path") or ""),
                    str(op.get("summary") or ""),
                    str(op.get("description") or ""),
                ]
            ).lower()
            if clean_query not in haystack:
                continue
        filtered.append(op)
    return filtered


def remove_openapi_spec(repo_root: Path | str, name: str) -> dict[str, Any]:
    """Remove ``name`` from ``cns_openapi.yaml`` only (never deletes user spec files)."""
    root = _resolve_repo_root(repo_root)
    clean_name = _validate_spec_name(name)
    with _openapi_lock(root):
        cfg_path, doc = _load_openapi_registry_unlocked(root)
        existed = clean_name in doc["specs"]
        if existed:
            del doc["specs"][clean_name]
            cfg_path = _save_openapi_registry_unlocked(root, doc)
        cache_path = _openapi_spec_cache_path(root, clean_name)
        if cache_path.exists() and not cache_path.is_symlink():
            try:
                cache_path.unlink()
            except OSError:
                pass
    return {
        "ok": True,
        "name": clean_name,
        "removed": existed,
        "config_path": str(cfg_path),
    }


# ---------------------------------------------------------------------------
# 7. Request Building, Secret Scrubbing, Fencing & Audit Receipts
# ---------------------------------------------------------------------------


def _validate_path_param_value(param_name: str, value: Any) -> str:
    raw = str(value)
    if not raw:
        raise OpenAPISecurityError(f"Path parameter {param_name!r} must not be empty", code="empty_path_param")
    if _has_control_chars(raw):
        raise OpenAPISecurityError(
            f"Path parameter {param_name!r} contains control characters",
            code="unsafe_path_param",
        )
    low = raw.lower()
    if (
        "/" in raw
        or "\\" in raw
        or ".." in raw
        or "?" in raw
        or "#" in raw
        or "%2f" in low
        or "%5c" in low
        or "%2e" in low
    ):
        raise OpenAPISecurityError(
            f"Path traversal or separator blocked in path parameter {param_name!r}",
            code="path_traversal_blocked",
        )
    return urllib.parse.quote(raw, safe="")


def _build_request_components(
    op: Mapping[str, Any],
    *,
    path_params: Mapping[str, Any] | None,
    query_params: Mapping[str, Any] | None,
    header_params: Mapping[str, Any] | None,
    auth_header: str,
) -> tuple[str, dict[str, str]]:
    p_map = dict(path_params or {})
    q_map = dict(query_params or {})
    h_map = dict(header_params or {})

    # Verify required declared parameters
    declared_params = op.get("parameters") or []
    for p in declared_params:
        if not isinstance(p, Mapping):
            continue
        p_name = str(p.get("name") or "")
        p_in = str(p.get("in") or "")
        is_req = bool(p.get("required", False))
        if p_in == "path" and p_name not in p_map:
            raise OpenAPIConfigError(f"Missing required path parameter {p_name!r}", code="missing_path_param")
        if is_req and p_in == "query" and p_name not in q_map:
            raise OpenAPIConfigError(f"Missing required query parameter {p_name!r}", code="missing_query_param")
        if is_req and p_in == "header" and p_name not in h_map:
            raise OpenAPIConfigError(f"Missing required header parameter {p_name!r}", code="missing_header_param")

    raw_path = str(op.get("path") or "/")
    placeholders = _PATH_PARAM_PLACEHOLDER_RE.findall(raw_path)
    for ph in placeholders:
        if ph not in p_map:
            raise OpenAPIConfigError(f"Missing required path placeholder {ph!r}", code="missing_path_param")

    def _sub_placeholder(match: re.Match[str]) -> str:
        key = match.group(1)
        return _validate_path_param_value(key, p_map[key])

    rendered_path = _PATH_PARAM_PLACEHOLDER_RE.sub(_sub_placeholder, raw_path)
    base_url = str(op.get("base_url") or "").rstrip("/")
    full_base_path = f"{base_url}{rendered_path if rendered_path.startswith('/') else '/' + rendered_path}"

    # Validate & encode query params
    query_pairs: list[tuple[str, str]] = []
    for k, v in q_map.items():
        ks = str(k)
        vs = "" if v is None else str(v)
        if _has_control_chars(ks) or _has_control_chars(vs):
            raise OpenAPISecurityError(f"Control characters blocked in query parameter {ks!r}", code="unsafe_query_param")
        query_pairs.append((ks, vs))

    if query_pairs:
        parsed_u = urllib.parse.urlsplit(full_base_path)
        existing_q = urllib.parse.parse_qsl(parsed_u.query, keep_blank_values=True)
        merged_q = urllib.parse.urlencode(existing_q + query_pairs)
        full_url = urllib.parse.urlunsplit((parsed_u.scheme, parsed_u.netloc, parsed_u.path, merged_q, ""))
    else:
        full_url = full_base_path

    # Validate & normalize caller headers (disallowing reserved/auth header override)
    clean_headers: dict[str, str] = {}
    reserved_lower = {auth_header.lower(), "authorization", "host", "cookie"}
    for k, v in h_map.items():
        ks = str(k).strip()
        vs = str(v)
        if not ks or _has_control_chars(ks) or _has_control_chars(vs) or ":" in ks:
            raise OpenAPISecurityError(f"Unsafe HTTP header {ks!r}", code="unsafe_header")
        if ks.lower() in reserved_lower:
            raise OpenAPISecurityError(
                f"Caller header_params cannot override reserved/auth header {ks!r}",
                code="reserved_header_override",
            )
        clean_headers[ks] = vs

    return full_url, clean_headers


def _scrub_text_and_secrets(text: str, *, extra_secrets: tuple[str, ...] = ()) -> str:
    if not text:
        return ""
    cleaned = cns_secret_patterns.redact_secrets(text)
    cleaned = cns_remote_transport.scrub_tokens(cleaned, extra_secrets=extra_secrets)
    for sec in extra_secrets:
        if sec and sec in cleaned:
            cleaned = cleaned.replace(sec, "[REDACTED]")
    return cleaned


def _scrub_obj_and_secrets(obj: Any, *, extra_secrets: tuple[str, ...] = ()) -> Any:
    if obj is None:
        return None
    if isinstance(obj, str):
        return _scrub_text_and_secrets(obj, extra_secrets=extra_secrets)
    if isinstance(obj, list):
        return [_scrub_obj_and_secrets(item, extra_secrets=extra_secrets) for item in obj]
    if isinstance(obj, dict):
        return {
            _scrub_text_and_secrets(str(k), extra_secrets=extra_secrets): _scrub_obj_and_secrets(v, extra_secrets=extra_secrets)
            for k, v in obj.items()
        }
    return obj


_SENSITIVE_QUERY_KEYS: frozenset[str] = frozenset(
    {
        "token",
        "access_token",
        "refresh_token",
        "api_key",
        "apikey",
        "key",
        "secret",
        "client_secret",
        "password",
        "passwd",
        "auth",
        "authorization",
        "sig",
        "signature",
        "x-api-key",
    }
)


def _sanitize_openapi_url(url: str, *, extra_secrets: tuple[str, ...] = ()) -> str:
    """Return URL with userinfo stripped and secret query/path values redacted."""
    if not isinstance(url, str) or not url.strip():
        return "<redacted>"
    try:
        parsed = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return "<redacted>"
    scheme = parsed.scheme.lower()
    hostname = parsed.hostname or ""
    if not scheme or not hostname:
        return "<redacted>"
    host_part = f"[{hostname}]" if ":" in hostname else hostname
    try:
        port = parsed.port
    except ValueError:
        port = None
    netloc = f"{host_part}:{port}" if port is not None else host_part
    clean_path = _scrub_text_and_secrets(parsed.path or "", extra_secrets=extra_secrets)
    if parsed.query:
        pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        safe_pairs: list[tuple[str, str]] = []
        for qk, qv in pairs:
            if qk.strip().lower() in _SENSITIVE_QUERY_KEYS:
                safe_pairs.append((qk, "[REDACTED]"))
            else:
                safe_pairs.append((qk, _scrub_text_and_secrets(qv, extra_secrets=extra_secrets)))
        clean_query = urllib.parse.urlencode(safe_pairs)
    else:
        clean_query = ""
    return urllib.parse.urlunsplit((scheme, netloc, clean_path, clean_query, ""))


def _fence_openapi_response(api_name: str, operation_id: str, scrubbed_body: str) -> str:
    safe_api = html.escape(str(api_name), quote=True)
    safe_op = html.escape(str(operation_id), quote=True)
    neutralized = _FENCE_CLOSE_TAG_RE.sub("&lt;/untrusted_openapi_response", scrubbed_body)
    return f'<untrusted_openapi_response api="{safe_api}" operation="{safe_op}">\n{neutralized}\n</untrusted_openapi_response>'


def _append_audit_receipt(
    repo_root: Path,
    entry: Mapping[str, Any],
    *,
    extra_secrets: tuple[str, ...] = (),
) -> Path:
    with _openapi_lock(repo_root):
        _resolve_local_dir(repo_root, create=True)
        audit_path = openapi_audit_log_path(repo_root)
        _assert_no_symlink_under_root(audit_path, repo_root=repo_root, label="openapi_audit.jsonl")

        scrubbed_entry = _scrub_obj_and_secrets(dict(entry), extra_secrets=extra_secrets)
        raw_line = json.dumps(scrubbed_entry, ensure_ascii=False, separators=(",", ":"))
        raw_line = _scrub_text_and_secrets(raw_line, extra_secrets=extra_secrets)
        if cns_secret_patterns.has_raw_credential(raw_line):
            raise OpenAPISecurityError(
                "Refusing to write audit receipt containing unredacted credential pattern",
                code="audit_secret_leak_blocked",
            )

        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(audit_path), flags, 0o600)
        fh = None
        try:
            if os.name != "nt" and hasattr(os, "fchmod"):
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            fh = os.fdopen(fd, "a", encoding="utf-8")
        except BaseException:
            if fh is None:
                os.close(fd)
            raise
        with fh:
            fh.write(raw_line + "\n")
            fh.flush()
    return audit_path


def _execute_loopback_http(
    url: str,
    *,
    method: str,
    headers: Mapping[str, str],
    body_bytes: bytes | None,
    timeout_seconds: float,
    max_response_bytes: int,
    extra_secrets: tuple[str, ...],
) -> dict[str, Any]:
    """Execute a strictly loopback HTTP/HTTPS call with redirects disabled and proxy bypassed."""
    if cns_llm_router is None or not hasattr(cns_llm_router, "_build_llm_opener"):
        raise OpenAPIConfigError("cns_llm_router loopback opener unavailable", code="loopback_opener_unavailable")

    req_mod = cns_remote_transport.urllib.request
    err_mod = cns_remote_transport.urllib.error
    redacted_url = cns_remote_transport.redact_url(url)

    opener = cns_llm_router._build_llm_opener(is_loopback=True)
    req = req_mod.Request(url, data=body_bytes, headers=dict(headers), method=method)
    clamped_timeout = cns_remote_transport._clamp_timeout(timeout_seconds)

    try:
        with opener.open(req, timeout=clamped_timeout) as resp:
            code = getattr(resp, "status", None)
            if code is None and hasattr(resp, "getcode"):
                code = resp.getcode()
            status_code = int(code) if code is not None else 200
            resp_headers = cns_remote_transport._normalize_headers_map(getattr(resp, "headers", None))
            raw_bytes = resp.read(max_response_bytes + 1)
            if len(raw_bytes) > max_response_bytes:
                raise OpenAPITransportError(
                    f"Response from {redacted_url} exceeded {max_response_bytes} bytes",
                    code="response_too_large",
                    redacted_url=redacted_url,
                )
            text_val = raw_bytes.decode("utf-8", errors="replace")
            return {
                "status": status_code,
                "headers": resp_headers,
                "body": raw_bytes,
                "text": text_val,
                "redacted_url": redacted_url,
            }
    except err_mod.HTTPError as exc:
        resp_headers = cns_remote_transport._normalize_headers_map(getattr(exc, "headers", None))
        err_code = int(getattr(exc, "code", 0) or 0)
        try:
            raw_err = b""
            try:
                raw_err = exc.read(min(max_response_bytes, 64 * 1024)) or b""
            except Exception:
                raw_err = b""
            scrubbed_body = _scrub_text_and_secrets(
                raw_err.decode("utf-8", errors="replace"),
                extra_secrets=extra_secrets,
            )
            scrubbed_msg = _scrub_text_and_secrets(
                f"HTTP {err_code} from {redacted_url}: {scrubbed_body[:400]}".strip(),
                extra_secrets=extra_secrets,
            )
            raise OpenAPITransportError(
                scrubbed_msg,
                code=f"http_{err_code or 'error'}",
                status_code=err_code or None,
                redacted_url=redacted_url,
                body=scrubbed_body,
            ) from None
        finally:
            try:
                exc.close()
            except Exception:
                pass
    except OpenAPITransportError:
        raise
    except Exception as exc:
        safe_msg = _scrub_text_and_secrets(f"Loopback HTTP request to {redacted_url} failed: {exc}", extra_secrets=extra_secrets)
        raise OpenAPITransportError(safe_msg, code="transport_failed", redacted_url=redacted_url) from None


def _execute_remote_https(
    url: str,
    *,
    method: str,
    headers: Mapping[str, str],
    body_bytes: bytes | None,
    json_body: Any,
    timeout_seconds: float,
    max_response_bytes: int,
    allowed_hosts: Iterable[str],
    repo_root: Path,
    resolve_dns: bool,
    extra_secrets: tuple[str, ...],
    transport_fn: Callable[..., dict[str, Any]] | None,
) -> dict[str, Any]:
    """Execute remote HTTPS request strictly through ``cns_remote_transport``."""
    redacted_url = cns_remote_transport.redact_url(url)
    if method == "OPTIONS":
        # cns_remote_transport.http_request allows GET/HEAD/POST/PUT/PATCH/DELETE;
        # handle OPTIONS using cns_remote_transport's own SSRF validator and opener.
        allowed_tuple = tuple(allowed_hosts)
        validated_url, resolved_ips = cns_remote_transport.resolve_and_validate_outbound_url(
            url,
            allowed_hosts=allowed_tuple,
            repo_root=repo_root,
            resolve_dns=resolve_dns,
        )
        validated_host = (cns_remote_transport.urllib.parse.urlsplit(validated_url).hostname or "").strip().lower().rstrip(".")
        pinned_map = {validated_host: resolved_ips[0]} if (validated_host and resolved_ips) else None
        opener = cns_remote_transport._build_ssrf_safe_opener(
            allowed_hosts=allowed_tuple,
            resolve_dns=resolve_dns,
            pinned_ips=pinned_map,
        )
        req_mod = cns_remote_transport.urllib.request
        err_mod = cns_remote_transport.urllib.error
        req = req_mod.Request(validated_url, data=body_bytes, headers=dict(headers), method="OPTIONS")
        clamped_timeout = cns_remote_transport._clamp_timeout(timeout_seconds)
        try:
            with opener.open(req, timeout=clamped_timeout) as r:
                raw_bytes = r.read(max_response_bytes + 1)
                if len(raw_bytes) > max_response_bytes:
                    raise OpenAPITransportError(
                        f"Response from {redacted_url} exceeded {max_response_bytes} bytes",
                        code="response_too_large",
                        redacted_url=redacted_url,
                    )
                code = getattr(r, "status", None) or (r.getcode() if hasattr(r, "getcode") else 200)
                return {
                    "status": int(code),
                    "headers": cns_remote_transport._normalize_headers_map(getattr(r, "headers", None)),
                    "body": raw_bytes,
                    "text": raw_bytes.decode("utf-8", errors="replace"),
                    "redacted_url": redacted_url,
                }
        except err_mod.HTTPError as exc:
            err_code = int(getattr(exc, "code", 0) or 0)
            raise OpenAPITransportError(
                f"HTTP {err_code} from {redacted_url}",
                code=f"http_{err_code or 'error'}",
                status_code=err_code or None,
                redacted_url=redacted_url,
            ) from None
        except OpenAPITransportError:
            raise
        except Exception as exc:
            raise OpenAPITransportError(
                _scrub_text_and_secrets(f"HTTPS OPTIONS to {redacted_url} failed: {exc}", extra_secrets=extra_secrets),
                code="transport_error",
                redacted_url=redacted_url,
            ) from None

    try:
        resp = cns_remote_transport.http_request(
            url,
            method=method,
            headers=dict(headers),
            body_bytes=body_bytes,
            json_body=None if body_bytes is not None else json_body,
            timeout_seconds=timeout_seconds,
            allowed_hosts=list(allowed_hosts),
            repo_root=repo_root,
            resolve_dns=resolve_dns,
            transport_fn=transport_fn,
        )
    except cns_remote_transport.RemoteTransportHTTPError as exc:
        scrubbed_body = _scrub_text_and_secrets(str(exc.body or ""), extra_secrets=extra_secrets)
        scrubbed_msg = _scrub_text_and_secrets(str(exc), extra_secrets=extra_secrets)
        raise OpenAPITransportError(
            scrubbed_msg,
            code=f"http_{exc.status or 'error'}",
            status_code=exc.status,
            redacted_url=redacted_url,
            body=scrubbed_body,
        ) from None
    except cns_remote_transport.RemoteTransportError as exc:
        scrubbed_msg = _scrub_text_and_secrets(str(exc), extra_secrets=extra_secrets)
        raise OpenAPITransportError(
            scrubbed_msg,
            code=exc.code or "transport_error",
            redacted_url=redacted_url,
        ) from None

    raw_bytes = resp.get("body") if isinstance(resp.get("body"), (bytes, bytearray)) else b""
    text_val = str(resp.get("text") or "")
    if len(raw_bytes) > max_response_bytes or len(text_val.encode("utf-8", errors="replace")) > max_response_bytes:
        raise OpenAPITransportError(
            f"Response from {redacted_url} exceeded {max_response_bytes} bytes",
            code="response_too_large",
            redacted_url=redacted_url,
        )
    return resp


def call_openapi_operation(
    repo_root: Path | str,
    spec_name: str,
    operation_id: str,
    *,
    path_params: Mapping[str, Any] | None = None,
    query_params: Mapping[str, Any] | None = None,
    header_params: Mapping[str, Any] | None = None,
    json_body: Any = None,
    execute: bool = False,
    human_approved: bool = False,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
    resolve_dns: bool = True,
    transport_fn: Callable[..., dict[str, Any]] | None = None,
    actor: str = "agent",
    raise_on_deny: bool = True,
) -> dict[str, Any]:
    """Validate, gate, preview (dry-run), or execute a governed OpenAPI operation."""
    root = _resolve_repo_root(repo_root)
    clean_name = _validate_spec_name(spec_name)
    clean_op_id = str(operation_id or "").strip()
    if not clean_op_id:
        raise OpenAPIConfigError("operation_id must not be empty", code="invalid_operation_id")

    with _openapi_lock(root):
        _, doc = _load_openapi_registry_unlocked(root)
        raw_entry = doc["specs"].get(clean_name)

    spec_registered = isinstance(raw_entry, Mapping)
    if not spec_registered:
        allowed, mode, reason_code = evaluate_openapi_call_gate(
            spec_registered=False,
            host_allowlisted=False,
            scheme_safe=False,
            effect_class="read",
            execute_requested=bool(execute),
            mutation_policy_allowed=False,
            human_approved=bool(human_approved),
            auth_secret_from_env_only=False,
        )
        gate_decision = {"allowed": allowed, "mode": mode, "reason_code": reason_code}
        if raise_on_deny:
            raise OpenAPIGateDeniedError(
                f"OpenAPI spec {clean_name!r} is not registered ({reason_code})",
                reason_code=reason_code,
                mode=mode,
                gate_decision=gate_decision,
            )
        return {
            "ok": False,
            "allowed": False,
            "mode": mode,
            "reason_code": reason_code,
            "gate_decision": gate_decision,
            "spec": clean_name,
            "operation_id": clean_op_id,
            "executed": False,
        }

    entry = _clamp_entry_with_master_policy(raw_entry)
    operations = _load_spec_operations(root, clean_name, entry)
    op = next((item for item in operations if item.get("operation_id") == clean_op_id), None)
    if op is None:
        raise OpenAPISpecNotFoundError(
            f"Operation {clean_op_id!r} not found in OpenAPI spec {clean_name!r}",
            code="operation_not_found",
        )

    auth_scheme = str(entry.get("auth_scheme") or "none").strip().lower()
    raw_auth_env = entry.get("auth_env")
    auth_header = str(entry.get("auth_header") or "Authorization").strip()
    auth_prefix = "" if entry.get("auth_prefix") is None else str(entry.get("auth_prefix"))
    auth_prefix_clean = not (
        cns_secret_patterns is not None and bool(cns_secret_patterns.has_raw_credential(auth_prefix))
    )
    auth_secret_from_env_only = (
        _is_valid_auth_env_name(raw_auth_env)
        and auth_prefix_clean
        and (auth_scheme == "none" or bool(raw_auth_env))
    )

    request_url, caller_headers = _build_request_components(
        op,
        path_params=path_params,
        query_params=query_params,
        header_params=header_params,
        auth_header=auth_header,
    )

    if op.get("request_body_required") and json_body is None:
        raise OpenAPIConfigError(
            f"Operation {clean_op_id!r} requires a JSON request body",
            code="missing_request_body",
        )

    body_bytes: bytes | None = None
    if json_body is not None:
        body_bytes = json.dumps(json_body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    # Mask headers for dry-run / receipts (never store raw secret)
    masked_headers: dict[str, str] = {
        "Accept": "application/json",
        "User-Agent": "SwarmCNS-OpenAPI/2.2.4",
        **caller_headers,
    }
    if body_bytes is not None:
        masked_headers.setdefault("Content-Type", "application/json; charset=utf-8")
    if auth_scheme != "none" and raw_auth_env:
        masked_val = f"{auth_prefix}<env:{raw_auth_env}>" if auth_prefix else f"<env:{raw_auth_env}>"
        masked_headers[auth_header] = masked_val

    allow_loopback_http = bool(entry.get("allow_loopback_http", False))
    allowed_hosts = list(entry.get("allowed_hosts") or [])
    eff_resolve_dns = bool(resolve_dns) if (execute and transport_fn is None) else False

    cleaned_url, host_allowlisted, scheme_safe = _validate_outbound_openapi_url(
        request_url,
        allowed_hosts=allowed_hosts,
        allow_loopback_http=allow_loopback_http,
        resolve_dns=eff_resolve_dns,
    )
    if not bool(entry.get("enabled", True)):
        host_allowlisted = False

    method = str(op.get("method") or "GET").upper()
    effect_class = str(op.get("effect_class") or "read")
    allow_mutations = bool(entry.get("allow_mutations", False))

    allowed, mode, reason_code = evaluate_openapi_call_gate(
        spec_registered=True,
        host_allowlisted=host_allowlisted,
        scheme_safe=scheme_safe,
        effect_class=effect_class,
        execute_requested=bool(execute),
        mutation_policy_allowed=allow_mutations,
        human_approved=bool(human_approved),
        auth_secret_from_env_only=auth_secret_from_env_only,
    )
    gate_decision = {"allowed": allowed, "mode": mode, "reason_code": reason_code}
    sanitized_url = _sanitize_openapi_url(cleaned_url or request_url)

    canon_req = json.dumps(
        {
            "method": method,
            "url": sanitized_url,
            "headers": masked_headers,
            "body_sha256": hashlib.sha256(body_bytes or b"").hexdigest(),
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    request_sha256 = hashlib.sha256(canon_req).hexdigest()

    if not allowed:
        audit_path = _append_audit_receipt(
            root,
            {
                "ts": _utc_iso(),
                "spec": clean_name,
                "operation_id": clean_op_id,
                "method": method,
                "url": sanitized_url,
                "effect_class": effect_class,
                "mode": mode,
                "allowed": False,
                "reason_code": reason_code,
                "status_code": None,
                "elapsed_ms": 0.0,
                "request_sha256": request_sha256,
                "response_sha256": None,
                "actor": str(actor or "agent"),
                "ok": False,
            },
        )
        if raise_on_deny:
            raise OpenAPIGateDeniedError(
                f"OpenAPI call {clean_name}.{clean_op_id} ({effect_class}) denied: {reason_code}",
                reason_code=reason_code,
                mode=mode,
                gate_decision=gate_decision,
            )
        return {
            "ok": False,
            "allowed": False,
            "mode": mode,
            "reason_code": reason_code,
            "gate_decision": gate_decision,
            "spec": clean_name,
            "operation_id": clean_op_id,
            "method": method,
            "url": sanitized_url,
            "headers": masked_headers,
            "body": json_body,
            "effect_class": effect_class,
            "executed": False,
            "request_sha256": request_sha256,
            "audit_path": str(audit_path),
        }

    if mode == "dry_run":
        return {
            "ok": True,
            "allowed": True,
            "mode": "dry_run",
            "reason_code": reason_code,
            "gate_decision": gate_decision,
            "spec": clean_name,
            "operation_id": clean_op_id,
            "method": method,
            "url": sanitized_url,
            "headers": masked_headers,
            "body": json_body,
            "effect_class": effect_class,
            "executed": False,
            "request_sha256": request_sha256,
        }

    # Resolve auth secret strictly from os.environ at execution time
    secret_val = ""
    if auth_scheme != "none" and raw_auth_env:
        secret_val = os.environ.get(str(raw_auth_env), "").strip()
        if not secret_val:
            raise OpenAPIConfigError(
                f"Required auth environment variable {raw_auth_env!r} is unset or empty",
                code="unset_auth_env",
            )
    extra_secrets = (secret_val,) if secret_val else ()

    live_headers = dict(masked_headers)
    if secret_val:
        live_headers[auth_header] = f"{auth_prefix}{secret_val}" if auth_prefix else secret_val

    parsed_target = urllib.parse.urlsplit(cleaned_url)
    target_host = (parsed_target.hostname or "").strip().lower().rstrip(".")
    is_loopback = target_host in LOOPBACK_HOSTS

    t0 = time.monotonic()
    try:
        if transport_fn is not None:
            raw_resp = transport_fn(
                url=cleaned_url,
                method=method,
                headers=dict(live_headers),
                body=body_bytes,
                json_body=json_body,
                timeout=cns_remote_transport._clamp_timeout(timeout_seconds),
            )
            if not isinstance(raw_resp, Mapping):
                raise OpenAPITransportError("transport_fn returned non-mapping", code="invalid_transport_response")
            status_code = int(raw_resp.get("status", 200))
            resp_headers = cns_remote_transport._normalize_headers_map(raw_resp.get("headers"))
            raw_body = raw_resp.get("body")
            if isinstance(raw_body, str):
                text_val = raw_body
                resp_bytes = raw_body.encode("utf-8")
            elif isinstance(raw_body, (bytes, bytearray)) and (len(raw_body) > 0 or (raw_resp.get("json") is None and not raw_resp.get("text"))):
                resp_bytes = bytes(raw_body)
                text_val = resp_bytes.decode("utf-8", errors="replace")
            elif raw_resp.get("json") is not None:
                text_val = json.dumps(raw_resp.get("json"), ensure_ascii=False)
                resp_bytes = text_val.encode("utf-8")
            else:
                text_val = str(raw_resp.get("text") or "")
                resp_bytes = text_val.encode("utf-8")
            if len(resp_bytes) > max_response_bytes:
                raise OpenAPITransportError(
                    f"Response exceeded {max_response_bytes} bytes",
                    code="response_too_large",
                    redacted_url=sanitized_url,
                )
            if status_code >= 400:
                scrubbed_err_body = _scrub_text_and_secrets(text_val, extra_secrets=extra_secrets)
                raise OpenAPITransportError(
                    f"HTTP {status_code} from {sanitized_url}: {scrubbed_err_body[:400]}".strip(),
                    code=f"http_{status_code}",
                    status_code=status_code,
                    redacted_url=sanitized_url,
                    body=scrubbed_err_body,
                )
            resp = {
                "status": status_code,
                "headers": resp_headers,
                "body": resp_bytes,
                "text": text_val,
                "redacted_url": sanitized_url,
            }
        elif is_loopback:
            resp = _execute_loopback_http(
                cleaned_url,
                method=method,
                headers=live_headers,
                body_bytes=body_bytes,
                timeout_seconds=timeout_seconds,
                max_response_bytes=max_response_bytes,
                extra_secrets=extra_secrets,
            )
        else:
            resp = _execute_remote_https(
                cleaned_url,
                method=method,
                headers=live_headers,
                body_bytes=body_bytes,
                json_body=json_body,
                timeout_seconds=timeout_seconds,
                max_response_bytes=max_response_bytes,
                allowed_hosts=allowed_hosts,
                repo_root=root,
                resolve_dns=resolve_dns,
                extra_secrets=extra_secrets,
                transport_fn=None,
            )
    except OpenAPITransportError as exc:
        elapsed_ms = round((time.monotonic() - t0) * 1000.0, 3)
        fenced_err = _fence_openapi_response(clean_name, clean_op_id, exc.body) if exc.body else ""
        err_sha = hashlib.sha256((exc.body or "").encode("utf-8")).hexdigest() if exc.body else None
        _append_audit_receipt(
            root,
            {
                "ts": _utc_iso(),
                "spec": clean_name,
                "operation_id": clean_op_id,
                "method": method,
                "url": sanitized_url,
                "effect_class": effect_class,
                "mode": mode,
                "allowed": True,
                "reason_code": reason_code,
                "status_code": exc.status_code,
                "elapsed_ms": elapsed_ms,
                "request_sha256": request_sha256,
                "response_sha256": err_sha,
                "actor": str(actor or "agent"),
                "ok": False,
                "error_code": exc.code,
            },
            extra_secrets=extra_secrets,
        )
        exc.fenced_response = fenced_err
        raise

    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 3)
    status_code = int(resp.get("status", 200))
    raw_text = str(resp.get("text") or "")
    scrubbed_text = _scrub_text_and_secrets(raw_text, extra_secrets=extra_secrets)
    response_sha256 = hashlib.sha256(scrubbed_text.encode("utf-8")).hexdigest()
    fenced_response = _fence_openapi_response(clean_name, clean_op_id, scrubbed_text)

    parsed_json: Any = None
    resp_headers = _scrub_obj_and_secrets(dict(resp.get("headers") or {}), extra_secrets=extra_secrets)
    ctype = str(resp_headers.get("content-type") or "").lower()
    if scrubbed_text.strip() and ("json" in ctype or scrubbed_text.lstrip().startswith(("{", "["))):
        try:
            parsed_json = json.loads(scrubbed_text)
        except json.JSONDecodeError:
            parsed_json = None

    audit_path = _append_audit_receipt(
        root,
        {
            "ts": _utc_iso(),
            "spec": clean_name,
            "operation_id": clean_op_id,
            "method": method,
            "url": sanitized_url,
            "effect_class": effect_class,
            "mode": mode,
            "allowed": True,
            "reason_code": reason_code,
            "status_code": status_code,
            "elapsed_ms": elapsed_ms,
            "request_sha256": request_sha256,
            "response_sha256": response_sha256,
            "actor": str(actor or "agent"),
            "ok": True,
        },
        extra_secrets=extra_secrets,
    )

    return {
        "ok": True,
        "allowed": True,
        "mode": mode,
        "reason_code": reason_code,
        "gate_decision": gate_decision,
        "spec": clean_name,
        "operation_id": clean_op_id,
        "method": method,
        "url": sanitized_url,
        "headers": masked_headers,
        "effect_class": effect_class,
        "executed": True,
        "status_code": status_code,
        "response_headers": resp_headers,
        "response_text": scrubbed_text,
        "fenced_response": fenced_response,
        "response_json": parsed_json,
        "elapsed_ms": elapsed_ms,
        "request_sha256": request_sha256,
        "response_sha256": response_sha256,
        "audit_path": str(audit_path),
    }


__all__ = [
    "AUTH_SCHEMES",
    "DEFAULT_MAX_RESPONSE_BYTES",
    "DEFAULT_TIMEOUT_SECONDS",
    "EFFECT_CLASS_RANK",
    "LOOPBACK_HOSTS",
    "MAX_REF_DEPTH",
    "MAX_SPEC_BYTES",
    "METHOD_DEFAULT_EFFECT_CLASS",
    "OPENAPI_CALL_MODES",
    "OPENAPI_EFFECT_CLASSES",
    "OPENAPI_GATE_REASON_CODES",
    "OpenAPIConfigError",
    "OpenAPIError",
    "OpenAPIGateDeniedError",
    "OpenAPISecurityError",
    "OpenAPISpecError",
    "OpenAPISpecNotFoundError",
    "OpenAPITransportError",
    "SUPPORTED_HTTP_METHODS",
    "call_openapi_operation",
    "evaluate_openapi_call_gate",
    "inspect_openapi_spec",
    "list_openapi_operations",
    "list_openapi_specs",
    "openapi_audit_log_path",
    "register_openapi_spec",
    "remove_openapi_spec",
    "resolve_local_refs",
]
