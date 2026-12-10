#!/usr/bin/env python3
"""Zero-network observability & CI failure intake normalizers and secret scrubbers.

100% pure Python 3.9+ stdlib with ZERO network imports: operates strictly offline
on exported JSON payloads (``sentry``, ``datadog``, ``ci-log``) or raw failing
CI log text (``ci-log``) and scrubs sensitive headers, cookies, DSNs, DB URLs,
tokens, PII, and host home paths before card rendering or snapshot pinning.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "epic.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import eos_security  # noqa: E402
import epic as epic_mod  # noqa: E402

OBSERVABILITY_PROVIDERS: tuple[str, ...] = ("sentry", "datadog", "ci-log")

MAX_STACK_FRAMES: int = 10
MAX_CI_SIG_LINES: int = 25
MAX_LOG_EXCERPT_CHARS: int = 3000

# ---------------------------------------------------------------------------
# Secret, Header, DSN, DB-URL, Token & Host-Path Patterns
# ---------------------------------------------------------------------------

_DSN_USERINFO_RE = re.compile(
    r"\bhttps?://(?!\[REDACTED_)"
    r"(?:[^/\s:@\"'<>]+(?::[^/\s@\"'<>]+)?|:[^/\s@\"'<>]+)"
    r"@([A-Za-z0-9.-]+(?::\d{1,5})?(?:/[^\s\"'`<>)]*)?)",
    re.IGNORECASE,
)

_DB_URL_CREDS_RE = re.compile(
    r"\b(postgres(?:ql)?|mysql|mariadb|redis|rediss|mongodb(?:\+srv)?|amqps?|mssql|cockroachdb|clickhouse)://"
    r"(?!\[REDACTED_)"
    r"(?:[^/\s:@\"'<>]+(?::[^/\s@\"'<>]+)?|:[^/\s@\"'<>]+)"
    r"@([^\s\"'`<>)]+)",
    re.IGNORECASE,
)

_AUTH_HEADER_RE = re.compile(
    r"(?im)(\b(?:authorization|proxy-authorization)[ \t]*[:=][ \t]*)"
    r"(?!\[REDACTED_|\"\[REDACTED_|null\b|None\b|(?:bearer|basic|token|digest|api-key|apikey)[ \t]+\[REDACTED_)"
    r"(?:(?:bearer|basic|token|digest|api-key|apikey)[ \t]+)?([^\s\r\n;,\"'][^\r\n;,\"']{3,})"
)

_BEARER_TOKEN_RE = re.compile(
    r"(?i)\b(Bearer[ \t]+)(?!\[REDACTED_)([A-Za-z0-9._~+/=-]{10,})"
)

_COOKIE_HEADER_RE = re.compile(
    r"(?im)(\b(?:set-cookie|cookie)[ \t]*[:=][ \t]*)"
    r"(?!\[REDACTED_|\"\[REDACTED_|null\b|None\b|false\b|true\b|\{\s*\}|\[\s*\])"
    r"([^\s\r\n][^\r\n]{3,})"
)

_SENSITIVE_HEADER_RE = re.compile(
    r"(?im)(\b(?:x-api-key|x-auth-token|x-sentry-auth|dd-api-key|dd-application-key|x-csrf-token|x-xsrf-token|x-session-token)[ \t]*[:=][ \t]*)"
    r"(?!\[REDACTED_|\"\[REDACTED_|null\b|None\b)([^\s\r\n,;][^\r\n,;]{3,})"
)

_SENTRY_TOKEN_RE = re.compile(r"\bsntry[suo]_[A-Za-z0-9_=-]{8,}\b")

_OBS_ENV_TOKEN_RE = re.compile(
    r"(?im)(\b(?:dd_api_key|dd_app_key|dd_application_key|sentry_auth_token|sentry_dsn|database_url)[ \t]*[:=][ \t]*)"
    r"(?!\[REDACTED_|\"\[REDACTED_|null\b|None\b)([^\s,;\"']{8,})"
)

_HOST_HOME_POSIX_RE = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+(?=/|\b)")
_HOST_HOME_WIN_RE = re.compile(r"\b[A-Za-z]:\\Users\\[A-Za-z0-9._-]+(?=\\|\b)")

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b"
)
_IP_ASSIGN_RE = re.compile(
    r"(?im)(\b(?:ip_address|client_ip|remote_addr|x-forwarded-for|x-real-ip)[ \t]*[:=][ \t]*)"
    r"(?!\[REDACTED_)([0-9a-fA-F:.]{3,})"
)
_IPV6_CAND_RE = re.compile(r"(?<![A-Za-z0-9:])(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}(?:%[A-Za-z0-9._-]+)?(?![A-Za-z0-9:])")


def _scrub_ipv6_match(m: re.Match[str]) -> str:
    tok = m.group(0)
    base = tok.split("%", 1)[0]
    if base.count(":") < 2:
        return tok
    try:
        addr = ipaddress.ip_address(base)
    except ValueError:
        return tok
    if addr.version != 6 or str(addr) == "::1":
        return tok
    return "[REDACTED_IP]"
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PHONE_US_RE = re.compile(
    r"(?<![\d-])(?:\+?1[-.\s])?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?![\d-])"
)
_PHONE_INTL_RE = re.compile(
    r"(?<![\w-])\+[1-9]\d{0,2}[-.\s]\d{2,4}[-.\s]\d{3,4}[-.\s]\d{3,4}(?![\w-])"
)
_ADDRESS_RE = re.compile(
    r"(?i)\b\d{1,5}\s+(?:[A-Za-z0-9.]+\s+){1,3}"
    r"(?:Street|St\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|Road|Rd\.?|Drive|Dr\.?|Lane|Ln\.?|Way|Court|Ct\.?|Parkway|Pkwy\.?|Terrace|Ter\.?)\b"
)
_CREDIT_CARD_RE = re.compile(
    r"(?<![\dA-Fa-f-])(?:4\d{3}[ -]?\d{4}[ -]?\d{4}[ -]?\d{1,7}"
    r"|5[1-5]\d{2}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}"
    r"|2(?:2[2-9]\d|[3-6]\d{2}|7[01]\d|720)[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}"
    r"|3[47]\d{2}[ -]?\d{6}[ -]?\d{5}"
    r"|6(?:011|5\d{2})[ -]?\d{4}[ -]?\d{4}[ -]?\d{4})(?![\dA-Fa-f-])"
)


def _luhn_ok(raw_digits: str) -> bool:
    digits = [int(ch) for ch in raw_digits if ch.isdigit()]
    if not (13 <= len(digits) <= 19):
        return False
    total = 0
    for idx, val in enumerate(reversed(digits)):
        if idx % 2 == 1:
            doubled = val * 2
            total += doubled - 9 if doubled > 9 else doubled
        else:
            total += val
    return total % 10 == 0
_GENERIC_SECRET_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-(?:proj-|ant-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[0-9A-Za-z]{16,}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\blin_api_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\b(?:ntn|secret)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |ENCRYPTED )?PRIVATE KEY-----"),
)

# Patterns exported for fail-closed detection in bridge.scan_text_for_pii / _mask_pii_text.
OBSERVABILITY_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("dsn_credentials", _DSN_USERINFO_RE),
    ("db_url_credentials", _DB_URL_CREDS_RE),
    ("http_auth_header", _AUTH_HEADER_RE),
    ("http_auth_header", _BEARER_TOKEN_RE),
    ("http_cookie_header", _COOKIE_HEADER_RE),
    ("http_api_key_header", _SENSITIVE_HEADER_RE),
    ("secret_token", _SENTRY_TOKEN_RE),
    ("secret_token", _OBS_ENV_TOKEN_RE),
)

# Structured keys always stripped before card rendering or snapshot pinning.
_ALWAYS_STRIP_KEYS: frozenset[str] = frozenset(
    {
        "cookies",
        "cookie",
        "set-cookie",
        "set_cookie",
        "authorization",
        "proxy-authorization",
        "x-api-key",
        "x-auth-token",
        "x-sentry-auth",
        "dd-api-key",
        "dd-application-key",
        "dd_api_key",
        "dd_app_key",
        "dd_application_key",
        "x-csrf-token",
        "x-xsrf-token",
        "x-session-token",
        "x-forwarded-for",
        "x-real-ip",
        "ip_address",
        "client_ip",
        "remote_addr",
        "password",
        "passwd",
        "secret",
        "secret_key",
        "api_key",
        "apikey",
        "access_token",
        "refresh_token",
        "auth_token",
        "client_secret",
        "private_key",
        "session_id",
        "sessionid",
        "ssn",
    }
)

# Keys stripped specifically inside ``request`` objects (so tag names like ``env`` remain intact).
_REQUEST_STRIP_KEYS: frozenset[str] = frozenset({"cookies", "env", "environ", "data"})
_USER_STRIP_KEYS: frozenset[str] = frozenset({"email", "ip_address", "ip", "phone", "phone_number"})
_PAIR_SENSITIVE_KEYS: frozenset[str] = _ALWAYS_STRIP_KEYS | _USER_STRIP_KEYS

_URL_RE = re.compile(
    r"^(https?)://([A-Za-z0-9.-]+(?::\d{1,5})?)(/[^#\s]*)?(?:\?([^#\s]*))?(?:#[^\s]*)?$",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# CI Log Failure Signature Extraction
# ---------------------------------------------------------------------------

_ISO_TS_PREFIX_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\s+"
)
_GHA_GROUP_RE = re.compile(r"^##\[(?:group|endgroup)\]")

_CI_FAILURE_PATTERNS: tuple[re.Pattern[str], ...] = (
    # pytest
    re.compile(r"^(?:FAILED|ERROR)\s+\S+"),
    re.compile(r"^E\s+(?:AssertionError|assert\b|\S+Error|\S+Exception)\b"),
    re.compile(r"^=+\s*(?:FAILURES|ERRORS|short test summary info)\s*=+$"),
    # Jest / Vitest
    re.compile(r"^\s*FAIL\s+\S+"),
    re.compile(r"^\s*●\s+.+"),
    re.compile(r"^\s*(?:Expected|Received|AssertionError|TypeError|ReferenceError):"),
    # Go
    re.compile(r"^---\s+FAIL:\s+\S+"),
    re.compile(r"^FAIL\s+\S+"),
    re.compile(r"^panic:\s+.+"),
    # Rust
    re.compile(r"^error(?:\[E\d+\])?:\s+.+"),
    re.compile(r"^test\s+\S+\s+\.\.\.\s+FAILED$"),
    re.compile(r"^thread\s+'.+?'\s+panicked at\s+.+"),
    # Python tracebacks
    re.compile(r"^Traceback \(most recent call last\):$"),
    re.compile(r'^\s+File "[^"]+", line \d+, in \S+'),
    re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception):\s+.+"),
    # Generic CI markers
    re.compile(r"^##\[error\]"),
    re.compile(r"^(?:ERROR|FATAL):\s+.+"),
    re.compile(r"^Process completed with exit code [1-9]\d*"),
)

_CI_ACCEPTANCE_SIGNAL_RE = re.compile(
    r"(?:FAILED|FAIL\b|--- FAIL:|error\[E\d+\]|Traceback \(most recent call last\)|"
    r"AssertionError|Exception:|Error:|panic:|panicked at|##\[error\]|"
    r"exit code [1-9]|FATAL:|ERROR:)",
    re.IGNORECASE,
)


def _sanitize_text(text: str | None) -> str:
    cleaned = eos_security.sanitize_untrusted_text(text)
    if not cleaned:
        return ""
    return re.sub(
        r"<\s*/\s*(untrusted_external(?:_intake)?)\b",
        r"<\/\1",
        cleaned,
        flags=re.IGNORECASE,
    )


def _normalize_url(url: str) -> str:
    clean = _sanitize_text(url).strip()
    if not clean or any(ch.isspace() for ch in clean):
        return ""
    m = _URL_RE.match(clean)
    if not m:
        return ""
    scheme = m.group(1).lower()
    host = m.group(2).lower()
    if not host or host.startswith(".") or ".." in host:
        return ""
    path = (m.group(3) or "").rstrip("/")
    query = f"?{m.group(4)}" if m.group(4) else ""
    return f"{scheme}://{host}{path}{query}"


def scrub_observability_text(text: str | None, *, scrub_pii: bool = True) -> str:
    """Scrub DSN userinfo, DB URL credentials, HTTP auth/cookie headers, tokens, host paths, and optional PII."""
    if text is None:
        return ""
    out = str(text)
    # 1. URLs with embedded credentials / DSNs before email regex can misparse '@'
    out = _DSN_USERINFO_RE.sub(lambda m: f"https://[REDACTED_DSN]@{m.group(1)}", out)
    out = _DB_URL_CREDS_RE.sub(lambda m: f"{m.group(1).lower()}://[REDACTED_CREDENTIALS]@{m.group(2)}", out)
    # 2. HTTP auth, cookie, and observability API key headers
    out = _AUTH_HEADER_RE.sub(r"\1[REDACTED_HEADER]", out)
    out = _BEARER_TOKEN_RE.sub(r"\1[REDACTED_TOKEN]", out)
    out = _COOKIE_HEADER_RE.sub(r"\1[REDACTED_HEADER]", out)
    out = _SENSITIVE_HEADER_RE.sub(r"\1[REDACTED_HEADER]", out)
    # 3. Sentry/Datadog tokens and host home directories
    out = _SENTRY_TOKEN_RE.sub("[REDACTED_TOKEN]", out)
    out = _OBS_ENV_TOKEN_RE.sub(r"\1[REDACTED_TOKEN]", out)
    out = _HOST_HOME_POSIX_RE.sub("[REDACTED_HOME]", out)
    out = _HOST_HOME_WIN_RE.sub("[REDACTED_HOME]", out)

    if scrub_pii:
        out = _IP_ASSIGN_RE.sub(r"\1[REDACTED_IP]", out)
        out = _IPV4_RE.sub(
            lambda m: m.group(0) if m.group(0) in ("127.0.0.1", "0.0.0.0") else "[REDACTED_IP]",
            out,
        )
        out = _IPV6_CAND_RE.sub(_scrub_ipv6_match, out)
        out = _EMAIL_RE.sub("[REDACTED_EMAIL]", out)
        out = _SSN_RE.sub("[REDACTED_SSN]", out)
        out = _CREDIT_CARD_RE.sub(
            lambda m: "[REDACTED_CARD]" if _luhn_ok(m.group(0)) else m.group(0),
            out,
        )
        out = _PHONE_US_RE.sub("[REDACTED_PHONE]", out)
        out = _PHONE_INTL_RE.sub("[REDACTED_PHONE]", out)
        out = _ADDRESS_RE.sub("[REDACTED_ADDRESS]", out)
        for pat in _GENERIC_SECRET_RES:
            out = pat.sub("[REDACTED_TOKEN]", out)
    return out


def scrub_observability_payload(
    payload: Any,
    *,
    scrub_pii: bool = True,
    _parent_key: str = "",
) -> Any:
    """Deep-copy ``payload`` stripping sensitive structured keys and scrubbing strings."""
    if payload is None or isinstance(payload, (bool, int, float)):
        return payload
    if isinstance(payload, str):
        return scrub_observability_text(payload, scrub_pii=scrub_pii)
    if isinstance(payload, list):
        cleaned_list: list[Any] = []
        for entry in payload:
            # Handle Sentry-style [["Authorization", "Bearer ..."], ...] or [{"key": k, "value": v}]
            if (
                isinstance(entry, list)
                and len(entry) == 2
                and isinstance(entry[0], str)
                and entry[0].strip().lower() in _PAIR_SENSITIVE_KEYS
            ):
                continue
            if (
                isinstance(entry, dict)
                and isinstance(entry.get("key"), str)
                and entry["key"].strip().lower() in _PAIR_SENSITIVE_KEYS
            ):
                continue
            cleaned_list.append(scrub_observability_payload(entry, scrub_pii=scrub_pii, _parent_key=_parent_key))
        return cleaned_list
    if isinstance(payload, dict):
        out: dict[str, Any] = {}
        parent_low = _parent_key.strip().lower()
        for raw_k, raw_v in payload.items():
            key_str = str(raw_k)
            k_low = key_str.strip().lower()
            if k_low in _ALWAYS_STRIP_KEYS:
                continue
            if parent_low == "request" and k_low in _REQUEST_STRIP_KEYS:
                continue
            if parent_low == "user" and k_low in _USER_STRIP_KEYS:
                continue
            if k_low == "email" and scrub_pii:
                continue
            if k_low == "dsn" and isinstance(raw_v, str):
                out[key_str] = scrub_observability_text(raw_v, scrub_pii=scrub_pii)
                continue
            out[key_str] = scrub_observability_payload(raw_v, scrub_pii=scrub_pii, _parent_key=k_low)
        return out
    return scrub_observability_text(str(payload), scrub_pii=scrub_pii)


def _extract_label_names(raw_labels: Any) -> list[str]:
    names: list[str] = []
    if isinstance(raw_labels, str):
        for part in raw_labels.split(","):
            clean = " ".join(_sanitize_text(part).splitlines()).strip()
            if clean and clean not in names:
                names.append(clean)
            if len(names) >= 20:
                break
        return names
    if isinstance(raw_labels, dict):
        for k, v in list(raw_labels.items())[:15]:
            clean_k = " ".join(_sanitize_text(str(k or "")).splitlines()).strip()
            clean_v = " ".join(_sanitize_text(str(v or "")).splitlines()).strip()
            if clean_k and clean_v:
                lbl = f"{clean_k}:{clean_v}"
                if lbl not in names:
                    names.append(lbl)
        return names
    if not isinstance(raw_labels, list):
        return names
    for item in raw_labels[:20]:
        if isinstance(item, list) and len(item) == 2:
            raw_name = f"{item[0]}:{item[1]}"
        elif isinstance(item, dict):
            if "key" in item and "value" in item:
                raw_name = f"{item['key']}:{item['value']}"
            else:
                raw_name = item.get("name") or item.get("key") or ""
        else:
            raw_name = item
        clean = " ".join(_sanitize_text(str(raw_name or "")).splitlines()).strip()
        if clean and clean not in names:
            names.append(clean)
    return names


def _map_obs_severity(raw_level: Any, raw_priority: Any, labels: list[str]) -> str | None:
    low_labels = {lbl.lower() for lbl in labels}
    for candidate in (raw_priority, raw_level):
        val = str(candidate or "").strip().lower()
        if val in ("fatal", "critical", "emergency", "p0", "sev0", "sev-0", "1", "urgent", "highest", "blocker"):
            return "P0"
        if val in ("error", "err", "high", "p1", "sev1", "sev-1", "2"):
            return "P1"
        if val in ("warning", "warn", "medium", "normal", "p2", "sev2", "sev-2", "3"):
            return "P2"
        if val in ("info", "debug", "low", "lowest", "trivial", "minor", "p3", "sev3", "sev-3", "4"):
            return "P3"
    for sev_vals, mapped in (
        (("p0", "sev0", "critical", "fatal"), "P0"),
        (("p1", "sev1", "error", "high"), "P1"),
        (("p2", "sev2", "warning", "medium"), "P2"),
        (("p3", "sev3", "info", "low"), "P3"),
    ):
        if any(lbl in low_labels for lbl in sev_vals):
            return mapped
    return None


def _build_snapshot_payload(raw_item: Any, *, is_text: bool = False) -> tuple[bytes, str]:
    """Always scrub aggressively (including PII) before writing any snapshot bytes."""
    if is_text:
        scrubbed_txt = scrub_observability_text(str(raw_item), scrub_pii=True)
        return (scrubbed_txt.rstrip("\n") + "\n").encode("utf-8"), "text"
    scrubbed_obj = scrub_observability_payload(raw_item, scrub_pii=True)
    return (json.dumps(scrubbed_obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"), "json"


# ---------------------------------------------------------------------------
# Sentry Normalizer
# ---------------------------------------------------------------------------


def _format_sentry_frames(frames: Any) -> list[str]:
    if not isinstance(frames, list) or not frames:
        return []
    lines: list[str] = []
    for frame in frames[-MAX_STACK_FRAMES:]:
        if not isinstance(frame, dict):
            continue
        fname = str(frame.get("filename") or frame.get("abs_path") or frame.get("module") or "<unknown>").strip()
        lineno = frame.get("lineno")
        fn = str(frame.get("function") or "<anonymous>").strip()
        loc = f"{fname}:{lineno}" if lineno is not None else fname
        entry = f"  at {loc} in {fn}"
        ctx = str(frame.get("context_line") or "").strip()
        if ctx:
            entry += f" :: {ctx[:160]}"
        lines.append(entry)
    return lines


def normalize_sentry_item(raw: dict[str, Any], raw_unscrubbed: dict[str, Any] | None = None) -> dict[str, Any]:
    """Normalize a scrubbed Sentry issue, event, or webhook payload into a thin bug item."""
    scrubbed = scrub_observability_payload(raw, scrub_pii=False)
    ext_id = str(
        scrubbed.get("shortId")
        or scrubbed.get("id")
        or scrubbed.get("eventID")
        or scrubbed.get("event_id")
        or ""
    ).strip()

    metadata = scrubbed.get("metadata") if isinstance(scrubbed.get("metadata"), dict) else {}
    logentry = scrubbed.get("logentry") if isinstance(scrubbed.get("logentry"), dict) else {}
    exc_block = scrubbed.get("exception")
    exc_values: list[dict[str, Any]] = []
    if isinstance(exc_block, dict) and isinstance(exc_block.get("values"), list):
        exc_values = [v for v in exc_block["values"] if isinstance(v, dict)]
    elif isinstance(exc_block, dict):
        exc_values = [exc_block]

    entries = scrubbed.get("entries")
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            etype = str(entry.get("type") or "").strip().lower()
            edata = entry.get("data") if isinstance(entry.get("data"), dict) else {}
            if etype == "exception" and not exc_values:
                if isinstance(edata.get("values"), list):
                    exc_values = [v for v in edata["values"] if isinstance(v, dict)]
                elif edata:
                    exc_values = [edata]
            elif etype == "message" and not logentry and edata:
                logentry = edata

    first_exc = exc_values[0] if exc_values else {}
    exc_type = str(first_exc.get("type") or metadata.get("type") or "").strip()
    exc_val = str(first_exc.get("value") or metadata.get("value") or "").strip()
    exc_summary = f"{exc_type}: {exc_val}".strip(": ") if (exc_type or exc_val) else ""

    raw_title = str(
        scrubbed.get("title")
        or metadata.get("title")
        or exc_summary
        or logentry.get("formatted")
        or logentry.get("message")
        or scrubbed.get("message")
        or scrubbed.get("culprit")
        or ""
    )
    title = " ".join(_sanitize_text(raw_title).splitlines()).strip()
    if not ext_id or not title:
        raise epic_mod.EosError("Sentry payload requires an issue/event ID and title/exception")

    level = str(scrubbed.get("level") or "").strip().lower()
    prio = str(scrubbed.get("priority") or "").strip()
    ext_status = str(scrubbed.get("status") or "unresolved").strip() or "unresolved"
    is_closed = ext_status.lower() in ("resolved", "ignored", "muted", "archived", "closed", "done")
    labels = _extract_label_names(scrubbed.get("tags"))
    if "bug" not in {lbl.lower() for lbl in labels}:
        labels.insert(0, "bug")

    culprit = str(scrubbed.get("culprit") or "").strip()
    desc_lines: list[str] = []
    if scrubbed.get("description"):
        desc_lines.append(str(scrubbed["description"]).strip())
    if culprit:
        desc_lines.append(f"Culprit: {culprit}")
    if level:
        desc_lines.append(f"Level: {level}")
    if exc_summary and exc_summary not in title:
        desc_lines.append(f"Exception: {exc_summary}")
    for exc_obj in exc_values[:3]:
        st = exc_obj.get("stacktrace") if isinstance(exc_obj.get("stacktrace"), dict) else {}
        frames = _format_sentry_frames(st.get("frames"))
        if frames:
            desc_lines.append("Stacktrace (tail frames):")
            desc_lines.extend(frames)
            break
    if labels:
        desc_lines.append("Tags: " + ", ".join(labels[:10]))

    url = _normalize_url(str(scrubbed.get("permalink") or scrubbed.get("url") or scrubbed.get("web_url") or ""))
    snap_bytes, snap_fmt = _build_snapshot_payload(raw_unscrubbed if raw_unscrubbed is not None else raw, is_text=False)
    return {
        "provider": "sentry",
        "external_id": ext_id,
        "title": title,
        "description": "\n".join(line for line in desc_lines if line).strip(),
        "external_status": ext_status,
        "is_closed": is_closed,
        "priority": prio or level,
        "severity": _map_obs_severity(level, prio, labels),
        "labels": labels,
        "external_url": url,
        "crm_fields": {},
        "extra_pii_text": "",
        "scrubbed_snapshot_bytes": snap_bytes,
        "scrubbed_snapshot_format": snap_fmt,
    }


# ---------------------------------------------------------------------------
# Datadog Normalizer
# ---------------------------------------------------------------------------


def normalize_datadog_item(raw: dict[str, Any], raw_unscrubbed: dict[str, Any] | None = None) -> dict[str, Any]:
    """Normalize a scrubbed Datadog Error Tracking, Monitor, or Log alert JSON payload."""
    scrubbed = scrub_observability_payload(raw, scrub_pii=False)
    attrs = scrubbed.get("attributes") if isinstance(scrubbed.get("attributes"), dict) else {}
    nested_attrs = attrs.get("attributes") if isinstance(attrs.get("attributes"), dict) else {}
    err_obj = (
        attrs.get("error")
        if isinstance(attrs.get("error"), dict)
        else (nested_attrs.get("error") if isinstance(nested_attrs.get("error"), dict) else scrubbed.get("error"))
    )
    if not isinstance(err_obj, dict):
        err_obj = {}

    ext_id = str(
        scrubbed.get("id")
        or scrubbed.get("aggregation_key")
        or scrubbed.get("alert_id")
        or scrubbed.get("event_id")
        or scrubbed.get("monitor_id")
        or attrs.get("aggregation_key")
        or ""
    ).strip()

    err_kind = str(err_obj.get("kind") or err_obj.get("type") or "").strip()
    err_msg = str(err_obj.get("message") or "").strip()
    err_title = f"{err_kind}: {err_msg}".strip(": ") if (err_kind or err_msg) else ""

    raw_title = str(
        scrubbed.get("title")
        or scrubbed.get("alert_title")
        or attrs.get("title")
        or err_title
        or attrs.get("message")
        or scrubbed.get("message")
        or ""
    )
    first_title_line = raw_title.splitlines()[0] if raw_title.splitlines() else raw_title
    title = " ".join(_sanitize_text(first_title_line).splitlines()).strip()
    if not ext_id or not title:
        raise epic_mod.EosError("Datadog payload requires an id/aggregation_key/alert_id and title/message")

    ext_status = str(
        scrubbed.get("status")
        or scrubbed.get("alert_status")
        or scrubbed.get("alert_transition")
        or attrs.get("status")
        or "open"
    ).strip() or "open"
    is_closed = ext_status.lower() in ("ok", "recovered", "resolved", "ignored", "closed", "done", "archived")

    raw_sev = scrubbed.get("severity") or scrubbed.get("alert_type") or attrs.get("status")
    raw_prio = scrubbed.get("priority") or scrubbed.get("alert_priority") or attrs.get("priority")
    labels = _extract_label_names(scrubbed.get("tags") if scrubbed.get("tags") is not None else attrs.get("tags"))
    if "bug" not in {lbl.lower() for lbl in labels}:
        labels.insert(0, "bug")

    service = str(scrubbed.get("service") or attrs.get("service") or nested_attrs.get("service") or "").strip()
    env_name = str(scrubbed.get("env") or attrs.get("env") or nested_attrs.get("env") or "").strip()
    msg_body = str(scrubbed.get("description") or scrubbed.get("body") or scrubbed.get("message") or attrs.get("message") or "").strip()
    stack = str(err_obj.get("stack") or scrubbed.get("stack") or "").strip()

    desc_lines: list[str] = []
    if service or env_name:
        desc_lines.append(" / ".join(p for p in (f"Service: {service}" if service else "", f"Env: {env_name}" if env_name else "") if p))
    if err_title and err_title not in title:
        desc_lines.append(f"Error: {err_title}")
    if msg_body and msg_body != title:
        desc_lines.append(msg_body[:1500])
    if stack:
        stack_tail = "\n".join(stack.splitlines()[-15:])
        desc_lines.append(f"Stack:\n{stack_tail[:1500]}")
    if labels:
        desc_lines.append("Tags: " + ", ".join(labels[:10]))

    links = scrubbed.get("links") if isinstance(scrubbed.get("links"), dict) else {}
    url = _normalize_url(
        str(
            scrubbed.get("url")
            or scrubbed.get("link")
            or scrubbed.get("html_url")
            or scrubbed.get("event_url")
            or links.get("self")
            or ""
        )
    )
    snap_bytes, snap_fmt = _build_snapshot_payload(raw_unscrubbed if raw_unscrubbed is not None else raw, is_text=False)
    return {
        "provider": "datadog",
        "external_id": ext_id,
        "title": title,
        "description": "\n".join(line for line in desc_lines if line).strip(),
        "external_status": ext_status,
        "is_closed": is_closed,
        "priority": str(raw_prio or raw_sev or "").strip(),
        "severity": _map_obs_severity(raw_sev, raw_prio, labels),
        "labels": labels,
        "external_url": url,
        "crm_fields": {},
        "extra_pii_text": "",
        "scrubbed_snapshot_bytes": snap_bytes,
        "scrubbed_snapshot_format": snap_fmt,
    }


# ---------------------------------------------------------------------------
# CI Log Normalizer (Structured JSON OR Raw Failing Log Text)
# ---------------------------------------------------------------------------


def _extract_ci_failure_lines(raw_text: str) -> list[str]:
    cleaned_lines: list[str] = []
    for line in str(raw_text).splitlines():
        stripped = _ISO_TS_PREFIX_RE.sub("", line).rstrip()
        if not stripped or _GHA_GROUP_RE.match(stripped):
            continue
        cleaned_lines.append(stripped)

    matched: list[str] = []
    for idx, line in enumerate(cleaned_lines):
        if any(pat.search(line) for pat in _CI_FAILURE_PATTERNS):
            # Include a small window for tracebacks/context without bloating.
            if line not in matched:
                matched.append(line[:240])
            if line.startswith("Traceback (most recent call last):") or line.startswith("--- FAIL:"):
                for follow in cleaned_lines[idx + 1 : idx + 6]:
                    if follow and follow not in matched:
                        matched.append(follow[:240])
        if len(matched) >= MAX_CI_SIG_LINES:
            break

    if not matched:
        matched = [ln[:240] for ln in cleaned_lines[-15:] if ln]
    return matched[:MAX_CI_SIG_LINES]


def _normalize_ci_log_json_item(
    raw: dict[str, Any],
    raw_unscrubbed: dict[str, Any] | None = None,
    *,
    disambiguate_job: bool = False,
) -> dict[str, Any]:
    scrubbed = scrub_observability_payload(raw, scrub_pii=False)
    run_id = str(scrubbed.get("run_id") or "").strip()
    explicit_id = str(scrubbed.get("id") or scrubbed.get("external_id") or "").strip()
    workflow = str(scrubbed.get("workflow") or "").strip()
    job = str(scrubbed.get("job") or "").strip()
    step = str(scrubbed.get("step") or "").strip()
    log_excerpt = str(
        scrubbed.get("log_excerpt")
        or scrubbed.get("log")
        or scrubbed.get("output")
        or scrubbed.get("description")
        or scrubbed.get("error")
        or scrubbed.get("message")
        or ""
    ).strip()

    sig_lines = _extract_ci_failure_lines(log_excerpt) if log_excerpt else []
    raw_title = str(scrubbed.get("title") or scrubbed.get("name") or scrubbed.get("summary") or "").strip()
    if not raw_title:
        ctx_parts = [p for p in (workflow, job, step) if p]
        ctx_lbl = " / ".join(ctx_parts)
        first_sig = sig_lines[0][:120] if sig_lines else ""
        if ctx_lbl and first_sig:
            raw_title = f"CI failure ({ctx_lbl}): {first_sig}"
        elif ctx_lbl:
            raw_title = f"CI failure: {ctx_lbl}"
        elif first_sig:
            raw_title = f"CI failure: {first_sig}"

    title = " ".join(_sanitize_text(raw_title).splitlines()).strip()
    if explicit_id:
        ext_id = explicit_id
    elif run_id and disambiguate_job and job:
        job_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", job).strip("-") or "job"
        ext_id = f"{run_id}-{job_slug}"
    else:
        ext_id = run_id
    if not ext_id and (title or sig_lines):
        # Require at least one recognized CI/log field before synthesizing hash ID
        has_ci_hint = any(k in scrubbed for k in ("workflow", "job", "step", "conclusion", "log_excerpt", "log"))
        if has_ci_hint:
            digest_src = "\n".join(sig_lines) if sig_lines else title
            ext_id = f"sig-{hashlib.sha256(digest_src.encode('utf-8')).hexdigest()[:12]}"
    if not ext_id or not title:
        raise epic_mod.EosError("CI log JSON payload requires 'id'/'run_id' and 'title'/'workflow'/'log_excerpt'")

    ext_status = str(scrubbed.get("conclusion") or scrubbed.get("status") or "failure").strip() or "failure"
    is_closed = ext_status.lower() in ("success", "passed", "resolved", "closed", "done", "skipped")
    prio_str = str(scrubbed.get("priority") or scrubbed.get("severity") or "high").strip()
    labels = _extract_label_names(scrubbed.get("tags") if scrubbed.get("tags") is not None else scrubbed.get("labels"))
    for req_lbl in ("bug", "ci-failure"):
        if req_lbl not in {lbl.lower() for lbl in labels}:
            labels.append(req_lbl)

    desc_lines: list[str] = []
    if workflow:
        desc_lines.append(f"Workflow: {workflow}")
    if job:
        desc_lines.append(f"Job: {job}")
    if step:
        desc_lines.append(f"Step: {step}")
    if scrubbed.get("branch") or scrubbed.get("sha"):
        desc_lines.append(
            " ".join(p for p in (f"Branch: {scrubbed['branch']}" if scrubbed.get("branch") else "", f"SHA: {scrubbed['sha']}" if scrubbed.get("sha") else "") if p)
        )
    if sig_lines:
        desc_lines.append("Failure signature:\n" + "\n".join(sig_lines))
    elif log_excerpt:
        desc_lines.append(log_excerpt[:MAX_LOG_EXCERPT_CHARS])

    url = _normalize_url(str(scrubbed.get("html_url") or scrubbed.get("url") or ""))
    snap_bytes, snap_fmt = _build_snapshot_payload(raw_unscrubbed if raw_unscrubbed is not None else raw, is_text=False)
    return {
        "provider": "ci-log",
        "external_id": ext_id,
        "title": title,
        "description": "\n".join(line for line in desc_lines if line).strip(),
        "external_status": ext_status,
        "is_closed": is_closed,
        "priority": prio_str,
        "severity": _map_obs_severity(scrubbed.get("severity"), prio_str, labels) or "P1",
        "labels": labels,
        "external_url": url,
        "crm_fields": {},
        "extra_pii_text": "",
        "scrubbed_snapshot_bytes": snap_bytes,
        "scrubbed_snapshot_format": snap_fmt,
    }


def _normalize_ci_log_text(raw_text: str) -> list[dict[str, Any]]:
    stripped = str(raw_text or "").strip()
    if not stripped:
        raise epic_mod.EosError("CI log input is empty")
    if "\n" not in stripped and not _CI_ACCEPTANCE_SIGNAL_RE.search(stripped):
        raise epic_mod.EosError(
            "CI log input must be a JSON object/array or multi-line/failing CI log text"
        )

    scrubbed_text = scrub_observability_text(raw_text, scrub_pii=False)
    sig_lines = _extract_ci_failure_lines(scrubbed_text)
    if not sig_lines:
        raise epic_mod.EosError("CI log input contains no extractable lines")

    # Hash the scrubbed signature (with PII scrubbed) so IDs remain stable across redactions.
    hash_input = scrub_observability_text("\n".join(sig_lines), scrub_pii=True)
    digest = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()[:12]
    ext_id = f"sig-{digest}"

    first_sig = next((ln for ln in sig_lines if not ln.startswith("===") and ln != "Traceback (most recent call last):"), sig_lines[0])
    title = " ".join(_sanitize_text(f"CI failure: {first_sig[:140]}").splitlines()).strip()
    labels = ["bug", "ci-failure"]

    snap_bytes, snap_fmt = _build_snapshot_payload(raw_text, is_text=True)
    return [
        {
            "provider": "ci-log",
            "external_id": ext_id,
            "title": title,
            "description": "Failure signature:\n" + "\n".join(sig_lines),
            "external_status": "failure",
            "is_closed": False,
            "priority": "high",
            "severity": "P1",
            "labels": labels,
            "external_url": "",
            "crm_fields": {},
            "extra_pii_text": "",
            "scrubbed_snapshot_bytes": snap_bytes,
            "scrubbed_snapshot_format": snap_fmt,
        }
    ]


# ---------------------------------------------------------------------------
# Envelope Extraction & Unified Dispatcher
# ---------------------------------------------------------------------------


def extract_observability_items(provider: str, payload: Any) -> list[dict[str, Any]]:
    """Extract raw JSON item dicts for ``sentry``, ``datadog``, or ``ci-log``."""
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        if provider == "sentry":
            data_blk = payload.get("data") if isinstance(payload.get("data"), dict) else {}
            if isinstance(payload.get("issues"), list):
                items = payload["issues"]
            elif isinstance(payload.get("events"), list):
                items = payload["events"]
            elif isinstance(payload.get("items"), list):
                items = payload["items"]
            elif isinstance(data_blk.get("issue"), dict):
                items = [data_blk["issue"]]
            elif isinstance(data_blk.get("event"), dict):
                items = [data_blk["event"]]
            elif isinstance(data_blk.get("error"), dict):
                items = [data_blk["error"]]
            elif isinstance(payload.get("issue"), dict):
                items = [payload["issue"]]
            elif isinstance(payload.get("event"), dict):
                items = [payload["event"]]
            else:
                items = [payload]
        elif provider == "datadog":
            if isinstance(payload.get("data"), list):
                items = payload["data"]
            elif isinstance(payload.get("data"), dict):
                items = [payload["data"]]
            elif isinstance(payload.get("events"), list):
                items = payload["events"]
            elif isinstance(payload.get("logs"), list):
                items = payload["logs"]
            elif isinstance(payload.get("monitors"), list):
                items = payload["monitors"]
            elif isinstance(payload.get("items"), list):
                items = payload["items"]
            else:
                items = [payload]
        else:  # ci-log
            if isinstance(payload.get("items"), list):
                items = payload["items"]
            elif isinstance(payload.get("runs"), list):
                items = payload["runs"]
            elif isinstance(payload.get("jobs"), list):
                items = payload["jobs"]
            else:
                items = [payload]
    else:
        raise epic_mod.EosError(f"Tracker payload for {provider!r} must be a JSON object or array")

    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            raise epic_mod.EosError(f"Tracker item [{idx}] for {provider!r} must be a JSON object")
    return items


def normalize_observability_items(provider: str, payload: Any) -> list[dict[str, Any]]:
    """Normalize ``sentry``, ``datadog``, or ``ci-log`` payloads into thin bug items."""
    clean_provider = str(provider or "").strip().lower()
    if clean_provider not in OBSERVABILITY_PROVIDERS:
        raise epic_mod.EosError(f"Unsupported observability provider {provider!r}")

    if clean_provider == "ci-log" and isinstance(payload, str):
        return _normalize_ci_log_text(payload)

    raw_items = extract_observability_items(clean_provider, payload)
    out: list[dict[str, Any]] = []
    multi = len(raw_items) > 1
    for raw in raw_items:
        if clean_provider == "sentry":
            out.append(normalize_sentry_item(raw, raw_unscrubbed=raw))
        elif clean_provider == "datadog":
            out.append(normalize_datadog_item(raw, raw_unscrubbed=raw))
        else:
            out.append(_normalize_ci_log_json_item(raw, raw_unscrubbed=raw, disambiguate_job=multi))
    return out
