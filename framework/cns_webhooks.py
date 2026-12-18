"""Universal Outbound Signed Webhooks Engine for EOS (v1.2.0).

Pure Python 3.10+ stdlib + PyYAML (via ``cns_config.yaml_safe_load``).
Security invariants:
- Local-only configuration: reads strictly gitignored
  ``<repo_root>/.eos-local/webhooks.yaml`` (preferred) or fallback
  ``~/.eos/webhooks.yaml``. Refuses any Git-tracked config file or any
  repo-local config outside ``.eos-local/``.
- Strict SSRF guard: ``validate_webhook_url(url, *, allow_private=False)``
  requires ``https://``, rejects credentials-in-URL, validates literal IPs and
  DNS-resolved IPs (including IPv4-mapped IPv6 ``::ffff:127.0.0.1``, 6to4, and
  Teredo), and blocks loopback, RFC1918 private, link-local / cloud metadata,
  multicast, unspecified, CGNAT, and reserved IP ranges unless
  ``allow_private=True``. HTTP 3xx redirects are re-validated via a custom
  ``urllib.request.HTTPRedirectHandler`` before following.
- URL/secret redaction: ``redact_webhook_url(url)`` preserves scheme + host and
  redacts path tokens, query strings, fragments, and userinfo.
- Optional HMAC-SHA256 signing: ``X-SwarmCNS-Signature-256: sha256=<hex>`` over
  exact UTF-8 JSON request bytes when ``secret_env`` is set and non-empty.
- Fail-safe isolation: ``dispatch_event`` never raises into core EOS commands
  when ``raise_on_error=False`` (default), and performs zero network calls
  when unconfigured, disabled, or no targets match.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

import yaml

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from .cns_version import CNS_VERSION
    except ImportError:
        CNS_VERSION = "0.0.0-unknown"

SCHEMA_VERSION = 1
DEFAULT_TIMEOUT_SECONDS = 10.0
MIN_TIMEOUT_SECONDS = 0.5
MAX_TIMEOUT_SECONDS = 30.0
MAX_REDIRECTS = 3
MAX_LOG_READ_LINES = 500

SUPPORTED_EVENTS: tuple[str, ...] = (
    "needs_human_decision",
    "human_permission_required",
    "budget_exceeded",
    "circuit_breaker_tripped",
    "paused",
    "resumed",
    "card_done",
    "gate_closed",
    "sentinel_ready",
    "stale_evidence_detected",
    "autopilot_status_digest",
    "custom",
)

SUPPORTED_FORMATS: tuple[str, ...] = (
    "generic",
    "zapier",
    "ifttt",
    "slack",
    "discord",
)

_BLOCKED_HOSTNAMES = frozenset({
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata.google.internal",
    "metadata.goog",
})


class WebhookError(Exception):
    """Base exception for EOS outbound webhook errors."""


class WebhookConfigError(WebhookError, ValueError):
    """Raised when webhook configuration is malformed or violates local-only rules."""


class WebhookValidationError(WebhookError, ValueError):
    """Raised when a webhook URL, event, or payload format is invalid."""


class WebhookSSRFError(WebhookValidationError):
    """Raised when a webhook URL violates scheme or SSRF IP restrictions."""


class WebhookDeliveryError(WebhookError, RuntimeError):
    """Raised when an outbound webhook HTTP delivery fails."""


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_webhooks_path(repo_root: Path | str) -> Path:
    """Return the preferred gitignored per-repo webhook config path."""
    root = Path(repo_root).expanduser().resolve()
    return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local") / "webhooks.yaml"


def user_webhooks_path() -> Path:
    """Return the user-global fallback webhook config path (``~/.cns/webhooks.yaml`` or ``~/.eos/...``)."""
    return cns_config.resolve_global_file("webhooks.yaml")


def webhook_log_path(repo_root: Path | str) -> Path:
    """Return the gitignored append-only redacted webhook delivery log path."""
    root = Path(repo_root).expanduser().resolve()
    return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local") / "webhook_log.jsonl"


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


def _find_git_root(start_dir: Path) -> Path | None:
    cur = start_dir.resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def _is_git_tracked(path: Path, *, repo_root: Path | None = None) -> bool:
    resolved = path.resolve()
    git_root = repo_root.resolve() if repo_root is not None else _find_git_root(resolved.parent)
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


def assert_local_only_config_path(
    config_path: Path | str,
    *,
    repo_root: Path | str | None = None,
) -> Path:
    """Verify ``config_path`` is strictly local-only (not tracked, not in tracked repo dirs)."""
    expanded = Path(config_path).expanduser()
    if expanded.is_symlink() or expanded.parent.is_symlink():
        raise WebhookConfigError(f"Refusing symlinked webhook config path: {config_path}")
    resolved = expanded.resolve()

    resolved_root: Path | None = None
    if repo_root is not None:
        resolved_root = Path(repo_root).expanduser().resolve()
        if resolved.is_relative_to(resolved_root):
            allowed_dirs = (
                (resolved_root / ".cns-local").resolve(),
                (resolved_root / ".eos-local").resolve(),
            )
            if not any(resolved.is_relative_to(ld) for ld in allowed_dirs):
                raise WebhookConfigError(
                    f"Refusing repo webhook config outside .cns-local/ or .eos-local/: {resolved}"
                )

    if _is_git_tracked(resolved, repo_root=resolved_root):
        raise WebhookConfigError(f"Refusing Git-tracked webhook config file: {resolved}")

    return resolved


def _default_config(*, source: str = "none", config_path: str | None = None) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "enabled": False,
        "timeout_seconds": DEFAULT_TIMEOUT_SECONDS,
        "allow_private_urls": False,
        "targets": [],
        "source": source,
        "config_path": config_path,
    }


def _normalize_events(raw_events: Any) -> list[str]:
    if raw_events is None:
        return ["*"]
    if isinstance(raw_events, str):
        items = [raw_events]
    elif isinstance(raw_events, (list, tuple, set)):
        items = list(raw_events)
    else:
        raise WebhookConfigError(f"Target 'events' must be a list of strings, got {type(raw_events).__name__}")
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in items:
        ev = str(item or "").strip()
        if not ev or ev in seen:
            continue
        seen.add(ev)
        cleaned.append(ev)
    return cleaned


def _normalize_target(raw: Any, index: int, *, default_allow_private: bool) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise WebhookConfigError(f"Webhook target #{index + 1} must be a mapping")
    tid = str(raw.get("id") or f"target-{index + 1}").strip()
    if not tid:
        raise WebhookConfigError(f"Webhook target #{index + 1} has empty id")
    url = str(raw.get("url") or "").strip()
    if not url:
        raise WebhookConfigError(f"Webhook target {tid!r} is missing 'url'")
    fmt = str(raw.get("format") or "generic").strip().lower()
    if fmt not in SUPPORTED_FORMATS:
        raise WebhookConfigError(
            f"Webhook target {tid!r} has unsupported format {fmt!r} "
            f"(expected one of {', '.join(SUPPORTED_FORMATS)})"
        )
    events = _normalize_events(raw["events"]) if "events" in raw else ["*"]
    raw_secret_env = raw.get("secret_env")
    secret_env = str(raw_secret_env).strip() if raw_secret_env is not None else ""
    enabled = bool(raw.get("enabled", True))
    allow_private = bool(
        raw.get("allow_private", raw.get("allow_private_urls", default_allow_private))
    )
    return {
        "id": tid,
        "url": url,
        "format": fmt,
        "events": events,
        "secret_env": secret_env or None,
        "enabled": enabled,
        "allow_private": allow_private,
    }


def load_webhooks_config(
    repo_root: Path | str | None = None,
    *,
    config_path: Path | str | None = None,
) -> dict[str, Any]:
    """Load local-only webhook configuration without making any network calls.

    Precedence:
    1. Explicit ``config_path`` (still enforced local-only & untracked).
    2. ``<repo_root>/.eos-local/webhooks.yaml`` (``source="repo_local"``).
    3. ``~/.eos/webhooks.yaml`` (``source="user_global"``).
    4. Clean disabled defaults (``enabled=False, targets=[], source="none"``).
    """
    selected_path: Path | None = None
    source = "none"

    if config_path is not None:
        checked = assert_local_only_config_path(config_path, repo_root=repo_root)
        if not checked.is_file():
            return _default_config(source="none", config_path=None)
        selected_path = checked
        if repo_root is not None:
            local_cand = local_webhooks_path(repo_root)
            if checked == local_cand:
                source = "repo_local"
            elif checked == user_webhooks_path():
                source = "user_global"
            else:
                source = "explicit_local"
        else:
            source = "user_global" if checked == user_webhooks_path() else "explicit_local"
    else:
        if repo_root is not None:
            local_cand_raw = local_webhooks_path(repo_root)
            if local_cand_raw.is_symlink() or local_cand_raw.exists():
                selected_path = assert_local_only_config_path(local_cand_raw, repo_root=repo_root)
                if selected_path.is_file():
                    source = "repo_local"
                else:
                    selected_path = None
        if selected_path is None:
            global_cand_raw = user_webhooks_path()
            if global_cand_raw.is_symlink() or global_cand_raw.exists():
                selected_path = assert_local_only_config_path(global_cand_raw, repo_root=repo_root)
                if selected_path.is_file():
                    source = "user_global"
                else:
                    selected_path = None

    if selected_path is None:
        return _default_config(source="none", config_path=None)

    try:
        raw_text = selected_path.read_text(encoding="utf-8")
        loaded = cns_config.yaml_safe_load(raw_text)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise WebhookConfigError(f"Failed to read webhook config {selected_path}: {exc}") from exc

    if loaded is None:
        return _default_config(source=source, config_path=str(selected_path))
    if not isinstance(loaded, dict):
        raise WebhookConfigError(
            f"Webhook config {selected_path} must be a YAML mapping, got {type(loaded).__name__}"
        )

    raw_targets = loaded.get("targets")
    if raw_targets is None:
        target_items: list[Any] = []
    elif isinstance(raw_targets, list):
        target_items = raw_targets
    else:
        raise WebhookConfigError(
            f"Webhook config {selected_path} 'targets' must be a list, got {type(raw_targets).__name__}"
        )

    allow_private_urls = bool(loaded.get("allow_private_urls", False))
    timeout_seconds = _clamp_timeout(loaded.get("timeout_seconds"))
    targets = [
        _normalize_target(item, idx, default_allow_private=allow_private_urls)
        for idx, item in enumerate(target_items)
    ]
    if "enabled" in loaded:
        enabled = bool(loaded.get("enabled"))
    else:
        enabled = bool(targets)

    schema_version = loaded.get("schema_version", SCHEMA_VERSION)
    try:
        schema_int = int(schema_version)
    except (TypeError, ValueError):
        schema_int = SCHEMA_VERSION

    return {
        "schema_version": schema_int,
        "enabled": enabled,
        "timeout_seconds": timeout_seconds,
        "allow_private_urls": allow_private_urls,
        "targets": targets,
        "source": source,
        "config_path": str(selected_path),
    }


VALID_WEBHOOK_SCHEMES: tuple[str, ...] = ("https", "http", "file", "ftp", "other")
VALID_WEBHOOK_IP_CLASSES: tuple[str, ...] = (
    "global_public",
    "loopback",
    "private_rfc1918",
    "link_local_metadata",
    "multicast",
    "reserved",
    "unspecified",
)
VALID_WEBHOOK_URL_DECISIONS: tuple[str, ...] = (
    "allow",
    "deny_scheme",
    "deny_credentials",
    "deny_private_ip",
)

_IP_CLASS_REASONS: dict[str, str] = {
    "unspecified": "unspecified address",
    "loopback": "loopback address",
    "link_local_metadata": "link-local / metadata address",
    "private_rfc1918": "private network address",
    "multicast": "multicast address",
    "reserved": "reserved address",
}


def evaluate_webhook_url_policy(
    scheme: str,
    has_credentials: bool,
    ip_class: str,
    allow_private: bool,
) -> str:
    """Finite, formally verified webhook SSRF URL decision matrix.

    Auto-exported into ``formal/lean/CnsFormal/WebhookSsrfMatrix.lean`` (140 states).
    """
    if scheme not in VALID_WEBHOOK_SCHEMES:
        raise ValueError(f"Unknown webhook scheme class: {scheme!r}")
    if ip_class not in VALID_WEBHOOK_IP_CLASSES:
        raise ValueError(f"Unknown webhook ip_class: {ip_class!r}")
    if scheme != "https":
        return "deny_scheme"
    if has_credentials:
        return "deny_credentials"
    if ip_class != "global_public" and not allow_private:
        return "deny_private_ip"
    return "allow"


def _classify_ip_class(
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> str:
    """Classify ``ip_obj`` (and any embedded IPv4-mapped/6to4/Teredo address) into ``VALID_WEBHOOK_IP_CLASSES``."""
    candidates: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = [ip_obj]
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            candidates.append(ip_obj.ipv4_mapped)
        if ip_obj.sixtofour is not None:
            candidates.append(ip_obj.sixtofour)
        if ip_obj.teredo is not None:
            candidates.extend(ip_obj.teredo)

    for candidate in candidates:
        if candidate.is_unspecified:
            return "unspecified"
        if candidate.is_loopback:
            return "loopback"
        if candidate.is_link_local:
            return "link_local_metadata"
        if candidate.is_private:
            return "private_rfc1918"
        if candidate.is_multicast:
            return "multicast"
        if candidate.is_reserved:
            return "reserved"
        if not candidate.is_global:
            return "reserved"
    return "global_public"


def _classify_disallowed_ip(
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> str | None:
    """Return a human-readable block reason if ``ip_obj`` is non-public/unsafe, else ``None``."""
    ip_cls = _classify_ip_class(ip_obj)
    if ip_cls == "global_public":
        return None
    return _IP_CLASS_REASONS.get(ip_cls, "non-global address")


def _parse_ip_with_optional_scope(raw_host: str) -> tuple[ipaddress.IPv4Address | ipaddress.IPv6Address, str] | None:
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


def resolve_and_validate_webhook_url(
    url: str,
    *,
    allow_private: bool = False,
    resolve_dns: bool = True,
) -> tuple[str, list[str]]:
    """Validate an outbound webhook URL against strict HTTPS + SSRF rules and return ``(cleaned_url, validated_ips)``."""
    if not isinstance(url, str):
        raise WebhookValidationError("Webhook URL must be a string")
    cleaned = url.strip()
    if not cleaned:
        raise WebhookValidationError("Webhook URL must not be empty")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F or ch.isspace() for ch in cleaned):
        raise WebhookValidationError("Webhook URL must not contain whitespace or control characters")

    parsed = urllib.parse.urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    scheme_cls = scheme if scheme in VALID_WEBHOOK_SCHEMES else "other"
    has_creds = parsed.username is not None or parsed.password is not None
    pre_decision = evaluate_webhook_url_policy(scheme_cls, has_creds, "global_public", allow_private)
    if pre_decision == "deny_scheme":
        raise WebhookSSRFError(f"Webhook URL must use https:// scheme (got {scheme or 'none'}://)")
    if pre_decision == "deny_credentials":
        raise WebhookValidationError("Webhook URL must not embed username/password credentials")

    try:
        port = parsed.port
    except ValueError as exc:
        raise WebhookValidationError(f"Invalid port in webhook URL: {exc}") from exc

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise WebhookValidationError("Webhook URL is missing a valid host")

    # Handle URL-encoded zone IDs such as [fe80::1%25eth0]
    unquoted_host = urllib.parse.unquote(hostname)
    parsed_literal = _parse_ip_with_optional_scope(unquoted_host)
    if parsed_literal is not None:
        ip_obj, scope = parsed_literal
        if scope and not allow_private:
            raise WebhookSSRFError(f"Blocked scoped IPv6 webhook host: {redact_webhook_url(cleaned)}")
        ip_cls = _classify_ip_class(ip_obj)
        decision = evaluate_webhook_url_policy(scheme_cls, has_creds, ip_cls, allow_private)
        if decision == "deny_private_ip":
            reason = _IP_CLASS_REASONS.get(ip_cls, "non-global address")
            raise WebhookSSRFError(
                f"Blocked {reason} in webhook URL ({redact_webhook_url(cleaned)})"
            )
        return cleaned, [str(ip_obj)]

    if not allow_private:
        if hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".localhost") or hostname.endswith(".local"):
            raise WebhookSSRFError(f"Blocked local/metadata webhook host: {hostname}")

    if not resolve_dns:
        return cleaned, []

    target_port = port or 443
    try:
        addr_infos = socket.getaddrinfo(hostname, target_port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise WebhookSSRFError(f"DNS resolution failed for webhook host {hostname!r}: {exc}") from exc

    if not addr_infos:
        raise WebhookSSRFError(f"DNS resolution returned no addresses for webhook host {hostname!r}")

    validated_ips: list[str] = []
    seen_ips: set[str] = set()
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
            if not allow_private:
                raise WebhookSSRFError(f"Unparseable resolved address for {hostname!r}: {raw_ip!r}")
            continue
        ip_obj, scope = parsed_resolved
        if scope and not allow_private:
            raise WebhookSSRFError(f"Blocked scoped IPv6 resolution for webhook host {hostname!r}")
        if not allow_private:
            ip_cls = _classify_ip_class(ip_obj)
            decision = evaluate_webhook_url_policy(scheme_cls, has_creds, ip_cls, allow_private)
            if decision == "deny_private_ip":
                reason = _IP_CLASS_REASONS.get(ip_cls, "non-global address")
                raise WebhookSSRFError(
                    f"Blocked DNS resolution to {reason} for webhook host {hostname!r}"
                )
        validated_ips.append(str(ip_obj))

    return cleaned, validated_ips


def validate_webhook_url(
    url: str,
    *,
    allow_private: bool = False,
    resolve_dns: bool = True,
) -> str:
    """Validate an outbound webhook URL against strict HTTPS and SSRF rules."""
    cleaned, _ips = resolve_and_validate_webhook_url(
        url,
        allow_private=allow_private,
        resolve_dns=resolve_dns,
    )
    return cleaned


def redact_webhook_url(url: str) -> str:
    """Preserve scheme + host (and optional port), redacting credentials, path tokens, and queries."""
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
    if path in ("", "/"):
        redacted_path = path
    else:
        redacted_path = "/<redacted>"

    redacted_query = "?<redacted>" if parsed.query else ""
    return f"{scheme}://{netloc}{redacted_path}{redacted_query}"


def sign_payload(body_bytes: bytes, secret: str) -> str:
    """Compute ``X-SwarmCNS-Signature-256`` header value over exact UTF-8 JSON bytes."""
    if not isinstance(body_bytes, (bytes, bytearray)):
        raise TypeError("body_bytes must be bytes")
    if not secret:
        raise ValueError("secret must be non-empty")
    digest = hmac.new(secret.encode("utf-8"), bytes(body_bytes), hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def _resolve_repo_id(repo_root: Path | str | None) -> str:
    if repo_root is None:
        return "eos"
    root = Path(repo_root).expanduser().resolve()
    try:
        cfg = cns_config.load_repo_config(repo_root=root)
        repo_id = str(cfg.get("repo_id") or "").strip()
        if repo_id:
            return repo_id
    except Exception:
        pass
    return root.name or "eos"


def build_event_payload(
    repo_root: Path | str | None,
    event: str,
    *,
    epic: str | None = None,
    card: str | None = None,
    actor: str | None = None,
    summary: str = "",
    metadata: dict[str, Any] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Build the canonical EOS event payload dictionary."""
    return {
        "schema_version": SCHEMA_VERSION,
        "event": str(event),
        "repo_id": _resolve_repo_id(repo_root),
        "epic": str(epic) if epic else None,
        "card": str(card) if card else None,
        "actor": str(actor) if actor else None,
        "summary": str(summary or ""),
        "timestamp": timestamp or _utc_iso(),
        "metadata": dict(metadata) if isinstance(metadata, dict) else {},
    }


