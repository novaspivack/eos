"""Canonical secret, credential, PII, and local-path detection patterns for EOS.

Pure Python 3.9+ standard library only (zero network, zero external dependencies).
All scanning helpers return redacted previews only and never expose raw secret values.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


_BEARER_PROSE_PHRASE_RE = re.compile(r"^[a-z]{1,18}(?:[./-][a-z]{1,18})+\.?$")
_BEARER_PREFIX_RE = re.compile(r"^bearer\s+(.+)$", re.IGNORECASE)

_AGE_BECH32_UPPER = "QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L"

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "OpenRouter API key",
        re.compile(r"\bsk-or-v1-[A-Za-z0-9]{20,}\b"),
    ),
    (
        "OpenAI/Anthropic API key",
        re.compile(r"\bsk-(?:proj-|ant-(?:api\d+-)?|live-|test-)?[A-Za-z0-9_-]{20,}\b"),
    ),
    (
        "Groq API key",
        re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b"),
    ),
    (
        "xAI API key",
        re.compile(r"\bxai-[A-Za-z0-9_-]{20,}\b"),
    ),
    (
        "GitHub personal access token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    ),
    (
        "Google API key",
        re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    ),
    (
        "AWS access key ID",
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ),
    (
        "Stripe API/webhook key",
        re.compile(r"\b(?:[rs]k_live_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{16,})\b"),
    ),
    (
        "Slack token",
        re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    ),
    (
        "Sentry auth token",
        re.compile(r"\bsntry[su]_[A-Za-z0-9_=+-]{16,}\b"),
    ),
    (
        "Linear API key",
        re.compile(r"\blin_api_[A-Za-z0-9]{20,}\b"),
    ),
    (
        "Notion integration key",
        re.compile(r"\b(?:ntn_[A-Za-z0-9]{20,}|secret_[A-Za-z0-9]{20,})\b"),
    ),
    (
        "JWT token",
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    ),
    (
        "Bearer token",
        re.compile(
            r"\bBearer\s+(?!(?-i:[a-z]{1,18}(?:[./-][a-z]{1,18})+\.?)(?![A-Za-z0-9._~+/=-]))[A-Za-z0-9._~+/-]{20,}=*",
            re.IGNORECASE,
        ),
    ),
    (
        "Private key PEM header",
        re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |ENCRYPTED )?PRIVATE KEY-----"),
    ),
    (
        "Database credential URL",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^:\s/@<>]+:[^@\s/<>]+@[A-Za-z0-9][^\s\"'<>]*",
            re.IGNORECASE,
        ),
    ),
    (
        # age X25519 (``AGE-SECRET-KEY-1...``) and post-quantum (``AGE-SECRET-KEY-PQ-1...``)
        # identities are upper-case Bech32. Public ``age1...`` / ``age1pq1...`` recipients are
        # lower-case and intentionally never match (this pattern is case-sensitive).
        "age secret key",
        re.compile(rf"\bAGE-SECRET-KEY-(?:PQ-)?1[{_AGE_BECH32_UPPER}]{{20,}}"),
    ),
    (
        # age plugin identities: ``AGE-PLUGIN-<NAME>-1<bech32 data>`` (e.g. hardware-token stubs).
        # ReDoS-safe: name segments exclude ``-`` and are length-bounded, so repeated
        # ``AGE-PLUGIN-`` prefixes cannot trigger quadratic backtracking on large blobs.
        "age plugin identity",
        re.compile(
            rf"\bAGE-PLUGIN-[A-Z0-9][A-Z0-9._+]{{0,63}}(?:-[A-Z0-9._+]{{1,64}}){{0,3}}"
            rf"-1[{_AGE_BECH32_UPPER}]{{10,}}"
        ),
    ),
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_US_PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?!\d)")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PAN_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])(?:"
    r"4\d{3}[ -]?\d{4}[ -]?\d{4}[ -]?\d{1,7}"
    r"|5[1-5]\d{2}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}"
    r"|2(?:2[2-9]\d|[3-6]\d{2}|7[01]\d|720)[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}"
    r"|3[47]\d{2}[ -]?\d{6}[ -]?\d{5}"
    r"|3(?:0[0-5]|095|[689]\d|5(?:2[89]|[3-8]\d))\d[ -]?\d{4,6}[ -]?\d{4,6}"
    r"|6(?:011|2\d{2}|4[4-9]\d|5\d{2})[ -]?\d{4}[ -]?\d{4}[ -]?\d{4,7}"
    r")(?![A-Za-z0-9_-]|\.\d)"
)

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Email address", _EMAIL_RE),
    ("US phone number", _US_PHONE_RE),
    ("US SSN", _SSN_RE),
    ("Payment card PAN", _PAN_RE),
)

HARD_NEVER_COMMIT_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("US SSN", _SSN_RE),
    ("Payment card PAN", _PAN_RE),
)

# ``/home/linuxbrew/`` is the canonical shared Homebrew-on-Linux prefix (a system account, not a
# personal home directory), so it is excluded.
LOCAL_HOME_PATH_PATTERN: re.Pattern[str] = re.compile(
    r"(?:/Users/[A-Za-z0-9._-]+/|/home/(?!linuxbrew/)[A-Za-z0-9._-]+/)"
)

_SYNTHETIC_FIXTURE_PREFIXES: tuple[str, ...] = (
    "tests/",
    "examples/",
    "fixtures/",
    "test_fixtures/",
    "formal/",
    "framework/cns_templates/",
    "cns/templates/",
    "cns/cns_templates/",
    "eos/templates/",
    "eos/cns_templates/",
)

_SYNTHETIC_EXACT_PATHS: frozenset[str] = frozenset(
    {
        "framework/cns_secret_patterns.py",
        "cns/cns_secret_patterns.py",
        "eos/cns_secret_patterns.py",
        "scripts/check_cns_invariants.py",
    }
)

_SECRET_KIND_BY_LABEL: dict[str, str] = {
    "OpenRouter API key": "openrouter_api_key",
    "OpenAI/Anthropic API key": "api_key",
    "Groq API key": "groq_api_key",
    "xAI API key": "xai_api_key",
    "GitHub personal access token": "github_token",
    "Google API key": "google_api_key",
    "AWS access key ID": "aws_access_key",
    "Stripe API/webhook key": "stripe_key",
    "Slack token": "slack_token",
    "Sentry auth token": "sentry_token",
    "Linear API key": "linear_key",
    "Notion integration key": "notion_key",
    "JWT token": "jwt",
    "Bearer token": "bearer_token",
    "Private key PEM header": "pem_private_key",
    "Database credential URL": "db_credential_url",
    "age secret key": "age_secret_key",
    "age plugin identity": "age_plugin_identity",
}

_PII_KIND_BY_LABEL: dict[str, str] = {
    "Email address": "email",
    "US phone number": "phone",
    "US SSN": "ssn",
    "Payment card PAN": "payment_pan",
}


def _is_plausible_bearer_token(candidate: str) -> bool:
    """Return True when ``candidate`` looks like a real Bearer token rather than lowercase prose."""
    raw = str(candidate or "").strip()
    if not raw:
        return False
    prefix_match = _BEARER_PREFIX_RE.match(raw)
    token = prefix_match.group(1).strip() if prefix_match else raw
    if not token:
        return False
    # Real tokens contain digits, uppercase letters, underscores, base64 '=', '+', or '~',
    # or form a single contiguous >= 20-char opaque string without prose word separators.
    if any(ch.isdigit() or ch.isupper() or ch in ("_", "=", "+", "~") for ch in token):
        return True
    return _BEARER_PROSE_PHRASE_RE.fullmatch(token) is None


def _luhn_valid(digits: str) -> bool:
    if len(digits) < 13 or len(digits) > 19 or not digits.isdigit():
        return False
    if len(set(digits)) == 1:
        return False
    total = 0
    reverse = digits[::-1]
    for idx, ch in enumerate(reverse):
        num = ord(ch) - 48
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def _redact_preview(raw_match: str, kind: str) -> str:
    if kind in (
        "pem_private_key",
        "db_credential_url",
        "bearer_token",
        "jwt",
        "age_secret_key",
        "age_plugin_identity",
    ):
        return f"[REDACTED:{kind}]"
    if kind == "ssn":
        return "***-**-****"
    if kind == "payment_pan":
        digits = re.sub(r"\D", "", raw_match)
        return f"****-****-****-{digits[-4:]}" if len(digits) >= 4 else "[REDACTED:payment_pan]"
    if kind == "email":
        local, _, domain = raw_match.partition("@")
        prefix = local[:1] if local else "*"
        return f"{prefix}***@{domain}"
    if kind == "phone":
        digits = re.sub(r"\D", "", raw_match)
        return f"***-***-{digits[-4:]}" if len(digits) >= 4 else "[REDACTED:phone]"
    if len(raw_match) >= 12:
        return f"{raw_match[:4]}...***"
    return "[REDACTED]"


def scan_secrets(text: str) -> list[dict[str, Any]]:
    """Scan ``text`` for secrets/credentials and return redacted match metadata only."""
    if not text:
        return []
    findings: list[dict[str, Any]] = []
    seen_spans: set[tuple[int, int, str]] = set()
    for label, pat in SECRET_PATTERNS:
        kind = _SECRET_KIND_BY_LABEL.get(label, "secret")
        for match in pat.finditer(text):
            if kind == "bearer_token" and not _is_plausible_bearer_token(match.group(0)):
                continue
            span_key = (match.start(), match.end(), kind)
            if span_key in seen_spans:
                continue
            seen_spans.add(span_key)
            findings.append(
                {
                    "kind": kind,
                    "label": label,
                    "match_preview_redacted": _redact_preview(match.group(0), kind),
                    "start": match.start(),
                    "end": match.end(),
                }
            )
    findings.sort(key=lambda item: (item["start"], item["end"], item["kind"]))
    return findings


def scan_pii(
    text: str,
    *,
    allowed_emails: set[str] | frozenset[str] = frozenset(),
) -> list[dict[str, Any]]:
    """Scan ``text`` for PII (emails, phones, SSNs, Luhn-valid PANs) with redacted previews."""
    if not text:
        return []
    allowed_low = {str(e).strip().lower() for e in allowed_emails if str(e).strip()}
    findings: list[dict[str, Any]] = []
    for label, pat in PII_PATTERNS:
        kind = _PII_KIND_BY_LABEL.get(label, "pii")
        for match in pat.finditer(text):
            raw = match.group(0)
            if kind == "email" and raw.strip().lower() in allowed_low:
                continue
            if kind == "payment_pan":
                digits = re.sub(r"\D", "", raw)
                if not _luhn_valid(digits):
                    continue
            findings.append(
                {
                    "kind": kind,
                    "label": label,
                    "match_preview_redacted": _redact_preview(raw, kind),
                    "start": match.start(),
                    "end": match.end(),
                }
            )
    findings.sort(key=lambda item: (item["start"], item["end"], item["kind"]))
    return findings


def has_raw_credential(text: str) -> bool:
    """Return True if ``text`` contains any secret, SSN, or Luhn-valid payment PAN."""
    if not text:
        return False
    if scan_secrets(text):
        return True
    for label, pat in HARD_NEVER_COMMIT_PII_PATTERNS:
        kind = _PII_KIND_BY_LABEL.get(label, "pii")
        for match in pat.finditer(text):
            if kind == "payment_pan":
                digits = re.sub(r"\D", "", match.group(0))
                if not _luhn_valid(digits):
                    continue
            return True
    return False


def has_pii(
    text: str,
    *,
    allowed_emails: set[str] | frozenset[str] = frozenset(),
) -> bool:
    """Return True if ``text`` contains any unallowlisted PII."""
    return bool(scan_pii(text, allowed_emails=allowed_emails))


def redact_secret_tokens(text: str | None, *, replacement: str = "[REDACTED]") -> tuple[str, int]:
    """Replace every canonical ``SECRET_PATTERNS`` match in ``text`` with ``replacement``.

    Shared by every secret scrubber (diff snapshots, remote transport, autopilot logs) so new
    credential formats added to ``SECRET_PATTERNS`` are redacted everywhere. Unlike
    ``redact_secrets`` this does not touch PII or local home paths, so callers keep their own
    path/PII conventions. Returns ``(redacted_text, replacement_count)``.
    """
    if not text:
        return ("", 0)
    cleaned = str(text)
    total = 0
    for label, pat in SECRET_PATTERNS:
        if label == "Bearer token":
            hits = 0

            def _bearer_repl(m: re.Match[str]) -> str:
                nonlocal hits
                if _is_plausible_bearer_token(m.group(0)):
                    hits += 1
                    return replacement
                return m.group(0)

            cleaned = pat.sub(_bearer_repl, cleaned)
            total += hits
        else:
            cleaned, n = pat.subn(replacement, cleaned)
            total += n
    return (cleaned, total)


def redact_secrets(text: str) -> str:
    """Replace secrets, hard-never-commit PII, and local home paths in ``text`` with ``[REDACTED]``."""
    if not text:
        return ""
    cleaned, _ = redact_secret_tokens(text)
    cleaned = LOCAL_HOME_PATH_PATTERN.sub("[REDACTED]", cleaned)
    for label, pat in HARD_NEVER_COMMIT_PII_PATTERNS:
        kind = _PII_KIND_BY_LABEL.get(label, "pii")
        if kind == "payment_pan":
            cleaned = pat.sub(
                lambda m: "[REDACTED]" if _luhn_valid(re.sub(r"\D", "", m.group(0))) else m.group(0),
                cleaned,
            )
        else:
            cleaned = pat.sub("[REDACTED]", cleaned)
    return cleaned


def is_synthetic_fixture_path(rel_path: str) -> bool:
    """Return True if ``rel_path`` points to a synthetic test/fixture/template/doc path."""
    norm = str(rel_path or "").strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.lstrip("/")
    if not norm:
        return False
    low = norm.lower()
    if low in _SYNTHETIC_EXACT_PATHS:
        return True
    if any(low.startswith(pfx) for pfx in _SYNTHETIC_FIXTURE_PREFIXES):
        return True
    parts = Path(low).parts
    return any(part in ("fixtures", "test_fixtures", "examples") for part in parts)


__all__ = [
    "HARD_NEVER_COMMIT_PII_PATTERNS",
    "LOCAL_HOME_PATH_PATTERN",
    "PII_PATTERNS",
    "SECRET_PATTERNS",
    "has_pii",
    "has_raw_credential",
    "is_synthetic_fixture_path",
    "redact_secret_tokens",
    "redact_secrets",
    "scan_pii",
    "scan_secrets",
]