def format_payload(fmt: str, payload_dict: dict[str, Any]) -> dict[str, Any]:
    """Format a canonical event payload for ``generic``, ``zapier``, ``ifttt``, ``slack``, or ``discord``."""
    fmt_norm = str(fmt or "").strip().lower()
    if fmt_norm not in SUPPORTED_FORMATS:
        raise WebhookValidationError(
            f"Unsupported webhook payload format {fmt!r}; expected one of {', '.join(SUPPORTED_FORMATS)}"
        )
    if not isinstance(payload_dict, dict):
        raise WebhookValidationError("payload_dict must be a dictionary")

    event = str(payload_dict.get("event") or "custom")
    repo_id = str(payload_dict.get("repo_id") or "")
    epic = payload_dict.get("epic")
    card = payload_dict.get("card")
    actor = payload_dict.get("actor")
    summary = str(payload_dict.get("summary") or "")
    timestamp = str(payload_dict.get("timestamp") or _utc_iso())
    raw_meta = payload_dict.get("metadata")
    metadata = dict(raw_meta) if isinstance(raw_meta, dict) else {}
    schema_version = payload_dict.get("schema_version", SCHEMA_VERSION)

    if fmt_norm == "generic":
        return {
            "schema_version": schema_version,
            "event": event,
            "repo_id": repo_id,
            "epic": epic,
            "card": card,
            "actor": actor,
            "summary": summary,
            "timestamp": timestamp,
            "metadata": metadata,
        }

    if fmt_norm == "zapier":
        return {
            "schema_version": schema_version,
            "source": "eos",
            "event": event,
            "repo_id": repo_id,
            "epic": str(epic or ""),
            "card": str(card or ""),
            "actor": str(actor or ""),
            "summary": summary,
            "timestamp": timestamp,
            "metadata_json": json.dumps(metadata, sort_keys=True, ensure_ascii=False, default=str),
        }

    scope_parts = [p for p in (repo_id or "eos", str(epic) if epic else "", str(card) if card else "") if p]
    scope_str = "/".join(scope_parts)

    if fmt_norm == "ifttt":
        return {
            "value1": f"[EOS] {event}",
            "value2": summary or event,
            "value3": scope_str,
        }

    if fmt_norm == "slack":
        def _escape_slack_mrkdwn(txt: str) -> str:
            return str(txt).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        headline = f"[EOS] {event}: {summary}" if summary else f"[EOS] {event}"
        if scope_str:
            headline = f"{headline} ({scope_str})"
        safe_event = _escape_slack_mrkdwn(event)
        safe_summary = _escape_slack_mrkdwn(summary)
        section_text = f"*[EOS]* `{safe_event}`\n{safe_summary}" if safe_summary else f"*[EOS]* `{safe_event}`"
        if len(section_text) > 3000:
            section_text = section_text[:2997] + "..."
        meta_bits = [f"Repo/Scope: `{_escape_slack_mrkdwn(scope_str)}`"] if scope_str else []
        if actor:
            meta_bits.append(f"Actor: `{_escape_slack_mrkdwn(actor)}`")
        meta_bits.append(f"At: `{_escape_slack_mrkdwn(timestamp)}`")
        blocks: list[dict[str, Any]] = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": section_text,
                },
            },
            {
                "type": "context",
                "elements": [{"type": "mrkdwn", "text": " | ".join(meta_bits)[:3000]}],
            },
        ]
        return {"text": headline, "blocks": blocks}

    # discord
    parts = [f"**[EOS]** `{event}`"]
    if scope_str:
        parts.append(f"(`{scope_str}`)")
    if actor:
        parts.append(f"by `{actor}`")
    if summary:
        parts.append(f"— {summary}")
    content = " ".join(parts)[:2000]
    return {"content": content}


class _SSRFGuardedRedirectHandler(urllib.request.HTTPRedirectHandler):
    """HTTP 3xx redirect handler that re-validates every redirect target against SSRF rules."""

    max_repeats = 2
    max_redirections = MAX_REDIRECTS

    def __init__(
        self,
        *,
        allow_private: bool = False,
        pinned_ips: dict[str, str] | None = None,
    ) -> None:
        self.allow_private = allow_private
        self.pinned_ips = pinned_ips if pinned_ips is not None else {}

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
            cleaned, ips = resolve_and_validate_webhook_url(
                newurl,
                allow_private=self.allow_private,
                resolve_dns=True,
            )
            host = (urllib.parse.urlsplit(cleaned).hostname or "").strip().lower().rstrip(".")
            if host and ips:
                self.pinned_ips[host] = ips[0]
        except Exception:
            if fp is not None:
                try:
                    fp.close()
                except Exception:
                    pass
            raise
        next_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if next_req is not None:
            sensitive_hdrs = {
                "authorization",
                "cookie",
                "x-api-key",
                "x-eos-signature",
                "x-eos-signature-256",
            }
            for hdr_map in (next_req.headers, getattr(next_req, "unredirected_hdrs", {})):
                for hdr_key in list(hdr_map.keys()):
                    if hdr_key.lower() in sensitive_hdrs:
                        next_req.remove_header(hdr_key)
        return next_req


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection that connects directly to a pre-validated IP to prevent DNS-rebinding TOCTOU."""

    def __init__(
        self,
        host: str,
        port: int | None = None,
        *,
        pinned_ip: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(host, port=port, **kwargs)
        self._pinned_ip = pinned_ip

    def connect(self) -> None:
        connect_host = self._pinned_ip or self.host
        sock = socket.create_connection((connect_host, self.port), self.timeout, self.source_address)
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
        allow_private: bool = False,
        pinned_ips: dict[str, str] | None = None,
    ) -> None:
        super().__init__(context=context)
        self._allow_private = allow_private
        self._pinned_ips = pinned_ips if pinned_ips is not None else {}

    def https_open(self, req: urllib.request.Request) -> Any:
        parsed = urllib.parse.urlsplit(req.full_url)
        host = (parsed.hostname or "").strip().lower().rstrip(".")
        if host and host not in self._pinned_ips:
            _, ips = resolve_and_validate_webhook_url(
                req.full_url,
                allow_private=self._allow_private,
                resolve_dns=True,
            )
            if ips:
                self._pinned_ips[host] = ips[0]
        pinned_ip = self._pinned_ips.get(host)

        def _make_conn(conn_host: str, timeout: float = socket._GLOBAL_DEFAULT_TIMEOUT, **kw: Any) -> _PinnedHTTPSConnection:  # type: ignore[assignment]
            return _PinnedHTTPSConnection(
                conn_host,
                timeout=timeout,
                context=self._context,
                pinned_ip=pinned_ip,
                **kw,
            )

        return self.do_open(_make_conn, req)


def _build_ssrf_safe_opener(
    *,
    allow_private: bool = False,
    pinned_ips: dict[str, str] | None = None,
) -> urllib.request.OpenerDirector:
    """Build an ``OpenerDirector`` supporting only HTTPS + IP-pinned DNS + SSRF-validated redirects."""
    ip_map = dict(pinned_ips) if pinned_ips else {}
    opener = urllib.request.OpenerDirector()
    ssl_ctx = ssl.create_default_context()
    opener.add_handler(urllib.request.UnknownHandler())
    opener.add_handler(_PinnedSSRFHTTPSHandler(context=ssl_ctx, allow_private=allow_private, pinned_ips=ip_map))
    opener.add_handler(urllib.request.HTTPDefaultErrorHandler())
    opener.add_handler(_SSRFGuardedRedirectHandler(allow_private=allow_private, pinned_ips=ip_map))
    opener.add_handler(urllib.request.HTTPErrorProcessor())
    return opener


def _sanitize_error_message(exc: BaseException, raw_url: str, redacted_url: str) -> str:
    msg = str(exc) or type(exc).__name__
    if raw_url:
        msg = msg.replace(raw_url, redacted_url)
    try:
        parsed = urllib.parse.urlsplit(raw_url)
        if parsed.path and parsed.path != "/":
            msg = msg.replace(parsed.path, "/<redacted>")
        if parsed.query:
            msg = msg.replace(parsed.query, "<redacted>")
    except ValueError:
        pass
    return msg


def _append_delivery_log(repo_root: Path | str, entries: list[dict[str, Any]]) -> None:
    if not entries:
        return
    log_file = webhook_log_path(repo_root)
    log_dir = log_file.parent
    log_dir.mkdir(parents=True, exist_ok=True)
    if log_file.is_symlink():
        raise WebhookDeliveryError(f"Refusing symlinked webhook log path: {log_file}")

    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(log_file), flags, 0o600)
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
        for entry in entries:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        fh.flush()


def _target_matches_event(target: dict[str, Any], event: str) -> bool:
    events = target.get("events") or []
    return "*" in events or "all" in events or event in events


def dispatch_event(
    repo_root: Path | str,
    event: str,
    payload: dict[str, Any] | None = None,
    *,
    epic: str | None = None,
    card: str | None = None,
    actor: str | None = None,
    summary: str = "",
    metadata: dict[str, Any] | None = None,
    target_id: str | None = None,
    dry_run: bool = False,
    raise_on_error: bool = False,
    config_path: Path | str | None = None,
    opener: Any = None,
) -> dict[str, Any]:
    """Dispatch a SwarmCNS event to matching local webhook targets.

    Strict no-op with zero network calls when no local config exists, webhooks
    are disabled, or no enabled targets match ``event``. Errors are isolated by
    default (``raise_on_error=False``) so core SwarmCNS workflows never fail due to
    outbound webhook issues.
    """
    if isinstance(payload, dict):
        metadata = dict(payload) if metadata is None else {**payload, **metadata}
        if epic is None and (payload.get("epic") or payload.get("epic_id")):
            epic = str(payload.get("epic") or payload.get("epic_id") or "").strip() or None
        if not summary and (payload.get("summary_one_liner") or payload.get("summary")):
            summary = str(payload.get("summary_one_liner") or payload.get("summary") or "").strip()
    clean_event = str(event or "").strip()
    if not clean_event or clean_event not in SUPPORTED_EVENTS:
        err = WebhookValidationError(
            f"Unsupported webhook event {event!r}; expected one of {', '.join(SUPPORTED_EVENTS)}"
        )
        if raise_on_error:
            raise err
        return {
            "ok": False,
            "enabled": False,
            "source": "none",
            "event": clean_event,
            "dispatched": 0,
            "dry_run": bool(dry_run),
            "results": [],
            "error": str(err),
        }

    try:
        cfg = load_webhooks_config(repo_root, config_path=config_path)
    except WebhookError as exc:
        if raise_on_error:
            raise
        return {
            "ok": False,
            "enabled": False,
            "source": "none",
            "event": clean_event,
            "dispatched": 0,
            "dry_run": bool(dry_run),
            "results": [],
            "error": str(exc),
        }

    if not cfg["enabled"] or not cfg["targets"]:
        return {
            "ok": True,
            "enabled": bool(cfg["enabled"]),
            "source": cfg["source"],
            "event": clean_event,
            "dispatched": 0,
            "dry_run": bool(dry_run),
            "results": [],
        }

    enabled_targets = [t for t in cfg["targets"] if t["enabled"]]
    if target_id is not None:
        clean_tid = str(target_id).strip()
        selected = [t for t in enabled_targets if t["id"] == clean_tid]
        if not selected:
            err = WebhookConfigError(f"No enabled webhook target found with id {target_id!r}")
            if raise_on_error:
                raise err
            return {
                "ok": False,
                "enabled": True,
                "source": cfg["source"],
                "event": clean_event,
                "dispatched": 0,
                "dry_run": bool(dry_run),
                "results": [],
                "error": str(err),
            }
        matching_targets = [t for t in selected if _target_matches_event(t, clean_event)]
        # Explicit target_id test/send with custom should still match even if target subscribes to specific events
        if not matching_targets and clean_event == "custom":
            matching_targets = selected
    else:
        matching_targets = [t for t in enabled_targets if _target_matches_event(t, clean_event)]

    if not matching_targets:
        return {
            "ok": True,
            "enabled": True,
            "source": cfg["source"],
            "event": clean_event,
            "dispatched": 0,
            "dry_run": bool(dry_run),
            "results": [],
        }

    timestamp = _utc_iso()
    base_payload = build_event_payload(
        repo_root,
        clean_event,
        epic=epic,
        card=card,
        actor=actor,
        summary=summary,
        metadata=metadata,
        timestamp=timestamp,
    )
    timeout_seconds = float(cfg["timeout_seconds"])

    results: list[dict[str, Any]] = []
    log_entries: list[dict[str, Any]] = []
    first_error: Exception | None = None

    for target in matching_targets:
        tid = target["id"]
        raw_url = target["url"]
        redacted_url = redact_webhook_url(raw_url)
        fmt = target["format"]
        allow_private = bool(target.get("allow_private", cfg["allow_private_urls"]))
        secret_env = target.get("secret_env")
        secret_val = os.environ.get(secret_env, "").strip() if secret_env else ""
        signed = bool(secret_val)

        formatted_payload: dict[str, Any] | None = None
        status_label = "dry_run" if dry_run else "ok"
        http_status: int | None = None
        error_msg: str | None = None
        ok = True

        try:
            if secret_env and not secret_val:
                raise WebhookConfigError(
                    f"Webhook target {tid!r} configures secret_env={secret_env!r}, which is unset or empty (failing closed)."
                )
            formatted_payload = format_payload(fmt, base_payload)
            body_bytes = json.dumps(
                formatted_payload,
                ensure_ascii=False,
                separators=(",", ":"),
                default=str,
            ).encode("utf-8")

            headers: dict[str, str] = {
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": f"EOS-Webhooks/{CNS_VERSION}",
                "X-EOS-Event": clean_event,
            }
            if signed:
                headers["X-SwarmCNS-Signature-256"] = sign_payload(body_bytes, secret_val)

            cleaned_url, resolved_ips = resolve_and_validate_webhook_url(
                raw_url,
                allow_private=allow_private,
                resolve_dns=not dry_run,
            )
            if not dry_run:
                pinned_map: dict[str, str] = {}
                parsed_host = (urllib.parse.urlsplit(cleaned_url).hostname or "").strip().lower().rstrip(".")
                if parsed_host and resolved_ips:
                    pinned_map[parsed_host] = resolved_ips[0]
                active_opener = (
                    opener
                    if opener is not None
                    else _build_ssrf_safe_opener(allow_private=allow_private, pinned_ips=pinned_map)
                )
                req = urllib.request.Request(
                    raw_url,
                    data=body_bytes,
                    headers=headers,
                    method="POST",
                )
                with active_opener.open(req, timeout=timeout_seconds) as resp:
                    code = getattr(resp, "status", None)
                    if code is None and hasattr(resp, "getcode"):
                        code = resp.getcode()
                    http_status = int(code) if code is not None else 200
                    if http_status < 200 or http_status >= 300:
                        raise WebhookDeliveryError(f"Unexpected HTTP status {http_status}")
        except urllib.error.HTTPError as exc:
            ok = False
            status_label = "error"
            http_status = int(getattr(exc, "code", 0) or 0) or None
            error_msg = _sanitize_error_message(exc, raw_url, redacted_url)
            if first_error is None:
                first_error = WebhookDeliveryError(f"Webhook {tid!r} HTTP {http_status}: {error_msg}")
        except (WebhookError, urllib.error.URLError, OSError, ValueError, TypeError) as exc:
            ok = False
            status_label = "error"
            error_msg = _sanitize_error_message(exc, raw_url, redacted_url)
            if first_error is None:
                first_error = exc if isinstance(exc, WebhookError) else WebhookDeliveryError(error_msg)

        result_item: dict[str, Any] = {
            "target_id": tid,
            "format": fmt,
            "redacted_url": redacted_url,
            "status": status_label,
            "ok": ok,
            "http_status": http_status,
            "signed": signed,
            "dry_run": bool(dry_run),
            "error": error_msg,
        }
        if dry_run:
            result_item["payload"] = formatted_payload
        results.append(result_item)

        log_entries.append({
            "timestamp": timestamp,
            "event": clean_event,
            "target_id": tid,
            "format": fmt,
            "redacted_url": redacted_url,
            "status": status_label,
            "http_status": http_status,
            "signed": signed,
            "dry_run": bool(dry_run),
            "epic": base_payload["epic"],
            "card": base_payload["card"],
            "error": error_msg,
        })

    try:
        _append_delivery_log(repo_root, log_entries)
    except (OSError, WebhookError) as exc:
        if raise_on_error and first_error is None:
            raise WebhookDeliveryError(f"Failed to append webhook log: {exc}") from exc

    if raise_on_error and first_error is not None:
        raise first_error

    all_ok = all(item["ok"] for item in results)
    return {
        "ok": all_ok,
        "enabled": True,
        "source": cfg["source"],
        "event": clean_event,
        "dispatched": len(results),
        "dry_run": bool(dry_run),
        "results": results,
    }


def read_recent_deliveries(repo_root: Path | str, *, limit: int = 50) -> list[dict[str, Any]]:
    """Read recent redacted delivery log entries from ``.eos-local/webhook_log.jsonl``."""
    log_file = webhook_log_path(repo_root)
    if not log_file.is_file() or log_file.is_symlink():
        return []
    try:
        lines = log_file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    entries: list[dict[str, Any]] = []
    tail = lines[-max(1, min(int(limit), MAX_LOG_READ_LINES)):] if limit > 0 else []
    for line in tail:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            entries.append(obj)
    return entries


def webhooks_status(
    repo_root: Path | str,
    *,
    config_path: Path | str | None = None,
    limit: int = MAX_LOG_READ_LINES,
) -> dict[str, Any]:
    """Return redacted webhook target summaries and delivery statistics with zero network calls."""
    config_error: str | None = None
    try:
        cfg = load_webhooks_config(repo_root, config_path=config_path)
    except WebhookError as exc:
        cfg = _default_config(source="none", config_path=None)
        config_error = str(exc)

    target_summaries: list[dict[str, Any]] = []
    for target in cfg["targets"]:
        secret_env = target.get("secret_env")
        target_summaries.append({
            "id": target["id"],
            "format": target["format"],
            "redacted_url": redact_webhook_url(target["url"]),
            "events": list(target["events"]),
            "enabled": bool(target["enabled"]),
            "has_secret_env": bool(secret_env),
            "secret_env_set": bool(secret_env and os.environ.get(secret_env, "")),
        })

    entries = read_recent_deliveries(repo_root, limit=limit)
    total = len(entries)
    ok_count = sum(1 for e in entries if e.get("status") == "ok")
    error_count = sum(1 for e in entries if e.get("status") == "error")
    dry_run_count = sum(1 for e in entries if e.get("status") == "dry_run")
    last_delivery_at = entries[-1].get("timestamp") if entries else None

    out: dict[str, Any] = {
        "enabled": bool(cfg["enabled"]),
        "source": cfg["source"],
        "timeout_seconds": cfg["timeout_seconds"],
        "allow_private_urls": bool(cfg["allow_private_urls"]),
        "targets": target_summaries,
        "deliveries": {
            "total": total,
            "ok": ok_count,
            "error": error_count,
            "dry_run": dry_run_count,
            "last_delivery_at": last_delivery_at,
        },
    }
    if config_error is not None:
        out["error"] = config_error
    return out


__all__ = [
    "DEFAULT_TIMEOUT_SECONDS",
    "MAX_REDIRECTS",
    "MAX_TIMEOUT_SECONDS",
    "MIN_TIMEOUT_SECONDS",
    "SCHEMA_VERSION",
    "SUPPORTED_EVENTS",
    "SUPPORTED_FORMATS",
    "WebhookConfigError",
    "WebhookDeliveryError",
    "WebhookError",
    "WebhookSSRFError",
    "WebhookValidationError",
    "assert_local_only_config_path",
    "build_event_payload",
    "dispatch_event",
    "format_payload",
    "load_webhooks_config",
    "local_webhooks_path",
    "read_recent_deliveries",
    "redact_webhook_url",
    "sign_payload",
    "user_webhooks_path",
    "validate_webhook_url",
    "webhook_log_path",
    "webhooks_status",
]
